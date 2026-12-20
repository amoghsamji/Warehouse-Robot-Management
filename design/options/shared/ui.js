import { STATE_COLORS } from './sim.js';

export const ENGINES = [
  { id: 'E1', name: 'Dispatch', owner: 'Chinmay', color: '#60a5fa' },
  { id: 'E2', name: 'Path planning', owner: 'Amogh', color: '#c084fc' },
  { id: 'E3', name: 'Inventory DB', owner: 'Subhash', color: '#fbbf24' },
  { id: 'E4', name: 'Dashboard & comms', owner: 'Pranav', color: '#34d399' },
];
const engineColor = id => ENGINES.find(e => e.id === id).color;
const h = (html) => { const t = document.createElement('template'); t.innerHTML = html.trim(); return t.content.firstElementChild; };
const esc = s => String(s).replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));

export function stateChip(state) {
  return `<span class="chip state-${state.toLowerCase()}" style="--c:${STATE_COLORS[state]}"><i></i>${state}</span>`;
}

export function mountSpotlight(el, sim) {
  el.classList.add('spotlight');
  el.innerHTML = ENGINES.map(e => `<div class="spot" data-e="${e.id}" style="--c:${e.color}" title="${e.name} · ${e.owner}">
    <b>${e.id}</b><span>${e.name}</span><em></em></div>`).join('');
  let seen = 0;
  sim.on(() => {
    const fresh = sim.events.filter(ev => ev.at > seen);
    seen = performance.now();
    if (!fresh.length) return;
    el.querySelectorAll('.spot').forEach(s => s.classList.remove('say'));
    for (const ev of fresh.reverse()) {
      const spot = el.querySelector(`[data-e="${ev.engine}"]`);
      spot.querySelector('em').textContent = ev.msg;
      spot.classList.remove('pulse'); void spot.offsetWidth; spot.classList.add('pulse');
    }
    el.querySelector(`[data-e="${fresh[fresh.length - 1].engine}"]`).classList.add('say');
  });
}

export function mountEventLog(el, sim, { max = 40 } = {}) {
  el.classList.add('eventlog');
  let filter = null;
  el.innerHTML = `<div class="log-filters">${['All', ...ENGINES.map(e => e.id)].map(f => `<button data-f="${f}" class="${f === 'All' ? 'on' : ''}">${f}</button>`).join('')}</div><ol></ol>`;
  el.querySelector('.log-filters').addEventListener('click', e => {
    const f = e.target.dataset.f; if (!f) return;
    filter = f === 'All' ? null : f;
    el.querySelectorAll('.log-filters button').forEach(b => b.classList.toggle('on', b.dataset.f === f));
    render();
  });
  const list = el.querySelector('ol');
  function render() {
    list.innerHTML = sim.events.filter(ev => !filter || ev.engine === filter).slice(0, max).map(ev =>
      `<li><span class="tag" style="--c:${engineColor(ev.engine)}">${ev.engine}</span><span class="t">t${ev.t}</span><span class="m">${esc(ev.msg)}</span></li>`).join('');
  }
  sim.on(render); render();
}

export function mountQueue(el, sim, { onOrder } = {}) {
  el.classList.add('queue');
  function render() {
    const q = sim.queue();
    el.innerHTML = q.length ? q.map(({ o, key }, i) => `<button class="qrow" data-o="${o.id}">
      <span class="qpos">${i === 0 ? 'next' : i + 1}</span><b>#${o.id}</b>
      <span class="pill ${o.urgency}">${o.urgency === 'same_day' ? 'Same-day' : 'Routine'}</span>
      <code title="heap key (score, deadline, seq)">(${key[0]}, ${key[1]}, ${key[2]})</code></button>`).join('')
      : '<p class="empty">Queue empty · all orders assigned</p>';
  }
  el.addEventListener('click', e => { const b = e.target.closest('[data-o]'); if (b && onOrder) onOrder(+b.dataset.o); });
  sim.on(render); render();
}

const PIPE = [['QUEUED', 'Queued'], ['ASSIGNED', 'Matched'], ['PICKING', 'Picking'], ['PICKED', 'To pack'], ['SHIPPED', 'Shipped']];
export function mountPipeline(el, sim) {
  el.classList.add('pipeline');
  function render() {
    el.innerHTML = PIPE.map(([s, label]) => `<div class="stage"><b>${sim.orders.filter(o => o.status === s).length}</b><span>${label}</span></div>`).join('<i class="arrow">→</i>');
  }
  sim.on(render); render();
}

