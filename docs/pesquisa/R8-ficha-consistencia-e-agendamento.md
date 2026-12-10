# R8 — Ficha de personagem "completa", consistência em 500 vídeos e agendamento de postagens

**Data da pesquisa:** 2026-12-10
**Método:** buscas e leitura de páginas na web nesta data. Nenhum nome de pessoa ou do projeto foi usado nas buscas.
**Legenda:** `[V]` = lido na página oficial hoje · `[S]` = só fonte secundária (blog, revenda, resumo de busca) · `[NV]` = não achei / incerto.
**Lido antes:** SPEC-004, R5 (itens 3 e 4), R4 (parte B).

---

## 0. Resumo em 10 linhas

1. Todas as ferramentas líderes guardam **mais de uma imagem** por personagem: Kling 2–4 por elemento, Veo/Flow até 3 ingredientes, Genjutsu até 30 referências, Higgsfield Soul ID treina com 20–80 fotos.
2. Quem garante consistência "de verdade" em volume **treina algo** (Soul ID, LoRA, gêmeo digital do HeyGen a partir de 15 s de vídeo) ou usa **referência rica de vídeo** (Sora cameo, elemento de vídeo do Kling, HeyGen Avatar V).
3. **Dentes são um problema conhecido:** o HeyGen admitiu que o Avatar IV não preservava os dentes da referência; o Avatar V passou a tratar "estrutura dentária" como traço fixo de identidade e tem uma recompensa de treino só para qualidade de dentes. O vazamento de identidade do vídeo-guia é um problema estudado em artigos.
4. Nossa ficha mínima não tem expressões (nem sorriso com dentes), costas, mãos, roupas em imagem, voz, cenário padrão nem descrição de dentes. É aí que está o vazamento que vimos.
5. LoRA de personagem custa pouco em serviço pronto: US$ 2–6,40 por treino de 1.000 passos na fal, 10–30 imagens.
6. Recomendação: **referência sempre + LoRA como segundo trilho depois da ficha congelada**, ambos medidos contra o mesmo mestre congelado.
7. Agendadores de primeira linha: horários fixos por conta (semana), "próximo horário livre", data exata, reciclagem, melhor horário, variação aleatória de minutos, aprovação, limites por rede.
8. Limites oficiais: TikTok ~15 posts/dia por conta (compartilhado entre apps) e 6 chamadas/min; Instagram 100 posts/24 h (a mesma página também diz 50); YouTube 100 envios/dia por projeto (página atual).
9. Rótulo de IA existe nas três APIs: TikTok `is_aigc`, Instagram `is_ai_generated`, YouTube `status.containsSyntheticMedia`.
10. Código aberto: Postiz (AGPL-3.0) serve como serviço separado; Mixpost Lite (MIT) é fraco nas redes que importam. Vale mais copiar as **ideias** do que o código.

---

## PARTE A — Fichas de personagem nas ferramentas

### A1. Ferramenta por ferramenta

