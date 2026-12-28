import tailwindcss from '@tailwindcss/vite'
import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'

// Django compares the browser's Origin with the forwarded Host for CSRF.
const django = { target: 'http://127.0.0.1:8000', changeOrigin: false }
const proxy = {
  '/api': django,
  '/account-recovery': django,
  '/static': django,
}

export default defineConfig({
  plugins: [react(), tailwindcss()],
  build: { manifest: true },
  server: { host: '127.0.0.1', port: 5173, strictPort: true, proxy },
  preview: { host: '127.0.0.1', port: 4173, strictPort: true, proxy },
})
