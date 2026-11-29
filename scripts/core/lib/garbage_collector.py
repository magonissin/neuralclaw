# -*- coding: utf-8 -*-
"""
garbage_collector.py - Semantic Garbage Collector (Fase 4 Masterpiece)
Expurga Skills com decaimento < 0.31 mantendo a base lean, rodando via ChromaDB + NumPy math.
"""
import sys
import os
import time
import shutil
import argparse

BASE_DIR = r"D:\neuralclaw"
sys.path.append(os.path.join(BASE_DIR, "scripts"))
sys.path.append(os.path.join(BASE_DIR, "scripts", "utils"))

try:
    from utils.semantic_diff import get_client, COLLECTION_NAME
except ImportError:
    sys.stderr.write("ERRO: utils/semantic_diff.py ausente.")
    sys.exit(1)

DECAY_THRESHOLD = 0.31

def calculate_decay(last_used_at, cosine_similarity=1.0):
    """
    Decay = 1 - (days_unused / 45) * cosine_similarity
    """
    days_unused = (time.time() - last_used_at) / (60 * 60 * 24)
    decay = 1 - (days_unused / 45) * cosine_similarity
    return decay

def prune_graveyard():
    client = get_client()
    collection = client.get_or_create_collection(name=COLLECTION_NAME)

    results = collection.get(include=["metadatas"])
    if not results or not results.get("ids"):
        print("[GC] Arquivo Vetorial vazio. Zero Skills decaidas.")
        return

    pruned_count = 0
    sk_to_delete = []

    graveyard_dir = os.path.join(BASE_DIR, ".context", "skills", "graveyard")
    os.makedirs(graveyard_dir, exist_ok=True)

    for i, skill_id in enumerate(results["ids"]):
        meta = results["metadatas"][i]
        if not meta:
            continue

        last_used_at = meta.get("last_used_at", time.time())
        # Default cosine = 1.0 (Assume fully verified if no other embedding math correlates to it now)
        decay = calculate_decay(last_used_at, 1.0)

        if decay < DECAY_THRESHOLD:
            sk_to_delete.append(skill_id)
            source_dir = os.path.join(BASE_DIR, "arsenal_skills", skill_id)
            if os.path.exists(source_dir):
                shutil.move(source_dir, os.path.join(graveyard_dir, skill_id))
            pruned_count += 1
            print(f"[GC] Skill {skill_id} (Decaimento: {decay:.2f}). Movida pro Cemiterio.")

    if sk_to_delete:
        collection.delete(ids=sk_to_delete)
        print(f"[GC] {pruned_count} skills removidas do vetor de imortalidade.")
    else:
        print("[GC] Nenhuma skill atingiu o limite critico de decaimento.")

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--prune", action="store_true", help="Executar rotina de pruning.")
    args = parser.parse_args()

    if args.prune:
        print("\n[GARBAGE COLLECTOR] Saneando Arvore Semantica...")
        prune_graveyard()
    else:
        print("Use --prune para executar a limpeza no disco.")
