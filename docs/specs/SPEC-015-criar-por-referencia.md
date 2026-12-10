# SPEC-015 · Criar por referência (estilo Genjutsu)

**Estado:** implementada; H6, H7, H8 e H9 (versões) **parciais**; H10 feito e não medido (prova paga aberta) · **Aberta em:** 2026-12-10 · **Nível:** PAGO · **CRÍTICO** pelo `docs/PROTOCOLO.md` §2 (gasta dinheiro: centavos por quadro-chave pago, sempre pela trava do teto geral)

Orçamento da prova: **até US$ 0,30**. Gasto: **US$ 0,1026** (🧮 calculado: uso que a OpenAI informou × preço de tabela; não é o extrato — conferir no extrato).

Referência de produto: Higgsfield Genjutsu. A pessoa manda um vídeo e imagens de referência, escolhe "trocar um elemento" ou "manter só o movimento", escreve o que muda, vê o custo antes, gera várias versões e compara antes e depois arrastando uma barra.

## Resultado para o fundador

No painel, em **Novo trabalho**, aparece "O que você quer fazer?" com um cartão por receita. O principal é **"Refazer um vídeo com o meu personagem"**. Nele escolho o vídeo, o jeito de refazer (dois cartões), o personagem (com foto), as referências da biblioteca (roupa, cenário, objeto, com foto), escrevo a frase do que muda e digo quantas versões quero (1 a 4). À direita vejo **o custo antes de criar** ("até US$ X, cerca de R$ Y"), o que é de graça, o que é simulação e os avisos (modelo sem chave, teto curto). Depois de criar, a tela do trabalho mostra as versões lado a lado e uma **barra de arrastar** entre o original e o novo, no quadro-chave e no vídeo final (os dois vídeos tocam juntos; **hoje a barra no vídeo final só foi vista com vídeo simulado**, porque ainda não há modelo de vídeo).

**Hoje entrega só o quadro-chave novo; o vídeo com movimento por IA ainda não existe (sem modelo com chave) — no painel ele aparece como simulado.** O painel avisa isso em destaque na escolha e no custo. Também não funciona hoje: "várias versões" quase não variam (a OpenAI não aceita semente; as duas versões da prova saíram quase idênticas); o modo "manter só o movimento" nunca foi provado com IA de verdade; a barra no vídeo final só foi vista com vídeo simulado.

## O que entra

