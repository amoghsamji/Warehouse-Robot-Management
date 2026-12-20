# Intelligent Warehouse & Robot Management System

**Team 02 · KLE Technological University · CSE Semester V**
Theme 3: Constraint-Based Timetable / Resource Scheduling · Guide: **Dr. Jayalaxmi G.N.**

A 3D smart warehouse. The user confirms an item list; the system does the rest automatically: it
checks stock, finds each product (rack · shelf · slot), creates picking tasks, assigns robots
(each a separate operating-system process), plans collision-free routes with **Cooperative A\***,
picks under a **PostgreSQL row lock**, updates inventory and delivers to **OUTBOX**. Stock arrives
at **INBOX** and robots charge at the **CHARGING STATION**. "How it works" lenses show every engine live.

| Engine | Owner | Subject | Folder | Requirements |
|---|---|---|---|---|
| E1 · Dispatch & Scheduling | **Chinmay B Sabarad** | OS | [`backend/app/engines/e1_dispatch`](backend/app/engines/e1_dispatch/README.md) | FR1–FR9 · NFR1–NFR5 · UC1–UC6 |
| E2 · Path Planning & Collision Avoidance | **Amogh Samji** | DAA | [`backend/app/engines/e2_path_planning`](backend/app/engines/e2_path_planning/README.md) | FR10–FR17 · NFR6–NFR10 · UC7–UC12 |
| E3 · Inventory & Database | **Subhash Reddy** | DBMS | [`backend/app/engines/e3_inventory`](backend/app/engines/e3_inventory/README.md) + [`database/`](database) | FR18–FR26 · NFR11–NFR15 · UC13–UC18 |
| E4 · Dashboard & Communication | **Pranav K Chougule** | WT / CN | [`backend/app/engines/e4_comms`](backend/app/engines/e4_comms/README.md) + [`frontend/`](frontend) | FR27–FR34 · NFR16–NFR20 · UC19–UC24 |

Each engine folder starts with a README: files in reading order, design decisions (chosen vs
rejected) and the requirement → code → test table.

## Run it

**Prerequisites:** Python 3.11+, Node 20+, Docker Desktop (or a native PostgreSQL 15+).

**One command (Windows):**

```powershell
powershell -ExecutionPolicy Bypass -File scripts\dev.ps1
```

(macOS / Linux / Git Bash: `sh scripts/dev.sh`, or `make dev`.) Then open **http://localhost:5173**.
Robots are parked and ready; go to **Orders → Receive a sample order → Confirm order** and watch it run, or pick a demo scenario in the header.
API docs: **http://127.0.0.1:8000/docs**.

**Manual (Windows, step by step):**

```powershell
copy .env.example .env                     # change DB_PORT / TCP_PORT if 5432 or 9000 are taken
docker compose up -d db                    # PostgreSQL; or set DATABASE_URL to a native one
cd backend; python -m venv .venv; .venv\Scripts\pip install -r requirements.txt
.venv\Scripts\python -m app                # API :8000, WebSocket /ws, TCP :9000, spawns the robots
cd ..\frontend; npm install; npm run dev   # http://localhost:5173
```

The database is rebuilt and seeded on every start (deterministic: same layout + seed = same
stock). `ROBOT_MODE=process` (default) runs one OS process per robot; `inprocess` runs them as
asyncio tasks for fast tests.

## Tests

```powershell
cd backend; .venv\Scripts\python -m pytest          # 55 tests: E1, E2, E3 (real PostgreSQL), E4 (real TCP), end to end
cd frontend; npm test                               # Vitest: store reducers
```

Tests use a separate `wrms_test` database, so they never disturb a running demo.

## What to look at

| Page | Shows |
|---|---|
| **Dashboard** | The 3D warehouse: 12 racks (R01–R12), INBOX, OUTBOX, CHARGING STATION, robots on their routes; orders in progress with their workflow; click a rack (Rack → Shelf → Product → Quantity) or a robot (its task and route). **How it works** opens the engine lenses: E1 heap + dispatch decision + aging + dock semaphore, E2 reservation timeline + why-wait + wait-for graph + algorithm comparison, E3 live tables + the pick transaction step by step. |
| **Orders** | Receive an order → review the item list (location found per item) → Confirm → watch the 11 automatic steps → Completed. |
| **Inventory** | Stock by location, products, low-stock alerts; **Receive stock at INBOX** (a robot puts it away). |
| **Robots** | Fleet table with real PIDs; grow/shrink 3–8 live; pause / kill / reconnect for failure demos. |
| **Algorithm Lab** | A* / Dijkstra / Greedy / BFS step-through, Cooperative A* reservations, deadlock + wait-die, A* vs CA* benchmark with CSV export. |
| **Database** | Product → Location & stock → Order → Robot task as readable live views; race demo; raw tables and read-only SQL under "Technical view". |
| **Admin** | Analytics (report export), Settings (fleet size, layout check, planner), About. (Role switch in the header: Customer / Operator / Admin.) |

**Demo scenarios** (header → Scenario…): Rush hour · Crossing · Head-on in a narrow aisle ·
Deadlock + wait-die · Last-unit race · Dock contention · Robot failure · Unreachable goal ·
A\* vs CA\* · Congested aisles (8 robots) · Seeded random. Each one is deterministic and resettable.

## Documentation

- [docs/DEMO_SCRIPT.md](docs/DEMO_SCRIPT.md): the 8–10 minute presentation, click by click
- [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) · [docs/SEQUENCE.md](docs/SEQUENCE.md): who talks to whom, one tick, failure flows
- [docs/TRACEABILITY.md](docs/TRACEABILITY.md): every FR / NFR / UC → file::function → test
- [docs/REQUIREMENTS.md](docs/REQUIREMENTS.md): the full requirement text
- [docs/E2_WALKTHROUGH.md](docs/E2_WALKTHROUGH.md): path planning read-along with the worked crossing and deadlock examples
- [docs/API.md](docs/API.md): REST, WebSocket and TCP message reference
- [docs/MIGRATION.md](docs/MIGRATION.md): what changed from the prototype (tag `prototype-v1`)
- [docs/screenshots/](docs/screenshots): every page
- [design/options/](design/options): the three UI directions from Phase 1 (Option A was chosen, then refined)

## Tech stack

React 19 + Vite + TypeScript (strict) · Zustand · three.js · FastAPI (async) · psycopg 3 ·
PostgreSQL 16 · asyncio TCP · pytest · Vitest · Docker Compose.
