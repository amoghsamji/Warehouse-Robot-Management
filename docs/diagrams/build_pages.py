import json
import sys

from generate_diagrams import architecture, interaction

OUT = sys.argv[1]

BASE_CSS = """
:root{--ink:#0f172a;--muted:#475569;--line:#e2e8f0;--bg:#f8fafc;--card:#fff;--e1:#4a68c6;--e2:#e0861a;--e3:#3c9a48;--e4:#7d52c6;--core:#64748b;--accent:#2563eb}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--ink);font:15px/1.55 "Segoe UI",Inter,Arial,sans-serif}
.wrap{max-width:1280px;margin:0 auto;padding:22px 22px 40px}
.eyebrow{font-size:12px;letter-spacing:.12em;font-weight:700;color:#be185d;text-transform:uppercase}
h1{font-size:34px;line-height:1.15;margin:6px 0 8px;font-weight:800}h1 span{color:var(--accent)}
.lead{color:var(--muted);max-width:900px;margin:0 0 12px}
.chips{display:flex;flex-wrap:wrap;gap:8px;margin:10px 0 16px}.chip{border:1px solid var(--line);background:#fff;border-radius:999px;padding:4px 12px;font-size:13px}
.chip b{margin-right:4px}
.tabs{display:flex;gap:6px;border-bottom:1px solid var(--line);margin-bottom:16px;flex-wrap:wrap}
.tabs button{border:0;background:none;padding:10px 14px;font:inherit;font-weight:600;color:var(--muted);cursor:pointer;border-bottom:3px solid transparent}
.tabs button.on{color:var(--ink);border-bottom-color:var(--accent)}.tabs button small{color:#94a3b8;margin-right:6px}
.grid{display:grid;grid-template-columns:minmax(0,1.55fr) minmax(300px,1fr);gap:18px;align-items:start}
@media(max-width:980px){.grid{grid-template-columns:1fr}}
.stage{background:#fff;border:1px solid var(--line);border-radius:14px;padding:10px;position:sticky;top:10px}
.stage svg{width:100%;height:auto;display:block}
.stage g[data-k]{transition:opacity .35s}
.stage.focus g[data-k]{opacity:.12}.stage.focus g[data-k].hot,.stage.focus g[data-k].keep{opacity:1}
.stage g.hot path[marker-end]{stroke-width:3.2;stroke-dasharray:12 7;animation:flow .9s linear infinite}
@keyframes flow{to{stroke-dashoffset:-19}}
@media (prefers-reduced-motion:reduce){.stage g.hot path[marker-end]{animation:none}}
.panel{display:flex;flex-direction:column;gap:12px}
.card{background:var(--card);border:1px solid var(--line);border-radius:14px;padding:16px 18px}
.card h3{margin:0 0 6px;font-size:18px}.card p{margin:6px 0}.muted{color:var(--muted)}
.tag{display:inline-block;font-size:12px;font-weight:700;border-radius:6px;padding:2px 8px;color:#fff;margin-right:6px;vertical-align:middle}
.t-E1{background:var(--e1)}.t-E2{background:var(--e2)}.t-E3{background:var(--e3)}.t-E4{background:var(--e4)}.t-CORE{background:var(--core)}.t-ROB{background:#6b7280}.t-USR{background:#2a9aa3}
code,.code{font-family:Consolas,"Cascadia Mono",monospace;font-size:12.5px;background:#f1f5f9;border-radius:5px;padding:1px 5px}
ul.code-refs{list-style:none;padding:0;margin:8px 0 0}ul.code-refs li{font-size:13px;margin:4px 0;color:var(--muted)}
.btns{display:flex;flex-wrap:wrap;gap:6px}
.btns button,.ctl button{border:1px solid var(--line);background:#fff;border-radius:999px;padding:6px 12px;font:inherit;font-size:13.5px;cursor:pointer}
.btns button.on{background:var(--ink);color:#fff;border-color:var(--ink)}
.ctl{display:flex;gap:6px;align-items:center}.ctl .grow{flex:1}
.steps{list-style:none;margin:0;padding:0;display:flex;flex-direction:column;gap:2px}
.steps li{display:flex;gap:10px;align-items:center;padding:6px 8px;border-radius:8px;cursor:pointer;font-size:14px}
.steps li b{width:24px;height:24px;border-radius:50%;display:grid;place-items:center;font-size:12px;border:2px solid #cbd5e1;flex:none}
.steps li.done b{background:#16a34a;border-color:#16a34a;color:#fff}.steps li.on{background:#eff6ff}.steps li.on b{border-color:var(--accent);color:var(--accent)}
.steps li em{margin-left:auto;font-style:normal;font-size:11px;font-weight:700}
table.t{width:100%;border-collapse:collapse;font-size:13.5px}table.t th{text-align:left;color:var(--muted);font-weight:600;padding:6px 8px;border-bottom:1px solid var(--line)}
table.t td{padding:7px 8px;border-bottom:1px solid #f1f5f9;vertical-align:top}
.route{font-size:11px;font-weight:700;border-radius:999px;padding:1px 8px;border:1px solid}
.r-call{color:#1d4ed8;border-color:#bfdbfe;background:#eff6ff}.r-REST{color:#7d52c6;border-color:#ddd6fe;background:#f5f3ff}
.r-bus{color:#9d174d;border-color:#fbcfe8;background:#fdf2f8}.r-core{color:#334155;border-color:#cbd5e1;background:#f1f5f9}
.r-TCP{color:#92400e;border-color:#fde68a;background:#fffbeb}.r-SQL{color:#166534;border-color:#bbf7d0;background:#f0fdf4}
.owners{display:grid;grid-template-columns:repeat(auto-fill,minmax(250px,1fr));gap:12px}
.owner{border:1px solid var(--line);border-radius:12px;padding:12px 14px;background:#fff;cursor:pointer;transition:box-shadow .2s,border-color .2s}
.owner:hover,.owner.on{border-color:var(--accent);box-shadow:0 0 0 3px #dbeafe}
.owner h4{margin:0 0 4px;font-size:15px}.owner ul{margin:6px 0 0;padding-left:18px;font-size:13px;color:var(--muted)}
.owner .life{font-size:12px;margin-top:8px;font-weight:600}
.note{font-size:13px;color:var(--muted);border-left:3px solid var(--line);padding-left:10px}
.foot{margin-top:22px;font-size:12.5px;color:#94a3b8}
.scene{display:none}.scene.on{display:block}
"""

