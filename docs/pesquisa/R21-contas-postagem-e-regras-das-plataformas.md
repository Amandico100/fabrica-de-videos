# R21 — Contas, postagem e regras das plataformas (dez/2026)

**Data:** 2026-12-11 · **Autor:** pesquisa encomendada pelo líder técnico · **Base anterior:** R4 (seções B4–B6), R8 (B1–B3), SPEC-011.
**Marcas:** 📊 publicado (endereço e acesso em 2026-12-11, salvo outra data) · 🧮 calculado · 💭 estimativa (com a base) · **[relato]** = dica de curso/blog sem fonte oficial · **[não confirmado]** = não consegui ler a fonte primária nesta sessão.

> Limite desta pesquisa: a cota de buscas na web acabou no meio do trabalho. Kwai, Shopee Vídeo, Pinterest (API), TikTok Shop (páginas da API) e as centrais de ajuda do TikTok não abriram (páginas montadas por JavaScript ou bloqueadas). Esses pontos estão marcados **[não confirmado]** e listados no fim.

---

## Resumo (15 linhas)

1. **Criar contas por robô é proibido em todas as redes que consegui ler** (TikTok, Meta, YouTube, Pinterest). Ter **várias contas legítimas, criadas à mão, uma por marca**, é permitido. A fábrica **não deve** criar contas.
2. O caminho dentro das regras é um **roteiro manual de ~25–40 min por projeto** para 5–7 redes (💭), ou **~10 min** se o projeto usar só as 3 redes principais e as contas-mãe já existirem.
3. "Deixar a conta configurada para viralizar" é, na maior parte, **mito de curso**. O que é fato documentado: tipo de conta certo, rótulo de IA ligado, conteúdo original, divulgação de publicidade, e evitar repetição. Quase tudo isso é **manual uma vez** por conta; só o que vai **em cada post** (legenda, rótulo IA, publicidade, capa, privacidade, dueto) sai por API.
4. **TikTok:** app próprio não auditado só posta **privado** e para **até 5 usuários por dia**; a diretriz oficial (atualizada em 2026-11-30) recusa "ferramenta para postar nas contas que você ou sua equipe gerencia". Continua valendo: **TikTok por agregador auditado** ou **rascunho na caixa de entrada + pessoa finaliza no app**.
5. **Produto do TikTok Shop no vídeo não sai pela API de postagem.** Existe uma API "Post Shoppable Video" no Partner Center da Loja (versão 2026-07), mas exige app de parceiro da Loja; não confirmei se vale para o Brasil. Na prática: **a pessoa marca o produto no app**.
6. **Rótulo de IA virou regra com dente:** Meta (2026-12-02) tira da recomendação o conteúdo realista de IA sem rótulo e, na reincidência, o perfil inteiro; Instagram (2026-08-31) limita o alcance de perfil com pessoa gerada por IA sem o rótulo de perfil. Rotular **não** reduz alcance segundo Meta e YouTube.
7. **YouTube agora proíbe por escrito** "usar ferramentas automáticas ou IA para produzir em alto volume conteúdo parecido com mudanças mínimas" e "manipulação técnica (acelerar áudio, filtros, cortes) para escapar da detecção". Isso responde a dúvida de "mudar um pouquinho para parecer outro vídeo": **é violação**.
8. **Instagram (2026-04-30)** deixou de recomendar contas que postam majoritariamente conteúdo não original; a conta volta quando os últimos 30 dias forem majoritariamente originais.
9. **Variação legítima** = criativo novo de verdade (outro gancho, cena, personagem, narração, roteiro). **Mudança invisível** (espelhar, recortar, trocar pixels/metadados) = tentativa de enganar, proibida.
10. **Volume seguro por conta: 1–3 vídeos/dia** (💭). 3–10/dia por conta só se cada vídeo for criativo novo; os tetos oficiais são maiores (TikTok ~15/dia, Reels do Facebook 30/24 h, Instagram 50–100/24 h), mas o risco é o detector de repetição, não o teto.
11. **Agregadores:** o **Upload-Post** confirmou na documentação que repassa os rótulos de IA de TikTok, Instagram, YouTube, X e Threads; no Facebook só com campo próprio e só em Reels. Isso fecha a dúvida aberta no R4 e na SPEC-011.
12. **Custo mensal recomendado:** 5 contas ≈ US$ 0–24; 30 contas ≈ US$ 24–50; 200 contas ≈ US$ 147–200 (🧮, ver §4). Preço por **marca** (Upload-Post) cabe melhor no nosso modelo "um projeto = uma marca".
13. **Métricas de volta:** Instagram dá alcance, tempo médio e taxa de pulo nos 3 s (atraso de até 48 h); YouTube dá retenção ponto a ponto; TikTok pela API pública dá **só contagens** (visualização, curtida, comentário, compartilhamento). Vendas e comissão vêm das plataformas de afiliado e do nosso encurtador com UTM.
14. **CONAR (guia de 2026):** afiliado é publicidade; usar a ferramenta da rede ("conteúdo comercial/parceria paga") **ou** "#publi/#publicidade" visível sem clicar em "mais"; regras valem igual para conteúdo feito com IA e influenciador virtual.
15. **Não construir:** criador de contas, "aquecedor" de contas, navegador antidetect/proxy/fazenda de celulares, postagem por automação de navegador, "embaralhador" de vídeos para driblar duplicado.

---

## 1. Criação automática de contas

### 1.1 O que os termos dizem (texto e endereço)

