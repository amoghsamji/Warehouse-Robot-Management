# E2 walkthrough (viva read-along) · Amogh Samji

A guided tour of `backend/app/engines/e2_path_planning/`, in the order to present it.
Every number below was produced by the production code in this repository
(`python -m pytest tests/e2` reproduces them).

## 1. The problem in one sentence

E1 says *"send R2 to the bin at (5, 12)"*. E2 must return a **timed path**, a list of
`(t, cell)` steps, that is as short as possible **and** never puts two robots in the same
cell at the same tick, nor lets two robots swap cells head-on.

## 2. The grid graph: `grid.py` (FR10, UC8)

- `Grid.load("warehouse_30x30")` reads the CSV: `0` free, `1` shelf, `2` dock, `3` pack/ship, `4` receiving.
- 30 × 30 = 900 cells, **768 free**; **12 racks R01–R12**, each 11 slots × 4 shelves (528 bins), with
  labelled areas INBOX (receiving), OUTBOX (completed orders) and CHARGING STATION.
- `neighbours(cell)` returns the walkable up/right/down/left cells. The graph is **implicit**:
  no adjacency list is stored. A regular grid needs none, so memory stays O(cells).
- `validate_connectivity()` is a BFS from one free cell; any free cell it cannot reach makes
  the admin layout editor reject the layout (UC8).

## 3. Single-robot A*: `astar.py` (FR11, NFR8)

```python
open_heap = [(f, h, seq, cell)]      # f = g + h, ties broken by smaller h, then insertion order
pop smallest → if in closed: skip (stale) → add to closed → if goal: rebuild() → push neighbours
```

- **Heuristic: Manhattan** (`heuristics.py`). On a 4-connected unit grid it never overestimates
  (admissible) and satisfies h(a) ≤ 1 + h(b) for neighbours (consistent). So the first time a cell
  is expanded its g is final, and A* returns a shortest path: **NFR8, A* length = Dijkstra length**.
- `test_nfr8_astar_equals_dijkstra_length` checks this on 60 random grids (10×10 to 30×30).

**Measured on the real 30 × 30 layout** (Algorithm Lab, tab 1):

| Start → goal | A* expanded | Dijkstra expanded | BFS expanded | Path (all optimal) | Greedy path |
|---|---|---|---|---|---|
| (29,0) → (3,27) | **54** | 751 | 751 | 53 | 53 |
| (0,0) → (29,29) corner to corner | **59** | 768 | 768 | 58 | 58 |
| (1,16) → (5,22) "Greedy trap" | **29** | 111 | 111 | 10 | **22** (longer) |

A* explores about 13× fewer cells than Dijkstra for the same path. Greedy (h only) is fast but
heads straight at the goal, runs along a rack and detours (22 steps instead of 10), which is why it was rejected.

## 4. The reservation table: `reservations.py` (FR12, FR13, FR16)

| Structure | Meaning | Why |
|---|---|---|
| `vertex[(cell, t)] = robot` | "R1 is at (6,5) at tick 5" | O(1) conflict check; a 3-D array would waste T × 900 cells |
| `edges[(from, to, t)] = robot` | "R1 moves (6,4) → (6,5) arriving at t5" | needed for the **swap** check |
| `parked[cell] = (robot, from_t)` | an idle / picking / stopped robot holds its cell from now on | planners route around it |
| `lock = threading.RLock()` | one writer at a time | a planner and a telemetry update never interleave |

- `is_free(cell, t, robot)`: the **vertex check**.
- `swap_free(frm, to, t, robot)`: the **swap check**. Nobody else is moving `to → frm` at t.
- `release_until(t)` (FR16): every tick, bookings in the past are freed.
- `flush_diff()`: the added/removed bookings since the last tick, pushed to the dashboard heatmap.

## 5. Cooperative A*: `cooperative_astar.py` (FR12, FR13, NFR6)

Same A* idea, but the **state is (cell, t)** and **WAIT is a legal move** (5 moves per state).

```python
for nxt in [*grid.neighbours(cell), cell]:          # 4 moves + WAIT
    if not table.is_free(nxt, t + 1, robot): continue                       # vertex check
    if nxt != cell and not table.swap_free(cell, nxt, t + 1, robot): continue  # swap check
```

The goal is accepted only at a tick from which the goal cell stays free (`free_from`), because
the robot parks there afterwards.

### Worked example: the crossing (scenario "Crossing", `small_10x10`)

R1 (urgent) drives west → east along row 6, R2 (routine) north → south along column 5. Both
would reach (6, 5) at **t5**. R1 is urgent, so it plans first and books its path:

```text
R1: t0 (6,0)  t1 (6,1)  t2 (6,2)  t3 (6,3)  t4 (6,4)  t5 (6,5)  t6 (6,6) … t9 (6,9)
R2: t0 (1,5)  t1 (2,5)  t2 (3,5)  t3 (4,5)  t4 (5,5)  t5 (5,5) ← WAIT  t6 (6,5)  t7 (7,5)  t8 (8,5)
```

