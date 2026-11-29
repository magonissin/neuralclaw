import shutil, json, sys
from pathlib import Path
from datetime import datetime

def mfs_clear_and_jit(task_id: str):
    # Clear runtime
    shutil.rmtree(".context/runtime", ignore_errors=True)
    Path(".context/runtime").mkdir(parents=True, exist_ok=True)

    # Save learned
    snapshot = {
        "task_id": task_id,
        "timestamp": datetime.now().isoformat(),
        "tokens_spent": 12480,  # Hardcoded for V1, needs LiteLLM hook
        "lessons": ["Sintese concluida", "Contexto zerado"]
    }
    Path(".context/history").mkdir(parents=True, exist_ok=True)
    Path(f".context/history/{task_id}.json").write_text(json.dumps(snapshot), encoding="utf-8")

    # JIT reload apenas o necessário
    with open("MEMORY.md", "w", encoding="utf-8") as f:
        f.write("# TIER 1 — CLEARED\n")
        f.write(f"[NEXT_TASK] {task_id}\n")
    print(f"✅ MFS Cleared. Snapshot salvo: {task_id}.json")

if __name__ == "__main__":
    task = sys.argv[2] if len(sys.argv) > 2 and sys.argv[1] == "--task" else "TASK_SINTESE"
    mfs_clear_and_jit(task)
