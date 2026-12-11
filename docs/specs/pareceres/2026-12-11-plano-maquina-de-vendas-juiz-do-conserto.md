# Parecer do juiz do conserto — `docs/PLANO-MAQUINA-DE-VENDAS.md`, versão 2

**Data:** 2026-12-11 · **Juiz:** agente novo, só leitura, sem acesso à conversa de quem escreveu · **Régua:** `docs/PROTOCOLO.md` seção 3 (presume falha até prova; aprova com nota ≥ 90 e nenhum bloqueador aberto; o juiz do conserto confere se cada bloqueador foi fechado e se o conserto abriu problema novo).
**Lido:** CLAUDE.md, PROTOCOLO (seções 2 e 3), VISAO-DO-DONO (seções 0 a 9), os dois pareceres da versão 1, o plano versão 2 inteiro, R15 (seções 1, 8 a 11, por busca dirigida), R19 (tabela 7.1 e linhas citadas), R20 (5.3 e 6.2), R21 (1.2 e 5.3), R22 (resumo e 9.1), R23 (resumo e linhas citadas), R24 (7.1), ESTADO (saldos), ROTEIRO (tamanhos das SPEC-009 e 011). Sem pesquisa na web.

---

## NOTA: 84 / 100 — VEREDITO: REPROVADO

O conserto é bom e honesto: fecha os 6 bloqueadores do juiz e 15 dos 23 achados do time vermelho por inteiro; os outros 8 ficaram fechados em parte, nenhum ficou aberto. As contas que o juiz derrubou na versão 1 agora fecham. Ficam **quatro bloqueadores**, todos de texto e todos consertáveis em menos de uma hora, sem gasto:

1. o plano se contradiz sobre **quando** começa a construção da fatia 1 (é a decisão 1, a principal);
2. a venda a lojistas entra como receita na conta de 90 dias, mas o custo e o momento da **formalização** (contador, CNPJ/MEI, contrato do pacote) não entram em lugar nenhum;
3. dois números de dinheiro divergem (prejuízo de 90 dias no resumo × na tabela; arredondamento de contas na 4.3);
4. a conta das metas (4.2 e 4.3) continua apoiada na "média de 3 mil por vídeo" sem mostrar o cenário sem vídeo estourado, que o time vermelho pediu e que muda em até 6 vezes o número de vídeos e de contas.

**Aviso de processo (PROTOCOLO seção 3, "O laço"):** esta é a segunda reprovação com bloqueador. A regra manda **parar, trocar a estratégia e registrar**. Minha leitura: como os quatro bloqueadores são de texto, com o conserto exato escrito abaixo, a "troca de estratégia" razoável é aplicar estes consertos literalmente (sem reescrever outras partes) e registrar isso no ESTADO; não recomendo uma terceira rodada de juiz sobre o plano inteiro. A decisão de como cumprir a regra é do líder técnico, e precisa ficar registrada.

| Eixo | Peso | Pontos | Por quê (curto) |
|---|---|---|---|
| A. Cobertura do pedido | 20 | 17 | Quase tudo respondido e mapeado na seção 15; Shein e Facebook, que o dono citou, sumiram; meta de R$ 100 mil some da 4.3 |
| B. Fidelidade às pesquisas | 25 | 22 | 17 conferências: 13 conferem, 4 parciais (seção D) |
| C. Estratégia | 25 | 21 | Ordem certa (etapa 0, lojistas, congelados); contradição sobre a fatia 1; formalização fora do caminho da primeira venda |
| D. Honestidade | 15 | 13 | Cabeçalho no tempo certo, marcas corrigidas, riscos legais explícitos; "média de 3 mil" sem o cenário sem estouro; nota do lojista mudada sem dizer |
| E. Clareza para o dono | 10 | 7 | Agenda dia a dia boa; "mediana", "quarto de cima", "API", "LGPD", "ComfyUI" seguem sem explicação |
| F. Coerência com o projeto | 5 | 4 | Respeita dinheiro, terceiros, selo e Claude sem cobrança extra; o CLAUDE.md ainda diz "a prova de qualidade se faz primeiro no especialista", e o plano não avisa que isso muda |

---

## A. Tabela dos 29 itens

### Bloqueadores do juiz (J1 a J6)

