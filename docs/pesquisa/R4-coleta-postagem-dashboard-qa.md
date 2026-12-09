# R4 — Coleta, postagem, dashboard, MCP e QA para a "fábrica de vídeos com IA"

- **Data da pesquisa:** 2026-12-09
- **Método:** busca na web ao vivo + leitura de docs oficiais, páginas de preço e API pública do GitHub (estrelas, licença, último push, último release consultados em 2026-12-09).
- **Legenda de confiança:**
  - **[V]** = verificado nesta sessão em fonte primária (doc oficial, página de preço do fornecedor, repositório).
  - **[V2]** = verificado apenas em fonte secundária (imprensa, blog de terceiro, resumo de busca). Tratar como indício forte, não como fato.
  - **[NV]** = NÃO VERIFICADO nesta sessão (conhecimento prévio do analista ou inferência). Confirmar antes de decidir.
- "Último push" = campo `pushed_at` da API do GitHub (qualquer branch), não necessariamente commit na branch principal.

---

## 0. Resumo executivo (escolhas ranqueadas)

| Bloco | 1ª escolha | 2ª escolha | Custo estimado | Precisa de aprovação? |
|---|---|---|---|---|
| A. Coleta | YouTube: **API oficial** (grátis). Instagram/TikTok/Facebook: **ScrapeCreators** (pay-as-you-go, créditos não expiram) | **Apify** (actors oficiais IG Reel + Clockworks TikTok) como fallback; Business Discovery (IG oficial) para perfis profissionais | US$ 47 por 25 mil requisições (ScrapeCreators); Apify US$ 1,70–2,60 por 1.000 resultados | Não (YouTube: só chave de API) |
| B. Postagem | **Agregador com app TikTok já auditado** (Upload-Post ou Postiz Cloud) atrás de uma interface `Publisher` própria | Migrar YouTube e Meta para API oficial direta (contas próprias não exigem App Review) | US$ 24–50/mês (Upload-Post, 5–25 marcas) ou US$ 49/mês (Postiz Cloud, 30 canais) | TikTok direto: auditoria — e a diretriz oficial exclui "ferramenta interna". Meta/YouTube direto: não, para contas próprias |
| C. Dashboard | Next.js + shadcn (starter Kiranism, MIT) + Supabase + fila (Trigger.dev ou pgmq); revisão com player + aprovar/reprovar, sem editor de timeline completo | Remotion Player/Editor Starter se precisar de edição no navegador | Remotion grátis até 3 pessoas; acima: mín. US$ 100/mês (Automators); Editor Starter US$ 600 | Não |
| D. MCP | Servidor remoto **Streamable HTTP, stateless (spec 2026-07-28)**, SDK TypeScript v2 no mesmo backend; OAuth 2.1 via Supabase Auth (OAuth Server) | FastMCP (Python) + header estático (Bearer) para uso só do dono | US$ 0 (infra própria) | Não para conector customizado; só para entrar no diretório da Anthropic |
| E. QA | Cascata: gates determinísticos (ffmpeg) → identidade (AuraFace, Apache-2.0) → lip-sync (SyncNet) → áudio (UTMOSv2 + WER) → VLM com rubrica (Qwen3-VL) → amostragem humana | VideoScore2 / VBench como métricas auxiliares | GPU própria; custo marginal baixo | Não (atenção às licenças de modelos) |

**Três fatos que mudam o desenho do projeto:**

1. **TikTok:** as diretrizes oficiais da Content Posting API listam como uso NÃO aceitável "A utility tool to help upload contents to the account(s) you or your team manages" e "An app that copies arbitrary contents from other platforms to TikTok" [V]. Um app próprio da fábrica dificilmente passa na auditoria; sem auditoria os posts ficam `SELF_ONLY`. O caminho realista é um agregador já auditado.
2. **YouTube:** em 2026-11-02 o YouTube deixou de forçar como privado os uploads de projetos de API não verificados [V]; upload custa 1 unidade num balde próprio de 100/dia [V]. A API direta ficou trivial para contas próprias.
3. **Rotulagem de IA virou enforcement:** a Meta anunciou em 2026-12-02 que conteúdo realista de IA sem rótulo perde recomendação para não seguidores e reincidentes sofrem restrição no nível da conta [V2, Engadget]; o YouTube encerrou canais de "conteúdo inautêntico" em massa em 2026 [V2]. Persona de IA em escala é exatamente o alvo dessas políticas.

---

## A. Descoberta e coleta

### A1. Listar vídeos de um perfil público com métricas

#### A1.1 APIs oficiais — o que permitem para contas que NÃO são suas

| Plataforma | API | O que entrega para contas de terceiros | Limites / requisitos | Status |
|---|---|---|---|---|
| YouTube | Data API v3: `channels.list` → playlist de uploads → `playlistItems.list` → `videos.list` (estatísticas) | Tudo que é público: título, data, `viewCount`, `likeCount`, `commentCount`, duração | 10.000 unidades/dia; `playlistItems.list`, `videos.list`, `channels.list` = 1 unidade; `search.list` em balde próprio de 100/dia; novo `videos.batchGetStats` (jun/2026) com balde próprio de 10.000/dia | [V] |
| Instagram | Graph API — **Business Discovery** (`business_discovery.username(...)`) | Só contas **Business/Creator**: `followers_count`, `media_count`, mídias com `like_count`, `comments_count`, `view_count` (Reels; desde abr/2026 soma views de crosspost no Facebook) | Exige conta profissional própria + token. `like_count` omitido se o dono ocultou curtidas. Campos de download/áudio limitados em mídia de terceiros. Não cobre contas pessoais | [V] campos; nível de acesso necessário [NV] |
| Facebook | Graph API — recurso **Page Public Content Access** | Conteúdo público de Páginas de terceiros | Exige **App Review** (e, segundo guia de terceiro, verificação de negócio). Sem o recurso, app em modo live não lê nenhuma Página alheia. Cobertura específica de vídeos/Reels não confirmada | [V] exigência de review; cobertura de vídeo [NV] |
| TikTok | Research API | Dados públicos de contas e vídeos | **Vedada a uso comercial**: "creators, advertisers, and commercial users are not eligible"; só pesquisa acadêmica/sem fins lucrativos aprovada por projeto | [V] |
| TikTok | Display API (`video.list`, `user.info.basic`) | Vídeos do usuário que **autorizou** o app (via OAuth) | Não serve para perfis de terceiros que não fizeram login no seu app | [NV] — doc de overview não é explícita; comportamento conhecido |

**Conclusão:** só o YouTube resolve 100% pela via oficial. Instagram resolve parcialmente (perfis profissionais). TikTok e Facebook, na prática, não têm via oficial para um operador comercial pequeno.

Fontes: https://developers.google.com/youtube/v3/determine_quota_cost · https://developers.google.com/youtube/v3/revision_history · https://developers.facebook.com/docs/instagram-platform/instagram-api-with-facebook-login/business-discovery · https://developers.facebook.com/docs/instagram-platform/changelog · https://developers.facebook.com/docs/features-reference/page-public-content-access · https://developers.tiktok.com/docs/en/research-api-faq · https://developers.tiktok.com/doc/display-api-overview

#### A1.2 Ferramentas open-source

| Ferramenta | Repo | Licença | Maturidade (2026-12-09) | Estado por plataforma | Self-host |
|---|---|---|---|---|---|
| yt-dlp | https://github.com/yt-dlp/yt-dlp | Unlicense | 214 mil estrelas; release **2026.12.06**; push no dia | **YouTube:** funciona, mas exige runtime JS (Deno ≥ 2.3 recomendado) e componente `ejs`; cliente `web` removido temporariamente dos defaults em 2026.11.23 [V]. **Instagram:** sem extrator para a aba `/{user}/reels` (issue #16257 aberta desde mar/2026) — não lista Reels de um perfil de forma nativa [V]; vídeo individual costuma exigir cookies [V2]. **TikTok:** issues abertas no extrator de usuário (#17500 "secondary user ID", ago/2026; #17604, set/2026; #18045 cookies/UA, nov/2026) [V]. **Facebook:** várias quebras abertas (#17906 "Breaking change with videos", out/2026; #17720 Reels logado) [V] | Python ≥ 3.11 [V2], ffmpeg, Deno |
| instaloader | https://github.com/instaloader/instaloader | MIT | 14 mil estrelas; release **v4.16.1** (2026-11-29) | Vivo, mas acesso anônimo é fortemente limitado (401/429); logado, o limite é ainda mais severo e expõe a conta [V2, doc de troubleshooting] | Python |
| TikTok-Api | https://github.com/davidteather/TikTok-Api | MIT | 6,8 mil estrelas; push 2026-11-28 | Depende de navegador automatizado e tokens de sessão; frágil [NV] | Python + Playwright |
| instagrapi | https://github.com/subzeroid/instagrapi | não detectada pela API | 7,3 mil estrelas; push 2026-12-08 | API privada com login — maior risco de ban de conta [NV] | Python |

Leitura prática: yt-dlp é excelente para **baixar** um vídeo cuja URL você já tem (e para YouTube em geral). Para **listar perfis com métricas** no Instagram/TikTok/Facebook em dez/2026 ele não é confiável.

Fontes: https://github.com/yt-dlp/yt-dlp/releases · https://github.com/yt-dlp/yt-dlp/issues/16257 · https://github.com/yt-dlp/yt-dlp/issues/17500 · https://github.com/yt-dlp/yt-dlp/issues/17906 · https://github.com/yt-dlp/yt-dlp/wiki/PO-Token-Guide · https://instaloader.github.io/troubleshooting.html

#### A1.3 APIs de scraping pagas