1. **`modelar` com referências** (`fabrica/recipes.py`, `_plan_modelar`). Parâmetros novos: `referencias` (ids da biblioteca do projeto; a API confere o projeto e grava `referencias_por_papel`), `instrucao` (frase do que muda) e `modo`: `trocar` (padrão) ou `movimento`. As referências entram como entradas extras do quadro-chave (`roupa`, `cenario`, `objeto`, `produto`, `outro`). `instrucao` e `modo` vão nos parâmetros do quadro-chave; `modo` também vai para a etapa de vídeo (o `hf-wan22-animate` usa "Pose Retarget" no `movimento`; os outros ignoram). Nomes antigos `substituir`/`recriar` continuam valendo. Personagem continua opcional: sem ele, referência ou frase sozinhas também geram quadro-chave e a pessoa do vídeo fica. **Sem os parâmetros novos, o plano é o mesmo de antes** (teste).
2. **Pedido ao modelo de imagem** (`providers/_imagem_por_referencia.py`, classe `Quadro`): personagem opcional quando há referência ou frase; textos novos para `trocar` (muda só o que foi pedido) e `movimento` (fica só o movimento, a pose e a câmera; roupa e cenário saem das referências). Sem `modo`, o texto é o de antes.
3. **Várias versões**: `params.versoes` de 1 a 4. A API cria um trabalho por versão com o mesmo `lote`, `versao_lote` e sementes diferentes (base + 1000 por versão). Como a OpenAI não aceita semente, **da 2ª versão em diante cada trabalho recebe também uma `variacao`** (`recipes.VARIACOES_DE_VERSAO`, escolhida pelo número da versão): "roupa e cabelo caem de outro jeito (outras dobras e mechas)", "luz um pouco mais quente" ou "luz um pouco mais fria e outras dobras na roupa". O texto em português aparece no painel; o equivalente em inglês vai nos parâmetros do quadro-chave e entra no pedido ao modelo com a regra de **nunca** mudar identidade, pose, enquadramento nem expressão. O motor não mudou. `GET /api/trabalhos/{id}` devolve `lote` com as irmãs e seus quadros prontos.
3a. **Recorte do rosto original** (etapa `tNNN/rosto-original`, capacidade `image.face_crop`, provedor local `opencv-local` com o detector YuNet, grátis): com personagem e `referencia_expressao` ligado (padrão), a `modelar` recorta a cabeça do quadro original antes do quadro-chave, e esse recorte vai como referência de **expressão** (boca, olhos, inclinação da cabeça); as fotos do personagem dão só a identidade. Sem rosto achado, a etapa conclui sem saída e o quadro-chave segue sem o recorte. Isso muda o plano da `modelar` com personagem: uma etapa a mais por tomada.
4. **Custo antes de gerar**: `POST /api/trabalhos/estimar`, mesmo corpo da criação. Monta o plano dentro de uma transação, chama `estimate_cost` do provedor escolhido em cada etapa paga e desfaz tudo (nada gravado). Etapa de vídeo de tomada que ainda não existe é estimada pela duração da tomada. Devolve etapas agrupadas, total por versão e total "até US$ X (R$ Y)", o que é grátis, o que é simulação (nunca conta como grátis), o que não deu para estimar (com o motivo) e avisos: modelo sem chave, vídeo de terceiros com modelo externo, teto desligado ou menor que a estimativa.
5. **Imagens demais** no pedido de quadro-chave viram erro claro antes de gastar, pelo limite do provedor escolhido (Gemini: 14 no total e 10 sem ser personagem; OpenAI: 16; sem limite declarado: 14).
6. **Formulário desenhado pelas receitas**: `/api/receitas` devolve `campos` e `precisa_de_fonte`; `/api/catalogo` devolve `chave` (nome da variável do .env) e `chave_presente`. `Campo` ganhou `rotulos` (rótulo de cada opção). `campos` preenchidos em `modelar`, `acabar`, `legendar`, `narrar` e `traduzir`. O painel desenha qualquer receita com `campos` (inclusive as novas `criar` e `dublar`, que já aparecem). Modelo pago sem chave aparece desligado com o motivo. Pré-seleção: campeão se der para usar, senão o primeiro candidato utilizável.
7. **Corpo da criação** aceita `projeto` (slug) no lugar de `fonte_id` para receitas sem vídeo; personagem de outro projeto é recusado.
8. **Comparar antes e depois** (`web/src/Comparar.tsx`): barra de arrastar com mouse, dedo e teclado (setas, Shift+setas, Home/End), para o quadro-chave (duas imagens) e para o vídeo final (dois vídeos no mesmo tempo, tocar/pausar e posição juntos; som do vídeo novo).

## O que fica de fora

- Comando de linha de comando para as referências da biblioteca (a CLI segue com `--referencia` do personagem; referências só pela API e pelo painel).
- Escolher a versão vencedora num botão (hoje: abrir a versão e aprovar o quadro dela).
- Vídeo com movimento por IA: não há modelo de vídeo com chave; os trabalhos param no portão do quadro.
- Mostrar/ocultar campo conforme outro (ex.: estilo da legenda só com legendas ligadas).
- **Não funciona hoje, com todas as letras:** vídeo final com IA (só quadro-chave; o vídeo é simulado); versões que diferem de verdade; modo `movimento` com IA de verdade; barra no vídeo final com vídeo real.

## Aceite

