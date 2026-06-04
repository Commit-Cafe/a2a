<template>
  <div class="message-list" ref="rootEl" :aria-busy="loading" aria-live="polite">
    <div v-if="messages.length === 0" class="message-list__empty">
      <slot name="empty">
        <div class="empty">
          <div class="empty__icon" aria-hidden="true">💬</div>
          <h3 class="empty__title">输入消息开始对话</h3>
          <p class="empty__hint">支持天气、GitHub、搜索、代码等多种工具</p>
        </div>
      </slot>
    </div>
    <template v-else>
      <MessageItem
        v-for="m in messages"
        :key="m.id"
        :message="m"
      />
    </template>
  </div>
</template>

<script setup>
import { ref, watch, nextTick } from 'vue'
import MessageItem from './MessageItem.vue'

const props = defineProps({
  messages: { type: Array, required: true },
  loading: { type: Boolean, default: false },
})

const rootEl = ref(null)

const scrollToBottom = async () => {
  await nextTick()
  if (rootEl.value) rootEl.value.scrollTop = rootEl.value.scrollHeight
}

watch(
  () => [props.messages.length, props.messages[props.messages.length - 1]?.text?.length],
  () => scrollToBottom(),
)

defineExpose({ scrollToBottom })
</script>

<style scoped>
.message-list {
  flex: 1;
  overflow-y: auto;
  padding: var(--space-4) var(--space-5);
  min-height: 0;
  scroll-behavior: smooth;
}

@media (prefers-reduced-motion: reduce) {
  .message-list { scroll-behavior: auto; }
}

.message-list__empty {
  display: flex;
  flex: 1;
  min-height: 0;
}
</style>
