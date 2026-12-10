# R11 — A régua dos vídeos de exemplo

Data: 2026-12-10. Autor: Claude (analista de qualidade). Só análise local: nenhum arquivo saiu da máquina, nenhum custo.

**Pergunta:** o que os 13 vídeos de `VIDEOS EXEMPLOS/` têm, com medidas, que o nosso teste ("homem sentado → ele mesmo na praia", nota 4/10) não tem, tanto no **resultado** quanto no **vídeo de entrada**?

**Legenda:** 📊 = medido (ffprobe, detector de rosto YuNet, contagem de cortes do ffmpeg, transcrição local). 💭 = opinião minha, olhando folhas de contato.

**Como medi (📊):**
- `ffprobe`: duração, resolução, quadros por segundo.
- Cortes: filtro de cena do ffmpeg (limiar 0,35). Conta trocas de plano e também inserções rápidas (tela, imagem por cima).
- Rosto: YuNet (o mesmo modelo da fábrica) em 40 quadros espalhados por vídeo. "Altura do rosto" = altura da caixa do rosto ÷ altura do quadro. Dou a mediana e a faixa do meio (p25–p75). Em vídeos com antes/depois lado a lado, a conta é sobre o quadro inteiro, não sobre o painel.
- Luz: brilho médio (0–255) dentro da caixa do rosto e na faixa acima do rosto (onde costuma ficar a janela ou o céu).
- Nitidez do rosto: variância do Laplaciano no recorte do rosto reduzido para 128×128. Quanto maior, mais detalhe.
- Boca × áudio: diferença quadro a quadro na região da boca (já descontado o movimento da cabeça), correlacionada com o volume do áudio, em 3 janelas de 6 s a 15 qps.
- Transcrição de 3 vídeos com `whisper_local._transcrever` (modelo small, em CPU).
- Os scripts e as folhas de contato ficaram fora do git, no scratchpad da sessão. Nenhum quadro de vídeo entra neste relatório.

---

## (a) Tabela por vídeo

Todos os 12 vídeos de terceiros que têm rosto são **720×1280 (vertical)**. A pausa no fim de cada linha dá a medida de rosto: mediana (p25–p75) da altura em % do quadro, e a largura mediana da caixa em pixels.

