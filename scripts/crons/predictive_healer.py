"""
predictive_healer.py - Anticorpo Autônomo de Auto-Ressurreição
Doutrina Titanium: Zero pressuposição, zero flapping.
Cura services WinSW baseando-se em exaustão (RTT > 300ms) ou colapso (OFFLINE).
"""
import time
import subprocess
from lib.monitor import get_system_stats
from lib.acts import (
    process_manual_override,
    get_last_restarts,
    execute_restart,
    SERVICE_MAP
)

THRESHOLD_MS   = 300
COOLDOWN_S     = 60

def heal():
    """Núcleo da Missão."""
    if process_manual_override():
        return

    stats = get_system_stats()
    if not stats:
        return

    last_restarts = get_last_restarts()
    now = time.time()

    for item in stats:
        name = item.get("name")
        service_name = SERVICE_MAP.get(name)
        if not service_name: continue

        latency = item.get("latency_ms", 0)
        online  = item.get("online", False)

        if not online or latency > THRESHOLD_MS:
            reason = "OFFLINE" if not online else f"LATENCY {latency}ms"

            # Anti-Flapping
            last = last_restarts.get(name, 0)
            if (now - last) < COOLDOWN_S:
                continue

            # REGRA DIAMANTE: Se Antigravity cair, limpar zumbis antes de qualquer coisa
            if name == "Antigravity":
                print(f"[!] {name} {reason}. Disparando Purga de Metal...")
                try:
                    subprocess.run(["powershell", "-File", r"D:\neuralclaw\scripts\core\lib\clean-zombies-surgical.ps1"], check=False)
                    # Forçar restart do rádio para limpar handlers
                    execute_restart("NeuralClawVoice", "Voice", "Antigravity_Blackout")
                except Exception as e:
                    print(f"❌ Erro na Purga Automática: {e}")
                continue

            if service_name:
                execute_restart(service_name, name, reason)

if __name__ == "__main__":
    while True:
        heal()
        time.sleep(300)
