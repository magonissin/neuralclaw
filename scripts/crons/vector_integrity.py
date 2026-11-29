import sqlite3
import time
import sys
import logging

# Doutrina Titanium: Logging limpo para stdout (capturado pelo cron pai)
logging.basicConfig(stream=sys.stdout, level=logging.INFO, format='[%(asctime)s] %(message)s')

DB_PATH = "D:/neuralclaw/chroma_db/chroma.sqlite3"
MAX_RETRIES = 5

def run_integrity():
    for attempt in range(1, MAX_RETRIES + 1):
        try:
            conn = sqlite3.connect(DB_PATH)
            # VACUUM locka o database, otimiza o armazenamento
            conn.execute("VACUUM;")
            # PRAGMA optimize utiliza estatísticas para melhorar planos de consulta
            conn.execute("PRAGMA optimize;")
            conn.close()
            logging.info("Integridade de vetor concluida (VACUUM + PRAGMA optimize).")
            sys.exit(0)
        except sqlite3.OperationalError as e:
            sleep_time = 2 ** (attempt - 1)  # Backoff Exponencial: 1, 2, 4, 8, 16

            if attempt < MAX_RETRIES:
                logging.warning(f"Database locked/OperationalError. Retentando em {sleep_time}s... (Tentativa {attempt}/{MAX_RETRIES})")
                time.sleep(sleep_time)
            else:
                logging.warning(f"Falha graciosa apos {MAX_RETRIES} tentativas: {e}. Execucao abortada para proteger a esteira PAI.")
                sys.exit(0) # Silêncio de falha para o cron seguir
        except Exception as e:
            logging.warning(f"Erro inesperado durante manutencao do vetor: {e}")
            sys.exit(0)

if __name__ == "__main__":
    run_integrity()
