"""
Integration Test - MultiAgent Full Lifecycle Simulation
Tests worktree creation, isolated commits, QA Gate auditing,
staging worktree unification, and zero-leak cleanup.
"""

import os
from pathlib import Path
import subprocess
import sys
import unittest

sys.path.insert(0, r"D:\neuralclaw")

from scripts.core.worktree_manager import WorktreeManager
from scripts.verification.multiagent_qa_gate import MultiAgentQAGate
from scripts.tools.test_antigravity_bridge import run_bridge_smoke_test


class TestMultiAgentLifecycle(unittest.TestCase):

    def setUp(self):
        self.wm = WorktreeManager(repo_root=r"D:\neuralclaw")
        self.gate = MultiAgentQAGate()

    def test_01_smoke_test(self):
        """Validates that Antigravity Bridge smoke test passes in < 3s."""
        res = run_bridge_smoke_test()
        self.assertEqual(res["status"], "PASS")
        self.assertTrue(res["cli_help_ok"])
        self.assertLess(res["latency_sec"], 3.0)

    def test_02_worktree_staging_unification_cycle(self):
        """Simulates 2 workers committing in parallel worktrees and unifying via staging."""
        # 1. Create worker 1
        w1_dir = self.wm.create_worktree("test-sim-w1", "test-sim-branch-w1")
        f1_path = Path(w1_dir) / "test_sim_f1.py"
        f1_path.write_text('def f1():\n    return "hello from w1"\n', encoding="utf-8")
        subprocess.run(["git", "-C", w1_dir, "add", "-A"], check=True)
        subprocess.run(["git", "-C", w1_dir, "commit", "-m", "feat: worker 1 file"], check=True)

        # 2. Create worker 2
        w2_dir = self.wm.create_worktree("test-sim-w2", "test-sim-branch-w2")
        f2_path = Path(w2_dir) / "test_sim_f2.py"
        f2_path.write_text('def f2():\n    return "hello from w2"\n', encoding="utf-8")
        subprocess.run(["git", "-C", w2_dir, "add", "-A"], check=True)
        subprocess.run(["git", "-C", w2_dir, "commit", "-m", "feat: worker 2 file"], check=True)

        # 3. QA Gate checks
        audit_1 = self.gate.audit_delivery(w1_dir, ["test_sim_f1.py"])
        self.assertTrue(audit_1["passed"], f"Audit 1 failed: {audit_1}")

        audit_2 = self.gate.audit_delivery(w2_dir, ["test_sim_f2.py"])
        self.assertTrue(audit_2["passed"], f"Audit 2 failed: {audit_2}")

        # 4. Remove worktree directories before staging merge
        self.wm.remove_worktree("test-sim-w1", delete_branch=False)
        self.wm.remove_worktree("test-sim-w2", delete_branch=False)

        # 5. Staging Worktree merge
        merged = self.wm.merge_via_staging_worktree(
            worker_branches=["test-sim-branch-w1", "test-sim-branch-w2"],
            target_branch="main",
            test_cmd=[sys.executable, "-c", "import sys; sys.exit(0)"],
        )
        self.assertTrue(merged, "Staging merge failed")

        # 6. Verify files landed in main
        main_f1 = Path(r"D:\neuralclaw\test_sim_f1.py")
        main_f2 = Path(r"D:\neuralclaw\test_sim_f2.py")
        self.assertTrue(main_f1.exists(), "test_sim_f1.py must exist in main")
        self.assertTrue(main_f2.exists(), "test_sim_f2.py must exist in main")

        # 7. Cleanup the test files and rollback the merge commit on main
        subprocess.run(["git", "-C", r"D:\neuralclaw", "reset", "--hard", "HEAD~1"], check=True)
        self.assertFalse(main_f1.exists(), "test_sim_f1.py should be cleaned up")
        self.assertFalse(main_f2.exists(), "test_sim_f2.py should be cleaned up")
        print("\n[+] Full Lifecycle Simulation PASSED: Isolation, QA Gate, Staging & Rollback verified.")


if __name__ == "__main__":
    unittest.main()