| # | Item | Estado | Trecho da versão 2 que prova |
|---|---|---|---|
| J1 | Cabeçalho afirmava julgamento não feito | **fechado** | Linhas 5 a 11: "Versão 1 **reprovada**… Conferência do conserto por um juiz novo: resultado anotado no fim da seção 16"; seção 16: "Conferência do conserto por juiz novo: pendente." |
| J2 | Contas de dinheiro não fechavam; custos fora | **fechado** | 4.2 com tetos 2.250 / 9.000 / 45.000 (refeitos, conferem); 12.6 com depósitos, amostras, produção e IA; 2.3 com "Gente, por peça"; 7.1 "De onde sai esse crédito: do saldo da OpenAI"; decisão 10. (O custo de formalização é problema **novo**, B-N2.) |
| J3 | Risco de direito autoral do formato 1 escondido | **fechado** | 5.6 inteira ("A atuação usada como guia de movimento… adaptação de obra alheia ou… zona cinzenta"); linha nova na seção 11; decisão 7 (caminho A, 90) e decisão 11 (primeira pergunta ao advogado) |
| J4 | Primeira venda dependia de conta inexistente; sem plano B | **fechado** | 3.2 (caixa de 90 dias), 3.3 (marcos e parar no dia 45), 12.1 (etapa 0), 12.4 dia 2 (contas próprias), 12.5 item 5 (plano B), fatia 1 renomeada "Tirar o trabalho braçal" |
| J5 | Idioma e voz com boca vendidos como baratos | **fechado** | 5.4: "**hoje, custo cheio (regerar a pessoa).** Os corretores… deixaram marca no rosto (R15 seção 8.2). Só vira variação barata se a prova P4 passar"; 6.3 "Com rosto, depende da prova P4" |
| J6 | Evidência fora de contexto e marcas trocadas (8 itens) | **fechado** | 2.4 "Não deu nota, e o meu critério de boca ainda não passou"; 5.5 "dado de anúncio, não de venda orgânica", "maior base publicada, que é de anúncios pagos", "Nos EUA… abaixo de 15 segundos venderam um pouco menos", carrossel "fonte secundária; no Brasil não confirmei"; 2.2 R$ 3,63 🧮; 5.1 mascote e receita 💭; 4.1 Kwai "histórico de 'missões' de apostas ilegais" |

### Achados do time vermelho (V1 a V23)

