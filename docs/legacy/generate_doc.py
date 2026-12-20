import os
import docx
from docx import Document
from docx.shared import Inches, Pt, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT, WD_ALIGN_VERTICAL
from docx.oxml import OxmlElement, parse_xml
from docx.oxml.ns import nsdecls, qn

def set_cell_background(cell, fill_hex):
    tcPr = cell._tc.get_or_add_tcPr()
    shd = parse_xml(f'<w:shd {nsdecls("w")} w:fill="{fill_hex}"/>')
    tcPr.append(shd)

def set_cell_margins(cell, top=100, bottom=100, left=150, right=150):
    tcPr = cell._tc.get_or_add_tcPr()
    tcMar = parse_xml(f'<w:tcMar {nsdecls("w")}><w:top w:w="{top}" w:type="dxa"/><w:bottom w:w="{bottom}" w:type="dxa"/><w:left w:w="{left}" w:type="dxa"/><w:right w:w="{right}" w:type="dxa"/></w:tcMar>')
    tcPr.append(tcMar)

def create_word_document(filename="PROJECT_EXPLANATION_GUIDE.docx"):
    doc = Document()

    for section in doc.sections:
        section.top_margin = Inches(0.8)
        section.bottom_margin = Inches(0.8)
        section.left_margin = Inches(0.8)
        section.right_margin = Inches(0.8)

    color_primary = RGBColor(15, 23, 42)
    color_accent = RGBColor(190, 18, 60)
    color_secondary = RGBColor(71, 85, 105)

    p_inst = doc.add_paragraph()
    p_inst.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r_inst = p_inst.add_run("KLE TECHNOLOGICAL UNIVERSITY, HUBBALLI\nDEPARTMENT OF COMPUTER SCIENCE & ENGINEERING")
    r_inst.font.name = "Calibri"
    r_inst.font.size = Pt(11)
    r_inst.font.bold = True
    r_inst.font.color.rgb = color_accent

    p_title = doc.add_paragraph()
    p_title.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r_title = p_title.add_run("INTELLIGENT WAREHOUSE & ROBOT MANAGEMENT SYSTEM")
    r_title.font.name = "Calibri"
    r_title.font.size = Pt(22)
    r_title.font.bold = True
    r_title.font.color.rgb = color_primary

    p_sub = doc.add_paragraph()
    p_sub.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r_sub = p_sub.add_run("Theme 3: Constraint-Based Timetable/Resource Scheduling System\nComprehensive Technical Architecture, Implementation & Professor Defense Guide")
    r_sub.font.name = "Calibri"
    r_sub.font.size = Pt(13)
    r_sub.font.italic = True
    r_sub.font.color.rgb = color_secondary

    meta_table = doc.add_table(rows=2, cols=2)
    meta_table.alignment = WD_TABLE_ALIGNMENT.CENTER
    set_cell_background(meta_table.rows[0].cells[0], "F1F5F9")
    set_cell_background(meta_table.rows[0].cells[1], "F1F5F9")
    set_cell_background(meta_table.rows[1].cells[0], "FFFFFF")
    set_cell_background(meta_table.rows[1].cells[1], "FFFFFF")

    meta_table.rows[0].cells[0].paragraphs[0].add_run("Team No. 2 Members:").bold = True
    meta_table.rows[0].cells[0].paragraphs[0].runs[0].font.size = Pt(10)
    meta_table.rows[0].cells[1].paragraphs[0].add_run("Project Supervision & Academic Details:").bold = True
    meta_table.rows[0].cells[1].paragraphs[0].runs[0].font.size = Pt(10)

    meta_table.rows[1].cells[0].paragraphs[0].add_run("1. Amogh\n2. Chinmay\n3. Pranav\n4. Subhash").font.size = Pt(9.5)
    meta_table.rows[1].cells[1].paragraphs[0].add_run("Guide: Dr. Jayalaxmi G.N\nInstitution: KLE Technological University\nDate: 29-09-2026\nStatus: 4 Engines Active (33/33 Tests Passing)").font.size = Pt(9.5)

    doc.add_paragraph().paragraph_format.space_after = Pt(12)

    def add_heading_1(text):
        h = doc.add_paragraph()
        h.paragraph_format.space_before = Pt(16)
        h.paragraph_format.space_after = Pt(6)
        r = h.add_run(text)
        r.font.name = "Calibri"
        r.font.size = Pt(15)
        r.font.bold = True
        r.font.color.rgb = color_accent
        return h

    def add_heading_2(text):
        h = doc.add_paragraph()
        h.paragraph_format.space_before = Pt(12)
        h.paragraph_format.space_after = Pt(4)
        r = h.add_run(text)
        r.font.name = "Calibri"
        r.font.size = Pt(12.5)
        r.font.bold = True
        r.font.color.rgb = color_primary
        return h

    def add_body(text):
        p = doc.add_paragraph()
        p.paragraph_format.space_after = Pt(6)
        p.paragraph_format.line_spacing = 1.15
        r = p.add_run(text)
        r.font.name = "Calibri"
        r.font.size = Pt(10.5)
        return p

    def add_callout(title, body):
        tbl = doc.add_table(rows=1, cols=1)
        tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
        cell = tbl.rows[0].cells[0]
        set_cell_background(cell, "F8FAFC")
        set_cell_margins(cell, top=120, bottom=120, left=180, right=180)
        p = cell.paragraphs[0]
        p.paragraph_format.space_after = Pt(3)
        r_t = p.add_run(f"{title}\n")
        r_t.font.name = "Calibri"
        r_t.font.size = Pt(10.5)
        r_t.font.bold = True
        r_t.font.color.rgb = color_accent
        r_b = p.add_run(body)
        r_b.font.name = "Calibri"
        r_b.font.size = Pt(10)
        r_b.font.color.rgb = color_secondary
        doc.add_paragraph().paragraph_format.space_after = Pt(6)

    add_heading_1("1. Executive Summary & Theme 3 Alignment")
    add_body("The Intelligent Warehouse & Robot Management System is a comprehensive, production-grade automated logistics coordination platform developed under Theme 3: Constraint-Based Timetable/Resource Scheduling System at KLE Technological University.")
    add_body("In high-throughput automated fulfillment centers, fleets of Autonomous Mobile Robots (AMRs) must coordinate in shared physical spaces to fulfill client orders under strict temporal constraints, energy limitations, and spatial bottlenecks. Without rigorous algorithmic coordination, systems suffer from order starvation, physical collisions, deadlocks in narrow aisles, and database race conditions when claiming inventory.")
    add_callout("Theme 3 Problem Formulation", 
                "The warehouse system models resource allocation as a multi-constraint optimization problem where:\n"
                "• Time Constraints: Urgent orders have strict deadlines, routine orders undergo dynamic priority aging.\n"
                "• Space Constraints: Grid cells and aisle corridors cannot accommodate simultaneous AMRs (vertex and edge exclusivity).\n"
                "• Energy & Hardware Constraints: Charging docks are physically limited (N=4 counting semaphore); offline AMRs require immediate dynamic task reassignment.")

    add_heading_1("2. High-Level Architecture & Technology Stack")
    add_body("The system follows a decoupled, reactive client-server architecture split across four discrete technological tiers:")
    
    tech_table = doc.add_table(rows=5, cols=3)
    tech_table.alignment = WD_TABLE_ALIGNMENT.CENTER
    headers = ["Layer / Tier", "Technologies Used", "Key Responsibilities"]
    for i, h in enumerate(headers):
        cell = tech_table.rows[0].cells[i]
        set_cell_background(cell, "0F172A")
        p = cell.paragraphs[0]
        r = p.add_run(h)
        r.bold = True
        r.font.size = Pt(9.5)
        r.font.color.rgb = RGBColor(255, 255, 255)

    data = [
        ("Frontend Client", "React 19, TypeScript, Vite, Tailwind CSS, HTML5 Canvas API", "Continuous 60 FPS Digital Twin, 360° orbiting isometric viewport, 2D CAD blueprint, live telemetry HUD, theme switcher."),
        ("Backend Services", "FastAPI (Python 3.14), Uvicorn ASGI Server, Asyncio Event Loop", "REST API endpoints, 20 Hz WebSocket state broadcast, simulation clock coordinator, scenario manager."),
        ("Database Engine", "SQLite3 (3NF Relational Schema), Row-Level Mutex Locking", "ACID transactions, SELECT ... FOR UPDATE simulation, automated triggers for low stock, execution history logging."),
        ("Hardware Supervisor", "Python Low-Level Sockets (TCP Port 9123)", "Industrial AMR socket telemetry, 3-second heartbeat supervisor, automatic robot failure detection & failover.")
    ]

    for row_idx, (col1, col2, col3) in enumerate(data, start=1):
        bg = "F8FAFC" if row_idx % 2 == 1 else "FFFFFF"
        for c_idx, val in enumerate([col1, col2, col3]):
            cell = tech_table.rows[row_idx].cells[c_idx]
            set_cell_background(cell, bg)
            p = cell.paragraphs[0]
            r = p.add_run(val)
            r.font.size = Pt(9)
            if c_idx == 0:
                r.bold = True

    doc.add_paragraph().paragraph_format.space_after = Pt(8)

    add_heading_1("3. Frontend Digital Twin Architecture")
    add_heading_2("3.1 Continuous 60 FPS Kinematics Pipeline")
    add_body("Traditional simulation frontends jump discretely between grid cells when WebSocket updates arrive. In our implementation (FlowdeckIsometricCanvas.tsx), we decoupled the visual rendering loop from the 20 Hz backend communication rate.")
    add_body("Using the browser's requestAnimationFrame API, each robot maintains an internal kinematic state. On every frame, positions are smoothly interpolated using linear interpolation (lerp):")
    add_body("    x(t) = x(t-1) + (x_target - x(t-1)) * 0.14\n    y(t) = y(t-1) + (y_target - y(t-1)) * 0.14")
    add_body("When moving, the robot's heading angle is computed dynamically via atan2(dy, dx), allowing AMRs to turn their chassis smoothly into corners rather than sliding laterally.")

    add_heading_2("3.2 Multi-Format Viewport Modes")
    add_body("The interface supports three specialized presentation formats for different operational roles:")
    add_body("1. Format 1: Orthogonal 2D CAD Blueprint (Scale 1:1) - Intended for floor engineering, showing metric rulers, rack footprints, and 2D safety corridors.\n"
             "2. Format 2: 3D Digital Twin with 360° Orbit - Isometric perspective with pitch tilt (15° to 85°), directional shadows, illuminated AMR headlights, spinning LIDAR turrets, and quadcopter hover bobbing.\n"
             "3. Format 3: Multi-Layer Telemetry Heatmap - Analytical overlay displaying aisle traffic density, storage capacity allocation, and space-time A* collision avoidance bubbles.")

    add_heading_2("3.3 Zero-Thrash Popover Rendering")
    add_body("To prevent React render thrashing, the floating robot popover card does not trigger React state updates during movement. Instead, screen coordinates are applied directly to the DOM element via a React ref (popoverElementRef.current.style.left / top), ensuring zero garbage collection overhead and rock-solid 60 FPS frame rates.")

    add_heading_1("4. Backend APIs & Communication Protocols")
    add_heading_2("4.1 High-Frequency WebSocket Stream (20 Hz)")
    add_body("The primary telemetry link runs over WebSocket (ws://localhost:8000/ws/simulation). Every 50 milliseconds (20 ticks/sec), the SimulationEngine broadcasts the complete state dictionary: active clock, 3D robot positions, battery levels, order queue states, dock reservation tables, and recent alerts.")
    add_body("Clients can transmit asynchronous control messages to trigger immediate actions: 'start', 'pause', 'set_speed', 'step', 'load_scenario', 'generate_order', and 'charge_robot'.")

    add_heading_2("4.2 RESTful Management Endpoints")
    add_body("Complementing the WebSocket stream, FastAPI exposes standard REST endpoints:\n"
             "• GET /api/state: Full snapshot of simulation state.\n"
             "• POST /api/orders: Creates and validates new customer orders with 3NF stock checks.\n"
             "• GET /api/docks: Inspects charging dock semaphore reservations.\n"
             "• GET /api/benchmark: Executes live comparative performance tests between Dijkstra and A* across 10x10, 20x20, and 30x30 grids.\n"
             "• GET /api/race-demo: Demonstrates unprotected concurrent stock decrement vs protected row-level locking.")

    add_heading_2("4.3 Industrial TCP Socket Supervisor (Port 9123)")
    add_body("To mirror real-world industrial IoT environments, FleetTCPManager runs a dedicated background TCP socket server. Each AMR client maintains an active socket connection. A background supervisor thread verifies heartbeats. If an AMR misses 3 consecutive heartbeats (3 seconds without signal), it is transitioned to OFFLINE, its active dock reservation is released, and Engine 1 re-queues its in-flight order for immediate reassignment to an idle AMR.")

    add_heading_1("5. Database Engine & Concurrency Control (Engine 3)")
    add_heading_2("5.1 3NF Relational Database Schema")
    add_body("The inventory database (DatabaseManager) enforces Third Normal Form (3NF) to eliminate insertion, update, and deletion anomalies:")
    add_body("• products(product_id, name, sku, price, reorder_level)\n"
             "• bins(bin_id, zone, x, y, shelf_code)\n"
             "• inventory(inventory_id, product_id, bin_id, quantity) - Bridge entity\n"
             "• orders(order_id, customer_name, priority, urgency, status, deadline, pickup_bin, ...)\n"
             "• execution_history(history_id, robot_id, task_id, action, status, timestamp)")

    add_heading_2("5.2 The Concurrency Anomaly (Race Condition)")
    add_body("In high-velocity warehouses, multiple AMRs frequently receive pick orders for the same popular product simultaneously. If two robots check inventory concurrently when only 2 units remain, both read 'quantity = 2'. Both decrement the stock by 2, resulting in an impossible inventory level of -2 (negative inventory anomaly).")

    add_heading_2("5.3 Transactional Row-Level Mutex Locking")
    add_body("Engine 3 implements simulated SELECT ... FOR UPDATE semantics via re-entrant mutex locks mapped to specific inventory bin keys. The complete decrement sequence is isolated:\n"
             "1. Acquire row lock for (product_id, bin_id).\n"
             "2. Execute query within atomic SQLite transaction.\n"
             "3. Validate quantity >= requested.\n"
             "4. If valid: Execute UPDATE and COMMIT transaction.\n"
             "5. If insufficient: Execute ROLLBACK, record transaction rejection in execution_history, and report back to Engine 1 to split or re-queue the order.\n"
             "6. Release row lock.")

    add_heading_2("5.4 Automated Triggers & B-Tree Indexing")
    add_body("The database maintains an active SQL trigger (trg_low_stock_alert): whenever an update reduces inventory quantity below reorder_level, a warning alert is inserted into alerts. Furthermore, compound B-tree indexes (idx_inventory_prod_bin, idx_orders_status_created) guarantee O(log N) lookup speeds.")

    add_heading_1("6. The Four Specialized Technical Engines")
    
    engines_data = [
        ("Engine 1: Order Dispatch & Resource Scheduling",
         "Owned by Amogh & Team. Implements Objective 3.\n"
         "• Min-Heap Priority Queue: Orders are prioritized using binary min-heap extraction in O(log N) time. Urgent orders preempt routine orders.\n"
         "• Dynamic Aging Anti-Starvation: Every second a routine order waits in the queue, its priority score is decremented by aging_rate (k=5.0). This mathematically guarantees that routine orders never starve.\n"
         "• Greedy/Bipartite Robot Matching: Matches highest-priority orders to idle robots with battery > 20% and minimum Manhattan distance.\n"
         "• Counting Semaphore (N=4): Allocates physical charging docks. Never exceeds physical capacity N=4; excess robots queue safely.\n"
         "• 5-Stage Order Lifecycle: Strictly enforces transitions: Queued -> Assigned -> Picking -> Picked -> Shipped."),

        ("Engine 2: Path Planning & Collision Avoidance",
         "Owned by Chinmay & Team. Implements Objective 1 & 2.\n"
         "• Space-Time Cooperative A*: Plans in 3D spacetime (x, y, t). Incorporates a reservation table that reserves vertex cells for (x, y, t) and (x, y, t+1), eliminating both vertex collisions and edge-swap collisions.\n"
         "• Dijkstra Baseline: Benchmarks A* against Dijkstra to prove path optimality (NFR8). While path costs are identical, A* explores 60% fewer search states due to Manhattan heuristic guidance.\n"
         "• Deadlock Detection via Wait-For Graph (WFG): Detects dependency cycles where Robot A waits for Robot B and Robot B waits for Robot A using Depth-First Search (DFS).\n"
         "• Wait-Die Resolution: Resolves deadlocks by preempting the lower-priority robot (victim), which yields its path and computes an A* detour."),

        ("Engine 3: Inventory & Database Engine",
         "Owned by Pranav & Team. Implements Objective 3.\n"
         "• ACID Transactional Consistency: All stock decrements execute inside serialized transactions.\n"
         "• Concurrency Benchmark Demo: Proves the necessity of row locking by showing negative inventory in unprotected runs vs exact 0-anomaly precision in protected runs.\n"
         "• Automated SQL Triggers: Emits instant low-stock notifications to dispatch and inventory managers."),

        ("Engine 4: Fleet Communication & Dashboard Engine",
         "Owned by Subhash & Team. Implements Objective 4.\n"
         "• TCP Telemetry Server: Independent socket server at 127.0.0.1:9123.\n"
         "• 3-Second Heartbeat Failover: Automatically recovers tasks when hardware drops connection.\n"
         "• High-Performance Digital Twin: 60 FPS continuous HTML5 canvas rendering with full 360° rotation.")
    ]

    for title, desc in engines_data:
        add_heading_2(title)
        add_body(desc)

    add_heading_1("7. Step-by-Step Live Demonstration Walkthrough")
    add_body("When presenting to the professor, execute this exact 5-step sequence:")
    add_body("Step 1: Open http://localhost:5173. Point out that the simulation clock is running, AMRs are moving with smooth continuous rotation, and Drone DR1 is hovering overhead with blurred spinning rotor blades. Toggle between Cyber Command Dark and Cleanroom Light mode.")
    add_body("Step 2: Demonstrate Engine 1 (Min-Heap & Preemption). Open the E1 flyout tab. Click '+ Order' and submit an URGENT order. Show how it immediately jumps to the head of the min-heap ahead of older routine orders.")
    add_body("Step 3: Demonstrate Engine 2 (Collision Avoidance). Click the 'Test Yield' button on the floating top-right controls pill. Observe how two AMRs approaching an intersection detect the vertex conflict: the lower-priority AMR enters WAITING status while the priority AMR passes cleanly.")
    add_body("Step 4: Demonstrate Engine 3 (Race Condition Demo). In the E3 panel, trigger the Concurrency Benchmark. Show the live comparison: the unprotected run drops inventory to negative numbers, whereas the protected row-locked run serializes access with zero anomalies.")
    add_body("Step 5: Demonstrate Engine 4 (Heartbeat Failover). In the E4 panel, click 'Simulate Robot Offline' on R-101. Watch the 3-second heartbeat countdown expire: R-101 turns OFFLINE and Engine 1 immediately reassigns its pending task to an available idle robot.")

    add_heading_1("8. Comprehensive Professor Defense & Viva Q&A")

    qa_list = [
        ("Q1: What is the formal definition of Theme 3 and how does your project address it?",
         "Theme 3 is 'Constraint-Based Timetable/Resource Scheduling'. Our system schedules orders, robotic vehicles, grid cells, and charging docks under temporal deadlines, spatial non-overlapping constraints, and battery thresholds. We enforce these constraints mathematically using Min-Heap priority queues with dynamic aging, Space-Time reservation tables, and counting semaphores."),
        
        ("Q2: What is the computational complexity of your Order Dispatch queue?",
         "Order insertion and extraction in our Min-Heap Priority Queue run in O(log N) time, compared to O(N) in a linear array. Dynamic aging executes in O(N) periodically to adjust waiting scores, guaranteeing bounded waiting times."),

        ("Q3: How does Cooperative A* differ from standard A*?",
         "Standard A* plans in 2D space (x, y). Cooperative A* plans in 3D spacetime (x, y, t). When a robot claims a cell at time t, it reserves that specific spacetime coordinate. Other robots treat reserved spacetime coordinates as obstacles, mathematically preventing vertex collisions (same cell at time t) and edge-swap collisions (crossing edges between t and t+1)."),

        ("Q4: How do you detect and resolve Deadlocks between two robots?",
         "We construct a dynamic Wait-For Graph (WFG) where directed edges represent robot wait dependencies. A cycle in this graph indicates a deadlock. We detect cycles using Depth-First Search (DFS) in O(V + E) time. We resolve deadlocks using the Wait-Die algorithm: the lower-priority robot yields its path, marks the contested cell as impassable, and computes an A* detour."),

        ("Q5: Why did you implement row-level mutex locking in SQLite?",
         "SQLite default transactions lock the entire database file during writes. In high-concurrency environments with multiple AMR threads, file-level locking creates excessive lock contention. We simulated row-level mutex locks keyed to specific product/bin pairs. This serializes access only for identical stock rows while allowing concurrent reads and writes across different bins."),

        ("Q6: How do you prove that A* is optimal compared to Dijkstra?",
         "In Engine 2, we implemented both Dijkstra and A*. Because our Manhattan distance heuristic is admissible (it never overestimates true grid distance) and consistent, A* is mathematically guaranteed to find the shortest path with identical path cost to Dijkstra, while exploring up to 60% fewer search states.")
    ]

    for q, a in qa_list:
        add_callout(q, a)

    doc.save(filename)
    print(f"Word document saved to: {filename}")

if __name__ == "__main__":
    create_word_document()
