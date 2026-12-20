import { STATE_COLORS } from './sim.js';
import { binClass } from './ui.js';

export function createPlan2D(canvas, sim, opts = {}) {
  const ctx = canvas.getContext('2d');
  const L = sim.layout;
  const state = { selRack: null, selRobot: null, heatmap: false, paths: true, viewTick: null, highlightZone: null, ...opts };
  let cs = 20, ox = 0, oy = 0, raf = 0;

  const css = (name, fallback) => getComputedStyle(canvas).getPropertyValue(name).trim() || fallback;

  function resize() {
    const r = canvas.getBoundingClientRect();
    const dpr = window.devicePixelRatio || 1;
    canvas.width = Math.max(1, r.width * dpr); canvas.height = Math.max(1, r.height * dpr);
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    cs = Math.floor(Math.min(r.width / (L.W + 1), r.height / (L.H + 1)));
    ox = (r.width - cs * L.W) / 2; oy = (r.height - cs * L.H) / 2;
  }

  function robotsForView() {
    if (state.viewTick == null) {
      const f = sim.frac();
      return sim.robots.map(r => ({ ...r, x: r.pc + (r.c - r.pc) * f, y: r.pr + (r.r - r.pr) * f }));
    }
    const snap = sim.snapshotAt(state.viewTick);
    return snap ? snap.robots.map(s => ({ ...sim.robotById(s.id), ...s, x: s.c, y: s.r, path: [] })) : [];
  }

  function draw() {
    const w = canvas.clientWidth, hgt = canvas.clientHeight;
    ctx.clearRect(0, 0, w, hgt);
    const floor = css('--plan-floor', '#111827'), grid = css('--plan-grid', 'rgba(255,255,255,0.05)');
    const text = css('--plan-text', '#e5e7eb');
    ctx.fillStyle = floor; ctx.fillRect(ox, oy, cs * L.W, cs * L.H);
    ctx.strokeStyle = grid; ctx.lineWidth = 1;
    for (let r = 0; r <= L.H; r++) { ctx.beginPath(); ctx.moveTo(ox, oy + r * cs); ctx.lineTo(ox + L.W * cs, oy + r * cs); ctx.stroke(); }
    for (let c = 0; c <= L.W; c++) { ctx.beginPath(); ctx.moveTo(ox + c * cs, oy); ctx.lineTo(ox + c * cs, oy + L.H * cs); ctx.stroke(); }

    const area = (r, c0, c1, color, label) => {
      ctx.fillStyle = color; ctx.fillRect(ox + c0 * cs + 1, oy + r * cs + 1, (c1 - c0 + 1) * cs - 2, cs - 2);
      if (label) { ctx.fillStyle = text; ctx.font = `600 ${Math.max(9, cs * 0.42)}px Inter, system-ui`; ctx.textAlign = 'center'; ctx.textBaseline = 'middle'; ctx.fillText(label, ox + ((c0 + c1 + 1) / 2) * cs, oy + (r + 0.5) * cs); }
    };
    area(L.receiving.r, L.receiving.c0, L.receiving.c1, 'rgba(56,189,248,0.22)', 'Receiving');
    area(L.pack.r, L.pack.c0, L.pack.c1, 'rgba(244,114,182,0.22)', 'Pack & ship');
    area(L.pack.r + 1, L.pack.c0, L.pack.c1, 'rgba(244,114,182,0.14)');
    L.docks.forEach(d => area(d.r, d.c, d.c, 'rgba(34,197,94,0.35)', 'CHG'));

    if (state.heatmap) {
      for (const r of sim.robots) r.path.slice(0, 12).forEach((p, i) => {
        ctx.fillStyle = `rgba(168,85,247,${0.38 - i * 0.028})`;
        ctx.fillRect(ox + p.c * cs + 2, oy + p.r * cs + 2, cs - 4, cs - 4);
      });
    }

    for (const rack of L.racks) {
      const dim = state.highlightZone && state.highlightZone !== rack.zone;
      ctx.globalAlpha = dim ? 0.25 : 1;
      rack.bins[0].forEach((_, s) => {
        const counts = rack.bins.map(row => binClass(row[s]));
        const col = counts.includes('low') ? css('--bin-low', '#f59e0b') : counts.every(x => x === 'empty') ? '#475569' : css('--bin-ok', '#14b8a6');
        ctx.fillStyle = css('--plan-rack', '#334155');
        ctx.fillRect(ox + (rack.c0 + s) * cs + 1, oy + rack.row * cs + 1, cs - 2, cs - 2);
        ctx.fillStyle = col;
        ctx.fillRect(ox + (rack.c0 + s) * cs + 3, oy + rack.row * cs + (rack.face === 'N' ? 2 : cs - 5), cs - 6, 3);
      });
      const sel = state.selRack === rack.id;
      ctx.strokeStyle = sel ? css('--accent', '#facc15') : 'rgba(255,255,255,0.18)';
      ctx.lineWidth = sel ? 2.5 : 1;
      ctx.strokeRect(ox + rack.c0 * cs + 0.5, oy + rack.row * cs + 0.5, rack.len * cs - 1, cs - 1);
      if (cs > 16) {
        ctx.fillStyle = text; ctx.font = `600 ${Math.max(8, cs * 0.36)}px Inter, system-ui`; ctx.textAlign = 'center'; ctx.textBaseline = 'middle';
        ctx.fillText(rack.id, ox + (rack.c0 + 2) * cs, oy + (rack.row + 0.55) * cs);
      }
      ctx.globalAlpha = 1;
    }

    const robots = robotsForView();
    if (state.paths && state.viewTick == null) {
      for (const r of robots) {
        if (!r.path.length) continue;
        ctx.strokeStyle = r.tint; ctx.lineWidth = state.selRobot === r.id ? 3 : 2; ctx.setLineDash([cs * 0.3, cs * 0.22]);
        ctx.globalAlpha = state.selRobot && state.selRobot !== r.id ? 0.25 : 0.9;
        ctx.beginPath(); ctx.moveTo(ox + (r.x + 0.5) * cs, oy + (r.y + 0.5) * cs);
        r.path.forEach(p => ctx.lineTo(ox + (p.c + 0.5) * cs, oy + (p.r + 0.5) * cs));
        ctx.stroke(); ctx.setLineDash([]); ctx.globalAlpha = 1;
        const g = r.path[r.path.length - 1];
        ctx.fillStyle = r.tint; ctx.beginPath(); ctx.arc(ox + (g.c + 0.5) * cs, oy + (g.r + 0.5) * cs, cs * 0.16, 0, 7); ctx.fill();
      }
    }
    for (const r of robots) {
      const cx = ox + (r.x + 0.5) * cs, cy = oy + (r.y + 0.5) * cs, rad = cs * 0.4;
      if (state.selRobot === r.id) { ctx.strokeStyle = css('--accent', '#facc15'); ctx.lineWidth = 2; ctx.beginPath(); ctx.arc(cx, cy, rad + 4, 0, 7); ctx.stroke(); }
      ctx.fillStyle = STATE_COLORS[r.state]; ctx.beginPath(); ctx.arc(cx, cy, rad, 0, 7); ctx.fill();
      ctx.strokeStyle = r.tint; ctx.lineWidth = 2.5; ctx.stroke();
      ctx.fillStyle = '#0b1020'; ctx.font = `700 ${Math.max(8, cs * 0.36)}px Inter, system-ui`; ctx.textAlign = 'center'; ctx.textBaseline = 'middle';
      ctx.fillText(r.id, cx, cy + 0.5);
    }
    if (state.viewTick != null) {
      ctx.fillStyle = 'rgba(250,204,21,0.9)'; ctx.font = '600 12px Inter, system-ui'; ctx.textAlign = 'left';
      ctx.fillText(`Replaying t = ${state.viewTick}`, ox + 6, oy - 8);
    }
  }

  function loop() { draw(); raf = requestAnimationFrame(loop); }

  function hitTest(clientX, clientY) {
    const b = canvas.getBoundingClientRect();
    const c = Math.floor((clientX - b.left - ox) / cs), r = Math.floor((clientY - b.top - oy) / cs);
    const bot = robotsForView().find(x => Math.round(x.y) === r && Math.round(x.x) === c);
    if (bot) return { type: 'robot', id: bot.id };
    const rack = L.racks.find(k => k.row === r && c >= k.c0 && c < k.c0 + k.len);
    if (rack) return { type: 'rack', id: rack.id, slot: c - rack.c0 };
    return null;
  }

  const ro = new ResizeObserver(resize); ro.observe(canvas);
  resize(); loop();
  return { state, hitTest, resize, stop: () => cancelAnimationFrame(raf), cellToPx: (r, c) => ({ x: ox + (c + 0.5) * cs, y: oy + (r + 0.5) * cs }) };
}