export function mountRobotList(el, sim, { onSelect, selected = () => null } = {}) {
  el.classList.add('robotlist');
  function render() {
    el.innerHTML = sim.robots.map(r => `<button class="rrow ${selected() === r.id ? 'sel' : ''}" data-r="${r.id}">
      <span class="dot" style="background:${r.tint}"></span><b>${r.id}</b>${stateChip(r.state)}
      <span class="batt"><i style="width:${r.battery}%;background:${r.battery < 20 ? '#ef4444' : r.battery < 40 ? '#f59e0b' : '#22c55e'}"></i></span>
      <span class="rtask">${r.task && r.task.productName ? esc(r.task.productName) : r.state === 'CHARGING' ? 'Charging' : '—'}</span>
      <span class="hb" title="heartbeat age">${r.heartbeatAge.toFixed(1)}s</span></button>`).join('');
  }
  el.addEventListener('click', e => { const b = e.target.closest('[data-r]'); if (b && onSelect) onSelect(b.dataset.r); });
  sim.on(render); render();
  return { render };
}

export function mountLegend(el) {
  el.classList.add('legend');
  el.innerHTML = Object.entries(STATE_COLORS).map(([s, c]) => `<span><i style="background:${c}"></i>${s[0] + s.slice(1).toLowerCase()}</span>`).join('')
    + '<span class="sep"></span><span><i class="sw ok"></i>Stocked</span><span><i class="sw low"></i>Below reorder</span><span><i class="sw empty"></i>Empty</span>';
}

export function mountControls(el, sim) {
  el.classList.add('controls');
  el.innerHTML = `<button data-a="toggle" title="Play / pause (Space)">Pause</button><button data-a="step" title="Step one tick (.)">Step</button>
    <select data-a="speed" title="Speed">${[0.5, 1, 2, 4].map(s => `<option ${s === 1 ? 'selected' : ''} value="${s}">${s}×</option>`).join('')}</select>
    <span class="tick">t = <b>0</b></span>`;
  const btn = el.querySelector('[data-a="toggle"]');
  const sync = () => { btn.textContent = sim.running ? 'Pause' : 'Play'; el.querySelector('.tick b').textContent = sim.t; };
  el.addEventListener('click', e => {
    const a = e.target.dataset.a;
    if (a === 'toggle') sim.running ? sim.pause() : sim.play();
    if (a === 'step') sim.stepOnce();
    sync();
  });
  el.querySelector('select').addEventListener('change', e => sim.setSpeed(+e.target.value));
  document.addEventListener('keydown', e => {
    if (e.target.tagName === 'INPUT' || e.target.tagName === 'SELECT') return;
    if (e.code === 'Space') { e.preventDefault(); sim.running ? sim.pause() : sim.play(); sync(); }
    if (e.key === '.') { sim.stepOnce(); sync(); }
  });
  sim.on(sync);
}

export function binClass(bin) {
  if (!bin.product || bin.qty === 0) return 'empty';
  return bin.qty < bin.reorder ? 'low' : 'ok';
}

