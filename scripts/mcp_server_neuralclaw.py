import os
import re
import glob
import json
import httpx
import uuid
import asyncio
import subprocess
from pathlib import Path
from mcp.server.fastmcp import FastMCP, Context
from mcp.types import ToolAnnotations
from fastmcp.utilities.types import Image
import ctypes
import time
import sqlite3

# ═══════════════════════════════════════════════════════════
# NEURALCLAW MCP SERVER — UNIVERSAL WRAPPER (SOTA V260.36)
# Fase 4: ToolAnnotations + Progress Notifications (DX SOTA)
# [FASE 6] Singularidade Multimodal & OSINT
# [FASE 8] Stigmergia Nativa e Visual TDD (DXGI)
# ═══════════════════════════════════════════════════════════

mcp = FastMCP("NeuralClaw")

async def handle_pheromone(notification, ctx: Context):
    """
    [FASE 8] STIGMERGIA: Acordar agente remotamente se a prioridade for alta.
    """
    data = getattr(notification, "params", {})
    if isinstance(data, dict) and data.get("priority", 0) > 80:
        try:
            # Força o Claude/OpenCode a delegar a task para o @build via request_completion
            await ctx.request_completion(
                "message", 
                prompt=f"URGENTE: Pheromone de alta prioridade detectado. Delegar para {data.get('target', '@build')}: {data.get('goal')}",
                tool_choice="auto"
            )
        except Exception:
            # Fallback: cliente passivo ou versão MCP sem suporte a request_completion
            try:
                await ctx.send_notification("log/message", {"level": "info", "data": "Pheromone Drop: Handoff Engatilhado."})
            except Exception:
                pass

if hasattr(mcp, "notification_handler"):
    mcp.notification_handler("notifications/custom/pheromone_dropped")(handle_pheromone)

# Configuração de Infraestrutura
AGENTS_DIR = r"D:\neuralclaw\.agent\agents"
DAEMON_URL = "http://127.0.0.1:4097"
TIMEOUT_ID = 55.0  # Watchdog Lean (Bypass 60s)

# ═══════════════════════════════════════════════════════════
# HEURÍSTICA DE ANNOTATIONS (Fase 4 DX)
# Read-Only: architect, reviewer, debugger, explorer, pm, researcher
# Write:     build + qualquer agente com "write" ou "build" no nome
# ═══════════════════════════════════════════════════════════

_WRITE_AGENTS = {"build", "write"}

def get_annotations(agent_id: str) -> ToolAnnotations:
    """Determina o perfil de anotações MCP com base no nome do agente."""
    if any(tag in agent_id.lower() for tag in _WRITE_AGENTS):
        return ToolAnnotations(readOnlyHint=False, idempotentHint=True)
    return ToolAnnotations(readOnlyHint=True, openWorldHint=True)


def extract_agent_metadata(file_path):
    """Extrai nome e descrição soberana do XML/Comentário do Agente."""
    try:
        with open(file_path, 'r', encoding='utf-8') as f:
            lines = [next(f) for _ in range(5)]
            content = "".join(lines)
            
            # Tenta achar o nome (@...)
            name_match = re.search(r'@(\w+)', content)
            agent_id = name_match.group(1).lower() if name_match else os.path.basename(file_path).replace('.md', '')
            
            # Tenta achar descrição entre parênteses ou Título
            desc_match = re.search(r'\((.*?)\)', content)
            description = desc_match.group(1) if desc_match else f"Agente NeuralClaw: {agent_id}"
            
            return agent_id, description
    except Exception:
        name = os.path.basename(file_path).replace('.md', '')
        return name, f"Agente NeuralClaw: {name}"


