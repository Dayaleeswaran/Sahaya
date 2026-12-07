import { defineConfig, loadEnv } from 'vite'
import react from '@vitejs/plugin-react'

export default defineConfig(({ mode }) => {
  const env = loadEnv(mode, process.cwd(), 'SAHAYA_')
  const proxy = { '/api': env.SAHAYA_API_URL || 'http://127.0.0.1:7861' }

  return { plugins: [react()], server: { proxy }, preview: { proxy } }
})
