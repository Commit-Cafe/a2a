<template>
  <aside class="sidebar" aria-label="主导航">
    <header class="sidebar-header">
      <div class="sidebar-header-mark" aria-hidden="true">A2A</div>
      <div class="sidebar-header-text">
        <h1>Multi-Agent</h1>
        <p>GLM · DeepSeek · MiniMax</p>
      </div>
    </header>

    <nav class="sidebar-nav" aria-label="Agent 切换与页面导航">
      <div class="sidebar-section-label">Agents</div>
      <button
        v-for="agent in agents.list"
        :key="agent.id"
        type="button"
        class="nav-link"
        :class="{ 'is-active': isActive(agent.id) }"
        :disabled="!agent.enabled"
        :aria-current="isActive(agent.id) ? 'page' : undefined"
        @click="go(agent.id)"
      >
        <AgentDot :agent-id="agent.id" />
        <span class="nav-link__label">{{ agent.display_name || agent.id }}</span>
        <label
          class="toggle"
          @click.stop
          :aria-label="`${agent.enabled ? '禁用' : '启用'} ${agent.display_name || agent.id}`"
        >
          <input
            type="checkbox"
            :checked="agent.enabled"
            @change="onToggle(agent.id, $event.target.checked)"
          />
          <span class="toggle__track"></span>
          <span class="toggle__thumb"></span>
        </label>
      </button>

      <div class="sidebar-section-label">协作</div>
      <RouterLink to="/collab" class="nav-link" active-class="is-active">
        <span class="nav-link__icon" aria-hidden="true">💬</span>
        <span class="nav-link__label">协作空间</span>
      </RouterLink>
      <RouterLink to="/project" class="nav-link" active-class="is-active">
        <span class="nav-link__icon" aria-hidden="true">🚀</span>
        <span class="nav-link__label">编程协作</span>
      </RouterLink>
      <RouterLink to="/orchestrate" class="nav-link" active-class="is-active">
        <span class="nav-link__icon" aria-hidden="true">🧠</span>
        <span class="nav-link__label">智能编排</span>
      </RouterLink>
    </nav>

    <footer class="sidebar-footer">
      <div class="row" style="justify-content: space-between;">
        <span>v0.4.0 · A2A SDK 1.0</span>
        <ThemeToggle />
      </div>
      <span style="font-size: var(--text-xs); color: var(--text-muted);">
        按 ⌘/Ctrl + K 切换 Agent
      </span>
    </footer>
  </aside>
</template>

<script setup>
import { onMounted } from 'vue'
import { useRoute, useRouter, RouterLink } from 'vue-router'
import { useAgentsStore } from '../stores/agents'
import AgentDot from './AgentDot.vue'
import ThemeToggle from './ThemeToggle.vue'

const agents = useAgentsStore()
const route = useRoute()
const router = useRouter()

const isActive = (id) => route.path === `/agent/${id}`

const go = (id) => {
  if (agents.enabled[id] === false) return
  router.push(`/agent/${id}`)
}

const onToggle = async (id, enabled) => {
  try {
    await agents.setEnabled(id, enabled)
  } catch (err) {
    // store reverts on failure
  }
}

onMounted(() => {
  if (!agents.loaded) agents.loadAll()
})
</script>

<style scoped>
.nav-link__icon {
  font-size: 1rem;
  line-height: 1;
  width: 20px;
  text-align: center;
}

.nav-link__label {
  flex: 1;
  min-width: 0;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.nav-link[disabled] {
  opacity: 0.45;
  cursor: not-allowed;
}
</style>
