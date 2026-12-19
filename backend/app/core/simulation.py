"""The simulation: wires E1-E4 together and runs one tick through every engine.

One tick t:
  1. E4  sends {"type":"tick","t":t} to every robot process and collects telemetry;
  2. E2  after_moves(t): frees past bookings, verifies positions (collision checker),
         replans off-plan robots, retries waiting robots, breaks deadlocks;
  3. E1  on_tick(t): arrivals -> E3 pick transactions, pack, charge, aging, wake-ups;
  4. E2  pre_tick(t): safety interlock for the move into t+1;
  5. E4  pushes the new state to every browser over the WebSocket.
"""

from __future__ import annotations

import asyncio
import random
import time
from collections.abc import Awaitable, Callable

from app.core.analysis import Analysis
from app.core.clock import SimClock
from app.core.config import settings
from app.core.events import bus
from app.core.models import Robot, RobotState
from app.engines.e1_dispatch.dispatcher import Dispatcher
from app.engines.e2_path_planning.fleet_router import FleetRouter
from app.engines.e2_path_planning.grid import Grid
from app.engines.e3_inventory.db import Database, db
from app.engines.e3_inventory.listener import DbListener
from app.engines.e3_inventory.repository import Repository
from app.engines.e4_comms.robots.supervisor import Supervisor
from app.engines.e4_comms.tcp.fleet_server import FleetServer
from app.engines.e4_comms.tcp.heartbeat import HeartbeatMonitor

MAX_ROBOTS = 8


