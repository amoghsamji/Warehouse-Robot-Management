"""Scripted demo scenarios: one click each, deterministic (fixed layout, seed and
timeline), and resettable. Each one shows one requirement working, live.
"""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

from app.core.events import bus
from app.core.models import OrderIn, OrderItemIn
from app.core.simulation import Simulation
from app.engines.e3_inventory import race_demo


@dataclass
class Scenario:
    name: str
    title: str
    description: str
    shows: str
    run: Callable[[Simulation], Awaitable[None]]


def order(sim: Simulation, product_id: int, qty: int = 1, urgency: str = "routine", customer: int = 1) -> Callable[[], Awaitable[None]]:
    async def place() -> None:
        try:
            await sim.dispatcher.submit(OrderIn(customer_id=customer, urgency=urgency, items=[OrderItemIn(product_id=product_id, qty=qty)],
                                                deadline=datetime.now(UTC) + timedelta(hours=4 if urgency == "same_day" else 48)))
        except Exception as exc:
            bus.emit("E1", "rejected", f"Order for product {product_id} rejected: {getattr(exc, 'message', exc)}")
    return place


async def rush_hour(sim: Simulation) -> None:
    await sim.reset("warehouse_30x30", robots=4, seed=7, play=False)
    sim.at(1, order(sim, 3, urgency="routine"))  # this routine order ages while same-day ones arrive
    mix = ["same_day", "routine", "same_day", "routine", "routine", "same_day", "routine", "same_day", "routine", "same_day", "routine"]
    for i, urg in enumerate(mix):
        sim.at(2 + 2 * i, order(sim, 1 + (i * 7) % 20, urgency=urg, customer=1 + i % 3))


async def crossing(sim: Simulation) -> None:
    """The worked example: R1 (urgent) west->east and R2 (routine) north->south reach (6,5) together."""
    await sim.reset("small_10x10", robots=2, positions={"R1": (6, 0), "R2": (1, 5)}, seed=7, play=False)
    sim.at(1, _drive(sim, "R1", (6, 9), urgent=True))
    sim.at(1, _drive(sim, "R2", (8, 5)))


async def head_on(sim: Simulation) -> None:
    """R1 drives down column 5 while R2 drives up it. The naive route would SWAP them between
    (5,5) and (6,5) at t4, which no vertex check sees; the swap check rejects it and R2 steps
    aside into (6,6) to let R1 pass."""
    await sim.reset("small_10x10", robots=2, positions={"R1": (2, 5), "R2": (8, 4)}, seed=7, play=False)
    sim.at(1, _drive(sim, "R1", (8, 5), urgent=True))
    sim.at(1, _drive(sim, "R2", (1, 5)))


async def deadlock(sim: Simulation) -> None:
    """R1 (older) deep in the dead-end aisle needs out; R2 (younger) blocks it and wants R1's cell."""
    await sim.reset("small_10x10", robots=3, positions={"R1": (3, 9), "R2": (3, 8)}, seed=7, play=False)
    sim.at(1, _drive(sim, "R1", (9, 7)))
    sim.at(1, _drive(sim, "R2", (3, 9)))


async def last_unit(sim: Simulation) -> None:
    """FR26: run the two-picker race, then a live pick whose bin is emptied under it -> ROLLBACK -> re-route."""
    await sim.reset("warehouse_30x30", robots=4, seed=7, play=False)
    row = await sim.db.fetchone("SELECT product_id FROM inventory GROUP BY product_id HAVING count(*) >= 2 ORDER BY product_id LIMIT 1")
    pid = row["product_id"]
    bins = await sim.db.fetch("SELECT bin_id FROM inventory WHERE product_id = %s ORDER BY bin_id", pid)
    await sim.db.execute("UPDATE inventory SET qty = 6 WHERE product_id = %s AND bin_id = %s", pid, bins[0]["bin_id"])
    for b in bins[1:]:
        await sim.db.execute("UPDATE inventory SET qty = 4 WHERE product_id = %s AND bin_id = %s", pid, b["bin_id"])
    out = await race_demo.run(sim.db, bins[0]["bin_id"])
    bus.push("race_demo", result=out)
    sim.at(1, order(sim, pid, 1, "same_day"))

    async def shrink() -> None:  # another channel takes the stock while the robot is on its way
        await sim.db.execute("UPDATE inventory SET qty = 0 WHERE product_id = %s AND bin_id = %s", pid, bins[0]["bin_id"])
        bus.emit("E3", "shrink", f"Stock in {bins[0]['bin_id']} taken by another channel (qty → 0) while the robot travels")
    sim.at(4, shrink)


async def dock_contention(sim: Simulation) -> None:
    """FR6: three robots under 20 % and only two docks; the third waits on the semaphore until V()."""
    await sim.reset("warehouse_30x30", robots=4, seed=7, batteries={"R1": 18, "R2": 17, "R3": 16, "R4": 90}, play=False)


