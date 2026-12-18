import sys
import os
import re
import json
import asyncio
import time
import httpx
from fastapi import FastAPI, Request, Response
from fastapi.responses import StreamingResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from contextlib import asynccontextmanager
from importlib.util import find_spec
import random
from pydantic import BaseModel
import uvicorn
import litellm

# [DOUTRINA SOTA 2026] Resolução Assíncrona via Caminhos Absolutos
BASE_DIR = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
if BASE_DIR not in sys.path: sys.path.insert(0, BASE_DIR)

from scripts.core.nc_budget_db import init_db, get_budget_status, get_budget_status_by_alias, add_spend_by_alias
from scripts.core.nc_comm_bus import swarm_bus
from scripts.core.services.causal_memory import get_recent, get_neighbors
from scripts.core.services.config_service import ConfigService
from scripts.core.services.command_parser_service import CommandParserService
from scripts.core.services.chroma_repository import ChromaRepository
from scripts.core.services.memory_repository import MemoryRepository

@asynccontextmanager
async def lifespan(app: FastAPI):
    # [STARTUP]
    await init_db()
    sys.stdout.write("[LIFESPAN] Banco de dados inicializado.\n")
    # Inicializa skfolio cache worker e Redis IPC Subscriber em background
    skfolio_task = ipc_task = None
    try:
        from scripts.op_churn.hedge_guard import update_skfolio_volatility_task, redis_ipc_subscriber_task
        skfolio_task = asyncio.create_task(update_skfolio_volatility_task())
        ipc_task = asyncio.create_task(redis_ipc_subscriber_task())
        sys.stdout.write("[LIFESPAN] skfolio risk worker e Redis IPC Subscriber ativos.\n")
    except ModuleNotFoundError as e:
        if e.name in ("scripts.op_churn", "scripts.op_churn.hedge_guard"):
            sys.stdout.write("[LIFESPAN] hedge_guard ausente; skfolio e Redis IPC inativos.\n")
        else:
            sys.stderr.write(f"[LIFESPAN_WARN] Dependência ausente: {e}\n")
    except Exception as e:
        sys.stderr.write(f"[LIFESPAN_WARN] Falha ao iniciar workers em background: {e}\n")
    yield
    # [SHUTDOWN]
    if skfolio_task:
        skfolio_task.cancel()
    if ipc_task:
        ipc_task.cancel()
    sys.stdout.write("[LIFESPAN] Finalizando serviços...\n")

app = FastAPI(
    title="NeuralClaw Core - Protocolo Daemon FastMCP", 
    version="0.2.2",
    lifespan=lifespan
)


# [FASE 4] Dashboard Causal — StaticFiles (Boot-Safe)
PUBLIC_DIR = os.path.join(BASE_DIR, "public")
os.makedirs(PUBLIC_DIR, exist_ok=True)
app.mount("/public", StaticFiles(directory=PUBLIC_DIR, html=True), name="public")

# [V264.22-S] Registro do Roteador Comercial de Data Intelligence & OSINT Soberano
try:
    from scripts.core.routes.osint_api import router as osint_router
    app.include_router(osint_router)
    sys.stdout.write("[OSINT_ENGINE] Rotas /v1/osint registradas no FastMCP.\n")
except ModuleNotFoundError as e:
    if e.name == "scripts.core.services.scrapling_engine":
        sys.stdout.write("[OSINT_ENGINE] scrapling_engine ausente; /v1/osint inativo.\n")
    else:
        sys.stderr.write(f"[OSINT_ENGINE_WARN] Dependência ausente: {e}\n")
except Exception as e:
    sys.stderr.write(f"[OSINT_ENGINE_WARN] Falha ao registrar rotas OSINT: {e}\n")

# Injeção O(1) de Dependências - Nascem apenas uma vez (Soberania Resolvida)
config_svc = ConfigService()
parser_svc = CommandParserService()
db_path = os.path.join(BASE_DIR, "chroma_db").replace("\\", "/")
chroma_repo = ChromaRepository(db_path)
memory_repo = MemoryRepository()

