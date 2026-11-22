"""Engine: E2 · Owner: Amogh Samji · Implements: NFR10 (Strategy), FR11, FR12
Design decision 10: the Strategy pattern. FleetRouter talks to a PathPlanner and
never knows which algorithm is behind it, so an admin can switch A* <-> Cooperative
A* at runtime (and the Lab can add Dijkstra) without touching any caller.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field

from app.engines.e2_path_planning import cooperative_astar
from app.engines.e2_path_planning.astar import SearchResult, search
from app.engines.e2_path_planning.baselines import dijkstra
from app.engines.e2_path_planning.grid import Grid
from app.engines.e2_path_planning.reservations import ReservationTable

Cell = tuple[int, int]


@dataclass
class PlanResult:
    """The structured answer E2 gives E1 and the UI (why a robot waits is part of it)."""

    robot_id: str
    strategy: str
    path: list[tuple[int, Cell]] | None
    expanded: int = 0
    compute_ms: float = 0.0
    waits: int = 0
    wait_reasons: list[dict] = field(default_factory=list)
    unreachable: str | None = None
    blocked_by: str | None = None

    @property
    def cost(self) -> int:
        return len(self.path) - 1 if self.path else -1

    def to_public(self) -> dict:
        return {
            "robot_id": self.robot_id, "strategy": self.strategy, "cost": self.cost, "expanded": self.expanded,
            "compute_ms": round(self.compute_ms, 3), "waits": self.waits, "wait_reasons": self.wait_reasons,
            "unreachable": self.unreachable, "blocked_by": self.blocked_by,
            "path": [[t, c[0], c[1]] for t, c in self.path] if self.path else None,
        }


class PathPlanner(ABC):
    name: str
    uses_reservations: bool

    @abstractmethod
    def plan(self, grid: Grid, table: ReservationTable, robot: str, start: Cell, goal: Cell, t0: int) -> PlanResult: ...


def _timed(path: list[Cell], t0: int) -> list[tuple[int, Cell]]:
    return [(t0 + i, c) for i, c in enumerate(path)]


def _static(name: str, res: SearchResult, robot: str, t0: int) -> PlanResult:
    if res.path is None:
        return PlanResult(robot, name, None, res.expanded, res.compute_ms, unreachable="no route: goal is walled in")
    return PlanResult(robot, name, _timed(res.path, t0), res.expanded, res.compute_ms)


class AStarPlanner(PathPlanner):
    """Plain single-robot A*: ignores every other robot. Shown to make CA*'s value visible."""

    name, uses_reservations = "astar", False

    def plan(self, grid, table, robot, start, goal, t0):
        return _static(self.name, search(grid, start, goal), robot, t0)


class DijkstraPlanner(PathPlanner):
    """Baseline (A* with h = 0); also ignores other robots."""

    name, uses_reservations = "dijkstra", False

    def plan(self, grid, table, robot, start, goal, t0):
        return _static(self.name, dijkstra(grid, start, goal), robot, t0)


class CooperativeAStarPlanner(PathPlanner):
    """Space-time A* against the shared reservation table (the production choice)."""

    name, uses_reservations = "cooperative_astar", True

    def plan(self, grid, table, robot, start, goal, t0):
        # Fast static checks first: a walled-in goal, or a corridor sealed by a parked robot,
        # would otherwise make the space-time search explore its whole horizon for nothing.
        free_route = search(grid, start, goal)
        if free_route.path is None:
            return PlanResult(robot, self.name, None, free_route.expanded, free_route.compute_ms,
                              unreachable="no route: goal is walled in")
        parked = table.parked_by_others(robot)
        if search(grid, start, goal, blocked=set(parked)).path is None:
            blocker = next((parked[c] for c in free_route.path if c in parked), None)
            return PlanResult(robot, self.name, None, free_route.expanded, free_route.compute_ms,
                              unreachable=f"route sealed by parked robot {blocker}", blocked_by=blocker)
        res = cooperative_astar.plan(grid, table, robot, start, goal, t0)
        if res.path is None:
            nxt = free_route.path[1] if len(free_route.path) > 1 else goal
            return PlanResult(robot, self.name, None, res.expanded, res.compute_ms,
                              unreachable="no conflict-free path within the horizon", blocked_by=table.holder(nxt, t0 + 1))
        return PlanResult(robot, self.name, res.path, res.expanded, res.compute_ms, res.waits, res.wait_reasons)


PLANNERS: dict[str, type[PathPlanner]] = {
    "astar": AStarPlanner,
    "cooperative_astar": CooperativeAStarPlanner,
    "dijkstra": DijkstraPlanner,
}
