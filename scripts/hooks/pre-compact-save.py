import sys, json, os

LOCAL_ROOT = os.path.realpath("D:\\neuralclaw")

def _is_local_project(data: dict) -> bool:
    cwd = os.path.realpath(data.get("cwd") or os.getcwd())
    return os.path.normcase(cwd) == os.path.normcase(LOCAL_ROOT) or os.path.normcase(cwd).startswith(os.path.normcase(LOCAL_ROOT + os.sep))

try:
    data = json.loads(sys.stdin.read())
    if not _is_local_project(data):
        sys.exit(0)
    journal_path = "D:\\neuralclaw\\memory\\journal.md"

    # BOM_SUTURE_LAW Aplicada
    with open(journal_path, "a", encoding="utf-8-sig") as f:
        f.write(f"\n--- PRE-COMPACT {data.get('session_id', 'unknown')} ---\n")
        f.write("ACTIVE_PLAN: " + str(data.get('active_plan', 'N/A')) + "\n")
        f.write("CURRENT_TASK: " + str(data.get('current_task', 'N/A')) + "\n")
        f.write("DECISIONS: " + str(data.get('decisions', [])) + "\n")
except Exception as e:
    # Hook silencioso, não trava o loop em caso de erro extremo
    pass
