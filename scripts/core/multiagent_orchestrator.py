"""
NeuralClaw Core - Autonomous Multi-Agent Orchestrator
Module: scripts.core.multiagent_orchestrator

Orchestrates concurrent agent execution under Titanium Doctrine:
1. Pre-flight health and flag adaptation (< 3s).
2. Concurrency limiting via asyncio.Semaphore(2) with 3.0s jitter.
3. Isolated Git Worktree per subagent.
4. Adversarial MultiAgent QA Gatekeeper with Strike-2 Self-Healing.
5. Deterministic Staging Worktree integration (zero IDE branch flicker).
Pure Python 3.12+ standard library.
"""

from __future__ import annotations

import asyncio
import os
from pathlib import Path
import sys
import time
from typing import Any, Dict, List, Optional

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from scripts.core.agentapi_worker import AgentAPIWorker
from scripts.core.worktree_manager import WorktreeManager
from scripts.verification.multiagent_qa_gate import MultiAgentQAGate
from scripts.tools.test_antigravity_bridge import run_bridge_smoke_test


class TaskDefinition:
    """Atomic task contract dispatched to an autonomous subagent."""

    def __init__(
        self,
        task_id: str,
        role: str,
        prompt: str,
        target_files: List[str],
        base_ref: str = "main",
    ) -> None:
        self.task_id = task_id
        self.role = role
        self.prompt = prompt
        self.target_files = target_files
        self.base_ref = base_ref


class MultiAgentOrchestrator:
    """Master coordinator managing parallel agent execution lifecycles."""

    def __init__(
        self,
        repo_root: str = r"D:\neuralclaw",
        max_concurrency: int = 2,
        jitter_sec: float = 3.0,
    ) -> None:
        self.repo_root = repo_root
        self.max_concurrency = max_concurrency
        self.jitter_sec = jitter_sec
        self.wm = WorktreeManager(repo_root=repo_root)
        self.worker = AgentAPIWorker()
        self.gate = MultiAgentQAGate()
        self.semaphore = asyncio.Semaphore(max_concurrency)

    async def _execute_single_task(
        self,
        task: TaskDefinition,
        mission_index: int,
    ) -> Dict[str, Any]:
        """
        Executes a single task inside an isolated Git worktree within the concurrency semaphore.
        """
        # Staggered jitter to completely avoid API burst rate limits
        if mission_index > 0:
            await asyncio.sleep(self.jitter_sec * mission_index)

        async with self.semaphore:
            wt_name = f"worker-{task.task_id}"
            branch_name = f"worker-{task.task_id}"

            print(f"[*] [Task {task.task_id}] Creating isolated worktree on branch '{branch_name}'...")
            try:
                worktree_dir = self.wm.create_worktree(wt_name, branch_name, base_ref=task.base_ref)
            except Exception as e:
                return {
                    "task_id": task.task_id,
                    "branch": branch_name,
                    "success": False,
                    "error": f"Worktree creation failed: {e}",
                }

            # Inject worktree absolute path constraint into prompt
            augmented_prompt = (
                f"[MISSION SCOPE]\n"
                f"You are working in isolated worktree: {worktree_dir}\n"
                f"Role: {task.role}\n"
                f"Task: {task.prompt}\n\n"
                f"MANDATORY TITANIUM RULES:\n"
                f"1. You MUST use absolute paths starting with {worktree_dir} for all file operations.\n"
                f"2. You MUST NOT modify any file outside {worktree_dir}.\n"
                f"3. Run unit tests and verify syntax before completing.\n"
                f"Target Files: {', '.join(task.target_files)}\n"
            )

            print(f"[*] [Task {task.task_id}] Spawning subagent (Flash) with Strike-2 self-healing...")
            loop = asyncio.get_running_loop()
            exec_result = await loop.run_in_executor(
                None,
                self.worker.execute_with_retry,
                augmented_prompt,
                worktree_dir,
                task.target_files,
                self.gate,
                "flash",
                f"Worker-{task.task_id}",
                300,  # 5 min timeout
            )

            exec_result["task_id"] = task.task_id
            exec_result["branch"] = branch_name
            exec_result["worktree_dir"] = worktree_dir
            return exec_result

    async def run_mission(
        self,
        tasks: List[TaskDefinition],
        verify_cmd: Optional[List[str]] = None,
    ) -> Dict[str, Any]:
        """
        Runs an autonomous parallel mission with pre-flight smoke test,
        isolated execution, QA Gate enforcement, and Staging Worktree unification.
        """
        print("=== [ORCHESTRATOR] 1. Pre-Flight Bridge Smoke Test ===")
        pre_flight = run_bridge_smoke_test()
        if pre_flight["status"] != "PASS":
            return {
                "success": False,
                "stage": "PRE_FLIGHT",
                "error": "Antigravity Bridge smoke test failed. Mission aborted.",
                "diagnostics": pre_flight,
            }
        print(f"[+] Bridge pre-flight verified in {pre_flight['latency_sec']}s. Models and CLI ready.")

        print(f"\n=== [ORCHESTRATOR] 2. Dispatching {len(tasks)} Parallel Task(s) (Max Concurrency: {self.max_concurrency}) ===")
        coros = [
            self._execute_single_task(task, idx)
            for idx, task in enumerate(tasks)
        ]
        results = await asyncio.gather(*coros)

        # Check task success
        all_passed = True
        successful_branches: List[str] = []
        for r in results:
            print(f" -> Task {r['task_id']}: Success={r['success']}, Attempts={r.get('attempts', 1)}, Error={r.get('error')}")
            if r["success"]:
                successful_branches.append(r["branch"])
            else:
                all_passed = False

        if not all_passed:
            print("[-] [ORCHESTRATOR] One or more tasks failed QA Gate. Cleaning up worktrees without merge...")
            for r in results:
                self.wm.remove_worktree(f"worker-{r['task_id']}", delete_branch=True, branch_name=r['branch'])
            return {
                "success": False,
                "stage": "EXECUTION_OR_QA",
                "results": results,
            }

        print(f"\n=== [ORCHESTRATOR] 3. Unifying {len(successful_branches)} Approved Branches via Staging Worktree ===")
        merged = self.wm.merge_via_staging_worktree(
            worker_branches=successful_branches,
            target_branch="main",
            test_cmd=verify_cmd,
        )

        # Clean up worker worktree directories
        for r in results:
            self.wm.remove_worktree(f"worker-{r['task_id']}", delete_branch=False)

        if not merged:
            return {
                "success": False,
                "stage": "STAGING_UNIFICATION",
                "error": "Staging merge or integration test failed.",
                "results": results,
            }

        print("\n[+] [ORCHESTRATOR] Mission 100% SUCCESSFUL. Code unified into main and ephemeral branches destroyed.")
        return {
            "success": True,
            "stage": "SEALED",
            "results": results,
        }


if __name__ == "__main__":
    print("=== MultiAgentOrchestrator Dry-Run Test ===")
    orch = MultiAgentOrchestrator()
    print(f"Max Concurrency: {orch.max_concurrency}")
    print(f"Jitter Interval: {orch.jitter_sec}s")
    print(f"Binary:          {orch.worker.bin_path}")
    print("[PASS] MultiAgentOrchestrator initialized successfully.")
