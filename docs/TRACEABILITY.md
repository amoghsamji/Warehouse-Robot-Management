# Traceability: requirement → code → test

Paths are under `backend/app/engines/` unless they start with `database/`, `frontend/` or `core/` (`backend/app/core/`).
Test files: `t/e1` = `backend/tests/e1/test_e1_dispatch.py`, `t/e2` = `backend/tests/e2/test_e2_path_planning.py`,
`t/e3` = `backend/tests/e3/test_e3_inventory.py`, `t/e4p` = `backend/tests/e4/test_fleet_protocol.py`,
`t/e4a` = `backend/tests/e4/test_api.py`, `t/int` = `backend/tests/integration/test_end_to_end.py`, `vitest` = `frontend/src/store/useStore.test.ts`.
"Demo" means it is shown live by a scenario or page rather than asserted by a unit test.

## Functional requirements

| ID | Requirement (short) | Code (file :: function) | Test / evidence |
|---|---|---|---|
| FR1 | Accept orders into a min-heap | `e1_dispatch/dispatcher.py::Dispatcher.submit`, `e1_dispatch/queue.py::TaskQueue.push` | t/int `test_order_flows_from_queue_to_shipped` |
| FR2 | Same-day before routine, then deadline | `e1_dispatch/queue.py::TaskQueue` (key `(score, deadline, seq)`) | t/e1 `test_fr2_same_day_before_routine_then_deadline` |
| FR3 | Aging against starvation | `e1_dispatch/aging.py::score`, `aging_tick` | t/e1 `test_fr3_aging_lets_a_routine_task_overtake_a_new_same_day_task`, `test_fr3_aging_tick_rebuilds_heap` |
| FR4 | Greedy matching on distance + battery | `e1_dispatch/matcher.py::GreedyMatcher.match` | t/e1 `test_fr4_greedy_cost_prefers_near_and_charged_robots` |
| FR5 | Split multi-item orders | `e1_dispatch/splitter.py::split_by_zone`, `dispatcher.py::submit` | t/e1 `test_fr5_split_groups_items_by_zone` |
| FR6 | Docks via counting semaphore | `e1_dispatch/docks.py::DockPool.acquire / release` | t/e1 `test_fr6_waiting_robot_is_woken_by_release`; scenario `dock_contention` |
| FR7 | Charge below 20 %, excluded from tasks | `e1_dispatch/battery.py::needs_charge`, `matcher.py::eligibility` | t/e1 `test_fr7_low_battery_and_busy_robots_are_excluded` |
| FR8 | Reassign offline robot's task, original priority | `e1_dispatch/dispatcher.py::on_robot_offline`, `_requeue` | t/int `test_nfr17_offline_detected_within_3s_and_task_requeued` |
| FR9 | Dispatch metrics | `e1_dispatch/metrics.py::Metrics` | `GET /api/metrics`; Analytics page |
| FR10 | Grid graph model | `e2_path_planning/grid.py::Grid.load`, `neighbours` | t/e2 `test_fr10_layout_loads_and_is_connected` |
| FR11 | A* with Dijkstra baseline | `e2_path_planning/astar.py::search`, `baselines.py::dijkstra` | t/e2 `test_nfr8_astar_equals_dijkstra_length`, `test_fr11_astar_expands_far_fewer_cells_than_dijkstra_on_the_warehouse` |
| FR12 | Cooperative space-time A* with (cell, t) table | `e2_path_planning/cooperative_astar.py::plan`, `reservations.py::ReservationTable` | t/e2 `test_fr13_vertex_conflict_forces_a_wait`, `test_nfr6_zero_collisions_4_and_8_robots_300_ticks` |
| FR13 | Prevent vertex and swap conflicts | `reservations.py::is_free`, `swap_free`; `cooperative_astar.py::plan` | t/e2 `test_fr13_vertex_conflict_forces_a_wait`, `test_fr13_swap_conflict_rejected`; scenario `head_on` |
| FR14 | Deadlock = wait-for cycle, resolved by wait-die | `e2_path_planning/deadlock.py::find_cycle`, `choose_victim`; `fleet_router.py::_break_deadlock` | t/e2 `test_fr14_cycle_detected_and_youngest_yields`, `test_fr14_dead_end_deadlock_is_broken_by_wait_die`; t/int `test_fr14_deadlock_scenario_really_creates_a_cycle` |
| FR15 | Replan when blocked or off-plan | `e2_path_planning/replanner.py::replan`, `fleet_router.py::after_moves`, `stopped` | t/e2 `test_uc11_wait_in_place_when_no_path`; scenario `robot_failure` (paused/killed robots) |
| FR16 | Release bookings, publish paths + reservations | `reservations.py::release_until`, `flush_diff`; `fleet_router.py::plan` (`path` event) | t/e2 `test_fr16_release_until_frees_past_bookings`; vitest reservation diff test |
| FR17 | Compare A* vs CA* on 10×10–30×30 | `e2_path_planning/benchmark.py::run`; `frontend/src/pages/AlgorithmLab.tsx` | t/e2 `test_fr17_benchmark_cas_has_zero_conflicts`, `test_fr17_greedy_can_return_a_longer_path` |
| FR18 | 3NF schema in PostgreSQL | `database/schema.sql`, `e3_inventory/seed.py` | t/e3 `test_fr18_schema_is_3nf_with_foreign_keys` |
| FR19 | Stock check before dispatch | `e3_inventory/stock.py::allocate` | t/e3 `test_fr19_insufficient_stock_is_409_and_unknown_product_422`; t/e4a `test_api_409_insufficient_stock` |
| FR20 | Decrement with SELECT … FOR UPDATE | `e3_inventory/pick.py::PickTransaction.begin / commit` | t/e3 `test_fr20_pick_transaction_decrements_and_logs_history` |
| FR21 | Roll back on insufficient stock, report to E1 | `pick.py::begin` (ROLLBACK), `e1_dispatch/dispatcher.py::_pick_failed`, `stock.py::alternative_bin` | t/e3 `test_nfr11_no_lost_update_last_unit`; scenario `last_unit` (live re-route) |
| FR22 | Low-stock trigger + alert | `database/triggers.sql::trg_low_stock`, `e3_inventory/listener.py` | t/e3 `test_low_stock_trigger_fires_once_on_crossing` |
| FR23 | Order/task status lifecycle | `database/triggers.sql::trg_status`, `allowed_transition`; `dispatcher.py::_sync_order` | t/e3 `test_status_trigger_rejects_illegal_jump`; t/int (timeline QUEUED→…→SHIPPED) |
| FR24 | Execution history | `pick.py::commit` (INSERT execution_history), `repository.py::history` | t/e3 `test_fr20_pick_transaction_decrements_and_logs_history` |
| FR25 | Indexed queries | `database/indexes.sql`, `repository.py::queued_tasks`, `history` | t/e3 `test_nfr15_queued_tasks_survive_a_restart` |
| FR26 | Race condition demo with and without locking | `e3_inventory/race_demo.py::run`; Database page | t/e3 `test_fr26_race_demo_shows_lost_update_and_its_fix` |
| FR27 | Order portal + tracking | `frontend/src/pages/Orders.tsx`; `e4_comms/rest/orders.py` | t/e4a `test_api_201_order_created`; demo |
| FR28 | Live 2D grid with paths and heatmap | `frontend/src/components/plan/PlanView.tsx`, `components/twin/TwinScene.ts` | demo (Operations page, 2D plan toggle) |
| FR29 | Push over WebSocket, no refresh | `e4_comms/ws/hub.py::Hub`, `frontend/src/lib/ws.ts`, `store/useStore.ts` | t/e4a `test_fr29_websocket_sends_snapshot_then_changes`; vitest |
| FR30 | REST APIs | `e4_comms/rest/*.py` | t/e4a (201/409/422/404 tests) |
| FR31 | Robots as processes, TCP JSON telemetry | `e4_comms/robots/robot_process.py`, `tcp/fleet_server.py`, `robots/supervisor.py` | t/e4p `test_fr31_robots_follow_timed_path_over_tcp[process]` |
| FR32 | Heartbeats, offline after 3 misses | `e4_comms/tcp/heartbeat.py::HeartbeatMonitor` | t/e4p `test_nfr17_killed_process_detected_offline_within_3s` |
| FR33 | Alerts (low stock, offline, deadlock, dock queue) | `core/events.py::EventBus` + `alert` pushes; `frontend/.../lists.tsx::EventLog` | demo (event log, E3 lens alerts) |
| FR34 | Admin analytics incl. A* vs CA* | `frontend/src/pages/Analytics.tsx`, `AlgorithmLab.tsx` (benchmark tab) | demo |

