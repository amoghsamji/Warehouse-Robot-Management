// The automatic workflow of one order, step by step, computed from live state (no step is triggered by hand).
// Item list received → inventory checked → locations found → tasks created → robot assigned → route calculated
// → robot navigating → picking → inventory updated → delivering to OUTBOX → order completed.
import { ENGINES, binLabel } from '../../lib/constants'
import type { EngineId, OrderView, Robot } from '../../lib/types'

export const WORKFLOW: { label: string; engine: EngineId }[] = [
  { label: 'Item list received', engine: 'E4' },
  { label: 'Inventory checked', engine: 'E3' },
  { label: 'Product locations found', engine: 'E3' },
  { label: 'Picking tasks created', engine: 'E1' },
  { label: 'Robot assigned', engine: 'E1' },
  { label: 'Route calculated', engine: 'E2' },
  { label: 'Robot navigating', engine: 'E2' },
  { label: 'Picking items', engine: 'E3' },
  { label: 'Inventory updated', engine: 'E3' },
  { label: 'Delivering to OUTBOX', engine: 'E2' },
  { label: 'Order completed', engine: 'E1' },
]

/** Index of the step a task is currently on (steps before it are done). */
function taskStep(t: OrderView['tasks'][number], robots: Record<string, Robot>): number {
  const r = t.robot_id ? robots[t.robot_id] : undefined
  if (t.status === 'DONE') return 10
  if (t.status === 'PICKED') return 9
  if (t.status === 'PICKING') return 7
  if (t.status === 'ASSIGNED') return r && r.path.length > 1 ? 6 : 5
  return 4 // queued: waiting for a free robot
}

/** The order is only as far along as its slowest task; SHIPPED means every step is done. */
export function orderStep(o: OrderView, robots: Record<string, Robot>): number {
  if (o.status === 'SHIPPED') return 11
  if (o.status === 'CANCELLED') return -1
  return Math.min(...o.tasks.map((t) => taskStep(t, robots)))
}

export function WorkflowBar({ order, robots }: { order: OrderView; robots: Record<string, Robot> }) {
  const at = orderStep(order, robots)
  return <div className="wfbar" title={at >= 11 ? 'Completed' : WORKFLOW[Math.max(0, at)]?.label}>{WORKFLOW.map((s, i) => <i key={s.label} className={i < at ? 'done' : i === at ? 'now' : ''} />)}</div>
}

export function OrderWorkflow({ order, robots }: { order: OrderView; robots: Record<string, Robot> }) {
  const at = orderStep(order, robots)
  const robotIds = [...new Set(order.tasks.map((t) => t.robot_id).filter(Boolean))]
  const detail = (i: number): string | undefined => {
    if (i === 2) return order.tasks.map((t) => `${t.product} → ${binLabel(t.bin_id)}`).join(' · ')
    if (i === 3) return `${order.tasks.length} task${order.tasks.length > 1 ? 's' : ''}${order.tasks.length > 1 ? ' (split by zone, run in parallel)' : ''}`
    if (i === 4 && robotIds.length) return robotIds.join(', ')
    if (i === 5) {
      const r = robotIds[0] ? robots[robotIds[0]] : undefined
      return r?.last_plan ? `${r.last_plan.cost} steps · Cooperative A*${r.last_plan.waits ? ` · ${r.last_plan.waits} wait` : ''}` : undefined
    }
    return undefined
  }
  return (
    <ol className="wf">
      {WORKFLOW.map((s, i) => {
        const eng = ENGINES.find((e) => e.id === s.engine)!
        const d = i <= at ? detail(i) : undefined
        return (
          <li key={s.label} className={i < at || at >= 11 ? 'done' : i === at ? 'now' : ''}>
            <span className="b">{i < at || at >= 11 ? '✓' : ''}</span>
            <span>{s.label}{d && <small>{d}</small>}</span>
            <em style={{ ['--c' as string]: eng.color }} title={`${eng.name} · ${eng.owner}`}>{s.engine}</em>
          </li>
        )
      })}
    </ol>
  )
}