| Serviço | Preço | Unidade | Observações | Status |
|---|---|---|---|---|
| **ScrapeCreators** | Grátis: 100 créditos (+ até 1.200 por tarefas). **Freelance US$ 47 = 25.000 créditos (US$ 1,88/1k req)**. Business US$ 497 = 500.000 (US$ 0,99/1k). Enterprise sob consulta | 1 crédito = 1 requisição na maioria dos endpoints; cache = 0 crédito; **créditos não expiram** | TikTok (`/v3/tiktok/profile/videos`), Instagram, YouTube (18 endpoints), Facebook (13 endpoints). Sem assinatura obrigatória | [V] https://scrapecreators.com/ |
| **Apify — Instagram Reel Scraper** (actor oficial `apify/instagram-reel-scraper`) | US$ 2,60/1k (plano Free) · US$ 2,30/1k (Starter) · "a partir de US$ 1,00/1k" em planos altos | por Reel | 221 mil usuários, nota 4,39 | [V] https://apify.com/apify/instagram-reel-scraper/pricing |
| **Apify — TikTok Scraper** (`clockworks/tiktok-scraper`) | "a partir de US$ 1,70/1k resultados", pay-per-event; extras cobrados à parte (download, filtros, transcrição) | por resultado | 423 mil usuários, nota 4,76, 97,8% de runs com sucesso | [V] https://apify.com/clockworks/tiktok-scraper/pricing |
| Apify — outros actors | Clockworks Video Scraper US$ 10/1k; Profile Scraper a partir de US$ 2,50/1k; actors comunitários de Reels de US$ 0,39 a US$ 10/1k | — | Qualidade varia muito | [V2] |
| **EnsembleData** | Free 50 unid./dia · Wood US$ 100/mês (1.500/dia) · Bronze US$ 200 (5.000/dia) · Silver US$ 400 (11.000/dia) · Gold US$ 800 (25.000/dia) · Platinum US$ 1.400 (50.000/dia) | Unidades diárias **sem acúmulo**; ex.: 1 unidade ≈ 10 posts de usuário TikTok; 1 unidade ≈ 10 Shorts | Piso de US$ 100/mês mesmo sem uso | [V] https://ensembledata.com/pricing |
| **Bright Data** (Web Scraper API / datasets sociais) | ~US$ 1,50/1k registros pay-as-you-go; planos comprometidos a partir de ~US$ 0,75–1,00/1k; página social cita "a partir de US$ 0,001/registro" e 5 mil registros grátis/mês | por registro entregue | Fontes divergem; conferir no site | [V2] https://brightdata.com/pricing/web-scraper-api |

**Conta de padaria (cenário: 5 marcas × 20 perfis de referência × varredura semanal, ~30 vídeos por perfil):**
- ScrapeCreators: 100 perfis × ~2 requisições × 4 semanas ≈ 800 créditos/mês → o pacote de US$ 47 dura mais de 2 anos nesse ritmo [cálculo do analista].
- Apify IG Reels: 100 perfis × 30 Reels × 4 = 12.000 Reels/mês ≈ US$ 28–31/mês.
- EnsembleData: US$ 100/mês fixo.

**Recomendação (confiabilidade × custo, dez/2026):**
1. **YouTube → API oficial** (gratuita, estável, sem risco de ToS).
2. **Instagram, TikTok, Facebook → ScrapeCreators** como provedor principal (menor custo de entrada, sem mensalidade, cobre as 4 redes).
3. **Apify** como fallback atrás da mesma interface `ReferenceSource` (os actors oficiais têm base grande de usuários e taxa de sucesso publicada).
4. **Business Discovery** como complemento "limpo" para perfis profissionais do Instagram.
5. **yt-dlp** apenas para download do arquivo quando necessário para transcrição.

Não foi possível verificar SLA/uptime real de nenhum scraper — fazer um teste de 2 semanas com 20 perfis antes de fixar o fornecedor [NV].

#### A1.4 Exposição de ToS / jurídica (duas linhas cada)

| Opção | Exposição |
|---|---|
| API oficial YouTube | Risco baixo. Obedecer às políticas de API (cache/atualização de dados, sem revenda de dados). [NV detalhes] |
| Business Discovery (IG) | Risco baixo; uso dentro do contrato da Meta. Limitado a contas profissionais e ao propósito aprovado do app. |
| Scraping **deslogado** de dados públicos via terceiro (ScrapeCreators, Apify, Bright Data, EnsembleData) | *Meta v. Bright Data* (N.D. Cal., jan/2024): os termos da Meta só proíbem scraping **logado**; coleta deslogada de dado público não violou o contrato [V2]. É decisão distrital, não vinculante, e a Meta desistiu do caso — o risco jurídico fica principalmente com o fornecedor, mas não é zero. |
| Scraping **logado** / API privada (instaloader com login, instagrapi, TikTok-Api com sessão) | Viola os termos das plataformas e põe em risco a conta usada (e contas vinculadas por dispositivo/IP). Nunca usar contas das marcas para isso. |
| yt-dlp | Download contraria os termos de serviço das plataformas; risco prático é bloqueio de IP. O risco maior é de **direito autoral** se o vídeo baixado for republicado ou usado além de análise interna. |
| Qualquer via | Dados de criadores são dados pessoais: LGPD/GDPR se aplicam ao armazenamento (base legal, retenção mínima) [NV]. Reescrever roteiro é mais seguro que reutilizar áudio/vídeo; "clonar" um criador identificável traz risco de imagem/concorrência desleal [NV]. |

Fontes: https://techcrunch.com/2024/01/24/court-rules-in-favor-of-a-web-scraper-bright-data-which-meta-had-used-and-then-sued · https://www.fbm.com/technology/publications/major-decision-affects-law-of-scraping-and-online-data-collection-meta-platforms-v-bright-data/ · https://blog.ericgoldman.org/?p=26009

### A2. Detecção de "outliers"

| Produto | Como define o score | Status |
|---|---|---|
| vidIQ Outliers | Views do vídeo ÷ desempenho **médio** típico do canal em período semelhante (ex.: canal de 1.000 views/vídeo com vídeo de 10.000 = 10x). Fórmula exata não publicada | [V2] https://support.vidiq.com/en/articles/9660010-outliers |
| 1of10 | Views do vídeo ÷ **mediana** do canal ("7.1x" = 7,1 vezes o que o canal costuma fazer). Janela e exclusões não publicadas | [V2] https://1of10.com/chrome-extension |
| ViewStats | Não encontrei definição oficial | [NV] |
| Guias de terceiros | Mediana dos uploads recentes, **excluindo o próprio vídeo** da base; média infla com um viral e distorce (mesmo vídeo: 4,2x pela média vs 8,6x pela mediana) | [V2] https://outlierkit.com/resources/outlier-scores/ |

Não existe padrão oficial — "7x" em uma ferramenta não é "7x" em outra.

