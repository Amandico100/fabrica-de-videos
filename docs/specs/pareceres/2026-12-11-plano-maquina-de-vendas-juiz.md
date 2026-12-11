# Parecer do juiz independente — `docs/PLANO-MAQUINA-DE-VENDAS.md`

**Data:** 2026-12-11 · **Juiz:** agente novo, só leitura, sem acesso à conversa de quem escreveu · **Régua:** `docs/PROTOCOLO.md` (presume falha até prova; aprova com nota ≥ 90 e nenhum bloqueador aberto).
**Lido:** CLAUDE.md, PROTOCOLO, VISAO-DO-DONO (seção 0 inteira), o plano inteiro, R19, R20, R21, R22 (até a seção 10), R23 (por busca dirigida nas seções citadas), R24 (resumo, seções 4 a 8), R15 (seções 8.2 a 11), ESTADO, ROTEIRO, TAREFAS-DO-AMANDUS (orçamento), `fabrica/` (lista de módulos e receitas).
**Não pesquisei na web.** Tudo abaixo cita arquivo e seção do repositório.

---

## NOTA: 71 / 100 — VEREDITO: REPROVADO

Seis bloqueadores abertos. O plano é amplo, quase todo fiel às pesquisas e bem organizado, mas erra duas contas de dinheiro que o dono vai usar para decidir, esconde dois riscos que os próprios relatórios apontam (direito autoral do formato 1 e boca em outro idioma), apoia a "primeira venda" numa conta que ainda não existe e afirma um julgamento que não aconteceu.

| Eixo | Peso | Pontos | Por quê (curto) |
|---|---|---|---|
| A. Cobertura do pedido | 20 | 16 | Quase tudo respondido; Shein sumiu; falta "o que acontece na segunda-feira"; decisão 4 ambígua |
| B. Fidelidade às pesquisas | 25 | 17 | 47 conferências: 33 conferem, 9 parciais, 5 não conferem (duas delas em dinheiro) |
| C. Estratégia | 25 | 17 | Direção boa e defensável; fatia 1 tem dependência escondida (conta com 1.000 seguidores) e prazo otimista |
| D. Honestidade | 15 | 9 | Afirma juiz e time vermelho já feitos; "você já aprovou o nível"; dois riscos dos relatórios omitidos |
| E. Clareza para o dono | 10 | 8 | Português bom; "API", "mediana", "quartil" sem explicação; prazo "2 semanas" lido como "dinheiro em 2 semanas" |
| F. Coerência com o projeto | 5 | 4 | "Já existe" confere com ESTADO/ROTEIRO/código; agente pelo Claude Agent SDK esbarra em "sem cobrança extra do Claude" e na chave sem saldo |

---

## BLOQUEADORES

### B1. O plano afirma um julgamento que não aconteceu
- **Trecho:** cabeçalho, "Como foi feito: … um juiz e um time vermelho novos (pareceres em `docs/specs/pareceres/`), uma rodada de correção e a conferência de um juiz novo."
- **Evidência:** `docs/specs/pareceres/` não tinha nenhum parecer sobre o plano antes deste (listagem da pasta: só pareceres de 10/12 sobre SPECs). ESTADO.md, item 0, diz que o julgamento ainda vai acontecer ("julgada por um juiz NOVO e um time vermelho NOVO… corrigida e entregue").
- **Por que bloqueia:** CLAUDE.md, "Evidência honesta". Um fundador lê isso como "já passou por revisão".
- **Conserto:** escrever no tempo certo ("vai passar por…") ou só preencher a frase depois que juiz, time vermelho e conferência existirem, citando os arquivos e as notas.

