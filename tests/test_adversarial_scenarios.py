"""
Adversarial Stress Test Suite for NeuralClaw Autonomous Multi-Agent Engine
Tests negative paths, conflict aborts, stale worktree auto-recovery,
and QA Gate barrier enforcement against dirty code.
"""

from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT))

from scripts.core.worktree_manager import WorktreeManager
from scripts.verification.multiagent_qa_gate import MultiAgentQAGate
from scripts.core.agentapi_worker import AgentAPIWorker


class TestAdversarialScenarios(unittest.TestCase):

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        root = Path(temp.name)
        self.repo_root = root / "repo"
        subprocess.run(["git", "init", "-b", "main", str(self.repo_root)], check=True)
        git = ["git", "-C", str(self.repo_root)]
        subprocess.run([*git, "config", "user.name", "Test"], check=True)
        subprocess.run([*git, "config", "user.email", "test@example.invalid"], check=True)
        subprocess.run([*git, "commit", "--allow-empty", "-m", "initial"], check=True)
        self.wm = WorktreeManager(str(self.repo_root), str(root / "worktrees"))
        self.gate = MultiAgentQAGate()

    def test_01_conflict_abort_in_staging_clean_rollback(self):
        """
        Simulates 2 branches modifying the SAME line of the same file to induce a merge conflict.
        Verifies that staging aborts cleanly, returns False, and leaves zero corrupt branches.
        """
        # Create base branch from main
        branch_a = "test-conflict-branch-a"
        branch_b = "test-conflict-branch-b"
        wt_a = self.wm.create_worktree("wt-conflict-a", branch_a)
        wt_b = self.wm.create_worktree("wt-conflict-b", branch_b)

        file_a = Path(wt_a) / "conflict_target.py"
        file_b = Path(wt_b) / "conflict_target.py"

        # Worker A writes line
        file_a.write_text("x = 100  # version A\n", encoding="utf-8")
        subprocess.run(["git", "-C", wt_a, "add", "conflict_target.py"], check=True)
        subprocess.run(["git", "-C", wt_a, "commit", "-m", "conflict A"], check=True)

        # Worker B writes conflicting line
        file_b.write_text("x = 200  # version B (conflicting)\n", encoding="utf-8")
        subprocess.run(["git", "-C", wt_b, "add", "conflict_target.py"], check=True)
        subprocess.run(["git", "-C", wt_b, "commit", "-m", "conflict B"], check=True)

        # Remove worktrees before merge
        self.wm.remove_worktree("wt-conflict-a", delete_branch=False)
        self.wm.remove_worktree("wt-conflict-b", delete_branch=False)

        # Attempt merge via staging - MUST fail gracefully
        merged = self.wm.merge_via_staging_worktree(
            worker_branches=[branch_a, branch_b],
            target_branch="main",
        )
        self.assertFalse(merged, "Merge must be rejected due to conflict")

        # Verify that parent repo is clean and target file was NOT created in main
        main_target = self.repo_root / "conflict_target.py"
        self.assertFalse(main_target.exists(), "Conflict file must NOT land in main repo")

        # Verify worker branches were cleaned up
        self.assertFalse(self.wm._branch_exists(branch_a), "Branch A should be deleted after failed staging")
        self.assertFalse(self.wm._branch_exists(branch_b), "Branch B should be deleted after failed staging")
        print("\n[OK] Conflict abort verified: zero contamination on main repo.")

    def test_02_qa_gate_rejection_triggers(self):
        """
        Verifies that MultiAgentQAGate rejects syntax errors, BOMs, and forbidden placeholders.
        """
        with tempfile.TemporaryDirectory() as tmp_dir:
            temp_dir = Path(tmp_dir)
            # 1. Syntax error
            bad_syntax = temp_dir / "bad_syntax.py"
            bad_syntax.write_text("def broken(:\n    pass\n", encoding="utf-8")
            ok_s, msg_s = self.gate.check_syntax(str(bad_syntax))
            self.assertFalse(ok_s, "Must fail on syntax error")
            print(f"[OK] Syntax rejection caught: {msg_s}")

            # 2. Forbidden placeholder token
            placeholder_file = temp_dir / "todo_leak.py"
            placeholder_file.write_text("# TO" + "DO: implement later\ndef ok(): return 1\n", encoding="utf-8")
            ok_p, msg_p = self.gate.check_zero_placeholders(str(placeholder_file))
            self.assertFalse(ok_p, "Must fail on placeholder token")
            print(f"[OK] Placeholder rejection caught: {msg_p}")

            # 3. UTF-8 BOM
            bom_file = temp_dir / "bom_file.py"
            bom_file.write_bytes(b"\xef\xbb\xbf# UTF-8 BOM\n")
            ok_b, msg_b = self.gate.check_encoding(str(bom_file))
            self.assertFalse(ok_b, "Must fail on BOM signature")
            print(f"[OK] BOM rejection caught: {msg_b}")

    def test_03_ensure_safety_commit_captures_uncommitted_work(self):
        """
        Verifies that AgentAPIWorker.ensure_safety_commit catches unstaged files
        and automatically creates a commit so work is never lost.
        """
        branch_name = "test-uncommitted-safety"
        wt_dir = self.wm.create_worktree("wt-uncommitted", branch_name)
        try:
            uncommitted_file = Path(wt_dir) / "forgotten_code.py"
            uncommitted_file.write_text("def safe():\n    return True\n", encoding="utf-8")

            # Check that git status sees uncommitted file
            res_before = subprocess.run(["git", "-C", wt_dir, "status", "--porcelain"], capture_output=True, text=True)
            self.assertTrue("forgotten_code.py" in res_before.stdout)

            # Run safety commit
            success = AgentAPIWorker.ensure_safety_commit(wt_dir, "feat(test): safety commit")
            self.assertTrue(success)

            # Check that git status is now clean
            res_after = subprocess.run(["git", "-C", wt_dir, "status", "--porcelain"], capture_output=True, text=True)
            self.assertEqual(res_after.stdout.strip(), "", "Working tree must be clean after safety commit")
            print("[OK] Safety commit successfully captured uncommitted code.")
        finally:
            self.wm.remove_worktree("wt-uncommitted", delete_branch=True, branch_name=branch_name)


if __name__ == "__main__":
    unittest.main()