| Rede | Texto oficial (trecho) | Fonte |
|---|---|---|
| **TikTok** (Termos) | "When you create this account, you must provide accurate and up-to-date information." · proíbe criar "a false identity on the Services" · proíbe "use automated scripts to collect information from or otherwise interact with the Services" | 📊 https://www.tiktok.com/legal/page/row/terms-of-service/en (atualizado em 2025-12-01) |
| **TikTok** (Diretrizes, versão de 2026-08-25, em vigor desde 2026-09-24) | "You can have multiple accounts—for example, for fan content or creative expression—but not to deceive others or break the rules." · "We strictly prohibit automation tools, scripts, or other tricks designed to bypass our systems." · "If your account is restricted or banned, you may not create or use another account to get around it." · Consequência: banir a conta, **banir contas adicionais ou novas** da mesma pessoa, ou restringir | 📊 https://www.tiktok.com/community-guidelines/en/integrity-authenticity |
| **TikTok** (Contas e recursos) | em violação grave ou evasão, "we may ban all of their accounts, including associated accounts" | 📊 https://www.tiktok.com/community-guidelines/en/accounts-features |
| **Facebook** (Termos, em vigor desde 2025-01-01) | "Usar, em sua conta, o mesmo nome que usa na sua vida cotidiana." · "Fornecer informações precisas sobre você." · "**Criar somente uma conta (a sua própria)** e usá-la para fins pessoais." · não transferir a conta "sem nossa permissão" · "Você não pode acessar ou coletar dados dos nossos Produtos usando meios automatizados (sem nossa permissão prévia)." | 📊 https://www.facebook.com/legal/terms |
| **Meta** (Padrões da Comunidade, comportamento inautêntico, versão de 2025-12-12) | proíbe "Use multiple Facebook accounts or share accounts between multiple people" (versões 2020–2024), enganar "about the identity, purpose, or origin of the entity that they represent", "artificially boost the popularity of content" e "Inauthentic Distribution": "Using a connected network of inauthentic Meta assets to increase the distribution of content" | 📊 https://transparency.meta.com/policies/community-standards/inauthentic-behavior/ |
| **Instagram** (Termos) | proíbe "creating accounts or collecting information in an automated way without our express permission"; proíbe se passar por outro ou dar informação falsa; proíbe vender, licenciar ou comprar conta | 📊 cópias do texto confirmam a frase; a página oficial https://help.instagram.com/581066165581870 não abriu nesta sessão — **texto atual [não confirmado]** |
| **YouTube** (Termos, em vigor desde 2022-01-05) | proíbe "acessar o Serviço usando qualquer meio automatizado (como robôs, botnets ou scrapers)" sem permissão escrita; proíbe "causar ou incentivar avaliações imprecisas de envolvimento real" | 📊 https://www.youtube.com/static?template=terms |
| **YouTube** (Spam e práticas enganosas) | proíbe "coordinated networks of channels" para spam; "Using automated tools or AI to churn out high volumes of similar content with minimal changes"; "Technical manipulation (such as speeding up audio, heavy filters, cropping) designed to bypass abuse detection". Consequência: aviso, strike, "If you get 3 strikes within 90 days, your channel may be terminated", suspensão de monetização ou **encerramento do canal ou da conta** | 📊 https://support.google.com/youtube/answer/2801973 |
| **Pinterest** (Diretrizes, nov/2026) | "Don't operate multiple accounts or coordinate with other people with the purpose of manipulating the Pinterest platform." · "Don't use automation that hasn't been explicitly approved by Pinterest." · "Don't create or operate accounts that aren't authentic." · "Don't create, save, or distribute content that is repetitive, deceptive, or irrelevant." | 📊 https://policy.pinterest.com/en/community-guidelines |
| **Kwai** | Termos não abriram | **[não confirmado]** — 💭 espera-se cláusula equivalente (empresa do mesmo setor, mesmas práticas) |
| **Shopee** (vendedor/afiliado/Vídeo) | Página do programa não abriu | **[não confirmado]** |

