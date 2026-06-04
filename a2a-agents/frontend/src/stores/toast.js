/**
 * Toast store — simple non-blocking notifications.
 */
import { defineStore } from 'pinia'
import { ref } from 'vue'
import { randomId } from '../utils/markdown'

export const useToastStore = defineStore('toast', {
  state: () => ({
    items: [],
  }),
  actions: {
    show(message, { variant = 'info', duration = 3000 } = {}) {
      const id = randomId(8)
      this.items.push({ id, message, variant })
      setTimeout(() => this.dismiss(id), duration)
    },
    dismiss(id) {
      this.items = this.items.filter((t) => t.id !== id)
    },
    info(msg, opts) { this.show(msg, { ...opts, variant: 'info' }) },
    success(msg, opts) { this.show(msg, { ...opts, variant: 'success' }) },
    warn(msg, opts) { this.show(msg, { ...opts, variant: 'warning' }) },
    error(msg, opts) { this.show(msg, { ...opts, variant: 'danger' }) },
  },
})
