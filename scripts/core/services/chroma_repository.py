import sys
import asyncio
import threading

# ═══════════════════════════════════════════════════════════
# CHROMADB SINGLETON — Fase 3: Blindagem de Concorrência
# Padrão: Double-Check Locking (thread-safe, single-process)
# Rationale: Uvicorn :4097 roda workers=1. threading.Lock é suficiente.
# ═══════════════════════════════════════════════════════════

_client = None
_client_lock = threading.Lock()


def get_chroma_client(db_path: str):
    """
    Retorna o Singleton do PersistentClient.
    Instancia apenas uma vez por ciclo de vida do processo FastAPI.
    Thread-safe via double-check locking.
    """
    global _client
    if _client is None:
        with _client_lock:
            if _client is None:
                import chromadb
                from chromadb.config import Settings
                _client = chromadb.PersistentClient(
                    path=db_path,
                    settings=Settings(anonymized_telemetry=False)
                )
    return _client


class ChromaRepository:
    """
    Abstração Injetável da collection do Chroma L3 Vector DB.
    Usa o Singleton `get_chroma_client` para evitar SPOF por concorrência.
    """
    def __init__(self, db_path: str):
        self.db_path = db_path

    async def search_active_rag_async(self, query: str, project_id: str, n_results: int = 5, collection_name: str = "nc_active_rag"):
        """ Envoltório assíncrono para busca de vetores, evitando bloqueio de thread. """
        loop = asyncio.get_running_loop()
        return await loop.run_in_executor(None, self.search_active_rag, query, project_id, n_results, collection_name)

    def search_active_rag(self, query: str, project_id: str, n_results: int = 5, collection_name: str = "nc_active_rag"):
        try:
            from scripts.vector_indexer import dual_search
            
            # Singleton: reutiliza o client já instanciado
            client = get_chroma_client(self.db_path)
            p_filter = {"project_id": project_id} if project_id and project_id != "global" else None
            
            _, results, _ = dual_search(
                client=client, 
                query=query, 
                n_results=n_results, 
                where=p_filter,
                collection_name=collection_name
            )
            
            if not results or not results.get("documents") or not results["documents"][0]:
                return []
            
            blocks = []
            docs = results["documents"][0]
            metas = results["metadatas"][0]

            for i, content in enumerate(docs):
                path = metas[i].get("file_path", "unknown_path")
                
                if any(x in path for x in (".env", ".git", "secrets.json", ".git_pat_encrypted")):
                    continue
                
                if len(content) > 15000:
                    content = content[:5000] + "... (truncated by RAG Guard)"
                
                blocks.append(f"[MEMÓRIA_ATIVA: {path}]\n{content}")
            return blocks
        except Exception as e:
            sys.stderr.write(f"[RAG_ERROR] Fallback silencioso: {str(e)}\n")
            return []
