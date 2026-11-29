"""
[NC-FASE3] Causal Memory — Motor de Persistência Causal (SQLite)
Doutrina: Absolute Lean | Zero Dependências Externas
Padrão: Singleton de Conexão + run_in_executor para async

Caminho do banco: D:\\neuralclaw\\.claw\\causal_memory.db
"""
import sys
import os
import json
import sqlite3
import hashlib
import time
import asyncio
import threading
import functools
import random
import ast as _ast

# ═══════════════════════════════════════════════════════════
# RESILIÊNCIA CONCORRENTE: RETRY COM BACKOFF & JITTER
# ═══════════════════════════════════════════════════════════

def sqlite_retry(max_retries: int = 5, base_delay: float = 0.05, max_delay: float = 0.5):
    """
    Decorator de resiliência para operações SQLite concorrentes multi-processo.
    Captura sqlite3.OperationalError (database is locked / busy) e executa
    retry com backoff exponencial e jitter aleatório.
    """
    def decorator(func):
        @functools.wraps(func)
        def wrapper(*args, **kwargs):
            last_err = None
            for attempt in range(max_retries):
                try:
                    return func(*args, **kwargs)
                except sqlite3.OperationalError as e:
                    err_msg = str(e).lower()
                    if "locked" in err_msg or "busy" in err_msg:
                        last_err = e
                        delay = min(max_delay, base_delay * (2 ** attempt)) + random.uniform(0.01, 0.05)
                        time.sleep(delay)
                    else:
                        raise
            if last_err:
                raise last_err
        return wrapper
    return decorator

# ═══════════════════════════════════════════════════════════
# SINGLETON DE CONEXÃO SQLite (Thread-Safe)
# ═══════════════════════════════════════════════════════════

_DB_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(
    os.path.abspath(__file__))))), ".claw")
_DB_PATH = os.path.join(_DB_DIR, "causal_memory.db")

_conn = None
_conn_lock = threading.Lock()  # Guards: criação do singleton + escritas concorrentes


def _get_conn() -> sqlite3.Connection:
    """Retorna o Singleton da conexão SQLite. Cria o diretório e as tabelas no primeiro acesso."""
    global _conn
    if _conn is None:
        with _conn_lock:
            if _conn is None:
                os.makedirs(_DB_DIR, exist_ok=True)
                _conn = sqlite3.connect(_DB_PATH, check_same_thread=False)
                # V260.54-S: PRAGMAs de resiliência para concorrência multi-processo
                _conn.execute("PRAGMA journal_mode=WAL")          # WAL: readers não bloqueiam writers
                _conn.execute("PRAGMA synchronous=NORMAL")        # Grupo de transação — sem fsync por op
                _conn.execute("PRAGMA mmap_size=134217728")        # 128MB — calibrado ao banco físico (45KB atual)
                _conn.execute("PRAGMA busy_timeout=30000")        # 30s de espera antes de SQLITE_BUSY
                _init_schema(_conn)
    return _conn


@sqlite_retry(max_retries=5)
def _init_schema(conn: sqlite3.Connection):
    """Cria as tabelas e índices se não existirem."""
    conn.executescript("""
        CREATE TABLE IF NOT EXISTS causal_events (
            event_id          TEXT PRIMARY KEY,
            chunk_id          TEXT NOT NULL,
            previous_event_id TEXT,
            sha256            TEXT NOT NULL,
            dependencies      TEXT DEFAULT '{}',
            timestamp         REAL NOT NULL,
            refactor_reason   TEXT DEFAULT ''
        );
        CREATE INDEX IF NOT EXISTS idx_ce_chunk   ON causal_events(chunk_id);
        CREATE INDEX IF NOT EXISTS idx_ce_sha     ON causal_events(sha256);
        CREATE INDEX IF NOT EXISTS idx_ce_prev    ON causal_events(previous_event_id);
        CREATE INDEX IF NOT EXISTS idx_ce_ts      ON causal_events(timestamp);
    """)
    conn.commit()


# ═══════════════════════════════════════════════════════════
# FUNÇÕES PÚBLICAS (Sínronas)
# ═══════════════════════════════════════════════════════════