# [TITANIUM VAULT] Injeção de Identidade no Processo
def _unseal_and_inject():
    try:
        # Os wrappers chamam sys.exit(1) no import se faltar o módulo de suporte.
        missing = [m for m in ("scripts.tools.seal_token", "scripts.tools.seal_openrouter")
                   if find_spec(m) is None]
        if missing:
            sys.stderr.write(f"[VAULT_WARN] Injeção ignorada; ausentes: {', '.join(missing)}\n")
            return
        try:
            from scripts.utils.unseal_gemini import main as unseal_gemini_main
            from scripts.utils.unseal_openrouter import main as unseal_or_main
        except SystemExit as exc:
            sys.stderr.write(f"[VAULT_FAIL] Importação interrompida (código {exc.code}).\n")
            return
        from io import StringIO
        import contextlib

        @contextlib.contextmanager
        def capture_stdout():
            new_out = StringIO()
            old_out = sys.stdout
            sys.stdout = new_out
            try: yield new_out
            finally: sys.stdout = old_out

        # Tenta OpenRouter
        with capture_stdout() as or_out:
            try: unseal_or_main()
            except SystemExit: pass
            val = or_out.getvalue().strip()
            if val: os.environ["OPENROUTER_API_KEY"] = val
            
        # Tenta Gemini
        with capture_stdout() as gem_out:
            try: unseal_gemini_main()
            except SystemExit: pass
            val = gem_out.getvalue().strip()
            if val: os.environ["GEMINI_API_KEY"] = val
            
    except Exception as e:
        sys.stderr.write(f"[VAULT_FAIL] Erro na injeção de identidade: {e}\n")

_unseal_and_inject()

@app.on_event("startup")
async def apply_redis_hardening():
    """
    [V261.00-S] Hardening Idempotente do Redis (:6379)
    Aplica política de teto de memória e evicção LRU para prevenir OOM.
    """
    try:
        import redis
        r = redis.Redis(host="127.0.0.1", port=6379, socket_timeout=1)
        r.config_set("maxmemory", "256mb")
        r.config_set("maxmemory-policy", "allkeys-lru")
        sys.stdout.write("[REDIS_HARDENING] Política de memória maxmemory=256mb e allkeys-lru aplicada com sucesso.\n")
    except Exception as e:
        sys.stderr.write(f"[REDIS_HARDENING_WARN] Não foi possível aplicar política dinâmica no Redis (:6379): {e}\n")

# Cache Temporário O(1) in-memory para payloads de tasks, 
# já que EventSource (GET) nativo não transporta Body JSON.
tasks_payload_cache = {}

@app.post("/api/task/{task_id}")
async def register_task(task_id: str, request: Request):
    """ Handshake inicial. Registra o payload da task no cache de memória. """
    try:
        # 1. Identificação do Agente via Header
        api_key = request.headers.get("Authorization", "").replace("Bearer ", "")
        
        # 2. Identificação do Agente via DB (Zero-Trust)
        budget = await get_budget_status(api_key)
        if not budget:
            return JSONResponse(status_code=401, content={"error": "Unauthorized: Key not registered"})
            
        # 3. Barreira Financeira Pre-flight
        if budget["max_budget"] > 0 and budget["current_spend"] >= budget["max_budget"]:
            return JSONResponse(status_code=429, content={"error": "Budget Exceeded", "agent": budget["key_alias"]})

        payload = await request.json()
        tasks_payload_cache[task_id] = {
            "payload": payload,
            "agent_alias": budget["key_alias"]
        }
        return {"status": "registered"}
    except Exception as e:
        return JSONResponse(status_code=500, content={"error": str(e)})

