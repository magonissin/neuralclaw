"""Single deterministic + cross-model verification gate for NeuralClaw branches/worktrees."""
from __future__ import annotations

import argparse, ast, asyncio, fnmatch, json, os, subprocess, sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

BASE_DIR = str(Path(__file__).resolve().parents[2])
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

from scripts.verification.multiagent_qa_gate import MultiAgentQAGate
from scripts.verification.pre_push_gate import FORBIDDEN_FILENAMES, FORBIDDEN_FILE_SUFFIXES, FORBIDDEN_PATTERNS

_BINARY_EXTS = (".png", ".ico", ".jpg", ".jpeg", ".gif", ".bin", ".exe", ".canvas", ".pyc", ".pdf")
_ALLOWED_SECRET_MARKERS = ("example", "placeholder", "dummy", "sk-litellm")

REVIEW_SCHEMA: Dict[str, Any] = {
    "type": "object",
    "properties": {
        "verdict": {"type": "string", "enum": ["APPROVE", "REJECT"]},
        "blocking_issues": {"type": "array", "items": {"type": "string"}},
        "summary": {"type": "string"},
    },
    "required": ["verdict", "blocking_issues", "summary"],
    "additionalProperties": False,
}


def _git(cwd: Path, args: List[str]) -> subprocess.CompletedProcess[str]:
    return subprocess.run(["git", "-C", str(cwd)] + args, capture_output=True, text=True, encoding="utf-8", errors="replace", check=False)


def collect_changed_files(cwd: Path, base: str = "main") -> Tuple[List[str], List[str]]:
    st_res = _git(cwd, ["status", "--porcelain"])
    if st_res.returncode != 0:
        raise RuntimeError(f"git status failed: {st_res.stderr.strip()}")
    base_res = _git(cwd, ["rev-parse", "--verify", base])
    if base_res.returncode != 0:
        raise RuntimeError(f"Invalid git base ref: {base}")
    diff_res = _git(cwd, ["diff", "--name-only", f"{base}...HEAD"])
    if diff_res.returncode != 0:
        raise RuntimeError(f"git diff failed: {diff_res.stderr.strip()}")

    changed = [ln.strip().strip('"') for ln in diff_res.stdout.splitlines() if ln.strip()]
    untracked: List[str] = []
    for raw in st_res.stdout.splitlines():
        if len(raw) < 4:
            continue
        code, payload = raw[:2], raw[3:].strip()
        if " -> " in payload:
            payload = payload.split(" -> ")[-1].strip()
        payload = payload.strip('"')
        if payload:
            changed.append(payload)
            if code == "??":
                untracked.append(payload)
    return list(dict.fromkeys(changed)), list(dict.fromkeys(untracked))


def collect_review_diff(cwd: Path, base: str, untracked: List[str], max_chars: int = 60000) -> str:
    parts: List[str] = []
    for args in (["diff", f"{base}...HEAD"], ["diff"], ["diff", "--cached"]):
        res = _git(cwd, args)
        if res.returncode == 0 and res.stdout.strip():
            parts.append(res.stdout.strip())
    for rel in untracked:
        fp = cwd / rel
        if fp.is_file() and not rel.lower().endswith(_BINARY_EXTS):
            try:
                content = fp.read_text(encoding="utf-8", errors="replace")
                parts.append(f"+++ untracked/{rel}\n{content}")
            except Exception:
                pass
    joined = "\n\n".join(parts)
    return joined[:max_chars] + ("\n...[TRUNCATED]" if len(joined) > max_chars else "") if joined else ""


def scan_secrets(cwd: Path, files: List[str]) -> List[str]:
    violations: List[str] = []
    for rel in files:
        low, base = rel.lower(), os.path.basename(rel.lower())
        if any(low.endswith(sfx) for sfx in FORBIDDEN_FILE_SUFFIXES):
            violations.append(f"{rel}: forbidden suffix")
            continue
        if base in FORBIDDEN_FILENAMES:
            violations.append(f"{rel}: forbidden filename")
            continue
        fp = cwd / rel
        if not fp.is_file() or low.endswith(_BINARY_EXTS):
            continue
        try:
            for idx, line in enumerate(fp.read_text(encoding="utf-8", errors="ignore").splitlines(), 1):
                for name, pat in FORBIDDEN_PATTERNS.items():
                    m = pat.search(line)
                    if m and not any(k in m.group(0).lower() for k in _ALLOWED_SECRET_MARKERS):
                        violations.append(f"{rel}:{idx} {name}")
        except Exception:
            pass
    return violations