| # | Vídeo | Dur. / qps 📊 | Tipo de transformação 💭 | Antes/depois lado a lado | Enquadramento | Rosto: altura % (p25–p75) · largura 📊 | Fala e boca 💭 | Luz da entrada 💭 (📊 rosto / acima) | Cortes 📊 | Câmera 💭 | Texto/voz com ferramenta | Defeitos de IA 💭 | O que faz parecer real 💭 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 01 | DR RENAN INFLUENCER | 178 s / 30 | Nenhuma (apresentador real + cenas de apoio, algumas parecem IA ou banco de imagens) | não | perto (cabeça, ombros, mãos), celular na mesa | **26,9 %** (25,9–28,3) · 231 px | fala o tempo todo; boca real | frontal suave, cozinha clara (114 / 104) | 38 (~1 a cada 4,7 s) | parada + zoom de corte | nenhuma (só JP News, Globoplay, PubMed) | — | pessoa real, óculos, mãos mexendo, legenda palavra a palavra |
| 02 | EXEMPLO INFLUENCER DE IA REALISTA | 63,7 s / 30 | **Influencer 100 % IA** + narrador real | não (mostra a ficha) | selfie perto / meio corpo | **23,2 %** (19,8–28,1) · 204 px | fala; boca convincente | luz natural de janela, quente (97 / 99) | 18 | na mão (selfie) | ChatGPT + CapCut (logos em 15,9 s); "CapCut video editing in ChatGPT" (19,9 s); "GPT-6.2 Astra Alto" (23,9 s); **"SEEDANCE 2.5"** (33,9 s); CapCut (59,8 s) | quase nenhum; pele um pouco lisa em 1 quadro | sardas, fios de cabelo soltos, cara de foto de celular; o prompt pede "estética de foto feita com celular, luz natural, textura de pele realista, leve granulação" |
| 03 | EXEMPLO MAQUIAGEM E CENARIO | 45,8 s / 30 | **Mesma pessoa** maquiada, em outro cenário (rua com lanternas) | **sim**, 0–7 s (esquerda IA, direita original) | selfie perto | 16,2 % (13,8–**34,6**) · 152 px (a mediana cai por causa das gravações de tela) | fala; boca segue o vídeo gravado | interna, frontal suave, parede lisa (116 / 95) | 9 | na mão | ChatGPT (comando "Coloque essa mulher em um cenário bem colorido e bonito", 11–13 s); **Google Flow** + ferramenta **"MotionFlow AI"** (17–29 s, endereço `labs.google/fx/tools/flow/.../tool/...`) | reflexo dos óculos muda um pouco | gestos e mãos idênticos aos do original; a ferramenta leva o vídeo gravado como "molde de movimento" |
| 04 | MAIARA EXEMPLO | 46,5 s / 30 | **Influencer 100 % IA** (receita) | não | **meio corpo** (cintura para cima) | 17,1 % (16,4–17,6) · 149 px (muito estável) | fala; boca convincente | sol difuso de dia (89 / 104) | 6 (~7,7 s) | quase parada, leve aproximação | nenhuma | física de comida exagerada (sorvete na frigideira, de propósito) | mãos pegando objetos, líquido escorrendo, rótulos legíveis |
| 05 | MUDAR DETALHES ROUPAS CENARIO PERSONAGEM COMPARAÇÃO | 25,1 s / 29,97 | Homem → mulher; camiseta → terno; dia → noite (mesmo lugar) | **sim**, em cima/embaixo ("VÍDEO COM IA" / "ORIGINAL") | **corpo inteiro andando** | **4,0 %** (3,3–4,5) · **36 px** (~12 % do painel) | quase não fala; boca impossível de julgar nesse tamanho | dia nublado ao ar livre, luz uniforme (73 / 85) | **0** (uma tomada só) | na mão, acompanhando | nenhuma ("COMENTA IA") | rosto pequeno demais para julgar | câmera tremida real, fundo real mantido, luz de poste coerente na versão noite |
| 06 | MUDAR PERSOONAGEM OBJETOS NA MÃO | 58,8 s / 30 | **Pessoa → personagens de GTA** (Jason, Lucia, Mindy) vendendo um produto; objeto trocado na mão | não (alternado) | selfie perto | **28,8 %** (23,3–32,4) · 259 px | fala; boca segue | interna, luz de dia frontal (124 / 158) | 17 | na mão | **Google Flow** (`flow.google.com`, menus "Personagens" e "Cenas", 36–39 s); aba do ChatGPT "Prompt vídeo joystick GTA 6"; na voz: "ficha técnica para cada personagem… Google Flow… prompt que eu fiz no ChatGPT" (20,8–40,9 s); comissão de R$ 2.356 (Shopee, afiliado) | quase nenhum | ficha de personagem com 6 vistas (corpo inteiro de frente, de lado e de costas + 2 a 3 rostos de perto) e fotos reais do produto |
| 07 | MUDAR ROUPAS CENARIO ETC | 50,9 s / 30 | **Mesma pessoa**; troca carro, corrente de ouro, blazer | **sim**, esquerda/direita ("FEITO COM IA" / "SEM IA") | corpo inteiro / até o joelho | **5,7 %** (3,6–6,9) · 53 px (~15 % do painel) | fala; boca vem do original | nublado ao ar livre, uniforme (96 / 52) | **0** | quase parada | nenhuma | pequeno demais para julgar | a identidade fica igual porque só os detalhes mudam; rosto e corpo continuam os do original |
| 08 | RUYTER EXEMPLO 1 | 27,2 s / **24** | **Homem → mulher loira**, revelação do original em 12,0 s | não (revela depois) | **selfie muito perto** (só rosto) | **40,1 %** (34,0–42,5) · **418 px** | fala com muita expressão; boca segue (a maior razão boca na fala/silêncio, 1,6) | interna, abajur quente, cortina (115 / 130); a versão IA ganhou **sol dourado**, coerente | 2 | na mão | nenhuma | nenhum visível, mesmo com dedo no nariz | mão tocando o rosto, caretas, pele com sardas e poros |
| 09 | RUYTER EXEMPLO HISTORINHA ANIMADA | 92,8 s / 30 | **Animação 3D estilo Pixar** (personagem parecido com o autor) | não | variado | 21,3 % (15,2–27,6) · 170 px | narração e falas | — | 33 (~2,8 s) | planos de cinema | **"POLF.ai — Crie seu vídeo com IA"** (~1:12); "Pix recebido R$ 305,00 / R$ 254,00" (1:24, renda, não preço) | estilizado (não tenta ser real) | — (outra categoria) |
| 10 | TIAGO NIGRO EXEMPLOO | 158,5 s / 30 | Nenhuma visível (apresentador em selfie; não dá para dizer se é clone) | não | **selfie muito perto** | **38,6 %** (37,3–40,2) · 347 px | fala o tempo todo | interna, LED de teto; fundo mais claro que o rosto (97 / 139) | **0** | na mão | nenhuma | — | uma tomada só, olhar na lente, legenda palavra a palavra |
| 11 | VIDEO INCLUIR PERSONAGEM | 53,4 s / 30 | **Personagem incluída** ao lado da pessoa real; depois vestida com a camisa da marca | não | homem sentado, meio corpo; personagem de corpo inteiro | 15,1 % (10,9–15,9) · 152 px (homem) | os dois falam; boca da personagem convincente | ao ar livre, fim de tarde, céu atrás (73 / 135), ou seja, contra a luz | 5 | parada | **ChatGPT** (0–5 s, 17–22 s: cria a modelo e a camisa em fundo branco); **"Claude"** (8,9–11 s e 26–29 s: "Faz a modelo que eu acabei de criar no GPT aparecer aqui do meu lado"; "Coloca essa roupa aqui na modelo…") | quase nenhum | sombra e contato com o chão, padrão de vitiligo constante, camisa com logo legível |
| 12 | VIDEO TRANSFORMAÇÃO REALISTA | 32,2 s / 30 | **Homem → mulher "Mindy (GTA 6)"**; foto de referência no canto o vídeo todo; o original aparece rápido em ~8 s e ~24 s | miniatura da referência, não lado a lado | **selfie perto**, andando e deitada no sofá | **29,1 %** (26,6–31,5) · 270 px | fala; boca segue | interna, luz de dia suave (121 / 132) | 2 | **na mão, andando** | "Mindy (GTA 6)" (rótulo) | quase nenhum | câmera se mexendo, cabelo balançando, tatuagens, controle na mão |
| — | **NOSSO `VIDEO GRAVADO.mp4`** (entrada) | 69,5 s / 30, **1080×1920** (gravado deitado, girado −90°) | — | — | **corpo inteiro sentado, longe** | **9,9 %** (9,6–10,1) · 139 px no quadro de 1080 | fala | **contra a janela** (rosto 164 / acima **196**) | 0 | **tripé, parada** | — | — | — |

