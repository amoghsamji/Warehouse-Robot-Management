// Engine: E4 · Owner: Pranav K Chougule · Dashboard side panel for one order.
// The same 11 automatic steps as the Orders page, but every step opens in place to show the live data
// behind it (stock, bin, dispatch decision, route, SQL of the pick) with shortcuts into the 3D view.
import { useState } from 'react'
import { ENGINES, MISSION_LABEL, binLabel, rackOf } from '../../lib/constants'
import type { OrderView, Robot } from '../../lib/types'
import { useStore } from '../../store/useStore'
import { WORKFLOW, orderStep } from '../common/OrderWorkflow'

const CUSTOMERS: Record<number, string> = { 1: 'Kiran Stores, Hubballi', 2: 'Campus Books, Dharwad', 3: 'Hubli Mart, Hubballi' }
type Task = OrderView['tasks'][number]

interface Props {
  orderId: number
  onRack: (rack: string, bin: string) => void
  onRobot: (id: string) => void
  onRide: (id: string) => void
}

export function OrderPanel({ orderId, onRack, onRobot, onRide }: Props) {
  const order = useStore((s) => s.orders[orderId])
  const robots = useStore((s) => s.robots)
  const [open, setOpen] = useState<number | null>(null)
  if (!order) return <p className="hint">Order #{orderId} is no longer in the live list.</p>
  const at = orderStep(order, robots)
  const shown = open ?? (at >= 11 ? null : Math.max(0, at)) // the current step is open until the user picks one
  const state = (i: number) => (at >= 11 || i < at ? 'done' : i === at ? 'now' : '')

  return (
    <>
      <div className="row" style={{ alignItems: 'center', gap: 8, marginBottom: 4 }}>
        <h3 style={{ margin: 0 }}>Order #{order.order_id}</h3>
        <span className={`pill ${order.urgency}`}>{order.urgency === 'same_day' ? 'Same-day' : 'Routine'}</span>
        <span style={{ flex: 1 }} />
        {order.status === 'SHIPPED' ? <span className="badge ok">Completed</span> : order.status === 'CANCELLED' ? <span className="badge">Cancelled</span> : <small>{WORKFLOW[Math.max(0, at)]?.label}</small>}
      </div>
      <p className="hint" style={{ marginTop: 0 }}>Click a step to see what the system did and the data behind it.</p>
      <ol className="wf wf-click">
        {WORKFLOW.map((s, i) => {
          const eng = ENGINES.find((e) => e.id === s.engine)!
          const isOpen = shown === i
          return (
            <li key={s.label} className={`${state(i)} ${isOpen ? 'open' : ''}`}>
              <span className="b">{state(i) === 'done' ? '✓' : ''}</span>
              <div>
                <button className="wf-step" onClick={() => setOpen(isOpen ? -1 : i)} aria-expanded={isOpen}>
                  {s.label}<span className="chev">{isOpen ? '▾' : '▸'}</span>
                </button>
                {isOpen && (
                  <div className="wf-detail" style={{ ['--c' as string]: eng.color }}>
                    <StepDetail i={i} reached={i <= at || at >= 11} order={order} robots={robots} onRack={onRack} onRobot={onRobot} onRide={onRide} />
                    <small className="who">{eng.id} · {eng.name} · {eng.owner}</small>
                  </div>
                )}
              </div>
              <em style={{ ['--c' as string]: eng.color }} title={`${eng.name} · ${eng.owner}`}>{s.engine}</em>
            </li>
          )
        })}
      </ol>
    </>
  )
}

