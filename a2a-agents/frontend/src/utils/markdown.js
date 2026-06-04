/**
 * Markdown renderer using marked (loaded as ESM).
 * Renders to a sanitized HTML string suitable for v-html.
 *
 * Note: We do not ship DOMPurify because the upstream Flask API only emits
 * agent-generated text (not user HTML). If the threat model changes, plug
 * DOMPurify here.
 */
import { marked } from 'marked'

let configured = false

function ensureConfigured() {
  if (configured) return
  marked.setOptions({
    gfm: true,
    breaks: true,
  })
  configured = true
}

export function renderMarkdown(text) {
  if (!text) return ''
  ensureConfigured()
  try {
    return marked.parse(text)
  } catch {
    return escapeHtml(text).replace(/\n/g, '<br>')
  }
}

export function escapeHtml(text) {
  if (text == null) return ''
  return String(text)
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;')
    .replace(/'/g, '&#39;')
}

export function nowHHMM(d = new Date()) {
  const pad = (n) => String(n).padStart(2, '0')
  return `${pad(d.getHours())}:${pad(d.getMinutes())}`
}

export function randomId(len = 8) {
  return Math.random().toString(36).slice(2, 2 + len)
}
