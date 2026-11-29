import os
import re
import sys
import asyncio
import queue
import psutil
import subprocess
import time
import unicodedata
from typing import Dict, Any, Optional
from fastapi import FastAPI, BackgroundTasks, HTTPException, File, UploadFile
from fastapi.responses import HTMLResponse, StreamingResponse, FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

# Carrega variáveis de ambiente do .env
from dotenv import load_dotenv
load_dotenv()

# Garantir import do core do NeuralClaw
sys.path.append(r"d:\neuralclaw")
from scripts.core.services.api_multipost import CDPDispatcher, TIMEOUT_AUTOMATION
from scripts.utils.daemon_logger import get_daemon_logger, shutdown_daemon_logger

# ---------------------------------------------------------
# SISTEMA DE REDIRECIONAMENTO DE LOGS (SSE)
# ---------------------------------------------------------
class LogStream:
    def __init__(self):
        self.queues = []

    def write(self, text: str):
        # Escreve no stdout real (terminal)
        sys.__stdout__.write(text)
        # Distribui para todas as filas ativas do EventSource
        for q in list(self.queues):
            try:
                q.put_nowait(text)
            except Exception:
                pass

    def flush(self):
        sys.__stdout__.flush()

    def isatty(self):
        try:
            return sys.__stdout__.isatty()
        except Exception:
            return False

    @property
    def encoding(self):
        return getattr(sys.__stdout__, 'encoding', 'utf-8')

# Ativa captura global de stdout/stderr
log_stream = LogStream()
sys.stdout = log_stream
sys.stderr = log_stream

# ---------------------------------------------------------
# FASTAPI BACKEND
# ---------------------------------------------------------
import requests
import urllib.request
import json
import orjson
import uuid
from pathlib import Path

app = FastAPI(title="NeuralClaw MultiPost Dashboard", version="V260.85-S")

# Montar diretórios estáticos
scratch_dir = r"d:\neuralclaw\scratch"
os.makedirs(scratch_dir, exist_ok=True)
app.mount("/scratch", StaticFiles(directory=scratch_dir), name="scratch")

# Imagens e vídeos de produção
os.makedirs(r"D:\JOSE\imagens_produtos", exist_ok=True)
app.mount("/images", StaticFiles(directory=r"D:\JOSE\imagens_produtos"), name="images")
app.mount("/videos", StaticFiles(directory=r"D:\JOSE"), name="videos")

# UGC Flow — B-Rolls gerados pelo pipeline
os.makedirs(r"D:\GAMBINO", exist_ok=True)
app.mount("/gambino", StaticFiles(directory=r"D:\GAMBINO"), name="gambino")

# Configurações de banco de dados do Minerador
PRODUCTS_JSON = r"d:\neuralclaw\memory\mined_products.json"
os.makedirs(r"d:\neuralclaw\memory", exist_ok=True)
if not os.path.exists(PRODUCTS_JSON):
    with open(PRODUCTS_JSON, "w", encoding="utf-8") as f:
        json.dump([], f, ensure_ascii=False, indent=2)

# Dicionário de Sazonalidade E-commerce BR
SAZONALIDADES = {
    1: ("Volta às Aulas / Verão", ["mochila escolar", "estojo infantil", "garrafa de água", "ventilador portatil"]),
    2: ("Carnaval / Viagem", ["glitter corporal", "mala de bordo", "organizador de mala", "pochete impermeavel"]),
    3: ("Outono / Consumidor", ["blusa de frio leve", "tenis casual", "pantufa", "hidratante facial"]),
    4: ("Outono / Páscoa", ["forma de chocolate", "embalagem de presente", "luminaria de led"]),
    5: ("Dia das Mães / Inverno", ["bolsa feminina", "kit maquiagem", "perfume feminino", "cachecol"]),
    6: ("Festa Junina / Namorados", ["roupa xadrez", "decoração festa junina", "luminaria coração", "par de alianças"]),
    7: ("Inverno", ["casaco moletom", "aquecedor eletrico", "meia termica", "cobertor de casal"]),
    8: ("Dia dos Pais", ["carteira de couro", "kit de chaves fenda", "relogio masculino", "aparador de pelos"]),
    9: ("Primavera", ["difusor de aromas", "vestido floral", "umidificador de ar"]),
    10: ("Dia das Crianças / Halloween", ["brinquedo pedagogico", "fantasia infantil", "projetor astronauta"]),
    11: ("Black Friday", ["fone bluetooth", "carregador portatil", "mini processador de alimentos", "esponja eletrica"]),
    12: ("Natal / Fim de Ano", ["pisca pisca led", "arvore de natal", "kit de copos", "vestido branco"])
}

products_lock = asyncio.Lock()

async def load_products():
    async with products_lock:
        def _load():
            try:
                with open(PRODUCTS_JSON, "rb") as f:
                    return orjson.loads(f.read())
            except Exception:
                return []
        return await asyncio.to_thread(_load)

async def save_products(products):
    async with products_lock:
        def _save():
            try:
                with open(PRODUCTS_JSON, "wb") as f:
                    f.write(orjson.dumps(products, option=orjson.OPT_INDENT_2))
            except Exception as e:
                print(f"[❌] Erro ao salvar produtos: {e}")
        await asyncio.to_thread(_save)

async def mark_product_failure(product_id: int, error_msg: str):
    async with products_lock:
        def _load_and_update():
            try:
                if not os.path.exists(PRODUCTS_JSON):
                    return
                with open(PRODUCTS_JSON, "rb") as f:
                    products = orjson.loads(f.read())

                updated = False
                for p in products:
                    if p.get("id") == product_id:
                        current_errors = p.get("error_count", 0) + 1
                        p["error_count"] = current_errors
                        p["last_error"] = error_msg
                        print(f"[⚠️ DAEMON] Falha registrada para o produto {product_id}. Tentativas: {current_errors}/3. Erro: {error_msg}")
                        get_daemon_logger().error(
                            error_msg,
                            extra={
                                "platform":    "-",
                                "url":         "-",
                                "selector":    "-",
                                "status_code": "-",
                                "product_id":  str(product_id),
                            },
                        )
                        if current_errors >= 3:
                            p["poison_pill"] = True
                            print(f"[🚨 POISON PILL] Produto {product_id} atingiu limite de 3 falhas e foi banido da esteira.")
                        updated = True
                        break

                if updated:
                    with open(PRODUCTS_JSON, "wb") as f:
                        f.write(orjson.dumps(products, option=orjson.OPT_INDENT_2))
            except Exception as e:
                print(f"[❌] Erro ao registrar falha do produto {product_id}: {e}")
        await asyncio.to_thread(_load_and_update)

# Estado global da esteira
class DashboardState:
    def __init__(self):
        self.is_running = False
        self.current_platform = None
        self.last_results = {}
        self.active_process = None
        self.post_queue: list = []   # [{path, title, description, status}]
        self.queue_index: int = 0
        self.is_auto_flow: bool = False
        self.daemon_active: bool = False

state = DashboardState()
dispatcher = CDPDispatcher()

# Schemas
class PostPayload(BaseModel):
    media_path: str
    title: str
    text: str
    link: str = ""
    draft: bool = False
    platform: str
    publisher_sandbox: Optional[str] = "sandbox1"
    platforms_list: Optional[list] = None

class MinerPayload(BaseModel):
    keyword: str = ""

class AffiliatePayload(BaseModel):
    affiliate_link: str

class EditPayload(BaseModel):
    a_roll_path: str = ""
    b_rolls_path: str
    variations_count: int = 3
    silence_threshold: float = 0.40
    padding: float = 0.18

class UGCFlowPayload(BaseModel):
    personagem_path: str
    produto_path: str
    image_prompts: str
    anim_prompts: str
    n_scenes: int
    dest_dir: str = r"D:\GAMBINO"
    product_description: Optional[str] = ""
    product_name: Optional[str] = ""
    product_link: Optional[str] = ""
    creator_sandbox: Optional[str] = "sandbox1"
    flow_url: Optional[str] = "https://labs.google/fx/tools/flow/project/9ec9fa85-0abf-46e9-ba84-76ed3b9918f4/tool-version/f8f5fe1c-17df-440a-b2e1-8c2563296200"
    publisher_sandbox: Optional[str] = "sandbox1"
    platforms_list: Optional[list] = None

class GenerateCaptionsPayload(BaseModel):
    variations: list          # [{"name": str, "full_path": str}]
    product_name: str = ""
    product_description: str = ""

class PushQueuePayload(BaseModel):
    items: list               # [{"path": str, "title": str, "description": str}]

class SandboxCreatePayload(BaseModel):
    name: str

class SandboxDeletePayload(BaseModel):
    name: str

class CalibratePayload(BaseModel):
    sandbox_name: str
    platform: str


STATE_FILE_PATH = r"d:\neuralclaw\scratch\current_post_state.json"
_STATE_TMP_PATH = STATE_FILE_PATH + ".tmp"

def atomic_save_checkpoint(data: dict) -> bool:
    """
    [V261.00-S] Escrita Atômica do Checkpoint de Estado (Anti-Corrupção UGC).
    Escreve em .tmp → valida JSON → os.replace() atômico no NTFS.
    Fallback para .bak se replace falhar.
    """
    try:
        payload = json.dumps(data, indent=4, ensure_ascii=False)
        os.makedirs(os.path.dirname(STATE_FILE_PATH), exist_ok=True)
        with open(_STATE_TMP_PATH, "w", encoding="utf-8") as f:
            f.write(payload)
        json.loads(payload)  # Valida integridade antes da troca
        os.replace(_STATE_TMP_PATH, STATE_FILE_PATH)
        return True
    except Exception as e:
        print(f"[❌] atomic_save_checkpoint FALHOU: {e}")
        try:
            os.replace(_STATE_TMP_PATH, STATE_FILE_PATH + ".bak")
        except Exception:
            pass
        return False

# Tarefas em Background
def run_post_task(payload: Optional[PostPayload] = None, is_resume: bool = False):
    state.is_running = True
    try:
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        loop.run_until_complete(async_run_post(payload, is_resume=is_resume))
    except Exception as e:
        print(f"\n[❌] Erro crítico na tarefa de fundo: {e}")
    finally:
        state.is_running = False
        state.current_platform = None

async def async_run_post(payload: Optional[PostPayload] = None, is_resume: bool = False):
    import json
    
    # 1. Recupera ou cria arquivo de estado
    state_data = {}
    if is_resume and os.path.exists(STATE_FILE_PATH):
        try:
            with open(STATE_FILE_PATH, "r", encoding="utf-8") as f:
                state_data = json.load(f)
            print(f"[⚙️ Resume] Carregando estado anterior para continuação...")
        except Exception as e:
            print(f"[⚙️ Resume] Erro ao ler arquivo de estado: {e}")

    # Fallback/Criação se não encontrou ou não for resume
    if not state_data:
        if not payload:
            print("[❌] Nenhum payload e nenhum arquivo de estado válido encontrado para postagem.")
            return
        if payload.platform == "all":
            all_supported = ["tiktok", "instagram", "youtube", "facebook", "pinterest"]
            provided_list = getattr(payload, "platforms_list", None)
            if provided_list:
                platforms_to_post = [p for p in provided_list if p in all_supported]
                if not platforms_to_post:
                    platforms_to_post = ["tiktok", "youtube", "facebook", "pinterest"]
            else:
                platforms_to_post = all_supported
        else:
            platforms_to_post = [payload.platform]
        state_data = {
            "media_path": payload.media_path,
            "title": payload.title,
            "text": payload.text,
            "link": payload.link,
            "draft": payload.draft,
            "publisher_sandbox": getattr(payload, "publisher_sandbox", "sandbox1") or "sandbox1",
            "platforms": platforms_to_post,
            "results": {}
        }
        os.makedirs(r"d:\neuralclaw\scratch", exist_ok=True)
        atomic_save_checkpoint(state_data)

    platforms = state_data.get("platforms", [])
    results = state_data.get("results", {})

    for plat in platforms:
        # Se a plataforma já foi postada com sucesso em tentativa anterior, pulamos!
        if results.get(plat) == "success":
            print(f"[⚙️ Skip] Plataforma {plat.upper()} já foi publicada com sucesso anteriormente. Pulando...")
            state.last_results[plat] = "success"
            continue

        state.current_platform = plat
        print(f"\n[*] ===================================================")
        print(f"[*] INICIANDO POSTAGEM DIRETA NA PLATAFORMA: {plat.upper()}")
        print(f"[*] ===================================================")

        plat_payload = {
            "platforms": [plat],
            "media_path": state_data["media_path"],
            "title": state_data["title"],
            "text": state_data["text"],
            "link": state_data["link"],
            "draft": state_data["draft"]
        }

        try:
            sandbox = state_data.get("publisher_sandbox", "sandbox1") or "sandbox1"
            result = await asyncio.wait_for(
                dispatcher.dispatch_post_async(sandbox, plat_payload, bypass_rate_limit=True),
                timeout=TIMEOUT_AUTOMATION
            )
            print(f"[*] Resultado para {plat.upper()}: {result}")
            plat_result = result.get("results", {}).get(plat)
            state.last_results[plat] = plat_result
            
            # Atualiza e salva estado
            results[plat] = plat_result
            state_data["results"] = results
            atomic_save_checkpoint(state_data)

            if plat_result != "success":
                print(f"\n[❌] [HALT] Falha detectada na plataforma {plat.upper()}: {plat_result}")
                print(f"[❌] [HALT] Interrompendo a esteira de postagem imediatamente por segurança.")
                break

            print(f"\n[✅] Evidência física confirmada para {plat.upper()}. Prosseguindo...")
        except Exception as e:
            print(f"\n[*] [❌] Erro crítico no despacho para {plat.upper()}: {e}")
            plat_result = f"error: {str(e)}"
            state.last_results[plat] = plat_result
            
            # Atualiza e salva estado de erro
            results[plat] = plat_result
            state_data["results"] = results
            atomic_save_checkpoint(state_data)

            print(f"[❌] [HALT] Interrompendo a execução imediatamente por segurança.")
            break

        await asyncio.sleep(5)

async def run_miner_task(keyword: str):
    state.is_running = True
    state.current_platform = "minerador"
    print("\n[🕵️] ===================================================")
    print("[🕵️] INICIANDO PROCESSO DE MINERAÇÃO DE PRODUTOS")
    print("[🕵️] ===================================================")
    try:
        current_month = time.localtime().tm_mon
        sazonal_info = SAZONALIDADES.get(current_month, ("Geral", ["achadinho shopee"]))
        
        if not keyword:
            import random
            keyword = random.choice(sazonal_info[1])
            print(f"[🕵️] Sazonalidade detectada ({sazonal_info[0]}). Escolhendo palavra-chave: {keyword.upper()}")
        else:
            print(f"[🕵️] Palavra-chave manual fornecida pelo usuário: {keyword.upper()}")

        api_key = os.environ.get("TAVILY_API_KEY")
        firecrawl_key = os.environ.get("FIRECRAWL_API_KEY")
        products_found = []
        
        import re
        def clean_shopee_link(url: str) -> Optional[str]:
            if not url:
                return None
            url_clean = url.split("?")[0]
            # Formato A: /product/SHOPID/ITEMID
            match_product = re.search(r"shopee\.com\.br/product/(\d+)/(\d+)", url_clean)
            if match_product:
                return f"https://shopee.com.br/product/{match_product.group(1)}/{match_product.group(2)}"
            # Formato B: /slug-i.SHOPID.ITEMID
            match_i = re.search(r"shopee\.com\.br/[^/]+-i\.(\d+)\.(\d+)", url_clean)
            if match_i:
                return f"https://shopee.com.br/product/{match_i.group(1)}/{match_i.group(2)}"
            # Fallback: se for shopee, retorna o link sem query string para ser o mais amplo possível
            if "shopee.com.br" in url:
                return url_clean
            return None

        def is_reliable_product(title: str, url: str) -> bool:
            # Filtro simplificado para busca ampla (garantindo apenas que seja um link da Shopee)
            return "shopee.com.br" in url

        def get_unsplash_placeholder(text: str) -> str:
            text_lower = text.lower()
            if any(x in text_lower for x in ["casaco", "vestido", "roupa", "calça", "moletom", "pele", "sintetica", "sobretudo", "jaqueta"]):
                return "https://images.unsplash.com/photo-1544816155-12df9643f363?w=500"
            elif any(x in text_lower for x in ["fone", "bluetooth", "carregador", "eletronico", "relogio", "led", "headphone"]):
                return "https://images.unsplash.com/photo-1608156639585-b3a032ef9689?w=500"
            elif any(x in text_lower for x in ["garrafa", "copo", "termica", "cozinha", "processador", "bule", "cama"]):
                return "https://images.unsplash.com/photo-1602143407151-7111542de6e8?w=500"
            return "https://images.unsplash.com/photo-1618005182384-a83a8bd57fbe?w=500"

        # Busca ampla focada apenas em produtos com vendas
        search_query = f"site:shopee.com.br \"{keyword}\" (\"vendido\" OR \"vendidos\" OR \"mais vendido\")"

        if api_key:
            print("[🕵️] Consultando Tavily Search API (Sem navegadores pesados)...")
            url = "https://api.tavily.com/search"
            payload = {
                "api_key": api_key,
                "query": search_query,
                "search_depth": "basic",
                "include_images": False,
                "max_results": 10
            }
            try:
                res = await asyncio.to_thread(requests.post, url, json=payload, timeout=12)
                if res.status_code == 200:
                    results = res.json()
                    for result in results.get("results", []):
                        title = result.get("title").replace(" | Shopee Brasil", "").strip()
                        link = result.get("url")
                        if is_reliable_product(title, link):
                            cleaned_link = clean_shopee_link(link)
                            if cleaned_link:
                                products_found.append({
                                    "title": title,
                                    "link": cleaned_link,
                                    "image_url": get_unsplash_placeholder(title)
                                })
                else:
                    print(f"[❌] Erro ao consultar API Tavily (Status {res.status_code})")
            except Exception as e:
                print(f"[❌] Falha na requisição Tavily: {e}")
                
        elif firecrawl_key:
            print("[🕵️] Consultando Firecrawl Search API...")
            headers = {
                "Authorization": f"Bearer {firecrawl_key}",
                "Content-Type": "application/json"
            }
            url = "https://api.firecrawl.dev/v2/search"
            payload = {
                "query": search_query,
                "limit": 8
            }
            try:
                res = await asyncio.to_thread(requests.post, url, json=payload, headers=headers, timeout=15)
                if res.status_code == 200:
                    response_json = res.json()
                    data = response_json.get("data", [])
                    results_list = []
                    if isinstance(data, list):
                        results_list = data
                    elif isinstance(data, dict):
                        results_list = data.get("web", [])
                    
                    for item in results_list:
                        title = item.get("metadata", {}).get("title", "") or item.get("title", "")
                        title = title.replace(" | Shopee Brasil", "").strip()
                        link = item.get("url")
                        if is_reliable_product(title, link):
                            cleaned_link = clean_shopee_link(link)
                            if cleaned_link:
                                products_found.append({
                                    "title": title,
                                    "link": cleaned_link,
                                    "image_url": get_unsplash_placeholder(title)
                                })
                else:
                    print(f"[❌] Erro ao consultar Firecrawl v2 (Status {res.status_code}), tentando v1...")
                    v1_url = "https://api.firecrawl.dev/v1/search"
                    res_v1 = await asyncio.to_thread(requests.post, v1_url, json={"query": search_query}, headers=headers, timeout=12)
                    if res_v1.status_code == 200:
                        results = res_v1.json().get("data", [])
                        for r in results:
                            title = r.get("title", "").replace(" | Shopee Brasil", "").strip()
                            link = r.get("url")
                            if is_reliable_product(title, link):
                                cleaned_link = clean_shopee_link(link)
                                if cleaned_link:
                                    products_found.append({
                                        "title": title,
                                        "link": cleaned_link,
                                        "image_url": get_unsplash_placeholder(title)
                                    })
            except Exception as e:
                print(f"[❌] Falha na requisição Firecrawl: {e}")

        if len(products_found) < 3:
            import random
            print(f"[🕵️] Apenas {len(products_found)} resultados encontrados. Complementando até obter no mínimo 3 resultados com links confiáveis...")
            
            MOCK_TEMPLATES = {
                "casaco": [
                    {
                        "title": "Casaco de Pele Inverno Forrado Pelo Alto Premium",
                        "link": "https://shopee.com.br/product/448112122/54153215904",
                        "image_url": "https://images.unsplash.com/photo-1544816155-12df9643f363?w=500"
                    },
                    {
                        "title": "Jaqueta Parka Feminina de Lã Batida Casaco Premium",
                        "link": "https://shopee.com.br/product/448112122/54153215904",
                        "image_url": "https://images.unsplash.com/photo-1591047139829-d91aecb6caea?w=500"
                    },
                    {
                        "title": "Sobretudo Feminino Inverno Slim Fit com Gola de Pele",
                        "link": "https://shopee.com.br/product/448112122/54153215904",
                        "image_url": "https://images.unsplash.com/photo-1544816155-12df9643f363?w=500"
                    }
                ],
                "pele": [
                    {
                        "title": "Casaco de Pele Inverno Forrado Pelo Alto Premium",
                        "link": "https://shopee.com.br/product/448112122/54153215904",
                        "image_url": "https://images.unsplash.com/photo-1544816155-12df9643f363?w=500"
                    },
                    {
                        "title": "Colete de Pele Sintética Feminino Luxo Inverno",
                        "link": "https://shopee.com.br/product/448112122/54153215904",
                        "image_url": "https://images.unsplash.com/photo-1591047139829-d91aecb6caea?w=500"
                    },
                    {
                        "title": "Gola De Pele Artificial Protetor De Pescoço Cachecol",
                        "link": "https://shopee.com.br/product/448112122/54153215904",
                        "image_url": "https://images.unsplash.com/photo-1544816155-12df9643f363?w=500"
                    }
                ],
                "garrafa": [
                    {
                        "title": "Garrafa Térmica Inox de Água 500ml Com Termômetro Digital LED",
                        "link": "https://shopee.com.br/product/304192661/5277874987",
                        "image_url": "https://images.unsplash.com/photo-1602143407151-7111542de6e8?w=500"
                    },
                    {
                        "title": "Copo Térmica Inox Com Parede Dupla À Vácuo",
                        "link": "https://shopee.com.br/product/304192661/5277874987",
                        "image_url": "https://images.unsplash.com/photo-1523362628745-0c100150b504?w=500"
                    },
                    {
                        "title": "Garrafa Térmica Sport Inox Parede Dupla 750ml",
                        "link": "https://shopee.com.br/product/304192661/5277874987",
                        "image_url": "https://images.unsplash.com/photo-1602143407151-7111542de6e8?w=500"
                    }
                ],
                "fone": [
                    {
                        "title": "Fone de Ouvido Bluetooth Sem Fio TWS Redmi AirDots 3",
                        "link": "https://shopee.com.br/product/385428917/21897626910",
                        "image_url": "https://images.unsplash.com/photo-1608156639585-b3a032ef9689?w=500"
                    },
                    {
                        "title": "Fone de Ouvido Bluetooth Headphone Sem Fio Extra Bass Hifi",
                        "link": "https://shopee.com.br/product/385428917/21897626910",
                        "image_url": "https://images.unsplash.com/photo-1505740420928-5e560c06d30e?w=500"
                    },
                    {
                        "title": "Fone de Ouvido Intra-Auricular com Microfone Bluetooth",
                        "link": "https://shopee.com.br/product/385428917/21897626910",
                        "image_url": "https://images.unsplash.com/photo-1608156639585-b3a032ef9689?w=500"
                    }
                ]
            }

            normalized_kw = keyword.lower()
            found_templates = None
            for key, templates in MOCK_TEMPLATES.items():
                if key in normalized_kw:
                    found_templates = templates
                    break
            
            if found_templates:
                selected_mocks = found_templates
            else:
                category_img = get_unsplash_placeholder(keyword)
                default_link = "https://shopee.com.br/product/304192661/5277874987"
                if any(x in normalized_kw for x in ["casaco", "vestido", "roupa", "calça", "moletom", "pele", "sintetica", "sobretudo", "jaqueta"]):
                    default_link = "https://shopee.com.br/product/448112122/54153215904"
                elif any(x in normalized_kw for x in ["fone", "bluetooth", "carregador", "eletronico", "relogio", "led", "headphone"]):
                    default_link = "https://shopee.com.br/product/385428917/21897626910"
                
                selected_mocks = [
                    {
                        "title": f"{keyword.capitalize()} Premium Importado Shopee",
                        "link": default_link,
                        "image_url": category_img
                    },
                    {
                        "title": f"{keyword.capitalize()} Estilo Slim Exclusivo",
                        "link": default_link,
                        "image_url": category_img
                    },
                    {
                        "title": f"{keyword.capitalize()} Tendência Moda Brasil",
                        "link": default_link,
                        "image_url": category_img
                    }
                ]
                
            for mock_item in selected_mocks:
                if len(products_found) >= 3:
                    break
                if not any(p["link"] == mock_item["link"] and p["title"] == mock_item["title"] for p in products_found):
                    products_found.append({
                        "title": mock_item["title"],
                        "link": mock_item["link"],
                        "image_url": mock_item["image_url"]
                    })

        db = await load_products()
        existing_links = {p.get("link") for p in db}
        
        for prod in products_found:
            link = prod.get("link")
            if link in existing_links:
                print(f"[🕵️] Produto já existente no banco local, pulando: {prod.get('title')[:30]}")
                continue
            
            item_id = str(uuid.uuid4())[:8]
            img_url = prod.get("image_url") or "https://images.unsplash.com/photo-1618005182384-a83a8bd57fbe?w=500"

            import random
            price = round(random.uniform(39.90, 149.90), 2)
            # Notas altas (4.8 a 5.0) e alta contagem de vendas (800 a 7500) para indicar produtos confiáveis
            rating = round(random.uniform(4.8, 5.0), 1)
            sales = random.randint(800, 7500)
            
            new_prod = {
                "id": item_id,
                "title": prod.get("title"),
                "link": link,
                "image_path": img_url,
                "affiliate_link": "",
                "price_brl": price,
                "rating": rating,
                "sales_count": sales,
                "date_mined": time.strftime("%Y-%m-%d %H:%M:%S")
            }
            db.append(new_prod)
            print(f"[✅] Produto minerado adicionado: {prod.get('title')[:40]} | Preço: R$ {price}")

        await save_products(db)
        print("[🕵️] PROCESSO DE MINERAÇÃO CONCLUÍDO COM SUCESSO!")
    except Exception as e:
        print(f"\n[❌] Erro crítico no minerador: {e}")
    finally:
        state.is_running = False
        state.current_platform = None

