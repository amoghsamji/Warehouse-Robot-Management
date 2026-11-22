"""Engine: E1 · Owner: Chinmay B Sabarad · Implements: FR1-FR9, NFR1-NFR4, UC1-UC6
The dispatcher: E1 is the hub. It takes orders in, keeps the heap, matches robots,
asks E2 for routes and E3 for stock and pick transactions, and moves every task
through its lifecycle. E2 and E3 never talk to each other directly.

Design decision: producer-consumer with a condition variable.
  Producers: the REST order handler, a robot becoming free, an offline robot's task
             being requeued, a charged robot leaving its dock.
  Consumer:  _consumer() sleeps in cond.wait_for(...) and wakes only when there is a
             ready task AND a free robot. No polling loop burns CPU between orders.
"""

from __future__ import annotations

import asyncio
import time
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import TYPE_CHECKING

from app.core.config import settings
from app.core.events import bus
from app.core.models import Order, OrderIn, OrderStatus, Robot, RobotState, Task, TaskStatus
from app.engines.e1_dispatch.aging import aging_tick, score
from app.engines.e1_dispatch.battery import charged, needs_charge
from app.engines.e1_dispatch.docks import DockPool
from app.engines.e1_dispatch.matcher import GreedyMatcher, eligibility
from app.engines.e1_dispatch.metrics import Metrics
from app.engines.e1_dispatch.queue import TaskQueue
from app.engines.e1_dispatch.splitter import split_by_zone
from app.engines.e3_inventory.pick import PickTransaction
from app.engines.e3_inventory.stock import StockError, allocate, alternative_bin

if TYPE_CHECKING:
    from app.core.simulation import Simulation

OPEN = {TaskStatus.QUEUED, TaskStatus.ASSIGNED, TaskStatus.PICKING}


@dataclass
class Putaway:
    bin_id: str
    product_id: int
    product: str
    qty: int
    access: tuple[int, int]


@dataclass
class PickJob:
    task_id: int
    txn: PickTransaction
    started_tick: int
    begin: asyncio.Task
    commit: asyncio.Task | None = None


