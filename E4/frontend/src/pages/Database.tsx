// Engine: E4 (view of E3) · Live, read-only database tables + read-only SQL console + the FR26 race demo.
import { useState } from 'react'
import { api } from '../lib/api'
import { useStore } from '../store/useStore'
import { LiveTable } from '../components/common/LiveTable'
import { LiveView, VIEW_SOURCE } from '../components/common/LiveView'
import { PickTransaction } from '../components/lenses/E3Lens'
import { useBinTargets } from '../components/twin/panels'

const TABLES = ['orders', 'tasks', 'inventory', 'robots', 'charging_docks', 'execution_history', 'alerts', 'order_items', 'allowed_transition']
const CHAIN: [string, string][] = [['products', 'Product'], ['stock', 'Location & stock'], ['orders', 'Order'], ['tasks', 'Robot task']]
interface Race { bin_id: string; without_lock: Scenario; with_lock: Scenario }
interface Scenario { steps: { t: string; who: string; sql: string; note: string; ms: number }[]; units_sold: number; final_qty: number; correct: boolean }

function RacePanel() {
  const pushed = useStore((s) => s.race) as Race | null
  const [race, setRace] = useState<Race | null>(null)
  const [busy, setBusy] = useState(false)
  const r = race ?? pushed
  const col = (title: string, s: Scenario, good: boolean) => (
    <div className="panel card" style={{ borderColor: good ? 'rgba(34,197,94,.5)' : 'rgba(239,68,68,.5)' }}>
      <h4>{title}</h4>
      <table className="mt small"><tbody>{s.steps.map((x, i) => <tr key={i}><td><b>{x.t}</b></td><td>{x.who}</td><td><code>{x.sql}</code><br /><small>{x.note}</small></td></tr>)}</tbody></table>
      <p style={{ fontSize: 12.5, color: good ? '#15803d' : '#b91c1c' }}>{s.units_sold} unit(s) sold from 1 in stock · final qty {s.final_qty} → {s.correct ? 'correct' : 'WRONG (lost update)'}</p>
    </div>
  )
  return (
    <div className="panel card" style={{ marginTop: 16 }}>
      <div className="row"><h3>Race demo: two robots, the last unit (FR26, NFR11)</h3>
        <button className="primary" disabled={busy} onClick={async () => { setBusy(true); try { setRace(await api.post<Race>('/db/race-demo')) } finally { setBusy(false) } }}>{busy ? 'Running on two real connections…' : 'Run the race'}</button></div>
      <p className="hint">Two PostgreSQL connections pick the last unit of the same bin at the same moment. The original quantity is restored afterwards.</p>
      {r && <div className="grid-2" style={{ marginTop: 10 }}>{col('Without FOR UPDATE', r.without_lock, false)}{col('With SELECT … FOR UPDATE', r.with_lock, true)}</div>}
    </div>
  )
}

export function Database() {
  const [table, setTable] = useState('orders')
  const [sql, setSql] = useState("SELECT status, count(*) FROM orders GROUP BY status")
  const [res, setRes] = useState<{ ok: boolean; columns?: string[]; rows?: Record<string, unknown>[]; error?: string } | null>(null)
  const [view, setView] = useState('stock')
  const locks = useBinTargets()
  const src = VIEW_SOURCE[view]
  return (
    <div className="page scroll-page">
      <div className="page-head"><div><h1 className="page-title">Database</h1>
        <p className="page-sub">How the data fits together, live. Each step of the chain is a readable view over the normalized PostgreSQL tables; rows flash the moment the database changes.</p></div></div>
      <div className="chain">
        {CHAIN.map(([v, label], i) => <span key={v} style={{ display: 'contents' }}>{i > 0 && <span>→</span>}<button className={view === v ? 'on' : ''} onClick={() => setView(v)}>{label}</button></span>)}
        <span style={{ width: 20 }} />
        {['robots', 'history', 'alerts'].map((v) => <button key={v} className={view === v ? 'on' : ''} onClick={() => setView(v)}>{VIEW_SOURCE[v].label}</button>)}
      </div>
      <div className="grid-2" style={{ gridTemplateColumns: '1.6fr 1fr', alignItems: 'start' }}>
        <div className="panel card">
          <div className="row" style={{ marginBottom: 10 }}><h3 style={{ flex: 1 }}>{src.label}</h3><small>from {src.tables}</small><span style={{ color: 'var(--ok)', fontSize: 12 }}>● live</span></div>
          <LiveView name={view} maxHeight="58vh" />
        </div>
        <div className="panel card"><h3 style={{ marginBottom: 8 }}>Pick transaction (live)</h3><PickTransaction /></div>
      </div>
      <RacePanel />
      <details className="adv">
        <summary>Technical view: raw tables and read-only SQL</summary>
        <div className="grid-2" style={{ gridTemplateColumns: '1.5fr 1fr', alignItems: 'start' }}>
        <div className="panel card">
          <div className="subtabs">{TABLES.map((t) => <button key={t} className={t === table ? 'on' : ''} onClick={() => setTable(t)}>{t}</button>)}</div>
          <LiveTable table={table} locks={table === 'inventory' ? locks : undefined} maxHeight="44vh" />
        </div>
          <div className="panel card form">
            <h3>SQL console <small>(READ ONLY transaction · SELECT-only role · 2 s timeout)</small></h3>
            <textarea rows={3} value={sql} onChange={(e) => setSql(e.target.value)} style={{ fontFamily: 'var(--mono)', fontSize: 12 }} />
            <button className="btn" onClick={async () => setRes(await api.post('/db/query', { query: sql }))}>Run</button>
            {res && !res.ok && <p className="err">{res.error}</p>}
            {res?.ok && <div className="dbwrap" style={{ maxHeight: 220 }}><table className="db"><thead><tr>{res.columns!.map((c) => <th key={c}>{c}</th>)}</tr></thead>
              <tbody>{res.rows!.map((r, i) => <tr key={i}>{res.columns!.map((c) => <td key={c}>{String(r[c])}</td>)}</tr>)}</tbody></table></div>}
          </div>
        </div>
      </details>
    </div>
  )
}
