"""
[NC-05] NeuralClaw Knowledge Graph - Verdade Temporal O(1)
Doutrina: Titanium | Absolute Lean
Filosofia MemPalace-SOTA: Tríades + Lock Transacional (BEGIN IMMEDIATE)
"""

import sqlite3
import os
import time
from typing import List, Tuple, Optional

# Mesma raiz do DB principal
DB_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "chroma_db", "nc_memory.db")

def get_connection():
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
    conn = sqlite3.connect(DB_PATH, timeout=20) # 20s timeout compensa locked threads sem explodir rápido
    conn.execute("PRAGMA journal_mode=WAL")
    return conn

def init_db():
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS triples (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            project_id TEXT NOT NULL,
            subject TEXT NOT NULL,
            predicate TEXT NOT NULL,
            object TEXT NOT NULL,
            valid_from REAL NOT NULL,
            valid_to REAL DEFAULT NULL
        )
    """)
    # A Mágica do Oráculo O(1)
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_temporal ON triples(subject, valid_from, valid_to)")
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_project ON triples(project_id)")
    conn.commit()
    conn.close()

def add_triple(project_id: str, subject: str, predicate: str, object_val: str):
    """Injeta conhecimento na linha do tempo. Diários de agentes usam isso."""
    conn = get_connection()
    try:
        conn.execute("BEGIN IMMEDIATE") # Trava cirúrgica Writers-Only
        now = time.time()
        conn.execute(
            "INSERT INTO triples (project_id, subject, predicate, object, valid_from) VALUES (?, ?, ?, ?, ?)",
            (project_id, subject, predicate, object_val, now)
        )
        conn.commit()
    except Exception as e:
        conn.rollback()
        raise e
    finally:
        conn.close()

def invalidate_by_source(project_id: str, subject: str):
    """Garante o Garbage Collection. Arquivos físicos deletados cortam nós orfãos no Grafo."""
    conn = get_connection()
    try:
        conn.execute("BEGIN IMMEDIATE")
        now = time.time()
        conn.execute(
            "UPDATE triples SET valid_to = ? WHERE project_id = ? AND subject = ? AND valid_to IS NULL",
            (now, project_id, subject)
        )
        conn.commit()
    except Exception as e:
        conn.rollback()
        raise e
    finally:
        conn.close()

def get_triples(project_id: str, subject: str, as_of: Optional[float] = None) -> List[Tuple]:
    """Recupera o conhecimento ativo de uma entidade. Otimizado pelo idx_temporal."""
    conn = get_connection()
    cursor = conn.cursor()
    query = "SELECT predicate, object FROM triples WHERE project_id = ? AND subject = ?"
    params = [project_id, subject]
    
    if as_of is None:
        as_of = time.time()
        
    query += " AND valid_from <= ? AND (valid_to IS NULL OR valid_to > ?)"
    params.extend([as_of, as_of])
    
    cursor.execute(query, params)
    rows = cursor.fetchall()
    conn.close()
    return rows

def diary_write(project_id: str, author: str, content: str):
    """Ferramenta MCP para os motores (Dragon, Archie) escreverem insights absolutos."""
    add_triple(project_id, "consciousness_log", f"entry_by_{author}", content)


# Inicializa esquema no momento do import
init_db()
