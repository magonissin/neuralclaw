import asyncio
import httpx
import time
from nc_budget_db import budget_key
from nc_comm_bus import swarm_bus

async def test_swarm_latency():
    print("[STRESS] Iniciando benchmark de latência Redis...")
    stats = await swarm_bus.benchmark_latency(500)
    print(f"[RESULT] Redis Latency: {stats}")

async def test_gateway_budget():
    print("[STRESS] Testando Gateway Zero-Trust (Agente BUILD)...")
    url = "http://127.0.0.1:4097/v1/chat/completions"
    key = budget_key("BUILD")
    headers = {"Authorization": f"Bearer {key}"}
    payload = {
        "model": "speed-king",
        "messages": [{"role": "user", "content": "ping"}]
    }
    
    async with httpx.AsyncClient(timeout=10.0) as client:
        try:
            start = time.perf_counter()
            resp = await client.post(url, json=payload, headers=headers)
            end = time.perf_counter()
            print(f"[RESULT] Status: {resp.status_code}, RTT: {round((end-start)*1000, 2)}ms")
            print(f"[DATA] {resp.text[:200]}")
        except Exception as e:
            print(f"[FAIL] Erro ao conectar no Gateway: {e}")

async def main():
    await test_swarm_latency()
    await test_gateway_budget()

if __name__ == "__main__":
    asyncio.run(main())