function StepDetail({ i, reached, order, robots, onRack, onRobot, onRide }: {
  i: number; reached: boolean; order: OrderView; robots: Record<string, Robot>
} & Omit<Props, 'orderId'>) {
  const bins = useStore((s) => s.bins)
  const queue = useStore((s) => s.queue)
  const decisions = useStore((s) => s.decisions)
  const txn = useStore((s) => s.txn)
  const tickMs = useStore((s) => s.tickMs)
  const tasks = order.tasks
  const robotOf = (t: Task) => (t.robot_id ? robots[t.robot_id] : undefined)
  const onThisTask = (t: Task) => { const r = robotOf(t); return r && r.task_id === t.task_id ? r : undefined }
  const RobotBtn = ({ id }: { id: string }) => <button className="link" onClick={() => onRobot(id)}>{id}</button>

  switch (i) {
    case 0: return (
      <>
        <p>Received through the Orders page (<code>POST /api/orders</code>) from <b>{CUSTOMERS[order.customer_id] ?? `customer #${order.customer_id}`}</b>.</p>
        <table className="mini"><tbody>{tasks.map((t) => <tr key={t.task_id}><td>{t.product}</td><td>× {t.qty}</td></tr>)}</tbody></table>
        <p className="muted">{order.urgency === 'same_day' ? 'Same-day: served before routine orders.' : 'Routine: gains priority the longer it waits (aging).'}</p>
      </>
    )
    case 1: return (
      <>
        <p>Before accepting, E3 checked every line against PostgreSQL. A short line would have been refused with HTTP 409.</p>
        <table className="mini"><thead><tr><th>Item</th><th>Asked</th><th>In bin now</th></tr></thead>
          <tbody>{tasks.map((t) => { const b = bins[t.bin_id]; return <tr key={t.task_id}><td>{t.product}</td><td>{t.qty}</td><td>{b?.qty ?? '—'}{b && b.reorder_level != null && (b.qty ?? 0) <= b.reorder_level && <span className="badge out" style={{ marginLeft: 4 }}>low</span>}</td></tr> })}</tbody></table>
      </>
    )
    case 2: return (
      <>
        <p>E3 picked the bin with the most units of each product.</p>
        {tasks.map((t) => (
          <div key={t.task_id} className="wf-line"><span>{t.product} → <b>{binLabel(t.bin_id)}</b></span>
            <button className="btn sm" onClick={() => onRack(rackOf(t.bin_id), t.bin_id)}>Show rack</button></div>
        ))}
      </>
    )
    case 3: return (
      <>
        <p>{tasks.length > 1 ? `E1 split the order by zone into ${tasks.length} tasks that run in parallel.` : 'One picking task was created and pushed onto the E1 priority queue (min-heap).'}</p>
        <table className="mini"><thead><tr><th>Task</th><th>Zone</th><th>Status</th></tr></thead>
          <tbody>{tasks.map((t) => {
            const q = queue.find((e) => e.task_id === t.task_id)
            return <tr key={t.task_id}><td>T-{t.task_id}</td><td>{t.zone}</td><td>{q ? `queued #${q.index + 1}, waiting ${Math.round(q.waiting_s)} s` : t.status.toLowerCase()}</td></tr>
          })}</tbody></table>
      </>
    )
    case 4: {
      if (!reached) return <p className="muted">Waiting for a free robot with enough battery. E1 will pick the one with the lowest cost.</p>
      return (
        <>
          <p>Cost = distance + 0.1 × (100 − battery). The lowest eligible cost wins.</p>
          {tasks.map((t) => {
            const d = decisions[t.task_id]
            if (!d) return <p key={t.task_id} className="muted">T-{t.task_id}: {t.robot_id ? <>assigned to <RobotBtn id={t.robot_id} /> (decision made before this page opened)</> : 'not assigned yet'}</p>
            return (
              <div key={t.task_id}>
                {tasks.length > 1 && <small>T-{t.task_id}</small>}
                <table className="mini"><thead><tr><th>Robot</th><th>Dist.</th><th>Batt.</th><th>Cost</th></tr></thead>
                  <tbody>{d.candidates.map((c) => (
                    <tr key={c.robot_id} className={c.robot_id === d.chosen ? 'hi' : c.eligible ? '' : 'off'} title={c.reason}>
                      <td><RobotBtn id={c.robot_id} />{c.robot_id === d.chosen && ' ✓'}</td><td>{c.distance}</td><td>{Math.round(c.battery)}%</td><td>{c.eligible ? c.cost?.toFixed(1) : c.reason || 'busy'}</td>
                    </tr>))}</tbody></table>
              </div>
            )
          })}
        </>
      )
    }
    case 5: {
      if (!reached) return <p className="muted">E2 will plan a route with Cooperative A* that avoids cells other robots have booked.</p>
      return (
        <>
          {tasks.map((t) => {
            const r = onThisTask(t), p = r?.last_plan
            if (!p) return <p key={t.task_id} className="muted">{!t.robot_id ? 'No route yet.' : t.status === 'ASSIGNED' ? <><RobotBtn id={t.robot_id} /> is assigned; its route appears on the next tick.</> : <><RobotBtn id={t.robot_id} /> has finished this route.</>}</p>
            return (
              <div key={t.task_id}>
                <table className="mini"><tbody>
                  <tr><td>Planner</td><td>{p.strategy === 'cooperative_astar' ? 'Cooperative A*' : p.strategy}</td></tr>
                  <tr><td>Length</td><td>{p.cost} steps</td></tr>
                  <tr><td>Cells searched</td><td>{p.expanded} in {p.compute_ms.toFixed(1)} ms</td></tr>
                  <tr><td>Waits</td><td>{p.waits ? p.wait_reasons.map((w) => `t${w.t}${w.held_by ? ` (${w.held_by} has the cell)` : ''}`).join(', ') : 'none: no conflict'}</td></tr>
                </tbody></table>
                <button className="btn sm" onClick={() => onRobot(r!.id)}>Show {r!.id} and its route</button>
              </div>
            )
          })}
        </>
      )
    }
    case 6: case 9: {
      if (!reached) return <p className="muted">{i === 6 ? 'The robot will drive to the bin along its booked route.' : 'After picking, the robot carries the items to OUTBOX.'}</p>
      return (
        <>
          {tasks.map((t) => {
            const r = onThisTask(t)
            const legDone = i === 6 ? ['PICKING', 'PICKED', 'DONE'].includes(t.status) : t.status === 'DONE'
            if (!r || legDone) return <p key={t.task_id} className="muted">{!t.robot_id ? 'No robot yet.' : legDone ? <><RobotBtn id={t.robot_id} /> has finished this leg.</> : <><RobotBtn id={t.robot_id} /> is about to start.</>}</p>
            const left = Math.max(0, r.path.filter(([tt]) => tt > useStore.getState().t).length)
            return (
              <div key={t.task_id}>
                <p><RobotBtn id={r.id} />: {MISSION_LABEL[r.mission] ?? r.mission} · cell ({r.cell[0]}, {r.cell[1]}) · {left} steps left · battery {Math.round(r.battery)}%</p>
                {r.wait_reason && <p className="muted">Waiting: {r.wait_reason}</p>}
                <button className="btn sm" onClick={() => onRide(r.id)}>Follow {r.id} in 3D</button>
              </div>
            )
          })}
        </>
      )
    }
    case 7: case 8: {
      const steps = txn.filter((s) => tasks.some((t) => t.task_id === s.task_id))
      return (
        <>
          <p>{i === 7 ? 'The pick runs as one PostgreSQL transaction. The row lock stops two robots taking the same last unit.' : 'On COMMIT the bin quantity drops and a history row is written. Every client sees it through LISTEN/NOTIFY.'}</p>
          {i === 7 && tasks.map((t) => { const r = onThisTask(t); return r?.mission === 'picking' ? <div key={t.task_id} className="progress" style={{ margin: '6px 0' }}><i style={{ width: `${Math.round(r.pick_progress * 100)}%` }} /></div> : null })}
          {steps.length ? <pre className="sql">{steps.map((s) => `${s.step.padEnd(8)} ${s.sql}`).join('\n')}</pre>
            : <p className="muted">{reached ? 'The SQL of this pick happened before this page opened.' : 'Not started yet.'}</p>}
          {i === 8 && tasks.map((t) => {
            const b = bins[t.bin_id]
            return <div key={t.task_id} className="wf-line"><span>{binLabel(t.bin_id)}: <b>{b?.qty ?? '—'}</b> left</span>
              <button className="btn sm" onClick={() => onRack(rackOf(t.bin_id), t.bin_id)}>Show bin</button></div>
          })}
        </>
      )
    }
    case 10: {
      const first = order.timeline[0]?.t, last = order.timeline[order.timeline.length - 1]?.t
      return (
        <>
          <p>{order.status === 'SHIPPED' ? 'All items reached OUTBOX and the order is marked SHIPPED.' : 'Completes when every task has delivered to OUTBOX.'}</p>
          <table className="mini"><tbody>{order.timeline.map((e, k) => <tr key={k}><td>t {e.t}</td><td>{e.status}</td></tr>)}</tbody></table>
          {order.status === 'SHIPPED' && first != null && last != null && <p className="muted">Total: {last - first} ticks ≈ {Math.round(((last - first) * tickMs) / 1000)} s of simulated time.</p>}
        </>
      )
    }
  }
  return null
}
