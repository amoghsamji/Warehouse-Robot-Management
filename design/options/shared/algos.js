const DIRS = [[0, 1], [1, 0], [0, -1], [-1, 0]];
const manhattan = (a, b) => Math.abs(a.r - b.r) + Math.abs(a.c - b.c);

class MinHeap {
  constructor() { this.a = []; }
  get size() { return this.a.length; }
  push(x) { const a = this.a; a.push(x); let i = a.length - 1; while (i > 0) { const p = (i - 1) >> 1; if (less(a[i], a[p])) { [a[i], a[p]] = [a[p], a[i]]; i = p; } else break; } }
  pop() {
    const a = this.a, top = a[0], last = a.pop();
    if (a.length) { a[0] = last; let i = 0; for (;;) { const l = 2 * i + 1, r = l + 1; let m = i; if (l < a.length && less(a[l], a[m])) m = l; if (r < a.length && less(a[r], a[m])) m = r; if (m === i) break; [a[i], a[m]] = [a[m], a[i]]; i = m; } }
    return top;
  }
}
const less = (x, y) => (x.k[0] - y.k[0] || x.k[1] - y.k[1] || x.k[2] - y.k[2]) < 0;

function best(layout, start, goal, priority) {
  const { W, H, cells } = layout;
  const key = p => p.r * W + p.c;
  const g = new Map([[key(start), 0]]), prev = new Map([[key(start), null]]);
  const open = new MinHeap(); let n = 0;
  open.push({ p: start, k: priority(0, start).concat(n++) });
  const closed = new Set(), order = [];
  while (open.size) {
    const { p } = open.pop();
    const kp = key(p);
    if (closed.has(kp)) continue;
    closed.add(kp); order.push(p);
    if (p.r === goal.r && p.c === goal.c) return { path: rebuild(prev, kp, W), order };
    for (const [dr, dc] of DIRS) {
      const q = { r: p.r + dr, c: p.c + dc };
      if (q.r < 0 || q.c < 0 || q.r >= H || q.c >= W || cells[q.r][q.c] === 1) continue;
      const kq = key(q), ng = g.get(kp) + 1;
      if (closed.has(kq) || ng >= (g.get(kq) ?? Infinity)) continue;
      g.set(kq, ng); prev.set(kq, kp);
      open.push({ p: q, k: priority(ng, q).concat(n++) });
    }
  }
  return { path: null, order };
}

function rebuild(prev, k, W) {
  const path = [];
  for (; k !== null; k = prev.get(k)) path.push({ r: Math.floor(k / W), c: k % W });
  return path.reverse();
}

function bfs(layout, start, goal) {
  const { W, H, cells } = layout;
  const key = p => p.r * W + p.c;
  const prev = new Map([[key(start), null]]), q = [start], order = [];
  while (q.length) {
    const p = q.shift(); order.push(p);
    if (p.r === goal.r && p.c === goal.c) return { path: rebuild(prev, key(p), W), order };
    for (const [dr, dc] of DIRS) {
      const n = { r: p.r + dr, c: p.c + dc };
      if (n.r < 0 || n.c < 0 || n.r >= H || n.c >= W || cells[n.r][n.c] === 1 || prev.has(key(n))) continue;
      prev.set(key(n), key(p)); q.push(n);
    }
  }
  return { path: null, order };
}

export const ALGORITHMS = [
  { id: 'astar', name: 'A*', note: 'f = g + h (Manhattan). Chosen for E2.', file: 'astar.py → search()', run: (L, s, t) => best(L, s, t, (g, p) => [g + manhattan(p, t), manhattan(p, t)]) },
  { id: 'dijkstra', name: 'Dijkstra', note: 'A* with h = 0. Optimal but blind.', file: 'baselines.py → dijkstra()', run: (L, s, t) => best(L, s, t, g => [g, 0]) },
  { id: 'greedy', name: 'Greedy best-first', note: 'Only h. Fast, not always shortest.', file: 'baselines.py → greedy()', run: (L, s, t) => best(L, s, t, (g, p) => [manhattan(p, t), 0]) },
  { id: 'bfs', name: 'BFS', note: 'Unweighted layers. Shortest here, explores widely.', file: 'baselines.py → bfs()', run: bfs },
];
