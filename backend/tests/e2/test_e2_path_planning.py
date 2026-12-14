from __future__ import annotations

import random

from app.core.models import Robot
from app.engines.e2_path_planning import cooperative_astar
from app.engines.e2_path_planning.astar import search
from app.engines.e2_path_planning.baselines import bfs, dijkstra, greedy
from app.engines.e2_path_planning.benchmark import run as run_benchmark
from app.engines.e2_path_planning.collision_checker import CollisionChecker, verify_paths
from app.engines.e2_path_planning.deadlock import choose_victim, find_cycle
from app.engines.e2_path_planning.fleet_router import FleetRouter
from app.engines.e2_path_planning.grid import Grid
from app.engines.e2_path_planning.reservations import ReservationTable


def random_connected_grid(rng: random.Random, n: int) -> Grid:
    while True:
        cells = [[1 if rng.random() < 0.25 else 0 for _ in range(n)] for _ in range(n)]
        cells[0][0] = cells[n - 1][n - 1] = 0
        g = Grid("rand", cells)
        if search(g, (0, 0), (n - 1, n - 1)).path:
            return g


def test_fr10_layout_loads_and_is_connected():
    g = Grid.load("warehouse_30x30")
    assert (g.rows, g.cols, g.free_count) == (30, 30, 768)
    assert g.validate_connectivity()[0]
    assert len(g.docks) == 2 and g.pack_cells and g.receiving_cells
    assert [r.id for r in g.racks()] == [f"R{i:02d}" for i in range(1, 13)] and all(r.length == 11 for r in g.racks())


def test_uc8_disconnected_layout_is_rejected():
    g = Grid("walled", [[0, 1, 0], [0, 1, 0], [0, 1, 0]])
    ok, missing = g.validate_connectivity()
    assert not ok and missing


def test_nfr8_astar_equals_dijkstra_length():
    rng = random.Random(8)
    for _ in range(60):
        g = random_connected_grid(rng, rng.randint(10, 30))
        free = [(r, c) for r in range(g.rows) for c in range(g.cols) if g.walkable((r, c))]
        s, t = rng.choice(free), rng.choice(free)
        a, d, b = search(g, s, t), dijkstra(g, s, t), bfs(g, s, t)
        assert (a.path is None) == (d.path is None)
        if a.path:
            assert a.cost == d.cost == b.cost
            assert a.expanded <= d.expanded


def test_fr11_astar_expands_far_fewer_cells_than_dijkstra_on_the_warehouse():
    g = Grid.load("warehouse_30x30")
    a, d = search(g, (0, 2), (29, 29)), dijkstra(g, (0, 2), (29, 29))
    assert a.cost == d.cost
    assert d.expanded > 5 * a.expanded


def test_fr17_greedy_can_return_a_longer_path():
    g = Grid.load("warehouse_30x30")
    s, t = (1, 16), (5, 22)
    assert search(g, s, t).cost == 10
    assert greedy(g, s, t).cost == 22


def test_fr13_vertex_conflict_forces_a_wait():
    g = Grid.load("small_10x10")
    table = ReservationTable()
    r1 = cooperative_astar.plan(g, table, "R1", (6, 2), (6, 8), 0)
    table.reserve("R1", r1.path, park=False)
    r2 = cooperative_astar.plan(g, table, "R2", (3, 5), (8, 5), 0)
    assert r1.path and r2.path
    assert r2.waits >= 1 and r2.wait_reasons[0]["held_by"] == "R1"
    assert not verify_paths({"R1": r1.path, "R2": r2.path})


def test_fr13_swap_conflict_rejected():
    g = Grid("corridor", [[1, 1, 0, 1], [0, 0, 0, 0], [1, 1, 1, 1]])
    table = ReservationTable()
    table.reserve("R1", [(0, (1, 0)), (1, (1, 1)), (2, (1, 2)), (3, (1, 3))], park=False)
    res = cooperative_astar.plan(g, table, "R2", (1, 2), (1, 0), 0)
    assert res.path is not None
    assert table.swap_free((1, 2), (1, 1), 2, "R2") is False
    assert not verify_paths({"R1": [(0, (1, 0)), (1, (1, 1)), (2, (1, 2)), (3, (1, 3))], "R2": res.path})


