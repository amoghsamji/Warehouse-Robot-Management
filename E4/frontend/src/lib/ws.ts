// Engine: E4 · Owner: Pranav K Chougule · Implements: FR29, NFR16
// One WebSocket per browser tab, shared by every component through the store.
// The server sends a snapshot on connect, then batches of changes. On a drop we
// reconnect and get a fresh snapshot, so the UI never needs a refresh button.

import type { ServerMessage } from './types'

type Handler = (msg: ServerMessage) => void

export function connectLive(onMessage: Handler, onStatus: (up: boolean) => void): () => void {
  let ws: WebSocket | null = null
  let stopped = false
  let retry = 500

  const open = () => {
    const proto = location.protocol === 'https:' ? 'wss' : 'ws'
    ws = new WebSocket(`${proto}://${location.host}/ws`)
    ws.onopen = () => {
      retry = 500
      onStatus(true)
    }
    ws.onmessage = (e) => {
      const msg = JSON.parse(e.data) as ServerMessage
      if (msg.type === 'batch') (msg.messages as ServerMessage[]).forEach(onMessage)
      else onMessage(msg)
    }
    ws.onclose = () => {
      onStatus(false)
      if (!stopped) setTimeout(open, (retry = Math.min(retry * 2, 4000)))
    }
  }
  open()
  return () => {
    stopped = true
    ws?.close()
  }
}
