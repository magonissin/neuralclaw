#!/usr/bin/env python3
"""
repo-map.py — Visão de Deus (V103.0)
Uso: python repo-map.py <diretório_alvo>
Saída: D:/neuralclaw/.claw/repo-map.md
"""
import sys
import os
import ast

SKIP_DIRS = {"venv", ".venv", "__pycache__", ".git", ".claw", "node_modules"}
OUTPUT_PATH = r"D:\neuralclaw\.claw\repo-map.md"

def map_file(filepath: str) -> str:
    """Extrai classes, funções e imports de um arquivo .py via AST."""
    try:
        with open(filepath, "r", encoding="utf-8", errors="ignore") as f:
            source = f.read()
        tree = ast.parse(source, filename=filepath)
    except SyntaxError as e:
        return f"  - ⚠️ SyntaxError (skipped): {e.msg} (line {e.lineno})\n"
    except Exception as e:
        return f"  - ⚠️ Skipped: {e}\n"

    imports = []
    classes = []
    functions = []

    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                imports.append(alias.name)
        elif isinstance(node, ast.ImportFrom):
            mod = node.module or "?"
            names = ", ".join(a.name for a in node.names)
            imports.append(f"from {mod} import {names}")
        elif isinstance(node, ast.ClassDef):
            classes.append(node.name)
        elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            functions.append(node.name)

    lines = []
    if imports:
        lines.append(f"- **Imports:** {', '.join(imports)}")
    if classes:
        lines.append(f"- **Classes:** {', '.join(classes)}")
    if functions:
        lines.append(f"- **Functions:** {', '.join(functions)}")

    return "\n".join(lines) + "\n" if lines else "  - (empty)\n"

def main():
    if len(sys.argv) < 2:
        print("Uso: python repo-map.py <diretório_alvo>", file=sys.stderr)
        sys.exit(1)

    target_dir = os.path.abspath(sys.argv[1])
    if not os.path.isdir(target_dir):
        print(f"❌ Diretório não encontrado: {target_dir}", file=sys.stderr)
        sys.exit(1)

    sections = [f"# REPO MAP — {target_dir}\n_Gerado em: {__import__('datetime').datetime.now().strftime('%Y-%m-%d %H:%M:%S')}_\n"]

    for root, dirs, files in os.walk(target_dir):
        # Poda de diretórios ignorados in-place para não descer neles
        dirs[:] = [d for d in dirs if d not in SKIP_DIRS]

        for filename in sorted(files):
            if not filename.endswith(".py"):
                continue
            filepath = os.path.join(root, filename)
            rel_path = os.path.relpath(filepath, target_dir)
            sections.append(f"\n## {rel_path}\n")
            sections.append(map_file(filepath))

    os.makedirs(os.path.dirname(OUTPUT_PATH), exist_ok=True)
    with open(OUTPUT_PATH, "w", encoding="utf-8") as f:
        f.writelines(sections)

    print(f"[OK] REPO MAP gerado: {OUTPUT_PATH}")

if __name__ == "__main__":
    main()
