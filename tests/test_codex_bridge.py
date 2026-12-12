"""Unit tests for scripts.core.services.codex_bridge (Dynamic Triad)."""
from __future__ import annotations

import asyncio
import json
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

from scripts.core.services import codex_bridge


def _write_real_transcript(brain_dir, conv_id: str) -> None:
    log_dir = brain_dir / conv_id / ".system_generated" / "logs"
    log_dir.mkdir(parents=True, exist_ok=True)
    lines = [
        {"source": "USER_EXPLICIT", "type": "USER_INPUT", "content": "Analise o modulo ergo_client."},
        {"source": "MODEL", "type": "PLANNER_RESPONSE", "thinking": "internal"},
        {"source": "MODEL", "type": "GENERIC", "content": "RAW_TOOL_DUMP_SHOULD_NOT_LEAK"},
        {"source": "MODEL", "type": "PLANNER_RESPONSE", "content": "Ergo 1.0 validado via Numes."},
    ]
    with (log_dir / "transcript.jsonl").open("w", encoding="utf-8") as f:
        for item in lines:
            f.write(json.dumps(item) + "\n")


class _FakeCodexCtx:
    async def __aenter__(self):
        return object()

    async def __aexit__(self, exc_type, exc, tb):
        return False


def test_happy_path_real_transcript_bind_resume_and_native_login(tmp_path):
    """Happy Path: parses real transcript, ignores GENERIC, binds/resumes, and runs native login."""
    conv_id = "conv-happy-1"
    _write_real_transcript(tmp_path, conv_id)
    threads_file = tmp_path / "codex_threads.json"
    prompts: list[str] = []

    async def fake_open(codex, **kwargs):
        resumed = bool(kwargs.get("resume_thread_id"))
        return SimpleNamespace(id="thr-1"), resumed, None

    async def fake_run(thread, prompt, **kwargs):
        prompts.append(prompt)
        return {"success": True, "thread_id": "thr-1", "final_response": "OK", "duration_ms": 10, "usage": None, "auth_expired": False, "error": None}

    with (
        patch("scripts.core.services.codex_bridge.AsyncCodex", return_value=_FakeCodexCtx()),
        patch("scripts.core.services.codex_bridge.open_thread", side_effect=fake_open),
        patch("scripts.core.services.codex_bridge.run_turn", side_effect=fake_run),
    ):
        r1 = asyncio.run(codex_bridge.dispatch_order(conv_id, "Ordem 1", cwd=str(tmp_path), brain_dir=tmp_path, threads_file=threads_file))
        r2 = asyncio.run(codex_bridge.dispatch_order(conv_id, "Ordem 2", cwd=str(tmp_path), brain_dir=tmp_path, threads_file=threads_file))

    assert r1["success"] is True and r1["context_injected"] is True and r1["resumed"] is False
    assert "[USER] Analise o modulo ergo_client." in prompts[0]
    assert "[MODEL] Ergo 1.0 validado via Numes." in prompts[0]
    assert "RAW_TOOL_DUMP_SHOULD_NOT_LEAK" not in prompts[0]
    assert r2["success"] is True and r2["resumed"] is True and r2["context_injected"] is False
    assert prompts[1] == "Ordem 2"
    assert codex_bridge.get_bound_thread(conv_id, threads_file) == "thr-1"

    with (
        patch("scripts.core.services.codex_bridge.resolve_codex_bin", return_value="codex.exe"),
        patch("scripts.core.services.codex_bridge.subprocess.run", side_effect=[MagicMock(returncode=0), MagicMock(returncode=0)]) as mock_sub,
        patch("scripts.core.services.codex_bridge.health_check", new=AsyncMock(return_value={"status": "PASS", "auth_mode": "chatgpt", "plan_type": "team"})),
    ):
        login_res = codex_bridge.run_native_login(str(tmp_path))

    assert login_res["logged_in"] is True
    assert mock_sub.call_args_list[0].args[0] == ["codex.exe", "logout"]
    assert mock_sub.call_args_list[1].args[0] == ["codex.exe", "login"]


def test_degraded_path_missing_transcript_and_resume_fallback(tmp_path):
    """Degraded Path: missing transcript works and expired thread falls back to fresh thread."""
    conv_id = "conv-fb"
    threads_file = tmp_path / "codex_threads.json"
    codex_bridge.bind_thread(conv_id, "thr-old", threads_file)

    async def fake_open(codex, **kwargs):
        return SimpleNamespace(id="thr-new"), False, "thread not found"

    async def fake_run(thread, prompt, **kwargs):
        return {"success": True, "thread_id": "thr-new", "final_response": "RECOVERED", "duration_ms": 5, "usage": None, "auth_expired": False, "error": None}

    with (
        patch("scripts.core.services.codex_bridge.AsyncCodex", return_value=_FakeCodexCtx()),
        patch("scripts.core.services.codex_bridge.open_thread", side_effect=fake_open),
        patch("scripts.core.services.codex_bridge.run_turn", side_effect=fake_run),
    ):
        res = asyncio.run(codex_bridge.dispatch_order(conv_id, "Ordem", cwd=str(tmp_path), brain_dir=tmp_path, threads_file=threads_file))

    assert res["success"] is True and res["resumed"] is False and res["resume_fallback"] == "thread not found"
    assert codex_bridge.get_bound_thread(conv_id, threads_file) == "thr-new"


def test_failure_path_empty_order_missing_cwd_and_auth_error(tmp_path):
    """Failure Path: rejects empty order/missing cwd and propagates auth_expired on resume."""
    empty = asyncio.run(codex_bridge.dispatch_order("c1", "   ", cwd=str(tmp_path), threads_file=tmp_path / "t.json"))
    missing_cwd = asyncio.run(codex_bridge.dispatch_order("c1", "Hi", cwd=str(tmp_path / "nope"), threads_file=tmp_path / "t.json"))
    assert empty["success"] is False and empty["auth_expired"] is False
    assert missing_cwd["success"] is False and missing_cwd["auth_expired"] is False

    threads_file = tmp_path / "codex_threads.json"
    codex_bridge.bind_thread("c-auth", "thr-1", threads_file)
    with (
        patch("scripts.core.services.codex_bridge.AsyncCodex", return_value=_FakeCodexCtx()),
        patch("scripts.core.services.codex_bridge.open_thread", side_effect=RuntimeError("refresh token was revoked")),
    ):
        auth_res = asyncio.run(codex_bridge.dispatch_order("c-auth", "Audit", cwd=str(tmp_path), threads_file=threads_file))
    assert auth_res["success"] is False and auth_res["auth_expired"] is True
