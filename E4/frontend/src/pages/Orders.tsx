// Engine: E4 · Owner: Pranav K Chougule · Implements: FR27, UC19, UC20
// The main user flow: 1 Receive order → 2 Review the item list → 3 Confirm → 4 the system does the rest → 5 Completed.
// Nothing after "Confirm" is manual: stock check, locations, tasks, robot, route, pick, inventory, OUTBOX.
import { useEffect, useMemo, useState } from 'react'
import { ApiError, api } from '../lib/api'
import { binLabel } from '../lib/constants'
import { useStore } from '../store/useStore'
import { OrderWorkflow, WORKFLOW, WorkflowBar, orderStep } from '../components/common/OrderWorkflow'

interface Product { product_id: number; name: string; stock: number; reorder: number }
interface StockRow { product: string; location: string; quantity: number; bin_id: string }
interface Line { product_id: number; qty: number }

export function Orders({ onWatch }: { onWatch: () => void }) {
  const version = useStore((s) => s.dbVersion.inventory ?? 0)
  const orders = useStore((s) => s.orders)
  const robots = useStore((s) => s.robots)
  const setFocusRobot = useStore((s) => s.setFocusRobot)
  const [products, setProducts] = useState<Product[]>([])
  const [stock, setStock] = useState<StockRow[]>([])
  const [lines, setLines] = useState<Line[]>([])
  const [pick, setPick] = useState(0)
  const [urgency, setUrgency] = useState<'same_day' | 'routine'>('routine')
  const [customer, setCustomer] = useState(1)
  const [msg, setMsg] = useState<{ ok: boolean; text: string } | null>(null)
  const [lastId, setLastId] = useState<number | null>(null)
  const [open, setOpen] = useState<number | null>(null)
  useEffect(() => {
    api.get<Product[]>('/products').then(setProducts).catch(() => setProducts([]))
    api.get<StockRow[]>('/views/stock').then(setStock).catch(() => setStock([]))
  }, [version])

  const best = useMemo(() => { // product name -> the location with the most units (where E3 will pick from)
    const m: Record<string, StockRow> = {}
    for (const s of stock) if (!m[s.product] || s.quantity > m[s.product].quantity) m[s.product] = s
    return m
  }, [stock])
  const productOf = (id: number) => products.find((p) => p.product_id === id)
  const lineOk = (l: Line) => { const p = productOf(l.product_id); return !!p && l.qty >= 1 && l.qty <= (best[p.name]?.quantity ?? 0) }
  const valid = lines.length > 0 && lines.every(lineOk)

  const receiveSample = () => { // simulates an incoming item list (e.g. from a customer's system)
    const avail = products.filter((p) => (best[p.name]?.quantity ?? 0) >= 2)
    const n = 1 + Math.floor(Math.random() * 3)
    const chosen = [...avail].sort(() => Math.random() - 0.5).slice(0, n)
    setLines(chosen.map((p) => ({ product_id: p.product_id, qty: 1 + Math.floor(Math.random() * 2) })))
    setUrgency(Math.random() < 0.4 ? 'same_day' : 'routine')
    setCustomer(1 + Math.floor(Math.random() * 3))
    setMsg(null)
  }
  const add = () => {
    if (!pick) return
    setLines((ls) => ls.some((l) => l.product_id === pick) ? ls.map((l) => (l.product_id === pick ? { ...l, qty: l.qty + 1 } : l)) : [...ls, { product_id: pick, qty: 1 }])
    setPick(0)
  }
  const confirm = async () => {
    try {
      const out = await api.post<{ order_id: number }>('/orders', { customer_id: customer, urgency, items: lines })
      setLastId(out.order_id)
      setOpen(out.order_id)
      setLines([])
      setMsg({ ok: true, text: `Order #${out.order_id} confirmed. The system is now handling it automatically.` })
    } catch (e) {
      const err = e as ApiError
      setMsg({ ok: false, text: err.status === 409 ? `Not enough stock: ${err.message}` : err.message })
    }
  }
  const watch = (rid: string) => { setFocusRobot(rid); onWatch() }

  const list = Object.values(orders).sort((a, b) => b.order_id - a.order_id)
  const last = lastId ? orders[lastId] : undefined
  const stage = !lines.length && !last ? 1 : lines.length && !valid ? 2 : lines.length ? 3 : last?.status === 'SHIPPED' ? 5 : 4
  return (
    <div className="page scroll-page">
      <div className="page-head"><div><h1 className="page-title">Orders</h1>
        <p className="page-sub">Confirm an item list and the warehouse does the rest: it checks stock, finds each product, creates picking tasks, assigns a robot, plans its route, picks, updates inventory and delivers to OUTBOX.</p></div></div>
      <div className="steps-h">
        {['Receive order', 'Review item list', 'Confirm', 'Automatic processing', 'Completed'].map((s, i) => (
          <div key={s} className={i + 1 === stage ? 'on' : i + 1 < stage ? 'done' : ''}><b>{i + 1 < stage ? '✓' : i + 1}</b>{s}</div>
        ))}
      </div>
      <div className="grid-2" style={{ gridTemplateColumns: '1fr 1.1fr', alignItems: 'start' }}>
        <div className="panel card form">
          <div className="row"><h3 style={{ flex: 1 }}>New order</h3><button className="btn" onClick={receiveSample}>Receive a sample order</button></div>
          <div className="row" style={{ alignItems: 'flex-end' }}>
            <label style={{ flex: 1 }}>Customer<select value={customer} onChange={(e) => setCustomer(Number(e.target.value))}>
              <option value={1}>Kiran Stores, Hubballi</option><option value={2}>Campus Books, Dharwad</option><option value={3}>Hubli Mart, Hubballi</option></select></label>
            <div className="seg" title="Same-day orders are served first; routine orders gain priority while they wait">
              <button className={urgency === 'same_day' ? 'on' : ''} onClick={() => setUrgency('same_day')}>Same-day</button>
              <button className={urgency === 'routine' ? 'on' : ''} onClick={() => setUrgency('routine')}>Routine</button></div>
          </div>
          <div className="row" style={{ alignItems: 'flex-end' }}>
            <label style={{ flex: 1 }}>Add a product<select value={pick} onChange={(e) => setPick(Number(e.target.value))}>
              <option value={0}>Choose…</option>
              {products.map((p) => <option key={p.product_id} value={p.product_id} disabled={p.stock === 0}>{p.name} ({p.stock} in stock)</option>)}</select></label>
            <button className="btn" disabled={!pick} onClick={add}>Add</button>
          </div>
          <table className="items">
            <thead><tr><th>Item</th><th style={{ width: 80 }}>Qty</th><th>Location found</th><th /></tr></thead>
            <tbody>
              {!lines.length && <tr><td colSpan={4} className="hint">No items yet. Receive a sample order or add products.</td></tr>}
              {lines.map((l, i) => {
                const p = productOf(l.product_id), loc = p ? best[p.name] : undefined, ok = lineOk(l)
                return (
                  <tr key={l.product_id}>
                    <td><b>{p?.name}</b></td>
                    <td><input type="number" min={1} max={50} value={l.qty} style={{ width: 64 }} onChange={(e) => setLines(lines.map((x, j) => (j === i ? { ...x, qty: Number(e.target.value) } : x)))} /></td>
                    <td>{loc ? <>{binLabel(loc.bin_id)} <span className={`badge ${ok ? 'ok' : 'out'}`}>{ok ? `${loc.quantity} available` : `only ${loc.quantity}`}</span></> : <span className="badge out">out of stock</span>}</td>
                    <td><button className="close" onClick={() => setLines(lines.filter((_, j) => j !== i))} title="Remove">×</button></td>
                  </tr>
                )
              })}
            </tbody>
          </table>
          <button className="primary" disabled={!valid} onClick={confirm}>Confirm order</button>
          {msg && <p className={msg.ok ? 'hint' : 'err'} style={msg.ok ? { color: 'var(--ok)' } : undefined}>{msg.text}</p>}
        </div>
        <div className="panel card">
          <h3 style={{ marginBottom: 12 }}>Orders</h3>
          {!list.length && <p className="hint">No orders yet.</p>}
          {list.slice(0, 25).map((o) => {
            const at = orderStep(o, robots)
            const rid = o.tasks.find((x) => x.robot_id)?.robot_id
            return (
              <div key={o.order_id} className="ordercard" style={open === o.order_id ? { borderColor: 'var(--accent)' } : undefined}>
                <div className="top" style={{ cursor: 'pointer' }} onClick={() => setOpen(open === o.order_id ? null : o.order_id)}>
                  <b>#{o.order_id}</b><span className={`pill ${o.urgency}`}>{o.urgency === 'same_day' ? 'Same-day' : 'Routine'}</span>
                  <small style={{ flex: 1 }}>{o.tasks.map((x) => `${x.product} ×${x.qty}`).join(', ')}</small>
                  {o.status === 'SHIPPED' ? <span className="badge ok">Completed</span> : o.status === 'CANCELLED' ? <span className="badge">Cancelled</span>
                    : <small style={{ color: 'var(--text)' }}>{WORKFLOW[Math.min(10, Math.max(0, at))].label}</small>}
                </div>
                {o.status !== 'CANCELLED' && <WorkflowBar order={o} robots={robots} />}
                {open === o.order_id && (
                  <div style={{ marginTop: 12 }}>
                    <OrderWorkflow order={o} robots={robots} />
                    <div className="row">
                      {rid && o.status !== 'SHIPPED' && <button className="btn on" onClick={() => watch(rid)}>Watch {rid} on the dashboard</button>}
                      {o.status === 'QUEUED' && <button className="btn danger" onClick={() => api.del(`/orders/${o.order_id}`)}>Cancel order</button>}
                    </div>
                  </div>
                )}
              </div>
            )
          })}
        </div>
      </div>
    </div>
  )
}
