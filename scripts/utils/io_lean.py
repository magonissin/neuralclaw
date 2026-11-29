import time

def lean_write_lock(filepath, content, max_retries=5):
    """Escreve no disco com backoff exponencial para evitar colisão de Mutex no Windows."""
    for attempt in range(max_retries):
        try:
            with open(filepath, 'w', encoding='utf-8') as f:
                f.write(content)
            return True
        except PermissionError:
            if attempt == max_retries - 1:
                raise RuntimeError(f"[MUTEX FATAL] Falha ao adquirir lock em {filepath}")
            time.sleep(0.1 * (2 ** attempt)) # Backoff: 0.1s, 0.2s, 0.4s, 0.8s...
