# Demo script (8–10 minutes)

**Before the session:** start PostgreSQL (`docker compose up -d db`), the backend
(`python -m app` in `backend/`) and the frontend (`npm run dev` in `frontend/`), open
`http://localhost:5173`, press `F11`. Pick **Scenario… → Rush hour** once to warm up, then **Reset**.

| Time | Who | Click | Say |
|---|---|---|---|
| 0:00 | Pranav (E4) | Dashboard, drag to rotate | "This is the live warehouse: 12 racks, 4 robots. Orders leave through OUTBOX, stock arrives at INBOX, robots charge at the CHARGING STATION. Each robot is a separate operating-system process talking TCP; every change is pushed over one WebSocket." |
| 0:45 | Pranav | Click rack **R05** | "Rack, shelf, product, quantity: open any rack and you see every shelf and slot, live from PostgreSQL." |
| 1:00 | Pranav | **Orders → Receive a sample order → Confirm order** | "The user only confirms the item list. From here everything is automatic: stock check, locations, tasks, robot, route, pick, inventory update, OUTBOX. Watch the 11 steps tick off, each tagged with the engine doing it." |
| 1:30 | Chinmay (E1) | **Scenario → Rush hour**, press `1` | "Twelve orders arrive in ten seconds. This is our min-heap, drawn as the real heap array: same-day orders have score 0, routine 60. Watch the routine order's score fall: that's aging, so it can't starve." |
| 2:30 | Chinmay | Point at **Last dispatch decision** | "For each order we score every robot: Manhattan distance plus 0.1 × missing battery. Busy or low robots are excluded and the table says why. Only the winner gets a real route." |
| 3:00 | Amogh (E2) | Press `2`, click a moving robot | "E2 plans with Cooperative A*. This timeline is the reservation table: rows are robots, columns are ticks, every cell is a booked (row, col). Purple is a WAIT, a legal move in space-time A*." |
| 3:45 | Amogh | **Scenario → Crossing**, then **Algorithm Lab → tab 2** | "Our worked example: R1 and R2 reach (6,5) at tick 5. R1 is urgent and plans first; R2's vertex check fails, so it waits exactly one tick. Zero collisions." |
| 4:30 | Amogh | **Algorithm Lab → tab 1 → Corner to corner**, then **Greedy trap** | "Same production code, tracing on. A* expands 59 cells, Dijkstra 768, same 58-step path. Greedy trap: Greedy runs along a rack, 22 steps instead of 10." |
| 5:15 | Amogh | **Scenario → Deadlock + wait-die**, press `2` | "Two robots in a dead-end aisle wait for each other: a cycle in the wait-for graph. Wait-die picks the younger, R2, which steps aside; R1 drives out; R2 resumes." |
| 6:00 | Amogh | **Scenario → A\* vs CA\*** | "Plain A* ignores other robots: the checker flags real collisions in red. One click back to Cooperative A*: zero." |
| 6:30 | Subhash (E3) | **Database** page (Product → Location & stock → Order → Robot task) | "Each pick is one transaction: SELECT … FOR UPDATE locks the row while the robot picks, then UPDATE and COMMIT. The views join our normalized tables into plain language; rows flash because PostgreSQL itself notifies us." |
| 7:15 | Subhash | **Database → Run the race** | "Two connections, one last unit. Without the lock both commit and we sold two items we didn't have. With FOR UPDATE, B waits, re-reads zero and rolls back." |
| 8:00 | Chinmay | **Scenario → Dock contention**, press `1` | "Three robots under 20 % and two docks. The semaphore count goes 2, 1, 0; R3 waits without spinning; when a robot leaves, V() wakes it." |
| 8:45 | Pranav | **Scenario → Robot failure** (R3 is killed at tick 6) | "We kill R3's process. Three missed heartbeats, under 3 seconds, and it's OFFLINE. E1 requeues its task with its original priority and another robot takes it." |
| 9:30 | All | **Analytics**, then **About** | "Utilisation, throughput, pick time, zero collisions. Each of us owns one engine folder; the README in each folder is the walkthrough." |

**If something goes wrong:** **Reset** re-seeds the database and respawns the robots
(t = 0). Every scenario is deterministic, so it can simply be run again.
