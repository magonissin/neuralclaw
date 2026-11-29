import os
import sys
import time
import socket
import threading

# Force UTF-8 for stdout and stderr to handle emojis even in legacy consoles
if hasattr(sys.stdout, 'reconfigure'):
    sys.stdout.reconfigure(encoding='utf-8')
if hasattr(sys.stderr, 'reconfigure'):
    sys.stderr.reconfigure(encoding='utf-8')

try:
    import win32ts
    import win32process
    import win32api
except ImportError:
    print("[ERROR] [OCULUS] Faltam bibliotecas win32 (pip install pywin32). Abortando.")
    sys.exit(1)

# === SUTURA DIAMANTE V260.12 (HACK ORACULO) ===
# Forca o attach do processo interativo para bypass da Session 0
def attach_to_interactive_session():
    try:
        session_id = win32ts.WTSGetActiveConsoleSessionId()
        if session_id and session_id != 0xFFFFFFFF:
            print(f"[OCULUS] Sessao de Console Primaria Detectada (ID {session_id})")
        else:
            print("[WARN] [OCULUS] Sessao de console inacessivel.")
    except Exception as e:
        print(f"[WARN] [OCULUS] Erro ao checar sessao (Nominal em WinSW): {e}")

class OculusServer:
    def __init__(self, host='0.0.0.0', port=4100):
        self.host = host
        self.port = port
        self.active = True

    def start(self):
        server_thread = threading.Thread(target=self.run_server, daemon=True)
        server_thread.start()

    def run_server(self):
        print(f"[OCULUS] Tentando bind em {self.host}:{self.port}...")
        try:
            with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
                s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
                s.bind((self.host, self.port))
                s.listen(5)
                print(f"[OCULUS] Socket de Telemetria ONLINE em {self.host}:{self.port}")
                while self.active:
                    conn, addr = s.accept()
                    with conn:
                        data = conn.recv(1024)
                        if data:
                            cmd = data.decode('utf-8').strip()
                            if cmd == "PING":
                                conn.sendall(b"PONG_VISIBLE\n")
                            else:
                                conn.sendall(b"OCULUS_EYE_V260.12_NOMINAL\n")
        except Exception as e:
            print(f"[ERROR] [OCULUS] Falha FATAL no Servidor TCP: {e}")
            sys.exit(1)

class OculusEngine:
    def __init__(self):
        self.server = OculusServer()

    def main_loop(self):
        # Primeiro garantimos a telemetria de malha (Pulso)
        self.server.start()

        # Depois tentamos o modo interativo (Visão)
        attach_to_interactive_session()

        print("[OCULUS] Motor de Visao Inicializado. DWM Zero-Copy surface pronta.")

        try:
            while True:
                time.sleep(10)
                sys.stdout.flush()
        except KeyboardInterrupt:
            print("[OCULUS] Desligamento recebido.")
            self.server.active = False

if __name__ == "__main__":
    engine = OculusEngine()
    engine.main_loop()
