"""
[NC-GUILHOTINA] Truncation Protocol O(1) — Guilhotina Determinística.
Doutrina: Absolute Lean | Titanium V260.28-S
MANDATO: Lógica pura (sem LLM). Tolerância a dicionários ou objetos Pydantic.
"""

MAX_HISTORY_MESSAGES = 4  # Mantém as últimas 4 trocas intactas (Quente)
MAX_SUMMARY_CHARS = 480   # ~120 tokens

def truncate_for_litellm(messages: list) -> list:
    """
    Compacta o 'miolo frio' do histórico mantendo o System Prompt e o rastro recente.
    Suporta listas de dicts ou objetos (acesso via .get ou getattr).
    """
    # Se histórico for curto, bypass atômico
    if len(messages) <= (MAX_HISTORY_MESSAGES + 1):
        return messages

    try:
        # 1. Isola as pontas
        # Preserva messages[0] se for system
        first = messages[0]
        role_0 = getattr(first, "role", None) or first.get("role")
        has_system = (role_0 == "system")
        
        sys_msg = messages[0] if has_system else None
        hot_tail = messages[-MAX_HISTORY_MESSAGES:]
        
        # 2. Extrai o miolo frio (entre o system e o tail)
        cold_idx_start = 1 if has_system else 0
        cold_body = messages[cold_idx_start:-MAX_HISTORY_MESSAGES]
        
        if not cold_body:
            return messages

        # 3. Compressão Determinística O(1) (Zero LLM)
        # Extrai fragments de texto para manter o contexto sem estourar
        raw_cold_fragments = []
        for m in cold_body:
            content = getattr(m, "content", "") or m.get("content", "")
            role = getattr(m, "role", "unknown") or m.get("role", "unknown")
            if isinstance(content, list): # Suporte a conteúdo multimodal
                content = " ".join([b.get("text", "") for b in content if b.get("type") == "text"])
            raw_cold_fragments.append(f"{role}: {str(content)[:100]}")
        
        raw_text = "\n".join(raw_cold_fragments)
        
        # Guilhotina Física: trunca pelo meio se exceder budget
        if len(raw_text) > MAX_SUMMARY_CHARS:
            half = MAX_SUMMARY_CHARS // 2
            summary = raw_text[:half] + "\n[... HISTÓRICO EXPURGADO PELA GUILHOTINA OMEGA ...]\n" + raw_text[-half:]
        else:
            summary = raw_text

        # 4. Reconstrói o Array
        summary_msg = {"role": "assistant", "content": f"### L4: CONTEXTO COMPRIMIDO (DETERMINÍSTICO)\n{summary}"}
        
        new_history = []
        if sys_msg: new_history.append(sys_msg)
        new_history.append(summary_msg)
        new_history.extend(hot_tail)
        
        return new_history

    except Exception:
        # Fail-safe: se falhar, devolve original (melhor estourar que crashar o Daemon)
        return messages
