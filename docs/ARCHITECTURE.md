# Architecture

```mermaid
flowchart LR
    subgraph Browser["Browser (React + Vite) · E4"]
        UI["Operations · 3D twin + 2D plan<br/>engine lenses · Orders · Database · Lab"]
        Store["Zustand store<br/>(one WebSocket per tab)"]
        UI --- Store
    end

    subgraph Server["FastAPI server (python -m app)"]
        REST["E4 REST /api/*"]
        WS["E4 WebSocket hub /ws<br/>(Observer)"]
        Bus["core/events.py<br/>event bus"]
        Clock["core/clock.py<br/>discrete ticks"]
        Sim["core/simulation.py<br/>tick pipeline"]
        E1["E1 Dispatch (hub)<br/>heap · aging · matcher · docks"]
        E2["E2 Path planning<br/>A* · CA* · reservations · wait-die"]
        E3["E3 Inventory<br/>stock · pick txn · listener"]
        Fleet["E4 TCP fleet server :9000<br/>+ heartbeat monitor"]
    end

    PG[("PostgreSQL<br/>3NF · triggers · NOTIFY")]
    R1["robot process R1"]
    R2["robot process R2"]
    Rn["robot process Rn"]

    UI -- "commands (REST)" --> REST
    WS -- "snapshot + changes" --> Store
    REST --> E1
    REST --> E3
    REST --> E2
    Clock --> Sim
    Sim --> Fleet
    Sim --> E2
    Sim --> E1
    E1 -- "plan(robot, goal, t)" --> E2
    E1 -- "allocate / pick txn" --> E3
    E3 <--> PG
    PG -- "LISTEN/NOTIFY" --> E3
    Fleet <-- "TCP newline JSON" --> R1
    Fleet <-- "TCP newline JSON" --> R2
    Fleet <-- "TCP newline JSON" --> Rn
    E1 --> Bus
    E2 --> Bus
    E3 --> Bus
    Fleet --> Bus
    Bus --> WS
```

**Rules that keep it explainable**

1. **E1 is the hub.** E2 and E3 never call each other. E1 asks E3 for stock and pick
   transactions and E2 for routes.
2. **Engines never touch the network.** They publish events on the bus; E4's hub fans them out to
   browsers. That is why every engine is testable without a browser (NFR20).
3. **The server owns time.** `SimClock` ticks; robots move only on a `tick` message, so a
   Cooperative A* path `(t, cell)` means the same thing everywhere.
4. **Robots are separate OS processes** (`ROBOT_MODE=process`). Killing one is a real failure;
   `ROBOT_MODE=inprocess` runs the same code as asyncio tasks for fast tests.
5. **Rules that must always hold live in the database** (status trigger, low-stock trigger, foreign keys).

## One tick (`core/simulation.py::on_tick`)

| Step | Engine | What happens |
|---|---|---|
| 1 | E4 | `tick t` to every robot process; collect telemetry (cell, battery) |
| 2 | E2 | `after_moves(t)`: free past bookings, collision check, replan off-plan robots, retry waits, wait-die |
| 3 | — | scenario actions scheduled for this tick (demo scripts only) |
| 4 | E1 | `on_tick(t)`: arrivals → E3 pick transactions, to pack, charging, aging, wake the consumer |
| 5 | E2 | `pre_tick(t)`: safety interlock for the move into t+1 |
| 6 | E3/E4 | robot rows synced to PostgreSQL; `tick` pushed to every browser |

## Technology choices

| Layer | Choice |
|---|---|
| Frontend | React 19 + Vite + TypeScript (strict), Zustand, three.js (3D), Canvas + SVG (2D plan) |
| Backend | Python 3.11+, FastAPI (async), Pydantic |
| Live updates | WebSocket `/ws`, push on change |
| Robot link | TCP, newline-delimited JSON, 1 s heartbeats (3 misses → OFFLINE) |
| Database | PostgreSQL 16 via psycopg 3 (async pool) |
| Infra | `docker-compose.yml` (PostgreSQL); backend and frontend run natively |