class Dispatcher:
    def __init__(self, world: Simulation) -> None:
        self.w = world
        self.queue = TaskQueue()
        self.tasks: dict[int, Task] = {}
        self.orders: dict[int, Order] = {}
        self.matcher = GreedyMatcher()
        self.cond = asyncio.Condition()
        self.metrics = Metrics()
        self.docks = DockPool({f"D{i + 1}": c for i, c in enumerate(world.grid.docks)})
        self.picks: dict[str, PickJob] = {}
        self.charge_jobs: dict[str, asyncio.Task] = {}
        self.last_decision: dict | None = None
        self._consumer_task: asyncio.Task | None = None
        self._last_aging = time.monotonic()
        self._wake = False
        self.putaways: list[Putaway] = []  # restock jobs waiting for a robot (FIFO)
        self.putaway_by_robot: dict[str, Putaway] = {}

    # ---------- INBOX: restock = a robot carries stock from INBOX to the bin ----------

    def request_restock(self, bin_id: str, product_id: int, product: str, qty: int, access: tuple[int, int]) -> None:
        """Restock is physical: the units arrive at INBOX and a robot puts them away.
        Stock only increases when the robot reaches the bin (E3 transaction there)."""
        self.putaways.append(Putaway(bin_id, product_id, product, qty, access))
        bus.emit("E1", "putaway", f"Restock {bin_id} +{qty} {product}: putaway job queued at INBOX")

    def _start_putaways(self, t: int) -> None:
        inbox = self.w.grid.receiving_cells
        while self.putaways and inbox:
            robot, _ = self.matcher.match(inbox[0], list(self.w.robots.values()), settings.low_battery)
            if robot is None:
                return
            job = self.putaways.pop(0)
            self.putaway_by_robot[robot.id] = job
            taken = {o.goal for o in self.w.robots.values() if o.mission == "to_inbox"}
            cell = min((c for c in inbox if c not in taken), default=inbox[0], key=lambda c: abs(c[0] - robot.cell[0]) + abs(c[1] - robot.cell[1]))
            robot.task_started = time.time()
            bus.emit("E1", "putaway", f"{robot.id} → INBOX to collect {job.qty} × {job.product} for {job.bin_id}", robot=robot.id)
            self.w.router.plan(robot.id, cell, t, "to_inbox")

    async def _putaway_step(self, r: Robot, t: int) -> None:
        job = self.putaway_by_robot.get(r.id)
        if job is None:
            return self._go_home(r, t)
        if r.mission == "to_inbox":
            bus.emit("E1", "putaway", f"{r.id} loaded {job.qty} × {job.product} at INBOX → {job.bin_id}", robot=r.id)
            self.w.router.plan(r.id, job.access, t, "putaway")
            return
        del self.putaway_by_robot[r.id]
        out = await self.w.repo.restock(job.bin_id, job.qty, job.product_id)
        bus.emit("E3", "restock", f"{r.id} put away {job.qty} × {job.product} in {job.bin_id}: {out['before']} → {out['after']} (transaction)",
                 robot=r.id, bin=job.bin_id)
        self._go_home(r, t)

    # ---------- lifecycle ----------

    def start(self) -> None:
        self._consumer_task = asyncio.create_task(self._consumer(), name="dispatcher")

    async def stop(self) -> None:
        for job in self.picks.values():
            await job.txn.abort("server stopping")
        for t in [self._consumer_task, *self.charge_jobs.values()]:
            if t:
                t.cancel()

    # ---------- producers ----------

    async def submit(self, req: OrderIn) -> dict:
        """FR1 / UC1: stock check (E3) -> split (FR5) -> one heap entry per task. Raises StockError."""
        now = datetime.now(UTC)
        deadline = req.deadline or now + (timedelta(hours=4) if req.urgency == "same_day" else timedelta(days=2))
        if deadline <= now:
            raise StockError(422, "deadline", "deadline must be in the future")
        allocs = await allocate(self.w.db, [(i.product_id, i.qty) for i in req.items], self.claimed())
        try:
            order_id, task_ids = await self.w.repo.create_order(req.customer_id, req.urgency, deadline, allocs)
        except ValueError as exc:
            raise StockError(422, "customer_id", str(exc)) from exc
        created = time.monotonic()
        order = Order(order_id, req.customer_id, req.urgency, deadline, created_at=created,
                      timeline=[{"t": self.w.t, "status": "QUEUED", "at": time.time()}])
        self.orders[order_id] = order
        bus.emit("E3", "stock_check", f"Stock check #{order_id}: " + ", ".join(f"{a.product_name} ×{a.qty} in {a.bin_id}" for a in allocs) + " ✓",
                 order=order_id)
        for a, tid in zip(allocs, task_ids, strict=True):
            key = (round(score(req.urgency, created, settings.aging_minutes_per_second), 2), deadline.timestamp(), self.queue.ticket())
            self.tasks[tid] = Task(tid, order_id, a.product_id, a.bin_id, a.qty, a.zone, key, urgency=req.urgency,
                                   created_at=created, access=a.access, product_name=a.product_name)
            order.task_ids.append(tid)
            self.queue.push(tid, key)
        groups = split_by_zone(allocs)
        split = f" · split into {len(task_ids)} tasks over zones {', '.join(groups)}" if len(task_ids) > 1 else ""
        bus.emit("E1", "queued", f"Order #{order_id} queued · {'same-day' if req.urgency == 'same_day' else 'routine'} · "
                 f"key ({self.tasks[task_ids[0]].key[0]:.0f}, deadline, {self.tasks[task_ids[0]].key[2]}){split}", order=order_id)
        self.metrics.orders_in += 1
        self._push_queue()
        bus.push("order_status", order=self.order_public(order_id))
        await self._notify()
        return {"order_id": order_id, "status": "QUEUED", "tasks": task_ids}

    async def _notify(self) -> None:
        async with self.cond:
            self.cond.notify_all()

    def claimed(self) -> dict[str, int]:
        """Units promised to open tasks per bin, so two orders are never promised the same unit."""
        out: dict[str, int] = {}
        for t in self.tasks.values():
            if t.status in OPEN:
                out[t.bin_id] = out.get(t.bin_id, 0) + t.qty
        return out

    # ---------- consumer ----------

    def _ready(self) -> bool:
        if not any(eligibility(r, settings.low_battery) == "" for r in self.w.robots.values()):
            return False
        return any(self.tasks[e[3]].retry_after_tick <= self.w.t for e in self.queue.heap if e[3] in self.queue)

    async def _consumer(self) -> None:
        while True:
            async with self.cond:
                await self.cond.wait_for(self._ready)
                self.metrics.wakeups += 1
                await self._dispatch_round()

    async def _dispatch_round(self) -> None:
        """UC2: pop the smallest key, match the cheapest eligible robot, route it (E2)."""
        t, deferred = self.w.t, []
        while (item := self.queue.pop()) is not None:
            tid, key = item
            task = self.tasks[tid]
            if task.retry_after_tick > t:
                deferred.append(item)
                continue
            robot, cands = self.matcher.match(task.access, list(self.w.robots.values()), settings.low_battery)
            if robot is None:
                deferred.append(item)
                break
            robot.urgent = task.urgency == "same_day"
            robot.task_started = time.time()
            res = self.w.router.plan(robot.id, task.access, t, "to_bin")
            if res.unreachable and "walled in" in res.unreachable:  # scenario 8: stays queued, retried later
                self._free(robot, t)
                task.retry_after_tick = t + 20
                deferred.append(item)
                bus.emit("E1", "unreachable", f"#{task.order_id} task T-{tid}: bin {task.bin_id} unreachable ({res.unreachable}) → stays queued",
                         task=tid)
                continue
            await self._assign(task, robot, cands, key)
        for tid, key in deferred:
            self.queue.push(tid, key)
        self._push_queue()

    async def _assign(self, task: Task, robot: Robot, cands, key) -> None:
        task.status, task.robot_id, task.assigned_at = TaskStatus.ASSIGNED, robot.id, time.time()
        robot.task_id = task.id
        await self.w.repo.set_task(task.id, "ASSIGNED", robot_id=robot.id)
        await self._sync_order(task.order_id)
        self.metrics.assign_s.append(round(time.monotonic() - task.created_at, 2))
        best = cands[0]
        self.last_decision = {"t": self.w.t, "task_id": task.id, "order_id": task.order_id, "urgency": task.urgency,
                              "key": [round(key[0], 1), key[1], key[2]], "bin_id": task.bin_id, "target": list(task.access),
                              "chosen": robot.id, "candidates": [c.to_public() for c in cands]}
        bus.push("dispatch_decision", decision=self.last_decision)
        bus.emit("E1", "match", f"#{task.order_id} → {robot.id} · cost {best.cost:.1f} = Manhattan {best.distance} + "
                 f"0.1×(100−{best.battery:.0f})", robot=robot.id, order=task.order_id)

    # ---------- per tick: move every task through its lifecycle ----------

    async def on_tick(self, t: int) -> None:
        if time.monotonic() - self._last_aging >= settings.aging_interval_s:  # FR3 / UC3
            self._last_aging = time.monotonic()
            if len(self.queue):
                aging_tick(self.queue, self.tasks, settings.aging_minutes_per_second)
                bus.emit("E1", "aging", f"aging_tick: {len(self.queue)} keys re-scored, heapify O(n)")
                self._push_queue()
        for r in list(self.w.robots.values()):
            if r.online and not r.paused:
                await self._advance(r, t)
        if self.putaways and not len(self.queue):  # customer orders first, restocking when the heap is empty
            self._start_putaways(t)
        self.metrics.tick(self.w.robots.values())
        if any(self.tasks[e[3]].retry_after_tick == t for e in self.queue.heap if e[3] in self.queue):
            self._wake = True
        if self._wake:
            self._wake = False
            await self._notify()
        if t % 4 == 0:
            bus.push("metrics", metrics=self.metrics.to_public(self.w.robots.values()))

    async def _advance(self, r: Robot, t: int) -> None:
        router, m = self.w.router, r.mission
        if m == "to_bin" and router.arrived(r, t):
            await self._start_pick(r, t)
        elif m == "picking":
            await self._picking(r, t)
        elif m == "to_pack" and router.arrived(r, t):
            await self._finish(r, t)
        elif m in ("to_home", "demo") and router.arrived(r, t):
            self._free(r, t)
        elif m in ("to_inbox", "putaway") and router.arrived(r, t):
            await self._putaway_step(r, t)
        elif m == "to_dock" and router.arrived(r, t):
            r.mission, r.state = "charging", RobotState.CHARGING
            router.park(r.id, t)
            self.w.send(r.id, {"type": "charge", "on": True})
            bus.emit("E1", "charging", f"{r.id} docked at {r.dock_id} · charging", robot=r.id)
        elif m == "charging" and charged(r, settings.charged_battery):
            self.w.send(r.id, {"type": "charge", "on": False})
            dock = self.docks.release(r.id)
            await self.w.repo.assign_dock(dock, None)
            woke = f" → wakes {self.docks.waiting[0]}" if self.docks.waiting else ""
            bus.emit("E1", "dock_release", f"V(): {r.id} leaves {dock} at {r.battery:.0f}% · count {self.docks.count}/{len(self.docks.cells)}{woke}", robot=r.id)
            r.dock_id = None
            self._go_home(r, t)
        elif needs_charge(r, settings.low_battery) and r.id not in self.charge_jobs:
            self.charge_jobs[r.id] = asyncio.create_task(self._charge(r))

    async def _start_pick(self, r: Robot, t: int) -> None:
        task = self.tasks[r.task_id]
        r.mission, r.state, r.pick_progress = "picking", RobotState.PICKING, 0.0
        self.w.router.park(r.id, t)
        task.status = TaskStatus.PICKING
        await self.w.repo.set_task(task.id, "PICKING")
        await self._sync_order(task.order_id)

        def step(name: str, sql: str) -> None:
            bus.push("txn_step", robot=r.id, task_id=task.id, bin_id=task.bin_id, product=task.product_name, qty=task.qty, step=name, sql=sql)

        txn = PickTransaction(self.w.db, task.id, task.product_id, task.bin_id, task.qty, r.id, step)
        self.picks[r.id] = PickJob(task.id, txn, t, asyncio.create_task(txn.begin()))
        bus.emit("E3", "lock", f"{r.id} at {task.bin_id} · BEGIN; SELECT qty … FOR UPDATE (row locked while picking)", robot=r.id, bin=task.bin_id)

    async def _picking(self, r: Robot, t: int) -> None:
        job = self.picks.get(r.id)
        if job is None:
            return
        r.pick_progress = min(1.0, (t - job.started_tick) / settings.pick_ticks)
        task = self.tasks[job.task_id]
        if job.commit is None and job.begin.done():
            began = job.begin.result()
            if not began.ok:
                await self._pick_failed(r, task, t, began.reason)
                return
            if t - job.started_tick >= settings.pick_ticks:
                started = datetime.fromtimestamp(task.assigned_at or time.time(), UTC)
                job.commit = asyncio.create_task(job.txn.commit(started, max(0, (r.last_plan or {}).get("cost", 0))))
        if job.commit is not None and job.commit.done():
            out = job.commit.result()
            del self.picks[r.id]
            if not out.ok:
                await self._pick_failed(r, task, t, out.reason)
                return
            task.status, task.picked_at_tick = TaskStatus.PICKED, t
            bus.emit("E3", "commit", f"{task.bin_id}: {out.before} → {out.after} · COMMIT · lock released", robot=r.id, bin=task.bin_id)
            await self._sync_order(task.order_id)
            self.w.router.plan(r.id, self._pack_cell(r), t, "to_pack")

    async def _pick_failed(self, r: Robot, task: Task, t: int, why: str | None) -> None:
        """FR21: the transaction rolled back -> try another bin, else requeue."""
        self.picks.pop(r.id, None)
        alt = await alternative_bin(self.w.db, task.product_id, task.qty, task.bin_id, self.claimed())
        if alt:
            bus.emit("E1", "reroute", f"Pick of {task.bin_id} rolled back ({why}) → {r.id} re-routed to {alt.bin_id}", robot=r.id)
            task.bin_id, task.access, task.status = alt.bin_id, alt.access, TaskStatus.ASSIGNED
            await self.w.repo.set_task(task.id, "ASSIGNED", bin_id=alt.bin_id)
            self.w.router.plan(r.id, alt.access, t, "to_bin")
        else:
            bus.emit("E1", "requeue", f"Pick of {task.bin_id} rolled back ({why}); no other bin → T-{task.id} requeued", robot=r.id)
            await self._requeue(task)
            self._free(r, t)

    async def _finish(self, r: Robot, t: int) -> None:
        task = self.tasks[r.task_id]
        task.status = TaskStatus.DONE
        await self.w.repo.set_task(task.id, "DONE")
        r.picks += 1
        self.metrics.pick_s.append(round(time.time() - (task.assigned_at or time.time()), 2))
        await self._sync_order(task.order_id)
        self._go_home(r, t)

    def _free(self, r: Robot, t: int) -> None:
        """The robot is free for work (producer: wakes the consumer)."""
        r.mission, r.state, r.goal, r.task_id, r.urgent, r.pick_progress = "idle", RobotState.IDLE, None, None, False, 0.0
        if r.resume is None:
            r.task_started = None
        self.w.router.park(r.id, t)
        self.metrics.idle_signals += 1
        self._wake = True

    def _go_home(self, r: Robot, t: int) -> None:
        r.task_id, r.urgent, r.pick_progress, r.task_started = None, False, 0.0, None
        self.metrics.idle_signals += 1
        self._wake = True  # a robot driving home is free: the consumer may hand it a new task
        if r.battery < settings.low_battery or r.cell == r.home:
            self._free(r, t)
        else:
            self.w.router.plan(r.id, r.home, t, "to_home")
            r.state = RobotState.MOVING

    def _pack_cell(self, r: Robot) -> tuple[int, int]:
        taken = {o.goal for o in self.w.robots.values() if o is not r and o.mission == "to_pack"}
        cells = sorted(self.w.grid.pack_cells, key=lambda c: abs(c[0] - r.cell[0]) + abs(c[1] - r.cell[1]))
        return next((c for c in cells if c not in taken), cells[0])

    async def _charge(self, r: Robot) -> None:
        """FR6 / UC5: P() on the dock semaphore (waits, no spinning), then drive to the dock."""
        try:
            r.mission, r.state = "dock_queue", RobotState.WAITING
            if self.docks.count == 0:
                r.wait_reason = "waiting for a free dock (semaphore = 0)"
                bus.emit("E1", "dock_wait", f"{r.id} battery {r.battery:.0f}% · P(): count 0 → waits in the dock queue", robot=r.id)
            dock = await self.docks.acquire(r.id)
            r.dock_id, r.wait_reason = dock, None
            await self.w.repo.assign_dock(dock, r.id)
            bus.emit("E1", "dock_acquire", f"P(): {r.id} ({r.battery:.0f}%) gets {dock} · count {self.docks.count}/{len(self.docks.cells)}", robot=r.id)
            self.w.router.plan(r.id, self.docks.cells[dock], self.w.t, "to_dock")
        finally:
            self.charge_jobs.pop(r.id, None)

    # ---------- failures (FR8 / UC6) ----------

    async def on_robot_offline(self, r: Robot, t: int) -> None:
        if job := self.picks.pop(r.id, None):
            await job.txn.abort(f"{r.id} went offline")
        if (cj := self.charge_jobs.pop(r.id, None)) is not None:
            cj.cancel()
        if r.dock_id:
            self.docks.release(r.id)
            await self.w.repo.assign_dock(r.dock_id, None)
            r.dock_id = None
        if job := self.putaway_by_robot.pop(r.id, None):
            self.putaways.insert(0, job)  # the stock is still at INBOX (or on the dead robot): try again
        task = self.tasks.get(r.task_id) if r.task_id else None
        if task and task.status in (TaskStatus.ASSIGNED, TaskStatus.PICKING):
            await self._requeue(task)
            bus.emit("E1", "requeue", f"{r.id} OFFLINE → T-{task.id} (#{task.order_id}) requeued with its original key "
                     f"({task.key[0]:.0f}, {task.key[1]:.0f}, {task.key[2]})", robot=r.id, task=task.id)
            r.task_id = None
        r.mission, r.goal = "offline", None

    async def on_robot_online(self, r: Robot, t: int) -> None:
        self._free(r, t)
        await self._notify()

    async def _requeue(self, task: Task) -> None:
        task.status, task.robot_id = TaskStatus.QUEUED, None
        await self.w.repo.set_task(task.id, "QUEUED", clear_robot=True)
        self.queue.push(task.id, task.key)  # the ORIGINAL key: no loss of priority (FR8)
        self.metrics.requeued += 1
        await self._sync_order(task.order_id)
        self._push_queue()
        self._wake = True

    async def cancel(self, order_id: int) -> bool:
        order = self.orders.get(order_id)
        if order is None or any(self.tasks[t].status != TaskStatus.QUEUED for t in order.task_ids):
            return False
        for tid in order.task_ids:
            self.queue.remove(tid)
            self.tasks[tid].status = TaskStatus.CANCELLED
            await self.w.repo.set_task(tid, "CANCELLED")
        await self._set_order(order, OrderStatus.CANCELLED)
        self._push_queue()
        return True

    # ---------- order status (FR23) ----------

    async def _sync_order(self, order_id: int) -> None:
        order = self.orders[order_id]
        sts = [self.tasks[t].status for t in order.task_ids]
        rank = {TaskStatus.QUEUED: 0, TaskStatus.ASSIGNED: 1, TaskStatus.PICKING: 2, TaskStatus.PICKED: 3, TaskStatus.DONE: 4}
        if all(s == TaskStatus.DONE for s in sts):
            new = OrderStatus.SHIPPED
        elif all(rank.get(s, 0) >= 3 for s in sts):
            new = OrderStatus.PICKED
        elif any(rank.get(s, 0) >= 2 for s in sts):
            new = OrderStatus.PICKING
        elif any(rank.get(s, 0) >= 1 for s in sts):
            new = OrderStatus.ASSIGNED
        else:
            new = OrderStatus.QUEUED
        if new != order.status:
            await self._set_order(order, new)
        else:  # a task moved on (robot assigned, picking...) inside the same order status: show it too
            bus.push("order_status", order=self.order_public(order_id))

    async def _set_order(self, order: Order, status: OrderStatus) -> None:
        if not await self.w.repo.set_order_status(order.id, status):
            bus.emit("E3", "illegal", f"trg_status rejected #{order.id}: {order.status} → {status}")
            return
        order.status = status
        order.timeline.append({"t": self.w.t, "status": status, "at": time.time()})
        if status == OrderStatus.SHIPPED:
            self.metrics.shipped_at.append(time.time())
            bus.emit("E1", "shipped", f"#{order.id} SHIPPED · {time.monotonic() - order.created_at:.1f} s from intake", order=order.id)
        bus.push("order_status", order=self.order_public(order.id))

    # ---------- views ----------

    def order_public(self, order_id: int) -> dict:
        o = self.orders[order_id]
        return {"order_id": o.id, "customer_id": o.customer_id, "urgency": o.urgency, "status": o.status,
                "deadline": o.deadline.isoformat(), "timeline": o.timeline,
                "tasks": [{"task_id": t.id, "product": t.product_name, "qty": t.qty, "bin_id": t.bin_id, "zone": t.zone,
                           "status": t.status, "robot_id": t.robot_id} for t in (self.tasks[i] for i in o.task_ids)]}

    def _push_queue(self) -> None:
        bus.push("queue", queue=self.queue_public())

    def queue_public(self) -> list[dict]:
        out = []
        for e in self.queue.snapshot():
            t = self.tasks[e["task_id"]]
            out.append({**e, "order_id": t.order_id, "urgency": t.urgency, "product": t.product_name, "bin_id": t.bin_id,
                        "zone": t.zone, "waiting_s": round(time.monotonic() - t.created_at, 1), "deferred": t.retry_after_tick > self.w.t})
        return out

    def to_public(self) -> dict:
        robots = self.w.robots.values()
        return {"queue": self.queue_public(), "docks": self.docks.to_public(), "metrics": self.metrics.to_public(robots),
                "putaways": [p.__dict__ for p in self.putaways],
                "last_decision": self.last_decision, "orders": [self.order_public(i) for i in sorted(self.orders, reverse=True)[:50]]}
