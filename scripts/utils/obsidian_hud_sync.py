import os
import time
import subprocess
from pathlib import Path

MUTEX_FILE = os.path.expandvars(r"$TEMP\neuralclaw_gateway.lock")
HUD_VAULT = Path(r"d:\neuralclaw\docs")
CACHE_FILE = HUD_VAULT / ".obsidian" / "canvas-cache.json"

def check_mutex_and_pull():
    if os.path.exists(MUTEX_FILE):
        print("[WARN] Mutex detectado. Modo read-only no Obsidian. Executando git pull --rebase --autostash...")
        subprocess.run(["git", "pull", "--rebase", "--autostash"], cwd=HUD_VAULT.parent, shell=True)
        time.sleep(0.8) # Debounce 800ms
        print("[OK] Sincronizacao e debounce aplicados.")

def force_canvas_reload():
    os.makedirs(CACHE_FILE.parent, exist_ok=True)
    CACHE_FILE.touch(exist_ok=True)
    print("[OK] .obsidian/canvas-cache.json tocado. Refresh instantaneo engatilhado.")

def main():
    print("[*] Iniciando Obsidian HUD Sync (V260.14)...")
    check_mutex_and_pull()
    force_canvas_reload()
    print("[OK] HUD sincronizado com sucesso.")

if __name__ == "__main__":
    main()
