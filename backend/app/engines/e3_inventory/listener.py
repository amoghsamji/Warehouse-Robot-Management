from __future__ import annotations

import asyncio
import json

from app.core.events import bus
from app.engines.e3_inventory.db import Database


class DbListener:
    def __init__(self, db: Database) -> None:
        self.db = db
        self._task: asyncio.Task | None = None

    def start(self) -> None:
        self._task = asyncio.create_task(self._run(), name="db-listener")

    async def stop(self) -> None:
        if self._task:
            self._task.cancel()
            try:
                await self._task
            except (asyncio.CancelledError, Exception):
                pass

    async def _run(self) -> None:
        while True:
            try:
                async with await self.db.connect(autocommit=True) as conn:
                    await conn.execute("LISTEN low_stock")
                    await conn.execute("LISTEN row_change")
                    async for n in conn.notifies():
                        data = json.loads(n.payload)
                        if n.channel == "low_stock":
                            bus.emit("E3", "low_stock", f"trg_low_stock: bin {data['bin_id']} fell to {data['qty']} "
                                     f"(< reorder {data['reorder_level']}) → pg_notify", **data)
                            bus.push("alert", alert={"kind": "low_stock", **data})
                        else:
                            bus.push("db_row", table=data["table"], op=data["op"], row=data["row"])
            except asyncio.CancelledError:
                raise
            except Exception:
                await asyncio.sleep(1)
