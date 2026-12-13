from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime

from psycopg import AsyncConnection, errors

from app.core.config import settings
from app.engines.e3_inventory.db import Database

StepFn = Callable[[str, str], None]


@dataclass
class PickOutcome:
    ok: bool
    before: int | None = None
    after: int | None = None
    reason: str | None = None


class PickTransaction:
    def __init__(self, db: Database, task_id: int, product_id: int, bin_id: str, qty: int, robot_id: str,
                 on_step: StepFn | None = None) -> None:
        self.db, self.task_id, self.product_id, self.bin_id, self.qty, self.robot_id = db, task_id, product_id, bin_id, qty, robot_id
        self.on_step = on_step or (lambda step, sql: None)
        self.conn: AsyncConnection | None = None
        self.before: int | None = None

    async def begin(self) -> PickOutcome:
        for attempt in range(3):
            self.conn = await self.db.connect()
            try:
                await self.conn.execute(f"SET lock_timeout = '{settings.lock_timeout_ms}ms'")
                self.on_step("BEGIN", "BEGIN;")
                cur = await self.conn.execute(
                    "SELECT qty FROM inventory WHERE product_id = %s AND bin_id = %s FOR UPDATE", (self.product_id, self.bin_id))
                row = await cur.fetchone()
                self.on_step("LOCK", f"SELECT qty FROM inventory WHERE product_id = {self.product_id} AND bin_id = '{self.bin_id}' FOR UPDATE;  -- qty = {row['qty'] if row else 'none'}")
                if row is None or row["qty"] < self.qty:
                    await self._rollback(f"insufficient stock: need {self.qty}, have {row['qty'] if row else 0}")
                    return PickOutcome(False, row["qty"] if row else 0, None, f"only {row['qty'] if row else 0} left in {self.bin_id}")
                self.before = row["qty"]
                return PickOutcome(True, self.before)
            except errors.LockNotAvailable:
                await self._rollback(f"lock wait > {settings.lock_timeout_ms} ms, retry {attempt + 1}")
        return PickOutcome(False, reason="row stayed locked; giving up after 3 tries")

    async def commit(self, started: datetime, path_len: int) -> PickOutcome:
        assert self.conn is not None and self.before is not None
        try:
            await self.conn.execute("UPDATE inventory SET qty = qty - %s, updated_at = now() WHERE product_id = %s AND bin_id = %s",
                                    (self.qty, self.product_id, self.bin_id))
            self.on_step("UPDATE", f"UPDATE inventory SET qty = qty - {self.qty} WHERE bin_id = '{self.bin_id}';  -- {self.before} → {self.before - self.qty}")
            await self.conn.execute("UPDATE tasks SET status = 'PICKED' WHERE task_id = %s", (self.task_id,))
            self.on_step("TASK", f"UPDATE tasks SET status = 'PICKED' WHERE task_id = {self.task_id};")
            await self.conn.execute(
                "INSERT INTO execution_history (robot_id, task_id, start_time, end_time, path_len) VALUES (%s, %s, %s, now(), %s)",
                (self.robot_id, self.task_id, started, path_len))
            self.on_step("HISTORY", "INSERT INTO execution_history (robot_id, task_id, start_time, end_time, path_len) VALUES (…);")
            await self.conn.commit()
            self.on_step("COMMIT", "COMMIT;  -- row lock released")
            return PickOutcome(True, self.before, self.before - self.qty)
        except Exception as exc:
            await self._rollback(str(exc))
            return PickOutcome(False, self.before, None, str(exc))
        finally:
            await self._close()

    async def abort(self, why: str) -> None:
        await self._rollback(why)

    async def _rollback(self, why: str) -> None:
        if self.conn and not self.conn.closed:
            await self.conn.rollback()
            self.on_step("ROLLBACK", f"ROLLBACK;  -- {why}")
        await self._close()

    async def _close(self) -> None:
        if self.conn and not self.conn.closed:
            await self.conn.close()
        self.conn = None
