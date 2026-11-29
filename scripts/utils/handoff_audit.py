import sys
import litellm
from scripts.utils.claw_logger import get_logger
from dotenv import dotenv_values

# Sincroniza com o Vault do Sistema
VAULT_PATH = r"D:\neuralclaw\security\vault\.env"
env_vars = dotenv_values(VAULT_PATH)

logger = get_logger("HandoffAudit")

def dispatch_to_agent(agent_role: str, prompt: str) -> str:
    """Simula o despacho para um agente específico via LiteLLM."""
    try:
        # Usa a primeira chave disponível no env_vars para o teste
        api_key = next((v for k, v in env_vars.items() if k.startswith("GEMINI_OPENCLAW_KEY_")), None)

        response = litellm.completion(
            model="gemini/gemini-1.5-flash", # Flash para economia de tokens no teste
            messages=[
                {"role": "system", "content": f"Você é o Agente NeuralClaw: {agent_role}. Obedeça estritamente as diretrizes."},
                {"role": "user", "content": prompt}
            ],
            api_key=api_key
        )
        return response.choices[0].message.content
    except Exception as e:
        logger.error(f"Erro no despacho para {agent_role}: {e}")
        return f"[ERROR] {e}"

def run_handoff_stress_test():
    logger.info("[🛡️ HANDOFF TEST] Iniciando auditoria de Sincronia...")

    # TIER 1: O Estrategista
    directive_architect = "Gere uma especificação de UM parágrafo para um botão de login. REGRA DE OURO INVIOLÁVEL: O botão DEVE usar a cor exata '#FF5500'. Não escreva código."
    response_arch = dispatch_to_agent("architect", directive_architect)
    logger.info(f"[ALPHA TIER] @architect output gerado. Tamanho: {len(response_arch)} chars.")

    # TIER 2: O Gerente
    directive_pm = f"Baseado na especificação a seguir, crie as tarefas de engenharia. Mantenha as restrições de cor intactas.\n\nSPEC:\n{response_arch}"
    response_pm = dispatch_to_agent("pm", directive_pm)
    logger.info(f"[ALPHA TIER] @pm output gerado. Tamanho: {len(response_pm)} chars.")

    # TIER 3: O Executor
    directive_build = f"Escreva APENAS o código do componente React (Tailwind) baseado nestas tarefas. Cumpra todas as regras visuais.\n\nTAREFAS:\n{response_pm}"
    response_build = dispatch_to_agent("build", directive_build)

    # VALIDAÇÃO FÍSICA NO METAL
    if "#FF5500" in response_build:
        logger.critical("✅ [SUCESSO DE HANDOFF] O @build manteve a Regra de Ouro do @architect. Contexto intacto.")
        print("✅ [TRIUNFO] Contexto Hermético. Cor #FF5500 detectada no código final.")
    else:
        logger.error("❌ [FALHA CATASTRÓFICA] O @build alucinou e perdeu a Regra de Ouro. Degradação de contexto detectada.")
        print(f"❌ [FALHA] Degradação de Contexto Detectada. Regra de Ouro perdida.\nDebug: {response_build[:100]}")

if __name__ == "__main__":
    run_handoff_stress_test()
