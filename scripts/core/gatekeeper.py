import sys
import json

def main():
    sys.stdin.reconfigure(encoding='utf-8') # HACK TITANIUM OBRIGATÓRIO
    try:
        input_data = sys.stdin.read()
        if not input_data.strip():
            sys.exit(0)

        payload = json.loads(input_data)
    except Exception as e:
        sys.stderr.write(f"Gatekeeper error: {e}\n")
        sys.exit(1)

    tool_name = payload.get("toolName")
    params = payload.get("params", {})

    # Titanium Doctrine ToolGate
    # In the future, this will read from .claw/specs/{tool_name}.json to enforce strict schema logic.
    # For now, we deploy the skeletal structure to prevent overengineering and allow future rules.

    if tool_name == "bash" or tool_name == "exec":
        command = params.get("command", "")
        # Prevent obvious destructive commands without confirmation in atomic mode
        if "rm -rf /" in command or "del /s /q C:\\" in command:
            sys.stderr.write("Blocked by Titanium Doctrine: Destructive command detected without atomic clearance.\n")
            sys.exit(1)

    sys.exit(0)

if __name__ == "__main__":
    main()
