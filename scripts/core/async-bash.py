#!/usr/bin/env python3
"""
async-bash.py — Motor Assíncrono com Zombie Kill Shield (V103.0)
Uso: python async-bash.py --cmd "comando" --cwd "path" --timeout 30
Retorno: JSON com exit_code, stdout_tail e stderr_tail.
"""
import asyncio
import ast
import sys
import os
import json
import argparse
import subprocess

# ==============================================================
# VETOR 4: PROGRAMMATIC TOOL CALLING (Script Efêmero)
# ==============================================================
BLOCKED_IMPORTS = {"os", "subprocess", "sys", "shutil"}

def is_safe_script(file_path: str) -> bool:
    """Valida AST do script efêmero. Bloqueia qualquer import de SO perigoso."""
    try:
        with open(file_path, "r", encoding="utf-8") as f:
            src = f.read()
        tree = ast.parse(src)
    except (SyntaxError, OSError):
        return False  # Não compila = não é seguro
    for node in ast.walk(tree):
        if isinstance(node, (ast.Import, ast.ImportFrom)):
            for alias in node.names:
                root_module = alias.name.split(".")[0]
                if root_module in BLOCKED_IMPORTS:
                    return False
    return True

async def execute_ephemeral(script_path: str, timeout: int = 30) -> tuple:
    """Executa script Python efêmero com proteção AST e limpeza pós-execução."""
    if not os.path.isfile(script_path):
        return -1, "", "❌ Script não encontrado."
    if not is_safe_script(script_path):
        if os.path.exists(script_path):
            os.remove(script_path)
        return -1, "", "❌ SECURITY BREACH: Import bloqueado (os/subprocess/sys/shutil)."

    proc = await asyncio.create_subprocess_exec(
        "python", script_path,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE
    )
    try:
        stdout, stderr = await asyncio.wait_for(proc.communicate(), timeout=timeout)
        rc = proc.returncode
    except asyncio.TimeoutError:
        if sys.platform == "win32":
            subprocess.run(["taskkill", "/F", "/T", "/PID", str(proc.pid)],
                           capture_output=True, check=False)
        else:
            proc.kill()
        rc, stdout, stderr = -1, b"", b"TIMEOUT 30s exceeded. Process tree terminated."
    finally:
        if os.path.exists(script_path):  # Limpeza absoluta
            os.remove(script_path)

    out = stdout.decode("utf-8", errors="ignore")[-1000:]
    err = stderr.decode("utf-8", errors="ignore")[-1000:]
    return rc, out, err

async def run_command(cmd, cwd, timeout):
    # UTF-8 no stdout do Windows
    if sys.platform == "win32":
        os.system("chcp 65001 > NUL")

    proc = await asyncio.create_subprocess_shell(
        cmd,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
        cwd=cwd
    )

    try:
        stdout, stderr = await asyncio.wait_for(proc.communicate(), timeout=timeout)
        exit_code = proc.returncode
    except asyncio.TimeoutError:
        # ZOMBIE KILL SHIELD (Windows): Obliterar árvore de processos zumbis
        if sys.platform == "win32":
            subprocess.run(["taskkill", "/F", "/T", "/PID", str(proc.pid)],
                           capture_output=True, check=False)
        else:
            proc.kill()

        exit_code = -1
        stdout = b"ERROR: TIMEOUT EXCEEDED. Process tree terminated.\n"
        stderr = b""

    # Tail Logic: últimos 500 caracteres
    def get_tail(data):
        text = data.decode("utf-8", errors="ignore")
        return text[-500:] if len(text) > 500 else text

    result = {
        "exit_code": exit_code,
        "stdout_tail": get_tail(stdout),
        "stderr_tail": get_tail(stderr)
    }

    print(json.dumps(result, indent=2))

def main():
    parser = argparse.ArgumentParser(description="Async Bash Runner with Zombie Kill Shield")
    parser.add_argument("--cmd", required=True, help="Command to run")
    parser.add_argument("--cwd", default=os.getcwd(), help="Working directory")
    parser.add_argument("--timeout", type=int, default=30, help="Timeout in seconds")

    args = parser.parse_args()

    try:
        asyncio.run(run_command(args.cmd, args.cwd, args.timeout))
    except Exception as e:
        print(json.dumps({"exit_code": 1, "stdout_tail": "", "stderr_tail": str(e)}))

if __name__ == "__main__":
    main()