| Ferramenta | Quantas imagens / o quê | Treina ou referencia? | Guarda além das imagens | Fonte |
|---|---|---|---|---|
| **Higgsfield Soul ID** | Mínimo 20, até 80 fotos; ângulos e expressões variados (repetir a mesma pose piora); **pelo menos uma de corpo inteiro** (só rosto é ponto fraco); rosto claro e bem iluminado, sem sombra dura; sem óculos escuros, chapéu, cachecol; sem rosto cortado; uma pessoa por foto | **Treina** ("poucos minutos"); plano pago; o personagem **não é exportável** | Nome do personagem; escolhido numa aba "Character" | `[V]` https://higgsfield.ai/creator-hub/help-center/ai-models/how-do-i-create-and-use-a-soul-id-character |
| **Higgsfield Genjutsu** | Até **30 referências** por geração: personagens, roupas, objetos, locais, produtos, guarda-roupa; vídeo de origem de 4 a 30 s. Dois modos: Motion Transfer (mantém movimento, câmera e tempo e reconstrói a cena pelas referências) e Object Swap (troca um personagem/roupa/objeto e mantém o resto) | **Referência a cada geração** | Custo em créditos mostrado antes de gerar; uso comercial liberado pelos termos. Resolução e uso do Soul ID não informados na página | `[V]` https://higgsfield.ai/genjutsu |
| Genjutsu Lite (20/10/2026) | Até 10 referências, 720p/1080p, clipes de 4–30 s | referência | — | `[S]` resumo de busca de https://higgsfield.ai/blog/higgsfield-genjutsu |
| Dica de criador no Higgsfield | Para dentes que somem no lip-sync: escrever "Use the teeth from the motion video" — ou seja, por padrão os **dentes vêm do vídeo-guia** | — | — | `[S]` https://alici.ai/formulas/media/andyhan-ai/de4f8dde-2e91-5fd6-b70a-3fd12c8d37fe-higgsfield-motion-control-teeth-prompt-tutorial |
| **Kling Element Library (3.0 Omni / O1)** | Elemento com várias imagens: **2 a 4** (1 principal **de frente** + 1–3 de outros ângulos/detalhes). Ou elemento de **vídeo** de 3–8 s de um personagem, de preferência com vários ângulos. Gera vistas extras a partir de 1 imagem (O1 Image) | **Referência** | **Voz vinculada** (clipe de 5–30 s de uma pessoa falando, áudio limpo, ritmo moderado, voz neutra) ou voz da biblioteca; **nome único**; **descrição** (manual ou automática) com características centrais, detalhes-chave **e traços que o modelo deve ignorar**. Tipos de elemento: personagem, animal, objeto, **figurino**, **cenário**, outros. Até 4 elementos com vídeo de entrada, 7 sem; biblioteca de 30 a 500 elementos conforme plano | `[V]` https://kling.ai/quickstart/klingai-element-library-3-user-guide |
| Kling O3 (referência para vídeo) | Imagem de frente obrigatória + 1–3 ângulos opcionais (lado, 45°, costas). Guia alerta: só frente + um lado → o modelo "adivinha" o resto e roupa/cabelo mudam ao virar | referência | — | `[S]` https://fal.ai/models/fal-ai/kling-video/o1/reference-to-video · https://invideo.io/blog/kling-omni-elements/ |
| **Google Flow / Veo 3.1** | "Ingredients to Video": até **3** imagens de referência por geração (personagem, objeto, estilo). Painel **Characters** no projeto: personagem com **nome e voz**, chamado no prompt por `@Nome`. Voz consistente: referência de voz de um só falante no prompt | referência | nome, voz, descrição | `[S]` https://blog.google/innovation-and-ai/technology/ai/veo-3-1-ingredients-to-video/ · `[S]` resumo de https://support.google.com/flow/answer/16353334 · API com 1–2 imagens por personagem `[NV]` https://useapi.net/blog/260605 |
| **HeyGen Avatar V / IV** | Gêmeo digital a partir de **~15 s de vídeo** (mais tempo não melhora); "look" base = foto clara de close ou meio corpo, usada como "referência de identidade para toda roupa e cena"; depois gera **looks** (roupa, cenário, ângulo) por texto. Avatar V só para looks de vídeo; looks de foto usam Avatar IV | **Treina** (gêmeo) + looks por referência | **Clone de voz** separado ("fortemente recomendado"); até 500 looks por vaga | `[V]` https://help.heygen.com/en/articles/14602974-avatar-v-is-now-available-on-heygen · limite de 500 looks `[S]` https://help.heygen.com/en/articles/10034438 |
| HeyGen — dentes | Webinar (abr/2026): "Teeth consistency — the model now preserves your teeth from the reference video (a known issue in Avatar IV)"; trocar roupa sem alterar dentes ainda era "known issue". Relatório técnico: identidade inclui "dental structure, skin texture, facial geometry, hair, and accessories"; condiciona na sequência inteira de tokens do vídeo de referência (não num vetor de identidade); amostra vários quadros de ângulos e expressões; recompensa de treino "Teeth Quality" | — | — | `[S]` resumo de https://community.heygen.com/public/resources/avatar-v-live-webinar-recap-top-questions-answered-2026-04-16 · `[V]` https://www.heygen.com/research/avatar-v-model |
| HeyGen Photo Avatar / Personal Model | Grupo de fotos da mesma pessoa; luz consistente, traços claros, fundo sem distração; frente, boa luz, expressão neutra. "Personal Model": mínimo 10 fotos, 30+ para melhor resultado | treina o grupo | — | `[S]` https://docs.heygen.com/docs/create-and-train-photo-avatar-groups · https://community.heygen.com/public/resources/generate-more-realistic-avatar-looks-with-personal-model-a-complete-guide |
| **Synthesia** | Avatar de foto: foto clara, bem iluminada, só a pessoa, idealmente da cintura para cima, e **"mostre os dentes" para melhor sincronia labial**. Avatar de estúdio: 3 vídeos lendo roteiro + vídeo de consentimento. Express-2 permite trocar roupa e fundo | treina | roupa/fundo personalizáveis no Express-2 | `[S]` resumo de https://help.synthesia.io/en/articles/13603121-how-do-i-create-personal-avatars-from-photo · https://docs.synthesia.io/docs/personal-avatars-from-photo |
| **Runway (References / Act-Two)** | Em geral **1** referência boa; onde aceita várias, 2–3 (frente, perfil, 3/4); ≥1024 px no lado menor; foco nítido no rosto; luz uniforme; fundo neutro; nada cobrindo o rosto; evitar ângulos extremos. Biblioteca com **@tags** (`@protagonista`). Dicas: testar 3–5 cenas simples primeiro, mudar uma variável por vez, **não contradizer a referência no prompt** (cabelo, idade, traços ficam com a referência). Act-Two: vídeo de atuação + imagem/vídeo do personagem, 5 créditos/s, até 30 s, um personagem | referência | biblioteca nomeada | `[V]` https://runway.com/resources/ai-character-references-tips · `[S]` https://help.runwayml.com/hc/en-us/articles/42311337895827 |
| Runway — alerta | A mesma página recomenda **reaproveitar saídas boas como novas referências** — isso é exatamente o que causa deriva em série; nós não devemos fazer | — | — | `[V]` idem |
| **Midjourney** | Omni Reference `--oref <imagem>` (só V7), força `--ow` (padrão 100; faixa 0/1–1000; acima de ~400 tende a artefato). Com `--ow` baixo, "super-especificar" no texto o que preservar. `--cref` era o equivalente da V6 | referência (1 imagem) | — | `[S]` https://updates.midjourney.com/omni-reference-oref/ · https://docs.midjourney.com/hc/en-us/articles/36285124473997 |
| **Leonardo** | Character Reference (1+ imagens, sem treino); modelo treinado: "pelo menos 10, melhor 15+" | ambos | — | `[S]` https://intercom.help/leonardo-ai/en/articles/8584503-creating-consistent-characters |
| **OpenArt Characters** | "a partir de uma imagem ou descrição"; número exato não achado | `[NV]` | — | `[S]` https://www.producthunt.com/p/openart/openart-consistent-characters |
| **Sora (cameo/personagens)** | Personagem criado a partir de **vídeo** (gravado/enviado), com nome de usuário próprio, chamável em outros vídeos; pode derivar em poses extremas e clipes longos | referência de vídeo | nome/@ | `[S]` https://www.macrumors.com/2025/10/30/openai-sora-app-character-cameos-video-stitching/ · https://flick.art/blog/img2img-consistent-character/sora |

