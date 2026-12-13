from __future__ import annotations

import heapq
import itertools
import time
from collections import deque

from app.engines.e2_path_planning.astar import SearchResult, rebuild, search
from app.engines.e2_path_planning.grid import Grid
from app.engines.e2_path_planning.heuristics import manhattan, zero
from app.engines.e2_path_planning.tracing import SearchTrace

Cell = tuple[int, int]


def dijkstra(grid: Grid, start: Cell, goal: Cell, trace: SearchTrace | None = None) -> SearchResult:
    return search(grid, start, goal, h=zero, trace=trace)


def greedy(grid: Grid, start: Cell, goal: Cell, trace: SearchTrace | None = None) -> SearchResult:
    t0 = time.perf_counter()
    if not grid.walkable(start) or not grid.walkable(goal):
        return SearchResult(None, float("inf"), 0, 0.0)
    seq = itertools.count()
    parent: dict[Cell, Cell | None] = {start: None}
    steps: dict[Cell, int] = {start: 0}
    heap = [(manhattan(start, goal), next(seq), start)]
    closed: set[Cell] = set()
    while heap:
        hh, _, cell = heapq.heappop(heap)
        if cell in closed:
            continue
        closed.add(cell)
        if trace:
            trace.expand(cell, steps[cell], hh, len(heap))
        if cell == goal:
            path = rebuild(parent, goal)
            return SearchResult(path, len(path) - 1, len(closed), (time.perf_counter() - t0) * 1000)
        for nxt in grid.neighbours(cell):
            if nxt not in parent:
                parent[nxt] = cell
                steps[nxt] = steps[cell] + 1
                heapq.heappush(heap, (manhattan(nxt, goal), next(seq), nxt))
    return SearchResult(None, float("inf"), len(closed), (time.perf_counter() - t0) * 1000)


def bfs(grid: Grid, start: Cell, goal: Cell, trace: SearchTrace | None = None) -> SearchResult:
    t0 = time.perf_counter()
    if not grid.walkable(start) or not grid.walkable(goal):
        return SearchResult(None, float("inf"), 0, 0.0)
    parent: dict[Cell, Cell | None] = {start: None}
    depth = {start: 0}
    q = deque([start])
    expanded = 0
    while q:
        cell = q.popleft()
        expanded += 1
        if trace:
            trace.expand(cell, depth[cell], 0, len(q))
        if cell == goal:
            path = rebuild(parent, goal)
            return SearchResult(path, len(path) - 1, expanded, (time.perf_counter() - t0) * 1000)
        for nxt in grid.neighbours(cell):
            if nxt not in parent:
                parent[nxt] = cell
                depth[nxt] = depth[cell] + 1
                q.append(nxt)
    return SearchResult(None, float("inf"), expanded, (time.perf_counter() - t0) * 1000)


ALGORITHMS = {
    "astar": lambda g, s, t, trace=None: search(g, s, t, trace=trace),
    "dijkstra": dijkstra,
    "greedy": greedy,
    "bfs": bfs,
}