**Open-source:** não encontrei implementação madura. Há o pacote `mutube` no PyPI ("alternativa open-source a 1of10/ViewStats", só YouTube) [NV — não inspecionado] e actors fechados no Apify (ex.: https://apify.com/nerolabs/viral-outlier-finder). É trivial implementar internamente.

**Fórmula recomendada para a fábrica [proposta do analista]:**

```
base      = últimos N (20–30) vídeos do MESMO perfil e MESMO formato (Short/Reel vs longo),
            excluindo o vídeo avaliado e vídeos com menos de 3–7 dias
score_x   = views / mediana(views da base)                      -- legível: "7,1x"
z_robusto = (ln(views) − mediana(ln(views_base))) / (1,4826 × MAD(ln(views_base)))
outlier   = score_x ≥ 5  E  z_robusto ≥ 3  E  tamanho da base ≥ 10
```

Guardar snapshots diários de views para calcular velocidade (views nas primeiras 24/72 h), que é melhor sinal que o total acumulado. Sinais secundários: comentários/views e compartilhamentos/views.

### A3. Projetos open-source "viral → baixar → transcrever → reescrever → regenerar → postar"

| Projeto | Repo | Licença | Estado (2026-12-09) | O que faz | Veredito |
|---|---|---|---|---|---|
| MoneyPrinterTurbo | https://github.com/harry0703/MoneyPrinterTurbo | MIT | **Vivo**: 148,5 mil estrelas, release v1.3.12 (2026-12-08) | Tema → roteiro → footage de banco → TTS → legendas → vídeo; API + CLI + Streamlit; README afirma upload automático para TikTok/IG/Shorts | **Aproveitar ideias**: abstração de provedores (LLM/TTS/footage), pipeline de legendas (timestamps do TTS ou faster-whisper), API com `/docs`. Não tem persona/avatar nem coleta de referências |
| OpenShorts | https://github.com/mutonby/openshorts | MIT | **Vivo**: 10,4 mil estrelas, push no dia | Clipping + "AI Shorts" com atores de IA; publica via Upload-Post | **Mais próximo do nosso caso**; estudar a integração de publicação e o fluxo de atores [V2 — README não lido na íntegra] |
| Postiz | https://github.com/gitroomhq/postiz-app | AGPL-3.0 | **Vivo**: 43,4 mil estrelas, v2.26.2 (2026-12-07) | Agendador completo com API pública e MCP | Usar como serviço (ver B5), não copiar código (AGPL) |
| Open-Generative-AI (ex-Open-Higgsfield-AI) | https://github.com/Anil-matcha/Open-Generative-AI | MIT | **Vivo**: 38,4 mil estrelas, push no dia | Front-end estilo Higgsfield sobre APIs de modelos | Referência de UI de "catálogo de apps/modelos" [NV qualidade do código] |
| hypit | https://github.com/hypit-ai/hypit | não detectada | 33 mil estrelas, push no dia | Promete "clonar qualquer vídeo viral com agentes" | Alegações próprias, licença indefinida — **não adotar sem auditoria** [NV] |
| MoneyPrinterV2 | https://github.com/FujiwaraChoki/MoneyPrinterV2 | AGPL-3.0 | 32,7 mil estrelas, push 2026-09 | Automação de Shorts/Twitter/afiliados | **Evitar**: AGPL + automação de navegador para postar [NV] = risco de ban |
| social-auto-upload | https://github.com/dreammis/social-auto-upload | MIT | 17,4 mil estrelas, push 2026-11-27 | Upload por automação de navegador em várias redes | **Evitar para produção**: contorna as APIs oficiais (violação de ToS, ban) [NV] |
| ShortGPT | https://github.com/RayVentura/ShortGPT | MIT | **Parado**: último push 2025-02-10 | Motores de short/tradução/edição com markup para LLM | Só a ideia do "EditingEngine" declarativo; código defasado |
| short-video-maker | https://github.com/gyoridavid/short-video-maker | MIT | **Arquivado em 2026-12-01** | Remotion + Kokoro + whisper.cpp + Pexels; expõe **MCP e REST** | Bom exemplo mínimo de "mesmo serviço, MCP + REST" com 2 tools (`create-short-video`, `get-video-status`); usa SSE (transporte hoje depreciado) |
| ViralMint | https://github.com/openclaw-easy/ViralMint | AGPL-3.0 | 227 estrelas, push 2026-12-07 | Pipeline local "analisar → publicar" | Pequeno; observar |
| Templates n8n | https://n8n.io/workflows/4110 · /8918 · /6084 · /15203 | — | Publicados | 4110: clona TikToks virais com avatar e posta em 9 redes (Perplexity + Blotato); 8918: roteiro → HeyGen → Submagic → Blotato; 15203: Apify TikTok → análise de hooks | **Copiar o desenho do fluxo** (fila de conteúdo, polling de status, passo de revisão), não a implementação. Nó do Blotato só funciona em n8n self-hosted [V2] |

**Lixo recorrente:** qualquer coisa que poste via Selenium/Playwright com cookies, "geradores de conta", e repositórios de "money printer" sem commits recentes. **Lacuna:** nenhum projeto open-source maduro faz detecção de outliers em Instagram/TikTok — esse módulo é nosso.

---

## B. Publicação

### B4. APIs oficiais de publicação

| Plataforma | Requisitos | Limites | Upload | Observações | Status |
|---|---|---|---|---|---|
| **Instagram** (Content Publishing, Graph API v27.0 nos exemplos) | Conta **profissional**; permissões `instagram_business_basic` + `instagram_business_content_publish` (Instagram Login) ou `instagram_basic` + `instagram_content_publish` + `pages_read_engagement` (Facebook Login). **App que só serve negócio próprio: Standard Access, sem App Review** | 100 posts publicados via API por 24 h móveis (a seção de carrossel da mesma página cita 50 — conflito na doc); consultar `/{ig-id}/content_publishing_limit` | `video_url` em servidor **público** (a Meta faz o download) ou upload retomável (`rupload.facebook.com`, só Facebook Login for Business) | Trial Reels via `trial_params` (`graduation_strategy` = `MANUAL` ou `SS_PERFORMANCE`). Specs de Reels não estão nessa página [NV] | [V] https://developers.facebook.com/docs/instagram-platform/content-publishing |
| **Facebook Pages — Reels** | Token de Página; `pages_show_list`, `pages_read_engagement`, `pages_manage_posts`; **só Páginas** (perfis pessoais não) | **30 Reels por Página por 24 h** | Binário local ou `file_url` hospedado | 9:16; 1080×1920 recomendado (mín. 540×960); 24–60 fps; **3 a 90 s** | [V] https://developers.facebook.com/docs/video-api/guides/reels-publishing |
| **TikTok** (Content Posting API, Direct Post) | App no portal + Login Kit + escopos `video.publish`/`video.upload`; **auditoria** para post público | Não auditado: só `SELF_ONLY`, **até 5 usuários por 24 h**, contas precisam estar **privadas** no momento do post. Auditado: ~15 posts/dia por criador (compartilhado entre todos os apps); 6 req/min no init por token | `FILE_UPLOAD` (chunks) ou `PULL_FROM_URL` (exige domínio/prefixo verificado) | UX obrigatória: buscar `creator_info`, privacidade escolhida manualmente sem default, interações desligadas por default, declaração de consentimento, sem marca d'água. Legenda até 2.200 caracteres UTF-16 | [V] https://developers.tiktok.com/doc/content-sharing-guidelines · https://developers.tiktok.com/doc/content-posting-api-reference-direct-post |
| **YouTube** (Data API v3 `videos.insert`) | Projeto Google Cloud + OAuth do dono do canal | `videos.insert` = 1 unidade em balde próprio de **100 uploads/dia por projeto**; demais métodos 10.000 unidades/dia; `thumbnails.set` = 50 | Upload retomável | Desde **2026-11-02** uploads de projetos não verificados **não são mais forçados a privado**; default virou `public` se `privacyStatus` não for enviado. Desde 2026-11-16 `paidProductPlacementDetails.hasPaidProductPlacement` precisa ser enviado explicitamente. Desde 2026-11-03 `thumbnails.set` aceita thumbnail de Shorts. Short = vídeo vertical curto, classificado automaticamente [NV] | [V] https://developers.google.com/youtube/v3/revision_history |

**Bloqueio crítico no TikTok [V]** — citações das diretrizes oficiais:
- Aceitável: "API Clients should facilitate authentic creators to post original content to TikTok."
- Não aceitável: "An app that copies arbitrary contents from other platforms to TikTok." e "A utility tool to help upload contents to the account(s) you or your team manages."
- O cliente "must not be limited to test applications" e deve mirar público amplo.

**Prazos de aprovação:**
- TikTok: acesso ao produto leva "dias"; auditoria de conteúdo "semanas, variável" [V2 — fonte é fornecedor, bundle.social]. Posts feitos antes da auditoria ficam privados para sempre [V2].
- Meta: sem App Review para contas próprias [V]. Advanced Access exige App Review + verificação de negócio; há relato de verificação parada há mais de 22 dias úteis (out–nov/2026) [V2, fórum Meta].
- YouTube: nenhuma auditoria necessária para publicar em público desde nov/2026 [V]. Tela de consentimento OAuth em modo "Testing" expira refresh tokens em 7 dias — publicar o app OAuth em produção [NV].

#### Rotulagem de conteúdo realista gerado por IA

| Plataforma | Regra atual | Campo de API | Penalidade por não rotular | Status |
|---|---|---|---|---|
| **TikTok** | Obrigatório rotular conteúdo de IA com imagem, áudio ou vídeo **realistas**; incentivado para o restante. Rótulo automático (via C2PA/Content Credentials) não pode ser removido; marca d'água invisível em teste | `post_info.is_aigc = true` (Direct Post) | Remoção do conteúdo; escala de strikes não publicada | [V] regra e campo; penalidades [V2] · https://support.tiktok.com/en/using-tiktok/creating-videos/ai-generated-content |
| **Meta (Instagram/Facebook)** | Rótulo exigido quando há vídeo/imagem fotorrealista ou áudio realista criado/alterado por IA (exemplo oficial: "vídeo realista de pessoa gerada por IA falando"). Anúncio de **2026-12-02**: rótulo visível passa a ser "AI content"; no Facebook surge a designação "**AI-generated Page**" para personas de IA; alerta no fluxo de postagem quando detectar sinais de IA | Instagram: `is_ai_generated=true` na criação do container. Facebook Reels: `is_ai_generated=true` na etapa de publish | Post sem rótulo: alcance restrito, **não recomendado a não seguidores**; reincidência: **restrição no nível da conta**. Data de vigência não informada | [V] campos de API; [V2] anúncio (Engadget) · https://www.meta.com/help/artificial-intelligence/1783222608822690/ · https://engadget.com/2333080/meta-will-start-penalizing-accounts-that-dont-label-realistic-ai-content |
| **YouTube** | Divulgar conteúdo alterado/sintético **realista**; divulgar não reduz alcance nem monetização | `status.containsSyntheticMedia = true` em `videos.insert`/`videos.update` | Não divulgar de forma consistente: rótulo aplicado manualmente, remoção de conteúdo, suspensão do YPP (reforçado a partir de mai/2026 segundo imprensa) | [V] campo; [V2] penalidades · https://support.google.com/youtube/answer/14328491 |

Riscos adjacentes ao rótulo:
- **YouTube "conteúdo inautêntico":** em jan/2026, 16 canais (35 milhões de inscritos somados) foram encerrados; em 2026-07-16 a política foi reescrita em três categorias não monetizáveis (genérico/repetitivo, insatisfatório, **personas de IA falando de temas sensíveis**). A aplicação é no nível do **canal** [V2]. https://techcrunch.com/2026/07/20/youtube-clarifies-policies-around-ai-slop-and-upsetting-videos/ · https://tubefilter.com/2026/01/29/youtube-ai-slop-channel-crackdown-bans/
- **UE — AI Act art. 50:** obrigações de transparência (incluindo deepfakes, 50(4)) aplicáveis desde 2026-08-02; código de prática final publicado em 2026-06-10; carência para marcação técnica de sistemas já no mercado até 2026-12-02 [V2, escritórios de advocacia]. Relevante se houver audiência na UE.

**Regra de produto:** o rótulo de IA deve ser um campo obrigatório do projeto (default `true`) e propagado para os três campos acima. Não deve existir caminho de publicação sem ele.

### B5. Agendadores open-source e agregadores pagos

#### Open-source

| Ferramenta | Repo | Licença | Maturidade | Self-host | Redes sem app próprio aprovado |
|---|---|---|---|---|---|
| **Postiz** | https://github.com/gitroomhq/postiz-app | AGPL-3.0 | 43,4 mil estrelas; v2.26.2 (2026-12-07) | Docker; Next.js + NestJS + Prisma/Postgres + Redis + **Temporal**; API pública, webhooks e MCP incluídos na edição aberta | **Nenhuma das quatro.** O README diz que no self-host você cria seus próprios apps de desenvolvedor e passa pela aprovação de cada plataforma ("Meta, YouTube, TikTok can take weeks"). TikTok: Postiz força `SELF_ONLY` até a auditoria; exige HTTPS e domínio de mídia verificado [V]. Na prática, YouTube e Meta funcionam com app próprio para contas próprias (ver B4); TikTok não |
| **Mixpost** | https://github.com/inovector/mixpost | Lite: MIT | 4 mil estrelas; último push 2026-03-16 | PHP/Laravel | Lite cobre só Facebook Pages, X e Mastodon; Instagram/TikTok só no **Pro (US$ 299, pagamento único, 1 ano de updates)**; Enterprise US$ 1.199 [V2]. Também exige apps próprios [NV] |

Fontes: https://docs.postiz.com/providers/tiktok · https://docs.postiz.com/self-host/providers/overview · https://mixpost.app/pricing

#### Agregadores pagos com API

Atenção à unidade: **perfil** = uma marca com uma conta por rede (Upload-Post, Ayrshare); **conta/canal** = cada conta social individual (Zernio, Blotato, Postiz).

| Serviço | Preço | Unidade | TikTok público sem auditoria própria? | API / MCP | Status |
|---|---|---|---|---|---|
| **Upload-Post** | Free US$ 0 (2 perfis, 10 uploads/mês, **sem TikTok**) · Basic **US$ 24/mês** (5 perfis) · Professional **US$ 50** (25) · Advanced US$ 147 (75) · Business US$ 438 (225); uploads ilimitados nos pagos | perfil | Sim — declara ser "an audited TikTok integration"; mapeia `is_aigc` | REST em todos os planos | [V] https://www.upload-post.com/pricing · https://www.upload-post.com/tiktok-api/ |
| **Postiz Cloud** | Standard **US$ 29** (5 canais) · Team US$ 39 (10) · Pro **US$ 49** (30) · Ultimate US$ 99 (100); posts ilimitados | canal | Sim — apps pré-aprovados na nuvem | API e MCP em todos os planos | [V] https://postiz.com/pricing |
| **Zernio** (ex-Late / getlate.dev) | 2 contas grátis · US$ 6/conta (3ª–10ª) · US$ 3/conta (11ª–100ª) · US$ 1/conta (101+); posts ilimitados | conta | Não declarado na página de preço | API completa; MCP não citado na página | [V] https://zernio.com/pricing |
| **Blotato** | Solo **US$ 29** (5 contas) · Team US$ 97 (50) · Agency US$ 197 (100); conta extra US$ 5/3/2 | conta | Não verificado | API e MCP (não no trial); limites por plataforma mais rígidos que os oficiais | [V] https://www.blotato.com/pricing |
| **Ayrshare** | Premium US$ 149 (1 perfil) · Launch **US$ 299** (10 perfis) · Business US$ 599 (30 perfis; extra US$ 8,99) | perfil | Não verificado | API em todos | [V] https://www.ayrshare.com/pricing/ |
| **Buffer** | Nova API GraphQL aberta em 2026-05-27, chaves pessoais; REST legado desligado em 2027-02-01; OAuth de terceiros ainda não habilitado | canal | — | API pessoal | [V2] https://buffer.com/resources/buffer-api-is-here/ · preço [NV] |
| **Metricool** | API só nos planos Advanced/Custom; MCP grátis em todos os planos via OAuth; preço Advanced ~US$ 67/mês para 15 marcas | marca | — | — | [V2] https://help.metricool.com/plans-add-ons-and-api-access-explained-xux1u |

**Custo para 5 marcas × 4 redes (20 contas):** Upload-Post Basic US$ 24 · Postiz Cloud Pro US$ 49 · Zernio US$ 78 (8×6 + 10×3) · Blotato Team US$ 97 · Ayrshare Launch US$ 299.

#### Caminho mais rápido e confiável para uma pessoa (IG + TikTok + YouTube + Facebook, várias marcas)

1. **Dia 1:** contratar um agregador com TikTok auditado e publicar as quatro redes por ele. Ranking: **(1) Upload-Post** (mais barato por marca, API simples, `is_aigc` mapeado); **(2) Postiz Cloud** (mesmo software é open-source → rota de saída para self-host; tem MCP); (3) Zernio; (4) Blotato; (5) Ayrshare (caro).
2. **Isolar atrás de uma interface `Publisher`** no nosso backend para trocar de fornecedor sem tocar no dashboard.
3. **Semanas 2–4 (opcional):** mover YouTube (API direta, 100 uploads/dia) e Meta (Standard Access para contas próprias) para integração oficial direta, reduzindo dependência. TikTok continua no agregador.
4. **Due diligence antes de fechar [NV]:** confirmar que o agregador escolhido repassa os três rótulos de IA (`is_aigc`, `is_ai_generated`, `containsSyntheticMedia`). Só verifiquei `is_aigc` no Upload-Post. Se não repassar, é eliminatório para Meta/YouTube — usar a API direta nessas redes.

**Aprovações necessárias nesse caminho:** nenhuma do lado da plataforma (apenas o OAuth de cada conta no agregador). Para a rota direta: Meta — conta profissional + Página + app em Standard Access; YouTube — projeto Cloud + OAuth em produção; TikTok — não recomendado.

Não consegui medir a confiabilidade real (taxa de falha de posts) de nenhum agregador — testar com uma marca por 2 semanas [NV].

### B6. Criação automática de contas em massa

**Não existe forma compatível com os ToS** — confirmado no que foi possível verificar:
- X: proíbe explicitamente "mass-register accounts" e burlar limites técnicos de criação [V] https://help.x.com/rules-and-policies/platform-manipulation
- Meta: a política de Account Integrity prevê restringir/remover contas criadas ou usadas por meios automatizados (scripts) [V2].
- TikTok: texto primário não localizado nesta sessão; a proibição de contas inautênticas/automatizadas é conhecida [NV].
- Nenhuma das quatro plataformas oferece API de criação de contas [NV].

**Risco de ban:** alto e **correlacionado** — plataformas vinculam contas por dispositivo, IP, telefone, e-mail e padrão de comportamento; um ban tende a derrubar o lote inteiro, incluindo as marcas legítimas. Ferramentas "anti-detect"/fazendas de contas são evasão de enforcement e agravam a penalidade.

**Alternativa compatível [NV nos detalhes]:** criar manualmente uma conta por marca com dados reais; agrupar Páginas e contas Instagram num Business Portfolio da Meta; usar canais de marca do YouTube sob uma conta Google; contas TikTok Business criadas à mão. São poucos minutos por marca, uma única vez. No Facebook, marcar a Página como "AI-generated Page" quando o recurso estiver disponível.

---

## C. Dashboard / UX

### C7. Produtos de referência — o que copiar

Avaliação de UX é julgamento do analista; os fatos de produto estão marcados.

| Produto | O que copiar | Evidência |
|---|---|---|
| **Higgsfield** | (1) Modelo de objetos: *workspace → projeto → pastas → assets/gerações*, com histórico e prompt/fonte de cada asset; (2) **personagem como entidade** ("AI influencer"/Soul ID: character sheet com traços, presets, custo cotado antes de gerar); (3) **catálogo de apps/presets** pesquisável (`apps_search` → `apps_describe` → `apps_invoke`); (4) saldo, transações e uso por workspace sempre visíveis; (5) publicação no TikTok integrada | [V2] lista de tools do MCP (Scalekit) revela o modelo de dados; Soul ID é treinado por modelo e não é portátil entre modelos [V2, blog Higgsfield] · https://higgsfield.ai/mcp · https://docs.scalekit.com/agentkit/connectors/higgsfieldmcp/ |
| **Google Flow** | **"Ingredients"**: imagens de referência reutilizáveis de personagem/objeto/estilo arrastadas para a cena; **Scenebuilder**: estender um clipe aprovado para o próximo plano mantendo consistência; geração de imagem embutida para criar ingredientes; 9:16 nativo | [V2] https://blog.google/technology/ai/veo-updates-flow/ · https://labs.google/fx/tools/flow/changelogs |
| **ComfyUI App Mode / App Builder** (lançado 2026-03-10; front-end ≥ 1.41.13) | Transformar um workflow complexo em **formulário simples**: o autor escolhe quais inputs/outputs ficam expostos e renomeia campos. É o padrão ideal para "scene presets" | [V] https://docs.comfy.org/interface/app-mode · https://blog.comfy.org/p/from-workflow-to-app-introducing |
| **Arcads / Creatify** | **Modo lote**: CSV de roteiros × atores × hooks × CTAs gerando dezenas de variações numa operação (Arcads); URL de produto → vídeo (Creatify). Copiar a matriz "hook × persona × CTA" | [V2] reviews de terceiros/concorrentes; preços divergentes [NV] |
| **Freepik Spaces / Krea Nodes** | Canvas infinito de nós para compor pipelines; útil para o *construtor de presets*, não para a operação diária | [V2] https://www.freepik.com/blog/introducing-spaces · https://www.krea.ai/blog/freepik-spaces-vs-krea-nodes |
| **HeyGen** | Biblioteca de avatares/vozes por marca, "brand kit", geração a partir de roteiro com pré-visualização por cena | [NV] |
| **Captions** | Edição centrada em transcrição: corrigir legenda = corrigir vídeo; estilos de legenda em um clique | [NV] |
| **OpusClip** | Score de "viralidade" por clipe + agendador embutido + fila de revisão em grade | [NV] |
| **Runway** | Sessões/projetos com histórico de gerações lado a lado e "usar como referência" | [NV] |

**Front-ends open-source:**

| Projeto | Repo | Licença | Estado | Uso |
|---|---|---|---|---|
| ComfyUI | https://github.com/Comfy-Org/ComfyUI | GPL-3.0 | 150,7 mil estrelas; push no dia | Motor + App Mode |
| comfyui-deploy | https://github.com/BennyKok/comfyui-deploy | AGPL-3.0 | 1,5 mil estrelas; push 2026-11-06 | Versionar workflows e expor como API |
| ViewComfy | https://github.com/ViewComfy/ViewComfy | AGPL-3.0 | 678 estrelas; push 2026-03-19 | Workflow → web app |
| Open-Generative-AI | https://github.com/Anil-matcha/Open-Generative-AI | MIT | 38,4 mil estrelas; ativo | Clone de UI estilo Higgsfield |
| Pinokio | https://github.com/pinokiocomputer/pinokio | MIT | 8,5 mil estrelas; push 2026-11-25 | Instalador/launcher de apps locais de IA |

**Starter de dashboard (Next.js + Supabase + shadcn):**
- **Kiranism/next-shadcn-dashboard-starter** — MIT, 7,4 mil estrelas, push 2026-12-08; Next.js 16, shadcn/ui, tabelas (TanStack), kanban com dnd-kit [V]. Não traz Supabase nem fila — adicionar. https://github.com/Kiranism/next-shadcn-dashboard-starter
- Não encontrei starter aberto que já combine Supabase + shadcn + fila de jobs + revisão de mídia [V — busca sem resultado].
- **Fila de jobs:** Trigger.dev (Apache-2.0, 16,9 mil estrelas, ativo, self-hostável) [V metadados] https://github.com/triggerdotdev/trigger.dev; ou Supabase Queues (pgmq) + pg_cron [NV]; Temporal se quiser o mesmo motor do Postiz.
- Supabase: Auth (inclusive como servidor OAuth 2.1 para o MCP — ver D), Storage para mídia, Realtime para status de jobs ao vivo.

**Telas mínimas recomendadas (por PROJETO):** Persona (character sheet, voz, presets de cena, oferta/CTA, rótulo de IA) · Referências (perfis + ranking de outliers) · Fila (kanban: roteiro → render → QA → revisão → agendado → publicado) · Revisão (grade 9:16 com atalhos de teclado e relatório de QA ao lado) · Contas conectadas · Custos (por vídeo, por etapa, por fornecedor).

### C8. Editores no navegador e burn-in de legendas

| Ferramenta | Repo | Licença | Estado | Notas |
|---|---|---|---|---|
| **Remotion** | https://github.com/remotion-dev/remotion | Proprietária source-available | 78,6 mil estrelas; v4.0.549 (2026-12-07) | Ver custos abaixo. Player embutível, `@remotion/captions` com `createTikTokStyleCaptions()`, whisper.cpp local via `@remotion/install-whisper-cpp` [V] |
| Remotion **Editor Starter** | https://www.remotion.dev/store/editor-starter | Pago | — | **US$ 600** (compra única): timeline, canvas interativo, upload de assets, legendas como item de timeline, 80+ feature flags [V] |
| **Twick** | https://github.com/ncounterspecialist/twick | Sustainable Use License v1.0 | 552 estrelas; v0.15.31 (2026-03); push 2026-06 | Timeline + canvas (Fabric.js) + export por WebCodecs (Chrome/Edge) ou servidor (Puppeteer + FFmpeg). Grátis para embutir no seu produto; proibido revender como SDK/editor genérico [V] |
| **react-video-editor** (openvideodev, ex-DesignCombo) | https://github.com/openvideodev/react-video-editor | "OpenVideo License" — grátis para indivíduos e empresas até 3 funcionários; acima exige licença | 1,8 mil estrelas; push 2026-06-30 | Next.js 15, PixiJS v8, WebCodecs; motor próprio (não Remotion) [V] |
| **Diffusion Studio core** | https://github.com/diffusionstudio/core | MPL-2.0 | 1,25 mil estrelas; **último push 2025-11** | Motor de composição WebCodecs; atividade baixa [V] |
| **OpenCut** | https://github.com/OpenCut-app/OpenCut | MIT | 100 mil estrelas; push 2026-09 | **Em reescrita completa** (núcleo Rust); não é embutível como componente hoje; API de editor e modo headless estão "planejados" [V] |

**Custo de licença do Remotion para empresa pequena [V]** — https://www.remotion.dev/docs/license/pricing:
- **Grátis** para indivíduos e empresas com **até 3 pessoas**, com uso comercial ilimitado.
- Acima de 3: **Creators** US$ 25/assento/mês (uso manual); **Automators** **US$ 0,01 por render, mínimo US$ 100/mês** (renderização em lote, editores embutidos, Player em produto) — o mínimo cobre 10.000 renders; **Enterprise** a partir de US$ 500/mês (inclui Editor Starter).
- Renders de imagem estática não contam (desde nov/2026) [V2].

**Burn-in de legendas:**
- `@remotion/captions` + whisper.cpp — melhor quando a composição final já é Remotion [V].
- **ffmpeg + libass** (arquivo ASS com tags de karaokê) — zero licença, rápido, ideal para a fábrica [NV — prática padrão].
- **pycaps** — MIT, 238 estrelas, push 2026-09: legendas animadas estilo CSS em Python [V metadados] https://github.com/francozanardi/pycaps

**Recomendação:** não construir editor de timeline na v1. A revisão precisa de: player, aprovar/reprovar com motivo, editar texto da legenda, trocar hook/CTA e "regenerar cena N". Render final no servidor (ffmpeg/libass). Se a edição no navegador virar requisito, Remotion (grátis até 3 pessoas) é o caminho mais sólido.

---

## D. MCP — expor a fábrica como servidor remoto

### D9. Boas práticas atuais

**Protocolo [V]** — spec estável **2026-07-28** (https://modelcontextprotocol.io/specification/2026-07-28/changelog):
- MCP passou a ser **stateless**: removidos o handshake `initialize` e o header `Mcp-Session-Id`; cada requisição carrega versão e capacidades em `_meta`; novo RPC obrigatório `server/discover`.
- Estado entre chamadas = **handles gerados pelo servidor e passados como argumentos normais de tool** (ex.: `job_id`).
- Transporte **HTTP+SSE antigo está Deprecated**; usar **Streamable HTTP**. Retomada de stream SSE foi removida.
- **Tasks** virou extensão oficial (`io.modelcontextprotocol/tasks`) com polling por `tasks/get`.
- Auth: **DCR (RFC 7591) depreciado em favor de Client ID Metadata Documents (CIMD)**; servidores de autorização devem enviar `iss` (RFC 9207).
- `tools/list` deve ter ordem determinística; resultados de listagem trazem `ttlMs` e `cacheScope`.
- Próximas revisões previstas para 2027-03 e 2027-09 [V2].

**SDKs [V metadados GitHub]:**

| SDK | Repo | Licença | Versão | Notas |
|---|---|---|---|---|
| TypeScript | https://github.com/modelcontextprotocol/typescript-sdk | Apache-2.0 (novas contribuições) / MIT | **v2.5.0** (2026-12-08) | Branch `main` (v2) implementa a spec 2026-07-28. Pacotes `@modelcontextprotocol/server`, `/client` e middlewares `/node`, `/express`, `/fastify`, `/hono` |
| Python (oficial) | https://github.com/modelcontextprotocol/python-sdk | MIT | v2.3.0 (2026-10-02) | Suporte à spec 2026-07-28 [NV] |
| FastMCP (Python) | https://github.com/PrefectHQ/fastmcp | Apache-2.0 | **v4.2.8** (2026-12-09) | OAuth Proxy para provedores sem DCR; provedores prontos (WorkOS AuthKit, Supabase) [V2]; suporte à spec nova [NV] |

**Requisitos do Claude (claude.ai, Desktop, mobile, Cowork, Claude Code) [V]** — https://claude.com/docs/connectors/building/authentication:
- Três modos: **OAuth 2.0**, **credencial estática em header** (`authorization`, `x-api-key`, `x-auth-token`) ou **sem autenticação**. Header estático funciona em conectores customizados de todos os planos (Free limitado a 1 conector customizado [V2]).
- Nunca aceitar token na URL (`?token=`).
- OAuth: responder **401** com `WWW-Authenticate: Bearer resource_metadata="..."` (RFC 9728); o campo `resource` deve ser idêntico à URL do servidor; o Claude usa só a **primeira** entrada de `authorization_servers`; PKCE S256 obrigatório; CIMD é usado se o metadata anunciar `client_id_metadata_document_supported: true` e `none` em `token_endpoint_auth_methods_supported`, senão cai para DCR.
- Callback a registrar: `https://claude.ai/api/mcp/auth_callback`; Claude Code usa loopback (`http://localhost:<porta>/callback` e `127.0.0.1`), aceitar qualquer porta.
- Endpoint `/token` precisa aceitar `application/x-www-form-urlencoded`; rotacionar refresh tokens; erro `invalid_grant` quando expirar.
- **Latência:** 10 s para descoberta/registro/token, 30 s para refresh.
- Requisições saem de `160.79.104.0/21` (allowlist no firewall/WAF). O servidor precisa ser **publicamente alcançável** — o Claude conecta da nuvem da Anthropic, não da máquina do usuário.
- Grant `client_credentials` (máquina-a-máquina) não é suportado.
- Para o diretório: toda tool precisa de `title` e `readOnlyHint`/`destructiveHint` [V2].

**Claude Code [V]** — https://code.claude.com/docs/en/mcp:
```bash
claude mcp add --transport http fabrica https://mcp.exemplo.com/mcp
claude mcp add --transport http fabrica https://mcp.exemplo.com/mcp --header "Authorization: Bearer ${FABRICA_TOKEN}"
```
`http` é o recomendado; `sse` está depreciado; OAuth via `/mcp` ou `claude mcp login <nome>`.

**ChatGPT [V2]** — https://developers.openai.com/api/docs/guides/developer-mode · https://developers.openai.com/apps-sdk/build/auth:
- Developer Mode aceita servidores MCP remotos por SSE e HTTP streaming; auth: OAuth, sem auth ou mista.
- OAuth 2.1 conforme a spec MCP: protected resource metadata, metadata do authorization server, eco do parâmetro `resource`; suporta CIMD; pedir `offline_access` para não perder acesso.
- Disponibilidade por plano está inconsistente entre as páginas da OpenAI — conferir [NV].

**Auth recomendada para o nosso stack:**
1. **Fase 1 (só o dono usa):** token Bearer estático em header. Funciona no Claude (conector customizado) e no Claude Code. Para ChatGPT pode ser necessário OAuth [NV].
2. **Fase 2:** **Supabase Auth como servidor OAuth 2.1** (beta público desde 2025-11-26, gratuito durante o beta; DCR opcional, desligado por default; descoberta em `/.well-known/oauth-authorization-server/auth/v1`) [V2] https://supabase.com/docs/guides/auth/oauth-server/mcp-authentication. Alternativas: WorkOS AuthKit, ou OAuth Proxy do FastMCP.

### Como o MCP da Higgsfield é estruturado (modelo)

- Endpoint: `https://mcp.higgsfield.ai/mcp`, adicionado como conector customizado; "no API key required" — login com a conta Higgsfield [V] https://higgsfield.ai/mcp. Auth OAuth 2.1 com DCR [V2, Scalekit]. Central de ajuda cita necessidade de assinatura paga [V2].
- Clientes anunciados: Claude, Claude Code, ChatGPT, Telegram, CLI [V].
- **Contagem de tools diverge entre fontes** (101 na Composio, 140 na Gumloop, 283 na Scalekit) [V2] — não há lista oficial publicada. Famílias observadas na lista da Scalekit:

| Família | Exemplos | Padrão a copiar |
|---|---|---|
| Descoberta | `models_explore`, `get_presets`, `apps_search` / `apps_describe` / `apps_invoke` | Catálogo consultável em vez de uma tool por modelo |
| Personagens | `ai_influencer_get_options`, `ai_influencer_prepare` (desenha e **cota sem gastar**), `ai_influencer_generate` (gasta créditos), `ai_influencer_get_settings` | **Cotar antes de gastar**: par `*_prepare`/`*_quote` → `*_generate` |
| Jobs | `job_status`, `jobs_wait` (espera até 15 s por 1–12 jobs), `job_display` | Assíncrono com handle + espera curta |
| Histórico/assets | `show_generations`, `show_medias`, `list_project_assets`, `get_project_asset_prompt` | Tudo recuperável por ID, com o prompt de origem |
| Conta | `balance`, `transactions`, `workspace_credits`, `workspace_usage`, `show_usage_limits` | Custo sempre consultável pelo agente |
| Organização | `list_workspaces`, `list_projects`, `get_project`, `list_folders` | Hierarquia workspace → projeto → pasta |
| Publicação | `tiktok_accounts`, `tiktok_publish_status` | Publicar e acompanhar status |

Também distribuem "skills"/slash-commands (ex.: `/upscale`, `/sfx`) que são receitas de prompt sobre as tools [V].

**Anti-padrão:** centenas de tools poluem o contexto do modelo. Para a fábrica, mirar **15–25 tools**.

**Desenho proposto de tools [proposta do analista]:**

| Tool | Tipo | Observação |
|---|---|---|
| `list_projects`, `get_project` | leitura | persona, voz, presets, CTA, contas conectadas |
| `list_reference_profiles`, `add_reference_profile`, `sync_references` | leitura/escrita | dispara coleta (A1) |
| `list_outliers`, `get_reference_video` | leitura | score, métricas, transcrição |
| `draft_script` | escrita | a partir de referência ou briefing |
| `quote_render` | leitura | custo estimado, **não gasta** |
| `create_render_job` | escrita (gasta) | exige `quote_id`; devolve `job_id` |
| `job_status`, `jobs_wait` | leitura | espera curta (≤ 15 s) |
| `get_qa_report` | leitura | resultado dos gates (E) |
| `list_review_queue`, `approve_video`, `reject_video` | leitura/escrita | `reject` com motivo estruturado |
| `schedule_post`, `list_scheduled_posts`, `cancel_post` | escrita | `cancel_post` com `destructiveHint`; `schedule_post` só aceita vídeo aprovado por humano e com rótulo de IA definido |
| `get_costs` | leitura | por projeto/período/etapa |

Regras: anotar `readOnlyHint`/`destructiveHint`; paginação por cursor; saídas enxutas com `structuredContent`; idempotência por chave em tools que gastam; orçamento máximo por projeto aplicado no servidor (o agente não pode ultrapassar); toda ação registrada em log de auditoria.

---

## E. QA automático de vídeo talking-head

### E10. Métricas, licenças e como combinar

#### Identidade (o rosto é o da persona?)

| Opção | Repo | Licença | Ressalva |
|---|---|---|---|
| InsightFace / ArcFace (`buffalo_l`, `antelopev2`) | https://github.com/deepinsight/insightface | Código MIT; **modelos pré-treinados só para pesquisa não comercial** | Uso comercial exige licença paga da InsightFace (preço não publicado). Wrappers (DeepFace, CompreFace) herdam a restrição do modelo [V2 + página do fornecedor] https://www.insightface.ai/services/models-commercial-licensing |
| AdaFace | https://github.com/mk-minchul/AdaFace | Não comercial gratuito; **uso comercial exige licença da Michigan State University** | Sucessor oficial: CVLface (ViT, KP-RPE) [V] |
| **AuraFace v1** (fal) | https://huggingface.co/fal/AuraFace-v1 | **Apache-2.0** | ArcFace ResNet100 treinado em dataset comercial; procedência dos dados não documentada. O pacote inclui detector SCRFD do zoo da InsightFace — **trocar o detector** (ex.: MediaPipe [NV]) antes de uso comercial [V2] |
| DeepFace (wrapper) | https://github.com/serengil/deepface | MIT (código) | 23,8 mil estrelas, ativo; cada modelo embutido tem licença própria [V2] |

Há quem conteste que exista reconhecedor aberto com licença comercial e acurácia de ArcFace [V2] — validar o AuraFace no seu próprio conjunto.

**Como usar:** galeria de 5–10 embeddings de referência por persona; amostrar 1 quadro por segundo; métrica = similaridade de cosseno com a galeria; gate em **mínimo** e **percentil 10** (pega drift no meio do vídeo), não só na média. Limiar calibrado por persona [NV — sem valor universal].

#### Lip-sync

- **SyncNet** (https://github.com/joonson/syncnet_python, MIT, push 2026-04): métricas **LSE-C** (confiança, maior = melhor) e **LSE-D** (distância, menor = melhor), definidas no artigo do Wav2Lip (https://arxiv.org/abs/2008.10010) [V2].
- Referência: gravações reais do dataset GRID pontuam LSE-C 7,67 / LSE-D 6,88 [V2, VisualTTS]. Não há limiar universal.
- **Limitações documentadas:** correlação limitada com avaliação humana; instável e sensível a recorte da boca e qualidade de imagem [V2]. Valores só são comparáveis com o mesmo checkpoint, recorte e janela de offset.
- Uso: gate **relativo** à linha de base de vídeos reais/aprovados da mesma persona + checagem do **offset A/V** estimado (≠ 0 quadros indica dessincronia). O LatentSync (https://github.com/bytedance/LatentSync, Apache-2.0, último push 2025-06) traz scripts de avaliação [NV].
- Framework acadêmico específico para talking-head: THEval (https://arxiv.org/abs/2511.04520) [V2 — não lido].

#### Flicker, consistência temporal e VBench

- **VBench** (https://github.com/Vchitect/VBench, Apache-2.0, push 2026-08): 16 dimensões. As úteis como gate: *subject consistency* (features do sujeito entre quadros → drift/deformação), *temporal flickering*, *motion smoothness* (prior de interpolação de quadros), *aesthetic quality* (preditor LAION), *imaging quality* (MUSIQ: nitidez, ruído) [V2]; *background consistency* e *dynamic degree* [NV].
- **VBench-2.0** (https://arxiv.org/abs/2503.21755): 5 categorias / 18 dimensões; **Human Fidelity** cobre anatomia, identidade e roupas — o mais relevante para avatar [V2].
- **Gates baratos antes de qualquer GPU [NV — prática padrão]:** ffprobe (duração, resolução 1080×1920, fps, codec, faixa de áudio), `blackdetect`, `freezedetect`, `silencedetect`, loudness EBU R128 (~−14 LUFS), SSIM/diferença entre quadros adjacentes para picos de flicker.

#### Detecção de artefatos com VLM

| Modelo | Licença | Notas | Status |
|---|---|---|---|
| **Qwen3-VL** (2B/4B/8B/32B/235B) | Apache-2.0 | Entrada de vídeo nativa, contexto de 256 mil tokens; melhor aberto "generalista" em listas de 2026 | [V2] https://github.com/QwenLM/Qwen3-VL |
| InternVL3 | MIT (segundo listas) | Qualidade de fronteira entre abertos | [V2] |
| Molmo2 (jan/2026) | pesos e dados abertos | Forte em vídeos curtos, contagem e grounding (apontar/rastrear) | [V2] https://arxiv.org/pdf/2601.10611 |
| LLaVA-OneVision-2 (mai/2026) | aberto | Grounding temporal e espacial | [V2] |
| PerceptionLM (2025) | aberto | Comparável ao InternVL2.5 | [V2] |
| **VideoScore2** | — | Avaliador treinado para vídeo gerado: 3 eixos (qualidade visual, alinhamento ao texto, consistência física/senso comum) com justificativa; 27 mil vídeos anotados | [V2] https://arxiv.org/abs/2509.22799 · VideoScore v1: https://github.com/TIGER-AI-Lab/VideoScore (MIT, push 2025-12) |
| Q-Save | — | Avaliador com atribuição, sobre Qwen3-VL-8B | [V2] |
| VLMs fechados com vídeo (ex.: Gemini) | — | Alternativa por API; preço não verificado | [NV] |

Usar o VLM com **rubrica fechada e saída JSON** (sim/não + timestamp): mãos/dedos, dentes/boca, olhar, deformação do rosto, texto ilegível em cena, objeto que some/surge, fundo que "derrete", produto fiel à referência. Não pedir "nota geral".

#### Áudio

| Métrica | Repo | Licença | Uso |
|---|---|---|---|
| **UTMOSv2** | https://github.com/sarulab-speech/UTMOSv2 | MIT | MOS previsto para fala sintetizada; supera DNSMOS/NISQA em correlação num benchmark (URGENT) [V2]; push 2026-04 |
| DNSMOS | https://github.com/microsoft/DNS-Challenge | repo CC-BY-4.0 (licença do modelo: conferir) | Ruído/qualidade de sinal (SIG/BAK/OVRL) [V metadados; detalhes NV] |
| NISQA | — | não verificada | MOS + dimensões perceptuais [NV] |
| **WER por ASR** | Whisper no áudio final vs. roteiro | — | Pega palavra trocada/pulada e pronúncia de marca — gate mais útil na prática [NV — prática padrão] |
| Similaridade de locutor | embedding de voz vs. voz de referência | — | Garante que a voz é a da persona [NV] |

MOS absoluto é pouco sensível a diferenças pequenas; comparação pareada é mais adequada para escolher entre candidatos [V2, UrgentMOS https://arxiv.org/abs/2601.18438].

#### Como combinar em aprovado/reprovado

Não encontrei fonte primária descrevendo a prática de times de produção, nem limiares publicados — o desenho abaixo é **síntese do analista [NV]**:

```
Nível 0  Determinístico (CPU, segundos) ........ ffprobe, black/freeze/silence, loudness → REPROVA direto
Nível 1  Identidade (GPU leve) ................. cosseno mín. e p10 vs. galeria → REPROVA / REGENERA
Nível 2  Lip-sync + áudio ...................... SyncNet (relativo à base) + offset A/V; UTMOSv2; WER; voz
Nível 3  Temporal .............................. subject consistency / flicker (VBench) → sinaliza
Nível 4  VLM com rubrica ....................... artefatos listados com timestamp → sinaliza ou REPROVA
Nível 5  Humano ................................ fila de revisão com o relatório de QA ao lado
```

- **Calibração:** rotular à mão 200–300 clipes (bom/ruim + motivo) e ajustar limiares para **recall alto de defeitos** (melhor reprovar a mais que publicar rosto deformado). Recalibrar quando trocar modelo de vídeo, voz ou persona.
- **Amostragem humana:** 100% no início de cada persona; reduzir para 10–20% dos "aprovados" só depois de concordância humano × automático ≥ 95% numa janela; **100% dos "sinalizados" sempre**.
- **Falha = regenerar a cena**, não o vídeo inteiro; guardar seed/params e motivo.
- **Métrica de processo:** taxa de aprovação por modelo/preset e custo por vídeo aprovado — é o KPI real da fábrica.
- Dado o enforcement de dez/2026 (rótulos, "conteúdo inautêntico"), manter **aprovação humana antes de publicar** é também proteção de conta.

---

## F. Aprovações de plataforma e prazos

| Item | Necessário? | Prazo | Status |
|---|---|---|---|
| YouTube Data API (ler + publicar em canais próprios) | Projeto Cloud + OAuth; sem auditoria | Mesmo dia | [V] |
| YouTube — aumento de cota (> 100 uploads/dia) | Formulário de extensão de cota | Não informado | [V] existência; prazo [NV] |
| Meta — publicar em IG/Páginas próprias | Standard Access, **sem App Review** | Mesmo dia (mais Page Publishing Authorization se exigida) | [V] |
| Meta — Advanced Access (contas de terceiros) | App Review + verificação de negócio | Semanas; relato de 22+ dias úteis só na verificação | [V2] |
| Meta — Page Public Content Access (ler Páginas alheias) | App Review | Semanas | [V] exigência; prazo [NV] |
| TikTok — Content Posting API pública | Auditoria; **uso interno não é aceito pelas diretrizes** | Acesso: dias; auditoria: "semanas, variável" | [V] regra; [V2] prazo |
| TikTok — Research API | Inelegível (comercial) | — | [V] |
| Agregador (Upload-Post / Postiz Cloud / Zernio / Blotato) | Só conectar contas por OAuth | Minutos | [V] |
| Conector MCP customizado no Claude / Claude Code | Nenhuma | Minutos | [V] |
| Diretório de conectores da Anthropic | Revisão | Não informado | [NV] |
| Remotion | Grátis até 3 pessoas; licença acima | Imediato | [V] |

---

## G. Principais riscos

1. **Encerramento de contas/canais por "conteúdo inautêntico" ou IA não rotulada** (YouTube no nível do canal; Meta restringe alcance e conta; TikTok remove). Mitigação: rótulo de IA obrigatório, revisão humana, volume moderado por conta, conteúdo com valor próprio e não cópia do viral.
2. **Dependência de agregador para o TikTok** (única via prática). Mitigação: interface `Publisher`, dois fornecedores homologados, e o modo "enviar para rascunho/inbox" como plano B manual [NV].
3. **Fragilidade da coleta** (scrapers quebram; yt-dlp com issues abertas em IG/TikTok/FB). Mitigação: dois provedores atrás de `ReferenceSource`, YouTube pela API oficial, snapshots próprios.
4. **Jurídico:** scraping em zona cinzenta (precedente favorável, não vinculante); direito autoral e de imagem ao "clonar" vídeos de criadores; LGPD nos dados de perfis; AI Act art. 50 para audiência na UE.
5. **Contas em massa:** banimento correlacionado de todas as marcas. Não automatizar criação.
6. **Licenças de modelos de QA:** InsightFace e AdaFace não são comerciais; usar AuraFace (Apache-2.0) com detector trocado, ou licenciar.
7. **Licenças de software:** AGPL (Postiz, ViewComfy, comfyui-deploy) — usar como serviço separado, não misturar código; Remotion pago acima de 3 pessoas; Twick e react-video-editor com licenças próprias.
8. **MCP em transição:** spec stateless de jul/2026 ainda em rollout nos clientes; SSE depreciado; DCR depreciado em favor de CIMD. Usar SDK v2 e testar em Claude e ChatGPT.
9. **Métricas de QA pouco correlacionadas com percepção humana** (SyncNet, MOS absoluto). Sem calibração própria os gates geram falsa confiança.

---

## H. Itens NÃO VERIFICADOS (confirmar antes de decidir)

- Confiabilidade/uptime real de ScrapeCreators, Apify, EnsembleData e de todos os agregadores de publicação (nenhum teste executado).
- Se os agregadores repassam `is_ai_generated` (Meta) e `containsSyntheticMedia` (YouTube); só `is_aigc` foi visto no Upload-Post.
- Se Zernio, Blotato e Ayrshare publicam no TikTok como público (app auditado).
- Nível de acesso exato exigido pelo Business Discovery e limites de taxa.
- Se a Display API do TikTok lê apenas o usuário autorizado (doc de overview ambígua).
- Specs atuais de Reels do Instagram (duração, tamanho, codec).
- Definição de outlier do ViewStats; conteúdo do pacote `mutube`.
- Texto primário dos ToS de Meta e TikTok sobre criação automatizada de contas; alternativas (Business Portfolio, canais de marca).
- Preços atuais de Arcads, Creatify, HeyGen, Buffer, Metricool, Bright Data (fontes divergentes).
- Avaliações de UX de HeyGen, Captions, OpusClip e Runway (não testados).
- Suporte à spec MCP 2026-07-28 no SDK Python oficial e no FastMCP v4; planos do ChatGPT com Developer Mode; header estático no ChatGPT.
- Contagem e nomes oficiais das tools do MCP da Higgsfield (fontes dão 101, 140 e 283).
- Limiares numéricos de QA (cosseno de identidade, LSE-C/LSE-D, UTMOS) — precisam de calibração própria.
- Licenças dos pesos do SyncNet, do DNSMOS e do NISQA; procedência dos dados de treino do AuraFace.
- Práticas reais de times de produção para combinar gates (nenhuma fonte primária encontrada).
- Datas e escopo exatos do AI Act art. 50 e do Digital Omnibus (apenas fontes secundárias); LGPD.
- Licença dos repositórios `hypit` e `instagrapi` (API do GitHub não detectou).
- Modo "upload para rascunho/inbox" do TikTok para apps não auditados.

---

## I. Fontes

**Coleta**
- https://developers.google.com/youtube/v3/determine_quota_cost
- https://developers.google.com/youtube/v3/revision_history
- https://developers.facebook.com/docs/instagram-platform/instagram-api-with-facebook-login/business-discovery
- https://developers.facebook.com/docs/instagram-platform/changelog
- https://developers.facebook.com/blog/post/2026/04/22/instagram-api-updates-for-partnerships-metrics-collaboration-and-engagement/
- https://developers.facebook.com/docs/features-reference/page-public-content-access
- https://developers.tiktok.com/docs/en/research-api-faq
- https://developers.tiktok.com/products/research-api
- https://developers.tiktok.com/doc/display-api-overview
- https://github.com/yt-dlp/yt-dlp/releases
- https://github.com/yt-dlp/yt-dlp/wiki/PO-Token-Guide
- https://github.com/yt-dlp/yt-dlp/issues/16257 · https://github.com/yt-dlp/yt-dlp/issues/17500 · https://github.com/yt-dlp/yt-dlp/issues/17604 · https://github.com/yt-dlp/yt-dlp/issues/18045 · https://github.com/yt-dlp/yt-dlp/issues/17906 · https://github.com/yt-dlp/yt-dlp/issues/17720
- https://github.com/instaloader/instaloader · https://instaloader.github.io/troubleshooting.html
- https://github.com/davidteather/TikTok-Api · https://github.com/subzeroid/instagrapi
- https://scrapecreators.com/
- https://apify.com/apify/instagram-reel-scraper/pricing
- https://apify.com/clockworks/tiktok-scraper/pricing
- https://ensembledata.com/pricing
- https://brightdata.com/pricing/web-scraper-api · https://brightdata.com/products/datasets/social-media-scrape
- https://techcrunch.com/2024/01/24/court-rules-in-favor-of-a-web-scraper-bright-data-which-meta-had-used-and-then-sued
- https://www.fbm.com/technology/publications/major-decision-affects-law-of-scraping-and-online-data-collection-meta-platforms-v-bright-data/
- https://blog.ericgoldman.org/?p=26009

**Outliers**
- https://support.vidiq.com/en/articles/9660010-outliers
- https://vidiq.com/blog/post/vidiq-outliers-tool/
- https://1of10.com/chrome-extension
- https://outlierkit.com/resources/outlier-scores/
- https://pypi.org/project/mutube/
- https://apify.com/nerolabs/viral-outlier-finder

**Pipelines open-source**
- https://github.com/harry0703/MoneyPrinterTurbo
- https://github.com/RayVentura/ShortGPT
- https://github.com/gyoridavid/short-video-maker
- https://github.com/FujiwaraChoki/MoneyPrinterV2
- https://github.com/mutonby/openshorts
- https://github.com/dreammis/social-auto-upload
- https://github.com/hypit-ai/hypit
- https://github.com/openclaw-easy/ViralMint
- https://github.com/Anil-matcha/Open-Generative-AI
- https://n8n.io/workflows/4110-clone-viral-tiktoks-with-ai-avatars-and-auto-post-to-9-platforms-using-perplexity-and-blotato/
- https://n8n.io/workflows/8918-create-and-auto-post-instagram-reels-with-ai-clones-script-to-post-heygen-submagic-blotato/
- https://n8n.io/workflows/6084-viral-video-generator-heygen-to-tiktok-and-instagram-auto-post-any-content/
- https://n8n.io/workflows/15203

**Publicação e rotulagem**
- https://developers.facebook.com/docs/instagram-platform/content-publishing
- https://developers.facebook.com/docs/instagram-platform/app-review
- https://developers.facebook.com/docs/video-api/guides/reels-publishing
- https://developers.tiktok.com/doc/content-sharing-guidelines
- https://developers.tiktok.com/doc/content-posting-api-reference-direct-post
- https://bundle.social/blog/tiktok-api-approval
- https://communityforums.atmeta.com/questions-and-discussions-26/business-verification-in-review-since-oct-1-2026-22-business-days-blocking-advanced-access-for-an-instagram-publishing-app-181550
- https://support.tiktok.com/en/using-tiktok/creating-videos/ai-generated-content
- https://www.meta.com/help/artificial-intelligence/1783222608822690/
- https://engadget.com/2333080/meta-will-start-penalizing-accounts-that-dont-label-realistic-ai-content
- https://support.google.com/youtube/answer/14328491
- https://techcrunch.com/2026/07/20/youtube-clarifies-policies-around-ai-slop-and-upsetting-videos/
- https://tubefilter.com/2026/01/29/youtube-ai-slop-channel-crackdown-bans/
- https://www.tubefilter.com/2026/07/13/youtube-inauthentic-content-monetization-policy-update/
- https://www.orrick.com/en/Insights/2026/08/EU-AI-Act-Transparency-OBLIGATIONS-for-AI-Generated-Content-Article-50
- https://digital-strategy.ec.europa.eu/en/library/commission-publishes-second-draft-code-practice-marking-and-labelling-ai-generated-content
- https://help.x.com/rules-and-policies/platform-manipulation

**Agendadores e agregadores**
- https://github.com/gitroomhq/postiz-app · https://docs.postiz.com/providers/tiktok · https://docs.postiz.com/self-host/providers/overview · https://postiz.com/pricing
- https://github.com/inovector/mixpost · https://mixpost.app/pricing
- https://www.upload-post.com/pricing · https://www.upload-post.com/tiktok-api/
- https://zernio.com/pricing · https://zernio.com/blog/pay-per-account-pricing
- https://www.blotato.com/pricing
- https://www.ayrshare.com/pricing/
- https://buffer.com/resources/buffer-api-is-here/ · https://buffer.com/resources/legacy-rest-api-retired/
- https://help.metricool.com/plans-add-ons-and-api-access-explained-xux1u

**Dashboard e editores**
- https://higgsfield.ai/mcp
- https://higgsfield.ai/blog/keep-ai-character-consistent
- https://blog.google/technology/ai/veo-updates-flow/ · https://labs.google/fx/tools/flow/changelogs
- https://docs.comfy.org/interface/app-mode · https://blog.comfy.org/p/from-workflow-to-app-introducing
- https://github.com/Comfy-Org/ComfyUI · https://github.com/BennyKok/comfyui-deploy · https://github.com/ViewComfy/ViewComfy · https://github.com/pinokiocomputer/pinokio
- https://www.freepik.com/blog/introducing-spaces · https://www.krea.ai/blog/freepik-spaces-vs-krea-nodes
- https://github.com/Kiranism/next-shadcn-dashboard-starter
- https://github.com/triggerdotdev/trigger.dev
- https://github.com/remotion-dev/remotion · https://www.remotion.dev/docs/license/pricing · https://www.remotion.dev/docs/license/faq · https://www.remotion.dev/store/editor-starter · https://www.remotion.dev/docs/captions/transcribing
- https://github.com/ncounterspecialist/twick
- https://github.com/openvideodev/react-video-editor
- https://github.com/diffusionstudio/core
- https://github.com/OpenCut-app/OpenCut
- https://github.com/francozanardi/pycaps

**MCP**
- https://modelcontextprotocol.io/specification/2026-07-28/changelog
- https://blog.modelcontextprotocol.io/posts/2026-07-28/
- https://claude.com/blog/bringing-mcp-2026-07-28-to-claude
- https://claude.com/docs/connectors/building/authentication
- https://claude.com/docs/connectors/custom/remote-mcp
- https://support.claude.com/en/articles/11175166-custom-connectors
- https://code.claude.com/docs/en/mcp
- https://developers.openai.com/api/docs/guides/developer-mode
- https://developers.openai.com/apps-sdk/build/auth
- https://github.com/modelcontextprotocol/typescript-sdk · https://github.com/modelcontextprotocol/python-sdk · https://github.com/PrefectHQ/fastmcp
- https://gofastmcp.com/docs/servers/auth/oauth-proxy · https://gofastmcp.com/docs/integrations/supabase
- https://supabase.com/docs/guides/auth/oauth-server · https://supabase.com/docs/guides/auth/oauth-server/mcp-authentication
- https://docs.scalekit.com/agentkit/connectors/higgsfieldmcp/
- https://composio.dev/toolkits/higgsfield_mcp

**QA**
- https://github.com/deepinsight/insightface · https://www.insightface.ai/services/models-commercial-licensing
- https://github.com/mk-minchul/AdaFace
- https://huggingface.co/fal/AuraFace-v1 · https://huggingface.co/blog/isidentical/auraface
- https://github.com/serengil/deepface
- https://github.com/joonson/syncnet_python · https://arxiv.org/abs/2008.10010 · https://arxiv.org/pdf/2110.03342
- https://github.com/bytedance/LatentSync
- https://arxiv.org/abs/2511.04520
- https://github.com/Vchitect/VBench · https://arxiv.org/abs/2503.21755
- https://github.com/QwenLM/Qwen3-VL · https://arxiv.org/pdf/2601.10611
- https://arxiv.org/abs/2509.22799 · https://github.com/TIGER-AI-Lab/VideoScore
- https://github.com/sarulab-speech/UTMOSv2 · https://huggingface.co/sarulab-speech/UTMOSv2
- https://github.com/microsoft/DNS-Challenge
- https://arxiv.org/abs/2601.18438
