// E2 Algorithm Lab (Amogh Samji): the explainability page. Every tab runs the SAME production
// functions (with tracing on) or shows the live engine; nothing here is a re-implementation.
import { useState } from 'react'
import { api } from '../lib/api'
import { tint } from '../lib/constants'
import { useStore } from '../store/useStore'
import { AlgoCompare } from '../components/lenses/AlgoCompare'
import { E2Lens } from '../components/lenses/E2Lens'
import { Where } from '../components/lenses/Where'
import { PlanView } from '../components/plan/PlanView'

const TABS = [['astar', '1 · A* step-through'], ['cas', '2 · Cooperative A* & reservations'], ['deadlock', '3 · Deadlock & wait-die'], ['bench', '4 · Benchmark (FR17)']] as const
interface Row { size: string; robots: number; algorithm: string; avg_path_len: number; expanded: number; compute_ms: number; conflicts: number; solved: number }

function Reservations() {
  const t = useStore((s) => s.t)
  const reservations = useStore((s) => s.reservations)
  const [dt, setDt] = useState(1)
  const at = t + dt
  const booked = [...reservations].filter(([k]) => Number(k.split(',')[2]) === at)
  return (
    <div className="grid-2" style={{ gridTemplateColumns: '1.2fr 1fr', alignItems: 'start' }}>
      <div className="panel card">
        <div className="row"><b>Look ahead in the reservation table:</b><input type="range" min={0} max={20} value={dt} onChange={(e) => setDt(Number(e.target.value))} /><code>t = {at} (now + {dt})</code>
          <button className="btn" onClick={() => api.post('/scenarios/crossing')}>Replay the crossing example</button></div>
        <div style={{ height: 420, display: 'flex', marginTop: 8 }}><PlanView heatmap /></div>
        <p className="hint">Shaded cells are booked for the next 12 ticks in each robot's colour. At tick {at}: {booked.length ? booked.map(([k, who]) => `${who} → (${k.split(',').slice(0, 2).join(',')})`).join(' · ') : 'nothing booked'}.</p>
      </div>
      <div className="panel card" style={{ height: 520, display: 'flex', flexDirection: 'column' }}><E2Lens onRobot={() => undefined} /></div>
    </div>
  )
}