Notas da tabela:
- 📊 **Nitidez do rosto** (maior = mais detalhe). Exemplos de rosto grande: 01 = 738, 02 = 594, 06 = 276, 08 = 303, 10 = 202, 12 = 222. Exemplos de corpo inteiro: 05 = 10, 07 = 30. **Nosso = 86.**
- 📊 **Boca × áudio:** a correlação deu entre −0,02 e 0,18 em **todos** os vídeos, inclusive em gravações reais e na nossa entrada (0,07). A medida, do jeito simples que fiz, **não separa** boca boa de boca ruim. Não serve como régua; ver a régua R2 abaixo.

---

## (b) O que os exemplos têm em comum

1. 📊 **Rosto grande quando há troca de identidade com fala.** Nos 4 vídeos "pessoa vira outro personagem e fala" (03, 06, 08, 12), a altura mediana do rosto fica entre **16 % e 40 % do quadro**; nos 3 que só filmam rosto, entre **29 % e 40 %**, com largura de **260 a 420 px num quadro de 720**. Nenhum faz essa troca com o rosto abaixo de ~14 % (p25 mais baixo: 13,8 %).
2. 📊 **Corpo inteiro só aparece em comparação de roupa, cenário ou corpo** (05, 07): rosto com 4 a 6 % do quadro (36 a 53 px). Nesses vídeos ninguém consegue julgar o rosto nem a boca, e o efeito vale pelo corpo, pela roupa e pelo cenário. 💭 Isso explica por que funcionam mesmo pequenos: o rosto não precisa convencer.
3. 📊 **Gravação em selfie, com a câmera na mão**, em 10 dos 12 vídeos com pessoa (💭 pelas folhas). Só 04 e 11 têm câmera quase parada. Nosso vídeo é de tripé.
4. 💭 **Luz frontal e suave na entrada.** Nos vídeos que trocam o rosto (03, 06, 08, 12), a luz vem da frente ou de lado: pela folha, nenhum tem uma janela brilhante **dentro do quadro, atrás da cabeça**. 📊 Atenção: a razão "brilho do rosto ÷ brilho acima do rosto" **não separa** os casos (06 = 0,78; 08 = 0,88; nosso = 0,84), porque o teto branco também conta como "acima". O que separa de fato é a **nitidez do rosto** (item R4).
5. 📊 **Resolução final modesta:** todos 720×1280. 💭 A qualidade vem do rosto grande, da luz e da coerência, não de 4K.
6. 📊 **Poucos cortes no trecho transformado:** 0 a 2 cortes em 05, 07, 08 e 12 (tomadas contínuas de 25 a 51 s). Os vídeos de divulgação ou tutorial têm de 9 a 38 cortes. 💭 Cortar não é o que esconde defeito; a tomada longa aguenta porque a entrada é boa.
7. 💭 **Identidade mantida de dois jeitos:** (i) trocar só os detalhes e deixar o rosto do original (07); (ii) editar **um quadro** do próprio vídeo numa IA de imagem e usar essa imagem como "personagem", com o vídeo gravado como molde de movimento (03, contado na voz). Quando o alvo é **outra pessoa** (05, 06, 08, 12), ninguém confere a semelhança, porque ninguém conhece o "verdadeiro".
8. 📊 **Ficha de personagem** aparece em 3 vídeos (02, 06, 11): várias vistas de corpo inteiro (frente, lado, costas) e rosto de perto, em fundo branco.
9. 📊 **O fluxo citado é sempre o mesmo:** imagem pronta (ChatGPT) → ferramenta de vídeo com "personagem + vídeo de referência" (Google Flow / MotionFlow AI) ou modelo de vídeo (Seedance 2.5).
10. 💭 **O que faz parecer real:** mão tocando o rosto ou segurando objeto, cabelo solto se mexendo, sardas e poros, granulação e cara de celular, olhar na lente, gestos idênticos aos do original.

