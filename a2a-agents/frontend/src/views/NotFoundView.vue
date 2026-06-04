<template>
  <div class="view view--not-found">
    <header class="page-header">
      <div class="page-header-icon" aria-hidden="true">404</div>
      <div class="page-header-text">
        <h2>页面未找到</h2>
        <p>URL: {{ route.fullPath }}</p>
      </div>
    </header>
    <EmptyState
      icon="🧭"
      title="你访问的页面不存在"
      hint="请使用侧边栏导航，或返回首页。"
    >
      <template #actions>
        <RouterLink to="/" class="btn btn--primary" style="margin-top: var(--space-3);">
          返回首页
        </RouterLink>
      </template>
    </EmptyState>
  </div>
</template>

<script setup>
import { useRoute, RouterLink } from 'vue-router'
import EmptyState from '../components/EmptyState.vue'
const route = useRoute()
</script>

<style scoped>
.view {
  display: flex;
  flex-direction: column;
  flex: 1;
  min-height: 0;
}
</style>
