<template>
  <article
    class="msg"
    :class="`msg--${message.role}`"
    :data-status="message.status"
    :aria-live="message.status === 'streaming' ? 'polite' : undefined"
  >
    <!-- Avatar (only for non-user, non-system) -->
    <div
      v-if="showAvatar"
      class="msg__avatar"
      :class="`msg__avatar--${message.role}`"
      :aria-hidden="true"
    >
      {{ avatarInitial }}
    </div>

    <div class="msg__body">
      <header v-if="showHeader" class="msg__head">
        <span class="msg__name">{{ displayName }}</span>
        <time class="msg__time" :datetime="isoTime">{{ message.time }}</time>
      </header>

      <!-- Thinking indicator -->
      <div v-if="message.kind === 'thinking'" class="msg__thinking" role="status" aria-live="polite">
        <span>{{ displayName }} 思考中</span>
        <span class="msg__thinking-dots" aria-hidden="true">
          <span></span><span></span><span></span>
        </span>
      </div>

      <!-- Arrow connector (collab mode) -->
      <div v-else-if="message.kind === 'arrow'" class="msg__arrow" aria-hidden="true">
        <span class="msg__arrow-line"></span>
        <span class="msg__arrow-text">{{ message.text }}</span>
        <span class="msg__arrow-line"></span>
      </div>

      <!-- Plain text bubble -->
      <div
        v-else-if="message.kind === 'text'"
        class="msg__bubble"
        :class="bubbleClass"
      >{{ message.text }}</div>

      <!-- Markdown bubble (default) -->
      <div
        v-else
        class="msg__bubble"
        :class="[bubbleClass, { 'msg__bubble--streaming': message.status === 'streaming' }]"
        v-html="message.html || escapeHtml(message.text || '')"
      ></div>
    </div>
  </article>
</template>

<script setup>
import { computed } from 'vue'
import { useAgentsStore } from '../stores/agents'
import { escapeHtml } from '../utils/markdown'

const props = defineProps({
  message: { type: Object, required: true },
})

const agents = useAgentsStore()

const displayName = computed(() => {
  if (props.message.role === 'user') return '你'
  if (props.message.role === 'system') return '系统'
  if (props.message.role === 'error') return '错误'
  return agents.meta[props.message.agent]?.display_name || props.message.agent
})

const showAvatar = computed(() =>
  props.message.role === 'agent' &&
  props.message.kind !== 'thinking' &&
  props.message.kind !== 'arrow'
)

const showHeader = computed(() =>
  props.message.kind !== 'arrow' && props.message.kind !== 'thinking'
)

const avatarInitial = computed(() => {
  const name = displayName.value
  return name ? name[0] : '?'
})

const bubbleClass = computed(() => {
  const m = props.message
  if (m.role === 'user') return 'msg__bubble--user'
  if (m.role === 'error') return 'msg__bubble--error'
  if (m.role === 'system') return 'msg__bubble--system'
  return `msg__bubble--${m.agent}`
})

const isoTime = computed(() => new Date(props.message.ts).toISOString())
</script>

<style scoped>
.msg {
  display: flex;
  gap: var(--space-3);
  margin: var(--space-3) 0;
  animation: msg-in var(--duration-slow) var(--ease-out);
}

.msg--user {
  flex-direction: row-reverse;
}

.msg--system,
.msg--error {
  justify-content: center;
  animation: none;
}

.msg__avatar {
  width: 32px;
  height: 32px;
  border-radius: var(--radius-full);
  display: flex;
  align-items: center;
  justify-content: center;
  font-weight: 700;
  font-size: var(--text-sm);
  color: var(--text-inverse);
  flex-shrink: 0;
  margin-top: 4px;
}

.msg__avatar--user { background: var(--accent-1); }
.msg__avatar--glm { background: var(--agent-glm); }
.msg__avatar--deepseek { background: var(--agent-deepseek); }
.msg__avatar--minimax { background: var(--agent-minimax); }
.msg__avatar--claude { background: var(--agent-claude); }

.msg__body {
  min-width: 60px;
  max-width: 68%;
  display: flex;
  flex-direction: column;
  gap: var(--space-1);
}

.msg--user .msg__body {
  align-items: flex-end;
}

.msg__head {
  display: flex;
  align-items: baseline;
  gap: var(--space-2);
  font-size: var(--text-xs);
  color: var(--text-tertiary);
  padding: 0 var(--space-2);
}

.msg__name {
  font-weight: 600;
  color: var(--text-secondary);
}

.msg__time {
  font-variant-numeric: tabular-nums;
}

.msg__bubble {
  padding: var(--space-3) var(--space-4);
  border-radius: var(--radius-lg);
  line-height: var(--leading-relaxed);
  font-size: var(--text-sm);
  word-break: break-word;
  overflow-wrap: anywhere;
  border: var(--border-thin) solid transparent;
}

.msg__bubble--user {
  background: var(--accent-1);
  color: var(--text-inverse);
  border-bottom-right-radius: var(--radius-sm);
}

