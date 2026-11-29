#!/usr/bin/env python3
"""
claw-forge.py — Utilitário CLI para Edição de Arquivos (Agent Tool)
Hacks: AST Shield (Quarentena Atômica) e Auto-Idempotência.
"""
import sys
import os
import ast
import json
import argparse
import hashlib

def get_hash(content: str) -> str:
    return hashlib.sha256(content.encode('utf-8')).hexdigest()

def validate_syntax(file_path: str, content: str) -> None:
    ext = os.path.splitext(file_path)[1].lower()
    if ext == ".py":
        try:
            ast.parse(content)
        except SyntaxError as e:
            raise ValueError(f"AST SYNTAX ERROR: {e.msg} na linha {e.lineno}")
    elif ext == ".json":
        try:
            json.loads(content)
        except json.JSONDecodeError as e:
            raise ValueError(f"JSON SYNTAX ERROR: {e.msg} na linha {e.lineno}")

def main():
    parser = argparse.ArgumentParser(description="Claw Forge - Escritor Seguro")
    parser.add_argument("--target", required=True, help="Caminho absoluto do arquivo destino")
    parser.add_argument("--content", required=True, help="Conteúdo do arquivo")
    args = parser.parse_args()

    target_path = os.path.abspath(args.target)
    content = args.content

    # 1. Auto-Idempotência
    if os.path.exists(target_path):
        with open(target_path, "r", encoding="utf-8") as f:
            exist_content = f.read()
        if get_hash(exist_content) == get_hash(content):
            print(f"[OK] Idempotência: {target_path} inalterado.")
            sys.exit(0)

    # 2. Quarentena Atômica (Pre-Save Shield)
    try:
        validate_syntax(target_path, content)
    except ValueError as e:
        print(f"❌ FORGE ABORTED — AST Shield bloqueou salvar {target_path}:\n{e}", file=sys.stderr)
        sys.exit(1)

    # 3. Escrita Segura
    tmp_path = target_path + ".forge.tmp"
    os.makedirs(os.path.dirname(target_path), exist_ok=True)
    try:
        with open(tmp_path, "w", encoding="utf-8", newline="\n") as f:
            f.write(content)
        os.replace(tmp_path, target_path)
        print(f"[OK] Forge Concluído: {target_path} escrito e validado.")
    except Exception as e:
        if os.path.exists(tmp_path):
            os.remove(tmp_path)
        print(f"❌ FORGE FAILED: Erro de IO - {e}", file=sys.stderr)
        sys.exit(1)

if __name__ == "__main__":
    main()