ENGINE_JS = """
const $=(s,r=document)=>r.querySelector(s),$$=(s,r=document)=>[...r.querySelectorAll(s)];
function light(stage,keys){const st=$(stage);if(!keys||!keys.length){st.classList.remove('focus');$$('g[data-k]',st).forEach(g=>g.classList.remove('hot'));return}
 st.classList.add('focus');const set=new Set(keys);$$('g[data-k]',st).forEach(g=>g.classList.toggle('hot',set.has(g.dataset.k)))}
function tabs(){ $$('.tabs button').forEach(b=>b.onclick=()=>{ $$('.tabs button').forEach(x=>x.classList.toggle('on',x===b)); $$('.scene').forEach(s=>s.classList.toggle('on',s.id===b.dataset.s)); window.dispatchEvent(new CustomEvent('scene',{detail:b.dataset.s})) }) }
const tag=e=>`<span class="tag t-${e}">${e==='CORE'?'Core':e==='ROB'?'Robots':e==='USR'?'Users':e}</span>`;
const refs=a=>a&&a.length?`<ul class="code-refs">${a.map(x=>`<li><code>${x}</code></li>`).join('')}</ul>`:'';
"""


def page(title, body, svgs, script):
    stages = "".join(f'<template id="svg-{k}">{v}</template>' for k, v in svgs.items())
    return f"""<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{title}</title><style>{BASE_CSS}</style></head><body><div class="wrap">{body}</div>{stages}
<script>{ENGINE_JS}
$$('[data-svg]').forEach(el=>el.innerHTML=$('#svg-'+el.dataset.svg).innerHTML);
{script}</script></body></html>"""


def cropped(svg, vb):
    m = svg.markup()
    return m.replace(f'viewBox="0 0 {svg.w} {svg.h}"', f'viewBox="{vb}"', 1).replace(f'width="{svg.w}" height="{svg.h}" ', "", 1)


ARCH = cropped(architecture(title=False), "20 70 1760 1130")
KEEP = ["backend"]

