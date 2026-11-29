# -*- coding: utf-8 -*-
"""
healer_telemetry.py - Pruning Lógico de Telemetria [V105.4]
Doutrina: Absolute Lean | Zero-Guessing | Titanium Resiliência
"""
import chromadb
import time
import sys
import argparse

# Configuração Engessada
DB_PATH = r"D:\neuralclaw\chroma_db"
COLLECTION_NAME = "healer_telemetry"
RETENTION_HOURS = 48
RETENTION_SECONDS = RETENTION_HOURS * 3600

def run_pruning(dry_run=False):
    print(f"[*] INICIANDO PRUNING VETORIAL: {COLLECTION_NAME}")
    print(f"[*] Retenção: {RETENTION_HOURS}h | Dry-run: {dry_run}")

    try:
        client = chromadb.PersistentClient(path=DB_PATH)
        collection = client.get_collection(name=COLLECTION_NAME)

        # 1. Cálculo de Corte
        cutoff_time = int(time.time()) - RETENTION_SECONDS

        # 2. Varredura e Delete
        # Nota: ChromaDB delete via where metadata
        if dry_run:
            # Simulando consulta de rastro
            results = collection.get(where={"timestamp": {"$lt": cutoff_time}})
            count = len(results['ids']) if results['ids'] else 0
            print(f"[!] DRY-RUN: {count} vetores seriam deletados.")
        else:
            # Strike Real
            collection.delete(where={"timestamp": {"$lt": cutoff_time}})
            print(f"✅ OK: Pruning executado. Rastro > {RETENTION_HOURS}h eliminado.")

    except Exception as e:
        sys.stderr.write(f"❌ FALHA NO PRUNING: {e}\n")
        sys.exit(1)

if __name__ == "__main__":
    # Blindagem UTF-8 para Windows (Sutura Low-Level)
    if hasattr(sys.stdout, 'reconfigure'):
        sys.stdout.reconfigure(encoding="utf-8")

    parser = argparse.ArgumentParser(description="NeuralClaw Telemetry Pruner")
    parser.add_argument("--dry-run", action="store_true", help="Simula a deleção")
    args = parser.parse_args()

    run_pruning(dry_run=args.dry_run)
