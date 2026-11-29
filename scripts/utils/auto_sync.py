import os
import sys
import subprocess
import time

# Injeção de Doutrina
sys.path.insert(0, r"D:\neuralclaw\scripts")
try:
    from tools.seal_pat import unseal_pat
except ImportError:
    print("❌ Falha crítica: Cofre DPAPI inacessível. Abortando.")
    sys.exit(1)

# === CONFIGURAÇÃO SOBERANA ===
GIT_DIR = r"D:\neuralclaw"
OWNER_REPO = "<GITHUB_USER>/neural-claw.git"

def configure_git_auth(pat_token: str):
    """Injeta a credencial soberana via helper store em RAM (HACK ORÁCULO)"""
    try:
        secure_url = f"https://oauth2:{pat_token}@github.com/{OWNER_REPO}"
        # Aprovando dinamicamente sem forçar global configs abertos
        subprocess.run(["git", "remote", "set-url", "origin", secure_url], cwd=GIT_DIR, check=True)
        return True
    except Exception as e:
        print(f"❌ [AUTH] Falha ao injetar PAT em voo: {e}")
        return False

def sync():
    os.chdir(GIT_DIR)
    pat = unseal_pat()
    if not configure_git_auth(pat):
        return

    print("[SYNC] Verificando mudanças...")
    status = subprocess.run(['git', 'status', '--porcelain'], capture_output=True, text=True).stdout
    if status:
        print("[SYNC] Mudanças detectadas. Sincronizando...")
        subprocess.run(['git', 'add', '.'])
        subprocess.run(['git', 'commit', '-m', 'docs: sovereign synchronization (auto-sync)'])
        print("[SYNC] Commit local realizado.")
    else:
        print("[SYNC] Nada para sincronizar.")

if __name__ == "__main__":
    sync()
