// Engine: E4 (view of E3) · Inventory: Product → Location → Stock, and receiving stock at INBOX.
// Stock is never edited by hand: a pick lowers it, a restock raises it only when a robot has carried
// the units from INBOX to the shelf (E1 putaway trip, then an E3 transaction).
import { useState } from 'react'
import { ApiError, api } from '../lib/api'
import { binLabel } from '../lib/constants'
import { LiveView } from '../components/common/LiveView'

export function Inventory() {
  const [bin, setBin] = useState('')
  const [product, setProduct] = useState('')
  const [qty, setQty] = useState(10)
  const [msg, setMsg] = useState<{ ok: boolean; text: string } | null>(null)
  const [onlyLow, setOnlyLow] = useState(false)
  const receive = async () => {
    try {
      const r = await api.post<{ product: string; qty: number }>('/inventory/restock', { bin_id: bin, qty })
      setMsg({ ok: true, text: `${r.qty} × ${r.product} received at INBOX. A robot will carry them to ${binLabel(bin)}.` })
    } catch (e) { setMsg({ ok: false, text: (e as ApiError).message }) }
  }
  return (
    <div className="page scroll-page">
      <div className="page-head"><div><h1 className="page-title">Inventory</h1>
        <p className="page-sub">Every product, where it is (rack · shelf · slot) and how many are left. Updates live as robots pick and put stock away.</p></div></div>
      <div className="grid-2" style={{ gridTemplateColumns: '1.6fr 1fr', alignItems: 'start' }}>
        <div className="panel card">
          <div className="row" style={{ marginBottom: 10 }}><h3 style={{ flex: 1 }}>Stock by location</h3>
            <label className="row hint"><input type="checkbox" checked={onlyLow} onChange={(e) => setOnlyLow(e.target.checked)} /> Only low or empty</label></div>
          <LiveView name="stock" maxHeight="64vh" filter={onlyLow ? (r) => r.status !== 'OK' : undefined}
                    onRow={(r) => { setBin(String(r.bin_id)); setProduct(String(r.product)) }} />
        </div>
        <div style={{ display: 'flex', flexDirection: 'column', gap: 16 }}>
          <div className="panel card form">
            <h3>Receive stock at INBOX</h3>
            <p className="hint" style={{ margin: 0 }}>Pick a location in the table. A robot collects the units at INBOX and puts them on the shelf; the stock rises when it arrives.</p>
            <label>Location<input value={bin ? `${binLabel(bin)}${product ? ` · ${product}` : ''}` : ''} placeholder="Click a row in the table" readOnly /></label>
            <label>Units<input type="number" min={1} max={500} value={qty} onChange={(e) => setQty(Number(e.target.value))} /></label>
            <button className="primary" disabled={!bin || qty < 1} onClick={receive}>Receive and put away</button>
            {msg && <p className={msg.ok ? 'hint' : 'err'} style={msg.ok ? { color: 'var(--ok)' } : undefined}>{msg.text}</p>}
          </div>
          <div className="panel card"><h3 style={{ marginBottom: 10 }}>Products</h3><LiveView name="products" maxHeight="30vh" /></div>
          <div className="panel card"><h3 style={{ marginBottom: 10 }}>Low-stock alerts</h3><LiveView name="alerts" maxHeight="22vh" /></div>
        </div>
      </div>
    </div>
  )
}
