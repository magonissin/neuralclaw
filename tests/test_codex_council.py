"""Unit tests for scripts.core.services.codex_council (Dynamic Triad)."""
from __future__ import annotations

import asyncio
import json
from types import SimpleNamespace
from unittest.mock import patch

from openai_codex.api import ReasoningEffort

from scripts.core.services import codex_council


class _FakeThread:
    def __init__(self, thread_id: str, handler) -> None:
        self.id = thread_id
        self._handler = handler

    async def run(self, prompt: str, **kwargs):
        return await self._handler(prompt, **kwargs)


class _FakeAsyncCodex:
    def __init__(self, responses: list, *, run_calls=None, start_calls=None, resumed_ids=None, fail_resume=None) -> None:
        self._responses = list(responses)
        self._run_calls = run_calls if run_calls is not None else []
        self._start_calls = start_calls if start_calls is not None else []
        self._resumed_ids = resumed_ids if resumed_ids is not None else []
        self._fail_resume = fail_resume
        self._idx = 0

    async def __aenter__(self):
        return self

    async def __aexit__(self, exc_type, exc, tb):
        return False

    def _make_thread(self, tid: str):
        async def _handler(prompt: str, **run_kwargs):
            self._run_calls.append({"prompt": prompt, **run_kwargs})
            item = self._responses.pop(0)
            if isinstance(item, Exception):
                raise item
            return SimpleNamespace(status="completed", error=None, final_response=item, duration_ms=50, usage={"total_tokens": 100})

        return _FakeThread(tid, _handler)

    async def thread_start(self, **kwargs):
        self._start_calls.append(kwargs)
        self._idx += 1
        return self._make_thread(f"thr-{self._idx}")

    async def thread_resume(self, thread_id: str, **kwargs):
        if self._fail_resume is not None:
            raise self._fail_resume
        self._resumed_ids.append(thread_id)
        return self._make_thread(thread_id)


def _plan_payload(needs_approval: bool = False) -> str:
    return json.dumps({
        "direction": "Cache TTL in memory", "decisions": ["Use dict with monotonic TTL"],
        "contracts": ["ask_ergo(..., ttl_sec=0)"], "files_to_touch": ["scripts/tools/ergo_client.py"],
        "out_of_scope": ["Redis"], "risks": ["Stale data"],
        "test_strategy": "pytest tests/test_ergo_client.py -v", "needs_user_approval": needs_approval,
    })


def _packer_payload(needs_approval: bool = False) -> str:
    return json.dumps({
        "mode": "execute", "needs_user_approval": needs_approval, "metal_requests": [],
        "chunks": [{"id": "c1", "goal": "Implement TTL cache", "target_files": ["scripts/tools/ergo_client.py"], "verify_cmd": "python -m pytest tests/test_ergo_client.py -v"}],
        "risks": [],
    })


def test_happy_path_single_thread_two_turns_and_approval_propagation(tmp_path):
    """Happy Path: 1 ephemeral thread runs architect (medium) -> packer (low) and propagates approval."""
    state_file = tmp_path / "council_state.json"
    run_calls, start_calls = [], []
    inst = _FakeAsyncCodex([_plan_payload(needs_approval=True), _packer_payload(needs_approval=False)], run_calls=run_calls, start_calls=start_calls)

    with patch("scripts.core.services.codex_council.AsyncCodex", return_value=inst):
        res = asyncio.run(codex_council.run_council("Add TTL cache", cwd=str(tmp_path), state_file=state_file))

    assert res["success"] is True and len(start_calls) == 1 and start_calls[0]["ephemeral"] is True
    assert len(run_calls) == 2 and run_calls[0]["effort"] == ReasoningEffort.medium and run_calls[1]["effort"] == ReasoningEffort.low
    assert res["exec_order"]["needs_user_approval"] is True and state_file.is_file()


