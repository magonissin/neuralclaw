import os
import sys
import uuid
import json
import urllib.request
import urllib.error

# Garante que o módulo vizinho seja importado
sys.path.insert(0, os.path.dirname(__file__))
from nc_vault import save_vault, load_vault

def generate_key(master_key: str, alias: str, max_budget: float = None, tpm_limit: int = None) -> str:
    url = "http://localhost:4050/key/generate"
    headers = {
        "Authorization": f"Bearer {master_key}",
        "Content-Type": "application/json"
    }
    data = {"key_alias": alias}
    if max_budget is not None:
        data["max_budget"] = max_budget
    if tpm_limit is not None:
        data["tpm_limit"] = tpm_limit

    req = urllib.request.Request(url, data=json.dumps(data).encode("utf-8"), headers=headers, method="POST")
    try:
        with urllib.request.urlopen(req) as response:
            resp_data = json.loads(response.read().decode("utf-8"))
            return resp_data.get("key", "")
    except urllib.error.URLError as e:
        print(f"[FATAL] Erro ao comunicar com LiteLLM: {e}")
        return ""

def init():
    print("[INIT] Booting Secure Vault Generation...")
    
    vault = load_vault()
    if "LITELLM_MASTER_KEY" not in vault:
        master_key = "sk-" + str(uuid.uuid4())
        vault["LITELLM_MASTER_KEY"] = master_key
        save_vault(vault)
        print(f"[+] LITELLM_MASTER_KEY gerada e selada. Reinicie o serviço LiteLLM com esta chave via ENV antes de prosseguir com as Virtual Keys.")
        print(f"    Ação Recomendada: setx LITELLM_MASTER_KEY \"{master_key}\" /M")
        sys.exit(0)
    else:
        master_key = vault["LITELLM_MASTER_KEY"]

    print("[+] LITELLM_MASTER_KEY recuperada do cofre. Iniciando forja de Virtual Keys...")

    profiles = [
        {"alias": "ALPHA-ORCHESTRATOR", "max_budget": None, "tpm_limit": 50000},
        {"alias": "BETA-BUILD", "max_budget": 5.0, "tpm_limit": None},
        {"alias": "ORACLE-RAG", "max_budget": None, "tpm_limit": 200000},
        {"alias": "EMERGENCY-RESERVE", "max_budget": 50.0, "tpm_limit": None}
    ]

    keys_created = 0
    for profile in profiles:
        alias = profile["alias"]
        if alias not in vault:
            print(f"[*] Gerando chave para: {alias}...")
            key = generate_key(master_key, alias, profile.get("max_budget"), profile.get("tpm_limit"))
            if key:
                vault[alias] = key
                keys_created += 1
                print(f"    -> [OK] Chave {alias} gerada e protegida.")
            else:
                print(f"    -> [FAIL] Falha ao gerar chave para {alias}.")
        else:
            print(f"[~] Chave {alias} já existe no cofre. Pulando.")

    if keys_created > 0:
        save_vault(vault)
        print("[+] Cofre atualizado fisicamente.")
    
    print("\n[✅ VAULT INIT CONCLUÍDO] As chaves estão seladas no Kernel.")

if __name__ == "__main__":
    init()