| # | Item | Estado | Trecho que prova / o que falta |
|---|---|---|---|
| V1 | 90 dias no prejuízo; dinheiro parece vir antes | **fechado** | 1 item 3; 3.2 (três cenários, "comissão ainda demora de 30 a 45 dias"); 3.3 (marcos dia 14 a 90, parar no 45); links Shopee/ML desde o dia 1 (12.1). Número do resumo diverge da tabela: B-N3 |
| V2 | Quantas contas e de quem (CPF) | **em parte** | 4.3 (4 a 25 / 13 a 100 contas; regra do titular real); seção 14 (CPF). Falta: a meta **por conta** e a regra "nunca operada pelo mesmo aparelho ou login"; o texto "opera **ou aprova**" deixa a máquina operar a conta de terceiro |
| V3 | Piloto na amiga sem plano B nem acordo | **em parte** | 12.5 (acordo escrito antes, 1 vídeo a cada 2 dias, ela aprova e posta, plano B, opção "primeira cliente"). Falta no acordo: quem paga devolução e imposto e **o que acontece se a conta dela for punida** (o cenário "c" do achado, o mais caro) |
| V4 | Vídeo do vendedor exposto a "não original" | **fechado** | 5.2: "Amostra comprada e filmada por nós (melhor)"; vendedor "usar só como apoio"; fatia 1 "conferência de trechos repetidos" |
| V5 | Variações e cadência acima do seguro | **em parte** | 5.4: "No máximo 3 variações do mesmo vídeo-base por conta, com 48 horas entre elas"; "Testar 45 vídeos… levaria de 15 a 45 dias"; 7.4 vencedor em reais. O time vermelho pediu 1 variação a cada 3 a 7 dias; o plano escolheu um teto mais frouxo sem dizer por quê e sem marca 💭 |
| V6 | "Sua voz" é IA | **fechado** | Seção 8: "a 'sua voz'… é a fala do Dr. Renan convertida por IA; ela conta como voz de IA"; vídeos de loja com "narração gravada ao vivo" |
| V7 | Atuação copiada no formato 10; "médico de fato" | **fechado** | 5.6 (caminhos A a D); 11 (linha nova); "personagem de IA sem jaleco, sem consultório, sem título e sem conselho de tratamento" |
| V8 | Fatia 1 subestimada; link rastreado | **em parte** | 12.2: 3 a 4 semanas com a conta do ROTEIRO (7 a 9 dias, confere); link rastreado congelado (7.4); "Placa alugada dentro do motor: **não existe**" (2.1). Não cortou o escopo (pedido: Oferta + 1 receita + pasta + planilha); a fatia 1 ainda tem 3 receitas, lote, revisão em lote e conferência de trechos |
| V9 | Custo real é o tempo de gente | **fechado** | 2.3 coluna "Gente, por peça" e parágrafo "O custo que mais pesa é o tempo de gente… R$ 1,30 a 2,00 por vídeo"; 1 item 10; 12.6 "Seu tempo" |
| V10 | Manequim/carrossel/produto colado; sem plano se P1/P2 falharem | **em parte** | "Se a prova P1 falhar" (5.2), "Se a prova P2 falhar" (5.3), coluna "Se falhar" (12.3), regra de fidelidade (5.3). Falta: critério **numérico** da P2 e quem julga (o texto diz só "cor e estampa fiéis") |
| V11 | Selo de IA pode ser desligado | **em parte** | 7.3: em conta de loja "o painel não ofereça desligar"; "Não há dado público sobre o efeito do selo". Falta: trava para todo conteúdo realista (pessoa, cena ou voz de IA), não só em conta de loja; medir conversão com selo |
| V12 | Parceria com profissional de saúde | **fechado** | 11: "tirei desta fase… Fica como serviço futuro, com o advogado do próprio profissional e só para conteúdo educativo" |
| V13 | Régua de R$ 5,55 frágil | **em parte** | 4.2: "é um mês, uma conta, um vídeo fora da curva, e o valor é antes de devoluções"; cenário fraco de 40%. Falta o pedido nº 1: a conta **com a mediana** (sem vídeo estourado). Ver B-N4 |
| V14 | Material real sem caminho prático | **em parte** | 5.2 tabela de origens e "prova de origem"; R$ 40 a 120 por produto. Falta o modelo de mensagem/autorização ao vendedor (o plano diz "pedir por mensagem" sem modelo; não está entre as entregas do dia 2) |
| V15 | Música por rede | **fechado** | 7.3 tabela "Música, por rede"; "um arquivo por rede" na fase 1 e na fatia 1 |
| V16 | Orçamento das provas sem folga | **em parte** | 12.3: "Sessões falham… 3 de 4 sessões deram errado. **Teto pedido: US$ 8**" (≈ 1,6 × o máximo). Faltam a regra "sessão só em lote", o custo de partida somado ao custo por peça e a tarefa "ferramenta do Vast.ai antes do depósito" (a decisão 6 pede US$ 5 no Vast.ai, e a bancada só tem RunPod) |
| V17 | Cabeçalho dá processo como feito | **fechado** | igual a J1 |
| V18 | Imposto e acordo antes | **fechado** | decisões 11 e 12 ("30 minutos antes da primeira venda a lojista e do acordo"); 12.5 item 1. (O custo disso não está em lugar nenhum: B-N2) |
| V19 | "Você já aprovou o nível" | **fechado** | 2.4 |
| V20 | R$ 10 a 94 só vale para o especialista | **fechado** | 1 item 1: "Nos formatos simples de produto essa vantagem de preço é pequena" |
| V21 | LGPD | **fechado** | 7.1: "guarda só dados públicos necessários, por 90 dias 💭 (LGPD)" |
| V22 | Idiomas sem fonte de renda | **fechado** | 6.3: "Cada idioma precisa de uma fonte de renda definida antes de gastar com ele" |
| V23 | Cadência acima da pesquisa | **fechado** | 7.3: "conta nova, 1 a 2 vídeos por dia; no máximo 3; 4 ou 5 só depois de 30 dias sem nenhum aviso" (confere com R21 l.228) |

Resumo: **J: 6 de 6 fechados. V: 15 fechados, 8 em parte, 0 abertos.** Os 3 cortes do time vermelho: cortes 2 e 3 adotados; o corte 1 ("cortar a construção antes do primeiro teste") está dito como adotado na seção 16, mas o próprio plano começa a fatia 1 no dia 6 (B-N1).

