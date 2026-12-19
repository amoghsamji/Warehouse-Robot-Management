# Migration from the prototype (tag `prototype-v1`)

The prototype (SQLite, robot threads, continuous 20 Hz loop) was replaced engine by engine.
`git diff prototype-v1 main --stat` shows every change; each engine landed on its own branch.

## Where each old file went

| Old | New |
|---|---|
| `backend/main.py` | `backend/app/main.py` (+ `app/__main__.py` launcher) |
| `robot_fleet/clock.py` | `app/core/clock.py` (discrete ticks, step) |
| `robot_fleet/engine.py` | `app/core/simulation.py` |
| `robot_fleet/manager.py` | split into `e1_dispatch/dispatcher.py`, `e2_path_planning/fleet_router.py`, `e4_comms/robots/supervisor.py` |
| `robot_fleet/robot.py` | `e4_comms/robots/robot_process.py` (robot side) + `app/core/models.py::Robot` (server side) |
| `robot_fleet/battery_manager.py` | `e1_dispatch/battery.py` |
| `robot_fleet/scenario*.py` | `app/scenarios/library.py` |
| `robot_fleet/tcp_fleet_manager.py`, `engine4_comms/tcp_fleet_manager.py` (duplicates) | `e4_comms/tcp/fleet_server.py` + `tcp/heartbeat.py` |
| `engine4_comms/rest_routes.py` | `e4_comms/rest/*.py` |
| `engine4_comms/websocket.py` | `e4_comms/ws/hub.py` |
| `engine1_dispatch/priority_queue.py` | `e1_dispatch/queue.py` + `aging.py` |
| `engine1_dispatch/order_manager.py` | `e1_dispatch/dispatcher.py`, `matcher.py`, `splitter.py`, `metrics.py` |
| `engine1_dispatch/dock_semaphore.py` | `e1_dispatch/docks.py` |
| `engine1_dispatch/order.py`, `task.py` | `app/core/models.py` |
| `engine2_path/warehouse.py` | `e2_path_planning/grid.py` + `backend/data/layouts/*.csv` |
| `engine2_path/node.py` | folded into `astar.py` |
| `engine2_path/astar.py` | `astar.py` |
| `engine2_path/dijkstra.py` | `baselines.py` (+ Greedy, BFS) |
| `engine2_path/reservation_table.py` | `reservations.py` |
| `engine2_path/cooperative_astar.py` | `cooperative_astar.py` |
| `engine2_path/deadlock_resolver.py` | `deadlock.py` |
| `engine2_path/collision_manager.py`, `conflict.py` | `replanner.py`, `fleet_router.py`, `collision_checker.py` |
| `engine2_path/path_planner.py` | `planner.py` + `fleet_router.py` |
| `engine2_path/benchmark.py` | `benchmark.py` |
| `engine3_db/schema.py` | `database/schema.sql`, `triggers.sql`, `indexes.sql`, `seed.sql` |
| `engine3_db/database_manager.py` | `e3_inventory/db.py`, `stock.py`, `pick.py`, `repository.py`, `listener.py`, `race_demo.py`, `seed.py` |
| `frontend/src/*` (21 components, 13 unused) | rewritten: `frontend/src/{app,pages,components,lib,store}` |
| root `tests/*.py` (33 tests) | `backend/tests/{e1,e2,e3,e4,integration}` (51 tests) + Vitest |
| `PROJECT_EXPLANATION_GUIDE.*`, `USAGE_GUIDE.md`, generators, old ER diagram | `docs/legacy/` (old owner mapping; superseded by `docs/`) |
| `start_*.bat` (root and `scripts/`) | `scripts/dev.ps1`, `scripts/dev.sh`, `Makefile` |

## Defects fixed

