"""Engine: E2 · Owner: Amogh Samji · Implements: FR12, FR13, NFR6, UC7
Cooperative (space-time) A*: plan one robot through (cell, t) around everyone
already booked in the reservation table.

Design decision 4: the search state is (cell, t), not just cell. Moving and
WAITING both cost 1 tick, so "stand still for one tick" is a legal move. A robot
can therefore let another robot pass instead of colliding with it.
Design decision 5: a successor (nxt, t+1) is accepted only if
  * vertex check: (nxt, t+1) is free in the table, and
  * swap check:   nobody moves nxt -> cell arriving at t+1.
Every accepted path is conflict-free against all earlier bookings (NFR6).
Known limit: CA* plans robots one at a time, so it is not complete. Urgent robots
plan first, and deadlock.py breaks the rare circular wait that remains.
"""

from __future__ import annotations

import heapq
import itertools
import time
from dataclasses import dataclass, field

from app.engines.e2_path_planning.grid import Grid
from app.engines.e2_path_planning.heuristics import manhattan
from app.engines.e2_path_planning.reservations import ReservationTable
from app.engines.e2_path_planning.tracing import SearchTrace

Cell = tuple[int, int]


@dataclass
class TimedSearchResult:
    path: list[tuple[int, Cell]] | None  # [(t, cell)] from t0 (current cell) to arrival
    expanded: int
    compute_ms: float
    waits: int = 0
    wait_reasons: list[dict] = field(default_factory=list)


def plan(grid: Grid, table: ReservationTable, robot: str, start: Cell, goal: Cell, t0: int,
         max_t: int | None = None, max_expansions: int = 60_000, trace: SearchTrace | None = None) -> TimedSearchResult:
    """FR12: earliest-arrival conflict-free timed path from (start, t0) to goal, or path=None."""
    clock = time.perf_counter()
    if not grid.walkable(goal):
        return TimedSearchResult(None, 0, 0.0)
    horizon = t0 + (max_t if max_t is not None else 2 * manhattan(start, goal) + 40)
    seq = itertools.count()
    h0 = manhattan(start, goal)
    open_heap = [(h0, h0, next(seq), start, t0)]
    parent: dict[tuple[Cell, int], tuple[Cell, int] | None] = {(start, t0): None}
    closed: set[tuple[Cell, int]] = set()
    with table.lock:
        while open_heap and len(closed) < max_expansions:
            f, hh, _, cell, t = heapq.heappop(open_heap)
            if (cell, t) in closed:
                continue
            closed.add((cell, t))
            if trace:
                trace.expand(cell, t - t0, hh, len(open_heap), t=t)
            if cell == goal and table.free_from(goal, t, robot):
                path = _rebuild(parent, (cell, t))
                waits, reasons = _explain_waits(table, path)
                return TimedSearchResult(path, len(closed), (time.perf_counter() - clock) * 1000, waits, reasons)
            if t >= horizon:
                continue
            for nxt in [*grid.neighbours(cell), cell]:  # four moves + WAIT
                state = (nxt, t + 1)
                if state in closed or not table.is_free(nxt, t + 1, robot):
                    continue
                if nxt != cell and not table.swap_free(cell, nxt, t + 1, robot):
                    continue
                if state not in parent:
                    parent[state] = (cell, t)
                    hn = manhattan(nxt, goal)
                    heapq.heappush(open_heap, (t + 1 - t0 + hn, hn, next(seq), nxt, t + 1))
    return TimedSearchResult(None, len(closed), (time.perf_counter() - clock) * 1000)


def _rebuild(parent: dict, state: tuple[Cell, int]) -> list[tuple[int, Cell]]:
    out = []
    cur = state
    while cur is not None:
        out.append((cur[1], cur[0]))
        cur = parent[cur]
    out.reverse()
    return out


def _explain_waits(table: ReservationTable, path: list[tuple[int, Cell]]) -> tuple[int, list[dict]]:
    """For every WAIT step, record which booked cell made it necessary (shown in the UI)."""
    reasons, waits = [], 0
    for i in range(1, len(path)):
        (t, cell), (_, prev) = path[i], path[i - 1]
        if cell != prev:
            continue
        waits += 1
        nxt = next((c for _, c in path[i:] if c != cell), None)
        holder = table.holder(nxt, t) if nxt else None
        reasons.append({"t": t, "cell": list(nxt) if nxt else None, "held_by": holder})
    return waits, reasons
