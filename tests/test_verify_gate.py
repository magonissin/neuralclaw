"""Unit tests for scripts.verification.verify_gate and WorktreeManager.stage_branches (Dynamic Triad)."""
from __future__ import annotations

import subprocess
from pathlib import Path
from unittest.mock import AsyncMock, patch

from scripts.core.worktree_manager import WorktreeManager
from scripts.verification import verify_gate


def _init_repo(repo_dir: Path) -> None:
    repo_dir.mkdir(parents=True, exist_ok=True)
    subprocess.run(["git", "init", "-b", "main"], cwd=str(repo_dir), check=True, capture_output=True)
    subprocess.run(["git", "config", "user.name", "Tester"], cwd=str(repo_dir), check=True, capture_output=True)
    subprocess.run(["git", "config", "user.email", "t@nc.local"], cwd=str(repo_dir), check=True, capture_output=True)
    (repo_dir / ".gitignore").write_text("__pycache__/\n.pytest_cache/\n", encoding="utf-8")
    (repo_dir / "tests").mkdir()
    (repo_dir / "tests" / "test_ok.py").write_text("def test_ok():\n    assert True\n", encoding="utf-8")
    subprocess.run(["git", "add", "."], cwd=str(repo_dir), check=True, capture_output=True)
    subprocess.run(["git", "commit", "-m", "init"], cwd=str(repo_dir), check=True, capture_output=True)


def test_worktree_collisions_preserve_existing_work(tmp_path):
    import pytest

    repo = tmp_path / "repo"
    _init_repo(repo)
    wm = WorktreeManager(str(repo), str(tmp_path / "wts"))
    existing = Path(wm.create_worktree("active", "feature"))
    note = existing / "pending.txt"
    note.write_text("pending", encoding="utf-8")
    with pytest.raises(FileExistsError):
        wm.create_worktree("active", "other")
    with pytest.raises(FileExistsError):
        wm.create_worktree("other", "feature")
    with pytest.raises(ValueError):
        wm.create_worktree("../escape", "outside")
    assert note.read_text(encoding="utf-8") == "pending"
    assert wm._branch_exists("feature") and not wm._branch_exists("other")
    assert wm.remove_worktree("active")


def test_happy_path_verify_gate_and_stage_branches(tmp_path):
    """Happy Path: clean branch + APPROVE passes; stage_branches stages without touching main, then merges."""
    repo = tmp_path / "repo"
    wt_root = tmp_path / "wts"
    _init_repo(repo)
    wm = WorktreeManager(repo_root=str(repo), worktrees_base_dir=str(wt_root))

    wt_a = Path(wm.create_worktree("wt-a", "feat-a"))
    (wt_a / "mod_a.py").write_text("def a():\n    return 1\n", encoding="utf-8")
    subprocess.run(["git", "-C", str(wt_a), "add", "."], check=True, capture_output=True)
    subprocess.run(["git", "-C", str(wt_a), "commit", "-m", "add a"], check=True, capture_output=True)

    approve = {"status": "PASS", "passed": True, "verdict": "APPROVE", "blocking_issues": [], "summary": "LGTM", "auth_expired": False}
    with patch("scripts.verification.verify_gate.run_codex_review", new=AsyncMock(return_value=approve)):
        gate_res = verify_gate.run_verify_gate(str(wt_a), base="main", codex_review=True)
    assert gate_res["passed"] is True
    assert gate_res["checks"]["pytest"]["passed"] is True
    assert gate_res["checks"]["codex_review"]["verdict"] == "APPROVE"

    wt_b = Path(wm.create_worktree("wt-b", "feat-b"))
    (wt_b / "mod_b.py").write_text("def b():\n    return 2\n", encoding="utf-8")
    subprocess.run(["git", "-C", str(wt_b), "add", "."], check=True, capture_output=True)
    subprocess.run(["git", "-C", str(wt_b), "commit", "-m", "add b"], check=True, capture_output=True)
    wm.remove_worktree("wt-a", delete_branch=False)
    wm.remove_worktree("wt-b", delete_branch=False)

    staged = wm.stage_branches(["feat-a", "feat-b"], target_branch="main", auto_merge=False, preserve_on_fail=True)
    assert staged["success"] is True and staged["merged"] is False
    assert wm._branch_exists(staged["staging_branch"])
    assert not (repo / "mod_a.py").exists()
    wm._run_git(["branch", "-D", staged["staging_branch"]])

    merged = wm.stage_branches(["feat-a", "feat-b"], target_branch="main", auto_merge=True, preserve_on_fail=True)
    assert merged["success"] is True and merged["merged"] is True
    assert (repo / "mod_a.py").is_file() and (repo / "mod_b.py").is_file()


