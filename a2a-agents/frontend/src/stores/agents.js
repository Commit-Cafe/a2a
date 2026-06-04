/**
 * Agents store — agent metadata + per-agent enabled state.
 *
 * Source of truth: /api/agent-meta (display info) and /api/agents/status (toggle).
 */
import { defineStore } from 'pinia'
import { ref, computed } from 'vue'
import { api } from '../api'

export const AGENT_IDS = ['glm', 'deepseek', 'minimax']

export const useAgentsStore = defineStore('agents', {
  state: () => ({
    meta: {},          // agent_id -> { display_name, role, color, css_class, ... }
    enabled: {},       // agent_id -> boolean
    health: {},        // agent_id -> 'ok' | 'down' | 'unknown'
    loaded: false,
  }),

  getters: {
    list: (s) => AGENT_IDS.map((id) => ({ id, ...s.meta[id], enabled: s.enabled[id] !== false })),
    anyEnabled: (s) => Object.values(s.enabled).some((v) => v !== false),
  },

  actions: {
    async loadAll() {
      const [meta, status, health] = await Promise.allSettled([
        api.agentMeta(),
        api.agentsStatus(),
        api.agentsHealth(),
      ])
      if (meta.status === 'fulfilled') {
        const agents = meta.value?.agents?.agents || {}
        this.meta = agents
      }
      if (status.status === 'fulfilled') {
        this.enabled = status.value?.agents || {}
      }
      if (health.status === 'fulfilled') {
        this.health = health.value?.agents || {}
      }
      this.loaded = true
    },

    async setEnabled(agent_id, enabled) {
      // optimistic
      const prev = this.enabled[agent_id]
      this.enabled[agent_id] = enabled
      try {
        await api.agentToggle(agent_id, enabled)
      } catch (err) {
        this.enabled[agent_id] = prev
        throw err
      }
    },
  },
})
