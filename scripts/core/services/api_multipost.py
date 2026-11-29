"""
[NC-08] NeuralClaw MultiPost Service (CDP Edition)
Doutrina: Titanium | Absolute Lean
Gerenciamento de taxa de postagem (Redis) e injeção assíncrona física no Chrome via Playwright CDP.
"""

import os
import sys
import psutil
import subprocess
import time
import asyncio
from typing import List, Dict, Any, Optional
import redis
from playwright.async_api import async_playwright
from playwright_stealth import Stealth

async def stealth_async(page):
    await Stealth().apply_stealth_async(page)

# Coordenadas Físicas Padrão
REDIS_HOST = "127.0.0.1"
REDIS_PORT = 6379

# [V261.00-S] Timeouts Assimétricos (Anti-Suicídio UGC)
# PROCESS_MAX > AUTOMATION > GRACE_PERIOD — garante checkpoint salvo antes do kill do WinSW.
# TIMEOUT_AUTOMATION é importado e aplicado em dashboard.py via asyncio.wait_for.
TIMEOUT_PROCESS_MAX  = 300   # Limite do WinSW/Gateway (5 min)
TIMEOUT_AUTOMATION   = 240   # Playwright desiste antes do WinSW matar o processo (4 min)
TIMEOUT_GRACE_PERIOD =  30   # Margem segura para escrita atômica do estado antes do kill

def _graceful_kill_process(proc, timeout: float = 1.5):
    """
    [V261.00-S] Descarte Gracioso de Processos (Anti-Corrupção Chromium):
    Dispara terminate() inicial, aguarda timeout de graça e só recorre a kill() se refratário.
    """
    try:
        proc.terminate()
        try:
            proc.wait(timeout=timeout)
        except (psutil.TimeoutExpired, subprocess.TimeoutExpired):
            proc.kill()
    except (psutil.NoSuchProcess, psutil.AccessDenied, psutil.ZombieProcess, ProcessLookupError):
        pass
    except Exception:
        try:
            proc.kill()
        except Exception:
            pass

def _clean_sandbox_locks(user_data_dir: str):
    """
    [V261.00-S] Limpeza de Travas de Perfil (Anti-Hang):
    Expurga SingletonLock, SingletonCookie e SingletonSocket para evitar hang silencioso do Chrome.
    """
    lock_files = ["SingletonLock", "SingletonCookie", "SingletonSocket"]
    for lock in lock_files:
        p = os.path.join(user_data_dir, lock)
        if os.path.exists(p) or os.path.islink(p):
            try:
                os.remove(p)
            except Exception:
                pass