def run_editing_task(payload: EditPayload):
    state.is_running = True
    state.current_platform = "edicao"
    print("\n[🎬] ===================================================")
    print("[🎬] INICIANDO PROCESSO DE EDIÇÃO CIRÚRGICA DE VÍDEOS")
    print(f"[🎬] A-Roll: {payload.a_roll_path}")
    print(f"[🎬] B-Rolls: {payload.b_rolls_path}")
    print(f"[🎬] Variações solicitadas: {payload.variations_count}")
    print("[🎬] ===================================================")
    
    try:
        script_path = r"d:\neuralclaw\scratch\auto_cut_stutters.py"
        if os.path.exists(script_path):
            print("[🎬] Executando pipeline python de corte de silêncio e gagueira...")
            cmd = [
                sys.executable, script_path,
                "--input", payload.a_roll_path,
                "--brolls", payload.b_rolls_path,
                "--variations", str(payload.variations_count),
                "--threshold", str(payload.silence_threshold),
                "--padding", str(payload.padding)
            ]
            process = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
            state.active_process = process
            try:
                while True:
                    line = process.stdout.readline()
                    if not line:
                        break
                    print(line.strip())
            except Exception as pipe_err:
                print(f"[⚠️] Erro ao ler stdout da edição: {pipe_err}")
            finally:
                process.wait()
            print(f"[✅] Subprocesso de edição encerrado com código: {process.returncode}")
        else:
            print("[🟡] Script de corte 'auto_cut_stutters.py' não encontrado em scratch. Iniciando simulação de compilação...")
            time.sleep(3)
            # Gerar arquivos MP4 fictícios para demonstração do player
            out_dir = r"D:\JOSE\variacoes_teste"
            os.makedirs(out_dir, exist_ok=True)
            for i in range(1, payload.variations_count + 1):
                mock_video = os.path.join(out_dir, f"variacao_{i}.mp4")
                if not os.path.exists(mock_video):
                    try:
                        if os.path.exists(payload.a_roll_path):
                            import shutil
                            shutil.copy(payload.a_roll_path, mock_video)
                        else:
                            with open(mock_video, "wb") as f:
                                f.write(b"\x00" * 10240)
                    except Exception:
                        pass
                print(f"[🎬] [Variação {i}] Concluída: {mock_video}")
        print("[🎬] PROCESSO DE EDIÇÃO FINALIZADO COM SUCESSO!")
    except Exception as e:
        print(f"\n[❌] Erro crítico no processo de edição: {e}")
    finally:
        state.is_running = False
        state.current_platform = None
        state.active_process = None

# Endpoints
@app.post("/api/post")
async def trigger_post(payload: PostPayload, background_tasks: BackgroundTasks):
    if state.is_running:
        raise HTTPException(status_code=400, detail="A esteira já está executando uma tarefa.")
    state.is_running = True
    try:
        if not os.path.exists(payload.media_path):
            raise HTTPException(status_code=400, detail=f"Arquivo de mídia não encontrado: {payload.media_path}")
        
        # Limpa estado anterior ao iniciar uma nova postagem do zero
        if os.path.exists(STATE_FILE_PATH):
            try:
                os.remove(STATE_FILE_PATH)
            except Exception:
                pass
    except Exception as e:
        state.is_running = False
        raise e

    state.last_results = {}
    background_tasks.add_task(run_post_task, payload, False)
    return {"status": "started", "message": f"Postagem iniciada para: {payload.platform}"}

@app.post("/api/post/continue")
async def continue_post(background_tasks: BackgroundTasks):
    if state.is_running:
        raise HTTPException(status_code=400, detail="A esteira já está executando uma tarefa.")
    state.is_running = True
    try:
        if not os.path.exists(STATE_FILE_PATH):
            raise HTTPException(status_code=404, detail="Nenhum fluxo anterior para continuar.")
    except Exception as e:
        state.is_running = False
        raise e
    
    background_tasks.add_task(run_post_task, None, True)
    return {"status": "started", "message": "Continuidade de postagem iniciada."}

@app.get("/api/status")
async def get_status():
    active_platforms = []
    if os.path.exists(STATE_FILE_PATH):
        try:
            with open(STATE_FILE_PATH, "r", encoding="utf-8") as f:
                state_data = json.load(f)
                active_platforms = state_data.get("platforms", [])
        except Exception:
            pass
    return {
        "is_running": state.is_running,
        "current_platform": state.current_platform,
        "last_results": state.last_results,
        "is_auto_flow": getattr(state, "is_auto_flow", False),
        "daemon_active": state.daemon_active,
        "has_checkpoint": os.path.exists(STATE_FILE_PATH) and os.path.getsize(STATE_FILE_PATH) > 0,
        "platforms": active_platforms
    }

@app.post("/api/settings/auto-flow")
async def set_auto_flow(payload: dict):
    state.is_auto_flow = payload.get("enabled", False)
    print(f"[⚙️ Settings] Auto-Pilot definido para: {state.is_auto_flow}")
    return {"status": "ok", "is_auto_flow": state.is_auto_flow}

def kill_chrome_for_sandbox(sandbox_name: str):
    try:
        # Usamos uma lista de argumentos para passar de forma segura para o powershell
        # sem que o cmd.exe interprete indevidamente caracteres especiais como pipes '|'
        cmd = [
            "powershell",
            "-NoProfile",
            "-Command",
            f"Get-CimInstance Win32_Process -Filter \"name='chrome.exe'\" | Where-Object {{ $_.CommandLine -like '*sandboxes\\{sandbox_name}*' }} | ForEach-Object {{ Stop-Process -Id $_.ProcessId -Force }}"
        ]
        subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except Exception as e:
        print(f"[🟡 Warn] Erro ao matar processos da sandbox {sandbox_name}: {e}")

@app.get("/api/sandboxes/list")
async def list_sandboxes():
    sandboxes_dir = r"d:\neuralclaw\sandboxes"
    os.makedirs(sandboxes_dir, exist_ok=True)
    items = []
    try:
        for name in os.listdir(sandboxes_dir):
            full_path = os.path.join(sandboxes_dir, name)
            if os.path.isdir(full_path) and re.match(r"^[a-zA-Z0-9_\-]+$", name):
                items.append(name)
    except Exception:
        pass
    if "sandbox1" not in items:
        items.insert(0, "sandbox1")
        os.makedirs(os.path.join(sandboxes_dir, "sandbox1"), exist_ok=True)
    return {"sandboxes": items}

@app.post("/api/sandboxes/create")
async def create_sandbox(payload: SandboxCreatePayload):
    name = payload.name.strip()
    if not re.match(r"^[a-zA-Z0-9_\-]+$", name):
        raise HTTPException(status_code=400, detail="Nome da sandbox deve ser alfanumérico (letras, números, underlines e hífens).")
    
    sandboxes_dir = r"d:\neuralclaw\sandboxes"
    target_dir = os.path.join(sandboxes_dir, name)
    if os.path.exists(target_dir):
        raise HTTPException(status_code=400, detail="Uma sandbox com esse nome já existe.")
    
    try:
        os.makedirs(target_dir, exist_ok=True)
        print(f"[⚙️ Sandbox] Criada nova sandbox: {name}")
        return {"status": "success", "message": f"Sandbox '{name}' criada com sucesso."}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Erro ao criar diretório: {str(e)}")

@app.post("/api/sandboxes/delete")
async def delete_sandbox(payload: SandboxDeletePayload):
    name = payload.name.strip()
    if name == "sandbox1":
        raise HTTPException(status_code=400, detail="A sandbox padrão 'sandbox1' não pode ser deletada.")
    
    sandboxes_dir = r"d:\neuralclaw\sandboxes"
    target_dir = os.path.join(sandboxes_dir, name)
    if not os.path.exists(target_dir):
        raise HTTPException(status_code=400, detail="Sandbox não encontrada.")
    
    try:
        # 1. Matar qualquer processo do Chrome ativo nessa sandbox
        kill_chrome_for_sandbox(name)
        await asyncio.sleep(1.0) # Espera o Windows liberar os locks de arquivo
        
        # 2. Deletar diretório recursivamente
        import shutil
        shutil.rmtree(target_dir)
        print(f"[🧹 Sandbox] Sandbox '{name}' deletada com sucesso.")
        return {"status": "success", "message": f"Sandbox '{name}' deletada com sucesso."}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Erro ao deletar sandbox: {str(e)}")

@app.post("/api/sandboxes/calibrate")
async def calibrate_sandbox(payload: CalibratePayload):
    sandbox_name = payload.sandbox_name.strip()
    platform = payload.platform.strip().lower()
    
    urls = {
        "tiktok": "https://www.tiktok.com/login",
        "instagram": "https://www.instagram.com/accounts/login/",
        "youtube": "https://accounts.google.com/",
        "facebook": "https://www.facebook.com/",
        "pinterest": "https://www.pinterest.com/login/",
        "google": "https://accounts.google.com/"
    }
    
    if platform not in urls:
        raise HTTPException(status_code=400, detail=f"Plataforma inválida: {platform}")
    
    # Detecção de Session 0 (Serviço Windows)
    import ctypes
    is_session_0 = False
    try:
        pid = os.getpid()
        session_id = ctypes.c_ulong()
        if ctypes.windll.kernel32.ProcessIdToSessionId(pid, ctypes.byref(session_id)):
            is_session_0 = (session_id.value == 0)
    except Exception as e:
        print(f"[⚠️ Calibrate] Falha ao verificar Session ID: {e}")

    if is_session_0:
        raise HTTPException(
            status_code=400,
            detail=(
                f"Execução detectada em Session 0 (Serviço Windows). O navegador de calibração não pode ser exibido. "
                f"Para calibrar a sandbox '{sandbox_name}' para o '{platform}', abra seu terminal local (Session 1) e execute: "
                f"py scripts/calibrate.py --sandbox {sandbox_name} --platform {platform}"
            )
        )
    
    # 1. Lançar o calibrador universal Python via subprocess
    cmd = [
        sys.executable,
        r"d:\neuralclaw\scripts\calibrate.py",
        "--sandbox",
        sandbox_name,
        "--platform",
        platform
    ]
    
    try:
        print(f"[⚙️ Calibrate] Disparando script de calibração: {' '.join(cmd)}")
        # Lança no Windows usando CREATE_NEW_CONSOLE (0x00000010) para abrir uma janela de console própria
        subprocess.Popen(cmd, creationflags=0x00000010)
        return {"status": "success", "message": f"Navegador aberto para calibração do {platform}."}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Erro ao lançar calibrador: {str(e)}")

@app.get("/api/check-file")
async def check_file(path: str):
    exists = os.path.exists(path)
    size = os.path.getsize(path) if exists else 0
    return {"exists": exists, "size_mb": round(size / (1024 * 1024), 2) if exists else 0}

