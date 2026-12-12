"""
/RAIO-X — Compacta diretório/arquivo ignorando binários e envia via Ergo 1.0 (1M ctx).
Failover automático: LiteLLM :4000 -> Numes -> Coarena -> NVIDIA NIM.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

BASE_DIR = str(Path(__file__).resolve().parents[2])
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

from scripts.tools.ergo_client import ask_ergo

SKIP_DIRS = {".git", "__pycache__", "node_modules", "venv", ".venv", ".pytest_cache", "dist", "build"}
TEXT_EXTS = {
    ".py", ".md", ".txt", ".json", ".yaml", ".yml", ".toml",
    ".ps1", ".sh", ".js", ".ts", ".html", ".css", ".sql",
}


def collect_target(target: str, max_chars: int = 180_000) -> tuple[str, int]:
    """Coleta arquivos de texto elegíveis em um arquivo ou diretório."""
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


def main() -> int:
    parser = argparse.ArgumentParser(description="Raio-X massivo de código/arquivos via Ergo 1.0.")
    parser.add_argument("target", nargs="?", default=".", help="Arquivo ou diretório alvo")
    parser.add_argument("--max-chars", type=int, default=180_000, help="Limite de caracteres coletados")
    parser.add_argument("--max-tokens", type=int, default=2500, help="Máximo de tokens na resposta")
    parser.add_argument("--deadline", type=float, default=180.0, help="Teto rígido de tempo total em segundos (padrão: 180)")
    parser.add_argument("--no-litellm", action="store_true", help="Pula LiteLLM :4000 e vai direto para Numes/Coarena")
    parser.add_argument("--no-nim-fallback", action="store_true", help="Desativa fallback para NVIDIA NIM")
    parser.add_argument("--json", action="store_true", help="Imprime saída estruturada em JSON")
    args = parser.parse_args()

    if not os.path.exists(args.target):
        print(f"[❌ ERRO] Alvo não encontrado: {args.target}", file=sys.stderr)
        return 1

    payload, n_files = collect_target(args.target, max_chars=args.max_chars)
    if not payload.strip():
        print("[🟡 WARN] Nenhum arquivo de texto elegível encontrado.")
        return 0

    system = (
        "Você é um Engenheiro Principal. Analise o código/arquivos abaixo e entregue um "
        "RESUMO CIRÚRGICO em PT-BR com no máximo 30 linhas: propósito, arquitetura, pontos críticos e riscos."
    )
    res = ask_ergo(
        payload,
        system=system,
        max_tokens=args.max_tokens,
        use_litellm=not args.no_litellm,
        allow_nim_fallback=not args.no_nim_fallback,
        deadline_s=args.deadline,
    )

    if args.json:
        print(json.dumps({"files_collected": n_files, **res}, ensure_ascii=False, indent=2))
        return 0 if res["success"] else 1

    if not res["success"]:
        print(f"[❌ ERRO] Raio-X falhou: {'; '.join(res['errors'])}", file=sys.stderr)
        return 1

    print(f"[🔍 RAIO-X] {n_files} arquivo(s) | provider={res['provider']} | {res['latency_ms']}ms")
    print(res["content"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