LAYERS = [
    dict(id="all", name="Everything", e="CORE", keys=[], title="The whole system",
         body="Two browser roles and the robot processes sit outside one Python backend. Inside it, the FastAPI gateway and fleet server (E4), "
              "the shared core and the three other engines run in one asyncio event loop. PostgreSQL (E3) is the only durable store.",
         code=["backend/app/main.py", "backend/app/core/simulation.py"]),
    dict(id="users", name="Users & dashboard", e="USR", keys=["users", "L-users-ui", "ui", "L-ui-gw"], title="Users and the React dashboard (E4)",
         body="Customers place orders; the operations team watches the 3D / 2D warehouse, inventory, robots, the Algorithm Lab and the "
              "Database page. The browser only talks REST to change things and listens on one WebSocket for every live update.",
         code=["frontend/src/app/App.tsx", "frontend/src/store/useStore.ts (WebSocket reducer)"]),
    dict(id="gw", name="E4 gateway", e="E4", keys=["gw", "L-ui-gw", "L-gw-e1", "L-gw-e2", "L-gw-e3", "bus", "L-bus-gw"], title="E4 · FastAPI gateway",
         body="REST routers call the engines directly: orders, restock and cancel go to E1; planner strategy, grid and the Algorithm Lab go to E2; "
              "inventory, readable views, the read-only SQL console and the race demo go to E3. The WebSocket hub subscribes to the event bus "
              "and pushes a snapshot on connect, then only changes.",
         code=["engines/e4_comms/rest/orders.py · inventory.py · control.py", "engines/e4_comms/ws/hub.py"]),
    dict(id="core", name="Core & event bus", e="CORE", keys=["core", "bus", "L-fleet-core", "L-core-e1", "L-core-e2", "L-core-db", "L-bus-gw"],
         title="Core · Simulation tick loop and event bus",
         body="Every 500 ms the core runs one tick: collect robot telemetry → E2 after_moves (free past bookings, check collisions, replan, detect "
              "deadlocks) → E1 on_tick (advance every task) → E2 pre_tick (safety interlock) → write robot rows to PostgreSQL → push the tick. "
              "Engines never call the WebSocket: they publish to the event bus (Observer) and the hub forwards it.",
         code=["core/simulation.py · on_tick()", "core/clock.py (SimClock)", "core/events.py (EventBus)"]),
    dict(id="e1", name="E1 dispatch", e="E1", keys=["e1", "L-gw-e1", "L-core-e1", "L-e1-e2", "L-e1-e3"], title="E1 · Dispatch & Scheduling (the hub)",
         body="Keeps every task on a min-heap keyed (score, deadline, seq) with aging, picks the cheapest robot "
              "(distance + 0.1 × (100 − battery)), asks E2 for a route, runs the pick through E3's transaction and drives each task "
              "QUEUED → ASSIGNED → PICKING → PICKED → DONE. Charging docks are a bounded semaphore.",
         code=["engines/e1_dispatch/dispatcher.py", "queue.py · aging.py · matcher.py · docks.py"]),
    dict(id="e2", name="E2 path planning", e="E2", keys=["e2", "rt", "L-e1-e2", "L-e2-rt", "L-e2-fleet", "L-core-e2", "L-gw-e2"],
         title="E2 · Path Planning",
         body="plan(robot, goal) runs Cooperative A* over (cell, t) against the reservation table (vertex + swap checks, WAIT allowed) and "
              "returns a timed path, or WAIT plus the robot that blocks. The path leaves through the send_path callback to the fleet server. "
              "Each tick it frees past bookings, replans off-plan robots and breaks deadlocks with wait-die.",
         code=["engines/e2_path_planning/fleet_router.py", "cooperative_astar.py · reservations.py · deadlock.py"]),
    dict(id="e3", name="E3 inventory", e="E3", keys=["e3", "db", "L-e1-e3", "L-gw-e3", "L-e3-db", "L-db-e3", "L-core-db"],
         title="E3 · Inventory engine and PostgreSQL",
         body="The single source of truth: 3NF tables with foreign keys. Stock is checked before an order is accepted (409 if short) and every "
              "pick is one transaction holding SELECT … FOR UPDATE. Triggers guard status changes and raise low-stock alerts; LISTEN/NOTIFY "
              "brings every row change back to the dashboard.",
         code=["engines/e3_inventory/stock.py · pick.py · repository.py · listener.py", "database/schema.sql · triggers.sql"]),
    dict(id="rob", name="Robots", e="ROB", keys=["robots", "L-rob-fleet", "fleet", "L-fleet-core", "L-e2-fleet"], title="Robot processes and the fleet server (E4)",
         body="Each robot is its own operating-system process. It connects over TCP (newline JSON on port 9100), receives assign_path, "
              "follows it tick by tick and reports hello, telemetry, heartbeat and task_done. Three missed 1 s heartbeats mark it offline; "
              "the core then tells E2 (stopped) and E1 (task re-queued with its original key).",
         code=["engines/e4_comms/robots/robot_process.py", "engines/e4_comms/tcp/fleet_server.py · heartbeat.py"]),
]

