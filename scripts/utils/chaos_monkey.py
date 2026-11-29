import litellm
from litellm.exceptions import RateLimitError
from scripts.utils.claw_logger import get_logger

logger = get_logger("ChaosMonkey")
original_completion = litellm.completion

# Variável de estado para simular que a primeira chave "queimou"
chaos_state = {"burned": False}

def simulated_completion(*args, **kwargs):
    if not chaos_state["burned"]:
        logger.warning("[💣 CAOS] Simulando Rate Limit 429 na Chave Principal...")
        chaos_state["burned"] = True
        # Simula o erro exato que o Gemini ou OpenAI retornaria
        raise RateLimitError("Simulated 429: Too Many Requests", llm_provider="google", model="gemini-1.5-pro")

    logger.info("[🛡️ RESILIÊNCIA] Segunda tentativa interceptada. Deixando passar (Fallback Ativado).")
    return original_completion(*args, **kwargs)

def inject_chaos():
    """Sobrescreve a função original do litellm com a nossa bomba."""
    litellm.completion = simulated_completion
    logger.critical("[💀 ENGENHARIA DO CAOS] Monkey Patch injetado no LiteLLM.")