At t4 R2 is at (5,5) and wants (6,5) for t5. Vertex check: `vertex[((6,5), 5)] = R1`, **fails**.
The cheapest legal move is WAIT (book (5,5) for t5). At t6, R1 has moved on and R2 crosses.
**Cost: one tick. Collisions: zero.** The planner reports it as
`wait_reasons = [{t: 5, cell: (6,5), held_by: "R1"}]`, which the UI shows as
*"(6,5) at t5 held by R1: Cooperative A* chose WAIT"*.
Test: `test_fr13_vertex_conflict_forces_a_wait`.

### Why the swap check is needed (scenario "Head-on")

R1 drives down column 5 of `small_10x10` while R2 drives up it. R1 plans first. R2's naive shortest
route would put R1 and R2 **through each other** between (5,5) and (6,5) at t4: they are never in the
same cell at the same tick, so every **vertex** check passes. The edge set catches it:
`edges[((5,5), (6,5), 4)] = R1` makes `swap_free((6,5), (5,5), 4, R2)` false, and CA* instead steps R2
aside into (6,6) at t4 to let R1 pass. Tests: `test_fr13_swap_conflict_rejected`,
`test_fr13_head_on_scenario_has_no_collision`.

## 6. The strategy switch: `planner.py` (NFR10)

`PathPlanner` (abstract) → `AStarPlanner`, `CooperativeAStarPlanner`, `DijkstraPlanner`.
`FleetRouter` only ever calls `self.planner.plan(...)`. Switching at runtime
(`PUT /api/planner/strategy`) swaps the object; nothing else changes. In plain A* mode robots
ignore each other and the collision checker counts real overlaps (red banner, scenario
"A* vs CA*"). Test: `test_nfr6_plain_astar_mode_does_collide`.

## 7. When a plan breaks: `replanner.py` (FR15, UC9, UC11)

Every tick `FleetRouter.after_moves(t)` compares each robot's **reported** cell with
`planned_cell(t)`:

- different (paused, slow, killed) → `replan()` from the current `(cell, t)`;
- a robot that stops unexpectedly is **parked**, and every robot whose path crosses its cell is replanned;
- no conflict-free path right now → `wait_in_place()`: book own cell, remember **who** blocks
  (`waiting_for`), retry next tick (UC11). Test: `test_uc11_wait_in_place_when_no_path`.

`pre_tick(t)` is a last safety interlock: a robot is never sent into a cell held by a robot
that is not moving out.

## 8. Deadlock and wait-die: `deadlock.py` (FR14, NFR7, UC10)

Scenario "Deadlock" (`small_10x10`): row 3, columns 6–9 is a **dead-end aisle**. R1 (older) is at
(3,9), deep inside, and must go to the pack station. R2 (younger) is at (3,8), blocking it, and
its goal is R1's cell (3,9).

1. R1 plans: its only way out passes (3,8), parked by R2 → no path → waits, `waiting_for = R2`.
2. R2 plans: its goal (3,9) is parked by R1 → no path → waits, `waiting_for = R1`.
3. `find_cycle({R1: R2, R2: R1})` follows pointers R1 → R2 → R1: **cycle**. Each robot waits for
   at most one other (out-degree ≤ 1), so following pointers is O(R), DFS specialised to out-degree 1.
4. `choose_victim`: **wait-die**, the youngest (latest `task_started`), is **R2**.
5. `_break_deadlock`: R2 drops its bookings and steps aside to the nearest cell **off R1's route**
   (`_retreat_cell`), R1 replans and drives out, then R2 resumes its task with its **original
   timestamp** (so it can never be the youngest forever).

Wound-wait (the older robot pre-empts the younger) was rejected because the younger robot may be
moving; forcing a moving AGV to abort is unsafe.
Tests: `test_fr14_cycle_detected_and_youngest_yields`, `test_fr14_dead_end_deadlock_is_broken_by_wait_die`,
`test_fr14_deadlock_scenario_really_creates_a_cycle` (full system).

## 9. Proving it: `collision_checker.py` (NFR6) and `benchmark.py` (FR17)

- The checker shares **no code** with the planner. It replays the positions robots actually
  reported and counts VERTEX (same cell, same tick) and EDGE (swap) conflicts.
- `test_nfr6_zero_collisions_4_and_8_robots_300_ticks`: 300 ticks, random goals, 4 and 8 robots, **0 collisions**.
- The benchmark plans the same random start/goal pairs with independent A*, Dijkstra, Greedy and
  with Cooperative A*, on 10×10, 20×20 and 30×30 grids with 2, 4 and 8 robots, then counts
  conflicts in the plans. CA* rows always show **0**; independent planners show conflicts that
  grow with fleet size. (Algorithm Lab, tab 4, with CSV export.)

## 10. Questions to expect

- *Is Cooperative A\* complete?* No: robots are planned one at a time, so an early robot can block
  a later one. Mitigations: urgent robots plan first, WAIT is allowed, failed robots retry, and
  the wait-for graph + wait-die break the circular cases.
- *Why a hash map, not a 3-D array?* The table is sparse: about 8 robots × ~60 future ticks of
  bookings vs 900 cells × T ticks.
- *Why Manhattan and not Euclidean?* Both are admissible, but Manhattan is exact on an empty
  4-connected grid, so it prunes far more.
- *What does "park" buy?* A robot standing still (idle, picking, charging, paused, offline) is an
  obstacle in time too. Without parking, other robots would be planned straight through it.