### A2. Caminho aberto (estado atual)

| Peça | O que achei | Fonte |
|---|---|---|
| LoRA na fal | FLUX 3 Image Klein: US$ 0,0043/passo (1.000 passos = US$ 4,30) · FLUX.1 dev rápido: US$ 2 / 1.000 passos (mín. 4 imagens) · FLUX.1 retrato: US$ 6 / 2.500 passos (10+ imagens) · FLUX.2 dev: US$ 6,40 / 1.000 passos (10+ imagens) · Kontext dev: US$ 2,50 · Klein edit: US$ 4,22 com 1 imagem de entrada. Conselho: testar 500, 1.000 e 2.000 passos; passos demais fazem a saída **copiar o conjunto de treino**. "Treine quando a mesma identidade tiver de valer em centenas ou milhares de imagens ou quando a edição por referência derivar" | `[V]` https://fal.ai/learn/devs/how-to-fine-tune-flux-with-the-api |
| Z-Image (Turbo) trainer | US$ 2,26 por 1.000 passos (100 a 10.000); saída: pesos LoRA Diffusers | `[V]` https://fal.ai/models/fal-ai/z-image-trainer |
| Z-Image Base trainer | US$ 0,85 por 1.000 passos | `[S]` resumo de busca de https://fal.ai/models/fal-ai/z-image-base-trainer — conferir |
| Wan 2.2 trainer | US$ 0,0045/passo (1.000 = US$ 4,50) na fal; WaveSpeed a partir de US$ 3 | `[S]` https://fal.ai/models/fal-ai/wan-22-image-trainer |
| Qwen-Image LoRA (Replicate) | H100 a US$ 0,001525/s; tempo por treino não achado | `[S]` https://replicate.com/qwen/qwen-image-lora-trainer |
| Quantas imagens | 15–30 distintas (plano de 24: ~10 closes, ~8 meio corpo, ~6 corpo inteiro) | já no R5 `[S]` |
| Identidade sem treino | InfiniteYou (ByteDance, ICCV 2025) relata identidade melhor que PuLID-FLUX e IP-Adapter; PuLID-FLUX tem efeito "copia e cola" do rosto. Qwen-Image-Edit prioriza obedecer o texto e "negligencia geometria facial" (análise de 2026). Sem benchmark independente recente comparando com LoRA | `[S]` https://arxiv.org/abs/2503.16418 · https://arxiv.org/html/2602.18752 |
| Wan-Animate + LoRA | O README oficial do Wan2.2 desaconselha LoRA treinada em Wan 2.2 junto com o Animate | R5 `[V]` |
| Vazamento de identidade do vídeo-guia | Causa principal: a representação de movimento extraída do guia ainda carrega identidade; correções estudadas: separar identidade de expressão (modelo 3D de rosto), trocar a pessoa nos dados de expressão durante o treino | `[S]` https://arxiv.org/html/2507.01390v1 (FixTalk) · https://arxiv.org/html/2506.16852v1 |
| Dentes em vídeo falado | OrthoNet (IJCAI 2025): dentes instáveis (encolhem/esticam entre quadros) são falha central; tratam a região dos dentes como **reconstrução (inpainting)** | `[S]` https://www.ijcai.org/proceedings/2025/211 |

