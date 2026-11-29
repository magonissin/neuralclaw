# -*- coding: utf-8 -*-
"""
skill_synthesizer.py - Forjador Masterpiece de Skills [V260.24]
Doutrina: Absolute Lean | Titanium | Zero-Guessing
Inclui a 'Forja da Vacina' (Override 1) e 'Metadados de Cemitério' (Override 2)
"""
import sys
import os
import time
import json
import uuid
import re

# Injeção de Path
BASE_DIR = r"D:\neuralclaw"
sys.path.append(os.path.join(BASE_DIR, "scripts"))
sys.path.append(os.path.join(BASE_DIR, "scripts", "utils"))

try:
    from utils.semantic_diff import analyze_diff, index_skill, get_client
    from vector_indexer import get_core_embedding
except ImportError:
    sys.stderr.write("ERRO: Modulos vetoriais ausentes.\n")
    sys.exit(1)

ROI_THRESHOLD = 0.92

def sanitize_payload(payload_str):
    """
    Zero-Knowledge Scrubber: Intercepts keys and sensitive IPs
    """
    payload_str = re.sub(r'(sk-[a-zA-Z0-9]{20,})', '[VAULT_REF: SECURE_VAULT]', payload_str)
    payload_str = re.sub(r'(ghp_[a-zA-Z0-9]{36})', '[VAULT_REF: SECURE_VAULT]', payload_str)
    payload_str = re.sub(r'(eyJ[a-zA-Z0-9_-]*\.[a-zA-Z0-9_-]*\.[a-zA-Z0-9_-]*)', '[VAULT_REF: SECURE_VAULT]', payload_str)
    payload_str = re.sub(r'(?<!127\.0\.0\.1)(?<!0\.0\.0\.0)(?<!localhost)\b(\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3}(:\d{1,5})?)\b', '[VAULT_REF: SECURE_VAULT]', payload_str)
    return payload_str

def calculate_roi(impact_production, reuse_potential, confidence, token_cost, entropy):
    """Fórmula ROI Hermes V260 - Filtra Ruído de Ouro"""
    try:
        roi = (impact_production * reuse_potential * confidence) / (token_cost + entropy)
        return round(roi, 3)
    except ZeroDivisionError:
        return 0.0

def archive_as_negative_example(payload):
    """
    [ OVERRIDE 1: A FORJA DA VACINA (HACK #10) ]
    Vetoriza log de falha (ROI Baixo ou Bugs) no ChromaDB.
    Ensina ao modelo exatamento o que NÃO fazer (Stochastic Noise).
    """
    try:
        client = get_client()
        collection = client.get_or_create_collection(
            name="nc_negative_examples",
            metadata={"hnsw:space": "cosine"}
        )

        doc_id = f"vacina_{uuid.uuid4().hex[:8]}"
        content = sanitize_payload(json.dumps(payload, ensure_ascii=False))
        embedding = get_core_embedding(content)

        collection.upsert(
            ids=[doc_id],
            embeddings=[embedding],
            documents=[content],
            metadatas=[{"type": "stochastic_noise", "timestamp": str(time.time())}]
        )
        print(f"[VACINA] Exemplo Negativo {doc_id} selado na base vetorial.")
    except Exception as e:
        print(f"[ERRO-VACINA] Falha ao arquivar exemplo negativo: {e}")

def forge_skill(handoff_content, diff_content, metrics):
    """
    Destila inteligência em uma SKILL.md.
    """
    roi = calculate_roi(
        metrics.get("impact", 1.0),
        metrics.get("reuse", 1.0),
        metrics.get("confidence", 1.0),
        metrics.get("cost", 1.0),
        metrics.get("entropy", 0.1)
    )

    payload = {
        "handoff": handoff_content,
        "diff": diff_content,
        "roi": roi,
        "metrics": metrics
    }

    # Avaliação de Guilhotina (Falha crassa ou Ruído)
    if roi < ROI_THRESHOLD or metrics.get("has_bugs", False):
        print(f"[REJEITADO] ROI Insuficiente ({roi}) ou Bug Critico Detectado. Acionando VACINA.")
        archive_as_negative_example(payload)
        return False

    print(f"[APROVADO] ROI Hermetico: {roi}. Iniciando Forja SOTA 2026...")

    # Análise Semântica: Identifica se é Evolução de Sub-agente
    status, target, score = analyze_diff(diff_content)
    skill_id = target if status == "EVOLUTION" else f"skill_{uuid.uuid4().hex[:8]}"

    # [ OVERRIDE 2: PREPARAÇÃO PARA O CEMITÉRIO (HACK #4) ]
    metadata = {
        "created_at": time.time(),
        "last_used_at": time.time(),
        "usage_count": 1, # Incrementado pelo workflow a cada uso real
        "roi": roi,
        "status": status,
        "source": "skill_synthesizer"
    }

    skill_content = sanitize_payload(
        f"---\n"
        f"description: Skill gerada automaticamente via Meta-Cognicao\n"
        f"---\n"
        f"# {skill_id.upper()}\n\n"
        f"> **ROI Hermes:** {roi} | **Score Semantico:** {score:.4f}\n\n"
        f"Acao automatica baseada no DIFF.\n"
    )

    # Indexamos na Malha Vetorial Dourada
    index_skill(skill_id, skill_content, metadata)
    print(f"[OK FORJADA] {status} -> {skill_id} (ROI: {roi})")

    # Persistimos o Arquivo Físico
    skill_dir = os.path.join(BASE_DIR, "arsenal_skills", skill_id)
    os.makedirs(skill_dir, exist_ok=True)

    with open(os.path.join(skill_dir, "SKILL.md"), "w", encoding="utf-8") as f:
        f.write(skill_content)

    # [ OVERRIDE 3: ROBUSTEZ EMPÍRICA (HACK #12) ]
    # Injeta a verificação obrigatória
    import shutil
    template_path = os.path.join(BASE_DIR, "scripts", "templates", "skill_verification.py")
    if os.path.exists(template_path):
        shutil.copy(template_path, os.path.join(skill_dir, "skill_verification.py"))

    return True

if __name__ == "__main__":
    print("\n--- TESTE DE DRY-RUN (META-COGNICAO) ---")

    print("\n1. Testando Input Valido (Ouro Tecnico)...")
    forge_skill(
        "Workflow de otimizacao completado",
        "Diff contendo remocao de overengineering",
        {"impact": 2.0, "reuse": 1.5, "confidence": 0.95, "cost": 0.5, "entropy": 0.1, "has_bugs": False}
    )

    print("\n2. Testando Input Invalido (Ruido de Sintaxe/Alucinacoes)...")
    forge_skill(
        "Tentativa e erro",
        "print('teste')",
        {"impact": 0.5, "reuse": 0.5, "confidence": 0.5, "cost": 1.0, "entropy": 0.9, "has_bugs": True}
    )
