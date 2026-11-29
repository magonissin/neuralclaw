import json
import subprocess
import os
import time
from datetime import datetime

LOCK_FILE      = r"D:\neuralclaw\logs\healer.lock.json"
HEALER_LOG     = r"D:\neuralclaw\logs\healer.log"

SERVICE_MAP = {
    "Gateway": "NeuralClawGateway",
    "LiteLLM": "NeuralClawLiteLLM",
    "Voice":   "NeuralClawVoice",
}

def log_event(message: str):
    """Timestamped log para o motor vetorial."""
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    os.makedirs(os.path.dirname(HEALER_LOG), exist_ok=True)
    with open(HEALER_LOG, "a", encoding="utf-8") as f:
        f.write(f"[{timestamp}] HEALER: {message}\n")
    print(f"[*] {message}")

def get_last_restarts() -> dict:
    """Proteção do lock file (Regra 1)."""
    try:
        if os.path.exists(LOCK_FILE):
            with open(LOCK_FILE, "r") as f:
                return json.load(f)
    except Exception:
        pass
    return {}

def save_restart(name: str, now: float):
    """Registra o pulso da cura."""
    data = get_last_restarts()
    data[name] = now
    with open(LOCK_FILE, "w") as f:
        json.dump(data, f)

def execute_restart(service_name: str, name: str, reason: str):
    """Executa a mutação WinSW (Restart-Service)."""
    log_event(f"Restarting {service_name} due to {reason}.")
    try:
        subprocess.run(["powershell", "-Command", f"Restart-Service {service_name}"], check=True)
        save_restart(name, time.time())
    except Exception as e:
        log_event(f"FAILED to restart {service_name}: {e}")

def process_manual_override():
    """Regra 6 - V112"""
    OVERRIDE_FILE = r"D:\neuralclaw\emergency_restart.json"
    if os.path.exists(OVERRIDE_FILE):
        try:
            with open(OVERRIDE_FILE, "r") as f:
                ov = json.load(f)
            target = ov.get("restart")
            # ALLOWLIST ESTRITO (Protocolo V112.1 - Anti-Injection)
            ALLOWED_SERVICES = ["NeuralClawGateway", "NeuralClawLiteLLM", "NeuralClawHealer", "NeuralClawVoice"]
            if target in ALLOWED_SERVICES:
                log_event(f"[MANUAL OVERRIDE] Restarting {target} as requested.")
                subprocess.run(["powershell", "-Command", f"Restart-Service {target}"], check=True)
            elif target == "ALL":
                for s in SERVICE_MAP.values():
                    log_event(f"[MANUAL OVERRIDE] Restarting all: {s}")
                    subprocess.run(["powershell", "-Command", f"Restart-Service {s}"], check=True)
            os.remove(OVERRIDE_FILE)
            return True
        except Exception as e:
            log_event(f"Manual Override Failed: {e}")
    return False