---

## Respostas objetivas

### 1. Composição ideal da ficha "completa"

Síntese das exigências acima (Higgsfield 20–80 com corpo inteiro; Kling frente + ângulos + costas; Runway ≥1024 px, luz uniforme, fundo neutro; Synthesia "mostre os dentes"; HeyGen multi-vista e multi-expressão). Proposta, **32 imagens no núcleo** + roupas e cenários:

| Bloco | Imagens | Detalhe |
|---|---|---|
| Mestre | 1 | frente, neutra, cabeça e ombros, olhar na câmera |
| Giro de rosto | 7 | 3/4 esq, 3/4 dir, perfil esq, perfil dir, levemente de cima, levemente de baixo, nuca |
| Expressões (close) | 9 | sorriso fechado; **sorriso aberto com dentes (frente)**; **sorriso aberto com dentes (3/4)**; riso; falando "A"; falando "O/U"; surpresa; séria; olhos fechados |
| Dentes | 1 | close da boca sorrindo, dentes nítidos (a "régua dos dentes") |
| Corpo | 6 | corpo inteiro frente, 3/4, perfil, **costas**; meio corpo frente; sentado |
| Mãos | 3 | dorso, palma, segurando objeto do tamanho de um produto |
| Roupa assinatura | 2 | meio corpo e corpo inteiro (+2 por roupa nova) |
| Cenário padrão | 3 | placa vazia + personagem no enquadramento típico 9:16 |

Padrões: ≥1024 px no lado menor (Runway `[V]`), 2K quando o gerador permitir; **fundo neutro cinza-claro e luz difusa uniforme** em giro, expressões, dentes, corpo e mãos (Runway `[V]`, Higgsfield `[V]`); mesma roupa neutra no giro; nada cobrindo o rosto. Subconjuntos por destino: 2–4 (Kling), 3 (Veo), 4 personagens (Nano Banana), até 30 (Genjutsu), 15–30 (LoRA).

### 2. Referência × LoRA × os dois

- **Só referência:** barato, sem treino, troca fácil de roupa; mas deriva em plano aberto e em perfil (nosso perfil deu 0,58) e "adivinha" o que não está na ficha (Kling, `[S]`) — foi assim que os dentes vieram da atriz.
- **Só LoRA:** trava a identidade em texto puro; risco de copiar o conjunto de treino com passos demais (fal `[V]`); **congela também os defeitos** do conjunto (um dente errado na ficha vira regra); não combina com Wan-Animate (R5 `[V]`); amarra a um modelo.
- **Os dois juntos:** o que os serviços que mais seguram identidade fazem (Soul ID treinado + referência; HeyGen gêmeo + look de referência; guia RunComfy Wan I2V: LoRA **e** referência, R5 `[S]`). Para 500 vídeos, **é o mais consistente** — sem benchmark independente que prove `[NV]`.
- **Custo:** US$ 2–6,40 por treino de 1.000 passos na fal (`[V]`), 10–30 imagens; testar 3 durações = ~US$ 7–20 por personagem. Tempo em placa própria: 1,3–2,2 h numa RTX 5090 para Wan 2.2 (R5 `[S]`).
- **Riscos:** licença de quem gerou as imagens do treino (R5: H3-Image proíbe), dependência de modelo, e precisar refazer se o modelo base mudar.