### B2. Duas contas de dinheiro não fecham, e há custos fora da conta
- **Trecho 1 (seção 4.2, coluna "Custo de produção"):** R$ 60 a 900 / R$ 240 a 3.600 / R$ 1.200 a 18.000.
- **Evidência:** R19 seção 6.3 calcula R$ 0,20 a 3 por vídeo **só para o número de vídeos do cenário-âncora** (300 / 1.200 / 6.000). O plano ampliou o número de vídeos para o cenário fraco (750 / 3.000 / 15.000) e manteve a coluna de custo antiga. Refeito: 300 × 0,20 = R$ 60 até 750 × 3 = **R$ 2.250**; 1.200 × 0,20 = 240 até 3.000 × 3 = **R$ 9.000**; 6.000 × 0,20 = 1.200 até 15.000 × 3 = **R$ 45.000**. O teto foi subestimado em 2,5 vezes nas três linhas.
- **Trecho 2 (seção 12.3):** "Menos de R$ 700 no primeiro mês, com as amostras."
- **Evidência:** a própria tabela soma até R$ 450 + US$ 24 (≈ R$ 138 a 5,73) + R$ 30 + R$ 500 = **≈ R$ 1.118**. Fora da tabela ficam: as provas pagas (US$ 3,6 a 5,1, seção 12.2, ≈ R$ 21 a 29), os depósitos de US$ 15 (seção 13, item 7) e o crédito de IA para o agente e a análise de vídeos — ESTADO.md (tabela "O que as chaves fazem de verdade") mostra Gemini **sem crédito** (erro 402) e Anthropic **sem saldo**; o plano escolhe Gemini (via R20 seção 5) e o "Claude Agent SDK" (seção 10) sem pedir esse depósito nem tratar a regra do CLAUDE.md "Sem cobrança extra do Claude".
- **Por que bloqueia:** muda custo apresentado ao dono, que tem pouco caixa (VISAO seção 5).
- **Conserto:** refazer a coluna da 4.2 (ou usar R$ 0,20 a 1,50 dos formatos baratos e dizer isso); refazer o total da 12.3 com todos os itens (incluir provas, depósitos e crédito de IA); dizer de onde vem o dinheiro do agente (plano grátis do Gemini só para vídeo público, ou modelo local) e acrescentar a decisão correspondente na seção 13.

### B3. Risco de direito autoral do próprio formato 1 escondido
- **Trecho:** seção 5.5 trata só da **fala** ("a fala do especialista é obra dele… a máquina reescreve o roteiro"); seção 11 recusa "reaproveitar as cenas do produto do vídeo de outro afiliado" por ser reprodução (art. 29).
- **Evidência:** R20 seção 6.2, "Ponto de atenção para a visão do produto": quando o vídeo final ainda carrega o movimento e as cenas do vídeo de terceiro, "juridicamente é adaptação de obra alheia, não modelagem de ideia"; usar o vídeo de terceiro como "guia de movimento" é "zona cinzenta" e pede advogado (item ⚖️ a). O formato 1 é exatamente isso: "o nosso personagem com a atuação de um vídeo real" (plano, seção 5.1, linha 10). Hoje a receita também reaproveita a **gravação** da voz original convertida pelo Seed-VC (R15 seção 8.3).
- **Por que bloqueia:** é o formato que o plano chama de "diferencial técnico" e que entra na máquina na fatia 5; o dono decide a ordem (decisão 1) sem saber deste risco. Também há incoerência: recusa cenas de terceiros no formato 5 e aceita a atuação de terceiros no formato 1 sem dizer por quê.
- **Conserto:** acrescentar à seção 5.5 e à tabela da seção 11 o risco do "guia de movimento" com a fonte (R20 seção 6.2); pôr esse ponto como primeira pergunta da consulta jurídica (decisão 10) e no "efeito" da decisão 1; dizer qual é o caminho limpo enquanto o advogado não responde (fonte própria: "transformar o próprio vídeo", ator contratado, ou vídeo licenciado).