def test_session_persistence_reset_fallback_and_resume_packer(tmp_path, monkeypatch):
    """Session Path: persists/resumes single thread_id, resets, falls back, and resumes packer."""
    monkeypatch.setattr(codex_council, "BASE_DIR", str(tmp_path))

    resumed_1 = []
    with patch("scripts.core.services.codex_council.AsyncCodex", return_value=_FakeAsyncCodex([_plan_payload(), _packer_payload()], resumed_ids=resumed_1)):
        r1 = asyncio.run(codex_council.run_council("M1", cwd=str(tmp_path), session="Sprint API/1"))
    assert r1["success"] is True and r1["session_turns"] == 1 and r1["thread_id"] == "thr-1" and resumed_1 == []

    resumed_2 = []
    with patch("scripts.core.services.codex_council.AsyncCodex", return_value=_FakeAsyncCodex([_plan_payload(), _packer_payload()], resumed_ids=resumed_2)):
        r2 = asyncio.run(codex_council.run_council("M2", cwd=str(tmp_path), session="Sprint API/1"))
    assert r2["success"] is True and r2["session_turns"] == 2 and resumed_2 == ["thr-1"]

    resumed_3 = []
    with patch("scripts.core.services.codex_council.AsyncCodex", return_value=_FakeAsyncCodex([_plan_payload(), _packer_payload()], resumed_ids=resumed_3)):
        r3 = asyncio.run(codex_council.run_council("M3", cwd=str(tmp_path), session="Sprint API/1", reset=True))
    assert r3["success"] is True and r3["session_turns"] == 1 and resumed_3 == []

    with patch("scripts.core.services.codex_council.AsyncCodex", return_value=_FakeAsyncCodex([_plan_payload(), _packer_payload()], fail_resume=RuntimeError("expired"))):
        r4 = asyncio.run(codex_council.run_council("M4", cwd=str(tmp_path), session="Sprint API/1"))
    assert r4["success"] is True and r4["telemetry"]["architect"]["resumed"] is False and "expired" in r4["telemetry"]["architect"]["resume_fallback"]

    packer_calls, packer_resumed = [], []
    with patch("scripts.core.services.codex_council.AsyncCodex", return_value=_FakeAsyncCodex([_packer_payload()], run_calls=packer_calls, resumed_ids=packer_resumed)):
        rp = asyncio.run(codex_council.resume_packer("pytest passed", session="Sprint API/1"))
    assert rp["success"] is True and rp["resumed_packer"] is True and packer_resumed == ["thr-1"] and packer_calls[0]["effort"] == ReasoningEffort.low


def test_profile_isolation_and_explicit_state(tmp_path, monkeypatch):
    monkeypatch.setattr(codex_council, "BASE_DIR", str(tmp_path))
    monkeypatch.setattr(codex_council, "DEFAULT_STATE_FILE", tmp_path / "state.json")
    resolve = codex_council._resolve_state_file
    monkeypatch.setenv("CODEX_HOME", str(tmp_path / "one"))
    default, session = resolve(), resolve("review")
    monkeypatch.setenv("CODEX_HOME", str(tmp_path / "two"))
    assert default != resolve() and session != resolve("review")
    assert resolve("review", tmp_path / "manual.json") == tmp_path / "manual.json"


def test_failure_path_invalid_json_timeout_and_revoked_auth(tmp_path):
    """Failure Path: invalid JSON, timeout, and revoked auth fail explicitly."""
    state_file = tmp_path / "council_state.json"

    with patch("scripts.core.services.codex_council.AsyncCodex", return_value=_FakeAsyncCodex(["{broken-json"])):
        bad_json = asyncio.run(codex_council.run_council("Mission", cwd=str(tmp_path), state_file=state_file))
    assert bad_json["success"] is False and bad_json["failed_role"] == "architect" and "json_parse_error" in bad_json["error"]

    with patch("scripts.core.services.codex_council.AsyncCodex", return_value=_FakeAsyncCodex([asyncio.TimeoutError()])):
        timed_out = asyncio.run(codex_council.run_council("Mission", cwd=str(tmp_path), state_file=state_file))
    assert timed_out["success"] is False and timed_out["failed_role"] == "architect" and "timeout" in timed_out["error"]

    with patch("scripts.core.services.codex_council.AsyncCodex", return_value=_FakeAsyncCodex([RuntimeError("refresh token was revoked")])):
        auth_fail = asyncio.run(codex_council.run_council("Mission", cwd=str(tmp_path), state_file=state_file))
    assert auth_fail["success"] is False and auth_fail["auth_expired"] is True