### 3. Como evitar deriva

1. **Gerar sempre do conjunto-mestre congelado**, nunca de saída anterior (o Runway recomenda o contrário — não seguir `[V]`).
2. **Ficha versionada** (v1, v2…); cada vídeo grava qual versão usou; mudar ficha = nova versão aprovada, nunca edição silenciosa.
3. **Nota de semelhança contra o mestre** em todo quadro-chave e em quadros do vídeo, com limiar calibrado (D3 da SPEC-004) e por ângulo.
4. **Conjunto de teste fixo** ("canário"): 5–10 pedidos fixos rodados a cada nova versão de modelo/ficha e comparados com a rodada anterior.
5. **Auditoria periódica** (ex.: a cada 25 vídeos, 1 amostra cega para o fundador).
6. Modelo e versão fixos por personagem; se o provedor trocar o modelo, roda o canário antes de continuar.
7. Voz: guardar as amostras originais — o mesmo áudio gera clones um pouco diferentes (ElevenLabs `[S]`).

### 4. Dentes bonitos e sem vazamento do ator

1. **Referência de sorriso com dentes** (frente e 3/4) + close de dentes na ficha e **enviada junto** sempre que a tomada tiver boca aberta (Synthesia pede dentes à mostra para a boca `[S]`; HeyGen trata dentes como traço fixo de identidade `[V]`).
2. **Descrição fixa dos dentes na bíblia** (campo novo `dentes`: "retos, brancos naturais, sem espaço entre os da frente…") e negativo fixo ("sem diastema, sem dente faltando").
3. Instrução fixa no pedido: "do quadro, copie só pose, expressão e luz; identidade, **inclusive dentes**, pintas e formato do rosto, vêm só da ficha".
4. **Análise da fonte marca riscos do ator** (dentes separados, pintas, aparelho) para o juiz checar aquela região.
5. **Passo de boca:** se reprovado, refazer só a região da boca com a referência de dentes (inpainting, como OrthoNet `[S]`), não o quadro inteiro.
6. **Juiz com critério de dentes:** recorte da boca comparado com o close de dentes da ficha (perguntas sim/não a um modelo de visão: espaço entre dentes? número/alinhamento? cor?), além da nota SFace (que não vê dentes).

### 5. Voz, corpo, roupas, cenário

- **Voz:** a voz é parte da ficha (Kling vincula voz de 5–30 s ao elemento `[V]`; Flow guarda voz com o personagem `[S]`; HeyGen recomenda clone `[V]`). Guardar `provedor`, `modelo`, `voice_id`, ajustes (estabilidade, semelhança) e amostra de referência; nunca "o modelo mais novo" automático. Atenção: no ElevenLabs o **clone profissional só pode ser da própria voz** do dono da conta (`[S]`); para personagem sintética, usar voz projetada/licenciada.
- **Corpo:** altura, tipo físico e proporções por escrito (R5) + corpo inteiro frente/3/4/perfil/costas.
- **Guarda-roupa:** cada roupa como "elemento" com imagens próprias e descrição (Kling tem tipo "Figurino" `[V]`; Genjutsu aceita guarda-roupa como referência `[V]`; HeyGen "looks" `[V]`).
- **Cenário:** cenário padrão do projeto como elemento com imagens (Kling tipo "Cenário" `[V]`; Genjutsu "locations" `[V]`), trocável por vídeo.

### 6. O que elas têm e nossa ficha não tem (ordem de impacto)

1. Expressões, sorriso com dentes e descrição dos dentes.
2. Várias imagens da ficha por geração (temos 1–2; Kling 4, Nano Banana 4, Genjutsu 30).
3. Voz ligada ao personagem.
4. Roupas como elementos com imagem (looks).
5. Cenário padrão como elemento.
6. Costas e giro completo (o modelo inventa o que não vê).
7. Descrição com "traços a ignorar" (Kling).
8. Identidade treinada (LoRA / Soul ID) como segundo trilho.
9. Identidade a partir de vídeo curto (jeito, gestos: HeyGen 15 s, Kling 3–8 s, Sora).
10. Biblioteca com nomes/@ por projeto e canário de regressão.

---

## PARTE B — Agendamento de postagens

### B1. Como as ferramentas fazem

