from __future__ import annotations

import asyncio
import random
import time

from app.core.models import Robot, Task
from app.engines.e1_dispatch.aging import aging_tick, score
from app.engines.e1_dispatch.docks import DockPool
from app.engines.e1_dispatch.matcher import GreedyMatcher
from app.engines.e1_dispatch.queue import TaskQueue
from app.engines.e1_dispatch.splitter import split_by_zone
from app.engines.e3_inventory.stock import Allocation


def test_nfr2_heap_pops_in_key_order_with_fifo_ties():
    q = TaskQueue()
    keys = {}
    rng = random.Random(2)
    for tid in range(200):
        keys[tid] = (rng.choice([0.0, 60.0]), float(rng.randint(0, 5)), q.ticket())
        q.push(tid, keys[tid])
    popped = [q.pop()[1] for _ in range(200)]
    assert popped == sorted(keys.values())
    assert q.pop() is None


def test_fr2_same_day_before_routine_then_deadline():
    q = TaskQueue()
    q.push(1, (60.0, 100.0, q.ticket()))
    q.push(2, (0.0, 500.0, q.ticket()))
    q.push(3, (0.0, 200.0, q.ticket()))
    assert [q.pop()[0] for _ in range(3)] == [3, 2, 1]


def test_nfr5_lazy_remove_and_requeue_with_original_key():
    q = TaskQueue()
    k1, k2 = (0.0, 1.0, q.ticket()), (0.0, 1.0, q.ticket())
    q.push(1, k1)
    q.push(2, k2)
    assert q.pop() == (1, k1)
    q.push(1, k1)
    q.remove(2)
    assert q.pop() == (1, k1) and q.pop() is None


def test_fr3_aging_lets_a_routine_task_overtake_a_new_same_day_task():
    now = time.monotonic()
    old_routine = score("routine", now - 31, minutes_per_second=1.0, now=now)
    fresh_same_day = score("same_day", now, minutes_per_second=1.0, now=now)
    assert old_routine < fresh_same_day


def test_fr3_aging_tick_rebuilds_heap():
    q = TaskQueue()
    now = time.monotonic()
    tasks = {
        1: Task(1, 1, 1, "A", 1, "A", (60.0, 9.0, q.ticket()), urgency="routine", created_at=now - 40),
        2: Task(2, 2, 1, "B", 1, "A", (0.0, 9.0, q.ticket()), urgency="same_day", created_at=now),
    }
    for t in tasks.values():
        q.push(t.id, t.key)
    assert q.peek()[0] == 2
    aging_tick(q, tasks, minutes_per_second=1.0)
    assert q.peek()[0] == 1


def _robot(rid, cell, battery, mission="idle", online=True):
    return Robot(rid, cell, cell, battery, online=online, mission=mission)


def test_fr4_greedy_cost_prefers_near_and_charged_robots():
    near_low = _robot("R1", (0, 1), 30)
    far_full = _robot("R2", (0, 6), 100)
    best, cands = GreedyMatcher().match((0, 0), [near_low, far_full], low_battery=20)
    assert best.id == "R2" and cands[0].cost == 6.0


def test_fr7_low_battery_and_busy_robots_are_excluded():
    robots = [_robot("R1", (0, 0), 15), _robot("R2", (0, 1), 90, mission="to_bin"), _robot("R3", (0, 2), 90, online=False)]
    best, cands = GreedyMatcher().match((0, 0), robots, low_battery=20)
    assert best is None
    assert {c.robot_id: c.reason for c in cands} == {"R1": "battery < 20 %", "R2": "busy · to bin", "R3": "offline"}


def test_fr5_split_groups_items_by_zone():
    allocs = [Allocation(1, "a", "A-01-L1-S1", 1, "A", (2, 1)), Allocation(2, "b", "C-04-L2-S2", 1, "C", (5, 22)),
              Allocation(3, "c", "A-02-L1-S1", 1, "A", (5, 1))]
    groups = split_by_zone(allocs)
    assert list(groups) == ["A", "C"] and len(groups["A"]) == 2


async def test_nfr4_dock_occupancy_never_exceeds_n():
    pool = DockPool({"D1": (0, 0), "D2": (0, 1)})
    inside, peak = 0, 0

    async def robot(rid: str) -> None:
        nonlocal inside, peak
        await pool.acquire(rid)
        inside += 1
        peak = max(peak, inside)
        await asyncio.sleep(0.02)
        inside -= 1
        pool.release(rid)

    await asyncio.gather(*(robot(f"R{i}") for i in range(8)))
    assert peak == 2 and pool.max_seen == 2 and pool.count == 2


async def test_fr6_waiting_robot_is_woken_by_release():
    pool = DockPool({"D1": (0, 0)})
    await pool.acquire("R1")
    waiter = asyncio.create_task(pool.acquire("R2"))
    await asyncio.sleep(0.05)
    assert not waiter.done() and list(pool.waiting) == ["R2"]
    pool.release("R1")
    assert await asyncio.wait_for(waiter, 1) == "D1"
