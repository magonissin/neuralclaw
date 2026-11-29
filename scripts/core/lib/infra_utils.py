import os
import re
import random

def get_gemini_key(env_local: dict) -> str:
    """Extrai chaves do carrossel GEMINI_OPENCLAW_KEY_ e sorteia uma ativa."""
    keys = [v for k, v in env_local.items() if k.startswith("GEMINI_OPENCLAW_KEY_") and v.strip()]
    if keys:
        return random.choice(keys)
    return env_local.get("GEMINI_API_KEY", "")

def extract_tables(md_path):
    """Lê o arquivo MD e extrai as tabelas de Routing e Hydration via Regex."""
    with open(md_path, 'r', encoding='utf-8') as f:
        content = f.read()

    routing_rules = []
    hydration_rules = []

    # Extrair [ROUTING_TABLE]
    routing_match = re.search(r'### \[ROUTING_TABLE\].*?\n\|.*?\n\|-.*?\n(.*?)(?=\n\n|\n#)', content, re.DOTALL)
    if routing_match:
        for line in routing_match.group(1).strip().split('\n'):
            # Usa regex para dividir por '|' mas ignora '\|'
            parts = [p.strip() for p in re.split(r'(?<!\\)\|', line)[1:-1]]
            if len(parts) >= 4:
                raw_pattern = parts[0].strip('`')
                regex_pattern = raw_pattern.replace('\\|', '|')

                # Cleanup internal (?i) if present since we use re.IGNORECASE dynamically
                if regex_pattern.startswith('(?i)'):
                    regex_pattern = regex_pattern[4:]

                # Fix double escaped word boundaries and slashes from markdown parsing
                regex_pattern = regex_pattern.replace('\\\\b', '\\b')
                regex_pattern = regex_pattern.replace('\\b', r'\b')

                routing_rules.append({
                    "regex": regex_pattern,
                    "agent": parts[1].strip('`'),
                    "workflow": parts[2].strip('`'),
                    "action": parts[3]
                })

    # Extrair [CONTEXT_HYDRATION]
    hydration_match = re.search(r'### \[CONTEXT_HYDRATION\].*?\n\|.*?\n\|-.*?\n(.*?)(?=\n\n|\n#)', content, re.DOTALL)
    if hydration_match:
        for line in hydration_match.group(1).strip().split('\n'):
            parts = [p.strip() for p in line.split('|')[1:-1]]
            if len(parts) >= 2:
                regex_pattern = parts[0].strip('`')
                file_path = parts[1].strip('`')
                # Relativo à raiz D:\neuralclaw
                full_path = os.path.join(r"D:\neuralclaw", file_path)
                hydration_rules.append({
                    "regex": regex_pattern,
                    "file": full_path
                })

    return routing_rules, hydration_rules

def load_gemini_carousel() -> str:
    """
    Carrossel Redundante de Chaves Gemini (Nexus Protocol V1).
    Lê dois cofres em sequência: global (WinSW) → local (IDE).
    Override: o último .env com a chave ganha (dev local = prioridade).
    Fallback: Env var GEMINI_API_KEY já injetada pelo SO.
    """
    from dotenv import dotenv_values

    # Cofre 1: Vault global (gerido pelo WinSW)
    vault_global = r"D:\neuralclaw\security\vault\.env"
    # Cofre 2: Vault local do usuário (IDE / Archie)
    vault_local = r"%USERPROFILE%\.openclaw\.env"

    # Constrói carrossel combinando ambos (local sobrescreve global)
    merged: dict = {}
    for path in [vault_global, vault_local]:
        try:
            merged.update(dotenv_values(path))
        except Exception:
            pass  # Graceful: vault ausente não quebra o sistema

    # Garante que o binário gemini esteja no PATH sem intervenção manual
    os.environ.setdefault("GEMINI_CLI_PATH", "gemini")

    # Sorteia uma chave ativa do carrossel
    key = get_gemini_key(merged)

    # Fallback final: var de ambiente já existente no SO
    if not key:
        key = os.environ.get("GEMINI_API_KEY", "")

    return key

# === MULTI-STT VAULT (V260.8) ===
from itertools import cycle
import tenacity

def load_keys_with_carousel() -> dict:
    """Carrega os cofres com prioridade soberana: .env local > .env global > os.environ."""
    from dotenv import dotenv_values
    vault_global = r"D:\neuralclaw\security\vault\.env"
    vault_local = r"%USERPROFILE%\.openclaw\.env"

    # 1. Base: Variáveis de Ambiente (Menor Prioridade)
    merged: dict = {k: v for k, v in os.environ.items() if "GROQ" in k or "DEEPGRAM" in k}

    # 2. Solo: Cofres .env (Maior Prioridade - Sobrescrevem sistema)
    for path in [vault_global, vault_local]:
        try:
            data = dotenv_values(path)
            if data:
                # Apenas chaves com valor real entram
                filtered_data = {k: v for k, v in data.items() if v and len(str(v)) > 10}
                merged.update(filtered_data)
        except Exception:
            pass
    return merged

class STTKeyPool:
    def __init__(self):
        keys = load_keys_with_carousel()
        # Filtro Rigoroso: Apenas chaves Groq autênticas (gsk_) escapam da purga
        groq_keys = [v for k, v in keys.items() if k.startswith("GROQ_API_KEY") and v and str(v).startswith("gsk_")]
        dg_keys = [keys.get("DEEPGRAM_API_KEY")]

        self.groq = cycle(groq_keys if groq_keys else [""])
        self.deepgram = cycle([k for k in dg_keys if k] if any(dg_keys) else [""])
        self.current = "groq"
        self.has_groq = bool(groq_keys)
        self.has_dg = any(dg_keys)

    @tenacity.retry(wait=tenacity.wait_exponential(multiplier=0.5, min=1, max=3), retry=tenacity.retry_if_exception_type(Exception), stop=tenacity.stop_after_attempt(3))
    def get_client_key(self, provider="groq"):
        """Retorna uma key ciclando pelas disponíveis."""
        if provider == "groq" and self.has_groq:
            return next(self.groq)
        elif provider == "deepgram" and self.has_dg:
            return next(self.deepgram)
        return ""
