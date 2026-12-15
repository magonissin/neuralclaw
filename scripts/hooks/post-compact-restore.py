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

    if os.path.exists(journal_path):
        with open(journal_path, "r", encoding="utf-8-sig") as f:
            journal = f.read()[-8000:]  # Carrega apenas os últimos 8k chars

        # O Ouro da Issue #17237
        output = {
            "hookSpecificOutput": {
                "hookEventName": "PostToolUse",
                "additionalContext": f"[JOURNAL PRIORITY MAX] {journal}\n\nRE-READ THIS BEFORE ANYTHING ELSE."
            }
        }
        print(json.dumps(output))
except Exception as e:
    pass
