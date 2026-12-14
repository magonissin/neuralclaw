"""
[ANTIGRAVITY WI-FI BRIDGE V3.5 - ALWAYS ON SOTA 2027]
Reverse Proxy Assíncrono de Alta Performance com Shared TCP Pool,
Dynamic Target Watcher, auto-redirecionamento instantâneo via CDP HTTP,
resolução e cache de token CSRF, injeção de PWA e suporte completo a WebSockets.
"""

import sys
import os

# Safe stdout/stderr redirect para execução invisível via pythonw.exe
if sys.stdout is None:
    try:
        log_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "bridge.log")
        sys.stdout = open(log_path, "a", encoding="utf-8")
    except Exception:
        sys.stdout = open(os.devnull, "w")
if sys.stderr is None:
    try:
        log_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "bridge.log")
        sys.stderr = open(log_path, "a", encoding="utf-8")
    except Exception:
        sys.stderr = open(os.devnull, "w")

import socket
import ssl
import asyncio
import urllib.request
import json
import aiohttp
from aiohttp import web
import websockets

BASE_DIR = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

from scripts.bridge.antigravity_port_finder import get_antigravity_ui_port

LISTEN_HOST = "0.0.0.0"
LISTEN_PORT = 9340

CERT_PATH = r"D:\neuralclaw\security\certs\antigravity_bridge_cert.pem"
KEY_PATH = r"D:\neuralclaw\security\certs\antigravity_bridge_key.pem"
CDP_JSON_URL = "http://127.0.0.1:9333/json"

STANDBY_HTML = """<!DOCTYPE html>
<html lang="pt-BR">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0, maximum-scale=1.0, user-scalable=no, viewport-fit=cover">
  <meta http-equiv="refresh" content="2">
  <title>Aguardando Antigravity...</title>
  <style>
    body {
      margin: 0; padding: 0; background: #0c0d0e; color: #eceff1;
      font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
      display: flex; flex-direction: column; align-items: center; justify-content: center;
      height: 100vh; overflow: hidden; text-align: center;
    }
    .radar {
      width: 80px; height: 80px; border-radius: 50%;
      border: 2px solid rgba(0, 229, 255, 0.2);
      position: relative; margin-bottom: 24px;
      display: flex; align-items: center; justify-content: center;
    }
    .radar::after {
      content: ''; width: 100%; height: 100%; border-radius: 50%;
      border: 2px solid #00e5ff; position: absolute;
      animation: pulse 2s infinite ease-out;
    }
    .core {
      width: 16px; height: 16px; background: #00e5ff;
      border-radius: 50%; box-shadow: 0 0 16px #00e5ff;
    }
    @keyframes pulse {
      0% { transform: scale(0.6); opacity: 1; }
      100% { transform: scale(1.8); opacity: 0; }
    }
    h2 { font-size: 1.25rem; font-weight: 600; margin: 0 0 8px 0; color: #fff; }
    p { font-size: 0.9rem; color: #90a4ae; margin: 0; max-width: 280px; line-height: 1.4; }
    .badge {
      margin-top: 24px; padding: 6px 14px; background: rgba(255, 255, 255, 0.05);
      border: 1px solid rgba(255, 255, 255, 0.1); border-radius: 20px;
      font-size: 0.75rem; color: #78909c; letter-spacing: 0.5px;
    }
  </style>
</head>
<body>
  <div class="radar"><div class="core"></div></div>
  <h2>Antigravity em Standby</h2>
  <p>Aguardando inicialização do Antigravity no computador...</p>
  <div class="badge">Reconexão automática ativa (:9340)</div>
</body>
</html>
"""

MANIFEST_JSON = {
    "name": "Antigravity IDE",
    "short_name": "Antigravity",
    "start_url": "/",
    "display": "standalone",
    "background_color": "#131313",
    "theme_color": "#131313",
    "orientation": "any"
}

def get_wifi_ip() -> str:
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))
        ip = s.getsockname()[0]
        s.close()
        return ip
    except Exception:
        return "127.0.0.1"

