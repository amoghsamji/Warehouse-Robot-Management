# E3 · Inventory & Database

**Owner:** Subhash Reddy · **Subject:** Database Management Systems
**Requirements:** FR18–FR26 · NFR11–NFR15 · UC13–UC18

E3 is the single source of truth. Every stock change happens inside a PostgreSQL
transaction, and the database itself enforces the business rules (foreign keys,
status triggers, the low-stock trigger), so they hold whichever client writes.

## Inputs and outputs

| From | Call | Result |
|---|---|---|
| E1 (order intake) | `stock.allocate(items, claimed)` | one bin per item, or `StockError(409)` → order rejected (FR19) |
| E1 | `Repository.create_order(...)` | order + items + tasks in one transaction |
| E1 (robot at bin) | `PickTransaction.begin()` / `.commit()` | row locked, then decremented + history logged (FR20, FR24) |
| E1 (pick failed) | `stock.alternative_bin(...)` | another bin with stock (FR21) |
| PostgreSQL | `listener.DbListener` | `low_stock` and `row_change` notifications → dashboard |

## Read the files in this order

| # | File | What it holds | Requirement |
|---|---|---|---|
| 1 | `../../../../database/schema.sql` | 3NF tables, enums, foreign keys, read-only role | FR18, NFR13 |
| 2 | `../../../../database/triggers.sql` | `allowed_transition` + `trg_status`; `trg_low_stock` (crossing only); row-change notify | FR22, FR23 |
| 3 | `../../../../database/indexes.sql` | partial index on queued orders; history index | FR25, NFR14 |
| 4 | `seed.py` → `database/seed.sql` | deterministic seed for any layout | FR18 |
| 5 | `db.py` | async connection pool, schema rebuild | NFR12 |
| 6 | `stock.py` | availability check at intake (409), alternative bin after a rollback | FR19, FR21 |
| 7 | `pick.py` | `BEGIN → SELECT … FOR UPDATE → UPDATE → UPDATE → INSERT → COMMIT`, 2 s lock timeout | FR20, FR21, FR24, NFR11 |
| 8 | `repository.py` | every other read/write; restart rebuild query; read-only SQL console | FR23, FR25, NFR15 |
| 9 | `listener.py` | `LISTEN low_stock` / `row_change` → WebSocket | FR22, UC16 |
| 10 | `race_demo.py` | lost update without the lock vs. correct with `FOR UPDATE` | FR26, UC15 |

## Design decisions (chosen vs rejected)

| Decision | Rejected alternative and why |
|---|---|
| PostgreSQL | SQLite: no real row locks (`FOR UPDATE`), no `LISTEN/NOTIFY` |
| Row lock held while the robot picks, commit after | Decrement first, pick later: stock says "taken" before it is |
| Rules in triggers (`trg_status`, `trg_low_stock`) | Rules only in Python: a manual `UPDATE` in psql would bypass them |
| Low-stock trigger fires only when `OLD ≥ level AND NEW < level` | Fire whenever below level: one alert per pick while low (noise) |
| Partial index `WHERE status = 'QUEUED'` | Full index: grows with every shipped order the dispatcher never reads |
| `LISTEN/NOTIFY` for live tables | Polling: delay and wasted queries; notifications arrive only after COMMIT |
| `lock_timeout = 2s` + retry | Waiting forever: one stuck transaction would freeze a robot |

## Requirement → code → test

| ID | Code | Test (`tests/e3/test_e3_inventory.py`) |
|---|---|---|
| FR18 / NFR13 | `schema.sql` | `test_fr18_schema_is_3nf_with_foreign_keys` |
| FR19 / UC13 | `stock.py::allocate` | `test_fr19_insufficient_stock_is_409_and_unknown_product_422` |
| FR20 / FR24 / UC14 | `pick.py::PickTransaction` | `test_fr20_pick_transaction_decrements_and_logs_history` |
| FR21 | `pick.py::begin` (rollback), `stock.py::alternative_bin` | `test_nfr11_no_lost_update_last_unit` |
| FR22 / UC16 | `triggers.sql::trg_low_stock`, `listener.py` | `test_low_stock_trigger_fires_once_on_crossing` |
| FR23 / UC17 | `triggers.sql::trg_status` | `test_status_trigger_rejects_illegal_jump` |
| FR25 / NFR15 | `indexes.sql`, `repository.py::queued_tasks` | `test_nfr15_queued_tasks_survive_a_restart` |
| FR26 / NFR11 / UC15 | `race_demo.py::run`, `pick.py` | `test_fr26_race_demo_shows_lost_update_and_its_fix`, `test_nfr11_no_lost_update_last_unit` |
| — | `repository.py::read_only_query` | `test_sql_console_rejects_writes` |