### B4. A "primeira venda" depende de uma conta que ainda não existe
- **Trecho:** seção 12.1, fatia 1 "Primeira venda… cerca de 2 semanas"; seção 1, item 10; seção 13, decisão 2 (piloto com a amiga, nota 90).
- **Evidência:** para receber comissão do TikTok Shop BR a conta precisa de cerca de 1.000 seguidores (R19 seção 1.1 e 7.1; R21 seção 1.2; R23 linha 446, "1.000 seguidores e um post nos últimos 30 dias"). Conta nova leva 3 a 6 semanas até o primeiro real (R19 seção 7.1). O plano só resolve isso com a conta da amiga — uma terceira pessoa que ainda não foi consultada — e põe o "kit de conta" na **fatia 3**. Nada no plano manda criar as contas próprias já, para o relógio dos 1.000 seguidores começar a correr. O plano também não diz o risco para a conta da amiga: vídeos de IA em volume numa conta que já vende expõem essa conta a "não original" e "quase idêntico" (R20 seção 6.3: 6 violações em 90 dias tiram a permissão de venda; R19 seção 3.3).
- **Por que bloqueia:** muda quando entra dinheiro, que é o critério do próprio plano ("meu foco é ganhar dinheiro", VISAO seção 0). O dono vai ler "primeira venda em 2 semanas", e a seção 4.2 diz "os primeiros 30 a 60 dias são de aprendizado".
- **Conserto:** (a) tarefa do dono para a semana 1: criar 1 projeto com 2 ou 3 contas próprias à mão (lista simples da R21 seção 1.3, sem esperar o kit da fatia 3) e começar a postar o formato 1 para crescer a conta; (b) dizer o plano B se a amiga não topar e pôr "pacotes para lojistas" (nota 75, 1 a 3 semanas) como caminho de caixa em paralelo, já na fatia 1; (c) dizer o risco para a conta dela e que o acordo precisa de regras escritas (limite por dia, variação real, quem responde); (d) renomear a fatia 1 para algo como "Primeiros vídeos postados" e dar o prazo honesto do primeiro real.

### B5. Idioma e voz "com boca na tela" vendidos como variação barata, sem dizer que o caminho barato foi reprovado no olho
- **Trecho:** seção 5.3 ("Voz ou idioma com a boca aparecendo: R$ 0,25 a 0,50"); seção 6.3 ("cada idioma custa voz, boca e legenda: cerca de R$ 0,25 a 0,40 por vídeo de 20 segundos").
- **Evidência:** esse custo vem do corretor de boca TBDub (R22 seção 6, ramo B; R23 linha 795 "TBDub/TaoMate"). A R15 seção 8.2 mediu: os corretores "acertam o som, mas desenham uma boca diferente da atuação original e deixam marca visível"; decisão 8.4: "baratear… não por corretor". A R24 seção 4.4 avisa: "se cada idioma precisar regerar o vídeo inteiro, a variação deixa de ser barata". O plano só reconhece o problema na seção 5.5, para o roteiro reescrito, e não liga as duas coisas.
- **Por que bloqueia:** muda custo e qualidade de um pedido explícito do dono (idiomas com o mesmo personagem).
- **Conserto:** marcar esses números como "custo só se a P4 aprovar a boca nova"; mostrar o custo alternativo (regerar a pessoa: custo cheio, R$ 0,60 a 1,60 por variação, R22 ramo G); dizer que idioma com rosto fica de fora até a P4 passar no medidor e no olho do dono.