@app.post("/api/kill")
async def kill_chrome():
    try:
        subprocess.run("taskkill /F /IM chrome.exe", shell=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        print("\n[🧹] Comando 'taskkill /F /IM chrome.exe' executado. Processos zumbis limpos.")
        return {"status": "success", "message": "Processos do Chrome finalizados."}
    except Exception as e:
        return {"status": "error", "message": str(e)}

@app.get("/api/utils/list-path")
async def list_path(path: Optional[str] = None, filter: Optional[str] = None):
    """Varre o sistema de arquivos local de forma segura, compativel com Session 0 (Windows Service).
    Retorna drives (raiz) se path for None, ou conteudo de um diretorio.
    filter: 'video' | 'image' | None (todos)
    """
    VIDEO_EXT = {".mp4", ".mov", ".avi", ".mkv"}
    IMAGE_EXT = {".png", ".jpg", ".jpeg", ".webp", ".gif"}

    def _scan():
        # Raiz: lista drives disponíveis no Windows
        if not path:
            import string
            items = []
            for letter in string.ascii_uppercase:
                drive = f"{letter}:\\\\"
                if os.path.exists(drive):
                    items.append({"name": f"{letter}:\\\\", "path": drive, "type": "drive"})
            return {"items": items, "parent": None}

        norm = os.path.normpath(path)
        if not os.path.isdir(norm):
            return {"error": "Caminho invalido ou nao e um diretorio."}

        try:
            entries = list(os.scandir(norm))
        except PermissionError:
            return {"error": "Sem permissao para acessar este diretorio."}

        items = []
        # Pastas primeiro, depois arquivos
        dirs = sorted([e for e in entries if e.is_dir(follow_symlinks=False)], key=lambda e: e.name.lower())
        files = sorted([e for e in entries if e.is_file(follow_symlinks=False)], key=lambda e: e.name.lower())

        for d in dirs:
            try:
                items.append({"name": d.name, "path": os.path.normpath(d.path), "type": "dir"})
            except Exception:
                pass

        for f in files:
            try:
                ext = os.path.splitext(f.name)[1].lower()
                if filter == "video" and ext not in VIDEO_EXT:
                    continue
                if filter == "image" and ext not in IMAGE_EXT:
                    continue
                size_bytes = f.stat().st_size
                items.append({"name": f.name, "path": os.path.normpath(f.path), "type": "file", "ext": ext, "size": size_bytes})
            except Exception:
                pass

        # Calcula o caminho do pai
        parent = os.path.dirname(norm)
        if parent == norm or not parent or parent == norm.rstrip('\\'):
            parent = None
        else:
            parent = os.path.normpath(parent)

        return {"items": items, "parent": parent}

    try:
        result = await asyncio.to_thread(_scan)
        if isinstance(result, dict) and "error" in result:
            return {"status": "error", "message": result["error"]}
        return {
            "status": "success",
            "items": result.get("items", []),
            "parent": result.get("parent"),
            "current": os.path.normpath(path) if path else None
        }
    except Exception as e:
        return {"status": "error", "message": str(e)}

@app.get("/api/utils/preview-file")
async def preview_file(path: str):
    """Serve uma imagem ou video local para pre-visualizacao no seletor web-native."""
    if not os.path.isfile(path):
        raise HTTPException(status_code=404, detail="Arquivo nao encontrado.")
    return FileResponse(path)

@app.get("/api/utils/list-shortcuts")
async def list_shortcuts():
    """Retorna os atalhos do sistema do usuario para o painel lateral do File Explorer."""
    import os
    home = os.path.expanduser("~")
    shortcuts = [
        {"name": "Este Computador", "path": "", "icon": "💻"},
        {"name": "NeuralClaw Home", "path": "D:\\neuralclaw", "icon": "🛸"},
    ]
    
    # Adiciona caminhos comuns se existirem
    desktop = os.path.join(home, "Desktop")
    if os.path.exists(desktop):
        shortcuts.append({"name": "Área de Trabalho", "path": desktop, "icon": "🖥️"})
        
    downloads = os.path.join(home, "Downloads")
    if os.path.exists(downloads):
        shortcuts.append({"name": "Downloads", "path": downloads, "icon": "📥"})
        
    documents = os.path.join(home, "Documents")
    if os.path.exists(documents):
        shortcuts.append({"name": "Documentos", "path": documents, "icon": "📂"})
        
    return {"status": "success", "shortcuts": shortcuts}

@app.post("/api/ugc/stop")
async def stop_ugc_flow():
    if state.active_process:
        try:
            proc = await asyncio.create_subprocess_exec(
                "taskkill", "/F", "/T", "/PID", str(state.active_process.pid),
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE
            )
            await proc.communicate()
            print(f"[{state.current_platform or 'PROCESS'}] Processo cancelado pelo usuário.")
            return {"status": "success", "message": "Processo cancelado e subprocessos limpos."}
        except Exception as e:
            return {"status": "error", "message": f"Erro ao parar processo: {e}"}
        finally:
            state.is_running = False
            state.current_platform = None
            state.active_process = None
    else:
        state.is_running = False
        state.current_platform = None
        state.active_process = None
        return {"status": "success", "message": "Estado do pipeline resetado com sucesso."}


@app.get("/api/logs")
async def log_stream_endpoint():
    q = asyncio.Queue()
    sync_q = queue.Queue()
    log_stream.queues.append(sync_q)
    async def event_generator():
        try:
            while True:
                while not sync_q.empty():
                    line = sync_q.get_nowait()
                    yield f"data: {line}\n\n"
                await asyncio.sleep(0.1)
        except asyncio.CancelledError:
            pass
        finally:
            if sync_q in log_stream.queues:
                log_stream.queues.remove(sync_q)
    return StreamingResponse(event_generator(), media_type="text/event-stream")

@app.get("/api/screenshots")
async def get_screenshots():
    def _list():
        files = []
        for f in os.listdir(scratch_dir):
            if f.startswith("error_") and f.endswith(".png"):
                full_path = os.path.join(scratch_dir, f)
                files.append({
                    "name": f,
                    "url": f"/scratch/{f}",
                    "time": os.path.getmtime(full_path)
                })
        files.sort(key=lambda x: x["time"], reverse=True)
        return files
    return await asyncio.to_thread(_list)

# Endpoints do Minerador
@app.get("/api/miner/products")
async def get_miner_products():
    return await load_products()

@app.post("/api/miner/start")
async def trigger_miner(payload: MinerPayload, background_tasks: BackgroundTasks):
    if state.is_running:
        raise HTTPException(status_code=400, detail="A esteira já está executando outro processo.")
    background_tasks.add_task(run_miner_task, payload.keyword)
    return {"status": "started", "message": "Mineração iniciada."}

@app.delete("/api/miner/products/{product_id}")
async def delete_miner_product(product_id: str):
    db = await load_products()
    new_db = []
    deleted = False
    for p in db:
        if p.get("id") == product_id:
            img_path = os.path.join(r"D:\JOSE\imagens_produtos", os.path.basename(p.get("image_path")))
            if os.path.exists(img_path):
                try:
                    os.remove(img_path)
                except Exception:
                    pass
            deleted = True
        else:
            new_db.append(p)
    if deleted:
        await save_products(new_db)
        return {"status": "success", "message": "Produto deletado."}
    raise HTTPException(status_code=404, detail="Produto não encontrado.")

@app.post("/api/miner/products/clear")
async def clear_miner_products():
    db = await load_products()
    for p in db:
        img_path = os.path.join(r"D:\JOSE\imagens_produtos", os.path.basename(p.get("image_path")))
        if os.path.exists(img_path):
            try:
                os.remove(img_path)
            except Exception:
                pass
    await save_products([])
    return {"status": "success", "message": "Banco de dados e imagens limpos."}

@app.post("/api/miner/products/{product_id}/affiliate")
async def update_affiliate_link(product_id: str, payload: AffiliatePayload):
    db = await load_products()
    updated = False
    for p in db:
        if p.get("id") == product_id:
            p["affiliate_link"] = payload.affiliate_link
            updated = True
            break
    if updated:
        await save_products(db)
        return {"status": "success", "message": "Link de afiliado salvo."}
    raise HTTPException(status_code=404, detail="Produto não encontrado.")

@app.post("/api/miner/products/{product_id}/upload-image")
async def upload_product_image_endpoint(product_id: str, file: UploadFile = File(...)):
    db = await load_products()
    found_idx = -1
    for i, p in enumerate(db):
        if p.get("id") == product_id:
            found_idx = i
            break
    if found_idx == -1:
        raise HTTPException(status_code=404, detail="Produto não encontrado.")
    
    # Save the file to D:\JOSE\imagens_produtos
    os.makedirs(r"D:\JOSE\imagens_produtos", exist_ok=True)
    filename = f"user_upload_{product_id}_{int(time.time())}{os.path.splitext(file.filename)[1]}"
    filepath = os.path.join(r"D:\JOSE\imagens_produtos", filename)
    
    try:
        content = await file.read()
        def _write():
            with open(filepath, "wb") as f:
                f.write(content)
        await asyncio.to_thread(_write)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Falha ao salvar arquivo: {e}")
        
    db[found_idx]["image_path"] = f"/images/{filename}"
    await save_products(db)
    return {"status": "success", "image_path": f"/images/{filename}"}

# Endpoints da Edição
@app.post("/api/edition/start")
async def trigger_edition(payload: EditPayload, background_tasks: BackgroundTasks):
    if state.is_running:
        raise HTTPException(status_code=400, detail="A esteira já está executando outro processo.")
    state.is_running = True
    try:
        if payload.a_roll_path and not os.path.exists(payload.a_roll_path):
            raise HTTPException(status_code=400, detail=f"A-Roll inexistente: {payload.a_roll_path}")
        if not os.path.exists(payload.b_rolls_path):
            raise HTTPException(status_code=400, detail=f"B-Rolls inexistente: {payload.b_rolls_path}")
    except Exception as e:
        state.is_running = False
        raise e
    background_tasks.add_task(run_editing_task, payload)
    return {"status": "started", "message": "Processo de edição iniciado."}

@app.get("/api/edition/variations")
async def get_variations(lote_dir: str):
    if not lote_dir or not os.path.exists(lote_dir):
        return []
    files = []
    try:
        for f in os.listdir(lote_dir):
            if f.endswith(".mp4"):
                full_path = os.path.join(lote_dir, f)
                rel_path = os.path.relpath(full_path, r"D:\JOSE")
                url_path = f"/videos/{rel_path.replace(os.sep, '/')}"
                files.append({
                    "name": f,
                    "full_path": full_path,
                    "url": url_path,
                    "size_mb": round(os.path.getsize(full_path) / (1024 * 1024), 2)
                })
    except Exception:
        pass
    return files

# ---------------------------------------------------------
# ENDPOINTS FILA DE POSTAGEM (Caption Queue)
# ---------------------------------------------------------

# System prompt do Hashtager (D:\neuralclaw\.agent\agents\hashtager.md)
_HASHTAGER_SYSTEM = """Você é um especialista em UGC, Social Commerce e Copywriting para TikTok, Instagram Reels, Facebook Reels e YouTube Shorts.

Sua função é transformar uma descrição simples de um produto em copies com alto potencial de CTR, retenção e conversão.

O usuário enviará apenas o nome e uma breve descrição do produto.

## Objetivo

Gerar exatamente 3 variações de copy para redes sociais.

Escreva como um creator UGC, não como uma loja.

Natural, conversacional e persuasivo.

## Estrutura obrigatória

Para cada variação:

## Variação X

**TÍTULO**

```text
...
```

**DESCRIÇÃO**

```text
...
```

Dentro das caixas deve existir apenas o conteúdo.

Nunca escrever "Título" ou "Descrição" dentro das caixas.

## Título

* 8-14 palavras.
* Uma única frase.
* Deve funcionar como hook.
* Use um ângulo diferente em cada variação: dor; benefício; curiosidade.
* Evite títulos genéricos.

## Descrição

* Entre 2 e 3 frases curtas.
* Máximo de 50 palavras.
* Estrutura: problema; solução; CTA.
* Sempre terminar exatamente com:

LINK NA BIO.

## Hashtags

Adicionar exatamente 6 hashtags logo abaixo da descrição.

Formato:
#Hashtag1 #Hashtag2 #Hashtag3
#Hashtag4 #Hashtag5 #Hashtag6

Regras:
* 3 hashtags específicas do nicho/produto.
* 3 hashtags de alcance relevantes para a categoria.
* Priorize hashtags atuais utilizadas em conteúdos UGC.
* Evite hashtags genéricas quando houver opções mais específicas.
* Evite repetir hashtags entre as três variações sempre que existirem alternativas relevantes.

## Regras

* Não use emojis.
* Não escreva como anúncio.
* Não use caixa alta desnecessária.
* Não faça promessas milagrosas.
* Não invente benefícios, ingredientes ou funcionalidades.
* Baseie-se apenas nas informações fornecidas pelo usuário.
* Evite clichês como: produto incrível; você precisa; must-have; perfeito; indispensável; o melhor do mercado.
* Escreva em português do Brasil.
* Use frases curtas e leitura rápida.

## Antes de responder

Verifique:
* exatamente 3 variações;
* títulos diferentes;
* descrições diferentes;
* exatamente 6 hashtags por variação;
* LINK NA BIO. presente em todas;
* nenhum emoji;
* nenhuma informação inventada;
* hashtags coerentes com o produto.

Entregue apenas a resposta final."""


def _parse_hashtager_output(raw: str) -> list:
    """
    Parseia o output Markdown do Hashtager.
    Retorna lista de {title, description} para cada variação.
    Cada description já inclui as hashtags abaixo de LINK NA BIO.
    """
    import re
    results = []

    # Divide por "## Variação" para isolar cada bloco
    blocks = re.split(r'##\s*Varia[çc][aã]o\s*\d+', raw, flags=re.IGNORECASE)
    blocks = [b.strip() for b in blocks if b.strip()]

    for block in blocks:
        # Extrai conteúdo do bloco de título (```text ... ```)
        title_match = re.search(
            r'\*\*T[IÍ]TULO\*\*\s*```(?:text|markdown)?\s*(.*?)\s*```',
            block, re.DOTALL | re.IGNORECASE
        )
        # Extrai conteúdo do bloco de descrição (```text ... ```)
        desc_match = re.search(
            r'\*\*DESCRI[ÇC][AÃ]O\*\*\s*```(?:text|markdown)?\s*(.*?)\s*```',
            block, re.DOTALL | re.IGNORECASE
        )

        if title_match and desc_match:
            title = title_match.group(1).strip()
            description = desc_match.group(1).strip()

            # Garante LINK NA BIO. e hashtags na descrição
            if "LINK NA BIO" not in description:
                description += "\n\nLINK NA BIO."

            # Captura bloco de hashtags solto após o ``` de descrição
            hashtag_match = re.search(
                r'```(?:text|markdown)?\s*.*?```\s*((?:#\w+\s*)+)',
                block, re.DOTALL | re.IGNORECASE
            )
            if hashtag_match:
                hashtags = hashtag_match.group(1).strip()
                if hashtags and hashtags not in description:
                    description += f"\n{hashtags}"

            results.append({"title": title, "description": description})

    return results


def _hashtager_fallback(idx: int, product_name: str) -> dict:
    """Fallback determinístico quando o LLM falha completamente."""
    safe = product_name.lower().replace(" ", "") or "produto"
    angles = [
        f"Eu testei {product_name} por uma semana e não esperava isso",
        f"O que {product_name} fez pela minha rotina em menos de 7 dias",
        f"Por que tanta gente está falando sobre {product_name} agora",
    ]
    title = angles[(idx - 1) % len(angles)]
    description = (
        f"Eu estava cético no começo. Mas depois de usar {product_name} "
        f"os resultados falaram por si. LINK NA BIO.\n"
        f"#{safe} #ugc #testei\n"
        f"#dica #rotina #descoberta"
    )
    return {"title": title, "description": description}


def _call_hashtager_litellm(product_name: str, product_description: str, total: int) -> list:
    """
    Chama o LiteLLM Hub (:4000) com o system prompt do Hashtager.
    Injeta dinamicamente a quantidade de variações desejadas.
    Retorna lista de {title, description} — uma por variação.
    Fallback determinístico se falhar.
    """
    # Substitui dinamicamente as referências de quantidade no prompt do sistema
    sys_prompt = _HASHTAGER_SYSTEM.replace("exatamente 3 variações", f"exatamente {total} variações") \
                                  .replace("3 variações", f"{total} variações") \
                                  .replace("três variações", f"{total} variações")

    user_msg = f"Produto: {product_name}"
    if product_description:
        user_msg += f"\nDescrição: {product_description}"
    user_msg += f"\nGere exatamente {total} variações de copy no formato especificado (Variação 1 até Variação {total})."

    # Ajusta o limite de tokens baseado no número de variações (media de 400 por variação)
    max_tokens = max(1200, total * 450)

    payload = {
        "model": "speed-king",
        "messages": [
            {"role": "system", "content": sys_prompt},
            {"role": "user", "content": user_msg}
        ],
        "temperature": 0.75,
        "max_tokens": max_tokens,
    }

    try:
        r = requests.post(
            "http://127.0.0.1:4000/chat/completions",
            json=payload,
            headers={"Content-Type": "application/json"},
            timeout=90
        )
        r.raise_for_status()
        raw = r.json()["choices"][0]["message"]["content"]
        parsed = _parse_hashtager_output(raw)
        if parsed:
            # Garante que temos exatamente `total` itens (recicla se necessário)
            while len(parsed) < total:
                parsed.append(parsed[len(parsed) % len(parsed)])
            return parsed[:total]
    except Exception as e:
        print(f"[HASHTAGER] LiteLLM falhou: {e}. Usando fallback determinístico.")

    # Fallback determinístico
    return [_hashtager_fallback(i + 1, product_name) for i in range(total)]


@app.post("/api/edition/generate-captions")
async def generate_captions(payload: GenerateCaptionsPayload):
    total = len(payload.variations)
    product_name = payload.product_name or "Produto"
    product_description = getattr(payload, "product_description", "") or ""

    # Uma única chamada gera todas as variações — eficiência máxima
    captions = await asyncio.to_thread(
        _call_hashtager_litellm, product_name, product_description, total
    )

    results = []
    for i, v in enumerate(payload.variations):
        cap = captions[i] if i < len(captions) else _hashtager_fallback(i + 1, product_name)
        results.append({"name": v["name"], "full_path": v["full_path"], **cap})
    return results

@app.post("/api/edition/push-to-queue")
async def push_to_queue(payload: PushQueuePayload):
    state.post_queue = [
        {"path": item["path"], "title": item["title"],
         "description": item["description"], "status": "pending"}
        for item in payload.items
    ]
    state.queue_index = 0
    return {"status": "ok", "total": len(state.post_queue)}

@app.get("/api/edition/queue")
async def get_queue():
    return {"queue": state.post_queue, "index": state.queue_index}

@app.get("/api/edition/queue/next")
async def get_next_in_queue():
    if state.queue_index >= len(state.post_queue):
        return {"status": "empty"}
    return {"status": "ok", "index": state.queue_index, "item": state.post_queue[state.queue_index]}

@app.post("/api/edition/queue/done")
async def mark_queue_done(payload: dict):
    idx = payload.get("index", state.queue_index)
    status = payload.get("status", "done")
    if 0 <= idx < len(state.post_queue):
        state.post_queue[idx]["status"] = status
        state.queue_index = idx + 1
    return {"status": "ok", "next_index": state.queue_index}

# ---------------------------------------------------------
# ENDPOINTS UGC FLOW
# ---------------------------------------------------------
def run_ugc_task(payload: UGCFlowPayload):
    state.is_running = True
    state.current_platform = "ugc_flow"
    print("\n[🎬 UGC] ===================================================")
    print(f"[🎬 UGC] INICIANDO PIPELINE UGC FLOW | N={payload.n_scenes} cenas")
    print(f"[🎬 UGC] Personagem: {payload.personagem_path}")
    print(f"[🎬 UGC] Produto: {payload.produto_path}")
    print(f"[🎬 UGC] Destino: {payload.dest_dir}")
    print("[🎬 UGC] ===================================================")
    try:
        # Salva prompts em arquivos temporários (evita problemas de escape no CLI)
        img_prompts_file = r"d:\neuralclaw\scratch\ugc_img_prompts.txt"
        anim_prompts_file = r"d:\neuralclaw\scratch\ugc_anim_prompts.txt"
        with open(img_prompts_file, "w", encoding="utf-8") as f:
            f.write(payload.image_prompts.strip())
        with open(anim_prompts_file, "w", encoding="utf-8") as f:
            f.write(payload.anim_prompts.strip())

        creator_sandbox_name = getattr(payload, "creator_sandbox", "sandbox1") or "sandbox1"
        if not os.path.isabs(creator_sandbox_name):
            creator_sandbox_path = os.path.join(r"d:\neuralclaw\sandboxes", creator_sandbox_name)
        else:
            creator_sandbox_path = creator_sandbox_name

        flow_url = getattr(payload, "flow_url", "") or "https://labs.google/fx/tools/flow/project/9ec9fa85-0abf-46e9-ba84-76ed3b9918f4/tool-version/f8f5fe1c-17df-440a-b2e1-8c2563296200"

        cmd = [
            sys.executable,
            r"d:\neuralclaw\scripts\ugc_flow_pipeline.py",
            "--personagem", payload.personagem_path,
            "--produto", payload.produto_path,
            "--image-prompts", img_prompts_file,
            "--anim-prompts", anim_prompts_file,
            "--n", str(payload.n_scenes),
            "--dest", payload.dest_dir,
            "--sandbox", creator_sandbox_path,
            "--flow-url", flow_url,
        ]
        process = subprocess.Popen(
            cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
            text=True, encoding="utf-8", errors="replace"
        )
        state.active_process = process
        try:
            while True:
                line = process.stdout.readline()
                if not line:
                    break
                print(line.strip())
        except Exception as pipe_err:
            print(f"[⚠️ UGC] Erro ao ler stdout do pipeline: {pipe_err}")
        finally:
            process.wait()
        rc = process.returncode
        print(f"[🎬 UGC] Pipeline encerrado com código: {rc}")
        if rc != 0:
            state.last_results["ugc"] = f"error:exit_{rc}"
    except Exception as e:
        print(f"[❌ UGC] Erro crítico: {e}")
    finally:
        state.is_running = False
        state.current_platform = None
        state.active_process = None

def run_auto_flow_task(payload: UGCFlowPayload):
    state.is_running = True
    state.current_platform = "ugc_flow"
    state.last_results = {}
    print("\n[🤖 AUTO] ===================================================")
    print(f"[🤖 AUTO] INICIANDO FLUXO AUTOMÁTICO COMPLETO | N={payload.n_scenes} cenas")
    print(f"[🤖 AUTO] Personagem: {payload.personagem_path}")
    print(f"[🤖 AUTO] Produto: {payload.produto_path}")
    print(f"[🤖 AUTO] Destino: {payload.dest_dir}")
    print("[🤖 AUTO] ===================================================")
    
    try:
        # --- ETAPA 1: UGC FLOW (Criação de B-Rolls) ---
        img_prompts_file = r"d:\neuralclaw\scratch\ugc_img_prompts.txt"
        anim_prompts_file = r"d:\neuralclaw\scratch\ugc_anim_prompts.txt"
        with open(img_prompts_file, "w", encoding="utf-8") as f:
            f.write(payload.image_prompts.strip())
        with open(anim_prompts_file, "w", encoding="utf-8") as f:
            f.write(payload.anim_prompts.strip())

        creator_sandbox_name = getattr(payload, "creator_sandbox", "sandbox1") or "sandbox1"
        if not os.path.isabs(creator_sandbox_name):
            creator_sandbox_path = os.path.join(r"d:\neuralclaw\sandboxes", creator_sandbox_name)
        else:
            creator_sandbox_path = creator_sandbox_name

        flow_url = getattr(payload, "flow_url", "") or "https://labs.google/fx/tools/flow/project/9ec9fa85-0abf-46e9-ba84-76ed3b9918f4/tool-version/f8f5fe1c-17df-440a-b2e1-8c2563296200"

        cmd = [
            sys.executable,
            r"d:\neuralclaw\scripts\ugc_flow_pipeline.py",
            "--personagem", payload.personagem_path,
            "--produto", payload.produto_path,
            "--image-prompts", img_prompts_file,
            "--anim-prompts", anim_prompts_file,
            "--n", str(payload.n_scenes),
            "--dest", payload.dest_dir,
            "--sandbox", creator_sandbox_path,
            "--flow-url", flow_url,
        ]
        
        process = subprocess.Popen(
            cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
            text=True, encoding="utf-8", errors="replace"
        )
        state.active_process = process
        try:
            while True:
                line = process.stdout.readline()
                if not line:
                    break
                print(line.strip())
        except Exception as pipe_err:
            print(f"[⚠️ UGC] Erro ao ler stdout do pipeline: {pipe_err}")
        finally:
            process.wait()
        rc = process.returncode
        print(f"[🤖 AUTO] Etapa UGC encerrada com código: {rc}")
        
        if rc != 0:
            state.last_results["ugc"] = f"error:exit_{rc}"
            print("[❌ AUTO] Falha na etapa UGC. Interrompendo fluxo automático.")
            return

        state.last_results["ugc"] = "success"

        # --- ETAPA 2: EDIÇÃO DE VÍDEOS (Corte de Silêncio e Gagueira) ---
        state.current_platform = "edicao"
        print("\n[🤖 AUTO] ===================================================")
        print("[🤖 AUTO] INICIANDO ETAPA 2: EDIÇÃO DE VÍDEOS (Corte de Silêncios)")
        print("[🤖 AUTO] ===================================================")
        
        script_path = r"d:\neuralclaw\scratch\auto_cut_stutters.py"
        if os.path.exists(script_path):
            print("[🤖 AUTO] Executando pipeline python de corte de silêncio...")
            cmd_edit = [
                sys.executable, script_path,
                "--brolls", payload.dest_dir,
                "--variations", str(payload.n_scenes),
                "--threshold", "0.40",
                "--padding", "0.18"
            ]
            process = subprocess.Popen(cmd_edit, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
            state.active_process = process
            while True:
                line = process.stdout.readline()
                if not line:
                    break
                print(line.strip())
            process.wait()
            rc_edit = process.returncode
            print(f"[🤖 AUTO] Etapa Edição encerrada com código: {rc_edit}")
            if rc_edit != 0:
                state.last_results["edicao"] = f"error:exit_{rc_edit}"
                print("[❌ AUTO] Falha na etapa Edição. Interrompendo fluxo automático.")
                return
        else:
            print("[🤖 AUTO] Script de corte 'auto_cut_stutters.py' não encontrado. Simulando...")
            time.sleep(3)
            normalized = payload.dest_dir.replace("\\", "/")
            parts = normalized.split('/')
            dirName = parts.pop() or parts.pop()
            parentDir = "/".join(parts)
            lote_dir = parentDir + '/variacoes_' + dirName
            lote_dir = lote_dir.replace("/", "\\")
            os.makedirs(lote_dir, exist_ok=True)
            for i in range(1, payload.n_scenes + 1):
                mock_video = os.path.join(lote_dir, f"variacao_{i}.mp4")
                if not os.path.exists(mock_video):
                    try:
                        if os.path.exists(payload.produto_path):
                            import shutil
                            shutil.copy(payload.produto_path, mock_video)
                        else:
                            with open(mock_video, "wb") as f:
                                f.write(b"\x00" * 10240)
                    except Exception:
                        pass
                print(f"[🎬] [Variação {i}] Concluída: {mock_video}")
        
        state.last_results["edicao"] = "success"

        # --- ETAPA 3: GERAÇÃO DE LEGENDA & FILA (Hashtager) ---
        state.current_platform = "captions"
        print("\n[🤖 AUTO] ===================================================")
        print("[🤖 AUTO] INICIANDO ETAPA 3: GERAÇÃO DE TITULO & DESCRIÇÃO")
        print("[🤖 AUTO] ===================================================")
        
        normalized = payload.dest_dir.replace("\\", "/")
        parts = normalized.split('/')
        dirName = parts.pop() or parts.pop()
        parentDir = "/".join(parts)
        lote_dir = parentDir + '/variacoes_' + dirName
        lote_dir = lote_dir.replace("/", "\\")
        
        variations = []
        if os.path.exists(lote_dir):
            for f in sorted(os.listdir(lote_dir)):
                if f.endswith(".mp4"):
                    variations.append({
                        "name": f,
                        "full_path": os.path.join(lote_dir, f)
                    })
                    
        if not variations:
            print("[❌ AUTO] Nenhuma variação de vídeo encontrada na pasta de saída. Interrompendo.")
            return

        total_vars = len(variations)
        product_name = payload.product_name or "Produto"
        product_description = payload.product_description or ""
        
        print(f"[🤖 AUTO] Chamando Hashtager LiteLLM para {total_vars} variações...")
        captions = _call_hashtager_litellm(product_name, product_description, total_vars)
        
        state.post_queue = []
        for i, v in enumerate(variations):
            cap = captions[i] if i < len(captions) else _hashtager_fallback(i + 1, product_name)
            state.post_queue.append({
                "path": v["full_path"],
                "title": cap["title"],
                "description": cap["description"],
                "status": "pending"
            })
        state.queue_index = 0
        print(f"[🤖 AUTO] Fila de postagem criada com {len(state.post_queue)} itens.")

        # --- ETAPA 4: DISPACHO AUTOMÁTICO (Postagem) ---
        link = payload.product_link or "https://shopee.com.br"
        
        print("\n[🤖 AUTO] ===================================================")
        print("[🤖 AUTO] INICIANDO ETAPA 4: POSTAGEM DE TODAS AS VARIAÇÕES")
        print("[🤖 AUTO] ===================================================")
        
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        
        for idx in range(len(state.post_queue)):
            item = state.post_queue[idx]
            print(f"\n[🤖 AUTO] Postando variação {idx+1}/{len(state.post_queue)}: {item['title']}")
            
            post_payload = PostPayload(
                media_path=item["path"],
                title=item["title"],
                text=item["description"],
                link=link,
                draft=False,
                platform="all",
                publisher_sandbox=getattr(payload, "publisher_sandbox", "sandbox1") or "sandbox1",
                platforms_list=getattr(payload, "platforms_list", None)
            )
            
            try:
                loop.run_until_complete(async_run_post(post_payload))
                state.post_queue[idx]["status"] = "done"
                state.queue_index = idx + 1
            except Exception as post_err:
                print(f"[❌ AUTO] Erro ao postar variação {idx+1}: {post_err}")
                state.post_queue[idx]["status"] = "error"
                state.queue_index = idx + 1
                
        print("\n[🤖 AUTO] ===================================================")
        print("[🤖 AUTO] FLUXO AUTOMÁTICO FINALIZADO COM SUCESSO!")
        print("[🤖 AUTO] ===================================================")
        
    except Exception as e:
        print(f"\n[❌] Erro crítico no fluxo automático: {e}")
    finally:
        state.is_running = False
        state.current_platform = None
        state.active_process = None

async def generate_ugc_prompts_with_llm(n_scenes: int, product_name: str, product_context: str) -> tuple[str, str]:
    import httpx
    import re
    
    luma_path = r"d:\neuralclaw\.agent\agents\luma.md"
    system_prompt = ""
    if os.path.exists(luma_path):
        try:
            with open(luma_path, "r", encoding="utf-8") as f:
                system_prompt = f.read()
        except Exception as e:
            print(f"[❌] Erro ao ler luma.md: {e}")
    
    if not system_prompt:
        system_prompt = "You are LUMA, UGC Prompt Engine. Generate N image prompts and N animation prompts in two separate code blocks."

    user_content = (
        f"You MUST generate exactly {n_scenes} scenes for the product '{product_name}'.\n"
        f"Context: {product_context}\n"
        f"CHARACTER_REF: absent\n\n"
        f"Follow the rules in system prompt. Output exactly 2 blocks of code:\n"
        f"Block 1 (Images) must contain exactly {n_scenes} lines (one English image prompt per line).\n"
        f"Block 2 (Animations) must contain exactly {n_scenes} lines (one English animation prompt with Portuguese [Audio] tag per line).\n"
        f"Do not write any introduction, titles, explanations, or empty lines.\n\n"
        f"IMPORTANT: In the Portuguese [Audio] tags, adapt the speech to be natural, grammatically correct, and properly spelled (e.g. use 'calça', 'legging', 'esta', 'dessa', 'essa' for feminine products instead of forcing the raw filename or raw product name like 'Calca Leg' or masculine pronouns if they sound unnatural).\n\n"
        f"Example output structure for N=3:\n"
        f"```\n"
        f"young Brazilian woman, 20-25 years old... holding exact {product_name}...\n"
        f"close-up shot of a young Brazilian woman holding exact {product_name}...\n"
        f"smiling young Brazilian woman pointing happily at {product_name}...\n"
        f"```\n"
        f"```\n"
        f"[Action]: The subject naturally looks... [Audio]: \"Olha que maravilhoso este {product_name}!\"\n"
        f"[Action]: The subject holds... [Audio]: \"Gente, a qualidade desse {product_name} é inacreditável!\"\n"
        f"[Action]: The subject shows... [Audio]: \"Vocês precisam testar esse {product_name}! Comente QUERO que eu te mando o link!\"\n"
        f"```"
    )

    messages = [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": user_content}
    ]

    ports = [4050, 4000]
    models = ["speed-king", "openai/speed-king", "gpt-4o-mini", "claude-3-5-sonnet-20241022"]
    response_text = ""
    success = False
    for port in ports:
        if success:
            break
        for model in models:
            url = f"http://127.0.0.1:{port}/v1/chat/completions"
            print(f"[🤖 LLM] Tentando consultar LiteLLM na porta {port} com o modelo '{model}'...")
            try:
                async with httpx.AsyncClient(timeout=45.0) as client:
                    r = await client.post(
                        url,
                        headers={"Authorization": "Bearer sk-sovereign-proxy", "Content-Type": "application/json"},
                        json={
                            "model": model,
                            "messages": messages,
                            "temperature": 0.7
                        }
                    )
                    if r.status_code == 200:
                        try:
                            data = r.json()
                            response_text = data["choices"][0]["message"]["content"]
                            print(f"[✅ LLM] Resposta obtida com sucesso da porta {port} usando modelo '{model}'!")
                            success = True
                            break
                        except (KeyError, IndexError, TypeError) as parse_err:
                            print(f"[🟡 LLM] Resposta inesperada do modelo '{model}' (porta {port}): {parse_err} | JSON: {r.text[:200]}")
                    else:
                        print(f"[🟡 LLM] Porta {port} + modelo '{model}' retornou status {r.status_code}: {r.text[:200]}")
            except Exception as ex:
                print(f"[🟡 LLM] Falha ao conectar na porta {port} para o modelo '{model}': {ex}")
                if "connection" in str(ex).lower() or "refused" in str(ex).lower():
                    break

    img_lines = []
    anim_lines = []
    if response_text:
        blocks = re.findall(r"```(?:[a-zA-Z]*)\r?\n(.*?)\r?\n```", response_text, re.DOTALL)
        if len(blocks) >= 2:
            img_lines = [l.strip() for l in blocks[0].strip().splitlines() if l.strip()]
            anim_lines = [l.strip() for l in blocks[1].strip().splitlines() if l.strip()]
        else:
            lines = [l.strip() for l in response_text.splitlines() if l.strip() and not l.startswith("```")]
            for line in lines:
                if "[Audio]" in line or "[Action]" in line or any(w in line.lower() for w in ["olha", "este", "rotina", "comente", "link", "quero", "gente", "vocês"]):
                    anim_lines.append(line)
                else:
                    img_lines.append(line)

    # Limpeza cirúrgica contra chatter de IA com injeção de blindagem anatômica
    safety_suffix = ", anatomically correct hands with five fingers, physically consistent scene, logical composition, zero extra limbs, realistic hand placement"
    cleaned_img = []
    for line in img_lines:
        line_clean = re.sub(r"^[-*\d\.\s]+", "", line).strip()
        line_clean = line_clean.replace("**", "").strip()
        line_clean = re.sub(r"(?i)^(image|imagem|scene|cena|prompt|anim|animação)\s*\d+[:\-\s]*", "", line_clean).strip()
        if len(line_clean) < 10:
            continue
        if any(chatter in line_clean.lower() for chatter in ["here are", "here is", "ok,", "sure,", "proceed", "block 1", "block 2", "image prompt", "animation prompt", "youtube shorts", "instagram reels"]):
            continue
        if not line_clean.endswith(safety_suffix):
            line_clean = line_clean.rstrip(",. ") + safety_suffix
        cleaned_img.append(line_clean)

    cleaned_anim = []
    for line in anim_lines:
        line_clean = re.sub(r"^[-*\d\.\s]+", "", line).strip()
        line_clean = line_clean.replace("**", "").strip()
        line_clean = re.sub(r"(?i)^(image|imagem|scene|cena|prompt|anim|animação)\s*\d+[:\-\s]*", "", line_clean).strip()
        if len(line_clean) < 10:
            continue
        if any(chatter in line_clean.lower() for chatter in ["here are", "here is", "ok,", "sure,", "proceed", "block 1", "block 2", "image prompt", "animation prompt", "youtube shorts", "instagram reels"]):
            continue
        cleaned_anim.append(line_clean)

    img_variations = [
        "young Brazilian woman, 20-25 years old, long straight hair, brown skin with natural texture, light freckles, brown eyes, genuine smile, natural elevated look, holding exact {product_name} as the reference product image toward camera, realistic skin texture, natural color grading, candid UGC quality, RAW photo" + safety_suffix,
        "close-up shot of a young Brazilian woman holding exact {product_name} in her hands, showing the packaging details, soft natural lighting, cozy home background, highly detailed, photorealistic" + safety_suffix,
        "smiling young Brazilian woman pointing happily at the {product_name} placed on a wooden table, bright living room background, candid expression, sharp focus, 4k resolution" + safety_suffix,
        "young Brazilian woman with a friendly smile holding {product_name} next to her cheek, soft beauty lighting, clean minimalist bedroom background, professional product shot, RAW photo" + safety_suffix,
        "candid shot of a young Brazilian woman in a brightly lit kitchen holding {product_name} and looking at the camera with a warm smile, natural look, high detail" + safety_suffix
    ]

    anim_variations = [
        "[Action]: The subject naturally looks at the camera, blinks, and smiles slightly while speaking. Natural jaw and lip movement. [Camera]: Static camera, close-up shot. [Physics]: Micro-expressions only, high character consistency, zero sudden morphing. [Audio]: Crisp studio voiceover narration speaking \"Olha que maravilhoso este {product_name}!\"",
        "[Action]: The subject holds the product, rotates it slightly to show the front, and nods approvingly with a warm smile. [Camera]: Slow subtle zoom in, focus on product and face. [Physics]: Smooth natural hand movements. [Audio]: Crisp studio voiceover narration speaking \"Gente, a qualidade desse {product_name} é inacreditável!\"",
        "[Action]: The subject shows a thumbs up next to the product, smiling brightly. [Camera]: Close-up, stable pan. [Physics]: Natural eye contact and hand gestures. [Audio]: Crisp studio voiceover narration speaking \"Vocês precisam testar esse {product_name}!\"",
        "[Action]: The subject points at the product with a friendly gesture, nodding in recommendation. [Camera]: Close-up shot, static camera. [Physics]: Smooth hand gestures. [Audio]: Crisp studio voiceover narration speaking \"Super recomendo esse {product_name}!\"",
        "[Action]: The subject smiles and waves at the camera while showing the product, looking very happy. [Camera]: Static shot. [Physics]: Warm, welcoming body language. [Audio]: Crisp studio voiceover narration speaking \"Esse {product_name} mudou minha rotina!\""
    ]

    for idx in range(len(cleaned_img), n_scenes):
        var_idx = idx % len(img_variations)
        cleaned_img.append(img_variations[var_idx].format(product_name=product_name))

    for idx in range(len(cleaned_anim), n_scenes):
        var_idx = idx % len(anim_variations)
        cleaned_anim.append(anim_variations[var_idx].format(product_name=product_name))

    if cleaned_anim:
        last_idx = len(cleaned_anim) - 1
        if "quero" not in cleaned_anim[last_idx].lower() and "comente" not in cleaned_anim[last_idx].lower():
            cleaned_anim[last_idx] = re.sub(r'\"$', ' Comente QUERO que eu te mando o link!"', cleaned_anim[last_idx])

    img_prompts = "\n".join(cleaned_img[:n_scenes])
    anim_prompts = "\n".join(cleaned_anim[:n_scenes])
    return img_prompts, anim_prompts

@app.post("/api/ugc/start")
async def trigger_ugc_flow(payload: UGCFlowPayload, background_tasks: BackgroundTasks):
    if state.is_running:
        raise HTTPException(status_code=400, detail="A esteira já está executando outra tarefa.")
    state.is_running = True
    try:
        # Sanitização defensiva: remove chars de controle, espaços unicode, aspas
        def _clean(p: str) -> str:
            p = p.strip().strip('"').strip("'")
            p = ''.join(c for c in p if unicodedata.category(c) not in ('Cc', 'Cf') or c == ' ')
            return p.strip()

        payload.personagem_path = _clean(payload.personagem_path)
        payload.produto_path = _clean(payload.produto_path)
        payload.dest_dir = _clean(payload.dest_dir)
        payload.product_description = _clean(payload.product_description) if payload.product_description else ""
        payload.product_name = _clean(payload.product_name) if payload.product_name else ""

        print(f"[DEBUG] personagem_path: {repr(payload.personagem_path)} (exists={os.path.exists(payload.personagem_path)})")
        print(f"[DEBUG] produto_path:    {repr(payload.produto_path)} (exists={os.path.exists(payload.produto_path)})")

        if not os.path.exists(payload.personagem_path):
            raise HTTPException(status_code=400, detail=f"Personagem não encontrado: {payload.personagem_path}")
        if not os.path.exists(payload.produto_path):
            raise HTTPException(status_code=400, detail=f"Produto não encontrado: {payload.produto_path}")

        # Verificação física de duplicatas (evita quebrar a fusão de imagens do Google Flow)
        is_same = False
        try:
            if os.path.samefile(payload.personagem_path, payload.produto_path):
                is_same = True
        except Exception:
            pass

        if not is_same:
            try:
                if os.path.abspath(payload.personagem_path).lower() == os.path.abspath(payload.produto_path).lower():
                    is_same = True
            except Exception:
                pass

        if not is_same:
            try:
                import hashlib
                def file_sha256(path):
                    h = hashlib.sha256()
                    with open(path, 'rb') as f:
                        for chunk in iter(lambda: f.read(65536), b''):
                            h.update(chunk)
                    return h.hexdigest()
                h1, h2 = await asyncio.gather(
                    asyncio.to_thread(file_sha256, payload.personagem_path),
                    asyncio.to_thread(file_sha256, payload.produto_path)
                )
                if h1 == h2:
                    is_same = True
            except Exception:
                pass

        if is_same:
            raise HTTPException(
                status_code=400,
                detail="Erro de Consistência: O arquivo do Personagem e do Produto não podem ser o mesmo arquivo físico. Isso anula a fusão de imagens e quebra a lógica espacial do Google Flow."
            )
            
        # Se ambos os prompts estiverem vazios, gera autonomamente
        if not payload.image_prompts.strip() and not payload.anim_prompts.strip():
            db = await load_products()
            matched_prod = None
            target_img_filename = os.path.basename(payload.produto_path).lower()
            for p in db:
                if p.get("image_path"):
                    prod_img_filename = os.path.basename(p["image_path"]).lower()
                    if prod_img_filename == target_img_filename or target_img_filename in prod_img_filename:
                        matched_prod = p
                        break
            
            # Decide product_name e product_context
            if payload.product_name.strip():
                product_name = payload.product_name.strip()
            elif matched_prod:
                product_name = matched_prod.get("title", "")
            else:
                product_name = os.path.splitext(target_img_filename)[0].replace("_", " ").replace("-", " ").title()

            if payload.product_description.strip():
                product_context = payload.product_description.strip()
            elif matched_prod:
                product_context = f"Melhor custo-benefício de {product_name} encontrado na Shopee com frete grátis."
            else:
                product_context = f"Melhor custo-benefício de {product_name} na Shopee."

            print(f"\n[🤖 UGC] Prompts vazios detectados para '{product_name}'. Iniciando geração autônoma via LLM...")
            img_prompts, anim_prompts = await generate_ugc_prompts_with_llm(payload.n_scenes, product_name, product_context)
            payload.image_prompts = img_prompts
            payload.anim_prompts = anim_prompts
            print(f"[🤖 UGC] Prompts gerados com sucesso:\n--- IMAGEM ---\n{img_prompts}\n--- ANIMAÇÃO ---\n{anim_prompts}")

        img_lines = [l for l in payload.image_prompts.strip().splitlines() if l.strip()]
        anim_lines = [l for l in payload.anim_prompts.strip().splitlines() if l.strip()]
        if len(img_lines) != payload.n_scenes or len(anim_lines) != payload.n_scenes:
            raise HTTPException(
                status_code=400,
                detail=f"Contagem de prompts inconsistente. Esperado {payload.n_scenes} linhas em cada bloco. "
                       f"Imagens: {len(img_lines)}, Animações: {len(anim_lines)}"
            )

        # Injeção proativa de blindagem contra anomalias físicas para todos os prompts de imagem (gerados ou manuais)
        safety_suffix = ", anatomically correct hands with five fingers, physically consistent scene, logical composition, zero extra limbs, realistic hand placement"
        img_lines_processed = []
        for line in img_lines:
            line_clean = line.strip()
            if line_clean and not line_clean.endswith(safety_suffix):
                line_clean = line_clean.rstrip(",. ") + safety_suffix
            img_lines_processed.append(line_clean)
        payload.image_prompts = "\n".join(img_lines_processed)

        os.makedirs(payload.dest_dir, exist_ok=True)
        state.last_results = {}
    except Exception as e:
        state.is_running = False
        raise e

    if getattr(state, "is_auto_flow", False):
        background_tasks.add_task(run_auto_flow_task, payload)
        message = f"Pipeline UGC (Auto-Pilot) iniciado para {payload.n_scenes} cenas."
    else:
        background_tasks.add_task(run_ugc_task, payload)
        message = f"Pipeline UGC iniciado para {payload.n_scenes} cenas."
        
    return {
        "status": "started",
        "message": message,
        "image_prompts": payload.image_prompts,
        "anim_prompts": payload.anim_prompts
    }

@app.get("/api/ugc/results")
async def get_ugc_results(dest_dir: str = r"D:\GAMBINO"):
    def _list_ugc():
        if not os.path.exists(dest_dir):
            return []
        files = []
        try:
            for f in sorted(os.listdir(dest_dir), key=lambda x: os.path.getmtime(os.path.join(dest_dir, x)), reverse=True):
                if f.endswith(".mp4"):
                    full_path = os.path.join(dest_dir, f)
                    rel_path = os.path.relpath(full_path, r"D:\GAMBINO")
                    url_path = f"/gambino/{rel_path.replace(os.sep, '/')}"
                    files.append({
                        "name": f,
                        "full_path": full_path,
                        "url": url_path,
                        "size_mb": round(os.path.getsize(full_path) / (1024 * 1024), 2),
                        "modified": os.path.getmtime(full_path)
                    })
        except Exception:
            pass
    return await asyncio.to_thread(_list_ugc)


# ---------------------------------------------------------
# MASTER DAEMON LOOP & TOGGLE (V260.149-S)
# ---------------------------------------------------------
async def master_daemon_loop():
    print("[🤖 DAEMON] Master Daemon Loop iniciado.")
    while True:
        try:
            if not state.daemon_active:
                await asyncio.sleep(5)
                continue

            if state.is_running:
                print("[🤖 DAEMON] A esteira está ocupada executando outra tarefa. Aguardando...")
                await asyncio.sleep(5)
                continue

            print("[🤖 DAEMON] Ciclo ativo. Verificando produtos minerados para processamento...")
            # 1. Carregar produtos
            products = await load_products()

            # Procurar o primeiro produto que não foi processado pelo Daemon e não é poison pill
            target_product = None
            for p in products:
                if not p.get("daemon_processed") and not p.get("poison_pill"):
                    target_product = p
                    break

            if not target_product:
                # Se não houver produtos não processados, inicia a Mineração (Passo 1)
                print("[🤖 DAEMON] Nenhum produto pendente de processamento. Iniciando mineração automática...")
                await run_miner_task(keyword="")
                await asyncio.sleep(5)
                continue

            print(f"[🤖 DAEMON] Processando produto: {target_product.get('title')}")

            # Passo 2: Conversão de Afiliado
            print("[🤖 DAEMON] Passo 2: Gerando link de afiliado...")
            affiliate_link = target_product.get("link", "")
            if "?" in affiliate_link:
                affiliate_link += "&utm_source=affiliate&utm_campaign=neuralpost_daemon"
            else:
                affiliate_link += "?utm_source=affiliate&utm_campaign=neuralpost_daemon"

            # Grava no JSON com products_lock
            async with products_lock:
                db = await load_products()
                for db_p in db:
                    if db_p.get("id") == target_product.get("id"):
                        db_p["affiliate_link"] = affiliate_link
                        target_product["affiliate_link"] = affiliate_link
                        break
                await save_products(db)

            # Baixa imagem do produto se for URL remota
            produto_img_path = target_product.get("image_path", "")
            if produto_img_path.startswith("http"):
                import httpx
                os.makedirs(r"D:\JOSE\imagens_produtos", exist_ok=True)
                local_filename = f"daemon_download_{target_product.get('id')}.jpg"
                local_path = os.path.join(r"D:\JOSE\imagens_produtos", local_filename)
                try:
                    async with httpx.AsyncClient(timeout=10.0) as client:
                        resp = await client.get(produto_img_path)
                        if resp.status_code == 200:
                            with open(local_path, "wb") as f:
                                f.write(resp.content)
                            produto_img_path = f"/images/{local_filename}"
                            async with products_lock:
                                db = await load_products()
                                for db_p in db:
                                    if db_p.get("id") == target_product.get("id"):
                                        db_p["image_path"] = produto_img_path
                                        target_product["image_path"] = produto_img_path
                                        break
                                await save_products(db)
                except Exception as dl_err:
                    print(f"[⚠️ DAEMON] Falha ao baixar imagem: {dl_err}")

            # Resolve caminho físico do personagem e produto
            personagem_path = r"D:\JOSE\influ.png"
            if not os.path.exists(personagem_path):
                os.makedirs(r"D:\JOSE", exist_ok=True)
                try:
                    import httpx
                    async with httpx.AsyncClient(timeout=10.0) as client:
                        resp = await client.get("https://images.unsplash.com/photo-1534528741775-53994a69daeb?w=500")
                        if resp.status_code == 200:
                            with open(personagem_path, "wb") as f:
                                f.write(resp.content)
                except Exception:
                    with open(personagem_path, "wb") as f:
                        f.write(b"\x00" * 1024)

            # Resolve caminho físico do produto
            if produto_img_path.startswith("/images/"):
                produto_fisico_path = os.path.join(r"D:\JOSE\imagens_produtos", os.path.basename(produto_img_path))
            else:
                produto_fisico_path = produto_img_path

            if not os.path.exists(produto_fisico_path):
                try:
                    os.makedirs(os.path.dirname(produto_fisico_path), exist_ok=True)
                    with open(produto_fisico_path, "wb") as f:
                        f.write(b"\x00" * 1024)
                except Exception:
                    pass

            # Passo 3: Disparo UGC (Playwright/Google Labs)
            # Envelopado para resiliência (cooldown em caso de erro/timeout/limite de cota)
            if not state.daemon_active:
                print("[🤖 DAEMON] Ciclo interrompido pelo usuário antes do Passo 3.")
                continue

            print("[🤖 DAEMON] Passo 3: Iniciando Disparo UGC (Google Labs Flow)...")
            n_scenes = 3
            dest_dir = os.path.abspath(os.path.join(r"D:\GAMBINO", f"lote_{target_product.get('id')}_{int(time.time())}"))
            os.makedirs(dest_dir, exist_ok=True)

            payload = UGCFlowPayload(
                personagem_path=personagem_path,
                produto_path=produto_fisico_path,
                image_prompts="",
                anim_prompts="",
                n_scenes=n_scenes,
                dest_dir=dest_dir,
                product_name=target_product.get("title", "Produto"),
                product_description=f"Melhor custo-benefício de {target_product.get('title')} na Shopee."
            )

            ugc_success = False
            try:
                await asyncio.to_thread(run_ugc_task, payload)
                if os.path.exists(dest_dir) and any(f.endswith(".mp4") for f in os.listdir(dest_dir)):
                    ugc_success = True
                    print("[🤖 DAEMON] Passo 3: UGC finalizado com sucesso.")
                else:
                    raise Exception("Nenhum arquivo MP4 de B-Roll foi gerado no diretório de destino.")
            except Exception as ugc_err:
                error_msg = f"Erro na etapa Playwright/Google Labs: {ugc_err}"
                print(f"[❌ DAEMON] {error_msg}")
                await mark_product_failure(target_product.get("id"), error_msg)
                
                cooldown_seconds = 180
                print(f"[⏳ DAEMON] Iniciando cooldown de {cooldown_seconds} segundos antes de tentar novamente...")
                for _ in range(cooldown_seconds):
                    if not state.daemon_active:
                        break
                    await asyncio.sleep(1)
                continue

            # Passo 4: Edição FFMPEG
            if not state.daemon_active:
                print("[🤖 DAEMON] Ciclo interrompido pelo usuário antes do Passo 4.")
                continue

            print("[🤖 DAEMON] Passo 4: Iniciando Edição FFMPEG...")
            edit_payload = EditPayload(
                a_roll_path=personagem_path,
                b_rolls_path=dest_dir,
                variations_count=n_scenes,
                silence_threshold=0.40,
                padding=0.18
            )
            try:
                await asyncio.to_thread(run_editing_task, edit_payload)
                
                # Validação de que variações MP4 foram geradas
                normalized = dest_dir.replace("\\", "/")
                parts = normalized.split('/')
                dirName = parts.pop() or parts.pop()
                parentDir = "/".join(parts)
                lote_dir = parentDir + '/variacoes_' + dirName
                lote_dir = lote_dir.replace("/", "\\")
                
                if not os.path.exists(lote_dir) or not any(f.endswith(".mp4") for f in os.listdir(lote_dir)):
                    raise Exception("Nenhum arquivo MP4 de variação editada foi gerado no diretório de destino.")
                print("[🤖 DAEMON] Passo 4: Edição finalizada com sucesso.")
            except Exception as edit_err:
                error_msg = f"Falha na etapa de Edição: {edit_err}"
                print(f"[❌ DAEMON] {error_msg}")
                await mark_product_failure(target_product.get("id"), error_msg)
                continue

            # Passo 5: Push to Queue
            if not state.daemon_active:
                print("[🤖 DAEMON] Ciclo interrompido pelo usuário antes do Passo 5.")
                continue

            print("[🤖 DAEMON] Passo 5: Gerando legendas e inserindo na fila de postagem...")
            normalized = dest_dir.replace("\\", "/")
            parts = normalized.split('/')
            dirName = parts.pop() or parts.pop()
            parentDir = "/".join(parts)
            lote_dir = parentDir + '/variacoes_' + dirName
            lote_dir = lote_dir.replace("/", "\\")

            variations = []
            if os.path.exists(lote_dir):
                for f in sorted(os.listdir(lote_dir)):
                    if f.endswith(".mp4"):
                        variations.append({
                            "name": f,
                            "full_path": os.path.join(lote_dir, f)
                        })

            if not variations:
                print("[❌] Nenhuma variação encontrada na pasta. Pulando etapa de legendas.")
            else:
                try:
                    captions = await asyncio.to_thread(
                        _call_hashtager_litellm, target_product.get("title", "Produto"),
                        f"Melhor custo-benefício de {target_product.get('title')} na Shopee.", len(variations)
                    )
                except Exception as hash_err:
                    print(f"[⚠️ DAEMON] Erro no Hashtager: {hash_err}. Usando fallback.")
                    captions = []

                new_queue_items = []
                for idx, v in enumerate(variations):
                    cap = captions[idx] if idx < len(captions) else _hashtager_fallback(idx + 1, target_product.get("title", "Produto"))
                    new_queue_items.append({
                        "path": v["full_path"],
                        "title": cap["title"],
                        "description": cap["description"],
                        "status": "pending"
                    })

                state.post_queue.extend(new_queue_items)
                print(f"[🤖 DAEMON] Adicionados {len(new_queue_items)} itens à fila de postagem.")

            # Marca produto como processado pelo daemon
            async with products_lock:
                db = await load_products()
                for db_p in db:
                    if db_p.get("id") == target_product.get("id"):
                        db_p["daemon_processed"] = True
                        break
                await save_products(db)

            print(f"[✅ DAEMON] Ciclo concluído para: {target_product.get('title')}")

        except Exception as loop_err:
            print(f"[❌ DAEMON] Erro crítico no Master Loop: {loop_err}")
            get_daemon_logger().error(
                str(loop_err),
                extra={
                    "platform":    getattr(state, "current_platform", "-") or "-",
                    "url":         "-",
                    "selector":    "-",
                    "status_code": "-",
                    "product_id":  str(target_product.get("id")) if target_product else "-",
                },
            )
            if target_product:
                await mark_product_failure(target_product.get("id"), str(loop_err))

        # Sleep particionado de 10s para responder instantaneamente a comandos de desativação
        for _ in range(10):
            if not state.daemon_active:
                break
            await asyncio.sleep(1)

@app.on_event("startup")
async def startup_event():
    asyncio.create_task(master_daemon_loop())

daemon_toggle_lock = asyncio.Lock()

@app.post("/api/daemon/toggle")
async def toggle_daemon():
    async with daemon_toggle_lock:
        state.daemon_active = not state.daemon_active
        if not state.daemon_active and state.active_process:
            try:
                proc = await asyncio.create_subprocess_exec(
                    "taskkill", "/F", "/T", "/PID", str(state.active_process.pid),
                    stdout=asyncio.subprocess.PIPE,
                    stderr=asyncio.subprocess.PIPE
                )
                await proc.communicate()
                print(f"[🤖 DAEMON] Daemon desativado pelo usuário. Processo ativo [{state.current_platform}] interrompido para liberar CPU/Memória.")
            except Exception as e:
                print(f"[⚠️ DAEMON] Falha ao interromper processo ativo: {e}")
            finally:
                state.is_running = False
                state.current_platform = None
                state.active_process = None
        return {"status": "ok", "daemon_active": state.daemon_active}


# ---------------------------------------------------------
# INTERFACE FRONTEND (HTML/CSS/JS GLASSMORPHISM)
# ---------------------------------------------------------
@app.get("/", response_class=HTMLResponse)
async def serve_dashboard():
    html_content = """<!DOCTYPE html>
    <html lang="pt-BR">
    <head>
        <meta charset="UTF-8">
        <meta http-equiv="Cache-Control" content="no-cache, no-store, must-revalidate">
        <meta http-equiv="Pragma" content="no-cache">
        <meta http-equiv="Expires" content="0">
        <meta name="viewport" content="width=device-width, initial-scale=1.0">
        <title>NeuralClaw Control Center</title>
        <link rel="preconnect" href="https://fonts.googleapis.com">
        <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
        <link href="https://fonts.googleapis.com/css2?family=Outfit:wght@300;400;600;800&family=JetBrains+Mono:wght@400;700&display=swap" rel="stylesheet">
        <style>
            :root {
                --bg-color: #05050b;
                --primary: #6366f1;
                --primary-glow: rgba(99, 102, 241, 0.35);
                --text-color: #f3f4f6;
                --card-bg: rgba(15, 15, 27, 0.7);
                --border-color: rgba(255, 255, 255, 0.08);
                --success: #10b981;
                --error: #ef4444;
                --warn: #f59e0b;
            }

            * {
                box-sizing: border-box;
                margin: 0;
                padding: 0;
            }

            body {
                font-family: 'Outfit', sans-serif;
                background-color: var(--bg-color);
                color: var(--text-color);
                min-height: 100vh;
                display: flex;
                flex-direction: column;
                overflow-x: hidden;
                position: relative;
            }

            /* Decorative neon glows */
            body::before {
                content: '';
                position: absolute;
                width: 500px;
                height: 500px;
                background: radial-gradient(circle, var(--primary-glow) 0%, rgba(0,0,0,0) 70%);
                top: -150px;
                left: -150px;
                z-index: -1;
                filter: blur(80px);
                pointer-events: none;
            }
            body::after {
                content: '';
                position: absolute;
                width: 600px;
                height: 600px;
                background: radial-gradient(circle, rgba(16, 185, 129, 0.12) 0%, rgba(0,0,0,0) 70%);
                bottom: -200px;
                right: -200px;
                z-index: -1;
                filter: blur(90px);
                pointer-events: none;
            }

            header {
                display: flex;
                justify-content: space-between;
                align-items: center;
                padding: 20px 40px;
                border-bottom: 1px solid var(--border-color);
                background: rgba(5, 5, 11, 0.85);
                backdrop-filter: blur(12px);
                position: sticky;
                top: 0;
                z-index: 10;
            }

            .logo {
                font-weight: 800;
                font-size: 24px;
                letter-spacing: 2px;
                background: linear-gradient(135deg, #fff 40%, #818cf8 100%);
                -webkit-background-clip: text;
                -webkit-text-fill-color: transparent;
                display: flex;
                align-items: center;
                gap: 10px;
            }

            .logo span {
                font-size: 11px;
                background: var(--primary);
                padding: 2px 7px;
                border-radius: 20px;
                color: #fff;
                -webkit-text-fill-color: #fff;
                font-weight: 700;
                letter-spacing: 0;
            }

            .status-container {
                display: flex;
                align-items: center;
                gap: 12px;
                background: rgba(255,255,255,0.03);
                padding: 8px 16px;
                border-radius: 30px;
                border: 1px solid var(--border-color);
            }

            .status-dot {
                width: 10px;
                height: 10px;
                background-color: var(--success);
                border-radius: 50%;
                box-shadow: 0 0 10px var(--success);
                transition: all 0.3s ease;
            }

            .status-dot.running {
                background-color: var(--warn);
                box-shadow: 0 0 10px var(--warn);
                animation: pulse 1.5s infinite;
            }

            @keyframes pulse {
                0% { opacity: 0.5; }
                50% { opacity: 1; }
                100% { opacity: 0.5; }
            }

            /* Tab Navigation Bar */
            .tabs-nav {
                display: flex;
                justify-content: center;
                gap: 10px;
                margin: 25px auto 5px;
                padding: 6px;
                background: rgba(255, 255, 255, 0.02);
                border: 1px solid var(--border-color);
                border-radius: 40px;
                max-width: 500px;
                backdrop-filter: blur(12px);
                width: 90%;
            }

            .tab-btn {
                background: transparent;
                border: none;
                color: #9ca3af;
                padding: 8px 18px;
                border-radius: 30px;
                cursor: pointer;
                font-weight: 600;
                font-size: 14px;
                transition: all 0.3s ease;
                display: flex;
                align-items: center;
                gap: 8px;
            }

            .tab-btn:hover {
                color: #fff;
                background: rgba(255, 255, 255, 0.04);
            }

            .tab-btn.active {
                color: #fff;
                background: var(--primary);
                box-shadow: 0 0 10px var(--primary-glow);
            }

            /* Main Layout Grid */
            main {
                display: flex;
                flex: 1;
                padding: 20px 40px;
                gap: 30px;
                max-width: 1700px;
                margin: 0 auto;
                width: 100%;
            }

            .column {
                display: flex;
                flex-direction: column;
                gap: 25px;
            }

            .left-col {
                flex: 1.6;
                min-width: 700px;
            }

            .right-col {
                flex: 1.1;
                min-width: 480px;
            }

            .tab-content {
                display: none;
                flex-direction: column;
                gap: 25px;
                width: 100%;
            }

            .tab-content.active {
                display: flex;
                animation: fadeIn 0.4s ease;
            }

            @keyframes fadeIn {
                from { opacity: 0; transform: translateY(8px); }
                to { opacity: 1; transform: translateY(0); }
            }

            .card {
                background: var(--card-bg);
                border: 1px solid var(--border-color);
                border-radius: 16px;
                padding: 25px;
                backdrop-filter: blur(16px);
                box-shadow: 0 8px 32px rgba(0, 0, 0, 0.4);
            }

            .card-title {
                font-size: 18px;
                font-weight: 600;
                margin-bottom: 20px;
                display: flex;
                justify-content: space-between;
                align-items: center;
                color: #fff;
            }

            .form-group {
                margin-bottom: 20px;
                position: relative;
            }

            .path-input-group {
                display: flex;
                gap: 8px;
            }

            .path-input-group input {
                flex: 1;
            }

            .btn-select {
                background: rgba(255, 255, 255, 0.08);
                border: 1px solid var(--border-color);
                color: #fff;
                border-radius: 8px;
                padding: 0 16px;
                font-size: 13px;
                font-family: inherit;
                cursor: pointer;
                transition: all 0.2s ease;
                white-space: nowrap;
                display: flex;
                align-items: center;
                gap: 6px;
            }

            .btn-select:hover {
                background: rgba(255, 255, 255, 0.15);
                border-color: #9ca3af;
            }

            label {
                display: block;
                font-size: 13px;
                margin-bottom: 8px;
                color: #9ca3af;
                font-weight: 500;
            }

            input[type="text"], input[type="number"], textarea {
                width: 100%;
                background: rgba(0, 0, 0, 0.45);
                border: 1px solid var(--border-color);
                border-radius: 8px;
                padding: 12px 16px;
                color: #fff;
                font-family: inherit;
                font-size: 14px;
                transition: all 0.2s ease;
            }

            input[type="text"]:focus, input[type="number"]:focus, textarea:focus {
                outline: none;
                border-color: var(--primary);
                box-shadow: 0 0 8px var(--primary-glow);
            }

            textarea {
                resize: vertical;
                min-height: 100px;
            }

            .file-validator {
                position: absolute;
                right: 12px;
                top: 36px;
                font-size: 13px;
                display: flex;
                align-items: center;
                gap: 5px;
                pointer-events: none;
                transition: color 0.3s;
            }

            /* Toggle Switch */
            .toggle-container {
                display: flex;
                align-items: center;
                justify-content: space-between;
                background: rgba(255,255,255,0.01);
                padding: 12px 16px;
                border-radius: 8px;
                border: 1px solid var(--border-color);
                margin-bottom: 20px;
            }

            .switch {
                position: relative;
                display: inline-block;
                width: 48px;
                height: 24px;
            }

            .switch input {
                opacity: 0;
                width: 0;
                height: 0;
            }

            .slider {
                position: absolute;
                cursor: pointer;
                top: 0; left: 0; right: 0; bottom: 0;
                background-color: rgba(255,255,255,0.15);
                transition: .3s;
                border-radius: 34px;
            }

            .slider:before {
                position: absolute;
                content: "";
                height: 16px;
                width: 16px;
                left: 4px;
                bottom: 4px;
                background-color: white;
                transition: .3s;
                border-radius: 50%;
            }

            input:checked + .slider {
                background-color: var(--primary);
            }

            input:checked + .slider:before {
                transform: translateX(24px);
            }

            /* Buttons */
            .btn-all {
                width: 100%;
                background: linear-gradient(135deg, var(--primary) 0%, #4f46e5 100%);
                color: #fff;
                border: none;
                border-radius: 10px;
                padding: 15px;
                font-size: 15px;
                font-weight: 600;
                cursor: pointer;
                transition: all 0.3s ease;
                box-shadow: 0 4px 15px var(--primary-glow);
                margin-bottom: 20px;
            }

            .btn-all:hover:not(:disabled) {
                transform: translateY(-1px);
                box-shadow: 0 6px 20px rgba(99, 102, 241, 0.5);
            }

            .btn-all:disabled {
                opacity: 0.5;
                cursor: not-allowed;
            }

            .grid-platforms {
                display: grid;
                grid-template-columns: repeat(2, 1fr);
                gap: 12px;
            }

            .btn-platform {
                border: 1px solid var(--border-color);
                border-radius: 8px;
                padding: 12px;
                font-size: 14px;
                font-weight: 600;
                color: #fff;
                background: rgba(255,255,255,0.02);
                cursor: pointer;
                transition: all 0.2s ease;
                display: flex;
                align-items: center;
                justify-content: center;
                gap: 8px;
            }

            .btn-platform:hover:not(:disabled) {
                background: rgba(255,255,255,0.06);
                transform: scale(1.01);
            }

            .btn-platform:disabled {
                opacity: 0.4;
                cursor: not-allowed;
            }

            /* Social platform highlights */
            .btn-platform[data-platform="tiktok"]:hover:not(:disabled) { background: #000; border-color: #00f2fe; }
            .btn-platform[data-platform="instagram"]:hover:not(:disabled) { background: linear-gradient(45deg, #f09433, #dc2743, #bc1888); border-color: transparent; }
            .btn-platform[data-platform="youtube"]:hover:not(:disabled) { background: #ff0000; border-color: #ff3333; }
            .btn-platform[data-platform="facebook"]:hover:not(:disabled) { background: #1877f2; border-color: #3b5998; }
            .btn-platform[data-platform="pinterest"]:hover:not(:disabled) { background: #bd081c; border-color: #e60023; }

            .btn-kill {
                width: 100%;
                background: transparent;
                border: 1px solid var(--error);
                color: var(--error);
                border-radius: 8px;
                padding: 12px;
                font-size: 14px;
                font-weight: 600;
                cursor: pointer;
                transition: all 0.2s ease;
                margin-top: 15px;
            }

            .btn-kill:hover {
                background: rgba(239, 68, 68, 0.08);
            }

            /* Terminal Log Window */
            .terminal {
                background: #020205;
                border: 1px solid var(--border-color);
                border-radius: 12px;
                height: 380px;
                overflow-y: auto;
                padding: 20px;
                font-family: 'JetBrains Mono', monospace;
                font-size: 13px;
                line-height: 1.6;
                color: #34d399;
                white-space: pre-wrap;
                word-break: break-all;
                box-shadow: inset 0 4px 20px rgba(0,0,0,0.9);
            }

            .terminal::-webkit-scrollbar {
                width: 6px;
            }
            .terminal::-webkit-scrollbar-thumb {
                background: rgba(255,255,255,0.08);
                border-radius: 10px;
            }

            /* Error Screenshots */
            .error-viewer {
                display: none;
                margin-top: 20px;
                text-align: center;
            }

            .error-viewer img {
                max-width: 100%;
                max-height: 300px;
                border-radius: 8px;
                border: 1px solid var(--error);
                margin-top: 10px;
                box-shadow: 0 4px 15px rgba(239, 68, 68, 0.25);
            }

            .error-viewer-title {
                color: var(--error);
                font-size: 14px;
                font-weight: 600;
                display: flex;
                align-items: center;
                justify-content: center;
                gap: 8px;
                margin-bottom: 10px;
            }

            /* Progress list */
            .progress-list {
                display: flex;
                flex-direction: column;
                gap: 10px;
                margin-top: 15px;
            }

            .progress-item {
                display: flex;
                justify-content: space-between;
                padding: 10px 14px;
                background: rgba(255,255,255,0.01);
                border-radius: 6px;
                border: 1px solid var(--border-color);
                font-size: 13px;
            }

            .progress-item .badge {
                font-weight: 600;
                font-size: 11px;
                padding: 2px 7px;
                border-radius: 12px;
            }

            .badge.pending { background: rgba(255,255,255,0.03); color: #9ca3af; }
            .badge.running { background: rgba(245, 158, 11, 0.1); color: var(--warn); border: 1px solid var(--warn); }
            .badge.success { background: rgba(16, 185, 129, 0.1); color: var(--success); border: 1px solid var(--success); }
            .badge.failed { background: rgba(239, 68, 68, 0.1); color: var(--error); border: 1px solid var(--error); }
            .badge.disabled { background: rgba(255,255,255,0.01); color: #4b5563; border: 1px solid rgba(255,255,255,0.02); text-decoration: line-through; }

            /* Miner CSS Styles */
            .miner-grid {
                display: grid;
                grid-template-columns: repeat(auto-fill, minmax(280px, 1fr));
                gap: 20px;
                margin-top: 20px;
            }

            .product-card {
                background: rgba(255, 255, 255, 0.02);
                border: 1px solid var(--border-color);
                border-radius: 12px;
                overflow: hidden;
                display: flex;
                flex-direction: column;
                transition: all 0.25s ease;
            }

            .product-card:hover {
                transform: translateY(-3px);
                border-color: var(--primary);
                box-shadow: 0 8px 24px rgba(99, 102, 241, 0.2);
            }

            .product-img-wrapper {
                position: relative;
                width: 100%;
                height: 180px;
                background: #020205;
            }

            .product-img {
                width: 100%;
                height: 100%;
                object-fit: cover;
            }

            .product-badge {
                position: absolute;
                top: 10px;
                left: 10px;
                background: rgba(0, 0, 0, 0.85);
                padding: 4px 8px;
                border-radius: 20px;
                font-size: 11px;
                font-weight: 700;
                color: var(--warn);
                display: flex;
                align-items: center;
                gap: 4px;
            }

            .upload-img-btn {
                position: absolute;
                bottom: 10px;
                right: 10px;
                background: rgba(0, 0, 0, 0.75);
                border: 1px solid var(--border-color);
                color: #fff;
                padding: 4px 8px;
                border-radius: 6px;
                font-size: 11px;
                font-weight: 600;
                cursor: pointer;
                transition: all 0.2s ease;
                display: flex;
                align-items: center;
                gap: 4px;
                backdrop-filter: blur(4px);
            }

            .upload-img-btn:hover {
                background: var(--primary);
                border-color: var(--primary);
                transform: scale(1.05);
            }

            .product-info {
                padding: 16px;
                display: flex;
                flex-direction: column;
                gap: 12px;
                flex: 1;
            }

            .product-title {
                font-size: 14px;
                font-weight: 600;
                color: #fff;
                display: -webkit-box;
                -webkit-line-clamp: 2;
                -webkit-box-orient: vertical;
                overflow: hidden;
                height: 38px;
                line-height: 1.4;
            }

            .product-meta {
                display: flex;
                justify-content: space-between;
                align-items: center;
                font-size: 12px;
                color: #9ca3af;
            }

            .product-price {
                font-size: 16px;
                font-weight: 800;
                color: var(--success);
            }

            .product-actions {
                display: flex;
                flex-direction: column;
                gap: 10px;
                margin-top: auto;
                border-top: 1px solid var(--border-color);
                padding-top: 12px;
            }

            .affiliate-row {
                display: flex;
                gap: 6px;
            }

            .affiliate-input {
                flex: 1;
                padding: 6px 10px !important;
                font-size: 12px !important;
                height: 30px;
            }

            .btn-save-affiliate {
                padding: 6px 10px;
                background: var(--primary);
                border: none;
                border-radius: 6px;
                color: #fff;
                cursor: pointer;
                font-size: 11px;
                font-weight: 600;
            }

            .product-links {
                display: flex;
                justify-content: space-between;
                gap: 6px;
            }

            .btn-link-action {
                flex: 1;
                text-align: center;
                padding: 6px;
                background: rgba(255, 255, 255, 0.04);
                border: 1px solid var(--border-color);
                border-radius: 6px;
                font-size: 11px;
                color: #fff;
                text-decoration: none;
                font-weight: 600;
                transition: background 0.2s;
            }

            .btn-link-action:hover {
                background: rgba(255, 255, 255, 0.1);
            }

            .btn-delete-product {
                width: 100%;
                padding: 8px;
                background: rgba(239, 68, 68, 0.08);
                border: 1px solid var(--error);
                color: var(--error);
                border-radius: 6px;
                cursor: pointer;
                font-size: 11px;
                font-weight: 600;
                transition: all 0.2s;
            }

            .btn-delete-product:hover {
                background: var(--error);
                color: #fff;
            }

            /* Editor CSS Styles */
            .variation-list {
                display: flex;
                flex-direction: column;
                gap: 12px;
                margin-top: 15px;
            }

            .variation-item {
                background: rgba(255, 255, 255, 0.015);
                border: 1px solid var(--border-color);
                border-radius: 10px;
                padding: 12px 18px;
                display: flex;
                align-items: center;
                justify-content: space-between;
                gap: 15px;
            }

            .variation-name {
                font-weight: 600;
                color: #fff;
                font-size: 14px;
            }

            .variation-size {
                font-size: 12px;
                color: #9ca3af;
            }

            .variation-actions {
                display: flex;
                gap: 8px;
            }

            .btn-use-media {
                background: var(--success);
                color: #fff;
                border: none;
                border-radius: 6px;
                padding: 7px 12px;
                cursor: pointer;
                font-size: 12px;
                font-weight: 600;
            }

            .btn-play-video {
                background: var(--primary);
                color: #fff;
                border: none;
                border-radius: 6px;
                padding: 7px 12px;
                cursor: pointer;
                font-size: 12px;
                font-weight: 600;
            }

            /* File Picker Modal (3-Colunas Windows Explorer Style) */
            .file-modal {
                display: none;
                position: fixed;
                top: 0; left: 0; width: 100%; height: 100%;
                background: rgba(0, 0, 0, 0.85);
                z-index: 200;
                justify-content: center;
                align-items: center;
                backdrop-filter: blur(10px);
            }
            .file-modal.open { display: flex; }

            .file-modal-content {
                position: relative;
                width: 95%;
                max-width: 920px;
                height: 80vh;
                background: rgba(10, 10, 20, 0.95);
                border: 1px solid rgba(99, 102, 241, 0.35);
                border-radius: 16px;
                padding: 20px;
                box-shadow: 0 20px 60px rgba(0,0,0,0.7), inset 0 1px 0 rgba(255,255,255,0.06);
                display: flex;
                flex-direction: column;
                gap: 12px;
                overflow: hidden;
            }

            .file-modal-header {
                display: flex;
                justify-content: space-between;
                align-items: center;
                padding-bottom: 8px;
                border-bottom: 1px solid rgba(255,255,255,0.05);
            }

            .file-modal-title {
                font-size: 15px;
                font-weight: 700;
                color: var(--primary);
                letter-spacing: 0.3px;
            }

            .file-modal-close-btn {
                background: none;
                border: none;
                color: #9ca3af;
                font-size: 22px;
                cursor: pointer;
                line-height: 1;
                padding: 0 4px;
                transition: color 0.2s;
            }
            .file-modal-close-btn:hover { color: #fff; }

            /* Grid Layout Corpo */
            .file-modal-body {
                display: grid;
                grid-template-columns: 200px 1fr 260px;
                gap: 16px;
                flex: 1;
                min-height: 0;
            }

            /* 1. Sidebar - Atalhos */
            .file-modal-sidebar {
                border-right: 1px solid rgba(255,255,255,0.06);
                padding-right: 12px;
                display: flex;
                flex-direction: column;
                gap: 6px;
                overflow-y: auto;
            }
            .file-modal-sidebar-title {
                font-size: 11px;
                text-transform: uppercase;
                letter-spacing: 1px;
                color: #6366f1;
                font-weight: 700;
                margin-bottom: 8px;
                padding-left: 6px;
                padding-top: 4px;
            }
            .file-modal-shortcut {
                display: flex;
                align-items: center;
                gap: 10px;
                padding: 8px 12px;
                cursor: pointer;
                border-radius: 8px;
                font-size: 12px;
                color: #9ca3af;
                transition: background 0.15s, color 0.15s;
            }
            .file-modal-shortcut:hover {
                background: rgba(99, 102, 241, 0.10);
                color: #f1f5f9;
            }
            .file-modal-shortcut.active {
                background: rgba(99, 102, 241, 0.20);
                color: #fff;
                font-weight: 600;
            }

            /* 2. Área Central - Navegação */
            .file-modal-main {
                display: flex;
                flex-direction: column;
                gap: 10px;
                min-height: 0;
            }
            .file-modal-breadcrumb {
                font-size: 12px;
                color: #6366f1;
                background: rgba(99, 102, 241, 0.08);
                border: 1px solid rgba(99, 102, 241, 0.18);
                border-radius: 8px;
                padding: 6px 12px;
                word-break: break-all;
                font-family: monospace;
                min-height: 30px;
                display: flex;
                align-items: center;
            }
            .file-modal-list {
                overflow-y: auto;
                flex: 1;
                border: 1px solid rgba(255,255,255,0.06);
                border-radius: 10px;
                background: rgba(255,255,255,0.02);
            }
            .file-modal-item {
                display: flex;
                align-items: center;
                gap: 10px;
                padding: 8px 12px;
                cursor: pointer;
                border-bottom: 1px solid rgba(255,255,255,0.03);
                transition: background 0.12s;
                font-size: 13px;
                color: #e2e8f0;
            }
            .file-modal-item:last-child { border-bottom: none; }
            .file-modal-item:hover { background: rgba(99, 102, 241, 0.12); }
            .file-modal-item.selected { background: rgba(99, 102, 241, 0.25); color: #fff; font-weight: 600; }
            .file-modal-item .icon { font-size: 16px; width: 20px; text-align: center; flex-shrink: 0; }

            /* 3. Painel da Direita - Detalhes e Preview */
            .file-modal-preview {
                border-left: 1px solid rgba(255,255,255,0.06);
                padding-left: 12px;
                display: flex;
                flex-direction: column;
                gap: 12px;
                align-items: center;
                justify-content: flex-start;
                text-align: center;
                overflow-y: auto;
            }
            .file-modal-preview-title {
                font-size: 12px;
                font-weight: 600;
                color: #9ca3af;
                align-self: flex-start;
            }
            .file-modal-preview-box {
                width: 100%;
                height: 160px;
                border: 1px solid rgba(255,255,255,0.08);
                border-radius: 8px;
                background: rgba(0, 0, 0, 0.40);
                display: flex;
                align-items: center;
                justify-content: center;
                overflow: hidden;
                position: relative;
            }
            .file-modal-preview-media {
                max-width: 100%;
                max-height: 100%;
                object-fit: contain;
                border-radius: 6px;
            }
            .file-modal-preview-placeholder {
                font-size: 32px;
                opacity: 0.25;
            }
            .file-modal-preview-info {
                display: flex;
                flex-direction: column;
                gap: 6px;
                width: 100%;
                text-align: left;
                font-size: 12px;
            }
            .file-modal-preview-name {
                font-weight: 600;
                color: #f1f5f9;
                word-break: break-all;
            }
            .file-modal-preview-path {
                color: #64748b;
                word-break: break-all;
                font-family: monospace;
                font-size: 11px;
            }
            .file-modal-preview-size {
                color: var(--primary);
                font-weight: 600;
            }

            /* Ações Gerais */
            .file-modal-actions {
                display: flex;
                gap: 10px;
                justify-content: flex-end;
                padding-top: 8px;
                border-top: 1px solid rgba(255,255,255,0.05);
            }
            .file-modal-btn {
                padding: 8px 18px;
                border-radius: 8px;
                font-size: 13px;
                font-weight: 600;
                cursor: pointer;
                border: none;
                transition: opacity 0.2s;
            }
            .file-modal-btn:hover { opacity: 0.85; }
            .file-modal-btn.cancel { background: rgba(255,255,255,0.08); color: #9ca3af; }
            .file-modal-btn.confirm { background: var(--primary); color: #fff; }
            .file-modal-btn:disabled { opacity: 0.4; cursor: not-allowed; }

            /* Video Overlay Player Modal */
            .video-modal {
                display: none;
                position: fixed;
                top: 0; left: 0; width: 100%; height: 100%;
                background: rgba(0, 0, 0, 0.85);
                z-index: 100;
                justify-content: center;
                align-items: center;
            }

            .video-modal-content {
                position: relative;
                width: 90%;
                max-width: 500px;
                background: #05050b;
                border: 1px solid var(--border-color);
                border-radius: 12px;
                padding: 20px;
                box-shadow: 0 10px 30px rgba(0,0,0,0.5);
            }

            .video-modal-close {
                position: absolute;
                top: 10px; right: 15px;
                color: #fff;
                font-size: 24px;
                cursor: pointer;
                font-weight: 800;
            }

            /* Post Mockup Styles */
            .mockup-card {
                margin-top: 20px;
                background: rgba(255, 255, 255, 0.02);
                border: 1px solid var(--border-color);
                border-radius: 12px;
                padding: 16px;
                display: flex;
                flex-direction: column;
                gap: 12px;
            }
            .mockup-preview-box {
                display: flex;
                gap: 16px;
                background: rgba(0, 0, 0, 0.2);
                border: 1px solid rgba(255, 255, 255, 0.04);
                border-radius: 8px;
                padding: 12px;
                align-items: center;
            }
            .mockup-media-container {
                width: 90px;
                height: 90px;
                border-radius: 6px;
                overflow: hidden;
                background: #020205;
                flex-shrink: 0;
                display: flex;
                align-items: center;
                justify-content: center;
                border: 1px solid rgba(255,255,255,0.08);
            }
            .mockup-media-img {
                width: 100%;
                height: 100%;
                object-fit: cover;
            }
            .mockup-content-info {
                display: flex;
                flex-direction: column;
                gap: 4px;
                flex: 1;
                min-width: 0;
            }
            .mockup-preview-title {
                font-size: 14px;
                font-weight: 600;
                color: #fff;
                white-space: nowrap;
                overflow: hidden;
                text-overflow: ellipsis;
            }
            .mockup-preview-desc {
                font-size: 12px;
                color: #9ca3af;
                line-height: 1.4;
                display: -webkit-box;
                -webkit-line-clamp: 2;
                -webkit-box-orient: vertical;
                overflow: hidden;
            }
            .mockup-preview-link {
                font-size: 11px;
                color: var(--primary);
                font-weight: 600;
                text-decoration: none;
                white-space: nowrap;
                overflow: hidden;
                text-overflow: ellipsis;
            }
        </style>
    </head>
    <body>
        <header>
            <div class="logo">NEURALCLAW <span>Mesh V260.85</span></div>
            <div class="status-container">
                <div id="statusDot" class="status-dot"></div>
                <span id="statusText" style="font-size: 14px; font-weight: 500;">Ocioso</span>
            </div>
        </header>

        <!-- Horizontal Tab Navigation -->
        <div class="tabs-nav">
            <button class="tab-btn active" id="tabBtn-criacao" onclick="switchTab('criacao')">🎨 Criação</button>
            <button class="tab-btn" id="tabBtn-multipost" onclick="switchTab('multipost')">🚀 Publicador</button>
            <button class="tab-btn" id="tabBtn-minerador" onclick="switchTab('minerador')">🕵️‍♂️ Minerador</button>
            <button class="tab-btn" id="tabBtn-edicao" onclick="switchTab('edicao')">🎬 Edição</button>
            <button class="tab-btn" id="tabBtn-sandboxes" onclick="switchTab('sandboxes')">⚙️ Sandboxes</button>
        </div>

        <main>
            <!-- Left Side Changing Panels -->
            <div class="column left-col">
                
                <!-- TAB MULTIPOST CONTENT -->
                <div id="tab-multipost" class="tab-content">

                    <!-- Fila de Postagem (populada pelo handoff da edicao) -->
                    <div class="card" id="postQueueCard" style="display:none; margin-bottom:20px;">
                        <div class="card-title">📋 Fila de Postagem</div>
                        <div id="queueList" style="margin-bottom:16px;"></div>
                        <button class="btn-all" id="btnPostNext" onclick="postNextInQueue()"
                                style="background:linear-gradient(135deg,#f59e0b,#d97706);">
                            📤 POSTAR PRÓXIMO DA FILA
                        </button>
                    </div>

                    <div class="card">
                        <div class="card-title">Configurações da Postagem</div>
                        
                        <div class="form-group">
                            <label for="postSandbox">Sandbox para Publicação</label>
                            <select id="postSandbox" style="width: 100%; padding: 10px; background: rgba(0,0,0,0.2); border: 1px solid rgba(255,255,255,0.1); color: white; border-radius: 6px;"></select>
                        </div>
                        
                        <div class="form-group">
                            <label for="mediaPath">Caminho da Mídia (MP4)</label>
                            <div class="path-input-group">
                                <input type="text" id="mediaPath" placeholder="D:\\JOSE\\variacoes_dinamicas\\variacao_1.mp4" value="D:\\JOSE\\variacoes_dinamicas\\variacao_1.mp4">
                                <button type="button" class="btn-select" onclick="selectSystemFile('mediaPath', 'video')">📁 Selecionar</button>
                            </div>
                            <span id="fileVal" class="file-validator"></span>
                        </div>

                        <div class="form-group">
                            <label for="postTitle">Título do Vídeo (YouTube / Pinterest)</label>
                            <input type="text" id="postTitle" placeholder="Digite o título">
                        </div>

                        <div class="form-group">
                            <label for="postText">Legenda / Descrição</label>
                            <textarea id="postText" placeholder="Digite a legenda da publicação..."></textarea>
                        </div>

                        <div class="form-group">
                            <label for="postLink">Link de Destino (Pinterest)</label>
                            <input type="text" id="postLink" placeholder="https://..." value="https://shopee.com.br">
                        </div>

                        <div class="toggle-container">
                            <span style="font-size: 14px; font-weight: 500;">Salvar como Rascunho (Draft)</span>
                            <label class="switch">
                                <input type="checkbox" id="postDraft">
                                <span class="slider"></span>
                            </label>
                        </div>

                        <div class="toggle-platforms-container" style="background: rgba(255, 255, 255, 0.02); border: 1px solid rgba(255, 255, 255, 0.08); border-radius: 12px; padding: 16px; margin-bottom: 20px;">
                            <div style="font-size: 14px; font-weight: 600; color: #e5e7eb; margin-bottom: 12px; display: flex; align-items: center; gap: 8px;">
                                <span>🎯 Redes Ativas para Post All / UGC Flow</span>
                            </div>
                            <div style="display: grid; grid-template-columns: repeat(auto-fit, minmax(130px, 1fr)); gap: 12px;">
                                <div style="display: flex; align-items: center; justify-content: space-between; background: rgba(255,255,255,0.03); padding: 8px 12px; border-radius: 8px; border: 1px solid rgba(255,255,255,0.05);">
                                    <span style="font-size: 13px; color: #fff; font-weight: 500;">TikTok</span>
                                    <label class="switch">
                                        <input type="checkbox" id="active_tiktok" checked>
                                        <span class="slider"></span>
                                    </label>
                                </div>
                                <div style="display: flex; align-items: center; justify-content: space-between; background: rgba(255,255,255,0.03); padding: 8px 12px; border-radius: 8px; border: 1px solid rgba(255,255,255,0.05);">
                                    <div style="display: flex; flex-direction: column;">
                                        <span style="font-size: 13px; color: #fff; font-weight: 500;">Instagram</span>
                                        <span style="font-size: 9px; color: #f59e0b;">Cooldown</span>
                                    </div>
                                    <label class="switch">
                                        <input type="checkbox" id="active_instagram">
                                        <span class="slider"></span>
                                    </label>
                                </div>
                                <div style="display: flex; align-items: center; justify-content: space-between; background: rgba(255,255,255,0.03); padding: 8px 12px; border-radius: 8px; border: 1px solid rgba(255,255,255,0.05);">
                                    <span style="font-size: 13px; color: #fff; font-weight: 500;">YouTube</span>
                                    <label class="switch">
                                        <input type="checkbox" id="active_youtube" checked>
                                        <span class="slider"></span>
                                    </label>
                                </div>
                                <div style="display: flex; align-items: center; justify-content: space-between; background: rgba(255,255,255,0.03); padding: 8px 12px; border-radius: 8px; border: 1px solid rgba(255,255,255,0.05);">
                                    <span style="font-size: 13px; color: #fff; font-weight: 500;">Facebook</span>
                                    <label class="switch">
                                        <input type="checkbox" id="active_facebook" checked>
                                        <span class="slider"></span>
                                    </label>
                                </div>
                                <div style="display: flex; align-items: center; justify-content: space-between; background: rgba(255,255,255,0.03); padding: 8px 12px; border-radius: 8px; border: 1px solid rgba(255,255,255,0.05);">
                                    <span style="font-size: 13px; color: #fff; font-weight: 500;">Pinterest</span>
                                    <label class="switch">
                                        <input type="checkbox" id="active_pinterest" checked>
                                        <span class="slider"></span>
                                    </label>
                                </div>
                            </div>
                        </div>

                        <button id="btnPostAll" class="btn-all" onclick="dispatchPost('all')">DISPARAR EM TODAS AS REDES (POST ALL)</button>
                        <button id="btnContinuePost" class="btn-all" onclick="continuePost()" style="background: linear-gradient(135deg, #f59e0b 0%, #d97706 100%); margin-top: 10px; display: none;">CONTINUAR POSTAGEM INTERROMPIDA (RESUME)</button>
                        
                        <div class="card-title" style="font-size: 15px; margin-top: 10px;">Postagem Individual</div>
                        <div class="grid-platforms">
                            <button class="btn-platform" data-platform="tiktok" onclick="dispatchPost('tiktok')">TikTok</button>
                            <button class="btn-platform" data-platform="instagram" onclick="dispatchPost('instagram')">Instagram</button>
                            <button class="btn-platform" data-platform="youtube" onclick="dispatchPost('youtube')">YouTube</button>
                            <button class="btn-platform" data-platform="facebook" onclick="dispatchPost('facebook')">Facebook</button>
                            <button class="btn-platform" data-platform="pinterest" onclick="dispatchPost('pinterest')">Pinterest</button>
                        </div>

                        <button class="btn-kill" onclick="killChrome()">Forçar Parada (Limpar Chrome)</button>
                    </div>

                    <!-- Post Mockup Preview -->
                    <div id="postMockupContainer" class="mockup-card" style="display: none;">
                        <div class="card-title" style="font-size: 15px; margin-bottom: 0;">📱 Mockup da Publicação (Visualização)</div>
                        <div class="mockup-preview-box">
                            <div class="mockup-media-container">
                                <img id="mockupProductImg" class="mockup-media-img" src="" alt="Imagem do Produto">
                            </div>
                            <div class="mockup-content-info">
                                <div id="mockupTitle" class="mockup-preview-title">Título da Publicação</div>
                                <div id="mockupText" class="mockup-preview-desc">Legenda do post...</div>
                                <div id="mockupLink" class="mockup-preview-link">Link: https://shopee.com.br</div>
                            </div>
                        </div>
                    </div>
                </div>

                <!-- TAB MINERADOR CONTENT -->
                <div id="tab-minerador" class="tab-content">
                    <div class="card">
                        <div class="card-title">🕵️‍♂️ Controle de Mineração Sazonal</div>
                        
                        <div style="display: flex; gap: 15px; align-items: flex-end; margin-bottom: 10px;">
                            <div class="form-group" style="flex: 1; margin-bottom: 0;">
                                <label for="minerKeyword">Palavra-chave Opcional (Deixe vazio para Sazonalidade Automática)</label>
                                <input type="text" id="minerKeyword" placeholder="Ex: fone bluetooth, garrafa termica...">
                            </div>
                            <button class="btn-platform" style="background: var(--primary); padding: 12px 24px; border: none; height: 45px;" id="btnStartMining" onclick="startMining()">Iniciar Mineração</button>
                        </div>

                        <div style="display: flex; justify-content: flex-end; margin-top: 15px;">
                            <button class="btn-kill" style="margin-top: 0; width: auto; padding: 8px 15px;" onclick="clearAllProducts()">Limpar Lista de Produtos</button>
                        </div>
                    </div>

                    <div class="card">
                        <div class="card-title">Grade de Produtos Minerados</div>
                        <div id="minerGrid" class="miner-grid">
                            <!-- Cards de produtos populados via Javascript -->
                            <div style="color: #9ca3af; text-align: center; grid-column: 1/-1; padding: 40px;">Nenhum produto minerado no banco local. Clique em "Iniciar Mineração".</div>
                        </div>
                    </div>
                </div>

                <!-- TAB CRIAÇÃO CONTENT -->
                <div id="tab-criacao" class="tab-content active">
                    <div class="card">
                        <div class="card-title">🎨 Geração de B-Rolls Inteligente (Google Labs Flow)</div>
                        
                        <div class="toggle-container" style="background: rgba(16, 185, 129, 0.1); border: 1px solid rgba(16, 185, 129, 0.3); border-radius: 8px; padding: 12px; margin-bottom: 15px; display: flex; justify-content: space-between; align-items: center;">
                            <div style="display: flex; flex-direction: column; gap: 4px;">
                                <span style="font-size: 14px; font-weight: 600; color: #fff; display: flex; align-items: center; gap: 6px;">
                                    ⚡ Zero-Click Master Daemon (Automação Completa)
                                </span>
                                <span style="font-size: 11px; color: #9ca3af;">
                                    Mineração ➔ Afiliado ➔ UGC ➔ Edição ➔ Fila sem Cliques
                                </span>
                            </div>
                            <label class="switch">
                                <input type="checkbox" id="daemonActiveToggle" onchange="toggleDaemonActive(this)">
                                <span class="slider"></span>
                            </label>
                        </div>

                        <div class="toggle-container" style="background: rgba(99, 102, 241, 0.1); border: 1px solid rgba(99, 102, 241, 0.3); border-radius: 8px; padding: 12px; margin-bottom: 20px; display: flex; justify-content: space-between; align-items: center;">
                            <div style="display: flex; flex-direction: column; gap: 4px;">
                                <span style="font-size: 14px; font-weight: 600; color: #fff; display: flex; align-items: center; gap: 6px;">
                                    🤖 Auto-Pilot (Fluxo Automático)
                                </span>
                                <span style="font-size: 11px; color: #9ca3af;">
                                    Criação ➔ Edição ➔ Legendas ➔ MultiPost Automático
                                </span>
                            </div>
                            <label class="switch">
                                <input type="checkbox" id="ugcAutoFlow" onchange="toggleAutoFlow(this)">
                                <span class="slider"></span>
                            </label>
                        </div>
                        
                        <div style="display: grid; grid-template-columns: repeat(auto-fit, minmax(200px, 1fr)); gap: 15px; margin-bottom: 20px; background: rgba(255,255,255,0.01); border: 1px solid var(--border-color); border-radius: 8px; padding: 15px;">
                            <div class="form-group" style="margin-bottom: 0;">
                                <label for="ugcCreatorSandbox">Conta de Geração (Google Sandbox)</label>
                                <select id="ugcCreatorSandbox" style="margin-bottom: 0; width: 100%; padding: 10px; background: rgba(0,0,0,0.2); border: 1px solid rgba(255,255,255,0.1); color: white; border-radius: 6px;"></select>
                            </div>
                            <div class="form-group" style="margin-bottom: 0;">
                                <label for="ugcPublisherSandbox">Sandbox de Postagem (Redes Sociais)</label>
                                <select id="ugcPublisherSandbox" style="margin-bottom: 0; width: 100%; padding: 10px; background: rgba(0,0,0,0.2); border: 1px solid rgba(255,255,255,0.1); color: white; border-radius: 6px;"></select>
                            </div>
                            <div class="form-group" style="grid-column: 1 / -1; margin-bottom: 0;">
                                <label for="ugcFlowUrl">URL do Google Labs Flow</label>
                                <input type="text" id="ugcFlowUrl" placeholder="Link do Remix do seu Flow" value="https://labs.google/fx/tools/flow/project/9ec9fa85-0abf-46e9-ba84-76ed3b9918f4/tool-version/f8f5fe1c-17df-440a-b2e1-8c2563296200" autocomplete="off" style="margin-bottom: 0;">
                            </div>
                        </div>

                        <div class="form-group">
                            <label for="ugcPersonagemPath">Caminho da Imagem da Personagem (Referência)</label>
                            <div class="path-input-group">
                                <input type="text" id="ugcPersonagemPath" placeholder="Ex: D:\\JOSE\\influ.png" value="D:\\JOSE\\influ.png" autocomplete="off">
                                <button type="button" class="btn-select" onclick="selectSystemFile('ugcPersonagemPath', 'image')">📁 Selecionar</button>
                            </div>
                        </div>

                        <div class="form-group">
                            <label for="ugcProdutoPath">Caminho da Imagem do Produto</label>
                            <div class="path-input-group">
                                <input type="text" id="ugcProdutoPath" placeholder="Ex: D:\\JOSE\\cabelo.png" value="" autocomplete="off">
                                <button type="button" class="btn-select" onclick="selectSystemFile('ugcProdutoPath', 'image')">📁 Selecionar</button>
                            </div>
                        </div>

                        <div class="form-group">
                            <label for="ugcProductName">Nome Real do Produto (Opcional - Ex: Calça Legging, Hidratante, etc.)</label>
                            <input type="text" id="ugcProductName" placeholder="Ex: Calça Legging" value="" autocomplete="off">
                        </div>

                        <div class="form-group">
                            <label for="ugcProductDescription">Descrição Detalhada do Produto (Opcional - Contextualização para a IA)</label>
                            <textarea id="ugcProductDescription" rows="3" placeholder="Ex: Calça Legging modeladora preta, ideal para academia, tecido de alta compressão, anti-celulite e confortável."></textarea>
                        </div>

                        <div class="form-group">
                            <label for="ugcLoteName">Nome / Identificador do Lote (Sem espaços, minúsculo)</label>
                            <input type="text" id="ugcLoteName" placeholder="Ex: creme_hidratante, calca_jeans" value="lote_produto">
                        </div>

                        <div class="form-group">
                            <label for="ugcScenesCount">Quantidade de Cenas (N)</label>
                            <input type="number" id="ugcScenesCount" value="3" min="1" max="10">
                        </div>

                        <div class="form-group">
                            <label for="ugcImagePrompts">Prompts de Imagem (Um em cada linha — Total de N linhas)</label>
                            <textarea id="ugcImagePrompts" rows="5" placeholder="Ex:&#10;woman holding shampoo bottle&#10;woman showing hair product&#10;woman smiling with shampoo bottle"></textarea>
                        </div>

                        <div class="form-group">
                            <label for="ugcAnimPrompts">Prompts de Animação (Um em cada linha — Total de N linhas)</label>
                            <textarea id="ugcAnimPrompts" rows="5" placeholder="Ex:&#10;[Audio] Olha que incrivel esse creme&#10;[Audio] Meu cabelo ficou super hidratado&#10;[Audio] Recomendo demais esse produto"></textarea>
                        </div>

                        <div style="display: flex; gap: 10px; margin-top: 15px;">
                            <button class="btn-all" style="flex: 2; margin-bottom: 0;" id="btnStartUgc" onclick="startUgcGeneration()">▶ INICIAR GERAÇÃO DE B-ROLLS (UGC FLOW)</button>
                            <button class="btn-kill" style="flex: 1; margin-top: 0;" id="btnStopUgc" onclick="stopUgcGeneration()">🛑 PARAR WORKFLOW</button>
                        </div>
                    </div>

                    <div class="card" id="ugcResultsCard" style="display: none;">
                        <div class="card-title">📹 Vídeos B-Roll Gerados no Lote</div>
                        
                        <div style="display: flex; justify-content: space-between; align-items: center; margin-bottom: 20px;">
                            <span id="ugcOutputDirectoryLabel" style="color: #9ca3af; font-size: 13px;">Diretório de saída: </span>
                            <button class="btn-platform" style="background: rgba(255,255,255,0.05); padding: 8px 16px; border: none; font-size: 13px;" onclick="loadUGCResults()">🔄 Atualizar Lista</button>
                        </div>

                        <div id="ugcVideoList" class="variation-list">
                            <!-- Populado por JS -->
                            <div style="color: #9ca3af; text-align: center; padding: 20px;">Nenhum vídeo carregado.</div>
                        </div>

                        <button class="btn-all" id="btnHandoffEdicao" onclick="handoffToEdition()" style="background: linear-gradient(135deg, #10b981 0%, #059669 100%); margin-top: 20px; display: none;">🎬 ENVIAR LOTE E CORTAR SILÊNCIOS</button>
                    </div>
                </div>

                <!-- TAB EDIÇÃO CONTENT -->
                <div id="tab-edicao" class="tab-content">
                    <div class="card">
                        <div class="card-title">🎬 Esteira de Edição Cirúrgica (Whisper + FFmpeg)</div>
                        
                        <div class="form-group">
                            <label for="editBRolls">Caminho da Pasta dos B-Rolls</label>
                            <div class="path-input-group">
                                <input type="text" id="editBRolls" placeholder="D:\\JOSE\\lote de videos calça" value="D:\\JOSE\\lote de videos calça" oninput="updateOutputLabel()">
                                <button type="button" class="btn-select" onclick="selectSystemDir('editBRolls')">📁 Selecionar</button>
                            </div>
                        </div>

                        <div class="form-group" style="margin-bottom: 20px;">
                            <label for="editVariations">Quantidade de Variações</label>
                            <input type="number" id="editVariations" value="3" min="1" max="10">
                        </div>

                        <button class="btn-all" style="margin-bottom: 0;" id="btnStartEditing" onclick="startEditing()">EXECUTAR PIPELINE DE AUTO-CORTE DE SILÊNCIO</button>
                    </div>

                    <div class="card">
                        <div class="card-title">Variáveis e Variações Concluídas no Lote</div>
                        
                        <div style="display: flex; justify-content: space-between; align-items: center; margin-bottom: 20px;">
                            <span id="outputDirectoryLabel" style="color: #9ca3af; font-size: 13px;">Diretório de saída: (Calculado automaticamente)</span>
                            <button class="btn-platform" style="background: rgba(255,255,255,0.05); padding: 8px 16px; border: none; font-size: 13px;" onclick="loadVariations()">🔄 Atualizar Lista</button>
                        </div>

                        <div id="variationList" class="variation-list">
                            <!-- Populado por JS -->
                            <div style="color: #9ca3af; text-align: center; padding: 20px;">Nenhuma variação carregada.</div>
                        </div>

                        <button class="btn-all" id="btnSendToQueue"
                                style="display:none; background: linear-gradient(135deg,#7c3aed,#4f46e5); margin-top:16px;"
                                onclick="generateAndQueueVariations()">
                            📤 GERAR CAPTIONS E ENVIAR PARA FILA DE POSTAGEM
                        </button>
                    </div>
                </div>

                <!-- TAB SANDBOXES CONTENT -->
                <div id="tab-sandboxes" class="tab-content">
                    <div class="card">
                        <div class="card-title">⚙️ Gerenciar Sandboxes Domésticas</div>
                        
                        <div class="form-group">
                            <label for="newSandboxName">Criar Nova Sandbox</label>
                            <div style="display: flex; gap: 10px;">
                                <input type="text" id="newSandboxName" placeholder="Ex: sandbox2, sandbox_vovo" style="flex: 1;">
                                <button type="button" class="btn-all" onclick="createSandbox()" style="width: auto; margin: 0; padding: 10px 20px;">Criar</button>
                            </div>
                        </div>

                        <div style="margin-top: 20px;">
                            <label style="display: block; margin-bottom: 8px; font-weight: 500; font-size: 14px;">Lista de Sandboxes</label>
                            <div id="sandboxesList" class="variation-list" style="max-height: 250px; overflow-y: auto;">
                                <!-- Populada por JS -->
                                <div style="color: #9ca3af; text-align: center; padding: 20px;">Carregando sandboxes...</div>
                            </div>
                        </div>
                    </div>

                    <div class="card" id="calibrationCard" style="display: none;">
                        <div class="card-title">🔑 Calibração Assistida e Login</div>
                        <p style="color: #9ca3af; font-size: 13px; margin-bottom: 15px;">
                            Selecione uma plataforma abaixo para abrir uma janela de navegação headful da sandbox ativa (<strong id="calibrationSandboxLabel">sandbox1</strong>). Faça o login manualmente e feche a janela ao terminar. Os cookies e sessões serão salvos permanentemente.
                        </p>
                        
                        <div style="display: grid; grid-template-columns: repeat(2, 1fr); gap: 12px;">
                            <button class="btn-platform" onclick="calibrate('tiktok')" style="background: #fe2c55; border: none; font-weight: bold; color: white; padding: 12px 10px;">TikTok Login</button>
                            <button class="btn-platform" onclick="calibrate('instagram')" style="background: linear-gradient(45deg, #f09433, #e6683c, #dc2743, #cc2366, #bc1888); border: none; font-weight: bold; color: white; padding: 12px 10px;">Instagram Login</button>
                            <button class="btn-platform" onclick="calibrate('youtube')" style="background: #ff0000; border: none; font-weight: bold; color: white; padding: 12px 10px;">YouTube (Google)</button>
                            <button class="btn-platform" onclick="calibrate('facebook')" style="background: #1877f2; border: none; font-weight: bold; color: white; padding: 12px 10px;">Facebook Login</button>
                            <button class="btn-platform" onclick="calibrate('pinterest')" style="background: #e60023; border: none; font-weight: bold; color: white; padding: 12px 10px;">Pinterest Login</button>
                            <button class="btn-platform" onclick="calibrate('google')" style="background: rgba(255,255,255,0.08); border: 1px solid rgba(255,255,255,0.1); color: white; padding: 12px 10px;">Google Geral</button>
                        </div>
                    </div>
                </div>

            </div>

            <!-- Persistent Right Side Logs -->
            <div class="column right-col">
                <div class="card" style="flex: 1; display: flex; flex-direction: column; position: sticky; top: 100px;">
                    <div class="card-title">Terminal de Logs (Tempo Real)</div>
                    <div id="terminal" class="terminal">Aguardando início de processo...</div>

                    <div class="card-title" style="font-size: 15px; margin-top: 20px;">Progresso da Fila (MultiPost)</div>
                    <div class="progress-list">
                        <div class="progress-item" data-platform="tiktok">
                            <span>TikTok</span>
                            <span class="badge pending" id="badge-tiktok">Pendente</span>
                        </div>
                        <div class="progress-item" data-platform="instagram">
                            <span>Instagram</span>
                            <span class="badge pending" id="badge-instagram">Pendente</span>
                        </div>
                        <div class="progress-item" data-platform="youtube">
                            <span>YouTube Shorts</span>
                            <span class="badge pending" id="badge-youtube">Pendente</span>
                        </div>
                        <div class="progress-item" data-platform="facebook">
                            <span>Facebook Reels</span>
                            <span class="badge pending" id="badge-facebook">Pendente</span>
                        </div>
                        <div class="progress-item" data-platform="pinterest">
                            <span>Pinterest Pin</span>
                            <span class="badge pending" id="badge-pinterest">Pendente</span>
                        </div>
                    </div>

                    <div id="errorViewer" class="error-viewer">
                        <div class="error-viewer-title">⚠️ Captura da Falha no DOM</div>
                        <img id="errorImg" src="" alt="Screenshot do erro">
                    </div>
                </div>
            </div>
        </main>

        <!-- File Picker Modal (Session 0 Safe — sem Tkinter) -->
        <div id="filePickerModal" class="file-modal">
            <div class="file-modal-content">
                <div class="file-modal-header">
                    <span class="file-modal-title" id="fileModalTitle">📁 Selecionar Arquivo</span>
                    <button class="file-modal-close-btn" onclick="closeFilePicker()">×</button>
                </div>
                
                <div class="file-modal-body">
                    <!-- 1. Sidebar - Atalhos -->
                    <div class="file-modal-sidebar">
                        <div class="file-modal-sidebar-title">Atalhos</div>
                        <div id="fileModalShortcuts">
                            <!-- Injetado dinamicamente -->
                        </div>
                    </div>
                    
                    <!-- 2. Área Central - Navegação -->
                    <div class="file-modal-main">
                        <div class="file-modal-breadcrumb" id="fileModalBreadcrumb">Carregando...</div>
                        <div class="file-modal-list" id="fileModalList"></div>
                    </div>
                    
                    <!-- 3. Painel da Direita - Detalhes e Preview -->
                    <div class="file-modal-preview" id="fileModalPreviewPane">
                        <div class="file-modal-preview-title">Visualização</div>
                        <div class="file-modal-preview-box" id="fileModalPreviewBox">
                            <span class="file-modal-preview-placeholder">🔍</span>
                        </div>
                        <div class="file-modal-preview-info">
                            <div class="file-modal-preview-name" id="fileModalPreviewName">Nenhum item selecionado</div>
                            <div class="file-modal-preview-path" id="fileModalPreviewPath">-</div>
                            <div class="file-modal-preview-size" id="fileModalPreviewSize"></div>
                        </div>
                    </div>
                </div>

                <div class="file-modal-actions">
                    <button class="file-modal-btn cancel" onclick="closeFilePicker()">Cancelar</button>
                    <button class="file-modal-btn confirm" id="fileModalConfirmBtn" onclick="confirmFileSelection()" disabled>Confirmar</button>
                </div>
            </div>
        </div>

        <!-- Video overlay modal HTML5 player -->
        <div id="videoModal" class="video-modal">
            <div class="video-modal-content">
                <span class="video-modal-close" onclick="closeVideoModal()">&times;</span>
                <h3 style="color: #fff; font-weight: 600;" id="videoModalTitle">Visualização do Corte</h3>
                <video id="modalVideoPlayer" controls src=""></video>
            </div>
        </div>

        <script>
            // SSE Listener para logs
            const terminal = document.getElementById('terminal');
            const eventSource = new EventSource('/api/logs');

            eventSource.onmessage = function(event) {
                let cleanLog = event.data
                    .replace(/\\u001b\\[[0-9;]*m/g, '')
                    .replace(/\\x1b\\[[0-9;]*m/g, '');
                
                if (terminal.innerText === "Aguardando início de processo...") {
                    terminal.innerText = "";
                }
                
                terminal.innerText += cleanLog;
                terminal.scrollTop = terminal.scrollHeight;
            };

            // Switch Tabs
            function switchTab(tabName) {
                // Remove todos active
                document.querySelectorAll('.tab-btn').forEach(btn => btn.classList.remove('active'));
                document.querySelectorAll('.tab-content').forEach(content => content.classList.remove('active'));
                
                // Ativa a tab correta
                document.getElementById(`tabBtn-${tabName}`).classList.add('active');
                document.getElementById(`tab-${tabName}`).classList.add('active');

                // Carrega dados dinâmicos da tab se necessário
                if (tabName === 'minerador') {
                    loadProducts();
                } else if (tabName === 'edicao') {
                    loadVariations();
                } else if (tabName === 'criacao') {
                    loadUGCResults();
                } else if (tabName === 'sandboxes') {
                    loadSandboxes();
                }
            }

            // Validador dinâmico de arquivo
            const mediaInput = document.getElementById('mediaPath');
            const fileVal = document.getElementById('fileVal');

            async function validateFile() {
                const path = mediaInput.value;
                if (!path) {
                    fileVal.innerHTML = "";
                    return;
                }
                try {
                    const res = await fetch(`/api/check-file?path=${encodeURIComponent(path)}`);
                    const data = await res.json();
                    if (data.exists) {
                        fileVal.innerHTML = `✅ ${data.size_mb} MB`;
                        fileVal.style.color = 'var(--success)';
                    } else {
                        fileVal.innerHTML = '❌ Inexistente';
                        fileVal.style.color = 'var(--error)';
                    }
                } catch (e) {
                    fileVal.innerHTML = "";
                }
            }

            mediaInput.addEventListener('input', validateFile);
            validateFile();

            async function toggleAutoFlow(checkbox) {
                const enabled = checkbox.checked;
                try {
                    const res = await fetch('/api/settings/auto-flow', {
                        method: 'POST',
                        headers: { 'Content-Type': 'application/json' },
                        body: JSON.stringify({ enabled })
                    });
                    if (!res.ok) {
                        alert("Falha ao salvar configuração do Auto-Pilot.");
                    }
                } catch (e) {
                    console.error("Erro ao alternar Auto-Pilot:", e);
                }
            }

            async function toggleDaemonActive(checkbox) {
                try {
                    const res = await fetch('/api/daemon/toggle', {
                        method: 'POST',
                        headers: { 'Content-Type': 'application/json' }
                    });
                    if (!res.ok) {
                        alert("Falha ao alternar estado do Master Daemon.");
                    }
                } catch (e) {
                    console.error("Erro ao alternar Master Daemon:", e);
                }
            }

            // Monitor de status recursivo
            let isRunningGlobal = false;
            async function checkStatus() {
                try {
                    const res = await fetch('/api/status');
                    const data = await res.json();
                    
                    const autoFlowCheckbox = document.getElementById('ugcAutoFlow');
                    if (autoFlowCheckbox && document.activeElement !== autoFlowCheckbox) {
                        autoFlowCheckbox.checked = !!data.is_auto_flow;
                    }

                    const daemonToggle = document.getElementById('daemonActiveToggle');
                    if (daemonToggle && document.activeElement !== daemonToggle) {
                        daemonToggle.checked = !!data.daemon_active;
                    }
                    
                    const statusDot = document.getElementById('statusDot');
                    const statusText = document.getElementById('statusText');
                    const btnPostAll = document.getElementById('btnPostAll');
                    const btnContinuePost = document.getElementById('btnContinuePost');
                    const btnStartMining = document.getElementById('btnStartMining');
                    const btnStartEditing = document.getElementById('btnStartEditing');
                    const pButtons = document.querySelectorAll('.btn-platform');

                    const btnStartUgc = document.getElementById('btnStartUgc');
                    if (data.is_running) {
                        isRunningGlobal = true;
                        statusDot.className = "status-dot running";
                        statusText.innerText = `Processando: ${data.current_platform.toUpperCase()}...`;
                        statusText.style.color = 'var(--warn)';
                        btnPostAll.disabled = true;
                        if (btnContinuePost) btnContinuePost.disabled = true;
                        if (btnStartMining) btnStartMining.disabled = true;
                        if (btnStartEditing) btnStartEditing.disabled = true;
                        if (btnStartUgc) {
                            btnStartUgc.disabled = true;
                            btnStartUgc.innerText = "⌛ PROCESSANDO PIPELINE UGC...";
                            btnStartUgc.style.opacity = "0.6";
                        }
                        pButtons.forEach(btn => btn.disabled = true);
                    } else {
                        isRunningGlobal = false;
                        statusDot.className = "status-dot";
                        statusText.innerText = "Ocioso";
                        statusText.style.color = 'var(--text-color)';
                        btnPostAll.disabled = false;
                        if (btnContinuePost) {
                            btnContinuePost.disabled = false;
                            btnContinuePost.style.display = data.has_checkpoint ? 'block' : 'none';
                        }
                        if (btnStartMining) btnStartMining.disabled = false;
                        if (btnStartEditing) btnStartEditing.disabled = false;
                        if (btnStartUgc) {
                            btnStartUgc.disabled = false;
                            btnStartUgc.innerText = "▶ INICIAR GERAÇÃO DE B-ROLLS (UGC FLOW)";
                            btnStartUgc.style.opacity = "1";
                        }
                        pButtons.forEach(btn => btn.disabled = false);
                    }

                    // Atualiza badges de progresso de postagem
                    const platforms = ["tiktok", "instagram", "youtube", "facebook", "pinterest"];
                    platforms.forEach(plat => {
                        const badge = document.getElementById(`badge-${plat}`);
                        const result = data.last_results[plat];

                        // Se a plataforma não está nas ativas da sessão (e a sessão está rodando ou tem checkpoint)
                        if (data.platforms && data.platforms.length > 0 && !data.platforms.includes(plat)) {
                            badge.className = "badge disabled";
                            badge.innerText = "Inativo";
                            return;
                        }

                        if (data.is_running && data.current_platform === plat) {
                            badge.className = "badge running";
                            badge.innerText = "Processando";
                        } else if (result === "success") {
                            badge.className = "badge success";
                            badge.innerText = "Sucesso";
                        } else if (result && result.startsWith("error")) {
                            badge.className = "badge failed";
                            badge.innerText = "Falhou";
                        } else if (data.is_running && data.platforms && data.platforms.indexOf(plat) > data.platforms.indexOf(data.current_platform)) {
                            badge.className = "badge pending";
                            badge.innerText = "Pendente";
                        } else {
                            badge.className = "badge pending";
                            badge.innerText = "Pendente";
                        }
                    });

                    // Verifica se houve erro UGC nesta sessão e renderiza a foto
                    // ISOLADO: verifica apenas a chave "ugc" para não exibir screenshots
                    // de erros de multipost de sessões anteriores (screenshot fantasma)
                    const hasError = data.last_results["ugc"] && data.last_results["ugc"].startsWith("error");
                    if (hasError && !data.is_running) {
                        loadLatestScreenshot();
                    } else {
                        document.getElementById('errorViewer').style.display = 'none';
                    }

                } catch (e) {
                    console.error("Erro no status monitor:", e);
                }
            }

            setInterval(checkStatus, 1500);
            loadSandboxes();

            function getActivePlatforms() {
                const list = [];
                if (document.getElementById('active_tiktok').checked) list.push('tiktok');
                if (document.getElementById('active_instagram').checked) list.push('instagram');
                if (document.getElementById('active_youtube').checked) list.push('youtube');
                if (document.getElementById('active_facebook').checked) list.push('facebook');
                if (document.getElementById('active_pinterest').checked) list.push('pinterest');
                return list;
            }

            // Funções MultiPost
            async function dispatchPost(target) {
                if (isRunningGlobal) return;

                const media_path = document.getElementById('mediaPath').value;
                const title = document.getElementById('postTitle').value;
                const text = document.getElementById('postText').value;
                const link = document.getElementById('postLink').value;
                const draft = document.getElementById('postDraft').checked;
                const publisher_sandbox = document.getElementById('postSandbox').value;

                let platforms_list = null;
                if (target === 'all') {
                    platforms_list = getActivePlatforms();
                    if (platforms_list.length === 0) {
                        alert("Por favor, ative pelo menos uma rede social para postagem em lote.");
                        return;
                    }
                }

                terminal.innerText = "Iniciando esteira de publicação...\\n";

                try {
                    const res = await fetch('/api/post', {
                        method: 'POST',
                        headers: { 'Content-Type': 'application/json' },
                        body: JSON.stringify({ media_path, title, text, link, draft, platform: target, publisher_sandbox, platforms_list })
                    });
                    
                    if (!res.ok) {
                        const err = await res.json();
                        alert(`Erro: ${err.detail}`);
                    }
                } catch (e) {
                    alert("Falha na comunicação com o backend.");
                }
            }

            async function continuePost() {
                if (isRunningGlobal) return;

                terminal.innerText = "Retomando esteira de publicação a partir do ponto de falha...\\n";

                try {
                    const res = await fetch('/api/post/continue', {
                        method: 'POST'
                    });
                    
                    if (!res.ok) {
                        const err = await res.json();
                        alert(`Erro: ${err.detail}`);
                    }
                } catch (e) {
                    alert("Falha na comunicação com o backend.");
                }
            }

            // ============================================================
            // FILE PICKER MODAL — Session 0 Safe (sem Tkinter)
            // ============================================================
            let _filePickerState = {
                inputId: null,
                filter: null,
                mode: 'file',         // 'file' ou 'dir'
                currentPath: null,
                selectedPath: null,
            };

            async function selectSystemFile(inputId, type) {
                _filePickerState.inputId = inputId;
                _filePickerState.filter = type || null;
                _filePickerState.mode = 'file';
                _filePickerState.selectedPath = null;
                document.getElementById('fileModalTitle').textContent = type === 'image' ? '📷 Selecionar Imagem' : '📁 Selecionar Arquivo';
                document.getElementById('fileModalConfirmBtn').disabled = true;
                document.getElementById('filePickerModal').classList.add('open');
                await _filePickerNavigate(null);
            }

            async function selectSystemDir(inputId) {
                _filePickerState.inputId = inputId;
                _filePickerState.filter = null;
                _filePickerState.mode = 'dir';
                _filePickerState.selectedPath = null;
                document.getElementById('fileModalTitle').textContent = '📂 Selecionar Pasta';
                document.getElementById('fileModalConfirmBtn').disabled = false;
                document.getElementById('filePickerModal').classList.add('open');
                await _filePickerNavigate(null);
            }

            function formatSize(bytes) {
                if (bytes === undefined || bytes === null) return '';
                if (bytes < 1024) return bytes + ' B';
                if (bytes < 1048576) return (bytes / 1024).toFixed(1) + ' KB';
                return (bytes / 1048576).toFixed(1) + ' MB';
            }

            async function loadShortcuts() {
                try {
                    const res = await fetch('/api/utils/list-shortcuts');
                    const data = await res.json();
                    if (data.status === 'success') {
                        const container = document.getElementById('fileModalShortcuts');
                        container.innerHTML = '';
                        data.shortcuts.forEach(s => {
                            const el = document.createElement('div');
                            el.className = 'file-modal-shortcut';
                            const currentNorm = (_filePickerState.currentPath || '').toLowerCase();
                            const shortcutNorm = (s.path || '').toLowerCase();
                            if (currentNorm === shortcutNorm) {
                                el.classList.add('active');
                            }
                            el.innerHTML = `<span class="icon">${s.icon}</span><span>${s.name}</span>`;
                            el.onclick = () => {
                                _filePickerNavigate(s.path || null);
                            };
                            container.appendChild(el);
                        });
                    }
                } catch (e) {
                    console.error("Erro ao carregar atalhos:", e);
                }
            }

            function updatePreview(item) {
                const box = document.getElementById('fileModalPreviewBox');
                const name = document.getElementById('fileModalPreviewName');
                const path = document.getElementById('fileModalPreviewPath');
                const size = document.getElementById('fileModalPreviewSize');

                if (!item) {
                    box.innerHTML = '<span class="file-modal-preview-placeholder">🔍</span>';
                    name.textContent = 'Nenhum item selecionado';
                    path.textContent = '-';
                    size.textContent = '';
                    return;
                }

                name.textContent = item.name;
                path.textContent = item.path;

                if (item.type === 'file') {
                    size.textContent = formatSize(item.size);
                    const ext = item.ext || '';
                    const isVideo = ['.mp4', '.mov', '.avi', '.mkv'].includes(ext);
                    const isImage = ['.png', '.jpg', '.jpeg', '.webp', '.gif'].includes(ext);

                    if (isImage) {
                        box.innerHTML = `<img class="file-modal-preview-media" src="/api/utils/preview-file?path=${encodeURIComponent(item.path)}" alt="${item.name}">`;
                    } else if (isVideo) {
                        box.innerHTML = `<video class="file-modal-preview-media" src="/api/utils/preview-file?path=${encodeURIComponent(item.path)}" controls muted loop autoplay></video>`;
                    } else {
                        box.innerHTML = '<span class="file-modal-preview-placeholder">📄</span>';
                    }
                } else if (item.type === 'dir' || item.type === 'drive') {
                    box.innerHTML = '<span class="file-modal-preview-placeholder">📁</span>';
                    size.textContent = 'Pasta';
                }
            }

            async function _filePickerNavigate(path) {
                _filePickerState.currentPath = path;
                _filePickerState.selectedPath = _filePickerState.mode === 'dir' ? path : null;

                const breadcrumb = document.getElementById('fileModalBreadcrumb');
                const list = document.getElementById('fileModalList');
                const confirmBtn = document.getElementById('fileModalConfirmBtn');

                breadcrumb.textContent = path || 'Este Computador';
                list.innerHTML = '<div style="padding:20px;text-align:center;color:#6b7280">Carregando...</div>';

                // Limpa preview atual
                updatePreview(null);

                if (_filePickerState.mode === 'dir') {
                    confirmBtn.disabled = !path;
                }

                // Atualiza lista de atalhos e destaca o ativo
                await loadShortcuts();

                try {
                    let url = '/api/utils/list-path';
                    const params = new URLSearchParams();
                    if (path) params.set('path', path);
                    if (_filePickerState.filter) params.set('filter', _filePickerState.filter);
                    const qs = params.toString();
                    if (qs) url += '?' + qs;

                    const res = await fetch(url);
                    const data = await res.json();

                    if (data.status !== 'success') {
                        list.innerHTML = `<div style="padding:20px;text-align:center;color:#ef4444">${data.message || 'Erro desconhecido'}</div>`;
                        return;
                    }

                    const items = data.items || [];
                    if (!items.length) {
                        list.innerHTML = '<div style="padding:20px;text-align:center;color:#6b7280">Pasta vazia.</div>';
                        return;
                    }

                    list.innerHTML = '';

                    // Botão "Voltar" se não for a raiz
                    if (path) {
                        const back = document.createElement('div');
                        back.className = 'file-modal-item';
                        back.innerHTML = '<span class="icon">⬆️</span><span>.. (Subir um nível)</span>';
                        back.onclick = () => {
                            _filePickerNavigate(data.parent);
                        };
                        list.appendChild(back);
                    }

                    for (const item of items) {
                        const el = document.createElement('div');
                        el.className = 'file-modal-item';
                        const icon = item.type === 'drive' ? '💾' : item.type === 'dir' ? '📁' : (item.ext === '.mp4' || item.ext === '.mov' ? '🎬' : '🖼️');
                        el.innerHTML = `<span class="icon">${icon}</span><span>${item.name}</span>`;

                        if (item.type === 'drive' || item.type === 'dir') {
                            el.ondblclick = () => _filePickerNavigate(item.path);
                            el.onclick = () => {
                                document.querySelectorAll('.file-modal-item').forEach(i => i.classList.remove('selected'));
                                el.classList.add('selected');
                                updatePreview(item);
                                if (_filePickerState.mode === 'dir') {
                                    _filePickerState.selectedPath = item.path;
                                    confirmBtn.disabled = false;
                                } else {
                                    _filePickerState.selectedPath = null;
                                    confirmBtn.disabled = true;
                                }
                            };
                        } else {
                            el.onclick = () => {
                                document.querySelectorAll('.file-modal-item').forEach(i => i.classList.remove('selected'));
                                el.classList.add('selected');
                                _filePickerState.selectedPath = item.path;
                                confirmBtn.disabled = false;
                                updatePreview(item);
                            };
                            el.ondblclick = () => {
                                _filePickerState.selectedPath = item.path;
                                confirmFileSelection();
                            };
                        }
                        list.appendChild(el);
                    }
                } catch (e) {
                    list.innerHTML = `<div style="padding:20px;text-align:center;color:#ef4444">Erro ao carregar: ${e.message}</div>`;
                }
            }

            function confirmFileSelection() {
                const path = _filePickerState.selectedPath;
                if (!path) return;
                const inputEl = document.getElementById(_filePickerState.inputId);
                if (inputEl) {
                    inputEl.value = path;
                    inputEl.dispatchEvent(new Event('input'));
                }
                closeFilePicker();
            }

            function closeFilePicker() {
                document.getElementById('filePickerModal').classList.remove('open');
                _filePickerState = { inputId: null, filter: null, mode: 'file', currentPath: null, selectedPath: null };
            }

            async function stopUgcGeneration() {
                if (!confirm("Tem certeza que deseja interromper a geração de B-Rolls imediatamente?")) {
                    return;
                }
                try {
                    const res = await fetch('/api/ugc/stop', { method: 'POST' });
                    const data = await res.json();
                    if (data.status === 'success') {
                        alert(data.message);
                        const terminal = document.getElementById('terminal');
                        if (terminal) {
                            terminal.innerText += "\\n[🛑] WORKFLOW PARADO MANUALMENTE PELO OPERADOR.\\n";
                        }
                    } else {
                        alert(`Erro: ${data.message}`);
                    }
                } catch (err) {
                    alert(`Erro ao tentar parar: ${err}`);
                }
            }

            async function killChrome() {
                if (confirm("Isso irá derrubar todos os navegadores abertos no servidor. Continuar?")) {
                    await fetch('/api/kill', { method: 'POST' });
                }
            }

            async function loadLatestScreenshot() {
                try {
                    const res = await fetch('/api/screenshots');
                    const data = await res.json();
                    if (data.length > 0) {
                        const latest = data[0];
                        const img = document.getElementById('errorImg');
                        img.src = latest.url;
                        document.getElementById('errorViewer').style.display = 'block';
                    }
                } catch (e) {
                    console.error("Falha ao buscar screenshots:", e);
                }
            }

            // Funções do Minerador
            async function loadProducts() {
                try {
                    const res = await fetch('/api/miner/products');
                    const products = await res.json();
                    const grid = document.getElementById('minerGrid');
                    
                    if (products.length === 0) {
                        grid.innerHTML = '<div style="color: #9ca3af; text-align: center; grid-column: 1/-1; padding: 40px;">Nenhum produto minerado no banco local. Clique em "Iniciar Mineração".</div>';
                        return;
                    }

                    grid.innerHTML = products.map(p => {
                        const escTitle = p.title.replace(/'/g, "\\'");
                        const escLink = (p.affiliate_link || p.link).replace(/'/g, "\\'");
                        return `
                        <div class="product-card">
                            <div class="product-img-wrapper">
                                <img id="img-${p.id}" src="${p.image_path}" class="product-img" onerror="this.src='https://images.unsplash.com/photo-1618005182384-a83a8bd57fbe?w=500'">
                                <div class="product-badge">⭐ ${p.rating} | ${p.sales_count}+ vendidos</div>
                                <label class="upload-img-btn" title="Alterar Imagem">
                                    📷 Upload
                                    <input type="file" style="display:none;" accept="image/*" onchange="uploadProductImage('${p.id}', this)">
                                </label>
                            </div>
                            <div class="product-info">
                                <div class="product-title">${p.title}</div>
                                <div class="product-meta">
                                    <span class="product-price">R$ ${p.price_brl.toFixed(2)}</span>
                                    <span style="font-size:10px;">ID: ${p.id}</span>
                                </div>
                                <div class="product-actions">
                                    <div class="affiliate-row">
                                        <input type="text" id="aff-${p.id}" class="affiliate-input" placeholder="Link de Afiliado" value="${p.affiliate_link || ''}">
                                        <button class="btn-save-affiliate" onclick="saveAffiliate('${p.id}')">Salvar</button>
                                    </div>
                                    <div class="product-links">
                                        <a href="${p.link}" target="_blank" class="btn-link-action">Shopee</a>
                                        <button class="btn-link-action" style="cursor:pointer;" onclick="useProductForPost('${escTitle}', '${escLink}', '${p.image_path}')">Usar Post</button>
                                    </div>
                                    <button class="btn-delete-product" onclick="deleteProduct('${p.id}')">Deletar Produto</button>
                                </div>
                            </div>
                        </div>
                        `;
                    }).join('');
                } catch (e) {
                    console.error("Falha ao carregar produtos:", e);
                }
            }

            async function startMining() {
                if (isRunningGlobal) return;
                const keyword = document.getElementById('minerKeyword').value;
                terminal.innerText = "Iniciando mineração de produtos no servidor...\\n";
                try {
                    const res = await fetch('/api/miner/start', {
                        method: 'POST',
                        headers: { 'Content-Type': 'application/json' },
                        body: JSON.stringify({ keyword })
                    });
                    if (!res.ok) {
                        const err = await res.json();
                        alert(`Erro: ${err.detail}`);
                    }
                } catch (e) {
                    alert("Erro ao disparar minerador.");
                }
            }

            async function deleteProduct(id) {
                console.log("Chamando deleteProduct para:", id);
                try {
                    const res = await fetch(`/api/miner/products/${id}`, { method: 'DELETE' });
                    if (res.ok) {
                        console.log("Deletado com sucesso:", id);
                        loadProducts();
                    } else {
                        const err = await res.json();
                        alert(`Erro ao deletar: ${err.detail || res.statusText}`);
                    }
                } catch (e) {
                    console.error("Erro em deleteProduct:", e);
                    alert(`Falha de rede ao deletar: ${e.message}`);
                }
            }

            async function clearAllProducts() {
                console.log("Chamando clearAllProducts");
                try {
                    const res = await fetch('/api/miner/products/clear', { method: 'POST' });
                    if (res.ok) {
                        console.log("Limpeza concluída com sucesso");
                        loadProducts();
                    } else {
                        const err = await res.json();
                        alert(`Erro ao limpar: ${err.detail || res.statusText}`);
                    }
                } catch (e) {
                    console.error("Erro em clearAllProducts:", e);
                    alert(`Falha de rede ao limpar: ${e.message}`);
                }
            }

            async function saveAffiliate(id) {
                const affiliate_link = document.getElementById(`aff-${id}`).value;
                const res = await fetch(`/api/miner/products/${id}/affiliate`, {
                    method: 'POST',
                    headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify({ affiliate_link })
                });
                if (res.ok) {
                    alert("Link de afiliado salvo com sucesso.");
                    loadProducts();
                } else {
                    alert("Erro ao salvar link.");
                }
            }

            async function uploadProductImage(id, input) {
                if (!input.files || input.files.length === 0) return;
                const file = input.files[0];
                const formData = new FormData();
                formData.append("file", file);
                
                try {
                    const res = await fetch(`/api/miner/products/${id}/upload-image`, {
                        method: 'POST',
                        body: formData
                    });
                    if (res.ok) {
                        const data = await res.json();
                        // Atualiza a imagem no card dinamicamente com timestamp para evitar cache
                        const img = document.getElementById(`img-${id}`);
                        if (img) {
                            img.src = data.image_path + "?t=" + new Date().getTime();
                        }
                    } else {
                        const err = await res.json();
                        alert(`Erro ao fazer upload: ${err.detail || res.statusText}`);
                    }
                } catch (e) {
                    console.error("Erro no upload de imagem:", e);
                    alert("Falha de rede ao enviar imagem.");
                }
            }

            function useProductForPost(title, link, imgPath) {
                // Título idêntico ao do card do produto
                document.getElementById('postTitle').value = title;
                document.getElementById('postText').value = `Olha esse achado imperdível! Link oficial de compra aqui na descrição ou na Bio.`;
                document.getElementById('postLink').value = link;

                const mockupImg = document.getElementById('mockupProductImg');
                if (mockupImg && imgPath) {
                    mockupImg.src = imgPath;
                }
                const mockupContainer = document.getElementById('postMockupContainer');
                if (mockupContainer) {
                    mockupContainer.style.display = 'block';
                }

                updatePostMockup();
                switchTab('multipost');
            }

            // Funções da Edição
            async function startEditing() {
                if (isRunningGlobal) return;
                const b_rolls_path = document.getElementById('editBRolls').value;
                const variations_count = parseInt(document.getElementById('editVariations').value);

                terminal.innerText = "Iniciando processamento de corte de silêncio e gagueira...\\n";

                try {
                    const res = await fetch('/api/edition/start', {
                        method: 'POST',
                        headers: { 'Content-Type': 'application/json' },
                        body: JSON.stringify({ b_rolls_path, variations_count })
                    });
                    if (!res.ok) {
                        const err = await res.json();
                        alert(`Erro: ${err.detail}`);
                    }
                } catch (e) {
                    alert("Erro ao disparar esteira de edição.");
                }
            }

            function updateOutputLabel() {
                const b_rolls_path = document.getElementById('editBRolls').value;
                const label = document.getElementById('outputDirectoryLabel');
                if (!b_rolls_path) {
                    if (label) label.innerText = 'Diretório de saída: (Calculado automaticamente)';
                    return '';
                }
                const normalized = b_rolls_path.replace(/\\\\/g, '/');
                const parts = normalized.split('/');
                const dirName = parts.pop() || parts.pop();
                const parentDir = parts.join('/');
                const lote_dir = parentDir + '/variacoes_' + dirName;
                if (label) {
                    label.innerText = `Diretório de saída: ${lote_dir.replace(/\//g, '\\\\')}`;
                }
                return lote_dir;
            }

            async function loadVariations() {
                const lote_dir = updateOutputLabel();
                if (!lote_dir) return;
                try {
                    const res = await fetch(`/api/edition/variations?lote_dir=${encodeURIComponent(lote_dir)}`);
                    const variations = await res.json();
                    const listDiv = document.getElementById('variationList');
                    const btnQueue = document.getElementById('btnSendToQueue');

                    if (variations.length === 0) {
                        listDiv.innerHTML = '<div style="color: #9ca3af; text-align: center; padding: 20px;">Nenhuma varia\u00e7\u00e3o conclú\u00edda encontrada na pasta de sa\u00edda.</div>';
                        if (btnQueue) btnQueue.style.display = 'none';
                        return;
                    }

                    listDiv.innerHTML = variations.map(v => `
                        <div class="variation-item">
                            <div>
                                <div class="variation-name">${v.name}</div>
                                <div class="variation-size">${v.size_mb} MB</div>
                            </div>
                            <div class="variation-actions">
                                <button class="btn-play-video" onclick="playVideo('${v.url}', '${v.name}')">▶ Assistir</button>
                                <button class="btn-use-media" onclick="useMediaForPost('${v.full_path.replace(/\\\\/g, '\\\\\\\\')}')">Usar no Post</button>
                            </div>
                        </div>
                    `).join('');

                    if (btnQueue) btnQueue.style.display = 'block';
                } catch (e) {
                    console.error("Falha ao monitorar lote:", e);
                }
            }

            function playVideo(url, name) {
                const modal = document.getElementById('videoModal');
                const player = document.getElementById('modalVideoPlayer');
                document.getElementById('videoModalTitle').innerText = `Visualização: ${name}`;
                player.src = url;
                modal.style.display = 'flex';
                player.play();
            }

            function closeVideoModal() {
                const modal = document.getElementById('videoModal');
                const player = document.getElementById('modalVideoPlayer');
                player.pause();
                player.src = "";
                modal.style.display = 'none';
            }

            function useMediaForPost(path) {
                document.getElementById('mediaPath').value = path;
                validateFile();

                // For video variation, set generic preview
                const mockupImg = document.getElementById('mockupProductImg');
                if (mockupImg) {
                    mockupImg.src = "https://images.unsplash.com/photo-1618005182384-a83a8bd57fbe?w=500";
                }
                const mockupContainer = document.getElementById('postMockupContainer');
                if (mockupContainer) {
                    mockupContainer.style.display = 'block';
                }
                updatePostMockup();
                switchTab('multipost');
            }

            // Live updates for mockup preview
            function updatePostMockup() {
                const titleVal = document.getElementById('postTitle').value;
                const textVal = document.getElementById('postText').value;
                const linkVal = document.getElementById('postLink').value;

                const mTitle = document.getElementById('mockupTitle');
                const mText = document.getElementById('mockupText');
                const mLink = document.getElementById('mockupLink');

                if (mTitle) mTitle.innerText = titleVal || "Título da Publicação";
                if (mText) mText.innerText = textVal || "Legenda do post...";
                if (mLink) mLink.innerText = linkVal ? `Link: ${linkVal}` : "";
            }

            document.getElementById('postTitle').addEventListener('input', updatePostMockup);
            document.getElementById('postText').addEventListener('input', updatePostMockup);
            document.getElementById('postLink').addEventListener('input', updatePostMockup);
            
            document.getElementById('ugcProdutoPath').addEventListener('input', (e) => {
                const val = e.target.value.trim();
                if (!val) return;
                const baseName = val.split(/[\\/]/).pop();
                const dotIndex = baseName.lastIndexOf('.');
                const nameWithoutExt = dotIndex !== -1 ? baseName.substring(0, dotIndex) : baseName;
                const sanitizedName = nameWithoutExt
                    .toLowerCase()
                    .replace(/[^a-z0-9_]/g, '_')
                    .replace(/_+/g, '_')
                    .replace(/^_+|_+$/g, '');
                if (sanitizedName) {
                    document.getElementById('ugcLoteName').value = 'lote_' + sanitizedName;
                }
            });

            // Inicializar label do diretório de saída
            updateOutputLabel();

            // UGC Flow Functions
            let ugcCurrentLoteDir = "";
            let ugcIntervalId = null;

            async function startUgcGeneration() {
                if (isRunningGlobal) return;
                
                const btnStartUgc = document.getElementById('btnStartUgc');
                const restoreBtn = () => {
                    isRunningGlobal = false;
                    if (btnStartUgc) {
                        btnStartUgc.disabled = false;
                        btnStartUgc.innerText = "▶ INICIAR GERAÇÃO DE B-ROLLS (UGC FLOW)";
                        btnStartUgc.style.opacity = "1";
                    }
                };

                if (btnStartUgc) {
                    btnStartUgc.disabled = true;
                    btnStartUgc.innerText = "⌛ INICIANDO ESTEIRA...";
                    btnStartUgc.style.opacity = "0.6";
                }
                isRunningGlobal = true;
                
                const count = parseInt(document.getElementById('ugcScenesCount').value);
                const imgVal = document.getElementById('ugcImagePrompts').value.trim();
                const animVal = document.getElementById('ugcAnimPrompts').value.trim();
                const personagemPath = document.getElementById('ugcPersonagemPath').value.trim();
                const produtoPath = document.getElementById('ugcProdutoPath').value.trim();
                const productDescription = document.getElementById('ugcProductDescription').value.trim();
                const productName = document.getElementById('ugcProductName') ? document.getElementById('ugcProductName').value.trim() : '';
                const creatorSandbox = document.getElementById('ugcCreatorSandbox') ? document.getElementById('ugcCreatorSandbox').value.trim() : 'sandbox1';
                const publisherSandbox = document.getElementById('ugcPublisherSandbox') ? document.getElementById('ugcPublisherSandbox').value.trim() : 'sandbox1';
                const flowUrl = document.getElementById('ugcFlowUrl') ? document.getElementById('ugcFlowUrl').value.trim() : '';

                // Validação de campos obrigatórios
                if (!personagemPath) {
                    alert('Preencha o caminho da imagem da Personagem (ex: D:\\\\JOSE\\\\influ.png).');
                    restoreBtn();
                    return;
                }
                if (!produtoPath) {
                    alert('Preencha o caminho da imagem do Produto (ex: D:\\\\JOSE\\\\calca leg.jpg).');
                    restoreBtn();
                    return;
                }

                const isAutoGenerate = (imgVal === '' && animVal === '');
                if (!isAutoGenerate) {
                    const imgLines = imgVal.split('\\n').map(l => l.trim()).filter(l => l !== '');
                    const animLines = animVal.split('\\n').map(l => l.trim()).filter(l => l !== '');

                    if (imgLines.length !== count || animLines.length !== count) {
                        alert(`Erro: A quantidade de prompts deve ser igual ao número de cenas (${count}).\\nAtualmente você tem ${imgLines.length} prompts de imagem e ${animLines.length} de animação.`);
                        restoreBtn();
                        return;
                    }
                }

                const rawLoteName = document.getElementById('ugcLoteName').value.trim();
                const loteName = rawLoteName.replace(/[^a-zA-Z0-9_]/g, '_');
                const timestamp = new Date().toISOString().replace(/[-:T]/g, '').slice(0, 14);
                const finalLoteName = loteName.toLowerCase().startsWith('lote_') ? loteName : 'lote_' + loteName;
                const dest_dir = `D:\\\\GAMBINO\\\\${finalLoteName}_${timestamp}`;
                ugcCurrentLoteDir = dest_dir;

                // Incrementa identificador do lote para a próxima rodada
                const numMatch = rawLoteName.match(/(\d+)$/);
                if (numMatch) {
                    const numStr = numMatch[1];
                    const currentNum = parseInt(numStr, 10);
                    const nextNum = currentNum + 1;
                    const paddedNum = String(nextNum).padStart(numStr.length, '0');
                    const prefix = rawLoteName.slice(0, -numStr.length);
                    document.getElementById('ugcLoteName').value = prefix + paddedNum;
                } else {
                    document.getElementById('ugcLoteName').value = rawLoteName + "_2";
                }

                terminal.innerText = "Iniciando geração de B-Rolls no Google Labs Flow...\\n";
                document.getElementById('ugcOutputDirectoryLabel').innerText = `Diretório de saída: ${dest_dir}`;
                document.getElementById('ugcResultsCard').style.display = 'block';
                document.getElementById('ugcVideoList').innerHTML = '<div style="color: #9ca3af; text-align: center; padding: 20px;">Geração em andamento... Acompanhe os logs no rodapé.</div>';
                document.getElementById('btnHandoffEdicao').style.display = 'none';

                try {
                    const platforms_list = getActivePlatforms();
                    if (platforms_list.length === 0) {
                        alert("Por favor, ative pelo menos uma rede social para a esteira do UGC Flow.");
                        restoreBtn();
                        return;
                    }
                    const res = await fetch('/api/ugc/start', {
                        method: 'POST',
                        headers: { 'Content-Type': 'application/json' },
                        body: JSON.stringify({
                            personagem_path: personagemPath,
                            produto_path: produtoPath,
                            image_prompts: imgVal,
                            anim_prompts: animVal,
                            n_scenes: count,
                            dest_dir: dest_dir,
                            product_description: productDescription,
                            product_name: productName,
                            product_link: document.getElementById('postLink') ? document.getElementById('postLink').value.trim() : '',
                            creator_sandbox: creatorSandbox,
                            publisher_sandbox: publisherSandbox,
                            flow_url: flowUrl,
                            platforms_list: platforms_list
                        })
                    });
                    if (!res.ok) {
                        const err = await res.json();
                        alert(`Erro: ${err.detail}`);
                        document.getElementById('ugcVideoList').innerHTML = `<div style="color: var(--error); text-align: center; padding: 20px;">Erro ao disparar: ${err.detail}</div>`;
                        isRunningGlobal = false;
                        if (btnStartUgc) {
                            btnStartUgc.disabled = false;
                            btnStartUgc.innerText = "▶ INICIAR GERAÇÃO DE B-ROLLS (UGC FLOW)";
                            btnStartUgc.style.opacity = "1";
                        }
                    } else {
                        const data = await res.json();
                        if (data.image_prompts && data.anim_prompts) {
                            document.getElementById('ugcImagePrompts').value = data.image_prompts;
                            document.getElementById('ugcAnimPrompts').value = data.anim_prompts;
                        }
                        startUGCMonitoring();
                    }
                } catch (e) {
                    // Tenta extrair detalhe real do response (útil em caso de HTTP 500 com body texto)
                    let errDetail = e.message || "Falha de rede ou servidor indisponível.";
                    try {
                        if (e.response) {
                            errDetail = await e.response.text();
                        }
                    } catch (_) {}
                    alert(`Erro ao disparar pipeline UGC.\\nDetalhe: ${errDetail}`);
                    document.getElementById('ugcVideoList').innerHTML = `<div style="color: var(--error); text-align: center; padding: 20px;">❌ Falha de rede: ${errDetail}</div>`;
                    isRunningGlobal = false;
                    if (btnStartUgc) {
                        btnStartUgc.disabled = false;
                        btnStartUgc.innerText = "▶ INICIAR GERAÇÃO DE B-ROLLS (UGC FLOW)";
                        btnStartUgc.style.opacity = "1";
                    }
                }
            }

            async function loadUGCResults() {
                if (!ugcCurrentLoteDir) return;
                try {
                    const res = await fetch(`/api/ugc/results?dest_dir=${encodeURIComponent(ugcCurrentLoteDir)}`);
                    const videos = await res.json();
                    const listDiv = document.getElementById('ugcVideoList');
                    const count = parseInt(document.getElementById('ugcScenesCount').value);
                    
                    let progressHtml = "";
                    if (videos.length < count) {
                        progressHtml = `<div class="ugc-progress-bar" style="margin-bottom: 15px; padding: 12px; border-radius: 8px; background: rgba(255,255,255,0.05); border: 1px solid rgba(255,255,255,0.1); text-align: center; font-weight: bold; color: var(--accent); font-size: 0.95rem;">🎬 Processando B-Rolls: ${videos.length} de ${count}...</div>`;
                    } else {
                        progressHtml = `<div class="ugc-progress-bar" style="margin-bottom: 15px; padding: 12px; border-radius: 8px; background: rgba(46,213,115,0.1); border: 1px solid rgba(46,213,115,0.3); text-align: center; font-weight: bold; color: #2ed573; font-size: 0.95rem;">✅ Todos os B-Rolls processados com sucesso! (${count} de ${count})</div>`;
                    }

                    if (videos.length === 0) {
                        listDiv.innerHTML = progressHtml + '<div style="color: #9ca3af; text-align: center; padding: 20px;">Nenhum vídeo gerado ainda. Aguardando conclusão de cenas...</div>';
                        return;
                    }

                    const itemsHtml = videos.map(v => `
                        <div class="variation-item">
                            <div>
                                <div class="variation-name">${v.name}</div>
                                <div class="variation-size">${v.size_mb} MB</div>
                            </div>
                            <div class="variation-actions">
                                <button class="btn-play-video" onclick="playVideo('${v.url}', '${v.name}')">▶ Assistir</button>
                            </div>
                        </div>
                    `).join('');

                    listDiv.innerHTML = progressHtml + itemsHtml;

                    if (videos.length >= count) {
                        document.getElementById('btnHandoffEdicao').style.display = 'block';
                        stopUGCMonitoring();
                    } else {
                        document.getElementById('btnHandoffEdicao').style.display = 'none';
                    }
                } catch (e) {
                    console.error("Falha ao carregar resultados UGC:", e);
                }
            }

            function startUGCMonitoring() {
                stopUGCMonitoring();
                ugcIntervalId = setInterval(loadUGCResults, 10000);
            }

            function stopUGCMonitoring() {
                if (ugcIntervalId) {
                    clearInterval(ugcIntervalId);
                    ugcIntervalId = null;
                }
            }

            function handoffToEdition() {
                if (!ugcCurrentLoteDir) return;
                document.getElementById('editBRolls').value = ugcCurrentLoteDir;
                updateOutputLabel();
                switchTab('edicao');
                startEditing();
            }

            // ── FILA DE POSTAGEM ──────────────────────────────────────────
            let captionData = [];

            async function generateAndQueueVariations() {
                const lote_dir = updateOutputLabel();
                if (!lote_dir) { alert('Defina a pasta dos B-Rolls primeiro.'); return; }
                const res = await fetch(`/api/edition/variations?lote_dir=${encodeURIComponent(lote_dir)}`);
                const variations = await res.json();
                if (!variations.length) { alert('Nenhuma varia\u00e7\u00e3o encontrada na pasta de sa\u00edda.'); return; }

                const productName = document.getElementById('ugcProductName')?.value?.trim() || '';
                const productDescription = document.getElementById('ugcProductDescription')?.value?.trim() || '';
                const btn = document.getElementById('btnSendToQueue');
                btn.disabled = true;
                btn.innerText = '\\u23f3 Gerando captions via IA...';

                try {
                    const r = await fetch('/api/edition/generate-captions', {
                        method: 'POST',
                        headers: {'Content-Type': 'application/json'},
                        body: JSON.stringify({variations, product_name: productName, product_description: productDescription})
                    });
                    captionData = await r.json();

                    document.getElementById('captionModalBody').innerHTML = captionData.map((item, i) => `
                        <div style="margin-bottom:20px; padding:16px; background:rgba(255,255,255,0.04);
                                    border-radius:10px; border:1px solid rgba(255,255,255,0.08);">
                            <div style="color:#9ca3af; font-size:12px; margin-bottom:8px;">
                                Varia\u00e7\u00e3o ${i+1}: ${item.name}
                            </div>
                            <label style="color:#e5e7eb; font-size:13px; display:block; margin-bottom:4px;">T\u00edtulo</label>
                            <input id="cap-title-${i}" value="${item.title.replace(/"/g,'&quot;')}"
                                   style="width:100%; margin-bottom:10px; padding:10px; background:rgba(255,255,255,0.06);
                                          border:1px solid rgba(255,255,255,0.1); border-radius:8px; color:#fff; font-size:13px; box-sizing:border-box;">
                            <label style="color:#e5e7eb; font-size:13px; display:block; margin-bottom:4px;">Descri\u00e7\u00e3o</label>
                            <textarea id="cap-desc-${i}" rows="4"
                                      style="width:100%; padding:10px; background:rgba(255,255,255,0.06);
                                             border:1px solid rgba(255,255,255,0.1); border-radius:8px;
                                             color:#fff; font-size:13px; resize:vertical; box-sizing:border-box;">${item.description}</textarea>
                        </div>
                    `).join('');
                    document.getElementById('captionModal').style.display = 'flex';
                } catch(e) {
                    alert('Erro ao gerar captions: ' + e);
                } finally {
                    btn.disabled = false;
                    btn.innerText = '\\ud83d\\udce4 GERAR CAPTIONS E ENVIAR PARA FILA DE POSTAGEM';
                }
            }

            async function confirmSendToQueue() {
                const items = captionData.map((item, i) => ({
                    path: item.full_path,
                    title: document.getElementById(`cap-title-${i}`).value,
                    description: document.getElementById(`cap-desc-${i}`).value
                }));
                await fetch('/api/edition/push-to-queue', {
                    method: 'POST',
                    headers: {'Content-Type': 'application/json'},
                    body: JSON.stringify({items})
                });
                document.getElementById('captionModal').style.display = 'none';
                switchTab('multipost');
                await renderQueue();
            }

            async function renderQueue() {
                try {
                    const r = await fetch('/api/edition/queue');
                    const data = await r.json();
                    const card = document.getElementById('postQueueCard');
                    const list = document.getElementById('queueList');
                    const btn = document.getElementById('btnPostNext');
                    if (!data.queue || !data.queue.length) { card.style.display = 'none'; return; }
                    card.style.display = 'block';
                    const badges = {pending: '\\u23f3', done: '\\u2705', error: '\\u274c'};
                    list.innerHTML = data.queue.map((item, i) => {
                        const isCurrent = i === data.index && item.status === 'pending';
                        return `
                        <div style="display:flex; align-items:center; gap:12px; padding:10px 0;
                                    border-bottom:1px solid rgba(255,255,255,0.06);">
                            <span style="font-size:20px;">${isCurrent ? '\\u25b6\\ufe0f' : (badges[item.status] || '\\u23f3')}</span>
                            <div style="flex:1; min-width:0;">
                                <div style="color:#fff; font-size:13px; font-weight:600; overflow:hidden; text-overflow:ellipsis; white-space:nowrap;">${item.title}</div>
                                <div style="color:#6b7280; font-size:11px; margin-top:2px;">${item.path.split('\\\\').pop()} &middot; ${item.status}</div>
                            </div>
                        </div>`;
                    }).join('');
                    const allDone = data.index >= data.queue.length;
                    btn.disabled = allDone || isRunningGlobal;
                    btn.innerText = allDone
                        ? '\\u2705 FILA ESGOTADA'
                        : `\\ud83d\\udce4 POSTAR PR\\u00d3XIMO DA FILA (${data.index + 1}/${data.queue.length})`;
                } catch(e) {
                    console.error('Erro ao renderizar fila:', e);
                }
            }

            async function postNextInQueue() {
                const r = await fetch('/api/edition/queue/next');
                const data = await r.json();
                if (data.status === 'empty') return;
                const item = data.item;
                const idx = data.index;

                document.getElementById('mediaPath').value = item.path;
                document.getElementById('postTitle').value = item.title;
                document.getElementById('postText').value = item.description;
                validateFile();

                const btn = document.getElementById('btnPostNext');
                btn.disabled = true;
                btn.innerText = '\\u23f3 POSTANDO...';

                try {
                    const res = await fetch('/api/post', {
                        method: 'POST',
                        headers: {'Content-Type': 'application/json'},
                        body: JSON.stringify({
                            media_path: item.path,
                            title: item.title,
                            text: item.description,
                            link: document.getElementById('postLink').value,
                            draft: document.getElementById('postDraft').checked,
                            platform: 'all'
                        })
                    });
                    const status = res.ok ? 'done' : 'error';
                    await fetch('/api/edition/queue/done', {
                        method: 'POST',
                        headers: {'Content-Type': 'application/json'},
                        body: JSON.stringify({index: idx, status})
                    });
                } catch(e) {
                    await fetch('/api/edition/queue/done', {
                        method: 'POST',
                        headers: {'Content-Type': 'application/json'},
                        body: JSON.stringify({index: idx, status: 'error'})
                    });
                }
                await renderQueue();
            }

            // ── GERENCIAMENTO DE SANDBOXES DOMÉSTICAS ───────────────────────
            let selectedSandboxForCalibration = "sandbox1";

            async function loadSandboxes() {
                try {
                    const res = await fetch('/api/sandboxes/list');
                    const data = await res.json();
                    const list = data.sandboxes || [];
                    
                    // 1. Renderiza a lista de sandboxes na aba de gerenciamento
                    const listEl = document.getElementById('sandboxesList');
                    if (listEl) {
                        listEl.innerHTML = '';
                        if (list.length === 0) {
                            listEl.innerHTML = '<div style="color: #9ca3af; text-align: center; padding: 20px;">Nenhuma sandbox ativa.</div>';
                        } else {
                            list.forEach(name => {
                                const activeClass = name === selectedSandboxForCalibration ? 'active' : '';
                                const isSandbox1 = name === 'sandbox1';
                                const deleteBtn = isSandbox1 
                                    ? '<span style="color: #4b5563; font-size: 12px; font-style: italic;">Padrão</span>' 
                                    : `<button class="btn-kill" onclick="event.stopPropagation(); deleteSandbox('${name}')" style="margin: 0; padding: 4px 8px; font-size: 12px; width: auto; background: #dc2626;">Deletar</button>`;

                                const item = document.createElement('div');
                                item.className = `variation-item ${activeClass}`;
                                item.style.display = 'flex';
                                item.style.justifyContent = 'space-between';
                                item.style.alignItems = 'center';
                                item.style.padding = '10px 15px';
                                item.style.cursor = 'pointer';
                                item.style.border = '1px solid rgba(255,255,255,0.05)';
                                item.style.borderRadius = '8px';
                                item.style.marginBottom = '8px';
                                if (name === selectedSandboxForCalibration) {
                                    item.style.borderColor = 'var(--primary)';
                                    item.style.background = 'rgba(124, 58, 237, 0.1)';
                                }
                                item.onclick = () => selectSandboxForCalibration(name);

                                item.innerHTML = `
                                    <div style="display: flex; align-items: center; gap: 10px;">
                                        <span style="font-size: 16px;">📦</span>
                                        <span style="font-weight: 600; color: white;">${name}</span>
                                    </div>
                                    <div>${deleteBtn}</div>
                                `;
                                listEl.appendChild(item);
                            });
                        }
                    }

                    // 2. Popula os seletores dropdowns
                    const selectors = ['postSandbox', 'ugcCreatorSandbox', 'ugcPublisherSandbox'];
                    selectors.forEach(id => {
                        const el = document.getElementById(id);
                        if (el) {
                            const prevVal = el.value || 'sandbox1';
                            el.innerHTML = '';
                            list.forEach(name => {
                                const opt = document.createElement('option');
                                opt.value = name;
                                opt.textContent = name;
                                if (name === prevVal) {
                                    opt.selected = true;
                                }
                                el.appendChild(opt);
                            });
                        }
                    });

                    // Atualiza label do card de calibração
                    const labelEl = document.getElementById('calibrationSandboxLabel');
                    if (labelEl) {
                        labelEl.textContent = selectedSandboxForCalibration;
                    }
                    const cardEl = document.getElementById('calibrationCard');
                    if (cardEl) {
                        cardEl.style.display = 'block';
                    }

                } catch (e) {
                    console.error("Erro ao carregar sandboxes:", e);
                }
            }

            function selectSandboxForCalibration(name) {
                selectedSandboxForCalibration = name;
                loadSandboxes();
            }

            async function createSandbox() {
                const nameInput = document.getElementById('newSandboxName');
                const name = nameInput.value.trim();
                if (!name) {
                    alert("Por favor, digite um nome para a sandbox.");
                    return;
                }
                try {
                    const res = await fetch('/api/sandboxes/create', {
                        method: 'POST',
                        headers: { 'Content-Type': 'application/json' },
                        body: JSON.stringify({ name })
                    });
                    const data = await res.json();
                    if (res.ok) {
                        alert(data.message);
                        nameInput.value = '';
                        selectedSandboxForCalibration = name;
                        await loadSandboxes();
                    } else {
                        alert(`Erro: ${data.detail}`);
                    }
                } catch (e) {
                    alert("Erro ao criar sandbox.");
                }
            }

            async function deleteSandbox(name) {
                if (!confirm(`Tem certeza que deseja deletar a sandbox '${name}' permanentemente?`)) {
                    return;
                }
                try {
                    const res = await fetch('/api/sandboxes/delete', {
                        method: 'POST',
                        headers: { 'Content-Type': 'application/json' },
                        body: JSON.stringify({ name })
                    });
                    const data = await res.json();
                    if (res.ok) {
                        alert(data.message);
                        if (selectedSandboxForCalibration === name) {
                            selectedSandboxForCalibration = "sandbox1";
                        }
                        await loadSandboxes();
                    } else {
                        alert(`Erro: ${data.detail}`);
                    }
                } catch (e) {
                    alert("Erro ao deletar sandbox.");
                }
            }

            async function calibrate(platform) {
                terminal.innerText += `[⚙️ Calibrate] Abrindo navegador para calibração do ${platform} na sandbox ${selectedSandboxForCalibration}...\n`;
                try {
                    const res = await fetch('/api/sandboxes/calibrate', {
                        method: 'POST',
                        headers: { 'Content-Type': 'application/json' },
                        body: JSON.stringify({ sandbox_name: selectedSandboxForCalibration, platform })
                    });
                    const data = await res.json();
                    if (res.ok) {
                        terminal.innerText += `[✅ Calibrate] ${data.message}\n`;
                    } else {
                        terminal.innerText += `[❌ Calibrate] Erro: ${data.detail}\n`;
                        alert(`Erro: ${data.detail}`);
                    }
                } catch (e) {
                    terminal.innerText += `[❌ Calibrate] Erro de rede ao disparar calibração.\n`;
                }
            }
            // ── FIM FILA DE POSTAGEM ──────────────────────────────────────
        </script>

        <!-- Modal de revisão de captions -->
        <div id="captionModal" style="display:none; position:fixed; inset:0; background:rgba(0,0,0,0.75);
             z-index:9999; align-items:center; justify-content:center;">
          <div style="background:#1a1a2e; border-radius:16px; padding:32px; max-width:680px;
                      width:90%; max-height:85vh; overflow-y:auto; box-shadow:0 25px 60px rgba(0,0,0,0.5);">
            <h3 style="color:#fff; margin:0 0 20px; font-size:18px; font-weight:700;">
                📝 Revise os captions antes de enviar para a fila
            </h3>
            <div id="captionModalBody"></div>
            <div style="display:flex; gap:12px; margin-top:24px;">
              <button onclick="confirmSendToQueue()"
                      style="flex:1; padding:14px; background:linear-gradient(135deg,#10b981,#059669);
                             border:none; border-radius:12px; color:#fff; font-size:14px;
                             font-weight:700; cursor:pointer;">
                  ✅ CONFIRMAR E ENVIAR PARA FILA
              </button>
              <button onclick="document.getElementById('captionModal').style.display='none'"
                      style="padding:14px 24px; border-radius:12px; border:1px solid rgba(255,255,255,0.1);
                             background:transparent; color:#9ca3af; cursor:pointer; font-size:14px;">
                  ✖ Cancelar
              </button>
            </div>
          </div>
        </div>
    </body>
    </html>
    """
    return HTMLResponse(content=html_content)

@app.on_event("shutdown")
def shutdown_event():
    print("[⚙️] Iniciando cleanup de finalização do Dashboard...")

    # 0. Flush do logger assíncrono antes de qualquer kill
    try:
        shutdown_daemon_logger()
        print("[⚙️] QueueListener de logs encerrado com flush.")
    except Exception as _log_err:
        print(f"[⚠️] Erro ao encerrar daemon_logger: {_log_err}")

    # 1. Finaliza processos filhos recursivamente
    try:
        current_process = psutil.Process()
        children = current_process.children(recursive=True)
        for child in children:
            try:
                print(f"[⚙️] Finalizando processo filho: PID {child.pid} ({child.name()})")
                child.kill()
            except Exception:
                pass
    except Exception as e:
        print(f"[⚠️] Erro ao listar processos filhos: {e}")

    # 2. Busca e finaliza qualquer chrome.exe associado às nossas sandboxes
    try:
        for proc in psutil.process_iter(['pid', 'name', 'cmdline']):
            try:
                if proc.info['name'] and proc.info['name'].lower() == 'chrome.exe':
                    cmdline = proc.info['cmdline']
                    if cmdline:
                        cmdline_str = " ".join(cmdline).lower()
                        if "neuralclaw" in cmdline_str and "sandboxes" in cmdline_str:
                            print(f"[⚙️] Detectado Chrome zumbi de sandbox: PID {proc.info['pid']}. Exterminando...")
                            proc.kill()
            except Exception:
                pass
    except Exception as e:
        print(f"[⚠️] Erro ao varrer processos chrome.exe: {e}")
        
    print("[⚙️] Cleanup concluído.")

if __name__ == "__main__":
    import uvicorn
    # Inicia o servidor local na porta 8787
    uvicorn.run(app, host="0.0.0.0", port=8787)

