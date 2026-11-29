import json
import os
from pathlib import Path

# [CHUNK 1] Obsidian Ignore Filters Validator - Doutrina Titanium
APP_JSON_PATH = Path(r"d:\neuralclaw\.obsidian\app.json")

MANDATORY_FILTERS = [
    "node_modules/",
    ".git/",
    ".opencode/",
    "chroma_db/",
    "config/",
    "database/",
    "logs/",
    "public/",
    "scripts/",
    "security/",
    "server/",
    "skills/",
    "tests/",
    "winsw/",
    "workspaces/",
    ".agent/agents/",
    "package.json",
    "package-lock.json",
    "bun.lock",
    "vite.config.ts",
    "vitest.config.ts",
    "pyproject.toml",
    "pytest.ini",
    "requirements.txt",
    "cdp_surgeon.py",
    "start-neuralclaw.ps1",
    "start_daemon.ps1",
    "skills-lock.json",
    "**.pyc",
    "**__pycache__"
]

def validate_and_fix_filters():
    print("[*] Validando ignore filters do Obsidian...")
    
    # 1. Carregar app.json
    if not APP_JSON_PATH.exists():
        print(f"[!] {APP_JSON_PATH} nao existe. Inicializando novo...")
        APP_JSON_PATH.parent.mkdir(parents=True, exist_ok=True)
        data = {"userIgnoreFilters": []}
    else:
        with open(APP_JSON_PATH, "r", encoding="utf-8") as f:
            try:
                data = json.load(f)
            except json.JSONDecodeError as e:
                print(f"[❌ ERRO] Erro ao parsear app.json: {e}. Reconfigurando...")
                data = {"userIgnoreFilters": []}

    if "userIgnoreFilters" not in data:
        data["userIgnoreFilters"] = []

    current_filters = data["userIgnoreFilters"]
    added_filters = []

    # 2. Verificar filtros obrigatorios
    for filter_val in MANDATORY_FILTERS:
        if filter_val not in current_filters:
            current_filters.append(filter_val)
            added_filters.append(filter_val)

    if added_filters:
        print(f"[+] Injetando novos ignore filters: {added_filters}")
        with open(APP_JSON_PATH, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2, ensure_ascii=False)
        print("[✅ OK] app.json atualizado com sucesso.")
    else:
        print("[✅ OK] Todos os filtros mandatorios ja estao configurados no app.json.")

if __name__ == "__main__":
    validate_and_fix_filters()
