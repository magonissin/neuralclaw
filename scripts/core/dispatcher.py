import sys
import os
import json

# Normalização de Path (Soberania Diamante)
BASE_DIR = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
SCRIPTS_DIR = os.path.join(BASE_DIR, "scripts")

for p in (BASE_DIR, SCRIPTS_DIR):
    if p not in sys.path: sys.path.insert(0, p)

from core.lib.message_processor import process_messages
from core.lib.sniper import inject_omega_routing

from config.settings import WINDOW_SIZE, NC_RAG_ENABLED, RAG_QUERY_N
import hashlib

def fetch_rag_fragments(user_text, n=5):
    """
    [NC-03] Hook Cirúrgico: Busca fragmentos no ChromaDB.
    Doutrina: Titanium | Absolute Lean.
    """
    try:
        import chromadb
        from chromadb.config import Settings
        from scripts.vector_indexer import dual_search
        
        db_path = os.path.join(BASE_DIR, "chroma_db").replace("\\", "/")
        client = chromadb.PersistentClient(path=db_path, settings=Settings(anonymized_telemetry=False))
        
        # Detecção de Projeto (Heurística Lean):
        # Tenta achar tag /projeto NOME ou deduzir NeuralClaw
        p_filter = None
        if "/projeto " in user_text.lower():
            import re
            m = re.search(r"/projeto\s+(\w+)", user_text.lower())
            if m: p_filter = {"project_id": m.group(1)}

        # Dual Search: Retorna (engine, results, latency)
        # Se p_filter for None, busca globalmente
        _, results, _ = dual_search(
            client=client, 
            query=user_text, 
            n_results=n, 
            where=p_filter,
            collection_name="nc_active_rag"
        )
        
        if not results or not results.get("documents") or not results["documents"][0]:
            return []
        
        blocks = []
        docs = results["documents"][0]
        metas = results["metadatas"][0]

        for i, content in enumerate(docs):
            path = metas[i].get("file_path", "unknown_path")
            
            # 1. PathGuard: Validação rápida de path
            if any(x in path for x in (".env", ".git", "secrets.json", ".git_pat_encrypted")):
                continue
            
            # 2. Token Limit (Hard Shell): Truncar fragmentos muito densos
            if len(content) > 15000: # ~3.5k tokens
                content = content[:5000] + "... (truncated by RAG Guard)"
            
            blocks.append(f"[MEMÓRIA_ATIVA: {path}]\n{content}")
        return blocks
    except Exception as e:
        sys.stderr.write(f"[RAG_ERROR] Fallback silencioso: {str(e)}\n")
        return []

def main():
    sys.stdin.reconfigure(encoding='utf-8')
    sys.stderr.write(f"[BOOT] Dispatcher online | WINDOW_SIZE: {WINDOW_SIZE} | RAG_ENABLED: {NC_RAG_ENABLED} | RAG_QUERY: {RAG_QUERY_N}\n")
    if NC_RAG_ENABLED:
        sys.stderr.write("[TELEMETRIA] RAG_HOOK_INSTALLED: True\n")
    else:
        sys.stderr.write("[TELEMETRIA] RAG_HOOK_INSTALLED: False (Standby)\n")

    try:
        input_data = sys.stdin.read()
        if not input_data.strip(): sys.exit(0)
        payload = json.loads(input_data)
    except: sys.exit(1)

    messages = payload.get("messages", [])
    if not messages:
        print(json.dumps(payload))
        sys.exit(0)

    # 1. Sanitizer Engine
    messages = process_messages(messages)

    # 2. Extrator de Entropia (User Text)
    last_msg = messages[-1]
    user_text = ""
    if isinstance(last_msg.get("content"), str):
        user_text = last_msg["content"]
    elif isinstance(last_msg.get("content"), list):
        user_text = "".join([b.get("text", "") for b in last_msg["content"] if b.get("type") == "text"])

    # 2.5 Hook RAG Ativo (Fase L0 -> L1 -> L3)
    if NC_RAG_ENABLED and user_text.strip():
        sys.stderr.write(f"[RAG_HIT] Boot Contextual para: {user_text[:50]}...\n")
        
        # Deduz Project ID
        p_filter = "global"
        import re
        m = re.search(r"/projeto\s+(\w+)", user_text.lower())
        if m: p_filter = m.group(1)

        # L1 Wake-Up Protocol (Ouro do MemPalace)
        l1_payload = ""
        try:
            from core.nc_kgraph import get_triples
            from core.nc_dialect import compress_for_l1
            
            triples = get_triples(p_filter, "consciousness_log")
            if triples:
                # Otimiza e abrevia em até 170 tokens
                raw_log = "\n".join([f"- {obj}" for pred, obj in triples[-15:]]) # Seleciona os 15 mais recentes
                l1_payload = compress_for_l1(raw_log, max_tokens=170)
        except Exception as e:
            sys.stderr.write(f"[L1_WAKE_UP_ERR] {e}\n")

        # L3 Deep Search Verbatim
        fragments = fetch_rag_fragments(user_text, n=RAG_QUERY_N)
        
        # Consolida Boot no System Prompt
        rag_context = "### L0: DOUTRINA TITANIUM (NEURALCLAW)\nVocê age com O(1) Cognitive. Foco Direto. Zero Overengineering.\n\n"
        if l1_payload:
            rag_context += f"### L1: WAKE-UP LOGS (AAAK)\n{l1_payload}\n\n"
            
        if fragments:
            rag_context += "### L3: VERBATIM LAYER (CHROMA)\n" + "\n\n".join(fragments)
            
        messages.insert(0, {"role": "system", "content": rag_context})
        sys.stderr.write(f"[RAG_SUCCESS] Boot Injetado (L1={bool(l1_payload)}, L3={len(fragments)})\n")

    # 3. OMEGA ROUTING (Sniper + Nexus)
    messages = inject_omega_routing(messages, user_text)

    payload["messages"] = messages
    payload["reasoning"] = {"exclude": True}

    print(json.dumps(payload))
    sys.exit(0)

if __name__ == "__main__":
    main()
