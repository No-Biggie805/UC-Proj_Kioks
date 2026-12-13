import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

export default defineConfig({
  plugins: [react()],
  server: {
    host: '0.0.0.0',
    port: 5173,
    strictPort: true,
    // Bind mounts não propagam eventos de ficheiros em todos os hosts.
    watch: { usePolling: true },
    proxy: {
      // Deixa a página falar com o servidor WebSocket na mesma origem quando
      // se define VITE_WS_URL=/ws (usado no sandbox). Por omissão a página
      // liga-se diretamente a ws://localhost:8000/ws.
      '/ws': { target: 'ws://127.0.0.1:8000', ws: true },
    },
  },
})