@sqlite_retry(max_retries=5)
def log_event(
    chunk_id: str,
    sha256: str,
    previous_event_id: str = None,
    dependencies: dict = None,
    refactor_reason: str = ""
) -> str:
    """Registra um evento causal no banco. Retorna o event_id gerado.
    
    Thread-safety: serializa escritas via _conn_lock.
    sqlite3 com check_same_thread=False permite acesso multi-thread,
    mas execute() concorrente sobre o mesmo objeto causa InterfaceError.
    Reads (SELECT) não são protegidos — WAL garante consistência.
    """
    conn = _get_conn()
    ts = time.time()
    event_id = hashlib.sha256(f"{chunk_id}:{sha256}:{ts}".encode()).hexdigest()[:16]
    deps_json = json.dumps(dependencies or {}, ensure_ascii=False)

    with _conn_lock:  # Sovereign Mutex: serializa escritas — previne InterfaceError concorrente
        conn.execute(
            "INSERT OR REPLACE INTO causal_events "
            "(event_id, chunk_id, previous_event_id, sha256, dependencies, timestamp, refactor_reason) "
            "VALUES (?, ?, ?, ?, ?, ?, ?)",
            (event_id, chunk_id, previous_event_id, sha256, deps_json, ts, refactor_reason)
        )
        conn.commit()
    return event_id


@sqlite_retry(max_retries=5)
def get_chain(chunk_id: str, limit: int = 20) -> list:
    """Retorna a cadeia causal de um chunk (do mais recente ao mais antigo)."""
    conn = _get_conn()
    rows = conn.execute(
        "SELECT event_id, chunk_id, previous_event_id, sha256, dependencies, timestamp, refactor_reason "
        "FROM causal_events WHERE chunk_id = ? ORDER BY timestamp DESC LIMIT ?",
        (chunk_id, limit)
    ).fetchall()

    return [
        {
            "event_id": r[0], "chunk_id": r[1], "previous_event_id": r[2],
            "sha256": r[3], "dependencies": json.loads(r[4]),
            "timestamp": r[5], "refactor_reason": r[6]
        }
        for r in rows
    ]


@sqlite_retry(max_retries=5)
def get_recent(hours: int = 2) -> list:
    """Retorna os eventos causais ocorridos nas últimas N horas."""
    conn = _get_conn()
    limit_ts = time.time() - (hours * 3600)
    rows = conn.execute(
        "SELECT event_id, chunk_id, previous_event_id, sha256, timestamp, refactor_reason "
        "FROM causal_events WHERE timestamp >= ? ORDER BY timestamp DESC",
        (limit_ts,)
    ).fetchall()

    return [
        {"event_id": r[0], "chunk_id": r[1], "previous_event_id": r[2], "sha256": r[3], "timestamp": r[4], "refactor_reason": r[5]}
        for r in rows
    ]

@sqlite_retry(max_retries=5)
def get_neighbors(node_id: str) -> list:
    """Ouro SOTA: Busca o pai imediato e filhos imediatos do nó (1 grau de separação)."""
    conn = _get_conn()
    rows = conn.execute(
        "SELECT event_id, chunk_id, previous_event_id, sha256, timestamp, refactor_reason "
        "FROM causal_events WHERE event_id = ? OR previous_event_id = ? OR event_id = (SELECT previous_event_id FROM causal_events WHERE event_id = ?)",
        (node_id, node_id, node_id)
    ).fetchall()

    return [
        {"event_id": r[0], "chunk_id": r[1], "previous_event_id": r[2], "sha256": r[3], "timestamp": r[4], "refactor_reason": r[5]}
        for r in rows
    ]


@sqlite_retry(max_retries=5)
def get_previous_sha(chunk_id: str) -> str:
    """Retorna o SHA256 mais recente registrado para um chunk_id, ou None."""
    conn = _get_conn()
    row = conn.execute(
        "SELECT sha256 FROM causal_events WHERE chunk_id = ? ORDER BY timestamp DESC LIMIT 1",
        (chunk_id,)
    ).fetchone()
    return row[0] if row else None


# ═══════════════════════════════════════════════════════════
# VARIANTES ASYNC (via run_in_executor — Event Loop seguro)
# ═══════════════════════════════════════════════════════════

async def log_event_async(**kwargs) -> str:
    loop = asyncio.get_running_loop()
    return await loop.run_in_executor(None, lambda: log_event(**kwargs))


async def get_chain_async(chunk_id: str, limit: int = 20) -> list:
    loop = asyncio.get_running_loop()
    return await loop.run_in_executor(None, get_chain, chunk_id, limit)


async def get_recent_async(hours: int = 2) -> list:
    loop = asyncio.get_running_loop()
    return await loop.run_in_executor(None, get_recent, hours)


