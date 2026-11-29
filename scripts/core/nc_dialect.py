"""
[NC-06] NeuralClaw Dialect - Compressão Semântica AAAK
Doutrina: Titanium | Absolute Lean
Filosofia MemPalace-SOTA: Abreviação Lossy O(1) para Contexto Otimizado L1
"""

import re
from typing import Dict, Any

# Heurísticas O(1) sem chamada de API LLM
# Foco: Filtrar "Small Talk" e amplificar o sinal "Signal-to-Noise Ratio"
STRUCTURAL_PATTERNS = [
    (r'(?i)\b(decidimos|escolhemos|optamos por|we decided|chose)\b', '[DECISION]'),
    (r'(?i)\b(porque|pois|devido a|razão:|because|due to)\b', '[BECAUSE]'),
    (r'(?i)\b(bug|erro|falha|exceção|error|fail|crash)\b', '[INCIDENT]'),
    (r'(?i)\b(solução|fix|resolvido via|patch|solution|resolved)\b', '[SUTURE]'),
    (r'(?i)\b(arquitetura|estrutura|padrão|design|architecture|pattern)\b', '[CORE]'),
    (r'(?i)\b(lembre-se|importante|aviso|warning|note|remember)\b', '[ADVICE]'),
]

def apply_aaak_abbreviation(text: str) -> str:
    """
    Comprime o texto detectando sinais vitais semânticos na sintaxe bruta.
    """
    if not text:
        return text
        
    compressed = text
    boost_count = 0
    words_total = len(text.split())
    
    # 1. Aplicação de Flags Estruturais
    for pattern, tag in STRUCTURAL_PATTERNS:
        matches = len(re.findall(pattern, compressed))
        if matches > 0:
            compressed = re.sub(pattern, f"{tag}", compressed)
            boost_count += matches

    # 2. Highlight de Código (CamelCase / snake_case)
    # Blinda com crases `UserController`, `process_data`
    code_pattern = r'\b([A-Z][a-zA-Z0-9]+[A-Z][a-zA-Z0-9]+|[a-z]+_[a-z_]+)\b'
    code_matches = re.finditer(code_pattern, compressed)
    
    offset = 0
    for match in code_matches:
        term = match.group(1)
        if len(term) < 4: continue
        
        start, end = match.start() + offset, match.end() + offset
        if start > 0 and compressed[start-1] == '`': continue
        
        repl = f"`{term}`"
        compressed = compressed[:start] + repl + compressed[end:]
        offset += 2
        boost_count += 1
        
    # Confidence-Gate: Se menos de 2% das palavras sofreram boost, o texto é muito 'opaco'
    confidence_ratio = (boost_count / words_total) if words_total > 0 else 0
    if boost_count == 0 or confidence_ratio < 0.02:
        return "" # Retorna vazio sinalizando ao Dispatcher para usar o Verbatim L3

    return compressed

def compress_for_l1(text: str, max_tokens: int = 200) -> str:
    """Prepara o bloco enxuto para injeção no Wake-up."""
    abbreviated = apply_aaak_abbreviation(text)
    
    if not abbreviated:
        return text[:max_tokens * 4] + "..." # Fallback cru aproximado
        
    # O corte duro cirúrgico para não estourar o Prompt System
    if len(abbreviated) > max_tokens * 4: # 1 token = ~4 chars
        abbreviated = abbreviated[:max_tokens * 4] + "... [TRUNCATED AAAK]"
        
    return abbreviated
