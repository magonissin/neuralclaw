# -*- coding: utf-8 -*-
"""
sync_watcher.py - NeuralClaw Core Motor [NC-02]
Doutrina: Titanium V260.30 | Absolute Lean | PathGuard V2

Escuta por save events em D:\\neuralclaw.
Utiliza watchdog + debounce (1.5s) para neutralizar bursts do Windows r/w.
Mecanismo de chunking inteligente (AST p/ Python).
Idempotecia no ChromaDB: Delete path -> Upsert Hash-ID.
"""
import sys
import os
import time
import hashlib
import ast
import chromadb
from pathlib import Path
from threading import Timer
from watchdog.observers import Observer
from watchdog.events import FileSystemEventHandler

# Inject dependencies
BASE_DIR = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
SCRIPTS_DIR = os.path.join(BASE_DIR, "scripts")

if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)
if SCRIPTS_DIR not in sys.path:
    sys.path.insert(0, SCRIPTS_DIR)

from vector_indexer import get_core_embedding
from core.skill_synthesizer import sanitize_payload

try:
    from core.nc_kgraph import invalidate_by_source
except ImportError:
    invalidate_by_source = None


CHROMA_DB_PATH = "D:/neuralclaw/chroma_db"
WATCH_DIR = r"D:\neuralclaw"

def get_client():
    return chromadb.PersistentClient(path=CHROMA_DB_PATH)

class ASTChunker(ast.NodeVisitor):
    def __init__(self, source_code):
        self.source_code = source_code
        self.chunks = []

    def extract_node_source(self, node):
        return ast.get_source_segment(self.source_code, node)
        
    def visit_FunctionDef(self, node):
        seg = self.extract_node_source(node)
        if seg:
            self.chunks.append(seg)
        self.generic_visit(node)

    def visit_ClassDef(self, node):
        # We only visit for internal methods, if we wanted the whole class we'd append it.
        # But classes might be huge, functions are better atomic units.
        self.generic_visit(node)

def chunk_file_content(file_path, content):
    """Fallback dinâmico de chunking baseado na Doutrina Lean."""
    if file_path.endswith('.py'):
        try:
            tree = ast.parse(content)
            chunker = ASTChunker(content)
            chunker.visit(tree)
            # Se não achou funções, envia o arquivo todo como fallback se for pequeno
            if not chunker.chunks and len(content) < 4000:
                return [content]
            if chunker.chunks:
                return chunker.chunks
        except SyntaxError:
            pass # Pode estar em fluxo de gravação com erro de sintaxe

    # Splitting básico fallback
    chunk_size = 2000
    res = []
    for i in range(0, len(content), chunk_size):
        res.append(content[i:i+chunk_size])
    return res

class SyncWatcher(FileSystemEventHandler):
    def __init__(self, collection_name="nc_active_rag", debounce=1.5):
        self.debounce = debounce
        self.timers = {}
        self.client = get_client()
        # ChromaDB requer HNSW setup
        self.collection = self.client.get_or_create_collection(
            name=collection_name,
            metadata={"hnsw:space": "cosine"}
        )
        
        # PathGuard V2
        self.ignore_dirs = {'.git', 'node_modules', '__pycache__', '.venv', 'venv', '.context', 'chroma_db'}
        self.ignore_exts = {'.exe', '.dll', '.pyc', '.png', '.jpg', '.pdf', '.zip', '.mp4'}
        self.sensitive_files = {'.env', 'secrets.json', '.git_pat_encrypted'}

    def is_safe(self, file_path):
        normalized = file_path.replace("\\", "/")
        if any(f"/{d}/" in normalized for d in self.ignore_dirs):
            return False
        if any(normalized.endswith(ext) for ext in self.ignore_exts):
            return False
        for sf in self.sensitive_files:
            if normalized.endswith(sf) or normalized.endswith(sf+".gpg"):
                return False
        return True

    def on_modified(self, event):
        if not event.is_directory and self.is_safe(event.src_path):
            self._debounce(event.src_path, 'upsert')

    def on_deleted(self, event):
        if not event.is_directory and self.is_safe(event.src_path):
            self._debounce(event.src_path, 'delete')

    def _debounce(self, path, action):
        if path in self.timers:
            self.timers[path].cancel()
        t = Timer(self.debounce, self.process_event, [path, action])
        self.timers[path] = t
        t.start()

    def process_event(self, path, action):
        file_norm = path.replace("\\", "/")
        try:
            if action == 'delete':
                self.collection.delete(where={"file_path": file_norm})
                sys.stdout.write(f"[SYNC] DELETED (Purge): {file_norm}\n")
                if invalidate_by_source:
                    # Invalida tríades no Grafo Temporal (Tombstone Protocol)
                    invalidate_by_source("global", file_norm)
                sys.stdout.flush()
                return

            # Upsert Action
            if not os.path.exists(path):
                return
            
            with open(path, 'r', encoding='utf-8') as f:
                content = f.read()

            content = sanitize_payload(content)
            chunks = chunk_file_content(path, content)
            
            if not chunks:
                return

            # Garantir zero lixo vetorial antes da injeção
            self.collection.delete(where={"file_path": file_norm})
            
            ids = []
            embeddings = []
            documents = []
            metadatas = []
            
            for chunk in chunks:
                chunk_id = hashlib.sha256(chunk.encode('utf-8')).hexdigest()
                ids.append(chunk_id)
                documents.append(chunk)
                metadatas.append({
                    "file_path": file_norm,
                    "timestamp": time.time(),
                    "type": "code_sync"
                })
                # Gerar o vetor usando o motor legado do vector_indexer a prova de falhas
                embeddings.append(get_core_embedding(chunk))

            # Upsert
            self.collection.upsert(
                ids=ids,
                embeddings=embeddings,
                documents=documents,
                metadatas=metadatas
            )
            
            sys.stdout.write(f"[SYNC] UPSERT Atômico ({len(chunks)} chunks): {file_norm}\n")
            sys.stdout.flush()
            
        except Exception as e:
            sys.stderr.write(f"[ERRO SYNC] Falha em {file_norm}: {str(e)}\n")
            sys.stderr.flush()

if __name__ == "__main__":
    event_handler = SyncWatcher()
    observer = Observer()
    observer.schedule(event_handler, WATCH_DIR, recursive=True)
    observer.start()
    
    sys.stdout.write(f"[*] NC-02 SyncWatcher Ativo. Monitorando: {WATCH_DIR}\n")
    sys.stdout.flush()
    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        observer.stop()
    observer.join()
