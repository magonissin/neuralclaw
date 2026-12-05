"""
/RAIO-X — Compacta diretório/arquivo ignorando binários e envia para :4000 (ergo-experimental).
"""
from __future__ import annotations

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from agnostico_llm import ask_llm

SKIP_DIRS = {".git", "__pycache__", "node_modules", "venv", ".venv", ".pytest_cache", "dist", "build"}
TEXT_EXTS = {
    ".py", ".md", ".txt", ".json", ".yaml", ".yml", ".toml",
    ".ps1", ".sh", ".js", ".ts", ".html", ".css", ".sql",
}


def collect_target(target: str, max_chars: int = 180_000) -> tuple[str, int]:
    target = os.path.abspath(target)
    chunks: list[str] = []
    total = 0
    count = 0

    if os.path.isfile(target):
        with open(target, "r", encoding="utf-8", errors="ignore") as f:
            return f"=== {os.path.basename(target)} ===\n{f.read(max_chars)}", 1

    for root, dirs, files in os.walk(target):
        dirs[:] = [d for d in dirs if d not in SKIP_DIRS]
        for fname in sorted(files):
            ext = os.path.splitext(fname)[1].lower()
            if ext not in TEXT_EXTS:
                continue
            fpath = os.path.join(root, fname)
            rel = os.path.relpath(fpath, target)
            try:
                with open(fpath, "r", encoding="utf-8", errors="ignore") as f:
                    content = f.read()
            except OSError:
                continue
            block = f"\n=== {rel} ===\n{content}\n"
            if total + len(block) > max_chars:
                break
            chunks.append(block)
            total += len(block)
            count += 1

    return "".join(chunks), count


def main() -> None:
    target = sys.argv[1] if len(sys.argv) > 1 else "."
    model = sys.argv[2] if len(sys.argv) > 2 else "ergo-experimental"

    if not os.path.exists(target):
        print(f"[❌ ERRO] Alvo não encontrado: {target}", file=sys.stderr)
        sys.exit(1)

    payload, n_files = collect_target(target)
    if not payload.strip():
        print("[🟡 WARN] Nenhum arquivo de texto elegível encontrado.")
        sys.exit(0)

    system = (
        "Você é um Engenheiro Principal. Analise o código/arquivos abaixo e entregue um "
        "RESUMO CIRÚRGICO em PT-BR com no máximo 30 linhas: propósito, arquitetura, pontos críticos e riscos."
    )
    print(f"[🔍 RAIO-X] {n_files} arquivo(s) coletados -> enviando para {model}...")
    out = ask_llm(system, payload, model=model)
    print(out)


if __name__ == "__main__":
    main()
