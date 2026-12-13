from __future__ import annotations

from psycopg import AsyncConnection
from psycopg.rows import dict_row
from psycopg_pool import AsyncConnectionPool

from app.core.config import DATABASE_DIR, settings
from app.engines.e2_path_planning.grid import Grid
from app.engines.e3_inventory.seed import build_seed_sql

SQL_FILES = ["schema.sql", "triggers.sql", "indexes.sql"]


class Database:
    def __init__(self, url: str | None = None) -> None:
        self.url = url or settings.database_url
        self.pool: AsyncConnectionPool | None = None

    async def open(self) -> None:
        self.pool = AsyncConnectionPool(self.url, min_size=2, max_size=12, open=False,
                                        kwargs={"row_factory": dict_row, "connect_timeout": 5})
        await self.pool.open(wait=True, timeout=15)

    async def close(self) -> None:
        if self.pool:
            await self.pool.close()

    async def connect(self, autocommit: bool = False) -> AsyncConnection:
        return await AsyncConnection.connect(self.url, autocommit=autocommit, row_factory=dict_row, connect_timeout=5)

    async def rebuild(self, grid: Grid, seed: int = 7) -> None:
        async with await self.connect(autocommit=True) as conn:
            await conn.execute("DROP SCHEMA IF EXISTS public CASCADE; CREATE SCHEMA public;")
            for name in SQL_FILES:
                await conn.execute((DATABASE_DIR / name).read_text(encoding="utf-8"))
            await conn.execute(build_seed_sql(grid, seed))

    async def fetch(self, sql: str, *params) -> list[dict]:
        async with self.pool.connection() as conn:
            cur = await conn.execute(sql, params or None)
            return await cur.fetchall()

    async def fetchone(self, sql: str, *params) -> dict | None:
        rows = await self.fetch(sql, *params)
        return rows[0] if rows else None

    async def execute(self, sql: str, *params) -> None:
        async with self.pool.connection() as conn:
            await conn.execute(sql, params or None)


db = Database()
