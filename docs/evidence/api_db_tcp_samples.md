# API, TCP and database evidence

Captured 2026-11-22 17:23 from the running system (real, not mocked).

### E4 → E1: place an order (normal)

`POST /api/orders`

```json
{"customer_id": 1, "items": [{"product_id": 7, "qty": 2}], "urgency": "same_day"}
```

HTTP **201**

```json
{"order_id": 1041, "status": "QUEUED", "tasks": [41]}
```

### E4 → E3: insufficient stock (409)

`POST /api/orders`

```json
{"items": [{"product_id": 7, "qty": 50}], "urgency": "routine"}
```

HTTP **409**

```json
{"detail": {"field": "items[0].qty", "message": "insufficient stock for HDMI Adapter: requested 50, largest bin has 35"}}
```

### E4: invalid field (422)

`POST /api/orders`

```json
{"items": [{"product_id": 7, "qty": 1}], "urgency": "tomorrow"}
```

HTTP **422**

```json
{"detail": [{"type": "literal_error", "loc": ["body", "urgency"], "msg": "Input should be 'same_day' or 'routine'", "input": "tomorrow", "ctx": {"expected": "'same_day' or 'routine'"}}]}
```

### E4: unknown product (422 naming the field)

`POST /api/orders`

```json
{"items": [{"product_id": 999, "qty": 1}], "urgency": "routine"}
```

HTTP **422**

```json
{"detail": {"field": "items[0].product_id", "message": "unknown product 999"}}
```

### E4: unknown robot (404)

`POST /api/robots/R99/kill`

HTTP **404**

```json
{"detail": {"field": "robot_id", "message": "unknown robot R99"}}
```

### E1: live heap and last dispatch decision

`GET /api/queue`

HTTP **200**

```json
{"queue": [], "last_decision": {"t": 4, "task_id": 41, "order_id": 1041, "urgency": "same_day", "key": [-0.0, 1795362811.400023, 0], "bin_id": "R02-L3-S05", "target": [5, 21], "chosen": "R4", "candidates": [{"robot_id": "R4", "distance": 31, "battery": 63, "cost": 34.7, "eligible": true, "reason": ""}, {"robot_id": "R2", "distance": 32, "battery": 69, "cost": 35.1, "eligible": true, "reason": ""}, {"robot_id": "R3", "distance": 44, "battery": 85, "cost": 45.5, "eligible": true, "reason": ""}, {"robot_id": "R1", "distance": 45, "battery": 80, "cost": 47.0, "eligible": true, "reason": ""}]}}
```

### E2: single A* search with trace (Algorithm Lab)

`POST /api/lab/search`

```json
{"algorithm": "astar", "start": [0, 0], "goal": [29, 29]}
```

HTTP **200**

```json
{"algorithm": "astar", "path": [[0, 0], [0, 1], [0, 2], [0, 3], [0, 4], [0, 5], [0, 6], [0, 7], [0, 8], [0, 9], [0, 10], [0, 11], [0, 12], [0, 13], [0, 14], [0, 15], [0, 16], [0, 17], [0, 18], [0, 19], [0, 20], [0, 21], [0, 22], [0, 23], [0, 24], [0, 25], [0, 26], [0, 27], [0, 28], [0, 29], [1, 29],
```

### E2: Dijkstra, same start/goal

`POST /api/lab/search`

```json
{"algorithm": "dijkstra", "start": [0, 0], "goal": [29, 29]}
```

HTTP **200**

```json
{"algorithm": "dijkstra", "path": [[0, 0], [0, 1], [0, 2], [0, 3], [0, 4], [0, 5], [0, 6], [0, 7], [0, 8], [0, 9], [0, 10], [0, 11], [0, 12], [0, 13], [0, 14], [0, 15], [0, 16], [0, 17], [0, 18], [0, 
```

### E2: Greedy trap

`POST /api/lab/search`

```json
{"algorithm": "greedy", "start": [1, 16], "goal": [5, 22]}
```

HTTP **200**

```json
{"algorithm": "greedy", "path": [[1, 16], [1, 17], [1, 18], [1, 19], [1, 20], [1, 21], [1, 22], [2, 22], [3, 22], [3, 23], [3, 24], [3, 25], [3, 26], [3, 27], [3, 28], [4, 28], [5, 28], [5, 27], [5, 2
```

### E2: disconnected layout rejected (UC8)

`PUT /api/grid`

