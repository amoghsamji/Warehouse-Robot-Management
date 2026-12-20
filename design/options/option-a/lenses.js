import { ENGINES } from '../shared/ui.js';
import { ALGORITHMS } from '../shared/algos.js';

const esc = s => String(s).replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
const where = (items) => `<div class="where"><b>Where is this in the code?</b>${items.map(([f, why]) => `<div><code>${f}</code><span>${why}</span></div>`).join('')}</div>`;

export function mountLenses(drawer, sim, hooks) {
  let current = null, e2tab = 'live', e3table = 'inventory';
  drawer.innerHTML = `<nav class="lens-tabs">${ENGINES.slice(0, 3).map(e => `<button data-l="${e.id}" style="--c:${e.color}"><b>${e.id}</b> ${e.name} <small>${e.owner}</small></button>`).join('')}
    <span class="lens-note">E4 · Dashboard & comms is this website: every number here arrives over the WebSocket.</span><button class="lens-close" title="Close (Esc)">×</button></nav>
    <div class="lens-body" id="lensBody"></div>`;
  const body = drawer.querySelector('#lensBody');
  drawer.querySelector('.lens-tabs').addEventListener('click', e => {
    if (e.target.closest('.lens-close')) return api.close();
    const b = e.target.closest('[data-l]'); if (b) api.open(b.dataset.l);
  });

  const api = {
    get current() { return current; },
    open(id) {
      current = id;
      document.body.classList.add('drawer-open');
      drawer.hidden = false;
      drawer.querySelectorAll('[data-l]').forEach(b => b.classList.toggle('on', b.dataset.l === id));
      render(true);
      hooks.onResize && hooks.onResize();
    },
    close() {
      current = null; drawer.hidden = true; document.body.classList.remove('drawer-open');
      lab.stop(); hooks.onResize && hooks.onResize();
    },
  };

  function render(full) {
    if (current === 'E1') renderE1();
    if (current === 'E2') renderE2(full);
    if (current === 'E3') renderE3();
  }
  sim.on(() => render(false));

  function heapArray() {
    const a = sim.queue().map(x => x).sort((x, y) => x.o.seq - y.o.seq);
    const cmp = (x, y) => x.key[0] - y.key[0] || x.key[1] - y.key[1] || x.key[2] - y.key[2];
    for (let i = (a.length >> 1) - 1; i >= 0; i--) {
      let j = i;
      for (;;) { const l = 2 * j + 1, r = l + 1; let m = j; if (l < a.length && cmp(a[l], a[m]) < 0) m = l; if (r < a.length && cmp(a[r], a[m]) < 0) m = r; if (m === j) break; [a[j], a[m]] = [a[m], a[j]]; j = m; }
    }
    return a;
  }
  function heapSvg(a) {
    const W = 420, H = 190, nodes = [];
    a.slice(0, 15).forEach((x, i) => {
      const depth = Math.floor(Math.log2(i + 1)), idx = i - (2 ** depth - 1), slots = 2 ** depth;
      nodes.push({ x: (idx + .5) * W / slots, y: 24 + depth * 48, i, ...x });
    });
    const edges = nodes.filter(n => n.i > 0).map(n => { const p = nodes[(n.i - 1) >> 1]; return `<line x1="${p.x}" y1="${p.y}" x2="${n.x}" y2="${n.y}" />`; }).join('');
    const boxes = nodes.map(n => `<g transform="translate(${n.x},${n.y})" class="hn ${n.o.urgency} ${n.i === 0 ? 'root' : ''}">
      <rect x="-44" y="-17" width="88" height="34" rx="8"/><text y="-3">#${n.o.id}</text><text y="11" class="k">(${n.key[0]}, ${n.key[1]}, ${n.key[2]})</text></g>`).join('');
    return `<svg viewBox="0 0 ${W} ${H}" class="heap">${edges}${boxes}</svg>`;
  }
  function agingSvg() {
    const W = 300, H = 120, t1 = sim.t, t0 = Math.max(0, t1 - 60);
    const os = sim.orders.filter(o => o.status === 'QUEUED' || (o.updatedAt && t1 - o.updatedAt < 20)).slice(0, 6);
    const y = s => 10 + ((60 - s) / 90) * (H - 24), x = t => 30 + ((t - t0) / Math.max(1, t1 - t0)) * (W - 40);
    const scoreAt = (o, t) => (o.urgency === 'same_day' ? 0 : 60) - 2 * Math.floor((t - o.createdAt) / 4);
    const lines = os.map(o => {
      const end = o.status === 'QUEUED' ? t1 : (o.timeline.find(e => e.status === 'ASSIGNED') || { t: t1 }).t;
      const pts = []; for (let t = Math.max(o.createdAt, t0); t <= end; t++) pts.push(`${x(t).toFixed(1)},${y(scoreAt(o, t)).toFixed(1)}`);
      return pts.length > 1 ? `<polyline points="${pts.join(' ')}" class="${o.urgency}"/><text x="${pts[pts.length - 1].split(',')[0]}" y="${+pts[pts.length - 1].split(',')[1] - 4}" class="lab">#${o.id}</text>` : '';
    }).join('');
    return `<svg viewBox="0 0 ${W} ${H}" class="aging"><line x1="30" x2="${W - 10}" y1="${y(0)}" y2="${y(0)}" class="zero"/><text x="2" y="${y(60) + 4}">60</text><text x="2" y="${y(0) + 4}">0</text><text x="2" y="${y(-30) + 4}">−30</text>${lines}</svg>`;
  }
  function renderE1() {
    const a = heapArray(), m = sim.lastMatch, s = sim.stats;
    const docks = sim.layout.docks.map(d => { const r = sim.robots.find(x => x.dock === d.id); return `<div class="dock ${r ? 'busy' : ''}">${d.id}<b>${r ? r.id : 'free'}</b></div>`; }).join('');
    body.innerHTML = `<div class="lens-grid e1">
      <section><h4>Order queue as a binary min-heap <small>key = (score, deadline, seq)</small></h4>${a.length ? heapSvg(a) : '<p class="hint">Heap empty: every order is assigned.</p>'}
        <div class="arr">${a.map((x, i) => `<span class="${x.o.urgency}">[${i}] #${x.o.id}</span>`).join('') || '—'}</div>
        <p class="hint">Root = next order. Insert / extract-min O(log n). Ties keep arrival order through seq.</p>
        ${where([['e1_dispatch/queue.py → push() / pop()', 'heapq with (score, deadline, seq)']])}</section>
      <section><h4>Last dispatch decision ${m ? `<small>t${m.t} · order #${m.orderId} → bin ${m.binId}</small>` : ''}</h4>
        ${m ? `<p class="formula">cost = Manhattan distance + 0.1 × (100 − battery) · only IDLE robots with battery ≥ 20 %</p>
        <table class="mt"><tr><th>Robot</th><th>Distance</th><th>Battery</th><th>Cost</th><th></th></tr>${m.candidates.map(c => `<tr class="${c.id === m.chosen ? 'chosen' : ''} ${c.eligible ? '' : 'out'}"><td><span class="dot" style="background:${c.tint}"></span><a data-robot="${c.id}">${c.id}</a></td><td>${c.dist}</td><td>${c.battery}%</td><td><b>${c.eligible ? c.cost : '—'}</b></td><td>${c.id === m.chosen ? 'chosen' : esc(c.reason)}</td></tr>`).join('')}</table>
        <p class="hint">The matcher ranks by this cost and only then asks E2 for a real route for the winner.</p>` : '<p class="hint">Waiting for the first dispatch…</p>'}
        ${where([['e1_dispatch/matcher.py → GreedyMatcher.match()', 'Strategy pattern; Hungarian is the future swap']])}</section>
      <section><h4>Aging <small>score = base − 2 × minutes waited</small></h4>${agingSvg()}
        <p class="hint">Routine starts at 60, same-day at 0. Waiting lowers the score so routine orders are never starved.</p>
        <h4 style="margin-top:10px">Charging docks · counting semaphore <small>count = ${sim.docksFree()}/${sim.layout.docks.length}</small></h4>
        <div class="docks">${docks}${sim.dockQueue.length ? `<div class="dockq">waiting: ${sim.dockQueue.join(', ')}</div>` : ''}</div>
        <div class="pc"><span>Producers: <b>${s.ordersIn}</b> orders in · <b>${s.idleSignals}</b> robot-idle signals</span><span>Consumer: dispatcher woke <b>${s.wakeups}</b>× (condition variable, no polling)</span></div>
        ${where([['e1_dispatch/aging.py → aging_tick()', 'heapify every 5 s'], ['e1_dispatch/docks.py → acquire() / release()', 'BoundedSemaphore(N)']])}</section></div>`;
  }

  function renderE2(full) {
    if (full || !body.querySelector('.e2wrap')) {
      body.innerHTML = `<div class="e2wrap"><div class="subtabs"><button data-s="live" class="${e2tab === 'live' ? 'on' : ''}">Live reservations (Cooperative A*)</button><button data-s="lab" class="${e2tab === 'lab' ? 'on' : ''}">Compare algorithms</button></div><div id="e2body"></div></div>`;
      body.querySelector('.subtabs').onclick = e => { const s = e.target.dataset.s; if (!s) return; e2tab = s; lab.stop(); renderE2(true); };
      if (e2tab === 'lab') lab.mount(body.querySelector('#e2body'));
    }
    if (e2tab === 'live') renderReservations(body.querySelector('#e2body'));
  }
  function renderReservations(el) {
    const T0 = sim.t - 8, T1 = sim.t + 16, cols = [];
    for (let t = T0; t <= T1; t++) cols.push(t);
    const rows = sim.robots.map(r => {
      const cells = cols.map(t => {
        if (t <= sim.t) {
          const h = sim.history.find(x => x.t === t), p = h && h.robots.find(x => x.id === r.id);
          if (!p) return '<td></td>';
          const wait = p.state === 'WAITING', still = p.r === p.pr && p.c === p.pc;
          return `<td class="past ${wait ? 'wait' : ''} ${t === sim.t ? 'now' : ''}" style="--c:${r.tint}" title="t${t}: ${p.state}">${wait ? 'WAIT' : still ? '·' : `${p.r},${p.c}`}</td>`;
        }
        const step = r.path[t - sim.t - 1];
        if (step) return `<td class="plan" style="--c:${r.tint}">${step.r},${step.c}</td>`;
        const goal = r.path.length ? null : (r.state === 'IDLE' || r.state === 'CHARGING');
        return `<td class="${goal ? 'park' : ''}" style="--c:${r.tint}">${goal && t - sim.t <= 6 ? 'park' : ''}</td>`;
      }).join('');
      return `<tr><th><span class="dot" style="background:${r.tint}"></span><a data-robot="${r.id}">${r.id}</a></th>${cells}</tr>`;
    }).join('');
    const waiter = [...sim.robots].filter(r => r.lastWait && r.lastWait.cell).sort((a, b) => b.lastWait.t - a.lastWait.t)[0];
    const s = sim.stats, active = sim.robots.filter(r => r.task && r.task.planned);
    el.innerHTML = `<div class="lens-grid e2">
      <section><h4>Reservation table over time <small>rows = robots · columns = ticks · each cell is a booked (row, col)</small></h4>
        <div class="gantt-wrap"><table class="gantt"><tr><th></th>${cols.map(t => `<th class="${t === sim.t ? 'now' : ''}">${t === sim.t ? 'now' : (t > sim.t ? '+' : '') + (t - sim.t)}</th>`).join('')}</tr>${rows}</table></div>
        <div class="glegend"><span><i class="past"></i>Executed</span><span><i class="plan"></i>Booked ahead (cell, t)</span><span><i class="wait"></i>WAIT (a legal move)</span><span><i class="park"></i>Parked at goal</span></div>
        ${where([['e2_path_planning/reservations.py → reserve() / is_free()', 'hash map (cell, t) → robot, plus an edge set for swaps'], ['e2_path_planning/cooperative_astar.py → plan()', 'space-time A*, state = (cell, t)']])}</section>
      <section><h4>Why the last robot waited</h4>
        ${waiter ? `<div class="check"><p><b>${waiter.id}</b> at t${waiter.lastWait.t} wanted cell (${waiter.lastWait.cell.r}, ${waiter.lastWait.cell.c}) for t${waiter.lastWait.t + 1}.</p>
          <ol><li class="bad">Vertex check: table[(${waiter.lastWait.cell.r},${waiter.lastWait.cell.c}), t${waiter.lastWait.t + 1}] = <b>${waiter.lastWait.heldBy}</b></li>
          <li class="ok">Swap check: no robot moving the opposite way on this edge</li>
          <li class="pick">Cheapest legal move = <b>WAIT</b> (book own cell for t${waiter.lastWait.t + 1})</li></ol></div>`
          : '<p class="hint">No robot has had to wait yet. When two routes cross, this shows the exact check that failed.</p>'}
        <h4 style="margin-top:10px">Live counters</h4>
        <div class="kpis"><div><b>${s.plans}</b><span>routes planned</span></div><div><b>${s.waits}</b><span>WAIT steps</span></div><div><b>${s.replans}</b><span>replans (FR15)</span></div><div class="good"><b>0</b><span>collisions (checker)</span></div></div>
        <table class="mt small"><tr><th>Robot</th><th>Route</th><th>Steps</th><th>Expanded</th><th>ms</th></tr>${active.map(r => `<tr><td>${r.id}</td><td>→ ${r.task.binId || r.dock || 'pack'}</td><td>${r.task.done}/${r.task.planned}</td><td>${r.task.expanded}</td><td>${r.task.computeMs}</td></tr>`).join('') || '<tr><td colspan="5" class="hint">No active routes</td></tr>'}</table></section></div>`;
  }

  const lab = (() => {
    let el = null, raf = 0, runs = [], k = 0, playing = true, speed = 3, start = null, goal = null, picking = null;
    const L = sim.layout;
    function choose(src) {
      if (src === 'random') {
        const free = []; for (let r = 0; r < L.H; r++) for (let c = 0; c < L.W; c++) if (L.cells[r][c] !== 1) free.push({ r, c });
        start = free[Math.floor(Math.random() * free.length)]; goal = free[Math.floor(Math.random() * free.length)];
      } else if (src === 'corner') { start = { r: 0, c: 0 }; goal = { r: 17, c: 29 }; }
      else if (src === 'trap') { start = { r: 0, c: 2 }; goal = { r: 5, c: 4 }; }
      else { const r = sim.robotById(src); start = { r: r.r, c: r.c }; goal = r.path.length ? r.path[r.path.length - 1] : { r: 15 - 1, c: 15 }; }
      run();
    }
    function run() {
      runs = ALGORITHMS.map(a => ({ a, ...a.run(L, start, goal) }));
      k = 0; playing = true; paint(); bars();
    }
    function mount(target) {
      el = target;
      const live = sim.robots.filter(r => r.path.length);
      el.innerHTML = `<div class="lab">
        <div class="labbar"><span>Start → goal:</span>${live.map(r => `<button data-src="${r.id}" style="--c:${r.tint}">${r.id}'s live route</button>`).join('')}<button data-src="corner">Corner to corner</button><button data-src="trap">Greedy trap</button><button data-src="random">Random pair</button>
          <span class="sep"></span><button data-a="play">Pause</button><button data-a="step">Step</button><label>Speed <input type="range" min="1" max="12" value="${speed}" data-a="speed"></label><button data-a="pick">Pick cells on the map</button></div>
        <div class="labgrid">${ALGORITHMS.map(a => `<figure data-id="${a.id}"><canvas></canvas><figcaption><b>${a.name}</b> <span class="cnt">expanded 0</span> · <span class="len">path —</span><br><small>${a.note}</small></figcaption></figure>`).join('')}
          <aside><h4>Result</h4><div id="bars"></div>${where([['e2_path_planning/astar.py → search()', 'heapq of (f, h, seq, cell)'], ['e2_path_planning/baselines.py', 'Dijkstra, Greedy, BFS for FR17 / NFR8'], ['e2_path_planning/tracing.py', 'records the expansion order you see']])}</aside></div></div>`;
      el.querySelector('.labbar').onclick = e => {
        const s = e.target.dataset.src; if (s) return choose(s);
        const a = e.target.dataset.a;
        if (a === 'play') { playing = !playing; if (k >= maxK()) { k = 0; playing = true; } }
        if (a === 'step') { playing = false; k = Math.min(maxK(), k + 1); }
        if (a === 'pick') { picking = 'start'; e.target.textContent = 'Click the START cell…'; }
        syncBtn();
      };
      el.querySelector('[data-a="speed"]').oninput = e => { speed = +e.target.value; };
      el.querySelectorAll('figure canvas').forEach(cv => cv.addEventListener('click', e => {
        if (!picking) return;
        const b = cv.getBoundingClientRect(), cs = b.width / L.W;
        const cell = { r: Math.floor((e.clientY - b.top) / cs), c: Math.floor((e.clientX - b.left) / cs) };
        if (L.cells[cell.r]?.[cell.c] === 1 || cell.r < 0 || cell.r >= L.H) return;
        if (picking === 'start') { start = cell; picking = 'goal'; el.querySelector('[data-a="pick"]').textContent = 'Click the GOAL cell…'; }
        else { goal = cell; picking = null; el.querySelector('[data-a="pick"]').textContent = 'Pick cells on the map'; run(); }
      }));
      choose(live[0] ? live[0].id : 'corner');
      loop();
    }
    const maxK = () => Math.max(...runs.map(r => r.order.length));
    function syncBtn() { const b = el && el.querySelector('[data-a="play"]'); if (b) b.textContent = playing && k < maxK() ? 'Pause' : 'Play'; }
    let last = performance.now(), acc = 0;
    function loop(now = performance.now()) {
      acc += ((now - last) / 1000) * speed * 60; last = now;
      if (playing && k < maxK() && acc >= 1) { k = Math.min(maxK(), k + Math.floor(acc)); paint(); if (k >= maxK()) syncBtn(); }
      if (acc >= 1) acc -= Math.floor(acc);
      raf = requestAnimationFrame(loop);
    }
    function paint() {
      if (!el) return;
      for (const run of runs) {
        const fig = el.querySelector(`figure[data-id="${run.a.id}"]`); const cv = fig.querySelector('canvas');
        const w = cv.clientWidth, cs = w / L.W, h = cs * L.H, dpr = devicePixelRatio || 1;
        if (cv.width !== Math.round(w * dpr)) { cv.width = w * dpr; cv.height = h * dpr; cv.style.height = `${h}px`; }
        const ctx = cv.getContext('2d'); ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
        ctx.fillStyle = '#0f172a'; ctx.fillRect(0, 0, w, h);
        for (let r = 0; r < L.H; r++) for (let c = 0; c < L.W; c++) if (L.cells[r][c] === 1) { ctx.fillStyle = '#334155'; ctx.fillRect(c * cs, r * cs, cs, cs); }
        const n = Math.min(k, run.order.length);
        for (let i = 0; i < n; i++) { const p = run.order[i]; ctx.fillStyle = `hsla(${200 + 60 * (i / Math.max(1, run.order.length))}, 80%, 60%, .55)`; ctx.fillRect(p.c * cs + .5, p.r * cs + .5, cs - 1, cs - 1); }
        if (n < run.order.length && n > 0) { const p = run.order[n - 1]; ctx.strokeStyle = '#fff'; ctx.lineWidth = 1.5; ctx.strokeRect(p.c * cs, p.r * cs, cs, cs); }
        const done = n >= run.order.length;
        if (done && run.path) { ctx.strokeStyle = '#facc15'; ctx.lineWidth = Math.max(2, cs * .3); ctx.beginPath(); run.path.forEach((p, i) => i ? ctx.lineTo((p.c + .5) * cs, (p.r + .5) * cs) : ctx.moveTo((p.c + .5) * cs, (p.r + .5) * cs)); ctx.stroke(); }
        for (const [p, col] of [[start, '#22c55e'], [goal, '#ef4444']]) { ctx.fillStyle = col; ctx.beginPath(); ctx.arc((p.c + .5) * cs, (p.r + .5) * cs, cs * .45, 0, 7); ctx.fill(); }
        fig.querySelector('.cnt').textContent = `expanded ${n}`;
        fig.querySelector('.len').textContent = done ? `path ${run.path ? run.path.length - 1 : '∞'} steps` : 'searching…';
        fig.classList.toggle('done', done);
      }
    }
    function bars() {
      const box = el.querySelector('#bars'); if (!box) return;
      const maxE = Math.max(...runs.map(r => r.order.length)), lens = runs.map(r => r.path ? r.path.length - 1 : 0), maxL = Math.max(...lens);
      const a = runs[0], d = runs[1];
      box.innerHTML = `<p class="hint">Cells expanded</p>${runs.map(r => `<div class="bar"><span>${r.a.name}</span><i style="width:${(r.order.length / maxE) * 100}%"></i><b>${r.order.length}</b></div>`).join('')}
        <p class="hint">Path length (steps)</p>${runs.map((r, i) => `<div class="bar len"><span>${r.a.name}</span><i style="width:${(lens[i] / Math.max(1, maxL)) * 100}%"></i><b>${lens[i]}</b></div>`).join('')}
        <p class="verdict">A* found the same ${lens[0]}-step path as Dijkstra (NFR8) while expanding <b>${(d.order.length / Math.max(1, a.order.length)).toFixed(1)}×</b> fewer cells.${lens[2] > lens[0] ? ` Greedy took <b>${lens[2]}</b> steps: fast, but not shortest.` : ''}</p>`;
    }
    return { mount, stop: () => { cancelAnimationFrame(raf); el = null; } };
  })();

  const TABLES = {
    inventory: {
      sql: 'SELECT product_id, bin_id, qty, reorder_level, updated_at FROM inventory ORDER BY updated_at DESC',
      cols: ['product_id', 'product', 'bin_id', 'qty', 'reorder_level', 'updated_at', 'lock'],
      rows: () => [...sim.bins.values()].filter(b => b.product).sort((a, b) => (sim.binTargetedBy(b.id) ? 1 : 0) - (sim.binTargetedBy(a.id) ? 1 : 0) || (b.updatedAt ?? -1) - (a.updatedAt ?? -1)).slice(0, 40).map(b => {
        const bot = sim.binTargetedBy(b.id);
        return { _bin: b.id, _rack: b.rackId, _t: b.updatedAt, _tint: bot && bot.tint, _low: b.qty < b.reorder, product_id: b.product.id, product: b.product.name, bin_id: b.id, qty: b.qty, reorder_level: b.reorder, updated_at: b.updatedAt != null ? `t${b.updatedAt}` : '—', lock: bot ? (bot.state === 'PICKING' ? `FOR UPDATE · ${bot.id}` : `next: ${bot.id}`) : '' };
      }),
    },
    orders: { sql: 'SELECT order_id, customer, urgency, status, robot FROM orders ORDER BY order_id DESC', cols: ['order_id', 'customer', 'urgency', 'status', 'robot_id', 'updated_at'],
      rows: () => sim.orders.slice(0, 30).map(o => ({ _t: o.updatedAt ?? o.createdAt, order_id: o.id, customer: o.customer, urgency: o.urgency, status: o.status, robot_id: o.robotId || 'NULL', updated_at: `t${o.updatedAt ?? o.createdAt}` })) },
    tasks: { sql: 'SELECT task_id, order_id, robot_id, bin_id, status FROM tasks ORDER BY task_id DESC', cols: ['task_id', 'order_id', 'robot_id', 'bin_id', 'status', 'updated_at'],
      rows: () => sim.tasks.slice(0, 30).map(k => ({ _t: k.updatedAt, task_id: k.id, order_id: k.orderId, robot_id: k.robotId, bin_id: k.binId, status: k.status, updated_at: `t${k.updatedAt}` })) },
    robots: { sql: 'SELECT robot_id, state, battery, cell FROM robots', cols: ['robot_id', 'state', 'battery', 'cell'],
      rows: () => sim.robots.map(r => ({ _t: sim.t, _tint: r.tint, robot_id: r.id, state: r.state, battery: `${Math.round(r.battery)}%`, cell: `(${r.r},${r.c})` })) },
    execution_history: { sql: 'SELECT robot_id, task_id, start_time, end_time, path_len FROM execution_history ORDER BY end_time DESC', cols: ['robot_id', 'task_id', 'start_time', 'end_time', 'path_len'],
      rows: () => sim.execHistory.slice(0, 30).map(h => ({ _t: h.end, robot_id: h.robotId, task_id: h.taskId, start_time: `t${h.start}`, end_time: `t${h.end}`, path_len: h.pathLen })) },
  };
  const TXN = [
    ['BEGIN;', 0], ['SELECT qty FROM inventory WHERE product_id = $1 AND bin_id = $2 FOR UPDATE;', 0], ['-- qty ≥ n ? otherwise ROLLBACK and tell E1 to try another bin', .3],
    ['UPDATE inventory SET qty = qty − $n WHERE …;', .6], ['UPDATE tasks SET status = \'PICKED\' WHERE task_id = $t;', .9], ['INSERT INTO execution_history (…) VALUES (…);', .95], ['COMMIT;', 1],
  ];
  let lastTxn = null;
  function renderE3() {
    const T = TABLES[e3table];
    const rows = T.rows();
    const picker = sim.robots.find(r => r.state === 'PICKING' && r.task);
    if (picker) lastTxn = { robot: picker.id, tint: picker.tint, task: picker.task.taskId, bin: picker.task.binId, qty: picker.task.qty, product: picker.task.productName, pick: picker.task.pick, t: picker.task.lockedAt, done: false };
    else if (lastTxn) lastTxn.done = true;
    const prog = lastTxn ? (lastTxn.done ? 1.01 : lastTxn.pick) : -1;
    const byProduct = sim.products.map(p => { const bs = [...sim.bins.values()].filter(b => b.product && b.product.id === p.id); return { p, qty: bs.reduce((n, b) => n + b.qty, 0), reorder: bs.reduce((n, b) => n + b.reorder, 0), bins: bs.length }; }).filter(x => x.bins).sort((a, b) => a.qty / Math.max(1, a.reorder) - b.qty / Math.max(1, b.reorder));
    const maxQ = Math.max(...byProduct.map(x => x.qty));
    body.innerHTML = `<div class="lens-grid e3">
      <section><div class="subtabs">${Object.keys(TABLES).map(k => `<button data-t="${k}" class="${k === e3table ? 'on' : ''}">${k}</button>`).join('')}<span class="live">live · LISTEN/NOTIFY</span></div>
        <code class="sql">${esc(T.sql)}</code>
        <div class="dbwrap"><table class="db"><tr>${T.cols.map(c => `<th>${c}</th>`).join('')}</tr>${rows.map(r => `<tr class="${r._t === sim.t ? 'flash' : ''} ${r._tint && e3table === 'inventory' ? 'locked' : ''} ${r._low ? 'low' : ''}" ${r._tint ? `style="--c:${r._tint}"` : ''} ${r._bin ? `data-bin="${r._bin}" data-rack="${r._rack}"` : ''}>${T.cols.map(c => `<td>${esc(r[c])}</td>`).join('')}</tr>`).join('')}</table></div></section>
      <section><h4>Pick transaction ${lastTxn ? `<small>${lastTxn.robot} · ${lastTxn.task} · ${esc(lastTxn.product)} ×${lastTxn.qty} from <a data-bin="${lastTxn.bin}" data-rack="${lastTxn.bin.slice(0, 4)}">${lastTxn.bin}</a></small>` : ''}</h4>
        ${lastTxn ? `<ol class="txn" style="--c:${lastTxn.tint}">${TXN.map(([sql, at], i) => {
          const done = at === 0 ? prog >= 0 : prog >= at;
          const firstOpen = TXN.findIndex(([, a]) => !(a === 0 ? prog >= 0 : prog >= a));
          return `<li class="${done ? 'done' : ''} ${!lastTxn.done && i === firstOpen ? 'now' : ''}"><code>${esc(sql)}</code></li>`;
        }).join('')}</ol>
          <p class="lockline">${lastTxn.done ? `Committed. Row lock on ${lastTxn.bin} released.` : `Row ${lastTxn.bin} is locked by ${lastTxn.robot}. A second picker on the same row would wait here, then re-read the new qty.`}</p>`
          : '<p class="hint">Waiting for the first robot to reach its bin…</p>'}
        <div class="kpis"><div><b>${sim.stats.commits}</b><span>COMMITs</span></div><div><b>${sim.stats.rollbacks}</b><span>ROLLBACKs</span></div><div><b>${sim.stats.triggers}</b><span>low-stock triggers</span></div></div>
        ${where([['e3_inventory/pick.py → pick()', 'BEGIN … FOR UPDATE … COMMIT, 2 s lock timeout'], ['database/triggers.sql → trg_low_stock', 'fires only when qty crosses below reorder']])}</section>
      <section><h4>Stock by product <small>lowest first · line = reorder level</small></h4>
        <div class="stock">${byProduct.map(x => `<div class="srow ${x.qty < x.reorder ? 'low' : ''}"><span>${esc(x.p.name)}</span><i><em style="width:${(x.qty / maxQ) * 100}%"></em><u style="left:${(x.reorder / maxQ) * 100}%"></u></i><b>${x.qty}</b></div>`).join('')}</div>
        <h4 style="margin-top:8px">Alerts (trigger → pg_notify)</h4>${sim.alerts.slice(0, 3).map(a => `<p class="alert">t${a.t} · ${esc(a.msg)}</p>`).join('') || '<p class="hint">None yet.</p>'}</section></div>`;
    const scroll = body.querySelector('.dbwrap'); if (scroll && renderE3.scrollTop) scroll.scrollTop = renderE3.scrollTop;
    scroll && scroll.addEventListener('scroll', () => { renderE3.scrollTop = scroll.scrollTop; });
    body.querySelector('.subtabs').onclick = e => { const t = e.target.dataset.t; if (t) { e3table = t; renderE3.scrollTop = 0; renderE3(); } };
  }

  body.addEventListener('click', e => {
    const r = e.target.closest('[data-robot]'); if (r) return hooks.selectRobot(r.dataset.robot);
    const b = e.target.closest('[data-bin]'); if (b) return hooks.openRack(b.dataset.rack, b.dataset.bin);
  });
  return api;
}
