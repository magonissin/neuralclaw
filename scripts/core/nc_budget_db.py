import aiosqlite
import os

DB_PATH = r"D:\neuralclaw\database\litellm_budget.db"

async def init_db():
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute('''
            CREATE TABLE IF NOT EXISTS budgets (
                key_alias TEXT PRIMARY KEY,
                virtual_key TEXT UNIQUE,
                max_budget REAL,
                current_spend REAL DEFAULT 0.0
            )
        ''')
        # Seed default agents
        default_agents = [
            ("ALPHA-ORCHESTRATOR", "sk-sovereign-alpha", 50.0),
            ("BUILD", "sk-sovereign-build", 20.0),
            ("REVIEWER", "sk-sovereign-reviewer", 10.0),
            ("ORACLE-RAG", "sk-sovereign-oracle", 15.0),
            ("LOW-BUDGET-TEST", "sk-low-budget-test", 0.01)
        ]
        for alias, key, budget in default_agents:
            await db.execute('''
                INSERT OR IGNORE INTO budgets (key_alias, virtual_key, max_budget)
                VALUES (?, ?, ?)
            ''', (alias, key, budget))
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
