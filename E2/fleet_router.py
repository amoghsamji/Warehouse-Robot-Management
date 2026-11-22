"""Engine: E2 · Owner: Amogh Samji · Implements: FR12-FR16, NFR6, NFR7, UC7, UC9-UC11
FleetRouter: the single entry point E1 calls to move robots. It owns the
reservation table, the active planning strategy, the collision checker and the
deadlock detector, and it publishes every path and booking change to E4 (FR16).

Per tick the simulation calls, in order:
  after_moves(t)  robots have reported tick t: release old bookings, verify
                  positions, replan off-plan robots, retry waiting robots,
                  detect and break deadlocks;
  pre_tick(t)     safety interlock before the move into t+1.
"""

from __future__ import annotations

from collections import deque
from collections.abc import Callable

from app.core.events import bus
from app.core.models import Robot, RobotState
from app.engines.e2_path_planning.astar import search
from app.engines.e2_path_planning.collision_checker import CollisionChecker
from app.engines.e2_path_planning.deadlock import choose_victim, find_cycle
from app.engines.e2_path_planning.grid import Grid
from app.engines.e2_path_planning.planner import PLANNERS, PathPlanner, PlanResult
from app.engines.e2_path_planning.replanner import replan, wait_in_place
from app.engines.e2_path_planning.reservations import ReservationTable

Cell = tuple[int, int]
SendPath = Callable[[str, list[tuple[int, Cell]], str | None], None]
STATIONARY_MISSIONS = {"idle", "picking", "charging"}


