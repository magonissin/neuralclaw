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


def test_hardening_no_retry_no_resumed_fallback_home_isolation_and_persist_guard(tmp_path: Path, monkeypatch) -> None:
    import scripts.core.services.codex_bridge as cb
    threads_file = tmp_path / "threads.json"
    monkeypatch.delenv("CODEX_HOME", raising=False)
    cb.bind_thread("conv-1", "t-legacy", threads_file)
    assert cb.get_bound_thread("conv-1", threads_file) == "t-legacy"

    home1, home2 = tmp_path / "home1", tmp_path / "home2"
    monkeypatch.setenv("CODEX_HOME", str(home1))
    cb.bind_thread("conv-1", "t-h1", threads_file)
    monkeypatch.setenv("CODEX_HOME", str(home2))
    cb.bind_thread("conv-1", "t-h2", threads_file)

    assert cb.get_bound_thread("conv-1", threads_file) == "t-h2"
    monkeypatch.setenv("CODEX_HOME", str(home1))
    assert cb.get_bound_thread("conv-1", threads_file) == "t-h1"
    assert cb.clear_bound_thread("conv-1", threads_file) is True
    assert cb.get_bound_thread("conv-1", threads_file) is None
    monkeypatch.setenv("CODEX_HOME", str(home2))
    assert cb.get_bound_thread("conv-1", threads_file) == "t-h2"
    monkeypatch.delenv("CODEX_HOME", raising=False)
    assert cb.get_bound_thread("conv-1", threads_file) == "t-legacy"

    # 1) No retry on transient error in bridge (max_attempts=1) & no resumed fallback
    calls = {"run": 0, "start": 0}

    class _FailThread:
        id = "t-h2"

        async def run(self, *args, **kwargs):
            calls["run"] += 1
            raise TimeoutError("transient timeout")

    class _CodexNoFallback:
        def __init__(self, *args, **kwargs):
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            return False

        async def thread_resume(self, *args, **kwargs):
            return _FailThread()

        async def thread_start(self, *args, **kwargs):
            calls["start"] += 1
            return _FailThread()

    monkeypatch.setenv("CODEX_HOME", str(home2))
    monkeypatch.setattr(cb, "AsyncCodex", _CodexNoFallback)
    res_fail = asyncio.run(cb.dispatch_order("conv-1", "check", cwd=str(tmp_path), max_turns=0, threads_file=threads_file))
    assert res_fail["success"] is False
    assert res_fail["attempts"] == 0
    assert calls == {"run": 1, "start": 0}

    # 2) Persistence failure after successful turn preserves response
    class _OkThread:
        id = "t-ok"

        async def run(self, *args, **kwargs):
            return SimpleNamespace(error=None, status="completed", final_response="ok-resp", duration_ms=10, usage=None)

    class _CodexOk(_CodexNoFallback):
        async def thread_resume(self, *args, **kwargs):
            raise RuntimeError("not found")

        async def thread_start(self, *args, **kwargs):
            return _OkThread()

    monkeypatch.setattr(cb, "AsyncCodex", _CodexOk)
    monkeypatch.setattr(cb, "bind_thread", lambda *a, **kw: (_ for _ in ()).throw(OSError("disk full")))
    res_ok = asyncio.run(cb.dispatch_order("conv-2", "check", cwd=str(tmp_path), max_turns=0, threads_file=threads_file))
    assert res_ok["success"] is True
    assert res_ok["final_response"] == "ok-resp"
    assert res_ok["attempts"] == 1
    assert "disk full" in res_ok["persistence_warning"]


def test_legacy_only_inherited_by_default_profile(tmp_path, monkeypatch):
    from pathlib import Path

    cb = codex_bridge
    legacy = tmp_path / "threads.json"
    legacy.write_text('{"shared":"old","second":"kept"}', encoding="utf-8")
    original = legacy.read_bytes()
    monkeypatch.setenv("CODEX_HOME", str(tmp_path / "other"))
    assert cb.get_bound_thread("shared", legacy) is None
    cb.bind_thread("shared", "other", legacy)
    monkeypatch.setenv("CODEX_HOME", str(Path.home() / ".codex"))
    assert cb.get_bound_thread("shared", legacy) == "old"
    assert cb.clear_bound_thread("shared", legacy)
    monkeypatch.delenv("CODEX_HOME")
    assert cb._load_map(legacy) == {"second": "kept"}
    assert legacy.read_bytes() == original


def test_concurrent_bind_preserves_other_ids(tmp_path):
    from concurrent.futures import ThreadPoolExecutor

    target = tmp_path / "threads.json"
    with ThreadPoolExecutor(max_workers=3) as workers:
        tasks = [workers.submit(codex_bridge.bind_thread, str(i), str(i), target) for i in range(8)]
        for task in tasks:
            task.result()
    assert codex_bridge._load_map(target) == {str(i): str(i) for i in range(8)}


def test_corrupt_map_is_not_replaced(tmp_path):
    import pytest

    target = tmp_path / "threads.json"
    scoped = codex_bridge._scoped_threads_file(target)
    scoped.write_text("{", encoding="utf-8")
    with pytest.raises(json.JSONDecodeError):
        codex_bridge.bind_thread("one", "two", target)
    assert scoped.read_bytes() == b"{"
