# Requirements (FR / NFR / UC)

The authoritative wording of every requirement, carried over unchanged from the approved design (prototype README). Where each one is implemented and tested: [TRACEABILITY.md](TRACEABILITY.md).

> Owners: E1 Chinmay B Sabarad · E2 Amogh Samji · E3 Subhash Reddy · E4 Pranav K Chougule.
> Note: the database is PostgreSQL (FR18 originally said "PostgreSQL/SQLite").

## ENGINE 1: Order Dispatch & Resource Scheduling Engine (Objective 3)
*Decides which order runs next, on which robot, with which charging dock.*

- **Problem Solved (AS-IS vs TO-BE):**
  - *AS-IS (Gate 0):* Orders queued FIFO with no urgency signal; one robot picks per zone; first-come dock access.
  - *TO-BE (This Engine):* Urgency-ordered min-heap with anti-starvation aging; parallel greedy robot assignment; counting semaphore-guarded dock reservations.
- **Core Concepts:** Min-heap priority queue, dynamic aging (anti-starvation), greedy/bipartite matching, counting semaphore ($N$ docks), producer-consumer queue, strategy pattern.
- **Subjects Applied:** Design and Analysis of Algorithms (DAA), Operating Systems (OS), Discrete Mathematics, Object-Oriented Programming (OOP).

#### E1 Functional Requirements (FR1 – FR9)
| FR ID | Description | Priority |
| :--- | :--- | :---: |
| **FR1** | The system shall accept orders (items, quantities, urgency class, deadline) from the Order Portal and insert them into a priority queue (min-heap). | Mandatory |
| **FR2** | The system shall dispatch same-day (urgent) orders ahead of routine orders, ordering by deadline within the same urgency class. | Mandatory |
| **FR3** | The system shall apply aging to waiting routine orders so that they are not starved by urgent orders. | Mandatory |
| **FR4** | The system shall assign each pick task to an idle robot using greedy / bipartite matching on distance and battery level. | Mandatory |
| **FR5** | The system shall split a multi-item order into separate pick tasks when its items are stored in different locations. | Desirable |
| **FR6** | The system shall allocate charging docks through reservations guarded by a counting semaphore. | Mandatory |
| **FR7** | The system shall send a robot to charge when its battery falls below a set threshold (<20%) and exclude it from new tasks until charged. | Mandatory |
| **FR8** | The system shall reassign the task of a robot reported offline to another available robot with original priority. | Mandatory |
| **FR9** | The system shall record dispatch metrics: time to assign, orders assigned per minute and robot utilisation. | Desirable |

#### E1 Non-Functional Requirements (NFR1 – NFR5)
- **NFR1 (Performance):** Urgent (same-day) orders assigned within $\le 5\text{s}$ of intake.
- **NFR2 (Correctness):** 100% of dispatches follow heap order (urgency, deadline, aging).
- **NFR3 (Fairness):** Every routine order is dispatched within the configured aging bound.
- **NFR4 (Safety):** Charging dock occupancy $\le N$ (number of physical docks) at all times.
- **NFR5 (Scalability):** Queue push and extract-min scale in $O(\log n)$.

#### E1 Use Cases (UC1 – UC6)
- **UC1 (Submit Order):** Customer submits order $\to$ items checked against E3 database $\to$ priority computed $\to$ inserted into min-heap.
- **UC2 (Dispatch Next Order):** Extract min from heap $\to$ filter idle robots with battery $>20\%$ $\to$ match by distance/battery score $\to$ assign route via E2.
- **UC3 (Apply Aging to Waiting Orders):** Scheduler tick $\to$ waiting time checked $\to$ aging boost applied $\to$ min-heap re-ordered.
- **UC4 (Split Multi-Item Order):** Items grouped by location $\to$ separate pick tasks created $\to$ assigned to different robots in parallel.
- **UC5 (Reserve Charging Dock):** Robot battery $<20\%$ $\to$ acquires counting semaphore reservation $\to$ routes to dock. (If busy, waits in dock queue).
- **UC6 (Reassign Offline Robot Task):** Offline event received from E4 $\to$ task returned to head of priority queue $\to$ reassigned.

---

## ENGINE 2: Path Planning & Collision Avoidance Engine (Objectives 1 & 2)
*Moves every robot collision-free and deadlock-free across warehouse aisles.*

- **Problem Solved (AS-IS vs TO-BE):**
  - *AS-IS (Gate 0):* Single-robot shortest path only; no collision or congestion handling on shared aisles.
  - *TO-BE (This Engine):* Cooperative (space-time) A* with `(cell, timestep)` reservation table; Wait-For Graph (WFG) cycle detection + Wait-Die deadlock breaking.
- **Core Concepts:** Grid graph model, A* heuristic search, Dijkstra baseline, space-time reservation table, DFS cycle detection, Wait-Die resource ordering.
- **Subjects Applied:** DAA, Discrete Mathematics, Operating Systems, OOP.