## Non-functional requirements

| ID | Requirement (short) | Code | Test / evidence |
|---|---|---|---|
| NFR1 | Urgent order assigned ≤ 5 s | `dispatcher.py` (condition variable wakes immediately) | t/int `test_order_flows_from_queue_to_shipped` (assign in < 1 s); Analytics "avg time to assign" |
| NFR2 | 100 % dispatches follow heap order | `queue.py`, `dispatcher.py::_dispatch_round` | t/e1 `test_nfr2_heap_pops_in_key_order_with_fifo_ties`; t/int `test_nfr2_dispatch_follows_heap_order` |
| NFR3 | Routine served within aging bound | `aging.py` | t/int `test_nfr3_routine_served_within_aging_bound` |
| NFR4 | Dock occupancy ≤ N | `docks.py::DockPool` | t/e1 `test_nfr4_dock_occupancy_never_exceeds_n`; t/int `test_nfr4_dock_occupancy_never_exceeds_n` |
| NFR5 | O(log n) queue operations | `queue.py` (heapq) | t/e1 `test_nfr5_lazy_remove_and_requeue_with_original_key` |
| NFR6 | 0 collisions | `cooperative_astar.py`, `fleet_router.py::pre_tick`, `collision_checker.py` | t/e2 `test_nfr6_zero_collisions_4_and_8_robots_300_ticks`, `test_nfr6_plain_astar_mode_does_collide`; t/int (collisions == 0) |
| NFR7 | 0 unresolved deadlocks | `deadlock.py`, `fleet_router.py::_break_deadlock` | t/e2 `test_fr14_dead_end_deadlock_is_broken_by_wait_die`; t/int `test_fr14_deadlock_scenario_really_creates_a_cycle` |
| NFR8 | A* length = Dijkstra length | `astar.py::search` (consistent heuristic) | t/e2 `test_nfr8_astar_equals_dijkstra_length` (60 random grids) |
| NFR9 | 10×10 to 30×30 grids | `grid.py`, `benchmark.py` | t/e2 `test_fr17_benchmark_cas_has_zero_conflicts` |
| NFR10 | Strategy pattern, runtime switch | `planner.py::PLANNERS`, `fleet_router.py::set_strategy` | t/e4a `test_nfr10_strategy_switch_at_runtime` |
| NFR11 | No double-decrement of the last unit | `pick.py` (FOR UPDATE) | t/e3 `test_nfr11_no_lost_update_last_unit` |
| NFR12 | ACID, no partial updates | `pick.py::commit` (one transaction), `repository.py::create_order` | t/e3 `test_fr20_pick_transaction_decrements_and_logs_history` |
| NFR13 | 3NF + foreign keys | `database/schema.sql` | t/e3 `test_fr18_schema_is_3nf_with_foreign_keys` |
| NFR14 | Indexed lookups ≤ 200 ms | `database/indexes.sql` (partial index on queued orders, history index) | no automated timing test yet; check with `EXPLAIN ANALYZE` in the Database page console |
| NFR15 | Committed data survives restart | PostgreSQL; `repository.py::queued_tasks` | t/e3 `test_nfr15_queued_tasks_survive_a_restart` |
| NFR16 | UI reflects changes ≤ 1 s | `ws/hub.py` (push on change), `ws.ts` | demo (changes appear on the next tick, 500 ms) |
| NFR17 | Offline detected ≤ 3 s | `tcp/heartbeat.py` | t/e4p `test_nfr17_killed_process_detected_offline_within_3s`; t/int `test_nfr17_offline_detected_within_3s_and_task_requeued` |
| NFR18 | Ordered, lossless telemetry | TCP + `fleet_server.py` | t/e4p `test_nfr18_malformed_line_is_discarded_not_fatal` |
| NFR19 | 30×30 grid readable | `PlanView.tsx`, `TwinScene.ts` (labels, legend) | demo |
| NFR20 | APIs documented and testable without UI | FastAPI `/docs`; `docs/API.md` | t/e4a (whole file runs without a browser) |

