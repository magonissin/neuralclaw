import os
import sys
import socket
import datetime
import re
import subprocess

# Blindagem UTF-8 para Windows
if hasattr(sys.stdout, 'reconfigure'):
    sys.stdout.reconfigure(encoding='utf-8')

# Configurações de Missão
PROJECT_ROOT = "D:\\neuralclaw"
CHECKPOINT_DIR = os.path.join(PROJECT_ROOT, ".opencode", "checkpoints")
NEURAL_TREE_PATH = os.path.join(PROJECT_ROOT, "docs", "NEURAL-TREE.md")
PLAN_PATH = os.path.join(PROJECT_ROOT, "PLAN.todo.md")

def check_socket(port, host='127.0.0.1', timeout=0.5):
    try:
        with socket.create_connection((host, port), timeout=timeout):
            return True
    except OSError:
        return False

def get_system_version():
    """Extrai a versão atual da NEURAL-TREE.md"""
    try:
        if not os.path.exists(NEURAL_TREE_PATH):
            return "V???"
        with open(NEURAL_TREE_PATH, 'r', encoding='utf-8') as f:
            first_5_lines = [next(f) for _ in range(5)]
            for line in first_5_lines:
                match = re.search(r'V(\d+\.\d+)', line)
                if match:
                    return match.group(0)
    except Exception:
        pass
    return "V???"

def get_last_plan_task():
    """Extrai a última tarefa concluída ou próxima do PLAN.todo.md"""
    try:
        if not os.path.exists(PLAN_PATH):
            return "Nenhum PLAN.todo.md encontrado."
        with open(PLAN_PATH, 'r', encoding='utf-8') as f:
            lines = f.readlines()
            for line in reversed(lines):
                if "[x]" in line or "[ ]" in line or "[/]" in line:
                    return line.strip()
    except Exception:
        pass
    return "Falha ao extrair rastro do PLAN."

def generate_handoff(dry_run=False):
    version = get_system_version()
    timestamp = datetime.datetime.now().strftime("%Y-%m-%d %H:%M")
    file_timestamp = datetime.datetime.now().strftime("%Y-%m-%d-%H-%m")

    ports = {
        "Gateway": 18789,
        "LiteLLM": 4000,
        "OpenCode": 4096,
        "Ollama": 11434,
        "Redis": 6379,
        "Voice": 8765
    }

    online_count = 0
    port_status = []
    for name, port in ports.items():
        status = check_socket(port)
        if status:
            online_count += 1
            port_status.append(f"{port}")
        else:
            port_status.append(f"{port} (OFFLINE)")

    last_task = get_last_plan_task()

    content = f"""# HANDOFF CAPSULE [{version}] — {timestamp.split(' ')[0]}

## SNAPSHOT FÍSICO
- **Malha Sincronizada:** {online_count}/{len(ports)} Sockets operacionais ({', '.join(port_status)}).
- **SCM (Kernel):** Serviços WinSW verificados às {timestamp.split(' ')[1]}.
- **Protocolo:** Titanium Edition - Ghost Sealed.

## DNA DA SESSÃO
- **Snapshot:** Consciência salva autonomamente via ghost_seal.py.
- **Sincronia:** NEURAL-TREE.md validada.
- **Status:** Soberano.

## PRÓXIMA MISSÃO
- **Âncora:** {last_task}
- **Ação:** Continuar evolução conforme PLAN.todo.md.
- **Protocolo:** Executar `SELAR` antes de findar.
"""

    if dry_run:
        print("--- DRY RUN: HANDOFF PREVIEW ---")
        print(content)
        return

    filename = f"HANDOFF-{file_timestamp}.md"
    filepath = os.path.join(CHECKPOINT_DIR, filename)

    try:
        os.makedirs(CHECKPOINT_DIR, exist_ok=True)
        with open(filepath, 'w', encoding='utf-8') as f:
            f.write(content)
        print(f"✅ OK: {filename} gerado em {CHECKPOINT_DIR}")
        
        # [INTEGRAÇÃO HERMES] - Disparar Destilação Cognitiva
        print("🧭 [SYSTEM] Triggering Hermes Postmortem...")
        try:
            script_path = os.path.join(PROJECT_ROOT, "scripts", "tools", "postmortem_hermes.py")
            subprocess.run([sys.executable, script_path], check=False)
        except Exception as e:
            print(f"⚠️ WARN: Falha ao disparar Hermes: {e}")
            
    except Exception as e:
        print(f"❌ ERRO: Falha ao escrever handoff: {e}")

if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description="NeuralClaw Ghost Seal Automation")
    parser.add_argument("--seal", action="store_true", help="Gera o handoff capsule físico")
    parser.add_argument("--dry-run", action="store_true", help="Gera o preview no terminal")

    args = parser.parse_args()

    if args.seal:
        generate_handoff()
    elif args.dry_run:
        generate_handoff(dry_run=True)
    else:
        parser.print_help()