| # | Prototype defect | Fix |
|---|---|---|
| 1 | CA* always planned from t = 0; live sim used reactive yielding, not reservations | CA* plans from the current tick; reservations are what keep robots apart (`fleet_router.py`) |
| 2 | A* turn penalty + ×1.001 heuristic | pure Manhattan, unit cost, tie-break on h (`astar.py`) |
| 3 | Wait-die victim chosen by priority/waiting ticks; timestamp always None | victim = latest `task_started`; timestamp kept (`deadlock.py`) |
| 4 | No edge set, no mutex, no parking, no `release_until` | all four in `reservations.py` |
| 5 | Low-stock trigger fired on every update while low | fires only on the downward crossing (`triggers.sql`) |
| 6 | No customers table, status trigger, partial index | added (`schema.sql`, `triggers.sql`, `indexes.sql`) |
| 7 | Heap score ran the wrong way | min-heap on `(score, deadline, seq)`, `score = base − 2 × minutes` |
| 8 | Dispatcher polled every tick | producer–consumer with a condition variable |
| 9 | Full state broadcast 20× per second | snapshot on connect, then typed changes |
| 10 | Missing imports (`Any`, `Set`) worked only on Python 3.14 | `from __future__ import annotations` everywhere; ruff F821 clean |
| 11 | README run commands pointed to paths that did not exist | new README |
| 12 | Write-capable SQL console + refresh button | read-only console (READ ONLY + SELECT-only role); no refresh buttons |
| — | SQLite with Python locks simulating `FOR UPDATE` | PostgreSQL with real row locks |
| — | Robots were threads reconnecting every second | one OS process per robot, one persistent TCP connection |

## Tests

Kept in spirit and renamed with requirement IDs; retired: the prototype's reactive-yield and
"following conflict priority" tests (that mechanism no longer exists; Cooperative A* replaces it).

## Final refinement (presentation polish)

| Area | Before | After |
|---|---|---|
| Layout | 72 short racks (A-01 … C-24), 1-wide cross aisles | **12 long racks R01–R12** (11 slots × 4 shelves), wide aisles, labelled **INBOX**, **OUTBOX**, **CHARGING STATION** |
| Bin ids | `A-03-L2-S4` | `R03-L2-S07`, shown to people as `R03 · Shelf 2 · Slot 07` |
| Theme | dark control room, gold accent | light and neutral, one blue accent, same tokens on every page |
| Navigation | 9 pages + engine chips in the header | Dashboard, Orders, Inventory, Robots, Algorithm Lab, Database, Admin (Analytics / Settings / About) |
| Dashboard | many floating cards, zone chips, hint bars | one toolbar, one side panel (orders in progress → rack → robot), one legend; lenses and tour on demand |
| Order flow | form + status timeline | Receive → review item list (location found per item) → Confirm → **11-step automatic workflow** (engine per step) → Completed |
| INBOX | a coloured area only | restock is a robot trip **INBOX → bin**; stock rises when the robot arrives (E1 putaway + E3 transaction) |
| Database page | raw table names | **Product → Location & stock → Order → Robot task** readable views (`GET /api/views/{name}`); raw tables + SQL under "Technical view" |

Unchanged underneath: every table (3NF), trigger, index, the heap / aging / matcher / docks,
A* / Cooperative A* / reservations / wait-die, the TCP robot processes and all tests.

## Deviations from the v2 plan (decided during the build)

- **11 scenarios, not 12.** "Full warehouse cycle" became part of normal operation (orders + INBOX putaway);
  there is no separate `full_36x24` layout.
- **3D uses three.js directly** (an imperative scene class) instead of react-three-fiber: every object
  changes every frame, so React reconciliation would only add cost.
- **Grid, planner, simulation and lab routes share one router file** (`rest/control.py`); orders,
  robots, inventory and scenarios have their own.
- **Default ports on this machine are overridden** in `.env` (PostgreSQL 5433, robots TCP 9100) because
  other projects use 5432 / 9000; the defaults in `.env.example` remain 5432 / 9000.
- **NFR14** (indexed queries ≤ 200 ms) has no automated timing test.
- `e2_demo.py` (the original prototype script) was not available, so the Lab numbers are measured on this
  layout (see `docs/E2_WALKTHROUGH.md`).
