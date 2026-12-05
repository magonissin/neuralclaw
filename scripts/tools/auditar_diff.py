"""
/AUDITAR-DIFF — Captura git diff (staged + unstaged) e envia para :4000 caçar bugs/leaks.
"""
from __future__ import annotations

import os
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from agnostico_llm import ask_llm


def get_git_diff(repo_dir: str) -> str:
    staged = subprocess.run(
        ["git", "-C", repo_dir, "diff", "--cached"],
        capture_output=True, text=True, encoding="utf-8", errors="ignore",
    ).stdout
    unstaged = subprocess.run(
        ["git", "-C", repo_dir, "diff"],
        capture_output=True, text=True, encoding="utf-8", errors="ignore",
    ).stdout
    return (staged + "\n" + unstaged).strip()


def main() -> None:
    repo_dir = sys.argv[1] if len(sys.argv) > 1 else "."
    model = sys.argv[2] if len(sys.argv) > 2 else "ergo-experimental"

    diff = get_git_diff(repo_dir)
    if not diff:
        print("[✅ OK] Nenhuma alteração pendente no git diff.")
        sys.exit(0)

    system = (
        "Você é um Revisor Adversarial Sênior. Analise o git diff abaixo e liste APENAS "
        "bugs reais, falhas silenciosas, código morto ou vazamentos de segredos em PT-BR. Se estiver limpo, diga: [✅ OK] Diff limpo."
    )
    print(f"[🛡️ AUDITAR-DIFF] {len(diff)} chars de diff -> enviando para {model}...")
    out = ask_llm(system, diff[:120_000], model=model)
    print(out)


if __name__ == "__main__":
    main()
