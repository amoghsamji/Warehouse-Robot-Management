export const TICK_MS = 500;

const PRODUCTS = [
  'USB-C Cable', 'Bluetooth Speaker', 'A5 Notebook', 'Steel Bottle', 'Desk Lamp',
  'Wireless Mouse', 'HDMI Adapter', 'Phone Case', 'Coffee Mug', 'Yoga Mat',
  'Power Bank', 'Gel Pens (10)', 'Backpack', 'Earbuds', 'Keyboard',
  'Water Filter', 'LED Strip', 'Sticky Notes', 'Tape Roll', 'Webcam',
].map((name, i) => ({ id: `P-${String(i + 1).padStart(2, '0')}`, name }));

const CUSTOMERS = ['Kiran Stores', 'Hubli Mart', 'Campus Books'];

export const STATE_COLORS = {
  IDLE: '#94a3b8', ASSIGNED: '#3b82f6', MOVING: '#3b82f6', PICKING: '#f59e0b',
  CHARGING: '#22c55e', OFFLINE: '#ef4444', WAITING: '#a855f7',
};

export const ROBOT_TINTS = ['#38bdf8', '#f472b6', '#facc15', '#4ade80', '#c084fc', '#fb923c', '#2dd4bf', '#f87171'];

function makeRng(seed) {
  let s = seed >>> 0;
  return () => {
    s = (s + 0x6d2b79f5) >>> 0;
    let t = Math.imul(s ^ (s >>> 15), 1 | s);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

export function buildLayout() {
  const W = 30, H = 18;
  const cells = Array.from({ length: H }, () => Array(W).fill(0));
  const blocks = [{ zone: 'A', c0: 3 }, { zone: 'B', c0: 9 }, { zone: 'C', c0: 15 }, { zone: 'D', c0: 21 }];
  const pairRows = [[3, 4], [7, 8], [11, 12]];
  const racks = [];
  for (const b of blocks) {
    let n = 1;
    for (const [ra, rb] of pairRows) {
      for (const [row, face] of [[ra, 'N'], [rb, 'S']]) {
        const id = `${b.zone}-${String(n++).padStart(2, '0')}`;
        racks.push({ id, zone: b.zone, row, c0: b.c0, len: 4, levels: 4, face, accessRow: face === 'N' ? row - 1 : row + 1, bins: [] });
        for (let c = b.c0; c < b.c0 + 4; c++) cells[row][c] = 1;
      }
    }
  }
  const docks = [{ id: 'D1', r: 1, c: 1 }, { id: 'D2', r: 1, c: 2 }];
  docks.forEach(d => { cells[d.r][d.c] = 2; });
  const receiving = { r: 1, c0: 23, c1: 28 };
  for (let c = receiving.c0; c <= receiving.c1; c++) cells[1][c] = 4;
  const pack = { r: 15, c0: 11, c1: 18 };
  for (let c = pack.c0; c <= pack.c1; c++) { cells[15][c] = 3; cells[16][c] = 3; }
  const zones = blocks.map(b => ({ id: b.zone, name: `Zone ${b.zone}`, r0: 2, r1: 13, c0: b.c0 - 1, c1: b.c0 + 4 }));
  return { W, H, cells, racks, docks, receiving, pack, zones };
}

function bfs(layout, from, to, blocked) {
  const { W, H, cells } = layout;
  const key = (r, c) => r * W + c;
  const prev = new Map([[key(from.r, from.c), null]]);
  const q = [from];
  while (q.length) {
    const cur = q.shift();
    if (cur.r === to.r && cur.c === to.c) {
      const path = [];
      for (let k = key(cur.r, cur.c); k !== null; k = prev.get(k)) path.push({ r: Math.floor(k / W), c: k % W });
      return path.reverse();
    }
    for (const [dr, dc] of [[0, 1], [1, 0], [0, -1], [-1, 0]]) {
      const r = cur.r + dr, c = cur.c + dc;
      if (r < 0 || c < 0 || r >= H || c >= W || cells[r][c] === 1) continue;
      const k = key(r, c);
      if (prev.has(k) || (blocked && blocked.has(k) && !(r === to.r && c === to.c))) continue;
      prev.set(k, key(cur.r, cur.c));
      q.push({ r, c });
    }
  }
  return null;
}

export function createSim({ seed = 7, robots = 4 } = {}) {
  const rand = makeRng(seed);
  const layout = buildLayout();
  const pick = arr => arr[Math.floor(rand() * arr.length)];
  const bins = new Map();
  for (const rack of layout.racks) {
    for (let l = 0; l < rack.levels; l++) {
      const row = [];
      for (let s = 0; s < rack.len; s++) {
        const filled = rand() < 0.82;
        const reorder = 4 + Math.floor(rand() * 5);
        const bin = {
          id: `${rack.id}-L${l + 1}-S${s + 1}`, rackId: rack.id, level: l, slot: s,
          access: { r: rack.accessRow, c: rack.c0 + s },
          product: filled ? pick(PRODUCTS) : null,
          qty: filled ? (rand() < 0.15 ? reorder + 1 : 6 + Math.floor(rand() * 30)) : 0,
          reorder,
        };
        row.push(bin);
        bins.set(bin.id, bin);
      }
      rack.bins.push(row);
    }
  }

  const starts = [{ r: 14, c: 2 }, { r: 14, c: 8 }, { r: 14, c: 20 }, { r: 14, c: 26 }, { r: 2, c: 13 }, { r: 2, c: 19 }, { r: 6, c: 27 }, { r: 10, c: 1 }];
  const fleet = Array.from({ length: robots }, (_, i) => ({
    id: `R${i + 1}`, tint: ROBOT_TINTS[i], r: starts[i].r, c: starts[i].c, pr: starts[i].r, pc: starts[i].c,
    state: 'IDLE', battery: 55 + Math.floor(rand() * 45) - (i === 2 ? 25 : 0), task: null, path: [], waits: 0,
    lastWait: null, startedAt: null, heartbeatAge: 0, dock: null, picks: 0,
  }));

  const sim = {
    layout, bins, robots: fleet, products: PRODUCTS, t: 0, orders: [], events: [], alerts: [],
    history: [], listeners: new Set(), running: true, speed: 1, lastTickAt: performance.now(), seq: 0, nextOrder: 1041,
    tasks: [], execHistory: [], lastMatch: null, dockQueue: [], nextTask: 41,
    stats: { ordersIn: 0, idleSignals: 0, wakeups: 0, plans: 0, waits: 0, replans: 0, picks: 0, commits: 0, rollbacks: 0, triggers: 0 },
    rackById: id => layout.racks.find(r => r.id === id),
    robotById: id => fleet.find(r => r.id === id),
    orderById: id => sim.orders.find(o => o.id === id),
    docksFree: () => layout.docks.filter(d => !fleet.some(r => r.dock === d.id)).length,
  };

  const log = (engine, msg, data = {}) => {
    sim.events.unshift({ t: sim.t, engine, msg, data, at: performance.now() });
    if (sim.events.length > 200) sim.events.pop();
  };

  function score(o) {
    const base = o.urgency === 'same_day' ? 0 : 60;
    const minutes = Math.floor((sim.t - o.createdAt) / 4);
    return base - 2 * minutes;
  }
  sim.score = score;
  sim.queue = () => sim.orders.filter(o => o.status === 'QUEUED')
    .map(o => ({ o, key: [score(o), o.deadline, o.seq] }))
    .sort((a, b) => a.key[0] - b.key[0] || a.key[1] - b.key[1] || a.key[2] - b.key[2]);

  function newOrder(forceUrgent) {
    const stocked = [...bins.values()].filter(b => b.product && b.qty > 1 && !fleet.some(r => r.task && r.task.binId === b.id));
    if (!stocked.length) return;
    const bin = pick(stocked);
    const urgency = forceUrgent || rand() < 0.3 ? 'same_day' : 'routine';
    const o = {
      id: sim.nextOrder++, seq: sim.seq++, customer: pick(CUSTOMERS), urgency, createdAt: sim.t,
      deadline: sim.t + (urgency === 'same_day' ? 60 : 240), status: 'QUEUED', product: bin.product,
      qty: 1 + Math.floor(rand() * 2), binId: bin.id, robotId: null, timeline: [{ t: sim.t, status: 'QUEUED' }],
    };
    sim.orders.unshift(o);
    sim.stats.ordersIn++;
    log('E3', `Stock check #${o.id}: ${bin.product.name} ×${o.qty} available in ${bin.id}`);
    log('E1', `Order #${o.id} queued · ${urgency === 'same_day' ? 'same-day' : 'routine'} · key (${score(o)}, ${o.deadline}, ${o.seq})`);
  }

  function setStatus(o, status) {
    o.status = status;
    o.updatedAt = sim.t;
    o.timeline.push({ t: sim.t, status });
  }
  function setTask(r, status) {
    const task = sim.tasks.find(k => k.id === r.task.taskId);
    if (task) { task.status = status; task.updatedAt = sim.t; }
  }

  function plan(robot, goal, phase) {
    const path = bfs(layout, robot, goal);
    if (!path) { log('E2', `${robot.id} → (${goal.r},${goal.c}) unreachable`); return false; }
    robot.path = path.slice(1);
    robot.task.phase = phase;
    robot.task.planned = path.length - 1;
    robot.task.done = 0;
    robot.task.planT0 = sim.t;
    robot.task.expanded = Math.round((path.length - 1) * (1.4 + rand()));
    robot.task.computeMs = +(0.2 + rand() * 0.9).toFixed(2);
    sim.stats.plans++;
    log('E2', `${robot.id} route → (${goal.r},${goal.c}) · ${path.length - 1} steps · Cooperative A*`, { robot: robot.id });
    return true;
  }

  function dispatch() {
    const q = sim.queue();
    if (q.length && fleet.some(r => r.state === 'IDLE' && r.battery >= 20)) sim.stats.wakeups++;
    for (const { o, key } of q) {
      const idle = fleet.filter(r => r.state === 'IDLE' && r.battery >= 20);
      if (!idle.length) return;
      const bin = bins.get(o.binId);
      const dist = r => Math.abs(r.r - bin.access.r) + Math.abs(r.c - bin.access.c);
      const cost = r => dist(r) + 0.1 * (100 - r.battery);
      const robot = idle.sort((a, b) => cost(a) - cost(b))[0];
      sim.lastMatch = {
        t: sim.t, orderId: o.id, urgency: o.urgency, key, binId: bin.id, chosen: robot.id,
        candidates: fleet.map(r => {
          const eligible = r.state === 'IDLE' && r.battery >= 20;
          return { id: r.id, tint: r.tint, dist: dist(r), battery: Math.round(r.battery), cost: +cost(r).toFixed(1), eligible,
            reason: eligible ? '' : r.state !== 'IDLE' ? `busy · ${r.state.toLowerCase()}` : 'battery < 20 %' };
        }).sort((a, b) => (b.eligible - a.eligible) || a.cost - b.cost),
      };
      const taskId = `T-${sim.nextTask++}`;
      sim.tasks.unshift({ id: taskId, orderId: o.id, robotId: robot.id, binId: bin.id, status: 'ASSIGNED', updatedAt: sim.t });
      robot.task = { taskId, orderId: o.id, binId: bin.id, rackId: bin.rackId, productName: bin.product.name, qty: o.qty, phase: 'ASSIGNED', pick: 0 };
      robot.state = 'ASSIGNED';
      robot.startedAt = sim.t;
      o.robotId = robot.id;
      setStatus(o, 'ASSIGNED');
      log('E1', `#${o.id} → ${robot.id} · cost ${cost(robot).toFixed(1)} (Manhattan + 0.1×(100−battery))`, { robot: robot.id });
      plan(robot, bin.access, 'TO_BIN');
    }
  }

  function chargeCheck() {
    for (const r of fleet) {
      if (r.state === 'IDLE' && r.battery < 22 && !r.dock) {
        const dock = layout.docks.find(d => !fleet.some(x => x.dock === d.id));
        if (!dock) {
          r.lastWait = { t: sim.t, reason: 'Dock queue full (semaphore = 0)' };
          if (!sim.dockQueue.includes(r.id)) { sim.dockQueue.push(r.id); log('E1', `${r.id} waits for a dock · semaphore 0 · queued (no spinning)`, { robot: r.id }); }
          continue;
        }
        sim.dockQueue = sim.dockQueue.filter(id => id !== r.id);
        r.dock = dock.id;
        r.task = { phase: 'TO_DOCK', productName: null };
        r.state = 'MOVING';
        log('E1', `${r.id} battery ${Math.round(r.battery)}% → dock ${dock.id} · semaphore ${sim.docksFree()}/${layout.docks.length}`, { robot: r.id });
        plan(r, dock, 'TO_DOCK');
      }
    }
  }

  function move() {
    const W = layout.W;
    const key = p => p.r * W + p.c;
    const claimed = new Set(fleet.filter(r => r.state !== 'OFFLINE').map(key));
    const order = [...fleet].sort((a, b) => urgencyRank(a) - urgencyRank(b));
    for (const r of order) {
      r.pr = r.r; r.pc = r.c;
      if (!r.path.length || r.state === 'PICKING' || r.state === 'CHARGING' || r.state === 'OFFLINE') continue;
      const next = r.path[0];
      if (claimed.has(key(next))) {
        const holder = fleet.find(x => x !== r && x.r === next.r && x.c === next.c);
        r.state = 'WAITING';
        r.waits++;
        sim.stats.waits++;
        r.lastWait = { t: sim.t, cell: next, heldBy: holder ? holder.id : '?', reason: `(${next.r},${next.c}) held by ${holder ? holder.id : '?'} at t${sim.t + 1}` };
        if (r.waits % 4 === 0) {
          const blocked = new Set(fleet.filter(x => x !== r).map(key));
          const goal = r.path[r.path.length - 1];
          const detour = bfs(layout, r, goal, blocked);
          if (detour) { r.path = detour.slice(1); r.task.planned = r.task.done + r.path.length; sim.stats.replans++; log('E2', `${r.id} replanned around ${r.lastWait.heldBy} (FR15)`, { robot: r.id }); }
        } else if (r.waits % 4 === 1) {
          log('E2', `${r.id} WAITs 1 tick · ${r.lastWait.reason}`, { robot: r.id });
        }
        continue;
      }
      claimed.delete(key(r));
      claimed.add(key(next));
      r.r = next.r; r.c = next.c;
      r.path.shift();
      r.task.done = (r.task.done || 0) + 1;
      r.battery = Math.max(0, r.battery - 0.5);
      r.state = 'MOVING';
    }
  }

  function urgencyRank(r) {
    if (!r.task || !r.task.orderId) return 2;
    return sim.orderById(r.task.orderId).urgency === 'same_day' ? 0 : 1;
  }

  function arrivals() {
    for (const r of fleet) {
      if (r.path.length || !r.task) continue;
      const t = r.task;
      if (t.phase === 'TO_BIN' && r.state !== 'PICKING') {
        r.state = 'PICKING';
        t.pick = 0;
        t.lockedAt = sim.t;
        setStatus(sim.orderById(t.orderId), 'PICKING');
        setTask(r, 'PICKING');
        log('E3', `${r.id} at ${t.binId} · BEGIN; SELECT qty … FOR UPDATE`, { robot: r.id });
      } else if (t.phase === 'TO_BIN' && r.state === 'PICKING') {
        t.pick += 1 / 3;
        if (t.pick >= 0.999) finishPick(r);
      } else if (t.phase === 'TO_PACK') {
        const o = sim.orderById(t.orderId);
        setStatus(o, 'SHIPPED');
        setTask(r, 'DONE');
        sim.execHistory.unshift({ robotId: r.id, taskId: t.taskId, start: r.startedAt, end: sim.t, pathLen: sim.t - r.startedAt });
        log('E1', `#${o.id} shipped by ${r.id} · ${sim.t - o.createdAt} ticks end to end`, { robot: r.id });
        log('E1', `${r.id} idle → notify() wakes the dispatcher (producer–consumer)`, { robot: r.id });
        sim.stats.idleSignals++;
        r.task = null; r.state = 'IDLE'; r.picks++;
      } else if (t.phase === 'TO_DOCK') {
        r.state = 'CHARGING';
        t.phase = 'CHARGING';
      } else if (t.phase === 'CHARGING') {
        r.battery = Math.min(100, r.battery + 6);
        if (r.battery >= 95) {
          log('E1', `${r.id} charged · releases ${r.dock} (V) · semaphore ${sim.docksFree() + 1}/${layout.docks.length}`, { robot: r.id });
          r.dock = null; r.task = null; r.state = 'IDLE';
        }
      }
    }
  }

  function finishPick(r) {
    const t = r.task;
    const bin = bins.get(t.binId);
    const before = bin.qty;
    bin.qty = Math.max(0, bin.qty - t.qty);
    bin.flashAt = performance.now();
    bin.updatedAt = sim.t;
    sim.stats.picks++; sim.stats.commits++;
    setTask(r, 'PICKED');
    log('E3', `UPDATE inventory ${bin.id}: ${before} → ${bin.qty} · COMMIT`, { bin: bin.id });
    if (before >= bin.reorder && bin.qty < bin.reorder) {
      sim.stats.triggers++;
      sim.alerts.unshift({ t: sim.t, msg: `Low stock: ${bin.product.name} in ${bin.id} (${bin.qty} < ${bin.reorder})`, binId: bin.id });
      log('E3', `trg_low_stock fired for ${bin.id} → pg_notify`, { bin: bin.id });
    }
    const o = sim.orderById(t.orderId);
    setStatus(o, 'PICKED');
    const dropC = layout.pack.c0 + (parseInt(r.id.slice(1), 10) % (layout.pack.c1 - layout.pack.c0 + 1));
    plan(r, { r: 14, c: dropC }, 'TO_PACK');
    r.state = 'MOVING';
  }

  sim.step = () => {
    sim.t++;
    if (sim.t % 5 === 1 && sim.queue().length < 5) newOrder(sim.t % 15 === 1);
    chargeCheck();
    dispatch();
    move();
    arrivals();
    for (const r of fleet) r.heartbeatAge = r.state === 'OFFLINE' ? r.heartbeatAge + 0.5 : (sim.t % 2) * 0.5;
    if (sim.t % 10 === 0) log('E4', `Heartbeats OK · ${fleet.filter(r => r.state !== 'OFFLINE').length}/${fleet.length} robots · TCP :9000`);
    sim.history.push({ t: sim.t, robots: fleet.map(r => ({ id: r.id, r: r.r, c: r.c, pr: r.pr, pc: r.pc, state: r.state })) });
    if (sim.history.length > 120) sim.history.shift();
    sim.lastTickAt = performance.now();
    sim.listeners.forEach(fn => fn(sim));
  };

  sim.frac = () => (sim.running ? Math.min(1, (performance.now() - sim.lastTickAt) / (TICK_MS / sim.speed)) : 1);
  sim.snapshotAt = t => sim.history.find(h => h.t === t);
  sim.on = fn => { sim.listeners.add(fn); return () => sim.listeners.delete(fn); };
  sim.binTargetedBy = binId => fleet.find(r => r.task && r.task.binId === binId);

  let timer = null;
  const schedule = () => { clearInterval(timer); timer = setInterval(() => sim.running && sim.step(), TICK_MS / sim.speed); };
  sim.setSpeed = s => { sim.speed = s; schedule(); };
  sim.pause = () => { sim.running = false; sim.listeners.forEach(fn => fn(sim)); };
  sim.play = () => { sim.running = true; sim.lastTickAt = performance.now(); };
  sim.stepOnce = () => { sim.running = false; sim.step(); };

  for (let i = 0; i < 4; i++) newOrder(i === 0);
  for (let i = 0; i < 6; i++) sim.step();
  schedule();
  return sim;
}
