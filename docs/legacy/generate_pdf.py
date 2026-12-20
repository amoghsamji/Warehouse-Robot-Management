import subprocess
import os

html_content = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<title>Intelligent Warehouse & Robot Management System - Technical Architecture & Defense Guide</title>
<style>
  @page {
    size: A4;
    margin: 18mm 16mm 18mm 16mm;
    @bottom-right {
      content: counter(page);
    }
  }
  body {
    font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Helvetica, Arial, sans-serif;
    color: #1e293b;
    line-height: 1.5;
    font-size: 10pt;
    background: #ffffff;
  }
  h1, h2, h3, h4 {
    color: #0f172a;
    font-weight: 800;
    margin-top: 1.2em;
    margin-bottom: 0.4em;
    page-break-after: avoid;
  }
  h1 {
    font-size: 17pt;
    color: #be123c;
    border-bottom: 2px solid #be123c;
    padding-bottom: 4px;
    margin-top: 1.6em;
  }
  h2 {
    font-size: 13pt;
    color: #0f172a;
    border-bottom: 1px solid #e2e8f0;
    padding-bottom: 3px;
  }
  h3 {
    font-size: 11pt;
    color: #334155;
  }
  p {
    margin-top: 0;
    margin-bottom: 0.6em;
    text-align: justify;
  }
  .cover-banner {
    background: linear-gradient(135deg, #881337 0%, #0f172a 100%);
    color: white;
    padding: 24px;
    border-radius: 12px;
    margin-bottom: 20px;
    text-align: center;
  }
  .cover-banner h1 {
    color: #ffffff;
    border-bottom: none;
    font-size: 20pt;
    margin: 6px 0;
  }
  .cover-banner p {
    color: #fecdd3;
    font-size: 11pt;
    text-align: center;
    margin: 0;
  }
  .badge-inst {
    display: inline-block;
    background: rgba(255, 255, 255, 0.15);
    padding: 3px 10px;
    border-radius: 20px;
    font-size: 9pt;
    font-weight: 700;
    letter-spacing: 0.5px;
    margin-bottom: 6px;
  }
  .meta-grid {
    display: grid;
    grid-template-columns: 1fr 1fr;
    gap: 12px;
    background: #f8fafc;
    border: 1px solid #e2e8f0;
    border-radius: 8px;
    padding: 12px 16px;
    margin-bottom: 20px;
    font-size: 9.5pt;
  }
  .meta-grid strong {
    color: #0f172a;
  }
  .callout {
    background: #f8fafc;
    border-left: 4px solid #be123c;
    padding: 10px 14px;
    margin: 12px 0;
    border-radius: 0 8px 8px 0;
    font-size: 9.5pt;
  }
  .callout-title {
    font-weight: bold;
    color: #be123c;
    margin-bottom: 4px;
  }
  .qa-box {
    background: #ffffff;
    border: 1px solid #cbd5e1;
    border-left: 4px solid #0284c7;
    border-radius: 0 8px 8px 0;
    padding: 10px 14px;
    margin: 10px 0;
    font-size: 9.5pt;
    page-break-inside: avoid;
  }
  .qa-q {
    font-weight: 800;
    color: #0369a1;
    margin-bottom: 4px;
  }
  .qa-a {
    color: #334155;
  }
  table {
    width: 100%;
    border-collapse: collapse;
    margin: 12px 0;
    font-size: 9pt;
  }
  th, td {
    padding: 7px 10px;
    border: 1px solid #cbd5e1;
    text-align: left;
  }
  th {
    background-color: #0f172a;
    color: #ffffff;
    font-weight: bold;
  }
  tr:nth-child(even) {
    background-color: #f8fafc;
  }
  code {
    background: #f1f5f9;
    padding: 2px 4px;
    border-radius: 4px;
    font-family: "JetBrains Mono", Consolas, monospace;
    font-size: 8.5pt;
    color: #be123c;
  }
  ul, ol {
    margin-top: 0;
    margin-bottom: 0.6em;
    padding-left: 20px;
  }
  li {
    margin-bottom: 3px;
  }
  .page-break {
    page-break-before: always;
  }
</style>
</head>
<body>

<div class="cover-banner">
  <div class="badge-inst">KLE TECHNOLOGICAL UNIVERSITY · DEPT. OF COMPUTER SCIENCE & ENGINEERING</div>
  <h1>INTELLIGENT WAREHOUSE & ROBOT MANAGEMENT SYSTEM</h1>
  <p><strong>Theme 3: Constraint-Based Timetable/Resource Scheduling System</strong></p>
  <p style="font-size: 9pt; margin-top: 4px; color: #fda4af;">Comprehensive Architecture, Algorithmic Implementation, and Academic Defense Guide</p>
</div>

<div class="meta-grid">
  <div>
    <strong>Team No. 2 Members:</strong><br>
    • Amogh (Engine 1 Dispatch & Scheduling)<br>
    • Chinmay (Engine 2 Path Planning & Deadlocks)<br>
    • Pranav (Engine 3 Database & Concurrency)<br>
    • Subhash (Engine 4 Dashboard & Fleet Socket)
  </div>
  <div>
    <strong>Project Supervision & Academic Details:</strong><br>
    • <strong>Project Guide:</strong> Dr. Jayalaxmi G.N<br>
    • <strong>Institution:</strong> KLE Technological University, Hubballi<br>
    • <strong>Date of Defense:</strong> 29-09-2026<br>
    • <strong>Validation Status:</strong> 4 Engines Online · 33/33 Tests Passing
  </div>
</div>

<h1>1. Executive Summary & Theme 3 Alignment</h1>
<p>The <strong>Intelligent Warehouse & Robot Management System</strong> is an end-to-end autonomous mobile robot coordination platform developed under <strong>Theme 3: Constraint-Based Resource Scheduling</strong> at KLE Technological University.</p>
<p>Modern automated logistics hubs depend heavily on fleets of Autonomous Mobile Robots (AMRs) to pick, transfer, and deliver pallet freight. Operating multiple AMRs in congested shared grid spaces introduces critical computational challenges:</p>
<ul>
  <li><strong>Constraint-Based Priority Scheduling:</strong> Fulfilling urgent, same-day delivery commitments while avoiding indefinite starvation of routine background replenishment orders.</li>
  <li><strong>Spatio-Temporal Collision Avoidance:</strong> Navigating robots through narrow aisles and intersections without vertex collisions or edge-swap collisions.</li>
  <li><strong>Deadlock Prevention & Resolution:</strong> Preventing and breaking cyclic dependency wait-states in single-lane aisles.</li>
  <li><strong>Database Concurrency & ACID Integrity:</strong> Preventing race conditions and phantom inventory reads when concurrent robots claim the same stock bins.</li>
</ul>

<div class="callout">
  <div class="callout-title">Theme 3 Mathematical Modeling</div>
  The warehouse system formulates fleet execution as a multi-constraint scheduling problem:
  <br>• <strong>Temporal Constraints:</strong> Same-day orders have hard deadlines \(T_{\text{deadline}}\); routine orders undergo dynamic aging \(k = 5.0\,\text{s}^{-1}\).
  <br>• <strong>Spatial Constraints:</strong> Physical grid cell exclusivity at timestamp \(t\); no two AMRs can occupy the same cell or traverse opposing directions along the same edge.
  <br>• <strong>Resource Constraints:</strong> Charging stations are governed by a counting semaphore \(N = 4\); hardware communication losses trigger immediate 3-second task failover.
</div>

<h1>2. High-Level Architecture & Technology Stack</h1>
<p>The system is architected as a modular, decoupled reactive pipeline divided across four discrete technological tiers:</p>

<table>
  <thead>
    <tr>
      <th>Layer / Tier</th>
      <th>Technologies Used</th>
      <th>Key Architectural Responsibilities</th>
    </tr>
  </thead>
  <tbody>
    <tr>
      <td><strong>Frontend Digital Twin</strong></td>
      <td>React 19, TypeScript, Vite, Tailwind CSS, HTML5 Canvas API</td>
      <td>Continuous 60 FPS Digital Twin, 360° orbiting isometric viewport, 2D CAD blueprint, live telemetry HUD, theme switcher.</td>
    </tr>
    <tr>
      <td><strong>Backend Services</strong></td>
      <td>FastAPI (Python 3.14), Uvicorn ASGI Server, Asyncio Loop</td>
      <td>RESTful API endpoints, 20 Hz WebSocket state broadcast, simulation clock coordinator, scenario loader.</td>
    </tr>
    <tr>
      <td><strong>Database & Concurrency</strong></td>
      <td>SQLite3 (3NF Normalized), Row-Level Mutex Locking</td>
      <td>ACID transactions, simulated <code>SELECT ... FOR UPDATE</code>, automated SQL triggers for low stock, audit logging.</td>
    </tr>
    <tr>
      <td><strong>Hardware Socket Supervisor</strong></td>
      <td>Python Low-Level Sockets (TCP Port 9123)</td>
      <td>Industrial AMR socket telemetry, 3-second heartbeat supervisor, automatic robot failure detection and order failover.</td>
    </tr>
  </tbody>
</table>

<div class="page-break"></div>

<h1>3. Frontend Digital Twin Architecture</h1>

<h2>3.1 Continuous 60 FPS Kinematics Pipeline</h2>
<p>Traditional web-based fleet dashboards jump discretely between grid cells when WebSocket packets arrive. In our implementation (<code>FlowdeckIsometricCanvas.tsx</code>), we decoupled visual rendering from the 20 Hz communication tick.</p>
<p>Using the browser's <code>requestAnimationFrame</code> pipeline, each AMR maintains a kinematic state updated every frame via linear interpolation (lerp):</p>
<p><code>x(t) = x(t-1) + (x_target - x(t-1)) * 0.14</code><br>
<code>y(t) = y(t-1) + (y_target - y(t-1)) * 0.14</code></p>
<p>Heading rotation is calculated dynamically via <code>atan2(dy, dx)</code>, enabling AMRs to turn their chassis into corners smoothly. Drone DR1 features hover altitude oscillation, pitch banking, and 4 blurred spinning propeller disks.</p>

<h2>3.2 Multi-Format Viewport Modes</h2>
<ul>
  <li><strong>Format 1 (2D CAD Blueprint):</strong> Orthogonal top-down map at 1:1 scale for warehouse managers, with metric grid markers and safety corridors.</li>
  <li><strong>Format 2 (3D Digital Twin):</strong> 360° orbiting isometric view with pitch tilt (15° to 85°), directional shadows, illuminated headlights, and spinning LIDAR beams.</li>
  <li><strong>Format 3 (Layers Mode):</strong> Telemetry heatmap showing aisle congestion, rack capacity allocation, and space-time collision bubbles.</li>
</ul>

<h2>3.3 Zero-Thrash Popover Rendering</h2>
<p>To eliminate React render thrashing, the floating robot popover card updates screen coordinates directly on the DOM element via a React ref (<code>popoverElementRef.current.style.left / top</code>), bypassing React's reconciliation cycle and preventing garbage collection pauses.</p>

<h1>4. Backend APIs & Communication Protocols</h1>

<h2>4.1 High-Frequency WebSocket Stream (20 Hz)</h2>
<p>The primary telemetry link operates over WebSocket at <code>ws://localhost:8000/ws/simulation</code>. Every 50 milliseconds, the <code>SimulationEngine</code> broadcasts the complete state dictionary: active clock, AMR positions, battery percentages, order queue states, dock reservation tables, and system alerts.</p>

<h2>4.2 Industrial TCP Socket Supervisor (Port 9123)</h2>
<p>To mirror industrial hardware, <code>FleetTCPManager</code> runs a background TCP socket server. Each AMR maintains a dedicated socket thread. A supervisor verifies heartbeats every second: if an AMR misses 3 consecutive heartbeats (3 seconds offline), its task is automatically returned to the priority queue for immediate reassignment to an idle robot.</p>

<h2>4.3 RESTful Management Endpoints</h2>
<ul>
  <li><code>GET /api/state</code>: Instantaneous snapshot of the complete warehouse state.</li>
  <li><code>POST /api/orders</code>: Inserts and validates new orders with 3NF inventory checks.</li>
  <li><code>GET /api/benchmark</code>: Runs live comparative tests between Dijkstra and A* across 10×10, 20×20, and 30×30 grids.</li>
  <li><code>GET /api/race-demo</code>: Demonstrates unprotected stock decrements vs row-level locking.</li>
</ul>

<div class="page-break"></div>

<h1>5. Database Engine & Concurrency Control (Engine 3)</h1>

<h2>5.1 3NF Relational Database Schema</h2>
<p>The database (<code>DatabaseManager</code>) enforces Third Normal Form (3NF) to eliminate data redundancy and insertion/deletion anomalies:</p>
<ul>
  <li><code>products(product_id, name, sku, price, reorder_level)</code></li>
  <li><code>bins(bin_id, zone, x, y, shelf_code)</code></li>
  <li><code>inventory(inventory_id, product_id, bin_id, quantity)</code> — Bridge table</li>
  <li><code>orders(order_id, customer_name, priority, urgency, status, deadline, pickup_bin, ...)</code></li>
  <li><code>execution_history(history_id, robot_id, task_id, action, status, timestamp)</code></li>
</ul>

<h2>5.2 The Concurrency Anomaly (Race Condition)</h2>
<p>When multiple AMRs concurrently receive pick orders for the same inventory bin, unprotected reads result in a <strong>Race Condition</strong>:</p>
<p>If only 2 units remain, Robot A and Robot B both read <code>quantity = 2</code>. Both subtract 2 units and commit, driving inventory to <strong>-2</strong> (negative stock anomaly).</p>

<h2>5.3 Solution: Transactional Row-Level Mutex Locking</h2>
<p>Engine 3 implements simulated <code>SELECT ... FOR UPDATE</code> semantics using bin-keyed mutex locks:</p>
<ol>
  <li>Acquire row-level mutex for <code>(product_id, bin_id)</code>.</li>
  <li>Begin atomic SQLite transaction.</li>
  <li>Validate <code>quantity >= requested_quantity</code>.</li>
  <li><strong>If sufficient:</strong> Decrement stock, record execution audit, and commit transaction.</li>
  <li><strong>If insufficient:</strong> Execute <code>ROLLBACK</code>, flag order to Engine 1, and release lock without corrupting stock.</li>
</ol>

<h1>6. The Four Specialized Technical Engines</h1>

<h2>Engine 1: Order Dispatch & Scheduling Engine</h2>
<p><strong>Responsibilities (Objective 3):</strong></p>
<ul>
  <li><strong>Min-Heap Priority Queue:</strong> Accepts orders and extracts highest-priority tasks in \(O(\log n)\) time. Urgent orders preempt routine orders.</li>
  <li><strong>Dynamic Aging Anti-Starvation:</strong> Every second an order waits, its priority score is decremented by \(k = 5.0\,\text{s}^{-1}\). This guarantees bounded waiting times and starvation freedom.</li>
  <li><strong>Greedy / Bipartite Matching:</strong> Assigns orders to idle AMRs with battery &gt; 20% and minimal Manhattan distance.</li>
  <li><strong>Dock Counting Semaphore (\(N=4\)):</strong> Strictly limits simultaneous charging AMRs to 4 physical docks. Excess low-battery robots wait in a thread-safe queue.</li>
  <li><strong>Order Lifecycle:</strong> Enforces state progression: <code>Queued</code> &rarr; <code>Assigned</code> &rarr; <code>Picking</code> &rarr; <code>Picked</code> &rarr; <code>Shipped</code>.</li>
</ul>

<h2>Engine 2: Path Planning & Collision Avoidance Engine</h2>
<p><strong>Responsibilities (Objective 1 & 2):</strong></p>
<ul>
  <li><strong>Space-Time Cooperative A*:</strong> Plans in 3D spacetime \((x, y, t)\). Uses a reservation table that marks cells for \((x, y, t)\) and \((x, y, t+1)\), eliminating vertex collisions and edge-swap collisions.</li>
  <li><strong>Dijkstra Optimality Baseline:</strong> Proves A* optimality (NFR8). Both yield identical optimal path lengths, but A* explores ~60% fewer search states due to Manhattan heuristic guidance.</li>
  <li><strong>Wait-For Graph (WFG) Deadlock Detection:</strong> Constructs dependency graphs of waiting AMRs and detects cycles using Depth-First Search (DFS) in \(O(V + E)\).</li>
  <li><strong>Wait-Die Deadlock Resolution:</strong> Preempts the lower-priority robot (victim), which yields its reservation and computes an A* detour.</li>
</ul>

<h2>Engine 3: Inventory & Database Engine</h2>
<p><strong>Responsibilities (Objective 3):</strong></p>
<ul>
  <li>3NF Relational Schema, ACID Transactional Isolation, Row-Level Mutex Locking, Low-Stock SQL Triggers, and Concurrency Benchmarks.</li>
</ul>

<h2>Engine 4: Fleet Communication & Dashboard Engine</h2>
<p><strong>Responsibilities (Objective 4):</strong></p>
<ul>
  <li>TCP Telemetry Server (Port 9123), 3-Second Heartbeat Failover, High-Frequency WebSocket Broadcast, and 60 FPS Digital Twin.</li>
</ul>

<div class="page-break"></div>

<h1>7. Step-by-Step Live Demonstration Walkthrough</h1>
<p>Follow this exact 5-step presentation sequence during your viva:</p>
<ol>
  <li><strong>Digital Twin Showcase:</strong> Open <code>http://localhost:5173</code>. Highlight smooth AMR cornering, spinning LIDAR turrets, Drone DR1 hover bobbing, and the <strong>Cyber Command Dark / Cleanroom Light</strong> theme toggle.</li>
  <li><strong>Engine 1 Preemption Test:</strong> Open the E1 flyout panel. Click <strong>"+ Order"</strong> and submit an <strong>URGENT</strong> order. Show how it jumps to the root of the Min-Heap ahead of routine orders. Point out the Dock Counting Semaphore (\(N=4\)).</li>
  <li><strong>Engine 2 Collision Test:</strong> Click the <strong>"Test Yield"</strong> button on the top-right controls pill. Observe two AMRs at an intersection: the lower-priority AMR yields (status: <code>WAITING</code>), while the priority AMR navigates through safely.</li>
  <li><strong>Engine 3 Concurrency Demo:</strong> In the E3 panel, run the Concurrency Benchmark. Demonstrate how the unprotected run produces negative stock anomalies, while the protected row-locked run serializes access with 0 anomalies.</li>
  <li><strong>Engine 4 Failover Test:</strong> In the E4 panel, click <strong>"Simulate Robot Offline"</strong> on <code>R-101</code>. Watch the 3-second heartbeat timer expire: <code>R-101</code> turns <code>OFFLINE</code> and Engine 1 instantly reassigns its pending task to an idle AMR.</li>
</ol>

<h1>8. Comprehensive Professor Defense & Viva Q&A</h1>

<div class="qa-box">
  <div class="qa-q">Q1: What is the formal definition of Theme 3 and how does your project address it?</div>
  <div class="qa-a">Theme 3 is "Constraint-Based Timetable/Resource Scheduling System". Our project models warehouse operations as a multi-constraint optimization problem where customer orders, robot vehicles, grid cells, and charging docks are scheduled subject to temporal deadlines, spatial non-overlapping constraints, and battery thresholds using Min-Heap priority queues with dynamic aging, Space-Time reservation tables, and counting semaphores.</div>
</div>

<div class="qa-box">
  <div class="qa-q">Q2: What is the time complexity of your order dispatch queue?</div>
  <div class="qa-a">Order insertion and extraction run in \(O(\log n)\) time using a binary min-heap, compared to \(O(n)\) in a naive array. Dynamic aging executes periodically in \(O(n)\) to decrement waiting scores, guaranteeing bounded waiting times.</div>
</div>

<div class="qa-box">
  <div class="qa-q">Q3: How does Cooperative A* mathematically guarantee collision freedom?</div>
  <div class="qa-a">Standard A* plans in 2D \((x, y)\). Cooperative A* plans in 3D spacetime \((x, y, t)\). By reserving \((x, y, t)\) and \((x, y, t+1)\) in a shared table, it guarantees that no two robots can occupy the same cell at time \(t\) (vertex collision) or cross each other's edges between \(t\) and \(t+1\) (edge-swap collision).</div>
</div>

<div class="qa-box">
  <div class="qa-q">Q4: How does your system detect and break Deadlocks?</div>
  <div class="qa-a">We construct a dynamic Wait-For Graph (WFG) where directed edges represent robot dependencies. A cycle indicates a deadlock. We detect cycles using Depth-First Search (DFS) in \(O(V + E)\) time and resolve them using the Wait-Die algorithm: the younger, lower-priority robot yields its path and plans an A* detour.</div>
</div>

<div class="qa-box">
  <div class="qa-q">Q5: Why did you implement simulated row-level mutex locking in SQLite?</div>
  <div class="qa-a">Default SQLite transactions lock the entire database file during writes. Under high multi-robot concurrency, file locking causes heavy lock contention. We simulated row-level mutexes keyed to (product_id, bin_id) pairs, serializing access only when two robots contend for the exact same stock bin while allowing concurrent operations across different bins.</div>
</div>

<div class="qa-box">
  <div class="qa-q">Q6: How do you prove that A* is optimal compared to Dijkstra?</div>
  <div class="qa-a">Because our Manhattan distance heuristic is admissible (it never overestimates the true remaining distance) and consistent, A* is mathematically proven to find the shortest path with cost identical to Dijkstra, while exploring ~60% fewer search states due to heuristic guidance.</div>
</div>

</body>
</html>
"""

html_path = "PROJECT_EXPLANATION_GUIDE.html"
pdf_path = "PROJECT_EXPLANATION_GUIDE.pdf"

with open(html_path, "w", encoding="utf-8") as f:
    f.write(html_content)

edge_path = r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"
cmd = [
    edge_path,
    "--headless",
    "--disable-gpu",
    "--run-all-compositor-stages-before-draw",
    f"--print-to-pdf={os.path.abspath(pdf_path)}",
    os.path.abspath(html_path)
]

try:
    res = subprocess.run(cmd, capture_output=True, text=True, check=True)
    print("PDF generated successfully:", pdf_path)
except Exception as e:
    print("Error generating PDF:", e)