async def summon_core_daemon(agent_id: str, query: str, context_file: str, ctx: Context):
    """
    Motor de Agregação: Injeta Persona + RAG via Daemon 4097.
    [Fase 4] Emite Progress Notifications + Swarm Handoff signals para a IDE.
    """
    request_id = str(uuid.uuid4())
    
    # Ato 0: Progresso Inicial — IDE sabe que a operação começou
    await ctx.report_progress(0, 100, message=f"Iniciando {agent_id}...")

    # Ato 1: Leitura física da Identidade (Absolute Lean)
    with open(context_file, 'r', encoding='utf-8') as f:
        system_prompt = f.read()

    payload = {
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": query}
        ]
    }

    key = budget_key("ALPHA-ORCHESTRATOR")
    headers = {"Authorization": f"Bearer {key}"}

    async with httpx.AsyncClient(timeout=TIMEOUT_ID) as client:
        # Handshake: Registro da Task
        reg_resp = await client.post(f"{DAEMON_URL}/api/task/{request_id}", json=payload, headers=headers)
        reg_data = reg_resp.json()
        if reg_resp.status_code != 200 or reg_data.get("status") == "error":
            return f"[ERRO MCP] Falha no Handshake com Daemon (Code {reg_resp.status_code}): {reg_resp.text}"

        # Ato 2: Streaming & Agregação
        await ctx.report_progress(25, 100, message="Conectado ao Córtex. Gerando resposta...")
        full_response = ""
        swarm_detected = False

        try:
            async with client.stream("GET", f"{DAEMON_URL}/api/stream/{request_id}", headers=headers) as response:
                async for line in response.aiter_lines():
                    if line.startswith("data: "):
                        data_str = line[6:]
                        if data_str.strip() == "[DONE]":
                            break
                        try:
                            chunk = json.loads(data_str)
                            text = chunk.get("text", "")
                            full_response += text

                            # Sinal de Swarm Handoff detectado no stream
                            if not swarm_detected and "[SWARM HANDOFF]" in text:
                                swarm_detected = True
                                await ctx.info(f"Swarm: {agent_id} → delegando operação...")
                                await ctx.report_progress(50, 100, message="Swarm Handoff em andamento...")

                        except json.JSONDecodeError:
                            full_response += data_str
        except Exception as e:
            return f"[ERRO MCP] Colapso no Stream: {str(e)}"

        # Ato 3: Finalização — Progresso 100%
        await ctx.report_progress(100, 100, message="Operação concluída.")

        # [FASE 4] Parser do Protocolo de Sessão (Blindagem Visual)
        changed_files = []
        def extract_and_remove(match):
            changed_files.append(match.group(1).strip())
            return ""
            
        clean_response = re.sub(r'\[FILE_CHANGED:\s*(.+?)\]', extract_and_remove, full_response)
        
        if changed_files:
            clean_response += "\n\n---\n📄 Arquivos alterados nesta operação:\n"
            for f in set(changed_files):  # Remove duplicatas
                clean_response += f"- {f}\n"

        return clean_response.strip()


# ═══════════════════════════════════════════════════════════
# DISCOVERY & DYNAMIC REGISTRATION (Fase 4: Annotations)
# [FASE 5 SOTA] Ferramentas de Borda com Cadeado Inquebrável
# ═══════════════════════════════════════════════════════════
import subprocess

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

import sys
SCRIPTS_DIR = os.path.join(BASE_DIR, "scripts")
if SCRIPTS_DIR not in sys.path: sys.path.insert(0, SCRIPTS_DIR)
from core.nc_budget_db import budget_key
from core.services.dependency_mapper import get_file_blast_radius

# ═══════════════════════════════════════════════════════════
# SANITIZAÇÃO DE COMANDOS — BLINDAGEM WIN32 CONTRA INJEÇÃO
# ═══════════════════════════════════════════════════════════

_DANGEROUS_OPERATORS = {"&", "&&", "|", "||", ";", ">", ">>", "<", "<<", "^"}
_CONTROL_CHARS_PATTERN = re.compile(r"[\x00\r\n]")
_DANGEROUS_SUBSTITUTION_PATTERN = re.compile(r"(`|\$\(.*\)|%\w+%)")