#### E2 Functional Requirements (FR10 – FR17)
| FR ID | Description | Priority |
| :--- | :--- | :---: |
| **FR10** | The system shall model the warehouse floor as a grid graph (nodes = shelves/junctions, weighted edges = aisles). | Mandatory |
| **FR11** | The system shall compute single-robot shortest paths using A*, with Dijkstra as the baseline. | Mandatory |
| **FR12** | The system shall plan multi-robot paths with Cooperative (space-time) A* using a shared reservation table of (cell, time-step). | Mandatory |
| **FR13** | The system shall prevent vertex conflicts (same cell, same time) and edge conflicts (two robots swapping cells). | Mandatory |
| **FR14** | The system shall detect deadlocks as cycles in the wait-for graph and resolve them using a resource-ordering / wait-die rule. | Mandatory |
| **FR15** | The system shall replan a robot's path when it is blocked or its reported position differs from the plan. | Mandatory |
| **FR16** | The system shall release reservations as robots advance and publish paths and reservations to the dashboard. | Mandatory |
| **FR17** | The system shall compare A* and Cooperative A* (path length, compute time) on grids from 10×10 to 30×30. | Desirable |

#### E2 Non-Functional Requirements (NFR6 – NFR10)
- **NFR6 (Safety):** 0 collisions in any multi-robot run, verified against the reservation table.
- **NFR7 (Reliability):** 0 unresolved deadlocks – every reservation cycle detected via DFS and broken via Wait-Die.
- **NFR8 (Correctness):** Single-robot A* path length equals Dijkstra's on 100% of test grids.
- **NFR9 (Scalability):** Operates on grids from 10×10 up to 30×30 with responsive search.
- **NFR10 (Maintainability):** Pathfinding algorithms swappable via one Strategy interface (`ASTAR`, `COOPERATIVE_ASTAR`, `DIJKSTRA`).

#### E2 Use Cases (UC7 – UC12)
- **UC7 (Plan Collision-Free Route):** Dispatcher requests route $\to$ Cooperative A* searches space-time grid $\to$ cells reserved in table $\to$ route returned.
- **UC8 (Configure Warehouse Grid):** Admin configures layout (aisles, racks, docks) $\to$ connectivity validated $\to$ graph built.
- **UC9 (Update Reservations on Move):** Robot reports step $\to$ past reservations freed $\to$ remaining path reserved.
- **UC10 (Detect & Resolve Deadlock):** WFG cycle detected via DFS $\to$ Wait-Die rule selects younger/lower-priority robot $\to$ victim yields and replans detour.
- **UC11 (Replan Blocked Robot):** Blocked robot releases conflicting reservation $\to$ replans A* detour.
- **UC12 (Compare A* vs Cooperative A*):** Admin runs comparative benchmark on 10x10, 20x20, 30x30 $\to$ records time, path length, and collisions avoided.

---

## ENGINE 3: Inventory & Database Engine (Objective 4)
*Single source of truth ensuring data consistency and ACID transactional guarantees under concurrent picks.*

- **Problem Solved (AS-IS vs TO-BE):**
  - *AS-IS (Gate 0):* Quantity decremented after the pick with no locking; two robots can both "win" the last unit.
  - *TO-BE (This Engine):* Row-locked transactional decrement (`SELECT ... FOR UPDATE`) with atomic rollback; stock counts stay 100% correct.
- **Core Concepts:** 3NF relational schema, ACID transactions, row-level locking (`SELECT ... FOR UPDATE`), database triggers, B-tree indexes, foreign keys.
- **Subjects Applied:** Database Management Systems (DBMS), Operating Systems (Concurrency Control).

#### E3 Functional Requirements (FR18 – FR26)
| FR ID | Description | Priority |
| :--- | :--- | :---: |
| **FR18** | The system shall store products, bins, inventory, orders, order items, robots, tasks, charging docks and execution history in PostgreSQL/SQLite, normalised to 3NF. | Mandatory |
| **FR19** | The system shall check stock availability for every order item before the order is dispatched. | Mandatory |
| **FR20** | The system shall decrement stock inside a transaction using SELECT … FOR UPDATE row locking. | Mandatory |
| **FR21** | The system shall roll back a pick transaction when stock is insufficient and report the failure to the Dispatch Engine. | Mandatory |
| **FR22** | The system shall fire a low-stock trigger that records an alert when quantity falls below the reorder level. | Mandatory |
| **FR23** | The system shall maintain order and task status (Queued → Assigned → Picking → Picked → Shipped). | Mandatory |
| **FR24** | The system shall log robot execution history (robot, task, start / end time, path length) for analytics. | Mandatory |
| **FR25** | The system shall provide indexed queries for pending orders by priority and for history lookups. | Mandatory |
| **FR26** | The system shall demonstrate the race condition without locking and its fix with locking, as evidence. | Desirable |