STEPS = [
    dict(l="Item list received", e="E4", keys=["users", "L-users-ui", "ui", "L-ui-gw", "gw", "L-gw-e1", "e1"],
         what="The confirmed item list arrives as POST /api/orders. Pydantic validates it (422 names a bad field) and the gateway calls the dispatcher.",
         code=["rest/orders.py · create_order()", "e1_dispatch/dispatcher.py:107 · submit()"],
         ex='{"customer_id":1,"items":[{"product_id":7,"qty":2}],"urgency":"same_day"}'),
    dict(l="Inventory checked", e="E3", keys=["e1", "L-e1-e3", "e3", "L-e3-db", "db"],
         what="Before anything is queued, E3 checks each line against the inventory table. If no bin holds enough, StockError becomes HTTP 409 and the order never enters the queue.",
         code=["e3_inventory/stock.py:24 · allocate()"], ex="qty 50 of product 7 → 409 “largest bin has 35”"),
    dict(l="Product locations found", e="E3", keys=["e3", "db", "L-e1-e3", "e1"],
         what="allocate() returns the fullest bin for each product with its access cell (the aisle cell in front of the shelf, seeded from E2's grid).",
         code=["e3_inventory/stock.py · allocate()", "e3_inventory/seed.py:36 · access_cell()"], ex="HDMI Adapter → R02 · Shelf 3 · Slot 05"),
    dict(l="Picking tasks created", e="E1", keys=["e1", "L-e1-e3", "e3", "db", "L-db-e3", "bus", "L-bus-gw", "gw", "ui"],
         what="repo.create_order() writes orders, order_items and one task per zone (QUEUED). E1 pushes each task on the min-heap; the row_change NOTIFY and the queue event reach the browser.",
         code=["e3_inventory/repository.py:52 · create_order()", "e1_dispatch/queue.py · push()"], ex="order 1041 → task 41, QUEUED"),
    dict(l="Robot assigned", e="E1", keys=["e1", "core", "L-core-e1", "bus", "L-bus-gw", "gw"],
         what="The dispatcher pops the smallest key and the greedy matcher scores every idle robot with ≥ 20 % battery; the cheapest wins. The decision is published on the bus.",
         code=["dispatcher.py:162 · _dispatch_round()", "dispatcher.py:189 · _assign()", "matcher.py · GreedyMatcher"], ex="R4: 31 + 0.1 × (100 − 63) = 34.7"),
    dict(l="Route calculated", e="E2", keys=["e1", "L-e1-e2", "e2", "L-e2-rt", "rt"],
         what="E1 calls router.plan(robot, bin access cell, t, 'to_bin'). Cooperative A* searches (cell, t), checks vertex and swap conflicts against the reservation table, books the path and returns it.",
         code=["dispatcher.py:176 · router.plan(…)", "fleet_router.py:43 · plan()", "cooperative_astar.py:25 · plan()"], ex="15 steps · Cooperative A* · 0 waits"),
    dict(l="Robot navigating", e="E2", keys=["e2", "L-e2-fleet", "fleet", "L-rob-fleet", "robots", "L-fleet-core", "core", "L-core-e2"],
         what="The path goes out as assign_path over TCP. Each tick the robot reports telemetry; the core calls E2 after_moves (replan if off-plan, collision check) and pre_tick (interlock).",
         code=["core/simulation.py:151 · _send_path()", "fleet_router.py:100 · after_moves()", "fleet_router.py:138 · pre_tick()"], ex='{"type":"assign_path","path":[[t,r,c],…]}'),
    dict(l="Picking items", e="E3", keys=["core", "L-core-e1", "e1", "L-e1-e3", "e3", "L-e3-db", "db"],
         what="When E2 reports the robot has arrived, E1 parks it and opens E3's PickTransaction: BEGIN; SELECT qty … FOR UPDATE. The row stays locked while the robot picks.",
         code=["dispatcher.py:252 · _start_pick()", "e3_inventory/pick.py:31 · begin()"], ex="R02-L3-S05 locked · lock timeout 2 s"),
    dict(l="Inventory updated", e="E3", keys=["e1", "L-e1-e3", "e3", "L-e3-db", "db", "L-db-e3", "bus", "L-bus-gw", "gw", "ui"],
         what="commit(): UPDATE inventory, task → PICKED, INSERT execution_history, COMMIT. If stock vanished, the transaction rolls back and E1 re-routes to alternative_bin(). NOTIFY updates the dashboard.",
         code=["e3_inventory/pick.py:50 · commit()", "dispatcher.py:292 · _pick_failed()", "database/triggers.sql · trg_low_stock"], ex="R02-L3-S05: 35 → 33 · COMMIT"),
    dict(l="Delivering to OUTBOX", e="E2", keys=["e1", "L-e1-e2", "e2", "rt", "L-e2-rt", "L-e2-fleet", "fleet", "robots", "L-rob-fleet"],
         what="E1 asks E2 for a second route, to an OUTBOX cell. The same booking, TCP and per-tick replanning loop moves the robot.",
         code=["dispatcher.py:290 · router.plan(…, 'to_pack')"], ex="mission to_pack"),
    dict(l="Order completed", e="E1", keys=["e1", "L-e1-e3", "e3", "db", "bus", "L-bus-gw", "gw", "ui"],
         what="At OUTBOX the task becomes DONE. When every task is done, _sync_order sets the order to SHIPPED (trg_status allows only legal transitions) and pushes order_status. The robot returns to parking.",
         code=["dispatcher.py:305 · _finish()", "dispatcher.py:395 · _sync_order()", "database/triggers.sql · trg_status"], ex="order 1041 → SHIPPED"),
]

