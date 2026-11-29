"""
[NC-04-V2] Lazy Ingest — Motor de Ingestão Soberano (Light-Touch)
Doutrina: Titanium | Absolute Lean | Diamond Baseline

Estratégia: Gerador (yield) por arquivo — zero carga em RAM.
Single-Writer: Nunca rodar em paralelo com o sync_watcher.py.
Execução: python -u lazy_ingest.py [caminho_optional]
         Se nenhum caminho for passado, indexa apenas scripts/core e .agent/
"""
import sys
import os
import gc
import time
import hashlib
import json
import argparse
import subprocess

# Normalização de Path — BASE_DIR aponta para D:\neuralclaw (raiz do pacote)
# scripts/core/lazy_ingest.py -> scripts/ -> D:/neuralclaw
_SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))   # scripts/core
_SCRIPTS_DIR = os.path.dirname(_SCRIPT_DIR)                 # scripts/
BASE_DIR = os.path.dirname(_SCRIPTS_DIR)                    # D:/neuralclaw
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)
    sys.path.insert(0, _SCRIPTS_DIR)

# ─── CONFIG ────────────────────────────────────────────────────────────
SAFE_EXTS      = ('.py', '.ts', '.js', '.tsx', '.jsx', '.md', '.ps1', '.sh', '.yaml', '.yml', '.toml', '.sql')
MAX_FILE_BYTES = 64 * 1024   # 64 KB — Absolute Hard Shell
CHUNK_SIZE     = 3000        # ~750 tokens por chunk
BATCH_SIZE     = 10          # arquivos por batch antes de gc.collect()
COLLECTION     = "nc_active_rag"

PATHGUARD_DENY = (
    '.env', '.git', '.git_pat_encrypted', 'secrets', 'node_modules',
    '.venv', '__pycache__', '.next', '.turbo', 'dist', 'out', '/build/'
)

# Pastas de alta relevância para o primeiro boot
PRIORITY_DIRS = [
    os.path.join(BASE_DIR, ".agent"),
    os.path.join(BASE_DIR, "scripts", "core"),
    os.path.join(BASE_DIR, "config"),
    os.path.join(BASE_DIR, "obsidian"),
]

# ─── PATHGUARD V2 ──────────────────────────────────────────────────────
def is_safe(path: str) -> bool:
    norm = path.replace("\\", "/")
    return not any(d in norm for d in PATHGUARD_DENY)

import re

# ─── SANITIZER ─────────────────────────────────────────────────────────
def sanitize(text: str) -> str:
    # Padrões comuns de chaves e segredos em repositórios (DLP Zero-Trust)
    pattern = r'(?i)(sk-[a-zA-Z0-9]{20,}|ghp_[a-zA-Z0-9]{36}|Bearer\s+[A-Za-z0-9\-\._~\+\/]+=*|api_key\s*={1,2}\s*[\'"].*?[\'"]|password\s*={1,2}\s*[\'"].*?[\'"])'
    return re.sub(pattern, "[REDACTED_SECRET]", text)

# ─── META-HALLS ────────────────────────────────────────────────────────
def get_hall(file_path: str) -> str:
    """Classifica o arquivo nos 5 Meta-Halls Lean: facts, events, discoveries, preferences, advice"""
    path_lower = file_path.lower()
    if path_lower.endswith('.md') or 'docs/' in path_lower:
        if 'decision' in path_lower or 'adr' in path_lower or 'plan' in path_lower:
            return 'advice'
        return 'facts'
    if path_lower.endswith(('.json', '.yaml', '.yml', '.toml')):
        return 'preferences'
    if ('log' in path_lower and not 'logic' in path_lower) or 'incident' in path_lower or 'event' in path_lower:
        return 'events'
    return 'discoveries' # Código-fonte e scripts caem aqui


# ─── FILE GENERATOR (core lean pattern) ────────────────────────────────
def file_generator(root_dirs):
    for root in root_dirs:
        if os.path.isfile(root):
            if root.endswith(SAFE_EXTS) and is_safe(root) and os.path.getsize(root) <= MAX_FILE_BYTES:
                yield root
            continue
        if not os.path.isdir(root):
            continue
        for dirpath, dirs, files in os.walk(root):
            # Poda prévia de diretórios proibidos
            dirs[:] = [d for d in dirs if is_safe(os.path.join(dirpath, d))]
            for fname in files:
                if not fname.endswith(SAFE_EXTS):
                    continue
                fp = os.path.join(dirpath, fname)
                if not is_safe(fp):
                    continue
                if os.path.getsize(fp) > MAX_FILE_BYTES:
                    continue
                yield fp

# ─── CHUNKER SIMPLES ───────────────────────────────────────────────────
def chunk_text(text: str):
    text = text.strip()
    if not text:
        return []
    return [text[i:i+CHUNK_SIZE] for i in range(0, len(text), CHUNK_SIZE)]

