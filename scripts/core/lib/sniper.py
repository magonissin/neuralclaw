import os
import time
import re
import sys
from core.lib.infra_utils import load_gemini_carousel

RADIO_LOCK = r"D:\neuralclaw\memory\radio\mission_active.lock"

def inject_omega_routing(messages, user_text):
    """
    Sniper/Sanitizer extraído do dispatcher legado.
    Analisa os comandos e injeta ganchos táticos (Rádio e Nexus).
    """
    # V260.4: SINALIZADOR E HOOK DE MISSÃO
    is_telegram = user_text.startswith("/") or "[RADIO_STRIKE]" in user_text or "[RADIO_PROTOCOL_ACTIVE]" in user_text

    if is_telegram:
        try:
            os.makedirs(os.path.dirname(RADIO_LOCK), exist_ok=True)
            with open(RADIO_LOCK, "w") as f: f.write(str(time.time()))

            hook_msg = {
                "role": "system",
                "content": "[RADIO_PROTOCOL_ACTIVE] Missão via Comando Telegram. "
                           "Ao concluir, você DEVE gerar o rastro físico executando: "
                           "python D:\\neuralclaw\\scripts\\bridge\\emit_radio.py \"Sumário da Ação\""
            }
            messages.insert(0, hook_msg)
        except: pass

    # NEXUS PROTOCOL V1 — Roteamento automático para Gemini CLI
    _NEXUS_PATTERN = re.compile(r'@(researcher|oraculo|nexus|deepresearch)', re.IGNORECASE)
    if _NEXUS_PATTERN.search(user_text):
        try:
            gemini_key = load_gemini_carousel()
            if gemini_key:
                os.environ["GEMINI_API_KEY"] = gemini_key
                sys.stderr.write(f"[NEXUS GATE] @researcher detectado → Chave Gemini injetada.\n")

            nexus_hook = {
                "role": "system",
                "content": (
                    "[NEXUS PROTOCOL V1 ATIVO] O agente @researcher foi invocado. "
                    "Para este tipo de missão (pesquisa, OSINT), você DEVE utilizar o motor Gemini CLI. "
                    "Execute a pesquisa com: gemini '<prompt>'. "
                    "Injete o resultado no canal de rádio ao concluir."
                )
            }
            messages.insert(0, nexus_hook)
        except Exception as e:
            sys.stderr.write(f"[NEXUS GATE] Erro ao ativar carrossel: {e}\n")

    return messages