---

## (c) Régua proposta (para conferir o RESULTADO lado a lado com a entrada)

| # | Item | Como medir | Mínimo para passar | Base |
|---|---|---|---|---|
| R1 | **Tamanho do rosto** (para troca de identidade com fala) | YuNet, mediana em ≥ 20 quadros | altura **≥ 15 %** do quadro e largura **≥ 150 px**; alvo **25–40 %** | 📊 exemplos 03/06/08/12 |
| R2 | **Boca acompanha a fala** | por enquanto: conferência a olho em 3 trechos de 3 s com som (abre nas vogais, fecha em p/b/m); depois, um medidor de sincronia de verdade (tipo SyncNet/LSE, já citado no R2) | nenhum trecho com boca parada enquanto há fala | 💭 (a medida simples falhou: 📊 r ≤ 0,18 em todos) |
| R3 | **Identidade estável** | semelhança SFace entre quadros do resultado (e com a referência, quando o alvo é a própria pessoa) | acima do limiar da fábrica (0,363) em ≥ 90 % dos quadros com rosto | 💭 regra; ferramenta 📊 já existe |
| R4 | **Pele com textura** | nitidez do rosto (Laplaciano 128×128) | **≥ 150** (rosto grande dos exemplos: 200–740) e não muito abaixo da entrada | 📊 |
| R5 | **Luz coerente com o cenário** | olho: direção e cor da luz no rosto batem com o fundo (praia = sol forte e sombra marcada) | sim/não | 💭 (08: abajur → sol dourado coerente) |
| R6 | **Fundo com profundidade e movimento** | olho, mais variação de pixel do fundo entre quadros > 0 | o fundo mexe (câmera ou elementos) e tem desfoque natural | 💭 |
| R7 | **Resolução final** | ffprobe | ≥ 720×1280 vertical (os exemplos não passam disso) | 📊 |
| R8 | **Ritmo** | filtro de cena do ffmpeg | transformação: tomada contínua aceitável (0–2 cortes em 30 s); divulgação: 1 corte a cada 3–8 s | 📊 |
| R9 | **Gestos fiéis à entrada** | lado a lado: mãos e cabeça no mesmo instante | sem atraso nem gesto inventado | 💭 |
| R10 | **Antes/depois honesto** | o vídeo de prova mostra entrada e saída lado a lado, com rótulo | obrigatório nas provas internas | 💭 (05, 07, 03 fazem isso) |