# ─── CORE INGEST ───────────────────────────────────────────────────────
def ingest_file(collection, file_path: str, project_id: str = "global"):
    norm = file_path.replace("\\", "/")
    rel_path = os.path.relpath(file_path, BASE_DIR).replace("\\", "/")
    
    try:
        with open(file_path, 'r', encoding='utf-8', errors='ignore') as f:
            content = f.read()
            
        content = sanitize(content)
        hall = get_hall(norm)
        
        # Contextual Chunking: Injeta DNA do projeto no texto para o LLM não se perder
        header = f"[PROJETO: {project_id} | HALL: {hall.upper()} | ARQUIVO: {rel_path}]\n"
        chunks = chunk_text(content)
        
        del content; gc.collect()

        if not chunks:
            return 0

        ids       = []
        documents = []
        metas     = []
        ts        = time.time()

        existing     = collection.get(where={"file_path": norm})
        existing_ids = set(existing['ids']) if existing and existing['ids'] else set()

        for chunk in chunks:
            # Prepend header ao documento para busca semântica mais rica
            doc_text = header + chunk
            cid = hashlib.sha256((norm + doc_text).encode()).hexdigest()
            
            if cid in existing_ids:
                continue
            
            ids.append(cid)
            documents.append(doc_text)
            metas.append({
                "file_path": norm, 
                "project_id": project_id,
                "hall": hall,
                "timestamp": ts, 
                "tombstone": False
            })

        if ids:
            collection.upsert(ids=ids, documents=documents, metadatas=metas)

        del chunks; gc.collect()
        return len(ids)

    except Exception as e:
        sys.stderr.write(f"[LAZY_INGEST_ERR] {norm}: {e}\n")
        return 0

# ─── TREE SNAPSHOT (Top-Down RAG) ──────────────────────────────────────
def ingest_tree_snapshot(collection, root_path: str, project_id: str):
    """Gera um mapa da arquitetura do projeto para visão de 10.000 pés."""
    sys.stderr.write(f"[TREE] Gerando snapshot para {project_id}...\n")
    try:
        # Usa git ls-tree ou walk simples dependendo da disponibilidade
        tree_content = f"### ARQUITETURA DO PROJETO: {project_id}\n"
        for root, dirs, files in os.walk(root_path):
            dirs[:] = [d for d in dirs if is_safe(os.path.join(root, d))]
            level = root.replace(root_path, '').count(os.sep)
            indent = ' ' * 4 * level
            tree_content += f"{indent}{os.path.basename(root)}/\n"
            sub_indent = ' ' * 4 * (level + 1)
            for f in files:
                if f.endswith(SAFE_EXTS) and is_safe(os.path.join(root, f)):
                    tree_content += f"{sub_indent}{f}\n"

        doc_id = f"tree_snapshot_{project_id}"
        collection.upsert(
            ids=[doc_id],
            documents=[tree_content],
            metadatas=[{"file_path": "PROJECT_ARCHITECTURE", "project_id": project_id, "type": "tree"}]
        )
        return True
    except Exception as e:
        sys.stderr.write(f"[TREE_ERR] {e}\n")
        return False

# ─── MAIN ──────────────────────────────────────────────────────────────
def main():
    parser = argparse.ArgumentParser(description="Lazy Ingest Multi-Tenant Ready")
    parser.add_argument("path", nargs="*", help="Diretórios para indexar")
    parser.add_argument("--project", default="global", help="Tag de identificação do projeto")
    args = parser.parse_args()

    # Import seguro
    try:
        sys.path.insert(0, BASE_DIR)
        from config.settings import NC_RAG_ENABLED
    except ImportError:
        NC_RAG_ENABLED = False

    sys.stderr.write(f"[BOOT] lazy_ingest.py | RAG={NC_RAG_ENABLED} | PROJECT={args.project}\n")

    # ChromaDB
    try:
        import chromadb
        from chromadb.config import Settings as ChromaSettings
        from chromadb.utils import embedding_functions
        CHROMA_PATH = os.path.join(BASE_DIR, "chroma_db")
        client = chromadb.PersistentClient(
            path=CHROMA_PATH,
            settings=ChromaSettings(anonymized_telemetry=False)
        )
        ef = embedding_functions.DefaultEmbeddingFunction()
        collection = client.get_or_create_collection(COLLECTION, embedding_function=ef)
    except Exception as e:
        sys.stderr.write(f"[FATAL] ChromaDB: {e}\n")
        sys.exit(1)

    targets = args.path if args.path else PRIORITY_DIRS
    
    # 1. Ingest Tree Snapshot (Top-Down vision)
    for t in targets:
        if os.path.isdir(t):
            ingest_tree_snapshot(collection, t, args.project)

    # 2. Ingest Files
    stats = {"ok": 0, "skipped": 0, "errors": 0, "batch_count": 0}
    for i, fp in enumerate(file_generator(targets)):
        n = ingest_file(collection, fp, project_id=args.project)
        if n > 0:
            stats["ok"] += n
        else:
            stats["skipped"] += 1

        if (i + 1) % BATCH_SIZE == 0:
            stats["batch_count"] += 1
            gc.collect()
            sys.stderr.write(f"\r[BATCH {stats['batch_count']}] Project: {args.project} | Chunks: {stats['ok']} ")
            sys.stderr.flush()

    sys.stderr.write(f"\n[✅ DONE] project={args.project} | total_chunks={stats['ok']}\n")

    # Sumário JSON para log
    summary = {
        "status": "done",
        "chunks_upserted": stats["ok"],
        "files_skipped": stats["skipped"],
        "collection": COLLECTION,
        "timestamp": time.strftime("%Y-%m-%dT%H:%M:%S")
    }
    log_path = os.path.join(BASE_DIR, "logs", f"lazy_ingest_{int(time.time())}.json")
    os.makedirs(os.path.dirname(log_path), exist_ok=True)
    with open(log_path, 'w') as f:
        json.dump(summary, f, indent=2)
    sys.stderr.write(f"[LOG] {log_path}\n")

if __name__ == "__main__":
    main()
