import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

// The dev server proxies /api (REST) and /ws (WebSocket) to the FastAPI backend,
// so the browser talks to one origin and no URL is hard-coded in the app.
const API = process.env.VITE_API ?? 'http://127.0.0.1:8000'

export default defineConfig({
  plugins: [react()],
  server: {
    port: 5173,
    allowedHosts: ['.trycloudflare.com'], // demo sharing through a Cloudflare quick tunnel
    proxy: {
      '/api': API,
      '/ws': { target: API.replace('http', 'ws'), ws: true },
    },
  },
  test: { environment: 'node' },
} as never)