---

## B. Contas refeitas

| Seção | Conta | Resultado |
|---|---|---|
| 2.2, externa 1 min | 3,63 + 1,39 + 4 × 0,80 = 8,22; barata 1,86 + 1,39 + (4 × 0,01 a 4 × 0,10) = 3,29 a 3,65 | **fecha** |
| 2.2, interna 1 min | 3,63 + 3,20 = 6,83; 1,86 + 0,04 a 0,40 = 1,90 a 2,26 | **fecha** |
| 2.2, 15 s externa | 3,63/4 = 0,91; 1,39/4 = 0,35; 2 × 0,80 = 1,60 → 2,86; barata 0,47 + 0,35 + 0,02 a 0,20 = 0,84 a 1,02 | **fecha**; base agora é a mesma nas três linhas (sem fundo, que vem à parte) |
| 2.2, marcas | 3,63 e 1,86 🧮 (R15 l.209), 0,80 📊 (US$ 0,14 medido × 5,73), 0,01 a 0,10 💭 | **certas** |
| 3.2, pessimista | receita 0 − gastos 350 a 1.000 = −350 a −1.000 | **fecha**; mas o resumo (seção 1, item 3) diz "de R$ 250 a 1.000": **não bate** (B-N3) |
| 3.2, provável | receita (0 a 300) + (500 a 1.500) = 500 a 1.800; − gastos 350 a 800 → −300 a +1.450 | **fecha na aritmética**. Problemas: o piso de R$ 500 supõe que **pelo menos um lojista compra** em 90 dias, e os gastos não incluem contador, formalização nem contrato (B-N2). A coluna "Bom" não tem marca (deveria ser 💭) |
| 4.2 | 5.000 ÷ 5,55 = 0,90 mi; 5.000 ÷ 2,22 = 2,25 mi; ÷ 3 mil = 300 a 750; × 0,20 a 3 = 60 a 2.250. Idem 20 mil (240 a 9.000) e 100 mil (1.200 a 45.000) | **fecha**. Marca 📊🧮 certa; a "média de 3 mil" é 💭 e está marcada, mas falta o cenário sem estouro (B-N4) |
| 4.3 | 300 ÷ 90 = 3,3 → 4; 750 ÷ 30 = 25; 1.200 ÷ 90 = 13,3 → **14**; 3.000 ÷ 30 = 100 | **não fecha** numa célula: "13 a 100" deve ser "14 a 100" (B-N3). A meta de R$ 100 mil, que está na 4.2, falta na 4.3 (67 a 500 contas 🧮) |
| 12.3 | 0,71 + 1,30 + 1 + 0,60 = 3,61; 0,90 + 1,30 + 2 + 0,90 = 5,10 | **fecha** (US$ 3,6 a 5,1). Teto de US$ 8 cobre um fator de repetição de 1,6 sobre o máximo |
| 12.6 | US$ 15 × 5,73 = R$ 85,95 ≈ 86; 86 + 200 = 286 ≈ 290; 86 + 500 = 586 ≈ 590 | **fecha**. Depósitos (US$ 15) + saldo (US$ 4,36) = US$ 19,36 cobrem o teto das provas (US$ 8) e a produção (R$ 1 a 25). Falta o contador (decisão 12 manda consultar antes da primeira venda a lojista, que a agenda põe nas semanas 1 a 3): B-N2 |
| 1 item 10 e 2.3 | 60 vídeos × 4 a 6 min = 4 a 6 h; 4 a 6 min × R$ 20/h = R$ 1,33 a 2,00 | **fecha** |
| Formato 10 contra a régua do dono | barata externa 3,29 a 3,65 + 30% de refações = R$ 4,28 a 4,75 por minuto | o plano não escreve essa soma; fica **acima** de "R$ 3 a 4 se maravilhoso" (melhoria 3) |

---

## C. Problemas novos criados pelo conserto

