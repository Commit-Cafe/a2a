<template>
  <span
    class="agent-dot"
    :class="`agent-dot--${agentId}`"
    :style="{ '--agent-color': `var(--agent-${agentId})` }"
    :title="title"
    role="img"
    :aria-label="title"
  ></span>
</template>

<script setup>
import { computed } from 'vue'
import { useAgentsStore } from '../stores/agents'

const props = defineProps({
  agentId: { type: String, required: true },
})

const agents = useAgentsStore()
const title = computed(() => agents.meta[props.agentId]?.display_name || props.agentId)
</script>

<style scoped>
.agent-dot {
  display: inline-block;
  width: 8px;
  height: 8px;
  border-radius: var(--radius-full);
  background: var(--agent-color);
  flex-shrink: 0;
  position: relative;
}

.agent-dot::after {
  content: '';
  position: absolute;
  inset: -3px;
  border-radius: var(--radius-full);
  background: var(--agent-color);
  opacity: 0.2;
  z-index: -1;
}
</style>