OWNERS = [
    dict(n="PostgreSQL (E3)", e="E3", keys=["db", "e3"], where="Durable, on disk",
         items=["products, racks, bins (with access cell), inventory", "customers, orders, order_items, tasks", "robots, charging_docks, execution_history, alerts",
                "rules: foreign keys, trg_status, trg_low_stock"], life="Committed data survives a database restart (NFR15). The demo backend drops and reseeds the schema each time it starts."),
    dict(n="E1 memory", e="E1", keys=["e1"], where="In the backend process",
         items=["task min-heap (score, deadline, seq) with aging", "task lifecycle objects, putaway jobs", "dock semaphore and holders", "metrics, last dispatch decision"],
         life="Lives while the backend runs; every task change is also written to PostgreSQL."),
    dict(n="E2 memory", e="E2", keys=["e2", "rt"], where="In the backend process",
         items=["reservation table: vertex (cell, t), edges, parked cells", "each robot's timed path and last plan", "wait-for pointers for deadlock detection",
                "collision checker (independent proof)"], life="Rebuilt by replanning; never stored."),
    dict(n="Core", e="CORE", keys=["core", "bus"], where="In the backend process",
         items=["simulation clock t (500 ms ticks), speed, pause", "robot objects: cell, battery, state, mission", "event bus subscribers", "current scenario"],
         life="Robot rows are copied to PostgreSQL every tick."),
    dict(n="E4 communication", e="E4", keys=["gw", "fleet"], where="In the backend process",
         items=["open WebSocket clients", "TCP connection per robot", "last heartbeat time per robot (offline after 3 misses)"],
         life="Reconnects rebuild it."),
    dict(n="Robot processes", e="ROB", keys=["robots", "L-rob-fleet"], where="Separate OS processes",
         items=["own position and battery while following the assigned path", "the current timed path and task id"], life="A killed process is detected in ≤ 3 s."),
    dict(n="Browser", e="USR", keys=["ui", "users"], where="Each user's tab",
         items=["a copy: snapshot on connect, then WebSocket diffs", "nothing authoritative; every change goes through REST"], life="Refreshing reloads the snapshot."),
]

arch_body = f"""
<div class="eyebrow">S3.1 · System architecture · as built in Sprint 2</div>
<h1><span>Team 02</span> Architecture in Motion</h1>
<p class="lead">The Intelligent Warehouse &amp; Robot Management System as it runs today: how the layers fit together, how one order travels
through them, and which part owns which state. Every box, arrow and step below matches the code in <code>backend/app</code> and <code>frontend/src</code>.</p>
<div class="chips"><span class="chip"><b>4</b>engines</span><span class="chip"><b>1</b>core tick loop · 500 ms</span><span class="chip"><b>1</b>event bus → WebSocket</span>
<span class="chip"><b>1</b>database · PostgreSQL</span><span class="chip"><b>E1</b>hub</span><span class="chip"><b>0</b>runtime E2–E3 calls</span></div>
<nav class="tabs"><button class="on" data-s="s1"><small>01</small>Layers</button><button data-s="s2"><small>02</small>One order</button><button data-s="s3"><small>03</small>State ownership</button></nav>
<div class="grid">
 <div class="stage" id="stage" data-svg="arch"></div>
 <div class="panel">
  <section class="scene on" id="s1"><div class="card"><div class="btns" id="layerBtns"></div></div><div class="card" id="layerCard" style="margin-top:12px"></div>
   <div class="ctl" style="margin-top:12px"><button id="tour">Walk through the layers</button></div></section>
  <section class="scene" id="s2"><div class="card"><div class="ctl"><button id="prev">Previous</button><button id="play">Play</button><button id="next">Next</button><span class="grow"></span><span class="muted" id="cnt"></span></div></div>
   <div class="card" id="stepCard" style="margin-top:12px"></div><div class="card" style="margin-top:12px"><ol class="steps" id="steps"></ol></div></section>
  <section class="scene" id="s3"><div class="card"><h3>Who owns which state</h3><p class="muted">Click an owner to see where it lives in the architecture.
   Only PostgreSQL is durable; everything else lives in memory while the backend runs.</p></div><div class="owners" id="owners" style="margin-top:12px"></div></section>
 </div>
</div>
<p class="foot">Team 02 · KLE Technological University · Guide Dr. Jayalaxmi G.N. · Diagram generated from docs/diagrams/generate_diagrams.py.</p>
"""

