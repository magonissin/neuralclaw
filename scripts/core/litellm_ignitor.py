import os
import sys
from litellm.proxy.proxy_cli import run_server

# === CONFIG SOBERANA ===
CONFIG_PATH = r"D:\neuralclaw\litellm\config.yaml"
PORT = 4000

def main():
    print(f"[🛡️ NEURALCLAW] Ignitor Soberano LiteLLM Hub")
    print(f"[DEBUG] PYTHONPATH: {os.environ.get('PYTHONPATH')}")
    if not os.path.exists(CONFIG_PATH):
        print(f"❌ Erro: Configuração não encontrada em {CONFIG_PATH}")
        sys.exit(1)
    
    print(f"[🛡️ NEURALCLAW] Tentando vincular socket em {PORT}...")
    try:
        run_server(
            host="127.0.0.1",
            port=PORT,
            config_file=CONFIG_PATH
        )
    except Exception as e:
        print(f"❌ Falha no motor LiteLLM: {e}")
        sys.exit(1)

if __name__ == "__main__":
    main()
