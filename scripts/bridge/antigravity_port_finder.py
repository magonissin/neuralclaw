"""
[ANTIGRAVITY PORT FINDER]
Descobre deterministamente a porta HTTPS local ativa que serve a UI do Antigravity.
"""

import sys
import psutil
import urllib.request
import ssl

ctx = ssl.create_default_context()
ctx.check_hostname = False
ctx.verify_mode = ssl.CERT_NONE

def is_antigravity_ui_port(port: int) -> bool:
    """Verifica se a porta responde com a UI do Antigravity."""
    try:
        url = f"https://127.0.0.1:{port}/"
        req = urllib.request.Request(url, headers={"User-Agent": "AntigravityProbe/1.0"})
        with urllib.request.urlopen(req, context=ctx, timeout=1.5) as resp:
            data = resp.read(2048).decode("utf-8", errors="ignore")
            if "Antigravity" in data or "__APP_CONFIG__" in data:
                return True
    except Exception:
        pass
    return False

def get_antigravity_ui_port() -> int:
    """Retorna a porta TCP local ativa que serve a UI do Antigravity."""
    candidate_ports = set()
    for proc in psutil.process_iter(['name', 'pid']):
        try:
            name = (proc.info.get('name') or '').lower()
            if 'language_server' in name or 'antigravity' in name:
                for conn in proc.net_connections(kind='tcp'):
                    if conn.status == psutil.CONN_LISTEN and conn.laddr.ip in ('127.0.0.1', '0.0.0.0'):
                        candidate_ports.add(conn.laddr.port)
        except (psutil.AccessDenied, psutil.NoSuchProcess, psutil.ZombieProcess):
            continue

    # Exclui portas de infraestrutura conhecidas
    candidate_ports.difference_update({9333, 4000, 4096, 4097, 8787, 11434, 6379, 18789})

    for p in sorted(candidate_ports):
        if is_antigravity_ui_port(p):
            return p
            
    return None

if __name__ == "__main__":
    port = get_antigravity_ui_port()
    if port:
        print(f"[PORT_FOUND] Antigravity Web UI ativa na porta: {port}")
        sys.exit(0)
    else:
        print("[ERROR] Nenhuma porta ativa da UI do Antigravity encontrada.")
        sys.exit(1)
