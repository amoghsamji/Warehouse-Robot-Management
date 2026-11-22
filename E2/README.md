# E2 · Path Planning & Collision Avoidance

**Owner:** Amogh Samji · **Subject:** Design & Analysis of Algorithms
**Requirements:** FR10–FR17 · NFR6–NFR10 · UC7–UC12

E2 answers one question for E1: *"How does robot R get to cell G without hitting anyone?"*
It returns a **timed path**, a list of `(t, cell)` steps, and books every step in a shared
**reservation table** so that the next robot plans around it.

## Inputs and outputs

| In (from E1) | Out |
|---|---|
| `FleetRouter.plan(robot_id, goal, t, mission)` | `PlanResult {robot_id, path:[(t, cell)], cost, expanded, compute_ms, waits, wait_reasons, unreachable, blocked_by}` |
| robot positions each tick (via the simulation) | `assign_path` to the robot process (through E4), `path` / `conflict` / `deadlock` events to the dashboard |

## Read the files in this order

| # | File | What it holds | Requirement |
|---|---|---|---|
| 1 | `grid.py` | The warehouse as an implicit 4-connected grid graph; CSV loading; connectivity check | FR10, UC8 |
| 2 | `heuristics.py` | Manhattan (chosen) and the alternatives for the Lab | FR11 |
| 3 | `astar.py` | Single-robot A*: heap of `(f, h, seq, cell)`, closed set, `rebuild()` | FR11, NFR8 |
| 4 | `baselines.py` | Dijkstra (A* with h = 0), Greedy, BFS, for comparison only | FR17, NFR8 |
| 5 | `reservations.py` | `(cell, t) → robot` hash map, edge set for swaps, parking, `release_until(t)`, mutex | FR12, FR13, FR16 |
| 6 | `cooperative_astar.py` | Space-time A*: state `(cell, t)`, WAIT is a move, vertex + swap checks | FR12, FR13, NFR6 |
| 7 | `planner.py` | Strategy pattern: `AStarPlanner`, `CooperativeAStarPlanner`, `DijkstraPlanner` | NFR10 |
| 8 | `replanner.py` | Off-plan / blocked → replan; no path → WAIT in place and retry | FR15, UC9, UC11 |
| 9 | `deadlock.py` | Wait-for graph cycle by pointer following; wait-die victim choice | FR14, NFR7, UC10 |
| 10 | `fleet_router.py` | The entry point that ties it together, once per tick | FR12–FR16, UC7 |
| 11 | `collision_checker.py` | Independent verifier of what robots actually did | NFR6 |
| 12 | `tracing.py` | Optional search trace for the Algorithm Lab (no cost when off) | FR17 |
| 13 | `benchmark.py` | A* vs CA* (and Dijkstra, Greedy) on 10×10 to 30×30 grids | FR17, NFR9, UC12 |

## How one route request flows

1. E1 matches robot **R2** to an order and calls `router.plan("R2", bin_cell, t, "to_bin")`.
2. `FleetRouter.plan` releases R2's old bookings, then asks the current **strategy** for a path.
3. `CooperativeAStarPlanner` first runs two cheap static checks (is the goal walled in? is the
   corridor sealed by a parked robot?), then calls `cooperative_astar.plan`.
4. The space-time search pops `(f, h, seq, cell, t)` from a heap and tries 5 moves
   (4 neighbours + WAIT). A move into `(nxt, t+1)` is kept only if the **vertex check**
   `table.is_free` and the **swap check** `table.swap_free` both pass.
5. On reaching the goal at a tick from which the goal stays free, the timed path is rebuilt,
   every `(cell, t)` and move is **reserved**, and the robot **parks** on the goal.
6. The path goes to the robot process (`assign_path`) and to the dashboard (`path` event).
   The event explains any WAIT, e.g. *"R2 → (5, 12) · 14 steps · WAIT ×1: (6, 5) at t13 held by R1"*.
7. Every tick, `after_moves(t)` frees past bookings (FR16), checks the reported positions with
   the **collision checker**, replans any robot that is off its plan (FR15), retries robots
   waiting in place (UC11), and looks for a **wait-for cycle** (FR14).

## Design decisions (chosen vs rejected)

| # | Decision | Rejected alternative and why |
|---|---|---|
| 1 | Implicit grid graph | An explicit adjacency list: 4× the memory for no gain on a regular grid |
| 2 | Manhattan heuristic | Euclidean (weaker on a 4-connected grid → more expansions); Chebyshev (for 8-connected grids) |
| 3 | Heap key `(f, h, seq)` | Plain `f`: many ties on grids, non-deterministic order |
| 4 | Space-time state `(cell, t)` with WAIT | Path-then-fix (detect conflicts after planning): reactive and can oscillate |
| 5 | Vertex **and** swap checks | Vertex only: two robots could pass through each other in an aisle |
| 6 | Hash map `(cell, t) → robot` | 3-D array `[t][row][col]`: wastes T × 900 cells |
| 7 | Separate edge set for swaps | Inferring swaps from vertices: easy to get wrong |
| 8 | Parking with a rolling horizon | Forgetting idle robots: planners would route through them |
| 9 | One mutex on the table | Lock-free: needless risk for a table touched a few times per tick |
| 10 | Strategy pattern | `if strategy == ...` scattered through callers |
| 11 | Out-degree-1 wait-for graph, pointer following O(R) | General DFS: correct but more than needed |
| 12 | Wait-die (youngest yields) | Wound-wait: the older robot pre-empts one that may be moving (unsafe) |

## Requirement → code → test

| ID | Code | Test (`tests/e2/test_e2_path_planning.py`) |
|---|---|---|
| FR10 / UC8 | `grid.py::Grid.load`, `validate_connectivity` | `test_fr10_layout_loads_and_is_connected`, `test_uc8_disconnected_layout_is_rejected` |
| FR11 / NFR8 | `astar.py::search` | `test_nfr8_astar_equals_dijkstra_length`, `test_fr11_astar_expands_far_fewer_cells_than_dijkstra_on_the_warehouse` |
| FR12 / FR13 | `cooperative_astar.py::plan`, `reservations.py::is_free`, `swap_free` | `test_fr13_vertex_conflict_forces_a_wait`, `test_fr13_swap_conflict_rejected` |
| FR14 / NFR7 | `deadlock.py::find_cycle`, `choose_victim`; `fleet_router.py::_break_deadlock` | `test_fr14_cycle_detected_and_youngest_yields`, `test_fr14_dead_end_deadlock_is_broken_by_wait_die` |
| FR15 / UC11 | `replanner.py::replan`, `wait_in_place` | `test_uc11_wait_in_place_when_no_path` |
| FR16 | `reservations.py::release_until`, `flush_diff` | `test_fr16_release_until_frees_past_bookings` |
| FR17 / NFR9 | `benchmark.py::run`, `baselines.py` | `test_fr17_benchmark_cas_has_zero_conflicts`, `test_fr17_greedy_can_return_a_longer_path` |
| NFR6 | `collision_checker.py` | `test_nfr6_zero_collisions_4_and_8_robots_300_ticks`, `test_nfr6_plain_astar_mode_does_collide` |
| NFR10 | `planner.py::PLANNERS`, `fleet_router.py::set_strategy` | `test_nfr6_plain_astar_mode_does_collide` (switches at runtime) |