arch_script = f"""
const KEEP={json.dumps(KEEP)},L={json.dumps(LAYERS)},S={json.dumps(STEPS)},O={json.dumps(OWNERS)};
const show=k=>light('#stage',k.length?k.concat(KEEP):[]);
tabs();
function layer(i){{const x=L[i];$$('#layerBtns button').forEach((b,j)=>b.classList.toggle('on',j===i));
 $('#layerCard').innerHTML=`${{tag(x.e)}}<h3 style="display:inline">${{x.title}}</h3><p>${{x.body}}</p>${{refs(x.code)}}`;show(x.keys)}}
$('#layerBtns').innerHTML=L.map((x,i)=>`<button>${{x.name}}</button>`).join('');$$('#layerBtns button').forEach((b,i)=>b.onclick=()=>{{stopTour();layer(i)}});
let tourT=null;function stopTour(){{clearInterval(tourT);tourT=null;$('#tour').textContent='Walk through the layers'}}
$('#tour').onclick=()=>{{if(tourT)return stopTour();let i=1;layer(i);$('#tour').textContent='Stop';tourT=setInterval(()=>{{i=i%(L.length-1)+1;layer(i)}},3800)}};
layer(0);
let cur=0,playT=null;
function step(i){{cur=(i+S.length)%S.length;const x=S[cur];
 $('#stepCard').innerHTML=`<div class="muted" style="font-size:12px;font-weight:700">STEP ${{cur+1}} OF ${{S.length}}</div>${{tag(x.e)}}<h3 style="display:inline">${{x.l}}</h3><p>${{x.what}}</p>
  <p class="muted" style="font-size:13px">Example (order 1041): <code>${{x.ex}}</code></p>${{refs(x.code)}}`;
 $$('#steps li').forEach((li,j)=>{{li.classList.toggle('on',j===cur);li.classList.toggle('done',j<cur)}});$('#cnt').textContent=`${{cur+1}} / ${{S.length}}`;show(x.keys)}}
$('#steps').innerHTML=S.map((x,i)=>`<li><b>${{i+1}}</b>${{x.l}}<em style="color:var(--${{x.e.toLowerCase()}})">${{x.e}}</em></li>`).join('');
$$('#steps li').forEach((li,i)=>li.onclick=()=>{{stopPlay();step(i)}});
function stopPlay(){{clearInterval(playT);playT=null;$('#play').textContent='Play'}}
$('#prev').onclick=()=>{{stopPlay();step(cur-1)}};$('#next').onclick=()=>{{stopPlay();step(cur+1)}};
$('#play').onclick=()=>{{if(playT)return stopPlay();$('#play').textContent='Pause';playT=setInterval(()=>{{if(cur===S.length-1)return stopPlay();step(cur+1)}},4200)}};
$('#owners').innerHTML=O.map((x,i)=>`<div class="owner" data-i="${{i}}">${{tag(x.e)}}<h4 style="display:inline">${{x.n}}</h4><div class="muted" style="font-size:12px;margin-top:4px">${{x.where}}</div>
 <ul>${{x.items.map(t=>`<li>${{t}}</li>`).join('')}}</ul><div class="life">${{x.life}}</div></div>`).join('');
$$('.owner').forEach(c=>c.onclick=()=>{{$$('.owner').forEach(o=>o.classList.toggle('on',o===c));show(O[+c.dataset.i].keys)}});
window.addEventListener('scene',e=>{{stopTour();stopPlay();$$('.owner').forEach(o=>o.classList.remove('on'));
 if(e.detail==='s1')layer(0);if(e.detail==='s2')step(cur);if(e.detail==='s3')show([])}});
"""
open(f"{OUT}/S3_1_architecture_in_motion.html", "w", encoding="utf-8").write(page("Team 02 · Architecture in Motion", arch_body, {"arch": ARCH}, arch_script))

