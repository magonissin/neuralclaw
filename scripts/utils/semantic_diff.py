# -*- coding: utf-8 -*-
"""
semantic_diff.py - Motor de Diferenciação Semântica para Skills NeuralClaw [V1.0]
Doutrina: Absolute Lean | Titanium | SOTA 2026
"""
import sys
import os
import chromadb

# Injeção de Path para imports internos
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))
try:
    from vector_indexer import get_core_embedding, CHROMA_DB_PATH
except ImportError:
    # Caso rodando de outro diretório
    from scripts.vector_indexer import get_core_embedding, CHROMA_DB_PATH

COLLECTION_NAME = "nc_skills"
THRESHOLD_EVOLUTION = 0.70

def get_client():
    return chromadb.PersistentClient(path=CHROMA_DB_PATH)

def analyze_diff(diff_text):
    """
    Analisa um diff semânticamente contra a base de skills.
    Retorna: (status, target_skill, score)
    """
    client = get_client()
    try:
        collection = client.get_collection(name=COLLECTION_NAME)
    except:
        # Se a coleção não existe, é a primeira skill
        return "NEW", None, 0.0

    # Gera embedding do diff (Absolute Lean: usa o motor Core)
    diff_embed = get_core_embedding(diff_text)

    results = collection.query(
        query_embeddings=[diff_embed],
        n_results=1,
        include=['metadatas', 'distances']
    )

    if not results or not results['ids'] or not results['ids'][0]:
        return "NEW", None, 0.0

    # ChromaDB usa L2 distance por padrão em algumas configs, mas NC usa Cosine em Telemetry.
    # Vamos assumir Cosine conforme Spec Masterpiece.
    distance = results['distances'][0][0]
    # Se for Cosine, distance 0.0 = perfeito, 1.0 = oposto.
    # Score = 1 - distance
    score = 1 - distance
    target_id = results['ids'][0][0]
    metadata = results['metadatas'][0][0]

    if score >= THRESHOLD_EVOLUTION:
        return "EVOLUTION", metadata.get('file', target_id), score
    else:
        return "NEW", None, score

def index_skill(skill_id, content, metadata):
    """Registra ou atualiza uma skill na malha vetorial."""
    client = get_client()
    collection = client.get_or_create_collection(
        name=COLLECTION_NAME,
        metadata={"hnsw:space": "cosine"}
    )

    embedding = get_core_embedding(content)
    collection.upsert(
        ids=[skill_id],
        embeddings=[embedding],
        documents=[content],
        metadatas=[metadata]
    )
    return True

if __name__ == "__main__":
    # Teste rápido CLI
    if len(sys.argv) > 1:
        test_diff = sys.argv[1]
        status, target, score = analyze_diff(test_diff)
        print(f"[RESULT] STATUS: {status} | ALVO: {target} | SCORE: {score:.4f}")
