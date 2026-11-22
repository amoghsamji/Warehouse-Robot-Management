// Admin settings: fleet size, speed, layout (with connectivity validation, UC8), planner strategy, scenarios.
import { useEffect, useState } from 'react'
import { ApiError, api } from '../lib/api'
import { useStore } from '../store/useStore'

export function Settings() {
  const e2 = useStore((s) => s.e2)
  const settings = useStore((s) => s.settings)
  const robots = useStore((s) => s.robots)
  const [layouts, setLayouts] = useState<string[]>([])
  const [layout, setLayout] = useState(settings?.layout ?? 'warehouse_30x30')
  const [size, setSize] = useState(Object.keys(robots).length || 4)
  const [csv, setCsv] = useState('0,0,0\n0,1,0\n0,0,0')
  const [msg, setMsg] = useState('')
  useEffect(() => { api.get<string[]>('/grid/layouts').then(setLayouts).catch(() => setLayouts([])) }, [])
  const validate = async () => {
    try {
      const cells = csv.trim().split('\n').map((l) => l.split(',').map(Number))
      const r = await api.put<{ free_cells: number }>('/grid', { cells })
      setMsg(`✓ Connected layout, ${r.free_cells} free cells.`)
    } catch (e) { setMsg(`✗ ${(e as ApiError).message}`) }
  }
  return (
    <div className="page scroll-page">
      <h1 className="page-title">Settings <small style={{ fontSize: 14 }}>· Admin</small></h1>
      <div className="grid-2" style={{ marginTop: 12, alignItems: 'start' }}>
        <div className="panel card form">
          <h3>Fleet and simulation</h3>
          <label>Robots (3–8, separate processes)<div className="row"><input type="range" min={3} max={8} value={size} onChange={(e) => setSize(Number(e.target.value))} /><b>{size}</b>
            <button className="btn" onClick={() => api.post('/robots', { robots: size })}>Apply live</button></div></label>
          <label>Layout<div className="row"><select value={layout} onChange={(e) => setLayout(e.target.value)}>{layouts.map((l) => <option key={l}>{l}</option>)}</select>
            <button className="btn" onClick={() => api.post(`/sim/reset?layout=${layout}&robots=${size}`)}>Reset with this layout</button></div></label>
          <label>Planner strategy (NFR10)<div className="seg" style={{ alignSelf: 'flex-start' }}>
            <button className={e2?.strategy === 'cooperative_astar' ? 'on' : ''} onClick={() => api.put('/planner/strategy', { strategy: 'cooperative_astar' })}>Cooperative A*</button>
            <button className={e2?.strategy === 'astar' ? 'on' : ''} onClick={() => api.put('/planner/strategy', { strategy: 'astar' })}>Plain A* (collides)</button>
            <button className={e2?.strategy === 'dijkstra' ? 'on' : ''} onClick={() => api.put('/planner/strategy', { strategy: 'dijkstra' })}>Dijkstra</button></div></label>
          <p className="hint">Aging time-scale: {settings?.aging_scale} simulated minute(s) per real second (env AGING_SCALE) · low battery {settings?.low_battery}% · pick takes {settings?.pick_ticks} ticks · robot mode {settings?.robot_mode} · TCP port {settings?.tcp_port}.</p>
        </div>
        <div className="panel card form">
          <h3>Layout editor · connectivity check (UC8)</h3>
          <p className="hint">Codes: 0 free, 1 shelf, 2 dock, 3 pack/ship, 4 receiving. A layout where some free cell cannot reach another is rejected.</p>
          <textarea rows={8} value={csv} onChange={(e) => setCsv(e.target.value)} style={{ fontFamily: 'var(--mono)' }} />
          <div className="row"><button className="btn" onClick={validate}>Validate</button><button className="btn" onClick={() => setCsv('0,1,0\n0,1,0\n0,1,0')}>Try a disconnected one</button></div>
          {msg && <p className={msg.startsWith('✓') ? 'hint' : 'err'}>{msg}</p>}
        </div>
      </div>
    </div>
  )
}
