import asyncio
import os
from pathlib import Path

import aiosqlite
from dotenv import dotenv_values

ROOT = Path(__file__).resolve().parents[2]
DB_PATH = ROOT / "database" / "litellm_budget.db"
DEFAULT_BUDGETS = {
    "ALPHA-ORCHESTRATOR": 50.0,
    "BUILD": 20.0,
    "REVIEWER": 10.0,
    "ORACLE-RAG": 15.0,
    "LOW-BUDGET-TEST": 0.01,
}
_LOCAL_KEYS = {
    name: value for name, value in dotenv_values(ROOT / ".env", interpolate=False).items()
    if name.startswith("NC_BUDGET_")
}


def budget_key(alias: str, *, required: bool = True) -> str | None:
    name = "NC_BUDGET_" + alias.replace("-", "_") + "_KEY"
    value = os.getenv(name, _LOCAL_KEYS.get(name))
    if value and value.strip():
        return value.strip()
    if required:
        raise RuntimeError(f"Variável obrigatória ausente: {name}")
    return None


async def init_db():
    await asyncio.to_thread(DB_PATH.parent.mkdir, parents=True, exist_ok=True)
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute('''
            CREATE TABLE IF NOT EXISTS budgets (
                key_alias TEXT PRIMARY KEY,
                virtual_key TEXT UNIQUE,
                max_budget REAL,
                current_spend REAL DEFAULT 0.0
            )
        ''')
        for alias, limit in DEFAULT_BUDGETS.items():
            key = budget_key(alias, required=False)
            if key:
                await db.execute(
                    "INSERT INTO budgets (key_alias, virtual_key, max_budget) "
                    "VALUES (?, ?, ?) ON CONFLICT(key_alias) DO NOTHING",
                    (alias, key, limit),
                )
        await db.commit()

async def register_key(key_alias: str, virtual_key: str, max_budget: float):
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute('''
            INSERT OR IGNORE INTO budgets (key_alias, virtual_key, max_budget)
            VALUES (?, ?, ?)
        ''', (key_alias, virtual_key, max_budget))
        await db.commit()

async def get_budget_status(virtual_key: str) -> dict:
    async with aiosqlite.connect(DB_PATH) as db:
        async with db.execute('SELECT key_alias, max_budget, current_spend FROM budgets WHERE virtual_key = ?', (virtual_key,)) as cursor:
            row = await cursor.fetchone()
            if row:
                return {
                    "key_alias": row[0],
                    "max_budget": row[1],
                    "current_spend": row[2]
                }
            return None

async def get_budget_status_by_alias(key_alias: str) -> dict:
    async with aiosqlite.connect(DB_PATH) as db:
        async with db.execute('SELECT virtual_key, max_budget, current_spend FROM budgets WHERE key_alias = ?', (key_alias,)) as cursor:
            row = await cursor.fetchone()
            if row:
                return {
                    "virtual_key": row[0],
                    "max_budget": row[1],
                    "current_spend": row[2]
                }
            return None

async def add_spend_by_alias(key_alias: str, cost: float):
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute('''
            UPDATE budgets
            SET current_spend = current_spend + ?
            WHERE key_alias = ?
        ''', (cost, key_alias))
        await db.commit()
