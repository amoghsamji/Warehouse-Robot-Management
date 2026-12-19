// Engine: E4 · Owner: Pranav K Chougule
// The single client-side store. It is filled by the WebSocket only: a snapshot on
// connect, then one small reducer per message type. Components read slices of it.

import { create } from 'zustand'
import { api } from '../lib/api'
import type {
  Bin, Conflict, Deadlock, Decision, Docks, E2Info, EngineId, GridInfo, LogEvent, Metrics, OrderView,
  QueueEntry, Robot, RobotState, ServerMessage, Snapshot, TxnStep,
} from '../lib/types'

export interface HistoryFrame { t: number; robots: Record<string, { cell: [number, number]; state: RobotState }> }
export type Role = 'customer' | 'ops' | 'admin'

interface State {
  connected: boolean
  t: number
  running: boolean
  speed: number
  tickMs: number
  grid: GridInfo | null
  robots: Record<string, Robot>
  prevCells: Record<string, [number, number]>
  lastTickAt: number
  wsLagMs: number | null
  history: HistoryFrame[]
  queue: QueueEntry[]
  docks: Docks | null
  metrics: Metrics | null
  decision: Decision | null
  decisions: Record<number, Decision> // task_id -> why that robot was chosen (E1)
  orders: Record<number, OrderView>
  e2: E2Info | null
  reservations: Map<string, string> // "r,c,t" -> robot; t = -1 means parked
  events: LogEvent[]
  spotlight: Partial<Record<EngineId, { message: string; at: number }>>
  conflicts: Conflict[]
  deadlocks: Deadlock[]
  bins: Record<string, Bin>
  txn: TxnStep[]
  dbVersion: Record<string, number>
  flashes: Record<string, number> // "table:key" -> time
  alerts: { kind: string; [k: string]: unknown }[]
  scenario: Snapshot['scenario']
  settings: Snapshot['settings'] | null
  race: unknown
  role: Role
  setRole: (r: Role) => void
  focusRobot: string | null // set by Orders ("watch robot"), read by the Dashboard
  setFocusRobot: (id: string | null) => void
  apply: (m: ServerMessage) => void
  setConnected: (up: boolean) => void
}

const PK: Record<string, (r: Record<string, unknown>) => string> = {
  orders: (r) => String(r.order_id), tasks: (r) => String(r.task_id), inventory: (r) => `${r.bin_id}`,
  robots: (r) => String(r.robot_id), charging_docks: (r) => String(r.dock_id),
  execution_history: (r) => String(r.history_id), alerts: (r) => String(r.alert_id),
}

async function loadBins(set: (p: Partial<State>) => void) {
  const rows = await api.get<Bin[]>('/bins')
  const bins: Record<string, Bin> = {}
  for (const b of rows) bins[b.bin_id] = b
  set({ bins })
}