export function renderRackPanel(el, sim, rackId, { onBin, onRobot, selectedBin } = {}) {
  const rack = sim.rackById(rackId);
  const stocked = rack.bins.flat().filter(b => b.product);
  const units = stocked.reduce((n, b) => n + b.qty, 0);
  const low = stocked.filter(b => b.qty < b.reorder).length;
  const levels = [...rack.bins].reverse();
  el.innerHTML = `<header class="ph"><small>Zone ${rack.zone} · faces ${rack.face === 'N' ? 'north' : 'south'} aisle</small><h2>Rack ${rack.id}</h2>
    <div class="stats"><span><b>${stocked.length}</b>/16 bins stocked</span><span><b>${units}</b> units</span><span class="${low ? 'warn' : ''}"><b>${low}</b> below reorder</span></div></header>
    <div class="rackface">${levels.map(row => `<div class="lvl"><span class="lvlname">L${row[0].level + 1}</span>${row.map(b => {
      const bot = sim.binTargetedBy(b.id);
      const flash = b.flashAt && performance.now() - b.flashAt < 1200 ? ' flash' : '';
      return `<button class="bin ${binClass(b)}${selectedBin === b.id ? ' sel' : ''}${bot ? ' targeted' : ''}${flash}" data-b="${b.id}" ${bot ? `style="--bot:${bot.tint}"` : ''}>
        <span class="bname">${b.product ? esc(b.product.name) : 'Empty'}</span>
        <span class="bqty">${b.product ? `${b.qty}<small>/${b.reorder}</small>` : ''}</span>
        <span class="bbar"><i style="width:${b.product ? Math.min(100, (b.qty / 36) * 100) : 0}%"></i></span>
        ${bot ? `<span class="bbot" data-r="${bot.id}">${bot.id} ${bot.state === 'PICKING' ? 'picking' : 'en route'}</span>` : ''}
        <span class="bid">S${b.slot + 1}</span></button>`;
    }).join('')}</div>`).join('')}</div>
    ${selectedBin ? binDetail(sim, selectedBin) : '<p class="hint">Click a bin for its stock history and pick lock.</p>'}`;
  el.onclick = e => {
    const r = e.target.closest('[data-r]'); if (r && onRobot) { e.stopPropagation(); onRobot(r.dataset.r); return; }
    const b = e.target.closest('[data-b]'); if (b && onBin) onBin(b.dataset.b);
  };
}

function binDetail(sim, binId) {
  const b = sim.bins.get(binId);
  const bot = sim.binTargetedBy(binId);
  const ev = sim.events.filter(e => e.data.bin === binId).slice(0, 3);
  return `<div class="bindetail"><h3>${b.id}</h3>
    <dl><dt>Product</dt><dd>${b.product ? `${esc(b.product.name)} <small>${b.product.id}</small>` : 'Empty'}</dd>
    <dt>Qty / reorder</dt><dd>${b.qty} / ${b.reorder}</dd><dt>Pick face</dt><dd>cell (${b.access.r}, ${b.access.c})</dd>
    <dt>Row lock</dt><dd>${bot && bot.state === 'PICKING' ? `<span class="lock">FOR UPDATE held by ${bot.id}</span>` : 'free'}</dd></dl>
    ${ev.length ? `<ul>${ev.map(e => `<li>t${e.t} · ${esc(e.msg)}</li>`).join('')}</ul>` : ''}</div>`;
}

const STEPS = [['ASSIGNED', 'Matched (E1)'], ['TO_BIN', 'Travelling to bin (E2)'], ['PICK', 'Picking, row locked (E3)'], ['TO_PACK', 'To pack station (E2)'], ['SHIPPED', 'Shipped (E1)']];
export function renderRobotPanel(el, sim, robotId, { onRideAlong, onRack, riding } = {}) {
  const r = sim.robotById(robotId);
  const t = r.task;
  const o = t && t.orderId ? sim.orderById(t.orderId) : null;
  const phaseIdx = !t ? -1 : t.phase === 'TO_BIN' ? (r.state === 'PICKING' ? 2 : 1) : t.phase === 'TO_PACK' ? 3 : 0;
  const pathPct = t && t.planned ? Math.round((t.done / Math.max(1, t.planned)) * 100) : 0;
  el.innerHTML = `<header class="ph"><small><span class="dot" style="background:${r.tint}"></span>Robot · process pid ${4100 + +r.id.slice(1)}</small>
    <h2>${r.id} ${stateChip(r.state)}</h2>
    <div class="stats"><span>Battery <b>${Math.round(r.battery)}%</b></span><span>Cell <b>(${r.r}, ${r.c})</b></span><span><b>${r.heartbeatAge.toFixed(1)}s</b></span><span>Picks <b>${r.picks}</b></span></div></header>
    ${o ? `<div class="taskcard"><div class="tc-top"><b>Order #${o.id}</b><span class="pill ${o.urgency}">${o.urgency === 'same_day' ? 'Same-day' : 'Routine'}</span></div>
      <p>Picking <b>${esc(t.productName)} ×${t.qty}</b> from <button class="link" data-rack="${t.rackId}">${t.binId}</button></p>
      <ol class="steps">${STEPS.map(([, label], i) => `<li class="${i < phaseIdx ? 'done' : i === phaseIdx ? 'now' : ''}">${label}${i === phaseIdx && (i === 1 || i === 3) ? ` <small>${t.done}/${t.planned} steps</small>` : ''}${i === 2 && phaseIdx === 2 ? ` <small>${Math.round(t.pick * 100)}%</small>` : ''}</li>`).join('')}</ol>
      ${phaseIdx === 1 || phaseIdx === 3 ? `<div class="progress"><i style="width:${pathPct}%"></i></div>` : ''}</div>`
      : `<div class="taskcard"><p>${r.state === 'CHARGING' ? `Charging at ${r.dock} · ${Math.round(r.battery)}%` : t && t.phase === 'TO_DOCK' ? `Heading to dock ${r.dock}` : 'Idle · waiting for the dispatcher'}</p></div>`}
    <div class="why"><b>Why did it last wait?</b><p>${r.lastWait ? `t${r.lastWait.t}: ${esc(r.lastWait.reason)}` : 'It has not waited yet.'}</p></div>
    <div class="timed"><b>Timed path (next 8)</b><table><tr><th>t</th>${r.path.slice(0, 8).map((_, i) => `<td>${sim.t + i + 1}</td>`).join('')}</tr>
      <tr><th>cell</th>${r.path.slice(0, 8).map(p => `<td>${p.r},${p.c}</td>`).join('')}</tr></table></div>
    ${onRideAlong ? `<button class="primary" data-ride>${riding ? 'Stop riding along (Esc)' : 'Ride along with ' + r.id}</button>` : ''}`;
  el.onclick = e => {
    if (e.target.closest('[data-ride]')) onRideAlong(robotId);
    const rk = e.target.closest('[data-rack]'); if (rk && onRack) onRack(rk.dataset.rack, r.task && r.task.binId);
  };
}

