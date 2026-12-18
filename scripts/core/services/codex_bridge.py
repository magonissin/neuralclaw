"""NeuralClaw Antigravity <-> Codex Bridge (1-turn delegation + native OAuth)."""
from __future__ import annotations

import argparse, asyncio, json, os, subprocess, sys
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Dict, List, Optional

BASE_DIR = str(Path(__file__).resolve().parents[3])
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

from openai_codex import AsyncCodex, Sandbox
from scripts.core.codex_worker import build_config, format_context_prompt, health_check, is_auth_error, open_thread, profile_state_path, resolve_codex_bin, run_turn, select_model_profile, write_json_atomic

DEFAULT_THREADS_FILE = Path(BASE_DIR) / ".tmp" / "codex_threads.json"


def _scoped_threads_file(threads_file: Optional[Path] = None) -> Path:
    return profile_state_path(threads_file or DEFAULT_THREADS_FILE)


@contextmanager
def _map_lock(path: Path):
    """Serialize the read/modify/replace cycle on a stable sibling file."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.with_suffix(".lock").open("a+b") as lock:
        if os.name == "nt":
            import msvcrt
            lock.seek(0)
            msvcrt.locking(lock.fileno(), msvcrt.LK_LOCK, 1)
        else:
            import fcntl
            fcntl.flock(lock, fcntl.LOCK_EX)
        yield  # Closing the handle releases the OS lock even on failure.


def _load_map(threads_file: Optional[Path] = None) -> Dict[str, str]:
    path = _scoped_threads_file(threads_file)
    # Only the default account may inherit the old unscoped map, once.
    home = os.environ.get("CODEX_HOME", "").strip()
    if not path.exists() and (not home or Path(home).expanduser().resolve() == (Path.home() / ".codex").resolve()):
        path = threads_file or DEFAULT_THREADS_FILE
    if not path.is_file():
        return {}
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict) or not all(k and isinstance(v, str) and v for k, v in data.items()):
        raise ValueError("Invalid Codex thread map")
    return data


def get_bound_thread(conversation_id: str, threads_file: Optional[Path] = None) -> Optional[str]:
    return _load_map(threads_file).get(conversation_id) if conversation_id else None


def bind_thread(conversation_id: str, thread_id: str, threads_file: Optional[Path] = None) -> None:
    if conversation_id and thread_id:
        path = _scoped_threads_file(threads_file)
        with _map_lock(path):
            mapping = _load_map(threads_file)
            mapping[conversation_id] = thread_id
            write_json_atomic(path, mapping)


def clear_bound_thread(conversation_id: str, threads_file: Optional[Path] = None) -> bool:
    path = _scoped_threads_file(threads_file)
    with _map_lock(path):
        mapping = _load_map(threads_file)
        if not conversation_id or conversation_id not in mapping:
            return False
        del mapping[conversation_id]
        write_json_atomic(path, mapping)
        return True


def extract_conversation_context(conversation_id: str, *, brain_dir: Optional[Path] = None, max_turns: int = 8, max_chars: int = 5000) -> str:
    if not conversation_id or not conversation_id.strip() or max_turns <= 0:
        return ""
    t_path = (brain_dir or (Path.home() / ".gemini" / "antigravity" / "brain")) / conversation_id.strip() / ".system_generated" / "logs" / "transcript.jsonl"
    if not t_path.is_file():
        return ""
    turns: List[str] = []
    try:
        with t_path.open("r", encoding="utf-8", errors="replace") as f:
            for line in f:
                if not line.strip():
                    continue
                try:
                    entry = json.loads(line)
                except json.JSONDecodeError:
                    continue
                src, st = str(entry.get("source", "")).upper(), str(entry.get("type", "")).upper()
                tag = "USER" if src in ("USER_EXPLICIT", "USER") and st == "USER_INPUT" else ("MODEL" if src == "MODEL" and st == "PLANNER_RESPONSE" else "")
                content = str(entry.get("content") or "").strip() if tag else ""
                if content:
                    turns.append(f"[{tag}] {content[:600]}{'...' if len(content) > 600 else ''}")
    except Exception:
        return ""
    joined = "\n".join(turns[-max_turns:])
    return joined[-max_chars:] if len(joined) > max_chars else joined


async def dispatch_order(
    conversation_id: str, order: str, *, cwd: str = r"D:\neuralclaw", sandbox: Sandbox = Sandbox.read_only,
    max_turns: int = 8, brain_dir: Optional[Path] = None, threads_file: Optional[Path] = None,
    model: Optional[str] = None, effort: Optional[str] = None, timeout_sec: int = 180,
) -> Dict[str, Any]:
    if not order or not order.strip():
        return {"success": False, "thread_id": None, "auth_expired": False, "error": "Empty order rejected."}
    resolved = str(Path(cwd).resolve())
    if not os.path.isdir(resolved):
        return {"success": False, "thread_id": None, "auth_expired": False, "error": f"Working directory does not exist: {resolved}"}

    sel_model, sel_effort, route_reason = select_model_profile("bridge", text=order, model=model, effort=effort)
    existing_tid = None
    context, fallback = "", None
    try:
        if conversation_id:
            existing_tid = await asyncio.to_thread(get_bound_thread, conversation_id, threads_file)
        async with AsyncCodex(build_config(resolved)) as codex:
            thread, resumed, fallback = await open_thread(codex, cwd=resolved, sandbox=sandbox, model=sel_model, ephemeral=(not bool(conversation_id)), resume_thread_id=existing_tid)
            if not resumed and conversation_id and max_turns > 0:
                context = await asyncio.get_running_loop().run_in_executor(None, lambda: extract_conversation_context(conversation_id, brain_dir=brain_dir, max_turns=max_turns))
            res = await run_turn(thread, format_context_prompt(order, context), cwd=resolved, sandbox=sandbox, model=sel_model, effort=sel_effort, timeout_sec=timeout_sec, max_attempts=1)
    except Exception as exc:
        err = str(exc)
        return {"success": False, "thread_id": existing_tid, "auth_expired": is_auth_error(err), "error": err, "attempts": 0, "context_injected": bool(context), "resumed": False, "model_profile": {"model": sel_model or "default", "effort": sel_effort, "reason": route_reason}}

    if res.get("success") and conversation_id and res.get("thread_id"):
        try:
            await asyncio.to_thread(bind_thread, conversation_id, res["thread_id"], threads_file)
        except Exception as exc:
            res["persistence_warning"] = str(exc)
    res["context_injected"], res["resumed"] = bool(context), resumed
    res["model_profile"] = {"model": sel_model or "default", "effort": sel_effort, "reason": route_reason}
    if fallback is not None:
        res["resume_fallback"] = fallback
    return res


def run_native_login(cwd: str = r"D:\neuralclaw") -> Dict[str, Any]:
    codex_bin, resolved = resolve_codex_bin(), str(Path(cwd).resolve())
    subprocess.run([codex_bin, "logout"], cwd=resolved, capture_output=True, text=True, check=False)
    print("[Codex Login] Abrindo navegador para autenticacao ChatGPT...", flush=True)
    proc = subprocess.run([codex_bin, "login"], cwd=resolved, check=False)
    if proc.returncode != 0:
        return {"status": "FAIL", "logged_in": False, "auth_expired": True, "error": f"codex login failed (exit {proc.returncode})"}
    hc = asyncio.run(health_check(resolved))
    return {**hc, "logged_in": hc["status"] == "PASS"}


def install_desktop_shortcut(shortcut_name: str = "Codex Login.lnk") -> Path:
    py_exe, script = str(Path(sys.executable).resolve()), str(Path(__file__).resolve())
    ps = (
        "$d=[Environment]::GetFolderPath('Desktop');$p=Join-Path $d '" + shortcut_name + "';"
        "$s=(New-Object -ComObject WScript.Shell).CreateShortcut($p);"
        f"$s.TargetPath='{py_exe}';$s.Arguments='\"{script}\" --login --pause';"
        f"$s.WorkingDirectory='{BASE_DIR}';$s.IconLocation='shell32.dll,44';"
        "$s.Description='Autenticar OpenAI Codex (ChatGPT OAuth)';$s.Save();Write-Output $p"
    )
    proc = subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", ps], capture_output=True, text=True, encoding="utf-8", errors="replace", check=False)
    if proc.returncode != 0:
        raise RuntimeError(proc.stderr.strip() or "Failed creating Desktop shortcut.")
    created = Path(proc.stdout.strip().splitlines()[-1])
    if not created.is_file():
        raise RuntimeError(f"Shortcut not found: {created}")
    return created


def main() -> int:
    ap = argparse.ArgumentParser(description="Delegate, health-check, or authenticate Codex.")
    ap.add_argument("conversation_id", nargs="?", default=""); ap.add_argument("order", nargs="?", default="")
    ap.add_argument("--cwd", default=r"D:\neuralclaw"); ap.add_argument("--write", action="store_true")
    ap.add_argument("--turns", type=int, default=0); ap.add_argument("--model", default=None)
    ap.add_argument("--effort", default=None); ap.add_argument("--timeout", type=int, default=180)
    ap.add_argument("--health", action="store_true"); ap.add_argument("--login", action="store_true")
    ap.add_argument("--pause", action="store_true"); ap.add_argument("--install-shortcut", action="store_true")
    ap.add_argument("--clear", action="store_true"); ap.add_argument("--json", action="store_true")
    ap.add_argument("--home", default=None)
    args = ap.parse_args()
    if args.home:
        os.environ["CODEX_HOME"] = args.home

    if args.install_shortcut:
        lnk = install_desktop_shortcut()
        print(json.dumps({"success": True, "shortcut": str(lnk)}, ensure_ascii=False) if args.json else f"[OK] Atalho criado: {lnk}")
        return 0
    if args.health:
        hc = asyncio.run(health_check(args.cwd))
        print(json.dumps(hc, ensure_ascii=False) if args.json else (f"[OK] Codex ({hc.get('auth_mode')}/{hc.get('plan_type')})" if hc["status"] == "PASS" else f"[ERRO] {hc.get('error')}"))
        return 0 if hc["status"] == "PASS" else 1
    if args.login:
        res = run_native_login(args.cwd)
        print(json.dumps(res, ensure_ascii=False) if args.json else (f"[OK] Codex autenticado ({res.get('auth_mode')}/{res.get('plan_type')})." if res.get("logged_in") else f"[ERRO] {res.get('error')}"))
        if args.pause:
            input("Pressione Enter para fechar...")
        return 0 if res.get("logged_in") else 1
    if args.clear:
        cid = "" if args.conversation_id == "-" else args.conversation_id
        ok = clear_bound_thread(cid)
        print(json.dumps({"cleared": ok, "conversation_id": cid}) if args.json else f"[OK] Thread removida={ok}")
        return 0

    cid = "" if args.conversation_id == "-" else args.conversation_id
    res = asyncio.run(dispatch_order(cid, args.order, cwd=args.cwd, sandbox=Sandbox.workspace_write if args.write else Sandbox.read_only, max_turns=max(0, args.turns), model=args.model, effort=args.effort, timeout_sec=args.timeout))
    print(json.dumps(res, ensure_ascii=False) if args.json else (f"[thread:{res.get('thread_id')}] {res.get('final_response')}" if res.get("success") else f"[ERRO] {res.get('error')}"), file=sys.stdout if (args.json or res.get("success")) else sys.stderr)
    return 0 if res.get("success") else 1


if __name__ == "__main__":
    raise SystemExit(main())