async def neural_stream_generator(task_id: str, payload: dict, agent_alias: str, recursion_depth: int = 0):
    """
    Gerador assíncrono real. Monta arquitetura RAG e dispara inferência SSE atômica.
    [FASE 3 SOTA] - Suporte a Roteamento Swarm Recursivo com Buffer de Introspecção.
    """
    def format_sse(data: dict) -> str:
        return f"data: {json.dumps(data)}\n\n"
        
    if recursion_depth >= 3:
        yield format_sse({"text": "\n\n[SWARM_HALT] Limite de recursão atingido (Anti-Loop).\n\n"})
        return

    messages = payload.get("messages", [])
    if not messages:
        if recursion_depth == 0:
            yield "event: done\ndata: [DONE]\n\n"
        return

    # Extrator do User Text
    last_msg = messages[-1]
    user_text = ""
    if isinstance(last_msg.get("content"), str):
        user_text = last_msg["content"]
    elif isinstance(last_msg.get("content"), list):
        user_text = "".join([b.get("text", "") for b in last_msg["content"] if b.get("type") == "text"])

    # Montagem Dinâmica de RAG e L1 Wake-Up
    if config_svc.is_rag_enabled() and user_text.strip():
        intent = parser_svc.extract_intent(user_text)
        p_filter = intent["project_id"]
        
        # [SINAPSE HÍBRIDA] Bypass de Roteamento Global (/CROSS)
        if "/CROSS" in user_text:
            user_text = user_text.replace("/CROSS", "").strip()
            p_filter = None
        
        # [AUDIT FIX] Chamadas agora usam await via run_in_executor nos Repositories
        l1_payload = await memory_repo.get_l1_context_async(p_filter)
        fragments = await chroma_repo.search_active_rag_async(query=user_text, project_id=p_filter, n_results=config_svc.get_rag_query_n())
        
        # Paralelismo de Conhecimento (nc_skills) - Visão de Deus
        try:
            skills_fragments = await chroma_repo.search_active_rag_async(query=user_text, project_id=None, n_results=2, collection_name="nc_skills")
            if skills_fragments:
                fragments.extend(skills_fragments)
        except Exception:
            pass # Ignora silenciosamente se a collection nc_skills não existir
        
        # [FASE 8] L2 Causal Immunity (Vaccines)
        l2_vaccine_payload = ""
        valid_files = [f for f in set(re.findall(r'([a-zA-Z0-9_/\-\.]+\.[a-zA-Z0-9]+)', user_text)) if f.endswith(('.py', '.js', '.ts', '.html', '.md', '.json'))][:2]
        for f in valid_files:
            vac = await memory_repo.get_vaccines_async(p_filter, f)
            if vac:
                l2_vaccine_payload += f"Alvo: {f}\n{vac}\n"
        
        rag_context = "### L0: DOUTRINA TITANIUM (NEURALCLAW)\nVocê age com O(1) Cognitive. Foco Direto. Zero Overengineering.\n"
        rag_context += "\n### PROTOCOLO DE SESSÃO\nSe sua operação alterar ou criar arquivos no disco, você DEVE emitir obrigatoriamente no final da sua resposta a tag: [FILE_CHANGED: caminho/relativo/do/arquivo] para cada arquivo afetado.\n\n"
        if l1_payload:
            rag_context += f"### L1: WAKE-UP LOGS (AAAK)\n{l1_payload}\n\n"
        if l2_vaccine_payload:
            rag_context += f"### L2: IMUNIDADE CAUSAL (VACINAS SOTA)\n{l2_vaccine_payload}\n\n"
        if fragments:
            rag_context += "### L3: VERBATIM LAYER (CHROMA)\n" + "\n\n".join(fragments)
            
        if messages[0].get("role") == "system":
            messages[0]["content"] = rag_context + "\n\n" + messages[0]["content"]
        else:
            messages.insert(0, {"role": "system", "content": rag_context})

    full_text = ""
    buffer = ""
    buffer_flushed = False
    swarm_mode = False

    # [BARREIRA DE ENTRADA FINANCEIRA]
    budget = await get_budget_status_by_alias(agent_alias)
    
    # [ZERO-TRUST] Blocker Financeiro Estrito
    # Se não houver budget registrado ou o limite for atingido, bloqueia.
    if not budget or (budget["max_budget"] > 0 and budget["current_spend"] >= budget["max_budget"]):
        error_type = "[BLOCKER FINANCEIRO]" if budget else "[VAULT_FAIL] Agente não registrado"
        limit_info = f"Limite de {budget['max_budget']} USD" if budget else "Acesso negado"
        yield format_sse({"text": f"\n\n{error_type} {limit_info} para {agent_alias}.\n\n"})
        return

    try:
        # [SUTURA OMEGA V2] Guilhotina de Contexto — blindagem contra estouro em loops longos
        from scripts.core.context_truncator import truncate_for_litellm
        messages = truncate_for_litellm(messages)

        # Chamada real de Streaming no LiteLLM Local (Portas 4000 e 4050)
        # O modelo 'speed-king' é o alias soberano definido no litellm_config.yaml
        from litellm import acompletion
        
        ports_to_try = [4000]
        response = None
        last_err = None
        
        for port in ports_to_try:
            try:
                response = await acompletion(
                    model="openai/speed-king",
                    api_base=f"http://127.0.0.1:{port}",
                    api_key="sk-sovereign-proxy",
                    messages=messages,
                    stream=True,
                    user=agent_alias # Passado ao LiteLLM para voltar no Webhook
                )
                break
            except Exception as e:
                last_err = e
                sys.stderr.write(f"[GATEWAY WARNING] Falha ao conectar ao LiteLLM na porta {port}: {e}. Tentando proxima...\n")
                
        if response is None:
            raise last_err or Exception("Todos os sockets do LiteLLM falharam.")
        
        async for chunk in response:
            if chunk.choices and chunk.choices[0].delta and chunk.choices[0].delta.content:
                text_chunk = chunk.choices[0].delta.content
                full_text += text_chunk
                
                # Buffer de Introspecção: Esconde o payload de roteamento da IDE
                if not buffer_flushed:
                    buffer += text_chunk
                    if len(buffer) >= 50 or "}" in buffer:
                        clean_buffer = buffer.lstrip()
                        if clean_buffer.startswith("```json"):
                            clean_buffer = clean_buffer[7:].lstrip()
                        elif clean_buffer.startswith("```"):
                            clean_buffer = clean_buffer[3:].lstrip()

                        if clean_buffer.startswith('{"next_agent"'):
                            swarm_mode = True
                            buffer_flushed = True
                        else:
                            yield format_sse({'text': buffer})
                            buffer_flushed = True
                else:
                    if not swarm_mode:
                        yield format_sse({'text': text_chunk})
                
    except Exception as e:
        yield format_sse({"text": f"\n\n[ERRO DO MOTOR LITELLM]: {str(e)}\n\n"})
    
    # Handoff Router (Swarm)
    if swarm_mode:
        try:
            # Blindagem Anti-Markdown (LLMs alucinam blocos de código)
            cleaned_json = full_text.strip()
            if cleaned_json.startswith("```json"):
                cleaned_json = cleaned_json[7:]
            elif cleaned_json.startswith("```"):
                cleaned_json = cleaned_json[3:]
            if cleaned_json.endswith("```"):
                cleaned_json = cleaned_json[:-3]
            cleaned_json = cleaned_json.strip()

            swarm_cmd = json.loads(cleaned_json)
            next_agent = swarm_cmd.get("next_agent", "swarm")
            swarm_query = swarm_cmd.get("query", user_text)
            
            yield format_sse({"text": f"\n\n> 🔄 **[SWARM HANDOFF]** Delegando operação para `{next_agent}`...\n\n"})
            
            # Carrega persona do próximo agente
            agent_file = os.path.join(BASE_DIR, ".agent", "agents", f"{next_agent.replace('@', '')}.md")
            agent_persona = f"Você é o Agente {next_agent}."
            if os.path.exists(agent_file):
                with open(agent_file, "r", encoding="utf-8") as f:
                    agent_persona = f.read()
            
            new_payload = {
                "messages": [
                    {"role": "system", "content": agent_persona},
                    {"role": "user", "content": swarm_query}
                ]
            }
            
            # Despacho Recursivo
            async for sse_chunk in neural_stream_generator(task_id, new_payload, agent_alias=agent_alias, recursion_depth=recursion_depth + 1):
                yield sse_chunk
                
        except Exception as e:
            yield format_sse({"text": f"\n\n[SWARM_ERROR] Falha no Parse do Handoff: {str(e)}\nJSON Parcial: {full_text}\n\n"})

    # Sinal de conclusão (Garantido emissão única na raiz da recursão)
    if recursion_depth == 0:
        yield "event: done\ndata: [DONE]\n\n"

