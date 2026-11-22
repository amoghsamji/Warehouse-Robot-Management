// Engine: E4 · Owner: Pranav K Chougule · REST client. Commands go over REST; state comes back over the WebSocket.

export class ApiError extends Error {
  status: number
  field?: string
  constructor(status: number, message: string, field?: string) {
    super(message)
    this.status = status
    this.field = field
  }
}

async function call<T>(method: string, path: string, body?: unknown): Promise<T> {
  const res = await fetch(`/api${path}`, {
    method,
    headers: body === undefined ? undefined : { 'Content-Type': 'application/json' },
    body: body === undefined ? undefined : JSON.stringify(body),
  })
  const text = await res.text()
  const data = text ? JSON.parse(text) : null
  if (!res.ok) {
    const d = data?.detail
    if (Array.isArray(d)) throw new ApiError(res.status, d.map((e: { msg: string }) => e.msg).join('; '), String(d[0]?.loc?.at(-1)))
    throw new ApiError(res.status, d?.message ?? res.statusText, d?.field)
  }
  return data as T
}

export const api = {
  get: <T,>(path: string) => call<T>('GET', path),
  post: <T,>(path: string, body?: unknown) => call<T>('POST', path, body ?? {}),
  put: <T,>(path: string, body: unknown) => call<T>('PUT', path, body),
  del: <T,>(path: string) => call<T>('DELETE', path),
}
