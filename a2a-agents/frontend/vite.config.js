import { defineConfig } from 'vite'
import vue from '@vitejs/plugin-vue'
import { fileURLToPath, URL } from 'node:url'

// https://vite.dev/config/
export default defineConfig({
  plugins: [vue()],

  resolve: {
    alias: {
      '@': fileURLToPath(new URL('./src', import.meta.url)),
    },
  },

  server: {
    port: 5173,
    strictPort: false,
    open: false,
    proxy: {
      // Forward all Flask routes to the Python backend.
      // In dev, run `python run.py` (Flask on :7860) and `npm run dev`
      // (Vite on :5173) — Vite proxies /api/* and /static/* transparently.
      '/api': {
        target: 'http://127.0.0.1:7860',
        changeOrigin: true,
      },
      '/static': {
        target: 'http://127.0.0.1:7860',
        changeOrigin: true,
      },
    },
  },

  build: {
    outDir: '../static/dist',
    emptyOutDir: true,
    sourcemap: false,
    target: 'es2020',
    cssCodeSplit: true,
    rollupOptions: {
      output: {
        // Manual chunk splitting: vendor (Vue ecosystem + marked)
        manualChunks(id) {
          if (!id.includes('node_modules')) return undefined
          if (id.includes('marked')) return 'vendor-marked'
          if (
            id.includes('/vue/') ||
            id.includes('/vue-router/') ||
            id.includes('/pinia/') ||
            id.includes('/@vue/')
          ) {
            return 'vendor-vue'
          }
          return 'vendor'
        },
      },
    },
  },
})