@app.get("/api/stream/{task_id}")
async def stream_task(task_id: str, request: Request, text: str | None = None):
    """
    Rota imortal SSE. Tenta extrair Cache POST ou aceita Payload simples via Query Param.
    """
    # 1. Identificação do Agente via Header
    api_key = request.headers.get("Authorization", "").replace("Bearer ", "")
    
    # 2. Identificação do Agente via DB (Zero-Trust)
    budget = await get_budget_status(api_key)
    if not budget:
        return JSONResponse(status_code=401, content={"error": "Unauthorized: Key not registered"})
        
    # 3. Barreira Financeira Pre-flight
    if budget["max_budget"] > 0 and budget["current_spend"] >= budget["max_budget"]:
        return JSONResponse(status_code=429, content={"error": "Budget Exceeded", "agent": budget["key_alias"]})

    cached = tasks_payload_cache.pop(task_id, None)
    if cached:
        payload = cached["payload"]
        agent_alias = cached["agent_alias"]
    else:
        agent_alias = budget["key_alias"]
        if text:
            payload = {"messages": [{"role": "user", "content": text}]}
        else:
            payload = {"messages": []}
            
    return StreamingResponse(
        neural_stream_generator(task_id, payload, agent_alias=agent_alias, recursion_depth=0),
        media_type="text/event-stream"
    )

# ═══════════════════════════════════════════════════════════
# [SISTEMA NERVOSO] Rota SSE do SwarmBus
# ═══════════════════════════════════════════════════════════
@app.get("/stream/swarm")
async def stream_swarm(request: Request):
    """
    Consome o generator in-memory do Redis para cuspir telemetria 
    em tempo real para a IDE (formato O(1) Data JSON Strict).
    Garante encerramento imediato via is_disconnected().
    """
    async def sse_wrapper():
        async for msg in swarm_bus.subscribe_status():
            if await request.is_disconnected():
                break
            yield f"data: {msg}\n\n"
    
    return StreamingResponse(sse_wrapper(), media_type="text/event-stream")

