import os
import sys
import re
import hashlib
import argparse
import chromadb
from chromadb.utils import embedding_functions

# Injetar path para scripts de core/utils
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

# Blindagem UTF-8
if sys.stdout.encoding != "utf-8":
    sys.stdout.reconfigure(encoding="utf-8")

# === VARIAVEIS ENGESSADAS ===
CHROMA_DB_PATH = "D:/neuralclaw/chroma_db"
LOG_SOURCES = [
    "D:/neuralclaw/logs/litellm.log",
    "D:/neuralclaw/logs/redteam-2026-03-27.log",
    "D:/neuralclaw/.claw/logs/neuralclaw_matrix.log",
]
TELEMETRY_COLLECTION = "collection_telemetry"

# Regex para extrair timestamp (ISO 8601 ou formato Python logging)
_TS_RE = re.compile(
    r"^\d{4}-\d{2}-\d{2}[T ]\d{2}:\d{2}:\d{2}(?:[,\.]\d+)?(?:Z|[+-]\d{2}:?\d{2})?\s*[-|]?\s*"
)

def _strip_timestamp(line: str) -> str:
    """Remove o timestamp da linha antes do hash para garantir deduplicacao semantica."""
    return _TS_RE.sub("", line).strip()

def _sha256(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8", errors="ignore")).hexdigest()

def _get_offset_path(log_path: str) -> str:
    """HACK DO OFFSET: Gera path do arquivo .offset para o log especifico."""
    return log_path + ".offset"

def _load_offset(log_path: str) -> int:
    offset_file = _get_offset_path(log_path)
    if os.path.exists(offset_file):
        try:
            with open(offset_file, "r") as f:
                return int(f.read().strip())
        except Exception:
            return 0
    return 0

def _save_offset(log_path: str, offset: int) -> None:
    offset_file = _get_offset_path(log_path)
    with open(offset_file, "w") as f:
        f.write(str(offset))

def _get_collection(client: chromadb.PersistentClient):
    ef = embedding_functions.DefaultEmbeddingFunction()
    return client.get_or_create_collection(
        name=TELEMETRY_COLLECTION,
        embedding_function=ef,
        metadata={"hnsw:space": "cosine"}
    )

def ingest_logs(dry_run: bool = False) -> dict:
    """
    Triggered: Ingestao INCREMENTAL via .offset físico e deduplicacao SHA-256.
    """
    client = chromadb.PersistentClient(path=CHROMA_DB_PATH)
    collection = _get_collection(client)

    metrics = {"files_scanned": 0, "lines_new": 0, "lines_deduped": 0, "lines_ingested": 0}

    for log_path in LOG_SOURCES:
        if not os.path.exists(log_path):
            sys.stderr.write(f"[SKIP] Nao encontrado: {log_path}\n")
            continue

        last_offset = _load_offset(log_path)
        metrics["files_scanned"] += 1

        with open(log_path, "r", encoding="utf-8", errors="ignore") as f:
            f.seek(last_offset)
            new_lines = f.readlines()
            new_offset = f.tell()

        source_label = os.path.basename(log_path)
        ids_batch, docs_batch, metas_batch = [], [], []
        seen_ids = set()

        for line in new_lines:
            stripped = line.strip()
            if not stripped:
                continue
            metrics["lines_new"] += 1

            # DEDUPLICACAO SHA-256 (Sem Timestamps)
            canonical = _strip_timestamp(stripped)
            doc_id = f"tm_{_sha256(canonical)}"

            if doc_id in seen_ids:
                metrics["lines_deduped"] += 1
                continue
            seen_ids.add(doc_id)

            # Check inter-sessao
            existing = collection.get(ids=[doc_id])
            if existing and existing.get("ids"):
                metrics["lines_deduped"] += 1
                continue

            ids_batch.append(doc_id)
            docs_batch.append(stripped)
            metas_batch.append({"source": source_label, "log_path": log_path})

        if ids_batch and not dry_run:
            collection.upsert(documents=docs_batch, ids=ids_batch, metadatas=metas_batch)
            metrics["lines_ingested"] += len(ids_batch)

        if not dry_run:
            _save_offset(log_path, new_offset)

    return metrics

def purge_telemetry() -> int:
    client = chromadb.PersistentClient(path=CHROMA_DB_PATH)
    try:
        count = client.get_collection(TELEMETRY_COLLECTION).count()
        client.delete_collection(TELEMETRY_COLLECTION)
        # Reseta offsets físicos ao purgar
        for log_path in LOG_SOURCES:
            offset_file = _get_offset_path(log_path)
            if os.path.exists(offset_file):
                os.remove(offset_file)
        return count
    except Exception:
        return 0

def main():
    parser = argparse.ArgumentParser(description="Ingestor Incremental de Logs Titanium")
    parser.add_argument("--trigger", action="store_true", help="Executa a ingestao incremental")
    parser.add_argument("--check", action="store_true", help="Dry-run")
    parser.add_argument("--nuke-telemetry", action="store_true", help="Purga collection e offsets")
    args = parser.parse_args()

    if args.nuke_telemetry:
        deleted = purge_telemetry()
        print(f"[OK] Telemetry NUKE concluido. {deleted} vetores e offsets deletados.")
        return

    if args.check:
        m = ingest_logs(dry_run=True)
        print(f"Status: CLEAN | Novos: {m['lines_new']} | Deduped: {m['lines_deduped']}")
        return

    if args.trigger:
        m = ingest_logs()
        print(f"[OK] Ingeridas: {m['lines_ingested']} | Deduped: {m['lines_deduped']}")
        return

    parser.print_help()

if __name__ == "__main__":
    main()
