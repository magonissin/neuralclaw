# -*- coding: utf-8 -*-
"""
Configurações Globais do NeuralClaw
Doutrina: Titanium V2 | RAG Ativo
"""
import os

def _get_env_int(key: str, default: int) -> int:
    try:
        return int(os.environ.get(key, default))
    except ValueError:
        return default

def _get_env_bool(key: str, default: bool) -> bool:
    val = os.environ.get(key, str(default)).strip().lower()
    return val in ("1", "true", "yes", "on")

# ──────────────────────────────────────────────────────
# CÓRTEX DE MEMÓRIA (Context & RAG)
# ──────────────────────────────────────────────────────
WINDOW_SIZE = _get_env_int("NC_WINDOW_SIZE", 10)
NC_RAG_ENABLED = _get_env_bool("NC_RAG_ENABLED", True)
RAG_QUERY_N = _get_env_int("NC_RAG_QUERY_N", 5)

# ──────────────────────────────────────────────────────
# SYNC WATCHER (Sincronia Incremental)
# ──────────────────────────────────────────────────────
SYNC_POLL_INTERVAL = _get_env_int("NC_SYNC_POLL_INTERVAL", 60)
