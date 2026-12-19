from __future__ import annotations

import asyncio
import time
from datetime import UTC, datetime, timedelta

import pytest

from app.core.events import bus
from app.core.models import OrderIn, OrderItemIn
from app.core.simulation import Simulation
from app.scenarios.library import SCENARIOS
from tests.conftest import free_port

pytestmark = pytest.mark.db


@pytest.fixture
async def sim():
    s = Simulation(tcp_port=free_port(), tick_ms=60)
    try:
        await s.start()
    except Exception as exc:
        pytest.skip(f"PostgreSQL not available: {exc}")
    yield s
    await s.stop()


async def until(pred, timeout: float = 30.0) -> bool:
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        if pred():
            return True
        await asyncio.sleep(0.05)
    return False


def order_in(product_id: int, qty: int = 1, urgency: str = "routine") -> OrderIn:
    return OrderIn(customer_id=1, urgency=urgency, items=[OrderItemIn(product_id=product_id, qty=qty)],
                   deadline=datetime.now(UTC) + timedelta(hours=8))


async def test_order_flows_from_queue_to_shipped(sim):
    stock_before = await sim.db.fetchone("SELECT sum(qty)::int AS q FROM inventory WHERE product_id = 5")
    out = await sim.dispatcher.submit(order_in(5, 2, "same_day"))
    oid = out["order_id"]
    assert await until(lambda: sim.dispatcher.orders[oid].status == "SHIPPED", 40), sim.dispatcher.order_public(oid)
    statuses = [e["status"] for e in sim.dispatcher.orders[oid].timeline]
    assert statuses == ["QUEUED", "ASSIGNED", "PICKING", "PICKED", "SHIPPED"]
    stock_after = await sim.db.fetchone("SELECT sum(qty)::int AS q FROM inventory WHERE product_id = 5")
    assert stock_after["q"] == stock_before["q"] - 2
    db_row = await sim.db.fetchone("SELECT status FROM orders WHERE order_id = %s", oid)
    assert db_row["status"] == "SHIPPED"
    assert sim.router.checker.collisions == 0


async def test_nfr2_dispatch_follows_heap_order(sim):
    sim.clock.pause()
    for r in sim.robots.values():
        sim.pause_robot(r.id, True)
    a = await sim.dispatcher.submit(order_in(3, 1, "routine"))
    b = await sim.dispatcher.submit(order_in(4, 1, "same_day"))
    sim.pause_robot("R1", False)
    await asyncio.sleep(0.3)
    assigned = [t for t in sim.dispatcher.tasks.values() if t.status != "QUEUED"]
    assert [t.order_id for t in assigned] == [b["order_id"]]
    assert a["order_id"] in [sim.dispatcher.tasks[e["task_id"]].order_id for e in sim.dispatcher.queue.snapshot()]


async def test_nfr4_dock_occupancy_never_exceeds_n(sim):
    await SCENARIOS["dock_contention"].run(sim)
    sim.clock.play()
    seen_waiting = await until(lambda: len(sim.dispatcher.docks.waiting) >= 1, 20)
    await until(lambda: sum(r.mission == "charging" for r in sim.robots.values()) >= 2, 30)
    assert seen_waiting
    assert sim.dispatcher.docks.max_seen <= len(sim.dispatcher.docks.cells) == 2


async def test_nfr17_offline_detected_within_3s_and_task_requeued(sim):
    out = await sim.dispatcher.submit(order_in(7, 1))
    tid = out["tasks"][0]
    assert await until(lambda: sim.dispatcher.tasks[tid].robot_id is not None, 10)
    victim = sim.dispatcher.tasks[tid].robot_id
    key = sim.dispatcher.tasks[tid].key
    killed = time.monotonic()
    sim.kill_robot(victim)
    assert await until(lambda: not sim.robots[victim].online, 5)
    assert time.monotonic() - killed <= 3.1
    assert await until(lambda: sim.dispatcher.tasks[tid].robot_id not in (None, victim), 15)
    assert sim.dispatcher.tasks[tid].key[1:] == key[1:]
    assert any(e["kind"] == "requeue" for e in bus.recent(200))


async def test_fr14_deadlock_scenario_really_creates_a_cycle(sim):
    await SCENARIOS["deadlock"].run(sim)
    sim.clock.play()
    assert await until(lambda: sim.router.stats["deadlocks"] >= 1, 15)
    record = sim.router.deadlock_log[-1]
    assert sorted(record["cycle"]) == ["R1", "R2"] and record["victim"] == "R2"
    assert await until(lambda: sim.robots["R1"].mission == "idle", 30)
    assert sim.router.checker.collisions == 0


async def test_restock_is_a_robot_trip_from_inbox_to_the_bin(sim):
    row = await sim.db.fetchone("SELECT i.bin_id, i.product_id, i.qty, p.name, b.access_row, b.access_col FROM inventory i "
                                "JOIN products p USING (product_id) JOIN bins b USING (bin_id) ORDER BY i.bin_id LIMIT 1")
    sim.dispatcher.request_restock(row["bin_id"], row["product_id"], row["name"], 5, (row["access_row"], row["access_col"]))
    assert await until(lambda: any(r.mission == "to_inbox" for r in sim.robots.values()), 10)
    assert (await sim.db.fetchone("SELECT qty FROM inventory WHERE bin_id = %s", row["bin_id"]))["qty"] == row["qty"]
    assert await until(lambda: not sim.dispatcher.putaway_by_robot and not sim.dispatcher.putaways, 40)
    await asyncio.sleep(0.3)
    assert (await sim.db.fetchone("SELECT qty FROM inventory WHERE bin_id = %s", row["bin_id"]))["qty"] == row["qty"] + 5


async def test_readable_views_join_product_location_stock_order_task(sim):
    out = await sim.dispatcher.submit(order_in(4, 1))
    tasks = await sim.repo.view("tasks")
    mine = next(t for t in tasks if t["task_id"] == out["tasks"][0])
    assert mine["order_no"] == f"#{out['order_id']}" and " · Shelf " in mine["location"] and mine["location"].startswith("R")
    for name in ("products", "stock", "orders", "robots", "history", "alerts"):
        await sim.repo.view(name)


async def test_nfr6_scenario_reset_restores_cooperative_astar(sim):
    await SCENARIOS["astar_vs_cas"].run(sim)
    assert sim.router.strategy == "astar"
    await SCENARIOS["congested"].run(sim)
    assert sim.router.strategy == "cooperative_astar"
    sim.clock.play()
    await until(lambda: sim.t >= 60, 30)
    assert sim.router.checker.collisions == 0


async def test_fr13_head_on_scenario_has_no_collision(sim):
    await SCENARIOS["head_on"].run(sim)
    sim.clock.play()
    assert await until(lambda: sim.robots["R2"].cell == (1, 5) and sim.robots["R1"].cell == (8, 5), 20)
    assert sim.router.checker.collisions == 0


async def test_nfr3_routine_served_within_aging_bound(sim):
    sim.clock.pause()
    for r in sim.robots.values():
        sim.pause_robot(r.id, True)
    routine = await sim.dispatcher.submit(order_in(2, 1, "routine"))
    sim.pause_robot("R1", False)
    tid = routine["tasks"][0]
    sim.clock.play()
    for i in range(12):
        await sim.dispatcher.submit(order_in(1 + (i * 3) % 20, 1, "same_day"))
        await asyncio.sleep(0.5)
        if sim.dispatcher.tasks[tid].status != "QUEUED":
            break
    assert await until(lambda: sim.dispatcher.tasks[tid].status != "QUEUED", 40)