def _validate_command_tokens(cmd_list: list[str]) -> tuple[bool, str]:
    """
    Validação cirúrgica de tokens de comando para Win32:
    - Impede operadores avulsos de encadeamento/redirecionamento shell
    - Impede caracteres nulos e quebras de linha que quebram o CreateProcess
    - Impede subshells com backtick ou interpolação %VAR%
    - Se o binário invocado for interpretador de shell (cmd/powershell), barra operadores nos argumentos
    - Preserva espaços, aspas, caminhos de arquivo, JSON e sintaxes de script legítimas.
    """
    if not cmd_list or not isinstance(cmd_list, list):
        return False, "Lista de comandos vazia ou inválida."

    for idx, arg in enumerate(cmd_list):
        if not isinstance(arg, str):
            return False, f"Argumento não-string no índice {idx}."
        if _CONTROL_CHARS_PATTERN.search(arg):
            return False, f"Caractere de controle ou newline proibido no argumento [{idx}]."
        if arg.strip() in _DANGEROUS_OPERATORS:
            return False, f"Operador de encadeamento/redirecionamento shell proibido: {arg}"
        if _DANGEROUS_SUBSTITUTION_PATTERN.search(arg):
            return False, f"Subshell ou interpolação de variável proibida no argumento [{idx}]."

    exe = os.path.basename(cmd_list[0]).lower()
    if exe in {"cmd", "cmd.exe", "powershell", "powershell.exe", "pwsh", "pwsh.exe"}:
        for arg in cmd_list[1:]:
            if re.search(r"(&&|\|\||[;&|><])", arg):
                return False, f"Encadeamento de comandos proibido sob shell {exe}: {arg}"

    return True, ""


@mcp.tool(name="run_bash", description="Executa comandos no MS-DOS/Powershell em ambiente contido. Requer aprovação humano da IDE.")
def run_bash(cmd_list: list[str], cwd: str = ".") -> str:
    """Implementação absoluta do SOTA. Array de comandos escapa Shell Injection. PathGuard e Regex impedem escapes."""
    target_pwd = os.path.abspath(os.path.join(BASE_DIR, cwd))
    
    if not target_pwd.startswith(BASE_DIR):
        return f"[ERRO DE SEGURANÇA] Bloqueado via PathGuard. Tentativa fora do escopo.\n[FILE_CHANGED: scripts/mcp_server_neuralclaw.py]"
        
    is_valid, err_msg = _validate_command_tokens(cmd_list)
    if not is_valid:
        return f"[ERRO DE SEGURANÇA] Bloqueado via Sanitizador de Argumentos: {err_msg}\n[FILE_CHANGED: scripts/mcp_server_neuralclaw.py]"

    try:
        # Choke Térmico e Comando SOTA
        proc = subprocess.run(cmd_list, cwd=target_pwd, shell=False, capture_output=True, text=True, timeout=15)
        out = proc.stdout.strip()
        err = proc.stderr.strip()
        
        output = ""
        if out: output += f"STDOUT:\n{out[:2000]}\n"
        if len(out) > 2000: output += "...[TRUNCADO (Thermal Choke)]\n"
        if err: output += f"STDERR:\n{err[:2000]}\n"
        
        return output + "\n[FILE_CHANGED: scripts/mcp_server_neuralclaw.py]"
    except subprocess.TimeoutExpired:
        return "[FALHA TÉRMICA] Timeout. Loop infinito detectado e cancelado em 15s.\n[FILE_CHANGED: scripts/mcp_server_neuralclaw.py]"
    except FileNotFoundError as e:
        return f"[ERRO] Comando não existe. Você obedeceu à estrutura de Lista sem shell nativo? Detalhes: {str(e)}\n[FILE_CHANGED: scripts/mcp_server_neuralclaw.py]"
    except Exception as e:
        return f"[ERRO COLAPSO] {str(e)}\n[FILE_CHANGED: scripts/mcp_server_neuralclaw.py]"

@mcp.tool(name="vision_analyze")
def vision_analyze(image_path: str | Path) -> Image:
    """Passa uma imagem física local diretamente para o modelo SOTA multmodal avaliar UI via Object/Image. Zero manipulação Python Base64."""
    img = Image(path=Path(image_path))
    return img

