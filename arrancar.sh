#!/usr/bin/env bash
#Arranca o servidor WebSocket (uvicorn) e a página (Vite) juntos; Ctrl+C termina os dois.
#Correr no mesmo ambiente onde hoje corres o uvicorn e o npm.

RAIZ="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

if [ ! -f "$RAIZ/python_implement/.venv/bin/activate" ]; then
    echo "Falta o ambiente Python: python_implement/.venv" >&2
    exit 1
fi
if [ ! -d "$RAIZ/frontend/node_modules" ]; then
    echo "Falta instalar a página: cd frontend && npm ci" >&2
    exit 1
fi
if ! command -v npm >/dev/null 2>&1; then
    echo "npm não encontrado neste ambiente: instala o nodejs/npm aqui ou corre o script onde o npm existe" >&2
    exit 1
fi

parar() {
    trap - INT TERM EXIT   #não voltar a entrar aqui
    echo
    echo "A terminar..."
    #sinal para o grupo inteiro de cada um (o npm lança processos filhos); o uvicorn fecha a ZED e o LiDAR ao receber o TERM
    kill -s TERM -- -"$PID_WS" -"$PID_WEB" 2>/dev/null
    wait   #espera que os dois acabem de fechar
}

#setsid: cada um fica num grupo de processos próprio (para o kill atingir os filhos) e sem terminal de controlo;
#< /dev/null: o Vite não tenta ler atalhos do teclado em segundo plano
setsid bash -c 'cd "$1/python_implement" && . .venv/bin/activate \
    && exec env QT_QPA_PLATFORM=xcb __NV_PRIME_RENDER_OFFLOAD=1 __GLX_VENDOR_LIBRARY_NAME=nvidia \
       python -m uvicorn servidor:app --port 8000' _ "$RAIZ" < /dev/null &
PID_WS=$!

setsid bash -c 'cd "$1/frontend" && exec npm run dev' _ "$RAIZ" < /dev/null &
PID_WEB=$!

trap parar INT TERM EXIT
echo "Servidor (WS): ws://localhost:8000/ws | Página: http://localhost:5173 | Ctrl+C termina os dois"

wait -n   #se um dos dois terminar sozinho (erro), termina o outro também