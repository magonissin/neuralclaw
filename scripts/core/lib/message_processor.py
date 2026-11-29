"""
message_processor.py — NeuralClaw Core Lib [STRIKE 3 | OMEGA REFACTOR]
Módulo atômico de pré-processamento de mensagens para o dispatcher.
Encapsula: SlidingWindowSniper, MessageSanitizer, TokenGuard.
"""

import sys

# ──────────────────────────────────────────────────────
# 1. SLIDING WINDOW TOKEN SNIPER (Titanium V2)
#    Preserva System Prompt (index 0) + turnos atômicos.
# ──────────────────────────────────────────────────────
import os
import sys

# Normalização cirúrgica do BASE_DIR para acessar o módulo config
BASE_DIR = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

from config.settings import WINDOW_SIZE

def apply_sliding_window(system_msgs: list, non_system_msgs: list) -> list:
    """
    Trunca o histórico de mensagens não-sistema para WINDOW_SIZE.
    Garante integridade atômica: se o primeiro item do slice for 'tool',
    retrocede até encontrar o 'assistant:tool_calls' original.
    Retorna a lista não-sistema corrigida.
    """
    if len(non_system_msgs) <= WINDOW_SIZE:
        return non_system_msgs

    sliced: list = list(non_system_msgs[-WINDOW_SIZE:])  # type: ignore[assignment]

    # HACK ATÔMICO: retrocede se o slice começar com 'tool' órfão.
    while sliced and sliced[0].get("role") == "tool":
        prev_idx = len(non_system_msgs) - len(sliced) - 1
        if prev_idx >= 0:
            sliced.insert(0, non_system_msgs[prev_idx])
        else:
            break

    return sliced

# ──────────────────────────────────────────────────────
# 2. MESSAGE SANITIZER (Protocolo V111.6)
#    Remove 'reasoning_content' e variantes para evitar
#    crash 400 no Groq.
# ──────────────────────────────────────────────────────
import re

_SANITIZE_KEYS = ("reasoning_content", "thought", "reasoning")

def sanitize_messages(non_system_msgs: list) -> None:
    """Purga in-place chaves de raciocínio interno e tags de texto (Deep Shard)."""
    for m in non_system_msgs:
        # 1. Purga de chaves de metadados
        for key in _SANITIZE_KEYS:
            if key in m:
                del m[key]

        # 2. Purga agressiva de tags no conteúdo (Deep Shard OMEGA)
        # Captura tags fechadas ou abertas (borda) para evitar leaks em streaming.
        if "content" in m and isinstance(m["content"], str):
            m["content"] = re.sub(
                r'<(ultrathink|think|thought|reasoning)\b[^>]*>.*?(?:</\1>|$)',
                '',
                m["content"],
                flags=re.DOTALL
            ).strip()

# ──────────────────────────────────────────────────────
# 3. TOKEN GUARD (Titanium V112 - Payload Shield)
#    Garante que o payload total não estoure o TPM do Groq.
#    Estimativa: 4 chars/token. Limite: 7.5K tokens = 30K chars.
# ──────────────────────────────────────────────────────
MAX_CHARS = 30_000

def _count_chars(messages: list) -> int:
    total = 0
    for m in messages:
        content = m.get("content", "")
        if isinstance(content, str):
            total += len(content)
        elif isinstance(content, list):
            for part in content:
                if part.get("type") == "text":
                    total += len(part.get("text", ""))
    return total

def apply_token_guard(system_msgs: list, non_system_msgs: list) -> list:
    """
    Remove mensagens do INÍCIO do histórico não-sistema quando o payload
    excede MAX_CHARS. Preserva contexto recente.
    Retorna a lista não-sistema corrigida.
    """
    while len(non_system_msgs) > 2 and _count_chars(system_msgs + non_system_msgs) > MAX_CHARS:
        sys.stderr.write(
            f"[TOKEN_GUARD] Purgando mensagem densa para evitar 429... "
            f"Chars: {_count_chars(system_msgs + non_system_msgs)}\n"
        )
        non_system_msgs.pop(0)
    return non_system_msgs

# ──────────────────────────────────────────────────────
# 4. ORCHESTRATOR — API Pública do Módulo
# ──────────────────────────────────────────────────────
def process_messages(messages: list) -> list:
    """
    Pipeline completo de pré-processamento de mensagens.
    Ordem: Sniper → Sanitizer → TokenGuard.
    Retorna a lista de mensagens processadas (system + non-system).
    """
    system_msgs     = [m for m in messages if m.get("role") == "system"]
    non_system_msgs = [m for m in messages if m.get("role") != "system"]

    # Fase 1 — Sniper
    non_system_msgs = apply_sliding_window(system_msgs, non_system_msgs)

    # Fase 2 — Sanitizer (in-place)
    sanitize_messages(non_system_msgs)

    # Fase 3 — Token Guard
    non_system_msgs = apply_token_guard(system_msgs, non_system_msgs)

    return system_msgs + non_system_msgs
