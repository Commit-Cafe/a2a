<template>
  <form class="input-box" @submit.prevent="onSubmit">
    <div class="input-box__row">
      <label class="sr-only" :for="inputId">{{ placeholder }}</label>
      <textarea
        :id="inputId"
        ref="textareaEl"
        v-model="text"
        class="input-box__field"
        :placeholder="placeholder"
        :rows="1"
        :disabled="disabled"
        autocomplete="off"
        autocorrect="off"
        spellcheck="false"
        @keydown="onKeydown"
        @input="autoResize"
      ></textarea>
      <div class="input-box__actions">
        <button
          v-if="sending"
          type="button"
          class="btn btn--danger"
          @click="$emit('stop')"
          aria-label="停止生成"
        >
          <span aria-hidden="true">⏹</span>
          停止
        </button>
        <button
          v-else
          type="submit"
          class="btn btn--primary"
          :disabled="!canSend"
          aria-label="发送消息"
        >
          <span aria-hidden="true">→</span>
          {{ submitLabel }}
        </button>
      </div>
    </div>
    <p v-if="hint" class="input-box__hint">{{ hint }}</p>
  </form>
</template>

<script setup>
import { ref, computed, watch, nextTick } from 'vue'
import { randomId } from '../utils/markdown'

const props = defineProps({
  modelValue: { type: String, default: '' },
  placeholder: { type: String, default: '输入消息，按 Enter 发送…' },
  submitLabel: { type: String, default: '发送' },
  disabled: { type: Boolean, default: false },
  sending: { type: Boolean, default: false },
  hint: { type: String, default: '' },
})
const emit = defineEmits(['update:modelValue', 'submit', 'stop'])

const inputId = randomId(6)
const text = ref(props.modelValue)
const textareaEl = ref(null)

watch(() => props.modelValue, (v) => { text.value = v })

const canSend = computed(() => text.value.trim().length > 0 && !props.disabled)

const onSubmit = () => {
  if (!canSend.value) return
  const value = text.value.trim()
  emit('submit', value)
  text.value = ''
  nextTick(autoResize)
}

const onKeydown = (e) => {
  if (e.key === 'Enter' && !e.shiftKey && !e.isComposing) {
    e.preventDefault()
    onSubmit()
  }
}

const autoResize = () => {
  const el = textareaEl.value
  if (!el) return
  el.style.height = 'auto'
  el.style.height = Math.min(el.scrollHeight, 200) + 'px'
}

watch(text, () => nextTick(autoResize))
</script>

<style scoped>
.input-box {
  padding: var(--space-3) var(--space-5) var(--space-4);
  border-top: var(--border-thin) solid var(--border-subtle);
  background: var(--bg-surface);
  flex-shrink: 0;
}

.input-box__row {
  display: flex;
  gap: var(--space-3);
  align-items: flex-end;
  background: var(--bg-muted);
  border: var(--border-thin) solid var(--border-subtle);
  border-radius: var(--radius-lg);
  padding: var(--space-2) var(--space-2) var(--space-2) var(--space-4);
  transition: border-color var(--duration-fast) var(--ease-out),
              box-shadow var(--duration-fast) var(--ease-out);
}

.input-box__row:focus-within {
  border-color: var(--accent-1);
  box-shadow: var(--shadow-focus);
}

.input-box__field {
  flex: 1;
  min-width: 0;
  resize: none;
  border: none;
  background: transparent;
  outline: none;
  color: var(--text-primary);
  font-size: var(--text-sm);
  line-height: var(--leading-normal);
  padding: var(--space-2) 0;
  max-height: 200px;
  font-family: var(--font-sans);
}

.input-box__field::placeholder {
  color: var(--text-muted);
}

.input-box__field:disabled {
  cursor: not-allowed;
  opacity: 0.6;
}

.input-box__actions {
  display: flex;
  gap: var(--space-2);
  flex-shrink: 0;
}

.input-box__hint {
  font-size: var(--text-xs);
  color: var(--text-muted);
  margin-top: var(--space-1);
  padding-left: var(--space-4);
}
</style>
