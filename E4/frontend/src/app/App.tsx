// Engine: E4 · Owner: Pranav K Chougule · App shell: header, page routing (hash), one WebSocket.
import { useEffect, useState } from 'react'
import { connectLive } from '../lib/ws'
import { useStore, type Role } from '../store/useStore'
import { ClockControls, ScenarioPicker } from '../components/common/widgets'
import { Admin } from '../pages/Admin'
import { AlgorithmLab } from '../pages/AlgorithmLab'
import { Database } from '../pages/Database'
import { Inventory } from '../pages/Inventory'
import { Operations } from '../pages/Operations'
import { Orders } from '../pages/Orders'
import { Robots } from '../pages/Robots'

const PAGES: { id: string; label: string; roles: Role[] }[] = [
  { id: 'dashboard', label: 'Dashboard', roles: ['customer', 'ops', 'admin'] },
  { id: 'orders', label: 'Orders', roles: ['customer', 'ops', 'admin'] },
  { id: 'inventory', label: 'Inventory', roles: ['ops', 'admin'] },
  { id: 'robots', label: 'Robots', roles: ['ops', 'admin'] },
  { id: 'lab', label: 'Algorithm Lab', roles: ['ops', 'admin'] },
  { id: 'database', label: 'Database', roles: ['ops', 'admin'] },
  { id: 'admin', label: 'Admin', roles: ['admin'] },
]

function useHashPage(): [string, (p: string) => void] {
  const read = () => location.hash.replace('#/', '') || 'dashboard'
  const [page, setPage] = useState(read)
  useEffect(() => { const on = () => setPage(read()); addEventListener('hashchange', on); return () => removeEventListener('hashchange', on) }, [])
  return [page, (p) => { location.hash = `#/${p}` }]
}

export function App() {
  const [page, go] = useHashPage()
  const { apply, setConnected } = useStore.getState()
  const connected = useStore((s) => s.connected)
  const robots = useStore((s) => s.robots)
  const role = useStore((s) => s.role)
  const setRole = useStore((s) => s.setRole)
  useEffect(() => connectLive(apply, setConnected), [apply, setConnected])
  const visible = PAGES.filter((p) => p.roles.includes(role))
  const current = visible.some((p) => p.id === page) ? page : visible[0].id
  const online = Object.values(robots).filter((r) => r.online).length
  return (
    <div className="shell">
      <header className="topbar">
        <div className="brand"><span className="logo">W</span><div><b>Smart Warehouse</b><small>Team 02 · KLE Tech</small></div></div>
        <nav className="nav">{visible.map((p) => <a key={p.id} href={`#/${p.id}`} className={current === p.id ? 'on' : ''}>{p.label}</a>)}</nav>
        <span className="grow" />
        <span className={`status ${connected ? '' : 'down'}`} title="Live link to the server (WebSocket) and robots (TCP)">
          <i />{connected ? `Live · ${online}/${Object.keys(robots).length} robots online` : 'Reconnecting…'}</span>
        {role !== 'customer' && <ClockControls />}
        {role !== 'customer' && <ScenarioPicker />}
        <select className="btn" value={role} title="View as (demo role switch, not a login)" onChange={(e) => setRole(e.target.value as Role)}>
          <option value="customer">Customer</option><option value="ops">Operator</option><option value="admin">Admin</option>
        </select>
      </header>
      {current === 'dashboard' && <Operations />}
      {current === 'orders' && <Orders onWatch={() => go('dashboard')} />}
      {current === 'inventory' && <Inventory />}
      {current === 'robots' && <Robots />}
      {current === 'lab' && <AlgorithmLab />}
      {current === 'database' && <Database />}
      {current === 'admin' && <Admin />}
    </div>
  )
}
