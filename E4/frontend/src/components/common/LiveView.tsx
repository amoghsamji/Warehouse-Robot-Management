// Engine: E4 (view of E3) · A readable, joined view (GET /api/views/{name}) that refreshes when PostgreSQL
// announces a change in its underlying table. Technical ids are used for keys and flashing, not shown.
import { useEffect, useState } from 'react'
import { api } from '../../lib/api'
import { useStore } from '../../store/useStore'

export const VIEW_SOURCE: Record<string, { table: string; key: string; label: string; tables: string }> = {
  products: { table: 'inventory', key: 'product', label: 'Products', tables: 'products + inventory' },
  stock: { table: 'inventory', key: 'bin_id', label: 'Stock by location', tables: 'inventory + products + bins' },
  orders: { table: 'orders', key: 'order_id', label: 'Orders', tables: 'orders + order_items + customers + products' },
  tasks: { table: 'tasks', key: 'task_id', label: 'Robot tasks', tables: 'tasks + products + bins' },
  robots: { table: 'robots', key: 'robot', label: 'Robots', tables: 'robots + charging_docks' },
  history: { table: 'execution_history', key: 'history_id', label: 'Completed picks', tables: 'execution_history + tasks + products + bins' },
  alerts: { table: 'alerts', key: 'alert_id', label: 'Low-stock alerts', tables: 'alerts + products + bins' },
}
const HIDDEN = new Set(['bin_id', 'order_id', 'task_id', 'history_id', 'alert_id'])
const TITLE = (c: string) => c.replace(/_/g, ' ').replace(/^./, (x) => x.toUpperCase())
const fmt = (v: unknown) => (v === null || v === undefined ? '—' : typeof v === 'string' && /^\d{4}-\d\d-\d\dT/.test(v) ? new Date(v).toLocaleTimeString() : String(v))

export function LiveView({ name, maxHeight, onRow, filter }: {
  name: string; maxHeight?: string; onRow?: (row: Record<string, unknown>) => void; filter?: (row: Record<string, unknown>) => boolean
}) {
  const src = VIEW_SOURCE[name]
  const version = useStore((s) => s.dbVersion[src.table] ?? 0)
  const flashes = useStore((s) => s.flashes)
  const [rows, setRows] = useState<Record<string, unknown>[]>([])
  useEffect(() => {
    const id = setTimeout(() => { api.get<Record<string, unknown>[]>(`/views/${name}`).then(setRows).catch(() => setRows([])) }, 200)
    return () => clearTimeout(id)
  }, [name, version])
  const shown = filter ? rows.filter(filter) : rows
  const cols = rows[0] ? Object.keys(rows[0]).filter((c) => !HIDDEN.has(c)) : []
  const now = performance.now()
  return (
    <div className="dbwrap" style={{ maxHeight: maxHeight ?? '100%' }}>
      <table className="db">
        <thead><tr>{cols.map((c) => <th key={c}>{TITLE(c)}</th>)}</tr></thead>
        <tbody>
          {shown.map((r, i) => {
            const k = String(r[src.key] ?? i)
            const flash = now - (flashes[`${src.table}:${k}`] ?? -1e9) < 1800
            return (
              <tr key={k + i} className={`${flash ? 'flash' : ''} ${onRow ? 'click' : ''}`} onClick={() => onRow?.(r)}>
                {cols.map((c) => <td key={c} className={c === 'status' ? `st-${String(r[c])}` : ''}>{fmt(r[c])}</td>)}
              </tr>
            )
          })}
          {!shown.length && <tr><td className="muted" colSpan={Math.max(1, cols.length)}>Nothing here yet.</td></tr>}
        </tbody>
      </table>
    </div>
  )
}
