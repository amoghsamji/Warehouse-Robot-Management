// Engine lens: E2 · Compare A*, Dijkstra, Greedy and BFS on the same start/goal.
// Each search runs on the server through the PRODUCTION functions with tracing on
// (POST /api/lab/search); here we only replay the recorded expansion order.
import { useEffect, useRef, useState } from 'react'
import { api } from '../../lib/api'
import { tint } from '../../lib/constants'
import type { Cell, GridInfo } from '../../lib/types'
import { useStore } from '../../store/useStore'
import { Where } from './Where'

interface Trace { algorithm: string; path: Cell[] | null; cost: number | null; expanded: number; compute_ms: number; trace: { expanded: { cell: Cell; g: number; h: number; f: number }[] } }
const ALGOS = [
  { id: 'astar', name: 'A*', note: 'f = g + h (Manhattan). Chosen for E2.' },
  { id: 'dijkstra', name: 'Dijkstra', note: 'A* with h = 0: optimal but blind.' },
  { id: 'greedy', name: 'Greedy best-first', note: 'Only h: fast, not always shortest.' },
  { id: 'bfs', name: 'BFS', note: 'Layer by layer: explores widely.' },
]

function draw(cv: HTMLCanvasElement, grid: GridInfo, run: Trace | undefined, k: number, start: Cell, goal: Cell, hover: Cell | null) {
  const w = cv.clientWidth, cs = w / grid.cols, h = cs * grid.rows, dpr = devicePixelRatio || 1
  cv.width = w * dpr; cv.height = h * dpr; cv.style.height = `${h}px`
  const ctx = cv.getContext('2d')!
  ctx.setTransform(dpr, 0, 0, dpr, 0, 0)
  ctx.fillStyle = '#f1f5f9'; ctx.fillRect(0, 0, w, h)
  grid.cells.forEach((row, r) => row.forEach((v, c) => { if (v === 1) { ctx.fillStyle = '#94a3b8'; ctx.fillRect(c * cs, r * cs, cs, cs) } }))
  if (run) {
    const n = Math.min(k, run.trace.expanded.length)
    for (let i = 0; i < n; i++) {
      const [r, c] = run.trace.expanded[i].cell
      ctx.fillStyle = `hsla(${200 + 60 * (i / run.trace.expanded.length)}, 80%, 60%, .55)`
      ctx.fillRect(c * cs + 0.5, r * cs + 0.5, cs - 1, cs - 1)
    }
    if (n >= run.trace.expanded.length && run.path) {
      ctx.strokeStyle = '#d97706'; ctx.lineWidth = Math.max(2, cs * 0.3); ctx.beginPath()
      run.path.forEach(([r, c], i) => (i ? ctx.lineTo((c + 0.5) * cs, (r + 0.5) * cs) : ctx.moveTo((c + 0.5) * cs, (r + 0.5) * cs)))
      ctx.stroke()
    }
  }
  for (const [p, col] of [[start, '#22c55e'], [goal, '#ef4444']] as const) { ctx.fillStyle = col; ctx.beginPath(); ctx.arc((p[1] + 0.5) * cs, (p[0] + 0.5) * cs, cs * 0.45, 0, 7); ctx.fill() }
  if (hover) { ctx.strokeStyle = '#fff'; ctx.lineWidth = 1; ctx.strokeRect(hover[1] * cs, hover[0] * cs, cs, cs) }
}

