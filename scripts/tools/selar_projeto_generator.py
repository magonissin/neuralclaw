import os
import sys
import json
import subprocess
from pathlib import Path

def generate_project_tree(target_dir: str, mission_summary: str = "", next_steps: str = ""):
    target_path = Path(target_dir).resolve()
    
    # 1. Trava de segurança: impede execução na raiz da fábrica NeuralClaw
    if str(target_path).lower() in ["d:\\neuralclaw", "d:/neuralclaw"]:
        print("[ERRO FATAL] selar_projeto_generator não pode ser executado na raiz D:\\neuralclaw.")
        print("Use /selar para a fábrica NeuralClaw. Este script é exclusivo para produtos em workspaces.")
        sys.exit(1)

    if not (target_path / ".git").exists():
        print(f"[AVISO] O diretório {target_path} não parece ser um repositório git ativo.")

    project_name = target_path.name

    # 2. Detecção automática de stack
    stack = []
    if (target_path / "package.json").exists():
        try:
            with open(target_path / "package.json", "r", encoding="utf-8") as f:
                pkg = json.load(f)
                deps = list(pkg.get("dependencies", {}).keys())
                dev_deps = list(pkg.get("devDependencies", {}).keys())
                stack.append(f"Node.js (App: {pkg.get('name', project_name)} v{pkg.get('version', '0.1.0')})")
                if "typescript" in dev_deps or "typescript" in deps:
                    stack.append("TypeScript")
                if "react" in deps or "next" in deps:
                    stack.append("React/Next.js")
                if "fastify" in deps or "express" in deps:
                    stack.append("Node Backend")
        except Exception:
            stack.append("Node.js")

    if (target_path / "pyproject.toml").exists() or (target_path / "requirements.txt").exists():
        stack.append("Python")
    if (target_path / "Cargo.toml").exists():
        stack.append("Rust")
    if (target_path / "go.mod").exists():
        stack.append("Go")
    if (target_path / "Dockerfile").exists() or (target_path / "docker-compose.yml").exists():
        stack.append("Docker")

    stack_desc = ", ".join(stack) if stack else "Não identificado / Vanilla"

    # 3. Mapeamento da árvore de diretórios (excluindo ruído)
    ignored_patterns = {
        ".git", "node_modules", "venv", ".venv", "__pycache__", "dist", "build", 
        ".next", "coverage", ".turbo", ".idea", ".vscode"
    }

    tree_lines = []
    for root, dirs, files in os.walk(target_path):
        dirs[:] = [d for d in dirs if d not in ignored_patterns and not d.startswith(".")]
        rel_path = Path(root).relative_to(target_path)
        if rel_path == Path("."):
            tree_lines.append(f"{project_name}/")
        else:
            indent = "  " * len(rel_path.parts)
            tree_lines.append(f"{indent}├── {rel_path.name}/")

        indent = "  " * (len(rel_path.parts) + 1)
        for f in sorted(files):
            if f not in ignored_patterns and not f.startswith("."):
                tree_lines.append(f"{indent}├── {f}")

    tree_str = "\n".join(tree_lines[:150]) # Limite defensivo para manter o documento enxuto
    if len(tree_lines) > 150:
        tree_str += f"\n  ... ({len(tree_lines) - 150} arquivos adicionais omitidos para manter lean)"

    # 4. Detecção de Git Branch
    try:
        branch = subprocess.check_output(
            ["git", "branch", "--show-current"], 
            cwd=str(target_path), 
            text=True, 
            stderr=subprocess.DEVNULL
        ).strip()
    except Exception:
        branch = "main"

    doc_content = f"""# 🧭 PROJECT-TREE.md — {project_name.upper()}
> **PRODUTO:** {project_name}
> **STACK:** {stack_desc}
> **BRANCH ATIVA:** {branch or 'main'}
> **STATUS:** 💎 PRONTO PARA OPERAÇÃO

---

## 🎯 1. HANDOFF DA ÚLTIMA SESSÃO
- **Última Missão:** {mission_summary or 'Inicialização e estruturação base do projeto.'}
- **Próximos Passos Prioritários:** {next_steps or 'Implementação dos testes e rotas principais.'}

---

## 🏗️ 2. STACK & TECNOLOGIAS DETECTADAS
- **Ecossistema:** {stack_desc}
- **Padrão de Qualidade:** Código atômico, tipagem estrita, zero dependências mortas.

---

## 📁 3. TOPOLOGIA ATUAL DO PROJETO
```text
{tree_str}
```

---

## 🛡️ 4. REGRAS E BOAS PRÁTICAS DO PROJETO
1. **Escopo Atômico:** Cada tarefa deve alterar no máximo 1 a 4 arquivos por vez.
2. **Zero Secrets:** Nunca commitar arquivos `.env` ou credenciais em texto puro.
3. **Validação de Sintaxe:** Todo código deve compilar e ter testes validados antes de qualquer merge.
4. **Sincronia Remota:** Salvar o progresso com `/salvar-projeto` ao finalizar a missão.
"""

    output_file = target_path / "PROJECT-TREE.md"
    with open(output_file, "w", encoding="utf-8") as f:
        f.write(doc_content)

    print(f"[✅ SUCESSO] PROJECT-TREE.md gerado com sucesso em: {output_file}")
    return str(output_file)

if __name__ == "__main__":
    target = sys.argv[1] if len(sys.argv) > 1 else "."
    summary = sys.argv[2] if len(sys.argv) > 2 else ""
    next_step = sys.argv[3] if len(sys.argv) > 3 else ""
    generate_project_tree(target, summary, next_step)
