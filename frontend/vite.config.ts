import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'

// https://vite.dev/config/
export default defineConfig(({ command, mode }) => {
  const proxy: Record<string, string> = mode === 'fastapi'
    ? {
        '/auth': 'http://127.0.0.1:8001',
        '/devices': 'http://127.0.0.1:8001',
        '/alerts': 'http://127.0.0.1:8001',
        '/health': 'http://127.0.0.1:8001',
      }
    : {
        '/api': 'http://127.0.0.1:8085',
        '/admin': 'http://127.0.0.1:8085',
        '/accounts': 'http://127.0.0.1:8085',
        '/static': 'http://127.0.0.1:8085',
      }

  return {
    base: command === 'build' && mode !== 'fastapi' ? '/static/netpulse/' : '/',
    devtools: {
      enabled: mode !== 'fastapi',
      // Remove this `apply` property to enable devtools for build as well
      apply: 'serve',
    },
    plugins: [react()],
    server: { proxy },
  }
})
