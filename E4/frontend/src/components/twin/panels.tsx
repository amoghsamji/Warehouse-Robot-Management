// Engine: E4 · Owner: Pranav K Chougule
// Inspector panels used wherever a rack or robot is clicked. The rack panel reads
// Rack → Shelf → Product → Quantity: a shelf map, then the chosen shelf as a table.
import { useMemo, useState } from 'react'
import { MISSION_LABEL, binClass, binLabel, rackOf, tint } from '../../lib/constants'
import type { OrderView, Robot } from '../../lib/types'
import { useStore } from '../../store/useStore'
import { OrderWorkflow } from '../common/OrderWorkflow'
import { StateChip } from '../common/widgets'

/** bin_id -> robot currently assigned to pick from it (from the live order tasks). */
export function binTargets(orders: Record<number, OrderView>, robots: Record<string, Robot>): Record<string, Robot> {
  const out: Record<string, Robot> = {}
  for (const o of Object.values(orders)) for (const t of o.tasks)
    if (t.robot_id && (t.status === 'ASSIGNED' || t.status === 'PICKING') && robots[t.robot_id]) out[t.bin_id] = robots[t.robot_id]
  return out
}

export function useBinTargets(): Record<string, Robot> {
  const orders = useStore((s) => s.orders)
  const robots = useStore((s) => s.robots)
  return useMemo(() => binTargets(orders, robots), [orders, robots])
}

export function RackInspector({ rackId, selectedBin, onBin, onRobot }: {
  rackId: string; selectedBin: string | null; onBin: (b: string) => void; onRobot: (r: string) => void
}) {
  const rack = useStore((s) => s.grid?.racks.find((r) => r.id === rackId))
  const bins = useStore((s) => s.bins)
  const flashes = useStore((s) => s.flashes)
  const targets = useBinTargets()
  const [shelfPick, setShelfPick] = useState<number | null>(null)
  if (!rack) return null
  const all = Object.values(bins).filter((b) => b.rack_id === rackId)
  const stocked = all.filter((b) => b.product_id)
  const units = stocked.reduce((n, b) => n + (b.qty ?? 0), 0)
  const low = stocked.filter((b) => binClass(b) === 'low').length
  const shelf = shelfPick ?? (selectedBin ? bins[selectedBin]?.level : null) ?? 1
  const onShelf = all.filter((b) => b.level === shelf).sort((a, b) => a.slot - b.slot)
  return (
    <div>
      <header className="ph">
        <small>Storage rack · zone {rack.zone} · picked from the aisle {rack.face === 'S' ? 'in front' : 'behind'}</small>
        <h2>Rack {rack.id}</h2>
        <div className="stats"><span><b>4</b> shelves × <b>{rack.length}</b> slots</span><span><b>{units}</b> units</span>
          <span className={low ? 'warn' : ''}><b>{low}</b> low</span></div>
      </header>
      <div className="rackmap">
        {[4, 3, 2, 1].map((l) => (
          <div key={l} className={`shelf ${l === shelf ? 'sel' : ''}`}>
            <button className="sname" onClick={() => setShelfPick(l)}>Shelf {l}</button>
            <div className="slots" style={{ gridTemplateColumns: `repeat(${rack.length}, 1fr)` }}>
              {all.filter((b) => b.level === l).sort((a, b) => a.slot - b.slot).map((b) => {
                const bot = targets[b.bin_id]
                const flash = performance.now() - (flashes[`inventory:${b.bin_id}`] ?? -1e9) < 1500
                return <button key={b.bin_id} title={`${binLabel(b.bin_id)}: ${b.product ?? 'empty'}${b.product ? ` · ${b.qty}` : ''}`}
                  className={`slotbox ${binClass(b)} ${selectedBin === b.bin_id ? 'sel' : ''} ${bot ? 'targeted' : ''} ${flash ? 'flash' : ''}`}
                  style={bot ? { ['--bot' as string]: tint(bot.id) } : undefined} onClick={() => { setShelfPick(l); onBin(b.bin_id) }}>{b.product ? b.qty : ''}</button>
              })}
            </div>
          </div>
        ))}
      </div>
      <p className="section-title">Shelf {shelf} contents</p>
      <table className="shelf-table">
        <thead><tr><th>Slot</th><th>Product</th><th>Qty</th><th>Status</th></tr></thead>
        <tbody>
          {onShelf.map((b) => {
            const bot = targets[b.bin_id]
            const cls = binClass(b)
            return (
              <tr key={b.bin_id} className={selectedBin === b.bin_id ? 'sel' : ''} onClick={() => onBin(b.bin_id)}>
                <td className="mono">S{String(b.slot).padStart(2, '0')}</td>
                <td>{b.product ?? <span className="muted">Empty</span>}</td>
                <td><b>{b.product ? b.qty : '–'}</b>{b.product && <small> / {b.reorder_level}</small>}</td>
                <td>{bot ? <button className="link" onClick={(e) => { e.stopPropagation(); onRobot(bot.id) }}>{bot.id} {bot.state === 'PICKING' ? 'picking' : 'coming'}</button>
                  : cls === 'low' ? <span className="badge low">Low</span> : cls === 'ok' ? <span className="badge ok">OK</span> : ''}</td>
              </tr>
            )
          })}
        </tbody>
      </table>
      {selectedBin && targets[selectedBin]?.state === 'PICKING' && <p className="hint" style={{ marginTop: 8 }}><span className="lock">Row locked</span> (SELECT … FOR UPDATE) while {targets[selectedBin].id} picks.</p>}
    </div>
  )
}