# ═══════════════════════════════════════════════════════════
# [TITANIUM BUDGET LAYER] Webhook Receiver
# ═══════════════════════════════════════════════════════════
@app.post("/v1/budget/webhook")
async def litellm_webhook(request: Request):
    try:
        payload = await request.json()
        print(f"\n[WEBHOOK DEBUG] Payload Recebido: {json.dumps(payload, indent=2)}")
        
        cost = payload.get("response_cost", 0.0)
        user_alias = payload.get("user", "UNKNOWN")
        
        print(f"[WEBHOOK DEBUG] Extraído: user={user_alias}, cost={cost}")
        
        if cost and cost > 0:
            try:
                await add_spend_by_alias(user_alias, float(cost))
                print(f"[WEBHOOK DEBUG] Sucesso ao atualizar banco para {user_alias}")
            except Exception as sql_e:
                print(f"[WEBHOOK DEBUG] ERRO SQLITE AO SALVAR: {sql_e}")
                sys.stderr.write(f"[SQLITE_FAIL] {sql_e}\n")
        
        return {"status": "ok", "cost_recorded": cost}
    except Exception as e:
        print(f"[WEBHOOK DEBUG] ERRO CRÍTICO NO WEBHOOK: {e}")
        sys.stderr.write(f"[BUDGET_WEBHOOK_FAIL] Erro: {e}\n")
        return {"status": "error", "message": str(e)}

# ═══════════════════════════════════════════════════════════
# [SOVEREIGN PROXY] Interceptador Universal V1
# ═══════════════════════════════════════════════════════════
import httpx

@app.post("/v1/{path:path}")
async def litellm_proxy(path: str, request: Request):
    """
    Proxy reverso soberano. Intercepta embeddings e completions.
    Aplica o Blocker Financeiro antes de repassar ao LiteLLM (Porta 4000).
    """
    # 1. Identificação do Agente via Header
    api_key = request.headers.get("Authorization", "").replace("Bearer ", "")
    
    # 2. Identificação do Agente via DB (Zero-Trust)
    budget = await get_budget_status(api_key)
    
    if not budget:
        # Se a chave não existe no cofre, bloqueio imediato (Zero-Trust)
        return JSONResponse(status_code=401, content={"error": "Unauthorized: Key not registered", "agent": "UNKNOWN"})

    agent_alias = budget["key_alias"]
    
    # 3. Barreira Financeira Pre-flight
    if budget["max_budget"] > 0 and budget["current_spend"] >= budget["max_budget"]:
        return JSONResponse(status_code=429, content={"error": "Budget Exceeded", "agent": agent_alias})

    try:
        # 3. Repasse ao LiteLLM Hub
        body = await request.json()
        # Injeta o 'user' para que o Webhook volte com a identidade correta
        body["user"] = agent_alias
        
        ports_to_try = [4000]
        resp = None
        
        async with httpx.AsyncClient(timeout=60.0) as client:
            for port in ports_to_try:
                url = f"http://127.0.0.1:{port}/v1/{path}"
                try:
                    resp = await client.post(url, json=body)
                    break
                except (httpx.ConnectError, httpx.ConnectTimeout) as e:
                    sys.stderr.write(f"[PROXY_WARNING] Falha de conexao com LiteLLM na porta {port}: {e}\n")
            
            if resp is None:
                sys.stderr.write(f"[PROXY_FAIL] LiteLLM Hub Offline em todos os sockets\n")
                return JSONResponse(status_code=503, content={"error": "LiteLLM Hub is offline"})
                
            try:
                data = resp.json()
                return JSONResponse(status_code=resp.status_code, content=data)
            except:
                return Response(content=resp.text, status_code=resp.status_code)
    except Exception as e:
        sys.stderr.write(f"[PROXY_FATAL_OUTER] Erro: {e}\n")
        return JSONResponse(status_code=500, content={"error": str(e)})

# ═══════════════════════════════════════════════════════════
# [MULTIPOST CDP] Rota de Integração Social Automática
# ═══════════════════════════════════════════════════════════
@app.post("/api/v1/multipost")
async def handle_multipost(request: Request):
    """
    Recebe requisições JSON da IA para orquestração de posts via CDP.
    Joga o payload na fila do Redis para consumo do Worker Dedicado.
    Payload: {"profile": "Bunker 4", "platforms": ["twitter", "tiktok"], "text": "...", "media_path": "..."}
    """
    try:
        payload = await request.json()
        profile = payload.get("profile")
        if not profile:
            return JSONResponse(status_code=400, content={"status": "error", "message": "O campo 'profile' é obrigatório."})
            
        import redis
        # Delegação transacional FIFO (O Gateway não encosta no Playwright)
        r = redis.Redis(host="127.0.0.1", port=6379, decode_responses=True)
        r.rpush("multipost:queue", json.dumps(payload))
        
        return JSONResponse(status_code=202, content={"status": "queued", "message": "Payload enfileirado para o Worker."})
    except Exception as e:
        sys.stderr.write(f"[MULTIPOST_FAIL] Erro interno: {e}\n")
        return JSONResponse(status_code=500, content={"status": "error", "message": str(e)})