def test_degraded_path_codex_reject_untracked_diff_and_preserve_on_fail(tmp_path):
    """Degraded Path: untracked file enters diff, Codex REJECT fails, preserve_on_fail keeps branches."""
    repo = tmp_path / "repo"
    wt_root = tmp_path / "wts"
    _init_repo(repo)
    (repo / "new_untracked.py").write_text("def x():\n    return 42\n", encoding="utf-8")

    changed, untracked = verify_gate.collect_changed_files(repo, base="main")
    assert "new_untracked.py" in changed and "new_untracked.py" in untracked
    diff_txt = verify_gate.collect_review_diff(repo, "main", untracked)
    assert "+++ untracked/new_untracked.py" in diff_txt

    reject = {"status": "FAIL", "passed": False, "verdict": "REJECT", "blocking_issues": ["Missing edge check"], "summary": "Bug", "auth_expired": False}
    with patch("scripts.verification.verify_gate.run_codex_review", new=AsyncMock(return_value=reject)):
        res = verify_gate.run_verify_gate(str(repo), base="main", codex_review=True)
    assert res["passed"] is False and res["checks"]["codex_review"]["verdict"] == "REJECT"

    (repo / "new_untracked.py").unlink()
    wm = WorktreeManager(repo_root=str(repo), worktrees_base_dir=str(wt_root))
    wa = Path(wm.create_worktree("wa", "b-a"))
    wb = Path(wm.create_worktree("wb", "b-b"))
    (wa / "shared.py").write_text("x = 1\n", encoding="utf-8")
    (wb / "shared.py").write_text("x = 2\n", encoding="utf-8")
    subprocess.run(["git", "-C", str(wa), "add", "."], check=True, capture_output=True)
    subprocess.run(["git", "-C", str(wa), "commit", "-m", "a"], check=True, capture_output=True)
    subprocess.run(["git", "-C", str(wb), "add", "."], check=True, capture_output=True)
    subprocess.run(["git", "-C", str(wb), "commit", "-m", "b"], check=True, capture_output=True)
    wm.remove_worktree("wa", delete_branch=False)
    wm.remove_worktree("wb", delete_branch=False)

    fail_stage = wm.stage_branches(["b-a", "b-b"], target_branch="main", auto_merge=False, preserve_on_fail=True)
    assert fail_stage["success"] is False
    assert wm._branch_exists("b-a") and wm._branch_exists("b-b")


def test_failure_path_syntax_bom_placeholder_secret_pytest_and_auth_expired(tmp_path):
    """Failure Path: syntax, BOM, placeholder, untracked secret, pytest fail, and auth_expired fail explicitly."""
    repo = tmp_path / "repo"
    _init_repo(repo)

    (repo / "bad.py").write_text("def broken(:\n    pass\n", encoding="utf-8")
    assert verify_gate.run_verify_gate(str(repo), skip_pytest=True)["passed"] is False
    (repo / "bad.py").unlink()

    (repo / "bom.py").write_bytes(b"\xef\xbb\xbfx = 1\n")
    assert verify_gate.run_verify_gate(str(repo), skip_pytest=True)["passed"] is False
    (repo / "bom.py").unlink()

    (repo / "ph.py").write_text("# TO" + "DO: fix\nx = 1\n", encoding="utf-8")
    assert verify_gate.run_verify_gate(str(repo), skip_pytest=True)["passed"] is False
    (repo / "ph.py").unlink()

    (repo / "leak.py").write_text("TOKEN = 'ghp_" + ("A" * 36) + "'\n", encoding="utf-8")
    leak_res = verify_gate.run_verify_gate(str(repo), skip_pytest=True)
    assert leak_res["passed"] is False and leak_res["checks"]["secrets"]["passed"] is False
    (repo / "leak.py").unlink()

    (repo / "tests" / "test_fail.py").write_text("def test_fail():\n    assert False\n", encoding="utf-8")
    assert verify_gate.run_verify_gate(str(repo))["passed"] is False
    (repo / "tests" / "test_fail.py").unlink()

    bad_base = verify_gate.run_verify_gate(str(repo), base="nonexistent-branch", skip_pytest=True)
    assert bad_base["passed"] is False and "Invalid git base ref" in bad_base.get("error", "")

    (repo / "shared.py").write_text("x = 1\n", encoding="utf-8")
    deny_res = verify_gate.run_verify_gate(str(repo), allow=["mine.py"], skip_pytest=True)
    assert deny_res["passed"] is False and "shared.py" in deny_res["checks"]["ownership"]["violations"]
    allow_res = verify_gate.run_verify_gate(str(repo), allow=["*.py"], skip_pytest=True)
    assert allow_res["passed"] is True
    (repo / "shared.py").unlink()

    with patch("scripts.verification.verify_gate.subprocess.run", side_effect=subprocess.TimeoutExpired(cmd="pytest", timeout=180)):
        to_res = verify_gate.run_verify_gate(str(repo), files=["tests/test_ok.py"])
    assert to_res["passed"] is False and to_res["checks"]["pytest"]["exit_code"] == 124

    (repo / "good.py").write_text("x = 1\n", encoding="utf-8")
    auth_fail = {"status": "FAIL", "passed": False, "verdict": "REJECT", "blocking_issues": ["revoked"], "summary": "err", "auth_expired": True}
    with patch("scripts.verification.verify_gate.run_codex_review", new=AsyncMock(return_value=auth_fail)):
        res = verify_gate.run_verify_gate(str(repo), codex_review=True)
    assert res["passed"] is False and res["checks"]["codex_review"]["auth_expired"] is True
