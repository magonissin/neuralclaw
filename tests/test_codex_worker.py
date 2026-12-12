"""Unit tests for scripts.core.codex_worker (Dynamic Triad)."""
from __future__ import annotations

import asyncio
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

import pytest
from openai_codex import ServerBusyError
from openai_codex.api import ReasoningEffort

from scripts.core import codex_worker


class _FakeThread:
    def __init__(self, thread_id: str, results: list) -> None:
        self.id = thread_id
        self._results = list(results)
        self.calls: list[tuple[object, dict]] = []

    async def run(self, prompt_input, **kwargs):
        self.calls.append((prompt_input, kwargs))
        item = self._results.pop(0)
        if isinstance(item, Exception):
            raise item
        return item


class _FakeAsyncCodex:
    def __init__(
        self, thread: _FakeThread, *, account_resp=None, account_exc=None, resume_exc=None
    ) -> None:
        self._thread = thread
        self._account_resp = account_resp
        self._account_exc = account_exc
        self._resume_exc = resume_exc
        self.start_kwargs: dict = {}

    async def __aenter__(self):
        return self

    async def __aexit__(self, exc_type, exc, tb):
        return False

    async def account(self):
        if self._account_exc is not None:
            raise self._account_exc
        return self._account_resp

    async def thread_start(self, **kwargs):
        self.start_kwargs = kwargs
        return self._thread

    async def thread_resume(self, thread_id: str, **kwargs):
        if self._resume_exc is not None:
            raise self._resume_exc
        return self._thread


def test_happy_path_health_open_thread_and_run_turn(tmp_path):
    """Happy Path: health PASS, single-turn context prompt, effort, and ephemeral thread."""
    res_obj = SimpleNamespace(status="completed", error=None, final_response="OK_200", duration_ms=30, usage={"total_tokens": 10})
    fake_thread = _FakeThread("thr-1", [res_obj])
    acc = SimpleNamespace(account=SimpleNamespace(type="chatgpt", plan_type="team"), requires_openai_auth=False)
    fake_codex = _FakeAsyncCodex(fake_thread, account_resp=acc)

    with patch("scripts.core.codex_worker.AsyncCodex", return_value=fake_codex):
        hc = asyncio.run(codex_worker.health_check(str(tmp_path)))
        thread, resumed, fb = asyncio.run(codex_worker.open_thread(fake_codex, cwd=str(tmp_path), ephemeral=True))
        turn = asyncio.run(
            codex_worker.run_turn(
                thread,
                codex_worker.format_context_prompt("Check code", "Local ctx"),
                cwd=str(tmp_path),
                effort="low",
            )
        )

    assert hc["status"] == "PASS" and hc["plan_type"] == "team" and hc["auth_expired"] is False
    assert resumed is False and fb is None and fake_codex.start_kwargs["ephemeral"] is True
    assert turn["success"] is True and turn["final_response"] == "OK_200"
    assert "<context>\nLocal ctx\n</context>" in str(fake_thread.calls[0][0])
    assert fake_thread.calls[0][1]["effort"] == ReasoningEffort.low


def test_degraded_path_logged_out_account_none_fallback_and_retry(tmp_path):
    """Degraded Path: account=None fails health_check, expired resume falls back, retryable error retries."""
    logged_out_resp = SimpleNamespace(account=None, requires_openai_auth=True, user_id=None)
    fake_thread = _FakeThread("thr-retry", [ServerBusyError(-32001, "busy"), SimpleNamespace(status="completed", error=None, final_response="RECOVERED", duration_ms=10, usage=None)])
    fake_codex = _FakeAsyncCodex(fake_thread, account_resp=logged_out_resp, resume_exc=RuntimeError("thread not found"))

    with (
        patch("scripts.core.codex_worker.AsyncCodex", return_value=fake_codex),
        patch("scripts.core.codex_worker.asyncio.sleep", new_callable=AsyncMock) as mock_sleep,
    ):
        hc = asyncio.run(codex_worker.health_check(str(tmp_path)))
        thread, resumed, fb = asyncio.run(codex_worker.open_thread(fake_codex, cwd=str(tmp_path), resume_thread_id="old-tid"))
        turn = asyncio.run(codex_worker.run_turn(thread, "Run", cwd=str(tmp_path)))

    assert hc["status"] == "FAIL" and hc["auth_expired"] is True
    assert resumed is False and "thread not found" in fb
    assert turn["success"] is True and turn["final_response"] == "RECOVERED"
    assert mock_sleep.await_count == 1


def test_failure_path_revoked_auth_propagates(tmp_path):
    """Failure Path: revoked refresh token sets auth_expired=True and aborts open_thread."""
    revoked = "Your access token could not be refreshed because your refresh token was revoked."
    fail_turn = SimpleNamespace(status="failed", error=revoked, final_response=None, duration_ms=5, usage=None)
    fake_thread = _FakeThread("thr-auth", [fail_turn])
    fake_codex = _FakeAsyncCodex(fake_thread, account_exc=RuntimeError(revoked), resume_exc=RuntimeError(revoked))

    with patch("scripts.core.codex_worker.AsyncCodex", return_value=fake_codex):
        hc = asyncio.run(codex_worker.health_check(str(tmp_path)))
        turn = asyncio.run(codex_worker.run_turn(fake_thread, "Hi", cwd=str(tmp_path)))
        with pytest.raises(RuntimeError):
            asyncio.run(codex_worker.open_thread(fake_codex, cwd=str(tmp_path), resume_thread_id="tid-1"))

    assert hc["status"] == "FAIL" and hc["auth_expired"] is True
    assert turn["success"] is False and turn["auth_expired"] is True


def test_select_model_profile_tiers_no_false_positives_and_override():
    """Deterministic router: light tasks -> astra/low, PT-BR safe, high risk/large diff -> high, manual wins."""
    assert codex_worker.select_model_profile("bridge", text="Resumo curto") == ("gpt-6.2-astra", "low", "light_task")
    assert codex_worker.select_model_profile("review", text="short diff", files=["a.py"]) == ("gpt-6.2-astra", "low", "light_task")

    assert codex_worker.select_model_profile("bridge", text="funciona eficiente total_tokens traceback") == ("gpt-6.2-astra", "low", "light_task")
    assert codex_worker.select_model_profile("architect", text="funciona eficiente total_tokens traceback") == (None, "medium", "standard")

    assert codex_worker.select_model_profile("architect", text="Refatorar fluxo oauth e secret") == (None, "high", "high_risk")
    assert codex_worker.select_model_profile("review", text="ok", files=["scripts/core/worktree_manager.py"]) == (None, "high", "high_risk")
    assert codex_worker.select_model_profile("review", text="ok", files=[f"f{i}.py" for i in range(12)]) == (None, "high", "large_diff")

    assert codex_worker.select_model_profile("architect", text="oauth secret", model="gpt-6.2-sol", effort="low") == ("gpt-6.2-sol", "low", "manual")
    assert codex_worker.select_model_profile("bridge", text="Resumo curto", effort="medium") == (None, "medium", "manual")
