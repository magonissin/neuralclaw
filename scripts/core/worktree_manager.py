"""
NeuralClaw Core - Git Worktree Lifecycle Manager
Module: scripts.core.worktree_manager

Orchestrates ephemeral Git worktrees for parallel agent execution in the
Decagonal Mesh, under Titanium Doctrine and Absolute Lean principles.
"""

from __future__ import annotations

import os
from pathlib import Path
import shutil
import subprocess
from typing import Any, Dict, List, Optional


class WorktreeManager:
    """
    Manages isolated Git worktrees and branch lifecycles for multi-agent workflows.
    Zero external dependencies (pure Python 3.12+ standard library).
    """

    def __init__(
        self,
        repo_root: str = r"D:\neuralclaw",
        worktrees_base_dir: str = r"D:\neuralclaw-worktrees",
    ) -> None:
        self.repo_root = Path(repo_root).resolve()
        self.worktrees_base_dir = Path(worktrees_base_dir).resolve()
        self.worktrees_base_dir.mkdir(parents=True, exist_ok=True)

    def _run_git(
        self, args: list[str], check: bool = False, max_retries: int = 3
    ) -> subprocess.CompletedProcess[str]:
        """
        Executes a git command bounded to the repository root with index.lock auto-retry.
        """
        import time
        cmd = ["git", "-C", str(self.repo_root)] + args
        for attempt in range(max_retries):
            res = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                check=False,
                encoding="utf-8",
                errors="replace",
            )
            if res.returncode == 0:
                return res
            if "index.lock" in res.stderr and attempt < max_retries - 1:
                time.sleep(0.5)
                continue
            if check and res.returncode != 0:
                raise subprocess.CalledProcessError(res.returncode, cmd, res.stdout, res.stderr)
            return res
        return res

    def _branch_exists(self, branch_name: str) -> bool:
        """
        Checks if a local git branch exists.
        """
        res = self._run_git(["rev-parse", "--verify", f"refs/heads/{branch_name}"])
        return res.returncode == 0

    def create_worktree(
        self,
        worktree_name: str,
        branch_name: str,
        base_ref: str = "main",
    ) -> str:
        """
        Prunes stale worktrees (git worktree prune).
        If worktree path exists, removes it cleanly.
        Runs git worktree add -b {branch_name} {worktree_path} {base_ref}.
        Returns worktree absolute path.
        """
        # 1. Prune stale worktrees
        self._run_git(["worktree", "prune"])

        # Target directory path
        worktree_path = (self.worktrees_base_dir / worktree_name).resolve()

        # 2. If worktree path exists, removes it cleanly
        if worktree_path.exists():
            self._run_git(["worktree", "remove", "--force", str(worktree_path)])
            self._run_git(["worktree", "prune"])
            if worktree_path.exists():
                shutil.rmtree(worktree_path, ignore_errors=True)

        # Ensure branch does not collide if recreated
        if self._branch_exists(branch_name):
            self._run_git(["branch", "-D", branch_name])

        # 3. Runs git worktree add -b {branch_name} {worktree_path} {base_ref}
        add_res = self._run_git(
            ["worktree", "add", "-b", branch_name, str(worktree_path), base_ref]
        )
        if add_res.returncode != 0:
            raise RuntimeError(
                f"Failed to create worktree '{worktree_name}' on branch '{branch_name}': {add_res.stderr.strip()}"
            )

        # 4. Returns worktree absolute path
        return str(worktree_path)

    def remove_worktree(
        self,
        worktree_name: str,
        delete_branch: bool = False,
        branch_name: str | None = None,
    ) -> bool:
        """
        Runs git worktree remove --force {worktree_path}.
        Runs git worktree prune.
        If delete_branch is True: runs git branch -D {branch_name}.
        Returns True on success.
        """
        target_path = Path(worktree_name)
        worktree_path = (
            target_path.resolve()
            if target_path.is_absolute()
            else (self.worktrees_base_dir / worktree_name).resolve()
        )

        # 1. Runs git worktree remove --force {worktree_path}
        self._run_git(["worktree", "remove", "--force", str(worktree_path)])

        # 2. Runs git worktree prune
        self._run_git(["worktree", "prune"])

        # Clean leftover directory if necessary with WinError 32 retry loop
        if worktree_path.exists():
            import gc
            import time
            for _ in range(3):
                gc.collect()
                shutil.rmtree(worktree_path, ignore_errors=True)
                if not worktree_path.exists():
                    break
                time.sleep(0.5)

        # 3. If delete_branch is True: runs git branch -D {branch_name}
        if delete_branch:
            target_branch = branch_name or worktree_name
            if target_branch and self._branch_exists(target_branch):
                self._run_git(["branch", "-D", target_branch])

        return True

    def list_worktrees(self) -> list[dict[str, Any]]:
        """
        Runs git worktree list --porcelain.
        Parses and returns list of dicts: [{"worktree": path, "head": commit, "branch": branch_ref}].
        """
        res = self._run_git(["worktree", "list", "--porcelain"])
        if res.returncode != 0:
            return []

        worktrees: list[dict[str, Any]] = []
        current: dict[str, Any] = {}

        for raw_line in res.stdout.splitlines():
            line = raw_line.strip()
            if not line:
                if current and "worktree" in current:
                    worktrees.append(current)
                    current = {}
                continue

            if line.startswith("worktree "):
                if current and "worktree" in current:
                    worktrees.append(current)
                    current = {}
                raw_path = line[len("worktree ") :].strip()
                current["worktree"] = str(Path(raw_path).resolve())
                current["head"] = ""
                current["branch"] = None
            elif line.startswith("HEAD "):
                current["head"] = line[len("HEAD ") :].strip()
            elif line.startswith("branch "):
                current["branch"] = line[len("branch ") :].strip()
            elif line == "detached":
                current["branch"] = "detached"
            elif line == "bare":
                current["branch"] = "bare"

        if current and "worktree" in current:
            worktrees.append(current)

        return worktrees

    def merge_worktree_branch(
        self,
        branch_name: str,
        target_branch: str = "main",
        message: str | None = None,
    ) -> bool:
        """
        Runs git checkout {target_branch}.
        Runs git merge --no-ff {branch_name} -m {message}.
        Returns True on clean merge, False on conflict.
        """
        checkout_res = self._run_git(["checkout", target_branch])
        if checkout_res.returncode != 0:
            return False

        commit_msg = (
            message
            if message is not None
            else f"Merge branch '{branch_name}' into {target_branch}"
        )
        merge_res = self._run_git(
            ["merge", "--no-ff", branch_name, "-m", commit_msg]
        )
        if merge_res.returncode == 0:
            return True

        # Conflict detected or merge failed - abort to restore clean tree
        self._run_git(["merge", "--abort"])
        return False


    def merge_via_staging_worktree(
        self,
        worker_branches: list[str],
        target_branch: str = "main",
        test_cmd: list[str] | None = None,
    ) -> bool:
        """
        Safely unifies multiple worker branches via an ephemeral staging worktree.
        The parent repository (IDE window) NEVER undergoes git checkout, avoiding UI flicker.
        """
        import uuid
        mission_id = f"mission-{uuid.uuid4().hex[:8]}"
        staging_branch = f"staging/{mission_id}"
        staging_wt_name = f"staging-{mission_id}"

        try:
            staging_path = self.create_worktree(staging_wt_name, staging_branch, base_ref=target_branch)
        except Exception as e:
            print(f"[ERROR] Failed to create staging worktree: {e}")
            return False

        try:
            # 1. Merge worker branches into staging worktree
            for w_branch in worker_branches:
                merge_res = subprocess.run(
                    ["git", "-C", staging_path, "merge", "--no-ff", w_branch, "-m", f"feat: integrate {w_branch} into staging"],
                    capture_output=True,
                    text=True,
                    encoding="utf-8",
                    errors="replace",
                )
                if merge_res.returncode != 0:
                    subprocess.run(["git", "-C", staging_path, "merge", "--abort"], capture_output=True)
                    print(f"[ERROR] Conflict integrating {w_branch} into staging: {merge_res.stderr}")
                    return False

            # 2. Run test_cmd inside staging if provided
            if test_cmd:
                test_res = subprocess.run(
                    test_cmd,
                    cwd=staging_path,
                    capture_output=True,
                    text=True,
                    encoding="utf-8",
                    errors="replace",
                )
                if test_res.returncode != 0:
                    print(f"[ERROR] Staging verification test failed:\n{test_res.stdout}\n{test_res.stderr}")
                    return False

            # 3. Fast-forward / merge into target_branch on parent repo without checkout
            parent_merge = self._run_git(["merge", "--no-ff", staging_branch, "-m", f"feat(mission): merge {len(worker_branches)} workers via {staging_branch}"])
            if parent_merge.returncode != 0:
                self._run_git(["merge", "--abort"])
                print(f"[ERROR] Failed to merge staging into parent: {parent_merge.stderr}")
                return False

            return True

        finally:
            # 4. Clean up staging worktree and branch
            self.remove_worktree(staging_wt_name, delete_branch=True, branch_name=staging_branch)
            # Clean worker branches
            for w_branch in worker_branches:
                if self._branch_exists(w_branch):
                    self._run_git(["branch", "-D", w_branch])

if __name__ == "__main__":
    manager = WorktreeManager()
    print("=== WorktreeManager Dry-Run Self-Test ===")
    active_worktrees = manager.list_worktrees()
    print(f"Discovered {len(active_worktrees)} active worktree(s):")
    for idx, wt in enumerate(active_worktrees, start=1):
        print(f"[{idx}] Worktree: {wt.get('worktree')}")
        print(f"    HEAD:     {wt.get('head')}")
        print(f"    Branch:   {wt.get('branch')}")
    print("=== Self-Test Completed Successfully ===")
