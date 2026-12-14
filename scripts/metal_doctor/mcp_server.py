"""NeuralClaw Metal Doctor — Servidor MCP portátil (stdio JSON-RPC 2.0)."""

import json
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from dashboard_server import get_health_snapshot, recover_port

TOOLS = [
    {
        "name": "check_metal_health",
        "description": "Verifica o status UP/DOWN de todos os sockets locais do NeuralClaw.",
        "inputSchema": {"type": "object", "properties": {}},
    },
    {
        "name": "recover_service",
        "description": "Tenta recuperar imediatamente um serviço NeuralClaw pela porta (ex: 9340, 8787).",
        "inputSchema": {
            "type": "object",
            "properties": {"port": {"type": "integer", "description": "Porta TCP do serviço"}},
            "required": ["port"],
        },
    },
    {
        "name": "get_dashboard_url",
        "description": "Retorna a URL do dashboard leve do Metal Doctor.",
        "inputSchema": {"type": "object", "properties": {}},
    },
]


def handle_request(req: dict) -> dict | None:
    method = req.get("method")
    req_id = req.get("id")

    if method == "initialize":
        return {
            "jsonrpc": "2.0",
            "id": req_id,
            "result": {
                "protocolVersion": "2024-11-05",
                "capabilities": {"tools": {}},
                "serverInfo": {"name": "neuralclaw-metal-doctor", "version": "1.0.0"},
            },
        }
    if method == "notifications/initialized":
        return None
    if method == "tools/list":
        return {"jsonrpc": "2.0", "id": req_id, "result": {"tools": TOOLS}}
    if method == "tools/call":
        params = req.get("params", {})
        name = params.get("name")
        args = params.get("arguments", {})
        if name == "check_metal_health":
            payload = get_health_snapshot()
        elif name == "recover_service":
            payload = recover_port(int(args["port"]))
        elif name == "get_dashboard_url":
            payload = {"url": "http://127.0.0.1:9345"}
        else:
            return {"jsonrpc": "2.0", "id": req_id, "error": {"code": -32601, "message": f"Tool desconhecida: {name}"}}
        return {
            "jsonrpc": "2.0",
            "id": req_id,
            "result": {"content": [{"type": "text", "text": json.dumps(payload, ensure_ascii=False, indent=2)}]},
        }
    return {"jsonrpc": "2.0", "id": req_id, "error": {"code": -32601, "message": f"Método desconhecido: {method}"}}


def main() -> None:
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            req = json.loads(line)
            resp = handle_request(req)
            if resp is not None:
                sys.stdout.write(json.dumps(resp, ensure_ascii=False) + "\n")
                sys.stdout.flush()
        except Exception as e:
            sys.stdout.write(json.dumps({"jsonrpc": "2.0", "id": None, "error": {"code": -32603, "message": str(e)}}) + "\n")
            sys.stdout.flush()


if __name__ == "__main__":
    main()
