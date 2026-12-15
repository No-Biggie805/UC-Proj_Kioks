import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

// Por omissão o dev server só aceita ligações da própria máquina: o Vite < 6.4.6 tinha
// execução remota de código em servidores expostos à rede (CVE-2026-140097).
// Para o expor (ex.: o ecrã do quiosque noutra máquina) define-se HOST_DEV=0.0.0.0.
const hostServidor = process.env.HOST_DEV ?? '127.0.0.1'
export default defineConfig({
  plugins: [react()],
  server: {
    host: hostServidor,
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