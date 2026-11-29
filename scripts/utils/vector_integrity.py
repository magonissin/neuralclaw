# -*- coding: utf-8 -*-
"""
vector_integrity.py - Motor de Integridade Física do ChromaDB [V105.4]
Doutrina: Absolute Lean | Zero-Guessing | Titanium Surgery
"""
import sqlite3
import os
import sys

# Caminho absoluto engessado
DB_PATH = r"D:\neuralclaw\chroma_db\chroma.sqlite3"

def run_maintenance():
    # 1. Validação de Escopo Físico (Breathe)
    if not os.path.exists(DB_PATH):
        sys.stderr.write(f"❌ ERRO: Banco de dados não localizado em {DB_PATH}\n")
        sys.exit(1)

    print(f"[*] ATACANDO ENTROPIA EM: {DB_PATH}")

    try:
        # 2. Conexão com Timeout para evitar deadlock (Titanium Protocol)
        conn = sqlite3.connect(DB_PATH, timeout=15.0)
        cursor = conn.cursor()

        # 3. Ciclo de Cirurgia (Sequential Maintenance)

        # A. Limpeza de rastro WAL (Truncate)
        print("[*] Fase 1/3: Truncando WAL Log...")
        cursor.execute("PRAGMA wal_checkpoint(TRUNCATE);")

        # B. Desfragmentação Atômica (Vacuum)
        print("[*] Fase 2/3: Executando VACUUM (Reorganizando metal)...")
        cursor.execute("VACUUM;")

        # C. Otimização de Índices (Optimize)
        print("[*] Fase 3/3: Atualizando estatísticas de busca...")
        cursor.execute("PRAGMA optimize;")

        conn.close()
        print("Manutenção Concluída ✅")

    except sqlite3.OperationalError as e:
        sys.stderr.write(f"❌ ERRO DE METAL (Database Locked): {e}\n")
        sys.stderr.write("Doutrina: O reator está ocupado. Tente o strike em 10 segundos.\n")
        sys.exit(1)
    except Exception as e:
        sys.stderr.write(f"❌ FALHA CATASTRÓFICA: {e}\n")
        sys.exit(1)

if __name__ == "__main__":
    # Blindagem UTF-8 para Windows (Sutura Low-Level)
    if hasattr(sys.stdout, 'reconfigure'):
        sys.stdout.reconfigure(encoding="utf-8")
    run_maintenance()