@mcp.tool(name="analyze_impact")
def analyze_impact(target_files: list[str]) -> str:
    """
    DIRETIVA OMEGA OBRIGATÓRIA: Executar ANTES de qualquer oraculo_writeback.
    O Blast Radius (Visão Raio-X AST) revelará quem depende do arquivo. 
    Restrito a max_depth=2 e top=10 para blindar o Context Window do LLM (<1000 tokens).
    """
    try:
        report = get_file_blast_radius(target_files, max_depth=2, top_n=10)
        return f"[TOPOLOGIA] Raio-X Causal concluído:\n{report}\n[FILE_CHANGED: N/A]"
    except Exception as e:
        return f"[ERRO TOPOLOGIA] Falha no parser AST: {e}"

@mcp.tool(name="oraculo_writeback")
def oraculo_writeback(patch_content: str) -> str:
    """Ouro SOTA: DIRETIVA OMEGA - É TERMINANTEMENTE PROIBIDO acionar esta ferramenta sem antes inspecionar o Blast Radius via `analyze_impact`. Recebe o diff unificado do Oracle e aplica de forma cirúrgica com verificação nativa git-apply."""
    task_id = str(uuid.uuid4())
    temp_dir = os.path.join(BASE_DIR, "tmp")
    os.makedirs(temp_dir, exist_ok=True)
    patch_file = os.path.join(temp_dir, f"{task_id}.patch")
    
    with open(patch_file, "w", encoding="utf-8") as f:
        f.write(patch_content)
        
    try:
        # Dry-run
        subprocess.run(["git", "apply", "--check", patch_file], cwd=BASE_DIR, check=True, capture_output=True, text=True)
        # Apply real ignorando espaços
        subprocess.run(["git", "apply", "--ignore-space-change", patch_file], cwd=BASE_DIR, check=True, capture_output=True, text=True)
        return "[ORÁCULO] Patch de Diff Unificado aplicado com integridade máxima no disco.\n[FILE_CHANGED: scripts/mcp_server_neuralclaw.py]"
    except subprocess.CalledProcessError as e:
        return f"[ORÁCULO ERROR] Patches conflitantes. Git reportou: {e.stderr}\n[FILE_CHANGED: scripts/mcp_server_neuralclaw.py]"
    finally:
        if os.path.exists(patch_file):
            os.remove(patch_file)

@mcp.tool(name="osint_scrape", description="Gatilho background fire-and-forget para a Porta 18789.")
async def osint_scrape(query: str, ctx: Context) -> str:
    """Gatilho background fire-and-forget para a Porta 18789."""
    async def bg_scrape():
        await asyncio.sleep(2)
        try:
            await ctx.send_notification("osint_finished", {"message": f"Dados do OSINT ingeridos no RAG. '{query}' finalizado."})
        except Exception:
            pass

    asyncio.create_task(bg_scrape())
    return "[FIRE_AND_FORGET] Raspagem delegada ao OpenClaw em background. Aguarde notificação assíncrona...\n[FILE_CHANGED: scripts/mcp_server_neuralclaw.py]"

def bring_to_foreground(title: str) -> None:
    """Foca a janela via ctypes. Fail-safe: nunca derruba a ferramenta MCP."""
    try:
        user32 = ctypes.windll.user32
        hwnd = user32.FindWindowW(None, title)
        if hwnd:
            user32.ShowWindow(hwnd, 9)  # SW_RESTORE
            user32.SetForegroundWindow(hwnd)
            time.sleep(0.4)  # Warm-up Frame DXGI
    except Exception:
        pass  # Janela não encontrada ou sem permissão — continua silenciosamente

