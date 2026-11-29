import os
import sys

_DIR = os.path.dirname(os.path.abspath(__file__))
BASE_DIR = os.path.abspath(os.path.join(_DIR, "..", ".."))
if BASE_DIR not in sys.path:
    sys.path.append(BASE_DIR)

try:
    from scripts.tools.seal_openrouter import unseal_key
except ImportError as e:
    print(f"❌ [UNSEAL_GAP] Erro: {e}")
    sys.exit(1)

def main():
    key = unseal_key()
    if key:
        print(key)
        sys.exit(0)
    else:
        sys.exit(1)

if __name__ == "__main__":
    main()
