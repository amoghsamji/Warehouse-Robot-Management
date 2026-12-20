# Step-by-Step User & Operating Guide
## Intelligent Warehouse & Robot Management System
### Theme 3: Constraint-Based Timetable/Resource Scheduling System
**KLE Technological University · Department of Computer Science & Engineering**  
**Team No. 2:** Amogh, Chinmay, Pranav, Subhash  
**Project Guide:** Dr. Jayalaxmi G.N  
**Date:** 29-09-2026  

---

This document walks you through operating, testing, and verifying all four technical engines of the Intelligent Warehouse & Robot Management System.

---

## Table of Contents
1. [Prerequisites & System Setup](#1-prerequisites--system-setup)
2. [Launching the Backend Simulation Engine](#2-launching-the-backend-simulation-engine)
3. [Launching the Interactive Frontend Dashboard](#3-launching-the-interactive-frontend-dashboard)
4. [Testing Engine 1: Dispatch & Min-Heap Priority Queue](#4-testing-engine-1-dispatch--min-heap-priority-queue)
5. [Testing Engine 2: Path Planning, Cooperative A* & Wait-Die Deadlock](#5-testing-engine-2-path-planning-cooperative-a--wait-die-deadlock)
6. [Testing Engine 3: 3NF Database & Concurrency Race Condition Demo](#6-testing-engine-3-3nf-database--concurrency-race-condition-demo)
7. [Testing Engine 4: TCP Fleet Telemetry & Heartbeat Offline Failover](#7-testing-engine-4-tcp-fleet-telemetry--heartbeat-offline-failover)
8. [Running Automated Unit Tests (33 Passed)](#8-running-automated-unit-tests-33-passed)
9. [Troubleshooting & Verification](#9-troubleshooting--verification)

---

## 1. Prerequisites & System Setup

Ensure you have installed:
- **Python 3.10+** (Python 3.14 supported)
- **Node.js 18+** & **npm 9+**

Install backend dependencies:
```bash
pip install fastapi uvicorn websockets pydantic pytest
```

Install frontend dependencies:
```bash
cd frontend
npm install
```

---

## 2. Launching the Backend Simulation Engine

1. Open your terminal in the project root (`warehouse/`).
2. Run the Uvicorn FastAPI server:
   ```bash
   python -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8000 --reload
   ```
3. The server starts with:
   - **REST APIs**: `http://127.0.0.1:8000/api`
   - **Interactive API Docs (Swagger)**: `http://127.0.0.1:8000/docs`
   - **Live WebSocket Feed**: `ws://127.0.0.1:8000/ws/simulation`
   - **TCP Robot Socket Telemetry Server**: `127.0.0.1:9123`
   - **SQLite/PostgreSQL 3NF Database**: Initialized at `warehouse.db`

---

## 3. Launching the Interactive Frontend Dashboard

1. Open a second terminal window and navigate to `frontend/`:
   ```bash
   cd frontend
   npm run dev
   ```
2. Open your browser to:
   **`http://localhost:5173/`**

---

## 4. Testing Engine 1: Dispatch & Min-Heap Priority Queue

### Step 4.1: Inspect the Min-Heap
1. On the left sidebar, click the **E1** icon (**Dispatch & Priority Queue**).
2. The flyout panel displays:
   - **Average Time to Assign**: Tracks assignment latency ($\le 5\text{s}$ SLA met).
   - **Orders / Min**: Dispatched orders per minute.
   - **Fleet Utilisation %**: Percentage of active AMRs.
   - **Min-Heap Queue**: Displays all waiting orders sorted by:
     $$\text{Total Priority Score} = \text{Base Score (URGENT 1000 / ROUTINE 100)} + \text{Aging Boost}$$
3. Observe routine orders gaining an aging boost over time so they never starve (FR3, NFR3).

### Step 4.2: Dispatch a Same-Day URGENT Order
1. Click **"+ New Order"** on the top right navigation bar.
2. In the Order Portal Intake Form:
   - Select **Urgency Class**: `URGENT (Same-Day Delivery)`
   - Set **Deadline**: `15` minutes
   - Select product and quantity.
3. Click **Dispatch Order**.
4. Observe the order immediately leaping to the top of the Min-Heap ahead of older routine orders and being assigned to an idle robot (FR2, NFR1).

### Step 4.3: Monitor the Counting-Semaphore Dock Scheduler
1. Scroll down the **E1** panel to **Charging Dock Counting Semaphore (FR6)**.
2. Notice the $N=4$ docks (`DOCK-1` through `DOCK-4`).
3. Total occupancy is guaranteed to remain $\le 4$ at all times (NFR4). Robots needing charge beyond dock capacity enter the waiting queue.

---

## 5. Testing Engine 2: Path Planning, Cooperative A* & Wait-Die Deadlock

### Step 5.1: Run the 10x10 to 30x30 Benchmark Study
1. On the left sidebar, click the **E2** icon (**Path Planning & Deadlock**).
2. Click **"Run Benchmark Study"**.
3. The benchmark executes across 10x10, 20x20, and 30x30 grids (FR17, NFR9):
   - **Standard A***: Fast single-robot paths, but causes vertex and edge swap collisions in narrow corridors.
   - **Cooperative Space-Time A***: Guarantees **0 collisions** with space-time reservation table.

### Step 5.2: Test 5-Robot Intersection Crossing
1. On the top right of the canvas, click the **Intersect** test button (`Cpu` icon).
2. 5 robots start at opposite sides of the warehouse and navigate through the central intersection.
3. Notice that lower priority robots yield smoothly, waiting for higher priority robots to clear reserved space-time cells.
4. If a circular wait cycle forms, the **Wait-Die Deadlock Resolver** identifies the youngest robot via DFS cycle detection to yield and replan an A* detour (FR14, UC10).

---

## 6. Testing Engine 3: 3NF Database & Concurrency Race Condition Demo

### Step 6.1: Run the Concurrency Race Condition Test (FR26)
1. On the left sidebar, click the **E3** icon (**Inventory & 3NF Database**).
2. Click **"Trigger Race Condition Test"**.
3. Review the comparative test execution:
   - **Unprotected Run (Gate 0 AS-IS)**: Multiple concurrent workers attempt to claim the last unit in stock ($N=1$). Without locks, a race window allows multiple workers to read $1$ and decrement, producing negative/corrupted stock counts.
   - **Protected Run (E3 TO-BE)**: Row-level transaction lock (`SELECT ... FOR UPDATE` simulation) guarantees that exactly 1 worker claims the unit. All subsequent workers roll back safely with 0 stock corruption.

### Step 6.2: View 3NF Schema & Low-Stock Trigger Alerts
1. In the **E3** panel, inspect live inventory stock levels for all products across bins.
2. When a pick causes `quantity < reorder_level`, notice the SQLite trigger (`trg_low_stock_alert`) immediately creating a low-stock alert in the system alerts list (FR22, UC16).

---

## 7. Testing Engine 4: TCP Fleet Telemetry & Heartbeat Offline Failover

### Step 7.1: View TCP Socket Server Status
1. On the left sidebar, click the **E4** icon (**Fleet TCP & Heartbeat**).
2. Notice the TCP Telemetry Server is running on `127.0.0.1:9123`.
3. Simulated robot processes exchange JSON telemetry every 1.0 second over TCP (FR31, UC22).

### Step 7.2: Simulate Robot Heartbeat Failure (FR8, FR32, UC6, UC23)
1. In the **E4** panel, locate robot **R-101**.
2. Click **"Drop Heartbeat"**.
3. Within 3 seconds (3 missed heartbeats, NFR17):
   - The supervisor marks **R-101** as `OFFLINE`.
   - A warning alert appears: `Alert: Robot R-101 reported OFFLINE`.
   - Engine 1 is notified and reassigns any active order back to the priority queue with its original priority.
4. Click **"Restore Heartbeat"** to reconnect the robot.

---

## 8. Running Automated Unit Tests (33 Passed)

To execute all 33 unit tests validating the 4 technical engines:
```bash
python -m pytest backend/tests/ -v
```

All 33 tests pass with 100% success:
- `backend/tests/test_battery.py` (5 tests)
- `backend/tests/test_collision.py` (5 tests)
- `backend/tests/test_four_engines.py` (11 tests covering E1, E2, E3, E4)
- `backend/tests/test_orders.py` (4 tests)
- `backend/tests/test_pathfinding.py` (6 tests)
- `backend/tests/test_scenarios.py` (2 tests)

---

## 9. Troubleshooting & Verification

| Issue | Cause | Solution |
| :--- | :--- | :--- |
| Port 8000 already in use | Another backend instance is running | Kill previous process or run on port 8001: `python -m uvicorn backend.app.main:app --port 8001` |
| TCP Port 9123 busy | Previous socket hasn't released | Server safely continues operating; restart backend process |
| WebSocket Disconnected | Backend server not running | Start backend with Step 2 before launching frontend |
| Unique constraint on order_id | Multiple runs with same seed ID | The database automatically uses `INSERT OR REPLACE` to safely handle repeated test runs |
