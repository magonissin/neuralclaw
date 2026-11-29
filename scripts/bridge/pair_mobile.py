"""
[PAIR MOBILE — ANTIGRAVITY WI-FI]
Inicia a ponte móvel (se inativa) e exibe QR Code ASCII no terminal para pareamento rápido com o celular.
"""

import os
import sys
import time
import socket
import subprocess
import qrcode
import io

BASE_DIR = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

BRIDGE_SCRIPT = os.path.join(BASE_DIR, "scripts", "bridge", "antigravity_wifi_bridge.py")
BRIDGE_PORT = 9340
CERT_PATH = os.path.join(BASE_DIR, "security", "certs", "antigravity_bridge_cert.pem")
KEY_PATH = os.path.join(BASE_DIR, "security", "certs", "antigravity_bridge_key.pem")

def is_port_listening(port: int) -> bool:
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    s.settimeout(0.5)
    try:
        s.connect(("127.0.0.1", port))
        s.close()
        return True
    except Exception:
        return False

def get_wifi_ip() -> str:
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))
        ip = s.getsockname()[0]
        s.close()
        return ip
    except Exception:
        return "127.0.0.1"

def print_ascii_qr(url: str):
    qr = qrcode.QRCode(border=1)
    qr.add_data(url)
    qr.make(fit=True)
    f = io.StringIO()
    qr.print_ascii(out=f, invert=True)
    f.seek(0)
    print(f.read())

def main():
    if not is_port_listening(BRIDGE_PORT):
        print(f"[*] Iniciando Antigravity Wi-Fi Bridge na porta {BRIDGE_PORT}...")
        pythonw = "pythonw.exe"
        subprocess.Popen(
            [pythonw, BRIDGE_SCRIPT],
            cwd=BASE_DIR,
            creationflags=subprocess.CREATE_NEW_PROCESS_GROUP if os.name == 'nt' else 0,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL
        )
        time.sleep(2)

    if not is_port_listening(BRIDGE_PORT):
        print("[ERRO] Falha ao iniciar a ponte móvel. Verifique se o Antigravity está aberto.")
        sys.exit(1)

    ip = get_wifi_ip()
    proto = "https" if (os.path.exists(CERT_PATH) and os.path.exists(KEY_PATH)) else "http"
    url = f"{proto}://{ip}:{BRIDGE_PORT}"

    print("\n" + "=" * 54)
    print("      🚀 ANTIGRAVITY MOBILE — PAREAMENTO WI-FI")
    print("=" * 54)
    print(f"  URL DIRETA: {url}\n")
    print("  Escaneie o QR Code abaixo com a câmera do celular:")
    print("-" * 54)
    print_ascii_qr(url)
    print("-" * 54)
    print("  DICA DE SÓCIO:")
    print("  1. Certifique-se de que o celular está no mesmo Wi-Fi.")
    print("  2. Se abrir aviso de certificado auto-assinado no Chrome móvel:")
    print("     Toque em 'Avançado' -> 'Prosseguir para 192.168.0.185 (não seguro)'.")
    print("  3. Toque no menu do navegador -> 'Adicionar à Tela de Início'.")
    print("  4. O Antigravity abrirá como um Web App (PWA) em tela cheia!")
    print("=" * 54 + "\n")

if __name__ == "__main__":
    main()
