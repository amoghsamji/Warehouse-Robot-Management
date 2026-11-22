"""Engine: E2 · Owner: Amogh Samji · Implements: FR15, UC9, UC11
What to do when a robot cannot follow its plan.

  * blocked, off-plan (reported cell != planned[t]) or a deadlock victim:
    replan from its CURRENT (cell, t) with Cooperative A*;
  * if no conflict-free path exists right now: WAIT in place (its own cell stays
    booked) and retry on the next tick (UC11). The robot records who it waits for,
    which is the edge deadlock.py looks at.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from app.core.events import bus
from app.core.models import Robot, RobotState
from app.engines.e2_path_planning.planner import PlanResult

if TYPE_CHECKING:
    from app.engines.e2_path_planning.fleet_router import FleetRouter


def replan(router: FleetRouter, robot: Robot, t: int, why: str) -> PlanResult | None:
    """FR15: plan again from where the robot really is, towards the goal it already had."""
    if robot.goal is None:
        return None
    router.stats["replans"] += 1
    bus.emit("E2", "replan", f"{robot.id} replans from {robot.cell} ({why})", robot=robot.id, why=why)
    return router.plan(robot.id, robot.goal, t, robot.mission)


def wait_in_place(router: FleetRouter, robot: Robot, t: int, result: PlanResult) -> None:
    """UC11: no path now -> book own cell for t+1, remember who blocks us, retry next tick."""
    router.table.release(robot.id)
    router.table.park(robot.id, robot.cell, t)
    robot.path = [(t, robot.cell)]
    robot.state = RobotState.WAITING
    robot.waiting_for = result.blocked_by
    robot.wait_reason = result.unreachable
    router.retry.add(robot.id)
    router.send_path(robot.id, [(t + 1, robot.cell)], None)
    if robot.id not in router.announced_waits:
        router.announced_waits.add(robot.id)
        who = f" · waits for {result.blocked_by}" if result.blocked_by else ""
        bus.emit("E2", "wait_in_place", f"{robot.id}: {result.unreachable}{who} → WAIT in place, retry next tick",
                 robot=robot.id, blocked_by=result.blocked_by)