```json
{"cells": [[0, 1, 0], [0, 1, 0]]}
```

HTTP **409**

```json
{"detail": {"field": "cells", "message": "layout is disconnected: 2 cells unreachable", "unreachable": [[0, 2], [1, 2]]}}
```

### E3 via E1: receive stock at INBOX (putaway)

`POST /api/inventory/restock`

```json
{"bin_id": "R03-L2-S04", "qty": 5}
```

HTTP **202**

```json
{"bin_id": "R03-L2-S04", "product": "Keyboard", "qty": 5, "status": "putaway scheduled from INBOX"}
```

### Live order 1041 after ~25 s (PostgreSQL rows)

```json
{"order_id": 1041, "status": "PICKED", "items": [{"product_id": 7, "name": "HDMI Adapter", "qty": 2}], "tasks": [{"task_id": 41, "order_id": 1041, "product_id": 7, "robot_id": "R4", "bin_id": "R02-L3-S05", "qty": 2, "status": "PICKED", "created_at": "2026-11-22T11:53:31.415683+00:00", "updated_at": "2026-11-22T11:53:46.927475+00:00"}]}
```

### E3: readable view of robot tasks

`GET /api/views/tasks`

HTTP **200**

```json
[{"task": "T-41", "order_no": "#1041", "product": "HDMI Adapter", "quantity": 2, "location": "R02 · Shelf 3 · Slot 05", "robot": "R4", "status": "PICKED", "last_change": "2026-11-22T11:53:46.927475+00:00", "task_id": 41}]
```

### E3: race demo, last unit with and without FOR UPDATE (FR26)

`POST /api/db/race-demo`

HTTP **200**

```json
{"bin_id": "R01-L1-S01", "product_id": 3, "without_lock": {"steps": [{"t": "t1", "who": "Robot A", "sql": "SELECT qty FROM inventory WHERE product_id = … AND bin_id = …", "note": "reads qty = 1", "ms": 42.7}, {"t": "t2", "who": "Robot B", "sql": "SELECT qty FROM inventory WHERE product_id = … AND bin_id = …", "note": "reads qty = 1", "ms": 45.2}, {"t": "t3", "who": "Robot B", "sql": "UPDATE inventory SET qty = 0; COMMIT", "note": "sold 1 unit", "ms": 48.7}, {"t": "t4", "who": "Robot A", "sql": "UPDATE inventory SET qty = 0; COMMIT", "note": "sold 1 unit", "ms": 54.1}], "results": {"Robot A": "committed", "Robot B": "committed"}, "units_sold": 2, "final_qty": 0, "correct": false}, "with_lock": {"steps": [{"t": "t1", "who": "Robot A", "sql": "SELECT qty FROM inventory WHERE product_id = … AND bin_id = … FOR UPDATE", "note": "reads qty = 1", "ms": 33.7}, {"t": "t2", "who": "Robot B", "sql": "SELECT qty FROM inventory WHERE product_id = … AND bin_id = … FOR UPDATE", "note": "asks for the row lock → blocked, A holds it", "ms": 68.3}, {"t": "t3", "who": "Robot A", "sql": "UPDATE inventory SET qty = 0; COMMIT", "note": "sold 1 unit", "ms": 346.3}, {"t": "t4", "who": "Robot B", "sql": "SELECT qty FROM inventory WHERE product_id = … AND bin_id = … FOR UPDATE", "note": "reads qty = 0 (waited for A's lock)", "ms": 347.0}, {"t": "t5", "who": "Robot B", "sql": "ROLLBACK", "note": "nothing l
```

### E3: read-only SQL console rejects writes

`POST /api/db/query`

```json
{"query": "UPDATE inventory SET qty = 999"}
```

HTTP **200**

```json
{"ok": false, "error": "cannot execute UPDATE in a read-only transaction"}
```

### E4 TCP :9100 (robot link) raw exchange

```text
→ {"type":"hello","id":"R9",...}
← {"type": "ack", "of": "hello"}
→ this is not json          (malformed: discarded and logged, connection stays up)
→ heartbeat, telemetry
← {"type": "ack", "of": "telemetry"}
```

### E3: trg_status rejects QUEUED → SHIPPED (psql on wrms_test)

```text
INSERT 0 1
ERROR:  illegal order status transition QUEUED -> SHIPPED
CONTEXT:  PL/pgSQL function check_status_transition() line 8 at RAISE
```