INTER = cropped(interaction(title=False), "100 90 1600 830")
PAIRS = [
    dict(id="e1e2", n="E1 ↔ E2", keys=["b-e1", "b-e2", "x-e1e2"], sum="E1 asks for every route; E2 answers with a timed path or WAIT. A plain in-process function call.",
         m=[["→", "router.plan(robot, goal, t, mission)", "call", "dispatcher.py:176 (pick) · :290 (OUTBOX) · :299 (re-route) · :329 (home) · :347 (dock)"],
            ["←", "PlanResult: timed path [(t, cell)…], or None → WAIT in place + blocked_by", "call", "fleet_router.py:43 · plan()"],
            ["→", "router.arrived(robot, t) every tick", "call", "dispatcher.py:224 · _advance()"],
            ["→", "router.park(robot, t) while picking or charging", "call", "dispatcher.py:255 · :318"]]),
    dict(id="e1e3", n="E1 ↔ E3", keys=["b-e1", "b-e3", "x-e1e3"], sum="E1 never writes SQL itself: it calls E3's stock, repository and transaction code.",
         m=[["→", "allocate(items): stock check, 409 if short", "SQL", "stock.py:24 · called from dispatcher.submit() :107"],
            ["→", "create_order(): orders, order_items, tasks", "SQL", "repository.py:52"],
            ["→", "set_task() / set_order_status(), guarded by trg_status", "SQL", "repository.py:80 · :73"],
            ["→", "PickTransaction.begin(): BEGIN; SELECT … FOR UPDATE", "SQL", "pick.py:31 · dispatcher.py:252"],
            ["←", "commit(): stock −qty, task PICKED, history row, COMMIT", "SQL", "pick.py:50"],
            ["←", "ROLLBACK → alternative_bin() → robot re-routed", "SQL", "stock.py:46 · dispatcher.py:292"],
            ["→", "restock() after a putaway trip from INBOX", "SQL", "repository.py:152 · dispatcher.py:83"]]),
    dict(id="e1e4", n="E1 ↔ E4", keys=["b-e1", "b-e4", "x-e1e4", "core"], sum="Users reach E1 through REST; E1 reaches users through the event bus. Robot failures arrive through the core.",
         m=[["←", "POST /api/orders → dispatcher.submit()", "REST", "rest/orders.py:13"],
            ["←", "POST /api/inventory/restock → request_restock()", "REST", "rest/inventory.py:25"],
            ["←", "DELETE /api/orders/{id} → cancel()", "REST", "rest/orders.py:37"],
            ["←", "3 missed heartbeats → _on_offline → on_robot_offline()", "core", "simulation.py:172 · dispatcher.py:351"],
            ["→", "queue, dispatch_decision, order_status, metrics", "bus", "dispatcher.py:197 · :395 · :432"]]),
    dict(id="e2e4", n="E2 ↔ E4", keys=["b-e2", "b-e4", "x-e2e4", "core"], sum="Paths leave E2 through the fleet server; positions come back through the core tick loop.",
         m=[["→", "send_path → {\"type\":\"assign_path\",\"path\":[[t,r,c],…]}", "TCP", "fleet_router.py:70 · simulation.py:151"],
            ["→", "path, conflict, deadlock events; reservation diff in every tick", "bus", "fleet_router.py:56 · :103 · :160 · simulation.py:239"],
            ["←", "telemetry → robot cell; after_moves(t), pre_tick(t)", "core", "simulation.py:167 · :230 · :236"],
            ["←", "stopped(robot, 'paused' / 'went offline')", "core", "simulation.py:180 · :196"],
            ["←", "PUT /api/planner/strategy · PUT /api/grid · POST /api/lab/search", "REST", "rest/control.py:71–119"]]),
    dict(id="e3e4", n="E3 ↔ E4", keys=["b-e3", "b-e4", "x-e3e4"], sum="The dashboard reads E3 directly over REST; E3 pushes changes back with PostgreSQL NOTIFY.",
         m=[["→", "pg_notify low_stock / row_change → DbListener → bus", "bus", "triggers.sql:42 · :54 · listener.py:30"],
            ["←", "GET /api/products · /inventory · /bins · /racks · /views/{name} · /alerts", "REST", "rest/inventory.py"],
            ["←", "POST /api/db/query (read-only transaction) · /api/db/race-demo", "REST", "rest/inventory.py:79 · :84"],
            ["←", "robot rows written every tick (core → E3)", "core", "simulation.py · repo.sync_robots()"]]),
    dict(id="e2e3", n="E2 — E3", keys=["b-e2", "b-e3", "x-e2e3"], sum="No calls at runtime. The only link is at start-up: E3 builds the bins from E2's grid, and each bin's access cell later returns to E2 as a goal, through E1.",
         m=[["—", "build_seed_sql(grid): racks and access cells → bins table", "start-up", "e3_inventory/seed.py:28 · :36"],
            ["—", "access cell travels E3 → E1 → E2 as plan() goal", "via E1", "stock.py · dispatcher.py:176"]]),
]
DEPS = [["E2", "grid layout file", "nothing else; plans in memory"], ["E3", "PostgreSQL + E2's grid (seed only)", "stock, picks, NOTIFY"],
        ["E1", "E2 (routes) and E3 (stock, picks)", "the order lifecycle"], ["E4", "E1, E2, E3 and the core", "users, robots, live updates"]]

