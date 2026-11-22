// Engine lens: E1 · Dispatch & Scheduling (Chinmay B Sabarad) · shows FR1-FR9 working live.
import { tint } from '../../lib/constants'
import { useStore } from '../../store/useStore'
import { Where } from './Where'

function HeapTree() {
  const queue = useStore((s) => s.queue)
  const a = [...queue].sort((x, y) => x.index - y.index).slice(0, 15) // the heap ARRAY, as queue.py stores it
  if (!a.length) return <p className="hint">Heap empty: every order is assigned.</p>
  const W = 440
  const nodes = a.map((q, i) => {
    const depth = Math.floor(Math.log2(i + 1)), idx = i - (2 ** depth - 1), slots = 2 ** depth
    return { ...q, i, x: ((idx + 0.5) * W) / slots, y: 22 + depth * 46 }
  })
  return (
    <>
      <svg viewBox={`0 0 ${W} 200`} style={{ width: '100%', maxHeight: 200 }}>
        {nodes.filter((n) => n.i > 0).map((n) => { const p = nodes[(n.i - 1) >> 1]; return <line key={`l${n.i}`} x1={p.x} y1={p.y} x2={n.x} y2={n.y} stroke="#cbd5e1" strokeWidth={1.5} /> })}
        {nodes.map((n) => (
          <g key={n.task_id} transform={`translate(${n.x},${n.y})`}>
            <rect x={-46} y={-17} width={92} height={34} rx={8} fill={n.i === 0 ? '#3b2f10' : '#ffffff'} stroke={n.i === 0 ? '#e2b04a' : n.urgency === 'same_day' ? '#dc2626' : '#64748b'} strokeWidth={n.i === 0 ? 2 : 1} />
            <text y={-3} textAnchor="middle" fill="#0f172a" fontSize={11} fontWeight={600}>#{n.order_id}{n.deferred ? ' ⏳' : ''}</text>
            <text y={11} textAnchor="middle" fill="#64748b" fontSize={9.5} fontFamily="JetBrains Mono, monospace">({n.key[0].toFixed(0)}, dl, {n.key[2]})</text>
          </g>
        ))}
      </svg>
      <div className="row" style={{ gap: 3, font: '10.5px var(--mono)' }}>
        {a.map((q, i) => <span key={q.task_id} style={{ border: `1px solid ${q.urgency === 'same_day' ? '#dc2626' : 'var(--line)'}`, borderRadius: 5, padding: '1px 5px' }}>[{i}] #{q.order_id}</span>)}
      </div>
    </>
  )
}

function AgingChart() {
  const queue = useStore((s) => s.queue)
  const scale = useStore((s) => s.settings?.aging_scale ?? 1)
  const W = 300, H = 120, span = 60
  const y = (s: number) => 10 + ((60 - s) / 100) * (H - 24)
  const x = (ago: number) => 30 + ((span - ago) / span) * (W - 40)
  return (
    <svg viewBox={`0 0 ${W} ${H}`} style={{ width: '100%', height: 120 }}>
      <line x1={30} x2={W - 10} y1={y(0)} y2={y(0)} stroke="#cbd5e1" strokeDasharray="3 3" />
      {[60, 0, -30].map((v) => <text key={v} x={2} y={y(v) + 4} fill="#64748b" fontSize={9} fontFamily="monospace">{v}</text>)}
      {queue.slice(0, 8).map((q) => {
        const base = q.urgency === 'same_day' ? 0 : 60
        const pts = []
        for (let ago = Math.min(span, q.waiting_s); ago >= 0; ago -= 1) pts.push(`${x(ago)},${y(base - 2 * (q.waiting_s - ago) * scale)}`)
        return <g key={q.task_id}><polyline points={pts.join(' ')} fill="none" stroke={q.urgency === 'same_day' ? '#dc2626' : '#64748b'} strokeWidth={2} />
          {pts.length > 0 && <text x={Number(pts.at(-1)!.split(',')[0]) - 8} y={Number(pts.at(-1)!.split(',')[1]) - 4} fill="#334155" fontSize={9}>#{q.order_id}</text>}</g>
      })}
    </svg>
  )
}

export function E1Lens() {
  const d = useStore((s) => s.decision)
  const docks = useStore((s) => s.docks)
  const m = useStore((s) => s.metrics)
  return (
    <div className="lens-grid" style={{ gridTemplateColumns: '1.15fr 1fr .95fr' }}>
      <section>
        <h4>Order queue as a binary min-heap <small>key = (score, deadline, seq) · root = next</small></h4>
        <HeapTree />
        <p className="hint">Insert and extract-min are O(log n) (NFR5). Equal keys stay first-come-first-served through seq.</p>
        <Where items={[['e1_dispatch/queue.py → TaskQueue.push() / pop()', 'heapq of (score, deadline, seq, task_id)']]} />
      </section>
      <section>
        <h4>Last dispatch decision {d && <small>t{d.t} · order #{d.order_id} → bin {d.bin_id}</small>}</h4>
        {d ? (
          <>
            <p className="formula">cost = Manhattan + 0.1 × (100 − battery) · only IDLE robots with ≥ 20 % battery</p>
            <table className="mt"><thead><tr><th>Robot</th><th>Distance</th><th>Battery</th><th>Cost</th><th /></tr></thead><tbody>
              {d.candidates.map((c) => (
                <tr key={c.robot_id} className={`${c.robot_id === d.chosen ? 'chosen' : ''} ${c.eligible ? '' : 'out'}`}>
                  <td><span className="dot" style={{ background: tint(c.robot_id) }} />{c.robot_id}</td><td>{c.distance}</td><td>{c.battery}%</td>
                  <td><b>{c.cost ?? '—'}</b></td><td>{c.robot_id === d.chosen ? '✓ chosen' : c.reason}</td>
                </tr>
              ))}
            </tbody></table>
            <p className="hint">Robots are ranked with this cheap estimate; E2 plans a real route only for the winner.</p>
          </>
        ) : <p className="hint">Waiting for the first dispatch. Place an order or run a scenario.</p>}
        <Where items={[['e1_dispatch/matcher.py → GreedyMatcher.match()', 'Strategy pattern; HungarianMatcher is the planned upgrade']]} />
      </section>
      <section>
        <h4>Aging <small>score = base − 2 × minutes waited</small></h4>
        <AgingChart />
        <h4 style={{ marginTop: 8 }}>Charging docks · counting semaphore <small>count = {docks?.count}/{docks?.total}</small></h4>
        <div className="row">
          {docks && Object.keys(docks.cells).map((id) => (
            <div key={id} className="badge" style={{ padding: '4px 10px', border: `1px solid ${docks.holders[id] ? 'var(--good)' : 'var(--line)'}` }}>
              {id} <b style={{ color: docks.holders[id] ? '#fff' : '#15803d' }}>{docks.holders[id] ?? 'free'}</b></div>
          ))}
          {!!docks?.waiting.length && <span style={{ color: '#c084fc', fontSize: 11 }}>waiting (FIFO): {docks.waiting.join(', ')}</span>}
        </div>
        <p className="hint" style={{ marginTop: 6 }}>Producers: <b>{m?.orders_in ?? 0}</b> orders in · <b>{m?.idle_signals ?? 0}</b> robot-free signals · {m?.requeued ?? 0} requeued.<br />
          Consumer: dispatcher woke <b>{m?.dispatcher_wakeups ?? 0}</b>× (condition variable, no polling).</p>
        <Where items={[['e1_dispatch/aging.py → aging_tick()', 'heapify every 5 s'], ['e1_dispatch/docks.py → DockPool.acquire() / release()', 'BoundedSemaphore(N) + lock'], ['e1_dispatch/dispatcher.py → _consumer()', 'cond.wait_for(ready task and free robot)']]} />
      </section>
    </div>
  )
}
