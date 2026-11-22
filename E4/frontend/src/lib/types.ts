// Engine: E4 · Owner: Pranav K Chougule · Types mirrored from the backend's Pydantic/dataclass models.

export type Cell = [number, number]
export type RobotState = 'IDLE' | 'ASSIGNED' | 'MOVING' | 'PICKING' | 'CHARGING' | 'OFFLINE' | 'WAITING'
export type EngineId = 'E1' | 'E2' | 'E3' | 'E4'

export interface PlanResult {
  robot_id: string
  strategy: string
  cost: number
  expanded: number
  compute_ms: number
  waits: number
  wait_reasons: { t: number; cell: Cell | null; held_by: string | null }[]
  unreachable: string | null
  blocked_by: string | null
  path: [number, number, number][] | null
}

export interface Robot {
  id: string
  cell: Cell
  battery: number
  state: RobotState
  online: boolean
  paused: boolean
  task_id: number | null
  mission: string
  goal: Cell | null
  home: Cell
  heartbeat_age: number | null
  urgent: boolean
  last_plan: PlanResult | null
  wait_reason: string | null
  waiting_for: string | null
  dock_id: string | null
  picks: number
  pick_progress: number
  path: [number, number, number][] // [t, row, col]
}

export interface Rack {
  id: string
  zone: string
  row: number
  c0: number
  length: number
  face: 'N' | 'S'
  access_row: number
}

export interface GridInfo {
  name: string
  rows: number
  cols: number
  cells: number[][]
  racks: Rack[]
  areas: Record<string, Cell[]> // INBOX, OUTBOX, CHARGING STATION
  docks: Cell[]
  pack: Cell[]
  receiving: Cell[]
  free_cells: number
}

export interface Bin {
  bin_id: string
  rack_id: string
  level: number
  slot: number
  product_id: number | null
  product: string | null
  qty: number | null
  reorder_level: number | null
}

export interface QueueEntry {
  index: number
  task_id: number
  key: [number, number, number]
  order_id: number
  urgency: 'same_day' | 'routine'
  product: string
  bin_id: string
  zone: string
  waiting_s: number
  deferred: boolean
}

export interface Candidate {
  robot_id: string
  distance: number
  battery: number
  cost: number | null
  eligible: boolean
  reason: string
}

export interface Decision {
  t: number
  task_id: number
  order_id: number
  urgency: string
  key: [number, number, number]
  bin_id: string
  target: Cell
  chosen: string
  candidates: Candidate[]
}

export interface OrderView {
  order_id: number
  customer_id: number
  urgency: 'same_day' | 'routine'
  status: string
  deadline: string
  timeline: { t: number; status: string; at: number }[]
  tasks: { task_id: number; product: string; qty: number; bin_id: string; zone: string; status: string; robot_id: string | null }[]
}

export interface Docks {
  count: number
  total: number
  holders: Record<string, string>
  waiting: string[]
  cells: Record<string, Cell>
}

export interface Metrics {
  avg_time_to_assign_s: number | null
  avg_pick_s: number | null
  orders_per_minute: number
  shipped: number
  utilisation: Record<string, number>
  fleet_utilisation: number
  orders_in: number
  idle_signals: number
  dispatcher_wakeups: number
  requeued: number
  rejected: number
}

export interface Conflict {
  kind: 'VERTEX' | 'EDGE'
  t: number
  robots: [string, string]
  cells: Cell[]
}

export interface Deadlock {
  t: number
  cycle: string[]
  victim: string
  task_started: Record<string, number | null>
  rule: string
}

export interface E2Info {
  strategy: string
  stats: { plans: number; replans: number; wait_steps: number; deadlocks: number; expanded: number; compute_ms: number }
  collisions: number
  vertex_conflicts: number
  edge_conflicts: number
  recent_conflicts: Conflict[]
  deadlocks: Deadlock[]
}

export interface LogEvent {
  type: 'event'
  t: number
  engine: EngineId
  kind: string
  message: string
  data: Record<string, unknown>
  at: number
}

export interface TxnStep {
  robot: string
  task_id: number
  bin_id: string
  product: string
  qty: number
  step: string
  sql: string
  at: number
}

export interface Snapshot {
  t: number
  running: boolean
  speed: number
  tick_ms: number
  grid: GridInfo
  robots: Robot[]
  e1: { queue: QueueEntry[]; docks: Docks; metrics: Metrics; last_decision: Decision | null; orders: OrderView[] }
  e2: E2Info
  reservations: [number, number, number, string][]
  events: LogEvent[]
  scenario: { name: string; title: string; description: string; shows: string } | null
  settings: { robot_mode: string; tcp_port: number; layout: string; aging_scale: number; low_battery: number; pick_ticks: number }
}

export type ServerMessage = { type: string; t?: number; [k: string]: unknown }
