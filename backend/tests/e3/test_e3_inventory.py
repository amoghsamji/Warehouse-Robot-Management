from __future__ import annotations

import asyncio
from datetime import UTC, datetime, timedelta

import pytest
from psycopg import errors

from app.engines.e2_path_planning.grid import Grid
from app.engines.e3_inventory import race_demo
from app.engines.e3_inventory.db import Database
from app.engines.e3_inventory.pick import PickTransaction
from app.engines.e3_inventory.repository import Repository
from app.engines.e3_inventory.stock import StockError, allocate

pytestmark = pytest.mark.db


@pytest.fixture
async def db():
    d = Database()
    try:
        await d.rebuild(Grid.load("small_10x10"))
    except Exception as exc:
        pytest.skip(f"PostgreSQL not available: {exc}")
    await d.open()
    yield d
    await d.close()


async def _bin_with_stock(db: Database, min_qty: int = 3) -> dict:
    return await db.fetchone("SELECT product_id, bin_id, qty, reorder_level FROM inventory WHERE qty >= %s ORDER BY bin_id LIMIT 1", min_qty)


async def _order(db: Database, repo: Repository, product_id: int, qty: int) -> tuple[int, int, str]:
    allocs = await allocate(db, [(product_id, qty)], {})
    order_id, task_ids = await repo.create_order(1, "routine", datetime.now(UTC) + timedelta(hours=4), allocs)
    return order_id, task_ids[0], allocs[0].bin_id


async def test_fr18_schema_is_3nf_with_foreign_keys(db):
    fks = await db.fetchone("SELECT count(*) AS n FROM information_schema.table_constraints WHERE constraint_type = 'FOREIGN KEY'")
    assert fks["n"] >= 10
    assert (await db.fetchone("SELECT count(*) AS n FROM racks"))["n"] == 8


async def test_fr19_insufficient_stock_is_409_and_unknown_product_422(db):
    row = await _bin_with_stock(db)
    with pytest.raises(StockError) as e:
        await allocate(db, [(row["product_id"], 10_000)], {})
    assert e.value.status == 409
    with pytest.raises(StockError) as e:
        await allocate(db, [(999, 1)], {})
    assert e.value.status == 422 and e.value.field == "items[0].product_id"


async def test_status_trigger_rejects_illegal_jump(db):
    repo = Repository(db)
    row = await _bin_with_stock(db)
    order_id, _, _ = await _order(db, repo, row["product_id"], 1)
    with pytest.raises(errors.CheckViolation):
        await db.execute("UPDATE orders SET status = 'SHIPPED' WHERE order_id = %s", order_id)
    assert await repo.set_order_status(order_id, "ASSIGNED")
    assert not await repo.set_order_status(order_id, "SHIPPED")


async def test_low_stock_trigger_fires_once_on_crossing(db):
    row = await db.fetchone("SELECT product_id, bin_id, reorder_level FROM inventory ORDER BY bin_id LIMIT 1")
    pid, bid, level = row["product_id"], row["bin_id"], row["reorder_level"]
    await db.execute("UPDATE inventory SET qty = %s WHERE product_id = %s AND bin_id = %s", level + 2, pid, bid)
    before = (await db.fetchone("SELECT count(*) AS n FROM alerts"))["n"]
    for _ in range(3):
        await db.execute("UPDATE inventory SET qty = qty - 1 WHERE product_id = %s AND bin_id = %s", pid, bid)
    await db.execute("UPDATE inventory SET qty = qty - 1 WHERE product_id = %s AND bin_id = %s", pid, bid)
    after = (await db.fetchone("SELECT count(*) AS n FROM alerts"))["n"]
    assert after - before == 1


async def test_fr20_pick_transaction_decrements_and_logs_history(db):
    repo = Repository(db)
    row = await _bin_with_stock(db)
    await repo.upsert_robot("R1", "IDLE", 90, (0, 0))
    order_id, task_id, bin_id = await _order(db, repo, row["product_id"], 2)
    await repo.set_task(task_id, "ASSIGNED", robot_id="R1")
    await repo.set_task(task_id, "PICKING")
    steps: list[str] = []
    txn = PickTransaction(db, task_id, row["product_id"], bin_id, 2, "R1", lambda s, sql: steps.append(s))
    assert (await txn.begin()).ok
    out = await txn.commit(datetime.now(UTC), 12)
    assert out.ok and out.after == out.before - 2
    assert steps == ["BEGIN", "LOCK", "UPDATE", "TASK", "HISTORY", "COMMIT"]
    assert (await db.fetchone("SELECT count(*) AS n FROM execution_history WHERE task_id = %s", task_id))["n"] == 1


async def test_nfr11_no_lost_update_last_unit(db):
    repo = Repository(db)
    row = await _bin_with_stock(db)
    await repo.upsert_robot("R1", "IDLE", 90, (0, 0))
    await repo.upsert_robot("R2", "IDLE", 90, (0, 1))
    _, t1, bin_id = await _order(db, repo, row["product_id"], 1)
    _, t2, _ = await _order(db, repo, row["product_id"], 1)
    await db.execute("UPDATE tasks SET bin_id = %s WHERE task_id = %s", bin_id, t2)
    await db.execute("UPDATE inventory SET qty = 1 WHERE product_id = %s AND bin_id = %s", row["product_id"], bin_id)
    for tid, rid in ((t1, "R1"), (t2, "R2")):
        await repo.set_task(tid, "ASSIGNED", robot_id=rid)
        await repo.set_task(tid, "PICKING")
    a = PickTransaction(db, t1, row["product_id"], bin_id, 1, "R1")
    b = PickTransaction(db, t2, row["product_id"], bin_id, 1, "R2")
    assert (await a.begin()).ok
    b_begin = asyncio.create_task(b.begin())
    await asyncio.sleep(0.3)
    assert not b_begin.done()
    await a.commit(datetime.now(UTC), 5)
    b_out = await b_begin
    assert not b_out.ok
    final = await db.fetchone("SELECT qty FROM inventory WHERE product_id = %s AND bin_id = %s", row["product_id"], bin_id)
    assert final["qty"] == 0


async def test_fr26_race_demo_shows_lost_update_and_its_fix(db):
    out = await race_demo.run(db)
    assert out["without_lock"]["units_sold"] == 2 and not out["without_lock"]["correct"]
    assert out["with_lock"]["correct"] and out["with_lock"]["results"]["Robot B"] == "rolled back"


async def test_nfr15_queued_tasks_survive_a_restart(db):
    repo = Repository(db)
    row = await _bin_with_stock(db)
    order_id, task_id, _ = await _order(db, repo, row["product_id"], 1)
    fresh = Repository(Database())
    await fresh.db.open()
    try:
        assert task_id in [r["task_id"] for r in await fresh.queued_tasks()]
    finally:
        await fresh.db.close()


async def test_sql_console_rejects_writes(db):
    repo = Repository(db)
    assert (await repo.read_only_query("SELECT count(*) FROM products"))["ok"]
    out = await repo.read_only_query("UPDATE inventory SET qty = 999")
    assert not out["ok"]
