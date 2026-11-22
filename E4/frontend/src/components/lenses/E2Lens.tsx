// Engine lens: E2 · Path Planning & Collision Avoidance (Amogh Samji) · FR12-FR16 live.
import { useState } from 'react'
import { api } from '../../lib/api'
import { tint } from '../../lib/constants'
import type { Robot } from '../../lib/types'
import { useStore } from '../../store/useStore'
import { AlgoCompare } from './AlgoCompare'
import { Where } from './Where'

/** Rows = robots, columns = ticks: what each robot did (past) and has booked (future). */
function ReservationGantt({ onRobot }: { onRobot: (id: string) => void }) {
  const robots = useStore((s) => s.robots)
  const history = useStore((s) => s.history)
  const t = useStore((s) => s.t)
  const cols = Array.from({ length: 25 }, (_, i) => t - 8 + i)
  const list = Object.values(robots).sort((a, b) => Number(a.id.slice(1)) - Number(b.id.slice(1)))
  const cell = (r: Robot, tt: number) => {
    if (tt <= t) {
      const f = history.find((h) => h.t === tt)?.robots[r.id], p = history.find((h) => h.t === tt - 1)?.robots[r.id]
      if (!f) return <td key={tt} />
      const wait = f.state === 'WAITING' || (p && p.cell[0] === f.cell[0] && p.cell[1] === f.cell[1] && r.mission !== 'idle' && f.state !== 'IDLE' && f.state !== 'PICKING' && f.state !== 'CHARGING')
      return <td key={tt} className={`g-past ${wait ? 'g-wait' : ''} ${tt === t ? 'g-now' : ''}`} style={{ ['--c' as string]: tint(r.id) }} title={`t${tt}: ${f.state}`}>{wait ? 'WAIT' : `${f.cell[0]},${f.cell[1]}`}</td>
    }
    const step = r.path.find(([pt]) => pt === tt)
    if (step) {
      const prev = r.path.find(([pt]) => pt === tt - 1)
      const w = prev && prev[1] === step[1] && prev[2] === step[2]
      return <td key={tt} className={`g-plan ${w ? 'g-wait' : ''}`} style={{ ['--c' as string]: tint(r.id) }}>{w ? 'WAIT' : `${step[1]},${step[2]}`}</td>
    }
    const parked = !r.path.length || (r.path.at(-1)![0] < tt)
    return <td key={tt} className={parked && tt - t <= 4 ? 'g-park' : ''} style={{ ['--c' as string]: tint(r.id) }}>{parked && tt - t <= 4 ? 'park' : ''}</td>
  }
  return (
    <div style={{ overflow: 'auto' }}>
      <table className="gantt"><tbody>
        <tr><th />{cols.map((c) => <th key={c} className={c === t ? 'g-now-h' : ''}>{c === t ? 'now' : c > t ? `+${c - t}` : c - t}</th>)}</tr>
        {list.map((r) => <tr key={r.id}><th><span className="dot" style={{ background: tint(r.id) }} /><a onClick={() => onRobot(r.id)} style={{ cursor: 'pointer' }}>{r.id}</a></th>{cols.map((tt) => cell(r, tt))}</tr>)}
      </tbody></table>
      <div className="row" style={{ fontSize: 11, color: 'var(--muted)', marginTop: 6 }}>
        <span><i className="g-key" style={{ background: '#38bdf8aa' }} /> executed</span><span><i className="g-key" style={{ outline: '1px dashed #38bdf8' }} /> booked ahead (cell, t)</span>
        <span><i className="g-key" style={{ background: '#a855f7' }} /> WAIT (a legal move)</span><span><i className="g-key" style={{ background: '#38bdf822' }} /> parked</span>
      </div>
    </div>
  )
}

function WaitForGraph() {
  const robots = useStore((s) => s.robots)
  const deadlocks = useStore((s) => s.deadlocks)
  const list = Object.values(robots)
  const last = deadlocks[0]
  const R = 55, cx = 90, cy = 70
  const pos = Object.fromEntries(list.map((r, i) => [r.id, [cx + R * Math.cos((2 * Math.PI * i) / list.length - Math.PI / 2), cy + R * Math.sin((2 * Math.PI * i) / list.length - Math.PI / 2)]]))
  const edges = last ? last.cycle.map((a, i) => [a, last.cycle[(i + 1) % last.cycle.length]]) : list.filter((r) => r.waiting_for).map((r) => [r.id, r.waiting_for!])
  return (
    <svg viewBox="0 0 180 140" style={{ width: 180, height: 140, flex: 'none' }}>
      <defs><marker id="arr" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="6" markerHeight="6" orient="auto"><path d="M0,0 L10,5 L0,10 z" fill={last ? '#dc2626' : '#a855f7'} /></marker></defs>
      {edges.map(([a, b]) => { const [x1, y1] = pos[a] ?? [0, 0], [x2, y2] = pos[b] ?? [0, 0], k = 13 / Math.hypot(x2 - x1, y2 - y1)
        return <line key={`${a}${b}`} x1={x1 + (x2 - x1) * k} y1={y1 + (y2 - y1) * k} x2={x2 - (x2 - x1) * k} y2={y2 - (y2 - y1) * k} stroke={last ? '#dc2626' : '#a855f7'} strokeWidth={2} markerEnd="url(#arr)" /> })}
      {list.map((r) => <g key={r.id} transform={`translate(${pos[r.id][0]},${pos[r.id][1]})`}>
        <circle r={12} fill="#f1f5f9" stroke={last?.victim === r.id ? '#d97706' : tint(r.id)} strokeWidth={last?.victim === r.id ? 3 : 2} />
        <text y={4} textAnchor="middle" fontSize={10} fill="#0f172a" fontWeight={700}>{r.id}</text></g>)}
    </svg>
  )
}

