import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'

export default defineConfig({
  plugins: [react()],
  server: {
    // While changing the web, /api/... goes to the Python API (uv run fastapi dev api.py)
    proxy: { '/api': 'http://127.0.0.1:8000' },
  },
})
