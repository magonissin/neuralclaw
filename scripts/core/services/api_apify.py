"""
[NC-SHADOW-OPS] Motor de Descoberta B2B via Apify REST API.
Doutrina: Absolute Lean | Zero SDK | Polling de Sobrevivência.
"""

import httpx
import asyncio
import time
import sys
import os
# Caminho para orquestração
sys.path.append(r"D:\neuralclaw")
from scripts.core.services.config_service import ConfigService
from scripts.core.services.hunter_vault import _log_error

class ApifyDiscovery:
    """
    Interface REST para o Actor google-maps-scraper (ou similar SOTA).
    Foca em extrair empresas com website para a pipeline Shadow-Ops.
    """
    def __init__(self):
        self.config = ConfigService()
        self.token = self.config.get_apify_token()
        self.base_url = "https://api.apify.com/v2"
        # Actor SOTA para Leads de Negócios (Google Maps Scraper by Compass)
        self.actor_id = "compass~crawler-google-places"

    async def get_leads(self, niche: str, location: str, max_results: int = 30) -> list[dict]:
        # MOCK TATICO REFORÇADO (Lei Paul - Protocolo Fantasma v2)
        if str(self.token).strip().upper() == "MOCK":
            print(f"[*] [APIFY FANTASMA] Modo simulação ativo. Caçando em {location}...")
            await asyncio.sleep(1.0)
            return [
                {
                    "domain": "https://www.machado-associados.pt",
                    "company_name": "Machado & Associados - Direito Tributário",
                    "address": location,
                    "location": location
                },
                {
                    "domain": "https://www.tributariopt-mock.pt",
                    "company_name": "Tributário Mock Portugal",
                    "address": location,
                    "location": location
                },
                {
                    "domain": "https://www.lixojuridico.pt",
                    "company_name": "Lixo Juridico - Família e Divórcio",
                    "address": location,
                    "location": location
                }
            ]

        if not self.token:
            print("[❌ APIFY] Erro: APIFY_TOKEN não configurado no ambiente.")
            return []

        search_query = f"{niche} em {location}"
        print(f"[*] [APIFY] Iniciando descoberta SOTA: '{search_query}' (Alvo: {max_results})")

        payload = {
            "searchStringsArray": [search_query],   # Campo correto do compass actor
            "maxCrawledPlacesPerSearch": max_results,
            "language": "pt-PT",
            "maxReviews": 0,
            "maxImages": 0,
            "includeOpeningHours": False,
        }

        async with httpx.AsyncClient(timeout=30.0) as client:
            # 1. Dispara a Run
            run_url = f"{self.base_url}/acts/{self.actor_id}/runs?token={self.token}"
            resp = await client.post(run_url, json=payload)
            
            if resp.status_code != 201:
                print(f"[❌ APIFY] Falha ao iniciar Actor: {resp.text}")
                return []

            run_data = resp.json().get("data", {})
            run_id = run_data.get("id")
            default_dataset_id = run_data.get("defaultDatasetId")

            print(f"[*] [APIFY] Run ID: {run_id}. Entrando em loop de polling...")

            # 2. Polling de Sobrevivência (Máx 5 minutos)
            start_poll = time.time()
            max_poll_seconds = 300 
            
            try:
                while time.time() - start_poll < max_poll_seconds:
                    status_url = f"{self.base_url}/actor-runs/{run_id}?token={self.token}"
                    status_resp = await client.get(status_url)
                    run_status = status_resp.json().get("data", {}).get("status")

                    if run_status == "SUCCEEDED":
                        print("[✅ APIFY] Run concluída com sucesso.")
                        break
                    elif run_status in ["FAILED", "ABORTED", "TIMED-OUT"]:
                        print(f"[❌ APIFY] Run falhou com status: {run_status}")
                        return []
                    
                    print(f"  ↳ Status: {run_status} (Aguardando 10s...)")
                    await asyncio.sleep(10.0)
                else:
                    print("[🟡 APIFY] Polling excedeu o limite de 5 minutos. Retornando parcial.")
                    return []
            except Exception as e:
                _log_error(e, "[APIFY] Erro de rede no polling")
                return []

            # 3. Coleta do Dataset e Filtro de Lixo
            dataset_url = f"{self.base_url}/datasets/{default_dataset_id}/items?token={self.token}"
            data_resp = await client.get(dataset_url)
            items = data_resp.json()

            qualified_leads = []
            for item in items:
                # OBRIGATÓRIO: Empresa deve ter website
                website = item.get("website")
                if website and website.startswith("http"):
                    qualified_leads.append({
                        "domain": website,
                        "company_name": item.get("title", "Desconhecido"),
                        "address": item.get("address", "N/A"),
                        "location": location
                    })
            
            print(f"[✅ APIFY] Descoberta finalizada. {len(qualified_leads)} leads com website localizados.")
            return qualified_leads

if __name__ == "__main__":
    # Teste unitário de sobrevivência
    async def test():
        discovery = ApifyDiscovery()
        leads = await discovery.get_leads("Advogados Tributários", "Lisboa", max_results=5)
        print(f"Leads encontrados: {len(leads)}")
    
    # asyncio.run(test()) # Desativado p/ produção
