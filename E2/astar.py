"""Engine: E2 · Owner: Amogh Samji · Implements: FR11, NFR8
Single-robot A* on the grid graph.

Design decision 3: the open list is a binary heap of (f, h, seq, cell).
  * f = g + h orders the search (g = steps so far, h = Manhattan to goal);
  * ties on f are broken by the smaller h, i.e. the node closer to the goal, which
    cuts expansions on grids with many equal-f cells;
  * seq (an insertion counter) makes the order deterministic and avoids comparing cells.
A closed set stops re-expanding a cell; with a consistent heuristic the first time a
cell is expanded its g is final, so the returned path is optimal (NFR8).
"""

from __future__ import annotations

import heapq
import itertools
import time
from collections.abc import Callable
from dataclasses import dataclass

from app.engines.e2_path_planning.grid import Grid
from app.engines.e2_path_planning.heuristics import manhattan
from app.engines.e2_path_planning.tracing import SearchTrace

Cell = tuple[int, int]
Heuristic = Callable[[Cell, Cell], float]


@dataclass
class SearchResult:
    path: list[Cell] | None
    cost: float
    expanded: int
    compute_ms: float


def search(grid: Grid, start: Cell, goal: Cell, h: Heuristic = manhattan,
           blocked: set[Cell] | None = None, trace: SearchTrace | None = None) -> SearchResult:
    """FR11: shortest path from start to goal; None if unreachable.

    `blocked` lets callers treat extra cells as walls (e.g. a robot parked for good).
    """
    t0 = time.perf_counter()
    blocked = blocked or set()
    if not grid.walkable(start) or not grid.walkable(goal) or goal in blocked:
        return SearchResult(None, float("inf"), 0, 0.0)
    seq = itertools.count()
    g: dict[Cell, float] = {start: 0.0}
    parent: dict[Cell, Cell | None] = {start: None}
    open_heap = [(h(start, goal), h(start, goal), next(seq), start)]
    closed: set[Cell] = set()
    while open_heap:
        f, hh, _, cell = heapq.heappop(open_heap)
        if cell in closed:
            continue  # stale heap entry: this cell was already expanded with a smaller g
        closed.add(cell)
        if trace:
            trace.expand(cell, g[cell], hh, len(open_heap))
        if cell == goal:
            return SearchResult(rebuild(parent, goal), g[goal], len(closed), (time.perf_counter() - t0) * 1000)
        for nxt in grid.neighbours(cell):
            if nxt in closed or nxt in blocked:
                continue
            ng = g[cell] + grid.cost(cell, nxt)
            if ng < g.get(nxt, float("inf")):
                g[nxt] = ng
                parent[nxt] = cell
                hn = h(nxt, goal)
                heapq.heappush(open_heap, (ng + hn, hn, next(seq), nxt))
    return SearchResult(None, float("inf"), len(closed), (time.perf_counter() - t0) * 1000)


def rebuild(parent: dict[Cell, Cell | None], goal: Cell) -> list[Cell]:
    """Walk parent pointers back from the goal and reverse: O(path length)."""
    path: list[Cell] = []
    cur: Cell | None = goal
    while cur is not None:
        path.append(cur)
        cur = parent[cur]
    path.reverse()
    return path