| Recurso | Quem tem | Fonte |
|---|---|---|
| Horários fixos **semanais por conta**; "adicionar à fila" ocupa o próximo horário livre; mudar a grade move o que está na fila, mas não o que tem data exata; meta "3× por semana" gera os horários | Buffer `[V]` | https://support.buffer.com/articles/setting-up-your-timezones-and-posting-schedules-P4iSag90Fl |
| Preencher automaticamente N horários numa janela (ex.: 7 posts entre 8h e 9h); reciclagem que preenche horários livres com intervalo (`gap` dia/semana/mês), **pausável**; recorrente = horário exato | Publer `[S]` | https://publer.com/docs/posting/create-posts/publishing-methods/recycling-posts · https://help.publer.io/en/article/how-to-set-up-a-posting-schedule-cxg8y2/ |
| Categorias de conteúdo com grade própria; "evergreen" volta para a fila; "share once" sai | SocialBee `[S]` | https://help.socialbee.com/article/73-evergreen-vs-share-once |
| Melhor horário automático com base nos últimos 30 dias (cai para padrão do setor sem dados) | Hootsuite `[S]` | https://www.hootsuite.com/platform/best-time-to-post-on-social-media |
| Melhor horário + publicação automática | Later `[S]` | https://later.com/blog/best-time-to-post-feature/ |
| **Variação aleatória de minutos**: Typefully ±4 min; HubSpot "publicar como humano" ±10 min; AutoTweet ±15 (até ±30); Vista Social escalona 5–15 min entre perfis | vários `[S]` | https://typefully.com/changelog/natural-posting-times-109 · https://knowledge.hubspot.com/social/create-a-custom-social-publishing-schedule · https://support.vistasocial.com/hc/en-us/articles/52472728396955-How-to-stagger-publishing-times |
| Limites por rede no próprio agendador: Instagram 100 (via Página) ou 50 (login direto) / 24 h; YouTube 10 (grátis) ou 20 (pago); TikTok sem número público, deixar ≥5 min entre posts | Metricool `[V]` | https://help.metricool.com/en/article/daily-posting-limits-on-social-media-kcqb91 |
| Aprovação por "cliente" com link de prévia; **não há trava**: aprovar é conversa, a pessoa move de rascunho para agendado; link de prévia é público | Postiz `[S]` | https://docs.postiz.com/general/approvals |
| Horários por canal (conveniência, não restrição); usados no auto-post por RSS "próximo horário livre" | Postiz `[S]` | https://docs.postiz.com/general/channels/time-slots |
| API: `add_to_queue=true` (próximo horário; padrão 9h, 12h, 17h horário de Nova York), grade editável por dia/hora/fuso, prévia dos próximos horários, `scheduled_date` até 365 dias, editar/apagar agendados | Upload-Post `[S]` | https://docs.upload-post.com/api/queue-system |
| API: várias grades nomeadas, posts vão para o próximo horário; apagar post **não libera** o horário; sem aleatoriedade | Ayrshare `[V]` | https://www.ayrshare.com/docs/apis/auto-schedule/overview |
| API: `scheduledFor` + fuso; `null` = rascunho; fila e novas tentativas automáticas; menciona divulgação de IA no TikTok | Zernio `[S]` | https://docs.zernio.com/platforms/tiktok |
| Post for Me: existe; a partir de ~US$ 10/mês, 9 redes (só fonte secundária) | `[S]` | https://www.producthunt.com/products/post-for-me |
| Blotato: tem "Weekly posting schedule" (página de API encontrada, conteúdo não lido) | `[NV]` | https://help.blotato.com/sitemap.md |

### B2. Limites oficiais das APIs e rótulo de IA

| Rede | Limite | Rótulo de IA | Outras regras | Fonte |
|---|---|---|---|---|
| **TikTok** | "typically around 15 posts per day / creator account", **compartilhado entre todos os apps**; 6 chamadas/min por token (erro 429) | `is_aigc` (opcional, padrão falso; marca a descrição como gerada por IA) | App não auditado só publica em `SELF_ONLY` (privado); a pessoa escolhe a privacidade num menu **sem valor padrão**; declaração de consentimento antes do botão publicar; `brand_content_toggle`/`brand_organic_toggle` | `[V]` https://developers.tiktok.com/doc/content-sharing-guidelines · https://developers.tiktok.com/doc/content-posting-api-reference-direct-post |
| **Instagram** | "100 API-published posts within a 24-hour moving period" — a mesma página diz 50 na seção de carrossel; consultar `GET /<IG_ID>/content_publishing_limit` | `is_ai_generated=true` no contêiner | Reels: `media_type=REELS`; Meta pede que o app controle o limite, "especialmente se agendar" | `[V]` https://developers.facebook.com/docs/instagram-platform/content-publishing/ |
| **YouTube** | `videos.insert`: cota própria de envio, 1 unidade, **100 envios/dia e 100/min por projeto** (página atual; versões antigas citam 1.600 ou 100 unidades da cota de 10.000) | `status.containsSyntheticMedia` | `status.publishAt` (agendar) só com vídeo `private` nunca publicado; mais cota exige auditoria | `[V]` https://developers.google.com/youtube/v3/docs/videos/insert · https://developers.google.com/youtube/v3/docs/videos · `[S]` https://developers.google.com/youtube/v3/determine_quota_cost |

