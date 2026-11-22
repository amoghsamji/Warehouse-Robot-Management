// Engine lens: E3 · Inventory & Database (Subhash Reddy) · FR18-FR26 live.
import { useEffect, useState } from 'react'
import { api } from '../../lib/api'
import { rackOf, tint } from '../../lib/constants'
import { useStore } from '../../store/useStore'
import { LiveTable } from '../common/LiveTable'
import { useBinTargets } from '../twin/panels'
import { Where } from './Where'

const TABLES = ['inventory', 'orders', 'tasks', 'robots', 'execution_history', 'alerts']
const STEPS: [string, string][] = [['BEGIN', 'BEGIN;'], ['LOCK', 'SELECT qty … FOR UPDATE;  -- row lock'], ['UPDATE', 'UPDATE inventory SET qty = qty − n …;'],
  ['TASK', "UPDATE tasks SET status = 'PICKED' …;"], ['HISTORY', 'INSERT INTO execution_history …;'], ['COMMIT', 'COMMIT;  -- lock released']]

export function PickTransaction() {
  const txn = useStore((s) => s.txn)
  const last = txn.at(-1)
  if (!last) return <p className="hint">Waiting for a robot to reach its bin. The transaction lights up step by step while it picks.</p>
  const mine = txn.filter((x) => x.task_id === last.task_id)
  const seen = new Map(mine.map((x) => [x.step, x]))
  const rolled = seen.get('ROLLBACK')
  return (
    <div>
      <p style={{ margin: '0 0 6px', fontSize: 12 }}><span className="dot" style={{ background: tint(last.robot) }} /><b>{last.robot}</b> · T-{last.task_id} · {last.product} ×{last.qty} from <b>{last.bin_id}</b></p>
      <ol style={{ margin: 0, paddingLeft: 20, fontSize: 11 }}>
        {STEPS.map(([k, text]) => {
          const s = seen.get(k)
          const next = !s && !rolled && STEPS.findIndex(([kk]) => !seen.has(kk)) === STEPS.findIndex(([kk]) => kk === k)
          return <li key={k} style={{ color: s ? '#15803d' : next ? '#fff' : 'var(--muted)', margin: '3px 0' }}>
            <code style={{ color: 'inherit', background: next ? `color-mix(in srgb, ${tint(last.robot)} 30%, transparent)` : undefined, borderRadius: 4, padding: '1px 4px' }}>{s ? s.sql : text}</code></li>
        })}
        {rolled && <li style={{ color: '#b91c1c' }}><code style={{ color: 'inherit' }}>{rolled.sql}</code></li>}
      </ol>
      <p style={{ fontSize: 11.5, color: '#b45309', margin: '6px 0' }}>
        {seen.has('COMMIT') ? `✓ Committed. Row ${last.bin_id} unlocked.` : rolled ? '↺ Rolled back: E1 re-routes to another bin (FR21).'
          : `🔒 ${last.bin_id} is locked by ${last.robot}. A second picker would wait here, then re-read the new qty.`}</p>
    </div>
  )
}

export function StockByProduct() {
  const version = useStore((s) => s.dbVersion.inventory ?? 0)
  const [rows, setRows] = useState<{ product_id: number; name: string; stock: number; reorder: number; bins: number }[]>([])
  useEffect(() => { const id = setTimeout(() => { api.get<typeof rows>('/products').then(setRows).catch(() => setRows([])) }, 250); return () => clearTimeout(id) }, [version])
  const max = Math.max(1, ...rows.map((r) => r.stock))
  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 3 }}>
      {[...rows].sort((a, b) => a.stock / Math.max(1, a.reorder) - b.stock / Math.max(1, b.reorder)).map((r) => (
        <div key={r.product_id} style={{ display: 'grid', gridTemplateColumns: '104px 1fr 30px', gap: 6, alignItems: 'center', fontSize: 11 }}>
          <span style={{ whiteSpace: 'nowrap', overflow: 'hidden', textOverflow: 'ellipsis', color: r.stock < r.reorder ? 'var(--bin-low)' : undefined }}>{r.name}</span>
          <i style={{ position: 'relative', height: 8, background: 'rgba(15,23,42,.06)', borderRadius: 4 }}>
            <em style={{ display: 'block', height: '100%', borderRadius: 4, width: `${(r.stock / max) * 100}%`, background: r.stock < r.reorder ? 'var(--bin-low)' : 'var(--bin-ok)' }} />
            <u style={{ position: 'absolute', top: -2, width: 2, height: 12, background: '#0f172a', left: `${(r.reorder / max) * 100}%` }} />
          </i><b style={{ textAlign: 'right' }}>{r.stock}</b>
        </div>
      ))}
    </div>
  )
}

export function E3Lens({ onBin }: { onBin: (rack: string, bin: string) => void }) {
  const [table, setTable] = useState('inventory')
  const locks = useBinTargets()
  const events = useStore((s) => s.events)
  const alerts = events.filter((e) => e.kind === 'low_stock').slice(0, 3)
  return (
    <div className="lens-grid" style={{ gridTemplateColumns: '1.35fr 1fr .8fr' }}>
      <section style={{ display: 'flex', flexDirection: 'column' }}>
        <div className="subtabs">{TABLES.map((t) => <button key={t} className={t === table ? 'on' : ''} onClick={() => setTable(t)}>{t}</button>)}
          <span className="live">● live · LISTEN/NOTIFY</span></div>
        <code style={{ color: '#b45309', fontSize: 10.5, marginBottom: 6, display: 'block' }}>SELECT * FROM {table} ORDER BY …  (read-only)</code>
        <div style={{ flex: 1, minHeight: 0 }}>
          <LiveTable table={table} locks={table === 'inventory' ? locks : undefined}
                     onRow={(r) => r.bin_id && onBin(rackOf(String(r.bin_id)), String(r.bin_id))} />
        </div>
      </section>
      <section>
        <h4>Pick transaction <small>row lock held while the robot picks</small></h4>
        <PickTransaction />
        <Where items={[['e3_inventory/pick.py → PickTransaction.begin() / commit()', 'BEGIN … FOR UPDATE … COMMIT, 2 s lock timeout'], ['../../database/triggers.sql → trg_low_stock', 'fires only when qty crosses below the reorder level']]} />
      </section>
      <section>
        <h4>Stock by product <small>lowest first · line = reorder level</small></h4>
        <StockByProduct />
        <h4 style={{ marginTop: 8 }}>Alerts (trigger → pg_notify)</h4>
        {alerts.length ? alerts.map((a) => <p key={a.at} style={{ fontSize: 11.5, margin: '3px 0' }}>⚠️ t{a.t} · {a.message}</p>) : <p className="hint">None yet.</p>}
      </section>
    </div>
  )
}
