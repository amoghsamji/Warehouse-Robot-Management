// About: project, guide, team and engine ownership (each student explains their own engine).
import { ENGINES } from '../lib/constants'

const REQS: Record<string, string> = { E1: 'FR1–FR9 · NFR1–NFR5 · UC1–UC6', E2: 'FR10–FR17 · NFR6–NFR10 · UC7–UC12', E3: 'FR18–FR26 · NFR11–NFR15 · UC13–UC18', E4: 'FR27–FR34 · NFR16–NFR20 · UC19–UC24' }
const FOLDER: Record<string, string> = { E1: 'e1_dispatch', E2: 'e2_path_planning', E3: 'e3_inventory', E4: 'e4_comms' }
const IDEA: Record<string, string> = {
  E1: 'Min-heap with aging, greedy matching, counting-semaphore docks, producer–consumer dispatcher.',
  E2: 'A*, Cooperative (space-time) A* with a (cell, t) reservation table, wait-for graph + wait-die.',
  E3: '3NF PostgreSQL, SELECT … FOR UPDATE pick transaction, status and low-stock triggers, LISTEN/NOTIFY.',
  E4: 'REST + WebSocket push, TCP robot processes with heartbeats, this 3D dashboard.',
}

export function About() {
  return (
    <div className="page scroll-page">
      <h1 className="page-title">Intelligent Warehouse & Robot Management System</h1>
      <p className="hint">Team 02 · KLE Technological University · CSE Semester V · Theme 3: Constraint-Based Timetable / Resource Scheduling · Guide: Dr. Jayalaxmi G.N.</p>
      <div className="grid-2" style={{ marginTop: 16 }}>
        {ENGINES.map((e) => (
          <div key={e.id} className="panel card" style={{ borderTop: `3px solid ${e.color}` }}>
            <small style={{ color: e.color, fontWeight: 700 }}>{e.id} · {e.subject}</small>
            <h3 style={{ margin: '4px 0' }}>{e.name === 'Dispatch' ? 'Dispatch & Scheduling' : e.name === 'Path planning' ? 'Path Planning & Collision Avoidance' : e.name === 'Inventory DB' ? 'Inventory & Database' : 'Dashboard & Communication'}</h3>
            <p style={{ margin: '0 0 6px' }}>Owner: <b>{e.owner}</b></p>
            <p className="hint" style={{ margin: '0 0 6px' }}>{IDEA[e.id]}</p>
            <small>{REQS[e.id]} · code: <code>backend/app/engines/{FOLDER[e.id]}/</code> (start with its README)</small>
          </div>
        ))}
      </div>
      <div className="panel card" style={{ marginTop: 16 }}>
        <h3>How the pieces talk</h3>
        <p className="hint">Browser ⇄ E4 (REST for commands, one WebSocket for live state) · E4 ⇄ robots (TCP :9000, newline JSON, 1 s heartbeats) · E1 is the hub: it calls E3 for stock and pick transactions and E2 for routes; E2 and E3 never talk directly · every engine publishes human-readable events to the log you see on the Operations page.</p>
      </div>
    </div>
  )
}