# ═══════════════════════════════════════════════════════════
# [FASE 4] ROTA CAUSAL GRAPH — Alimenta o Dashboard Cytoscape
# ═══════════════════════════════════════════════════════════

@app.get("/api/causal/graph")
async def causal_graph(hours: int = 2):
    """
    Lê os eventos das últimas N horas do causal_memory.db e retorna JSON
    compatível com Cytoscape.js {nodes, edges}.
    """
    from core.services.causal_memory import get_recent
    loop = asyncio.get_running_loop()
    rows = await loop.run_in_executor(None, lambda: get_recent(hours))

    nodes = []
    raw_edges = []
    valid_node_ids = set()

    for r in rows:
        eid = r["event_id"]
        pid = r.get("previous_event_id")
        reason = r.get("refactor_reason") or "evento"
        sha    = r.get("sha256", "")
        chunk  = r.get("chunk_id", "")

        # Tipo do nó: mutation se houve refator, creation caso contrário
        ntype = "mutation" if reason == "content_mutation" else "creation"
        label = chunk.split("/")[-1][:20] if chunk else eid[:8]

        if eid not in valid_node_ids:
            nodes.append({"data": {"id": eid, "label": label, "sha": sha, "type": ntype}})
            valid_node_ids.add(eid)

        if pid:
            raw_edges.append({"data": {"source": pid, "target": eid}})

    # Filtragem Absoluta (Two-Pass): Previne arestas órfãs que crashariam o Cytoscape
    edges = [e for e in raw_edges if e["data"]["source"] in valid_node_ids and e["data"]["target"] in valid_node_ids]

    return JSONResponse({"nodes": nodes, "edges": edges})

@app.get("/api/causal/expand/{node_id}")
async def causal_expand(node_id: str):
    """Rota de expansão Lazy Fetch. Ouro SOTA (Fase 5)."""
    from core.services.causal_memory import get_neighbors
    loop = asyncio.get_running_loop()
    rows = await loop.run_in_executor(None, lambda: get_neighbors(node_id))
    
    nodes = []
    edges = []
    
    for r in rows:
        eid = r["event_id"]
        pid = r.get("previous_event_id")
        reason = r.get("refactor_reason") or "evento"
        sha    = r.get("sha256", "")
        chunk  = r.get("chunk_id", "")
        ntype = "mutation" if reason == "content_mutation" else "creation"
        label = chunk.split("/")[-1][:20] if chunk else eid[:8]
        
        nodes.append({"data": {"id": eid, "label": label, "sha": sha, "type": ntype}})
        if pid:
            edges.append({"data": {"source": pid, "target": eid}})
            
    return JSONResponse({"nodes": nodes, "edges": edges})

# ═══════════════════════════════════════════════════════════
# [V261.00-S] MOTOR DE ARBITRAGEM ESTRUTURAL (CROSS-HEDGE TRADOVATE)
# Doutrina: Sovereign Mutex | Pre-Flight Auth | Zero I/O no Strike
# ═══════════════════════════════════════════════════════════

class HedgeStrikePayload(BaseModel):
    symbol: str = "MNQU4"
    base_qty: int = 1
    limit_price_a: float
    limit_price_b: float
    time_in_force: str = "IOC"
    force_strike: bool = False

_sovereign_hedge_mutex = asyncio.Lock()
_client_lucid = None
_client_fff = None

def _get_tradovate_clients():
    global _client_lucid, _client_fff
    if _client_lucid is None:
        from scripts.op_churn.tradovate_client import TradovateClient
        _client_lucid = TradovateClient(
            account_name="LUCID",
            base_url=os.getenv("TRADOVATE_URL", "https://live.tradovateapi.com/v1"),
            username=os.getenv("TRADOVATE_LUCID_NAME") or os.getenv("TRADOVATE_LUCID_USER", ""),
            password=os.getenv("TRADOVATE_LUCID_PASSWORD") or os.getenv("TRADOVATE_LUCID_PASS", ""),
            app_id=os.getenv("TRADOVATE_LUCID_APP_ID", "NeuralClawCrossHedge"),
            app_version=os.getenv("TRADOVATE_LUCID_APP_VERSION", "1.0"),
            cid=int(os.getenv("TRADOVATE_LUCID_CID", "0") or 0),
            sec=os.getenv("TRADOVATE_LUCID_SEC", ""),
            account_id=os.getenv("TRADOVATE_LUCID_ACCOUNT_ID", ""),
            access_token=os.getenv("TRADOVATE_LUCID_TOKEN", ""),
            proxy_url=None
        )
        _client_fff = TradovateClient(
            account_name="FFF",
            base_url=os.getenv("TRADOVATE_URL", "https://live.tradovateapi.com/v1"),
            username=os.getenv("TRADOVATE_FFF_NAME") or os.getenv("TRADOVATE_FFF_USER", ""),
            password=os.getenv("TRADOVATE_FFF_PASSWORD") or os.getenv("TRADOVATE_FFF_PASS", ""),
            app_id=os.getenv("TRADOVATE_FFF_APP_ID", "NeuralClawCrossHedge"),
            app_version=os.getenv("TRADOVATE_FFF_APP_VERSION", "1.0"),
            cid=int(os.getenv("TRADOVATE_FFF_CID", "0") or 0),
            sec=os.getenv("TRADOVATE_FFF_SEC", ""),
            account_id=os.getenv("TRADOVATE_FFF_ACCOUNT_ID", ""),
            access_token=os.getenv("TRADOVATE_FFF_TOKEN", ""),
            proxy_url=os.getenv("SOCKS5_PROXY_URL", None)
        )
    return _client_lucid, _client_fff