### B6. Evidência fora de contexto ou com a marca errada, inclusive no argumento da decisão principal
Cada item precisa ser corrigido no texto (todos mudam o que o dono decide ou a confiança que ele dá ao número):
1. Seção 3, motivo 2: "**Você já aprovou o nível do especialista**". O dono disse "ficou bom, estamos num nível muito melhor" (VISAO seção 0) e não deu nota; a régua dele é "nota 8+" (VISAO seção 7, item 1); R22 seção 9.1 registra "nota do dono ainda < 8"; o vídeo integrado **não passou** no critério de boca (R15 seção 11.3; ROTEIRO, rodada 5). Conserto: "você achou bom e não deu nota; o critério de boca ainda não passou", e trocar o argumento para a regra da seção 0 da VISAO, que vale por cima da seção 7.
2. Seção 5.4: "Metade do efeito **de um vídeo** acontece nos 2 primeiros segundos 📊". R23 seção 2 (linha 117): é de **anúncio** e mede **lembrança**, "não venda".
3. Seção 5.4: gancho de preço "o que mais aparece entre os vencedores na maior base publicada". R23 linha 38: base de 550 mil **anúncios pagos** (Motion), não vídeos de afiliado orgânico.
4. Seção 5.4: "De 9 a 20 segundos… não perde venda para vídeo mais longo 📊". R23 linha 291: dados dos **EUA** (Hubfluence), e abaixo de 15 s vendeu **menos** por mil visualizações (US$ 120 contra 129 a 134).
5. Seção 5.4: "carrossel… não entra como vídeo vendável do TikTok Shop 📊". R22 seção 7 e 1: fonte secundária [V2], regra dos **EUA**; versão brasileira não confirmada.
6. Seção 2.2: "Gerar… R$ 3,63 📊". R15 seção 9.1 marca R$/min como 🧮 (tempo medido × preço da hora).
7. Seção 5.1: mascote "R$ 0,30 a 2,80 por 20 s 🧮" e receita curta "como o 5": nenhum dos dois está no R22; são cópias de outros formatos. Marcar 💭.
8. Seção 4.1, "Kwai como foco (regras não confirmadas)": o motivo da R19 seção 7.2 é reputação (central do criador mandou divulgar apostas ilegais, nota 30), não falta de confirmação.

---

## MELHORIAS NÃO BLOQUEADORAS (em ordem de valor)

1. **Prazo da fatia 1.** A R24 seção 8.3 estimou 2 semanas para um escopo menor (sem formatos novos, e depois da "fatia 0" de qualidade). O plano acrescenta três formatos, Oferta, Conta e métricas e mantém 2 semanas. O ROTEIRO dá 4 a 5 dias só para a fila em lote (SPEC-009) e 3 a 4 para revisão e publicação (SPEC-011), numa máquina em que a suíte de testes leva 10 a 15 min. Ou cortar a fatia 1 para "formato 1 + lote de 10 + pasta pronta + métricas digitadas", ou dar 3 a 4 semanas.
2. **Regra dos 3 segundos de movimento.** R22 seções 1 e 5.2: vídeo vendável precisa de pelo menos 3 s de movimento real; Ken Burns sobre foto "provavelmente conta como foto parada". O formato 1 diz "vídeo **ou** fotos reais": exigir pelo menos um clipe real por vídeo de loja.
3. **Música no TikTok Shop.** R21 seção 2.1 e R22 seção 8.3: conta comercial só usa a Biblioteca de Música Comercial; ACE-Step no TikTok Shop é zona cinzenta. O formato "texto + música" depende disso; dizer qual música vai em cada rede.
4. **Agenda da primeira semana, mastigada.** O dono pediu "mastigado". Falta uma lista dia a dia: falar com a amiga, criar contas, escolher 3 a 5 produtos, pedir material ao vendedor, depósitos, o que eu (Claude) entrego em cada dia.
5. **Critério de parada da R19.** Resumo, item 15: se no fim do mês 2 a comissão por mil ficar abaixo de R$ 2, trocar nicho ou formato antes de aumentar volume. Não está no plano.
6. **Quantas contas cada meta pede.** 300 a 750 vídeos por mês com 1 a 3 por conta por dia = 4 a 25 contas, cada uma precisando de ~1.000 seguidores para vender. Pôr esse número na seção 4.2: é o que de fato trava.
7. **Fundo gerado na fatia 1.** "Roupa dobrada" usa fundo gerado (R22 seção 9.1, IB), mas a sessão de placa só entra na fatia 2. Dizer qual ferramenta faz o fundo na fatia 1 (imagem por API, já existente, ou banco livre) e o custo real disso.
8. **Decisão 4 ambígua.** Duas recomendações com notas 80 e 85; o dono não sabe qual é a sua. Escolher uma.
9. **Shein** foi citada pelo dono (VISAO seção 0) e não aparece no plano; R19 não conseguiu confirmar o programa. Dizer isso na seção 14.
10. **Qualidade ao lado do custo.** CLAUDE.md: "toda recomendação de modelo mostra qualidade e custo por minuto aprovado lado a lado". As tabelas 2.3 e 5.1 mostram só custo por peça; a R22 seção 9.1 tem a coluna "Qualidade esperada" — trazer.
11. **Formato 1 contra a régua do dono.** Mesmo no cenário barato, 1 min externo ≈ R$ 3,65 + 30% de refações ≈ R$ 4,75 por minuto: acima de "R$ 2" e no limite do "3 a 4 se maravilhoso". Dizer isso com todas as letras.
12. **Jargão.** "API" aparece mais de 15 vezes sem explicação; "mediana", "quartil de cima", "link rastreado" também. Meia linha na primeira vez.
13. **Câmbios diferentes.** O plano declara R$ 5,73, mas herda números a 5,40 (R20: R$ 280 e R$ 1.370), 5,50 (R19: R$ 0,25 por mil) e 5,70 (R24). Avisar ou refazer.
14. **Chatterbox na prova de voz.** R23 linha 562: "aposentado em ago/2026" e com marca d'água sempre ligada. Dizer ou trocar.
15. **Nível 0 da inteligência.** R20 recomenda 2 semanas e subir quando "a fila de sugestões provar que gera vídeo postado"; o plano diz 2 a 4 semanas e "quando houver a primeira comissão". Pode ser decisão do líder, mas precisa dizer que mudou e por quê.
16. **Trava de terceiros no motor.** CLAUDE.md: provas com vídeo de terceiros em serviço de fora não rodam pelo motor até a SPEC-017 trazer a chave por projeto. A fatia 5 põe o formato 1 no motor sem citar essa dependência.
17. **"Transformar o próprio vídeo"** aparece como caminho pronto (seção 5.5), mas a SPEC-019 foi reprovada (ESTADO item 7.4; ROTEIRO).
18. **Custo do formato 1 com a mesma base em todas as linhas.** A linha "1 min externa hoje ≈ R$ 8,20" exclui o fundo (3,63 + 1,39 + 4 × 0,80 = 8,22; com fundo 8,57), e a linha "barata ≈ R$ 3,65" o inclui (1,86 + 1,39 + 0,04 + 0,35 = 3,64). O de 15 s exclui de novo. Usar uma base só e citar também o tempo fixo de sessão (6 min, R15 seção 1) e a ampliação.

