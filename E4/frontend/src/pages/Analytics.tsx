// Engine: E4 · Implements: FR34, UC24 · Utilisation, pick time, throughput, dispatch latency, report export.
import { tint } from '../lib/constants'
import { useStore } from '../store/useStore'

export function Analytics() {
  const m = useStore((s) => s.metrics)
  const e2 = useStore((s) => s.e2)
  const robots = useStore((s) => s.robots)
  const orders = useStore((s) => s.orders)
  const exportReport = () => {
    const html = `<!doctype html><meta charset="utf-8"><title>Warehouse run report</title><body style="font-family:sans-serif;max-width:720px;margin:40px auto">
<h1>Warehouse run report</h1><p>Generated ${new Date().toLocaleString()} · Team 02, KLE Technological University</p>
<h2>Dispatch (E1)</h2><ul><li>Orders received: ${m?.orders_in}</li><li>Shipped: ${m?.shipped}</li><li>Orders per minute: ${m?.orders_per_minute}</li>
<li>Average time to assign: ${m?.avg_time_to_assign_s ?? '–'} s</li><li>Average pick-to-ship time: ${m?.avg_pick_s ?? '–'} s</li><li>Fleet utilisation: ${m?.fleet_utilisation}%</li></ul>
<h2>Path planning (E2)</h2><ul><li>Planner: ${e2?.strategy}</li><li>Routes planned: ${e2?.stats.plans}</li><li>WAIT steps: ${e2?.stats.wait_steps}</li>
<li>Replans: ${e2?.stats.replans}</li><li>Deadlocks resolved: ${e2?.stats.deadlocks}</li><li><b>Collisions (independent checker): ${e2?.collisions}</b></li></ul>
<h2>Robots</h2><table border="1" cellpadding="4"><tr><th>Robot</th><th>Utilisation</th><th>Picks</th><th>Battery</th></tr>
${Object.values(robots).map((r) => `<tr><td>${r.id}</td><td>${m?.utilisation[r.id] ?? 0}%</td><td>${r.picks}</td><td>${Math.round(r.battery)}%</td></tr>`).join('')}</table></body>`
    const a = document.createElement('a'); a.href = URL.createObjectURL(new Blob([html], { type: 'text/html' })); a.download = 'warehouse_report.html'; a.click()
  }
  const kpi = (label: string, value: string | number | null | undefined, unit = '') => <div className="panel card"><small>{label}</small><div style={{ fontSize: 26, fontWeight: 700 }}>{value ?? '–'}{value != null ? unit : ''}</div></div>
  const byStatus = Object.values(orders).reduce<Record<string, number>>((a, o) => ({ ...a, [o.status]: (a[o.status] ?? 0) + 1 }), {})
  return (
    <div className="page scroll-page">
      <div className="row"><h1 className="page-title">Analytics</h1><span style={{ flex: 1 }} /><button className="primary" onClick={exportReport}>Export report (HTML)</button></div>
      <div className="grid-3" style={{ gridTemplateColumns: 'repeat(5, 1fr)', marginTop: 10 }}>
        {kpi('Fleet utilisation', m?.fleet_utilisation, '%')}{kpi('Orders per minute', m?.orders_per_minute)}{kpi('Avg time to assign', m?.avg_time_to_assign_s, ' s')}
        {kpi('Avg pick → ship', m?.avg_pick_s, ' s')}{kpi('Collisions (CA*)', e2?.collisions)}
      </div>
      <div className="grid-2" style={{ marginTop: 14 }}>
        <div className="panel card"><h3 style={{ marginBottom: 8 }}>Robot utilisation</h3>
          {Object.values(robots).map((r) => <div className="bar" key={r.id}><span><span className="dot" style={{ background: tint(r.id) }} />{r.id} · {r.picks} picks</span><i style={{ background: tint(r.id), width: `${m?.utilisation[r.id] ?? 0}%` }} /><b>{m?.utilisation[r.id] ?? 0}%</b></div>)}</div>
        <div className="panel card"><h3 style={{ marginBottom: 8 }}>Orders by status</h3>
          {['QUEUED', 'ASSIGNED', 'PICKING', 'PICKED', 'SHIPPED', 'CANCELLED'].map((s) => <div className="bar" key={s}><span>{s}</span><i style={{ width: `${((byStatus[s] ?? 0) / Math.max(1, Object.keys(orders).length)) * 100}%` }} /><b>{byStatus[s] ?? 0}</b></div>)}
          <p className="hint">Dispatcher wake-ups: {m?.dispatcher_wakeups} · requeued after failures: {m?.requeued}</p></div>
        <div className="panel card"><h3 style={{ marginBottom: 8 }}>Path planning (E2)</h3>
          <div className="kpis"><div><b>{e2?.stats.plans}</b><span>routes</span></div><div><b>{e2?.stats.wait_steps}</b><span>WAIT steps</span></div><div><b>{e2?.stats.replans}</b><span>replans</span></div><div><b>{e2?.stats.deadlocks}</b><span>deadlocks broken</span></div></div>
          <p className="hint">Average plan: {e2 && e2.stats.plans ? `${(e2.stats.expanded / e2.stats.plans).toFixed(0)} cells expanded, ${(e2.stats.compute_ms / e2.stats.plans).toFixed(2)} ms` : '–'} · planner {e2?.strategy}</p>
          <p className="hint">The full A* vs CA* benchmark (FR17) is on the Algorithm Lab page, tab 4.</p></div>
      </div>
    </div>
  )
}
