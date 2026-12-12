Ignora sempre a pasta `C_implement/` — não faz parte deste trabalho.

## Comandos

- `cd python_implement && source .venv/bin/activate`: ambiente Python
- `QT_QPA_PLATFORM=xcb __NV_PRIME_RENDER_OFFLOAD=1 __GLX_VENDOR_LIBRARY_NAME=nvidia uvicorn servidor:app --port 8000`: servidor WebSocket (sem `--reload`, 1 só worker: abre a ZED e a porta série uma única vez)
- `python3 cliente_teste.py`: testa o servidor sem a página
- `cd frontend && npm ci && npm run dev`: página (porta 5173); `npm run typecheck` verifica os tipos

## Arquitetura

- `python_implement/servidor.py`: FastAPI/WebSocket em `/ws`. O `Orquestrador` gere os estados `parado`/`a_gravar`/`terminado` e o `emissor` envia as mensagens a ~30 Hz.
- `python_implement/LidarSub.py` (com `TF02_pro.py`, classe `MotorDados`) e `ZedSub.py`: leitura dos sensores, velocidade/aceleração e CSV.
- `frontend/`: React + Vite + TypeScript. `protocolo.ts` define o contrato das mensagens; a página só desenha, não calcula nada.
- `python_implement/deprecated/`, os `*.bak` e `ZED_2i-Camera/`: histórico, não é código ativo.

## Como trabalhar comigo

- **Modo vibe-coded (desde 10/12/2026):** implementa as tarefas por completo, sem esqueletos `# ___` nem perguntas socráticas. Prazo da professora: final da semana de 14/12/2026.
- **Preservar o código existente:** muda só o necessário. Mantém os nomes, os comentários e o estilo que já lá estão (português, `lista_temp`, chaves `"t"`/`"y"`/`"v"`/`"a"`). O código novo segue o mesmo estilo. Não reformates nem refactores o que já funciona.
- **Avisos antes de mexer:** se encontrares um bug ou algo que pareça não intencional (por exemplo, indentação suspeita), diz-me antes de corrigir. Adicionalmente, específico ao CLAUDE.md, se o encontrares desatualizado, podes-mo informar, junto com as sugestões.
- **Uma pergunta de cada vez:** quando precisares de uma decisão minha, termina a mensagem com uma pergunta direta e fechada.
- **Nomes explícitos:** ao explicar, usa os nomes das variáveis e dos métodos em vez de pronomes vagos ("isto", "ambas").
- **Hardware real:** o TF02-Pro e a ZED 2i estão disponíveis para testar. Testes com hardware real são o padrão; só uso mocks para testar o parsing de dados.
- **Adicionar as Alterações:** Para fazer as alterações no github gostaria de ser eu a tratar disso, podes deixar o conteúdo alterado como artefacto, ou direto no prompt, se for melhor.