@app.post("/api/hedge_strike")
async def hedge_strike(payload: HedgeStrikePayload):
    """
    [STRIKE ATÔMICO CROSS-HEDGE]
    Executa posições opostas em Lucid e FFF com proteção de Slippage, Auth e EOD.
    """
    if _sovereign_hedge_mutex.locked():
        return JSONResponse(status_code=429, content={"status": "rejected", "error": "Sovereign Mutex ativo. Strike em andamento."})

    async with _sovereign_hedge_mutex:
        from scripts.op_churn.hedge_guard import check_macro_blackout, validate_eod_drawdown_for_strike, get_asymmetric_ratio, check_data_staleness
        
        # 0. GATE 0: CIRCUIT BREAKER DE LATÊNCIA TEMPORAL (12H)
        is_fresh, fresh_msg = check_data_staleness(max_age_seconds=43200)
        if not is_fresh and not payload.force_strike:
            asyncio.create_task(_emit_strike_radio("CIRCUIT_BREAKER", 0, 0, 0, 0, alert_msg=fresh_msg))
            return JSONResponse(status_code=423, content={
                "status": "locked",
                "gate": "circuit_breaker_staleness",
                "reason": fresh_msg
            })

        # 1. GATE 1: Validação de Calendário Macro (Prevenção de Slippage)
        is_blackout, macro_msg = check_macro_blackout(window_minutes=15)
        if is_blackout and not payload.force_strike:
            return JSONResponse(status_code=409, content={"status": "aborted", "gate": "macro_calendar", "reason": macro_msg})

        # 2. GATE 2: Validação EOD Drawdown (Leitura Direta da RAM O(1))
        eod_ok, eod_msg = validate_eod_drawdown_for_strike(payload.base_qty)
        if not eod_ok and not payload.force_strike:
            return JSONResponse(status_code=422, content={"status": "aborted", "gate": "eod_drawdown", "reason": eod_msg})

        # 3. PRE-FLIGHT AUTH CHECK: Validação e Renovação Proativa de Token
        client_lucid, client_fff = _get_tradovate_clients()
        auth_lucid = await client_lucid.ensure_valid_token(min_ttl_seconds=600)
        auth_fff = await client_fff.ensure_valid_token(min_ttl_seconds=600)
        if not auth_lucid or not auth_fff:
            return JSONResponse(status_code=401, content={"status": "aborted", "gate": "pre_flight_auth", "reason": "Falha na renovação pré-strike do token Tradovate."})

        # 4. LEITURA O(1) SKFOLIO (Zero I/O no Caminho Crítico)
        asym_ratio = get_asymmetric_ratio()
        qty_b = max(1, int(round(payload.base_qty * asym_ratio)))

        t_start = time.perf_counter()

        # 5. DISPARO PERNA A (LUCID - Compra Direta)
        res_a = await client_lucid.place_marketable_limit_order(
            symbol=payload.symbol,
            qty=payload.base_qty,
            action="Buy",
            limit_price=payload.limit_price_a,
            time_in_force=payload.time_in_force
        )

        # 6. OPSEC JITTER ASSIMÉTRICO (0.6s a 1.2s)
        jitter_delay = round(random.uniform(0.6, 1.2), 3)
        await asyncio.sleep(jitter_delay)

        # 7. DISPARO PERNA B (FFF - Venda via SOCKS5)
        res_b = await client_fff.place_marketable_limit_order(
            symbol=payload.symbol,
            qty=qty_b,
            action="Sell",
            limit_price=payload.limit_price_b,
            time_in_force=payload.time_in_force
        )

        total_strike_ms = round((time.perf_counter() - t_start) * 1000, 2)

        # 8. EMISSÃO DE TELEMETRIA VIA RÁDIO TELEGRAM (:9333) EM BACKGROUND
        asyncio.create_task(_emit_strike_radio(payload.symbol, payload.base_qty, qty_b, total_strike_ms, jitter_delay))

        return JSONResponse({
            "status": "success",
            "strike_time_ms": total_strike_ms,
            "jitter_delay_s": jitter_delay,
            "perna_a_lucid": res_a,
            "perna_b_fff": res_b,
            "asymmetric_ratio": asym_ratio
        })