**Navegador "antidetect", proxies e fazendas de celular:** existem e são vendidos abertamente para "multicontas" (alguns dos guias de afiliado que apareceram nas buscas são de empresas que vendem esses navegadores). Eles servem para **esconder que várias contas são da mesma pessoa/máquina**. Isso bate de frente com as cláusulas acima ("tricks designed to bypass our systems", "inauthentic", "coordinated networks", "automation that hasn't been explicitly approved"). Não descrevo como funcionam. **Consequência documentada:** banimento da conta e das contas associadas (TikTok), remoção de rede de contas (Meta), encerramento do canal e da conta Google (YouTube). O TikTok diz ter impedido **mais de 2 bilhões** de contas de spam de serem criadas em 2024 com detecção automática (📊 relatório AB 587 da Califórnia, citado via busca: https://oag.ca.gov/ — documento "TikTok California AB 587 Report Q3 & Q4 2025"). Ou seja: o detector existe, é grande e procura exatamente esse padrão.

### 1.2 Quantas contas legítimas dá para ter

| Rede | Como ter várias contas de forma legítima | Limites publicados |
|---|---|---|
| **TikTok** | Várias contas são permitidas se não forem para enganar (texto acima). Cada uma precisa de e-mail ou telefone próprio. | Número por aparelho **[não confirmado]** (blog diz 3 por aparelho [relato]). Limite de ~15 posts/dia por conta via API (📊 §3). |
| **Instagram** | Várias contas profissionais, cada uma com e-mail/telefone; alternar no app. | 📊 até **5 contas conectadas por aparelho** ao mesmo tempo (Central de Ajuda do Instagram, via busca: https://help.instagram.com/iphone-app/1696686240613595); o total de contas pode ser maior. |
| **Facebook** | **Uma** conta pessoal por pessoa (Termos). Para marcas: **Páginas** (várias) administradas por esse perfil, agrupadas num **portfólio empresarial** (antigo Business Manager / Meta Business Suite). | 💭 cada pessoa cria até **2 portfólios** (vários blogs repetem; página oficial não lida). Número de Páginas por portfólio **[não confirmado]**. |
| **YouTube** | Uma conta Google com vários **canais de marca**. | 📊 "You can manage up to 100 channels from one Google Account" (https://support.google.com/youtube/answer/3046356). |
| **Pinterest** | Contas empresariais por marca; proibido ter várias para manipular. | Sem número publicado encontrado. |
| **Kwai / Shopee** | **[não confirmado]**. Shopee e TikTok Shop amarram afiliado/vendedor a CPF/CNPJ verificado (💭 [relato] em vários guias brasileiros). | TikTok Shop afiliado no Brasil: 18+ e **1.000 seguidores** segundo guias que citam a "política de elegibilidade de criadores" de jul/2026 [relato; um guia diz 2.000, outro 5.000]. |

### 1.3 Conclusão: o que dá para automatizar e o que é manual

- **Automatizável dentro das regras:** gerar a "ficha da conta" (nome, @, bio com palavras-chave, foto, link) no painel; gerar a página de links do projeto; checklist com o passo a passo; depois que **a pessoa** conectar a conta por OAuth no agregador, tudo o que é por post.
- **Manual, uma vez por conta:** criar a conta, verificar e-mail/telefone, trocar para o tipo certo (comercial/criador), foto, bio, link, idioma/região, ligar rótulo de IA de perfil quando houver pessoa gerada por IA (Instagram/Facebook), conectar ao agregador.
- **Roteiro de 10 minutos por projeto (💭, base: passos de cadastro de cada app + conta-mãe já existente):**
  1. (1 min) A fábrica mostra a ficha pronta: nome, @ sugerido e 2 reservas, bio, foto, link do projeto.
  2. (3 min) TikTok: criar conta com e-mail do projeto → mudar para conta comercial → colar nome, bio, foto, link.
  3. (3 min) Instagram: criar pelo "adicionar conta" → profissional (criador ou empresa) → colar dados → ligar o rótulo "perfil gerado por IA" se o personagem for IA.
  4. (1 min) YouTube: novo canal de marca na conta Google da empresa.
  5. (2 min) Conectar as três no agregador (OAuth) e marcar na fábrica "conta criada por pessoa".
  Com Facebook (Página no portfólio), Pinterest, Kwai e Shopee Vídeo, o total sobe para **~25–40 min por projeto** (💭).
- **Risco real de burlar:** perda **da conta e das contas ligadas** (TikTok e Meta dizem isso por escrito), encerramento da conta Google inteira (YouTube), e — o mais caro para nós — o padrão "muitas contas criadas por robô postando vídeo de IA parecido" é exatamente o perfil que os três detectores procuram. Uma queda dessas leva todos os projetos de uma vez.

---

## 2. Configurações de conta que afetam alcance e venda

### 2.1 Fato documentado × dica de curso

| Tema | Fato documentado | Dica de curso [relato] |
|---|---|---|
| **Tipo de conta** | TikTok: API de postagem exige conta que autorizou o app; conteúdo de marca/"sua marca" tem rótulos próprios (📊 §3). Instagram: API de publicação **exige conta profissional** (📊 §3). Facebook: Reels por API **só em Páginas** (📊 §3). | "Conta comercial do TikTok entrega menos" — **sem fonte oficial**. Fato conhecido (não reconfirmado aqui): conta comercial do TikTok só usa a **Biblioteca de Músicas Comerciais**, não as músicas em alta; programa de recompensas de criador exige conta pessoal [não confirmado nesta sessão]. |
| **Nome, @ e bio com palavras-chave** | Busca dentro das redes existe e usa texto; nenhuma rede publica peso do nome/bio no ranking. | "Colocar a palavra do nicho no nome e no @ melhora a busca" — plausível, sem número oficial. |
| **Link na bio** | Instagram permite vários links na bio (até 5, 💭 conhecimento de 2023, não reconfirmado). TikTok: link de site na bio liberado para conta comercial e, para pessoal, a partir de certo número de seguidores [não confirmado; costuma-se citar 1.000]. | "Link na bio derruba alcance" — sem fonte. |
| **Região/idioma da conta e do aparelho** | Nenhuma rede documenta isso como fator de ranking. A loja (TikTok Shop) e o afiliado são por país. | "Use chip e aparelho do país alvo" — é exatamente onde o curso empurra para proxy/fazenda de celular, que viola as regras (§1). Para outro país, o caminho legítimo é **conta de marca daquele país**, com pessoa/empresa real de lá ou operação declarada. |
| **"Aquecimento" de conta nova** | **Nenhuma fonte oficial** encontrada. O que é oficial: TikTok e Instagram avaliam originalidade e comportamento (spam, automação). | "Passe 3–7 dias só assistindo e curtindo antes de postar" — **mito sem evidência publicada**; e "aquecer" com robô é automação proibida. Uma conta nova, criada por pessoa, com conteúdo original e ritmo moderado, não precisa de ritual. |
| **Frequência** | Tetos de API (📊 §3). TikTok/Meta/YouTube **não publicam frequência ideal** nas páginas lidas. | "1–4 por dia no TikTok, 3–5 por semana no feed do Instagram" — números antigos atribuídos a executivos e blogs [relato]. |
| **Recursos nativos** (texto na tela, música em alta, capa, legendas automáticas) | API do TikTok: capa por `video_cover_timestamp_ms`; música automática só em **fotos** (`auto_add_music`); **não há música em alta por API para vídeo** (📊 §3). Instagram API: "Filters are not supported", "Shopping tags are not supported" (📊). | "Usar música em alta do app aumenta muito o alcance" — plausível, sem número oficial. Consequência prática: se quisermos música em alta, a pessoa precisa finalizar no app (modo rascunho). |
| **Privacidade, dueto, costura, download** | TikTok API: `disable_duet`, `disable_stitch`, `disable_comment` por post (📊). | "Deixar dueto/costura liberados ajuda a viralizar" — plausível, sem número. Recomendação: **liberar** (padrão do app), exceto em vídeo com produto de terceiros. |
| **Rótulo de IA** | Obrigatório para realista em TikTok, Meta, YouTube (📊 §6). Meta: rotular **não** reduz recomendação; não rotular **tira** da recomendação (📊 §6). YouTube: "Disclosing AI content alone won't limit a video's audience" (📊). | "Rótulo de IA mata o alcance" — **contrariado pelas fontes oficiais** de Meta e YouTube. TikTok não publica efeito; ele tem um controle em teste em que o usuário pode pedir **menos** conteúdo de IA no feed (📊 newsroom TikTok 2026-03-10). |
| **Divulgação de publicidade/afiliado** | TikTok: chaves `brand_organic_toggle` ("sua marca" → rótulo "Promotional content") e `brand_content_toggle` (terceiro → "Paid partnership"); conteúdo de marca **não pode ser privado** (📊). CONAR 2026 (📊 §6). | "Marcar como publicidade reduz alcance" — sem fonte oficial; e a obrigação legal/ética existe de qualquer jeito. |

### 2.2 Lista de conferência por rede

Legenda: **API** = dá para fazer em cada post pela API oficial/agregador · **1x** = manual, uma vez por conta · **app** = só no app, a cada post · **?** = não confirmado.

**TikTok**
- [1x] Criar conta, verificar, trocar para conta comercial (ou manter criador pessoal se o projeto for usar música em alta — decisão por projeto).
- [1x] Nome, @, bio com palavra do nicho, foto, link na bio (página de links do projeto).
- [1x] Ativar TikTok Shop afiliado / vitrine (exige requisitos da Loja; [relato] 1.000 seguidores no Brasil).
- [API] Legenda até 2.200 caracteres, hashtags, menções.
- [API] Privacidade (`privacy_level`), dueto, costura, comentários.
- [API] Capa (`video_cover_timestamp_ms`).
- [API] Rótulo de IA (`is_aigc`).
- [API] Divulgação comercial (`brand_organic_toggle` / `brand_content_toggle`).
- [app] Música em alta em vídeo; **marcar produto do TikTok Shop** (salvo API de parceiro da Loja, §3).
- [API] Carrossel de fotos (até 35 fotos, com `is_aigc`).

**Instagram**
- [1x] Conta profissional (criador ou empresa), nome, @, bio, foto, até 5 links.
- [1x] Rótulo "perfil gerado por IA" se o personagem é pessoa gerada por IA (Instagram, 2026-08-31).
- [API] Reels, carrossel até 20 itens, Stories; legenda; `is_ai_generated`; rótulo "parceria paga" (`is_paid_partnership`, só no login pelo Facebook).
- [API] **Reels de teste** (`trial_params`: mostra primeiro só para não seguidores) — ótimo para testar ganchos.
- [app] Etiqueta de produto (shopping tags não são suportadas na publicação por API), filtros, música da biblioteca.

**Facebook**
- [1x] Página da marca dentro do portfólio empresarial; categoria; rótulo "AI-generated Page" se a Página mostra pessoas geradas por IA (anunciado em 2026-12-02).
- [API] Reels (3–90 s, 9:16) em Páginas; `is_ai_generated`; até 30 por 24 h.
- [app] Divulgação de conteúdo de marca (não coberta na doc de Reels lida).

**YouTube (Shorts)**
- [1x] Canal de marca, nome, @, descrição, foto, banner, links do canal.
- [API] Título, descrição, privacidade, `containsSyntheticMedia`, miniatura de Shorts (desde 2026-11-03), "feito para crianças".
- [app/?] Divulgação de promoção paga: existe no Studio; campo de API **[não confirmado]**.

**Kwai** — [1x] criar conta e perfil; [app] postar. **API aberta de postagem não encontrada** (só achei "Kwai for Business Marketing API", de anúncios) **[não confirmado]**.

**Pinterest** — [1x] conta empresarial, site verificado; [API?] criar Pin de vídeo pela API v5 (existe, mas a doc não abriu: **[não confirmado]**); rótulo de IA: sem campo de API, o Pinterest detecta por metadados IPTC/classificador (📊 segundo a doc do Upload-Post).

**Shopee Vídeo** — [1x] conta Shopee + programa de afiliados; [app] postar e marcar produto. **API de postagem não encontrada** **[não confirmado]**. A API de afiliado (links e relatório) existe: o endereço `open-api.affiliate.shopee.com.br` responde pedindo autorização (📊 acesso 2026-12-11), documentação não lida.

---

## 3. APIs oficiais de publicação (dez/2026)

| Rede | Requisitos | Limites | O que não dá | Fonte |
|---|---|---|---|---|
| **TikTok — Content Posting API** | App registrado + escopo `video.publish` (postagem direta) ou `video.upload` (rascunho). Para postar público: **auditoria**. Diretriz: só aceita apps para "authentic creators to post original content"; recusa "A utility tool to help upload contents to the account(s) you or your team manages" e "An app that copies arbitrary contents from other platforms". | Não auditado: **só `SELF_ONLY`**, contas precisam estar privadas, **até 5 usuários postando por 24 h**. Auditado: teto de criadores ativos por dia por app; **~15 posts/dia por conta somando todos os apps**; **6 pedidos/min por token**. Fotos: até 35 por post. | Marcar produto do TikTok Shop; música em alta em vídeo; ferramenta interna "para nossas contas" não passa na auditoria. | 📊 https://developers.tiktok.com/doc/content-sharing-guidelines (atualizada 2026-11-30) · 📊 https://developers.tiktok.com/doc/content-posting-api-reference-direct-post · 📊 https://developers.tiktok.com/docs/en/content-posting-api-reference-photo-post |
| **TikTok — modo rascunho (`MEDIA_UPLOAD`)** | Escopo `video.upload` aprovado. O vídeo cai na caixa de entrada do app; a pessoa "click on inbox notifications to continue the editing flow in TikTok and complete the post". | Limite de rascunhos pendentes não publicado. | É semi-manual por definição. Se exige auditoria completa: a doc fala só em "approved for the scope" (💭 mais fácil que a auditoria de postagem direta; **[não confirmado]**). | 📊 https://developers.tiktok.com/doc/content-posting-api-get-started-upload-content/ |
| **TikTok Shop — API de afiliado/criador** | App de **parceiro** no Partner Center da Loja. Há endpoints para adicionar produtos à vitrine (`/affiliate_creator/202405/showcases/products/add`, escopo `creator.showcase.write`) e **postar vídeo com produto** ("Post Shoppable Video", `/affiliate_creator/202607/videos`, escopo `creator.video.write`, com pré-checagem). Também há estatísticas de conteúdo de campanha de afiliado. | **[não confirmado]**: regiões (Brasil?), critérios de aprovação, limites. As páginas não abriram (só títulos e trechos de busca). | Não está na API comum de postagem. | 📊 títulos/trechos de https://partner.tiktokshop.com/docv2/page/post-shoppable-video-202607 e …/add-showcase-products-202405 (via busca) |
| **Instagram — Graph API** | Conta **profissional**. Três logins: Instagram Login (`instagram_business_content_publish`, sem Página do Facebook), Facebook Login (com Página) ou usuário de sistema. Acesso Standard/Advanced. Mídia em servidor público (a Meta busca por URL). | **100 posts por API em 24 h** na visão geral — a mesma página diz **50** na seção de carrossel; consultar `content_publishing_limit`. Carrossel conta como 1 post, **até 20 itens**. | Etiquetas de produto ("Shopping tags are not supported"), filtros; imagem só JPEG. | 📊 https://developers.facebook.com/docs/instagram-platform/content-publishing/ |
| **Facebook — Reels** | Só **Páginas**; `pages_manage_posts` etc.; app deve mostrar aviso de compartilhamento. | **30 Reels por API em 24 h**; 3–90 s; 9:16; 24–60 fps; 10 convites de colaborador/Página/24 h. | Perfil pessoal. | 📊 https://developers.facebook.com/docs/video-api/guides/reels-publishing |
| **YouTube — Data API v3** | Projeto Google Cloud + OAuth. Desde **2026-11-02**, projeto não verificado **não** fica mais preso em privado. | `videos.insert` = 1 unidade num balde próprio de **100/dia** (desde 2026-06-01); outras chamadas 10.000 unidades/dia; `videos.update` e `thumbnails.set` = 50 unidades. | Não há marcação "Short" própria: Short é vídeo vertical curto. | 📊 https://developers.google.com/youtube/v3/determine_quota_cost · 📊 https://developers.google.com/youtube/v3/revision_history |
| **Threads** | `threads_content_publish`; sem acesso avançado só posta para testadores. | **250 posts/24 h**; carrossel 2–20; vídeo até 300 s. Rótulo `is_made_with_ai`. | — | 📊 https://developers.facebook.com/docs/threads/posts |
| **X** | Cobrança por uso, sem assinatura. | 📊 **US$ 0,015 por post** criado (US$ 0,20 se tiver URL) | — | 📊 https://docs.x.com/x-api/getting-started/pricing |
| **Pinterest** | API v5 com acesso de teste e padrão | **[não confirmado]** (doc não abriu) | Rótulo IA por API não existe (detecção por IPTC) | ver §2.2 |
| **Kwai** | Só achei API de **anúncios** ("Kwai for Business Marketing API") | — | Postagem orgânica por API **não encontrada** | **[não confirmado]** https://developers.kwai.com/ |
| **Shopee Vídeo** | — | — | Postagem por API **não encontrada** | **[não confirmado]** |
| **Snapchat, LinkedIn** | Não pesquisados a fundo nesta sessão (fora do foco de vídeo curto de venda no Brasil). LinkedIn: sem campo de rótulo IA por API (📊 doc do Upload-Post). | — | — | **[não confirmado]** |

**Carrossel de fotos por API:** sim no TikTok (modo foto, até 35, com rótulo IA e música automática), Instagram (até 20) e Threads (até 20).

**Correções ao que já estava escrito:**
- SPEC-011 lista "repassa selos IG e YT: não verificados" para o Upload-Post → **agora verificado** (§4).
- SPEC-011 não tem o limite do Facebook → **30 Reels/24 h** por Página.
- R4/R8: o detalhe "até 5 usuários/24 h" para app TikTok não auditado é novo; a frase da diretriz continua igual.
- Instagram: carrossel agora vai até **20** itens; **Reels de teste** por API é novo e útil.

---

## 4. Agregadores e ferramentas prontas

### 4.1 Código aberto

| Projeto | Estrelas | Licença | Redes | Roda local? | Leitura honesta |
|---|---|---|---|---|---|
| **Postiz** (https://github.com/gitroomhq/postiz-app) | 📊 ~43,6 mil | AGPL-3.0 | Instagram, YouTube, LinkedIn, Reddit, TikTok, Facebook, Pinterest, Threads, X, Bluesky, Mastodon, Discord, Slack, Dribbble. **Sem Kwai e Shopee.** | Sim (Docker; Postgres, Redis, Temporal) | Bom e vivo, com API e MCP. **Mas** hospedado por nós exige **nossos próprios apps aprovados** em cada rede — e o TikTok recusa ferramenta interna. Serve para Meta/YouTube/Pinterest; TikTok continua precisando da nuvem de alguém auditado. |
| **Mixpost** (https://github.com/inovector/mixpost) | 📊 ~4,0 mil | MIT (Lite) | Lite fraco; Instagram/TikTok no Pro pago (R4) | Sim (PHP/Laravel) | Não vale para nós. |

Nenhum projeto aberto resolve TikTok público sem auditoria — isso é regra do TikTok, não falta de código.

### 4.2 Pagos (preços das páginas oficiais, 📊 2026-12-11)

| Serviço | Preço | Unidade | TikTok público | Rótulos de IA repassados | TikTok Shop |
|---|---|---|---|---|---|
| **Upload-Post** | Free US$ 0 (2 perfis, 10 envios/mês, **sem TikTok**) · Basic **US$ 24/mês** (5 perfis) · Professional **US$ 50** (25) · Advanced **US$ 147** (75) · Business **US$ 438** (225); envios ilimitados; anual mais barato | **perfil = uma marca** com uma conta por rede | 📊 "Upload-Post is an audited TikTok integration"; tem modo rascunho (`post_mode=MEDIA_UPLOAD`) | 📊 TikTok `is_aigc`, Instagram `is_ai_generated`, YouTube `containsSyntheticMedia`, X `made_with_ai`, Threads `is_made_with_ai`; Facebook só com `facebook_is_ai_generated=true` e só Reels/Stories de vídeo; LinkedIn e Pinterest sem campo | Não mencionado |
| **Postiz Cloud** | Standard **US$ 29** (5 canais) · Team 39 (10) · Pro **49** (30) · Ultimate **99** (100) | canal = cada conta | sim (apps deles, R4) | **[não confirmado]** | não |
| **Zernio** | 1–2 contas grátis · 3ª–10ª US$ 6 · 11ª–100ª US$ 3 · 101ª+ US$ 1 (por conta/mês) | conta | não declarado na página | **[não confirmado]** (R8 viu menção a divulgação IA no TikTok) | não |
| **Blotato** | Solo **US$ 29** (5 contas) · Team **97** (50) · Agency **197** (100) | conta | não declarado | **[não confirmado]** | não |
| **Ayrshare** | Premium US$ 149 (1 perfil) · Launch **299** (10) · Business **599** (30; extra US$ 8,99 → 3,49 → 2,49) | perfil | não declarado | **[não confirmado]** | não |
| **Metricool** | Free (1 marca) · Starter a partir de ~US$ 20–25 · Advanced a partir de ~US$ 53–67 (API só no Advanced) | marca | — | — | não; **Kwai não aparece** |
| Publer, Late | Página do Publer não abriu (redirecionamento em laço). Não confirmei se "Late/getlate" é o atual Zernio. | — | — | — | — |

Nenhum agregador encontrado marca produto do TikTok Shop nem posta em Kwai ou Shopee Vídeo.

### 4.3 Recomendação por tamanho (🧮 com os preços acima)

Supondo **5 redes com API por projeto** (TikTok, Instagram, Facebook, YouTube, Pinterest/Threads) e Kwai/Shopee à mão:

| Escala | Contas | Caminho | Custo/mês |
|---|---|---|---|
| **5 contas** (1 projeto) | 5 | Upload-Post Basic (1 perfil usado de 5) — ou pasta pronta + postagem manual | **US$ 0–24** |
| **30 contas** (6 projetos) | 30 | Upload-Post Professional (até 25 marcas) | **US$ 50** (Basic US$ 24 se ≤5 projetos) |
| **200 contas** (40 projetos) | 200 | Upload-Post Advanced (75 marcas) | **US$ 147** |
| comparação 200 contas | 200 | Postiz Cloud 2× Ultimate | US$ 198 |
| comparação 200 contas | 200 | Zernio: 8×6 + 90×3 + 100×1 | US$ 418 |
| comparação 200 contas | 200 | Ayrshare Business: 599 + 70×8,99 + 100×3,49 | ≈ US$ 1.577 |

Por que Upload-Post primeiro: cobra **por marca**, que é exatamente o nosso "projeto"; TikTok auditado e modo rascunho documentados; **repassa os rótulos de IA de 5 redes** (verificado). Segundo fornecedor homologado: **Postiz Cloud** (código aberto como saída). Sempre atrás da interface `Publicador` (SPEC-011).

---

## 5. Originalidade e conteúdo repetido

### 5.1 O que cada rede diz

- **TikTok:** conteúdo fica **fora do Para Você** se "includes unoriginal or reused material without anything new" (📊 diretrizes 2026). Proíbe "automation tools, scripts, or other tricks designed to bypass our systems" e "spam". O TikTok não publica regra específica para "o mesmo vídeo em várias contas" **[não confirmado]**; a cláusula de várias contas "not to deceive others or break the rules" cobre o caso.
- **Instagram (2026-04-30):** "Conteúdo original é um trabalho que você criou integralmente ou que reflete seu ponto de vista único." Postar trabalho de outro "sem adicionar uma contribuição significativa" é não original; borda, marca d'água, legenda ou crédito **não contam**. Contas que postam majoritariamente não original "não serão mais exibidas em locais onde recomendamos conteúdo"; avaliação contínua em **30 dias**. Status visível em "Status da conta". 📊 https://creators.instagram.com/blog/rewarding-original-creators-on-instagram
- **YouTube:** política de monetização "conteúdo inautêntico" (renomeada em 2025-07-15) vale **para o canal inteiro**: não monetiza canal onde "content feels interchangeable from video to video"; exemplos: "templated storylines", "characters are put in the same situation over and over again with the same outcome", "AI-generated content made with generic or unoriginal templates". Permitido: mesma abertura/encerramento com conteúdo diferente; série com "a distinct storyline, focus, or concept"; "using AI to visualize a unique character and narrative you invented". 📊 https://support.google.com/youtube/answer/1311392. E na política de **spam** (remoção, não só monetização): "Using automated tools or AI to churn out high volumes of similar content with minimal changes" é proibido; "posting a few variations of a video is allowed"; "Technical manipulation (such as speeding up audio, heavy filters, cropping) designed to bypass abuse detection" é proibido. 📊 https://support.google.com/youtube/answer/2801973
- **Facebook/Meta:** proíbe "Inauthentic Distribution": rede de contas inautênticas para aumentar a distribuição (📊 §1). As regras de originalidade do Instagram são da mesma empresa; para o Facebook não li página específica de 2026 **[não confirmado]**.
- **Pinterest:** "Don't create, save, or distribute content that is repetitive" (📊).

### 5.2 Variação legítima × tentativa de enganar

| Legítimo (criativo novo) | Tentativa de enganar (viola) |
|---|---|
| Outro gancho nos 3 primeiros segundos, com outra fala | Espelhar, recortar, acelerar, mudar cor/filtro do mesmo vídeo |
| Outra cena/cenário, outro personagem, outra roupa | Trocar metadados, pixels invisíveis, ruído, marca d'água |
| Outra narração/roteiro, outro ângulo do produto, outro idioma de verdade (com fala e texto nativos) | Mesmo vídeo em 5 contas da mesma rede com legendas trocadas |
| Mesmo produto em formatos diferentes (tutorial, comparação, depoimento do personagem, antes-e-depois) | "Embaralhador" automático para o detector não reconhecer |

Regra prática para a fábrica: **cada post precisa ser diferente de um jeito que um humano perceberia** (fala, cena ou personagem). Nossa receita "modelar vídeo de especialista" está do lado legítimo se cada saída tiver roteiro/fala própria; está do lado errado se gerar "a mesma peça com mudanças mínimas".

### 5.3 O que é seguro para 3–10 vídeos/dia por conta (💭)

- **Mesma peça em redes diferentes** (TikTok + Reels + Shorts da mesma marca): prática comum e não proibida; os tetos e regras são por rede. Remover marca d'água de outra rede antes (💭 o Instagram historicamente rebaixava Reels com marca do TikTok [relato antigo]).
- **Mesma peça em duas contas da mesma rede:** **não fazer**.
- **Ritmo:** começar com **1–2/dia por conta**, subir para 3 quando a conta tiver 2–3 semanas sem aviso de "não recomendável". **10/dia por conta** só se forem 10 criativos realmente distintos; mesmo assim, perto do teto do TikTok (~15) e no limite do que o YouTube chama de "alto volume de conteúdo parecido". Base: tetos oficiais (§3) + texto de spam do YouTube; não há número oficial "seguro".
- Monitorar no painel o **Status da conta** do Instagram e avisos de "inelegível para o Para Você" do TikTok; pausar a conta automaticamente ao primeiro aviso.

---

## 6. Rótulo de IA e publicidade

### 6.1 Rótulo de IA

| Rede | Obrigatório? | Se não rotular | Rótulo reduz alcance? | API |
|---|---|---|---|---|
| **TikTok** | Sim para "realistic-looking scenes or people" (📊 diretrizes 2026) | "may be removed, restricted, or labeled by our team" (📊) | Sem dado publicado. Usuário pode pedir **menos IA** no Para Você (controle em teste, 📊 newsroom 2026-03-10). TikTok lê C2PA e põe marca d'água invisível; diz ter rotulado **mais de 3 bilhões** de conteúdos (📊 newsroom, via busca) | `is_aigc` (vídeo e foto) |
| **Instagram/Facebook** | Sim se "someone could reasonably mistake AI-generated content for a real photo, video, or audio recording" (📊 via TechCrunch 2026-12-02) | Post **fora das recomendações**; reincidência: **perfil inteiro fora** (2026-12-02). Perfil com pessoa gerada por IA sem rótulo de perfil: alcance limitado (2026-08-31) | **Não**, se rotulado: perfis/Páginas que aplicam o rótulo "não verão uma mudança no alcance" (📊 Instagram 2026-08-31) | `is_ai_generated` (IG e Reels do FB) |
| **YouTube** | Sim para realista ("Realistic AI content and meaningful changes require disclosure") | Rótulo aplicado à força, remoção, suspensão do YPP (📊) | **Não**: "Disclosing AI content alone won't limit a video's audience" (📊) | `status.containsSyntheticMedia` (R4) |
| **Pinterest** | Políticas valem para "synthetically generated content"; rótulo "Gen AI" automático por IPTC (📊/doc Upload-Post) | — | sem dado | sem campo |
| **Threads / X** | — | — | — | `is_made_with_ai` / `made_with_ai` |

**C2PA:** TikTok e YouTube leem C2PA e rotulam automaticamente; rótulo vindo de C2PA **não pode ser removido** (YouTube 📊). TikTok virou membro do comitê diretor da C2PA em jul/2026 (📊 via busca). Para nós: **gravar C2PA no arquivo final** é coerente com a SPEC-011 (selo ligado por padrão) e reduz o risco de "não rotulado".

### 6.2 Publicidade e afiliado

- **CONAR — Guia de Marketing e Publicidade por Influenciadores Digitais (2026, atualiza o de 2020)** 📊 https://conar.wpenginepowered.com/wp-content/uploads/2026/05/260525_GUIA_INFLUENCIADORES_CONAR_v6.pdf:
  - Vale para perfil de "pessoa natural, **virtual**, de animais, avatares ou outros caracteres … inclusive os gerados por computação".
  - Afiliado está dentro: "afiliação constitui modalidade … recompensado … por clique, vendas … com uma porcentagem pré-acordada como comissão".
  - Identificar: pela "funcionalidade disponibilizada pela plataforma" ou "#publicidade", "#publi" ou equivalente; visível "em primeiro plano, sem a necessidade de engajamento ou do acionamento de botão 'mais conteúdo'".
  - IA: regras valem "independentemente das tecnologias"; quem publica "permanece responsável"; proibido simulação, endosso ou testemunho que induza a erro. O guia **não** cria regra própria de aviso de IA, mas cita, para influenciador virtual, a importância de o consumidor saber "que não está interagindo com um ser humano real" e o Decreto 12.880/2026 (ECA Digital) para crianças.
  - **Consequência prática para nós:** personagem de IA "dando depoimento de uso" de um produto é o ponto mais arriscado (testemunho não genuíno). Preferir formato demonstração/comparação a "eu usei e amei".
- **FTC (EUA, se vender para lá)** 📊 https://www.ftc.gov/business-guidance/resources/disclosures-101-social-media-influencers: divulgar qualquer relação financeira; no vídeo, a divulgação deve estar **no vídeo**, não só na descrição; "Don't assume that a platform's disclosure tool is good enough"; termos aceitos: "Ad", "Advertisement", "Sponsored".
- **Ferramentas das redes:** TikTok `brand_organic_toggle` (produto próprio → "Promotional content") e `brand_content_toggle` (terceiro → "Paid partnership"); Instagram `is_paid_partnership` (login pelo Facebook). Afiliado de produto de terceiros = `brand_content_toggle` 💭 (interpretação; o TikTok define "paid partnership to promote a third-party business").

---

## 7. Métricas de volta

| Fonte | O que devolve por vídeo | Atraso | Fonte |
|---|---|---|---|
| **TikTok Display API** (`video.list`, conta que autorizou) | `view_count`, `like_count`, `comment_count`, `share_count`, duração, `is_aigc` — **sem retenção nem tempo assistido** | 💭 horas | 📊 https://developers.tiktok.com/doc/tiktok-api-v2-video-object |
| **TikTok (contas comerciais)** | Retenção e tempo médio aparecem no app (Studio); API de contas comerciais **[não confirmado]** | — | — |
| **TikTok Shop** | Vendas e comissão do afiliado: no app/Central do afiliado; por API só com app de parceiro (há endpoint de estatísticas de conteúdo de campanha) **[não confirmado para o Brasil]** | — | trechos de partner.tiktokshop.com |
| **Instagram Insights (Reels)** | `views`, `reach`, `saved`, `shares`, `likes`, `comments`, `reposts`, `total_interactions`, `ig_reels_avg_watch_time`, `ig_reels_video_view_total_time`, **`reels_skip_rate`** (pulo nos 3 primeiros segundos), `facebook_views` | "can be delayed up to 48 hours"; guardado 2 anos | 📊 https://developers.facebook.com/docs/instagram-platform/reference/instagram-media/insights |
| **YouTube Analytics** | `views`, `engagedViews`, `estimatedMinutesWatched`, `averageViewDuration`, `averageViewPercentage`, **`audienceWatchRatio`** (retenção ponto a ponto); `videos.batchGetStats` para contagens rápidas (balde de 10.000/dia, desde 2026-06-03) | 💭 1–2 dias (doc não informa) | 📊 https://developers.google.com/youtube/analytics/metrics · revision_history |
| **Facebook Reels** | Insights de Reels por Página existem; campos não lidos nesta sessão | — | **[não confirmado]** |
| **Agregador** | Upload-Post, Postiz, Zernio e Blotato anunciam análises por conta/post (📊 páginas de preço); profundidade não testada | — | — |

**Como juntar com cliques e vendas:**
1. **Link próprio por vídeo:** cada post recebe um link curto nosso (`/p/<id_da_publicacao>`) que redireciona com UTM (`utm_source=tiktok&utm_campaign=<projeto>&utm_content=<id_do_video>`). Encurtador aberto (ex.: Shlink, Dub) ou rota simples na nossa API (💭 a rota própria é mais simples: um contador e um redirecionamento).
2. **Afiliado Shopee:** a API de afiliado aceita identificadores de origem (subId) e relatório de conversão 💭 **[não confirmado — doc não abriu]**; colocar o `id_do_video` no subId.
3. **Hotmart / Kiwify:** webhook/postback de venda aprovada com o parâmetro de origem do link (Hotmart `src`/`sck`) 💭 **[não confirmado — doc da Hotmart bloqueou a leitura]**; gravar `id_do_video` no parâmetro.
4. **TikTok Shop:** link de produto não aceita nosso rastreio; a atribuição fica no painel do afiliado → importação manual semanal (CSV) até haver API de parceiro.
5. No painel: por vídeo, **visualizações → retenção/pulo → cliques no nosso link → vendas/comissão**, e por gancho/personagem/cenário, para decidir "fazer mais disso".

---

## 8. Recomendação: "contas e publicação" em 3 fases

### Fase 1 — Manual assistido (agora; US$ 0–24/mês)
- **Pessoa:** cria as contas com o roteiro da §1.3 (ficha gerada pela fábrica), liga rótulos de perfil, marca produto no app, posta Kwai e Shopee à mão.
- **Automático:** gerar vídeo, legenda, hashtags, capa, ficha de conta, página de links, link curto com UTM, **pasta pronta** com agenda (SPEC-011) e lembrete "ligue o rótulo de IA" (caixa obrigatória no "postei").
- **TikTok:** pasta pronta, ou rascunho na caixa de entrada pelo agregador (`MEDIA_UPLOAD`) — a pessoa abre, escolhe a música em alta, marca o produto e publica. Isso resolve as três coisas que a API não faz.
- **Risco:** baixo. Custo de tempo da pessoa: 💭 ~2 min por post no TikTok com produto.

### Fase 2 — API oficial + agregador (quando houver 2–6 projetos ativos; US$ 24–50/mês)
- **Upload-Post** atrás do `Publicador`: postagem direta em Instagram, Facebook (Página), YouTube, Threads e TikTok (público, com `is_aigc`); rótulos de IA sempre ligados; divulgação comercial por post.
- **Pessoa:** aprova (trava da SPEC-011), marca produto do TikTok Shop quando o vídeo for de produto (rascunho), responde comentários.
- **Métricas:** coleta diária pelas APIs (Instagram, YouTube) e pelo agregador; TikTok Shop por CSV.
- Usar **Reels de teste** do Instagram para testar ganchos com não seguidores antes de soltar para a base.
- **Risco:** dependência do agregador (mitigar com Postiz Cloud homologado como segundo).

### Fase 3 — Escala (dezenas de projetos; US$ 147–200/mês de agregador)
- Upload-Post Advanced (75 marcas) ou dois fornecedores; YouTube e Meta podem ir para API direta (projeto Google e app Meta próprios — sem auditoria para contas próprias) para reduzir dependência.
- Pedir acesso de **parceiro do TikTok Shop** só se a API "Post Shoppable Video" estiver aberta para o Brasil e o volume de vídeos com produto justificar.
- **Pessoa:** continua criando contas (10–40 min por projeto) e aprovando por amostra. Para 40 projetos × 5 redes, 🧮 40 × 30 min ≈ **20 h de trabalho único** de criação de contas — trabalho de um assistente por uma semana, não um problema técnico.
- **Limite de volume por conta (💭):** 1–3/dia; crescer em **número de projetos/marcas reais**, não em posts por conta nem em contas clonadas.

### O que eu NÃO recomendo construir

| Não construir | Por quê |
|---|---|
| Criador automático de contas | Proibido nos termos de TikTok, Meta, YouTube e Pinterest; o detector existe (2 bilhões de contas bloqueadas pelo TikTok em 2024); um banimento derruba contas associadas — todos os projetos juntos. |
| "Aquecedor" de contas (robô que assiste/curte) | Automação proibida ("tricks designed to bypass our systems"); o "aquecimento" não tem base oficial. |
| Navegador antidetect, proxy, fazenda de celulares | Existem para esconder vínculo entre contas = comportamento inautêntico; custo mensal e risco altos para benefício zero dentro das regras. |
| Postagem por automação de navegador/app (cookies, cliques) | Viola os termos e quebra a cada atualização; o agregador auditado custa US$ 24/mês. |
| App próprio do TikTok para auditoria | A diretriz recusa "ferramenta para as contas que você gerencia"; sem auditoria só posta privado para até 5 usuários. |
| "Embaralhador" de vídeo para escapar do duplicado | O YouTube nomeia isso como violação ("technical manipulation … to bypass abuse detection"); Instagram e TikTok rebaixam não original. O dinheiro deve ir para variação **criativa** (que a fábrica já sabe fazer). |
| Postagem sem rótulo de IA "para não perder alcance" | Hoje é o contrário: sem rótulo a Meta tira da recomendação; o YouTube diz que o rótulo não reduz audiência. |

---

## O que não consegui confirmar (pendências para a próxima rodada)

1. Termos do **Kwai** e da **Shopee** (contas, automação) e se existe API de postagem em qualquer um dos dois.
2. **API de afiliado do TikTok Shop** ("Post Shoppable Video", 2026-07): regiões (Brasil?), quem aprova, limites.
3. Requisitos oficiais do **afiliado TikTok Shop no Brasil** (1.000 × 2.000 × 5.000 seguidores; CPF).
4. **Pinterest API v5**: níveis de acesso e se o acesso de teste publica público.
5. Texto atual dos **Termos do Instagram** (a página não abriu; frase confirmada só em cópias).
6. Limite de **portfólios empresariais** da Meta e de Páginas por portfólio (só blogs).
7. Se o **modo rascunho do TikTok** (`video.upload`) exige a mesma auditoria da postagem direta.
8. Se Postiz, Zernio, Blotato e Ayrshare repassam os rótulos de IA (só confirmado no Upload-Post).
9. Preço atual do **Publer** e se "Late/getlate" virou Zernio.
10. Doc de **webhook da Hotmart/Kiwify** e da **API de afiliados da Shopee** (parâmetros de origem).
11. Regras do TikTok para conta comercial × pessoal (músicas, link na bio, recompensas) — centrais de ajuda do TikTok não abriram nesta sessão.

---

## Fontes (acesso em 2026-12-11)

**TikTok**
- Termos de Serviço: https://www.tiktok.com/legal/page/row/terms-of-service/en
- Diretrizes — Integridade e autenticidade (2026-08-25/2026-09-24): https://www.tiktok.com/community-guidelines/en/integrity-authenticity
- Diretrizes — Contas e recursos: https://www.tiktok.com/community-guidelines/en/accounts-features
- Content Sharing Guidelines (2026-11-30): https://developers.tiktok.com/doc/content-sharing-guidelines
- Direct Post reference: https://developers.tiktok.com/doc/content-posting-api-reference-direct-post
- Photo Post reference: https://developers.tiktok.com/docs/en/content-posting-api-reference-photo-post
- Upload (rascunho): https://developers.tiktok.com/doc/content-posting-api-get-started-upload-content/
- Video Object (Display API): https://developers.tiktok.com/doc/tiktok-api-v2-video-object
- Newsroom — conteúdo de IA (2026-03-10 e 2026-07): https://newsroom.tiktok.com/tiktok-ssa-shares-more-ways-to-spot-shape-and-understand-ai-generated-content?lang=en-ZA · https://newsroom.tiktok.com/helping-people-spot-and-understand-aigc-on-tiktok?lang=en-150
- TikTok Shop Partner Center (títulos/trechos via busca): https://partner.tiktokshop.com/docv2/page/post-shoppable-video-202607 · https://partner.tiktokshop.com/docv2/page/add-showcase-products-202405 · https://partner.tiktokshop.com/docv2/page/affiliate-creator-api-overview
- Relatório AB 587 (spam bloqueado): https://oag.ca.gov/sites/default/files/TikTok%20California%20AB%20587%20Report%20%28Q3%20%26%20Q4%202025%29.pdf

**Meta**
- Termos do Facebook (2025-01-01): https://www.facebook.com/legal/terms
- Comportamento inautêntico (2025-12-12): https://transparency.meta.com/policies/community-standards/inauthentic-behavior/
- Termos do Instagram: https://help.instagram.com/581066165581870 (não abriu)
- Originalidade (2026-04-30): https://creators.instagram.com/blog/rewarding-original-creators-on-instagram
- Rótulo de perfil gerado por IA (2026-08-31): https://creators.instagram.com/blog/ai-generated-profile-label
- Rótulo de IA e recomendações (2026-12-02): https://techcrunch.com/2026/12/02/instagram-cracks-down-on-undisclosed-realistic-ai-generated-content/
- Content Publishing (Instagram): https://developers.facebook.com/docs/instagram-platform/content-publishing/
- Insights de mídia (Instagram): https://developers.facebook.com/docs/instagram-platform/reference/instagram-media/insights
- Reels Publishing (Facebook): https://developers.facebook.com/docs/video-api/guides/reels-publishing
- Threads posts: https://developers.facebook.com/docs/threads/posts
- Contas no mesmo aparelho (Instagram): https://help.instagram.com/iphone-app/1696686240613595

**Google/YouTube**
- Termos: https://www.youtube.com/static?template=terms
- Spam, práticas enganosas e golpes: https://support.google.com/youtube/answer/2801973
- Políticas de monetização (inautêntico/reutilizado): https://support.google.com/youtube/answer/1311392
- Divulgação de conteúdo alterado/sintético: https://support.google.com/youtube/answer/14328491
- Canais por conta Google: https://support.google.com/youtube/answer/3046356
- Cota da Data API: https://developers.google.com/youtube/v3/determine_quota_cost
- Histórico de revisões da Data API: https://developers.google.com/youtube/v3/revision_history
- Métricas da Analytics API: https://developers.google.com/youtube/analytics/metrics

**Outras redes e ferramentas**
- Pinterest — diretrizes (nov/2026): https://policy.pinterest.com/en/community-guidelines
- X API — preços: https://docs.x.com/x-api/getting-started/pricing
- Kwai developers (só título lido): https://developers.kwai.com/
- Postiz: https://github.com/gitroomhq/postiz-app · https://postiz.com/pricing
- Mixpost: https://github.com/inovector/mixpost
- Upload-Post: https://www.upload-post.com/pricing · https://www.upload-post.com/tiktok-api/ · https://docs.upload-post.com/guides/ai-content-labeling
- Zernio: https://zernio.com/pricing
- Blotato: https://www.blotato.com/pricing
- Ayrshare: https://www.ayrshare.com/pricing/
- Metricool: https://metricool.com/pricing/

**Publicidade**
- CONAR — Guia de Marketing e Publicidade por Influenciadores Digitais (2026): https://conar.wpenginepowered.com/wp-content/uploads/2026/05/260525_GUIA_INFLUENCIADORES_CONAR_v6.pdf
- FTC — Disclosures 101: https://www.ftc.gov/business-guidance/resources/disclosures-101-social-media-influencers

**Relatos (não oficiais, só para contexto):** guias brasileiros sobre afiliado TikTok Shop (viniensina.com.br, ghostshorts.com, shopify.com/br), blogs sobre portfólios da Meta (graphed.com, leadsie), TikTok "3 contas por aparelho" (blog.push.fm).
