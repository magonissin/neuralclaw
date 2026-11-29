import time
import re
import sys

# ──────────────────────────────────────────────────────
# NEXUS PROTOCOL V1 — Detector de Roteamento Automático
# Agentes que devem ser despachados para o Gemini CLI (2M tokens)
# ──────────────────────────────────────────────────────
_NEXUS_AGENTS = frozenset({"researcher", "oraculo", "nexus", "deepresearch"})

def detect_nexus_target(agents: list) -> dict:
    """Flageia o prompt como NEXUS_TARGET se contiver agente de alta-IQ."""
    for ag in agents:
        if ag.lower() in _NEXUS_AGENTS:
            return {"target": "NEXUS_TARGET", "signal": "USE_GEMINI_CLI", "nexus_agent": ag}
    return {"target": "STANDARD", "signal": None, "nexus_agent": None}

async def scout_intent(prompt: str, ast_map: dict) -> dict:
    """Classifica a intenção do prompt e extrai contexto AST antes do LLM pesado."""
    start_time = time.time()

    # 1. Regex rápida para capturar agentes e módulos mencionados
    agentes_alvo = re.findall(r'@(\w+)', prompt)
    arquivos_alvo = re.findall(r'(\w+\.py|\w+\.md|\w+\.html)', prompt)

    # 2. Classificação de Intenção via Modelo Leve
    intent = "CODE"  # Fallback soberano
    try:
        import httpx
        scout_payload = {
            "model": "ollama_chat/qwen2.5:0.5b",  # micro-model mapeado no litellm_config.yaml
            "messages": [
                {"role": "system", "content": "Você é um classificador ultra-rápido. Retorne APENAS uma palavra: CODE, PLAN, AUDIT ou CHAT."},
                {"role": "user", "content": prompt[:500]}  # Trunca para sub-50ms
            ],
            "max_tokens": 5,
            "temperature": 0.1,
            "stream": False
        }
        async with httpx.AsyncClient(timeout=30.0) as client:
            try:
                r = await client.post("http://localhost:4000/v1/chat/completions", json=scout_payload)
                if r.status_code == 200:
                    raw = r.json()["choices"][0]["message"]["content"].strip().upper()
                else:
                    raise httpx.HTTPStatusError("Hub Offline", request=None, response=r)
            except (httpx.TimeoutException, httpx.HTTPError, httpx.HTTPStatusError):
                # FALLBACK REATIVO: Bypass Hub -> Ollama Direto (Porta 11434)
                sys.stderr.write("[SCOUT] Hub falhou. Acionando Fallback Direto (Ollama:11434)...\n")
                scout_payload["model"] = "qwen2.5:0.5b" # Nome nativo no Ollama
                r = await client.post("http://localhost:11434/v1/chat/completions", json=scout_payload)
                raw = r.json()["choices"][0]["message"]["content"].strip().upper()

            if raw in {"CODE", "PLAN", "AUDIT", "CHAT"}:
                intent = raw
    except Exception as e:
        sys.stderr.write(f"[SCOUT WARN] Fallback silencioso: {e}\n")

    # 3. Extração AST (Pré-leitura Lean: apenas assinaturas)
    contexto_ast = ""
    before_size = len(prompt)
    if arquivos_alvo:
        for arq in arquivos_alvo:
            if arq in ast_map:
                contexto_ast += f"\n--- AST de {arq} ---\n{ast_map[arq]}\n"

    elapsed = (time.time() - start_time) * 1000
    sys.stderr.write(f"[SCOUT] Intenção: {intent} | Alvos: {arquivos_alvo} | Latência: {elapsed:.2f}ms\n")
    sys.stderr.write(f"[SCOUT] Context size before: {before_size} chars | AST injetado: {len(contexto_ast)} chars.\n")

    # NEXUS PROTOCOL V1: detecta roteamento automático para Gemini CLI
    nexus_info = detect_nexus_target(agentes_alvo)
    if nexus_info["signal"]:
        sys.stderr.write(f"[NEXUS SCOUT] @{nexus_info['nexus_agent']} detectado → Sinal USE_GEMINI_CLI emitido.\n")

    return {
        "intent": intent,
        "agents": agentes_alvo,
        "files": arquivos_alvo,
        "ast_context": contexto_ast,
        "nexus_signal": nexus_info["signal"],
        "nexus_agent": nexus_info["nexus_agent"]
    }
