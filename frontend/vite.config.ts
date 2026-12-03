import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'

// https://vite.dev/config/
export default defineConfig(({ command }) => ({
  base: command === 'build' ? '/static/netpulse/' : '/',
  devtools: {
    // Remove this `apply` property to enable devtools for build as well
    apply: 'serve',
  },
  plugins: [react()],
  server: {
    proxy: {
      '/api': 'http://127.0.0.1:8085',
      '/admin': 'http://127.0.0.1:8085',
      '/accounts': 'http://127.0.0.1:8085',
      '/static': 'http://127.0.0.1:8085',
    },
  },
}))
