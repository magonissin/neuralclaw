"""
load_dual_search.py — Load Test Lean do Pipeline Vetorial (V105.4)
Doutrina: Absolute Lean + Idempotência. Python stdlib puro.
Utiliza concurrent.futures.ThreadPoolExecutor para simular carga concorrente
sobre o motor dual_search e medir latência real + detecção de locks SQLite.
"""
import sys
sys.stdout.reconfigure(encoding='utf-8')
import os
import time
import statistics
from concurrent.futures import ThreadPoolExecutor, as_completed

# Path absoluto para importar o motor corretamente (não depende de cwd)
_SCRIPTS_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, _SCRIPTS_ROOT)

import chromadb
from vector_indexer import dual_search, CHROMA_DB_PATH
from utils.claw_logger import get_logger

# ── Configuração do Load Test ─────────────────────────────────────────────────
WORKERS = 5
QUERIES_PER_WORKER = 5
QUERY_TIMEOUT = 10.0  # segundos por chamada individual
LOG_DIR = r"D:\neuralclaw\.claw\logs"

# Queries representativas do sistema (diversidade semântica intencional)
QUERY_CORPUS = [
    "dispatcher cache salt anti-loop",
    "vector integrity pragma optimize vacuum",
    "opencode gateway winsw soberania",
    "litellm proxy health check failover",
    "chromadb dual search nomic miniLM",
    "redis sentinel noeviction cache",
    "task queue sqlite dirty flag repair",
    "memory tier1 memory.md context injection",
    "encoding utf8 bom fix windows",
    "load test concurrent futures threadpool",
]

os.makedirs(LOG_DIR, exist_ok=True)

logger = get_logger("LoadTest")

# ── Worker ────────────────────────────────────────────────────────────────────
def _worker(worker_id: int, n_queries: int, client, lock) -> dict:
    """
    Executa n_queries sequenciais contra o motor dual_search.
    Retorna métricas estruturadas: latências, erros e locks detectados.
    """
    latencies = []
    errors = []
    sqlite_lock_count = 0

    for q_idx in range(n_queries):
        query = QUERY_CORPUS[(worker_id * n_queries + q_idx) % len(QUERY_CORPUS)]
        t0 = time.perf_counter()
        try:
            with lock:
                engine, results, latency = dual_search(client, query, n_results=2)
            elapsed_ms = (time.perf_counter() - t0) * 1000
            latencies.append(elapsed_ms)
            logger.debug(
                f"[W{worker_id}|Q{q_idx+1}] {engine} | {elapsed_ms:.1f}ms | "
                f"Docs: {len(results.get('documents', [[]])[0])}"
            )
        except Exception as e:
            elapsed_ms = (time.perf_counter() - t0) * 1000
            err_str = str(e)
            errors.append(err_str)
            # Detecção de lock SQLite
            if "database is locked" in err_str.lower() or "locked" in err_str.lower():
                sqlite_lock_count += 1
                logger.warning(f"[W{worker_id}|Q{q_idx+1}] SQLite LOCK detectado: {e}")
            else:
                logger.error(f"[W{worker_id}|Q{q_idx+1}] ERRO: {e}")

    return {
        "worker": worker_id,
        "latencies": latencies,
        "errors": errors,
        "locks": sqlite_lock_count,
    }

# ── Orquestrador ─────────────────────────────────────────────────────────────
def run_load_test(workers: int = WORKERS, queries_per_worker: int = QUERIES_PER_WORKER) -> None:
    total_queries = workers * queries_per_worker
    print(f"\n[LOAD TEST] Workers: {workers} | Queries: {total_queries} | Motor: ChromaDB dual_search")
    print(f"[LOAD TEST] ChromaDB: {CHROMA_DB_PATH}")
    print("-" * 70)
    logger.info(f"Iniciando Load Test: {workers}w x {queries_per_worker}q = {total_queries} queries")

    # Singleton: um único client inicializado antes do pool (thread-safe pattern)
    try:
        shared_client = chromadb.PersistentClient(path=CHROMA_DB_PATH)
    except Exception as e:
        print(f"[FATAL] Falha ao conectar ChromaDB: {e}")
        logger.error(f"ChromaDB connection failed: {e}")
        return

    # Lock global para serializar acessos ao motor ChromaDB/SQLite
    import threading
    chroma_lock = threading.Lock()

    all_latencies = []
    all_errors = []
    total_locks = 0
    wall_start = time.perf_counter()

    with ThreadPoolExecutor(max_workers=workers) as executor:
        futures = {
            executor.submit(_worker, w_id, queries_per_worker, shared_client, chroma_lock): w_id
            for w_id in range(workers)
        }
        for future in as_completed(futures, timeout=QUERY_TIMEOUT * queries_per_worker * workers + 30):
            try:
                result = future.result(timeout=QUERY_TIMEOUT)
                all_latencies.extend(result["latencies"])
                all_errors.extend(result["errors"])
                total_locks += result["locks"]
            except Exception as e:
                all_errors.append(f"WORKER TIMEOUT/CRASH: {e}")
                logger.error(f"Worker falhou: {e}")

    wall_elapsed = (time.perf_counter() - wall_start) * 1000

    # ── Métricas ──────────────────────────────────────────────────────────────
    ok_count = len(all_latencies)
    fail_count = len(all_errors)

    if all_latencies:
        avg_ms = statistics.mean(all_latencies)
        sorted_lat = sorted(all_latencies)
        p95_idx = max(0, int(len(sorted_lat) * 0.95) - 1)
        p95_ms = sorted_lat[p95_idx]
        min_ms = min(all_latencies)
        max_ms = max(all_latencies)
    else:
        avg_ms = p95_ms = min_ms = max_ms = 0.0

    print(f"[RESULT] OK: {ok_count}/{total_queries} | FAIL: {fail_count}/{total_queries}")
    print(f"[RESULT] Latência média: {avg_ms:.1f}ms | P95: {p95_ms:.1f}ms | Min: {min_ms:.1f}ms | Max: {max_ms:.1f}ms")
    print(f"[RESULT] Wall time total: {wall_elapsed:.0f}ms")
    print(f"[RESULT] SQLite Locks detectados: {total_locks}")
    print("-" * 70)

    if fail_count > 0:
        print(f"[ERROS]")
        for e in all_errors[:5]:  # Máximo 5 para não poluir output
            print(f"  - {e}")

    success_rate = (ok_count / total_queries * 100) if total_queries else 0
    verdict = "[OK] APROVADO" if success_rate >= 90 and total_locks == 0 else "[FAIL] REPROVADO"
    print(f"\n[VEREDITO] {verdict} | Taxa de Sucesso: {success_rate:.1f}%")

    logger.info(
        f"Load Test concluído: OK={ok_count} FAIL={fail_count} "
        f"Avg={avg_ms:.1f}ms P95={p95_ms:.1f}ms Locks={total_locks} "
        f"Verdict={verdict}"
    )

if __name__ == "__main__":
    run_load_test()
