# Relatório
Em escrita desde 23/12/2026. Entrega a 8/01/2027. O texto é meu; O modo vibe-coded aplica-se só ao código.
O texto está em `Documentos/Anotacao_Projeto`, fora do repositório.
## Desenvolvimento (estrutura provisória)
- Cap. 0 (nome de trabalho, a pensar): T-Test, requisitos, parte que não é código e hardware, só o que cada peça é: LiDAR TF02-Pro, Raspberry Pi, portátil, ZED 2i e SDK (exige GPU NVIDIA). No fim, esquema de ligações (há rascunho em Mermaid, por rever): confirmar fios do LiDAR e futuramente mudar para algo bonitinho.
- Cap. 1: LiDAR + Raspberry Pi + `window.py`: leitura do TF02-Pro, Tkinter, Matplotlib, blit, velocidade/aceleração (2 pontos → N = 5), tentativas.
- Cap. 2, primeira parte:
  - Passagem do Raspberry Pi para o portátil (2–3 frases, a remeter para o requisito do cap. 0).
  - Zed-cli.py, resumido: open(), grab(), profundidade, thread, janela de 0,5 s, CSV. Ultima versão do Zed-cli no repositório, serve para isso.
- Cap. 2, segunda parte (um checkpoint por ponto):
  - Introdução: anuncia o caminho, sem datas.
  - Arquitetura pretendida.
  - LidarSub e ZedSub extraídos em separado: 04e074a, 8a94ca5, 3697ca4, 510d63b, 9a573ee (28–30/09).
  - Integração base na App fina: 95474e9, 8b2cba3, 76fcb09, 47b10fc (02–12/10).
  - Vista da câmara (fases 1a–1c), até entrar na App fina: 2e345f9, 4687765, 374b244, 607175d, 5eb711f, a483808, f0d65e5 (12–21/10).
  - Ajustes: b029159, 11ad745, f74a1af (t0 e thread do LidarSub), fc87335, 74b59db (_velocidade/_aceleracao; confirmar se é a janela de 0,5 s no LidarSub) (22–30/10).
  - Fecho: última versão em Tkinter, mostrada à prof (fotografia a partir de 74b59db), e fluxograma.
- Cap. 3 (mais compacto): abre com a remoção do Tkinter/blitting (9e3f50c, ver se o ficheiro de teste é o teste_motor.py) → servidor.py + página; body tracking, fases e passos. Justificar o que desaparece.
- Contratempos: tratar num chat à parte. Candidatos pela mensagem do commit: 1d9a993 (câmara não conecta), 76fcb09 (amostra que sobra), 11ad745 (grab_status duplicado). Fica só o que mudou uma decisão ou explica código que o leitor vê.
- Testes e resultados (CSVs, offset da ZED, ICC/Bland-Altman): sítio por decidir.
- Figuras (formato geral, por agora em todos os capítulos): fotografias do programa em cada parte; um fluxograma no fim de cada capítulo.
## Ao ajudar
- Antes de rever, consultar os apontamentos do relatório na memória do Project.
- Se for para rever texto que não está na conversa, lembra-me: "Manda o capítulo". Só o capítulo em causa, não o relatório inteiro.
- Depois de rever um capítulo, atualizar os apontamentos: o que tem, o que falta e o que corrigir.
- Confirmar factos no código. Para o relatório, `deprecated/` é fonte válida (histórico): abrir só o ficheiro que o capítulo em causa precisa.
- Guia IPCA: `Documentos/guia-relatorio-desenvolvimento.md` no Project, como verificação e não como molde. O PDF completo só para confirmar algo. A estrutura é decidida por mim.
- PT-PT em registo de conversa, sem formalizar salvo pedido. Indicar à parte onde encaixa e as armadilhas do guia.
- Distinguir o que foi medido do que é cálculo.
- Se eu mantiver a minha versão contra uma sugestão, não voltar a insistir: fica como nota em aberto para revisão. Se for um erro de facto, avisar na mesma, uma vez. Normalmente aviso quando a nota estiver revista; se não o fizer, podes perguntar-me em que ponto está, uma vez, sem repetir a sugestão.
Código
- Os ficheiros de código são fornecidos por mim dentro da conversa.
- Se precisares de um ficheiro a que não tens acesso, diz qual é e para quê, e não avances até eu confirmar.
- Se faltar contexto na conversa (estado dos capítulos, decisões tomadas), recorre à memória do projeto.
- O conteúdo de um ficheiro nunca se reconstrói nem se supõe a partir da memória ou de resumos.

- Método de revisão:
  - Não narrar código: explicar o objetivo, o funcionamento em linhas gerais e o porquê das decisões. Os nomes do código entram só como âncora.
  - Um parágrafo responde a uma pergunta.
  - Apontar o que cortar, mudar ou juntar, usando as minhas palavras, sem reescrever do zero.
  - Só afirmar o que foi testado ou está no código; as razões das escolhas são minhas, perguntar em vez de inventar.
  - Se eu estiver perdido, um passo de cada vez, com exemplo ou figura.
