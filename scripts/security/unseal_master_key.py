import sys
import os

# Adiciona o diretório de security ao path
sys.path.insert(0, os.path.dirname(__file__))
from nc_vault import load_vault

def unseal():
    vault = load_vault()
    key = vault.get("LITELLM_MASTER_KEY", "")
    if key:
        sys.stdout.write(key)

if __name__ == "__main__":
    unseal()
