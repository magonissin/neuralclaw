import os
import sys
import asyncio
import httpx
from datetime import datetime

# Garante acesso à raiz do projeto
BASE_DIR = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

async def scout_media(staging_dir: str) -> str:
    """Visão: Lê o diretório e seleciona o ficheiro de mídia válido mais recente."""
    print(f"[SCOUT] Inspecionando diretório de ingresso: {staging_dir}")
    if not os.path.exists(staging_dir):
        os.makedirs(staging_dir, exist_ok=True)
        print("[SCOUT] Diretório não existia. Criado agora.")
        
    all_files = [os.path.join(staging_dir, f) for f in os.listdir(staging_dir) if os.path.isfile(os.path.join(staging_dir, f))]
    
    valid_extensions = {".mp4", ".png", ".jpg", ".jpeg"}
    valid_files = []
    
    for filepath in all_files:
        filename = os.path.basename(filepath)
        _, ext = os.path.splitext(filename.lower())
        
        try:
            size = os.path.getsize(filepath)
        except OSError:
            size = 0
            
        if size == 0 or ext not in valid_extensions:
            print(f"[WARNING] Arquivo {filename} inválido/vazio. Ignorando.")
            continue
            
        valid_files.append(filepath)
        
    if not valid_files:
        raise FileNotFoundError("Nenhum arquivo de mídia válido encontrado no diretório de ingresso.")
        
    # Ordena pelo ficheiro mais recente
    latest_file = max(valid_files, key=os.path.getmtime)
    print(f"[SCOUT] Ficheiro selecionado: {os.path.basename(latest_file)}")
    return latest_file

async def generate_cognition() -> str:
    """Cognição: Tenta gerar legenda viral via litellm. Falha para o Fallback se necessário."""
    fallback_text = "Automatização de ponta a ponta. O Agente observou, processou e publicou. O Cérebro está online na malha NeuralClaw. 🧠⚡ #AI #Automação #Cyberpunk"
    
    # Verifica se as chaves necessárias existem no ambiente do sistema
    required_keys = ["GEMINI_API_KEY", "OPENAI_API_KEY", "GROQ_API_KEY", "OPENROUTER_API_KEY"]
    if not any(os.environ.get(k) for k in required_keys):
        print("[COGNITION] Sem chaves de API no ambiente. Engatando Fallback (Absolute Lean).")
        return fallback_text
        
    try:
        from litellm import acompletion
        print("[COGNITION] Invocando LLM para geração viral via Proxy Local (Porta 4050)...")
        response = await acompletion(
            model="gpt-4o-mini",  # Roteado localmente para Groq / Llama 70B
            messages=[{"role": "user", "content": "Gere uma legenda viral curta (máximo 2 frases) sobre automação cyberpunk e IA para o perfil Bunker 4. Use emojis."}],
            max_tokens=100,
            api_base="http://127.0.0.1:4050",
            api_key="temp_key"
        )
        return response.choices[0].message.content.strip()
    except Exception as e:
        print(f"[COGNITION] Falha na invocação da LLM: {e}. Engatando Fallback.")
        return fallback_text

async def dispatch_payload(media_path: str, caption: str):
    """Orquestração & Ação: Monta o JSON e atira no Gateway."""
    url = "http://localhost:4097/api/v1/multipost"
    payload = {
        "profile": "bunker 4", # Ajustado para bater com o padrão de pastas se necessário
        "platforms": ["twitter", "tiktok"],
        "text": caption, # Para o api_multipost.py nativo
        "content": caption, # Mantido caso outros componentes leiam esta key
        "media_path": media_path
    }
    
    print(f"[ORCHESTRATOR] Disparando Payload JSON para {url}...")
    async with httpx.AsyncClient() as client:
        response = await client.post(url, json=payload, timeout=15.0)
        
        if response.status_code == 202:
            print(f"[✅ AÇÃO] SUCESSO. HTTP {response.status_code} | {response.text}")
        else:
            print(f"[❌ AÇÃO] ERRO. HTTP {response.status_code} | {response.text}")

async def main():
    print("=== [AGENTE PUBLISHER] INICIALIZANDO O CÉREBRO ===")
    staging_dir = r"d:\neuralclaw\staging\ingresso"
    
    try:
        # 1. Visão
        media_path = await scout_media(staging_dir)
        
        # 2. Cognição
        caption = await generate_cognition()
        print(f"\n[TEXTO GERADO]: {caption}\n")
        
        # 3. Ação
        await dispatch_payload(media_path, caption)
        
    except FileNotFoundError as fnf:
        print(f"[❌ ABORTADO] {fnf}")
    except Exception as e:
        print(f"[❌ ERRO CRÍTICO] Falha na pipeline do Agente: {e}")

if __name__ == "__main__":
    asyncio.run(main())