#### E3 Non-Functional Requirements (NFR11 – NFR15)
- **NFR11 (Correctness):** 100% correct inventory counts under concurrent picks (no double-decrement of the last unit).
- **NFR12 (Reliability):** ACID transactions; zero partial updates after any failure.
- **NFR13 (Maintainability):** Normalized to 3NF; all relationships enforced by foreign keys.
- **NFR14 (Performance):** Indexed dispatcher and history lookups execute in $\le 200\text{ms}$.
- **NFR15 (Durability):** 100% of committed transactions persist across server restarts.

#### E3 Use Cases (UC13 – UC18)
- **UC13 (Check Stock Availability):** Order items checked before queueing $\to$ availability confirmed.
- **UC14 (Confirm Pick & Decrement Stock):** Pick confirmed $\to$ `BEGIN` $\to$ `SELECT ... FOR UPDATE` $\to$ decrement $\to$ `COMMIT`.
- **UC15 (Serialise Concurrent Picks):** Two concurrent transactions request same stock $\to$ second waits on lock $\to$ first commits $\to$ second re-reads updated quantity.
- **UC16 (Receive Low-Stock Alert):** Stock update fires trigger when `quantity < reorder_level` $\to$ inserts alert row $\to$ alert pushed to UI.
- **UC17 (Update Order/Task Status):** Status lifecycle transitions `Queued -> Assigned -> Picking -> Picked -> Shipped`.
- **UC18 (View Inventory & History):** Admin runs indexed queries on stock and execution history.

---

## ENGINE 4: Dashboard & Fleet Communication Engine (Objective 5)
*Connects human operators, browser portals, and robot processes in real time.*

- **Problem Solved (AS-IS vs TO-BE):**
  - *AS-IS (Gate 0):* No shared, live view of robot positions, paths or reservations; offline robots go unnoticed.
  - *TO-BE (This Engine):* Live 2D/3D grid pushed over WebSockets; TCP socket telemetry with 3-second heartbeat timeout detecting offline robots for immediate reassignment.
- **Core Concepts:** React SPA, HTML5 Canvas/SVG, WebSockets, REST APIs, TCP client-server sockets, heartbeat protocol, observer pattern.
- **Subjects Applied:** Web Technology, Computer Networks, Object-Oriented Programming.

#### E4 Functional Requirements (FR27 – FR34)
| FR ID | Description | Priority |
| :--- | :--- | :---: |
| **FR27** | The system shall provide an Order Portal to place orders (items, quantity, urgency) and track their status. | Mandatory |
| **FR28** | The system shall render a live 2D grid (Canvas/SVG) showing robot positions, planned paths and a reservation heatmap. | Mandatory |
| **FR29** | The system shall push telemetry, order status and alerts to the browser over WebSockets without page refresh. | Mandatory |
| **FR30** | The system shall expose REST APIs for CRUD operations on orders, robots, inventory and grid configuration. | Mandatory |
| **FR31** | The system shall run each robot as an independent process/thread that sends position, task-complete and battery telemetry to the Fleet Manager over TCP sockets as JSON messages. | Mandatory |
| **FR32** | The system shall exchange heartbeats with every robot and report a robot as offline after missed heartbeats (3 beats = ≤3s). | Mandatory |
| **FR33** | The system shall display alerts for low stock, robot offline, deadlock resolved and dock queueing. | Mandatory |
| **FR34** | The system shall show admin analytics: robot utilisation %, average pick time, orders per minute and A* vs Cooperative A* results. | Desirable |

#### E4 Non-Functional Requirements (NFR16 – NFR20)
- **NFR16 (Performance):** UI reflects robot movements within $\le 1\text{s}$ of telemetry event without page refresh.
- **NFR17 (Reliability):** Offline robots detected after 3 missed heartbeats (1s interval $\to$ $\le 3\text{s}$).
- **NFR18 (Reliability):** TCP transport ensures ordered, zero-loss telemetry delivery.
- **NFR19 (Usability):** Grid view remains readable up to 30×30 scale with robot badges and heatmap.
- **NFR20 (Maintainability):** REST and WebSocket APIs fully documented and testable independently of UI.

#### E4 Use Cases (UC19 – UC24)
- **UC19 (Place Order):** Customer fills Order Portal form $\to$ REST API validates $\to$ sent to E1 Dispatch Engine.
- **UC20 (Track Order Status):** Order status pushed live over WebSocket (`Queued -> Assigned -> Picking -> Picked -> Shipped`).
- **UC21 (View Live Grid):** Canvas grid continuously displays robot positions, paths, and space-time reservation heatmap.
- **UC22 (Send Robot Telemetry):** Simulated robot process streams JSON telemetry over TCP to Fleet Manager.
- **UC23 (Detect Offline Robot):** Heartbeat monitor detects 3 missed beats $\to$ robot marked OFFLINE $\to$ E1 reassigns tasks $\to$ alert shown.
- **UC24 (View Fleet Analytics):** Admin reviews robot utilisation, orders/min, pick latency, and A* vs CA* benchmarks.