### B3. O que um agendador de primeira linha oferece (lista de opções)

1. Fila por conta com grade semanal de horários (dia × hora × fuso).
2. "Próximo horário livre" e "data exata", lado a lado.
3. Intervalo fixo ("1 a cada X horas") gerando a grade; preencher N horários numa janela.
4. Janela permitida por dia (não postar fora de 8h–22h).
5. Variação aleatória de ±N minutos por post e escalonamento entre contas.
6. Limite por dia por conta e por rede (respeitando o oficial: TikTok 15, IG 100/50, YT 100/projeto) e intervalo mínimo entre posts.
7. Pausar conta / pausar fila / pausar reciclagem.
8. Reciclagem de "evergreen" com intervalo mínimo entre repetições.
9. Melhor horário automático pelos dados da própria conta (com padrão de mercado no início).
10. Aprovação antes de postar **com trava** (o Postiz não trava; nós devemos travar).
11. Rótulo de IA ligado por padrão e não desligável para vídeos da fábrica.
12. Prévia dos próximos horários; calendário; nova tentativa automática com espera; registro de cada publicação.

### B4. Abertos que valem reaproveitar

- **Postiz** — AGPL-3.0, ~43,5 mil estrelas, API pública, MCP, horários por canal, "customers", repetição de posts `[V]` https://github.com/gitroomhq/postiz-app. Usar só como **serviço separado** (AGPL contamina código misturado). Self-host exige aprovar apps na Meta, YouTube e TikTok ("pode levar semanas").
- **Mixpost Lite** — MIT `[V]` https://github.com/inovector/mixpost; mas Instagram/TikTok só no Pro pago (R4 `[S]`). Não vale.
- Conclusão: o **motor de agenda é simples** (grade + fila + limites + aleatoriedade) e cabe no nosso Python; a publicação continua por agregador auditado (R4) ou API oficial, atrás da interface `Publisher`.

---

## O que incluir no projeto (prioridade)

1. **Ficha "padrão" com expressões e dentes:** sorriso com dentes (frente e 3/4), close de dentes, falando A/O, costas; campo `dentes` + negativos fixos na bíblia.
2. **Pedido de quadro com várias imagens da ficha** (até o limite do provedor) e instrução fixa "do quadro só pose/expressão/luz; identidade e dentes só da ficha".
3. **Juiz de boca/dentes** (recorte + perguntas sim/não) ao lado do SFace; refação só da boca quando reprovar.
4. **Marcar riscos do ator na análise da fonte** (dentes separados, pintas).
5. **Ficha versionada + regra "só do mestre congelado" + canário fixo** a cada troca de modelo.
6. **Voz na ficha** (provedor, modelo, voice_id, ajustes, amostra) — SPEC-005.
7. **Guarda-roupa e cenário padrão como elementos com imagens**, trocáveis por vídeo.
8. **Agendador próprio:** grade por conta, intervalo, janela, ±minutos, limites oficiais, pausa, aprovação com trava, rótulo de IA sempre ligado.
9. **LoRA como segundo trilho** depois da ficha congelada e aprovada (~US$ 2–6 por treino; avisar antes).
10. Identidade por vídeo curto (jeito/gestos) — estudar depois.

---

## Não verificado (consolidado)

- Número exato de imagens do OpenArt; limites atuais do Flow (planos, API); detalhes de Sora em dez/2026.
- Preço do Z-Image Base trainer (US$ 0,85) e do Wan 2.2 trainer — só resumo de busca.
- Ganho medido de LoRA + referência sobre só referência (nenhum benchmark independente).
- Se o problema de dentes do HeyGen ao trocar roupa foi resolvido.
- Limite diário do Instagram: 100 ou 50 (a página oficial diz os dois).
- Conteúdo da agenda do Blotato e preço do Post for Me.
- Se a variação aleatória de minutos reduz de fato punição de conta (só marketing de fornecedor).

