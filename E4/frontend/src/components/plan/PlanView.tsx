// Engine: E4 (view of E2's grid) · Owner: Pranav K Chougule · Implements: FR28, NFR19
// Design decision: Canvas + SVG overlay. The canvas draws what changes rarely (floor,
// racks, docks) plus the reservation heatmap; the SVG draws what you click (robots,
// paths, rack hit areas). Robots glide between ticks with a CSS transition.
import { useEffect, useMemo, useRef } from 'react'
import { STATE_COLORS, binClass, tint } from '../../lib/constants'
import { useStore } from '../../store/useStore'

interface Props {
  selRack?: string | null
  selRobot?: string | null
  onRack?: (id: string) => void
  onRobot?: (id: string) => void
  heatmap?: boolean
  viewTick?: number | null
  zone?: string | null
  compact?: boolean
}

export function PlanView({ selRack, selRobot, onRack, onRobot, heatmap, viewTick, zone, compact }: Props) {
  const grid = useStore((s) => s.grid)
  const robots = useStore((s) => s.robots)
  const bins = useStore((s) => s.bins)
  const reservations = useStore((s) => s.reservations)
  const history = useStore((s) => s.history)
  const t = useStore((s) => s.t)
  const tickMs = useStore((s) => s.tickMs / s.speed)
  const canvas = useRef<HTMLCanvasElement>(null)

  const rackLow = useMemo(() => {
    const out: Record<string, boolean[]> = {}
    for (const b of Object.values(bins)) {
      out[b.rack_id] ??= []
      if (binClass(b) === 'low') out[b.rack_id][b.slot - 1] = true
    }
    return out
  }, [bins])

  useEffect(() => {
    const cv = canvas.current
    if (!cv || !grid) return
    const dpr = devicePixelRatio || 1
    const W = cv.clientWidth, H = cv.clientHeight
    cv.width = W * dpr
    cv.height = H * dpr
    const ctx = cv.getContext('2d')!
    ctx.setTransform((W * dpr) / grid.cols, 0, 0, (H * dpr) / grid.rows, 0, 0) // draw in cell units
    ctx.fillStyle = '#f1f5f9'
    ctx.fillRect(0, 0, grid.cols, grid.rows)
    const fill = (r: number, c: number, color: string, inset = 0.04) => { ctx.fillStyle = color; ctx.fillRect(c + inset, r + inset, 1 - 2 * inset, 1 - 2 * inset) }
    grid.cells.forEach((row, r) => row.forEach((v, c) => {
      if (v === 2) fill(r, c, 'rgba(245,158,11,.45)') // CHARGING STATION
      if (v === 3) fill(r, c, 'rgba(22,163,74,.3)') // OUTBOX
      if (v === 4) fill(r, c, 'rgba(37,99,235,.25)') // INBOX
    }))
    if (heatmap && viewTick == null) {
      for (const [k, who] of reservations) {
        const [r, c, tt] = k.split(',').map(Number)
        if (tt < 0 || tt < t || tt > t + 12) continue
        ctx.fillStyle = `${tint(who)}${Math.round((0.55 - (tt - t) * 0.035) * 255).toString(16).padStart(2, '0')}`
        ctx.fillRect(c + 0.1, r + 0.1, 0.8, 0.8)
      }
    }
    for (const rack of grid.racks) {
      ctx.globalAlpha = zone && rack.zone !== zone ? 0.25 : 1
      for (let s = 0; s < rack.length; s++) {
        fill(rack.row, rack.c0 + s, '#94a3b8', 0.03)
        ctx.fillStyle = rackLow[rack.id]?.[s] ? '#f59e0b' : '#c8a27a'
        ctx.fillRect(rack.c0 + s + 0.15, rack.row + (rack.face === 'N' ? 0.06 : 0.82), 0.7, 0.12)
      }
      ctx.globalAlpha = 1
    }
    ctx.strokeStyle = 'rgba(15,23,42,.06)'
    ctx.lineWidth = 0.03
    for (let r = 0; r <= grid.rows; r++) { ctx.beginPath(); ctx.moveTo(0, r); ctx.lineTo(grid.cols, r); ctx.stroke() }
    for (let c = 0; c <= grid.cols; c++) { ctx.beginPath(); ctx.moveTo(c, 0); ctx.lineTo(c, grid.rows); ctx.stroke() }
  }, [grid, rackLow, heatmap, reservations, t, viewTick, zone])

  if (!grid) return null
  const frame = viewTick != null ? history.find((h) => h.t === viewTick) : null
  const list = Object.values(robots).map((r) => frame?.robots[r.id] ? { ...r, cell: frame.robots[r.id].cell, state: frame.robots[r.id].state } : r)

  return (
    <div style={{ position: 'relative', aspectRatio: `${grid.cols} / ${grid.rows}`, maxWidth: '100%', maxHeight: '100%', margin: 'auto' }}>
      <canvas ref={canvas} style={{ position: 'absolute', inset: 0, width: '100%', height: '100%', borderRadius: 10 }} />
      <svg viewBox={`0 0 ${grid.cols} ${grid.rows}`} preserveAspectRatio="none" style={{ position: 'absolute', inset: 0, width: '100%', height: '100%' }}>
        {grid.racks.map((rk) => (
          <g key={rk.id} onClick={() => onRack?.(rk.id)} style={{ cursor: onRack ? 'pointer' : undefined }} opacity={zone && rk.zone !== zone ? 0.3 : 1}>
            <rect x={rk.c0 + 0.03} y={rk.row + 0.03} width={rk.length - 0.06} height={0.94} fill="transparent"
                  stroke={selRack === rk.id ? 'var(--accent)' : 'rgba(255,255,255,.18)'} strokeWidth={selRack === rk.id ? 0.12 : 0.04} rx={0.12} />
            {!compact && grid.cols <= 30 && <text x={rk.c0 + rk.length / 2} y={rk.row + 0.62} fontSize={0.42} textAnchor="middle" fill="#334155" fontWeight={600}>{rk.id}</text>}
          </g>
        ))}
        {viewTick == null && list.map((r) => r.path.length > 1 && (
          <polyline key={`p${r.id}`} points={[[r.path[0][0], ...r.cell], ...r.path.filter(([tt]) => tt > t)].map(([, a, b]) => `${b + 0.5},${a + 0.5}`).join(' ')}
                    fill="none" stroke={tint(r.id)} strokeWidth={selRobot === r.id ? 0.16 : 0.09} strokeDasharray="0.3 0.2"
                    opacity={selRobot && selRobot !== r.id ? 0.25 : 0.9} strokeLinejoin="round" />
        ))}
        {list.map((r) => (
          <g key={r.id} onClick={() => onRobot?.(r.id)} style={{ cursor: onRobot ? 'pointer' : undefined, transform: `translate(${r.cell[1] + 0.5}px, ${r.cell[0] + 0.5}px)`,
            transition: viewTick == null ? `transform ${tickMs}ms linear` : undefined }}>
            {selRobot === r.id && <circle r={0.62} fill="none" stroke="var(--accent)" strokeWidth={0.08} />}
            <circle r={0.42} fill={STATE_COLORS[r.paused ? 'WAITING' : r.state]} stroke={tint(r.id)} strokeWidth={0.1} />
            <text y={0.15} fontSize={0.38} textAnchor="middle" fill="#ffffff" fontWeight={800}>{r.id}</text>
          </g>
        ))}
      </svg>
    </div>
  )
}
