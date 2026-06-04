<template>
  <div class="view view--project">
    <header class="page-header">
      <div class="page-header-icon" aria-hidden="true">🚀</div>
      <div class="page-header-text">
        <h2>编程协作工作流</h2>
        <p>4 阶段：需求理解 → 技术讨论 → 任务分工 → 迭代实现</p>
      </div>
    </header>

    <MessageList :messages="messages" :loading="sending">
      <template #empty>
        <EmptyState
          icon="🚀"
          title="输入项目需求，启动完整协作工作流"
          hint="DeepSeek（架构师/审查）+ GLM（实现）将共同完成 4 个阶段。运行过程中你可以随时发言，反馈会自动注入下一轮。"
        />
      </template>
    </MessageList>

    <InputBox
      v-model="text"
      :placeholder="sending ? '工作流运行中… 随时发言反馈' : '描述项目需求…'"
      :submit-label="sending ? '发送反馈' : '启动工作流'"
      :sending="sending"
      hint="试试 '开发一个在线待办事项应用'"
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

const messages = computed(() => chat.list('project'))
const sending = computed(() => chat.isSending('project'))

const onSubmit = (msg) => {
  text.value = ''
  if (sending.value) {
    chat.projectUserMessage(msg)
  } else {
    chat.projectStart(msg)
  }
}

const onStop = () => {
  chat.sending.project = false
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
