import json, sys
from pathlib import Path

try:
    if len(sys.argv) > 2:
        source_data = sys.argv[2]
    else:
        status_file = Path("state/build_status.json")
        if not status_file.exists():
            print("[VETO] state/build_status.json nao encontrado.")
            sys.exit(1)
        source_data = status_file.read_text(encoding="utf-8")

    data = json.loads(source_data)
    if not data.get("tests_passed", False) or data.get("coverage", 0) < 90:
        print("[VETO] Testes falharam ou coverage baixo (< 90%).")
        sys.exit(1)

    print("[APPROVED] Hand-off conclúido com sucesso.")
    Path("state").mkdir(exist_ok=True)
    Path("state/review_approved.json").write_text('{"status": "approved"}')
except Exception as e:
    print(f"[VETO] Erro ao ler build_status: {e}")
    sys.exit(1)
