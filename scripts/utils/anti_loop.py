import redis
import hashlib
import sys
import logging
import os

# Configuração de persistência (TITANIUM DOCTRINE)
log_path = r"D:\neuralclaw\logs\healer.log"
os.makedirs(os.path.dirname(log_path), exist_ok=True)
logging.basicConfig(
    filename=log_path,
    level=logging.INFO,
    format='[%(asctime)s] [ANTI-LOOP] %(message)s'
)

def check_and_register(query: str, ttl: int = 60) -> bool:
    """
    Cria um hash SHA-256 da query (normalizada) e registra no Redis.
    Retorna True se o loop for detectado, False caso contrario.
    Implementacao Fail-Open com persistencia em disco.
    """
    normalized = query.strip().lower()
    q_hash = hashlib.sha256(normalized.encode('utf-8')).hexdigest()
    key = f"antiloop:{q_hash}"

    try:
        r = redis.Redis(host='localhost', port=6379, db=0, socket_timeout=1)
        if r.exists(key):
            return True

        r.setex(key, ttl, "active")
        return False
    except Exception as e:
        msg = f"FAIL_SAFE_OPEN: Redis offline. Query-Hash: {q_hash} | Erro: {e}"
        logging.warning(msg)
        sys.stderr.write(f"[ANTI-LOOP-WARN] {msg}\n")
        return False

if __name__ == "__main__":
    if len(sys.argv) > 1:
        res = check_and_register(" ".join(sys.argv[1:]))
        print(f"Loop detectado: {res}")