async def run_codex_review(
    cwd: Path, diff_text: str, *, files: Sequence[str] = (), model: Optional[str] = None,
    effort: Optional[str] = None, timeout_sec: int = 180,
) -> Dict[str, Any]:
    if not diff_text.strip():
        return {"status": "SKIPPED", "passed": True, "verdict": "APPROVE", "blocking_issues": [], "summary": "No diff to review.", "auth_expired": False}
    from openai_codex import AsyncCodex, Sandbox
    from scripts.core.codex_worker import build_config, is_auth_error, open_thread, run_turn, select_model_profile

    sel_model, sel_effort, route_reason = select_model_profile("review", text=diff_text, files=files, model=model, effort=effort)
    profile = {"model": sel_model or "default", "effort": sel_effort, "reason": route_reason}
    prompt = (
        "Você é um revisor adversarial sênior. Audite o diff abaixo buscando APENAS bugs reais P0/P1, "
        "falhas silenciosas, vazamentos de segredo ou regressões. Se não houver bloqueio real, retorne APPROVE.\n\n"
        f"{diff_text}"
    )
    try:
        async with AsyncCodex(build_config(str(cwd))) as codex:
            thread, _, _ = await open_thread(codex, cwd=str(cwd), sandbox=Sandbox.read_only, model=sel_model, ephemeral=True)
            res = await run_turn(thread, prompt, cwd=str(cwd), model=sel_model, effort=sel_effort, output_schema=REVIEW_SCHEMA, timeout_sec=timeout_sec)
        if not res["success"]:
            return {"status": "FAIL", "passed": False, "verdict": "REJECT", "blocking_issues": [res.get("error") or "Codex review failed"], "summary": "Codex error", "auth_expired": bool(res.get("auth_expired")), "model_profile": profile}
        parsed = json.loads(res.get("final_response") or "")
        verdict = parsed["verdict"]
        return {"status": "PASS" if verdict == "APPROVE" else "FAIL", "passed": verdict == "APPROVE", "verdict": verdict, "blocking_issues": parsed["blocking_issues"], "summary": parsed["summary"], "auth_expired": False, "model_profile": profile}
    except Exception as exc:
        err = str(exc) or type(exc).__name__
        return {"status": "FAIL", "passed": False, "verdict": "REJECT", "blocking_issues": [err], "summary": "Codex review exception", "auth_expired": is_auth_error(err), "model_profile": profile}


