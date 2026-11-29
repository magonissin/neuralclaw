import os
import sys
import asyncio
import traceback

# Garante acesso à raiz do projeto
BASE_DIR = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

from scripts.core.agents.agent_publisher import main as run_publisher
from scripts.core.services.nc_convo_ingestor import run_ingestor_async

TEST_MODE = False  # Alterar para False em produção (8h de intervalo)

# Intervalo de ingestão de conversas: 30 minutos
CONVO_INGESTOR_INTERVAL = 1800

async def _run_convo_ingestor():
    """Job de ingestão incremental de conversas do Antigravity → ChromaDB."""
    while True:
        try:
            result = await run_ingestor_async()
            if result.get("indexed", 0) > 0:
                print(f"[CRON:INGESTOR] {result['indexed']} conversa(s) indexada(s) em {result.get('duration_ms', 0)}ms.")
        except Exception as e:
            print(f"[CRON:INGESTOR] Falha silenciosa: {e}")
        await asyncio.sleep(CONVO_INGESTOR_INTERVAL)

async def cron_loop():
    print("[HEARTBEAT] Cron iniciado. Monitorando cadência de publicações.")

    interval = 60 if TEST_MODE else 28800
    if TEST_MODE:
        print("[WARNING] Modo de teste ativo: o loop rodará a cada 60 segundos.")
    else:
        print("[INFO] Modo de produção ativo: o loop rodará a cada 8 horas (28800 segundos).")

    # Inicia o job de ingestão de conversas em paralelo (a cada 30min)
    asyncio.create_task(_run_convo_ingestor())

    while True:
        try:
            print(f"\n[CRON] Iniciando ciclo de publicação...")
            await run_publisher()
        except Exception as e:
            print(f"[CRON ERROR] Falha no ciclo de publicação: {e}")
            traceback.print_exc()

        print(f"[CRON] Ciclo concluído. Dormindo por {interval} segundos...")
        await asyncio.sleep(interval)

def main():
    try:
        asyncio.run(cron_loop())
    except KeyboardInterrupt:
        print("\n[CRON] Finalizado pelo usuário.")

if __name__ == "__main__":
    main()
