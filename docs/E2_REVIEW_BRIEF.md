# E2 review brief · Amogh Samji · Path Planning & Collision Avoidance

Organised by the four review rubrics. For each one: **what to say**, **what to show**, and **where the code is**.
The deep explanation of every algorithm is in [E2_WALKTHROUGH.md](E2_WALKTHROUGH.md). This page is the one to have
open during the review.

Code folder: [backend/app/engines/e2_path_planning/](../backend/app/engines/e2_path_planning/)

---

## 0. The 30-second opening

> "E2 turns *'send robot R2 to this bin'* into a **timed path**, a list of (tick, cell) steps. The path is as short
> as possible and **never puts two robots in the same cell at the same tick, or swaps them head-on**.
> I use **A\*** for one robot and **Cooperative A\*** with a **space-time reservation table** for the fleet.
> When robots still block each other I detect the **deadlock cycle** and break it with **wait-die**.
> It runs live: every route you see on the dashboard was planned by this code, and 14 unit tests plus 3 system
> tests check it."

---

## 1. How one route is made (the flow to draw on the board)

```text
E1 picks robot R4 for task 41            dispatcher.py:176  self.w.router.plan(robot.id, task.access, t, "to_bin")
   │
   ▼
E2 FleetRouter.plan()                    fleet_router.py:43   frees R4's old bookings, calls the current strategy
   │
   ▼
CooperativeAStarPlanner → plan()         cooperative_astar.py:25   A* over (cell, t), 4 moves + WAIT
   │   every move checked against        reservations.py:32 is_free (vertex)   :36 swap_free (edge)
   ▼
path found → _apply()                    fleet_router.py:59   reserve the path, mark robot MOVING
   │   no path → wait_in_place()         replanner.py:21       book own cell, remember who blocks, retry next tick
   ▼
send_path → E4 over TCP                  simulation.py:151   {"type":"assign_path","path":[[t,r,c],…]} to the robot process
   │
   ▼  every 500 ms tick                  simulation.py:230   router.after_moves(t)
FleetRouter.after_moves()                fleet_router.py:100
   ├─ release_until(t): free past bookings (FR16)
   ├─ collision checker on REPORTED positions (independent proof, NFR6)
   ├─ robot off its plan? → replan (FR15)
   ├─ retry waiting robots (UC11)
   └─ find_cycle(waits_for) → _break_deadlock (FR14, wait-die)
pre_tick() safety interlock              fleet_router.py:138  never drive into a cell held by a robot that is not moving out
```

---

## 2. Rubric 1: Core implementation, algorithms, design conformance

**Say:** "Every requirement from my approved Sprint 1 design (FR10–FR17, NFR6–NFR10, UC7–UC12 in
REQUIREMENTS.md) is implemented in its own file. The algorithms are the ones in the design: A* with Manhattan,
Cooperative A*, a reservation table and wait-die."

