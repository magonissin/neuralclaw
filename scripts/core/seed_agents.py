import asyncio

if __package__:
    from .nc_budget_db import init_db
else:
    from nc_budget_db import init_db


async def seed():
    """Registra apenas os agentes com chave configurada no ambiente ou no .env."""
    await init_db()


if __name__ == "__main__":
    asyncio.run(seed())
