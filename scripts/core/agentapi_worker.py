"""
AgentAPI Worker and Transcript Monitor.
Decagonal Mesh - Core Autonomous Dispatch Layer.

Provides native subprocess integration with Antigravity Language Server AgentAPI
for spawning, message routing, and real-time transcript lifecycle monitoring.
Pure Python 3.12+ standard library.
"""

import json
import os
import shutil
import subprocess
import time
from pathlib import Path
from typing import Any, Dict, List, Optional


class AgentAPIWorker:
    """Worker handling agent orchestration and monitoring via Antigravity AgentAPI."""

    AGENTAPI_BIN: str = r"%USERPROFILE%\AppData\Local\Programs\Antigravity\resources\bin\language_server.exe"
    BRAIN_DIR: str = r"%USERPROFILE%\.gemini\antigravity\brain"

    @staticmethod
    def resolve_agentapi_bin() -> str:
        """
        Dynamically locates the latest language_server.exe binary under AppData.
        Falls back to canonical known path if scan produces no matches.
        """
        user_profile = os.environ.get("USERPROFILE", r"%USERPROFILE%")
        candidate_roots = [
            Path(user_profile) / "AppData" / "Local" / "Programs" / "Antigravity",
            Path(user_profile) / "AppData" / "Local" / "Programs",
        ]

        for root in candidate_roots:
            if not root.exists():
                continue
            try:
                matches = list(root.glob("**/language_server.exe"))
                if matches:
                    matches.sort(key=lambda p: p.stat().st_mtime, reverse=True)
                    return str(matches[0].resolve())
            except Exception:
                continue

        fallback = (
            Path(user_profile)
            / "AppData"
            / "Local"
            / "Programs"
            / "Antigravity"
            / "resources"
            / "bin"
            / "language_server.exe"
        )
        return str(fallback.resolve())

    def __init__(self, bin_path: Optional[str] = None, brain_dir: Optional[str] = None) -> None:
        """
        Initialize the AgentAPI worker instance.

        :param bin_path: Custom path to language_server.exe binary (defaults to dynamic resolution).
        :param brain_dir: Custom path to Antigravity brain storage (defaults to BRAIN_DIR).
        """
        self.bin_path: str = bin_path or self.resolve_agentapi_bin()
        self.brain_dir: str = brain_dir or self.BRAIN_DIR

    def spawn(
        self,
        prompt: str,
        model: str = "flash",
        title: Optional[str] = None,
        cwd: Optional[str] = None,
    ) -> str:
        """
        Spawns a new agent conversation via AgentAPI.

        :param prompt: The initial task prompt for the agent.
        :param model: Model tier (e.g. 'flash_lite', 'flash', 'pro').
        :param title: Optional session title.
        :param cwd: Optional working directory for the process execution.
        :return: Extracted conversationId string.
        :raises RuntimeError: If binary is missing, process execution fails, or JSON is unparseable.
        """
        if not os.path.isfile(self.bin_path):
            raise RuntimeError(f"AgentAPI binary not found at: {self.bin_path}")

        cmd = [self.bin_path, "agentapi", "new-conversation", f"--model={model}"]
        if title:
            cmd.append(f"--title={title}")
        cmd.append(prompt)

        try:
            res = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                cwd=cwd,
                encoding="utf-8",
                errors="replace",
            )
        except Exception as exc:
            raise RuntimeError(f"Failed to execute AgentAPI process: {exc}") from exc

        if res.returncode != 0:
            err_msg = (res.stderr or res.stdout or "").strip()
            raise RuntimeError(
                f"AgentAPI new-conversation failed with exit code {res.returncode}: {err_msg}"
            )

        stdout = res.stdout.strip()
        if not stdout:
            raise RuntimeError("AgentAPI returned empty output on new-conversation")

        try:
            data = json.loads(stdout)
        except json.JSONDecodeError:
            start = stdout.find("{")
            end = stdout.rfind("}")
            if start != -1 and end != -1 and end > start:
                try:
                    data = json.loads(stdout[start : end + 1])
                except json.JSONDecodeError as decode_err:
                    raise RuntimeError(
                        f"Failed to parse JSON from AgentAPI output: {stdout}"
                    ) from decode_err
            else:
                raise RuntimeError(f"Non-JSON output from AgentAPI: {stdout}")

        conv_id = (
            data.get("response", {}).get("newConversation", {}).get("conversationId")
            or data.get("conversationId")
            or data.get("response", {}).get("conversationId")
            or data.get("conversation_id")
        )

        if not conv_id:
            raise RuntimeError(
                f"Could not extract 'conversationId' from AgentAPI response: {data}"
            )

        return str(conv_id)

    def get_transcript_path(self, conversation_id: str) -> str:
        """
        Resolves the absolute file path to the session transcript.jsonl.

        :param conversation_id: The unique identifier of the conversation.
        :return: Absolute filesystem path to transcript.jsonl.
        """
        return os.path.join(
            self.brain_dir,
            conversation_id,
            ".system_generated",
            "logs",
            "transcript.jsonl",
        )

    def monitor(
        self,
        conversation_id: str,
        timeout_sec: int = 180,
        poll_interval: float = 1.0,
    ) -> Dict[str, Any]:
        """
        Monitors transcript.jsonl in real time until completion, error, or timeout.

        Completion criteria:
            source == 'MODEL' and type == 'PLANNER_RESPONSE' and not tool_calls and step_index > 0

        Error criteria:
            type == 'ERROR_MESSAGE' or presence of 'RESOURCE_EXHAUSTED' / 429 in transcript.

        :param conversation_id: Conversation ID to track.
        :param timeout_sec: Max wait time in seconds (default 180).
        :param poll_interval: Sleep interval between polls in seconds.
        :return: Dict containing conversation_id, status, steps, duration_sec, and error.
        """
        start_time = time.time()
        transcript_path = self.get_transcript_path(conversation_id)
        step_count = 0

        while (time.time() - start_time) < timeout_sec:
            if not os.path.exists(transcript_path):
                time.sleep(poll_interval)
                continue

            lines = []
            try:
                with open(transcript_path, "r", encoding="utf-8", errors="replace") as fp:
                    lines = [line.strip() for line in fp if line.strip()]
            except (OSError, UnicodeDecodeError):
                time.sleep(poll_interval)
                continue

            if not lines:
                time.sleep(poll_interval)
                continue

            step_count = len(lines)
            last_line = lines[-1]

            try:
                last_step = json.loads(last_line)
            except json.JSONDecodeError:
                time.sleep(poll_interval)
                continue

            s_idx = last_step.get("step_index", 0)
            source = last_step.get("source")
            st_type = last_step.get("type")
            tool_calls = last_step.get("tool_calls", [])
            step_status = last_step.get("status")

            # Check for error conditions
            is_error = False
            error_msg = None

            if "RESOURCE_EXHAUSTED" in last_line or "429" in last_line:
                is_error = True
                error_msg = (
                    last_step.get("error")
                    or "RESOURCE_EXHAUSTED / 429 quota exhaustion detected in transcript"
                )
            elif st_type == "ERROR_MESSAGE" and any(k in str(last_step).lower() for k in ["quota", "fatal", "resource_exhausted", "killed"]):
                is_error = True
                error_msg = (
                    last_step.get("error")
                    or last_step.get("content")
                    or "Fatal ERROR_MESSAGE detected in transcript"
                )

            if is_error:
                dur = round(time.time() - start_time, 2)
                return {
                    "conversation_id": conversation_id,
                    "status": "ERROR",
                    "steps": step_count,
                    "duration_sec": dur,
                    "error": str(error_msg),
                }

            # Check for completion condition
            if (
                source == "MODEL"
                and st_type == "PLANNER_RESPONSE"
                and not tool_calls
                and s_idx > 0
            ):
                dur = round(time.time() - start_time, 2)
                return {
                    "conversation_id": conversation_id,
                    "status": "COMPLETED",
                    "steps": step_count,
                    "duration_sec": dur,
                    "error": None,
                }

            time.sleep(poll_interval)

        # Timeout reached
        dur = round(time.time() - start_time, 2)
        return {
            "conversation_id": conversation_id,
            "status": "TIMEOUT",
            "steps": step_count,
            "duration_sec": dur,
            "error": f"Monitoring exceeded timeout limit of {timeout_sec}s",
        }

    def send_message(
        self,
        conversation_id: str,
        message: str,
        title: Optional[str] = None,
    ) -> bool:
        """
        Sends a message to an active conversation via AgentAPI.

        :param conversation_id: Recipient conversation ID.
        :param message: Content of the message.
        :param title: Optional message title.
        :return: True if command executed with returncode 0, False otherwise.
        """
        if not os.path.isfile(self.bin_path):
            return False

        cmd = [self.bin_path, "agentapi", "send-message"]
        if title:
            cmd.append(f"--title={title}")
        cmd.extend([conversation_id, message])

        try:
            res = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
            )
            return res.returncode == 0
        except Exception:
            return False


    @staticmethod
    def ensure_safety_commit(worktree_dir: str, message: str = "feat(worker): auto-commit safety checkpoint") -> bool:
        """
        Ensures any uncommitted modifications in the worktree are staged and committed
        so no agent work is lost during staging unification or worktree cleanup.
        """
        wt = Path(worktree_dir)
        if not wt.exists():
            return False
        try:
            status_res = subprocess.run(
                ["git", "-C", str(wt), "status", "--porcelain"],
                capture_output=True,
                text=True,
                check=False,
                encoding="utf-8",
                errors="replace",
            )
            if status_res.stdout.strip():
                subprocess.run(
                    ["git", "-C", str(wt), "add", "-A"],
                    capture_output=True,
                    check=False,
                )
                commit_res = subprocess.run(
                    ["git", "-C", str(wt), "commit", "-m", message],
                    capture_output=True,
                    text=True,
                    check=False,
                    encoding="utf-8",
                    errors="replace",
                )
                return commit_res.returncode == 0
            return True
        except Exception:
            return False

    def execute_with_retry(
        self,
        prompt: str,
        worktree_dir: str,
        target_files: list[str],
        gate: Any,
        model: str = "flash",
        title: Optional[str] = None,
        timeout_sec: int = 300,
    ) -> Dict[str, Any]:
        """
        Executes an agent task inside a worktree with automatic Strike-2 self-healing.
        If QA Gate rejects the first attempt, sends exact feedback to the same conversation
        via send_message, giving the subagent a chance to repair the code in-place.
        """
        conv_id = self.spawn(prompt=prompt, model=model, title=title, cwd=worktree_dir)
        mon_res = self.monitor(conv_id, timeout_sec=timeout_sec)

        if mon_res["status"] != "COMPLETED":
            return {
                "success": False,
                "conversation_id": conv_id,
                "attempts": 1,
                "error": mon_res.get("error") or "Session did not complete normally",
                "audit": None,
            }

        # Ensure any uncommitted modifications are secured
        self.ensure_safety_commit(worktree_dir, "feat(worker): auto-commit safety checkpoint")
        audit = gate.audit_delivery(worktree_dir, target_files)

        if audit["passed"]:
            return {
                "success": True,
                "conversation_id": conv_id,
                "attempts": 1,
                "error": None,
                "audit": audit,
            }

        # --- STRIKE 2: SELF-HEALING LOOP ---
        feedback = (
            "QA GATE AUDIT FAILED (STRIKE 1). You must fix the following issues in your worktree:\n"
            + json.dumps(audit["checks"], indent=2)
            + "\nCarefully fix the reported issues, verify compilation, and conclude."
        )

        sent = self.send_message(conv_id, feedback, title="QA Gatekeeper Feedback")
        if not sent:
            return {
                "success": False,
                "conversation_id": conv_id,
                "attempts": 1,
                "error": "Failed to send Strike-2 feedback to conversation",
                "audit": audit,
            }

        mon_res_2 = self.monitor(conv_id, timeout_sec=timeout_sec)
        if mon_res_2["status"] != "COMPLETED":
            return {
                "success": False,
                "conversation_id": conv_id,
                "attempts": 2,
                "error": f"Strike 2 monitor failed: {mon_res_2.get('error')}",
                "audit": audit,
            }

        self.ensure_safety_commit(worktree_dir, "fix(worker): auto-commit strike-2 repairs")
        audit_2 = gate.audit_delivery(worktree_dir, target_files)

        return {
            "success": audit_2["passed"],
            "conversation_id": conv_id,
            "attempts": 2,
            "error": None if audit_2["passed"] else "Strike-2 audit failed",
            "audit": audit_2,
        }

