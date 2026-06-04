<template>
  <AppShell />
  <ToastStack />
</template>

<script setup>
import { onMounted } from 'vue'
import AppShell from './components/AppShell.vue'
import ToastStack from './components/ToastStack.vue'
import { useAgentsStore } from './stores/agents'
import { useThemeStore } from './stores/theme'

const agents = useAgentsStore()
const theme = useThemeStore()

onMounted(async () => {
  theme.apply()
  // Mark fonts ready (fontsource loads via @import in main.css)
  document.documentElement.classList.add('fonts-ready')
  // Preload agent meta in background
  agents.loadAll().catch(() => { /* non-fatal */ })
})
</script>
