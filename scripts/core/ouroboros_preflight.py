"""
[NC-FANTASMA] Tripwire Visual — Defesa Avançada contra Ban/CAPTCHA.
Doutrina: Absolute Lean | Titanium V260.28-S
MANDATO: Retorno estritamente booleano (False = BLOCKED). Sem SystemExit.
"""

import httpx
import asyncio

async def preflight_guard(iteration: int = 0) -> bool:
    """
    Captura snapshot via Oculus (:4100) e valida contra bloqueios via Ollama Tier-C.
    Retorna False se o tripwire for ativado.
    """
    try:
        async with httpx.AsyncClient(timeout=5.0) as client:
            # 1. Fetch visual state
            cap_resp = await client.post("http://localhost:4100/capture")
            if cap_resp.status_code != 200:
                # Lean: Se Oculus estiver off, deixamos passar (quem sabe o alvo não está off?)
                return True
            
            b64 = cap_resp.json().get("base64")
            if not b64:
                return True

            # 2. Detecção Vision (Tier-C: llama3.2-vision)
            # Modelo local, latência baixa, zero vazamento de dados.
            payload = {
                "model": "llama3.2-vision",
                "prompt": (
                    "Does this image show any CAPTCHA, Cloudflare 'Verify you are human' page, "
                    "or an 'Access Denied/Forbidden' message? Reply ONLY with: BLOCKED or CLEAR."
                ),
                "images": [b64],
                "stream": False
            }
            
            # Timeout agressivo de 10s para visão local
            vision_resp = await client.post("http://localhost:11436/api/generate", json=payload, timeout=12.0)
            verdict = vision_resp.json().get("response", "CLEAR").strip().upper()

            if "BLOCKED" in verdict:
                print(f"[FANTASMA] Tripwire Ativado na Iteração {iteration}. Rota Interrompida.")
                return False

        return True # Clear

    except Exception:
        # Na dúvida, prossegue (Doutrina: não parar o sistema por falha interna de monitoria)
        return True