inter_body = f"""
<div class="eyebrow">S3.3 · Engine interactions and dependencies · as built in Sprint 2</div>
<h1><span>Team 02</span> Engine Interactions</h1>
<p class="lead">What each pair of engines actually exchanges, by which route, and where in the code. E1 is the hub; E4 is the only engine that faces
users and robots; E2 and E3 never call each other while the system runs.</p>
<div class="chips"><span class="chip"><b>6</b>engine pairs</span><span class="chip"><b>E1</b>hub</span><span class="chip"><b>4</b>routes: call · REST · bus · core / TCP</span>
<span class="chip"><b>0</b>runtime E2–E3 calls</span></div>
<nav class="tabs"><button class="on" data-s="p1"><small>01</small>Pairs</button><button data-s="p2"><small>02</small>Routes</button><button data-s="p3"><small>03</small>Dependencies</button></nav>
<div class="grid">
 <div class="stage" id="stage" data-svg="inter"></div>
 <div class="panel">
  <section class="scene on" id="p1"><div class="card"><div class="btns" id="pairBtns"></div></div><div class="card" id="pairCard" style="margin-top:12px"></div></section>
  <section class="scene" id="p2"><div class="card"><h3>How a message travels</h3><div class="btns" id="routeBtns" style="margin:8px 0"></div><div id="routeCard"></div></div></section>
  <section class="scene" id="p3"><div class="card"><h3>Dependencies</h3><p class="muted">Which engine needs which to start and to do its job.</p>
   <table class="t"><thead><tr><th>Engine</th><th>Depends on</th><th>Provides</th></tr></thead><tbody id="deps"></tbody></table>
   <p class="note" style="margin-top:12px">Start-up order in <code>core/simulation.py</code>: load the grid, create the router (E2) and dispatcher (E1) →
   rebuild and seed the database from the grid (E3) → start LISTEN → start the fleet server and heartbeat (E4) → spawn the robot processes →
   start the dispatcher and the 500 ms clock. REST and WebSocket are served by FastAPI around it.</p></div></section>
 </div>
</div>
<p class="foot">Team 02 · KLE Technological University · Guide Dr. Jayalaxmi G.N. · Diagram generated from docs/diagrams/generate_diagrams.py.</p>
"""
ROUTES = [["call", "Direct call", "Python function call inside the backend process (E1 → E2, E1 → E3).", ["x-e1e2", "x-e1e3", "b-e1", "b-e2", "b-e3"]],
          ["REST", "REST", "The FastAPI gateway calls an engine for a browser request.", ["x-e1e4", "x-e2e4", "x-e3e4", "b-e4"]],
          ["bus", "Event bus", "An engine publishes; the WebSocket hub pushes it to every browser. Engines never call the WebSocket.", ["x-e1e4", "x-e2e4", "x-e3e4", "b-e4", "core"]],
          ["core", "Core tick", "Robot telemetry and offline events reach E1 and E2 through the 500 ms tick loop.", ["core", "x-e1e4", "x-e2e4", "b-e1", "b-e2"]],
          ["TCP", "TCP", "Newline JSON between the fleet server and each robot process (assign_path out, telemetry in).", ["x-e2e4", "b-e4"]],
          ["SQL", "SQL", "Only E3's code talks to PostgreSQL; others call E3.", ["x-e1e3", "b-e3"]]]
inter_script = f"""
const P={json.dumps(PAIRS)},R={json.dumps(ROUTES)},D={json.dumps(DEPS)};
tabs();
const badge=r=>`<span class="route r-${{r.replace(/[^A-Za-z]/g,'')}}">${{r}}</span>`;
function pair(i){{const x=P[i];$$('#pairBtns button').forEach((b,j)=>b.classList.toggle('on',j===i));light('#stage',x.keys);
 $('#pairCard').innerHTML=`<h3>${{x.n}}</h3><p class="muted">${{x.sum}}</p><table class="t"><thead><tr><th></th><th>Message</th><th>Route</th></tr></thead><tbody>
 ${{x.m.map(r=>`<tr><td><b>${{r[0]}}</b></td><td>${{r[1]}}<div class="muted" style="font-size:12px;margin-top:2px"><code>${{r[3]}}</code></div></td><td>${{badge(r[2])}}</td></tr>`).join('')}}</tbody></table>`}}
$('#pairBtns').innerHTML=P.map(x=>`<button>${{x.n}}</button>`).join('');$$('#pairBtns button').forEach((b,i)=>b.onclick=()=>pair(i));
function route(i){{const r=R[i];$$('#routeBtns button').forEach((b,j)=>b.classList.toggle('on',j===i));light('#stage',r[3]);
 const rows=P.flatMap(p=>p.m.filter(m=>m[2]===r[0]).map(m=>[p.n].concat(m)));
 $('#routeCard').innerHTML=`<p>${{badge(r[0])}} ${{r[2]}}</p><table class="t"><tbody>${{rows.map(m=>`<tr><td style="white-space:nowrap"><b>${{m[0]}}</b> ${{m[1]}}</td><td>${{m[2]}}<div class="muted" style="font-size:12px"><code>${{m[4]}}</code></div></td></tr>`).join('')}}</tbody></table>`}}
$('#routeBtns').innerHTML=R.map(r=>`<button>${{r[1]}}</button>`).join('');$$('#routeBtns button').forEach((b,i)=>b.onclick=()=>route(i));
$('#deps').innerHTML=D.map(d=>`<tr><td>${{tag(d[0])}}</td><td>${{d[1]}}</td><td>${{d[2]}}</td></tr>`).join('');
window.addEventListener('scene',e=>{{if(e.detail==='p1')pair(0);if(e.detail==='p2')route(0);if(e.detail==='p3')light('#stage',[])}});
pair(0);
"""
open(f"{OUT}/S3_3_engine_interactions.html", "w", encoding="utf-8").write(page("Team 02 · Engine Interactions", inter_body, {"inter": INTER}, inter_script))
print("pages ok")
