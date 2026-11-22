"""Engine: E2 · Owner: Amogh Samji · Implements: FR17, NFR9, UC12
A* vs Cooperative A* (plus Dijkstra and Greedy) on 10x10 to 30x30 grids.

For each grid size and fleet size the same random start/goal pairs are planned by:
  * independent A* / Dijkstra / Greedy (each robot ignores the others), and
  * Cooperative A* (robots planned one after another through one reservation table),
then collision_checker.verify_paths() counts the conflicts in the resulting plans.
"""

from __future__ import annotations

import random
import time

from app.engines.e2_path_planning import cooperative_astar
from app.engines.e2_path_planning.astar import search
from app.engines.e2_path_planning.baselines import dijkstra, greedy
from app.engines.e2_path_planning.collision_checker import verify_paths
from app.engines.e2_path_planning.grid import Grid
from app.engines.e2_path_planning.reservations import ReservationTable

Cell = tuple[int, int]


def warehouse_like(size: int, seed: int) -> Grid:
    """Shelf pairs with aisles (like the real layout), with random gaps, always connected."""
    rng = random.Random(seed)
    cells = [[0] * size for _ in range(size)]
    for r in range(2, size - 2, 4):
        for c in range(1, size - 1):
            if c % 5 and rng.random() > 0.1:
                cells[r][c] = 1
    grid = Grid(f"bench_{size}", cells)
    ok, missing = grid.validate_connectivity()
    for r, c in missing:  # open any sealed pocket so every cell stays reachable
        cells[r][c] = 1
    return grid


def _pairs(grid: Grid, n: int, rng: random.Random) -> list[tuple[Cell, Cell]]:
    free = [(r, c) for r in range(grid.rows) for c in range(grid.cols) if grid.walkable((r, c))]
    picks = rng.sample(free, 2 * n)
    return [(picks[2 * i], picks[2 * i + 1]) for i in range(n)]


def run(sizes: list[int] | None = None, fleets: list[int] | None = None, seed: int = 7) -> list[dict]:
    rows: list[dict] = []
    for size in sizes or [10, 20, 30]:
        grid = warehouse_like(size, seed + size)
        for n in fleets or [2, 4, 8]:
            pairs = _pairs(grid, n, random.Random(seed * 100 + size + n))
            for name, fn in (("astar", search), ("dijkstra", dijkstra), ("greedy", greedy)):
                t0 = time.perf_counter()
                results = [fn(grid, s, g) for s, g in pairs]
                ms = (time.perf_counter() - t0) * 1000
                paths = {f"R{i}": [(j, c) for j, c in enumerate(r.path)] for i, r in enumerate(results) if r.path}
                rows.append(_row(size, n, name, results, paths, ms))
            table = ReservationTable()
            for i, (s, _) in enumerate(pairs):  # everyone starts parked; each robot unparks when planned
                table.park(f"R{i}", s, 0)
            t0 = time.perf_counter()
            timed, expanded, solved = {}, 0, 0
            for i, (s, g) in enumerate(pairs):
                table.release(f"R{i}")
                res = cooperative_astar.plan(grid, table, f"R{i}", s, g, 0, max_t=4 * size + 40)
                expanded += res.expanded
                if res.path:
                    table.reserve(f"R{i}", res.path)
                    timed[f"R{i}"] = res.path
                    solved += 1
                else:
                    table.park(f"R{i}", s, 0)
                    timed[f"R{i}"] = [(0, s)]
            ms = (time.perf_counter() - t0) * 1000
            conflicts = verify_paths(timed)
            lengths = [len(p) - 1 for p in timed.values() if len(p) > 1]
            rows.append({"size": f"{size}x{size}", "robots": n, "algorithm": "cooperative_astar",
                         "avg_path_len": round(sum(lengths) / max(1, len(lengths)), 2), "expanded": expanded,
                         "compute_ms": round(ms, 2), "conflicts": len(conflicts), "solved": solved})
    return rows


def _row(size: int, n: int, name: str, results, paths, ms: float) -> dict:
    lengths = [r.cost for r in results if r.path]
    return {"size": f"{size}x{size}", "robots": n, "algorithm": name,
            "avg_path_len": round(sum(lengths) / max(1, len(lengths)), 2), "expanded": sum(r.expanded for r in results),
            "compute_ms": round(ms, 2), "conflicts": len(verify_paths(paths)), "solved": len(lengths)}


def to_csv(rows: list[dict]) -> str:
    cols = ["size", "robots", "algorithm", "avg_path_len", "expanded", "compute_ms", "conflicts", "solved"]
    return "\n".join([",".join(cols)] + [",".join(str(r[c]) for c in cols) for r in rows]) + "\n"


if __name__ == "__main__":
    print(to_csv(run()), end="")
