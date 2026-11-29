import os
import sqlite3

_DB_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), ".claw")
_DB_PATH = os.path.join(_DB_DIR, "causal_memory.db")

def run_sweeper():
    """
    Executa a Condensação Matemática do Grafo Causal (Redução Transitiva).
    Protege a integridade não apagando eventos, mas criando uma View/Summary das arestas úteis.
    """
    print("[SWEEPER] Inicializando Condensação Matemática (WITH RECURSIVE)...")
    if not os.path.exists(_DB_PATH):
        print("[SWEEPER] Banco causal_memory.db não encontrado. Cancelando.")
        return

    conn = sqlite3.connect(_DB_PATH)

    # O Ouro SOTA: Criação de Tabela Sumarizada usando CTE Recursive
    # Conecta as arestas raiz às modificações finais, omitindo passos intermediários
    # para a interface purificada, sem adulterar o log bruto da história.
    query = """
    CREATE TABLE IF NOT EXISTS causal_edges_summary AS
    WITH RECURSIVE node_chain AS (
        SELECT event_id as root_event, chunk_id, previous_event_id, 1 as depth
        FROM causal_events
        WHERE previous_event_id IS NULL OR previous_event_id NOT IN (
            SELECT event_id FROM causal_events WHERE chunk_id = causal_events.chunk_id
        )

        UNION ALL

        SELECT nc.root_event, c.chunk_id, c.previous_event_id, nc.depth + 1
        FROM causal_events c
        JOIN node_chain nc ON nc.previous_event_id = c.event_id
        WHERE c.chunk_id = nc.chunk_id
    )
    SELECT * FROM node_chain;
    """

    try:
        conn.execute("DROP TABLE IF EXISTS causal_edges_summary")
        conn.execute(query)
        conn.commit()
        print("[SWEEPER] Condensação Concluída.")
    except Exception as e:
        print(f"[SWEEPER_ERROR] Falha na compressão CTE: {e}")
    finally:
        conn.close()

    # [FASE 10] Obsolescência Biológica das Vacinas (O(1) Decay)
    # Vacinas residem em chroma_db/nc_memory.db (nc_kgraph.py → init_db).
    # Conexão INDEPENDENTE com WAL para não bloquear leitores concorrentes.
    _BASE = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    _KGRAPH_DB = os.path.join(_BASE, "chroma_db", "nc_memory.db")
    if not os.path.exists(_KGRAPH_DB):
        print("[SWEEPER_WARN] nc_memory.db não encontrado. Decay de vacinas ignorado.")
        return

    print("[SWEEPER] Executando Obsolescência Biológica de Imunidade (Decay)...")
    vconn = sqlite3.connect(_KGRAPH_DB, timeout=10)
    try:
        vconn.execute("PRAGMA journal_mode=WAL")
        vconn.execute("PRAGMA busy_timeout=10000")
        vconn.execute("UPDATE vaccines SET priority = priority - 5.0 WHERE is_immutable = 0 AND priority > 0")
        vconn.execute("DELETE FROM vaccines WHERE priority <= 0 AND is_immutable = 0")
        vconn.commit()
        print("[SWEEPER] Decay Concluído.")
    except Exception as e:
        print(f"[SWEEPER_ERROR] Falha no Decay de Vacinas: {e}")
    finally:
        vconn.close()

if __name__ == "__main__":
    run_sweeper()
