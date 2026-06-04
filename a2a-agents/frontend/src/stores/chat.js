/**
 * Chat store — single source of truth for ALL chat messages across all
 * pages (single agent / collab / project / orchestrate).
 *
 * Messages are stored per-page in a Map<pageId, Message[]>. A Message has:
 *   { id, role, agent, kind, text, html, status, ts, meta }
 *
 *   role:   'user' | 'agent' | 'system' | 'error'
 *   agent:  agent_id (for role === 'agent') or 'user' / 'system' / 'error'
 *   kind:   'text' | 'markdown' | 'thinking' | 'arrow' | 'meta'
 *   text:   raw text
 *   status: 'streaming' | 'done' | 'aborted' | 'error'
 *
 * Streaming uses appendStream / patchLast / finalizeStream to mutate the
 * last message in place — avoids re-rendering the whole list per chunk.
 */
import { defineStore } from 'pinia'
import { ref, reactive, computed } from 'vue'
import { api, readSse, ApiError } from '../api'
import { renderMarkdown, nowHHMM, randomId } from '../utils/markdown'
import { useSessionStore } from './session'
import { useToastStore } from './toast'

const MAX_MESSAGES = 2000  // hard cap to avoid memory bloat in long sessions

function cap(list) {
  if (list.length <= MAX_MESSAGES) return list
  return list.slice(list.length - MAX_MESSAGES)
}