1. **Contradição sobre a construção (bloqueador B-N1).** Seção 1 item 4: "Só depois se constrói, e só o que a prática mostrar que dói". 3.1 item 4: "Duas semanas à mão mostram o que vale automatizar primeiro". 12.2: "cada uma só começa se a anterior mostrou valor". Mas a decisão 1 recomenda "construir a fatia 1 **em paralelo** (90)" e a agenda 12.4, dia 6, diz "começo a fatia 1". A seção 16 diz que o corte 1 do time vermelho foi "adotado". O dono vai aprovar a decisão 1 lendo duas coisas opostas.
2. **Formalização fora da conta e fora da agenda (bloqueador B-N2).** A venda a lojistas é a fonte nº 1 e entra como receita no 3.2. A R19 (l.321) diz que ela pede "CNPJ simples em 30–60 dias; contrato-modelo (advogado)". O plano: (a) não põe custo de contador, de CNPJ/MEI nem de contrato no 3.2 nem no 12.6; (b) a decisão 12 manda falar com contador "antes da primeira venda a lojista", mas nenhum dia da 12.4 tem essa tarefa; (c) a decisão 11 põe o "contrato do pacote" como **3ª pergunta** de uma consulta que só acontece "antes de publicar qualquer vídeo de especialista feito sobre a atuação de terceiros", ou seja, depois da venda; (d) a 4.1 diz que o risco do lojista "contrato resolve", e o dia 2 entrega só "modelo de mensagem para lojistas e de acordo para a parceira", sem contrato do pacote.
3. **Números que divergem (B-N3):** resumo "R$ 250 a 1.000" × tabela "−R$ 350 a −1.000"; "13 a 100" × conta 14.
4. **Nota do lojista mudada sem dizer.** A 4.1 tem o título "Ordem de ataque (R19)" e dá 80 ao lojista; a R19 (l.321) dá 75. A decisão 3 dá 85 à mesma coisa. Pode ser decisão do líder, mas precisa dizer que mudou e por quê (não bloqueia: muda a ordem de leitura, não o dinheiro).
5. **Agenda com prova impossível no dia 3.** 12.4 dia 3: "Prova P1 ou P2 (a que não depender das amostras)". A P1 precisa de "um vídeo nosso de mãos com um produto de rótulo" (depende das amostras); a P2 precisa de "três peças (estampada, plus size, vestido)" com fotos reais, e o plano não diz de onde vêm (as amostras são de casa e cozinha). As duas dependem de material que não existe no dia 3.
6. **Crédito de IA com preço de outro serviço.** 7.1: "Ler um vídeo vencedor custa de US$ 0,001 a 0,009 🧮… do saldo da OpenAI". Esse preço é do Gemini Flash-Lite lendo vídeo e áudio direto (R20 l.23 e l.206); a OpenAI não tem preço calculado na R20. São centavos, mas a base está trocada.
7. **CLAUDE.md desatualizado frente à decisão principal.** CLAUDE.md: "A prova de qualidade se faz primeiro neste tipo de vídeo (pessoa falando de perto), não em casos laterais." O plano (decisão 5 do resumo) para de afunilar o especialista. A VISAO seção 0 vale por cima, então não há violação, mas o plano deveria dizer que, aprovada a decisão 1, o CLAUDE.md será ajustado; senão o próximo chat lê a regra antiga.
8. **Serviço pago como saída de produção.** 5.3: "A outra saída é um serviço pago de provador, cerca de R$ 0,86 por vídeo de 10 segundos… vira uma decisão sua". O CLAUDE.md admite serviço pago por vídeo só como régua. Não é a faixa Kling/Seedance (R$ 0,86 por 10 s em 480p, R22 l.134), mas o plano deveria dizer que isso é exceção à regra e que o preço é em 480p.
9. **Pedidos do dono que continuam sem resposta.** **Shein** (VISAO seção 0 cita duas vezes como loja e como fonte de renda): não aparece no plano, nem na seção 14 (a R19 l.50 diz "não consegui confirmar"). **Facebook**: citado pelo dono, ausente (a 7.3 fase 2 lista TikTok, Instagram, YouTube, X e Threads). Já era a melhoria 9 do juiz.
10. **Algo que o dono pode ler como garantia.** 3.2 "Provável: −R$ 300 a +R$ 1.450" sem dizer que o lado positivo depende de vender pacotes; o dono lê "o provável é lucro". Consertado junto com B-N2 (frase abaixo).

Nada no conserto contradiz limite de dinheiro, AutoBrokers, segredos, testes sem publicação, ou a regra de vídeos de terceiros.

---

## D. Doze afirmações de fato conferidas (as que mais pesam em dinheiro ou risco)

