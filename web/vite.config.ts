import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'

export default defineConfig({
  plugins: [react()],
  server: {
    // While developing, /api/... goes to the Python API (uv run fastapi dev api.py)
    proxy: {
      '/api': {
        target: 'http://127.0.0.1:8000',
        rewrite: (path) => path.slice('/api'.length),
      },
    },
  },
})