export function RobotPanel({ robotId, riding, onRide, onRack }: {
  robotId: string; riding?: boolean; onRide?: () => void; onRack: (rack: string, bin: string) => void
}) {
  const r = useStore((s) => s.robots[robotId])
  const robots = useStore((s) => s.robots)
  const orders = useStore((s) => s.orders)
  if (!r) return null
  let order: OrderView | undefined
  let task: OrderView['tasks'][number] | undefined
  for (const o of Object.values(orders)) for (const t of o.tasks) if (t.task_id === r.task_id) { order = o; task = t }
  const planned = r.last_plan?.wait_reasons?.find((w) => w.held_by)
  const reason = r.paused ? 'Paused by operator'
    : r.wait_reason ?? (planned ? `Waited at t${planned.t}: cell (${planned.cell?.join(',')}) was booked by ${planned.held_by}` : null)
  return (
    <div>
      <header className="ph">
        <small><span className="dot" style={{ background: tint(r.id) }} />Robot · separate process · TCP</small>
        <h2>{r.id} <StateChip state={r.paused ? 'WAITING' : r.state} /></h2>
        <div className="stats"><span>Battery <b>{Math.round(r.battery)}%</b></span><span>Position <b>({r.cell.join(', ')})</b></span><span>Picks <b>{r.picks}</b></span></div>
      </header>
      <div className="taskcard">
        <p style={{ marginTop: 0 }}><b>{r.paused ? 'Paused' : MISSION_LABEL[r.mission] ?? r.mission}</b></p>
        {task && <p>{task.product} ×{task.qty} from <button className="link" onClick={() => onRack(rackOf(task!.bin_id), task!.bin_id)}>{binLabel(task.bin_id)}</button></p>}
        {reason && <p className="hint">{reason}</p>}
        {r.last_plan && <p className="hint">Route: {r.last_plan.cost} steps · {r.last_plan.expanded} cells searched · {r.last_plan.compute_ms} ms</p>}
      </div>
      {order && <><p className="section-title">Order #{order.order_id}</p><OrderWorkflow order={order} robots={robots} /></>}
      {r.path.length > 1 && (
        <details className="timed"><summary className="hint">Timed path (t, cell) booked in the reservation table</summary>
          <table><tbody>
            <tr><th>t</th>{r.path.slice(0, 10).map(([t]) => <td key={t}>{t}</td>)}</tr>
            <tr><th>cell</th>{r.path.slice(0, 10).map(([t, a, b]) => <td key={t}>{a},{b}</td>)}</tr>
          </tbody></table>
        </details>
      )}
      {onRide && <button className="btn" style={{ width: '100%', marginTop: 6 }} onClick={onRide}>{riding ? 'Stop following (Esc)' : `Follow ${r.id} in 3D`}</button>}
    </div>
  )
}
