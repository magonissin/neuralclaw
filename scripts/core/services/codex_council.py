"""NeuralClaw Lean Codex Council (1 Thread / 2 Turns: Architect -> Packer)."""
from __future__ import annotations

import argparse, asyncio, json, os, re, sys
from pathlib import Path
from typing import Any, Dict, Optional, Tuple

BASE_DIR = str(Path(__file__).resolve().parents[3])
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

from openai_codex import AsyncCodex, Sandbox
from scripts.core.codex_worker import build_config, is_auth_error, open_thread, parse_effort, profile_state_path, run_turn, select_model_profile, write_json_atomic

ARCHITECT_PROMPT = (
    "Você é ARCHITECT do NeuralClaw (D:\\neuralclaw, Windows/PowerShell 5.1). "
    "Defina direção macro, decisões, contratos, arquivos exatos, fora de escopo, "
    "riscos reais e estratégia de testes (pytest explícito, UTF-8 sem BOM, sem I/O "
    "bloqueante em asyncio). Leia no máximo 5 arquivos relevantes antes de decidir."
)
PACKER_PROMPT = (
    "Você é EXECUTION PACKER. Converta o plano do turno anterior na mesma thread em "
    "chunks cirúrgicos para o METAL executar. Preencha metal_requests apenas se faltar "
    "fato crítico: ergo, gh, economico, deepwiki, test ou read. Marque needs_user_approval=true "
    "se houver merge, push, deleção, CI, dependência nova, segredos, G01 ou codex_bridge.py."
)

PLAN_SCHEMA: Dict[str, Any] = {
    "type": "object",
    "properties": {
        "direction": {"type": "string"}, "decisions": {"type": "array", "items": {"type": "string"}},
        "contracts": {"type": "array", "items": {"type": "string"}}, "files_to_touch": {"type": "array", "items": {"type": "string"}},
        "out_of_scope": {"type": "array", "items": {"type": "string"}}, "risks": {"type": "array", "items": {"type": "string"}},
        "test_strategy": {"type": "string"}, "needs_user_approval": {"type": "boolean"},
    },
    "required": ["direction", "decisions", "contracts", "files_to_touch", "out_of_scope", "risks", "test_strategy", "needs_user_approval"],
    "additionalProperties": False,
}

EXEC_ORDER_SCHEMA: Dict[str, Any] = {
    "type": "object",
    "properties": {
        "mode": {"type": "string", "enum": ["execute", "plan_only"]}, "needs_user_approval": {"type": "boolean"},
        "metal_requests": {"type": "array", "items": {"type": "object", "properties": {"type": {"type": "string", "enum": ["read", "economico", "ergo", "gh", "deepwiki", "test"]}, "target": {"type": "string"}}, "required": ["type", "target"], "additionalProperties": False}},
        "chunks": {"type": "array", "items": {"type": "object", "properties": {"id": {"type": "string"}, "goal": {"type": "string"}, "target_files": {"type": "array", "items": {"type": "string"}}, "verify_cmd": {"type": "string"}}, "required": ["id", "goal", "target_files", "verify_cmd"], "additionalProperties": False}},
        "risks": {"type": "array", "items": {"type": "string"}},
    },
    "required": ["mode", "needs_user_approval", "metal_requests", "chunks", "risks"],
    "additionalProperties": False,
}

DEFAULT_STATE_FILE = Path(BASE_DIR) / ".tmp" / "council_state.json"


def _resolve_state_file(session: str = "", state_file: Optional[Path] = None) -> Path:
    if state_file is not None:
        return state_file
    if session and session.strip():
        safe = re.sub(r"[^a-zA-Z0-9_-]+", "_", session.strip()).strip("_")
        if not safe:
            raise ValueError("Invalid session name.")
        return profile_state_path(Path(BASE_DIR) / ".tmp" / f"council_session_{safe}.json")
    return profile_state_path(DEFAULT_STATE_FILE)


async def _json_turn(
    thread: Any, role: str, prompt: str, schema: Dict[str, Any], *, cwd: str,
    model: Optional[str], effort: Optional[str], timeout_sec: int, resumed: bool, fallback: Optional[str] = None,
) -> Tuple[Dict[str, Any], Dict[str, Any]]:
    res = await run_turn(thread, prompt, cwd=cwd, sandbox=Sandbox.read_only, model=model, effort=effort, output_schema=schema, timeout_sec=timeout_sec)
    if not res["success"]:
        raise RuntimeError(res["error"] or f"{role} turn failed")
    raw = res.get("final_response") or ""
    try:
        parsed = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise ValueError(f"{role} json_parse_error: {raw[:300]}") from exc
    pe = parse_effort(effort)
    meta: Dict[str, Any] = {"thread_id": res.get("thread_id"), "resumed": resumed, "effort": pe.value if pe else None, "duration_ms": res.get("duration_ms"), "usage": res.get("usage")}
    if fallback is not None:
        meta["resume_fallback"] = fallback
    return parsed, meta