## Use cases

| UC | Code | Evidence |
|---|---|---|
| UC1 Submit order | `dispatcher.py::submit` | t/int `test_order_flows_from_queue_to_shipped` |
| UC2 Dispatch next order | `dispatcher.py::_dispatch_round` | t/int `test_nfr2_dispatch_follows_heap_order` |
| UC3 Apply aging | `aging.py::aging_tick` | t/e1 `test_fr3_aging_tick_rebuilds_heap` |
| UC4 Split multi-item order | `splitter.py` | t/e1 `test_fr5_split_groups_items_by_zone` |
| UC5 Reserve charging dock | `docks.py`, `dispatcher.py::_charge` | scenario `dock_contention`; t/int `test_nfr4_dock_occupancy_never_exceeds_n` |
| UC6 Reassign offline robot's task | `dispatcher.py::on_robot_offline` | t/int `test_nfr17_offline_detected_within_3s_and_task_requeued` |
| UC7 Plan collision-free route | `fleet_router.py::plan` | t/e2 `test_nfr6_zero_collisions_4_and_8_robots_300_ticks` |
| UC8 Configure grid | `grid.py::validate_connectivity`, `rest/control.py::put_grid` | t/e2 `test_uc8_disconnected_layout_is_rejected`; t/e4a `test_uc8_api_rejects_disconnected_layout` |
| UC9 Update reservations on move | `fleet_router.py::after_moves`, `reservations.py::release_until` | t/e2 `test_fr16_release_until_frees_past_bookings` |
| UC10 Detect & resolve deadlock | `deadlock.py`, `fleet_router.py::_break_deadlock` | t/int `test_fr14_deadlock_scenario_really_creates_a_cycle` |
| UC11 Replan blocked robot | `replanner.py::wait_in_place`, `replan` | t/e2 `test_uc11_wait_in_place_when_no_path` |
| UC12 Compare A* vs CA* | `benchmark.py::run`, Algorithm Lab tab 4 | t/e2 `test_fr17_benchmark_cas_has_zero_conflicts` |
| UC13 Check stock | `stock.py::allocate` | t/e3 `test_fr19_insufficient_stock_is_409_and_unknown_product_422` |
| UC14 Confirm pick & decrement | `pick.py::PickTransaction` | t/e3 `test_fr20_pick_transaction_decrements_and_logs_history` |
| UC15 Serialise concurrent picks | `pick.py` (FOR UPDATE) | t/e3 `test_nfr11_no_lost_update_last_unit` |
| UC16 Low-stock alert | `triggers.sql::trg_low_stock`, `listener.py` | t/e3 `test_low_stock_trigger_fires_once_on_crossing` |
| UC17 Update status | `triggers.sql::trg_status`, `dispatcher.py::_sync_order` | t/e3 `test_status_trigger_rejects_illegal_jump` |
| UC18 View inventory & history | `repository.py::inventory`, `history`; Inventory, Robots pages | t/e4a (REST); demo |
| UC19 Place order | `pages/Orders.tsx`, `rest/orders.py::create_order` | t/e4a `test_api_201_order_created` |
| UC20 Track order status | `order_status` WS message, `pages/Orders.tsx` | t/int (timeline); demo |
| UC21 View live grid | `pages/Operations.tsx`, `PlanView.tsx`, `TwinScene.ts` | demo |
| UC22 Send robot telemetry | `robot_process.py`, `fleet_server.py` | t/e4p `test_fr31_robots_follow_timed_path_over_tcp` |
| UC23 Detect offline robot | `heartbeat.py`, `core/simulation.py::_on_offline` | t/e4p, t/int NFR17 tests |
| UC24 View fleet analytics | `pages/Analytics.tsx` | demo |

