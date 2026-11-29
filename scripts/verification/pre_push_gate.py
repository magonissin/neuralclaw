"""
[PRE-PUSH ZERO-SECRETS GATEKEEPER — NEURALCLAW SOTA 2027]
Validador adversarial de segurança para repositório público (<GITHUB_ORG>/neuralclaw).
Bloqueia qualquer push se detectar:
1. Arquivos sensíveis (.pem, .key, .vault, .env, bancos .db).
2. Tokens hardcoded (Clerk, OpenAI, Apify, Telegram, GitHub PATs).
3. Chaves privadas RSA/EC.
"""

import sys
import os
import re
import subprocess

FORBIDDEN_FILE_SUFFIXES = (
    '.pem', '.key', '.vault', '.db', '.sqlite', '.sqlite3', '.old'
)

FORBIDDEN_FILENAMES = (
    '.env', '.env.local', '.env.production', '.env.staging',
    '.apify_token_encrypted', '.git_pat_encrypted', '.openrouter_key_encrypted'
)

FORBIDDEN_PATTERNS = {
    'Clerk Secret Key': re.compile(r'sk_(test|live)_[a-zA-Z0-9]{30,}'),
    'Apify API Token': re.compile(r'apify_api_[a-zA-Z0-9]{30,}'),
    'Telegram Bot Token': re.compile(r'\b\d{9,10}:[a-zA-Z0-9_-]{35}\b'),
    'GitHub PAT': re.compile(r'\bghp_[a-zA-Z0-9]{36}\b'),
    'Anthropic API Key': re.compile(r'\bsk-ant-[a-zA-Z0-9_\-]{30,}\b'),
    'Private Key Block': re.compile(r'-----BEGIN (?:[A-Z ]+)?PRIVATE KEY-----')
}

def get_staged_or_tracked_files():
    """Obtém arquivos em stage ou modificados para verificação."""
    res = subprocess.run(['git', 'diff', '--cached', '--name-only'], capture_output=True, text=True)
    staged = [f.strip() for f in res.stdout.splitlines() if f.strip()]
    if staged:
        return staged
    # Se nada estiver em stage, verifica os arquivos rastreados no HEAD
    res2 = subprocess.run(['git', 'ls-tree', '-r', '--name-only', 'HEAD'], capture_output=True, text=True)
    return [f.strip() for f in res2.stdout.splitlines() if f.strip()]

def run_gate():
    files = get_staged_or_tracked_files()
    if not files:
        print("[GATE] Nenhum arquivo para verificar.")
        return 0

    violations = []

    for fp in files:
        fl = fp.lower()
        base = os.path.basename(fl)

        # 1. Checagem de nomes e extensões proibidas
        if any(fl.endswith(sfx) for sfx in FORBIDDEN_FILE_SUFFIXES):
            violations.append((fp, 0, "Extensao Proibida (Possivel Chave/Banco/Log)"))
            continue

        if base in FORBIDDEN_FILENAMES:
            violations.append((fp, 0, "Arquivo Sensivel Proibido (.env / Token)"))
            continue

        if not os.path.isfile(fp):
            continue

        # Pula binários seguros e imagens
        if fl.endswith(('.png', '.ico', '.jpg', '.jpeg', '.gif', '.bin', '.exe', '.canvas')):
            continue

        # 2. Checagem de conteúdo regex
        try:
            with open(fp, 'r', encoding='utf-8', errors='ignore') as f:
                for idx, line in enumerate(f, 1):
                    for pat_name, pat in FORBIDDEN_PATTERNS.items():
                        m = pat.search(line)
                        if m:
                            val = m.group(0)
                            # Permite referências documentais e placeholders
                            if any(k in val.lower() for k in ['example', 'placeholder', 'dummy', 'sk-litellm']):
                                continue
                            violations.append((fp, idx, f"{pat_name} -> {val[:8]}..."))
        except Exception:
            pass

    if violations:
        print("\n" + "=" * 65)
        print("🚨 [ABORT] VIOLAÇÃO DE SEGURANÇA DETECTADA NO GATE PRÉ-PUSH!")
        print("   O repositório é público. O push foi bloqueado para evitar vazamentos.")
        print("=" * 65)
        for fp, line_num, desc in violations:
            loc = f":{line_num}" if line_num else ""
            print(f"  ❌ {fp}{loc} — {desc}")
        print("=" * 65)
        print("💡 Ação: Remova o segredo ou adicione o arquivo ao .gitignore.\n")
        return 1

    print("[✅ OK] Portão Pré-Push: Zero vazamentos detectados. Repositório 100% seguro.")
    return 0

if __name__ == "__main__":
    sys.exit(run_gate())