export function E2Lens({ onRobot }: { onRobot: (id: string) => void }) {
  const [tab, setTab] = useState<'live' | 'lab'>('live')
  const e2 = useStore((s) => s.e2)
  const robots = useStore((s) => s.robots)
  const deadlocks = useStore((s) => s.deadlocks)
  const waiter = Object.values(robots).find((r) => r.state === 'WAITING' && (r.wait_reason || r.waiting_for))
    ?? Object.values(robots).find((r) => r.last_plan?.wait_reasons?.some((w) => w.held_by))
  const reason = waiter?.last_plan?.wait_reasons?.find((w) => w.held_by)
  const dl = deadlocks[0]
  return (
    <div style={{ display: 'flex', flexDirection: 'column', height: '100%', minHeight: 0 }}>
      <div className="subtabs">
        <button className={tab === 'live' ? 'on' : ''} onClick={() => setTab('live')}>Live reservations (Cooperative A*)</button>
        <button className={tab === 'lab' ? 'on' : ''} onClick={() => setTab('lab')}>Compare algorithms</button>
        <span className="live" style={{ color: e2?.strategy === 'astar' ? '#b91c1c' : undefined }}>
          planner: <b>{e2?.strategy}</b>{' '}
          <button className="btn" style={{ padding: '1px 8px' }} onClick={() => api.put('/planner/strategy', { strategy: e2?.strategy === 'astar' ? 'cooperative_astar' : 'astar' })}>
            switch to {e2?.strategy === 'astar' ? 'Cooperative A*' : 'plain A*'}</button>
        </span>
      </div>
      {tab === 'lab' ? <AlgoCompare /> : (
        <div className="lens-grid" style={{ gridTemplateColumns: '1.65fr 1fr', flex: 1 }}>
          <section>
            <h4>Reservation table over time <small>each cell = a booked (row, col) at that tick</small></h4>
            <ReservationGantt onRobot={onRobot} />
            <Where items={[['e2_path_planning/reservations.py → reserve() / is_free() / swap_free()', 'hash map (cell, t) → robot + edge set for swaps'], ['e2_path_planning/cooperative_astar.py → plan()', 'space-time A*, state = (cell, t), WAIT is a move']]} />
          </section>
          <section>
            <h4>Why the last robot waited</h4>
            {waiter && (reason || waiter.waiting_for) ? (
              <div className="panel" style={{ padding: '8px 10px', fontSize: 12 }}>
                <p style={{ margin: '0 0 4px' }}><b>{waiter.id}</b> {reason ? <>wanted ({reason.cell?.join(', ')}) for t{reason.t}.</> : <>is waiting: {waiter.wait_reason}</>}</p>
                {reason && <ol style={{ margin: 0, paddingLeft: 18 }}>
                  <li style={{ color: '#b91c1c' }}>Vertex check: table[({reason.cell?.join(',')}), t{reason.t}] = <b>{reason.held_by}</b> ✗</li>
                  <li style={{ color: '#15803d' }}>Swap check: nobody moving the other way on that edge ✓</li>
                  <li style={{ color: '#7c3aed' }}>Cheapest legal move = <b>WAIT</b> (book own cell for t{reason.t})</li></ol>}
              </div>
            ) : <p className="hint">No robot has had to wait yet. When routes cross, this shows the exact check that failed.</p>}
            <div className="row" style={{ alignItems: 'flex-start', marginTop: 8, flexWrap: 'nowrap' }}>
              <WaitForGraph />
              <div style={{ fontSize: 12 }}>
                <b>Wait-for graph</b>
                {dl ? <p className="hint" style={{ margin: '4px 0' }}>t{dl.t}: cycle <b style={{ color: '#dc2626' }}>{[...dl.cycle, dl.cycle[0]].join(' → ')}</b>. Wait-die: <b style={{ color: '#d97706' }}>{dl.victim}</b> is the youngest
                  (latest task start) → yields, steps aside, replans; keeps its timestamp. Wound-wait was rejected: it pre-empts a moving robot.</p>
                  : <p className="hint" style={{ margin: '4px 0' }}>Edges = "waits for". A cycle is a deadlock; found in O(R) by following pointers (each robot waits for at most one).</p>}
              </div>
            </div>
            <div className="kpis">
              <div><b>{e2?.stats.plans ?? 0}</b><span>routes planned</span></div><div><b>{e2?.stats.wait_steps ?? 0}</b><span>WAIT steps</span></div>
              <div><b>{e2?.stats.replans ?? 0}</b><span>replans (FR15)</span></div>
              <div className={e2?.collisions ? 'bad' : 'good'}><b>{e2?.collisions ?? 0}</b><span>collisions (checker)</span></div>
            </div>
            <Where items={[['e2_path_planning/deadlock.py → find_cycle() / choose_victim()', 'pointer following O(R); youngest yields'], ['e2_path_planning/collision_checker.py → record()', 'independent replay of real positions']]} />
          </section>
        </div>
      )}
    </div>
  )
}
