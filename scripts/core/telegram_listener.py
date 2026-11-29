import os
import sys
import time
import requests

# Insere a raiz no sys.path para importar o telegram_notify
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

# Força codificação UTF-8
if sys.stdout.encoding != 'utf-8':
    try:
        sys.stdout.reconfigure(encoding='utf-8')
    except:
        pass

# Configurações
TOKEN = os.environ.get("TELEGRAM_BOT_TOKEN")
AUTHORIZED_ID = 1279712029
STAGING_DIR = r"d:\neuralclaw\staging\ingresso"
os.makedirs(STAGING_DIR, exist_ok=True)

# Importa a notificação com fallback resiliente
try:
    from scripts.utils.telegram_notify import send_telegram_msg
except ImportError:
    def send_telegram_msg(text: str):
        url = f"https://api.telegram.org/bot{TOKEN}/sendMessage"
        requests.post(url, json={"chat_id": AUTHORIZED_ID, "text": text, "parse_mode": "Markdown"})
        return True

def handle_document_or_photo(file_id, filename):
    print(f"[LISTENER] Solicitando link do file_id: {file_id}")
    file_info_url = f"https://api.telegram.org/bot{TOKEN}/getFile"
    try:
        res = requests.post(file_info_url, json={"file_id": file_id}, timeout=15)
        if res.status_code != 200:
            print(f"[LISTENER] Erro ao chamar getFile: {res.text}")
            return False
        
        file_path = res.json().get("result", {}).get("file_path")
        if not file_path:
            print("[LISTENER] file_path não retornado pelo Telegram.")
            return False
            
        download_url = f"https://api.telegram.org/file/bot{TOKEN}/{file_path}"
        target_path = os.path.join(STAGING_DIR, filename)
        
        print(f"[LISTENER] Baixando de {download_url} para {target_path}")
        response = requests.get(download_url, stream=True, timeout=30)
        if response.status_code == 200:
            with open(target_path, "wb") as f:
                for chunk in response.iter_content(chunk_size=8192):
                    f.write(chunk)
            print(f"[LISTENER] Arquivo salvo com sucesso: {target_path}")
            return True
        else:
            print(f"[LISTENER] Erro no download do arquivo: Status {response.status_code}")
            return False
    except Exception as e:
        print(f"[LISTENER] Exceção durante o download: {e}")
        return False

def listen():
    if not TOKEN:
        print("[❌ ERROR] TELEGRAM_BOT_TOKEN não encontrada no ambiente. Abortando.")
        sys.exit(1)
        
    print(f"[LISTENER] Rádio Escuta Telegram ativo. Autorizado apenas Chat ID: {AUTHORIZED_ID}")
    
    offset = None
    # Faz uma chamada inicial rápida com offset=-1 para ignorar msgs antigas acumuladas no bot
    try:
        r = requests.get(f"https://api.telegram.org/bot{TOKEN}/getUpdates?offset=-1&timeout=0", timeout=5)
        if r.status_code == 200:
            updates = r.json().get("result", [])
            if updates:
                offset = updates[-1]["update_id"] + 1
                print(f"[LISTENER] Offset inicial configurado para ignorar pendências: {offset}")
    except Exception as e:
        print(f"[LISTENER] Erro ao limpar pendências: {e}")

    while True:
        try:
            url = f"https://api.telegram.org/bot{TOKEN}/getUpdates"
            params = {"timeout": 20}
            if offset is not None:
                params["offset"] = offset
                
            res = requests.get(url, params=params, timeout=25)
            if res.status_code != 200:
                print(f"[LISTENER] Erro ao buscar atualizações (Status {res.status_code}): {res.text}")
                time.sleep(5)
                continue
                
            updates = res.json().get("result", [])
            for update in updates:
                offset = update["update_id"] + 1
                
                # Segurança: extrai mensagem
                message = update.get("message")
                if not message:
                    continue
                    
                chat = message.get("chat", {})
                chat_id = chat.get("id")
                
                if chat_id != AUTHORIZED_ID:
                    print(f"[LISTENER] Mensagem ignorada de Chat ID não autorizado: {chat_id}")
                    continue
                
                file_id = None
                filename = None
                
                # 1. Verifica se é vídeo
                if "video" in message:
                    video = message["video"]
                    file_id = video.get("file_id")
                    filename = video.get("file_name") or f"video_{int(time.time())}.mp4"
                
                # 2. Verifica se é documento (com extensão válida de mídia)
                elif "document" in message:
                    doc = message["document"]
                    mime = doc.get("mime_type", "")
                    doc_name = doc.get("file_name", "")
                    # Permite apenas imagens e vídeos por extensão ou mime type
                    if "video" in mime or "image" in mime or doc_name.lower().endswith(('.mp4', '.png', '.jpg', '.jpeg')):
                        file_id = doc.get("file_id")
                        filename = doc_name or f"doc_{int(time.time())}"
                
                # 3. Verifica se é foto (pega o maior tamanho)
                elif "photo" in message:
                    photos = message["photo"]
                    if photos:
                        photo = photos[-1]
                        file_id = photo.get("file_id")
                        filename = f"photo_{int(time.time())}.jpg"
                        
                if file_id and filename:
                    print(f"[LISTENER] Mídia capturada: {filename} (ID: {file_id})")
                    # Garante que o TELEGRAM_CHAT_ID está setado para a notificação
                    os.environ["TELEGRAM_CHAT_ID"] = str(AUTHORIZED_ID)
                    
                    if handle_document_or_photo(file_id, filename):
                        send_telegram_msg("📥 Munição descarregada em Staging. O Cron processará no próximo ciclo.")
                        
            time.sleep(1)
        except Exception as e:
            print(f"[LISTENER] Ocorreu uma exceção no loop: {e}")
            time.sleep(5)

if __name__ == "__main__":
    listen()
