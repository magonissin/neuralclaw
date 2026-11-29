import json
import time
import asyncio
import redis.asyncio as redis

# Zero gravação de logs de status no disco. Puramente efêmero.
# [POOL DE CONEXÃO OTIMIZADO]
# Foco em baixa latência e recuperação automática em ambiente Windows.
pool = redis.ConnectionPool(
    host='127.0.0.1', 
    port=6379, 
    decode_responses=True,
    socket_timeout=5.0,
    socket_connect_timeout=5.0,
    retry_on_timeout=True,
    health_check_interval=30
)

class SwarmBus:
    def __init__(self):
        # O cliente usa o pool global singleton
        self.client = redis.Redis(connection_pool=pool)
        self.channel = "swarm_status"

    async def publish_status(self, agent: str, status: str, task_id: str, progress: int = 0):
        """
        Publica um status O(1) diretamente no barramento in-memory do Redis.
        Payload estrito sem reflexões profundas, pronto para a IDE.
        """
        payload = {
            "agent": agent,
            "status": status,
            "task_id": task_id,
            "progress": progress,
            "timestamp": int(time.time() * 1000)
        }
        await self.client.publish(self.channel, json.dumps(payload))

    async def benchmark_latency(self, iterations: int = 100):
        """
        Mede a latência RTT (Round-Trip Time) do SwarmBus/Redis.
        Retorna estatísticas de performance (min, max, avg).
        """
        latencies = []
        for i in range(iterations):
            start = time.perf_counter()
            await self.client.ping()
            end = time.perf_counter()
            latencies.append((end - start) * 1000)
        
        avg_lat = sum(latencies) / len(latencies)
        return {
            "iterations": iterations,
            "avg_ms": round(avg_lat, 3),
            "min_ms": round(min(latencies), 3),
            "max_ms": round(max(latencies), 3)
        }

    async def subscribe_status(self):
        """
        Gerador assíncrono para consumo em StreamingResponse (SSE).
        """
        pubsub = self.client.pubsub()
        await pubsub.subscribe(self.channel)
        
        try:
            async for message in pubsub.listen():
                if message["type"] == "message":
                    # Repassa estritamente o JSON sem manipulações
                    yield message["data"]
        finally:
            await pubsub.unsubscribe(self.channel)
            await pubsub.close()

# Instância Singleton global para o Gateway e Agentes locais
swarm_bus = SwarmBus()