| Requirement | What it does | Code |
|---|---|---|
| FR10 grid graph | 30×30 layout from CSV, implicit graph (`neighbours()` computes up/right/down/left), 768 free cells, 12 racks | [grid.py:55](../backend/app/engines/e2_path_planning/grid.py#L55) `neighbours`, `:36` `load`, layout [warehouse_30x30.csv](../backend/data/layouts/warehouse_30x30.csv) |
| UC8 layout check | BFS from one free cell; unreachable cells reject the layout | [grid.py:81](../backend/app/engines/e2_path_planning/grid.py#L81) `validate_connectivity` |
| FR11 A* | min-heap `(f, h, seq, cell)`; skips stale heap entries; Manhattan is admissible and consistent, so the path is shortest | [astar.py:25](../backend/app/engines/e2_path_planning/astar.py#L25) `search`, [heuristics.py:8](../backend/app/engines/e2_path_planning/heuristics.py#L8) |
| FR17 baselines | Dijkstra, Greedy, BFS for comparison | [baselines.py:16](../backend/app/engines/e2_path_planning/baselines.py#L16) |
| FR12/FR13 reservation table | `vertex[(cell,t)]`, `edges[(from,to,t)]`, `parked[cell]`, guarded by an `RLock` | [reservations.py:10](../backend/app/engines/e2_path_planning/reservations.py#L10); checks `:32` `is_free`, `:36` `swap_free`, `:40` `free_from` |
| FR12 Cooperative A* | state = (cell, t); WAIT is a move; goal accepted only if the robot can park there | [cooperative_astar.py:25](../backend/app/engines/e2_path_planning/cooperative_astar.py#L25) `plan`; `:73` `_explain_waits` (why it waited) |
| Planning order | urgent robots first, then the oldest task (CA* depends on order) | [fleet_router.py:40](../backend/app/engines/e2_path_planning/fleet_router.py#L40) `priority` |
| NFR10 Strategy pattern | `PathPlanner` → `AStarPlanner`, `CooperativeAStarPlanner`, `DijkstraPlanner`; swappable at runtime | [planner.py:40](../backend/app/engines/e2_path_planning/planner.py#L40), [fleet_router.py:198](../backend/app/engines/e2_path_planning/fleet_router.py#L198) `set_strategy` |
| FR15 replanning | robot not where the plan says → replan from its real cell | [fleet_router.py:113](../backend/app/engines/e2_path_planning/fleet_router.py#L113), [replanner.py:13](../backend/app/engines/e2_path_planning/replanner.py#L13) |
| UC11 wait in place | no path now → book own cell, record who blocks, retry next tick | [replanner.py:21](../backend/app/engines/e2_path_planning/replanner.py#L21) |
| FR14 deadlock | wait-for graph, each robot waits for at most 1 other → follow pointers, O(R) | [deadlock.py:4](../backend/app/engines/e2_path_planning/deadlock.py#L4) `find_cycle` |
| FR14 wait-die | youngest robot in the cycle yields, steps aside off the older robot's route, then resumes with its original timestamp | [deadlock.py:22](../backend/app/engines/e2_path_planning/deadlock.py#L22) `choose_victim`, [fleet_router.py:152](../backend/app/engines/e2_path_planning/fleet_router.py#L152) `_break_deadlock`, `:175` `_retreat_cell` |
| FR16 release | bookings in the past are freed every tick | [reservations.py:95](../backend/app/engines/e2_path_planning/reservations.py#L95) `release_until` |
| NFR6 proof | separate checker replays reported positions, counts VERTEX and EDGE conflicts (shares no code with the planner) | [collision_checker.py:20](../backend/app/engines/e2_path_planning/collision_checker.py#L20) |
| FR17 benchmark | same random start/goal pairs on 10/20/30 grids with 2/4/8 robots, A* vs Dijkstra vs Greedy vs CA* | [benchmark.py:36](../backend/app/engines/e2_path_planning/benchmark.py#L36) |

**Numbers to quote** (from [evidence/algorithm_runs.md](evidence/algorithm_runs.md), real layout):

| (0,0) → (29,29) | Path length | Cells expanded | Time |
|---|---|---|---|
| A* | 58 | **59** | 0.17 ms |
| Dijkstra | 58 | 768 | 1.59 ms |
| Greedy trap (1,16) → (5,22) | **22** (optimal is 10) | 49 | |

"A* expands 13× fewer cells than Dijkstra for the same optimal path. Greedy is fast but not optimal, so I rejected it."

**Data-structure choices (they will ask):**
- **Heap** for the open list: O(log n) push/pop. **Lazy deletion** (skip a cell already in `closed`) instead of decrease-key.
- **Hash map, not a 3-D array**, for reservations: about 8 robots × 60 future ticks of bookings vs 900 cells × T ticks.
- **Edge set** exists only for the swap check. The vertex check alone misses two robots passing *through* each other.
- **`seq` counter** in the heap tuple: deterministic tie-breaking, and no comparing of cells.

---

## 3. Rubric 2: Integration, dataset, interfaces

**Say:** "E2 is not a separate demo. E1 calls it for every trip, its paths drive the real robot processes over TCP, and
the dashboard draws its bookings live."

| Interface | Direction | Contract | Code |
|---|---|---|---|
| `router.plan(robot_id, goal, t, mission) → PlanResult` | E1 → E2 | timed path or WAIT; 3 call sites (pick, INBOX collect, putaway) | [dispatcher.py:176](../backend/app/engines/e1_dispatch/dispatcher.py#L176), `:81`, `:89` |
| `router.arrived(r, t)`, `router.park(...)` | E1 → E2 | E1 asks "is it there?" and parks robots that stop | [dispatcher.py:225](../backend/app/engines/e1_dispatch/dispatcher.py#L225) |
| `assign_path` over TCP | E2 → E4 → robot process | `{"type":"assign_path","path":[[t,r,c],…]}` | [simulation.py:151](../backend/app/core/simulation.py#L151) |
| Telemetry → `after_moves(t)` | E4 → E2 | real positions reported by the robots, every tick | [simulation.py:230](../backend/app/core/simulation.py#L230) |
| WebSocket `tick` | E2 → dashboard | `reservations` diff (`flush_diff`), `e2` stats, conflicts, deadlocks | [simulation.py:239](../backend/app/core/simulation.py#L239), [reservations.py:116](../backend/app/engines/e2_path_planning/reservations.py#L116) |
| REST | dashboard → E2 | `GET/PUT /api/grid`, `GET/PUT /api/planner/strategy`, `GET /api/reservations`, `POST /api/lab/search`, `POST /api/lab/benchmark` | [rest/control.py:61-117](../backend/app/engines/e4_comms/rest/control.py#L61) |

**Dataset:** the warehouse layout [warehouse_30x30.csv](../backend/data/layouts/warehouse_30x30.csv) (0 free, 1 shelf,
2 dock, 3 OUTBOX, 4 INBOX), plus `small_10x10` for the teaching scenarios. Bin access cells come from the rack geometry
([grid.py:25](../backend/app/engines/e2_path_planning/grid.py#L25) `access_cell`).

**Show live (dashboard → order panel):** place an order, click it, open **Route calculated** → it shows
"Cooperative A*, N steps, cells searched, waits". That is `r.last_plan` from [fleet_router.py:55](../backend/app/engines/e2_path_planning/fleet_router.py#L55).

---

## 4. Rubric 3: Testing, failure analysis, correction

**Say:** "Each feature has a normal, a boundary and a failure test. The collision proof uses an independent checker.
Two real defects were found by scenarios, root-caused, fixed and re-tested."

Run: `cd backend; .venv\Scripts\python -m pytest tests/e2 -v` → **14 passed**. Log: [evidence/backend_test_run.txt](evidence/backend_test_run.txt)

| Type | Test ([tests/e2/test_e2_path_planning.py](../backend/tests/e2/test_e2_path_planning.py)) | Shows |
|---|---|---|
| Normal | `test_fr10_layout_loads_and_is_connected` (:28) | layout loads, all free cells reachable |
| Normal | `test_nfr8_astar_equals_dijkstra_length` (:42) | A* optimal on **60 random grids** |
| Normal | `test_fr11_astar_expands_far_fewer_cells_than_dijkstra_on_the_warehouse` (:55) | efficiency |
| Boundary | `test_fr17_greedy_can_return_a_longer_path` (:62) | the baseline really is worse |
| Normal | `test_fr13_vertex_conflict_forces_a_wait` (:70) | crossing → 1 WAIT |
| Failure | `test_fr13_swap_conflict_rejected` (:82) | head-on swap blocked |
| Normal | `test_fr16_release_until_frees_past_bookings` (:94) | table does not grow forever |
| Failure | `test_fr14_cycle_detected_and_youngest_yields` (:101) | cycle + correct victim |
| Failure | `test_fr14_dead_end_deadlock_is_broken_by_wait_die` (:116) | deadlock actually resolved |
| Invalid | `test_uc8_disconnected_layout_is_rejected` (:36) | bad layout refused |
| Boundary | `test_uc11_wait_in_place_when_no_path` (:129) | no path → wait, no crash |
| Concurrency | `test_nfr6_zero_collisions_4_and_8_robots_300_ticks` (:153) | **0 collisions**, 4 and 8 robots, 300 ticks |
| Control | `test_nfr6_plain_astar_mode_does_collide` (:163) | proves the checker can see collisions |
| Benchmark | `test_fr17_benchmark_cas_has_zero_conflicts` (:176) | CA* rows always 0 conflicts |

System-level ([tests/integration/test_end_to_end.py](../backend/tests/integration/test_end_to_end.py)):
`test_fr14_deadlock_scenario_really_creates_a_cycle` (:100), `test_nfr6_scenario_reset_restores_cooperative_astar` (:131),
`test_fr13_head_on_scenario_has_no_collision` (:142). API: `test_uc8_api_rejects_disconnected_layout`,
`test_nfr10_strategy_switch_at_runtime`, `test_fr17_lab_search_returns_trace` ([tests/e4/test_api.py](../backend/tests/e4/test_api.py)).

**Why `test_nfr6_plain_astar_mode_does_collide` matters (say this):** a "0 collisions" test is worthless if the checker
can never see a collision. This control test switches to plain A* and asserts the checker *does* find conflicts.

**Defects (root cause → fix → retest):**

| Defect | Observed | Root cause | Fix | Retest |
|---|---|---|---|---|
| D3 | Collisions in the "Congested" scenario, but only after running "A* vs CA*" first | reset rebuilt the router with the *current* strategy, so plain A* leaked into the next scenario | reset restores the configured planner (Cooperative A*), commit **9b9160f** | `test_nfr6_scenario_reset_restores_cooperative_astar` pass |
| D4 | "Head-on" scenario ended in a deadlock instead of showing a swap | the start/goal cells made the robots block each other (a wait cycle) instead of meeting mid-aisle, so the swap check was never exercised | scenario redesigned (R1 (2,5)→(8,5), R2 (8,4)→(1,5)) so the swap check is what is shown, commit **9b9160f** | `test_fr13_head_on_scenario_has_no_collision` pass |
| D-greedy | Greedy-trap test failed: Greedy found the optimal path | the test grid had only one route, so no trap existed | test uses a real start/goal on the warehouse layout, (1,16) → (5,22) | test pass; Greedy 22 vs A* 10 |

---

## 5. Rubric 4: Collaboration and readiness

**Say:** "E2 was developed on its own branch and merged into main. My interfaces are with Chinmay (E1 calls
`plan()`) and Pranav (E4 carries my paths to the robots and shows my reservations)."

- Git: branch `e2-path-planning`, feature commit **6c1f4fe** ("A*, Cooperative A*, reservation table and wait-die
  (FR10-FR17)"), merge **d6689e0**, fix **9b9160f**. Show with `git log --oneline --graph`.
- Interface knowledge: be able to explain the 3 rows of the integration table above (plan in, path out over TCP,
  positions back in).
- **Be ready for this question:** all commits are under one git account. Answer honestly: the branches per engine
  show the separation, and the engine READMEs + walkthroughs show ownership. Do not claim otherwise.
- Readiness: stable (14/14 E2 tests; zero collisions in the 300-tick fleet test and the scenario tests). Known limits, say them before they ask:
  - CA* is **not complete** (robots plan one at a time). Mitigated by priority order, WAIT, retry and wait-die.
  - Tested on 10×10 to 30×30 only (NFR9 range).
  - Robots are simulated OS processes, not physical AGVs.

---

## 6. Five-minute live demo (in this order)

1. **Dashboard → Reserved cells** toggle: coloured future cells are the reservation table, live.
2. **Scenario "Crossing"**: R2 waits one tick at (5,5) while R1 passes. Event log (E2): *"R2 → … · WAIT ×1: (6,5) at t5 held by R1"*.
3. **Scenario "Head-on"**: the swap check makes R2 step aside into (6,6).
4. **Scenario "Deadlock + wait-die"**: cycle R1 ↔ R2 detected, the younger R2 yields, both finish.
5. **Scenario "A\* vs CA\*"**: plain A* → red collision banner. Click *use Cooperative A\** → 0.
6. **Algorithm Lab → 1 · A\* step-through**: (0,0) → (29,29), A* 59 expanded vs Dijkstra 768. Then the Greedy trap.
7. **Algorithm Lab → 4 · Benchmark**: CA* rows have 0 conflicts. Export CSV if asked.
8. Open [cooperative_astar.py:50](../backend/app/engines/e2_path_planning/cooperative_astar.py#L50) and point at the 4 lines below.

```python
for nxt in [*grid.neighbours(cell), cell]:          # four moves + WAIT
    state = (nxt, t + 1)
    if state in closed or not table.is_free(nxt, t + 1, robot):           # vertex check
        continue
    if nxt != cell and not table.swap_free(cell, nxt, t + 1, robot):      # swap (edge) check
        continue
```

> "This is the whole difference between A* and Cooperative A*: time is part of the state, waiting is a legal move,
> and every move is checked against the other robots' bookings."

---

## 7. Questions to expect (short answers)

| Question | Answer |
|---|---|
| Why is A* optimal here? | Manhattan never overestimates on a 4-connected unit grid (admissible) and is consistent, so a cell's g is final when it is first expanded. Test: 60 random grids, A* = Dijkstra. |
| Why not Euclidean? | Also admissible, but smaller, so it prunes less. Manhattan is exact on an empty 4-connected grid. |
| Time complexity of A*? | O(E log V) worst case, like Dijkstra; in practice far fewer expansions (59 vs 768). |
| Is Cooperative A* complete? | No. A robot planned earlier can block a later one. Mitigations: urgent robots plan first, WAIT, retry each tick, wait-die for cycles. |
| What is a swap conflict? | Two robots exchange cells in one tick. They are never in the same cell at the same tick, so only the edge check catches it. |
| Why wait-die, not wound-wait? | Wound-wait makes the older robot pre-empt a younger one that may be moving. Aborting a moving AGV is unsafe. In wait-die the younger, waiting robot yields. |
| Why can't the victim starve? | It resumes with its **original** timestamp, so it gets older and eventually is never the youngest. |
| Cycle detection cost? | Each robot waits for at most one other (out-degree ≤ 1), so following pointers finds any cycle in O(R). |
| What if a robot stops unexpectedly? | `after_moves` sees it off-plan, parks it as an obstacle, and replans every robot whose route crosses it. |
| How do you know there are 0 collisions? | An independent checker replays the positions the robots *reported* (not the plans) and counts vertex and edge conflicts. The control test shows it detects collisions when they exist. |
| Thread safety? | The reservation table has an `RLock`; planning holds it for the whole search so a telemetry update can't change bookings mid-plan. |
| What happens to old bookings? | `release_until(t)` frees everything in the past each tick (FR16); `flush_diff()` sends only changes to the UI. |
