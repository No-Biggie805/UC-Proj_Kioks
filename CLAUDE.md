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
- `TF02_pro.py` (`MotorDados`): se passar 1,0 s sem pacote válido, fecha e reabre a porta; se a reabertura falhar (cabo fora), o `_read_loop` volta a tentar de ~0,5 em 0,5 s (`if not self.ser.is_open`). Depois de ligado, o TF02-Pro pode enviar só zeros: a segunda reabertura costuma resolver.
- `servidor.py` também tem `detetar_fases`/`fase_atual_de` (fases do teste a partir do pescoço da ZED, via `amostras_fase_de_trajetoria`; as fases só avançam, em `atualizar_fase`), `contar_passos` (passos pelos tornozelos da ZED) e `calcular_resultado_final`. As constantes de calibração no topo: `BANDA_VIRAGEM_M` (entrada na viragem), `SAIDA_VIRAGEM_M` (histerese de saída), `MARGEM_INICIO_RECUO_M` (início do recuo, para o turnaround), `T_MIN_PAUSA_S`, `T_PARADO_FIM_S`, `PERTO_ORIGEM_M`, `V_PARADO_FIM_M_S` (o `t_fim` vem da velocidade do pescoço), `LIMIAR_PASSO_M`, `N_CONFIRMACAO_PASSO`, `COBERTURA_MIN_PASSOS`. Valores calibrados com ~10 tentativas a andar/correr (18 e 19/12/2026). `execucao_valida` é uma definição provisória (a prof ainda não definiu o critério). `servidor.py` também envia a mensagem `trajetoria` (pescoço da ZED, `INDICE_PESCOCO`, relativo ao ponto A = primeiro ponto válido depois de Iniciar; `z_m` usa `abs()`) e guarda-a em Orquestrador.lista_trajetoria → tentativas_csv/tentativa_AAAA-MM-DD_NNN_trajetoria.csv (com z_rel_m com sinal).
- `ZedSub.py` também faz positional + body tracking (BODY_18): `get_ultimo_kp()` dá a pose ao vivo e `get_amostras_kp()` dá os tornozelos durante a gravação (`lista_kp`). Durante a gravação segue só o corpo cujo id foi fixado no iniciar_gravacao(distancia_lidar_m): na 1.ª frame com corpos escolhe o do z do pescoço mais perto da distância do LiDAR (_escolher_corpo) e, se esse id desaparecer, fica sem corpo em vez de mudar para outro. Fora da gravação, ou sem distância, usa body_list[0]. Testado com hardware com 2 pessoas na cena (uma sentada ao lado), só na escolha inicial; troca de id a meio não testada 
ZedSub(esperar_camara=True) (usado em servidor.py): se o open() ou o _ativar_tracking() falharem no arranque, o servidor sobe na mesma com zed_ligada=False e o watchdog da _read_loop reabre a câmara de 3 em 3 s (TIMEOUT_REABRIR_S); na 2.ª reabertura seguida faz sl.Camera.reboot(0) e espera T_ESPERA_REBOOT_S (8 s). Com a câmara fechada, o SDK imprime "Open has not been called" em loop: é esperado.
- `cliente_teste.py`, `teste_zedsub.py`, `teste_motor.py` e `teste_escolher_corpo.py` são scripts de teste com hardware real. `Notas/`, ignorar, são notas soltas. teste_escolher_corpo.py (sem hardware: corpos sintéticos para testar _escolher_corpo)
- `python_implement/tentativas_csv/`: CSVs das tentativas guardadas (tentativa_AAAA-MM-DD_Uxxx_NNN_lidar.csv, _zed.csv e _trajetoria.csv, os três com o mesmo Uxxx e NNN, calculados de uma vez em caminhos_proxima_tentativa(utilizador_id)). Uxxx é o Orquestrador.utilizador_id (começa em UTILIZADOR_INICIAL; o comando novo_utilizador, só aceite em parado, passa ao seguinte via proximo_utilizador_id()); o contador NNN é por utilizador e reinicia todos os dias. Nome gerado por `caminhos_proxima_tentativa()` em `servidor.py`;
- `zed_ligada`/`sensor_ligado` do `estado` vêm de `ZedSub.esta_ligada()` e `LidarSub.esta_ligado()` (dados nos últimos 1,0 s); o `emissor` reenvia o `estado` quando alguma das duas muda.
- `frontend/vite.config.ts`: o dev server só escuta em `127.0.0.1`; para expor à rede definir `HOST_DEV=0.0.0.0`. Vite tem de ser ≥ 6.4.6 (CVE-2026-140097).
- `Orquestrador.iniciar()` recusa (só print no terminal) quando `zed_ligada` ou `sensor_ligado` é `False`.

