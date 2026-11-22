// Vitest: the client-side logic that turns WebSocket messages into screen state (FR29, NFR16).
import { describe, expect, it } from 'vitest'
import { binClass } from '../lib/constants'
import type { Bin } from '../lib/types'
import { useStore } from './useStore'

const bin = (qty: number | null, reorder = 5, product: number | null = 1): Bin =>
  ({ bin_id: 'A-01-L1-S1', rack_id: 'A-01', level: 1, slot: 1, product_id: product, product: 'x', qty, reorder_level: reorder })

describe('binClass (tote colour in the 3D view)', () => {
  it('marks stocked, below-reorder and empty bins', () => {
    expect(binClass(bin(10))).toBe('ok')
    expect(binClass(bin(3))).toBe('low')
    expect(binClass(bin(0))).toBe('empty')
    expect(binClass(bin(null, 5, null))).toBe('empty')
  })
})

describe('store reducer', () => {
  it('applies reservation diffs from a tick and drops past bookings', () => {
    const { apply } = useStore.getState()
    useStore.setState({ reservations: new Map([['1,1,3', 'R1'], ['2,2,9', 'R2'], ['5,5,-1', 'R3']]), robots: {} })
    apply({ type: 'tick', t: 8, robots: [], e2: null, docks: null, running: true, speed: 1,
      reservations: { added: [[4, 4, 10, 'R1']], removed: [[2, 2, 9]] } })
    const keys = [...useStore.getState().reservations.keys()]
    expect(keys).toContain('4,4,10')
    expect(keys).toContain('5,5,-1') // parked robots stay
    expect(keys).not.toContain('2,2,9')
    expect(keys).not.toContain('1,1,3') // older than t - 1
  })

  it('keeps the newest event first and lights the engine spotlight', () => {
    const { apply } = useStore.getState()
    useStore.setState({ events: [], spotlight: {} })
    apply({ type: 'event', t: 3, engine: 'E2', kind: 'route', message: 'R2 → (5, 12)', data: {}, at: 1 })
    apply({ type: 'event', t: 4, engine: 'E3', kind: 'commit', message: 'COMMIT', data: {}, at: 2 })
    expect(useStore.getState().events[0].engine).toBe('E3')
    expect(useStore.getState().spotlight.E2?.message).toBe('R2 → (5, 12)')
  })
})
