import subprocess
import os
import sys

# Doutrina Titanium: Zero Abstração, Foco no Metal.
SCRIPTS_ROOT = r"D:\neuralclaw"

# Injetar UTF-8 no buffer do Windows (Sutura V140.5)
import sys
if sys.stdout.encoding != 'utf-8':
    try:
        sys.stdout.reconfigure(encoding='utf-8')
    except:
        pass

def get_python_processes():
    """Captura a realidade física dos sockets Python via WMIC."""
    cmd = 'wmic process where "name=\'python.exe\'" get commandline,processid'
    try:
        output = subprocess.check_output(cmd, shell=True).decode(errors='ignore')
        lines = output.splitlines()
        processes = []
        for line in lines[1:]: # Pula o cabeçalho
            if line.strip():
                # Tenta separar PID (última coluna) do resto (CmdLine)
                parts = line.strip().rsplit(None, 1)
                if len(parts) == 2 and parts[1].isdigit():
                    cmdline = parts[0].strip()
                    pid = int(parts[1])
                    processes.append({"pid": pid, "cmd": cmdline})
        return processes
    except Exception as e:
        print(f"❌ Falha ao ler malha: {e}")
        return []

def purge_orphans():
    """Aniquila qualquer processo que não sustente a soberania."""
    current_pid = os.getpid()
    procs = get_python_processes()
    kill_count = 0

    print(f"🛡️ Sentinel Iniciado. Escaneando {len(procs)} sockets...")

    for p in procs:
        pid = p["pid"]
        cmd = p["cmd"]

        # 1. Proteção de Auto-Destruição
        if pid == current_pid:
            continue

        # 2. Heurística de Purga (Doutrina Absolute Lean)
        # Se o processo roda algo dentro da raiz NeuralClaw e não é o pai legítimo
        if SCRIPTS_ROOT.lower() in cmd.lower():
            # Exceção p/ o Antigravity (se identificável pela cmdline)
            if "antigravity" in cmd.lower() and "bridge_ant.py" not in cmd.lower():
                print(f"✅ Preservado (Cérebro): {pid}")
                continue

            print(f"💀 Purificando Zumbi: PID {pid} | CMD: {cmd[:50]}...")
            try:
                # taskkill /F /T garante a morte recursiva (militar)
                subprocess.run(f"taskkill /F /PID {pid} /T", shell=True, capture_output=True)
                kill_count += 1
            except:
                print(f"⚠️ Acesso Negado ao PID {pid}")

    print(f"🏁 Purga Concluída. {kill_count} zumbis removidos.")

if __name__ == "__main__":
    purge_orphans()
