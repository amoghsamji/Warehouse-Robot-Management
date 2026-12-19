from __future__ import annotations

import time
from collections import deque
from dataclasses import asdict, dataclass, field
from typing import TYPE_CHECKING, Any

from app.core.events import bus

if TYPE_CHECKING:
    from app.core.simulation import Simulation


def summary(xs, digits: int = 2) -> dict[str, Any]:
    v = list(xs)
    if not v:
        return {"n": 0, "avg": None, "p50": None, "p95": None, "max": None, "last": None, "recent": []}
    s = sorted(v)
    pick = lambda q: s[min(len(s) - 1, int(round(q * (len(s) - 1))))]  # noqa: E731
    r = lambda x: round(x, digits)  # noqa: E731
    return {"n": len(v), "avg": r(sum(v) / len(v)), "p50": r(pick(0.5)), "p95": r(pick(0.95)), "max": r(s[-1]),
            "last": r(v[-1]), "recent": [r(x) for x in v[-40:]]}


@dataclass
class Incident:
    robot: str
    cause: str
    t_fail: int
    failed_at: float
    cell: list[int]
    mission: str
    task_id: int | None = None
    order_id: int | None = None
    dock: str | None = None
    detected_at: float | None = None
    t_detected: int | None = None
    detect_s: float | None = None
    rerouted: list[str] = field(default_factory=list)
    pick_rolled_back: bool = False
    requeued: bool = False
    reassigned_to: str | None = None
    reassign_s: float | None = None
    back_online_s: float | None = None

    def to_public(self) -> dict:
        return asdict(self)


class Analysis:
    def __init__(self, sim: Simulation) -> None:
        self.sim = sim
        self.reset()
        bus.subscribe(self._on)

    def reset(self) -> None:
        self.tcp_rtt_ms: deque[float] = deque(maxlen=300)
        self.tick_ms: deque[float] = deque(maxlen=300)
        self.plan_ms: deque[float] = deque(maxlen=300)
        self.late_ticks = 0
        self.counts: dict[str, int] = {}
        self.incidents: list[Incident] = []
        self._killed: dict[str, tuple[float, int]] = {}

    def record_tick(self, rtt_ms: float, total_ms: float, late: int) -> None:
        self.tcp_rtt_ms.append(rtt_ms)
        self.tick_ms.append(total_ms)
        self.late_ticks += bool(late)

    def _count(self, kind: str) -> None:
        self.counts[kind] = self.counts.get(kind, 0) + 1

    def _open(self, rid: str) -> Incident | None:
        return next((i for i in self.incidents if i.robot == rid and i.back_online_s is None), None)

    def _on(self, m: dict) -> None:
        try:
            self._handle(m)
        except Exception:
            pass

    def _handle(self, m: dict) -> None:
        kind, data = m.get("kind"), m.get("data") or {}
        if m.get("type") == "path":
            ms = (m.get("plan") or {}).get("compute_ms")
            if ms is not None:
                self.plan_ms.append(float(ms))
            return
        if m.get("type") == "txn_step":
            if m.get("step") == "ROLLBACK":
                self._count("rollback")
                inc = self._open(m.get("robot"))
                if inc and "offline" in (m.get("sql") or ""):
                    inc.pick_rolled_back = True
            return
        if m.get("type") != "event":
            return
        rid, at = data.get("robot"), m.get("at") or time.time()
        if kind in ("conflict", "deadlock", "interlock", "wait_in_place", "unreachable", "rejected", "bad_line",
                    "offline", "requeue", "replan"):
            self._count(kind)
        if kind == "kill" and rid:
            self._killed[rid] = (at, m.get("t", 0))
        elif kind == "offline" and rid:
            self._on_offline(rid, at, m.get("t", 0))
        elif kind == "replan":
            why = data.get("why") or ""
            for inc in self.incidents:
                if inc.back_online_s is None and why.startswith(f"{inc.robot} went offline") and rid not in inc.rerouted:
                    inc.rerouted.append(rid)
        elif kind == "requeue" and rid:
            inc = self._open(rid)
            if inc:
                inc.requeued = True
                inc.task_id = data.get("task", inc.task_id)
        elif kind == "match":
            self._on_match(rid, at)
        elif kind in ("hello", "online") and rid:
            inc = self._open(rid)
            if inc and inc.detected_at is not None:
                inc.back_online_s = round(at - inc.detected_at, 2)

    def _on_offline(self, rid: str, at: float, t: int) -> None:
        r = self.sim.robots.get(rid)
        if r is None:
            return
        killed = self._killed.pop(rid, None)
        age = self.sim.hb.age(rid) or 0.0
        failed_at = killed[0] if killed is not None else at - age
        task = self.sim.dispatcher.tasks.get(r.task_id) if r.task_id else None
        self.incidents.insert(0, Incident(
            robot=rid, cause="process killed (failure demo)" if killed is not None else "heartbeats stopped",
            t_fail=killed[1] if killed is not None else t, failed_at=failed_at, cell=list(r.cell), mission=r.mission,
            task_id=task.id if task else None, order_id=task.order_id if task else None, dock=r.dock_id,
            detected_at=at, t_detected=t, detect_s=round(at - failed_at, 2)))
        del self.incidents[20:]

    def _on_match(self, rid: str | None, at: float) -> None:
        tasks = self.sim.dispatcher.tasks
        for inc in self.incidents:
            if inc.requeued and inc.reassigned_to is None and inc.task_id is not None:
                task = tasks.get(inc.task_id)
                if task is not None and task.robot_id:
                    inc.reassigned_to = task.robot_id
                    inc.reassign_s = round(at - (inc.detected_at or at), 2)

    def to_public(self) -> dict:
        sim = self.sim
        m = sim.dispatcher.metrics
        e2 = sim.router.checker
        detect = [i.detect_s for i in reversed(self.incidents) if i.detect_s is not None]
        reassign = [i.reassign_s for i in reversed(self.incidents) if i.reassign_s is not None]
        c = self.counts
        return {
            "t": sim.t,
            "response": {
                "order_to_assign_s": summary(m.assign_s),
                "pick_to_ship_s": summary(m.pick_s),
                "path_plan_ms": summary(self.plan_ms, 3),
                "tcp_round_trip_ms": summary(self.tcp_rtt_ms),
                "tick_processing_ms": summary(self.tick_ms),
                "failure_detection_s": summary(detect),
                "failure_reassign_s": summary(reassign),
                "tick_interval_ms": round(sim.clock.interval_s * 1000),
                "heartbeat_timeout_s": round(sim.hb.timeout_s, 2),
                "late_ticks": self.late_ticks,
            },
            "errors": {
                "robot_offline": c.get("offline", 0),
                "tasks_requeued": m.requeued,
                "collisions": e2.collisions, "vertex": e2.vertex, "edge": e2.edge,
                "deadlocks": sim.router.stats["deadlocks"],
                "pick_rollbacks": c.get("rollback", 0),
                "interlock_holds": c.get("interlock", 0),
                "blocked_waits": c.get("wait_in_place", 0),
                "replans": sim.router.stats["replans"],
                "unreachable": c.get("unreachable", 0),
                "orders_rejected": m.rejected,
                "bad_tcp_lines": sim.fleet.bad_lines,
                "late_ticks": self.late_ticks,
            },
            "incidents": [i.to_public() for i in self.incidents],
            "strategy": sim.router.strategy,
            "robots": [{"id": r.id, "online": r.online, "mission": r.mission} for r in sim.robots.values()],
        }
