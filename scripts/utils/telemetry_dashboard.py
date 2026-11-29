"""
telemetry_dashboard.py - Dashboard Assíncrono de Saúde da Malha Titanium
Doutrina: Probes async com timeout 1s. Status Binário (ONLINE/OFFLINE) + Latência RTT.
Lei do IPV4: 127.0.0.1 engessado para evitar ::1 (IPv6) do Windows.
"""
import asyncio
import sys
import time
import argparse

# Blindagem UTF-8
if sys.stdout.encoding != "utf-8":
    sys.stdout.reconfigure(encoding="utf-8")

# === SOCKETS ENGESSADOS (5 SOCKETS DA MALHA) ===
# TITANIUM: '127.0.0.1' INVIOLÁVEL.
SOCKETS = [
    ("Gateway",     "127.0.0.1", 18789),
    ("LiteLLM",     "127.0.0.1", 4000),
    ("OpenCode",    "127.0.0.1", 4096),
    ("Ollama",      "127.0.0.1", 11434),
    ("Redis",       "127.0.0.1", 6379),
    ("Antigravity", "127.0.0.1", 9333),
]
TIMEOUT_S = 1.0

async def _probe(name: str, host: str, port: int) -> dict:
    """Probe assíncrono de um socket."""
    t0 = time.monotonic()
    try:
        # LEI DO IPV4: 'host' já vem como 127.0.0.1 do array SOCKETS
        reader, writer = await asyncio.wait_for(
            asyncio.open_connection(host, port),
            timeout=TIMEOUT_S,
        )
        writer.close()
        await writer.wait_closed()
        latency_ms = (time.monotonic() - t0) * 1000
        return {"name": name, "port": port, "online": True, "latency_ms": round(latency_ms, 1)}
    except Exception:
        latency_ms = (time.monotonic() - t0) * 1000
        return {"name": name, "port": port, "online": False, "latency_ms": round(latency_ms, 1)}

async def _run_probes() -> list:
    tasks = [_probe(name, host, port) for name, host, port in SOCKETS]
    return await asyncio.gather(*tasks)

def _render_table(results: list, json_out: bool = False) -> None:
    if json_out:
        import json
        print(json.dumps(results, indent=2))
        return

    sep = f"+{'-'*16}+{'-'*8}+{'-'*10}+{'-'*10}+"
    header = f"| {'Services':<14} | {'Port':<6} | {'Status':<8} | {'RTT (ms)':<8} |"

    print(sep)
    print(header)
    print(sep)
    for r in results:
        status = "ONLINE" if r["online"] else "OFFLINE"
        icon   = "[OK]" if r["online"] else "[!!]"
        rtt    = f"{r['latency_ms']}" if r["online"] else "timeout"
        print(f"| {icon} {r['name']:<11} | {r['port']:<6} | {status:<8} | {rtt:<8} |")
    print(sep)

    all_online = all(r["online"] for r in results)
    verdict = "SOBERANO" if all_online else f"DEGRADADO"
    print(f"| MALHA: {verdict:<35} |")
    print(sep)

def main():
    parser = argparse.ArgumentParser(description="Dashboard Saúde da Malha Titanium")
    parser.add_argument("--test", action="store_true", help="Varredura única")
    parser.add_argument("--json", action="store_true", help="Saída JSON pura para M2M")
    args = parser.parse_args()

    results = asyncio.run(_run_probes())
    _render_table(results, json_out=args.json)

if __name__ == "__main__":
    main()
