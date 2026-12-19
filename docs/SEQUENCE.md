# Sequences

## Happy path: order → shipped

```mermaid
sequenceDiagram
    autonumber
    actor C as Customer (Orders page)
    participant E4 as E4 REST/WS
    participant E1 as E1 Dispatcher
    participant E3 as E3 Inventory (PostgreSQL)
    participant E2 as E2 FleetRouter
    participant R as Robot process (TCP)

    C->>E4: POST /api/orders {items, urgency}
    E4->>E1: submit(order)
    E1->>E3: allocate(items, claimed)  (stock check, FR19)
    alt not enough stock
        E3-->>E4: StockError 409 (order never queued)
    else stock ok
        E3->>E3: INSERT orders, order_items, tasks (one transaction)
        E1->>E1: heap push (score, deadline, seq); notify_all()
        E4-->>C: 201 {order_id, QUEUED}
        E1->>E1: consumer wakes: pop min key, GreedyMatcher
        E1->>E2: plan(robot, bin aisle cell, t, "to_bin")
        E2->>E2: Cooperative A* over (cell, t); reserve path; park at goal
        E2->>R: assign_path [[t, r, c], ...]
        loop every tick
            E4->>R: {"type":"tick","t":N}
            R-->>E4: telemetry {cell, battery, t}
            E2->>E2: after_moves: release past bookings, verify, replan if off-plan
        end
        E1->>E3: PickTransaction.begin(): BEGIN; SELECT qty ... FOR UPDATE
        Note over E3: row locked while the robot picks (3 ticks)
        E1->>E3: commit(): UPDATE inventory; UPDATE tasks; INSERT execution_history; COMMIT
        E3-->>E4: NOTIFY row_change / low_stock (if the level was crossed)
        E1->>E2: plan(robot, pack cell, t, "to_pack")
        E1->>E3: tasks DONE, orders SHIPPED (trg_status checks every jump)
        E4-->>C: order_status SHIPPED (WebSocket)
    end
```

## Failure: robot process killed mid-task (FR8, FR32, UC6, UC23)

```mermaid
sequenceDiagram
    participant R3 as Robot R3 process
    participant HB as E4 HeartbeatMonitor
    participant E2 as E2 FleetRouter
    participant E1 as E1 Dispatcher
    participant E3 as E3 (PostgreSQL)
    Note over R3: process killed (Robots page / scenario)
    HB->>HB: no heartbeat for 3 × 1 s
    HB->>E2: stopped(R3): park its cell, replan robots routed through it
    HB->>E1: on_robot_offline(R3)
    E1->>E3: pick transaction ROLLBACK (if R3 was picking)
    E1->>E3: tasks ASSIGNED/PICKING → QUEUED (allowed_transition)
    E1->>E1: heap push with the ORIGINAL key; notify_all()
    E1->>E2: next free robot gets the task: plan(...)
```

## Pick conflict: two robots, last unit (FR20, FR21, UC15)

```mermaid
sequenceDiagram
    participant A as Robot A txn
    participant DB as PostgreSQL row (qty = 1)
    participant B as Robot B txn
    A->>DB: SELECT qty FOR UPDATE (gets the lock, qty = 1)
    B->>DB: SELECT qty FOR UPDATE (blocks)
    A->>DB: UPDATE qty = 0; COMMIT (lock released)
    DB-->>B: qty = 0
    B->>DB: ROLLBACK
    Note over B: E1: alternative_bin() → re-route robot B (FR21)
```

## Deadlock: wait-for cycle and wait-die (FR14, UC10)

```mermaid
sequenceDiagram
    participant R1 as R1 (older)
    participant R2 as R2 (younger)
    participant FR as E2 FleetRouter
    R1->>FR: plan to pack: route sealed by R2's parked cell → wait, waiting_for = R2
    R2->>FR: plan to (3,9): goal parked by R1 → wait, waiting_for = R1
    FR->>FR: find_cycle: R1 → R2 → R1
    FR->>FR: choose_victim: R2 (latest task_started)
    FR->>R2: plan to a cell off R1's route ("yield")
    FR->>R1: replan: drives out of the aisle
    R2->>FR: arrived at retreat → resume original task (same timestamp)
```