export function startTour(sim, panelEl, adapter) {
  const robot = sim.robots.find(r => r.task && r.task.orderId) || sim.robots[0];
  const t = robot.task;
  const steps = [
    { engine: 'E4', title: 'The whole warehouse', text: `${sim.layout.racks.length} racks in 4 zones, ${sim.robots.length} robots running as separate processes. Everything you see is pushed live over the WebSocket.`, go: () => adapter.overview() },
    { engine: 'E1', title: 'An order enters the min-heap', text: 'Same-day orders get score 0, routine 60, minus 2 per minute waited (aging). The smallest key (score, deadline, seq) is dispatched next.', go: () => adapter.queue() },
    { engine: 'E1', title: `Matched to ${robot.id}`, text: `Cost = Manhattan distance + 0.1 × (100 − battery). ${robot.id} was the cheapest idle robot with ≥ 20 % battery.`, go: () => adapter.robot(robot.id) },
    { engine: 'E2', title: 'Route planned with Cooperative A*', text: 'Space-time A* over (cell, t). Every step is booked in the reservation table, so no two robots ever hold the same cell at the same tick.', go: () => adapter.path(robot.id) },
    { engine: 'E3', title: t ? `Picking from ${t.binId}` : 'Picking', text: 'BEGIN → SELECT qty … FOR UPDATE → UPDATE inventory → COMMIT. The bin is row-locked while the robot picks, so the last unit can never be sold twice.', go: () => t && adapter.rack(t.rackId, t.binId) },
    { engine: 'E4', title: 'To the pack station, then shipped', text: 'Telemetry arrives over TCP :9000 every tick; a heartbeat every second. Three missed beats → OFFLINE and E1 requeues the task.', go: () => adapter.pack() },
  ];
  let i = 0;
  const render = () => {
    const s = steps[i];
    const eng = ENGINES.find(e => e.id === s.engine);
    panelEl.hidden = false;
    panelEl.innerHTML = `<div class="tour-card" style="--c:${eng.color}"><small>Guided tour · ${i + 1}/${steps.length} · <b>${eng.id} ${eng.name}</b> (${eng.owner})</small>
      <h3>${s.title}</h3><p>${s.text}</p><div class="tour-nav"><button data-t="-1" ${i === 0 ? 'disabled' : ''}>Back</button>
      <button data-t="x">End tour</button><button class="primary" data-t="1">${i === steps.length - 1 ? 'Finish' : 'Next'}</button></div></div>`;
    s.go();
  };
  panelEl.onclick = e => {
    const d = e.target.dataset.t; if (!d) return;
    if (d === 'x' || (d === '1' && i === steps.length - 1)) { panelEl.hidden = true; adapter.end && adapter.end(); return; }
    i += +d; render();
  };
  render();
}
