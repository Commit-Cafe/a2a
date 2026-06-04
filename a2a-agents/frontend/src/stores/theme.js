/**
 * Theme store — light/dark with system preference detection.
 *
 * Persists to localStorage; respects prefers-color-scheme on first load.
 * Applies to <html data-theme="..."> so CSS variables swap instantly.
 */
import { defineStore } from 'pinia'

const STORAGE_KEY = 'a2a.theme'

function detectInitial() {
  try {
    const stored = localStorage.getItem(STORAGE_KEY)
    if (stored === 'light' || stored === 'dark') return stored
  } catch { /* ignore */ }
  if (typeof window !== 'undefined' && window.matchMedia) {
    return window.matchMedia('(prefers-color-scheme: dark)').matches ? 'dark' : 'light'
  }
  return 'light'
}

export const useThemeStore = defineStore('theme', {
  state: () => ({
    theme: detectInitial(),
  }),
  actions: {
    apply() {
      document.documentElement.setAttribute('data-theme', this.theme)
    },
    set(theme) {
      this.theme = theme === 'dark' ? 'dark' : 'light'
      try { localStorage.setItem(STORAGE_KEY, this.theme) } catch { /* ignore */ }
      this.apply()
    },
    toggle() {
      this.set(this.theme === 'dark' ? 'light' : 'dark')
    },
  },
})
