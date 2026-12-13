import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'
import { fileURLToPath, URL } from 'node:url'

export default defineConfig({
  plugins: [react()],
  resolve: { alias: { '@': fileURLToPath(new URL('./src', import.meta.url)) } },
  server: {
    host: '127.0.0.1',
    port: Number(process.env.SALOM_WEB_PORT || '5173'),
    strictPort: true,
    proxy: { '/api': `http://127.0.0.1:${process.env.SALOM_API_PORT || '8000'}` },
  },
})
