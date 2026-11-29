# -*- coding: utf-8 -*-
"""
strategy_governor.py — O Governador Estratégico (Octógono V108.0)
Doutrina: Absolute Lean | Zero-Token Routing | Titanium Resiliência
Socket 8: Metacognição — Roteia inteligência baseado em saúde sistêmica.
"""
import os
import re
import json
import sys

# === CONSTANTES ENGESSADAS ===
# Thresholds de decisão (ms)
LATENCY_CRISIS_MS = 500
LATENCY_WARNING_MS = 250

# Mapa de roteamento Titanium
# Cada nível mapeia: custo crescente, inteligência crescente
ROUTE_MAP = {
    "local":       "litellm/speed-king",   # Nivel 0: Usando alias para fallback total
    "flash":       "sambanova/Meta-Llama-3.1-8B-Instruct", # Nivel 1: Flash economy
    "standard":    "litellm/speed-king",   # Nível 2: Padrão com redundância LiteLLM
    "oracle":      "gemini/gemini-1.5-pro-latest", # Nível 3: Oráculo completo
}

# Regex para detectar complexidade de tarefa (level trigger)
ORACLE_PATTERN = re.compile(
    r'(?i)\b(refatorar|arquitetura|redesign|migrar|rewrite|analyse|plan|spec|feature complexa)\b'
)
FLASH_PATTERN = re.compile(
    r'(?i)\b(lint|fix|bug simples|renomear|format|typo|README|comentar)\b'
)

def _read_healer_state() -> dict:
    """
    Lê o estado de saúde do sistema a partir do lock do Healer.
    Retorna dados de latência e status dos sockets.
    """
    healer_lock = r"D:\neuralclaw\logs\healer.lock.json"
    default = {"last_latency_ms": 0, "sockets": {}}
    if not os.path.exists(healer_lock):
        return default
    try:
        with open(healer_lock, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return default

def _classify_task(user_text: str) -> str:
    """
    Classifica a complexidade da task via regex do manifesto.
    Retorna: 'oracle' | 'standard' | 'flash'
    """
    if ORACLE_PATTERN.search(user_text):
        return "oracle"
    if FLASH_PATTERN.search(user_text):
        return "flash"
    return "standard"

def decide(user_text: str, current_model: str) -> dict:
    """
    Ponto de entrada do Governador.
    Retorna um dict com o modelo recomendado e o motivo.

    Hierarquia de decisão (Prioridade Descendente):
    1. Crise fisiológica (Healer latência > 500ms) -> FORCE LOCAL
    2. Alerta de latência (> 250ms) -> Downgrade para Flash
    3. Complexidade da Task (via Regex/Manifesto) -> Task-Appropriate
    """
    healer_state = _read_healer_state()
    latency_ms = healer_state.get("last_latency_ms", 0)

    # REGRA 1 (LEIS ENGESSADAS): Crise fisiológica — Soberania Local
    if latency_ms > LATENCY_CRISIS_MS:
        return {
            "model": ROUTE_MAP["local"],
            "reason": f"[GOVERNOR] CRISE: Latência {latency_ms}ms > {LATENCY_CRISIS_MS}ms. Rota: LOCAL.",
            "level": "local"
        }

    # REGRA 2: Alerta de latência — Downgrade preventivo
    if latency_ms > LATENCY_WARNING_MS:
        return {
            "model": ROUTE_MAP["flash"],
            "reason": f"[GOVERNOR] ALERTA: Latência {latency_ms}ms, downgrade preventivo. Rota: FLASH.",
            "level": "flash"
        }

    # REGRA 3: Complexidade da task
    task_level = _classify_task(user_text)
    return {
        "model": ROUTE_MAP[task_level],
        "reason": f"[GOVERNOR] TASK '{task_level.upper()}' detectada. Rota: {ROUTE_MAP[task_level]}.",
        "level": task_level
    }

if __name__ == "__main__":
    # CLI de teste rápido
    if len(sys.argv) > 1:
        query = " ".join(sys.argv[1:])
        result = decide(query, "")
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        print("[GOVERNOR] Uso: python strategy_governor.py '<task description>'")
