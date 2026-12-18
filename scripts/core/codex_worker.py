"""Shared async primitives for OpenAI Codex (`openai_codex` SDK)."""
from __future__ import annotations

import asyncio, hashlib, json, os, random, re, tempfile
from pathlib import Path
from typing import Any, Awaitable, Callable, Dict, Optional, Sequence, Tuple, TypeVar

from openai_codex import ApprovalMode, AsyncCodex, CodexConfig, Sandbox, is_retryable_error
from openai_codex.api import ReasoningEffort
from openai_codex.client import _resolve_codex_bin

T = TypeVar("T")
_AUTH_MARKERS = ("refresh token", "revoked", "unauthorized", "sign in again", "log out and sign in", "401", "authentication", "not logged in")
FAST_MODEL = "gpt-6.2-astra"
_HIGH_RISK_RE = re.compile(r"\b(oauth|jwt|password|secret|private_key|api_key|credential|sql_injection|migration|deadlock|race_condition)\b", re.IGNORECASE)
_CRITICAL_PATH_TOKENS = ("auth", "security", "pre_push_gate", "worktree_manager", ".github/workflows", "codex_bridge")


def select_model_profile(
    task_type: str, *, text: str = "", files: Sequence[str] = (), model: Optional[str] = None, effort: Optional[str] = None,
) -> Tuple[Optional[str], str, str]:
    """Deterministically picks (model, effort, reason); explicit overrides always win."""
    low_files = [f.lower().replace("\\", "/") for f in files]
    high_risk = bool(_HIGH_RISK_RE.search(text or "")) or any(tok in fp for fp in low_files for tok in _CRITICAL_PATH_TOKENS)
    if high_risk:
        auto_model, auto_effort, reason = None, "high", "high_risk"
    elif task_type == "review" and (len(low_files) >= 12 or len(text) > 25000):
        auto_model, auto_effort, reason = None, "high", "large_diff"
    elif task_type == "bridge" and len(text.strip()) <= 600:
        auto_model, auto_effort, reason = FAST_MODEL, "low", "light_task"
    elif task_type == "review" and len(low_files) <= 3 and len(text) <= 6000:
        auto_model, auto_effort, reason = FAST_MODEL, "low", "light_task"
    else:
        auto_model, auto_effort, reason = None, "medium", "standard"

    if model is not None or effort is not None:
        return (model, effort or auto_effort, "manual")
    return auto_model, auto_effort, reason


def resolve_codex_bin() -> str:
    return str(_resolve_codex_bin(CodexConfig()))


def is_auth_error(msg: Optional[str]) -> bool:
    return bool(msg and any(m in msg.lower() for m in _AUTH_MARKERS))


def parse_effort(effort: Optional[str | ReasoningEffort]) -> Optional[ReasoningEffort]:
    if not effort:
        return None
    return effort if isinstance(effort, ReasoningEffort) else ReasoningEffort(str(effort).strip().lower())


def format_context_prompt(prompt: str, context: Optional[str]) -> str:
    clean = prompt.strip()
    return f"<context>\n{context.strip()}\n</context>\n\n{clean}" if context and context.strip() else clean


def profile_state_path(base: Path) -> Path:
    """Use the same map for implicit and explicit default Codex homes."""
    home = os.environ.get("CODEX_HOME", "").strip()
    resolved = Path(home).expanduser().resolve() if home else (Path.home() / ".codex").resolve()
    tag = hashlib.sha256(os.path.normcase(str(resolved)).encode("utf-8")).hexdigest()[:12]
    return base.with_name(f"{base.stem}.{tag}{base.suffix}")


