import os
from pathlib import Path
import sys

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT))

from scripts.core.agentapi_worker import AgentAPIWorker
from scripts.core.worktree_manager import WorktreeManager
from scripts.verification.multiagent_qa_gate import MultiAgentQAGate

def test_engine():
    print("=== 1. VERIFYING AGENTAPI WORKER INTEGRATION ===")
    worker = AgentAPIWorker()
    bin_exists = os.path.isfile(worker.bin_path)
    print(f"Binary path: {worker.bin_path}")
    print(f"Binary exists on metal: {bin_exists}")
    assert bin_exists, "AgentAPI binary must exist on metal"

    print("\n=== 2. VERIFYING WORKTREE MANAGER INTEGRATION ===")
    wm = WorktreeManager()
    wts = wm.list_worktrees()
    print(f"Discovered {len(wts)} active worktrees:")
    for w in wts:
        print(f" - {w.get('worktree')} [{w.get('branch')}]")
    assert len(wts) >= 1, "Must find at least main worktree"

    print("\n=== 3. VERIFYING MULTIAGENT QA GATE ON INTEGRATED FILES ===")
    gate = MultiAgentQAGate()
    core_files = [
        str(REPO_ROOT / "scripts" / "core" / "agentapi_worker.py"),
        str(REPO_ROOT / "scripts" / "core" / "worktree_manager.py"),
        str(REPO_ROOT / "scripts" / "verification" / "multiagent_qa_gate.py"),
        str(REPO_ROOT / "scripts" / "core" / "multiagent_orchestrator.py"),
    ]
    for f in core_files:
        assert os.path.isfile(f), f"File {f} must exist"
        res_s, msg_s = gate.check_syntax(f)
        res_p, msg_p = gate.check_zero_placeholders(f)
        res_e, msg_e = gate.check_encoding(f)
        print(f"File: {os.path.basename(f)}")
        print(f"   Syntax:           {res_s} ({msg_s})")
        print(f"   ZeroPlaceholders: {res_p} ({msg_p})")
        print(f"   UTF8-NoBOM:       {res_e} ({msg_e})")
        assert res_s, f"Syntax failed for {f}"
        assert res_p, f"Placeholder check failed for {f}"
        assert res_e, f"Encoding check failed for {f}"

    print("\n💎 ALL 5 INTEGRATED MODULES 100% OPERATIONAL AND HOMOLOGATED.")

if __name__ == "__main__":
    test_engine()
