<template>
  <div class="view view--agent-chat">
    <header class="page-header">
      <div class="page-header-icon" :style="{ background: `var(--agent-${id}-bg)`, color: `var(--agent-${id})` }" aria-hidden="true">
        <AgentDot :agent-id="id" />
      </div>
      <div class="page-header-text">
        <h2>{{ meta?.display_name || id }} 对话</h2>
        <p>{{ meta?.role || '加载中…' }}</p>
      </div>
      <span v-if="!enabled" class="badge badge--warning">已禁用</span>
    </header>

    <MessageList
      v-if="enabled"
      :messages="messages"
      :loading="sending"
    >
      <template #empty>
        <EmptyState
          icon="💬"
          title="输入消息开始对话"
          :hint="hintText"
        />
      </template>
    </MessageList>

    <EmptyState
      v-else
      icon="⚠️"
      title="该 Agent 当前已禁用"
      hint="请在侧边栏启用后开始对话。"
    />

    <InputBox
      v-if="enabled"
      v-model="text"
      :placeholder="`与 ${meta?.display_name || id} 对话…`"
      :sending="sending"
      :disabled="!enabled"
      hint="Enter 发送，Shift+Enter 换行"
      @submit="onSend"
      @stop="onStop"
    />
  </div>
</template>

<script setup>
import { computed, ref, watch, onMounted } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { useChatStore } from '../stores/chat'
import { useAgentsStore } from '../stores/agents'
import MessageList from '../components/MessageList.vue'
import InputBox from '../components/InputBox.vue'
import EmptyState from '../components/EmptyState.vue'
import AgentDot from '../components/AgentDot.vue'

const route = useRoute()
const router = useRouter()
const chat = useChatStore()
const agents = useAgentsStore()

const id = computed(() => String(route.params.id || '').toLowerCase())
const text = ref('')
const hintText = computed(
  () => `${meta.value?.display_name || id.value} 支持天气、GitHub、搜索、代码等工具。在输入中提及「让 [其他agent] 去…」可触发委派。`,
)

const messages = computed(() => chat.list(`agent:${id.value}`))
const sending = computed(() => chat.isSending(`agent:${id.value}`))
const enabled = computed(() => agents.enabled[id.value] !== false)
const meta = computed(() => agents.meta[id.value])

watch(
  () => id.value,
  (newId) => {
    if (!['glm', 'deepseek', 'minimax'].includes(newId)) {
      router.replace('/404')
    }
  },
  { immediate: true },
)

onMounted(() => {
  if (!agents.loaded) agents.loadAll()
})

const onSend = (msg) => {
  text.value = ''
  chat.sendChat(id.value, msg)
}

const onStop = () => chat.abort(id.value)
</script>

<style scoped>
.view {
  display: flex;
  flex-direction: column;
  flex: 1;
  min-height: 0;
}

.badge {
  font-size: var(--text-xs);
  padding: 2px 8px;
  border-radius: var(--radius-full);
  font-weight: 500;
}
.badge--warning {
  background: var(--warning-bg);
  color: var(--warning);
}
</style>
