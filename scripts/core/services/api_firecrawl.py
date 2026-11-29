"""
[NC-SHADOW-OPS] Motor de Extração de Conteúdo B2B via Firecrawl REST API.
Doutrina: Absolute Lean | Sniper Extractions | Resiliência Bruta.
"""

import httpx
import asyncio
import sys
import os

# Caminho para orquestração
sys.path.append(r"D:\neuralclaw")
from scripts.core.services.config_service import ConfigService
from scripts.core.services.hunter_vault import _log_error

class FirecrawlSniper:
    """
    Interface REST para o Firecrawl (/v1/scrape).
    Foca em extrair o DNA comercial do site em Markdown puro.
    """
    def __init__(self):
        self.config = ConfigService()
        self.api_key = self.config.get_firecrawl_key()
        self.base_url = "https://api.firecrawl.dev/v1"

    async def scrape_site_content(self, url: str) -> str:
        """
        Extrai o conteúdo principal do site em modo sniper (Markdown).
        Mandato SOTA: Economia de créditos e tokens.
        """
        # MOCK TATICO REFORÇADO (Lei Paul - Protocolo Fantasma v2)
        if str(self.api_key).strip().upper() == "MOCK":
            print(f"[*] [FIRECRAWL FANTASMA] Modo simulação ativo. Extraindo Markdown de {url}...")
            await asyncio.sleep(1.0)
            if "lixo" in url.lower():
                return "# Advogados de Família\nNós fazemos divórcios e pensão alimentícia. Atendemos pessoas físicas. IRPF."
            return f"# Escritório Tributário\n## Especialidade Corporativa\nSomos especialistas em M&A, reestruturação societária e Direito Tributário Corporativo. Atendemos apenas grandes empresas e fundos de investimento."

        if not self.api_key:
            print("[❌ FIRECRAWL] Erro: FIRECRAWL_API_KEY não configurada.")
            return ""

        print(f"[*] [FIRECRAWL] Alvejando alvo: {url}")

        payload = {
            "url": url,
            "formats": ["markdown"],
            "onlyMainContent": True,
            "excludeTags": ["nav", "footer", "header", "aside", "blog", "form", "script", "style"]
        }

        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json"
        }

        try:
            # Timeout estrito no contexto do cliente (Lei Paul)
            async with httpx.AsyncClient(timeout=30.0) as client:
                resp = await client.post(f"{self.base_url}/scrape", json=payload, headers=headers)
                
                # Tratamento de status
                if resp.status_code == 429:
                    print(f"[🟡 FIRECRAWL] Rate Limit atingido (429) em {url}. Pulando.")
                    return ""
                
                resp.raise_for_status()
                
                data = resp.json()
                if data.get("success"):
                    markdown = data.get("data", {}).get("markdown", "")
                    
                    # VALIDACAO DE DENSIDADE (Economia de LLM)
                    if len(markdown) < 150:
                        print(f"[🟡 FIRECRAWL] Conteúdo insuficiente ({len(markdown)} bytes) em {url}. Descartando.")
                        return ""

                    print(f"[✅ FIRECRAWL] Extração concluída ({len(markdown)} bytes).")
                    return markdown
                else:
                    msg = data.get("error", "Erro desconhecido")
                    print(f"[🟡 FIRECRAWL] Falha na extração de {url}: {msg}")
                    return ""

        except httpx.HTTPStatusError as e:
            print(f"[🟡 FIRECRAWL] Erro HTTP {e.response.status_code} ao acessar {url}. Site ignorado.")
        except (httpx.RequestError, asyncio.TimeoutError) as e:
            print(f"[🟡 FIRECRAWL] Falha de conectividade em {url}: {e}. Site ignorado.")
        except Exception as e:
            _log_error(e, "[FIRECRAWL] Erro inesperado no Sniper")
            
        return ""

if __name__ == "__main__":
    # Teste unitário de fogo
    async def test():
        sniper = FirecrawlSniper()
        content = await sniper.scrape_site_content("https://example.com")
        print(f"Conteúdo:\n{content[:100]}...")
    
    # asyncio.run(test()) 
