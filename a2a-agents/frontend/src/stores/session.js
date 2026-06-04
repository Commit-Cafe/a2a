/**
 * Session store — persistent session id for chat history grouping.
 */
import { defineStore } from 'pinia'
import { randomId } from '../utils/markdown'

const STORAGE_KEY = 'a2a.session'

function initial() {
  try {
    const stored = localStorage.getItem(STORAGE_KEY)
    if (stored) return stored
  } catch { /* ignore */ }
  const id = randomId(12)
  try { localStorage.setItem(STORAGE_KEY, id) } catch { /* ignore */ }
  return id
}

export const useSessionStore = defineStore('session', {
  state: () => ({
    id: initial(),
  }),
  actions: {
    rotate() {
      this.id = randomId(12)
      try { localStorage.setItem(STORAGE_KEY, this.id) } catch { /* ignore */ }
    },
  },
})
