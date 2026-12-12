"""
Unit tests for scripts.tools.ergo_client (Dynamic Triad).
"""

from __future__ import annotations

from unittest.mock import patch

from scripts.tools.ergo_client import ask_ergo


def test_happy_path_numes(monkeypatch):
    """Happy Path: routes directly to Numes when LiteLLM is skipped."""
    monkeypatch.setenv("NUMES_API_KEY", "test-numes")
    monkeypatch.setenv("COARENA_API_KEY", "test-coarena")

    with (
        patch("scripts.tools.ergo_client._load_env"),
        patch("scripts.tools.ergo_client._post_ergo", return_value="ERGO_OK") as mock_post,
    ):
        res = ask_ergo("Ping", use_litellm=False)

    assert res["success"] is True
    assert res["provider"] == "numes"
    assert res["content"] == "ERGO_OK"
    assert res["errors"] == []
    assert mock_post.call_count == 1


def test_degraded_path_failover_numes_to_coarena(monkeypatch):
    """Degraded Path: fails over cleanly from Numes to Coarena on error."""
    monkeypatch.setenv("NUMES_API_KEY", "test-numes")
    monkeypatch.setenv("COARENA_API_KEY", "test-coarena")

    with (
        patch("scripts.tools.ergo_client._load_env"),
        patch(
            "scripts.tools.ergo_client._post_ergo",
            side_effect=[TimeoutError("numes timeout"), "COARENA_OK"],
        ) as mock_post,
    ):
        res = ask_ergo("Ping", use_litellm=False)

    assert res["success"] is True
    assert res["provider"] == "coarena"
    assert res["content"] == "COARENA_OK"
    assert len(res["errors"]) == 1
    assert "numes" in res["errors"][0]
    assert mock_post.call_count == 2


def test_failure_path_empty_and_all_down(monkeypatch):
    """Failure Path: rejects empty prompt and surfaces all provider errors."""
    empty_res = ask_ergo("   ")
    assert empty_res["success"] is False

    monkeypatch.setenv("NUMES_API_KEY", "test-numes")
    monkeypatch.setenv("COARENA_API_KEY", "test-coarena")

    with (
        patch("scripts.tools.ergo_client._load_env"),
        patch(
            "scripts.tools.ergo_client._post_ergo",
            side_effect=[RuntimeError("numes 500"), OSError("coarena dns")],
        ),
    ):
        res = ask_ergo("Ping", use_litellm=False)

    assert res["success"] is False
    assert res["provider"] is None
    assert len(res["errors"]) == 2


def test_cli_file_flag_and_missing_file(tmp_path, monkeypatch, capsys):
    """CLI --file appends file content to prompt and fails cleanly on missing file."""
    from scripts.tools import ergo_client

    sample = tmp_path / "sample.log"
    sample.write_text("ERR_LINE_42", encoding="utf-8")

    captured: dict[str, str] = {}

    def _fake_ask(prompt: str, **kwargs):
        captured["prompt"] = prompt
        return {"success": True, "provider": "numes", "content": "OK", "latency_ms": 1, "errors": []}

    monkeypatch.setattr(ergo_client, "ask_ergo", _fake_ask)
    monkeypatch.setattr(
        "sys.argv",
        ["ergo_client.py", "Resuma:", "--file", str(sample), "--no-litellm", "--json"],
    )
    assert ergo_client.main() == 0
    assert "ERR_LINE_42" in captured["prompt"]
    assert "sample.log" in captured["prompt"]

    monkeypatch.setattr(
        "sys.argv",
        ["ergo_client.py", "Resuma:", "--file", str(tmp_path / "missing.log")],
    )
    assert ergo_client.main() == 1
    assert "File not found" in capsys.readouterr().err


def test_coarena_official_endpoint_and_model(monkeypatch):
    """CoArena usa endpoint oficial https://coarena.ai/api/v1 e modelo ergo-1-0."""
    monkeypatch.delenv("NUMES_API_KEY", raising=False)
    monkeypatch.setenv("COARENA_API_KEY", "test-coarena")

    seen: dict[str, str] = {}

    def _fake_post(url, api_key, model, system, prompt, max_tokens, timeout):
        seen["url"] = url
        seen["model"] = model
        return "COARENA_OFFICIAL_OK"

    with (
        patch("scripts.tools.ergo_client._load_env"),
        patch("scripts.tools.ergo_client._post_ergo", side_effect=_fake_post),
    ):
        res = ask_ergo("Ping", use_litellm=False)

    assert res["success"] is True
    assert res["provider"] == "coarena"
    assert seen["url"] == "https://coarena.ai/api/v1/chat/completions"
    assert seen["model"] == "ergo-1-0"


def test_hard_wall_clock_deadline_aborts_hung_provider(monkeypatch):
    """Hard wall-clock deadline aborta provider travado sem esperar infinito."""
    import time

    monkeypatch.setenv("NUMES_API_KEY", "test-numes")
    monkeypatch.delenv("COARENA_API_KEY", raising=False)

    def _hung_post(*args, **kwargs):
        time.sleep(5)
        return "NEVER"

    with (
        patch("scripts.tools.ergo_client._load_env"),
        patch("scripts.tools.ergo_client._post_ergo", side_effect=_hung_post),
    ):
        t0 = time.perf_counter()
        res = ask_ergo("Ping", use_litellm=False, deadline_s=0.25)
        elapsed = time.perf_counter() - t0

    assert res["success"] is False
    assert elapsed < 1.5
    assert any("Hard deadline exceeded" in err for err in res["errors"])