function Deadlock() {
  const deadlocks = useStore((s) => s.deadlocks)
  return (
    <div className="grid-2" style={{ gridTemplateColumns: '1fr 1.2fr', alignItems: 'start' }}>
      <div className="panel card">
        <h3>Deadlock = a cycle in the wait-for graph</h3>
        <p className="hint">Each waiting robot waits for at most one robot (the one holding the cell it needs), so the graph has out-degree ≤ 1 and a cycle is found in O(R) by following pointers.
          Wait-die picks the <b>youngest</b> robot (latest task start) as the victim: it releases its bookings, steps aside to the nearest cell off the older robot's route, and replans, keeping its timestamp so it cannot starve.
          Wound-wait was rejected: there the older robot pre-empts the younger, which could be a robot in motion.</p>
        <button className="primary" onClick={() => api.post('/scenarios/deadlock')}>Run the deadlock scenario (dead-end aisle)</button>
        <div style={{ height: 300, display: 'flex', marginTop: 10 }}><PlanView /></div>
        <Where items={[['e2_path_planning/deadlock.py → find_cycle() / choose_victim()', 'O(R) pointer following; youngest yields'], ['e2_path_planning/fleet_router.py → _break_deadlock()', 'victim steps aside, the older robot replans']]} />
      </div>
      <div className="panel card">
        <h3 style={{ marginBottom: 8 }}>Detected deadlocks</h3>
        {!deadlocks.length && <p className="hint">None yet. Run the scenario: R1 (older) is deep in a dead-end aisle and wants out; R2 (younger) stands in the way and wants R1's cell.</p>}
        {deadlocks.map((d, i) => (
          <div key={i} className="panel" style={{ padding: 10, marginBottom: 8 }}>
            <p style={{ margin: 0 }}>t{d.t}: cycle <b style={{ color: '#dc2626' }}>{[...d.cycle, d.cycle[0]].join(' → ')}</b> · victim <b style={{ color: '#d97706' }}>{d.victim}</b></p>
            <table className="mt small"><thead><tr><th>Robot</th><th>task started</th><th>role</th></tr></thead><tbody>
              {d.cycle.map((r) => <tr key={r}><td><span className="dot" style={{ background: tint(r) }} />{r}</td><td>{d.task_started[r] ? new Date(d.task_started[r]! * 1000).toLocaleTimeString() : '–'}</td><td>{r === d.victim ? 'younger → yields (dies)' : 'older → waits'}</td></tr>)}
            </tbody></table>
          </div>
        ))}
      </div>
    </div>
  )
}

function Benchmark() {
  const [rows, setRows] = useState<Row[]>([])
  const [busy, setBusy] = useState(false)
  const run = async () => { setBusy(true); try { setRows((await api.post<{ rows: Row[] }>('/lab/benchmark', { sizes: [10, 20, 30], robots: [2, 4, 8] })).rows) } finally { setBusy(false) } }
  const csv = () => {
    const cols = ['size', 'robots', 'algorithm', 'avg_path_len', 'expanded', 'compute_ms', 'conflicts', 'solved'] as const
    const text = [cols.join(','), ...rows.map((r) => cols.map((c) => r[c]).join(','))].join('\n')
    const a = document.createElement('a'); a.href = URL.createObjectURL(new Blob([text], { type: 'text/csv' })); a.download = 'e2_benchmark.csv'; a.click()
  }
  const algos = ['astar', 'dijkstra', 'greedy', 'cooperative_astar']
  const colors: Record<string, string> = { astar: '#38bdf8', dijkstra: '#64748b', greedy: '#f472b6', cooperative_astar: '#c084fc' }
  const maxC = Math.max(1, ...rows.map((r) => r.conflicts)), maxE = Math.max(1, ...rows.map((r) => r.expanded))
  return (
    <div className="panel card">
      <div className="row"><button className="primary" disabled={busy} onClick={run}>{busy ? 'Running…' : 'Run benchmark (10×10, 20×20, 30×30 × 2/4/8 robots)'}</button>
        <button className="btn" disabled={!rows.length} onClick={csv}>Export CSV</button></div>
      <p className="hint">Independent A*/Dijkstra/Greedy plan each robot alone; Cooperative A* plans them through one reservation table. collision_checker.verify_paths() counts conflicts in the resulting plans.</p>
      {rows.length > 0 && (
        <div className="grid-2" style={{ marginTop: 10 }}>
          <div><h4>Conflicts in the plans</h4>{rows.filter((r) => r.robots === 8 || r.robots === 4).map((r, i) => <div key={i} className="bar"><span>{r.size} · {r.robots}R · {r.algorithm.replace('cooperative_astar', 'CA*')}</span><i style={{ background: colors[r.algorithm], width: `${(r.conflicts / maxC) * 100}%`, minWidth: r.conflicts ? 3 : 0 }} /><b>{r.conflicts}</b></div>)}</div>
          <div><h4>Cells expanded</h4>{rows.filter((r) => r.robots === 8).map((r, i) => <div key={i} className="bar"><span>{r.size} · {r.algorithm.replace('cooperative_astar', 'CA*')}</span><i style={{ background: colors[r.algorithm], width: `${(r.expanded / maxE) * 100}%` }} /><b>{r.expanded}</b></div>)}</div>
        </div>
      )}
      {rows.length > 0 && <div className="dbwrap" style={{ marginTop: 12 }}><table className="db"><thead><tr><th>grid</th><th>robots</th><th>algorithm</th><th>avg path</th><th>expanded</th><th>ms</th><th>conflicts</th><th>solved</th></tr></thead>
        <tbody>{rows.map((r, i) => <tr key={i}><td>{r.size}</td><td>{r.robots}</td><td style={{ color: colors[r.algorithm] }}>{r.algorithm}</td><td>{r.avg_path_len}</td><td>{r.expanded}</td><td>{r.compute_ms}</td><td style={{ color: r.conflicts ? '#b91c1c' : '#15803d' }}>{r.conflicts}</td><td>{r.solved}/{r.robots}</td></tr>)}</tbody></table></div>}
      <Where items={[['e2_path_planning/benchmark.py → run()', 'same random start/goal pairs for every algorithm'], ['e2_path_planning/collision_checker.py → verify_paths()', 'independent conflict count']]} />
      <p className="hint">{algos.length} algorithms compared; CA* must show 0 conflicts in every row (NFR6).</p>
    </div>
  )
}

export function AlgorithmLab() {
  const [tab, setTab] = useState<(typeof TABS)[number][0]>('astar')
  return (
    <div className="page scroll-page">
      <h1 className="page-title">Algorithm Lab <small style={{ fontSize: 14 }}>· E2 · Amogh Samji</small></h1>
      <p className="hint">The algorithms behind path planning, explained with the production code: searches run on the server with tracing switched on.</p>
      <div className="subtabs" style={{ margin: '12px 0' }}>{TABS.map(([id, label]) => <button key={id} className={tab === id ? 'on' : ''} onClick={() => setTab(id)}>{label}</button>)}</div>
      {tab === 'astar' && <div className="panel card" style={{ minHeight: 560 }}>
        <p className="hint" style={{ marginTop: 0 }}>A* expands cells in order of f = g + h (g = steps so far, h = Manhattan distance left), breaking ties on the smaller h. Dijkstra is A* with h = 0; Greedy uses h only.
          Play, step or scrub; hover a cell for its g, h and f; "Greedy trap" shows Greedy losing.</p><AlgoCompare big /></div>}
      {tab === 'cas' && <Reservations />}
      {tab === 'deadlock' && <Deadlock />}
      {tab === 'bench' && <Benchmark />}
    </div>
  )
}