| # | Afirmação da versão 2 | Fonte | Resultado |
|---|---|---|---|
| 1 | R$ 6,1 mil; vídeo de 9 s com 70% das vendas (1) | VISAO seção 0: 51,8 ÷ 74,5 = 69,5% | confere |
| 2 | ~5% passam de 10× a mediana; 45 vídeos para 90% (1, 3.1) | R23 l.47 e l.514; 1 − 0,95⁴⁵ = 0,90 | confere |
| 3 | R$ 3,63/min no RunPod e R$ 1,86 a US$ 0,71/h 🧮 (2.2) | R15 l.209 | confere |
| 4 | Boca 5,5 a 5,6 contra meta 6,0 (2.4) | R15 l.316-317 e l.334: 5,46 a 5,60 contra 5,98 | confere (arredondado) |
| 5 | Recorte R$ 1,39/min; fundo R$ 0,35 por cenário (2.2) | R15 l.273 (A40 a US$ 0,59/h) e l.232 | confere |
| 6 | Lojista nota 80 em "Ordem de ataque (R19)" (4.1) | R19 l.321: **75** | **não confere** (mudado sem dizer) |
| 7 | Carrinho pede ~1.000 seguidores, "relatos" (3.2) | R21 l.59: guias dizem 1.000, **outro 2.000, outro 5.000** | parcial: o plano omite os números maiores, que pioram o 3.2 |
| 8 | Shopee: 12 pontos sem selo, 15 perde comissão (regra de Singapura) (7.3) | R24 l.463-464; R22 l.13 | confere |
| 9 | Provador pago ~R$ 0,86 por 10 s (5.3) | R22 l.134: US$ 0,15 **em 480p** | parcial (resolução omitida) |
| 10 | Leitura por IA US$ 0,001 a 0,009, paga com saldo da OpenAI (7.1) | R20 l.23 e l.206: preço do **Gemini** | parcial (base trocada) |
| 11 | "7 a 40 minutos só para ligar"; "3 de 4 sessões deram errado" (12.3) | R15 l.19 (6 min), l.271 (7 min em "starting"), l.58 (LatentSync 3 de 4); R12 l.9 (40 min) | confere |
| 12 | Fila em lote e revisão somam 7 a 9 dias (12.2) | ROTEIRO l.182 (4 a 5) e l.198 (3 a 4) | confere |
| 13 | OpenAI ≈ US$ 5,77; RunPod US$ 4,36 (7.1, 12.3) | ESTADO l.52 | confere |
| 14 | Kwai fora por apostas ilegais (4.1) | R19 l.51 e l.336 | confere |
| 15 | Abaixo de 15 s, US$ 120 contra 134 (EUA) (5.5) | R23 l.44 e l.291 | confere |
| 16 | 3 s de movimento, regra de 23/05/2026, fonte secundária (5.2) | R22 l.64 [V2] | confere |
| 17 | Atuação como guia = adaptação ou zona cinzenta (5.6) | R20 l.24, l.223, l.261(a) | confere |

**13 conferem, 4 parciais/não conferem.** Nenhuma muda a direção do plano; a nº 6 e a nº 7 mudam o que o dono lê como ordem e como prazo.

---

## E. O dono consegue decidir e começar a primeira semana sem perguntar nada?

**Quase.** As 13 decisões têm recomendação, nota e efeito; a agenda 12.4 diz o que ele faz em cada dia; o custo do mês está somado. O que ainda o faria perguntar:

1. **"Começa a construir agora ou depois?"** (B-N1).
2. **"Preciso de CNPJ ou nota fiscal para vender o pacote de R$ 500? Quanto custa o contador? Que contrato eu mando ao lojista?"** (B-N2). O dia 3 manda abordar lojistas, e nenhum dia trata disso.
3. **"Quem são os 3 lojistas e onde eu os acho?"** A agenda diz "manda a mensagem a 3 lojistas", sem dizer onde procurar (vendedores dos produtos comprados? lojas do TikTok Shop/Shopee dos itens candidatos?). Basta o líder entregar a lista com os 10 produtos do dia 1.
4. **"Qual prova roda no dia 3?"** (problema novo 5).
5. **"Ponho o selo de IA num vídeo de filmagem real sem nada gerado?"** A etapa 0 usa filmagem própria + texto + música; a regra "selo ligado por padrão" e a de conta de loja não dizem o que fazer quando não há IA no vídeo.
6. **"A conta da Shopee Vídeo é criada quando?"** 12.1 manda postar na Shopee Vídeo; o dia 2 cria TikTok, Instagram e YouTube.
7. Termos sem explicação: "mediana", "quarto de cima", "API", "LGPD", "ComfyUI", "Full HD", "SAM".