async def run_council(
    mission: str, *, cwd: str = r"D:\neuralclaw", context: str = "", deepwiki: bool = False,
    model: Optional[str] = None, architect_effort: Optional[str] = None, packer_effort: str = "low",
    timeout_sec: int = 120, state_file: Optional[Path] = None, session: str = "", reset: bool = False,
) -> Dict[str, Any]:
    if not mission or not mission.strip():
        return {"success": False, "failed_role": "architect", "auth_expired": False, "error": "Empty mission rejected."}
    resolved = str(Path(cwd).resolve())
    if not os.path.isdir(resolved):
        return {"success": False, "failed_role": "architect", "auth_expired": False, "error": f"Working directory does not exist: {resolved}"}
    try:
        target_state = _resolve_state_file(session, state_file)
    except ValueError as exc:
        return {"success": False, "failed_role": "architect", "auth_expired": False, "error": str(exc)}

    prev_tid, prev_turns = None, 0
    if session.strip() and not reset and target_state.is_file():
        try:
            prev = json.loads(await asyncio.to_thread(target_state.read_text, encoding="utf-8"))
            if prev.get("session") != session.strip() or Path(prev["cwd"]) != Path(resolved):
                raise ValueError("Session name or workspace mismatch")
            prev_tid, prev_turns = prev.get("thread_id") or (prev.get("threads") or {}).get("eng"), int(prev.get("turns", 0))
        except (OSError, KeyError, ValueError, TypeError, AttributeError) as exc:
            return {"success": False, "failed_role": "architect", "error": f"Invalid session: {exc}"}

    role, telemetry = "architect", {}
    sel_model, sel_arch_effort, route_reason = select_model_profile("architect", text=mission, model=model, effort=architect_effort)
    overrides = ('mcp_servers.deepwiki.url="https://mcp.deepwiki.com/mcp"',) if deepwiki else ()
    try:
        arch_prompt = mission.strip() + (f"\n\nContexto adicional:\n{context.strip()}" if context and context.strip() else "")
        async with AsyncCodex(build_config(resolved, config_overrides=overrides)) as codex:
            thread, resumed, fallback = await open_thread(codex, cwd=resolved, model=sel_model, ephemeral=not bool(session.strip()), resume_thread_id=prev_tid, developer_instructions=ARCHITECT_PROMPT)
            plan, telemetry["architect"] = await _json_turn(thread, "architect", arch_prompt, PLAN_SCHEMA, cwd=resolved, model=sel_model, effort=sel_arch_effort, timeout_sec=timeout_sec, resumed=resumed, fallback=fallback)
            role = "packer"
            packer_prompt = f"{PACKER_PROMPT}\n\n" + json.dumps({"mission": mission.strip(), "plan": plan}, ensure_ascii=False)
            order, telemetry["packer"] = await _json_turn(thread, "packer", packer_prompt, EXEC_ORDER_SCHEMA, cwd=resolved, model=sel_model, effort=packer_effort, timeout_sec=timeout_sec, resumed=True)

        if plan.get("needs_user_approval"):
            order["needs_user_approval"] = True
        tid, turns = getattr(thread, "id", None), prev_turns + 1
        await asyncio.to_thread(write_json_atomic, target_state, {
            "session": session.strip() or None, "turns": turns, "mission": mission.strip(),
            "cwd": resolved, "thread_id": tid, "plan": plan,
        })
        out: Dict[str, Any] = {
            "success": True, "session": session.strip() or None, "session_turns": turns, "thread_id": tid,
            "model_profile": {"model": sel_model or "default", "architect_effort": sel_arch_effort, "packer_effort": packer_effort, "reason": route_reason},
            "plan": plan, "exec_order": order, "telemetry": telemetry, "state_file": str(target_state),
        }
        if session.strip() and turns >= 8:
            out["session_warning"] = "Sessão com 8+ rodadas; considere --reset para manter custo baixo."
        return out
    except asyncio.TimeoutError:
        return {"success": False, "failed_role": role, "auth_expired": False, "error": f"{role} timeout after {timeout_sec}s"}
    except Exception as exc:
        err = str(exc)
        return {"success": False, "failed_role": role, "auth_expired": is_auth_error(err), "error": err}