| # | Prova | Como se mede |
|---|---|---|
| H1 | Referências chegam por papel à etapa de quadro-chave; instrução e modo nos parâmetros; modo na etapa de vídeo | teste automático |
| H2 | Sem os parâmetros novos, o plano fica igual ao de antes (chaves, entradas e parâmetros) | teste automático |
| H3 | Só referência, sem personagem: quadro-chave sem `personagem`, com portão | teste automático |
| H4 | `versoes=3` cria 3 trabalhos com o mesmo lote e sementes diferentes; 5 é recusado | teste automático |
| H5 | Estimar: pago com chave, sem chave (aviso), teto curto e teto zero (aviso), receita grátis, sem modelo; nada gravado | teste automático |
| H6 | Referência de outro projeto recusada; imagens demais recusadas antes de gastar | teste automático |
| H7 | Texto enviado ao modelo segue o modo; sem modo, igual ao de antes | teste automático |
| H8 | Painel: passo 1, formulário da `modelar`, custo, versões, barra no quadro e no vídeo, pelo navegador | `web/e2e/fluxo.mjs` |
| H9 | Prova real paga: troca de pessoa e de roupa por referência em 2 versões, parada no portão | quadros olhados ao lado do original |
| H10 | As versões 2 a 4 recebem uma `variacao` pequena e fixa pelo número da versão (dobras da roupa e mechas do cabelo; luz mais quente; luz mais fria e outras dobras), que chega ao pedido do quadro-chave com a regra de **nunca** mudar identidade, pose, enquadramento nem expressão; e a diferença fica **visível** lado a lado | teste automático (`tests/test_expressao.py::test_versoes_ganham_variacao_que_chega_ao_quadro_chave`) para o caminho; quadros olhados lado a lado (prova paga) para o "visível" |

## Riscos

- **Estimativa da OpenAI erra para cima** (preço por imagem não publicado): estimado US$ 0,093, cobrado US$ 0,051 por quadro.
- **Modelos de vídeo ignoram `modo`** por enquanto; o "manter só o movimento" vale no quadro-chave.
- **Enquadramento**: o modelo de imagem tende a aproximar a câmera; o quadro novo não fica idêntico ao original (ver Conferência).
- **Sementes**: a OpenAI não aceita semente; as versões variam porque cada chamada é diferente, não pela semente.
- **Arquivos compartilhados**: `recipes.py` e `_imagem_por_referencia.py` também são editados por outros construtores; as mudanças aqui foram pontuais.
- **Deepfake.** Trocar a pessoa de um vídeo é deepfake: só usar vídeo cuja pessoa autorizou (ou banco com licença que permita alteração de rosto) e personagem que não seja pessoa real sem autorização. Publicar sempre com o selo de IA da rede. (O painel mostra a linha de autorização antes de criar e o aviso fixo de selo junto do vídeo e do quadro.)

## Conferência

Legenda: 📊 **medido** (um instrumento mediu) · 🧮 **calculado** (uso informado pelo serviço × preço de tabela; **não** é a cobrança do extrato — conferir no extrato) · 💭 **estimado**. **Parcial** = cumprido só com simulado ou só em parte.

