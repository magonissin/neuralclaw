import sys, json, os

try:
    data = json.loads(sys.stdin.read())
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
