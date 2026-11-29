import os
import sys

_DIR = os.path.dirname(os.path.abspath(__file__))
BASE_DIR = os.path.abspath(os.path.join(_DIR, "..", ".."))
if BASE_DIR not in sys.path:
    sys.path.append(BASE_DIR)

try:
    # Redireciona para o componente core que cuida das chaves no cofre 
    from scripts.tools.seal_pat import unseal_pat
except ImportError as e:
    print(f"❌ [UNSEAL_GAP] Erro: Falha ao carregar o utilitário selado. {e}")
    sys.exit(1)

def main():
    pat = unseal_pat()
    if pat:
        # Apenas imprime o token para stdout de forma limpa para consumo das pipes
        # O LiteLLM Proxy captura o stdout e não escreve nos logs
        print(pat)
        sys.exit(0)
    else:
        print("❌ [UNSEAL_GAP] Não foi possível ler .git_pat_encrypted via win32crypt.", file=sys.stderr)
        sys.exit(1)

if __name__ == "__main__":
    main()
