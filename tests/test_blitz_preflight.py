"""Independent verification tests for scripts.verification.blitz_preflight."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path
from unittest.mock import patch

import pytest


SCRIPT_REL = Path("scripts/verification/blitz_preflight.py")


def _init_clean_repo(repo: Path, with_verify_gate: bool = True) -> None:
    subprocess.run(["git", "init"], cwd=repo, check=True, capture_output=True, text=True)
    subprocess.run(
        ["git", "config", "user.email", "test@example.com"],
        cwd=repo,
        check=True,
        capture_output=True,
        text=True,
    )
    subprocess.run(
        ["git", "config", "user.name", "Test User"],
        cwd=repo,
        check=True,
        capture_output=True,
        text=True,
    )
    if with_verify_gate:
        vg = repo / "scripts" / "verification" / "verify_gate.py"
        vg.parent.mkdir(parents=True, exist_ok=True)
        vg.write_text("# stub verify_gate\n", encoding="utf-8")
    else:
        (repo / "README.md").write_text("init\n", encoding="utf-8")
    subprocess.run(["git", "add", "."], cwd=repo, check=True, capture_output=True, text=True)
    subprocess.run(
        ["git", "commit", "-m", "init"],
        cwd=repo,
        check=True,
        capture_output=True,
        text=True,
    )


def _run_cli(repo_root: Path, *args: str) -> tuple[int, dict]:
    script_path = repo_root / SCRIPT_REL
    proc = subprocess.run(
        [sys.executable, str(script_path), *args],
        cwd=repo_root,
        capture_output=True,
        text=True,
        timeout=30,
    )
    payload = json.loads(proc.stdout)
    return proc.returncode, payload


def _assert_contract(code: int, payload: dict) -> None:
    assert isinstance(payload.get("go"), bool)
    assert isinstance(payload.get("blocking_reasons"), list)
    checks = payload.get("checks")
    assert isinstance(checks, dict)
    for key in ("git_clean", "index_lock", "ram_gb", "worktree_dir", "verify_gate"):
        assert key in checks
        assert isinstance(checks[key], dict)
    if payload["go"]:
        assert code == 0
        assert payload["blocking_reasons"] == []
    else:
        assert code == 1
        assert len(payload["blocking_reasons"]) >= 1


def test_happy_path_all_checks_ok(tmp_path: Path) -> None:
    repo = tmp_path / "repo"
    repo.mkdir()
    _init_clean_repo(repo, with_verify_gate=True)
    wt_dir = tmp_path / "worktrees"
    wt_dir.mkdir()

    code, payload = _run_cli(
        Path.cwd(),
        "--cwd",
        str(repo),
        "--min-ram-gb",
        "0.0",
        "--worktree-dir",
        str(wt_dir),
        "--json",
    )
    _assert_contract(code, payload)
    assert payload["go"] is True


def test_edge_worktree_dir_nonexistent_but_creatable(tmp_path: Path) -> None:
    repo = tmp_path / "repo"
    repo.mkdir()
    _init_clean_repo(repo, with_verify_gate=True)
    wt_dir = tmp_path / "new_worktrees" / "nested"

    code, payload = _run_cli(
        Path.cwd(),
        "--cwd",
        str(repo),
        "--min-ram-gb",
        "0.0",
        "--worktree-dir",
        str(wt_dir),
        "--json",
    )
    _assert_contract(code, payload)
    assert payload["go"] is True


def test_edge_ram_exactly_at_minimum(tmp_path: Path) -> None:
    from scripts.verification import blitz_preflight as bp

    repo = tmp_path / "repo"
    repo.mkdir()
    _init_clean_repo(repo, with_verify_gate=True)
    wt_dir = tmp_path / "worktrees"
    wt_dir.mkdir()

    # Probe actual reported RAM first, then pass exact value as --min-ram-gb
    _, probe = _run_cli(
        Path.cwd(),
        "--cwd",
        str(repo),
        "--min-ram-gb",
        "0.0",
        "--worktree-dir",
        str(wt_dir),
        "--json",
    )
    ram_info = probe["checks"]["ram_gb"]
    free_gb = ram_info.get("free_gb") or ram_info.get("available_gb")
    if free_gb is None:
        pytest.skip("ram_gb check did not expose free_gb/available_gb")

    code, payload = _run_cli(
        Path.cwd(),
        "--cwd",
        str(repo),
        "--min-ram-gb",
        str(free_gb),
        "--worktree-dir",
        str(wt_dir),
        "--json",
    )
    _assert_contract(code, payload)
    assert payload["go"] is True
    assert hasattr(bp, "main")


def test_failure_dirty_repo_holds(tmp_path: Path) -> None:
    repo = tmp_path / "repo"
    repo.mkdir()
    _init_clean_repo(repo, with_verify_gate=True)
    (repo / "dirty.txt").write_text("untracked\n", encoding="utf-8")
    wt_dir = tmp_path / "worktrees"
    wt_dir.mkdir()

    code, payload = _run_cli(
        Path.cwd(),
        "--cwd",
        str(repo),
        "--min-ram-gb",
        "0.0",
        "--worktree-dir",
        str(wt_dir),
        "--json",
    )
    _assert_contract(code, payload)
    assert payload["go"] is False


def test_failure_index_lock_present_holds(tmp_path: Path) -> None:
    repo = tmp_path / "repo"
    repo.mkdir()
    _init_clean_repo(repo, with_verify_gate=True)
    (repo / ".git" / "index.lock").write_text("locked\n", encoding="utf-8")
    wt_dir = tmp_path / "worktrees"
    wt_dir.mkdir()

    code, payload = _run_cli(
        Path.cwd(),
        "--cwd",
        str(repo),
        "--min-ram-gb",
        "0.0",
        "--worktree-dir",
        str(wt_dir),
        "--json",
    )
    _assert_contract(code, payload)
    assert payload["go"] is False


def test_failure_ram_below_minimum_holds(tmp_path: Path) -> None:
    repo = tmp_path / "repo"
    repo.mkdir()
    _init_clean_repo(repo, with_verify_gate=True)
    wt_dir = tmp_path / "worktrees"
    wt_dir.mkdir()

    code, payload = _run_cli(
        Path.cwd(),
        "--cwd",
        str(repo),
        "--min-ram-gb",
        "999999.0",
        "--worktree-dir",
        str(wt_dir),
        "--json",
    )
    _assert_contract(code, payload)
    assert payload["go"] is False


def test_failure_verify_gate_missing_holds(tmp_path: Path) -> None:
    repo = tmp_path / "repo"
    repo.mkdir()
    _init_clean_repo(repo, with_verify_gate=False)
    wt_dir = tmp_path / "worktrees"
    wt_dir.mkdir()

    code, payload = _run_cli(
        Path.cwd(),
        "--cwd",
        str(repo),
        "--min-ram-gb",
        "0.0",
        "--worktree-dir",
        str(wt_dir),
        "--json",
    )
    _assert_contract(code, payload)
    assert payload["go"] is False


def test_failure_git_timeout_inconclusive_holds(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    from scripts.verification import blitz_preflight as bp

    repo = tmp_path / "repo"
    repo.mkdir()
    _init_clean_repo(repo, with_verify_gate=True)
    wt_dir = tmp_path / "worktrees"
    wt_dir.mkdir()

    with patch(
        "scripts.verification.blitz_preflight.subprocess.run",
        side_effect=subprocess.TimeoutExpired(cmd=["git", "status"], timeout=5),
    ):
        rc = bp.main(
            [
                "--cwd",
                str(repo),
                "--min-ram-gb",
                "0.0",
                "--worktree-dir",
                str(wt_dir),
                "--json",
            ]
        )

    out = capsys.readouterr().out
    payload = json.loads(out)
    _assert_contract(rc, payload)
    assert payload["go"] is False