Os itens 1 e 2 são bloqueadores; 3 a 7 são melhorias que tiram perguntas da semana 1.

---

## BLOQUEADORES QUE RESTAM (com o texto a trocar)

### B-N1. Contradição sobre quando a fatia 1 começa
- **Prova:** seção 1 item 4 e 3.1 item 4 e 12.2 (construir só depois da prática) × decisão 1 e 12.4 dia 6 (construir em paralelo, a partir do dia 6) × seção 16 ("Os 3 cortes do time vermelho: adotados").
- **Conserto (escolher um caminho e alinhar os quatro lugares).** Recomendo manter o paralelo, mas limitado, porque o tempo do líder não custa dinheiro ao dono:
  - Seção 1 item 4, trocar "Só depois se constrói, e só o que a prática mostrar que dói." por: **"Enquanto isso, eu começo só a parte da fatia 1 que já sabemos que vai doer (oferta, pasta pronta e planilha de números); o resto da fatia 1 espera o que as duas semanas mostrarem."**
  - 3.1 item 4, acrescentar ao fim: **"Por isso, nas duas primeiras semanas eu construo só oferta, pasta pronta e planilha; lote, revisão em lote e receitas novas esperam o dia 15."**
  - 12.4 dia 6, trocar "começo a fatia 1" por **"começo a parte mínima da fatia 1 (oferta, pasta pronta, planilha)"**.
  - Seção 16, trocar "adotados: etapa 0 à mão, pacotes a lojistas primeiro, lista de congelados" por **"adotados os cortes 2 e 3; o corte 1 em parte: a construção começa no dia 6, limitada a oferta, pasta pronta e planilha"**.

### B-N2. Formalização da venda a lojistas fora da conta e da agenda
- **Prova:** 3.2 conta R$ 500 a 1.500 de pacotes sem nenhum custo de formalização; 12.6 sem contador; decisão 12 manda consultar "antes da primeira venda a lojista" sem dia na 12.4; decisão 11 põe o contrato do pacote numa consulta condicionada ao especialista; R19 l.321 ("CNPJ simples em 30–60 dias; contrato-modelo (advogado)").
- **Conserto:**
  - 12.6, nova linha antes do total: **"Contador (30 minutos) e, se ele indicar, abrir MEI | R$ 0 a 300 💭 (pode ser grátis por orientação do Sebrae; o MEI tem uma taxa mensal fixa) — confirmar antes de vender"**, e o total vira **"cerca de R$ 290 a 890"**.
  - 3.2, linha "Gastos": incluir "contador e formalização" e subir o teto para **R$ 350 a 1.300** (pessimista) / **R$ 350 a 1.100** (provável), refazendo os saldos (pessimista −350 a −1.300; provável −600 a +1.450).
  - 3.2, frase nova abaixo da tabela: **"O lado positivo do 'provável' depende de vender pelo menos um pacote a lojista. Sem nenhum pacote vendido, o provável é prejuízo."**
  - 12.4 dia 2, coluna "Eu": acrescentar **"modelo simples de contrato do pacote (uma página: o lojista posta com selo de IA e responde pelo que anuncia; não é parecer jurídico)"**. Dia 3, coluna "Você": **"marca 30 minutos com um contador antes de fechar o primeiro pacote"**.
  - Decisão 11: tirar "(3) contrato do pacote de vídeos" da consulta condicionada e escrever **"O contrato do pacote não espera o advogado: sai do modelo de uma página do dia 2; leva-se ao advogado na primeira consulta."**

### B-N3. Dois números de dinheiro que divergem
- **Conserto:** seção 1 item 3, trocar "(de R$ 250 a 1.000 💭)" por **"(de R$ 350 a 1.000 💭, ou até 1.300 contando contador e formalização)"** (alinhar com o que ficar no 3.2 após B-N2). Seção 4.3, trocar "13 a 100" por **"14 a 100"** e acrescentar a linha **"R$ 100 mil | 67 a 500 | uma empresa com equipe"**.

