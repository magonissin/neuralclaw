import time
import os
import chromadb
from watchdog.events import FileSystemEventHandler
from watchdog.observers import Observer

try:
    # Inicializa o cliente do ChromaDB e pega a collection.
    client = chromadb.PersistentClient(path=r"D:\neuralclaw\chroma_db")
    chroma_collection = client.get_or_create_collection(name="core_memory")
except Exception as e:
    print(f"[TIER 3 INITIALIZATION ERROR] Falha ao conectar ao ChromaDB: {e}")
    chroma_collection = None

class Tier3SyncHandler(FileSystemEventHandler):
    def on_modified(self, event):
        if not event.is_directory and event.src_path.endswith('.md'):
            # Injeção cirúrgica: Lê apenas o arquivo modificado e atualiza o Vetor local
            try:
                time.sleep(0.5) # debounce leve para evitar ler no meio da escrita
                with open(event.src_path, 'r', encoding='utf-8', errors='replace') as f:
                    content = f.read()

                doc_id = event.src_path.split('\\')[-1]
                if chroma_collection:
                    chroma_collection.upsert(
                        documents=[content],
                        ids=[doc_id]
                    )
                    print(f"[TIER 3 SYNC] Vetor atualizado: {doc_id}")
            except Exception as e:
                print(f"[TIER 3 SYNC WARN] Não foi possível atualizar {event.src_path}: {e}")

if __name__ == "__main__":
    print("=== TIER 3 WATCHDOG START (CHROMA SYNC) ===")
    observer = Observer()
    observer.schedule(Tier3SyncHandler(), path=r'D:\neuralclaw\docs', recursive=True)
    observer.start()
    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        observer.stop()
    observer.join()
