// Guided tour: follows one order through E1 -> E2 -> E3 -> E4, moving the camera at each step.
import { useState } from 'react'
import { ENGINES, rackOf } from '../../lib/constants'
import type { EngineId } from '../../lib/types'
import { useStore } from '../../store/useStore'

export interface TourActions {
  overview: () => void
  lens: (id: EngineId | null) => void
  robot: (id: string) => void
  rack: (rack: string, bin: string) => void
  pack: () => void
}

export function GuidedTour({ act, onClose }: { act: TourActions; onClose: () => void }) {
  const [i, setI] = useState(0)
  const robots = useStore((s) => s.robots)
  const orders = useStore((s) => s.orders)
  const busy = Object.values(robots).find((r) => r.task_id)
  let bin = ''
  for (const o of Object.values(orders)) for (const t of o.tasks) if (t.task_id === busy?.task_id) bin = t.bin_id
  const steps: { e: EngineId; title: string; text: string; go: () => void }[] = [
    { e: 'E4', title: 'The whole warehouse', text: `${Object.keys(robots).length} robots, each a separate OS process talking TCP. Everything you see is pushed over one WebSocket: no refresh button anywhere.`, go: () => { act.lens(null); act.overview() } },
    { e: 'E1', title: 'An order enters the min-heap', text: 'Same-day = score 0, routine = 60, minus 2 per minute waited (aging). The smallest key (score, deadline, seq) is the root and goes next.', go: () => act.lens('E1') },
    { e: 'E1', title: busy ? `Matched to ${busy.id}` : 'Matching a robot', text: 'Cost = Manhattan distance + 0.1 × (100 − battery), idle robots with ≥ 20 % only. E2 plans a real route for the winner only.', go: () => { act.lens('E1'); if (busy) act.robot(busy.id) } },
    { e: 'E2', title: 'Route planned with Cooperative A*', text: 'Space-time A* over (cell, t). Every step is booked in the reservation table, so no two robots ever hold the same cell at the same tick. WAIT is a legal move.', go: () => { act.lens('E2'); if (busy) act.robot(busy.id) } },
    { e: 'E3', title: bin ? `Picking from ${bin}` : 'The pick transaction', text: 'BEGIN → SELECT qty … FOR UPDATE → UPDATE → COMMIT. The bin is row-locked while the robot picks, so the last unit can never be sold twice.', go: () => { act.lens('E3'); if (bin) act.rack(rackOf(bin), bin) } },
    { e: 'E4', title: 'To the pack station, then shipped', text: 'Telemetry every tick over TCP; a heartbeat every second. Three missed beats → OFFLINE → E1 requeues the task with its original priority.', go: () => { act.lens(null); act.pack() } },
  ]
  const s = steps[i]
  const eng = ENGINES.find((e) => e.id === s.e)!
  const goto = (n: number) => { setI(n); steps[n].go() }
  return (
    <div className="tour glass">
      <div className="tour-card" style={{ ['--c' as string]: eng.color }}>
        <small>Guided tour · {i + 1}/{steps.length} · <b style={{ color: eng.color }}>{eng.id} {eng.name}</b> ({eng.owner})</small>
        <h3>{s.title}</h3><p>{s.text}</p>
        <div className="tour-nav">
          <button className="btn" disabled={i === 0} onClick={() => goto(i - 1)}>Back</button>
          <button className="btn" onClick={onClose}>End tour</button>
          <button className="primary" onClick={() => (i === steps.length - 1 ? onClose() : goto(i + 1))}>{i === steps.length - 1 ? 'Finish' : 'Next'}</button>
        </div>
      </div>
    </div>
  )
}
