import chromadb
import PyPDF2 # Injeção NIST Adaptor
import time
import sys
import os
import re
import shutil
import subprocess
from urllib.request import urlopen
from chromadb.utils import embedding_functions
from utils.sanitizer import sanitize_oracle_input

# Configurações do motor
CHROMA_DB_PATH = "D:/neuralclaw/chroma_db"
OLLAMA_URL = "http://localhost:11434/api/embed"
MODEL_LITE = "all-MiniLM-L6-v2"
MODEL_CORE = "nomic-embed-text"
TEMP_INGEST_DIR = r"D:\neuralclaw\.claw\temp_ingest"

def get_core_embedding(text):
    """Fallback Absolute Lean: Usa motor local para evitar dependência de rede."""
    return get_lite_embedding(text)

def get_lite_embedding(text):
    """Gera embeddings via Built-in (all-MiniLM-L6-v2, 384 dim)."""
    ef = embedding_functions.DefaultEmbeddingFunction()
    return ef([text])[0]

def create_collections(client):
    """Cria a Malha de Dualidade (Lite e Core e Telemetry collections)."""
    ef_lite = embedding_functions.DefaultEmbeddingFunction()
    collection_lite = client.get_or_create_collection(
        name="collection_lite",
        embedding_function=ef_lite
    )
    collection_core = client.get_or_create_collection(
        name="collection_core"
    )
    collection_telemetry = client.get_or_create_collection(
        name="collection_telemetry",
        metadata={"hnsw:space": "cosine"}
    )
    return collection_lite, collection_core, collection_telemetry

def chunk_markdown(content):
    """MD_CHUNK_LAW: Divide Markdown por headers preservando a coesão."""
    chunks = re.split(r'\n(#{1,3}\s.*)', content)
    results = []
    if len(chunks) > 0:
        current_header = "Intro"
        for i in range(0, len(chunks)):
            if i % 2 == 1:
                current_header = chunks[i].strip()
            else:
                body = chunks[i].strip()
                if body:
                    results.append(f"[{current_header}]\n{body}")
    return results

def process_file(client, file_path, source_label):
    """Aplica leis de processamento (AST_ECONOMY ou MD_CHUNK)."""
    filename = os.path.basename(file_path)
    with open(file_path, 'r', encoding='utf-8', errors='ignore') as f:
        content = sanitize_oracle_input(f.read())

    if filename.endswith(".py"):
        # AST_ECONOMY_LAW: Injeta apenas assinaturas
        try:
            from utils.ast_reader import extract_ast_signatures
            ast_map = extract_ast_signatures(os.path.dirname(file_path))
            content = ast_map.get(filename, "# AST extraction failed")
        except Exception as e:
            sys.stderr.write(f"[AST-WARN] {filename}: {e}\n")

    chunks = chunk_markdown(content) if filename.endswith(".md") else [content]

    for idx, chunk in enumerate(chunks):
        doc_id = f"{source_label}_{filename}_{idx}"
        metadata = {"source": source_label, "file": filename, "chunk": idx}
        index_document(client, doc_id, chunk, metadata)