# Relatório:
Em escrita desde 23/12/2026. O texto é meu; o modo vibe-coded aplica-se só ao código.
O texto está em `Documentos/Anotacao_Projeto`, fora do repositório.
## Desenvolvimento (estrutura provisória)
- Cap. 0 (por definir): T-Test e parte que não é código.
- Cap. 1: LiDAR + Raspberry Pi + `window.py`: leitura do TF02-Pro, Tkinter, Matplotlib, blit, velocidade/aceleração (2 pontos → N = 5), tentativas.
- Cap. 2: passagem do Raspberry Pi para o portátil (o SDK da ZED exige GPU NVIDIA) → ZED (`Zed-cli.py`, resumido, mas com `grab()`, profundidade e thread) → `LidarSub`/`ZedSub` (janela de 0,5 s) → `teste_motor.py` → App fina.
- Cap. 3 (mais compacto): App fina → `servidor.py` + página; body tracking, fases e passos.
- Testes e resultados (CSVs, offset da ZED, ICC/Bland-Altman): sítio por decidir.
## Ao ajudar
- Antes de rever, consultar os apontamentos do relatório na memória do Project.
- Se for para rever texto que não está na conversa, lembra-me: "Manda o capítulo". Só o capítulo em causa, não o relatório inteiro.
- Depois de rever um capítulo, atualizar os apontamentos: o que tem, o que falta e o que corrigir.
- Confirmar factos no código. Para o relatório, `deprecated/` é fonte válida (histórico).
- Guia IPCA: `Documentos/guia-relatorio-desenvolvimento.md` no Project, como verificação e não como molde. O PDF completo só para confirmar algo. A estrutura é decidida por mim.
- PT-PT em registo de conversa, sem formalizar salvo pedido. Indicar à parte onde encaixa e as armadilhas do guia.
- Distinguir o que foi medido do que é cálculo.

## Como trabalhar comigo
- **Preservar o código existente:** muda só o necessário. Mantém os nomes, os comentários e o estilo que já lá estão (português, `lista_temp`, chaves `"t"`/`"y"`/`"v"`/`"a"`). O código novo segue o mesmo estilo. Não reformates nem refactores o que já funciona.
- **Avisos antes de mexer:** se encontrares um bug ou algo que pareça não intencional (por exemplo, indentação suspeita), diz-me antes de corrigir. Adicionalmente, específico ao CLAUDE.md, se o encontrares desatualizado, podes-mo informar, junto com as sugestões. Também para o projeto.
- **Uma pergunta de cada vez:** quando precisares de uma decisão minha, termina a mensagem com uma pergunta direta e fechada.
- **Nomes explícitos:** ao explicar, usa os nomes das variáveis e dos métodos em vez de pronomes vagos ("isto", "ambas").
- **Hardware real:** o TF02-Pro e a ZED 2i estão disponíveis para testar. Testes com hardware real são o padrão; só uso mocks para testar o parsing de dados.
- **Adicionar as Alterações:** Para fazer as alterações no github gostaria de ser eu a tratar disso, podes deixar o conteúdo alterado como artefacto, ou direto no prompt, se for melhor.
- **Exceção acordada**: teste_escolher_corpo.py usa corpos sintéticos enquanto não há segunda pessoa para testar com a câmara.