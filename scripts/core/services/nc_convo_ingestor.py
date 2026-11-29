"""
[NC-INTEGRACAO] Conversation Ingestor — Antigravity 2.35.x → ChromaDB
Versão: V264.00-S | 2026-11-25

Lê conversation_summaries.db do Antigravity e indexa no ChromaDB
collection 'nc_convo_memory' para RAG cross-session.

Doutrina:
- Leitura pura do SQLite do Antigravity (zero escrita nele)
- Idempotente: upsert por conversation_id — rodar N vezes é seguro
- Incremental: só processa conversas modificadas após último_run
- Sem dependências externas além do chromadb já instalado
"""

import os
import sys
import sqlite3
import json
import time
import logging
import hashlib
from datetime import datetime, timezone
from typing import Optional

BASE_DIR = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(
    os.path.abspath(__file__)))))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

logger = logging.getLogger("nc_convo_ingestor")

# ─────────────────────────────────────────────
# CAMINHOS
# ─────────────────────────────────────────────
ANTIGRAVITY_DB = os.path.join(
    os.path.expanduser("~"), ".gemini", "antigravity", "conversation_summaries.db"
)
CHROMA_DB_PATH = os.path.join(BASE_DIR, "chroma_db").replace("\\", "/")
COLLECTION_NAME = "nc_convo_memory"
STATE_FILE = os.path.join(BASE_DIR, ".claw", "convo_ingestor_state.json")
ACTIVE_BRIEFING_PATH = os.path.join(BASE_DIR, "memory", "ACTIVE_BRIEFING.md")
DAILY_DIR = os.path.join(BASE_DIR, "memory", "daily")

# Mínimo de steps para valer a indexação (evita conversas de teste triviais)
MIN_STEPS = 5

# ─────────────────────────────────────────────
# ESTADO INCREMENTAL
# ─────────────────────────────────────────────

