# E1 · Dispatch & Scheduling

**Owner:** Chinmay B Sabarad · **Subject:** Operating Systems
**Requirements:** FR1–FR9 · NFR1–NFR5 · UC1–UC6

E1 is the **hub**. It decides which order runs next, on which robot, and with which charging
dock. It asks E3 for stock and pick transactions and E2 for routes; E2 and E3 never talk to
each other directly.

## Inputs and outputs

| In | Out |
|---|---|
| `POST /api/orders` → `Dispatcher.submit()` | heap entries, `queue` / `order_status` / `dispatch_decision` events |
| a robot becomes free, goes offline, finishes charging | `FleetRouter.plan()` calls (E2), `PickTransaction` (E3), `charge` messages (E4) |

## Read the files in this order

| # | File | What it holds | Requirement |
|---|---|---|---|
| 1 | `queue.py` | Binary min-heap of `(score, deadline, seq, task_id)`; lazy removal; O(log n) | FR1, FR2, NFR2, NFR5 |
| 2 | `aging.py` | `score = base − 2 × minutes_waited`; `aging_tick()` re-scores + heapify every 5 s | FR3, NFR3, UC3 |
| 3 | `matcher.py` | `GreedyMatcher`: cost = Manhattan + 0.1 × (100 − battery); Strategy interface | FR4, FR7, UC2 |
| 4 | `splitter.py` | One task per bin, grouped by zone → parallel robots | FR5, UC4 |
| 5 | `battery.py` | < 20 % → charge, leave at 95 % | FR7 |
| 6 | `docks.py` | `BoundedSemaphore(N)` + lock; FIFO waiting, no spinning; `release()` = V() | FR6, NFR4, UC5 |
| 7 | `dispatcher.py` | Producer–consumer with a condition variable; task lifecycle; offline requeue | FR1–FR8, UC1–UC6 |
| 8 | `metrics.py` | Time to assign, orders/min, utilisation, pick time | FR9 |

## How one order flows through E1

1. **Producer:** `submit()` runs the E3 stock check (`allocate`), stores the order and its
   tasks in one transaction, gives each task the key `(score, deadline, seq)` and pushes it on
   the heap, then `notify_all()` on the condition variable.
2. **Consumer:** `_consumer()` sleeps in `cond.wait_for(ready)` until there is a ready task
   **and** a free robot. Then `_dispatch_round()` pops the smallest key, ranks robots with the
   greedy cost, and calls E2 **once**, for the winner only.
3. `on_tick()` moves each robot's task along: arrive at bin → E3 `PickTransaction.begin()`
   (row lock) → pick for 3 ticks → `commit()` → route to the pack station → `DONE` → home.
4. **Battery:** an idle robot under 20 % runs `_charge()`: `await docks.acquire()` (P) and
   drives to the dock; when charged, `docks.release()` (V) wakes the next robot in the queue.
5. **Failure (UC6):** E4 reports a robot OFFLINE → its pick transaction is rolled back and its
   task is pushed back **with its original key** (FR8), so it keeps its place in line.

## Design decisions (chosen vs rejected)

| Decision | Rejected alternative and why |
|---|---|
| Min-heap with key `(score, deadline, seq)` | Sorted list: O(n) insert; plain FIFO: no urgency (the AS-IS problem) |
| `seq` from `itertools.count()` | Comparing Order objects on ties: slow and can raise `TypeError` |
| Aging with periodic heapify (O(n) every 5 s) | Re-keying on every change: O(n log n) churn for no visible gain |
| Greedy matching, real route only for the winner | One A* per robot per order: N times the planning work |
| Hungarian matcher kept as a future Strategy | Building it now: batch-optimal but O(n³) and harder to explain |
| Counting semaphore + lock for docks | A busy-wait loop checking for a free dock: burns CPU, no FIFO fairness |
| Condition variable (producer–consumer) | Polling the queue every tick: wasted work and slower reaction |
| Requeue with the original key | Re-inserting as a new order: the customer loses their place |

## Requirement → code → test

| ID | Code | Test |
|---|---|---|
| FR1 / UC1 | `dispatcher.py::submit` | `tests/integration::test_order_flows_from_queue_to_shipped` |
| FR2 / NFR2 | `queue.py::TaskQueue` | `tests/e1::test_nfr2_heap_pops_in_key_order_with_fifo_ties`, `test_fr2_same_day_before_routine_then_deadline`, `tests/integration::test_nfr2_dispatch_follows_heap_order` |
| FR3 / NFR3 / UC3 | `aging.py::score`, `aging_tick` | `tests/e1::test_fr3_*`, `tests/integration::test_nfr3_routine_served_within_aging_bound` |
| FR4 / FR7 / UC2 | `matcher.py::GreedyMatcher` | `tests/e1::test_fr4_greedy_cost_prefers_near_and_charged_robots`, `test_fr7_low_battery_and_busy_robots_are_excluded` |
| FR5 / UC4 | `splitter.py::split_by_zone` | `tests/e1::test_fr5_split_groups_items_by_zone` |
| FR6 / NFR4 / UC5 | `docks.py::DockPool` | `tests/e1::test_nfr4_dock_occupancy_never_exceeds_n`, `test_fr6_waiting_robot_is_woken_by_release`, `tests/integration::test_nfr4_dock_occupancy_never_exceeds_n` |
| FR8 / UC6 | `dispatcher.py::on_robot_offline`, `_requeue` | `tests/integration::test_nfr17_offline_detected_within_3s_and_task_requeued` |
| NFR5 | `queue.py` (heapq) | `tests/e1::test_nfr5_lazy_remove_and_requeue_with_original_key` |
| FR9 | `metrics.py::Metrics` | `GET /api/metrics` (`tests/e4/test_api.py`) |
