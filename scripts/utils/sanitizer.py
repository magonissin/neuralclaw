import re

def sanitize_oracle_input(raw_text: str, max_chars: int = 50000) -> str:
    """
    [TITANIUM DOCTRINE] - ABSOLUTE LEAN SANITIZER
    Neutraliza vetores de Prompt Injection e estouro de contexto (DoS).
    """
    if not isinstance(raw_text, str):
        return "<external_data> [ERROR: Payload não-textual interceptado] </external_data>"

    # 1. Neutralização de Quebra de Confinamento (XML Jailbreak)
    # Impede que o texto lido feche as tags estruturais do DRAGON e dos Agentes
    critical_tags = r'</?(system_prompt|directives|cognitive_framework|ultrathink|the_ten_agents|identity)>'
    sanitized = re.sub(critical_tags, '[REDACTED_TAG]', raw_text, flags=re.IGNORECASE)

    # 2. Escudo contra Tokens Nativos (Model Hijacking)
    sanitized = sanitized.replace("<|im_start|>", "[T_START]").replace("<|im_end|>", "[T_END]")
    sanitized = sanitized.replace("[INST]", "[ I N S T ]").replace("[/INST]", "[ / I N S T ]")

    # 3. Guilhotina de Contexto (Anti-DoS)
    # Impede que o Oráculo engula um arquivo de 10MB e trave a malha vetorial
    if len(sanitized) > max_chars:
        sanitized = sanitized[:max_chars] + f"\n\n...[ALERTA TITANIUM: TRUNCADO EM {max_chars} CARACTERES PARA PRESERVAÇÃO DE CONTEXTO]..."

    return f"<external_data>\n{sanitized}\n</external_data>"