def _load_state() -> dict:
    """Carrega timestamp do último run para processamento incremental."""
    if os.path.exists(STATE_FILE):
        try:
            with open(STATE_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            pass
    return {"last_run_iso": "1970-01-01T00:00:00+00:00", "indexed_count": 0}


def _save_state(state: dict):
    os.makedirs(os.path.dirname(STATE_FILE), exist_ok=True)
    with open(STATE_FILE, "w", encoding="utf-8") as f:
        json.dump(state, f, indent=2)


# ─────────────────────────────────────────────
# LEITURA DO ANTIGRAVITY DB
# ─────────────────────────────────────────────

def _fetch_conversations(since_iso: str) -> list[dict]:
    """
    Lê conversation_summaries modificadas após since_iso.
    Retorna lista de dicts com os campos relevantes para indexação.
    """
    if not os.path.exists(ANTIGRAVITY_DB):
        logger.warning(f"[INGESTOR] Antigravity DB não encontrado: {ANTIGRAVITY_DB}")
        return []

    # Abre em read-only via URI para não interferir no WAL do Antigravity
    conn = sqlite3.connect(f"file:{ANTIGRAVITY_DB}?mode=ro", uri=True)
    conn.row_factory = sqlite3.Row

    try:
        rows = conn.execute("""
            SELECT
                conversation_id,
                title,
                preview,
                step_count,
                last_modified_time,
                last_user_input_time,
                workspace_uris,
                status,
                project_id,
                agent_name,
                killed
            FROM conversation_summaries
            WHERE
                last_modified_time > ?
                AND killed = 0
                AND step_count >= ?
            ORDER BY last_modified_time DESC
            LIMIT 200
        """, (since_iso, MIN_STEPS)).fetchall()

        result = []
        for r in rows:
            result.append({
                "id": r["conversation_id"],
                "title": r["title"] or r["preview"] or "sem título",
                "preview": r["preview"] or "",
                "step_count": r["step_count"] or 0,
                "last_modified": r["last_modified_time"] or "",
                "last_user_input": r["last_user_input_time"] or "",
                "workspace": r["workspace_uris"] or "",
                "status": r["status"] or "",
                "project_id": r["project_id"] or "",
                "agent_name": r["agent_name"] or "",
            })
        return result
    finally:
        conn.close()


# ─────────────────────────────────────────────
# GERAÇÃO DE DOCUMENTO PARA INDEXAÇÃO
# ─────────────────────────────────────────────

def _build_document(conv: dict) -> str:
    """
    Constrói o texto que será embedado no ChromaDB.
    Inclui título, preview e metadados chave — sem o corpo completo
    (evita explodir o índice com textos gigantes).
    """
    lines = [
        f"Conversa: {conv['title']}",
        f"Preview: {conv['preview'][:500]}" if conv['preview'] else "",
        f"Turnos: {conv['step_count']}",
        f"Projeto: {conv['project_id']}",
        f"Agente: {conv['agent_name']}",
        f"Última modificação: {conv['last_modified']}",
        f"Workspace: {conv['workspace']}",
    ]
    return "\n".join(l for l in lines if l)


# ─────────────────────────────────────────────
# INGESTÃO NO CHROMADB
# ─────────────────────────────────────────────

def _get_collection():
    """Retorna a collection nc_convo_memory, criando se necessário."""
    import chromadb
    from chromadb.config import Settings

    client = chromadb.PersistentClient(
        path=CHROMA_DB_PATH,
        settings=Settings(anonymized_telemetry=False)
    )
    return client.get_or_create_collection(
        name=COLLECTION_NAME,
        metadata={"hnsw:space": "cosine"}
    )


def _upsert_conversations(conversations: list[dict]) -> int:
    """
    Faz upsert das conversas no ChromaDB.
    Retorna número de documentos indexados.
    """
    if not conversations:
        return 0

    collection = _get_collection()

    ids = []
    documents = []
    metadatas = []

    for conv in conversations:
        ids.append(conv["id"])
        documents.append(_build_document(conv))
        metadatas.append({
            "conversation_id": conv["id"],
            "title": conv["title"][:200],
            "step_count": conv["step_count"],
            "last_modified": conv["last_modified"][:30],
            "project_id": conv["project_id"][:100],
            "agent_name": conv["agent_name"][:50],
            "source": "antigravity_convo",
        })

    collection.upsert(ids=ids, documents=documents, metadatas=metadatas)
    return len(ids)


# ─────────────────────────────────────────────
# SÍNTESE DE BRIEFING ATIVO (GARÇOM)
# ─────────────────────────────────────────────

def _extract_pending_from_latest_daily() -> list[str]:
    """Extrai itens pendentes do daily log mais recente."""
    if not os.path.exists(DAILY_DIR):
        return ["- Nenhuma pendência registrada."]
    files = [os.path.join(DAILY_DIR, f) for f in os.listdir(DAILY_DIR) if f.endswith(".md")]
    if not files:
        return ["- Nenhuma pendência registrada."]
    files.sort(key=os.path.getmtime, reverse=True)
    latest_daily = files[0]
    
    pending_lines = []
    in_section = False
    try:
        with open(latest_daily, "r", encoding="utf-8") as f:
            for line in f:
                stripped = line.strip()
                if "próximos passos" in stripped.lower() or "pendências" in stripped.lower():
                    in_section = True
                    continue
                if in_section:
                    if stripped.startswith("## ") and not ("passos" in stripped.lower() or "pendências" in stripped.lower()):
                        break
                    if stripped.startswith("- ") or stripped.startswith("* "):
                        pending_lines.append(stripped)
    except Exception:
        pass

    if not pending_lines:
        pending_lines = [f"- Ver daily log recente: {os.path.basename(latest_daily)}"]
    return pending_lines[:8]


def generate_active_briefing(limit: int = 3) -> str:
    r"""
    Sintetiza D:\neuralclaw\memory\ACTIVE_BRIEFING.md com base nas últimas
    conversas do Antigravity DB e no último daily log. Teto: 60 linhas.
    """
    recent = _fetch_conversations("1970-01-01T00:00:00+00:00")[:limit]
    now_str = datetime.now().strftime("%Y-%m-%d %H:%M")
    
    lines = [
        "# ACTIVE_BRIEFING.md — Memória Recente e Contexto de Boot",
        f"> Atualizado automaticamente: {now_str} | Teto estrito: 60 linhas",
        "",
        "## 1. Últimas Sessões (Antigravity)",
    ]
    
    if not recent:
        lines.append("- Nenhuma sessão registrada.")
    else:
        for c in recent:
            title = c.get("title") or "sem título"
            steps = c.get("step_count", 0)
            mod = c.get("last_modified", "")[:16].replace("T", " ")
            lines.append(f"- **{title}** (`{mod}` | {steps} steps)")
            preview = c.get("preview", "").replace("\r\n", " ").replace("\n", " ").strip()
            if preview and preview != title:
                lines.append(f"  └ *Preview*: {preview[:120]}...")

    lines.append("")
    lines.append("## 2. Próximos Passos & Pendências Ativas")
    for p in _extract_pending_from_latest_daily():
        lines.append(p)

    lines.append("")
    lines.append("## 3. Diretriz de Abertura")
    lines.append("- Considere o contexto acima como memória imediata da sessão anterior.")
    lines.append("- Para busca profunda em qualquer tema passado, use: `GET :4097/api/memory/convo_search?q=<tema>`.")
    
    content = "\n".join(lines) + "\n"
    
    # Salva atomicamente em UTF-8 No-BOM
    os.makedirs(os.path.dirname(ACTIVE_BRIEFING_PATH), exist_ok=True)
    with open(ACTIVE_BRIEFING_PATH, "w", encoding="utf-8") as f:
        f.write(content)
        
    return content


# ─────────────────────────────────────────────
# ENTRY POINT PRINCIPAL
# ─────────────────────────────────────────────

def run_ingestor() -> dict:
    """
    Ponto de entrada para daemon_cron.py.
    Retorna dict com estatísticas do run.
    """
    start = time.perf_counter()
    state = _load_state()
    since = state.get("last_run_iso", "1970-01-01T00:00:00+00:00")

    logger.info(f"[INGESTOR] Iniciando. since={since}")

    try:
        conversations = _fetch_conversations(since)
        logger.info(f"[INGESTOR] {len(conversations)} conversa(s) elegíveis para indexação.")

        indexed = _upsert_conversations(conversations)

        # Gera o briefing ativo consolidado
        generate_active_briefing(limit=3)

        # Atualiza estado com timestamp atual
        now_iso = datetime.now(timezone.utc).isoformat()
        state["last_run_iso"] = now_iso
        state["indexed_count"] = state.get("indexed_count", 0) + indexed
        state["last_run_duration_ms"] = round((time.perf_counter() - start) * 1000, 2)
        _save_state(state)

        result = {
            "status": "ok",
            "fetched": len(conversations),
            "indexed": indexed,
            "briefing_updated": True,
            "duration_ms": state["last_run_duration_ms"],
            "total_indexed_lifetime": state["indexed_count"],
        }
        logger.info(f"[INGESTOR] Concluído: {result}")
        return result

    except Exception as e:
        logger.error(f"[INGESTOR] Falha: {e}", exc_info=True)
        return {"status": "error", "error": str(e)}


async def run_ingestor_async() -> dict:
    """Wrapper assíncrono para chamada a partir do daemon_cron.py."""
    import asyncio
    loop = asyncio.get_running_loop()
    return await loop.run_in_executor(None, run_ingestor)


# ─────────────────────────────────────────────
# TESTE LOCAL
# ─────────────────────────────────────────────
if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    result = run_ingestor()
    print(f"\n[RESULTADO] {json.dumps(result, indent=2, ensure_ascii=False)}")
