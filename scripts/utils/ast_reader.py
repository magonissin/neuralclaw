import ast
import os
import sys
import argparse

class SignatureVisitor(ast.NodeVisitor):
    """Percorre a AST e extrai apenas as assinaturas com docstrings."""
    def __init__(self):
        self.signatures = []

    def _get_docstring(self, node):
        doc = ast.get_docstring(node)
        # Formata docstring para uma linha se existir, caso contrario ignora
        if doc:
            doc_single = doc.replace("\n", " ").strip()
            return f"    \"\"\"{doc_single[:100]}...\"\"\"\n" if len(doc_single) > 100 else f"    \"\"\"{doc_single}\"\"\"\n"
        return ""

    def visit_ClassDef(self, node):
        self.signatures.append(f"class {node.name}:\n{self._get_docstring(node)}")
        self.generic_visit(node)  # Para ler métodos

    def visit_FunctionDef(self, node):
        args = ast.unparse(node.args) if hasattr(ast, 'unparse') else "..."
        self.signatures.append(f"def {node.name}({args}):\n{self._get_docstring(node)}")

    def visit_AsyncFunctionDef(self, node):
        args = ast.unparse(node.args) if hasattr(ast, 'unparse') else "..."
        self.signatures.append(f"async def {node.name}({args}):\n{self._get_docstring(node)}")

def parse_file(filepath: str) -> str:
    try:
        with open(filepath, "r", encoding="utf-8") as f:
            src = f.read()
        tree = ast.parse(src, filename=os.path.basename(filepath))
        visitor = SignatureVisitor()
        visitor.visit(tree)
        # Limpa espaços vazios
        return "\n".join([s for s in visitor.signatures if s.strip()])
    except Exception as e:
        return f"# [ERRO AST] Falha ao ler {filepath}: {e}"

def extract_ast_signatures(target_path: str) -> dict:
    """Extrai o esqueleto AST e retorna dict {filename: context_str}."""
    ast_map = {}
    if os.path.isfile(target_path):
        fname = os.path.basename(target_path)
        ast_map[fname] = parse_file(target_path)
    elif os.path.isdir(target_path):
        for root, _, files in os.walk(target_path):
            if any(skip in root for skip in ("__pycache__", ".git", ".claw", "venv", "node_modules")):
                continue
            for fname in files:
                if not fname.endswith(".py"):
                    continue
                fpath = os.path.join(root, fname)
                ast_map[fname] = parse_file(fpath)
    return ast_map

def main():
    sys.stdout.reconfigure(encoding='utf-8')
    parser = argparse.ArgumentParser(description="AST Reader - NeuralClaw (Absolute Lean)")
    parser.add_argument("--target", required=True, help="Arquivo .py ou Diretório alvo")
    args = parser.parse_args()

    results = extract_ast_signatures(args.target)
    for fname, sigs in results.items():
        if sigs.strip():
            print(f"--- FILE: {fname} ---")
            print(sigs)

if __name__ == "__main__":
    main()
