# Algorithm runs (production code) · 2026-11-22 17:24

## E2 single-robot search on the 30x30 layout (12 racks, 768 free cells)

| Start → goal | Algorithm | Path length | Cells expanded | ms |
|---|---|---|---|---|
| (0, 0) → (29, 29) | astar | 58 | 59 | 0.17 |
| (0, 0) → (29, 29) | dijkstra | 58 | 768 | 1.59 |
| (0, 0) → (29, 29) | greedy | 58 | 59 | 0.12 |
| (0, 0) → (29, 29) | bfs | 58 | 768 | 1.04 |
| (1, 16) → (5, 22) | astar | 10 | 29 | 0.08 |
| (1, 16) → (5, 22) | dijkstra | 10 | 111 | 0.22 |
| (1, 16) → (5, 22) | greedy | 22 | 49 | 0.10 |
| (1, 16) → (5, 22) | bfs | 10 | 111 | 0.15 |

## E2 Cooperative A*: crossing example (small_10x10)

```text
R1 (urgent, planned first): t0(6, 0) t1(6, 1) t2(6, 2) t3(6, 3) t4(6, 4) t5(6, 5) t6(6, 6) t7(6, 7) t8(6, 8) t9(6, 9)
R2:                         t0(1, 5) t1(2, 5) t2(3, 5) t3(4, 5) t4(5, 5) t5(5, 5) t6(6, 5) t7(7, 5) t8(8, 5)
R2 waits: 1 reason: [{'t': 5, 'cell': [6, 5], 'held_by': 'R1'}] 
```

## E2 deadlock detection + wait-die

```text
wait-for graph: {'R1': 'R2', 'R2': 'R1', 'R3': None} → cycle: ['R1', 'R2'] → victim (youngest): R2 
```

## E1 min-heap order (score, deadline, seq)

```text
pushed: #1 routine (60, 500), #2 same-day (0, 900), #3 same-day (0, 300)
popped: [3, 2, 1] 
aging: routine created 31 s ago (1 s = 1 min): -2.0 < fresh same-day: 0.0 
```