# ═══════════════════════════════════════════════════════════
# EXTRAÇÃO AST LEAN (Classes, Métodos, Imports)
# ═══════════════════════════════════════════════════════════

def extract_ast_deps(file_path: str) -> dict:
    """
    Extrai metadados estruturais de um arquivo Python usando o módulo nativo `ast`.
    Retorna: {"classes": [...], "functions": [...], "imports": [...]}
    """
    result = {"classes": [], "functions": [], "imports": []}
    try:
        with open(file_path, 'r', encoding='utf-8', errors='ignore') as f:
            source = f.read()
        tree = _ast.parse(source, filename=file_path)

        for node in _ast.walk(tree):
            if isinstance(node, _ast.ClassDef):
                methods = [n.name for n in node.body if isinstance(n, (_ast.FunctionDef, _ast.AsyncFunctionDef))]
                result["classes"].append({"name": node.name, "methods": methods})
            elif isinstance(node, (_ast.FunctionDef, _ast.AsyncFunctionDef)):
                # Só funções de top-level (não métodos de classe, que já foram capturados)
                if not any(isinstance(p, _ast.ClassDef) for p in _ast.walk(tree)):
                    result["functions"].append(node.name)
            elif isinstance(node, _ast.Import):
                for alias in node.names:
                    result["imports"].append(alias.name)
            elif isinstance(node, _ast.ImportFrom):
                module = node.module or ""
                for alias in node.names:
                    result["imports"].append(f"{module}.{alias.name}")

    except (SyntaxError, UnicodeDecodeError, OSError) as e:
        sys.stderr.write(f"[AST_WARN] {file_path}: {e}\n")

    return result


# ═══════════════════════════════════════════════════════════
# VÍNCULO CAUSAL (Integração com Pipeline de Ingestão)
# ═══════════════════════════════════════════════════════════

def register_chunk_causal(chunk_id: str, content: str, file_path: str) -> str:
    """
    Registra um chunk no banco causal, vinculando ao SHA256 anterior se existir.
    Chamado pelo pipeline de ingestão após cada upsert no ChromaDB.
    """
    new_sha = hashlib.sha256(content.encode()).hexdigest()
    prev_sha = get_previous_sha(chunk_id)

    # Extrai AST se for .py
    deps = {}
    if file_path.endswith(".py"):
        deps = extract_ast_deps(file_path)

    # Busca o event_id anterior para encadear
    conn = _get_conn()
    prev_event = conn.execute(
        "SELECT event_id FROM causal_events WHERE chunk_id = ? ORDER BY timestamp DESC LIMIT 1",
        (chunk_id,)
    ).fetchone()
    prev_event_id = prev_event[0] if prev_event else None

    reason = ""
    if prev_sha and prev_sha != new_sha:
        reason = "content_mutation"

    return log_event(
        chunk_id=chunk_id,
        sha256=new_sha,
        previous_event_id=prev_event_id,
        dependencies=deps,
        refactor_reason=reason
    )


# ═══════════════════════════════════════════════════════════
# STANDALONE TEST
# ═══════════════════════════════════════════════════════════

if __name__ == "__main__":
    print(f"[BOOT] Causal Memory DB Path: {_DB_PATH}")

    # Força a criação do banco
    conn = _get_conn()
    print("[OK] Schema criado com sucesso.")

    # Teste de inserção
    eid = log_event(
        chunk_id="test_chunk_001",
        sha256=hashlib.sha256(b"conteudo de teste").hexdigest(),
        dependencies={"classes": ["TestClass"], "imports": ["os", "sys"]},
        refactor_reason="teste_inicial"
    )
    print(f"[OK] Evento inserido: {eid}")

    # Teste de leitura
    chain = get_chain("test_chunk_001")
    print(f"[OK] Cadeia causal: {len(chain)} evento(s)")
    for c in chain:
        print(f"     -> {c['event_id']} | sha={c['sha256'][:12]}... | reason={c['refactor_reason']}")

    recent = get_recent(5)
    print(f"[OK] Eventos recentes: {len(recent)}")

    # Teste AST
    deps = extract_ast_deps(__file__)
    print(f"[OK] AST Self-Scan: {len(deps['classes'])} classes, {len(deps['functions'])} funcs, {len(deps['imports'])} imports")

    print("\n[LAUDO VERDE] Memória Causal operante.")