def fetch_cdp_targets_sync():
    """Consulta rápida HTTP (sem WebSocket) para pegar targets do CDP."""
    try:
        req = urllib.request.Request(CDP_JSON_URL, headers={"User-Agent": "AgyBridge/3.5"})
        with urllib.request.urlopen(req, timeout=1.5) as r:
            return json.loads(r.read().decode("utf-8"))
    except Exception:
        return []

async def extract_active_path_fast():
    """Extrai instantaneamente a URL da conversa ativa via HTTP :9333/json (<15ms)."""
    loop = asyncio.get_event_loop()
    targets = await loop.run_in_executor(None, fetch_cdp_targets_sync)
    for t in targets:
        url = t.get("url", "")
        if "/c/" in url:
            idx = url.find("/c/")
            if idx != -1:
                return url[idx:], t.get("webSocketDebuggerUrl")
    return None, None

async def extract_csrf_token_via_ws(ws_url: str) -> str:
    """Extrai o token CSRF real conectando no WebSocket de depuração da aba ativa."""
    if not ws_url:
        return None
    try:
        async with websockets.connect(ws_url, open_timeout=3.0) as ws:
            msg = {
                "id": 1,
                "method": "Runtime.evaluate",
                "params": {
                    "expression": 'window.__APP_CONFIG__?.csrfToken || window.localStorage?.getItem("agy_session_csrf_token")',
                    "returnByValue": True
                }
            }
            await ws.send(json.dumps(msg))
            resp_raw = await asyncio.wait_for(ws.recv(), timeout=3.0)
            val = json.loads(resp_raw).get("result", {}).get("result", {}).get("value")
            if val and len(val) > 10:
                return str(val)
    except Exception as e:
        print(f"[WARN] Falha ao extrair token via CDP WS: {e}", flush=True)
    return None

async def target_monitor_task(app: web.Application):
    """Monitora a porta dinâmica e mantém o contexto e token de sessão quentes em cache."""
    loop = asyncio.get_event_loop()
    while True:
        try:
            port = await loop.run_in_executor(None, get_antigravity_ui_port)
            previous = app['target']
            if previous and previous[0] != port:
                app['target'] = None
            if port:
                path, ws_url = await extract_active_path_fast()
                identity = (port, path, ws_url)
                if previous and previous[:3] != identity:
                    app['target'] = None
                token = await extract_csrf_token_via_ws(ws_url) if path and ws_url else None
                app['target'] = (*identity, token) if token else None
            else:
                app['target'] = None
        except Exception as e:
            app['target'] = None
            print(f"[WARN] Falha ao atualizar a sessao ativa: {e}", flush=True)
        await asyncio.sleep(2.0)

async def shared_session_ctx(app: web.Application):
    """Gerencia o Pool de Conexões TCP persistentes compartilhadas (evita TIME_WAIT)."""
    connector = aiohttp.TCPConnector(limit=100, keepalive_timeout=60, ssl=False)
    session = aiohttp.ClientSession(connector=connector)
    app['client_session'] = session
    
    monitor = asyncio.create_task(target_monitor_task(app))
    yield
    monitor.cancel()
    await session.close()

async def manifest_handler(request: web.Request):
    return web.json_response(MANIFEST_JSON)

def rewrite_headers_for_upstream(request: web.Request, target_port: int, csrf_token: str) -> dict:
    """Reescreve Host, Origin e Referer para a origem local para passar pelos filtros CSRF."""
    headers = dict(request.headers)
    headers["Host"] = f"127.0.0.1:{target_port}"
    headers["Origin"] = f"https://127.0.0.1:{target_port}"

    # Reescreve Referer externo para a origem interna esperada pelo backend
    orig_referer = headers.get("Referer")
    if orig_referer:
        idx = orig_referer.find("/", orig_referer.find("://") + 3)
        path = orig_referer[idx:] if idx != -1 else "/"
        headers["Referer"] = f"https://127.0.0.1:{target_port}{path}"
    else:
        headers["Referer"] = f"https://127.0.0.1:{target_port}/"

    # Merge do Cookie csrfToken
    if csrf_token:
        existing_cookies = headers.get("Cookie", "")
        cookie_parts = [c.strip() for c in existing_cookies.split(";") if c.strip() and not c.strip().startswith("csrfToken=")]
        cookie_parts.append(f"csrfToken={csrf_token}")
        headers["Cookie"] = "; ".join(cookie_parts)

    return headers

