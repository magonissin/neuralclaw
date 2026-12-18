import sys
import asyncio
import logging

from ..nc_budget_db import budget_key


class MemoryRepository:
    """
    Abstração para o Knowledge Graph L1 baseado em SQLite.
    Isola os atritos procedurais pesados do dispatcher.
    """
    def __init__(self, db_path: str | None = None):
        self.db_path = db_path # Uso flexível para testes
        
    async def get_l1_context_async(self, project_id: str, max_tokens: int = 170) -> str:
        """ Envoltório assíncrono para extração de triples log. """
        loop = asyncio.get_running_loop()
        return await loop.run_in_executor(None, self.get_l1_context, project_id, max_tokens)

    def get_l1_context(self, project_id: str, max_tokens: int = 170) -> str:
        try:
            from core.nc_kgraph import get_triples
            from core.nc_dialect import compress_for_l1
            
            triples = get_triples(project_id, "consciousness_log")
            if triples:
                raw_log = "\n".join([f"- {obj}" for pred, obj in triples[-15:]])
                return compress_for_l1(raw_log, max_tokens=max_tokens)
        except Exception as e:
            sys.stderr.write(f"[L1_WAKE_UP_ERR] {e}\n")
        return ""

    # [FASE 8] O(1) L2 Immunity Extractor
    async def get_vaccines_async(self, project_id: str, file_path: str) -> str:
        loop = asyncio.get_running_loop()
        return await loop.run_in_executor(None, self.get_vaccines, project_id, file_path)

    def get_vaccines(self, project_id: str, file_path: str) -> str:
        try:
            from core.nc_kgraph import get_connection
            conn = get_connection()
            cursor = conn.cursor()
            
            query = """
            SELECT payload, failure_count 
            FROM vaccines 
            WHERE project_id = ? AND file_path = ? AND priority > 0
            ORDER BY priority * POWER(decay_factor, failure_count) DESC LIMIT 5
            """
            cursor.execute(query, (project_id, file_path))
            rows = cursor.fetchall()
            conn.close()
            
            if not rows: return ""
            
            highest_fail = max(r[1] for r in rows)
            if highest_fail >= 3:
                self._invoke_hermes_internally(file_path)
                
            payload = ""
            for r in rows:
                chunk = f"- {r[0]}\n"
                if len(payload) + len(chunk) > 3200:
                    payload += "... [TRUNCATED THERMAL CHOKE]"
                    break
                payload += chunk
            return payload
        except Exception as e:
            sys.stderr.write(f"[VACCINE_ERR] {e}\n")
            return ""

    def _invoke_hermes_internally(self, file_path: str):
        import httpx
        import threading
        def _fire():
            try:
                payload = {
                    "messages": [{"role": "user", "content": f"/invoke @hermes file:{file_path} Analisar failure_count crítico de vacinas."}]
                }
                key = budget_key("ALPHA-ORCHESTRATOR")
                response = httpx.post(
                    "http://127.0.0.1:4097/api/task/hermes-interceptor",
                    json=payload, headers={"Authorization": f"Bearer {key}"}, timeout=2.0,
                )
                response.raise_for_status()
            except (httpx.HTTPError, RuntimeError) as exc:
                logging.getLogger(__name__).error("Falha ao acionar Hermes: %s", type(exc).__name__)
        threading.Thread(target=_fire, daemon=True).start()