## Additional behaviour (final refinement)

| Feature | Code | Test |
|---|---|---|
| Restock = robot trip INBOX → bin, stock rises on arrival | `e1_dispatch/dispatcher.py::request_restock`, `_start_putaways`, `_putaway_step`; `rest/inventory.py::restock` | t/int `test_restock_is_a_robot_trip_from_inbox_to_the_bin` |
| Readable views PRODUCT → LOCATION → STOCK → ORDER → ROBOT TASK | `e3_inventory/repository.py::VIEWS`, `view`; `frontend/src/components/common/LiveView.tsx` | t/int `test_readable_views_join_product_location_stock_order_task` |
| 11-step automatic order workflow shown live | `frontend/src/components/common/OrderWorkflow.tsx` (derived from task status + robot mission) | demo (Orders, Dashboard) |
| 12-rack layout R01–R12 with INBOX / OUTBOX / CHARGING STATION | `backend/data/layouts/generate_layouts.py`, `e2_path_planning/grid.py::racks`, `areas` | t/e2 `test_fr10_layout_loads_and_is_connected` |
| Scenario reset restores Cooperative A*; head-on shows a real swap | `core/simulation.py::reset`, `scenarios/library.py::head_on` | t/int `test_nfr6_scenario_reset_restores_cooperative_astar`, `test_fr13_head_on_scenario_has_no_collision` |
