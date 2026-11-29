"""
[NC-SOTA-2027] Rotas Comerciais de Data Intelligence & OSINT (V264.22-S)
Doutrina: Absolute Lean | Turnkey Monetization ($USD) | FastMCP Ready
"""

import os
import sys
from typing import Optional, Dict, Any
from pydantic import BaseModel, HttpUrl
from fastapi import APIRouter, Header, HTTPException, BackgroundTasks, Response, status
import httpx

BASE_DIR = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

from scripts.core.services.scrapling_engine import ScraplingSniper
from scripts.core.services.osint_enricher import OSINTEnricher

router = APIRouter(prefix="/v1/osint", tags=["OSINT Commercial Engine"])

# Instâncias singleton em memória
sniper = ScraplingSniper()
enricher = OSINTEnricher()

# Master Key para validação de clientes B2B (configurável via ENV)
MASTER_API_KEY = os.getenv("OSINT_API_KEY", "nc_live_sota2027")

def verify_api_key(api_key: Optional[str] = Header(None, alias="X-API-Key")) -> str:
    """Valida token comercial do cliente."""
    if not api_key:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Header 'X-API-Key' ausente. Insira sua chave de acesso comercial."
        )
    # Permite a chave mestre ou qualquer chave começando com nc_live_
    if api_key != MASTER_API_KEY and not api_key.startswith("nc_live_"):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Chave de API inválida ou revogada."
        )
    return api_key

class ScrapeRequest(BaseModel):
    url: str
    proxy: Optional[str] = None
    force_stealth: bool = False
    timeout: int = 15

class EnrichRequest(BaseModel):
    domain: str
    country: str = "BR"
    proxy: Optional[str] = None
    webhook_url: Optional[str] = None

class DiscoverRequest(BaseModel):
    niche: str
    country: str = "BR"
    limit: int = 5
    proxy: Optional[str] = None

class DispatchWebhookRequest(BaseModel):
    domain: str
    webhook_url: str
    country: Optional[str] = "BR"

async def dispatch_webhook(webhook_url: str, payload: Dict[str, Any]):
    """Despacha resultado enriquecido em background para a URL do cliente."""
    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            await client.post(webhook_url, json=payload)
    except Exception:
        pass

@router.post("/scrape")
async def scrape_single_page(req: ScrapeRequest, api_key: Optional[str] = Header(None, alias="X-API-Key")):
    """
    [TIER 1 / TIER 2] Extração Furtiva Soberana de Página Avulsa.
    Simula TLS JA3/JA4, purga honeypots e escala para Camoufox caso bloqueado.
    """
    verify_api_key(api_key)
    result = sniper.fetch(
        url=req.url,
        proxy=req.proxy,
        force_stealth=req.force_stealth,
        timeout=req.timeout
    )
    if not result.get("success"):
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=result.get("error", "Falha na extração"))
    return result

@router.post("/enrich")
async def enrich_company(
    req: EnrichRequest,
    background_tasks: BackgroundTasks,
    response: Response,
    api_key: Optional[str] = Header(None, alias="X-API-Key")
):
    """
    [ENRIQUECIMENTO B2B] Extração de Contatos, Zero-Bounce (MX), Redes e Stack.
    Possui cache Redis de 24h e suporte a Webhook assíncrono.
    """
    verify_api_key(api_key)
    
    # Modo Assíncrono com Webhook
    if req.webhook_url:
        def bg_job():
            data = enricher.enrich_domain(req.domain, proxy=req.proxy, country=req.country)
            import asyncio
            asyncio.run(dispatch_webhook(req.webhook_url, data))

        background_tasks.add_task(bg_job)
        return {
            "status": "queued",
            "domain": req.domain,
            "message": "Enriquecimento disparado. O resultado será enviado para seu webhook_url."
        }

    # Modo Síncrono Imediato
    data = enricher.enrich_domain(req.domain, proxy=req.proxy, country=req.country)
    if data.get("cached"):
        response.headers["X-Cache"] = "HIT"
    else:
        response.headers["X-Cache"] = "MISS"

    return data