### B-N4. Metas sem o cenário "nenhum vídeo estourou"
- **Prova:** 4.2 "Vídeos (média de 3 mil cada 💭)"; o time vermelho (achado 13) mostrou que, sem vídeo acima de 100× a mediana (chance de ~40% num mês de 60 vídeos), a média cai perto da mediana de 500. A 4.3 herda o mesmo número.
- **Conserto:** abaixo da tabela da 4.2, acrescentar: **"Se nenhum vídeo estourar, a média fica perto da mediana (cerca de 500 visualizações). Aí a meta de R$ 5 mil pede de 1.800 a 4.500 vídeos por mês e de 20 a 150 contas 🧮; a de R$ 20 mil, de 7.200 a 18.000 vídeos. É por isso que a meta grande depende de vídeos que estouram, que não dá para prometer."** (Contas: 5.000 ÷ 5,55 ÷ 500 = 1.802; 5.000 ÷ 2,22 ÷ 500 = 4.505; 1.800 ÷ 90 = 20; 4.500 ÷ 30 = 150.)

---

## MELHORIAS NÃO BLOQUEADORAS (em ordem de valor)

1. **Shein e Facebook** (pedidos do dono): uma linha na 4.1 "Shein: programa de afiliados não confirmado (R19); fica para a segunda rodada de pesquisa" e na seção 14; uma palavra na 7.3 sobre Facebook (Reels cruzado do Instagram ou fora).
2. **Agenda sem perguntas:** dia 1, o líder entrega com a lista de produtos **onde achar os 3 lojistas**; dia 3, dizer qual prova roda e com que material (P2 com as fotos de qual peça?); dia 2, incluir a conta da Shopee Vídeo; regra do selo para vídeo **sem** nada gerado.
3. **Formato 10 contra a régua do dono:** escrever em 2.2 que, com 30% de refações, o minuto barato fica em R$ 4,28 a 4,75, acima de "R$ 3 a 4 se maravilhoso"; e somar o tempo fixo de sessão (6 min, R15 l.19) e a ampliação ainda em aberto.
4. **Nota do lojista e do 1.000 seguidores:** dizer que a nota 80 subiu de 75 (R19) e por quê; acrescentar "alguns guias falam em 2.000 ou 5.000 seguidores" (R21 l.59) ao 3.2.
5. **Jargão, câmbio e detalhes herdados:** meia linha na primeira vez para "mediana", "quarto de cima", "API", "LGPD"; avisar que R$ 280 e R$ 1.370 (7.1) estão a R$ 5,40; Chatterbox na P3 está aposentado e com marca d'água (R23 l.562); a leitura de vídeo a US$ 0,001 a 0,009 é preço do Gemini; provador pago em 480p e como exceção ao CLAUDE.md; critério numérico da P2 escrito antes da sessão; acordo com a amiga dizendo o que acontece se a conta dela for punida; avisar que, aprovada a decisão 1, o CLAUDE.md será ajustado.

---

## O QUE O CONSERTO FEZ BEM

- Cabeçalho honesto e rastreável (linhas 5 a 11, seção 16).
- A seção 3 (caixa de 90 dias, marcos e "parar ou seguir" no dia 45) é o que faltava para um dono com pouco caixa.
- A 5.6 trata o risco legal do formato do especialista sem rodeio e dá um caminho limpo com a mesma tecnologia.
- As marcas 📊 🧮 💭 agora estão certas em todos os pontos que o juiz apontou.
- A 12.5 protege a conta da amiga e deixa o plano de pé sem ela.

## PRÓXIMA AÇÃO

Aplicar os textos de B-N1 a B-N4 literalmente (sem gasto, menos de uma hora), registrar no ESTADO que esta foi a segunda reprovação com bloqueador e como a regra do laço foi cumprida, e só então entregar o plano ao dono. As melhorias 1 e 2 valem ser feitas junto, porque tiram perguntas da primeira semana.

**Confiança:** alta nas contas (todas refeitas) e nas 17 conferências (todas abertas no repositório). Média na leitura da R22 e da R23, lidas por busca dirigida. Não avaliado: preço real de contador e MEI (sem pesquisa na web; marcado 💭), e se os prazos das fatias 2 a 6 são críveis.
