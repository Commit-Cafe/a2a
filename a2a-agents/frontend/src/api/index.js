/**
 * API client — thin wrapper around fetch with:
 * - AbortController support
 * - JSON & SSE response handling
 * - Centralized error handling
 * - Dev proxy via Vite (see vite.config.js)
 *
 * All API calls are sent to the same origin (Flask backend) via Vite proxy.
 */

const BASE = ''

class ApiError extends Error {
  constructor(message, { status, data } = {}) {
    super(message)
    this.name = 'ApiError'
    this.status = status
    this.data = data
  }
}

async function parseResponse(resp) {
  const contentType = resp.headers.get('content-type') || ''
  if (contentType.includes('application/json')) {
    return await resp.json()
  }
  if (contentType.includes('text/event-stream')) {
    return { _sse: resp }
  }
  return await resp.text()
}

export async function request(path, { method = 'GET', body, signal, headers = {} } = {}) {
  const url = `${BASE}${path}`
  const opts = {
    method,
    headers: {
      Accept: 'application/json',
      ...headers,
    },
    signal,
  }
  if (body !== undefined) {
    if (body instanceof FormData) {
      opts.body = body
    } else {
      opts.headers['Content-Type'] = 'application/json'
      opts.body = JSON.stringify(body)
    }
  }
  const resp = await fetch(url, opts)
  if (!resp.ok) {
    let data
    try { data = await resp.json() } catch { /* non-JSON */ }
    throw new ApiError(
      `HTTP ${resp.status}: ${data?.error || resp.statusText || 'Request failed'}`,
      { status: resp.status, data },
    )
  }
  return parseResponse(resp)
}

/* ── SSE helpers ────────────────────────────────────── */

/**
 * Parse a Server-Sent-Events body. The server emits one JSON object per line.
 * @param {ReadableStreamDefaultReader<Uint8Array>} reader
 * @param {(event: object) => void} onEvent — called for each parsed JSON line
 * @param {object} [opts]
 * @param {AbortSignal} [opts.signal]
 */
export async function readSse(reader, onEvent, { signal } = {}) {
  const decoder = new TextDecoder('utf-8')
  let buffer = ''
  try {
    while (true) {
      if (signal?.aborted) break
      const { value, done } = await reader.read()
      if (done) break
      buffer += decoder.decode(value, { stream: true })
      const lines = buffer.split('\n')
      buffer = lines.pop() || ''
      for (const line of lines) {
        const trimmed = line.trim()
        if (!trimmed) continue
        try {
          onEvent(JSON.parse(trimmed))
        } catch {
          // ignore non-JSON / SSE comment lines
        }
      }
    }
    // flush tail
    if (buffer.trim()) {
      try { onEvent(JSON.parse(buffer.trim())) } catch { /* ignore */ }
    }
  } catch (err) {
    if (err.name !== 'AbortError') throw err
  }
}

/* ── Specific endpoints ─────────────────────────────── */

export const api = {
  health: () => request('/health'),
  status: () => request('/api/status'),
  agentMeta: () => request('/api/agent-meta'),
  session: () => request('/api/session'),
  agents: () => request('/api/agents'),
  agentsHealth: () => request('/api/agents/health'),
  agentToggle: (agent_id, enabled) =>
    request('/api/agents/toggle', { method: 'POST', body: { agent_id, enabled } }),
  agentsStatus: () => request('/api/agents/status'),
  history: (params = {}) => {
    const qs = new URLSearchParams(params).toString()
    return request(`/api/history${qs ? `?${qs}` : ''}`)
  },

  /**
   * Stream chat response.
   * @returns {Promise<{ reader: ReadableStreamDefaultReader, resp: Response, ctrl: AbortController }>}
   */
  chatStream: (body) => {
    const ctrl = new AbortController()
    const promise = fetch(`${BASE}/api/chat`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', Accept: 'text/event-stream' },
      body: JSON.stringify(body),
      signal: ctrl.signal,
    }).then(async (resp) => {
      if (!resp.ok || !resp.body) {
        let data
        try { data = await resp.json() } catch { /* ignore */ }
        throw new ApiError(data?.error || `HTTP ${resp.status}`, { status: resp.status, data })
      }
      return { resp, reader: resp.body.getReader(), ctrl }
    })
    return { promise, ctrl }
  },

  delegate: (body) => {
    const ctrl = new AbortController()
    const promise = fetch(`${BASE}/api/delegate`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', Accept: 'text/event-stream' },
      body: JSON.stringify(body),
      signal: ctrl.signal,
    }).then(async (resp) => {
      if (!resp.ok || !resp.body) throw new ApiError(`HTTP ${resp.status}`, { status: resp.status })
      return { resp, reader: resp.body.getReader(), ctrl }
    })
    return { promise, ctrl }
  },

  collab: (body) => {
    const ctrl = new AbortController()
    const promise = fetch(`${BASE}/api/collab`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', Accept: 'text/event-stream' },
      body: JSON.stringify(body),
      signal: ctrl.signal,
    }).then(async (resp) => {
      if (!resp.ok || !resp.body) throw new ApiError(`HTTP ${resp.status}`, { status: resp.status })
      return { resp, reader: resp.body.getReader(), ctrl }
    })
    return { promise, ctrl }
  },

  collabUserMessage: (body) => request('/api/collab/user-message', { method: 'POST', body }),
  projectStart: (body) => request('/api/project/start', { method: 'POST', body }),
  projectUserMessage: (body) => request('/api/project/user-message', { method: 'POST', body }),
  projectStatus: (project_id) => request(`/api/project/status/${project_id}`),
  projectWorkspace: (session_id, filename) =>
    filename ? request(`/api/project/workspace/${session_id}/${filename}`)
             : request(`/api/project/workspace/${session_id}`),
  orchestrate: (body) => request('/api/orchestrate', { method: 'POST', body }),
  negotiate: (body) => request('/api/negotiate', { method: 'POST', body }),
  abort: (req_id) => request(`/api/abort/${req_id}`, { method: 'POST' }),
}

export { ApiError }
