import os
import sys
import subprocess
import json
from dotenv import dotenv_values
from .infra_utils import get_gemini_key

VAULT_PATH = r"D:\neuralclaw\security\vault\.env"

def trigger_deep_scan(prompt: str):
    """Invoca o Gemini CLI para gerar snapshot de contexto profundo via Oráculo Resiliente."""
    snapshot_path = os.path.join(r"D:\neuralclaw", ".claw", "context-snapshot.md")
    os.makedirs(os.path.dirname(snapshot_path), exist_ok=True)

    # Purificação Preemptiva (Elimina Stale State)
    try:
        if os.path.exists(snapshot_path):
            os.remove(snapshot_path)
    except Exception:
        pass

    sys.stderr.write(f"[TITANIUM ORACLE] Iniciando Deep Scan Gemini (Carrossel Ativo)...\n")

    # Injeção efêmera de credenciais via Carrossel (Doutrina Titanium)
    try:
        env_local = dotenv_values(VAULT_PATH)
        api_key = get_gemini_key(env_local)
        safe_env = {**os.environ, "GEMINI_API_KEY": api_key}
    except Exception as e:
        sys.stderr.write(f"[TITANIUM ORACLE] Falha ao carregar Vault: {e}\n")
        return False

    # ESTRATÉGIA DE RETRY (PRO -> FLASH)
    attempts = [
        {"model": "gemini-2.0-pro-exp-02-05", "label": "PRO"},
        {"model": "gemini-2.0-flash", "label": "FLASH"}
    ]

    for attempt in attempts:
        try:
            sys.stderr.write(f"[TITANIUM ORACLE] Tentativa via Motor {attempt['label']}...\n")
            cmd = ["gemini", "-m", attempt["model"], "--include-directories", ".", "--output-format", "json", "-p", prompt]

            result = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                cwd=r"D:\neuralclaw",
                shell=True,
                env=safe_env,
                timeout=180
            )

            # Check de Exaustão ou Falha Técnica
            if result.returncode != 0 or "429" in (result.stderr or "") or "RESOURCE_EXHAUSTED" in (result.stderr or ""):
                sys.stderr.write(f"[TITANIUM ORACLE] Erro no motor {attempt['label']}: Rate Limit ou Falha.\n")
                continue # Tenta o próximo motor (Flash)

            if result.stdout.strip():
                try:
                    out_data = json.loads(result.stdout)
                    snapshot_text = out_data.get("text", result.stdout)
                except json.JSONDecodeError:
                    snapshot_text = result.stdout

                with open(snapshot_path, "w", encoding="utf-8") as f:
                    f.write(f"# GEMINI ORACLE DEEP SCAN\n\n{snapshot_text}")
                sys.stderr.write(f"[TITANIUM ORACLE] Sucesso via {attempt['label']}! Snapshot em {snapshot_path}\n")
                return True

        except subprocess.TimeoutExpired:
            sys.stderr.write(f"[TITANIUM ORACLE] Timeout de 45s no motor {attempt['label']}.\n")
            continue
        except Exception as e:
            sys.stderr.write(f"[TITANIUM ORACLE] Falha inesperada no motor {attempt['label']}: {e}\n")
            continue

    # DEGRADAÇÃO GRACIOSA FINAL (SNAPSHOT OFFLINE)
    sys.stderr.write(f"[TITANIUM ORACLE] Falha Total no Oráculo Cloud. Ativando Modo Offline.\n")
    with open(snapshot_path, "w", encoding="utf-8") as f:
        f.write("# GEMINI ORACLE DEEP SCAN\n\n[ORÁCULO OFFLINE] Falha na API (Exaustão total ou Timeout). O contexto profundo não pôde ser gerado via Cloud. Proceda utilizando ferramentas locais.")
    return True

# [OPERAÇÃO EXTERMÍNIO] trigger_visual_scan removida (OCR Legacy Purged).
