// Engine: E4 · Owner: Pranav K Chougule · Fleet table, fleet size, failure demo controls, execution history.
import { useEffect, useState } from 'react'
import { api } from '../lib/api'
import { MISSION_LABEL, tint } from '../lib/constants'
import { useStore } from '../store/useStore'
import { StateChip } from '../components/common/widgets'

export function Robots() {
  const robots = useStore((s) => s.robots)
  const histVersion = useStore((s) => s.dbVersion.execution_history ?? 0)
  const [pids, setPids] = useState<Record<string, number | null>>({})
  const [sel, setSel] = useState<string>('R1')
  const [hist, setHist] = useState<Record<string, unknown>[]>([])
  const [size, setSize] = useState(4)
  const list = Object.values(robots).sort((a, b) => Number(a.id.slice(1)) - Number(b.id.slice(1)))
  useEffect(() => { api.get<{ id: string; pid: number | null }[]>('/robots').then((rs) => setPids(Object.fromEntries(rs.map((r) => [r.id, r.pid])))).catch(() => undefined) }, [list.length])
  useEffect(() => { api.get<Record<string, unknown>[]>(`/robots/${sel}/history`).then(setHist).catch(() => setHist([])) }, [sel, histVersion])
  useEffect(() => setSize(list.length || 4), [list.length])
  return (
    <div className="page scroll-page">
      <h1 className="page-title">Robots</h1>
      <p className="hint">Each robot is its own operating-system process connected over TCP. Pause, kill and reconnect are demo controls for failure scenarios; there is deliberately no manual driving (it would bypass the reservation table).</p>
      <div className="row" style={{ margin: '12px 0' }}>
        <label className="row">Fleet size <input type="range" min={3} max={8} value={size} onChange={(e) => setSize(Number(e.target.value))} /> <b>{size}</b></label>
        <button className="primary" disabled={size === list.length} onClick={() => api.post('/robots', { robots: size })}>Apply (spawns / retires processes)</button>
      </div>
      <div className="dbwrap">
        <table className="db"><thead><tr><th>Robot</th><th>PID</th><th>State</th><th>Mission</th><th>Cell</th><th>Battery</th><th>Heartbeat</th><th>Picks</th><th>Demo controls</th></tr></thead>
          <tbody>{list.map((r) => (
            <tr key={r.id} className={`click ${sel === r.id ? 'locked' : ''}`} style={{ ['--c' as string]: tint(r.id) }} onClick={() => setSel(r.id)}>
              <td><span className="dot" style={{ background: tint(r.id) }} />{r.id}</td><td>{pids[r.id] ?? 'task'}</td><td><StateChip state={r.paused ? 'WAITING' : r.state} /></td>
              <td>{r.paused ? 'Paused' : MISSION_LABEL[r.mission] ?? r.mission}</td><td>({r.cell.join(',')})</td><td>{Math.round(r.battery)}%</td>
              <td>{r.online ? `${r.heartbeat_age?.toFixed(1)} s ago` : 'missed → OFFLINE'}</td><td>{r.picks}</td>
              <td onClick={(e) => e.stopPropagation()} className="row" style={{ gap: 4 }}>
                {r.paused ? <button className="btn" onClick={() => api.post(`/robots/${r.id}/resume`)}>Resume</button> : <button className="btn" disabled={!r.online} onClick={() => api.post(`/robots/${r.id}/pause`)}>Pause</button>}
                {r.online ? <button className="btn danger" onClick={() => api.post(`/robots/${r.id}/kill`)}>Kill process</button> : <button className="btn" onClick={() => api.post(`/robots/${r.id}/reconnect`)}>Reconnect</button>}
              </td>
            </tr>))}</tbody>
        </table>
      </div>
      <h3 style={{ margin: '18px 0 8px' }}>Execution history · {sel} <small>(execution_history, idx_history_robot_time)</small></h3>
      <div className="dbwrap" style={{ maxHeight: 300 }}>
        <table className="db"><thead><tr><th>task</th><th>start</th><th>end</th><th>path length</th></tr></thead>
          <tbody>{hist.map((h) => <tr key={String(h.history_id)}><td>T-{String(h.task_id)}</td><td>{String(h.start_time).slice(11, 19)}</td><td>{String(h.end_time).slice(11, 19)}</td><td>{String(h.path_len)}</td></tr>)}
            {!hist.length && <tr><td colSpan={4} className="muted">No completed picks yet.</td></tr>}</tbody></table>
      </div>
    </div>
  )
}
