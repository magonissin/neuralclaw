import asyncio
from nc_budget_db import init_db, register_key

async def seed():
    await init_db()
    
    # [SOVEREIGN AGENTS] Registration
    agents = [
        ("ALPHA-ORCHESTRATOR", "sk-sovereign-alpha", 50.0),
        ("BUILD", "sk-sovereign-build", 20.0),
        ("REVIEWER", "sk-sovereign-reviewer", 10.0),
        ("ORACLE-RAG", "sk-sovereign-oracle", 15.0)
    ]
    
    for alias, key, budget in agents:
        print(f"[SEED] Registrando {alias}...")
        await register_key(alias, key, budget)
    
    print("[SUCCESS] Malha financeira de agentes populada.")

if __name__ == "__main__":
    asyncio.run(seed())
