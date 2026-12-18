"""NeuralClaw Metal Doctor — Dashboard leve (:9345) + Auto-Cura de sockets."""

import asyncio
import json
import os
import socket
import subprocess
import sys
import time
from aiohttp import web

LISTEN_HOST = "127.0.0.1"
LISTEN_PORT = 9345
BASE_DIR = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
PYTHONW = os.path.join(os.path.dirname(sys.executable), "pythonw.exe")

SERVICES = [
    {"port": 4000, "name": "LiteLLM / NIM Router", "cmd": None},
    {"port": 4096, "name": "OpenCode Engine", "cmd": None},
    {"port": 4097, "name": "NeuralClaw Daemon", "cmd": None},
    {"port": 8787, "name": "Dashboard Principal", "cmd": [PYTHONW, os.path.join(BASE_DIR, "scripts", "dashboard.py")]},
    {"port": 11434, "name": "Ollama Local", "cmd": None},
    {"port": 6379, "name": "Redis Cache", "cmd": None},
    {"port": 9333, "name": "Watchdog / CDP", "cmd": [os.path.expanduser(r"~\AppData\Local\Programs\Antigravity\Antigravity.exe"), "--remote-debugging-port=9333", "--enable-gpu-rasterization", "--enable-accelerated-2d-canvas", "--ignore-gpu-blacklist", "--use-gl=desktop", "--enable-features=WebGPU,GPU", "--user-data-dir=" + os.path.expanduser(r"~\.gemini\antigravity-ide-profile")]},
    {"port": 9340, "name": "Antigravity Wi-Fi Bridge", "cmd": [PYTHONW, os.path.join(BASE_DIR, "scripts", "bridge", "antigravity_wifi_bridge.py")]},
]

LAST_HEAL: dict[int | str, float] = {}
HEAL_COOLDOWN_SEC = 20.0
AUTOCOPY_SCRIPT = os.path.join(BASE_DIR, "scripts", "utils", "agy_autocopy_notify.py")


def is_autocopy_up() -> bool:
    try:
        r = subprocess.run(
            [
                "powershell",
                "-NoProfile",
                "-Command",
                "if (Get-CimInstance Win32_Process -Filter \"Name LIKE '%python%'\" | Where-Object { $_.CommandLine -match 'agy_autocopy_notify\\.py' }) { '1' } else { '0' }",
            ],
            capture_output=True,
            text=True,
            timeout=3,
            creationflags=subprocess.CREATE_NO_WINDOW,
        )
        return r.stdout.strip() == "1"
    except Exception:
        return False


def recover_autocopy() -> dict:
    if is_autocopy_up():
        return {"ok": True, "detail": "Auto-Copy + Popup já está UP"}
    now = time.time()
    if now - LAST_HEAL.get("PROC", 0) < HEAL_COOLDOWN_SEC:
        return {"ok": False, "detail": "Aguardando cooldown de recuperação"}
    LAST_HEAL["PROC"] = now
    try:
        subprocess.Popen(
            [PYTHONW, AUTOCOPY_SCRIPT],
            cwd=BASE_DIR,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            creationflags=subprocess.DETACHED_PROCESS | subprocess.CREATE_NEW_PROCESS_GROUP,
        )
        return {"ok": True, "detail": "Auto-cura disparada para Auto-Copy + Popup"}
    except Exception as e:
        return {"ok": False, "detail": f"Falha ao iniciar Auto-Copy + Popup: {e}"}


def is_port_up(port: int, timeout: float = 0.4) -> bool:
    try:
        with socket.create_connection(("127.0.0.1", port), timeout=timeout):
            return True
    except OSError:
        return False


def recover_port(port: int) -> dict:
    svc = next((s for s in SERVICES if s["port"] == port), None)
    if not svc:
        return {"ok": False, "detail": f"Porta {port} desconhecida"}
    if is_port_up(port):
        return {"ok": True, "detail": f"{svc['name']} já está UP"}
    if not svc["cmd"]:
        return {"ok": False, "detail": f"{svc['name']} sem comando de auto-cura direto"}

    now = time.time()
    if now - LAST_HEAL.get(port, 0) < HEAL_COOLDOWN_SEC:
        return {"ok": False, "detail": "Aguardando cooldown de recuperação"}

    LAST_HEAL[port] = now
    try:
        subprocess.Popen(
            svc["cmd"],
            cwd=BASE_DIR,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            creationflags=subprocess.DETACHED_PROCESS | subprocess.CREATE_NEW_PROCESS_GROUP,
        )
        return {"ok": True, "detail": f"Auto-cura disparada para {svc['name']} (:{port})"}
    except Exception as e:
        return {"ok": False, "detail": f"Falha ao iniciar {svc['name']}: {e}"}


def get_health_snapshot() -> list[dict]:
    items: list[dict] = [
        {
            "port": s["port"],
            "name": s["name"],
            "up": is_port_up(s["port"]),
            "auto_heal": bool(s["cmd"]),
        }
        for s in SERVICES
    ]
    items.append(
        {
            "port": "PROC",
            "name": "Auto-Copy + Popup",
            "up": is_autocopy_up(),
            "auto_heal": True,
        }
    )
    return items