---

## (d) Regras de gravação do vídeo de entrada (o que os exemplos sugerem)

1. 📊 **Câmera perto:** selfie com o braço esticado, ou celular a ~50–80 cm. Rosto ocupando **25 a 40 % da altura** do vídeo vertical (cabeça e ombros). Nunca menos de 15 % quando o rosto vai virar outro.
2. 💭 **Luz de frente:** janela ou luz **na frente** da pessoa, nunca uma janela dentro do quadro atrás da cabeça. Conferência que dá para medir: nitidez do rosto ≥ 150 (R4) na própria entrada.
3. 💭 **Celular na vertical e "em pé"** (o nosso foi gravado deitado e girado; não estraga, mas evita problemas).
4. 💭 **Fundo simples e perto** (parede, cortina). O cenário novo vem da IA.
5. 💭 **Câmera na mão** dá vida (movimento natural que a IA mantém). Se for tripé, chegue perto.
6. 💭 **Gestos perto do rosto e objetos na mão** ajudam a parecer real (08, 06, 12), mas mão cobrindo a boca atrapalha a sincronia.
7. 💭 **Corpo inteiro só** se o objetivo for roupa, corpo ou cenário (05, 07) e não o rosto ou a fala.
8. 💭 Trechos de **10 a 30 s** por tomada.

---

## (e) Comparação direta com o nosso `VIDEO GRAVADO.mp4`

| Medida | Nosso | Exemplos com troca de identidade (03/06/08/12) | Diferença |
|---|---|---|---|
| Altura do rosto 📊 | **9,9 %** (9,3–10,1) | 16–40 % (mediana de 23,3 % a 40,1 %) | **2,5 a 4 vezes menor** |
| Largura do rosto 📊 | 139 px em 1080 de largura (= ~93 px se reduzido para 720) | 152–418 px em 720 | **2 a 4,5 vezes menor** em proporção |
| Enquadramento 💭 | corpo inteiro sentado, pés no quadro, rosto no quarto de cima (centro em y = 26 %) | cabeça e ombros, rosto no meio (y = 41–58 %) | |
| Luz | 💭 janela grande dentro do quadro, atrás da cabeça; 📊 rosto 164 contra 196 acima (razão 0,84) | 💭 luz de frente ou de lado; 📊 razão de 0,78 a 1,2 (a razão sozinha não separa) | **contra a luz** (💭) |
| Nitidez do rosto 📊 | **86** | 222–303 (até 738 nos vídeos sem troca) | **3 vezes menos detalhe** |
| Câmera 💭 | tripé, parada | na mão (selfie) | sem movimento natural |
| Alvo da troca 💭 | **"ele mesmo"** em outro cenário (exige semelhança com um rosto conhecido) | outra pessoa ou personagem (ninguém confere a semelhança) — ou a mesma pessoa só com detalhes trocados (07) | **tarefa mais difícil** que a dos exemplos |
| Resolução 📊 | 1080×1920 | 720×1280 | nosso é **melhor**: não é o problema |
| Cortes 📊 | 0 | 0–2 | igual |

