// Engine: E4 · Owner: Pranav K Chougule · Dashboard: the live 3D warehouse.
// Kept deliberately small: one toolbar, one side panel (orders in progress → rack → robot), one legend.
// The engine lenses ("How it works") and the guided tour are one click away, not always on screen.
import { useEffect, useRef, useState } from 'react'
import { api } from '../lib/api'
import { ENGINES, MISSION_LABEL } from '../lib/constants'
import type { EngineId } from '../lib/types'
import { useStore } from '../store/useStore'
import { EventLog, RobotList } from '../components/common/lists'
import { WORKFLOW, WorkflowBar, orderStep } from '../components/common/OrderWorkflow'
import { Legend } from '../components/common/widgets'
import { E1Lens } from '../components/lenses/E1Lens'
import { E2Lens } from '../components/lenses/E2Lens'
import { E3Lens } from '../components/lenses/E3Lens'
import { PlanView } from '../components/plan/PlanView'
import { GuidedTour } from '../components/twin/GuidedTour'
import { OrderPanel } from '../components/twin/OrderPanel'
import { RackInspector, RobotPanel, binTargets } from '../components/twin/panels'
import { TwinScene } from '../components/twin/TwinScene'

export function Operations() {
  const canvas = useRef<HTMLCanvasElement>(null)
  const labels = useRef<HTMLDivElement>(null)
  const drawer = useRef<HTMLDivElement>(null)
  const twin = useRef<TwinScene | null>(null)
  const [selRack, setSelRack] = useState<string | null>(null)
  const [selBin, setSelBin] = useState<string | null>(null)
  const [selRobot, setSelRobot] = useState<string | null>(null)
  const [selOrder, setSelOrder] = useState<number | null>(null)
  const [mode, setMode] = useState<'3d' | 'plan'>('3d')
  const [xray, setXray] = useState(false)
  const [heat, setHeat] = useState(false)
  const [riding, setRiding] = useState<string | null>(null)
  const [replay, setReplay] = useState(false)
  const [viewTick, setViewTick] = useState<number | null>(null)
  const [lens, setLens] = useState<EngineId | null>(null)
  const [tour, setTour] = useState(false)
  const t = useStore((s) => s.t)
  const history = useStore((s) => s.history)
  const scenario = useStore((s) => s.scenario)
  const e2 = useStore((s) => s.e2)
  const focusRobot = useStore((s) => s.focusRobot)

  // Mount the three.js scene once; feed it from the store without re-rendering React.
  useEffect(() => {
    const scene = new TwinScene(canvas.current!, labels.current!, { onRack: openRack, onRobot: selectRobot })
    twin.current = scene
    const sync = (s = useStore.getState(), prev?: ReturnType<typeof useStore.getState>) => {
      if (s.grid && s.grid !== prev?.grid) { scene.setGrid(s.grid); scene.syncRobots(s.robots); scene.setBins(s.bins, binTargets(s.orders, s.robots)) }
      if (s.robots !== prev?.robots) { scene.syncRobots(s.robots); scene.setHeat([...s.reservations].map(([k, who]) => [...k.split(',').map(Number), who] as [number, number, number, string])) }
      if (s.bins !== prev?.bins || s.orders !== prev?.orders) scene.setBins(s.bins, binTargets(s.orders, s.robots))
    }
    sync()
    const unsub = useStore.subscribe((s, prev) => sync(s, prev))
    return () => { unsub(); scene.dispose() }
  }, []) // created once; openRack/selectRobot only call state setters, which are stable

  useEffect(() => { twin.current?.setView({ selRack, selRobot, xray, riding, heat, viewTick }) }, [selRack, selRobot, xray, riding, heat, viewTick])
  useEffect(() => { twin.current?.setDrawer(lens ? drawer.current?.offsetHeight ?? 0 : 0) }, [lens])
  useEffect(() => { if (focusRobot) { selectRobot(focusRobot); useStore.getState().setFocusRobot(null) } }, [focusRobot])

  function openRack(id: string, bin: string | null = null) { setSelRack(id); setSelBin(bin); setSelRobot(null); setRiding(null) }
  function selectRobot(id: string) { setSelRobot(id); setSelRack(null); setSelBin(null) }
  const clear = () => { setSelRack(null); setSelBin(null); setSelRobot(null); setRiding(null); setSelOrder(null) }
  // From a rack or robot opened inside an order, "back" returns to that order, not to the overview.
  const back = () => { if (selOrder != null && (selRack || selRobot)) { setSelRack(null); setSelBin(null); setSelRobot(null) } else clear() }
  const backLabel = selOrder != null && (selRack || selRobot) ? `← Order #${selOrder}` : '← Overview'

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if ((e.target as HTMLElement).closest('input, textarea, select')) return
      if (e.key === 'Escape') { if (riding) setRiding(null); else if (lens) setLens(null); else if (selRack || selRobot || selOrder != null) back(); else { clear(); twin.current?.flyHome() } }
      if (e.key === 'p' || e.key === 'P') setMode((m) => (m === '3d' ? 'plan' : '3d'))
      if (['1', '2', '3'].includes(e.key)) setLens(`E${e.key}` as EngineId)
    }
    addEventListener('keydown', onKey)
    return () => removeEventListener('keydown', onKey)
  }, [riding, lens, selRack, selRobot, selOrder])

  return (
    <div className={`page ${lens ? 'drawer-open' : ''}`}>
      <canvas ref={canvas} className="twin-canvas" style={{ visibility: mode === '3d' ? 'visible' : 'hidden' }} />
      <div ref={labels} className="labels" style={{ visibility: mode === '3d' ? 'visible' : 'hidden' }} />
      {mode === 'plan' && (
        <div style={{ position: 'absolute', inset: lens ? '70px 390px 49% 20px' : '70px 390px 20px 20px', display: 'flex' }}>
          <PlanView selRack={selRack} selRobot={selRobot} onRack={(id) => openRack(id)} onRobot={selectRobot} heatmap={heat} viewTick={viewTick} />
        </div>
      )}

      <div className="toolbar glass">
        <div className="seg"><button className={mode === '3d' ? 'on' : ''} onClick={() => setMode('3d')}>3D</button><button className={mode === 'plan' ? 'on' : ''} onClick={() => setMode('plan')}>2D plan</button></div>
        <button className={`toggle ${xray ? 'on' : ''}`} onClick={() => setXray(!xray)} title="See through the racks">X-ray</button>
        <button className={`toggle ${heat ? 'on' : ''}`} onClick={() => setHeat(!heat)} title="Cells booked by robots for the next ticks">Reserved cells</button>
        <button className={`toggle ${replay ? 'on' : ''}`} onClick={() => { setReplay(!replay); if (replay) { setViewTick(null); void api.post('/sim/start') } }}>Replay</button>
        {replay && (
          <div className="scrub" title="Replay the last 120 ticks">
            <input type="range" min={history[0]?.t ?? t} max={t} value={viewTick ?? t} onChange={(e) => { const v = Number(e.target.value); setViewTick(v >= t ? null : v); if (v < t) void api.post('/sim/pause') }} />
            <code>{viewTick == null ? 'live' : `t ${viewTick}`}</code>
          </div>
        )}
        <span className="sep" />
        <button className={`btn ${lens ? 'on' : ''}`} onClick={() => setLens(lens ? null : 'E1')} title="Keys 1, 2, 3">How it works</button>
        <button className="btn" onClick={() => setTour(true)}>Tour</button>
      </div>

      {(scenario || e2?.strategy === 'astar') && (
        <div className={`banner glass ${e2?.strategy === 'astar' ? 'alert' : ''}`}>
          {e2?.strategy === 'astar' ? <>Plain A* (robots ignore each other): <b>{e2.collisions}</b> collisions · <button className="link" onClick={() => api.put('/planner/strategy', { strategy: 'cooperative_astar' })}>use Cooperative A*</button></>
            : <><b>{scenario!.title}</b> · {scenario!.description}</>}
        </div>
      )}

      <aside className="sidepanel glass">
        {selRack ? (<><button className="back" onClick={back}>{backLabel}</button>
          <RackInspector rackId={selRack} selectedBin={selBin} onBin={setSelBin} onRobot={selectRobot} /></>)
        : selRobot ? (<><button className="back" onClick={back}>{backLabel}</button>
          <RobotPanel robotId={selRobot} riding={riding === selRobot} onRide={() => setRiding(riding ? null : selRobot)} onRack={(r, b) => openRack(r, b)} /></>)
        : selOrder != null ? (<><button className="back" onClick={clear}>← Overview</button>
          <OrderPanel orderId={selOrder} onRack={(r, b) => openRack(r, b)} onRobot={selectRobot} onRide={setRiding} /></>)
        : <Overview onRobot={selectRobot} onOrder={setSelOrder} />}
      </aside>

      {!riding && <div className="legendcard glass"><Legend /></div>}
      {tour && <GuidedTour onClose={() => { setTour(false); setLens(null) }} act={{ overview: () => { clear(); twin.current?.flyHome() }, lens: setLens, robot: selectRobot, rack: (r, b) => openRack(r, b), pack: () => { clear(); twin.current?.flyToArea('OUTBOX') } }} />}

      {riding && (
        <div className="ridehud">
          <div className="glass" style={{ width: 280, height: 175, padding: 6, display: 'flex' }}><PlanView selRobot={riding} compact /></div>
          <div className="ridecard glass"><RideCard id={riding} /></div>
        </div>
      )}

      {lens && (
        <section ref={drawer} className="drawer glass">
          <nav className="lens-tabs">
            {ENGINES.slice(0, 3).map((e) => <button key={e.id} className={`l ${lens === e.id ? 'on' : ''}`} style={{ ['--c' as string]: e.color }} onClick={() => setLens(e.id)}>
              <b>{e.id}</b> {e.name} <small>{e.owner}</small></button>)}
            <span className="lens-note">E4 (Pranav) is this website: every value here is pushed live over the WebSocket.</span>
            <button className="close" onClick={() => setLens(null)} title="Close (Esc)">×</button>
          </nav>
          <div className="lens-body">
            {lens === 'E1' && <E1Lens />}
            {lens === 'E2' && <E2Lens onRobot={selectRobot} />}
            {lens === 'E3' && <E3Lens onBin={(r, b) => openRack(r, b)} />}
          </div>
        </section>
      )}
    </div>
  )
}