def ingest_external(source_url):
    """Ingestor Global: Suporta Git Repo e URLs Raw."""
    client = chromadb.PersistentClient(path=CHROMA_DB_PATH)
    os.makedirs(TEMP_INGEST_DIR, exist_ok=True)

    label = "ext_" + re.sub(r'\W+', '_', source_url)[-16:]

    try:
        if source_url.endswith(".git") or "github.com" in source_url and "/" in source_url.split("github.com/")[1]:
            # Adaptador Git (Absolute Lean)
            sys.stderr.write(f"[INGEST] Clonando {source_url}...\n")
            subprocess.run(["git", "clone", "--depth", "1", source_url, TEMP_INGEST_DIR], check=True, capture_output=True)
            for root, _, files in os.walk(TEMP_INGEST_DIR):
                for f in files:
                    if f.endswith((".py", ".md")):
                        process_file(client, os.path.join(root, f), label)
        else:
            # Adaptador HTTP
            sys.stderr.write(f"[INGEST] Baixando {source_url}...\n")
            with urlopen(source_url) as response:
                content = response.read()
                fname = source_url.split("/")[-1] or "download.md"
                tmp_path = os.path.join(TEMP_INGEST_DIR, fname)
                with open(tmp_path, 'wb') as f:
                    f.write(content)

                # Adaptador PDF
                if fname.lower().endswith(".pdf"):
                    try:
                        import PyPDF2
                        with open(tmp_path, 'rb') as pdf_file:
                            reader = PyPDF2.PdfReader(pdf_file)
                            pdf_text = ""
                            for page in reader.pages:
                                pdf_text += page.extract_text() + "\n"
                            # Re-salva como markdown fake para processamento
                            md_tmp = tmp_path + ".md"
                            with open(md_tmp, 'w', encoding='utf-8') as fmd:
                                fmd.write(pdf_text)
                            process_file(client, md_tmp, label)
                    except Exception as ep:
                        sys.stderr.write(f"[PDF-ERR] {fname}: {ep}\n")
                else:
                    # Fallback UTF-8 para MD/TXT
                    decoded = content.decode('utf-8', errors='ignore')
                    with open(tmp_path, 'w', encoding='utf-8') as f:
                        f.write(decoded)
                    process_file(client, tmp_path, label)

        sys.stderr.write(f"[INGEST] Sucesso: {source_url} assimilado.\n")
    finally:
        if os.path.exists(TEMP_INGEST_DIR):
            try:
                shutil.rmtree(TEMP_INGEST_DIR)
            except Exception:
                pass # Silencia erros de permissão no Windows (comum em .git/objects)

def index_document(client, doc_id, text, metadata, target_collection="core"):
    col_lite, col_core, col_telemetry = create_collections(client)

    if target_collection == "telemetry":
        try:
            core_embed = get_core_embedding(text)
            col_telemetry.upsert(embeddings=[core_embed], documents=[text], ids=[doc_id], metadatas=[metadata])
            return "TELEMETRY"
        except Exception as e:
            sys.stderr.write(f"Error index telemetry: {e}\n")
            return "TELEMETRY-FAILED"

    col_lite.upsert(documents=[text], ids=[doc_id], metadatas=[metadata])
    try:
        core_embed = get_core_embedding(text)
        col_core.upsert(embeddings=[core_embed], documents=[text], ids=[doc_id], metadatas=[metadata])
        return "Core + Lite"
    except Exception:
        return "LITE-ONLY (Fallback)"

def dual_search(client, query, n_results=1, where: dict = None, collection_name: str = "collection_core"):
    """Motor de busca dual com suporte a meta-filtros (Isolamento de Projeto)."""
    try:
        col = client.get_collection(name=collection_name)
    except Exception as e:
        sys.stderr.write(f"[VECTOR_ERR] Collection {collection_name} indisponível: {e}\n")
        raise e

    # O filtro 'where' agora é passado diretamente pelo chamador (Soberania de Contexto)
    search_filter = where

    try:
        start = time.time()
        # Se for a collection_lite, usa query_texts direto (MiniLM built-in)
        if "lite" in col.name:
            results = col.query(query_texts=[query], n_results=n_results, where=search_filter)
            return f"LITE ({MODEL_LITE})", results, time.time() - start

        # Para Core ou Telemetria (se usar Nomic), gera embedding via Ollama
        query_embed = get_core_embedding(query)
        results = col.query(query_embeddings=[query_embed], n_results=n_results, where=search_filter)
        return f"CORE ({MODEL_CORE})", results, time.time() - start
    except Exception as e:
        # Fallback de emergência para Lite
        start = time.time()
        col_lite = client.get_collection(name="collection_lite")
        results = col_lite.query(query_texts=[query], n_results=n_results, where=search_filter)
        return "LITE-FALLBACK", results, time.time() - start

if __name__ == "__main__":
    if len(sys.argv) > 2 and sys.argv[1] == "--ingest":
        ingest_external(sys.argv[2])
    elif len(sys.argv) > 2 and sys.argv[1] == "--file":
        c = chromadb.PersistentClient(path=CHROMA_DB_PATH)
        for f in sys.argv[2:]:
            process_file(c, f, "local")