def write_json_atomic(path: Path, payload: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=str(path.parent), prefix=".nc_", suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(payload, f, ensure_ascii=False, indent=2)
        os.replace(tmp, path)
    except Exception:
        if os.path.exists(tmp):
            os.unlink(tmp)
        raise


def build_config(cwd: str, *, config_overrides: tuple[str, ...] = ()) -> CodexConfig:
    return CodexConfig(config_overrides=config_overrides, cwd=str(Path(cwd).resolve()))


async def run_with_retry(coro_factory: Callable[[], Awaitable[T]], *, max_attempts: int = 3, initial_delay_s: float = 0.5, max_delay_s: float = 4.0, attempts_box: Optional[List[int]] = None) -> T:
    delay, attempt = initial_delay_s, 0
    while True:
        attempt += 1
        if attempts_box is not None:
            if attempts_box:
                attempts_box[0] = attempt
            else:
                attempts_box.append(attempt)
        try:
            return await coro_factory()
        except Exception as exc:
            if attempt >= max_attempts or not is_retryable_error(exc):
                raise
            jitter = delay * 0.2
            sleep_for = max(0.0, min(max_delay_s, delay) + random.uniform(-jitter, jitter))
            if sleep_for > 0:
                await asyncio.sleep(sleep_for)
            delay = min(max_delay_s, delay * 2)


async def health_check(cwd: str = r"D:\neuralclaw") -> Dict[str, Any]:
    resolved = str(Path(cwd).resolve())
    try:
        async with AsyncCodex(build_config(resolved)) as codex:
            resp = await codex.account()
            acc = getattr(resp, "account", None)
            root = getattr(acc, "root", acc) if acc is not None else None
            auth_mode = getattr(root, "type", None) or getattr(resp, "auth_mode", None)
            plan = getattr(root, "plan_type", None)
            if root is None and not auth_mode:
                return {"status": "FAIL", "cwd": resolved, "auth_mode": None, "plan_type": None, "requires_auth": True, "auth_expired": True, "error": "Not logged in. Run Codex Login."}
            return {
                "status": "PASS", "cwd": resolved, "auth_mode": str(auth_mode) if auth_mode else None,
                "plan_type": str(getattr(plan, "value", plan)) if plan else None,
                "requires_auth": bool(getattr(resp, "requires_openai_auth", False)), "auth_expired": False, "error": None,
            }
    except Exception as exc:
        err = str(exc)
        return {"status": "FAIL", "cwd": resolved, "auth_mode": None, "plan_type": None, "requires_auth": True, "auth_expired": is_auth_error(err), "error": err}


async def open_thread(
    codex: AsyncCodex, *, cwd: str, sandbox: Sandbox = Sandbox.read_only, approval_mode: ApprovalMode = ApprovalMode.auto_review,
    model: Optional[str] = None, ephemeral: Optional[bool] = None, developer_instructions: Optional[str] = None, resume_thread_id: Optional[str] = None,
) -> Tuple[Any, bool, Optional[str]]:
    fallback: Optional[str] = None
    if resume_thread_id:
        try:
            thread = await codex.thread_resume(resume_thread_id, cwd=cwd, model=model, sandbox=sandbox, approval_mode=approval_mode, developer_instructions=developer_instructions)
            return thread, True, None
        except Exception as exc:
            if is_auth_error(str(exc)):
                raise
            fallback = str(exc)
    thread = await codex.thread_start(cwd=cwd, model=model, ephemeral=ephemeral, sandbox=sandbox, approval_mode=approval_mode, developer_instructions=developer_instructions)
    return thread, False, fallback


async def run_turn(
    thread: Any, prompt: str, *, cwd: str, sandbox: Sandbox = Sandbox.read_only, approval_mode: ApprovalMode = ApprovalMode.auto_review,
    model: Optional[str] = None, effort: Optional[str | ReasoningEffort] = None, output_schema: Optional[Dict[str, Any]] = None, timeout_sec: int = 180,
    max_attempts: int = 3,
) -> Dict[str, Any]:
    attempts_box: List[int] = []
    res = await run_with_retry(
        lambda: asyncio.wait_for(thread.run(prompt, cwd=cwd, model=model, effort=parse_effort(effort), sandbox=sandbox, approval_mode=approval_mode, output_schema=output_schema), timeout=timeout_sec),
        max_attempts=max(1, max_attempts),
        attempts_box=attempts_box,
    )
    err, status = getattr(res, "error", None), str(getattr(res, "status", ""))
    failed = bool(err or "failed" in status.lower())
    err_msg = str(err or f"Codex turn failed with status={status}") if failed else None
    usage = getattr(res, "usage", None)
    return {
        "success": not failed, "thread_id": getattr(thread, "id", None), "final_response": None if failed else getattr(res, "final_response", None),
        "duration_ms": getattr(res, "duration_ms", None), "usage": usage.model_dump() if hasattr(usage, "model_dump") else usage,
        "attempts": attempts_box[0] if attempts_box else 1,
        "auth_expired": is_auth_error(err_msg), "error": err_msg,
    }