.msg__bubble--glm {
  background: var(--agent-glm-bg);
  color: var(--text-primary);
  border-color: var(--agent-glm-bd);
  border-bottom-left-radius: var(--radius-sm);
}
.msg__bubble--deepseek {
  background: var(--agent-deepseek-bg);
  color: var(--text-primary);
  border-color: var(--agent-deepseek-bd);
  border-bottom-left-radius: var(--radius-sm);
}
.msg__bubble--minimax {
  background: var(--agent-minimax-bg);
  color: var(--text-primary);
  border-color: var(--agent-minimax-bd);
  border-bottom-left-radius: var(--radius-sm);
}
.msg__bubble--claude {
  background: var(--agent-claude-bg);
  color: var(--text-primary);
  border-color: var(--agent-claude-bd);
  border-bottom-left-radius: var(--radius-sm);
}

.msg__bubble--system {
  display: inline-block;
  background: var(--bg-muted);
  color: var(--text-tertiary);
  padding: var(--space-1) var(--space-3);
  border-radius: var(--radius-full);
  font-size: var(--text-xs);
  border: none;
}

.msg__bubble--error {
  background: var(--danger-bg);
  color: var(--danger);
  border-color: var(--danger);
  max-width: 80%;
  text-align: left;
}

.msg__bubble--streaming::after {
  content: '▊';
  display: inline-block;
  margin-left: 2px;
  color: currentColor;
  opacity: 0.6;
  animation: cursor-blink 1s step-end infinite;
}

/* Markdown content */
.msg__bubble :deep(p) { margin: 0 0 var(--space-2) 0; }
.msg__bubble :deep(p:last-child) { margin-bottom: 0; }
.msg__bubble :deep(ul),
.msg__bubble :deep(ol) { margin: var(--space-1) 0; padding-left: var(--space-5); }
.msg__bubble :deep(li) { margin: var(--space-1) 0; }
.msg__bubble :deep(strong) { font-weight: 600; }
.msg__bubble :deep(em) { font-style: italic; }
.msg__bubble :deep(code) {
  font-family: var(--font-mono);
  font-size: 0.9em;
  background: oklch(0% 0 0 / 0.06);
  padding: 1px 5px;
  border-radius: var(--radius-sm);
}
.msg__bubble--user :deep(code) {
  background: oklch(100% 0 0 / 0.18);
  color: var(--text-inverse);
}
.msg__bubble :deep(pre) {
  font-family: var(--font-mono);
  font-size: var(--text-xs);
  background: oklch(0% 0 0 / 0.06);
  padding: var(--space-3);
  border-radius: var(--radius-md);
  overflow-x: auto;
  margin: var(--space-2) 0;
}
.msg__bubble--user :deep(pre) { background: oklch(100% 0 0 / 0.18); }
.msg__bubble :deep(pre code) { background: none; padding: 0; }
.msg__bubble :deep(blockquote) {
  /* Impeccable: avoid side-tab border (AI tell). Use inset card instead. */
  padding: var(--space-2) var(--space-3);
  margin: var(--space-2) 0;
  color: var(--text-tertiary);
  font-style: italic;
  background: var(--bg-muted);
  border-radius: var(--radius-md);
}
.msg__bubble :deep(h4) {
  margin: var(--space-2) 0 var(--space-1);
  font-weight: 600;
}
.msg__bubble :deep(h1) { font-size: var(--text-md); }
.msg__bubble :deep(h2) { font-size: var(--text-base); }
.msg__bubble :deep(hr) {
  border: none;
  border-top: var(--border-thin) solid var(--border-subtle);
  margin: var(--space-2) 0;
}

/* Thinking */
.msg__thinking {
  display: inline-flex;
  align-items: center;
  gap: var(--space-2);
  padding: var(--space-1) var(--space-3);
  background: var(--bg-muted);
  border-radius: var(--radius-full);
  font-size: var(--text-xs);
  color: var(--text-tertiary);
}
.msg__thinking-dots {
  display: inline-flex;
  gap: 3px;
}
.msg__thinking-dots span {
  width: 4px;
  height: 4px;
  border-radius: var(--radius-full);
  background: var(--accent-1);
  animation: thinking-pulse 1.4s var(--ease-in-out) infinite;
}
.msg__thinking-dots span:nth-child(2) { animation-delay: 0.15s; }
.msg__thinking-dots span:nth-child(3) { animation-delay: 0.3s; }

/* Arrow */
.msg__arrow {
  display: flex;
  align-items: center;
  gap: var(--space-2);
  margin: var(--space-2) 0;
  color: var(--text-muted);
  font-size: var(--text-xs);
  font-weight: 500;
}
.msg__arrow-line {
  width: 24px;
  height: 1px;
  background: var(--border-default);
}

@keyframes msg-in {
  from { opacity: 0; transform: translateY(4px); }
  to { opacity: 1; transform: translateY(0); }
}

@keyframes thinking-pulse {
  0%, 100% { opacity: 0.4; transform: scale(0.9); }
  50% { opacity: 1; transform: scale(1.05); }
}
</style>