@router.post("/discover")
async def discover_leads(req: DiscoverRequest, api_key: Optional[str] = Header(None, alias="X-API-Key")):
    """
    [DISCOVERY INTELIGENTE] Minera novos alvos automaticamente sem duplicatas.
    Filtra domínios já raspados pelo Set do Redis.
    """
    verify_api_key(api_key)
    return enricher.discover_and_enrich(
        niche=req.niche,
        country=req.country,
        limit=req.limit,
        proxy=req.proxy
    )

@router.get("/stats")
async def get_osint_stats(api_key: Optional[str] = Header(None, alias="X-API-Key")):
    """Estatísticas de governança do motor OSINT."""
    verify_api_key(api_key)
    return enricher.get_stats()

@router.get("/niches")
async def list_catalog_niches(api_key: Optional[str] = Header(None, alias="X-API-Key")):
    """Lista nichos catalogados com contagem e agrupamento por país."""
    verify_api_key(api_key)
    return {"niches": enricher.get_catalog_niches()}

@router.get("/leads")
async def list_stored_leads(
    country: Optional[str] = None,
    niche: Optional[str] = None,
    api_key: Optional[str] = Header(None, alias="X-API-Key")
):
    """Lista leads minerados salvos no cache."""
    verify_api_key(api_key)
    leads = enricher.get_stored_leads(country=country, niche=niche)
    return {"total": len(leads), "leads": leads}

@router.get("/export")
async def export_leads_data(
    format: str = "csv",
    country: Optional[str] = None,
    niche: Optional[str] = None,
    api_key: Optional[str] = Header(None, alias="X-API-Key")
):
    """Exporta leads minerados em CSV ou JSON para download imediato."""
    verify_api_key(api_key)
    content, media_type = enricher.export_leads(country=country, niche=niche, format_type=format)
    ext = "csv" if "csv" in format.lower() else "json"
    filename = f"leads_osint_{country or 'global'}_{niche or 'all'}.{ext}"
    return Response(
        content=content,
        media_type=media_type,
        headers={"Content-Disposition": f'attachment; filename="{filename}"'}
    )

@router.delete("/leads/{domain}")
async def delete_lead(
    domain: str,
    api_key: Optional[str] = Header(None, alias="X-API-Key")
):
    """
    [PURGA CIRÚRGICA] Remove um lead completamente do Redis:
    - Deleta a chave de dados `osint:domain:<domain>`
    - Remove do Set `osint:lead_keys`
    - Remove do Set `osint:scraped_domains` (libera para re-mineração futura)
    - Remove a referência de nicho de `osint:niches` se for o único lead daquele nicho
    Zero rastros. Idempotente.
    """
    verify_api_key(api_key)
    result = enricher.delete_lead(domain)
    if not result["deleted"]:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Lead '{domain}' não encontrado na base."
        )
    return result

@router.post("/dispatch-webhook")
async def manual_dispatch_webhook(
    req: DispatchWebhookRequest,
    api_key: Optional[str] = Header(None, alias="X-API-Key")
):
    """
    [DESPACHO B2B] Envia payload estruturado do lead para webhook externo (n8n, Zapier, Evolution API).
    """
    import json
    verify_api_key(api_key)
    clean_domain = req.domain.lower().strip()
    
    # 1. Recupera lead do cache ou enriquece
    lead_data = None
    if enricher.redis_client:
        try:
            cached = enricher.redis_client.get(f"osint:domain:{clean_domain}")
            if cached:
                lead_data = json.loads(cached)
        except Exception:
            pass

    if not lead_data:
        lead_data = enricher.enrich_domain(clean_domain, country=req.country or "BR")

    if not lead_data:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Não foi possível obter dados para o domínio '{clean_domain}'."
        )

    # 2. Despacho HTTP POST
    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            resp = await client.post(req.webhook_url, json=lead_data)
            return {
                "success": resp.status_code < 400,
                "status_code": resp.status_code,
                "domain": clean_domain,
                "webhook_url": req.webhook_url,
                "response_text": resp.text[:200]
            }
    except Exception as e:
        return {
            "success": False,
            "error": str(e),
            "domain": clean_domain,
            "webhook_url": req.webhook_url
        }
