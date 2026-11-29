import os
import json
import subprocess
import sqlite3
import time

BASE_DIR = r"D:\neuralclaw"
INGRESSO_DIR = os.path.join(BASE_DIR, "staging", "ingresso")
UFRJ_DIR = os.path.join(INGRESSO_DIR, "ufrj", "legislation")
NEXUS_DIR = os.path.join(INGRESSO_DIR, "nexus_saas", "marketing")
DB_PATH = os.path.join(BASE_DIR, "database", "litellm_budget.db")

def write_manifest(target_dir, project_id, hall):
    os.makedirs(target_dir, exist_ok=True)
    manifest_path = os.path.join(target_dir, "manifest.json")
    with open(manifest_path, "w", encoding="utf-8") as f:
        json.dump({"project_id": project_id, "hall": hall}, f, indent=2)

def get_budget(alias):
    try:
        conn = sqlite3.connect(DB_PATH)
        cur = conn.cursor()
        cur.execute("SELECT current_spend FROM budgets WHERE key_alias = ?", (alias,))
        row = cur.fetchone()
        conn.close()
        return row[0] if row else 0.0
    except Exception:
        return 0.0

def main():
    print("[MASS INGESTION] Inicializando Silos de DNA...")
    
    # Escreve manifestos de precedência absoluta
    write_manifest(UFRJ_DIR, "ufrj_law", "legislation")
    write_manifest(NEXUS_DIR, "nexus_marketing", "marketing")
    
    # Captura snapshot financeiro prévio
    pre_cost = get_budget("ORACLE-RAG")
    print(f"[BUDGET PRE-FLIGHT] ORACLE-RAG: ${pre_cost:.4f}")
    
    # Invocação sequencial do motor principal
    print("[EXEC] Disparando motor lazy_ingest.py --funnel")
    cmd = [os.path.join(os.environ.get("LOCALAPPDATA"), "Programs", "Python", "Python313", "python.exe"), 
           os.path.join(BASE_DIR, "scripts", "core", "lazy_ingest.py"), "--funnel"]
    
    try:
        # Usa subprocess.run de forma bloqueante (sequencial)
        result = subprocess.run(cmd, capture_output=True, text=True, check=True)
        # Extrai logs
        for line in result.stderr.splitlines():
            if "[✅ DONE]" in line or "total_chunks" in line:
                print(line)
    except subprocess.CalledProcessError as e:
        print(f"[ERRO] O motor falhou: {e}")
        print(e.stderr)
    
    # Captura snapshot pós-operação
    post_cost = get_budget("ORACLE-RAG")
    diff = post_cost - pre_cost
    
    print("\n--- LAUDO DE HIDRATAÇÃO ---")
    print("[TELEMETRIA] Arquivos movidos automaticamente para staging/processed/ pelo motor.")
    print(f"[FINANCEIRO] Gasto Total da Operação: ${diff:.4f}")
    print(f"[FINANCEIRO] Saldo Acumulado (ORACLE-RAG): ${post_cost:.4f}")

if __name__ == "__main__":
    main()