/** What a first-time viewer needs: which orders are being handled, how far each is, and the fleet. */
function Overview({ onRobot, onOrder }: { onRobot: (id: string) => void; onOrder: (id: number) => void }) {
  const orders = useStore((s) => s.orders)
  const robots = useStore((s) => s.robots)
  const all = Object.values(orders).sort((a, b) => b.order_id - a.order_id)
  const active = all.filter((o) => o.status !== 'SHIPPED' && o.status !== 'CANCELLED')
  const shipped = all.filter((o) => o.status === 'SHIPPED')
  const done = shipped.length
  return (
    <>
      <p className="section-title">Orders in progress · {active.length} <span style={{ float: 'right', textTransform: 'none', letterSpacing: 0 }}>{done} completed</span></p>
      {!active.length && <p className="hint">No open orders. Place one on the Orders page and watch the system handle it automatically.</p>}
      {active.slice(0, 5).map((o) => {
        const at = orderStep(o, robots)
        const rid = o.tasks.find((x) => x.robot_id)?.robot_id
        return (
          <div key={o.order_id} className="ordercard clickable" role="button" tabIndex={0} title="Open the step-by-step view"
            onClick={() => onOrder(o.order_id)} onKeyDown={(e) => { if (e.key === 'Enter') onOrder(o.order_id) }}>
            <div className="top"><b>#{o.order_id}</b><span className={`pill ${o.urgency}`}>{o.urgency === 'same_day' ? 'Same-day' : 'Routine'}</span>
              <span className="grow" style={{ flex: 1 }} />{rid && <button className="link" onClick={(e) => { e.stopPropagation(); onRobot(rid) }}>{rid}</button>}</div>
            <small>{o.tasks.map((x) => `${x.product} ×${x.qty}`).join(', ')}</small>
            <WorkflowBar order={o} robots={robots} />
            <small style={{ color: 'var(--text)' }}>{WORKFLOW[Math.min(10, Math.max(0, at))].label} <span className="open-hint">Details ›</span></small>
          </div>
        )
      })}
      {shipped.length > 0 && (
        <div className="recent">
          <small>Recently completed:</small>
          {shipped.slice(0, 4).map((o) => <button key={o.order_id} className="link" onClick={() => onOrder(o.order_id)}>#{o.order_id}</button>)}
        </div>
      )}
      <p className="section-title" style={{ marginTop: 18 }}>Fleet</p>
      <RobotList onSelect={onRobot} />
      <p className="section-title" style={{ marginTop: 18 }}>Activity</p>
      <div style={{ height: 230, display: 'flex' }}><EventLog max={30} /></div>
    </>
  )
}

function RideCard({ id }: { id: string }) {
  const r = useStore((s) => s.robots[id])
  if (!r) return null
  const total = Math.max(1, r.path.length - 1), done = r.path.filter(([tt]) => tt <= useStore.getState().t).length - 1
  return (
    <>
      <small>Following {r.id} · battery {Math.round(r.battery)}%</small>
      <h3 style={{ margin: '4px 0' }}>{r.mission === 'picking' ? `Picking… ${Math.round(r.pick_progress * 100)}%` : MISSION_LABEL[r.mission] ?? r.mission}</h3>
      <div className="progress"><i style={{ width: `${Math.round((Math.max(0, done) / total) * 100)}%` }} /></div>
      <p className="hint" style={{ margin: '6px 0 0' }}>{r.wait_reason ?? 'On its planned route'} · Esc to stop</p>
    </>
  )
}