---

## CONFERÊNCIA DOS NÚMEROS (47 itens)

| # | Afirmação do plano (seção) | Fonte | Resultado |
|---|---|---|---|
| 1 | Concorrentes cobram R$ 10 a 94 por minuto 🧮 (1) | R24 resumo 13, 6.3 | confere |
| 2 | Meta do dono 2,5 a 47 vezes mais barata (1) | R24 6.3 (10/4 = 2,5; 94/2 = 47) | confere |
| 3 | R$ 6,1 mil de comissão; vídeo de 9 s com 70% (1) | R19 6.1 (51,8 ÷ 74,5) | confere |
| 4 | ~5% passam de 10× a mediana (1) | R23 linha 47 e 514 (amostra viral.app) | confere |
| 5 | 45 vídeos para 90% de chance 🧮 (3) | R23 linha 48; refeito 1 − 0,95⁴⁵ = 0,90 | confere |
| 6 | 1 a 3 vídeos por dia por conta 💭 (1) | R21 resumo 10 | confere |
| 7 | Custos por peça: montagem R$ 0,01–0,40; manequim 0,15–1,60; produto na mão 0,50–1,00 (1, 2.3) | R22 9.1 | confere |
| 8 | Depósitos US$ 10 RunPod + ~US$ 5 Vast (1, 13) | TAREFAS linhas 20 e 56–59 | confere |
| 9 | Provas somam US$ 3,6 a 5,1 (1, 12.2) | R22 9.2 (2,6–3,1) + voz 1–2; refeito 0,71+1,16+1+0,60+0,15 = 3,62 e 0,90+1,16+2+0,90+0,15 = 5,11 | confere |
| 10 | Gerar R$ 3,63/min 📊 (2.2) | R15 9.1 marca 🧮 | **não confere a marca** |
| 11 | Vast R$ 1,86/min 🧮 (2.2) | R15 9.1 | confere |
| 12 | Recorte R$ 1,39/min 🧮 (2.2) | R15 10 (SAM + BiRefNet 1024) | confere |
| 13 | Imagem-base R$ 0,80 📊 (2.2) | R15 seção 1 (US$ 0,14 × 5,73) | confere |
| 14 | Fundo com vida R$ 0,35 por cenário (2.2) | R15 9.2 | confere |
| 15 | 1 min externa hoje ≈ R$ 8,20 (2.2) | refeito: 8,22 sem fundo; 8,57 com | parcial (base diferente das outras linhas) |
| 16 | 1 min externa barata ≈ R$ 3,65 (2.2) | refeito: 3,64 com fundo e imagem a R$ 0,01 | parcial (inclui o fundo que a linha "hoje" exclui) |
| 17 | 1 min interna R$ 6,80 / 2,30 (2.2) | refeito 6,83 / 1,90–2,26 | confere |
| 18 | 15 s externa R$ 2,90 / 1,00 (2.2) | refeito 2,86 / 0,83–1,02 sem fundo; 3,21 / 1,18–1,37 com | parcial |
| 19 | Vídeo feito por pessoa R$ 100 a 250 📊 (2.3) | R22 resumo 14 [V2] | confere (fonte secundária) |
| 20 | Notas da ordem de ataque 82/75/70/65/55/50/40/35 (4.1) | R19 7.1 e 7.2 | confere |
| 21 | Primeiro real por fonte (3–6 sem., 1–3 sem., etc.) (4.1) | R19 7.1 e 7.2 | confere |
| 22 | Kwai fora por "regras não confirmadas" (4.1) | R19 7.2: motivo é apostas ilegais | **não confere** |
| 23 | YouTube Shorts ~R$ 0,25 por mil 🧮 (4.1) | R19 6.2 | confere |
| 24 | R$ 5,55 por mil; cenário fraco 40% (4.2) | R19 6.1 e 6.2 | confere |
| 25 | Visualizações 0,9–2,3 / 3,6–9 / 18–45 milhões (4.2) | refeito 5.000/5,55 = 0,90; 5.000/2,22 = 2,25; etc. | confere |
| 26 | Vídeos 300–750 / 1.200–3.000 / 6.000–15.000 (4.2) | refeito (2,25 mi ÷ 3 mil = 750) | confere |
| 27 | Custo R$ 60–900 / 240–3.600 / 1.200–18.000 (4.2) | refeito: tetos 2.250 / 9.000 / 45.000 | **não confere** |
| 28 | Notas dos nichos 85/80/75/70/70/60/50/15 (4.3) | R19 4 | confere |
| 29 | Dificuldades 10–20, 25, 25, 15, 55, 65, 75, 65 (5.1) | R22 1 | confere |
| 30 | Mascote e receita curta com custo 🧮 (5.1) | não estão no R22 | **marca errada** (é 💭) |
| 31 | 36–54% do texto inventado; melhor 56/100 📊 (5.2) | R22 3.1 | confere |
| 32 | Tabela de variações (5.3) | R22 6 (ramos A–G) | confere, exceto o item 33 |
| 33 | Voz/idioma com boca R$ 0,25–0,50 (5.3) | R22 6: R$ 0,35–0,50 via TBDub; R15 8.2 reprova o corretor a olho | parcial (piso e qualidade) |
| 34 | Metade do efeito "de um vídeo" nos 2 s 📊 (5.4) | R23 linha 117: anúncio, lembrança | **não confere (contexto)** |
| 35 | Gancho de preço no topo da maior base (5.4) | R23 linha 38: anúncios pagos | parcial (contexto) |
| 36 | 9–20 s não perde venda 📊 (5.4) | R23 linha 291: EUA; < 15 s vende menos | parcial (contexto) |
| 37 | Carrossel não é vendável no TikTok Shop 📊 (5.4) | R22 7 [V2], regra dos EUA | parcial (marca e país) |
| 38 | Mix 40% corpo / 40% rosto / 20% editorial (5.4) | R23 linha 56 | confere |
| 39 | Idioma R$ 0,25–0,40 por 20 s 🧮 (6.3) | R23 linha 796 | confere o número; ver B5 |
| 40 | Hierarquia nota 90; ideia do dono 55 (6.1) | R24 resumo 6 e linha 265 | confere |
| 41 | Análise US$ 0,001–0,009 por vídeo; ~R$ 18 por mil (7.1) | R20 5.3 | confere |
| 42 | Inteligência R$ 0 / ~280 / ~1.370 por mês (7.1) | R20 7.5 (câmbio 5,40) | confere |
| 43 | 86 milhões de contas falsas num trimestre 📊 (7.2) | R24 7.1 | confere |
| 44 | Contas à mão 10 min / 25–40 min 💭 (7.2) | R21 1.3 | confere |
| 45 | Postagem US$ 0–24 / 24–50 / 147–200 (7.3) | R21 4.3 e 8 | confere |
| 46 | Fatia 1 em ~2 semanas 💭 (12.1) | R24 8.3: 2 semanas para escopo menor | parcial |
| 47 | Primeiro mês "menos de R$ 700" (12.3) | soma da própria tabela ≈ R$ 1.118 | **não confere** |

