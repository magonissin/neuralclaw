import sys, json, os

try:
    data = json.loads(sys.stdin.read())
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