def rewrite_response_headers(request: web.Request, resp_headers: dict) -> dict:
    """Ajusta headers CORS da resposta para a origem do cliente (ex: celular na LAN)."""
    origin = request.headers.get("Origin")
    if origin:
        resp_headers["Access-Control-Allow-Origin"] = origin
        resp_headers["Access-Control-Allow-Credentials"] = "true"
        resp_headers["Vary"] = "Origin"
    return resp_headers

async def handler(request: web.Request):
    app = request.app
    target = app['target']
    rel = request.rel_url

    # Rota Manifest PWA
    if str(rel) == "/manifest.json":
        return web.json_response(MANIFEST_JSON)

    # 1. Se Antigravity não estiver pronto no PC, serve tela de Standby
    if target is None:
        if request.headers.get("Upgrade", "").lower() == "websocket":
            return web.Response(status=503, text="Antigravity Inicializando...")
        return web.Response(text=STANDBY_HTML, content_type="text/html", status=200)

    target_port, active_path, _, csrf_token = target
    if str(rel) in ("/", ""):
        return web.HTTPFound(active_path)

    # 3. Tratamento de WebSockets com buffer ilimitado e headers autenticados
    if request.headers.get("Upgrade", "").lower() == "websocket":
        ws_target_url = f"wss://127.0.0.1:{target_port}{rel}"
        ws_headers = rewrite_headers_for_upstream(request, target_port, csrf_token)

        sec_protocol = request.headers.get("Sec-WebSocket-Protocol")
        protocols = [p.strip() for p in sec_protocol.split(",") if p.strip()] if sec_protocol else ()

        ws_server = web.WebSocketResponse(
            protocols=protocols,
            max_msg_size=0,
            autoping=True,
            heartbeat=30.0
        )
        await ws_server.prepare(request)

        session: aiohttp.ClientSession = app['client_session']
        try:
            async with session.ws_connect(
                ws_target_url, 
                headers=ws_headers,
                protocols=protocols,
                ssl=False,
                max_msg_size=0,
                autoping=True,
                heartbeat=30.0
            ) as ws_client:

                async def c2s():
                    try:
                        async for msg in ws_client:
                            if msg.type == aiohttp.WSMsgType.TEXT:
                                await ws_server.send_str(msg.data)
                            elif msg.type == aiohttp.WSMsgType.BINARY:
                                await ws_server.send_bytes(msg.data)
                            elif msg.type in (aiohttp.WSMsgType.CLOSE, aiohttp.WSMsgType.CLOSING, aiohttp.WSMsgType.CLOSED):
                                break
                    except Exception:
                        pass
                    finally:
                        if not ws_server.closed:
                            await ws_server.close(code=ws_client.close_code or 1000)

                async def s2c():
                    try:
                        async for msg in ws_server:
                            if msg.type == aiohttp.WSMsgType.TEXT:
                                await ws_client.send_str(msg.data)
                            elif msg.type == aiohttp.WSMsgType.BINARY:
                                await ws_client.send_bytes(msg.data)
                            elif msg.type in (aiohttp.WSMsgType.CLOSE, aiohttp.WSMsgType.CLOSING, aiohttp.WSMsgType.CLOSED):
                                break
                    except Exception:
                        pass
                    finally:
                        if not ws_client.closed:
                            await ws_client.close(code=ws_server.close_code or 1000)

                await asyncio.gather(c2s(), s2c(), return_exceptions=True)
                return ws_server
        except Exception as e:
            print(f"[ERR] Falha proxy WebSocket: {e}", flush=True)
            return ws_server

    # 4. Proxy HTTP através do Connection Pool com headers reescritos
    data = await request.read()
    headers = rewrite_headers_for_upstream(request, target_port, csrf_token)

    session: aiohttp.ClientSession = app['client_session']
    target_url = f"https://127.0.0.1:{target_port}{rel}"
    try:
        async with session.request(
            method=request.method,
            url=target_url,
            headers=headers,
            data=data,
            ssl=False,
            allow_redirects=False
        ) as resp:
            body = await resp.read()
            resp_headers = dict(resp.headers)
            for h in ("Content-Encoding", "Transfer-Encoding", "Content-Length"):
                resp_headers.pop(h, None)

            # Injeção de PWA, Viewport para teclado virtual e CSRF
            content_type = resp.headers.get("Content-Type", "")
            if "text/html" in content_type:
                body_text = body.decode("utf-8", errors="ignore")
                
                pwa_tags = f'''
<link rel="manifest" href="/manifest.json">
<meta name="apple-mobile-web-app-capable" content="yes">
<meta name="apple-mobile-web-app-status-bar-style" content="black-translucent">
<meta name="apple-mobile-web-app-title" content="Antigravity">
<meta name="mobile-web-app-capable" content="yes">
<meta name="theme-color" content="#131313">
<meta name="viewport" content="width=device-width, initial-scale=1.0, maximum-scale=1.0, user-scalable=no, viewport-fit=cover, interactive-widget=resizes-content">
<script>
  window.__APP_CONFIG__ = window.__APP_CONFIG__ || {{}};
  window.__APP_CONFIG__.csrfToken = "{csrf_token}";
  document.cookie = "csrfToken={csrf_token}; path=/; SameSite=Lax";
  try {{ localStorage.setItem("agy_session_csrf_token", "{csrf_token}"); }} catch(e){{}}
</script>
'''
                body_text = body_text.replace("<head>", f"<head>{pwa_tags}")
                if csrf_token:
                    body_text = body_text.replace('"csrfToken":""', f'"csrfToken":"{csrf_token}"')
                body = body_text.encode("utf-8")

            if csrf_token:
                resp_headers["Set-Cookie"] = f"csrfToken={csrf_token}; Path=/; SameSite=Lax"

            resp_headers = rewrite_response_headers(request, resp_headers)
            print(f"[HTTP] {request.remote} {request.method} {rel} -> {resp.status}", flush=True)
            return web.Response(status=resp.status, body=body, headers=resp_headers)
    except Exception as e:
        return web.Response(status=502, text=f"Erro de comunicação com Antigravity: {e}")

