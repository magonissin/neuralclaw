import sqlite3
import sys
import json

# Adiciona o path para importar o motor vetorial
sys.path.insert(0, r"D:\neuralclaw\scripts")
from vector_indexer import index_document, CHROMA_DB_PATH
import chromadb

TASK_DB_PATH = r"%USERPROFILE%\.openclaw\workspaces\mvp\database.db"

def heal_vectors():
    print("[HEALER] Iniciando varredura de vetores Ã³rfÃ£os...")
    try:
        conn = sqlite3.connect(TASK_DB_PATH, timeout=10)
        conn.row_factory = sqlite3.Row

        dirty_tasks = conn.execute("SELECT * FROM task_queue WHERE vector_dirty = 1").fetchall()
        if not dirty_tasks:
            print("[HEALER] Sistema 100% SÃ­ncrono. Nenhuma anomalia detectada.")
            return

        client = chromadb.PersistentClient(path=CHROMA_DB_PATH)

        for row in dirty_tasks:
            task_id = row["id"]
            try:
                payload = dict(row)
                doc_id = f"task_{task_id}"
                text_content = json.dumps(payload, ensure_ascii=False)
                metadata = {"task_id": str(task_id), "source": "vector_healer"}

                # Upsert vetorial
                index_document(client, doc_id, text_content, metadata)

                # Sutura a ferida
                conn.execute("UPDATE task_queue SET vector_dirty = 0 WHERE id = ?", (task_id,))
                conn.commit()
                print(f"[HEALER] âœ… Task {task_id} curada e sincronizada.")
            except Exception as e:
                print(f"[HEALER] â Œ Falha ao curar task {task_id}: {e}")
                # A flag permanece 1 para a prÃ³xima rodada
        conn.close()
    except Exception as e:
        print(f"[HEALER_CRITICAL] Falha na malha de cura: {e}", file=sys.stderr)

if __name__ == "__main__":
    heal_vectors()