**As 5 diferenças que mais pesam:**
1. 📊 **Rosto pequeno demais:** ~10 % contra 16–40 %. O modelo de vídeo tem poucos pixels para refazer olhos, dentes e lábios, e daí vêm o rosto "de outra pessoa" e a boca quase parada.
2. 📊💭 **Rosto com pouco detalhe e contra a luz:** nitidez do rosto 86, contra 222–303 nos exemplos com troca (📊). A janela atrás e a distância deixam o rosto chapado (💭).
3. 💭 **Tarefa mais difícil:** trocar o cenário mantendo **a mesma pessoa** exige semelhança; os exemplos de mesma pessoa ou mantêm o rosto original (07) ou editam um quadro de perto e usam o vídeo como molde (03). O nosso regenerou o rosto inteiro a partir de ~93 px.
4. 💭 **Corpo inteiro + fala:** os exemplos de corpo inteiro (05, 07) não dependem de boca. O nosso pede corpo inteiro **e** fala convincente, uma combinação que nenhum exemplo tenta.
5. 💭 **Câmera parada e longe:** sem o movimento de selfie que dá vida e sem mãos perto do rosto. O resultado parece "cena montada".

**Consequência prática (💭):** antes de mexer em modelo, regravar o teste do dono em selfie (rosto ≥ 25 %, luz de frente) e repetir a mesma receita. Se a nota subir muito, o gargalo era a entrada. Para o caso "corpo inteiro", aceitar que a boca não será julgável e usar a régua R1 para avisar o fundador antes de gastar.

---

## (f) Ferramentas e modelos citados nos vídeos

| Vídeo | Instante | Ferramenta / modelo | Como aparece |
|---|---|---|---|
| 02 | 15,9 s | ChatGPT + CapCut (logos) | tela |
| 02 | 16,7–25,7 s | "plugin oficial do CapCut dentro do ChatGPT", modelo "Astra 6.2" | voz + tela ("GPT-6.2 Astra Alto", 23,9 s) |
| 02 | 19,9 s | página "CapCut video editing in ChatGPT" | tela |
| 02 | 25,8–29,2 s | ficha da influenciadora e o quarto dela, criados no ChatGPT | voz + tela (prompt legível em 25,9 s) |
| 02 | 32,8–34,8 s | **Seedance 2.5** (vídeo publicitário a partir da foto do produto) | voz + legenda |
| 02 | 47–58 s | processo salvo como "skill" (receita) no ChatGPT | voz |
| 03 | 6,6–15,7 s | **ChatGPT** (editar um print do vídeo: "Coloque essa mulher em um cenário bem colorido e bonito") | voz + tela |
| 03 | 17,8–31,2 s | **Google Flow** → ferramenta **"MotionFlow AI"** (campos "Personagem" = foto gerada, "Vídeo de referência" = vídeo gravado, formato Story/Reels, duração) | voz + tela (endereço `labs.google/fx/tools/flow/...`, aba "InstaMagic") |
| 03 | 39,8 s | "os vídeos são gerados gratuitamente" | voz (💭 não verificado) |
| 06 | 20,8–36,4 s | ficha técnica de cada personagem (várias roupas) | voz + tela |
| 06 | 36,5–40,9 s | **Google Flow** (`flow.google.com`, menus Personagens/Cenas) + prompt feito no **ChatGPT** ("Prompt vídeo joystick GTA 6") | voz + tela |
| 06 | 40,9–51 s | Shopee, link de afiliado, R$ 2.356 de comissão | voz + tela ("Métricas principais") |
| 11 | 0–5 s, 17–22 s | **ChatGPT** (criar a modelo; tirar a camisa da foto e deixar em fundo branco) | tela |
| 11 | 8,9–11 s, 26–29 s | **Claude** ("Faz a modelo que eu acabei de criar no GPT aparecer aqui do meu lado"; "Coloca essa roupa aqui na modelo…") | tela (💭 provável interface de outra ferramenta; o modelo de vídeo não aparece) |
| 09 | ~1:12 | **POLF.ai** ("Crie seu vídeo com IA") | tela |
| 12 | todo o vídeo | "Mindy (GTA 6)" (personagem de referência, sem ferramenta citada) | tela |

Nenhum vídeo mostra Higgsfield, Kling, Wan ou Runway. Nenhum mostra preço de ferramenta. Os valores que aparecem são de renda: R$ 2.356 (06) e Pix de R$ 305 e R$ 254 (09).
