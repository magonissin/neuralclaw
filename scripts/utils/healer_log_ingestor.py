# -*- coding: utf-8 -*-
"""
healer_log_ingestor.py - Ingestor Delta de Telemetria do Healer
Doutrina Titanium: Stateful Tail via .offset. Lê novas linhas e as envia como vetores.
"""
import sys
import os
import time

sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..')))
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

import chromadb
try:
    from scripts.vector_indexer import CHROMA_DB_PATH, index_document
except ImportError as e:
    sys.stderr.write(f"ERRO DE IMPORTAÇÃO: {e}\n")
    sys.exit(1)

LOG_FILE = r"D:\neuralclaw\logs\healer.log"
OFFSET_FILE = r"D:\neuralclaw\logs\healer.log.offset"

def process_new_lines():
    if not os.path.exists(LOG_FILE):
        print(f"Log não encontrado: {LOG_FILE}")
        return

    offset = 0
    if os.path.exists(OFFSET_FILE):
        try:
            with open(OFFSET_FILE, "r") as f:
                offset = int(f.read().strip())
        except ValueError:
            pass

    client = chromadb.PersistentClient(path=CHROMA_DB_PATH)
    new_offset = offset
    processed_count = 0

    with open(LOG_FILE, "r", encoding="utf-8", errors="ignore") as f:
        f.seek(offset)
        for line in f:
            line = line.strip()
            if not line:
                continue

            # Extrair timestamp simples
            timestamp = str(int(time.time()))
            if line.startswith("["):
                end_idx = line.find("]")
                if end_idx != -1:
                    timestamp = line[1:end_idx].replace(" ", "_").replace(":", "-")

            doc_id = f"healer_{timestamp}_{processed_count}"
            metadata = {
                "source": "healer.log",
                "type": "telemetry",
                "raw_timestamp": timestamp
            }

            print(f"Indexando telemetria: {line[:50]}...")
            try:
                res = index_document(client, doc_id, line, metadata, target_collection="telemetry")
                if "FAILED" not in res:
                    processed_count += 1
            except Exception as e:
                print(f"Erro ao indexar {doc_id}: {e}")

        new_offset = f.tell()

    if new_offset > offset:
        with open(OFFSET_FILE, "w") as f:
            f.write(str(new_offset))
        print(f"Ingestão concluída. {processed_count} logs anexados (offset {new_offset}).")
    else:
        print("Nenhum log novo para ingestão.")

if __name__ == "__main__":
    process_new_lines()
