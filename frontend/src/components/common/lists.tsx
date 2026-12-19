// Engine: E4 · Owner: Pranav K Chougule · Event log (engine-tagged story), heap queue, fleet list.
import { useState } from 'react'
import { ENGINES, MISSION_LABEL, engineColor, tint } from '../../lib/constants'
import type { EngineId } from '../../lib/types'
import { useStore } from '../../store/useStore'
import { StateChip } from './widgets'

export function EventLog({ max = 80 }: { max?: number }) {
  const events = useStore((s) => s.events)
  const [filter, setFilter] = useState<EngineId | null>(null)
  return (
    <div className="eventlog">
      <div className="log-filters">
        <button className={filter ? '' : 'on'} onClick={() => setFilter(null)}>All</button>
        {ENGINES.map((e) => <button key={e.id} className={filter === e.id ? 'on' : ''} onClick={() => setFilter(e.id)}>{e.id}</button>)}
      </div>
      <ol>
        {events.filter((e) => !filter || e.engine === filter).slice(0, max).map((e, i) => (
          <li key={`${e.at}-${i}`} className={e.kind === 'conflict' ? 'conflict' : ''}>
            <span className="tag" style={{ ['--c' as string]: engineColor(e.engine) }}>{e.engine}</span>
            <span className="t">t{e.t}</span><span className="m">{e.message}</span>
          </li>
        ))}
      </ol>
    </div>
  )
}

export function RobotList({ selected, onSelect }: { selected?: string | null; onSelect?: (id: string) => void }) {
  const robots = useStore((s) => s.robots)
  return (
    <div className="robotlist">
      {Object.values(robots).sort((a, b) => Number(a.id.slice(1)) - Number(b.id.slice(1))).map((r) => (
        <button key={r.id} className={`rrow ${selected === r.id ? 'sel' : ''}`} onClick={() => onSelect?.(r.id)}>
          <span className="dot" style={{ background: tint(r.id) }} /><b>{r.id}</b><StateChip state={r.paused ? 'WAITING' : r.state} />
          <span className="batt"><i style={{ width: `${r.battery}%`, background: r.battery < 20 ? 'var(--danger)' : r.battery < 40 ? 'var(--bin-low)' : 'var(--good)' }} /></span>
          <span className="rtask">{r.paused ? 'Paused' : MISSION_LABEL[r.mission] ?? r.mission}</span>
        </button>
      ))}
    </div>
  )
}