async def resume_packer(
    evidence: str, *, state_file: Optional[Path] = None, cwd: Optional[str] = None, deepwiki: bool = False,
    model: Optional[str] = None, packer_effort: str = "low", timeout_sec: int = 120, session: str = "",
) -> Dict[str, Any]:
    try:
        target_state = _resolve_state_file(session, state_file)
    except ValueError as exc:
        return {"success": False, "failed_role": "packer", "auth_expired": False, "error": str(exc)}
    if not target_state.is_file():
        return {"success": False, "failed_role": "packer", "auth_expired": False, "error": f"State file not found: {target_state}"}
    try:
        state = json.loads(await asyncio.to_thread(target_state.read_text, encoding="utf-8"))
        resolved = str(Path(cwd or state["cwd"]).resolve())
        if (session.strip() and state.get("session") != session.strip()) or Path(state["cwd"]) != Path(resolved):
            raise ValueError("Session name or workspace mismatch")
        plan = state.get("plan") or {"eng": state.get("eng"), "arch": state.get("arch")}
        payload = {"mission": state["mission"], "plan": plan, "metal_evidence": evidence}
        tid = state.get("thread_id") or (state.get("threads") or {}).get("packer")
    except Exception as exc:
        return {"success": False, "failed_role": "packer", "auth_expired": False, "error": f"Invalid state file: {exc}"}

    note = f"{PACKER_PROMPT}\nEvidências finais anexadas. NÃO peça novos metal_requests (retorne metal_requests: []). Feche a ordem ou marque mode='plan_only' e needs_user_approval=true."
    overrides = ('mcp_servers.deepwiki.url="https://mcp.deepwiki.com/mcp"',) if deepwiki else ()
    try:
        async with AsyncCodex(build_config(resolved, config_overrides=overrides)) as codex:
            thread, resumed, fallback = await open_thread(codex, cwd=resolved, model=model, ephemeral=False, resume_thread_id=tid, developer_instructions=note)
            order, meta = await _json_turn(thread, "packer", json.dumps(payload, ensure_ascii=False), EXEC_ORDER_SCHEMA, cwd=resolved, model=model, effort=packer_effort, timeout_sec=timeout_sec, resumed=resumed, fallback=fallback)
        if plan.get("needs_user_approval"):
            order["needs_user_approval"] = True
        return {"success": True, "resumed_packer": resumed, "thread_id": getattr(thread, "id", None), "plan": plan, "exec_order": order, "telemetry": {"packer": meta}}
    except asyncio.TimeoutError:
        return {"success": False, "failed_role": "packer", "auth_expired": False, "error": f"packer timeout after {timeout_sec}s"}
    except Exception as exc:
        err = str(exc)
        return {"success": False, "failed_role": "packer", "auth_expired": is_auth_error(err), "error": err}


def main() -> int:
    ap = argparse.ArgumentParser(description="Run 1-thread Codex Council (read-only).")
    ap.add_argument("mission", nargs="?", default=""); ap.add_argument("--cwd", default=r"D:\neuralclaw")
    ap.add_argument("--context", default=""); ap.add_argument("--deepwiki", action="store_true")
    ap.add_argument("--session", default=""); ap.add_argument("--reset", action="store_true")
    ap.add_argument("--resume-packer", action="store_true"); ap.add_argument("--evidence-file", default="")
    ap.add_argument("--state-file", default=""); ap.add_argument("--model", default=None)
    ap.add_argument("--home", default=None)
    ap.add_argument("--effort", default=None); ap.add_argument("--packer-effort", default="low")
    ap.add_argument("--timeout", type=int, default=120); ap.add_argument("--json", action="store_true")
    args = ap.parse_args()
    if args.home:
        os.environ["CODEX_HOME"] = str(Path(args.home).expanduser().resolve())

    state_path = Path(args.state_file) if args.state_file else None
    if args.resume_packer:
        ev = Path(args.evidence_file).read_text(encoding="utf-8", errors="replace") if args.evidence_file else ""
        res = asyncio.run(resume_packer(ev, state_file=state_path, cwd=args.cwd if args.cwd != r"D:\neuralclaw" else None, deepwiki=args.deepwiki, model=args.model, packer_effort=args.packer_effort, timeout_sec=args.timeout, session=args.session))
    else:
        res = asyncio.run(run_council(args.mission, cwd=args.cwd, context=args.context, deepwiki=args.deepwiki, model=args.model, architect_effort=args.effort, packer_effort=args.packer_effort, timeout_sec=args.timeout, state_file=state_path, session=args.session, reset=args.reset))
    if args.json:
        print(json.dumps(res, ensure_ascii=False, indent=2))
    elif res.get("success"):
        o = res["exec_order"]
        print(f"[OK] mode={o['mode']} chunks={len(o['chunks'])} requests={len(o['metal_requests'])}")
    else:
        print(f"[ERRO] ({res.get('failed_role')}): {res.get('error')}", file=sys.stderr)
    return 0 if res.get("success") else 1


if __name__ == "__main__":
    raise SystemExit(main())