export const useStore = create<State>((set, get) => ({
  connected: false, t: 0, running: false, speed: 1, tickMs: 500, grid: null, robots: {}, prevCells: {},
  lastTickAt: performance.now(), wsLagMs: null, history: [], queue: [], docks: null, metrics: null, decision: null, decisions: {}, orders: {},
  e2: null, reservations: new Map(), events: [], spotlight: {}, conflicts: [], deadlocks: [], bins: {}, txn: [],
  dbVersion: {}, flashes: {}, alerts: [], scenario: null, settings: null, race: null, role: 'ops', focusRobot: null,
  setRole: (role) => set({ role }),
  setFocusRobot: (focusRobot) => set({ focusRobot }),
  setConnected: (connected) => set({ connected }),

  apply: (m) => {
    const s = get()
    switch (m.type) {
      case 'snapshot': {
        const st = m.state as Snapshot
        const robots = Object.fromEntries(st.robots.map((r) => [r.id, r]))
        const reservations = new Map<string, string>()
        for (const [r, c, t, who] of st.reservations) reservations.set(`${r},${c},${t}`, who)
        set({
          t: st.t, running: st.running, speed: st.speed, tickMs: st.tick_ms, grid: st.grid, robots,
          prevCells: Object.fromEntries(st.robots.map((r) => [r.id, r.cell])), history: [], queue: st.e1.queue,
          docks: st.e1.docks, metrics: st.e1.metrics, decision: st.e1.last_decision,
          decisions: st.e1.last_decision ? { ...s.decisions, [st.e1.last_decision.task_id]: st.e1.last_decision } : s.decisions,
          orders: Object.fromEntries(st.e1.orders.map((o) => [o.order_id, o])), e2: st.e2, reservations,
          events: [...st.events].reverse(), conflicts: st.e2.recent_conflicts, deadlocks: st.e2.deadlocks,
          scenario: st.scenario, settings: st.settings, txn: [], lastTickAt: performance.now(),
        })
        void loadBins(set)
        return
      }
      case 'tick': {
        const list = m.robots as Robot[]
        const robots = Object.fromEntries(list.map((r) => [r.id, r]))
        const prevCells = Object.fromEntries(list.map((r) => [r.id, s.robots[r.id]?.cell ?? r.cell]))
        const res = new Map(s.reservations)
        const diff = m.reservations as { added: [number, number, number, string][]; removed: [number, number, number][] }
        for (const [r, c, t] of diff.removed) res.delete(`${r},${c},${t}`)
        for (const [r, c, t, who] of diff.added) res.set(`${r},${c},${t}`, who)
        for (const k of res.keys()) if (Number(k.split(',')[2]) < (m.t as number) - 1 && !k.endsWith(',-1')) res.delete(k)
        const frame: HistoryFrame = { t: m.t as number, robots: Object.fromEntries(list.map((r) => [r.id, { cell: r.cell, state: r.state }])) }
        set({
          t: m.t as number, robots, prevCells, reservations: res, e2: m.e2 as E2Info, docks: m.docks as Docks,
          running: m.running as boolean, speed: m.speed as number, lastTickAt: performance.now(),
          wsLagMs: typeof (m.fleet as { at?: number } | undefined)?.at === 'number' ? Math.max(0, Date.now() - (m.fleet as { at: number }).at * 1000) : null,
          history: [...s.history.slice(-119), frame],
        })
        return
      }
      case 'event': {
        const ev = m as unknown as LogEvent
        set({ events: [ev, ...s.events].slice(0, 400), spotlight: { ...s.spotlight, [ev.engine]: { message: ev.message, at: performance.now() } } })
        return
      }
      case 'queue': set({ queue: m.queue as QueueEntry[] }); return
      case 'dispatch_decision': {
        const dec = m.decision as Decision
        set({ decision: dec, decisions: { ...s.decisions, [dec.task_id]: dec } })
        return
      }
      case 'order_status': {
        const o = m.order as OrderView
        set({ orders: { ...s.orders, [o.order_id]: o } })
        return
      }
      case 'metrics': set({ metrics: m.metrics as Metrics }); return
      case 'conflict': set({ conflicts: [m.conflict as Conflict, ...s.conflicts].slice(0, 50) }); return
      case 'deadlock': set({ deadlocks: [m.deadlock as Deadlock, ...s.deadlocks].slice(0, 20) }); return
      case 'txn_step': set({ txn: [...s.txn, { ...(m as unknown as TxnStep), at: performance.now() }].slice(-200) }); return
      case 'alert': set({ alerts: [m.alert as State['alerts'][number], ...s.alerts].slice(0, 30) }); return
      case 'clock': set({ running: m.running as boolean, speed: m.speed as number }); return
      case 'race_demo': set({ race: m.result }); return
      case 'db_row': {
        const table = m.table as string
        const row = m.row as Record<string, unknown>
        const key = `${table}:${PK[table]?.(row) ?? ''}`
        const patch: Partial<State> = {
          dbVersion: { ...s.dbVersion, [table]: (s.dbVersion[table] ?? 0) + 1 },
          flashes: { ...s.flashes, [key]: performance.now() },
        }
        if (table === 'inventory') {
          const b = s.bins[row.bin_id as string]
          if (b) patch.bins = { ...s.bins, [b.bin_id]: { ...b, qty: row.qty as number, product_id: row.product_id as number, reorder_level: row.reorder_level as number } }
        }
        set(patch)
        return
      }
    }
  },
}))

// Smooth motion between ticks: 0 right after a tick, 1 when the next one is due.
export function tickFraction(): number {
  const { lastTickAt, tickMs, speed, running } = useStore.getState()
  if (!running) return 1
  return Math.min(1, (performance.now() - lastTickAt) / (tickMs / speed))
}