async def auto_heal_loop():
    while True:
        try:
            for s in SERVICES:
                if s["cmd"] and not is_port_up(s["port"]):
                    res = recover_port(s["port"])
                    print(f"[metal-doctor] {res['detail']}", flush=True)
            if not is_autocopy_up():
                res = recover_autocopy()
                print(f"[metal-doctor] {res['detail']}", flush=True)
        except Exception as e:
            print(f"[metal-doctor] Erro no loop: {e}", flush=True)
        await asyncio.sleep(5.0)


DASHBOARD_HTML = """<!DOCTYPE html>
<html lang="pt-BR">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>NeuralClaw Metal Doctor</title>
  <style>
    :root { --bg:#0d1117; --card:#161b22; --border:#30363d; --text:#e6edf3; --muted:#8b949e; --ok:#2ea043; --err:#f85149; --accent:#00e5ff; }
    * { box-sizing: border-box; margin: 0; padding: 0; }
    body { font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif; background: var(--bg); color: var(--text); padding: 24px; }
    header { display: flex; justify-content: space-between; align-items: center; max-width: 960px; margin: 0 auto 24px; }
    h1 { font-size: 1.35rem; font-weight: 600; display: flex; align-items: center; gap: 10px; }
    .dot { width: 10px; height: 10px; border-radius: 50%; background: var(--accent); box-shadow: 0 0 10px var(--accent); }
    .meta { font-size: 0.85rem; color: var(--muted); }
    .grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(220px, 1fr)); gap: 14px; max-width: 960px; margin: 0 auto; }
    .card { background: var(--card); border: 1px solid var(--border); border-radius: 10px; padding: 16px; display: flex; flex-direction: column; gap: 10px; }
    .top { display: flex; justify-content: space-between; align-items: center; }
    .port { font-family: monospace; font-size: 0.9rem; color: var(--accent); }
    .badge { font-size: 0.72rem; font-weight: 700; padding: 3px 8px; border-radius: 12px; text-transform: uppercase; }
    .up { background: rgba(46,160,67,0.15); color: #3fb950; border: 1px solid rgba(46,160,67,0.4); }
    .down { background: rgba(248,81,73,0.15); color: #ff7b72; border: 1px solid rgba(248,81,73,0.4); }
    .name { font-size: 0.95rem; font-weight: 500; }
    button { margin-top: auto; background: #21262d; color: var(--text); border: 1px solid var(--border); border-radius: 6px; padding: 6px 10px; cursor: pointer; font-size: 0.8rem; }
    button:hover { border-color: var(--accent); }
  </style>
</head>
<body>
  <header>
    <h1><span class="dot"></span> NeuralClaw Metal Doctor</h1>
    <div class="meta" id="updated">Atualizando...</div>
  </header>
  <div class="grid" id="grid"></div>
  <script>
    async function load() {
      const res = await fetch('/api/health');
      const data = await res.json();
      const grid = document.getElementById('grid');
      grid.innerHTML = data.services.map(s => `
        <div class="card">
          <div class="top">
            <span class="port">:${s.port}</span>
            <span class="badge ${s.up ? 'up' : 'down'}">${s.up ? 'UP' : 'DOWN'}</span>
          </div>
          <div class="name">${s.name}</div>
          ${(!s.up && s.auto_heal) ? `<button onclick="recover('${s.port}')">Recuperar agora</button>` : ''}
        </div>
      `).join('');
      document.getElementById('updated').textContent = 'Auto-cura ativa · ' + new Date().toLocaleTimeString();
    }
    async function recover(port) {
      await fetch('/api/recover/' + port, { method: 'POST' });
      setTimeout(load, 800);
    }
    load();
    setInterval(load, 3000);
  </script>
</body>
</html>
"""


async def handle_index(_request: web.Request) -> web.Response:
    return web.Response(text=DASHBOARD_HTML, content_type="text/html")


async def handle_health(_request: web.Request) -> web.Response:
    return web.json_response({"services": get_health_snapshot()})


async def handle_recover(request: web.Request) -> web.Response:
    raw = request.match_info["port"]
    if raw == "PROC":
        return web.json_response(recover_autocopy())
    return web.json_response(recover_port(int(raw)))


async def on_startup(app: web.Application) -> None:
    app["heal_task"] = asyncio.create_task(auto_heal_loop())


async def on_cleanup(app: web.Application) -> None:
    app["heal_task"].cancel()


def main() -> None:
    app = web.Application()
    app.router.add_get("/", handle_index)
    app.router.add_get("/api/health", handle_health)
    app.router.add_post("/api/recover/{port}", handle_recover)
    app.on_startup.append(on_startup)
    app.on_cleanup.append(on_cleanup)
    web.run_app(app, host=LISTEN_HOST, port=LISTEN_PORT, print=lambda *_: None)


if __name__ == "__main__":
    main()