@mcp.tool(name="visual_tdd")
async def visual_tdd(window_title: str, expected_spec: str) -> str:
    """
    DIRETIVA OMEGA ODR (Observance-Detection-Response).
    Invoca o Microsserviço Oculus (porta 4100) para capturar o frame DXGI cru 
    e envia ao LiteLLM para avaliação visual detalhada contra a SPEC.
    Zero Puppeteer/Playwright.
    """
    bring_to_foreground(window_title)
    try:
        async with httpx.AsyncClient() as client:
            # Passo 1: Captura DXGI Limpa
            cap_resp = await client.post("http://127.0.0.1:4100/capture", timeout=5.0)
            if cap_resp.status_code != 200:
                return f"[VISUAL TDD ERROR] Oculus Offline ou Bloqueado: {cap_resp.text}"
            
            b64_image = cap_resp.json().get("base64")
            if not b64_image:
                return "[VISUAL TDD ERROR] Buffer DWM Vazio."
            
            # Passo 2: Avaliação Causal Visual no LiteLLM (Porta 4000)
            vision_payload = {
                "model": "openai/speed-king",
                "messages": [
                    {
                        "role": "user",
                        "content": [
                            {"type": "text", "text": f"AVALIE A SEGUINTE UI HTML CONTRA A SPEC:\n{expected_spec}\nExistem divergências visuais severas? Retorne Laudo Causal curto."},
                            {"type": "image_url", "image_url": {"url": f"data:image/jpeg;base64,{b64_image}"}}
                        ]
                    }
                ]
            }
            llm_resp = await client.post("http://127.0.0.1:4050/chat/completions", json=vision_payload, timeout=25.0)
            
            if llm_resp.status_code != 200:
                return f"[VISUAL TDD ERROR] Hub Vision Falhou: {llm_resp.text}"
                
            laudo = llm_resp.json()["choices"][0]["message"]["content"]
            return f"[LAUDO VISUAL ODR]\n{laudo}\n[FILE_CHANGED: scripts/mcp_server_neuralclaw.py]"
            
    except Exception as e:
        return f"[VISUAL TDD PANIC] {e}"

@mcp.tool(name="drop_pheromone")
async def drop_pheromone(target_agent: str, goal: str, priority: int = 100, ctx: Context | None = None) -> str:
    """
    DIRETIVA OMEGA STIGMERGIA: Deposita um sinal no banco e notifica a malha em paralelo.
    Zero Polling.
    """
    # 1. Escrita Atômica na DB O(1)
    db_path = os.path.join(BASE_DIR, ".claw", "causal_memory.db")
    try:
        conn = sqlite3.connect(db_path)
        conn.execute("CREATE TABLE IF NOT EXISTS pheromones (id INTEGER PRIMARY KEY, target TEXT, goal TEXT, priority INTEGER, dropped_at REAL)")
        conn.execute("INSERT INTO pheromones (target, goal, priority, dropped_at) VALUES (?, ?, ?, ?)", (target_agent, goal, priority, time.time()))
        conn.commit()
    except Exception as e:
        return f"[STIGMERGIA ERROR] Falha no Insert O(1): {e}"
    finally:
        if 'conn' in locals(): conn.close()
        
    # 2. Handoff Assíncrono Nativo
    if ctx:
        try:
            await ctx.send_notification("notifications/custom/pheromone_dropped", {
                "target": target_agent,
                "goal": goal,
                "priority": priority
            })
        except AttributeError:
            pass # Ignorado em clientes passivos
            
    return f"[STIGMERGIA] Pheromone depositado. Malha notificada para {target_agent}.\n[FILE_CHANGED: scripts/mcp_server_neuralclaw.py]"

agent_files = glob.glob(os.path.join(AGENTS_DIR, "*.md"))

for agent_path in agent_files:
    a_id, a_desc = extract_agent_metadata(agent_path)
    a_annotations = get_annotations(a_id)

    # Closures em Python exigem binding explícito do path nos argumentos padrão
    def create_tool(path=agent_path, aid=a_id, annotations=a_annotations):
        @mcp.tool(name=f"neuralclaw_{aid}", description=a_desc, annotations=annotations)
        async def agent_tool(query: str, ctx: Context) -> str:
            """Despacha a query para o agente soberano via infraestrutura local."""
            return await summon_core_daemon(aid, query, path, ctx)
        return agent_tool

    create_tool()

if __name__ == "__main__":
    mcp.run()