Conferem também, sem linha própria: Instagram tira das recomendações desde 02/12/2026 (R21 6.1); guia do CONAR 2026 (R21 6.2); Anvisa 21/07/2026 (R24 7.1); voz R$ 0,02–0,10 por minuto e fases US$ 1–2 / 8–12 (R23 linhas 72 e 795–796); regras 24 h / 72 h / 7 dias e "40 a 60 vídeos" (R23 linhas 541–545); saldo RunPod US$ 4,36 (ESTADO, "Contas e saldos").

**"Já existe" (seção 2.1) contra ESTADO, ROTEIRO e código:** motor, painel, catálogo e trava, juiz do quadro (SPEC-008, 91), mineração só no YouTube, legenda, câmeras e som, narração e dublagem sem boca, ficha construída e não gerada, receita do especialista só na bancada (não há provedor de placa alugada em `fabrica/providers/`), SPEC-009/011/017 aprovadas e não construídas — **tudo confere**.

---

## O QUE O PLANO FAZ BEM (com evidência)

- A estrutura Projeto → Ofertas/Contas → Campanha → Lote → Vídeo-base → Variações segue a R24 seção 4 e encaixa no que existe (`Project`, padrões da SPEC-016, receitas).
- As recusas (robô de contas, sósia, "Dr." de IA, cenas de terceiros, mudança invisível, depoimento inventado) têm fonte e alternativa prática na seção 11, conferidas na R21 seções 1 e 5, na R23 seção 4, na R19 seções 3 e 5 e na R20 seção 6.
- A regra do produto idêntico (pixels reais colados de volta + conferência do rótulo) é a leitura correta da R22 seção 3.
- O custo dos formatos novos vem com o aviso "nenhum destes foi medido por nós" (seção 2.3) e as provas pagas têm pergunta, custo e "uma pergunta por sessão".
- A seção 14 lista com honestidade o que a cota de pesquisa não confirmou.
- A seção 15 mapeia cada pedido do dono a uma seção.

---

## PRÓXIMA AÇÃO

Um conserto único para B1 a B6 (e, se possível, as melhorias 1 a 6); depois, um juiz **novo** confere só o conserto (PROTOCOLO seção 3). Nenhum gasto é necessário para consertar.

**Confiança:** alta nas contas refeitas e nas citações (todas abertas no repositório). Média na leitura do R23, lido por busca dirigida e não de ponta a ponta. Não avaliado: se as estimativas de prazo das fatias 2 a 6 são críveis (dependem de SPECs que ainda não existem).
