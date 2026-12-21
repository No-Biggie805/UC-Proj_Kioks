# Guia do relatório (IPCA, EEC): checklist para o capítulo de desenvolvimento

Fonte: `IPCA-GuiaElabRel.pdf` (35 págs.). Este ficheiro é uma **checklist de verificação**, não um molde de escrita. Serve para dizer onde um tema encaixa e que armadilhas do guia se aplicam. O texto do relatório é escrito pelo aluno.

O guia diz de si próprio que é apenas um guia: a estrutura final define-se com o orientador. Se o professor pediu algo diferente, isso prevalece.

## Como o Claude deve trabalhar com este ficheiro
- Responder com o conteúdo em linguagem natural (PT-PT, registo de conversa), **sem** converter para registo formal, salvo pedido para um parágrafo concreto.
- Em cada resposta sobre o relatório, indicar à parte:
  1. onde encaixa na estrutura (secção);
  2. que ideias técnicas têm de estar lá para o leitor perceber ou reproduzir;
  3. armadilhas do guia que se aplicam (1ª pessoa, expressões populares, comparação de tecnologias fora do sítio, etc.).
- A estrutura do texto é decidida pelo aluno. O Claude dá ideias e aponta lacunas.
- Usar o guia no fim, como verificação de 2 ou 3 linhas, e só quando há algo a assinalar.

## Estrutura do relatório
Introdução (~10% das páginas) → Contexto → Descrição técnica → Conclusões (~10%) → Bibliografia → Anexos.
- Contexto pode ser uma secção da introdução ou um capítulo próprio (decidir com o orientador).
- Capítulos equilibrados em páginas, à exceção da introdução e das conclusões.

## Capítulo 3: Descrição técnica (o mais importante)
Descreve o que realmente foi feito. Deve incluir também o processo: compreensão do problema, visão da solução, divisão em subproblemas, níveis de análise (alto, médio, baixo), requisitos, modelação e componentes.
- Ir do **geral** (problema) para o **particular** (solução completa e coerente), sem saltar etapas.
- Teste de qualidade: uma pessoa nova consegue **compreender e reproduzir** o trabalho?
- **Contratempos** referem-se de forma explícita (por exemplo, equipamento avariado, tentativas falhadas).
- Estrutura orientada ao **projeto** (há um produto), que é o caso do kiosk.

### Estrutura proposta para projetos de desenvolvimento
1. **Análise**: modelo conceptual do problema.
   - requisitos e funcionalidades de alto nível;
   - processos e fluxos (workflow);
   - estrutura lógica (entidades e interações);
   - estrutura física (módulos, bibliotecas, hardware necessário).
2. **Desenvolvimento**: implementação da solução.
   - operações e funções de cada módulo (pseudocódigo ou diagramas);
   - especificidades do ambiente, plataforma, linguagem e hardware;
   - **problemas encontrados e a solução escolhida** (é aqui que o blit encaixa);
   - contratempos.
3. **Instalação/Experiências**: arquitetura física concreta onde a solução foi instalada, e testes.
   - dados e modelos usados, e resultados;
   - melhorias feitas quando o resultado dos testes foi insuficiente ou errado;
   - "instalação" aqui não é o mesmo que "setup".
   - Pode virar uma secção do capítulo anterior, se fizer sentido.

## Regra das comparações de tecnologia (importante)
Evitar comparar tecnologias ou metodologias, **exceto** se:
1. fizer parte dos objetivos do trabalho; ou
2. se tiverem encontrado limitações na tecnologia usada que outra resolveria.

No caso 2, a comparação aparece **depois** de apresentar o trabalho e as dificuldades, ou como melhoria futura ou análise crítica (secção 4.4).

Tecnologias de conhecimento geral (linguagens, ferramentas comuns) só precisam de uma pequena secção a referir o uso. Tecnologias recentes ou menos conhecidas precisam do mínimo de explicação para o leitor perceber.

## Conclusões (cap. 4), para ter presente
- 4.2 Objetivos realizados: repetir cada objetivo da introdução e o seu grau de realização.
- 4.4 Limitações e trabalho futuro: autocrítica, condições de operação, alternativas tecnológicas.
- 4.5 Apreciação final: é aqui que cabe a opinião pessoal.
- As conclusões baseiam-se nos resultados realmente obtidos.

## Linguagem
- Rigorosa, clara, técnica. **Evitar 1ª pessoa** ("foi desenvolvido…" ou "desenvolveu-se…", nunca "desenvolvi…").
- Sem expressões populares e sem opiniões pessoais (as opiniões, com polidez, só nas conclusões).
- Siglas definidas na primeira utilização. Rever a ortografia à mão.

## Figuras, tabelas e referências
- Imagens só quando ajudam, legíveis, sem excesso de cores. Título curto **por baixo**, numeradas.
- Tabelas para cruzar dimensões. Título curto **por cima**, numeradas, sem partir entre páginas, com cabeçalho claro.
- Referências por ordem de aparição, no texto como [n]. Qualquer dado ou afirmação de terceiros leva fonte.
- Formato: livro (autores, ano, título em itálico, editora…), artigo, conferência, tese, relatório interno. Páginas web levam o endereço e a data de consulta.

## Formatação e estrutura de secções
- Máx. 2 a 3 fontes, fácil leitura (ex.: Calibri 12), espaçamento 1,5, texto justificado, estilos do Word para headings.
- Margens laterais de pelo menos 2 cm. Cada capítulo começa no topo de uma página.
- Secções e subsecções com pelo menos uma página. Nunca uma única subsecção dentro de uma secção. Até ao 3º nível (1.1.1).
- Páginas iniciais (até à notação) em numeração romana minúscula. Os anexos continuam a numeração do texto.

## Outras secções (referência rápida)
- Introdução: enquadramento, apresentação do projeto (objetivos e motivação, planeamento e cronograma, reuniões de acompanhamento com data, participantes, local e tema), tecnologias (opcional), contributos, organização do relatório.
- Resumo (escrever no fim): contexto, trabalho, conclusões. Mais 3 a 5 palavras-chave de tema e 3 a 5 de tecnologias.
- Anexos: diário de trabalho, experiências detalhadas, manual de utilizador.
