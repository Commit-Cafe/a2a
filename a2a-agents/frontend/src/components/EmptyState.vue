<template>
  <div class="empty" role="status">
    <div v-if="icon" class="empty__icon" aria-hidden="true">{{ icon }}</div>
    <h3 v-if="title" class="empty__title">{{ title }}</h3>
    <p v-if="hint" class="empty__hint">{{ hint }}</p>
    <slot name="actions" />
  </div>
</template>

<script setup>
defineProps({
  icon: { type: String, default: '' },
  title: { type: String, default: '' },
  hint: { type: String, default: '' },
})
</script>