def test_fr16_release_until_frees_past_bookings():
    table = ReservationTable()
    table.reserve("R1", [(t, (0, t)) for t in range(5)], park=False)
    assert table.release_until(3) == 3
    assert table.holder((0, 1), 1) is None and table.holder((0, 4), 4) == "R1"


def test_fr14_cycle_detected_and_youngest_yields():
    assert find_cycle({"R1": "R2", "R2": "R3", "R3": None}) is None
    cycle = find_cycle({"R1": "R2", "R2": "R3", "R3": "R1", "R4": "R1"})
    assert sorted(cycle) == ["R1", "R2", "R3"]
    assert choose_victim(cycle, {"R1": 10.0, "R2": 30.0, "R3": 20.0}) == "R2"


def _router(layout: str, robots: dict[str, tuple[tuple[int, int], float]]) -> FleetRouter:
    fleet = {rid: Robot(rid, cell, cell, 90.0, online=True, task_started=ts) for rid, (cell, ts) in robots.items()}
    router = FleetRouter(Grid.load(layout), fleet)
    for rid in fleet:
        router.park(rid, 0)
    return router


def test_fr14_dead_end_deadlock_is_broken_by_wait_die():
    router = _router("small_10x10", {"R1": ((3, 9), 1.0), "R2": ((3, 8), 2.0)})
    router.plan("R1", (9, 7), 0, "to_pack")
    router.plan("R2", (3, 9), 0, "to_bin")
    assert router.robots["R1"].waiting_for == "R2" and router.robots["R2"].waiting_for == "R1"
    router.after_moves(0)
    assert router.stats["deadlocks"] == 1 and router.deadlock_log[0]["victim"] == "R2"
    assert router.robots["R2"].mission == "yield" and router.robots["R1"].path[-1][1] == (9, 7)
    paths = {rid: r.path for rid, r in router.robots.items()}
    assert not verify_paths(paths)


def test_uc11_wait_in_place_when_no_path():
    router = _router("small_10x10", {"R1": ((3, 9), 1.0), "R2": ((3, 8), 2.0)})
    res = router.plan("R2", (3, 9), 0, "to_bin")
    r2 = router.robots["R2"]
    assert res.path is None and r2.state == "WAITING" and r2.path == [(0, (3, 8))]
    assert "R2" in router.retry and r2.waiting_for == "R1"


def _simulate(router: FleetRouter, ticks: int, rng: random.Random) -> CollisionChecker:
    free = [(r, c) for r in range(router.grid.rows) for c in range(router.grid.cols)
            if router.grid.walkable((r, c))]
    for t in range(1, ticks + 1):
        for r in router.robots.values():
            r.cell = r.planned_cell(t)
        router.after_moves(t)
        for r in sorted(router.robots.values(), key=router.priority):
            if r.goal is None or router.arrived(r, t):
                router.park(r.id, t)
                router.plan(r.id, rng.choice(free), t, "to_bin")
        router.pre_tick(t)
    return router.checker


def test_nfr6_zero_collisions_4_and_8_robots_300_ticks():
    for n in (4, 8):
        g = Grid.load("warehouse_30x30")
        homes = g.home_cells(n)
        router = _router("warehouse_30x30", {f"R{i + 1}": (homes[i], float(i)) for i in range(n)})
        checker = _simulate(router, 300, random.Random(n))
        assert checker.collisions == 0, checker.recent[:3]
        assert router.stats["plans"] > n


def test_nfr6_plain_astar_mode_does_collide():
    g = Grid.load("small_10x10")
    router = _router("small_10x10", {"R1": ((6, 2), 1.0), "R2": ((3, 5), 2.0)})
    router.set_strategy("astar", 0)
    router.plan("R1", (6, 8), 0, "to_bin")
    router.plan("R2", (8, 5), 0, "to_bin")
    for t in range(1, 12):
        for r in router.robots.values():
            r.cell = r.planned_cell(t)
        router.after_moves(t)
    assert g and router.checker.collisions >= 1


def test_fr17_benchmark_cas_has_zero_conflicts():
    rows = run_benchmark([10, 20], [2, 4], seed=3)
    cas = [r for r in rows if r["algorithm"] == "cooperative_astar"]
    assert cas and all(r["conflicts"] == 0 for r in cas)
    assert {r["algorithm"] for r in rows} == {"astar", "dijkstra", "greedy", "cooperative_astar"}
