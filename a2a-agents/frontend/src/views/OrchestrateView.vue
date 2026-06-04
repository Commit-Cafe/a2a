<template>
  <div class="view view--orchestrate">
    <header class="page-header">
      <div class="page-header-icon" aria-hidden="true">🧠</div>
      <div class="page-header-text">
        <h2>智能编排</h2>
        <p>编排引擎自动分析任务 · 智能选择 Agent · 动态工作流</p>
      </div>
    </header>

    <MessageList :messages="messages" :loading="sending">
      <template #empty>
        <EmptyState
          icon="🧠"
          title="输入任意任务，AI 自动编排执行"
          hint="编排引擎会自动：1. 分析任务类型和复杂度；2. 匹配最合适的 Agent；3. 自动选择执行策略（单 Agent / 多 Agent / 讨论 / 工作流）；4. 执行并汇总结果。"
        />
      </template>
    </MessageList>

    <InputBox
      v-model="text"
      placeholder="输入任意任务，按 Enter 发送…"
      submit-label="编排"
      :sending="sending"
      @submit="onSubmit"
      @stop="onStop"
    />
  </div>
</template>

<script setup>
import { ref, computed } from 'vue'
import { useChatStore } from '../stores/chat'
import MessageList from '../components/MessageList.vue'
import InputBox from '../components/InputBox.vue'
import EmptyState from '../components/EmptyState.vue'

const chat = useChatStore()
const text = ref('')

const messages = computed(() => chat.list('orchestrate'))
const sending = computed(() => chat.isSending('orchestrate'))

const onSubmit = (msg) => {
  text.value = ''
  chat.orchestrate(msg)
}

const onStop = () => {
  chat.sending.orchestrate = false
}
</script>

<style scoped>
.view {
  display: flex;
  flex-direction: column;
  flex: 1;
  min-height: 0;
}
</style>