## Fontes (todas citadas acima)

Higgsfield: https://higgsfield.ai/creator-hub/help-center/ai-models/how-do-i-create-and-use-a-soul-id-character · https://higgsfield.ai/genjutsu · https://higgsfield.ai/blog/higgsfield-genjutsu
Kling: https://kling.ai/quickstart/klingai-element-library-3-user-guide · https://fal.ai/models/fal-ai/kling-video/o1/reference-to-video · https://invideo.io/blog/kling-omni-elements/
Google: https://blog.google/innovation-and-ai/technology/ai/veo-3-1-ingredients-to-video/ · https://support.google.com/flow/answer/16353334 · https://useapi.net/blog/260605
HeyGen: https://help.heygen.com/en/articles/14602974-avatar-v-is-now-available-on-heygen · https://www.heygen.com/research/avatar-v-model · https://community.heygen.com/public/resources/avatar-v-live-webinar-recap-top-questions-answered-2026-04-16 · https://docs.heygen.com/docs/create-and-train-photo-avatar-groups · https://help.heygen.com/en/articles/10034438
Synthesia: https://help.synthesia.io/en/articles/13603121-how-do-i-create-personal-avatars-from-photo · https://docs.synthesia.io/docs/personal-avatars-from-photo
Runway: https://runway.com/resources/ai-character-references-tips · https://help.runwayml.com/hc/en-us/articles/42311337895827
Midjourney: https://updates.midjourney.com/omni-reference-oref/ · https://docs.midjourney.com/hc/en-us/articles/36285124473997
Leonardo/OpenArt/Sora: https://intercom.help/leonardo-ai/en/articles/8584503-creating-consistent-characters · https://www.producthunt.com/p/openart/openart-consistent-characters · https://www.macrumors.com/2025/10/30/openai-sora-app-character-cameos-video-stitching/ · https://flick.art/blog/img2img-consistent-character/sora
Aberto/LoRA: https://fal.ai/learn/devs/how-to-fine-tune-flux-with-the-api · https://fal.ai/models/fal-ai/z-image-trainer · https://fal.ai/models/fal-ai/z-image-base-trainer · https://fal.ai/models/fal-ai/wan-22-image-trainer · https://replicate.com/qwen/qwen-image-lora-trainer · https://arxiv.org/abs/2503.16418 · https://arxiv.org/html/2602.18752
Vazamento/dentes: https://arxiv.org/html/2507.01390v1 · https://arxiv.org/html/2506.16852v1 · https://www.ijcai.org/proceedings/2025/211 · https://alici.ai/formulas/media/andyhan-ai/de4f8dde-2e91-5fd6-b70a-3fd12c8d37fe-higgsfield-motion-control-teeth-prompt-tutorial
Voz: https://elevenlabs.io/docs/voices/voice-cloning/professional-voice-cloning
Agendadores: https://support.buffer.com/articles/setting-up-your-timezones-and-posting-schedules-P4iSag90Fl · https://publer.com/docs/posting/create-posts/publishing-methods/recycling-posts · https://help.publer.io/en/article/how-to-set-up-a-posting-schedule-cxg8y2/ · https://help.socialbee.com/article/73-evergreen-vs-share-once · https://www.hootsuite.com/platform/best-time-to-post-on-social-media · https://later.com/blog/best-time-to-post-feature/ · https://typefully.com/changelog/natural-posting-times-109 · https://knowledge.hubspot.com/social/create-a-custom-social-publishing-schedule · https://support.vistasocial.com/hc/en-us/articles/52472728396955-How-to-stagger-publishing-times · https://help.metricool.com/en/article/daily-posting-limits-on-social-media-kcqb91 · https://docs.postiz.com/general/approvals · https://docs.postiz.com/general/channels/time-slots · https://docs.upload-post.com/api/queue-system · https://www.ayrshare.com/docs/apis/auto-schedule/overview · https://docs.zernio.com/platforms/tiktok · https://www.producthunt.com/products/post-for-me · https://github.com/gitroomhq/postiz-app · https://github.com/inovector/mixpost
APIs: https://developers.tiktok.com/doc/content-sharing-guidelines · https://developers.tiktok.com/doc/content-posting-api-reference-direct-post · https://developers.facebook.com/docs/instagram-platform/content-publishing/ · https://developers.google.com/youtube/v3/docs/videos/insert · https://developers.google.com/youtube/v3/docs/videos · https://developers.google.com/youtube/v3/determine_quota_cost
