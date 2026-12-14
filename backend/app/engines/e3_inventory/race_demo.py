from __future__ import annotations

import asyncio
import time

from app.engines.e3_inventory.db import Database


async def run(db: Database, bin_id: str | None = None) -> dict:
    row = await db.fetchone(
        "SELECT product_id, bin_id, qty FROM inventory WHERE (%s::text IS NULL OR bin_id = %s) ORDER BY bin_id LIMIT 1", bin_id, bin_id)
    pid, bid, original = row["product_id"], row["bin_id"], row["qty"]
    try:
        unsafe = await _scenario(db, pid, bid, lock=False)
        safe = await _scenario(db, pid, bid, lock=True)
    finally:
        await db.execute("UPDATE inventory SET qty = %s WHERE product_id = %s AND bin_id = %s", original, pid, bid)
    return {"bin_id": bid, "product_id": pid, "without_lock": unsafe, "with_lock": safe}


async def _scenario(db: Database, pid: int, bid: str, lock: bool) -> dict:
    await db.execute("UPDATE inventory SET qty = 1 WHERE product_id = %s AND bin_id = %s", pid, bid)
    steps: list[dict] = []
    t0 = time.perf_counter()
    a_read, b_read, a_done = asyncio.Event(), asyncio.Event(), asyncio.Event()

    def log(who: str, sql: str, note: str = "") -> None:
        steps.append({"t": f"t{len(steps) + 1}", "who": who, "sql": sql, "note": note, "ms": round((time.perf_counter() - t0) * 1000, 1)})

    select = "SELECT qty FROM inventory WHERE product_id = %s AND bin_id = %s" + (" FOR UPDATE" if lock else "")

    async def picker(who: str, first: bool) -> str:
        async with await db.connect() as conn:
            if not first:
                await a_read.wait()
                if lock:
                    log(who, select.replace("%s", "…"), "asks for the row lock → blocked, A holds it")
            cur = await conn.execute(select, (pid, bid))
            qty = (await cur.fetchone())["qty"]
            log(who, select.replace("%s", "…"), f"reads qty = {qty}" + (" (waited for A's lock)" if lock and not first else ""))
            if first:
                a_read.set()
                if not lock:
                    await b_read.wait()
                else:
                    await asyncio.sleep(0.3)
            else:
                b_read.set()
            if qty < 1:
                await conn.rollback()
                log(who, "ROLLBACK", "nothing left → rolled back, E1 re-routes to another bin")
                return "rolled back"
            await conn.execute("UPDATE inventory SET qty = %s WHERE product_id = %s AND bin_id = %s", (qty - 1, pid, bid))
            await conn.commit()
            log(who, f"UPDATE inventory SET qty = {qty - 1}; COMMIT", "sold 1 unit")
            if first:
                a_done.set()
            return "committed"

    if lock:
        a = asyncio.create_task(picker("Robot A", True))
        await a_read.wait()
        b = asyncio.create_task(picker("Robot B", False))
        results = await asyncio.gather(a, b)
    else:
        results = await asyncio.gather(picker("Robot A", True), picker("Robot B", False))
    final = (await db.fetchone("SELECT qty FROM inventory WHERE product_id = %s AND bin_id = %s", pid, bid))["qty"]
    sold = sum(r == "committed" for r in results)
    return {"steps": steps, "results": {"Robot A": results[0], "Robot B": results[1]}, "units_sold": sold,
            "final_qty": final, "correct": sold == 1 and final == 0}