export function AlgoCompare({ big = false }: { big?: boolean }) {
  const grid = useStore((s) => s.grid)
  const robots = useStore((s) => s.robots)
  const [start, setStart] = useState<Cell>([1, 16])
  const [goal, setGoal] = useState<Cell>([5, 22])
  const [runs, setRuns] = useState<Record<string, Trace>>({})
  const [k, setK] = useState(0)
  const [playing, setPlaying] = useState(true)
  const [speed, setSpeed] = useState(3)
  const [picking, setPicking] = useState<null | 'start' | 'goal'>(null)
  const [hover, setHover] = useState<{ algo: string; cell: Cell } | null>(null)
  const refs = useRef<Record<string, HTMLCanvasElement | null>>({})
  const maxK = Math.max(0, ...Object.values(runs).map((r) => r.trace.expanded.length))

  useEffect(() => {
    if (!grid) return
    let alive = true
    Promise.all(ALGOS.map((a) => api.post<Trace>('/lab/search', { algorithm: a.id, start, goal }))).then((rs) => {
      if (!alive) return
      setRuns(Object.fromEntries(rs.map((r) => [r.algorithm, r])))
      setK(0); setPlaying(true)
    }).catch(() => setRuns({}))
    return () => { alive = false }
  }, [start, goal, grid])

  useEffect(() => {
    if (!playing) return
    let last = performance.now(), raf = 0, acc = 0
    const loop = (now: number) => { // wall-clock pace: speed x 60 cells per second
      acc += ((now - last) / 1000) * speed * 60; last = now
      if (acc >= 1) { const step = Math.floor(acc); acc -= step; setK((x) => Math.min(maxK, x + step)) }
      raf = requestAnimationFrame(loop)
    }
    raf = requestAnimationFrame(loop)
    return () => cancelAnimationFrame(raf)
  }, [playing, speed, maxK])

  useEffect(() => {
    if (!grid) return
    for (const a of ALGOS) { const cv = refs.current[a.id]; if (cv) draw(cv, grid, runs[a.id], k, start, goal, hover?.algo === a.id ? hover.cell : null) }
  }, [grid, runs, k, start, goal, hover])

  if (!grid) return null
  const cellAt = (e: React.MouseEvent<HTMLCanvasElement>): Cell => {
    const b = e.currentTarget.getBoundingClientRect(), cs = b.width / grid.cols
    return [Math.floor((e.clientY - b.top) / cs), Math.floor((e.clientX - b.left) / cs)]
  }
  const preset = (name: string) => {
    if (name === 'corner') { setStart([0, 0]); setGoal([grid.rows - 1, grid.cols - 1]) }
    else if (name === 'trap') { setStart([1, 16]); setGoal([5, 22]) } // Greedy: 22 steps vs A*: 10
    else if (name === 'random') {
      const free: Cell[] = []; grid.cells.forEach((row, r) => row.forEach((v, c) => v !== 1 && free.push([r, c])))
      setStart(free[Math.floor(Math.random() * free.length)]); setGoal(free[Math.floor(Math.random() * free.length)])
    } else { const r = robots[name]; if (r && r.path.length) { setStart(r.cell); const l = r.path.at(-1)!; setGoal([l[1], l[2]]) } }
  }
  const a = runs.astar, d = runs.dijkstra, g = runs.greedy
  const hv = hover && runs[hover.algo]?.trace.expanded.find((x) => x.cell[0] === hover.cell[0] && x.cell[1] === hover.cell[1])
  return (
    <div style={{ display: 'flex', flexDirection: 'column', height: '100%', minHeight: 0 }}>
      <div className="row" style={{ marginBottom: 8, fontSize: 12 }}>
        <span className="muted">Start → goal:</span>
        {Object.values(robots).filter((r) => r.path.length > 1).map((r) => <button key={r.id} className="btn" style={{ borderColor: tint(r.id) }} onClick={() => preset(r.id)}>{r.id}'s live route</button>)}
        <button className="btn" onClick={() => preset('corner')}>Corner to corner</button>
        <button className="btn" onClick={() => preset('trap')}>Greedy trap</button>
        <button className="btn" onClick={() => preset('random')}>Random pair</button>
        <button className={`btn ${picking ? 'on' : ''}`} onClick={() => setPicking('start')}>{picking ? `Click the ${picking.toUpperCase()} cell…` : 'Pick cells'}</button>
        <span style={{ width: 1, height: 18, background: 'var(--line)' }} />
        <button className="btn" onClick={() => { if (k >= maxK) setK(0); setPlaying(!playing) }}>{playing && k < maxK ? '❚❚' : '▶'}</button>
        <button className="btn" onClick={() => { setPlaying(false); setK((x) => Math.min(maxK, x + 1)) }}>Step</button>
        <input type="range" min={0} max={maxK} value={k} onChange={(e) => { setPlaying(false); setK(Number(e.target.value)) }} style={{ width: 110 }} title="scrub" />
        <label className="muted">Speed <input type="range" min={1} max={12} value={speed} onChange={(e) => setSpeed(Number(e.target.value))} style={{ width: 70 }} /></label>
      </div>
      <div style={{ display: 'grid', gridTemplateColumns: `repeat(4, 1fr) ${big ? 300 : 250}px`, gap: big ? 14 : 10, minHeight: 0, flex: 1, overflow: 'auto' }}>
        {ALGOS.map((al) => {
          const run = runs[al.id], n = Math.min(k, run?.trace.expanded.length ?? 0), done = run && n >= run.trace.expanded.length
          return (
            <figure key={al.id} style={{ margin: 0 }}>
              <canvas ref={(el) => { refs.current[al.id] = el }} style={{ width: '100%', display: 'block', borderRadius: 8, border: '1px solid var(--line)', cursor: 'crosshair' }}
                      onMouseMove={(e) => setHover({ algo: al.id, cell: cellAt(e) })} onMouseLeave={() => setHover(null)}
                      onClick={(e) => { if (!picking) return; const c = cellAt(e); if (grid.cells[c[0]]?.[c[1]] === 1) return
                        if (picking === 'start') { setStart(c); setPicking('goal') } else { setGoal(c); setPicking(null) } }} />
              <figcaption style={{ fontSize: 11.5, marginTop: 4 }}>
                <b>{al.name}</b> expanded {n} · <span style={{ color: done ? '#d97706' : undefined }}>{done ? `path ${run.cost ?? '∞'} steps` : 'searching…'}</span><br />
                <small>{al.note}</small>
              </figcaption>
            </figure>
          )
        })}
        <aside style={{ overflow: 'auto' }}>
          <h4>Result</h4>
          {hv ? <p className="hint">Hover ({hover!.cell.join(',')}) in {hover!.algo}: g = {hv.g}, h = {hv.h}, f = {hv.f}</p> : <p className="hint">Hover a coloured cell to see its g, h and f.</p>}
          <p className="hint" style={{ margin: '6px 0 2px' }}>Cells expanded</p>
          {ALGOS.map((al) => <div className="bar" key={al.id}><span>{al.name}</span><i style={{ width: `${((runs[al.id]?.expanded ?? 0) / Math.max(1, maxK)) * 100}%` }} /><b>{runs[al.id]?.expanded ?? '–'}</b></div>)}
          <p className="hint" style={{ margin: '6px 0 2px' }}>Path length (steps)</p>
          {ALGOS.map((al) => <div className="bar" key={al.id}><span>{al.name}</span><i style={{ background: '#d97706', width: `${((runs[al.id]?.cost ?? 0) / Math.max(1, ...ALGOS.map((x) => runs[x.id]?.cost ?? 0))) * 100}%` }} /><b>{runs[al.id]?.cost ?? '–'}</b></div>)}
          {a && d && <p style={{ fontSize: 12, marginTop: 8 }}>A* found the same {a.cost}-step path as Dijkstra (NFR8) while expanding <b style={{ color: '#d97706' }}>{(d.expanded / Math.max(1, a.expanded)).toFixed(1)}×</b> fewer cells.
            {g && a.cost !== null && g.cost !== null && g.cost > a.cost && <> Greedy took <b style={{ color: '#d97706' }}>{g.cost}</b> steps: fast, but not shortest.</>}</p>}
          <Where items={[['e2_path_planning/astar.py → search()', 'heapq of (f, h, seq, cell)'], ['e2_path_planning/baselines.py', 'dijkstra(), greedy(), bfs()'], ['e2_path_planning/tracing.py', 'records the expansion order replayed here']]} />
        </aside>
      </div>
    </div>
  )
}