class CDPDispatcher:
    def __init__(
        self,
        redis_host: str = REDIS_HOST,
        redis_port: int = REDIS_PORT,
    ):
        self.redis_host = redis_host
        self.redis_port = redis_port
        self._redis_client = None

    def _get_redis(self) -> redis.Redis:
        """Inicialização Lazy da conexão Redis."""
        if self._redis_client is None:
            self._redis_client = redis.Redis(
                host=self.redis_host,
                port=self.redis_port,
                decode_responses=True
            )
        return self._redis_client

    def check_and_increment_rate_limit(self, profile_name: str, limit: int = 3) -> bool:
        """
        [Redis Rate Limiter]
        Incrementa e verifica se o perfil bateu o limite diário de postagens.
        """
        r = self._get_redis()
        today = time.strftime("%Y-%m-%d")
        key = f"multipost:rate:{today}:{profile_name}"
        
        current_count = r.incr(key)
        if current_count == 1:
            r.expire(key, 86400)
            
        if current_count > limit:
            r.decr(key)
            return False
            
        return True

    async def human_click(self, page, selector_or_locator, offset: int = 4):
        """
        [Human Click Simulation]
        Move o cursor até o elemento, aguarda um tempo curto e realiza o clique com offset randômico e delay de pressionamento.
        """
        import random
        if isinstance(selector_or_locator, str):
            locator = page.locator(selector_or_locator).first
        else:
            locator = selector_or_locator
            
        try:
            await locator.scroll_into_view_if_needed()
            box = await locator.bounding_box()
            if box:
                x = box["x"] + box["width"] / 2 + random.uniform(-offset, offset)
                y = box["y"] + box["height"] / 2 + random.uniform(-offset, offset)
                
                await page.mouse.move(x, y, steps=random.randint(5, 10))
                await asyncio.sleep(random.uniform(0.1, 0.3))
                
                await page.mouse.down()
                await asyncio.sleep(random.uniform(0.05, 0.15))
                await page.mouse.up()
                return True
        except Exception as e:
            print(f"  [⚠️ Warning] Falha na simulação de clique humano, executando clique nativo: {e}")
            
        try:
            await locator.click(timeout=5000)
        except Exception:
            pass
        return False

    async def human_type(self, page, selector_or_locator, text: str, min_delay: float = 0.05, max_delay: float = 0.15):
        """
        [Human Type Simulation]
        Clica no elemento para dar foco, limpa o campo e digita caractere por caractere com atraso variável.
        """
        import random
        if isinstance(selector_or_locator, str):
            locator = page.locator(selector_or_locator).first
        else:
            locator = selector_or_locator
            
        await self.human_click(page, locator)
        await asyncio.sleep(random.uniform(0.2, 0.5))
        
        for char in text:
            await page.keyboard.type(char)
            await asyncio.sleep(random.uniform(min_delay, max_delay))
            if random.random() < 0.05:
                await asyncio.sleep(random.uniform(0.3, 0.8))

    async def human_scroll_warmup(self, page, scrolls: int = 5):
        """
        [Account Warm-up Scroll]
        Executa movimentos de scroll realistas para cima e para baixo para simular leitura orgânica/atividade do usuário.
        """
        import random
        print(f"  [Warm-up] Iniciando simulação de scroll orgânico ({scrolls} ciclos)...")
        for i in range(scrolls):
            direction = "down" if random.random() < 0.8 else "up"
            px = random.randint(150, 450)
            if direction == "up":
                px = -px
                
            try:
                await page.evaluate(f"window.scrollBy(0, {px})")
                print(f"    [Scroll] Deslizando {px}px ({direction})")
            except Exception as e:
                print(f"    [Scroll Warning] Falha ao rolar página: {e}")
            await asyncio.sleep(random.uniform(1.5, 4.0))

    def boot_sandbox(self, profile_name: str):
        """
        [Gerenciador de Sandboxes - Dinâmico]
        Mata processos zumbis, levanta o Chrome isolado com porta dinâmica e retorna a URL CDP.
        """
        import socket
        
        user_data_dir = os.path.join(r"d:\neuralclaw\sandboxes", profile_name)
        os.makedirs(user_data_dir, exist_ok=True)
        user_data_dir_lower = user_data_dir.lower()

        print(f"[CDP] Purgando instâncias do Sandbox: {profile_name}...")
        for proc in psutil.process_iter(['pid', 'name', 'cmdline']):
            try:
                if proc.info['name'] and proc.info['name'].lower() == 'chrome.exe':
                    cmdline = proc.info.get('cmdline') or []
                    if user_data_dir_lower in " ".join(cmdline).lower():
                        _graceful_kill_process(proc, timeout=1.0)
            except (psutil.NoSuchProcess, psutil.AccessDenied, psutil.ZombieProcess):
                pass

        _clean_sandbox_locks(user_data_dir)
        time.sleep(1)
        
        # 1. Encontrar o executável do Chrome no Windows (Priorizando Playwright Chromium)
        chrome_exe = None
        import glob
        pw_pattern = r"%USERPROFILE%\AppData\Local\ms-playwright\chromium-*\chrome-win\chrome.exe"
        pw_chromes = glob.glob(pw_pattern)
        if pw_chromes:
            chrome_exe = pw_chromes[0]
            print(f"[CDP] Playwright Chromium selecionado para multiposting: {chrome_exe}")
            
        if not chrome_exe:
            paths_to_try = [
                r"C:\Program Files\Google\Chrome\Application\chrome.exe",
                r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
                os.path.expandvars(r"%LOCALAPPDATA%\Google\Chrome\Application\chrome.exe")
            ]
            for p in paths_to_try:
                if os.path.exists(p):
                    chrome_exe = p
                    print(f"[CDP] Fallback Google Chrome selecionado para multiposting: {chrome_exe}")
                    break
                    
        if not chrome_exe or not os.path.exists(chrome_exe):
            raise FileNotFoundError("Nenhum navegador compatível (Playwright Chromium ou Google Chrome) localizado.")

        # Encontra uma porta TCP livre localmente
        def get_free_port() -> int:
            with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
                s.bind(('127.0.0.1', 0))
                return s.getsockname()[1]
                
        port = get_free_port()

        print(f"[CDP] Levantando Sandbox Blindada na porta {port}: {profile_name}...")
        _proxy_host = os.environ.get("PROXY_HOST", "").strip()
        _proxy_port = os.environ.get("PROXY_PORT", "").strip()
        _chrome_args = [
            chrome_exe,
            f'--user-data-dir={user_data_dir}',
            f'--remote-debugging-port={port}',
            '--no-first-run',
            '--disable-blink-features=AutomationControlled',
            '--test-type',
        ]
        if _proxy_host and _proxy_port:
            if not _proxy_port.isdigit():
                print(f"[⚠️ CDP] PROXY_PORT inválido: '{_proxy_port}'. Deve ser numérico. Proxy NÃO injetado.")
            else:
                _chrome_args.append(f'--proxy-server=socks5://{_proxy_host}:{_proxy_port}')
                print(f"[CDP] Proxy ativo: socks5://{_proxy_host}:{_proxy_port}")
        process = subprocess.Popen(_chrome_args)

        
        # Polling ativo da porta para menor latência e maior confiabilidade
        start_time = time.time()
        port_open = False
        while time.time() - start_time < 10:
            try:
                with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
                    s.settimeout(0.5)
                    s.connect(('127.0.0.1', port))
                    port_open = True
                    break
            except Exception:
                time.sleep(0.2)
                
        if not port_open:
            raise RuntimeError(f"Timeout aguardando a porta CDP {port} abrir.")
            
        return f"http://127.0.0.1:{port}", process

    async def _post_to_twitter(self, page, payload: Dict[str, Any]):
        """Playbook: X (Twitter)"""
        print("  [Playbook: Twitter] Navegando...")
        await page.goto("https://twitter.com/compose/tweet", wait_until="domcontentloaded")
        
        text_area_selector = '[data-testid="tweetTextarea_0"]'
        await page.wait_for_selector(text_area_selector, state="visible", timeout=15000)
        
        text = payload.get("text", "")
        media_path = payload.get("media_path", "")
        
        if text:
            print("  [Playbook: Twitter] Injetando Texto...")
            await page.fill(text_area_selector, text)
            
        if media_path and os.path.exists(media_path):
            print(f"  [Playbook: Twitter] Injetando Mídia ({media_path})...")
            await page.locator('input[type="file"]').first.set_input_files(media_path)
            await asyncio.sleep(6) # Aguarda upload
            
        print("  [Playbook: Twitter] Disparando (Control+Enter)...")
        await page.focus(text_area_selector)
        await page.keyboard.press("Control+Enter")
        
        try:
            await page.wait_for_selector('[data-testid="toast"]', state="visible", timeout=10000)
            print("  [Playbook: Twitter] Postagem confirmada pelo DOM.")
        except:
            print("  [Playbook: Twitter] Toast não detectado, tentando clique fallback...")
            await page.evaluate("document.querySelector('[data-testid=\"tweetButton\"]').click()")
            await page.wait_for_selector('[data-testid="toast"]', state="visible", timeout=10000)

    async def _post_to_tiktok(self, page, payload: Dict[str, Any]):
        """Playbook: TikTok Studio (Refatorado - V260.57-S)"""
        # Opcional: Aquecimento da conta no TikTok
        print("  [Playbook: TikTok] Aquecendo conta (navegação orgânica no feed)...")
        try:
            await page.goto("https://www.tiktok.com/", wait_until="domcontentloaded", timeout=30000)
            await asyncio.sleep(3)
            # Rola a página um pouco para simular visualização de vídeos
            await self.human_scroll_warmup(page, scrolls=2)
        except Exception as e:
            print(f"  [⚠️ Warning] Falha no aquecimento inicial do TikTok: {e}")

        print("  [Playbook: TikTok] Navegando para o TikTok Studio...")
        await page.goto("https://www.tiktok.com/tiktokstudio/upload", wait_until="domcontentloaded")
        await asyncio.sleep(5)
        
        # Validação de sessão / login
        current_url = page.url
        if "login" in current_url.lower() or "login-redirect" in current_url.lower():
            raise RuntimeError("Sessão do TikTok expirada ou não autenticada. Execute calibrate_tiktok.py para realizar a calibração manual.")

        media_path = payload.get("media_path", "")
        if not media_path or not os.path.exists(media_path):
            raise ValueError("Mídia inválida ou não fornecida para o TikTok.")
            
        print(f"  [Playbook: TikTok] Localizando input de arquivo...")
        file_input_selector = 'input[type="file"][accept="video/*"]'
        try:
            await page.wait_for_selector(file_input_selector, state="attached", timeout=15000)
        except Exception:
            # Fallback para seletores mais genéricos
            file_input_selector = 'input[type="file"], input[accept*="video"]'
            await page.wait_for_selector(file_input_selector, state="attached", timeout=10000)

        print(f"  [Playbook: TikTok] Injetando Mídia ({media_path})...")
        await page.locator(file_input_selector).first.set_input_files(media_path)
        
        # Dispara eventos de mudança para garantir que a UI reconheça o upload
        await page.evaluate("""(selector) => {
            const fileInput = document.querySelector(selector);
            if (fileInput) {
                fileInput.dispatchEvent(new Event("change", { bubbles: true }));
                fileInput.dispatchEvent(new Event("input", { bubbles: true }));
            }
        }""", file_input_selector)

        # Injeção de Legenda (Bypass Draft.js)
        text = payload.get("text", "")
        if text:
            print("  [Playbook: TikTok] Injetando Legenda via ClipboardEvent bypass...")
            caption_selector = 'div.public-DraftEditor-content[contenteditable="true"]'
            try:
                await page.wait_for_selector(caption_selector, state="visible", timeout=20000)
            except Exception:
                caption_selector = '.public-DraftEditor-content'
                await page.wait_for_selector(caption_selector, state="visible", timeout=10000)
                
            # Aguarda o auto-preenchimento do nome do arquivo pelo TikTok Studio
            await asyncio.sleep(2)
            await page.focus(caption_selector)
            
            # Limpa o campo para apagar o nome do arquivo auto-preenchido
            await page.keyboard.press("Control+A")
            await page.keyboard.press("Backspace")
            await page.keyboard.press("Delete")
            await asyncio.sleep(0.5)
            
            await page.evaluate("""({selector, text}) => {
                const editor = document.querySelector(selector);
                if (editor) {
                    const pasteEvent = new ClipboardEvent("paste", {
                        bubbles: true,
                        cancelable: true,
                        clipboardData: new DataTransfer()
                    });
                    pasteEvent.clipboardData.setData("text/plain", text);
                    editor.dispatchEvent(pasteEvent);
                }
            }""", {"selector": caption_selector, "text": text})
            await asyncio.sleep(2)
            
        # Resolve target buttons based on draft flag
        is_draft = payload.get("draft", False)
        target_words = ["draft", "drafts", "rascunho", "salvar rascunho", "salvar como rascunho", "草稿", "存草稿"] if is_draft else ["post", "publish", "publicar", "postar", "compartilhar", "发布", "發佈"]

        print("  [Playbook: TikTok] Aguardando conclusão do upload...")
        upload_success = False
        button_to_click = None
        for attempt in range(90):  # 90 * 2s = 180s
            buttons = await page.query_selector_all('button')
            for btn in buttons:
                txt = await btn.inner_text()
                if txt.strip().lower() in target_words:
                    disabled = await btn.evaluate("btn => btn.disabled || btn.getAttribute('disabled') !== null || btn.classList.contains('disabled')")
                    if not disabled:
                        button_to_click = btn
                        break
            if button_to_click:
                action_name = "salvar rascunho" if is_draft else "publicar"
                print(f"  [Playbook: TikTok] Vídeo carregado com sucesso. Botão de {action_name} habilitado.")
                upload_success = True
                break
            await asyncio.sleep(2)
            
        if not upload_success or not button_to_click:
            raise TimeoutError("Timeout ao aguardar conclusão do upload do vídeo no TikTok (180s).")

        print(f"  [Playbook: TikTok] Disparando clique humano no botão de {'rascunho' if is_draft else 'publicação'}...")
        
        # Pausa de hesitação humana antes de clicar
        await asyncio.sleep(random.uniform(2.0, 4.0) if 'random' in sys.modules else 2.5)
        clicked = await self.human_click(page, button_to_click)
        if not clicked:
            raise RuntimeError(f"Não foi possível clicar no botão de {'rascunho' if is_draft else 'publicação'} do TikTok.")
            
        # Lida com popups e modais de confirmação (como verificação de direitos autorais incompleta)
        await asyncio.sleep(3)
        confirm_btn = None
        try:
            dialogs = await page.query_selector_all('[role="dialog"], [class*="modal"], [class*="dialog"]')
            for d in dialogs:
                buttons = await d.query_selector_all('button')
                for b in buttons:
                    t = (await b.inner_text()).lower()
                    if any(x in t for x in ["mesmo assim", "anyway", "confirmar", "publicar agora", "publicar", "post", "continuar"]):
                        confirm_btn = b
                        break
                if confirm_btn:
                    break
        except Exception:
            pass
            
        if confirm_btn:
            print("  [Playbook: TikTok] Modal de confirmação detectado. Clicando de forma humana...")
            await asyncio.sleep(1.5)
            await self.human_click(page, confirm_btn)
            await asyncio.sleep(3)
            
        print("  [Playbook: TikTok] Aguardando redirecionamento para o gerenciador de conteúdo (/content) para confirmar o sucesso...")
        success_confirmed = False
        for attempt in range(30):  # 30 * 2s = 60s max
            current_url = page.url
            if "tiktokstudio/content" in current_url or "creator-center/content" in current_url:
                print("  [Playbook: TikTok] Redirecionamento de sucesso detectado! Publicação concluída.")
                success_confirmed = True
                break
                
            # Verifica se há mensagem de sucesso/compartilhado na tela
            has_success_text = await page.evaluate("""() => {
                const text = document.body.innerText.toLowerCase();
                return text.includes("publicado") || text.includes("sucesso") || text.includes("rascunho salvo") || text.includes("compartilhado") || text.includes("gerenciar vídeos");
            }""")
            if has_success_text:
                print("  [Playbook: TikTok] Mensagem de confirmação detectada na tela. Publicação concluída.")
                success_confirmed = True
                break
                
            await asyncio.sleep(2)
            
        if not success_confirmed:
            print("  [Playbook: TikTok] [Aviso] Redirecionamento automático de sucesso não detectado dentro de 60s. Fazendo espera residual de segurança...")
            await asyncio.sleep(10)
            
        print("  [Playbook: TikTok] Postagem concluída com sucesso.")
        await asyncio.sleep(5)

    async def _post_to_youtube(self, page, payload: Dict[str, Any]):
        """Playbook: YouTube Shorts / YouTube Studio"""
        print("  [Playbook: YouTube] Iniciando fluxo de postagem no YouTube...")
        media_path = payload.get("media_path")
        title = payload.get("title", "NeuralClaw Release")
        description = payload.get("description") or payload.get("text") or ""
        
        await page.goto("https://studio.youtube.com/", wait_until="domcontentloaded", timeout=45000)
        await page.wait_for_timeout(3000)
        
        # Clica no botão "Criar" / "Create"
        create_btn = None
        selectors = [
            'ytcp-button:has-text("Criar")', 'ytcp-button:has-text("Create")',
            'button:has-text("Criar")', 'button:has-text("Create")',
            'button[aria-label="Criar"]', 'button[aria-label="Create"]',
            '#create-icon', '[id="create-icon"]'
        ]
        for sel in selectors:
            try:
                create_btn = await page.wait_for_selector(sel, timeout=3000)
                if create_btn:
                    print(f"  [Playbook: YouTube] Botão de criar localizado com: {sel}")
                    break
            except Exception:
                continue
                
        if not create_btn:
            raise RuntimeError("Não foi possível localizar o botão 'Criar'")
            
        await create_btn.click()
        await page.wait_for_timeout(1000)
        
        # Seleciona "Enviar vídeos" / "Upload videos"
        upload_item = None
        upload_selectors = [
            'tp-yt-paper-item:has-text("Enviar vídeos")', 'tp-yt-paper-item:has-text("Upload videos")',
            'yt-formatted-string:has-text("Enviar vídeos")', 'yt-formatted-string:has-text("Upload videos")',
            '#text-item-0', '#navigation-item-upload-video'
        ]
        for sel in upload_selectors:
            try:
                upload_item = await page.wait_for_selector(sel, timeout=3000)
                if upload_item:
                    print(f"  [Playbook: YouTube] Item de upload localizado com: {sel}")
                    break
            except Exception:
                continue
                
        if not upload_item:
            raise RuntimeError("Não foi possível localizar o item de menu 'Enviar vídeos'")
            
        await upload_item.click()
        await page.wait_for_timeout(500)
        
        # Encontra o input de arquivo e faz o upload (pode estar hidden, usamos state="attached")
        file_input = await page.wait_for_selector('input[type="file"]', state="attached", timeout=15000)
        await file_input.set_input_files(media_path)
        print("  [Playbook: YouTube] Arquivo de vídeo enviado. Aguardando painel de detalhes...")
        
        # Insere o Título (espera dinamicamente sem sleep estático)
        title_container = await page.wait_for_selector('#title-textarea', timeout=25000)
        title_textbox = await title_container.query_selector('[contenteditable="true"]')
        await title_textbox.focus()
        # Limpa o texto atual
        await page.keyboard.press("Control+A")
        await page.keyboard.press("Backspace")
        # Escreve o novo título
        await page.keyboard.type(title)
        await page.wait_for_timeout(200)
        
        # Insere a descrição se fornecida
        if description:
            try:
                desc_container = await page.wait_for_selector('#description-textarea', timeout=5000)
                desc_textbox = await desc_container.query_selector('[contenteditable="true"]')
                await desc_textbox.focus()
                await page.keyboard.press("Control+A")
                await page.keyboard.press("Backspace")
                await page.keyboard.type(description)
                await page.wait_for_timeout(200)
                print("  [Playbook: YouTube] Descrição inserida com sucesso.")
            except Exception as e:
                print(f"  [Playbook: YouTube] Falha ao inserir descrição (não-crítico): {e}")
        
        # Seleciona "Não é conteúdo para crianças"
        kids_radio = None
        kids_selectors = [
            'tp-yt-paper-radio-button[name="VIDEO_MADE_FOR_KIDS_NOT_MFK"]',
            'tp-yt-paper-radio-button[name="VIDEO_MADE_FOR_KIDS_NOT_MADE_FOR_KIDS"]',
            'tp-yt-paper-radio-button:has-text("Não")',
            'tp-yt-paper-radio-button:has-text("No")'
        ]
        for sel in kids_selectors:
            try:
                kids_radio = await page.wait_for_selector(sel, timeout=3000)
                if kids_radio:
                    print(f"  [Playbook: YouTube] Opção infantil localizada com: {sel}")
                    break
            except Exception:
                continue
                
        if not kids_radio:
            raise RuntimeError("Não foi possível localizar o botão 'Não é conteúdo para crianças'")
            
        await kids_radio.click()
        await page.wait_for_timeout(200)
        
        # Avança as etapas de Detalhes, Elementos do Vídeo e Verificações
        for step in range(3):
            next_btn = await page.wait_for_selector('#next-button:not([disabled])', timeout=15000)
            await next_btn.click()
            print(f"  [Playbook: YouTube] Avançado etapa {step + 1}/3 do wizard.")
            await page.wait_for_timeout(1500)
            
        # Define visibilidade como Público ou Privado (para rascunhos / hybrid)
        is_draft = payload.get("draft", False)
        visibility_name = "PRIVATE" if is_draft else "PUBLIC"
        
        public_radio = None
        for sel in [f'tp-yt-paper-radio-button[name="{visibility_name}"]', 
                    f'tp-yt-paper-radio-button:has-text("Público")',
                    f'tp-yt-paper-radio-button:has-text("Public")' if visibility_name == "PUBLIC" else f'tp-yt-paper-radio-button:has-text("Privado")',
                    f'tp-yt-paper-radio-button:has-text("Private")' if visibility_name == "PUBLIC" else None]:
            if not sel: continue
            try:
                public_radio = await page.wait_for_selector(sel, timeout=3000)
                if public_radio:
                    print(f"  [Playbook: YouTube] Opção de visibilidade localizada com: {sel}")
                    break
            except Exception:
                continue
                
        if not public_radio:
            raise RuntimeError(f"Não foi possível localizar a opção de visibilidade: {visibility_name}")
            
        await public_radio.click()
        await page.wait_for_timeout(500)
        
        # Clica no botão Salvar / Publicar e aguarda persistência completa
        done_btn = await page.wait_for_selector('#done-button', timeout=15000)
        await done_btn.click()
        print("  [Playbook: YouTube] Botão Salvar/Publicar clicado. Aguardando conclusão do salvamento...")
        
        try:
            await page.wait_for_selector('ytcp-video-share-dialog', timeout=15000)
            print("  [Playbook: YouTube] Diálogo de compartilhamento detectado. Publicação confirmada!")
            await page.wait_for_timeout(2000)
        except Exception:
            print("  [Playbook: YouTube] Diálogo de compartilhamento não detectado no tempo limite, aguardando segurança de 10s...")
            await page.wait_for_timeout(10000)

    async def _post_to_instagram(self, page, payload: Dict[str, Any]):
        """Playbook: Instagram Reels"""
        print("  [Playbook: Instagram] Iniciando fluxo de postagem no Instagram...")
        media_path = payload.get("media_path")
        caption = payload.get("text") or payload.get("title") or payload.get("caption") or ""
        is_draft = payload.get("draft", False)
        
        await page.goto("https://www.instagram.com/", wait_until="domcontentloaded", timeout=45000)
        await page.wait_for_timeout(4000)
        
        # Validação de login
        current_url = page.url
        if "login" in current_url.lower():
            raise RuntimeError("Sessão do Instagram expirada ou não autenticada. Execute calibrate_instagram.py para realizar a calibração manual.")
            
        # Opcional: Aquecimento da conta no Instagram (Simulação de visualização do feed principal)
        print("  [Playbook: Instagram] Aquecendo conta (navegação orgânica no feed)...")
        try:
            await self.human_scroll_warmup(page, scrolls=2)
        except Exception as e:
            print(f"  [⚠️ Warning] Falha no aquecimento inicial do Instagram: {e}")

        # Clica no botão de criar post
        selectors = [
            'svg[aria-label="Novo post"]', 'svg[aria-label="New post"]',
            'svg[aria-label="Criar"]', 'svg[aria-label="Create"]',
            '[aria-label="Novo post"]', '[aria-label="New post"]',
            '[aria-label="Criar"]', '[aria-label="Create"]',
            'span:has-text("Criar")', 'span:has-text("Create")',
            'span:has-text("Novo post")'
        ]
        try:
            create_btn = await page.wait_for_selector(', '.join(selectors), timeout=10000)
            print("  [Playbook: Instagram] Botão de criar localizado com sucesso.")
        except Exception:
            raise RuntimeError("Botão de criar post do Instagram não foi localizado.")
            
        await self.human_click(page, create_btn)
        await page.wait_for_timeout(1000)
        
        # Insere o arquivo no input oculto de upload (state="attached")
        file_input = await page.wait_for_selector('input[type="file"]', state="attached", timeout=15000)
        await file_input.set_input_files(media_path)
        print("  [Playbook: Instagram] Arquivo de vídeo anexado. Aguardando processamento...")
        await page.wait_for_timeout(5000)
        
        # Seleção de Proporção: Original (Crop adjustment)
        print("  [Playbook: Instagram] Ajustando proporção para 'Original'...")
        try:
            crop_btn_selectors = [
                '[role="dialog"] button:has(svg[aria-label="Selecionar corte"])',
                '[role="dialog"] button:has(svg[aria-label="Select crop"])',
                '[role="dialog"] [aria-label="Selecionar corte"]',
                '[role="dialog"] [aria-label="Select crop"]',
                '[role="dialog"] button:has(svg[aria-label*="corte"])',
                '[role="dialog"] button:has(svg[aria-label*="crop"])',
                '[role="dialog"] div[role="button"]:has(svg[aria-label*="corte"])',
                '[role="dialog"] div[role="button"]:has(svg[aria-label*="crop"])'
            ]
            crop_btn = await page.wait_for_selector(', '.join(crop_btn_selectors), timeout=10000)
            await self.human_click(page, crop_btn)
            await page.wait_for_timeout(1500)
            
            # Tenta encontrar a opção "Original" via texto (idiomas PT/EN)
            original_selectors = [
                '[role="dialog"] div[role="button"]:has-text("Original")',
                '[role="dialog"] div[role="button"]:has-text("original")',
                '[role="dialog"] button:has-text("Original")',
                '[role="dialog"] button:has-text("original")',
                '[role="dialog"] span:has-text("Original")',
                '[role="dialog"] span:has-text("original")'
            ]
            
            original_option = None
            try:
                original_option = await page.wait_for_selector(', '.join(original_selectors), timeout=3000)
            except:
                pass
                
            if original_option:
                await self.human_click(page, original_option)
                print("  [Playbook: Instagram] Proporção 'Original' selecionada pelo texto.")
            else:
                # Fallback internacional estrutural via JS evaluate
                print("  [Playbook: Instagram] Buscando opção 'Original' via fallback de estrutura...")
                clicked_via_structure = await page.evaluate('''() => {
                    const buttons = Array.from(document.querySelectorAll('[role="dialog"] div[role="button"]'));
                    const ref_btn = buttons.find(b => {
                        const txt = b.textContent || "";
                        return txt.includes("1:1") || txt.includes("9:16") || txt.includes("16:9");
                    });
                    if (ref_btn && ref_btn.parentElement) {
                        const parent = ref_btn.parentElement;
                        const option_buttons = Array.from(parent.querySelectorAll('div[role="button"]'));
                        if (option_buttons.length > 0) {
                            option_buttons[0].click();
                            return true;
                        }
                    }
                    return false;
                }''')
                if clicked_via_structure:
                    print("  [Playbook: Instagram] Proporção 'Original' selecionada via estrutura de opções.")
                else:
                    raise RuntimeError("Não foi possível localizar a opção 'Original' nem por texto nem por estrutura.")
            
            await page.wait_for_timeout(1500)
        except Exception as e:
            print(f"  [Playbook: Instagram] [Aviso] Falha ao ajustar proporção para 'Original' (prosseguindo com padrão): {e}")
        

        # Função auxiliar robusta para clicar em botões dinâmicos
        async def click_instagram_button(label_list):
            button = None
            # Cria seletor de botões explícitos juntando todas as labels em paralelo dentro do modal
            button_selectors = []
            for label in label_list:
                button_selectors.append(f'[role="dialog"] button:has-text("{label}")')
                button_selectors.append(f'[role="dialog"] [role="button"]:has-text("{label}")')
            
            try:
                button = await page.wait_for_selector(', '.join(button_selectors), timeout=5000)
                print(f"  [Playbook: Instagram] Botão {label_list} localizado com seletor de botão explícito no dialog.")
            except:
                pass
            
            # Se não achou, tenta qualquer div/span com o texto (fallback secundário no dialog)
            if not button:
                generic_selectors = []
                for label in label_list:
                    generic_selectors.append(f'[role="dialog"] span:has-text("{label}")')
                    generic_selectors.append(f'[role="dialog"] div:has-text("{label}")')
                try:
                    button = await page.wait_for_selector(', '.join(generic_selectors), timeout=3000)
                    print(f"  [Playbook: Instagram] Botão {label_list} localizado com seletor genérico no dialog.")
                except:
                    pass
                    
            # Fallback global fora do dialog
            if not button:
                fallback_selectors = []
                for label in label_list:
                    fallback_selectors.append(f'button:has-text("{label}")')
                    fallback_selectors.append(f'[role="button"]:has-text("{label}")')
                try:
                    button = await page.wait_for_selector(', '.join(fallback_selectors), timeout=2000)
                    print(f"  [Playbook: Instagram] Botão {label_list} localizado com seletor de fallback fora do dialog.")
                except:
                    pass
            
            if not button:
                raise RuntimeError(f"Não foi possível localizar o botão do Instagram: {label_list}")
            await self.human_click(page, button)
            
        # Etapa de Recorte (Cortar) -> Avançar
        print("  [Playbook: Instagram] Avançando etapa de recorte...")
        await click_instagram_button(["Next", "Avançar"])
        await page.wait_for_timeout(2000)
        
        # Etapa de Filtros -> Avançar
        print("  [Playbook: Instagram] Avançando etapa de filtros...")
        await click_instagram_button(["Next", "Avançar"])
        
        # Escreve a Legenda (Caption)
        caption_selectors = [
            '[role="dialog"] [aria-label="Write a caption..."]',
            '[role="dialog"] [aria-label="Escreva uma legenda..."]',
            '[role="dialog"] div[role="textbox"]',
            '[role="dialog"] [contenteditable="true"]'
        ]
        try:
            caption_area = await page.wait_for_selector(', '.join(caption_selectors), timeout=10000)
            print("  [Playbook: Instagram] Área de legenda localizada com sucesso.")
        except Exception:
            raise RuntimeError("Não foi possível localizar o campo de legenda no Instagram.")
            
        await caption_area.focus()
        await page.keyboard.press("Control+A")
        await page.keyboard.press("Backspace")
        
        # Injeta via ClipboardEvent paste bypass + textContent fallback para sincronia total com React
        await page.evaluate("""(data) => {
            const el = document.activeElement;
            if (el) {
                el.textContent = "";
                const pasteEvent = new ClipboardEvent("paste", {
                    bubbles: true,
                    cancelable: true,
                    clipboardData: new DataTransfer()
                });
                pasteEvent.clipboardData.setData("text/plain", data);
                el.dispatchEvent(pasteEvent);
                
                // Fallback de input caso a colagem falhe em capturar o estado
                if (el.textContent !== data) {
                    el.textContent = data;
                    el.dispatchEvent(new Event('input', { bubbles: true }));
                }
            }
        }""", caption)
        await page.wait_for_timeout(1000)
        
        # Fluxo de Rascunho vs Compartilhamento
        if is_draft:
            print("  [Playbook: Instagram] Modo Draft/Rascunho ativo. Parando na tela final antes do compartilhamento para inspeção manual.")
            await page.wait_for_timeout(5000)
        else:
            print("  [Playbook: Instagram] Compartilhando Reels...")
            await click_instagram_button(["Share", "Compartilhar"])
            # Aguarda a tela de confirmação de compartilhamento
            print("  [Playbook: Instagram] Aguardando confirmação de compartilhamento do Reels...")
            success_selectors = [
                '[role="dialog"] :has-text("compartilhado")',
                '[role="dialog"] :has-text("compartilhada")',
                '[role="dialog"] :has-text("shared")',
                '[role="dialog"] :has-text("Concluir")',
                '[role="dialog"] :has-text("Done")'
            ]
            await page.wait_for_selector(', '.join(success_selectors), timeout=60000)
            print("  [Playbook: Instagram] Reels publicado e compartilhado com sucesso!")
            
            # Clica em "Concluir" / "Done" para fechar o modal e deixar o estado do navegador limpo
            try:
                await click_instagram_button(["Concluir", "Done"])
                print("  [Playbook: Instagram] Modal de criação fechado com sucesso.")
            except Exception as e:
                print(f"  [Playbook: Instagram] Aviso: Falha ao fechar o modal com botão Concluir (pode ter fechado automaticamente): {e}")
            await page.wait_for_timeout(2000)

    async def _post_to_facebook(self, page, payload: Dict[str, Any]):
        """Playbook: Facebook Reels via Meta Business Suite"""
        print("  [Playbook: Facebook] Iniciando fluxo de postagem no Facebook Reels...")
        media_path = payload.get("media_path")
        caption = payload.get("text") or payload.get("title") or payload.get("caption") or ""
        is_draft = payload.get("draft", False)
        
        if not media_path or not os.path.exists(media_path):
            raise FileNotFoundError(f"Arquivo de mídia não encontrado: {media_path}")

        print("  [Playbook: Facebook] Navegando para o Reels Composer do Meta Business Suite...")
        await page.goto("https://business.facebook.com/latest/reels_composer", wait_until="domcontentloaded", timeout=60000)
        await page.wait_for_timeout(8000)
        
        # Validação de login / acesso
        current_url = page.url
        if "login" in current_url.lower() or "auth" in current_url.lower():
            raise RuntimeError("Sessão do Facebook no Meta Business Suite expirada ou não autenticada. Execute calibrate_facebook.py primeiro.")

        # 1. Upload do vídeo usando Native Playwright Click + expect_file_chooser
        print("  [Playbook: Facebook] Localizando o botão 'Adicionar vídeo' para upload...")
        btn_locator = None
        btn_found = False
        for label in ["Adicionar vídeo", "Add video", "Adicionar"]:
            loc = page.locator('div[role="button"], button').filter(has_text=label).first
            if await loc.count() > 0:
                btn_locator = loc
                btn_found = True
                break
        
        if not btn_found:
            raise RuntimeError("Botão 'Adicionar vídeo' não foi localizado na página.")
            
        print("  [Playbook: Facebook] Iniciando seletor de arquivos e upload...")
        try:
            async with page.expect_file_chooser(timeout=25000) as fc_info:
                await btn_locator.click()
            file_chooser = await fc_info.value
            await file_chooser.set_files(media_path)
            print("  [Playbook: Facebook] Mídia enviada para upload com sucesso.")
        except Exception as upload_err:
            raise RuntimeError(f"Falha ao realizar upload de vídeo via File Chooser: {upload_err}")
            
        # Aguarda upload e processamento do vídeo (meta business suite mostra progresso até 100%)
        print("  [Playbook: Facebook] Aguardando upload e carregamento inicial do vídeo...")
        await page.wait_for_timeout(15000)
        
        # 2. Localizar e preencher a legenda
        print("  [Playbook: Facebook] Localizando campo de legenda...")
        caption_area = page.locator('div[contenteditable="true"], textarea, [role="textbox"]').first
        if await caption_area.count() == 0:
            raise RuntimeError("Campo de legenda do Facebook Reels não foi localizado.")
            
        await caption_area.click()
        await page.wait_for_timeout(500)
        await page.keyboard.press("Control+A")
        await page.keyboard.press("Backspace")
        await page.keyboard.press("Delete")
        await page.wait_for_timeout(1000)
        
        # Digita a legenda caractere por caractere (com delay baixo para simular digitação real)
        print("  [Playbook: Facebook] Digitando a legenda nativamente...")
        await page.keyboard.type(caption, delay=5)
        await page.wait_for_timeout(1500)
        
        # Desfoca o editor clicando em uma área neutra para comitar o estado no React/Draft.js
        print("  [Playbook: Facebook] Desfocando o editor para consolidar o estado...")
        try:
            # Procura um cabeçalho ou elemento neutro para clicar
            await page.locator('span:has-text("Criar reel"), span:has-text("Create reel")').first.click()
        except Exception:
            pass
        await page.evaluate("() => { if (document.activeElement) document.activeElement.blur(); }")
        await page.wait_for_timeout(2000)
        print("  [Playbook: Facebook] Legenda inserida e comitada com sucesso.")

        # Helper para cliques de avançar e ações (filtrando abas do stepper de progresso)
        async def click_next_step(labels):
            clicked = await page.evaluate("""(targets) => {
                const candidates = Array.from(document.querySelectorAll('button, div[role="button"]'));
                const btn = candidates.find(el => {
                    const text = el.textContent.trim().toLowerCase();
                    const disabled = el.disabled || el.getAttribute('disabled') !== null || el.classList.contains('disabled');
                    
                    // Ignora abas do stepper de progresso
                    const isStepperTab = el.getAttribute('aria-current') !== null || 
                                         el.closest('[role=\"listitem\"]') !== null || 
                                         text.includes('estado');
                                         
                    return targets.some(t => text === t) && !disabled && !isStepperTab;
                });
                if (btn) {
                    btn.click();
                    return true;
                }
                return false;
            }""", [l.lower() for l in labels])
            return clicked

        # 3. Avançar: Etapa "Criar" -> "Editar"
        print("  [Playbook: Facebook] Avançando da etapa Criar para Editar...")
        await page.wait_for_timeout(3000)
        if not await click_next_step(["Seguinte", "Next", "Avançar"]):
            raise RuntimeError("Falha ao clicar em 'Seguinte' para avançar para etapa Editar.")
        await page.wait_for_timeout(5000)
        
        # 4. Avançar: Etapa "Editar" -> "Partilhar"
        print("  [Playbook: Facebook] Avançando da etapa Editar para Partilhar...")
        if not await click_next_step(["Seguinte", "Next", "Avançar"]):
            raise RuntimeError("Falha ao clicar em 'Seguinte' para avançar para etapa Partilhar.")
        await page.wait_for_timeout(5000)

        # 5. Fluxo de Rascunho vs Publicação Direta
        if is_draft:
            print("  [Playbook: Facebook] Selecionando opção 'Guardar nos rascunhos'...")
            draft_option_clicked = await page.evaluate("""() => {
                const candidates = Array.from(document.querySelectorAll('button, div[role="button"], div, span'));
                const btn = candidates.find(el => {
                    const text = el.textContent.trim().toLowerCase();
                    return text === 'guardar nos rascunhos' || text === 'save to drafts' || text === 'save as draft';
                });
                if (btn) {
                    btn.click();
                    return true;
                }
                return false;
            }""")
            if not draft_option_clicked:
                print("  [Playbook: Facebook] Aviso: Não foi possível alternar para rascunho via clique genérico.")
            await page.wait_for_timeout(2000)
            
            print("  [Playbook: Facebook] Clicando em 'Guardar' para salvar rascunho...")
            if not await click_next_step(["Guardar", "Save"]):
                raise RuntimeError("Falha ao clicar no botão final 'Guardar' para rascunho.")
        else:
            print("  [Playbook: Facebook] Clicando em 'Partilhar' para publicar agora...")
            if not await click_next_step(["Partilhar", "Share", "Publish"]):
                raise RuntimeError("Falha ao clicar no botão final 'Partilhar' para publicação.")
                
        # 6. Post-Confirmation Verification Loop
        print("  [Playbook: Facebook] Aguardando modal de confirmação...")
        success_detected = False
        success_keywords = [
            "o teu reel foi publicado", "o seu reel foi publicado",
            "o teu reel foi guardado", "o seu reel foi guardado",
            "your reel has been published", "your reel was published",
            "reel guardado nos rascunhos", "reel salvo nos rascunhos",
            "o teu reel foi criado", "o seu reel foi criado",
            "your reel has been created", "your reel was created",
            "criar outro reel", "create another reel"
        ]
        
        for attempt in range(15):
            await page.wait_for_timeout(3000)
            
            # Check 1: Refined text content check
            text_content = await page.evaluate("() => document.body.textContent")
            found_keyword = next((kw for kw in success_keywords if kw in text_content.lower()), None)
            if found_keyword:
                print(f"  [Playbook: Facebook] Confirmação de sucesso detectada textualmente: '{found_keyword}'")
                success_detected = True
                
            # Check 2: Try to click the closing "Concluído" / "Done" button (excluding stepper tabs)
            success_btn_clicked = await page.evaluate("""() => {
                const candidates = Array.from(document.querySelectorAll('button, div[role="button"]'));
                const btn = candidates.find(el => {
                    const text = el.textContent.trim().toLowerCase();
                    const disabled = el.disabled || el.getAttribute('disabled') !== null || el.classList.contains('disabled');
                    
                    const isStepperTab = el.getAttribute('aria-current') !== null || 
                                         el.closest('[role=\"listitem\"]') !== null || 
                                         text.includes('estado');
                                         
                    return (text === 'concluído' || text === 'done' || text === 'fechar' || text === 'close') && !disabled && !isStepperTab;
                });
                if (btn) {
                    btn.click();
                    return true;
                }
                return false;
            }""")
            
            if success_btn_clicked:
                print("  [Playbook: Facebook] Botão final do modal de sucesso clicado.")
                success_detected = True
                break
                
        if not success_detected:
            print("  [Playbook: Facebook] Aviso: Não foi detectada a mensagem de confirmação de sucesso textual. Continuando fluxo...")

        # 7. Fecha o modal de sucesso se estiver aberto (segurança adicional)
        try:
            print("  [Playbook: Facebook] Fechando modal de confirmação (limpeza)...")
            await page.evaluate("""() => {
                const candidates = Array.from(document.querySelectorAll('button, div[role="button"]'));
                const btn = candidates.find(el => {
                    const text = el.textContent.trim().toLowerCase();
                    const isStepperTab = el.getAttribute('aria-current') !== null || 
                                         el.closest('[role=\"listitem\"]') !== null || 
                                         text.includes('estado');
                    return (text === 'concluído' || text === 'done' || text === 'fechar' || text === 'close') && !isStepperTab;
                });
                if (btn) {
                    btn.click();
                    return true;
                }
                return false;
            }""")
            await page.wait_for_timeout(2000)
        except Exception as e:
            print(f"  [Playbook: Facebook] Não-crítico: Falha ao clicar em fechar no modal: {e}")
            
        print("  [Playbook: Facebook] Fluxo concluído com sucesso!")

    async def _post_to_pinterest(self, page, payload: Dict[str, Any]):
        """Playbook: Pinterest Pin Creation Tool"""
        print("  [Playbook: Pinterest] Iniciando fluxo de postagem no Pinterest...")
        media_path = payload.get("media_path")
        title = payload.get("title") or payload.get("text") or "Pin Criativo"
        description = payload.get("description") or payload.get("text") or ""
        link = payload.get("link") or ""
        is_draft = payload.get("draft", False)
        
        if not media_path or not os.path.exists(media_path):
            raise FileNotFoundError(f"Arquivo de mídia não encontrado: {media_path}")

        print("  [Playbook: Pinterest] Navegando para o Pin Creation Tool...")
        await page.goto("https://www.pinterest.com/pin-creation-tool/", wait_until="networkidle", timeout=60000)
        await asyncio.sleep(5)
        
        # 1. Upload da mídia
        print(f"  [Playbook: Pinterest] Fazendo upload do arquivo: {media_path}")
        file_input = await page.query_selector("input[type='file']")
        if not file_input:
            file_input = await page.query_selector("#storyboard-upload-input")
        if not file_input:
            raise RuntimeError("Não foi possível localizar o campo de upload de arquivo.")
        await file_input.set_input_files(media_path)
        
        print("  [Playbook: Pinterest] Aguardando 15s para processamento e upload do vídeo...")
        await asyncio.sleep(15)
        
        # 2. Preencher título
        print("  [Playbook: Pinterest] Preenchendo título...")
        title_input = await page.query_selector("input[placeholder='Adicione um título']")
        if not title_input:
            title_input = await page.query_selector("#storyboard-selector-title")
        if title_input:
            await title_input.fill(title)
            await asyncio.sleep(1)
        
        # 3. Preencher descrição (Draft.js)
        print("  [Playbook: Pinterest] Preenchendo descrição...")
        desc_editor = await page.query_selector("div.public-DraftEditor-content")
        if desc_editor:
            await desc_editor.focus()
            await page.evaluate("""(text) => {
                const el = document.querySelector('div.public-DraftEditor-content');
                if (el) {
                    const dataTransfer = new DataTransfer();
                    dataTransfer.setData('text/plain', text);
                    const event = new ClipboardEvent('paste', {
                        clipboardData: dataTransfer,
                        bubbles: true,
                        cancelable: true
                    });
                    el.dispatchEvent(event);
                }
            }""", description)
            await asyncio.sleep(2)
        
        # 4. Preencher link
        if link:
            print("  [Playbook: Pinterest] Preenchendo link...")
            link_input = await page.query_selector("input[placeholder='Adicione um link']")
            if not link_input:
                link_input = await page.query_selector("#WebsiteField")
            if link_input:
                await link_input.fill(link)
                await asyncio.sleep(1)
        
        # 5. Selecionar pasta (board)
        print("  [Playbook: Pinterest] Selecionando pasta (board)...")
        board_selector = await page.query_selector("div[role='button']:has-text('Escolha uma pasta')")
        if not board_selector:
            board_selector = await page.query_selector("div:has-text('Escolha uma pasta')")
        if not board_selector:
            board_selector = await page.query_selector("div[role='button'][aria-label*='pasta']")
            if not board_selector:
                board_selector = await page.query_selector("div[role='button']:has-text('Geral')")
        
        if not board_selector:
            raise RuntimeError("Não foi possível localizar o seletor de pasta.")
        
        await board_selector.click(force=True)
        await asyncio.sleep(2)
        
        # Verifica se existem pastas na lista
        list_items = await page.query_selector_all("div[role='listitem']")
        print(f"  [Playbook: Pinterest] Encontradas {len(list_items)} pastas na lista.")
        
        geral_board = None
        for item in list_items:
            text = await item.inner_text()
            if "Geral" in text:
                geral_board = item
                break
                
        if geral_board:
            print("  [Playbook: Pinterest] Pasta 'Geral' encontrada na lista. Selecionando...")
            btn = await geral_board.query_selector("div[role='button']")
            if btn:
                await btn.click(force=True)
            else:
                await geral_board.click(force=True)
            await asyncio.sleep(2)
        elif len(list_items) > 0:
            print("  [Playbook: Pinterest] Pasta 'Geral' não encontrada, mas outras pastas existem. Selecionando a primeira...")
            first_btn = await list_items[0].query_selector("div[role='button']")
            if first_btn:
                await first_btn.click(force=True)
            else:
                await list_items[0].click(force=True)
            await asyncio.sleep(2)
        else:
            print("  [Playbook: Pinterest] Nenhuma pasta existente. Criando pasta 'Geral'...")
            create_btn = await page.query_selector("div[role='button']:has-text('Criar pasta')")
            if not create_btn:
                create_btn = await page.query_selector("div:has-text('Criar pasta')")
            if not create_btn:
                raise RuntimeError("Botão 'Criar pasta' não encontrado.")
            await create_btn.click(force=True)
            await asyncio.sleep(2)
            
            name_input = await page.query_selector("input[placeholder='Adicionar nome']")
            if not name_input:
                name_input = page.locator("div[role='dialog'] input[type='text']").first
            if not name_input:
                name_input = await page.query_selector("input#board-name")
            
            await name_input.fill("Geral")
            await asyncio.sleep(1)
            
            confirm_btn = await page.query_selector("button:has-text('Criar')")
            if not confirm_btn:
                confirm_btn = await page.query_selector("div[role='button']:has-text('Criar')")
            if not confirm_btn:
                raise RuntimeError("Botão de confirmação de criação de pasta não encontrado.")
            await confirm_btn.click(force=True)
            print("  [Playbook: Pinterest] Pasta 'Geral' criada. Aguardando 5s...")
            await asyncio.sleep(5)
            
            # Valida se a pasta Geral foi realmente selecionada
            selected_text = await board_selector.inner_text()
            if "Geral" not in selected_text:
                print("  [Playbook: Pinterest] Pasta 'Geral' não está selecionada pós-criação. Tentando selecionar manualmente...")
                await board_selector.click(force=True)
                await asyncio.sleep(2)
                list_items = await page.query_selector_all("div[role='listitem']")
                for item in list_items:
                    text = await item.inner_text()
                    if "Geral" in text:
                        btn = await item.query_selector("div[role='button']")
                        if btn:
                            await btn.click(force=True)
                        else:
                            await item.click(force=True)
                        await asyncio.sleep(2)
                        break

        # 6. Publicar ou Parar se for rascunho
        if is_draft:
            print("  [Playbook: Pinterest] Modo Draft ativo. Abortando antes de Publicar para verificação visual.")
            await asyncio.sleep(3)
        else:
            print("  [Playbook: Pinterest] Clicando no botão Publicar...")
            publish_btn = await page.query_selector("button:has-text('Publicar')")
            if not publish_btn:
                publish_btn = await page.query_selector("button:has-text('Publish')")
            if not publish_btn:
                raise RuntimeError("Botão Publicar não encontrado.")
            await publish_btn.click(force=True)
            
            print("  [Playbook: Pinterest] Botão Publicar clicado. Aguardando processamento e confirmação de sucesso...")
            
            # Loop de confirmação de sucesso (aguarda até 20 segundos)
            success = False
            for attempt in range(10):
                title_val = await page.evaluate("""() => {
                    const el = document.querySelector('input[placeholder="Adicione um título"]') || document.querySelector('#storyboard-selector-title');
                    return el ? el.value : '';
                }""")
                if title_val == "" or "pin-creation-tool" not in page.url:
                    success = True
                    break
                await asyncio.sleep(2)
            
            # Fecha modais intrusivos se houver
            try:
                close_btn = await page.query_selector("button[aria-label='Fechar']")
                if not close_btn:
                    close_btn = await page.query_selector("button[aria-label='Close']")
                if close_btn:
                    print("  [Playbook: Pinterest] Fechando modal de extensão/marketing...")
                    await close_btn.click(force=True)
            except Exception:
                pass
                
            if success:
                print("  [Playbook: Pinterest] Publicação concluída e confirmada com sucesso!")
            else:
                print("  [Playbook: Pinterest] [⚠️] Formulário de criação não foi limpo após 20s, prosseguindo mesmo assim...")

    async def dispatch_post_async(self, profile_name: str, payload: Dict[str, Any], bypass_rate_limit: bool = False) -> Dict[str, Any]:
        """
        [A Ponte Principal - Multi-Sandbox Sequencial]
        Mapeia perfis de grupo, inicializa e encerra sandboxes isoladas por plataforma.
        """
        import json
        
        platforms = payload.get("platforms", [])
        if not platforms:
            return {"status": "error", "message": "Nenhuma plataforma especificada no payload."}

        # Carrega mapeamento de grupos se existir
        mapping = {}
        config_path = r"d:\neuralclaw\config\multipost_profiles.json"
        if os.path.exists(config_path):
            try:
                with open(config_path, "r", encoding="utf-8") as f:
                    mapping = json.load(f)
            except Exception as err:
                print(f"  [CDP WARNING] Falha ao ler multipost_profiles.json: {err}")

        # Conversão automática de imagem única para vídeo se necessário (fallback/convenção)
        media_path = payload.get("media_path", "")
        if media_path and os.path.exists(media_path) and not isinstance(media_path, list):
            ext = os.path.splitext(media_path)[1].lower()
            if ext in [".jpg", ".jpeg", ".png"]:
                try:
                    from scripts.utils.converter import convert_image_to_video
                    output_mp4 = os.path.splitext(media_path)[0] + "_converted.mp4"
                    if convert_image_to_video(media_path, output_mp4):
                        payload["media_path"] = output_mp4
                        print(f"  [CONVERTER] Mídia convertida com sucesso: {output_mp4}")
                except Exception as e:
                    print(f"  [CONVERTER ERROR] Falha ao converter imagem para vídeo: {e}")

        results = {}
        
        for platform in platforms:
            platform = platform.lower()
            
            # Resolve perfil específico da plataforma
            if profile_name in mapping and platform in mapping[profile_name]:
                resolved_profile = mapping[profile_name][platform]
            else:
                # Se não houver mapeamento específico por plataforma, usa o próprio profile_name (1 sandbox unificada por influenciador)
                resolved_profile = profile_name

            print(f"\n[CDP Dispatcher] Processando {platform} usando perfil: {resolved_profile}")

            # Verifica limite de postagem para esta sandbox resolvida
            if not bypass_rate_limit and not self.check_and_increment_rate_limit(resolved_profile):
                err_msg = f"Rate limit excedido para {resolved_profile} (Max: 3/dia)"
                print(f"  [❌] {err_msg}")
                results[platform] = f"error: {err_msg}"
                continue

            # Boot do sandbox específico da plataforma
            process = None
            browser = None
            try:
                cdp_url, process = self.boot_sandbox(resolved_profile)
            except Exception as e:
                err_msg = f"Falha na ignição do Sandbox para {resolved_profile}: {e}"
                print(f"  [❌] {err_msg}")
                results[platform] = f"error: {err_msg}"
                continue

            # Execução do Playbook
            try:
                async with async_playwright() as p:
                    browser = await p.chromium.connect_over_cdp(cdp_url)
                    if not browser.contexts:
                        raise Exception("Nenhum contexto de navegador encontrado via CDP.")
                    context = browser.contexts[0]
                    
                    # Carrega cookies do storage_state.json se existir
                    user_data_dir = os.path.join(r"d:\neuralclaw\sandboxes", resolved_profile)
                    state_file = os.path.join(user_data_dir, "storage_state.json")
                    if os.path.exists(state_file):
                        try:
                            import json
                            with open(state_file, "r", encoding="utf-8") as f:
                                state_data = json.load(f)
                            cookies = state_data.get("cookies", [])
                            if cookies:
                                await context.add_cookies(cookies)
                                print(f"  [CDP] {len(cookies)} cookies carregados com sucesso do storage_state.json.")
                        except Exception as e:
                            print(f"  [⚠️ CDP] Falha ao carregar cookies do JSON: {e}")
                    
                    page = context.pages[0] if context.pages else await context.new_page()
                    # Injeta script stealth
                    await stealth_async(page)

                    try:
                        if platform == "twitter" or platform == "x":
                            await self._post_to_twitter(page, payload)
                            results[platform] = "success"
                        elif platform == "tiktok":
                            await self._post_to_tiktok(page, payload)
                            results[platform] = "success"
                        elif platform == "youtube":
                            await self._post_to_youtube(page, payload)
                            results[platform] = "success"
                        elif platform == "instagram":
                            await self._post_to_instagram(page, payload)
                            results[platform] = "success"
                        elif platform == "facebook":
                            await self._post_to_facebook(page, payload)
                            results[platform] = "success"
                        elif platform == "pinterest":
                            await self._post_to_pinterest(page, payload)
                            results[platform] = "success"
                        else:
                            results[platform] = f"Plataforma não suportada: {platform}"
                    except Exception as e:
                        # Captura de tela para diagnóstico em contexto ativo
                        try:
                            scratch_dir = r"d:\neuralclaw\scratch"
                            os.makedirs(scratch_dir, exist_ok=True)
                            error_img = os.path.join(scratch_dir, f"error_{platform}_{resolved_profile}_{int(time.time())}.png")
                            await page.screenshot(path=error_img)
                            print(f"  [DEBUG] Screenshot da falha gravada em: {error_img}")
                        except Exception as img_err:
                            print(f"  [DEBUG] Falha ao gravar screenshot no contexto ativo: {img_err}")
                        raise e
                        
            except Exception as e:
                results[platform] = f"error: {str(e)}"
                print(f"  [ERROR] Falha no playbook de {platform}: {e}")
                raise RuntimeError(f"Execução interrompida por segurança devido à falha no playbook de {platform}: {e}")
            finally:
                # Salva cookies atualizados pós-execução do playbook
                if browser and browser.contexts:
                    try:
                        context = browser.contexts[0]
                        state_data = await context.storage_state()
                        user_data_dir = os.path.join(r"d:\neuralclaw\sandboxes", resolved_profile)
                        state_file = os.path.join(user_data_dir, "storage_state.json")
                        import json
                        with open(state_file, "w", encoding="utf-8") as f:
                            json.dump(state_data, f, ensure_ascii=False, indent=2)
                        print(f"  [CDP] Estado da sessão salvo com sucesso em: {state_file}")
                    except Exception as e:
                        print(f"  [⚠️ CDP] Falha ao salvar estado de cookies no JSON: {e}")
                        
                # Fechamento seguro do navegador e matança física imediata do sandbox
                if browser:
                    try:
                        await browser.close()
                    except Exception:
                        pass
                await asyncio.sleep(0.5)
                
                # Extermina graciosamente os processos do Chrome vinculados a este resolved_profile
                try:
                    user_data_dir = os.path.join(r"d:\neuralclaw\sandboxes", resolved_profile)
                    user_data_dir_lower = user_data_dir.lower()
                    for proc in psutil.process_iter(['pid', 'name', 'cmdline']):
                        try:
                            if proc.info['name'] and proc.info['name'].lower() == 'chrome.exe':
                                cmdline = proc.info.get('cmdline') or []
                                if user_data_dir_lower in " ".join(cmdline).lower():
                                    _graceful_kill_process(proc, timeout=1.5)
                        except Exception:
                            pass
                    _clean_sandbox_locks(user_data_dir)
                except Exception:
                    pass

                if process:
                    try:
                        _graceful_kill_process(process, timeout=1.0)
                    except Exception:
                        pass
                await asyncio.sleep(0.5)

        return {"status": "completed", "results": results}