export const useChatStore = defineStore('chat', {
  state: () => ({
    pages: reactive({}),   // pageId -> Message[]
    sending: reactive({}), // pageId -> boolean
    streaming: reactive({}), // pageId -> last streaming message id
  }),

  getters: {
    list: (s) => (pageId) => s.pages[pageId] || [],
    isSending: (s) => (pageId) => !!s.sending[pageId],
  },

  actions: {
    /* ── message primitives ─────────────────────── */
    add(pageId, msg) {
      if (!this.pages[pageId]) this.pages[pageId] = []
      const m = {
        id: randomId(10),
        ts: Date.now(),
        time: nowHHMM(),
        status: 'done',
        kind: 'markdown',
        role: 'agent',
        ...msg,
      }
      this.pages[pageId].push(m)
      this.pages[pageId] = cap(this.pages[pageId])
      return m
    },

    patchLast(pageId, predicate, patch) {
      const list = this.pages[pageId]
      if (!list) return null
      for (let i = list.length - 1; i >= 0; i--) {
        if (predicate(list[i])) {
          Object.assign(list[i], patch)
          return list[i]
        }
      }
      return null
    },

    appendStreamText(pageId, delta) {
      const list = this.pages[pageId]
      if (!list || list.length === 0) return null
      const last = list[list.length - 1]
      if (last.role !== 'agent' || last.status !== 'streaming') return null
      last.text = (last.text || '') + delta
      if (last.kind === 'markdown') last.html = renderMarkdown(last.text)
      return last
    },

    finalizeStream(pageId, status = 'done') {
      const list = this.pages[pageId]
      if (!list || list.length === 0) return
      const last = list[list.length - 1]
      if (last.role === 'agent' && last.status === 'streaming') {
        last.status = status
        if (last.kind === 'markdown') last.html = renderMarkdown(last.text || '')
      }
    },

    removeThinking(pageId) {
      const list = this.pages[pageId]
      if (!list) return
      const idx = list.findIndex((m) => m.kind === 'thinking')
      if (idx !== -1) list.splice(idx, 1)
    },

    clear(pageId) {
      this.pages[pageId] = []
    },

    /* ── high-level flows ───────────────────────── */

    async sendChat(agent, message) {
      const session = useSessionStore()
      const toast = useToastStore()
      const pageId = `agent:${agent}`
      if (this.sending[pageId]) return

      this.add(pageId, { role: 'user', text: message, kind: 'text' })
      this.add(pageId, { role: 'agent', agent, kind: 'markdown', status: 'streaming', text: '' })
      this.sending[pageId] = true
      const reqId = randomId(8)
      const { promise, ctrl } = api.chatStream({
        agent, message, session_id: session.id, req_id: reqId,
      })
      try {
        const { reader } = await promise
        await readSse(reader, (evt) => {
          if (evt.type === 'chunk') this.appendStreamText(pageId, evt.data)
          else if (evt.type === 'done') this.finalizeStream(pageId, 'done')
          else if (evt.type === 'error') {
            this.finalizeStream(pageId, 'error')
            this.add(pageId, { role: 'error', text: evt.data })
          }
          else if (evt.type === 'aborted') {
            this.finalizeStream(pageId, 'aborted')
            this.add(pageId, { role: 'system', text: '⏹ 已停止', kind: 'text' })
          }
        })
      } catch (err) {
        if (err.name !== 'AbortError') {
          this.finalizeStream(pageId, 'error')
          this.add(pageId, { role: 'error', text: err.message || String(err) })
          toast.error(err.message)
        }
      } finally {
        this.sending[pageId] = false
      }
      return { ctrl, reqId }
    },

    async abort(agent) {
      const session = useSessionStore()
      const reqId = randomId(8)
      const pageId = `agent:${agent}`
      try { await api.abort(reqId) } catch { /* best-effort */ }
      this.finalizeStream(pageId, 'aborted')
      this.add(pageId, { role: 'system', text: '⏹ 已停止', kind: 'text' })
      this.sending[pageId] = false
    },

    async delegate(from, target, task, original) {
      const session = useSessionStore()
      const toast = useToastStore()
      const reqId = randomId(8)
      const pageId = 'collab'
      if (this.sending[pageId]) return
      this.sending[pageId] = true
      try {
        const { reader } = await api.delegate({
          from, target, task, original,
          session_id: session.id, req_id: reqId,
        }).promise
        await readSse(reader, (evt) => {
          if (evt.status === 'running') {
            this.add(pageId, { role: 'agent', agent: evt.agent, kind: 'thinking' })
          } else if (evt.status === 'done') {
            this.removeThinking(pageId)
            this.add(pageId, { role: 'agent', agent: evt.agent, kind: 'markdown', text: evt.data })
            if (evt.step === 'analyze') this.add(pageId, { role: 'system', kind: 'arrow', text: `${from} ➡ ${target}` })
            if (evt.step === 'summary') this.add(pageId, { role: 'system', kind: 'text', text: '✅ 任务完成' })
          } else if (evt.status === 'error') {
            this.removeThinking(pageId)
            this.add(pageId, { role: 'error', text: evt.data })
          }
        })
      } catch (err) {
        toast.error(err.message)
        this.add(pageId, { role: 'error', text: err.message })
      } finally {
        this.sending[pageId] = false
      }
    },

    async collab(topic, maxRounds = 3) {
      const session = useSessionStore()
      const toast = useToastStore()
      const reqId = randomId(8)
      const pageId = 'collab'
      this.sending[pageId] = true
      try {
        const { reader } = await api.collab({
          topic, session_id: session.id, req_id: reqId, max_rounds: maxRounds,
        }).promise
        await readSse(reader, (evt) => {
          if (evt.status === 'running') {
            this.add(pageId, { role: 'agent', agent: evt.agent, kind: 'thinking' })
          } else if (evt.status === 'chunk') {
            this.removeThinking(pageId)
            this.appendStreamText(pageId, evt.data)
          } else if (evt.status === 'done') {
            this.removeThinking(pageId)
            this.add(pageId, { role: 'agent', agent: evt.agent, kind: 'markdown', text: evt.data })
          } else if (evt.status === 'error') {
            this.removeThinking(pageId)
            this.add(pageId, { role: 'error', text: evt.data })
          } else if (evt.step === 'completed') {
            this.add(pageId, { role: 'system', kind: 'text', text: '✅ 协作完成' })
          }
        })
      } catch (err) {
        toast.error(err.message)
        this.add(pageId, { role: 'error', text: err.message })
      } finally {
        this.sending[pageId] = false
      }
    },

    async collabUserMessage(message) {
      const session = useSessionStore()
      try {
        await api.collabUserMessage({ message, collab_id: session.id })
        this.add('collab', { role: 'system', kind: 'text', text: '📨 反馈已注入' })
      } catch (err) {
        this.add('collab', { role: 'error', text: err.message })
      }
    },

    async projectStart(requirement) {
      const session = useSessionStore()
      const pageId = 'project'
      if (this.sending[pageId]) return
      this.sending[pageId] = true
      try {
        // project has its own streaming via /api/project/start → SSE
        // for now use the standard request and stream manually
        const ctrl = new AbortController()
        const resp = await fetch('/api/project/start', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json', Accept: 'text/event-stream' },
          body: JSON.stringify({ requirement, session_id: session.id }),
          signal: ctrl.signal,
        })
        if (!resp.ok || !resp.body) throw new Error(`HTTP ${resp.status}`)
        const reader = resp.body.getReader()
        await readSse(reader, (evt) => {
          if (evt.phase) {
            this.add(pageId, { role: 'system', kind: 'text', text: `[${evt.phase}] ${evt.message || ''}` })
          } else if (evt.speaker) {
            this.add(pageId, {
              role: 'agent', agent: evt.speaker, kind: 'markdown',
              text: evt.content || '', meta: { title: evt.title, file: evt.file },
            })
          } else if (evt.status === 'error') {
            this.add(pageId, { role: 'error', text: evt.data || evt.message })
          } else if (evt.step === 'completed') {
            this.add(pageId, { role: 'system', kind: 'text', text: '✅ 工作流完成' })
          }
        })
      } catch (err) {
        this.add(pageId, { role: 'error', text: err.message })
      } finally {
        this.sending[pageId] = false
      }
    },

    async projectUserMessage(message) {
      const session = useSessionStore()
      try {
        await api.projectUserMessage({ session_id: session.id, message })
        this.add('project', { role: 'system', kind: 'text', text: '📨 反馈已注入' })
      } catch (err) {
        this.add('project', { role: 'error', text: err.message })
      }
    },

    async orchestrate(message) {
      const session = useSessionStore()
      const pageId = 'orchestrate'
      this.sending[pageId] = true
      try {
        const { reader } = await fetch('/api/orchestrate', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json', Accept: 'text/event-stream' },
          body: JSON.stringify({ message, session_id: session.id }),
        }).then((r) => {
          if (!r.ok || !r.body) throw new Error(`HTTP ${r.status}`)
          return { reader: r.body.getReader() }
        })
        await readSse(reader, (evt) => {
          if (evt.speaker) {
            this.add(pageId, { role: 'agent', agent: evt.speaker, kind: 'markdown', text: evt.content || evt.data || '' })
          } else if (evt.status === 'chunk') {
            this.appendStreamText(pageId, evt.data)
          } else if (evt.status === 'error') {
            this.add(pageId, { role: 'error', text: evt.data })
          } else if (evt.step === 'completed') {
            this.add(pageId, { role: 'system', kind: 'text', text: '✅ 编排完成' })
          }
        })
      } catch (err) {
        this.add(pageId, { role: 'error', text: err.message })
      } finally {
        this.sending[pageId] = false
      }
    },
  },
})