if __name__ == "__main__":
    print("=== [AgentAPIWorker Self-Test] ===")
    worker = AgentAPIWorker()

    # 1. Path verification
    print(f"[*] AGENTAPI_BIN configured: {worker.AGENTAPI_BIN}")
    bin_found = os.path.isfile(worker.AGENTAPI_BIN)
    print(f"[*] Binary exists on disk: {bin_found}")

    test_cid = "test-uuid-0000-1111-2222"
    expected_path = os.path.join(
        r"%USERPROFILE%\.gemini\antigravity\brain",
        test_cid,
        ".system_generated",
        "logs",
        "transcript.jsonl",
    )
    actual_path = worker.get_transcript_path(test_cid)
    assert actual_path == expected_path, f"Path mismatch: {actual_path} != {expected_path}"
    print(f"[OK] get_transcript_path verified: {actual_path}")

    # 2. Simulated monitor tests in ephemeral temp directory
    test_temp_root = Path(os.environ.get("TEMP", r"C:\Windows\Temp")) / f"agentapi_test_{int(time.time())}"
    test_brain = test_temp_root / "brain"
    test_worker = AgentAPIWorker(brain_dir=str(test_brain))

    try:
        # 2a. Test Completion Detection
        comp_cid = "conv-complete-sim"
        comp_log_dir = test_brain / comp_cid / ".system_generated" / "logs"
        comp_log_dir.mkdir(parents=True, exist_ok=True)
        comp_file = comp_log_dir / "transcript.jsonl"

        step_0 = {"step_index": 0, "source": "USER", "type": "USER_INPUT", "status": "DONE"}
        step_1 = {"step_index": 1, "source": "MODEL", "type": "PLANNER_RESPONSE", "status": "DONE", "tool_calls": [{"name": "read_file"}]}
        step_2 = {"step_index": 2, "source": "MODEL", "type": "PLANNER_RESPONSE", "status": "DONE", "tool_calls": []}

        with open(comp_file, "w", encoding="utf-8") as f:
            f.write(json.dumps(step_0) + "\n")
            f.write(json.dumps(step_1) + "\n")
            f.write(json.dumps(step_2) + "\n")

        res_comp = test_worker.monitor(comp_cid, timeout_sec=3, poll_interval=0.1)
        assert res_comp["status"] == "COMPLETED", f"Expected COMPLETED, got {res_comp}"
        assert res_comp["steps"] == 3, f"Expected 3 steps, got {res_comp['steps']}"
        assert res_comp["error"] is None, f"Expected error=None, got {res_comp['error']}"
        print(f"[OK] monitor (COMPLETED) verified: steps={res_comp['steps']} dur={res_comp['duration_sec']}s")

        # 2b. Test Error Detection (ERROR_MESSAGE)
        err_cid = "conv-error-sim"
        err_log_dir = test_brain / err_cid / ".system_generated" / "logs"
        err_log_dir.mkdir(parents=True, exist_ok=True)
        err_file = err_log_dir / "transcript.jsonl"

        err_step_1 = {"step_index": 1, "source": "MODEL", "type": "ERROR_MESSAGE", "status": "ERROR", "error": "RESOURCE_EXHAUSTED: Rate limit exceeded 429"}
        with open(err_file, "w", encoding="utf-8") as f:
            f.write(json.dumps(step_0) + "\n")
            f.write(json.dumps(err_step_1) + "\n")

        res_err = test_worker.monitor(err_cid, timeout_sec=3, poll_interval=0.1)
        assert res_err["status"] == "ERROR", f"Expected ERROR, got {res_err}"
        assert "RESOURCE_EXHAUSTED" in str(res_err["error"])
        print(f"[OK] monitor (ERROR) verified: error='{res_err['error']}'")

        # 2c. Test Timeout Detection
        res_timeout = test_worker.monitor("nonexistent-conv-id", timeout_sec=1, poll_interval=0.2)
        assert res_timeout["status"] == "TIMEOUT", f"Expected TIMEOUT, got {res_timeout}"
        print(f"[OK] monitor (TIMEOUT) verified: status={res_timeout['status']}")

    finally:
        shutil.rmtree(test_temp_root, ignore_errors=True)

    print("\n[PASS] All AgentAPIWorker dry-run validations succeeded.")