class Simulation:
    def __init__(self, database: Database | None = None, tcp_port: int | None = None, tick_ms: int | None = None) -> None:
        self.db = database or db
        self.repo = Repository(self.db)
        self.listener = DbListener(self.db)
        port = tcp_port or settings.tcp_port
        self.fleet = FleetServer(settings.tcp_host, port)
        self.hb = HeartbeatMonitor(settings.heartbeat_interval_s, settings.heartbeat_misses, self._on_offline, self._on_online)
        self.supervisor = Supervisor(settings.tcp_host, port)
        self.clock = SimClock(tick_ms or settings.tick_ms, self.on_tick)
        self.robots: dict[str, Robot] = {}
        self.grid = Grid.load(settings.layout)
        self.router = FleetRouter(self.grid, self.robots, settings.planner, settings.park_horizon, self._send_path)
        self.dispatcher = Dispatcher(self)
        self.scenario: dict | None = None
        self.scheduled: list[tuple[int, Callable[[], Awaitable[None]]]] = []  # scenario actions at given ticks
        self._offline_since: dict[str, float] = {}
        self.started_at = time.time()
        self.analysis = Analysis(self)

    @property
    def t(self) -> int:
        return self.clock.t

    # ---------- start / stop / reset ----------

    async def start(self) -> None:
        await self.db.rebuild(self.grid, settings.seed)
        await self.db.open()
        self.listener.start()
        self.fleet.on("hello", self._on_hello)
        self.fleet.on("telemetry", self._on_telemetry)
        self.fleet.on("heartbeat", lambda m: self.hb.beat(m["id"]))
        self.fleet.on("task_done", lambda m: bus.emit("E4", "task_done", f"{m['id']} reports task_done ({m.get('task')}) at t{m.get('t')}", robot=m["id"]))
        await self.fleet.start()
        self.hb.start()
        await self.spawn_fleet(settings.robot_count)
        self.dispatcher.start()
        self.clock.start_loop()
        self.clock.play()

    async def stop(self) -> None:
        await self.clock.stop_loop()
        await self.dispatcher.stop()
        await self.supervisor.kill_all()
        await self.hb.stop()
        await self.fleet.stop()
        await self.listener.stop()
        await self.db.close()

    async def reset(self, layout: str | None = None, robots: int | None = None, seed: int | None = None,
                    strategy: str | None = None, batteries: dict[str, float] | None = None,
                    positions: dict[str, tuple[int, int]] | None = None, play: bool = True) -> None:
        """Deterministic reset (scenarios): same layout + seed => the same warehouse."""
        self.clock.pause()
        await self.clock.stop_loop()
        await self.dispatcher.stop()
        await self.supervisor.kill_all()
        self.scheduled.clear()
        await asyncio.sleep(0.2)
        for rid in list(self.robots):
            self.hb.forget(rid)
        self.robots.clear()
        self.grid = Grid.load(layout or settings.layout)
        # A reset restores the configured planner (Cooperative A*): a plain-A* demo never leaks into the next scenario.
        self.router = FleetRouter(self.grid, self.robots, strategy or settings.planner, settings.park_horizon, self._send_path)
        self.clock.reset()
        bus.tick = 0
        bus.clear()
        self.analysis.reset()
        await self.db.close()
        await self.db.rebuild(self.grid, seed if seed is not None else settings.seed)
        await self.db.open()
        self.dispatcher = Dispatcher(self)
        await self.spawn_fleet(robots or settings.robot_count, batteries or {}, positions or {}, seed)
        self.dispatcher.start()
        self.clock.start_loop()
        bus.push("snapshot", state=self.snapshot())
        if play:
            self.clock.play()

    # ---------- fleet (E4) ----------

    async def spawn_fleet(self, n: int, batteries: dict[str, float] | None = None,
                          positions: dict[str, tuple[int, int]] | None = None, seed: int | None = None) -> None:
        rng = random.Random(seed if seed is not None else settings.seed)
        homes = self.grid.home_cells(MAX_ROBOTS)
        for i in range(n):
            rid = f"R{i + 1}"
            battery = (batteries or {}).get(rid, float(rng.randint(60, 100)))
            await self.spawn_robot(rid, homes[i], battery, (positions or {}).get(rid))
        await self._wait_connected([f"R{i + 1}" for i in range(n)])

    async def spawn_robot(self, rid: str, home: tuple[int, int], battery: float, cell: tuple[int, int] | None = None) -> None:
        start = cell or home
        self.robots[rid] = Robot(rid, start, home, battery)
        self.router.park(rid, self.t)
        await self.repo.upsert_robot(rid, "OFFLINE", battery, start)
        pid = self.supervisor.spawn(rid, start, battery)
        bus.emit("E4", "spawn", f"{rid} started as {'process pid ' + str(pid) if pid else 'asyncio task'} at {start}", robot=rid)

    async def _wait_connected(self, ids: list[str], timeout: float = 10.0) -> None:
        end = time.monotonic() + timeout
        while time.monotonic() < end and not all(self.robots[r].online for r in ids if r in self.robots):
            await asyncio.sleep(0.05)

    async def set_fleet_size(self, n: int) -> list[str]:
        """Grow by spawning processes; shrink by retiring the highest-numbered idle robots."""
        n = max(3, min(MAX_ROBOTS, n))
        homes = self.grid.home_cells(MAX_ROBOTS)
        changed = []
        for i in range(len(self.robots), n):
            rid = f"R{i + 1}"
            if rid not in self.robots:
                await self.spawn_robot(rid, homes[i], 90.0)
                changed.append(rid)
        await self._wait_connected(changed)
        for rid in sorted(self.robots, key=lambda x: int(x[1:]), reverse=True):
            if len(self.robots) <= n:
                break
            r = self.robots[rid]
            if r.mission in ("idle", "to_home", "offline"):
                self.supervisor.kill(rid)
                self.hb.forget(rid)
                self.router.forget(rid)
                del self.robots[rid]
                await self.repo.upsert_robot(rid, "OFFLINE", r.battery, r.cell)
                bus.emit("E4", "retire", f"{rid} retired (fleet size {n})", robot=rid)
                changed.append(rid)
        bus.push("snapshot", state=self.snapshot())
        return changed

    def send(self, rid: str, msg: dict) -> bool:
        return self.fleet.send(rid, msg)

    def _send_path(self, rid: str, path: list, task: str | None) -> None:
        self.fleet.send(rid, {"type": "assign_path", "path": [[t, c[0], c[1]] for t, c in path], "task": task})

    async def _on_hello(self, msg: dict) -> None:
        r = self.robots.get(msg["id"])
        if r is None:
            return
        r.cell, r.battery = tuple(msg["cell"]), float(msg["battery"])
        was_offline = r.state == RobotState.OFFLINE
        r.online = True
        await self.hb.beat(r.id)
        if r.state == RobotState.OFFLINE or was_offline:
            r.state = RobotState.IDLE
        bus.emit("E4", "hello", f"{r.id} connected over TCP :{self.fleet.port}", robot=r.id)
        self.router.park(r.id, self.t)

    def _on_telemetry(self, msg: dict) -> None:
        r = self.robots.get(msg["id"])
        if r and r.online:
            r.cell, r.battery = tuple(msg["cell"]), float(msg["battery"])

    async def _on_offline(self, rid: str) -> None:
        r = self.robots.get(rid)
        if r is None:
            return
        age = self.hb.age(rid) or 0
        r.online, r.state = False, RobotState.OFFLINE
        bus.emit("E4", "offline", f"{rid} missed {settings.heartbeat_misses} heartbeats ({age:.1f} s) → OFFLINE", robot=rid)
        bus.push("alert", alert={"kind": "offline", "robot": rid})
        self.router.stopped(rid, self.t, "went offline")
        await self.dispatcher.on_robot_offline(r, self.t)

    async def _on_online(self, rid: str) -> None:
        r = self.robots.get(rid)
        if r and not r.online:
            r.online = True
            bus.emit("E4", "online", f"{rid} heartbeats resumed → back ONLINE", robot=rid)
            await self.dispatcher.on_robot_online(r, self.t)

    # ---------- operator actions ----------

    def pause_robot(self, rid: str, on: bool) -> None:
        r = self.robots[rid]
        r.paused = on
        self.send(rid, {"type": "pause", "on": on})
        if on:
            r.state, r.wait_reason = RobotState.WAITING, "paused by operator"
            self.router.stopped(rid, self.t, "paused")
            bus.emit("E4", "pause", f"{rid} paused (demo): it holds its cell, others replan around it", robot=rid)
        else:
            r.wait_reason = None
            bus.emit("E4", "resume", f"{rid} resumed", robot=rid)
            if r.goal is not None and r.mission not in ("idle", "picking", "charging"):
                self.router.plan(rid, r.goal, self.t, r.mission)
            elif r.mission == "idle":
                r.state = RobotState.IDLE
            asyncio.get_running_loop().create_task(self.dispatcher._notify())  # producer: a robot became free

    def at(self, t: int, fn: Callable[[], Awaitable[None]]) -> None:
        """Schedule a scenario action for tick t."""
        self.scheduled.append((t, fn))

    def drive(self, rid: str, goal: tuple[int, int], urgent: bool = False) -> None:
        """Scenario helper: send a robot to a cell with no order attached (crossing, head-on, deadlock demos)."""
        r = self.robots[rid]
        r.urgent, r.task_started = urgent, time.time()
        self.router.plan(rid, goal, self.t, "demo")

    def kill_robot(self, rid: str) -> bool:
        self._offline_since[rid] = time.monotonic()
        ok = self.supervisor.kill(rid)
        bus.emit("E4", "kill", f"{rid} process killed (failure demo): heartbeats stop", robot=rid)
        return ok

    async def reconnect_robot(self, rid: str) -> None:
        r = self.robots[rid]
        if not self.supervisor.alive(rid):
            self.supervisor.spawn(rid, r.cell, r.battery)

    # ---------- the tick ----------

    async def on_tick(self, t: int) -> None:
        bus.tick = t
        started = time.perf_counter()
        online = [r.id for r in self.robots.values() if r.online]
        late = await self.fleet.tick(t, online, timeout=min(0.4, self.clock.interval_s * 0.8))
        rtt_ms = (time.perf_counter() - started) * 1000
        self.router.after_moves(t)
        due = [fn for at, fn in self.scheduled if at <= t]
        self.scheduled = [(at, fn) for at, fn in self.scheduled if at > t]
        for fn in due:
            await fn()
        await self.dispatcher.on_tick(t)
        self.router.pre_tick(t)
        await self.repo.sync_robots([(r.id, r.state.value, r.battery, r.cell) for r in self.robots.values()])
        bus.push("tick", robots=[r.to_public(self.hb.age(r.id)) for r in self.robots.values()],
                 reservations=self.router.table.flush_diff(), e2=self.router.to_public(), docks=self.dispatcher.docks.to_public(),
                 fleet=self.fleet.stats(), running=self.clock.running, speed=self.clock.speed)
        self.analysis.record_tick(rtt_ms, (time.perf_counter() - started) * 1000, len(late))

    def snapshot(self) -> dict:
        return {
            "t": self.t, "running": self.clock.running, "speed": self.clock.speed, "tick_ms": self.clock.tick_ms,
            "grid": self.grid.to_public(), "robots": [r.to_public(self.hb.age(r.id)) for r in self.robots.values()],
            "e1": self.dispatcher.to_public(), "e2": self.router.to_public(),
            "reservations": self.router.table.window(self.t, self.t + 30), "events": bus.recent(150),
            "scenario": self.scenario, "settings": {"robot_mode": self.supervisor.mode, "tcp_port": self.fleet.port,
                                                    "layout": self.grid.name, "aging_scale": settings.aging_minutes_per_second,
                                                    "low_battery": settings.low_battery, "pick_ticks": settings.pick_ticks},
        }