class FleetRouter:
    def __init__(self, grid: Grid, robots: dict[str, Robot], strategy: str = "cooperative_astar",
                 park_horizon: int = 50, send_path: SendPath | None = None) -> None:
        self.grid = grid
        self.robots = robots
        self.table = ReservationTable(park_horizon)
        self.planner: PathPlanner = PLANNERS[strategy]()
        self.checker = CollisionChecker()
        self.retry: set[str] = set()
        self.announced_waits: set[str] = set()
        self.send_path: SendPath = send_path or (lambda rid, path, task: None)
        self.stats = {"plans": 0, "replans": 0, "wait_steps": 0, "deadlocks": 0, "expanded": 0, "compute_ms": 0.0}
        self.deadlock_log: list[dict] = []

    @property
    def strategy(self) -> str:
        return self.planner.name

    @staticmethod
    def priority(r: Robot) -> tuple:
        """Urgent (same-day) robots plan first; then the oldest task (CA* is order-sensitive)."""
        return (0 if r.urgent else 1, r.task_started or 0.0, r.id)

    # ---------- planning (called by E1) ----------

    def plan(self, robot_id: str, goal: Cell, t: int, mission: str) -> PlanResult:
        """UC7: plan(robot, goal, t0) -> timed path, or WAIT in place if none exists now."""
        r = self.robots[robot_id]
        r.goal, r.mission = goal, mission
        self.table.release(robot_id)
        res = self.planner.plan(self.grid, self.table, robot_id, r.cell, goal, t)
        self.stats["plans"] += 1
        self.stats["expanded"] += res.expanded
        self.stats["compute_ms"] += res.compute_ms
        if res.path is None:
            wait_in_place(self, r, t, res)
        else:
            self._apply(r, res, t)
        r.last_plan = res.to_public()
        bus.push("path", robot=robot_id, mission=mission, goal=list(goal), plan=r.last_plan)
        return res

    def _apply(self, r: Robot, res: PlanResult, t: int) -> None:
        if self.planner.uses_reservations:
            self.table.reserve(r.id, res.path)
        r.path = res.path
        r.waiting_for = r.wait_reason = None
        self.retry.discard(r.id)
        self.announced_waits.discard(r.id)
        if len(res.path) > 1:
            r.state = RobotState.MOVING
        self.send_path(r.id, [p for p in res.path if p[0] > t], f"{r.id}:{r.mission}")
        why = ""
        if res.waits:
            w = res.wait_reasons[0]
            why = f" · WAIT ×{res.waits}" + (f": ({w['cell'][0]},{w['cell'][1]}) at t{w['t']} held by {w['held_by']}" if w["held_by"] else "")
        bus.emit("E2", "route", f"{r.id} → {r.goal} · {res.cost} steps · {res.expanded} expanded · "
                 f"{res.compute_ms:.2f} ms · {self.strategy}{why}", robot=r.id, waits=res.waits)

    def park(self, robot_id: str, t: int) -> None:
        """The robot stops here (idle, picking, charging): book its cell from t on."""
        r = self.robots[robot_id]
        self.table.release(robot_id)
        r.path = [(t, r.cell)]
        if self.planner.uses_reservations:
            self.table.park(robot_id, r.cell, t)
        self.retry.discard(robot_id)

    def stopped(self, robot_id: str, t: int, why: str) -> None:
        """A robot froze unexpectedly (paused / offline): park it and replan anyone routed through its cell."""
        r = self.robots[robot_id]
        self.park(robot_id, t)
        affected = [o for o in self.robots.values()
                    if o.id != robot_id and o.online and not o.paused and any(c == r.cell and tt > t for tt, c in o.path)]
        for o in sorted(affected, key=self.priority):
            replan(self, o, t, f"{robot_id} {why} at {r.cell}")

    def arrived(self, r: Robot, t: int) -> bool:
        return r.goal is not None and r.cell == r.goal and (not r.path or t >= r.path[-1][0]) and r.id not in self.retry

    def forget(self, robot_id: str) -> None:
        self.table.release(robot_id)
        self.retry.discard(robot_id)
        self.checker.prev.pop(robot_id, None)

    # ---------- per-tick pipeline ----------

    def after_moves(self, t: int) -> None:
        self.table.release_until(t)  # FR16: bookings in the past are freed as robots advance
        for c in self.checker.record(t, {r.id: r.cell for r in self.robots.values()}):
            bus.emit("E2", "conflict", f"⚠ {c.kind} conflict {c.robots[0]} × {c.robots[1]} at {c.cells[0]} (t{t}) · "
                     f"{self.strategy} ignores other robots", conflict=c.to_public())
            bus.push("conflict", conflict=c.to_public())
        for r in sorted(self.robots.values(), key=self.priority):
            if r.paused or not r.online or r.goal is None or r.mission in STATIONARY_MISSIONS:
                continue
            if r.id in self.retry:
                continue
            planned = r.planned_cell(t)
            if r.cell != planned:  # FR15 / UC9: reported position differs from the plan
                replan(self, r, t, f"off-plan: at {r.cell}, plan said {planned}")
                continue
            if r.mission == "yield" and self.arrived(r, t):
                self._resume_after_yield(r, t)
                continue
            if r.path and t < r.path[-1][0]:
                waiting = r.planned_cell(t + 1) == r.cell
                r.state = RobotState.WAITING if waiting else RobotState.MOVING
                r.wait_reason = self._wait_reason(r, t + 1) if waiting else None
                self.stats["wait_steps"] += waiting
        for rid in sorted(self.retry, key=lambda i: self.priority(self.robots[i])):  # UC11 retries
            r = self.robots[rid]
            if r.online and not r.paused and r.goal is not None:
                self.plan(rid, r.goal, t, r.mission)
        cycle = find_cycle({r.id: r.waiting_for for r in self.robots.values()
                            if r.id in self.retry and r.waiting_for in self.robots})
        if cycle:
            self._break_deadlock(cycle, t)

    def _wait_reason(self, r: Robot, t: int) -> str | None:
        for w in (r.last_plan or {}).get("wait_reasons", []):
            if w["t"] == t and w["held_by"]:
                return f"({w['cell'][0]},{w['cell'][1]}) at t{t} held by {w['held_by']}"
        return "waiting for a booked cell to clear"

    def pre_tick(self, t: int) -> None:
        """Safety interlock: never drive into a cell held by a robot that is not moving out."""
        if not self.planner.uses_reservations:
            return
        by_cell = {r.cell: r for r in self.robots.values()}
        for r in self.robots.values():
            nxt = r.planned_cell(t + 1)
            other = by_cell.get(nxt)
            if nxt == r.cell or other is None or other is r:
                continue
            if other.paused or not other.online or other.planned_cell(t + 1) in (nxt, r.cell):
                bus.emit("E2", "interlock", f"{r.id} held: {nxt} still occupied by {other.id}", robot=r.id)
                res = PlanResult(r.id, self.strategy, None, unreachable=f"{nxt} still occupied by {other.id}", blocked_by=other.id)
                wait_in_place(self, r, t, res)

    # ---------- FR14: deadlock -> wait-die ----------

    def _break_deadlock(self, cycle: list[str], t: int) -> None:
        stamps = {rid: self.robots[rid].task_started for rid in cycle}
        victim_id = choose_victim(cycle, stamps)
        victim = self.robots[victim_id]
        self.stats["deadlocks"] += 1
        record = {"t": t, "cycle": cycle, "victim": victim_id, "task_started": stamps, "rule": "wait-die"}
        self.deadlock_log.insert(0, record)
        loop = " → ".join([*cycle, cycle[0]])
        bus.emit("E2", "deadlock", f"Deadlock {loop} · wait-die: {victim_id} is the youngest → yields and replans",
                 **record)
        bus.push("deadlock", deadlock=record)
        blocked = next(rid for rid in cycle if self.robots[rid].waiting_for == victim_id)
        retreat = self._retreat_cell(victim, self.robots[blocked])
        if victim.mission != "yield":
            victim.resume = (victim.goal, victim.mission)
        if retreat is None:
            return
        self.plan(victim_id, retreat, t, "yield")
        for rid in sorted((r for r in cycle if r != victim_id), key=lambda i: self.priority(self.robots[i])):
            o = self.robots[rid]
            if o.goal is not None:
                self.plan(rid, o.goal, t, o.mission)

    def _retreat_cell(self, victim: Robot, older: Robot) -> Cell | None:
        """Nearest free cell off the older robot's route: where the victim steps aside to."""
        others = {c for c, r in self.table.parked_by_others(older.id).items() if r != victim.id}
        route = search(self.grid, older.cell, older.goal or older.cell, blocked=others).path or []
        avoid = set(route) | {r.cell for r in self.robots.values() if r is not victim}
        parked = set(self.table.parked_by_others(victim.id))
        seen, q = {victim.cell}, deque([victim.cell])
        while q:
            cell = q.popleft()
            if cell not in avoid and cell != victim.cell:
                return cell
            for n in self.grid.neighbours(cell):
                if n not in seen and n not in parked:
                    seen.add(n)
                    q.append(n)
        return None

    def _resume_after_yield(self, r: Robot, t: int) -> None:
        goal, mission = r.resume or (None, "idle")
        r.resume = None
        if goal is not None:
            bus.emit("E2", "resume", f"{r.id} stepped aside; resumes its task (original timestamp kept)", robot=r.id)
            self.plan(r.id, goal, t, mission)

    # ---------- NFR10: runtime strategy switch ----------

    def set_strategy(self, name: str, t: int) -> None:
        self.planner = PLANNERS[name]()
        self.table.clear()
        self.retry.clear()
        bus.emit("E2", "strategy", f"Planner switched to {name}", strategy=name)
        moving = [r for r in self.robots.values() if r.goal is not None and r.online and not r.paused
                  and r.mission not in STATIONARY_MISSIONS and not self.arrived(r, t)]
        if self.planner.uses_reservations:
            for r in self.robots.values():  # everyone holds their cell until it is their turn to plan
                self.table.park(r.id, r.cell, t)
        for r in sorted(moving, key=self.priority):
            self.plan(r.id, r.goal, t, r.mission)

    def to_public(self) -> dict:
        return {
            "strategy": self.strategy, "stats": self.stats, "collisions": self.checker.collisions,
            "vertex_conflicts": self.checker.vertex, "edge_conflicts": self.checker.edge,
            "recent_conflicts": [c.to_public() for c in self.checker.recent[:10]], "deadlocks": self.deadlock_log[:10],
        }
