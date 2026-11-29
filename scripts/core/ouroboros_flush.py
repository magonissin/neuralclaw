"""
[NC-OUROBOROS] Flush Letal de Heap — Chromium GC via CDP dinâmico.
Doutrina: Absolute Lean | Titanium V260.28-S
MANDATO: GET em /json para descoberta dinâmica e fire-and-forget.
"""

import httpx
import asyncio
import json

async def flush_heap(debug_port: int = 9222) -> str:
    """
    Descobre o WebSocketDebuggerUrl dinâmico e dispara o GC ao Chrome.
    Fire-and-forget (Timeout de 1s) para evitar deadlock do recv().
    """
    try:
        # 1. Descoberta Dinâmica do Target
        async with httpx.AsyncClient(timeout=2.0) as client:
            resp = await client.get(f"http://localhost:{debug_port}/json")
            if resp.status_code != 200:
                return f"[FLUSH SKIP] Porta {debug_port} inacessível."
            targets = resp.json()
        
        ws_url = next((t["webSocketDebuggerUrl"] for t in targets if t.get("type") == "page"), None)
        if not ws_url:
            return "[FLUSH SKIP] Nenhuma aba page ativa."

        # 2. Injeção CDP Fire-and-Forget (Sem recv() síncrono)
        import websockets
        async with asyncio.timeout(1.0):
            async with websockets.connect(ws_url) as ws:
                # Dispara os dois comandos sequencialmente e fecha
                for cmd_id, method in enumerate(["HeapProfiler.collectGarbage", "Network.clearBrowserCache"], 1):
                    await ws.send(json.dumps({"id": cmd_id, "method": method, "params": {}}))
        
        return "[FLUSH] GC/Cache Cleared. Heap Blindado."
    except Exception as e:
        # Absolute Lean: Fail-safe total. O processo principal nunca cai por causa do GC.
        return f"[FLUSH WARN] Erro físico: {e}"
