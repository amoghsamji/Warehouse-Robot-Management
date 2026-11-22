// Engine: E4 (view of E3) · A read-only database table that refreshes when PostgreSQL
// announces a change (trigger -> pg_notify -> LISTEN -> WebSocket). Changed rows flash.
import { useEffect, useState } from 'react'
import { api } from '../../lib/api'
import { tint } from '../../lib/constants'
import type { Robot } from '../../lib/types'
import { useStore } from '../../store/useStore'

const KEY: Record<string, (r: Record<string, unknown>) => string> = {
  orders: (r) => String(r.order_id), tasks: (r) => String(r.task_id), inventory: (r) => String(r.bin_id),
  robots: (r) => String(r.robot_id), charging_docks: (r) => String(r.dock_id), execution_history: (r) => String(r.history_id),
  alerts: (r) => String(r.alert_id),
}
const fmt = (v: unknown) => (v === null || v === undefined ? 'NULL' : typeof v === 'string' && /^\d{4}-\d\d-\d\dT/.test(v) ? new Date(v).toLocaleTimeString() : String(v))

export function LiveTable({ table, locks, onRow, maxHeight }: {
  table: string; locks?: Record<string, Robot>; onRow?: (row: Record<string, unknown>) => void; maxHeight?: string
}) {
  const version = useStore((s) => s.dbVersion[table] ?? 0)
  const flashes = useStore((s) => s.flashes)
  const [rows, setRows] = useState<Record<string, unknown>[]>([])
  useEffect(() => {
    const id = setTimeout(() => { api.get<Record<string, unknown>[]>(`/db/${table}`).then(setRows).catch(() => setRows([])) }, 200)
    return () => clearTimeout(id)
  }, [table, version])
  const cols = rows[0] ? Object.keys(rows[0]) : []
  const now = performance.now()
  return (
    <div className="dbwrap" style={{ maxHeight: maxHeight ?? '100%' }}>
      <table className="db">
        <thead><tr>{cols.map((c) => <th key={c}>{c}</th>)}{locks && <th>lock</th>}</tr></thead>
        <tbody>
          {rows.map((r, i) => {
            const k = KEY[table]?.(r) ?? String(i)
            const bot = locks && table === 'inventory' ? locks[String(r.bin_id)] : undefined
            const low = table === 'inventory' && Number(r.qty) < Number(r.reorder_level)
            return (
              <tr key={k} className={`${now - (flashes[`${table}:${k}`] ?? -1e9) < 1800 ? 'flash' : ''} ${bot ? 'locked' : ''} ${low ? 'low' : ''} ${onRow ? 'click' : ''}`}
                  style={bot ? { ['--c' as string]: tint(bot.id) } : undefined} onClick={() => onRow?.(r)}>
                {cols.map((c) => <td key={c} className={c === 'qty' ? 'qty' : ''}>{fmt(r[c])}</td>)}
                {locks && <td>{bot ? (bot.state === 'PICKING' ? `🔒 FOR UPDATE · ${bot.id}` : `next: ${bot.id}`) : ''}</td>}
              </tr>
            )
          })}
        </tbody>
      </table>
    </div>
  )
}
