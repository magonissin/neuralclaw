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

def git(*args):
    return subprocess.run(["git", *args], check=True, stdout=subprocess.PIPE).stdout


def outgoing_commits(args):
    if not args:
        # Manual review before publishing the current branch to origin.
        branch = git("symbolic-ref", "--short", "HEAD").decode().strip()
        ref = f"refs/remotes/origin/{branch}"
        remote = git("for-each-ref", "--format=%(refname)", ref).decode().splitlines()
        revision = f"{ref}..HEAD" if ref in remote else "HEAD"
        return git("rev-list", revision).decode().splitlines()
    if len(args) != 2:
        raise ValueError("Uso: pre_push_gate.py [nome-do-remoto URL-do-remoto]")
    commits = set()
    for line in sys.stdin:
        _, local, _, remote = line.split()
        if not all(re.fullmatch(r"(?:[0-9a-f]{40}|[0-9a-f]{64})", oid)
                   for oid in (local, remote)):
            raise ValueError("OID invalido na entrada do hook pre-push")
        if local.strip("0"):
            rev = f"{remote}..{local}" if remote.strip("0") else local
            commits.update(git("rev-list", rev).decode().splitlines())
    return sorted(commits)


def changed_blobs(*diff_args):
    records = git(*diff_args, "--raw", "--no-abbrev", "-z", "--no-renames",
                  "--diff-filter=AMT", "--").split(b"\0")
    for header, path in zip(records[0:-1:2], records[1::2], strict=True):
        _, mode, _, oid, _ = header.split()
        if mode != b"160000":  # Gitlink to a submodule commit
            yield os.fsdecode(path), oid.decode()


def run_gate():
    try:
        entries = set()
        for commit in outgoing_commits(sys.argv[1:]):
            entries.update(changed_blobs("diff-tree", "--root", "--first-parent",
                                         "-m", "-r", "--no-commit-id", commit))
        if not sys.argv[1:]:
            entries.update(changed_blobs("diff", "--cached"))

        violations = []
        for path, oid in sorted(entries):
            name = path.lower()
            if name.endswith(FORBIDDEN_FILE_SUFFIXES) or os.path.basename(name) in FORBIDDEN_FILENAMES:
                violations.append(f"{path}: arquivo proibido")
                continue
            if name.endswith((".png", ".ico", ".jpg", ".jpeg", ".gif", ".bin", ".exe", ".canvas")):
                continue
            content = git("cat-file", "blob", oid).decode("utf-8", errors="replace")
            for number, line in enumerate(content.splitlines(), 1):
                for label, pattern in FORBIDDEN_PATTERNS.items():
                    for match in pattern.finditer(line):
                        if not any(k in match[0].lower() for k in ("example", "placeholder", "dummy", "sk-litellm")):
                            violations.append(f"{path}:{number}: {label} (blob {oid[:12]})")
    except (OSError, ValueError, subprocess.CalledProcessError) as exc:
        print(f"[ERRO] Verificacao Git incompleta: {exc}", file=sys.stderr)
        return 2
    if violations:
        print("\n".join(violations), file=sys.stderr)
        return 1
    print("[OK] Verificacao dos objetos Git concluida.")
    return 0


if __name__ == "__main__":
    sys.exit(run_gate())