def run_verify_gate(
    cwd: str = ".", *, base: str = "main", files: Optional[List[str]] = None, allow: Optional[List[str]] = None,
    max_files: int = 15, pytest_target: str = "tests/", skip_pytest: bool = False, codex_review: bool = False,
    codex_model: Optional[str] = None, codex_effort: Optional[str] = None, codex_timeout: int = 180,
) -> Dict[str, Any]:
    root = Path(cwd).resolve()
    if files is not None:
        target_files, untracked = list(dict.fromkeys(files)), []
    else:
        try:
            target_files, untracked = collect_changed_files(root, base=base)
        except RuntimeError as exc:
            return {"passed": False, "cwd": str(root), "files_checked": 0, "error": str(exc), "checks": {"git": {"passed": False, "error": str(exc)}}}
    gate = MultiAgentQAGate()

    scope_ok = len(target_files) <= max_files
    out_of_scope = [f for f in target_files if allow and not any(fnmatch.fnmatch(f.replace("\\", "/"), p) for p in allow)]
    ownership_ok = not out_of_scope
    file_errors: List[str] = []
    for rel in target_files:
        fp = root / rel
        if not fp.is_file():
            continue
        if rel.lower().endswith(".py"):
            try:
                ast.parse(fp.read_text(encoding="utf-8"))
            except Exception as exc:
                file_errors.append(f"{rel}: syntax ({exc})")
        if not rel.lower().endswith(_BINARY_EXTS):
            ok_e, msg_e = gate.check_encoding(str(fp))
            ok_p, msg_p = gate.check_zero_placeholders(str(fp))
            if not ok_e:
                file_errors.append(f"{rel}: {msg_e}")
            if not ok_p:
                file_errors.append(f"{rel}: {msg_p}")

    secret_hits = scan_secrets(root, target_files)
    pytest_res: Dict[str, Any] = {"status": "SKIPPED", "passed": True, "summary": "skipped"}
    if not skip_pytest:
        env = dict(os.environ)
        env["PYTHONPATH"] = str(root) + (os.pathsep + env["PYTHONPATH"] if env.get("PYTHONPATH") else "")
        try:
            proc = subprocess.run([sys.executable, "-m", "pytest", pytest_target, "-v"], cwd=str(root), env=env, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=180, check=False)
            tail = ((proc.stdout or "") + "\n" + (proc.stderr or "")).strip()[-1000:]
            pytest_res = {"status": "PASS" if proc.returncode == 0 else "FAIL", "passed": proc.returncode == 0, "exit_code": proc.returncode, "output_tail": tail}
        except subprocess.TimeoutExpired:
            pytest_res = {"status": "FAIL", "passed": False, "exit_code": 124, "output_tail": "pytest timeout after 180s"}

    deterministic_ok = scope_ok and ownership_ok and not file_errors and not secret_hits and pytest_res["passed"]
    if codex_review and deterministic_ok:
        diff_text = collect_review_diff(root, base, untracked)
        codex_res = asyncio.run(run_codex_review(root, diff_text, files=target_files, model=codex_model, effort=codex_effort, timeout_sec=codex_timeout))
    elif codex_review:
        codex_res = {"status": "SKIPPED", "passed": False, "verdict": "REJECT", "blocking_issues": ["skipped_due_to_deterministic_failure"], "summary": "Deterministic gate failed", "auth_expired": False}
    else:
        codex_res = {"status": "SKIPPED", "passed": True, "verdict": "APPROVE", "blocking_issues": [], "summary": "not_requested", "auth_expired": False}

    passed = deterministic_ok and codex_res["passed"]
    return {
        "passed": passed,
        "cwd": str(root),
        "files_checked": len(target_files),
        "checks": {
            "scope": {"passed": scope_ok, "count": len(target_files), "max_files": max_files, "files": target_files},
            "ownership": {"passed": ownership_ok, "violations": out_of_scope},
            "files": {"passed": not file_errors, "errors": file_errors},
            "secrets": {"passed": not secret_hits, "violations": secret_hits},
            "pytest": pytest_res,
            "codex_review": codex_res,
        },
    }


def main() -> int:
    ap = argparse.ArgumentParser(description="Deterministic + Cross-Model Verification Gate.")
    ap.add_argument("--cwd", default="."); ap.add_argument("--base", default="main")
    ap.add_argument("--files", nargs="*", default=None); ap.add_argument("--allow", nargs="*", default=None)
    ap.add_argument("--max-files", type=int, default=15)
    ap.add_argument("--pytest-target", default="tests/"); ap.add_argument("--skip-pytest", action="store_true")
    ap.add_argument("--codex-review", action="store_true"); ap.add_argument("--codex-model", default=None)
    ap.add_argument("--codex-effort", default=None); ap.add_argument("--codex-timeout", type=int, default=180)
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()

    res = run_verify_gate(
        args.cwd, base=args.base, files=args.files, allow=args.allow, max_files=args.max_files,
        pytest_target=args.pytest_target, skip_pytest=args.skip_pytest,
        codex_review=args.codex_review, codex_model=args.codex_model,
        codex_effort=args.codex_effort, codex_timeout=args.codex_timeout,
    )
    if args.json:
        print(json.dumps(res, ensure_ascii=False, indent=2))
    elif res.get("error"):
        print(f"[ERRO] verify_gate: {res['error']}")
    else:
        badge = "[OK]" if res["passed"] else "[ERRO]"
        print(f"{badge} verify_gate files={res['files_checked']} pytest={res['checks']['pytest']['status']} codex={res['checks']['codex_review']['status']}")
    return 0 if res["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