| Item | Situação | Resultado |
|---|---|---|
| H1–H5 | 📊 `tests/test_criar_por_referencia.py` (11 testes) + `test_api`, `test_engine`, `test_openai_imagem`, `test_gemini_imagem`, `test_referencias` | verdes em 2026-12-10 |
| H6 | **parcial** | referência de outro projeto e limite do Gemini testados; o limite da OpenAI (16 imagens) tem teste desde 2026-12-10 (`test_openai_quadro_aceita_ate_16_imagens`), com serviço falso |
| H7 | **parcial** | o teste confere as frases próprias de cada modo ("keep ONLY the movement", "Change ONLY what the references") e que elas não aparecem sem `modo`; não confere o texto completo de cada modo |
| Aviso "vídeo de terceiros com modelo externo" na estimativa | **cumprido** | o aviso já existia na estimativa; ganhou teste em 2026-12-10 (`test_estimativa_avisa_antes_que_video_de_terceiros_nao_vai_para_modelo_externo`). Além do aviso, o motor agora confere a procedência de cada imagem antes de mandar para fora (`fabrica/procedencia.py`) |
| H8 | **parcial** | 📊 `npm run e2e` em instalação separada, só simulados, sem chaves e teto 0: passou; capturas olhadas. A barra no **vídeo final** só foi vista com vídeo **simulado** |
| Modo `movimento` | **nunca provado com IA de verdade** | só testado sem rede (texto do pedido) |
| H9 trabalhos | 📊 `job_cefc4a72b120` e `job_e3d36aa5c594` (lote de 2), fonte licenciada `src_262264050c71`, tomada 0, `openai-quadro` | os dois parados no portão, sem aprovar |
| H9 licença da fonte | **não conferido** | a fonte da prova é um vídeo do banco Mixkit (licença gratuita de vídeo). Ninguém conferiu se essa licença permite trocar o rosto da pessoa filmada; a tentativa de ler o texto da licença em 2026-12-10 não achou as cláusulas. Até conferir: os quadros da prova não são publicados e servem só de teste interno |
| H9 custo | 🧮 calculado (uso × tabela); 💭 estimado antes | estimado US$ 0,0931 por quadro (US$ 0,1862 no total); calculado US$ 0,0513 + 0,0513 = **US$ 0,1026** (não é o extrato); 📊 18 s por quadro |
| H9 resultado | 📊 olhado em `dados/insumos/prova3/comparar_roupa.jpg` | a prova trocou **a pessoa** (atriz → personagem de teste "Pablo", sintético) **e a roupa** (a referência era um conjunto: jaqueta rosa felpuda sobre blusa magenta), fiel à referência; boca aberta no meio da fala como no original; mãos na mesma região; câmera mais próxima que no original (cabeça maior); fundo de caixas de cereal mantido, mas reenquadrado |
| H9 versões | **parcial** | as duas versões saíram **quase idênticas** (a OpenAI não aceita semente). Hoje "várias versões" quase não variam; ver H10. Hoje a ajuda do campo "Quantas versões" (`fabrica/recipes.py`, campo `versoes`) diz: "De 1 a 4. Cada versão é um trabalho à parte e é cobrada à parte. Da 2ª em diante, cada uma pede uma diferença pequena (dobras da roupa, cabelo, luz mais quente ou mais fria); rosto, pose e enquadramento ficam iguais. Atenção: a diferença ainda não foi medida e pode sair sutil." |
| H10 versões diferentes | **parcial — feito, não medido** | desde 2026-12-10 as versões 2 a 4 recebem uma `variacao` fixa pelo número da versão (dobras da roupa e mechas do cabelo; luz um pouco mais quente; luz um pouco mais fria e outras dobras), gravada nos parâmetros e mostrada no painel; nunca muda identidade, pose, enquadramento ou expressão. O caminho até o pedido tem teste (`tests/test_expressao.py::test_versoes_ganham_variacao_que_chega_ao_quadro_chave`, sem rede). **Ninguém mediu ainda se a diferença fica visível** (nenhuma chamada paga com 2+ versões depois da mudança) |
| H9 expressão (2026-12-10) | 📊 `job_2ac0aa419cab`, juiz por IA | o quadro-chave recebe o recorte do rosto original (etapa local `image.face_crop`, grátis) como referência de expressão; as fotos do personagem dão só identidade. Nota do juiz 6,8 → **7,6** (uma amostra); boca aberta e olhos como no original, identidade e enquadramento mantidos. Ver `dados/insumos/prova7/expressao.jpg` |
| Referência de roupa | 📊 | recorte do tronco (sem rosto) de um quadro do Mixkit 42308 (licença gratuita do Mixkit) |
| Vídeo final com IA | **não existe** | não há modelo de vídeo com chave; no painel o vídeo aparece como simulado, com aviso em destaque |

## Parecer do juiz independente (2026-12-10)

