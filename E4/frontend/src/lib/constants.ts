import type { Bin, EngineId, RobotState } from './types'

export const ENGINES: { id: EngineId; name: string; owner: string; color: string; subject: string }[] = [
  { id: 'E1', name: 'Dispatch', owner: 'Chinmay B Sabarad', color: '#2563eb', subject: 'OS' },
  { id: 'E2', name: 'Path planning', owner: 'Amogh Samji', color: '#7c3aed', subject: 'DAA' },
  { id: 'E3', name: 'Inventory DB', owner: 'Subhash Reddy', color: '#d97706', subject: 'DBMS' },
  { id: 'E4', name: 'Dashboard & comms', owner: 'Pranav K Chougule', color: '#059669', subject: 'WT / CN' },
]
export const engineColor = (id: EngineId) => ENGINES.find((e) => e.id === id)!.color

export const STATE_COLORS: Record<RobotState, string> = {
  IDLE: '#94a3b8', ASSIGNED: '#3b82f6', MOVING: '#3b82f6', PICKING: '#f59e0b',
  CHARGING: '#22c55e', OFFLINE: '#ef4444', WAITING: '#a855f7',
}
export const ROBOT_TINTS = ['#0ea5e9', '#ec4899', '#eab308', '#22c55e', '#8b5cf6', '#f97316', '#14b8a6', '#ef4444']
export const tint = (id: string) => ROBOT_TINTS[(Number(id.slice(1)) - 1) % ROBOT_TINTS.length]

export type BinClass = 'ok' | 'low' | 'empty'
export function binClass(b?: Bin): BinClass {
  if (!b || !b.product_id || !b.qty) return 'empty'
  return b.qty < (b.reorder_level ?? 0) ? 'low' : 'ok'
}

export const MISSION_LABEL: Record<string, string> = {
  idle: 'Idle', to_bin: 'Going to pick', picking: 'Picking', to_pack: 'Delivering to OUTBOX', to_home: 'Returning to parking',
  to_dock: 'Going to charge', charging: 'Charging', dock_queue: 'Waiting for a charger', yield: 'Stepping aside (deadlock)',
  demo: 'Demo move', offline: 'Offline', to_inbox: 'Collecting stock at INBOX', putaway: 'Putting stock away',
}

/** The three places every visitor must find instantly, with one colour each (used in 3D, 2D and legend). */
export const AREA_COLORS: Record<string, string> = { INBOX: '#2563eb', OUTBOX: '#16a34a', 'CHARGING STATION': '#f59e0b' }

/** "R03-L2-S07" -> "R03" (bin ids are rack-shelf-slot). */
export const rackOf = (binId: string) => binId.split('-L')[0]
/** "R03-L2-S07" -> "R03 · Shelf 2 · Slot 07": how a person reads a location. */
export function binLabel(binId: string): string {
  const m = /^(.+)-L(\d+)-S(\d+)$/.exec(binId)
  return m ? `${m[1]} · Shelf ${m[2]} · Slot ${m[3]}` : binId
}
