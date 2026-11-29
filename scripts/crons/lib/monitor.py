import json
import subprocess

DASHBOARD_PATH = r"D:\neuralclaw\scripts\utils\telemetry_dashboard.py"

def get_system_stats():
    """Monitoramento M2M (Pulsos e Latência)."""
    try:
        raw = subprocess.check_output(["python", DASHBOARD_PATH, "--json"], text=True)
        return json.loads(raw)
    except Exception as e:
        print(f"❌ Erro M2M Dashboard: {e}")
        return []
