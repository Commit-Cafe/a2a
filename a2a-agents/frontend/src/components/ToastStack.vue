<template>
  <Teleport to="body">
    <div class="toast-stack" role="status" aria-live="polite" aria-atomic="true">
      <TransitionGroup name="toast">
        <div
          v-for="t in toast.items"
          :key="t.id"
          class="toast"
          :class="`toast--${t.variant}`"
          @click="toast.dismiss(t.id)"
        >
          {{ t.message }}
        </div>
      </TransitionGroup>
    </div>
  </Teleport>
</template>

<script setup>
import { useToastStore } from '../stores/toast'
const toast = useToastStore()
</script>

<style scoped>
.toast-stack {
  position: fixed;
  top: var(--space-4);
  right: var(--space-4);
  display: flex;
  flex-direction: column;
  gap: var(--space-2);
  z-index: var(--z-toast);
  pointer-events: none;
  max-width: 360px;
}

.toast {
  pointer-events: auto;
  padding: var(--space-2) var(--space-4);
  border-radius: var(--radius-md);
  background: var(--bg-elevated);
  color: var(--text-primary);
  font-size: var(--text-sm);
  box-shadow: var(--shadow-lg);
  border: var(--border-thin) solid var(--border-subtle);
  cursor: pointer;
  transition: transform var(--duration-fast) var(--ease-out);
}

.toast:hover { transform: translateY(-1px); }

.toast--success { background: var(--success-bg); color: var(--success); border-color: var(--success); }
.toast--warning { background: var(--warning-bg); color: var(--warning); border-color: var(--warning); }
.toast--danger  { background: var(--danger-bg); color: var(--danger); border-color: var(--danger); }
.toast--info    { background: var(--info-bg); color: var(--info); border-color: var(--info); }

.toast-enter-active,
.toast-leave-active {
  transition: opacity var(--duration-base) var(--ease-out),
              transform var(--duration-base) var(--ease-out);
}
.toast-enter-from {
  opacity: 0;
  transform: translateX(20px);
}
.toast-leave-to {
  opacity: 0;
  transform: translateX(20px);
}
</style>
