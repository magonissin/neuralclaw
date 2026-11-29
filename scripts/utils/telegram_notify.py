import os
import requests
import sys
from dotenv import load_dotenv

# Configuração Física
ENV_PATH = r"%USERPROFILE%\.openclaw\.env"
load_dotenv(dotenv_path=ENV_PATH)

# Injetar UTF-8 no buffer do Windows (Doutrina Titanium)
import sys
if sys.stdout.encoding != 'utf-8':
    try:
        sys.stdout.reconfigure(encoding='utf-8')
    except:
        pass

def send_telegram_msg(text: str):
    token = os.getenv("TELEGRAM_BOT_TOKEN")
    chat_id = os.getenv("TELEGRAM_CHAT_ID")

    if not token or not chat_id:
        print("❌ ERRO: Credenciais ausentes no Vault.")
        return False

    url = f"https://api.telegram.org/bot{token}/sendMessage"
    payload = {
        "chat_id": chat_id,
        "text": text,
        "parse_mode": "Markdown"
    }

    try:
        response = requests.post(url, json=payload, timeout=10)
        if response.status_code == 200:
            print(f"✅ Notificação despachada p/ {chat_id}")
            return True
        else:
            print(f"❌ Falha no despacho: {response.text}")
            return False
    except Exception as e:
        print(f"⚠️ Erro de rede: {e}")
        return False

if __name__ == "__main__":
    if len(sys.argv) > 1:
        msg = " ".join(sys.argv[1:])
        send_telegram_msg(msg)
    else:
        print("💡 Uso: python telegram_notify.py <mensagem>")