async def robot_failure(sim: Simulation) -> None:
    """FR8 / NFR17: kill R3's process mid-task; OFFLINE within 3 s; its task is requeued and re-assigned."""
    await sim.reset("warehouse_30x30", robots=4, seed=7, play=False)
    for i in range(4):
        sim.at(1, order(sim, 2 + 3 * i, urgency="same_day" if i % 2 else "routine"))

    async def kill() -> None:
        sim.kill_robot("R3")
    sim.at(6, kill)
    sim.at(8, order(sim, 15))


async def unreachable(sim: Simulation) -> None:
    """A bin whose aisle is walled in: E2 reports 'unreachable' and the task stays queued."""
    await sim.reset("walled_10x10", robots=2, seed=7, play=False)
    row = await sim.db.fetchone(
        """SELECT i.product_id, i.bin_id FROM inventory i JOIN bins b USING (bin_id)
           WHERE b.access_row = 3 AND b.access_col >= 6 ORDER BY i.bin_id LIMIT 1""")
    await sim.db.execute("UPDATE inventory SET qty = 0 WHERE product_id = %s AND bin_id <> %s", row["product_id"], row["bin_id"])
    await sim.db.execute("UPDATE inventory SET qty = 9 WHERE product_id = %s AND bin_id = %s", row["product_id"], row["bin_id"])
    sim.at(1, order(sim, row["product_id"], 1, "same_day"))


async def astar_vs_cas(sim: Simulation) -> None:
    """NFR6 / NFR10: the same orders planned with plain A* (conflicts flagged red). Switch to CA* to see 0."""
    await sim.reset("warehouse_30x30", robots=6, seed=7, strategy="astar", play=False)
    for i in range(10):
        sim.at(1 + i, order(sim, 1 + (i * 3) % 20, urgency="same_day" if i % 3 == 0 else "routine"))


async def congested(sim: Simulation) -> None:
    """Eight robots in narrow aisles: many WAITs, zero collisions."""
    await sim.reset("warehouse_30x30", robots=8, seed=7, play=False)
    for i in range(16):
        sim.at(1 + i, order(sim, 1 + (i * 5) % 20, urgency="same_day" if i % 4 == 0 else "routine", customer=1 + i % 3))


async def seeded_random(sim: Simulation, seed: int = 42) -> None:
    """Random orders from a seed shown in the UI: the same seed always replays the same run."""
    import random

    await sim.reset("warehouse_30x30", robots=5, seed=seed, play=False)
    rng = random.Random(seed)
    for _ in range(14):
        sim.at(rng.randint(1, 40), order(sim, rng.randint(1, 20), rng.randint(1, 2), rng.choice(["same_day", "routine"]), rng.randint(1, 3)))


def _drive(sim: Simulation, rid: str, goal: tuple[int, int], urgent: bool = False) -> Callable[[], Awaitable[None]]:
    async def go() -> None:
        sim.drive(rid, goal, urgent)
    return go


SCENARIOS: dict[str, Scenario] = {s.name: s for s in [
    Scenario("rush_hour", "Rush hour", "12 mixed orders in 10 s: same-day orders jump the queue, a routine order ages.", "FR1-FR3, NFR2", rush_hour),
    Scenario("crossing", "Crossing", "R1 (urgent) and R2 meet at a crossing: R2 WAITs 1 tick, 0 collisions.", "FR12, FR13", crossing),
    Scenario("head_on", "Head-on in a narrow aisle", "R1 and R2 drive opposite ways in column 5: the swap check stops a pass-through at t4; R2 steps aside.", "FR13", head_on),
    Scenario("deadlock", "Deadlock + wait-die", "Two robots in a dead-end aisle wait for each other; the younger yields.", "FR14, NFR7", deadlock),
    Scenario("last_unit", "Last-unit race", "Two pickers race for 1 unit (with and without FOR UPDATE), then a live ROLLBACK re-routes a robot.", "FR20, FR21, FR26, NFR11", last_unit),
    Scenario("dock_contention", "Dock contention", "3 robots under 20 % and 2 docks: the semaphore goes 2 → 1 → 0, R3 waits for V().", "FR6, FR7, NFR4", dock_contention),
    Scenario("robot_failure", "Robot failure", "R3's process is killed mid-task: OFFLINE within 3 s, task requeued with its original key.", "FR8, FR32, NFR17", robot_failure),
    Scenario("unreachable", "Unreachable goal", "The bin's aisle is walled in: E2 says unreachable, the task stays queued.", "FR15, UC8", unreachable),
    Scenario("astar_vs_cas", "A* vs CA*", "Same orders with plain A*: conflicts flagged red. Switch to Cooperative A* for 0.", "NFR6, NFR10", astar_vs_cas),
    Scenario("congested", "Congested aisles (8 robots)", "Eight robots, sixteen orders, narrow aisles: many WAITs, zero collisions.", "NFR6, NFR9", congested),
    Scenario("seeded_random", "Seeded random", "Random orders from seed 42: replays identically every time.", "determinism", seeded_random),
]}
