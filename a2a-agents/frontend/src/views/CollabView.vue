<template>
  <div class="view view--collab">
    <header class="page-header">
      <div class="page-header-icon" aria-hidden="true">💬</div>
      <div class="page-header-text">
        <h2>协作空间</h2>
        <p>多 Agent 协作讨论 · 你可以随时插话反馈</p>
      </div>
    </header>

    <MessageList :messages="messages" :loading="sending">
      <template #empty>
        <EmptyState
          icon="🤝"
          title="协作通信将在这里展示"
          hint="在任一 Agent 窗口触发委派，或直接输入话题发起协作讨论。讨论过程中你可以随时发言提醒和反馈。试试 'AI 对就业的影响' 或 '5 轮回合辩论'。"
        />
      </template>
    </MessageList>

    <InputBox
      v-model="text"
      :placeholder="sending ? '正在讨论中… 输入可发送用户反馈' : '输入话题或讨论中的反馈…'"
      :submit-label="sending ? '发送反馈' : '讨论'"
      :sending="sending"
      hint="输入 'N 轮回合辩论' 可指定轮数（1-20）"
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

const messages = computed(() => chat.list('collab'))
const sending = computed(() => chat.isSending('collab'))

const onSubmit = (msg) => {
  text.value = ''
  if (sending.value) {
    chat.collabUserMessage(msg)
    return
  }
  let maxRounds = 3
  const m = msg.match(/(\d+)\s*回合/)
  if (m) {
    const n = parseInt(m[1], 10)
    if (n > 0 && n <= 20) maxRounds = n
  }
  chat.collab(msg, maxRounds)
}

const onStop = () => {
  // collab stop is not exposed by API; we can only set sending false via abort
  chat.sending.collab = false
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