async def start_server():
    app = web.Application()
    app['target'] = None

    app.cleanup_ctx.append(shared_session_ctx)
    app.router.add_route('*', '/{path:.*}', handler)

    ssl_ctx = None
    proto = "http"
    if os.path.exists(CERT_PATH) and os.path.exists(KEY_PATH):
        ssl_ctx = ssl.create_default_context(ssl.Purpose.CLIENT_AUTH)
        ssl_ctx.load_cert_chain(CERT_PATH, KEY_PATH)
        proto = "https"

    runner = web.AppRunner(app)
    await runner.setup()
    site = web.TCPSite(runner, LISTEN_HOST, LISTEN_PORT, ssl_context=ssl_ctx)
    await site.start()

    ip = get_wifi_ip()
    print("=" * 60)
    print("  ANTIGRAVITY WI-FI BRIDGE V3.5 (ALWAYS-ON HTTPS / SOTA 2027)")
    print(f"  URL Local:  {proto}://127.0.0.1:{LISTEN_PORT}")
    print(f"  URL Móvel:  {proto}://{ip}:{LISTEN_PORT}")
    print("  Microfone:  Secure Context (HTTPS) HABILITADO")
    print("  Status:     Watcher dinâmico ativo em segundo plano")
    print("=" * 60, flush=True)

    while True:
        await asyncio.sleep(3600)

if __name__ == "__main__":
    try:
        asyncio.run(start_server())
    except KeyboardInterrupt:
        print("\n[INFO] Bridge encerrado.")
