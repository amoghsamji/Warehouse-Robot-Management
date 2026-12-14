# API reference

Interactive docs with request/response schemas: **http://127.0.0.1:8000/docs** (FastAPI, NFR20).
Errors use one shape: `{"detail": {"field": "<bad field>", "message": "<why>"}}`; Pydantic validation
errors (422) list the field path in `detail[].loc`.

## REST (`/api`)

| Method & path | Purpose | Codes |
|---|---|---|
| `POST /orders` `{"customer_id":1,"items":[{"product_id":7,"qty":2}],"urgency":"same_day","deadline":"…"}` | place an order (stock checked first) | 201 `{"order_id":1042,"status":"QUEUED","tasks":[47]}` · 409 out of stock · 422 bad field |
| `GET /orders` · `GET /orders/{id}` | orders; one order with items, tasks and status timeline | 200 · 404 |
| `DELETE /orders/{id}` | cancel (only while QUEUED) | 200 · 404 · 409 |
| `GET /queue` | live heap array with keys and aged scores + last dispatch decision | 200 |
| `GET /metrics` | E1 metrics, E2 stats (collisions, deadlocks), fleet link stats | 200 |
| `GET /robots` | fleet with PIDs, states, timed paths | 200 |
| `POST /robots` `{"robots":6}` | grow / shrink the fleet (3–8) without a restart | 201 · 422 |
| `POST /robots/{id}/pause` · `/resume` · `/kill` · `/reconnect` | demo controls | 200 · 404 |
| `GET /robots/{id}/history` | execution history (indexed by robot, time) | 200 · 404 |
| `GET /products` · `GET /inventory` · `GET /bins` · `GET /racks` · `GET /racks/{id}` | stock views (bins feed the 3D totes) | 200 · 404 |
| `POST /inventory/restock?product_id=` `{"bin_id":"R03-L2-S07","qty":10}` | receive stock at INBOX: a robot carries it to the bin, then an E3 transaction adds it | 202 · 404 · 422 |
| `GET /views/{products\|stock\|orders\|tasks\|robots\|history\|alerts}` | readable joined views (human labels, e.g. `R03 · Shelf 2 · Slot 07`) | 200 · 404 |
| `GET /alerts` | low-stock alerts written by `trg_low_stock` | 200 |
| `GET /db/{table}` | read-only live table view | 200 · 404 |
| `POST /db/query` `{"query":"SELECT …"}` | read-only SQL console (READ ONLY, SELECT-only role, 2 s) | 200 (`ok:false` with the DB error if rejected) |
| `POST /db/race-demo` | FR26 race, without and with `FOR UPDATE` | 200 |
| `GET /grid` · `GET /grid/layouts` | current layout; available CSV layouts | 200 |
| `PUT /grid` `{"cells":[[0,1],[0,0]]}` | validate a layout (connectivity, UC8) | 200 · 409 disconnected · 422 |
| `GET /planner/strategy` · `PUT /planner/strategy` `{"strategy":"astar"\|"cooperative_astar"\|"dijkstra"}` | runtime Strategy switch (NFR10) | 200 · 422 |
| `GET /reservations?from_t=&to_t=` | bookings `[row, col, t, robot]` (`t = -1` = parked) | 200 |
| `POST /sim/start` · `/pause` · `/step` · `POST /sim/reset?layout=&robots=` · `PUT /sim/speed` `{"speed":2}` | clock control | 200 · 404 · 422 |
| `GET /scenarios` · `POST /scenarios/{name}` | demo scenarios | 200 · 404 |
| `POST /lab/search` `{"algorithm":"astar","start":[0,0],"goal":[29,29]}` | one search with its full trace | 200 · 422 |
| `POST /lab/benchmark` `{"sizes":[10,20,30],"robots":[2,4,8]}` · `GET /lab/benchmark.csv` | FR17 benchmark | 200 |
| `GET /health` | liveness | 200 |

## WebSocket `/ws`

On connect: `{"type":"snapshot","state":{…}}` (grid, robots, queue, docks, metrics, E2 stats,
reservations, recent events). Then `{"type":"batch","messages":[…]}` with these message types:

| type | payload | from |
|---|---|---|
| `tick` | `t, robots[], reservations{added, removed}, e2, docks, fleet, running, speed` | simulation |
| `event` | `t, engine, kind, message, data`: the human-readable story | every engine |
| `queue` | heap array with keys | E1 |
| `dispatch_decision` | candidates with distance / battery / cost, chosen robot | E1 |
| `order_status` | order with tasks and timeline | E1 |
| `metrics` | E1 metrics | E1 |
| `path` | `robot, mission, goal, plan{path, cost, expanded, compute_ms, waits, wait_reasons}` | E2 |
| `conflict` | VERTEX / EDGE conflict (plain A* mode) | E2 |
| `deadlock` | cycle, victim, timestamps | E2 |
| `txn_step` | `robot, task_id, bin_id, step (BEGIN/LOCK/UPDATE/TASK/HISTORY/COMMIT/ROLLBACK), sql` | E3 |
| `db_row` | `table, op, row` (from `pg_notify('row_change')`) | E3 |
| `alert` | low stock / robot offline | E3 / E4 |
| `clock` · `race_demo` | clock state; race demo result | E4 / E3 |

## TCP `:9000` (robots)

Newline-delimited JSON, one persistent connection per robot process.

```text
robot → server  {"type":"hello","id":"R2","cell":[29,29],"battery":80}
server → robot  {"type":"ack","of":"hello"}
server → robot  {"type":"assign_path","path":[[13,5,4],[14,5,5]],"task":"R2:to_bin"}
server → robot  {"type":"tick","t":13}
robot → server  {"type":"telemetry","id":"R2","cell":[5,4],"battery":79.5,"t":13}
robot → server  {"type":"heartbeat","id":"R2"}                 every 1 s of real time
robot → server  {"type":"task_done","id":"R2","task":"R2:to_bin","t":14}
server → robot  {"type":"charge","on":true}   ·   {"type":"pause","on":true}
```

A malformed line is counted, logged as an E4 event and discarded; the connection stays up.
Three missed heartbeats (≈ 3 s) mark the robot OFFLINE.