Nota recebida: **72/100** (meta ≥ 90), com dois bloqueadores.

| Ponto do parecer | Como foi resolvido |
|---|---|
| Bloqueador 1: deepfake, autorização e selo | Riscos: parágrafo "Deepfake". No painel: linha de autorização antes de criar na `modelar` e aviso fixo de selo de IA junto do vídeo e do quadro |
| Bloqueador 2: Resultado prometia vídeo | Resultado diz que hoje entrega só o quadro-chave e que o vídeo aparece como simulado; o painel avisa em destaque quando não há modelo de vídeo utilizável |
| H9 descrevia só troca de roupa | Corrigido: trocou a pessoa e a roupa (conjunto jaqueta + blusa); versões quase idênticas |
| H9 custo como "medido" | 🧮 calculado (uso × tabela) |
| H7 só confere ausência de frases | Marcado **parcial** |
| H6 limite da OpenAI sem teste | Teste incluído em 2026-12-10; segue **parcial** (só serviço falso) |
| Aviso "vídeo de terceiros com modelo externo" sem conferência | Teste incluído em 2026-12-10 |
| Modo `movimento` nunca provado | Dito no Resultado e na Conferência |
| H8 barra no vídeo final só com simulado | Marcado **parcial** |
| Faltava critério de versões diferentes | H10 (a fazer): variação pedida na instrução de cada versão |

**Aguarda rejulgamento.**

## Segundo parecer do juiz independente (2026-12-10, rejulgamento)

Nota: **82/100**. Pontos levantados e o que foi feito:

| Ponto | Resposta |
|---|---|
| Painel deixava pagar por até 4 versões quase iguais sem aviso | Aviso no campo "Quantas versões" (ajuda da receita, que o painel mostra); a variação de verdade segue no H10, a fazer |
| Licença do Mixkit para trocar rosto | Marcado **não conferido**, com a regra de não publicar os quadros da prova |
| H7 descrito para menos | Texto corrigido; segue parcial |
| "Os dois vídeos tocam juntos" na descrição principal | Ressalva na mesma frase: hoje só com vídeo simulado |

Aguarda novo julgamento.

## Resposta ao terceiro parecer (2026-12-10)

Nota recebida: **84/100**, sem bloqueador.

| Item do parecer | O que foi feito |
|---|---|
| 1. H10 dizia "(a fazer)" com exemplo contrário ao código (ângulo, expressão) | Reescrito com o que existe: variação de dobras da roupa, cabelo, luz mais quente ou mais fria, **nunca** enquadramento nem expressão; cita `tests/test_expressao.py::test_versoes_ganham_variacao_que_chega_ao_quadro_chave` |
| 2. Conferência citava uma ajuda do campo "versões" que não é a de hoje | Citado o texto de hoje, palavra por palavra, de `fabrica/recipes.py` |
| 3. "O que entra" não descrevia a `variacao` nem a etapa `rosto-original` | Item 3 descreve a `variacao` por versão; item 3a novo descreve `tNNN/rosto-original` (`image.face_crop`, local, grátis, `referencia_expressao` ligado por padrão) |
| 4. "Nível: NORMAL" numa SPEC que gasta dinheiro | Nível passa a **PAGO · CRÍTICO** pelo PROTOCOLO §2. Consequência declarada: CRÍTICO pede time vermelho; **não há registro de time vermelho específico desta SPEC** — fica aberto, a cargo do coordenador |
| 5. Prova paga de H10 (2 versões lado a lado, teto ≤ US$ 0,15) | **Aberto: prova paga a fazer pelo coordenador**, com aviso ao fundador antes. Nenhuma chamada paga nesta revisão |
| 6. H7: teste do texto completo de cada modo (opcional) | **Não feito.** O texto do pedido ao modelo de imagem mudou hoje (regra dos dentes, frase de correção do juiz) e outro construtor mexe nele; uma cópia gravada quebraria a cada ajuste. H7 segue **parcial**; fazer quando o texto estabilizar |
