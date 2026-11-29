#!/usr/bin/env python3
import sys
import os
import tempfile
from datetime import datetime

# Garante saída UTF-8 no console Windows
if sys.stdout.encoding != 'utf-8':
    try: sys.stdout.reconfigure(encoding='utf-8')
    except: pass

def log_physical(event: str):
    """Log de auditoria p/ depurar gatilhos do Electron."""
    log_path = r"D:\neuralclaw\logs\radio_emit.log"
    os.makedirs(os.path.dirname(log_path), exist_ok=True)
    timestamp = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    try:
        with open(log_path, "a", encoding="utf-8") as f:
            f.write(f"[{timestamp}] {event}\n")
            f.flush()
            os.fsync(f.fileno())
    except: pass

def emit_radio(message: str):
    """Atomic write + marcador soberano V210.2."""
    radio_dir = r"D:\neuralclaw\memory\radio"
    os.makedirs(radio_dir, exist_ok=True)
    target = os.path.join(radio_dir, "response.md")

    marker = f"\n\n[OVER_AND_OUT] {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n"
    payload = f"{message}{marker}"

    try:
        # Padrão Nuclear: Temp -> Fsync -> Replace
        fd, tmp_path = tempfile.mkstemp(suffix=".tmp", dir=radio_dir, text=True)
        with os.fdopen(fd, 'w', encoding='utf-8') as tmp:
            tmp.write(payload)
            tmp.flush()
            os.fsync(tmp.fileno())

        os.replace(tmp_path, target)
        log_physical(f"PACOTE_ENVIADO: {len(message)} chars -> {target}")
        print(f"[RADIO] Pacote Despachado -> {target}")
        return True
    except Exception as e:
        err_msg = f"FALHA_RADIO: {str(e)}"
        log_physical(err_msg)
        print(f"ERROR {err_msg}")
        return False

if __name__ == "__main__":
    msg = ""
    # SOTA 2026: High-Density Input Handling
    if len(sys.argv) > 2 and sys.argv[1] == "--file":
        file_path = sys.argv[2]
        if os.path.exists(file_path):
            with open(file_path, "r", encoding="utf-8") as f:
                msg = f.read()
        else:
            log_physical(f"ERRO: Arquivo {file_path} não encontrado.")
    elif len(sys.argv) > 1:
        msg = " ".join(sys.argv[1:])
    else:
        msg = sys.stdin.read().strip()

    if msg:
        emit_radio(msg)
    else:
        log_physical("AVISO: emit_radio chamado sem conteúdo.")

