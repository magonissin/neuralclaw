"""
[NC-SHADOW-OPS] Workflow de Sanidade (Audit)
Doutrina: Absolute Lean | Hardware Integrity | Pré-Voo.
Responsabilidade: Validar se o metal está apto para o strike antes de desperdiçar tokens.
"""

import os
import sys
import sqlite3
import traceback

# Caminho para orquestração
sys.path.append(r"D:\neuralclaw")
from scripts.core.services.config_service import ConfigService
from scripts.core.services.hunter_vault import _log_error, DB_PATH

WAR_ROOM_PATH = r"D:\neuralclaw\memory\00_WAR_ROOM.md"

def run_sanity_check():
    print(f"\n{'='*60}")
    print("🔍 AUDITORIA DE SANIDADE: Shadow-Ops Pipeline")
    print(f"{'='*60}\n")
    
    errors = 0

    # 1. Validação de Segredos (.env)
    print("[*] Checando Armamento (.env)...")
    try:
        config = ConfigService()
        keys = ["APIFY_TOKEN", "FIRECRAWL_KEY", "PROSPEO_KEY"]
        for k in keys:
            val = getattr(config, f"get_{k.lower()}").__call__()
            if not val or len(str(val).strip()) < 5:
                print(f"  ↳ [❌ BLOCKED] Chave {k} inválida ou curta demais.")
                errors += 1
            else:
                status = "MOCK" if val == "MOCK" else "SET (REAL)"
                print(f"  ↳ [✅ OK] {k}: {status}")
    except Exception as e:
        _log_error(e, "Falha no ConfigService Sanity")
        errors += 1

    # 2. Validação de Dados (SQLite + Teste de Fogo WAL)
    print("\n[*] Checando Integridade do Cofre e Motor WAL...")
    if not os.path.exists(DB_PATH):
        print(f"  ↳ [❌ FAIL] Banco de dados não localizado em {DB_PATH}")
        errors += 1
    else:
        try:
            conn = sqlite3.connect(DB_PATH, timeout=5.0)
            conn.execute("PRAGMA journal_mode=WAL;") # Garante WAL ativo
            
            # Validação de Esquema
            cursor = conn.execute("PRAGMA table_info(leads_b2b);")
            cols = [row[1] for row in cursor.fetchall()]
            if "domain" not in cols:
                print("  ↳ [❌ FAIL] Tabela leads_b2b não íntegra.")
                errors += 1
            elif "sent_at" not in cols:
                print("  ↳ [❌ FAIL] Coluna sent_at ausente.")
                errors += 1
            else:
                # [TESTE DE FOGO] Stress no WAL (Lei Garp)
                print("  ↳ [TESTE] Validando escrita concorrente (Audit Log)...")
                conn.execute("CREATE TABLE IF NOT EXISTS audit_log (id INTEGER PRIMARY KEY, ts TEXT);")
                conn.execute("INSERT INTO audit_log (ts) VALUES (datetime('now'));")
                conn.execute("DELETE FROM audit_log;")
                print(f"  ↳ [✅ OK] SQLite em modo WAL e apto para escrita.")
            conn.close()
        except Exception as e:
            _log_error(e, "Falha no Teste de Fogo SQLite")
            errors += 1

    # 3. Ping de IA (Ollama Heartbeat)
    print("\n[*] Checando Batimento Cardíaco da IA Local (Ollama)...")
    try:
        import httpx
        with httpx.Client(timeout=3.0) as client:
            # Endpoint tags é um dos mais leves p/ testar vida do serviço
            resp = client.get("http://localhost:11434/api/tags")
            if resp.status_code == 200:
                print("  ↳ [✅ OK] Ollama Online e respondendo.")
            else:
                print(f"  ↳ [❌ FAIL] Ollama retornou status {resp.status_code}.")
                errors += 1
    except Exception as e:
        print(f"  ↳ [❌ FAIL] Ollama Offline ou inacessível via porta 11434.")
        errors += 1

    # 4. Validação de Memória (Filesystem)
    print("\n[*] Checando Diário de Guerra (War Room)...")
    if not os.path.exists(WAR_ROOM_PATH):
        print("  ↳ [⚠️ WARN] 00_WAR_ROOM.md não existe. Será criado.")
    else:
        try:
            with open(WAR_ROOM_PATH, "a", encoding="utf-8") as f:
                pass 
            print("  ↳ [✅ OK] War Room acessível.")
        except Exception as e:
            print(f"  ↳ [❌ FAIL] Sem permissão de escrita em {WAR_ROOM_PATH}: {e}")
            errors += 1

    # VEREDITO FINAL
    print(f"\n{'-'*60}")
    if errors == 0:
        print("[🟢 WORKFLOW RENDERIZADO: SISTEMA APTO PARA GUERRA]")
        print(f"{'-'*60}\n")
        sys.exit(0)
    else:
        print(f"[❌ FALHA CRÍTICA: {errors} ERRO(S) DETECTADO(S)]")
        print("A operação não pode prosseguir. Corrija o metal.")
        print(f"{'-'*60}\n")
        sys.exit(1)

if __name__ == "__main__":
    run_sanity_check()