async def _emit_strike_radio(symbol: str, qty_a: int, qty_b: int, total_ms: float, jitter: float, alert_msg: str = ""):
    """Notificação assíncrona out-of-band via Telegram Bridge."""
    try:
        if alert_msg:
            msg = f"🚨 [CIRCUIT BREAKER LOCK] {alert_msg}"
        else:
            msg = f"[CROSS-HEDGE STRIKE] {symbol} | Lucid: Buy {qty_a} | FFF: Sell {qty_b} (SOCKS5) | Jitter: {jitter}s | Total: {total_ms}ms"
        from scripts.core.nc_comm_bus import swarm_bus
        await swarm_bus.publish("trading.strike", {"message": msg, "timestamp": time.time()})
    except Exception:
        pass

# ═══════════════════════════════════════════════════════════
# [V264.00-S] CONVERSATION MEMORY API — Antigravity Integration
# Busca semântica cross-session sobre conversas indexadas no ChromaDB
# ═══════════════════════════════════════════════════════════

@app.get("/api/memory/convo_search")
async def convo_search(q: str, n: int = 5):
    """
    Busca semântica em conversas passadas do Antigravity indexadas no ChromaDB.
    
    Parâmetros:
        q: query de busca (texto livre)
        n: número de resultados (default: 5)
    
    Retorna trechos de conversas relevantes para a query.
    Uso: curl localhost:4097/api/memory/convo_search?q=LiteLLM
    """
    try:
        import asyncio
        from scripts.core.services.chroma_repository import get_chroma_client

        db_path = os.path.join(BASE_DIR, "chroma_db").replace("\\", "/")

        def _search():
            client = get_chroma_client(db_path)
            col = client.get_collection("nc_convo_memory")
            results = col.query(query_texts=[q], n_results=min(n, col.count() or 1))
            docs = results.get("documents", [[]])[0]
            metas = results.get("metadatas", [[]])[0]
            return [
                {"content": doc, "metadata": meta}
                for doc, meta in zip(docs, metas)
            ]

        loop = asyncio.get_running_loop()
        results = await loop.run_in_executor(None, _search)

        return JSONResponse({
            "status": "ok",
            "query": q,
            "count": len(results),
            "results": results
        })
    except Exception as e:
        return JSONResponse(status_code=500, content={"status": "error", "error": str(e)})


@app.post("/api/memory/convo_ingest")
async def convo_ingest_trigger():
    """
    Dispara ingestão manual de conversas do Antigravity → ChromaDB.
    Útil para forçar indexação imediata sem esperar o cron de 30min.
    
    Uso: curl -X POST localhost:4097/api/memory/convo_ingest
    """
    try:
        from scripts.core.services.nc_convo_ingestor import run_ingestor_async
        result = await run_ingestor_async()
        return JSONResponse(result)
    except Exception as e:
        return JSONResponse(status_code=500, content={"status": "error", "error": str(e)})


@app.get("/api/memory/briefing")
async def get_active_briefing():
    """
    Retorna o briefing executivo ativo (últimas 3 conversas + pendências).
    Consumível por OpenCode, scripts de terminal, dashboards ou Telegram bridge.
    
    Uso: curl localhost:4097/api/memory/briefing
    """
    briefing_path = os.path.join(BASE_DIR, "memory", "ACTIVE_BRIEFING.md")
    if os.path.exists(briefing_path):
        try:
            with open(briefing_path, "r", encoding="utf-8") as f:
                content = f.read()
            return JSONResponse({
                "status": "ok",
                "briefing_path": briefing_path,
                "briefing": content
            })
        except Exception as e:
            return JSONResponse(status_code=500, content={"status": "error", "error": str(e)})
            
    # Se ainda não existe, tenta gerar on-the-fly
    try:
        from scripts.core.services.nc_convo_ingestor import generate_active_briefing
        content = generate_active_briefing(limit=3)
        return JSONResponse({
            "status": "ok",
            "generated_on_the_fly": True,
            "briefing": content
        })
    except Exception as e:
        return JSONResponse(status_code=404, content={"status": "not_found", "error": str(e)})


if __name__ == "__main__":
    sys.stdout.write(f"[BOOT] NeuralClaw FastAPI Daemon | Porta: 4097 | Engine SSE: LIGADA\n")
    uvicorn.run(app, host="127.0.0.1", port=4097)
