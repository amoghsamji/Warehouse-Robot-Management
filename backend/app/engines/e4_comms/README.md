# E4 · Dashboard & Communication

**Owner:** Pranav K Chougule · **Subjects:** Web Technology · Computer Networks
**Requirements:** FR27–FR34 · NFR16–NFR20 · UC19–UC24

E4 connects three kinds of clients: **browsers** (REST + WebSocket), **robot processes**
(TCP), and the **engines** (an in-process event bus). The website in `frontend/` is the
other half of E4.

## Three channels, three protocols

| Channel | Protocol | Why |
|---|---|---|
| Browser → server commands | REST (FastAPI, JSON, `/docs`) | Request/response with clear status codes: 201 / 409 / 422 / 404 |
| Server → browser live state | WebSocket `/ws` | Push on change; no refresh button, no polling (NFR16) |
| Robot ↔ Fleet Manager | TCP :9000, newline-delimited JSON | Ordered, lossless (NFR18); readable in a packet capture |
| Robot liveness | Application heartbeat, 1 s, 3 misses → OFFLINE | Detects a dead process in ≤ 3 s; TCP keep-alive takes minutes (NFR17) |

## Read the files in this order

| # | File | What it holds | Requirement |
|---|---|---|---|
| 1 | `robots/robot_process.py` | The robot: its own OS process, follows its timed path, telemetry + heartbeat | FR31, UC22 |
| 2 | `robots/supervisor.py` | Spawn / kill robots (`ROBOT_MODE=process` or `inprocess`) | FR31 |
| 3 | `tcp/fleet_server.py` | asyncio TCP server: hello, telemetry, heartbeat, task_done; ack; bad lines discarded | FR31, NFR18 |
| 4 | `tcp/heartbeat.py` | 3 missed heartbeats → OFFLINE → E1 requeues | FR32, NFR17, UC23 |
| 5 | `ws/hub.py` | Observer pattern: bus → every browser, snapshot then batches of changes | FR29, NFR16 |
| 6 | `rest/orders.py` | Place / list / cancel orders; queue; metrics | FR27, FR30, UC19, UC20 |
| 7 | `rest/robots.py` | Fleet size 3–8, pause / resume / kill / reconnect, history | FR30 |
| 8 | `rest/inventory.py` | Products, inventory, racks, bins, restock, alerts, read-only DB views, race demo | FR30, FR33 |
| 9 | `rest/control.py` | Clock (start / pause / step / speed / reset), grid validation, planner strategy, reservations, Lab | FR30, UC8, UC12 |
| 10 | `rest/scenarios.py` | One-click deterministic demo scenarios | — |

## Message reference (TCP)

```text
robot → server  {"type":"hello","id":"R2","cell":[29,1],"battery":80}
server → robot  {"type":"ack","of":"hello"}
server → robot  {"type":"assign_path","path":[[13,5,4],[14,5,5]],"task":"R2:to_bin"}
server → robot  {"type":"tick","t":13}
robot → server  {"type":"telemetry","id":"R2","cell":[5,4],"battery":79.5,"t":13}
robot → server  {"type":"heartbeat","id":"R2"}          (every 1 s of real time)
robot → server  {"type":"task_done","id":"R2","task":"R2:to_bin","t":14}
server → robot  {"type":"charge","on":true}  ·  {"type":"pause","on":true}
```

## Design decisions (chosen vs rejected)

| Decision | Rejected alternative and why |
|---|---|
| One OS process per robot | Threads: killing one is not a realistic failure, and the GIL hides concurrency |
| Server-owned discrete clock (`tick` message) | Robots moving on their own timers: plans in `(cell, t)` would drift |
| Newline-delimited JSON over TCP | A binary protocol: faster but unreadable on a projector |
| WebSocket push with a snapshot on connect | Polling REST every second: slower and wasteful |
| Hub fans out through a per-client queue | Sending inline from the engines: one slow tab would stall a tick |
| No joystick, no stock editing, no refresh button | They would bypass the reservation table, the E3 transactions, or the push model |

## Requirement → code → test

| ID | Code | Test |
|---|---|---|
| FR29 / NFR16 | `ws/hub.py::Hub` | `tests/e4/test_api.py::test_fr29_websocket_sends_snapshot_then_changes` |
| FR30 / NFR20 | `rest/*.py`, `/docs` | `tests/e4/test_api.py::test_api_201_*`, `test_api_409_*`, `test_api_422_*`, `test_api_404_*` |
| FR31 / UC22 | `robots/robot_process.py`, `tcp/fleet_server.py` | `tests/e4/test_fleet_protocol.py::test_fr31_robots_follow_timed_path_over_tcp` |
| FR32 / NFR17 / UC23 | `tcp/heartbeat.py` | `tests/e4/test_fleet_protocol.py::test_nfr17_killed_process_detected_offline_within_3s`, `tests/integration::test_nfr17_offline_detected_within_3s_and_task_requeued` |
| NFR18 | `tcp/fleet_server.py::_serve` | `tests/e4/test_fleet_protocol.py::test_nfr18_malformed_line_is_discarded_not_fatal` |
| UC8 | `rest/control.py::put_grid` | `tests/e4/test_api.py::test_uc8_api_rejects_disconnected_layout` |
| FR27, FR28, FR33, FR34, NFR19 | `frontend/` | see `docs/TRACEABILITY.md` |
