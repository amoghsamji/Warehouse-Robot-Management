// Engine: E4 · Owner: Pranav K Chougule · Small shared widgets: state chip, legend, clock controls, demo picker.
import { useEffect, useState } from 'react'
import { useShallow } from 'zustand/react/shallow'
import { api } from '../../lib/api'
import { AREA_COLORS, STATE_COLORS } from '../../lib/constants'
import type { RobotState } from '../../lib/types'
import { useStore } from '../../store/useStore'

const STATE_LABEL: Record<RobotState, string> = {
  IDLE: 'Idle', ASSIGNED: 'Assigned', MOVING: 'Moving', PICKING: 'Picking', CHARGING: 'Charging', OFFLINE: 'Offline', WAITING: 'Waiting',
}

export function StateChip({ state }: { state: RobotState }) {
  return <span className={`chip ${state.toLowerCase()}`} style={{ ['--c' as string]: STATE_COLORS[state] }}><i />{STATE_LABEL[state]}</span>
}

/** One small key for the whole scene: where things are, what robot colours mean, what stock colours mean. */
export function Legend() {
  const states: RobotState[] = ['IDLE', 'MOVING', 'PICKING', 'WAITING', 'CHARGING', 'OFFLINE']
  return (
    <div className="legend">
      <div className="lg">{Object.entries(AREA_COLORS).map(([name, c]) => <span key={name}><i className="sq" style={{ background: c }} />{name[0] + name.slice(1).toLowerCase()}</span>)}</div>
      <div className="lg">{states.map((s) => <span key={s}><i style={{ background: STATE_COLORS[s] }} />{STATE_LABEL[s]}</span>)}</div>
      <div className="lg"><span><i className="sq" style={{ background: '#c8a27a' }} />In stock</span><span><i className="sq" style={{ background: '#f59e0b' }} />Low stock</span></div>
    </div>
  )
}

export function ClockControls() {
  const { running, speed, t } = useStore(useShallow((s) => ({ running: s.running, speed: s.speed, t: s.t })))
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if ((e.target as HTMLElement).closest('input, textarea, select')) return
      if (e.code === 'Space') { e.preventDefault(); void api.post(useStore.getState().running ? '/sim/pause' : '/sim/start') }
      if (e.key === '.') void api.post('/sim/step')
    }
    addEventListener('keydown', onKey)
    return () => removeEventListener('keydown', onKey)
  }, [])
  return (
    <div className="controls" title="Simulation clock (Space = pause, . = one step)">
      <button onClick={() => api.post(running ? '/sim/pause' : '/sim/start')}>{running ? '❚❚' : '▶'}</button>
      <button title="Advance one tick" onClick={() => api.post('/sim/step')}>⏭</button>
      <select value={speed} onChange={(e) => api.put('/sim/speed', { speed: Number(e.target.value) })}>
        {[0.5, 1, 2, 4].map((s) => <option key={s} value={s}>{s}×</option>)}
      </select>
      <span className="tick">t {t}</span>
    </div>
  )
}

/** Demo scenarios (deterministic, one click) and a clean reset. */
export function ScenarioPicker() {
  const [list, setList] = useState<{ name: string; title: string; description: string }[]>([])
  const [busy, setBusy] = useState(false)
  const scenario = useStore((s) => s.scenario)
  useEffect(() => { api.get<typeof list>('/scenarios').then(setList).catch(() => setList([])) }, [])
  const run = async (path: string) => { setBusy(true); try { await api.post(path) } finally { setBusy(false) } }
  return (
    <div className="controls">
      <select value={scenario?.name ?? ''} disabled={busy} title="Demo scenarios" onChange={(e) => e.target.value && run(`/scenarios/${e.target.value}`)}>
        <option value="">{busy ? 'Loading…' : 'Demo scenario…'}</option>
        {list.map((s) => <option key={s.name} value={s.name} title={s.description}>{s.title}</option>)}
      </select>
      <button title="Reset the warehouse (stock re-seeded, robots parked)" disabled={busy} onClick={() => run('/sim/reset')}>↺</button>
    </div>
  )
}
