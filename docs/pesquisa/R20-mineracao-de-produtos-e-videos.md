# R20 · Mineração de produtos e de vídeos para modelar (agente de inteligência)

**Data da pesquisa:** 11/12/2026 · **Quem fez:** pesquisa na web, só leitura, sem criar conta e sem mandar dado do projeto para fora.
**Legenda:** 📊 publicado (com endereço e data de acesso; todas as páginas foram abertas em 11/12/2026) · 🧮 calculado (conta mostrada) · 💭 estimativa (base dita).
**Câmbio usado nas contas:** US$ 1 = R$ 5,40 💭 (valor de referência, não consultado hoje; refaça a conta com o câmbio do dia antes de pagar).
**Não é parecer jurídico.** Onde um advogado precisa olhar está marcado com ⚖️.
**Limite desta pesquisa:** a cota de buscas da sessão acabou no meio do trabalho; alguns pontos ficaram sem confirmação e estão listados no fim ("O que não deu para confirmar").

---

## Resumo em 15 linhas

1. O TikTok Shop no Brasil fez 1 ano em maio/2026 com GMV diário médio 102× maior e afiliados ativos 46× mais numerosos que no início 📊 — é o canal certo para começar; Shopee vem logo atrás e tem a melhor API oficial de afiliado para o Brasil.
2. **Ferramenta paga para começar:** EchoTik (plano grátis; Pro US$ 29/mês, ~US$ 19 no anual) ou FastMoss pelo MCP/CLI (Basic US$ 16, Pro US$ 49) — as duas têm API/MCP, o que importa para o agente. Kalodata é a melhor em dado de vídeo, mas custa R$ 229,90/mês só para o Brasil (preço da App Store) e não mostra preço sem cadastro.
3. **Fontes oficiais e grátis que dão para automatizar já:** Shopee Affiliate Open API (ofertas, comissão, link curto, relatório de conversão), Mercado Livre `/trends/MLB` e `/highlights/MLB` (com token), YouTube Data API (10.000 unidades/dia), Creative Center do TikTok (Top Ads/Top Products, mais leitura manual que API).
4. **Não servem para o Brasil:** Meta Ad Library API (fora da UE só devolve anúncio político) e TikTok Commercial Content API (só Europa). TikTok Research API é só para academia sem fins comerciais.
5. Amazon PA-API 5 morreu (responde 403); o substituto Creators API exige conta de associado aprovada e vendas recentes (o número exato não foi confirmado na fonte da Amazon).
6. Google Trends: API oficial ainda em alfa com fila; `pytrends` foi arquivado em abril/2025. Para o agente, Trends fica manual ou por serviço pago.
7. **Raspar TikTok, Instagram e YouTube viola os termos das três redes** (texto citado na seção 3). O risco prático maior é bloqueio de IP/conta; processo judicial contra usuário pequeno é raro, mas existe contra empresas de raspagem.
8. Desenho de menor risco: API oficial e ferramenta agregadora primeiro; raspagem só por serviço terceirizado (Apify, ScrapeCreators, EnsembleData), nunca do IP da casa e nunca com a conta que posta.
9. "Antes de estourar" = aceleração de vendas (3 dias contra 7 anteriores) + criadores novos entrando + vídeos pequenos vendendo muito + produto novo + comissão boa. Proponho uma nota 0–100 programável (seção 4).
10. "Vídeo que vale modelar" = vendas atribuídas + fora da curva do perfil + compartilhamentos + formato que a nossa IA consegue refazer (pessoa falando de perto).
11. Analisar um vídeo de 30 s custa entre **US$ 0,001 e US$ 0,01** com Gemini Flash-Lite/Flash (vídeo + áudio direto), ou R$ 0 com faster-whisper local + modelo grátis. Custo de análise não é problema.
12. **Direito autoral:** ideia, método e estrutura não são protegidos (Lei 9.610/98, art. 8º; EUA 17 U.S.C. §102(b)). **Reaproveitar as imagens do vídeo de outra pessoa (mesmo trocando fundo e voz) é reprodução/adaptação e precisa de autorização** (art. 29). ⚖️
13. TikTok Shop pune "conteúdo não original" desde 15/09/2025 (pontos de violação, comissão congelada, até banimento) e exige 3 s de conteúdo dinâmico em vídeo comprável; marcas podem proibir IA nos seus programas.
14. Imagem limpa do produto: material do vendedor, amostra grátis, ou vídeo gerado a partir das fotos do anúncio — esta última precisa de rótulo de IA e não pode enganar sobre o produto.
15. **Custo mensal do agente:** R$ 0 (só fontes oficiais + yt-dlp + análise local), ~R$ 300 (EchoTik ou FastMoss + Apify pequeno + Gemini pago) ou ~R$ 1.500 (Kalodata Brasil + FastMoss Pro + serviço de dados social). Recomendo começar no nível R$ 0 por 2 semanas e subir para o de R$ 300 só quando a fila de sugestões provar que gera vídeo postado.

---

## 1. Ferramentas pagas de inteligência de TikTok Shop e de anúncios

### 1.1 O que cada uma mostra

| Ferramenta | Foco | O que mostra | Brasil | Preço mensal | API / exportação | Fonte e força |
|---|---|---|---|---|---|---|
| **Kalodata** | TikTok Shop | Produto, criador, vídeo, loja, live; GMV estimado por produto e por vídeo; 1.000 dias de histórico; "200 milhões de produtos, 250 milhões de criadores, 400 milhões de vídeos e lives" | **Sim**: há plano "Brazil Basic" | **R$ 229,90 Brazil Basic; R$ 599,90 Brazil Standard; R$ 399,90 US Basic; R$ 1.199,90 Professional** (compra dentro do app, App Store Brasil) 📊 | API não encontrada; exportação existe nos planos maiores (relato) | 📊 apps.apple.com/br/app/id6670308912 (11/12/2026); 📊 delzonic.com/blogs/kalodata-pricing-2026 (diz que o site exige cadastro para mostrar preço; teste de 7 dias sem cartão) |
| **FastMoss** | TikTok Shop | Ranking de mais vendidos e lançamentos, histórico de preço, criadores por venda/crescimento, contatos de criadores; "620 milhões de produtos, 380 milhões de criadores" | "20+ países e regiões" (Brasil não nomeado na página) | **MCP/CLI: Basic US$ 16 (500 créditos), Pro US$ 49 (1.800), Max US$ 109 (5.000)**; anual 15% menor 📊. Planos web: US$ 49/89/139 (relato de terceiros) | **Sim**: MCP e CLI em todos os planos; API REST "só Enterprise" | 📊 developers.fastmoss.com/mcp/pricing.html |
| **EchoTik** | TikTok Shop | Vendas em unidades, GMV estimado, tendência, criadores, lojas, lives; extensão de navegador; calculadora de taxas | Site em português; "todas as regiões em todos os planos" (relato); Brasil não confirmado na página oficial | **Grátis (50 buscas/dia, top 100); Basic US$ 13,90; Pro US$ 29 (US$ 19,10 no anual); Enterprise US$ 57 (US$ 29,10 no anual)** (relato) | **Data API oficial** com 100 chamadas grátis de teste, MCP e CLI 📊; exportação: Basic 100 itens/dia, Pro 2.000, Enterprise 60.000 produtos (relato) | 📊 echotik.live/pt; preços: delzonic.com/blogs/echotik-pricing-2026 (relato, de concorrente) |
| **Shoplus** | TikTok Shop | Produto, tendência, criador, loja | "8+ regiões" (relato) | US$ 29–49 (relatos divergentes) | Não encontrado | relato: smartscout.com/blog/tiktok-shop-analytics-tools (09/06/2026) |
| **Tabcut** | TikTok Shop | Produto, loja, categoria, live; GMV estimado | Não confirmado | US$ 48–59 (relatos divergentes); tem plano grátis | **API nos planos maiores** (relato) | relato: smartscout (09/06/2026), copyfy.io |
| **PiPiADS** | Anúncios TikTok/Facebook | Biblioteca de anúncios (relato de 50 milhões de anúncios TikTok), produto via anúncio | Filtro por país | Basic US$ 49, Advanced US$ 99, Enterprise US$ 900; anual ~30% menor; teste 500 créditos (relato) | Não encontrado | relato: affmaven.com/pipiads-pricing |
| **Minea** | Anúncios (Meta, TikTok, Pinterest) | Anúncios vencedores, lojas | Filtro por país | US$ 49–199; TikTok só no plano Premium (relato de concorrente) | Não encontrado | relato: trendtrack.io/blog-post/minea-pricing |
| **BigSpy** | Anúncios multi-rede | Biblioteca de anúncios | Sim (filtro) | De US$ 9 a US$ 149 conforme a fonte (divergente) | Não encontrado | relato: capterra.com/p/203036/BigSpy |
| **AdSpy** | Anúncios Facebook/Instagram | Busca por texto/comentário de anúncio | Sim (filtro) | US$ 149 (relato; Capterra diz "fale com o vendedor") | Não | relato |
| **Dropispy** | Anúncios Facebook | Biblioteca de anúncios | Sim (filtro) | Grátis limitado; US$ 29,90 (US$ 14,90 no anual) (relato) | Não | relato |

Observações:
- Nenhuma dessas ferramentas tem o GMV "real": todas **estimam** (o próprio site da EchoTik fala em "GMV estimado"). Use o número para **comparar** produtos entre si, não como faturamento verdadeiro.
- O preço da Kalodata é o da **App Store** (Apple cobra comissão; no site pode ser menor) 📊. 🧮 R$ 229,90 ÷ 5,40 = **~US$ 42,6/mês**, em linha com o "US$ 35,90 Brazil Basic" que um blog atribuiu à mesma loja (relato) — o preço em real da Apple embute imposto e câmbio.
- Ferramentas de "espiar anúncio" (PiPiADS, Minea, BigSpy, AdSpy, Dropispy) servem para **dropshipping com tráfego pago**, não para afiliado de TikTok Shop. Para o nosso caso (afiliado + vídeo orgânico), **não pagar nenhuma delas no começo** 💭 (base: o que vende no TikTok Shop vem de vídeo de afiliado, não de anúncio; o Creative Center já dá Top Ads de graça).

### 1.2 Qual é a melhor relação custo/benefício para começar

| Opção | Custo/mês | Nota (0–100) | Por quê |
|---|---|---|---|
| **EchoTik grátis → Pro** | US$ 0 → US$ 29 (~R$ 157) 🧮 29 × 5,40 | **82** | Tem plano grátis para testar o Brasil, tem API oficial e MCP (o agente lê sozinho), exportação diária grande no Pro. Fraqueza: dados de preço vêm de relato; confirmar o Brasil no seletor de mercado. |
| **FastMoss MCP Basic/Pro** | US$ 16–49 (~R$ 86–265) 🧮 | **78** | Preço oficial publicado, MCP pronto para agente, créditos claros por chamada. Fraqueza: Brasil não nomeado na página; REST só no Enterprise. |
| **Kalodata Brazil Basic** | R$ 229,90 | **70** | Melhor reputação em vídeo-que-vende e histórico longo; plano específico do Brasil. Fraqueza: sem API conhecida (agente teria de ler à mão ou por exportação), preço escondido atrás de cadastro. |
| Tabcut, Shoplus | US$ 29–59 | 50 | Sem vantagem clara e com dados de preço confusos. |
| Espiões de anúncio | US$ 29–149 | 25 | Fora do nosso modelo (afiliado orgânico). |

**Recomendação:** abrir o plano grátis da EchoTik (tarefa do dono, porque é conta) e o teste de 7 dias da Kalodata **na mesma semana**, olhar se o Brasil tem dado de vídeo com GMV atribuído, e só então assinar **uma** delas. Nota da recomendação: **80**.

---

## 2. Fontes gratuitas e oficiais

| Fonte | O que dá para puxar automaticamente | Limites | Custo | Brasil |
|---|---|---|---|---|
| **TikTok Creative Center** (Top Ads, Top Products, Trends: hashtags, músicas, criadores) | Leitura pelo site; **não há API pública oficial** do Creative Center. Top Products "mostra produtos mais destacados e de maior conversão por região, país e categoria" 📊 ads.tiktok.com/help/article/top-products. Top Ads ordena por alcance e CTR 📊. | "Não precisa de login, mas login libera todos os recursos" 📊 ads.tiktok.com/help/article/creative-tips (atualizada jul/2026). Top Products só no computador (relato). | Grátis | Há página em pt-BR; **lista de países do filtro não confirmada** |
| **TikTok Shop — API de afiliado (Partner Center)** | Buscar produtos com colaboração aberta por categoria, **comissão** e palavra-chave; buscar criadores por **GMV**, palavra-chave e perfil; gerar link de afiliado; ler pedidos de afiliado 📊 developers.tiktok.com/blog/2024-tiktok-shop-affiliate-apis-launch-developer-opportunity | Precisa registrar app no **TikTok Shop Partner Center** e o vendedor/criador autorizar (OAuth). Limites por app e por loja (relato). **A página não diz quais países** | Grátis | **Não confirmado para o Brasil** |
| **TikTok Shop Seller/Affiliate Center (tela)** | Marketplace de afiliados com ranking, comissão, amostra grátis | Manual (dentro da conta do criador) | Grátis | Sim |
| **TikTok Commercial Content API / Research API** | Biblioteca de anúncios (Commercial) e dados de pesquisa (Research) 📊 developers.tiktok.com/products/commercial-content-api | Commercial: dados **só da Europa** (relato de 2026); Research: só academia sem fins comerciais (relato) | Grátis | **Não serve** |
| **Shopee Affiliate Open API (Brasil)** | "Listas de ofertas Shopee, de marca e de produto; link curto; relatórios de conversão e validados" 📊 help.shopee.sg/10/article/191702-API-Access. Consulta `productOfferV2` (produto + comissão) por GraphQL em `open-api.affiliate.shopee.com.br/graphql`, assinatura HMAC-SHA256 (relato de SDKs e de ator da Apify) | Precisa ser afiliado aprovado em affiliate.shopee.com.br e pedir App ID/Secret; erro 10030 = limite de taxa (relato). Campos exatos (vendas, nota) **não confirmados** | Grátis | **Sim** |
| **Mercado Livre** | `/trends/MLB` (50 produtos mais buscados; por categoria `/trends/MLB/{categoria}`; atualização semanal) e `/highlights/MLB/...` (20 mais vendidos por categoria) (documentação oficial, lida via resumo de busca; a página recusou acesso direto) | Precisa de token de app (Bearer) | Grátis | **Sim** |
| **Amazon** | Best Sellers / Movers & Shakers: só pelo site. API: **PA-API 5 descontinuada — "chamadas agora devolvem HTTP 403"** 📊 affiliate-program.amazon.com/creatorsapi/docs/en-us/paapiv5-deprecation; sucessora é a **Creators API** | Creators API: conta de associado aprovada; exigência de vendas recentes (relatos falam em 10 vendas em 30 dias — **não confirmado na Amazon**) | Grátis | amazon.com.br tem programa de associados; Creators API no Brasil não confirmada |
| **Google Trends** | API oficial **em alfa**, com fila de candidatos, janela de 5 anos 📊 developers.google.com/search/apis/trends | `pytrends` **arquivado em 17/04/2025** 📊 github.com/GeneralMills/pytrends | Grátis (se aprovado) | Sim |
| **Meta Ad Library API** (`ads_archive`) | Anúncios por palavra/anunciante | **"Anúncios que não alcançaram nenhum lugar da UE só voltam se forem sobre temas sociais, eleições ou política"** 📊 developers.facebook.com/docs/graph-api/reference/ads_archive | Grátis | **Não serve para anúncio comercial no Brasil** (a biblioteca pelo site continua útil manualmente) |
| **YouTube Data API v3** | Busca, dados de vídeo e canal (visualizações, curtidas, comentários) | **10.000 unidades/dia**; `search.list` tem cota separada de **100 chamadas/dia**; `videos.list` e `channels.list` custam 1 unidade 📊 developers.google.com/youtube/v3/determine_quota_cost | Grátis | Sim |
| **Pinterest Trends** | Existe endpoint de tendências na API v5 (relato); a página oficial não carregou | Não confirmado | Grátis | Não confirmado |

**Conclusão prática:** para o Brasil, as **três fontes oficiais que valem automatizar já** são Shopee Affiliate Open API, Mercado Livre (trends/highlights) e YouTube Data API. A API de afiliado do TikTok Shop é a mais valiosa, mas precisa confirmar se abre para o Brasil e exige registro como desenvolvedor no Partner Center (tarefa do dono).

---

## 3. Raspagem e baixadores

### 3.1 Ferramentas

| Ferramenta | O que faz | Números | Situação |
|---|---|---|---|
| **yt-dlp** (já no projeto, SPEC-010) | Baixa vídeo e lê métricas de milhares de sites | 214,7 mil estrelas, licença Unlicense; YouTube exige motor de JavaScript (Deno recomendado) para formatos completos 📊 github.com/yt-dlp/yt-dlp | Ativo (versão estável ~mensal) |
| **TikTok-Api** (davidteather) | Lê TikTok sem API oficial | 6,8 mil estrelas, MIT; precisa Playwright e `ms_token` tirado do cookie; erro `EmptyResponseException` = TikTok bloqueou como robô, "pode exigir proxy" 📊 github.com/davidteather/TikTok-Api | Funciona com atrito |
| **Douyin_TikTok_Download_API** (Evil0ctal) | API própria para TikTok/Douyin: posts, autores, comentários, sons, busca; baixa sem marca d'água; MCP para agentes | 21,9 mil estrelas, Apache-2.0; medições datadas de 02/11/2026; **busca do TikTok recusa visitante e exige login importado** 📊 github.com/Evil0ctal/Douyin_TikTok_Download_API | Ativo |
| **instaloader** | Baixa Instagram | 14,1 mil estrelas, MIT; usa cookie de login; "use por sua conta e risco" 📊 github.com/instaloader/instaloader | Ativo, mas Instagram costuma exigir login |
| **faster-whisper** | Transcrição local | 27,4 mil estrelas, MIT; até 4× mais rápido que o Whisper original; int8 na CPU 📊 github.com/SYSTRAN/faster-whisper | Ativo |
| **pytrends** | Google Trends | Arquivado em 17/04/2025 📊 | **Morto** |

### 3.2 Serviços de dados (raspagem terceirizada)

| Serviço | Preço | Observação |
|---|---|---|
| **Apify — TikTok Scraper (clockworks)** | **a partir de US$ 1,70 por 1.000 resultados**; baixar vídeo e transcrição são cobrados à parte; nota 4,76; 425 mil usuários 📊 apify.com/clockworks/tiktok-scraper | Campos: `playCount`, `diggCount`, `shareCount`, música |
| **Apify — Instagram Reel Scraper** | a partir de US$ 1,00/1.000; US$ 2,60/1.000 no plano grátis e US$ 2,30 no Starter 📊 apify.com/apify/instagram-reel-scraper | `videoPlayCount`, curtidas, comentários, música, link do mp4 |
| **Apify — TikTok Shop (locaihost)** | US$ 1/1.000 produtos (até US$ 0,55 no Business); `soldCount`, `soldLast7Days` 📊 apify.com/locaihost/tiktok-shop | **Brasil não suportado** ("Japão, México e Brasil": o ator tenta uma vez e avisa) 📊 |
| **ScrapeCreators** | Grátis 100 créditos; **US$ 47 = 25.000 créditos (US$ 1,88/1.000)**; US$ 497 = 500.000 (US$ 0,99/1.000); créditos não vencem; tem API de TikTok Shop 📊 scrapecreators.com | 1 crédito ≈ 1 pedido |
| **EnsembleData** | Teste 50 unidades/dia; **Wood US$ 100 (1.500 unidades/dia)**, Bronze US$ 200 (5.000), Silver US$ 400, Gold US$ 800, Platinum US$ 1.400 📊 ensembledata.com/pricing | 1 unidade = 10 posts de um perfil ou 20 posts de uma hashtag |
| **Bright Data — Web Scraper API** | **US$ 1,50/1.000 registros** sob demanda; 5.000 registros/mês grátis; Scale US$ 499 📊 brightdata.com/pricing/web-scraper | Venceu a Meta em 2024 (ver abaixo) |

### 3.3 O que viola os termos de uso — texto das regras

- **TikTok** (Termos, versão de 01/12/2025; no Brasil regidos pela lei brasileira) 📊 tiktok.com/legal/page/row/terms-of-service/en:
  - Proibido "*use automated scripts to collect information from or otherwise interact with the Services*" e "*bypass any measures we may use to prevent or restrict access to the Services*".
  - Conteúdo do TikTok "*may not be downloaded, copied, reproduced, distributed, transmitted, broadcast, displayed*" fora do que os termos permitem; licença "*solely for your personal, non-commercial use*".
  - Usuários podem "*extract all or any portion of User Content created by another user*" — **só pelas funções do próprio aplicativo** (Dueto, Costura), não por download externo (paráfrase do resto da cláusula).
- **YouTube** (Termos em vigor desde 05/01/2022) 📊 youtube.com/static?template=terms: proibido "*acessar, reproduzir, fazer download, distribuir, transmitir, exibir, vender, licenciar, alterar*" sem autorização expressa, e proibido "*acessar o Serviço usando qualquer meio automatizado (como robôs, botnets ou scrapers)*", exceto buscadores públicos que respeitem o robots.txt.
- **Instagram/Meta**: a página dos termos não carregou nesta pesquisa. O tribunal federal da Califórnia (caso *Meta v. Bright Data*, 23/01/2024) leu os termos de Facebook e Instagram como proibindo **"só a raspagem logada, não a deslogada"**; a Meta desistiu do recurso (relato: TechCrunch 24/01/2024, MediaPost). Decisão de primeira instância nos EUA, **não vale como precedente no Brasil**. ⚖️

**Risco prático (em ordem de probabilidade):**
1. **Bloqueio do IP** (captcha, "não sou robô") — atinge a casa do dono, inclusive o uso pessoal (já dito na SPEC-010). Alto.
2. **Bloqueio ou banimento da conta** usada com cookie para raspar — alto, se for a mesma conta que posta, o prejuízo é o negócio inteiro.
3. **Perda de comissão/conta de afiliado** se o vídeo republicado for detectado como não original (seção 6). Médio-alto.
4. **Ação judicial**: rara contra usuário pequeno; as redes processam empresas de raspagem (Meta v. Bright Data; X v. Bright Data). Baixo, mas não zero. ⚖️

**Desenho de menor risco (recomendado):**
1. API oficial e ferramentas agregadoras primeiro (Shopee, Mercado Livre, YouTube Data API, EchoTik/FastMoss/Kalodata).
2. Raspagem de redes **só por serviço terceirizado** (Apify/ScrapeCreators/EnsembleData): o risco de bloqueio fica com a infraestrutura deles, não com o IP de casa.
3. **Nunca** usar a conta de postagem (nem cookie dela) para raspar; se um dia precisar de login, conta separada, sem vínculo de e-mail/telefone com as de postagem.
4. Baixar vídeo inteiro **só** quando ele for virar referência de estudo (SPEC-010), com limite de quantidade; para pontuar, basta métrica.
5. Guardar só o necessário de dados de criadores (LGPD), com caminho de apagar (já existe na SPEC-010).

---

## 4. Como detectar produto "antes de estourar" e vídeo que vale modelar

### 4.1 Sinais que os operadores usam (relato de ferramentas e guias; sem número oficial)

- **Aceleração**: vendas dos últimos 3 dias contra a média dos 7 anteriores. Vender muito não basta; tem de estar **subindo**.
- **Criadores novos**: quantos afiliados começaram a postar o produto nos últimos 7 dias. Muito criador novo = onda chegando; criador demais = saturado.
- **Vídeo pequeno vendendo muito**: vídeo com poucas visualizações e GMV alto = o produto vende sozinho (alta conversão), não depende de criador famoso.
- **Produto novo** (listado há menos de 30–60 dias).
- **Preço e comissão**: preço de impulso (no Brasil, R$ 30–150 💭 base: categorias campeãs do 1º ano — body splash, panelas, garrafa térmica, fone — estão nessa faixa 📊 newsroom.tiktok.com, 04/06/2026) e comissão ≥ 10%.
- **Avaliação** ≥ 4,5 com volume de avaliações crescendo; **estoque** (produto que some não serve).
- **Sazonalidade**: Dia das Mães, Black Friday, volta às aulas, verão; cruzar com Google Trends/Mercado Livre trends.
- **Confirmação em outra fonte**: o mesmo item subindo em Shopee/Mercado Livre = demanda real, não um vídeo só.

### 4.2 Nota "produto antes de estourar" (0–100) — pronta para programar

Cada item vira 0–1 e multiplica pelo peso. `p(x)` = percentil de x entre os produtos da mesma categoria no mesmo dia (0 a 1), o que torna a nota comparável sem precisar de GMV real.

| Componente | Peso | Fórmula | Fonte do dado |
|---|---|---|---|
| Aceleração | 25 | `a = vendas_3d/3 ÷ max(vendas_7d_anteriores/7, 1)`; nota = `min(log2(a)/3, 1)` se a > 1, senão 0 (8× = nota cheia) | série diária de vendas (EchoTik/FastMoss/Kalodata, ou `soldCount` guardado dia a dia) |
| Criadores novos | 15 | `p(criadores_novos_7d)` | ferramenta paga ou API de afiliado |
| Conversão por vídeo | 15 | `p(GMV_dos_vídeos ÷ visualizações_dos_vídeos)` | ferramenta paga |
| Produto novo | 10 | 1 se < 30 dias; 0,5 se < 90; 0 depois | data de listagem / `trackedSince` |
| Economia para afiliado | 15 | `p(preço × comissão%)` × (1 se preço entre R$ 30 e R$ 150, senão 0,6) | Shopee API, API afiliado TikTok |
| Qualidade | 10 | `(nota−4)/1` limitado 0–1, × (1 se ≥ 50 avaliações) | página do produto |
| Saturação (inversa) | 10 | `1 − p(total_de_criadores)` | ferramenta paga |
| **Bônus de confirmação** | +5 | sobe também em Shopee/Mercado Livre/Google Trends | APIs oficiais |
| **Corte** | — | zera: categoria proibida, saúde/promessa médica, marca que proíbe IA, sem estoque | regras + lista manual |

Leitura: **≥ 70 = "entrar já"**, 50–69 = "observar", < 50 = ignorar. Os pesos são um palpite inicial 💭 (base: sinais acima); depois de 60 dias, recalibrar com o que de fato vendeu nos nossos vídeos (regressão simples, ou só ajustar à mão).

**Sem ferramenta paga** (nível R$ 0), a nota usa só: aceleração da posição no ranking Shopee/Mercado Livre (posição de hoje contra a de 7 dias atrás), comissão Shopee, preço, avaliação e confirmação. Fica pior, mas funciona.

### 4.3 Nota "vídeo que vale modelar" (0–100)

| Componente | Peso | Fórmula |
|---|---|---|
| Vendas atribuídas | 25 | `p(GMV_do_vídeo)` (só com ferramenta paga; sem ela, peso vai para "fora da curva") |
| Fora da curva do perfil | 20 | `min(log2(views ÷ mediana_do_perfil)/3, 1)` — é a pontuação que a SPEC-010 já calcula |
| Engajamento de intenção | 15 | `p(compartilhamentos/views)` × 0,6 + `p(salvamentos/views)` × 0,4 (compartilhar e salvar dizem mais que curtir) |
| Curtidas/visualizações | 5 | `p(curtidas/views)` |
| Idade | 10 | 1 se 3–21 dias (provado e ainda atual); 0,5 se 22–60; 0,2 depois; 0 se < 48 h (ainda não provou) |
| Retenção estimada | 10 | sem dado público; aproximar por `comentários/views` e por duração (vídeo de 20–40 s com views altas sugere retenção boa) 💭 |
| **Reprodutível pela nossa IA** | 15 | 1 = pessoa falando de perto/mostrando produto na mão; 0,6 = produto em cena simples; 0,2 = muitos cortes, rua, multidão, efeito pesado. Vem da análise automática (seção 5) |
| **Corte** | — | zera se o "segredo" do vídeo é a pessoa famosa, a voz dela ou uma imagem que não temos como refazer |

---

## 5. Análise automática de um vídeo vencedor

### 5.1 O que extrair

1. **Transcrição** com tempo (palavra por palavra).
2. **Gancho**: o que é dito e mostrado nos 3 primeiros segundos; tipo (pergunta, choque, resultado antes, dor, "POV").
3. **Estrutura**: gancho → demonstração → prova (antes/depois, reação, número) → chamada (link, carrinho laranja, "corre"). Com o segundo de cada parte.
4. **Texto na tela** (OCR) e legenda.
5. **Música/efeito** (som original ou do catálogo; a música da biblioteca do TikTok pode ser reutilizada lá dentro).
6. **Duração, número de cortes, ritmo** (cortes por 10 s).
7. **Enquadramento**: rosto de perto, meio corpo, mão + produto, tela; cenário; luz.
8. **Nota de reprodutibilidade** (alimenta a seção 4.3) e **roteiro-modelo** reescrito com palavras novas.

### 5.2 Como fazer barato

- **Opção A (recomendada): Gemini lendo o vídeo inteiro de uma vez** (imagem + áudio). A Google conta **~100 tokens por segundo de vídeo** (quadros a 1 por segundo + áudio a 32 tokens/s) e aceita endereço público do YouTube direto (prévia grátis; 8 h/dia no plano grátis) 📊 aistudio.google.com/docs/video-understanding.
  Preços por milhão de tokens 📊 aistudio.google.com/docs/pricing: Gemini 2.5 Flash-Lite US$ 0,10 entrada / US$ 0,40 saída; Gemini 3.1 Flash-Lite US$ 0,25 / US$ 1,50 (áudio US$ 0,50); Gemini 3.6/3.8 Flash US$ 0,75 / US$ 3,75 até 31/12/2026 (dobra em 01/01/2027). Lote (batch) custa ~metade. Há plano grátis para esses modelos, **mas no plano grátis a Google pode usar os dados para melhorar produtos** 📊 — aceitável para vídeo público de terceiro; **nunca** para o vídeo do próprio dono.
- **Opção B: local e grátis**: ffmpeg corta quadros (1 por segundo + detecção de corte), **faster-whisper** transcreve na CPU com int8 📊, OCR local, e um modelo de linguagem barato junta tudo. Mais lento nesta máquina fraca.
- **Transcrição paga avulsa** 📊 developers.openai.com/api/docs/pricing: gpt-4o-mini-transcribe **US$ 0,003/min**; Whisper US$ 0,006/min.

### 5.3 Custo por vídeo analisado (vídeo de 30 s)

🧮 Entrada: 30 s × 100 tokens = 3.000 tokens de vídeo + 1.000 de instruções = 4.000. Saída: ~1.500 tokens (ficha em JSON).
- Gemini 2.5 Flash-Lite: 4.000 × 0,10/1M + 1.500 × 0,40/1M = 0,0004 + 0,0006 = **US$ 0,001** (~R$ 0,005).
- Gemini 3.1 Flash-Lite: 4.000 × 0,25/1M + 1.500 × 1,50/1M = 0,001 + 0,00225 = **US$ 0,0033** (~R$ 0,02).
- Gemini 3.6 Flash: 4.000 × 0,75/1M + 1.500 × 3,75/1M = 0,003 + 0,0056 = **US$ 0,0086** (~R$ 0,05).
- Transcrição separada (se usar): 0,5 min × 0,003 = US$ 0,0015.
- **1.000 vídeos/mês com 3.1 Flash-Lite ≈ US$ 3,30 (~R$ 18)** 🧮. Análise não é gargalo de custo.

Recomendação: **Gemini 3.1 Flash-Lite** para triagem de todos os vídeos e **Flash** só para os 10% melhores (ficha completa + roteiro-modelo). Nota: 85. Antes de rodar em volume, fazer o menor teste útil (20 vídeos, teto US$ 0,50) e comparar com a leitura humana de 5 deles.

---

## 6. Direitos autorais e "modelagem"

### 6.1 O que a lei diz (texto citado)

**Brasil — Lei 9.610/98** 📊 planalto.gov.br/ccivil_03/leis/l9610.htm:
- Protege "*as obras audiovisuais, sonorizadas ou não*" (art. 7º, VI) e as fotográficas (art. 7º, VII).
- **Não protege** "*as idéias, procedimentos normativos, sistemas, métodos, projetos ou conceitos matemáticos como tais*" (art. 8º, I), "*os esquemas, planos ou regras para realizar atos mentais, jogos ou negócios*" (art. 8º, II) e "*o aproveitamento industrial ou comercial das idéias contidas nas obras*" (art. 8º, VII). O STJ (caso "Orelhão Amigo", 3ª Turma) afirmou que materializar uma ideia não a torna protegida (relato: Migalhas).
- **Precisa de autorização prévia e expressa**: "*a reprodução parcial ou integral*" e "*a adaptação, o arranjo musical e quaisquer outras transformações*" (art. 29, I e III).
- Exceções estreitas: "pequenos trechos" (art. 46, VIII — com condições: não pode ser o objetivo principal da obra nova nem prejudicar a exploração da original) e paródias/paráfrases que não sejam "*verdadeiras reproduções*" (art. 47).
- O autor tem direito moral à integridade da obra, "*opondo-se a quaisquer modificações*" (art. 24, IV).

**EUA — 17 U.S.C.** 📊 copyright.gov/title17/92chap1.html:
- §102(b): a proteção **não** se estende a "*any idea, procedure, process, system, method of operation, concept, principle, or discovery*".
- §101: obra derivada é qualquer forma em que a obra seja "*recast, transformed, or adapted*" — fazer obra derivada é direito exclusivo do autor. O "fair use" americano é análise caso a caso e fraco para uso comercial que substitui o original. ⚖️

### 6.2 O que isso significa para nós

| O que a fábrica faz | Situação | Risco |
|---|---|---|
| Recriar a **ideia/estrutura** (gancho → demonstração → prova → chamada), com roteiro reescrito, personagem, cenário e voz novos, e imagens **nossas** | Ideia e método não são protegidos (art. 8º; §102(b)) | **Baixo** — desde que o texto não seja cópia literal e não imite pessoa real |
| Copiar a **fala palavra por palavra** | Texto é expressão; reprodução | Médio — reescrever sempre |
| **Manter as cenas do vídeo original** (ex.: as mãos e o produto filmados por outra pessoa) e trocar fundo e voz | **Reprodução parcial + transformação** (art. 29, I e III); obra derivada nos EUA | **Alto** — precisa de autorização do autor do vídeo. Além disso cai em "conteúdo não original" das redes |
| Usar **fotos do anúncio** do vendedor para gerar vídeo | Fotos são obras (art. 7º, VII); o vendedor costuma autorizar uso promocional para afiliados, mas isso depende dos termos de cada programa | Médio-baixo — confirmar nos termos do programa ⚖️ |
| Personagem parecido com pessoa real / voz clonada de criador | Direito de imagem e de voz (fora da Lei 9.610; Código Civil e jurisprudência — **não verificado nesta pesquisa**) | **Alto** ⚖️ |

**Ponto de atenção para a visão do produto:** a VISAO-DO-DONO fala em "trocar personagem, roupa, voz, cenário, objeto" em vídeos de especialistas. Quando o vídeo final **ainda contém pixels do vídeo de terceiro** (movimento, cenas, produto na mão do outro), juridicamente é **adaptação de obra alheia**, não modelagem de ideia. Para publicar, o caminho limpo é: o vídeo de terceiro serve de **referência de estrutura** (e, no máximo, de guia de movimento numa etapa interna), e o vídeo publicado é gerado do zero com nossos personagens e imagens próprias do produto. ⚖️ Um advogado deve dizer se usar o vídeo de terceiro como "guia de movimento" (sem pixels dele no resultado) é seguro — é zona cinzenta.

### 6.3 Regras das redes sobre conteúdo não original

- **TikTok (Diretrizes da Comunidade):** "*Content is also ineligible for the FYF if it includes unoriginal or reused material without anything new*" e exige rótulo em conteúdo de IA "*that shows realistic-looking scenes or people*" 📊 tiktok.com/community-guidelines/en/integrity-authenticity.
- **TikTok Shop — Conteúdo não original (desde 15/09/2025)** (relato fiel de texto do TikTok, BigSeller): definição "*any video, livestream, or clip that doesn't showcase your own unique creativity*"; exemplos: repostar avaliação por dueto/costura sem comentário, **copiar o conteúdo de outro criador passo a passo sem novidade**, juntar conteúdo alheio sem permissão; "*Filters, overlays, or edits don't make reused content original*". Punição: pontos de violação, **comissão congelada**, menos alcance, suspensão ou remoção. Outro relato: 6 violações iguais em 90 dias = perda imediata de permissão de e-commerce (ppc.land).
- **TikTok Shop — Requisitos de vídeo/LIVE de qualidade** (Academy dos EUA, maio/2026, relato ppc.land 08/06/2026): vídeo comprável precisa de **pelo menos 3 s de conteúdo dinâmico**, sem imagem parada ou laço; proibido sobrepor print da página do produto; vozes de IA e áudio pré-gravado proibidos nas **LIVEs** (o alcance para vídeos curtos é ambíguo no relato). **Confirmar a versão brasileira na Academy do Brasil.**
- **Marcas** podem proibir IA nos seus programas de afiliado (relato: SharkNinja). Checar antes de produzir para uma marca.
- **Instagram (abril/2026):** quando há posts idênticos, recomenda só o original; contas que principalmente repostam ficam **inelegíveis para recomendação**; borda, marca d'água ou crédito na legenda **não** tornam o conteúdo original 📊 creators.instagram.com/recommendations-and-originality (relato complementar: Tubefilter, PetaPixel 30/04/2026).
- **YouTube (desde 15/07/2025):** política de "conteúdo inautêntico" (produção em massa e repetitiva) tira o canal inteiro do Programa de Parcerias; conteúdo reutilizado só é monetizável com "diferença significativa" para o original 📊 support.google.com/youtube/answer/1311392.

**Leitura para o projeto:** além do direito autoral, **produzir em massa com estrutura idêntica** é risco de "inautêntico/repetitivo" (YouTube) e de "conteúdo não interativo" no TikTok Shop (relato: 5+ vídeos assim em 7 dias podem gerar restrição). O agente deve **variar** gancho, cenário e personagem entre vídeos do mesmo produto.

### 6.4 Imagens limpas do produto (por ordem de preferência)

1. **Amostra grátis do programa de afiliados** do TikTok Shop (o vendedor envia; filmar o produto real = imagem nossa). Melhor opção para pessoa real; para a fábrica, serve para fotografar o produto e gerar a ficha do objeto. Disponibilidade no Brasil e regras de elegibilidade: **não confirmadas nesta pesquisa**.
2. **Material do vendedor/fornecedor** (pacote de mídia, fotos e vídeos oficiais) com autorização por escrito ou prevista nos termos da colaboração.
3. **Vídeo gerado a partir das fotos do anúncio**: tecnicamente é o que a fábrica faz melhor. Regras: rótulo de IA (TikTok exige para cena realista), não pode mostrar o produto diferente do real nem prometer o que ele não faz, e precisa de ≥ 3 s de movimento real (não imagem parada). ⚖️ Confirmar nos termos do TikTok Shop Brasil e da Shopee se o afiliado pode usar as fotos do anúncio em vídeo gerado.
4. **Nunca**: recortar o produto do vídeo de outro criador.

**Onde o advogado precisa olhar ⚖️:** (a) se "guia de movimento" a partir de vídeo de terceiro sem pixels no resultado é adaptação; (b) termos de uso das fotos do vendedor para afiliados (TikTok Shop BR, Shopee BR); (c) direito de imagem/voz para personagens sintéticos parecidos com pessoas reais; (d) regras de publicidade (CDC e CONAR sobre publicidade de influenciador e rótulo de IA) — não pesquisadas aqui; (e) LGPD para o banco de criadores.

---

## 7. Desenho recomendado do agente de inteligência

### 7.1 Fontes por ordem de prioridade

1. **Shopee Affiliate Open API (BR)** — ofertas, comissão, link de afiliado. Oficial, grátis.
2. **Ferramenta de TikTok Shop com API/MCP** (EchoTik ou FastMoss; Kalodata se ganhar no teste) — produtos, vídeos que vendem, criadores, série de vendas.
3. **API de afiliado do TikTok Shop** (quando confirmada para o Brasil) — produtos com colaboração aberta + comissão + link.
4. **Mercado Livre** `/trends/MLB` e `/highlights/MLB` — confirmação de demanda.
5. **YouTube Data API** — Shorts e canais por nicho (métricas oficiais).
6. **TikTok Creative Center** — leitura semanal (Top Products, Top Ads, hashtags, músicas); semiautomático.
7. **Serviço terceirizado de dados sociais** (Apify / ScrapeCreators) — métricas de perfis e vídeos do TikTok/Instagram que a ferramenta paga não cobre.
8. **yt-dlp (SPEC-010)** — só para baixar o vídeo escolhido como referência.

### 7.2 Frequência

| O quê | Frequência | Por quê |
|---|---|---|
| Ranking de produtos (Shopee, ferramenta TikTok Shop, ML) | 1× por dia (madrugada) | Aceleração precisa de série diária |
| Produtos em observação (nota 50–69) | 2× por dia | Pegar a virada |
| Perfis acompanhados (métricas) | 1× por dia | Fora da curva e idade |
| Creative Center / Google Trends | 1× por semana | Muda devagar |
| Análise de vídeo (seção 5) | Sob demanda, só para os 50 melhores do dia | Custo e tempo |

### 7.3 Banco de dados (SQLite local, no mesmo `dados/`)

- `produtos` (id, plataforma, id_externo, título, categoria, preço, comissão_%, nota, nº_avaliações, data_listagem, link_afiliado, loja, bloqueado_motivo)
- `produto_fotos_diarias` (produto, dia, vendas_acumuladas, posição_ranking, nº_criadores, nº_vídeos, GMV_estimado, fonte)
- `videos` (já existe `videos_minerados` da SPEC-010; acrescentar produto_ligado, GMV_atribuído, compartilhamentos, salvamentos)
- `video_fotos_diarias` (vídeo, dia, views, curtidas, compartilhamentos, comentários)
- `criadores` (perfil, plataforma, seguidores, nicho; dados mínimos por LGPD)
- `analises` (vídeo, transcrição, gancho, estrutura com tempos, texto na tela, música, enquadramento, nota_reprodutível, roteiro_modelo, modelo_usado, custo)
- `sinais` (produto ou vídeo, tipo, valor, dia, fonte, classe de evidência)
- `sugestoes` (a fila; ver abaixo) com estado: nova → aceita → em produção → postada → resultado

Toda linha guarda **fonte, data e classe de evidência** (oficial / estimado por ferramenta / raspado), seguindo a regra de evidência honesta do projeto.

### 7.4 Saída: "fila de sugestões" no painel

Cada cartão:
- **Produto** (foto, preço, comissão, link de afiliado, nota "antes de estourar" e os 3 sinais que mais pesaram).
- **3 vídeos de referência** (nota "vale modelar", gancho transcrito, estrutura em segundos), marcados "terceiros — só estudo".
- **Formato recomendado** (ex.: "pessoa de perto, 25 s, gancho de dor, demonstração com produto na mão, prova antes/depois, chamada para o carrinho").
- **Origem da imagem do produto** (amostra / mídia do vendedor / gerar das fotos) e alertas (marca proíbe IA? categoria sensível?).
- **Custo estimado** (análise + geração, com o preço por minuto do catálogo atual) e **ganho estimado** 💭: `views_esperadas × taxa_de_conversão × preço × comissão`. Exemplo 🧮: 20.000 views × 0,1% × R$ 60 × 12% = **R$ 14,40 por vídeo** — mostrar sempre como faixa e com o rótulo "estimativa", porque a conversão real só se sabe depois de postar.
- **Proposta de projeto novo** quando aparecem ≥ 3 produtos fortes no mesmo nicho sem projeto aberto ("Projeto sugerido: cozinha prática — 5 produtos, 12 vídeos de referência").

### 7.5 Custo mensal em três níveis

| Nível | O que entra | Custo 🧮 | O que entrega |
|---|---|---|---|
| **R$ 0** | Shopee API, Mercado Livre API, YouTube Data API, Creative Center (manual semanal), EchoTik grátis (50 buscas/dia), yt-dlp, faster-whisper local, Gemini plano grátis (só vídeo público) | R$ 0 | Fila de **produtos** Shopee/ML com aceleração por ranking e comissão; vídeos de referência só de perfis que o dono cadastrar + YouTube; **sem GMV por vídeo do TikTok Shop**. Bom para provar o fluxo. |
| **até R$ 300** | Nível 0 + **EchoTik Pro anual** (US$ 19,10 ≈ R$ 103) **ou** FastMoss MCP Basic (US$ 16 ≈ R$ 86) + **Apify** ~US$ 30 (≈ 17 mil resultados TikTok a US$ 1,70/mil ≈ R$ 162) + Gemini pago ~US$ 3 (R$ 16) | 103 + 162 + 16 = **~R$ 281** | Série diária de produtos do TikTok Shop, criadores novos, vídeos com venda estimada, métricas de perfis TikTok/Instagram sem usar o IP de casa, análise automática dos 50 melhores/dia. **Recomendado depois do teste.** |
| **até R$ 1.500** | Kalodata Brazil Basic (R$ 229,90) + FastMoss MCP Pro (US$ 49 ≈ R$ 265) + ScrapeCreators US$ 47 (R$ 254) + EnsembleData Wood US$ 100 (R$ 540) + Gemini Flash ~US$ 15 (R$ 81) | 230 + 265 + 254 + 540 + 81 = **~R$ 1.370** | Duas fontes de TikTok Shop cruzadas (menos erro de estimativa), EUA junto com Brasil, ~45 mil chamadas sociais/mês, análise completa com Flash. Só vale quando houver vários projetos rodando e receita para pagar. |

(Preços de terceiros variam; todas as linhas acima viram **pedido de aprovação** antes da assinatura, pela regra de dinheiro do projeto.)

### 7.6 O que pegar pronto e o que construir

**Pegar pronto:**
- `yt-dlp` (já no projeto) para baixar a referência escolhida.
- `faster-whisper` (MIT) para transcrição local.
- MCP/CLI da **EchoTik** ou **FastMoss** como "provedor" de dados de TikTok Shop (entra pelo catálogo, como manda a regra do código).
- Atores da **Apify** (TikTok, Instagram Reels) chamados por API, como provedor terceirizado.
- `Douyin_TikTok_Download_API` (Apache-2.0) **só como referência de código** — rodar ele aqui significaria raspar do IP de casa e, para busca, com login; não recomendado.
- SDKs comunitários da Shopee Affiliate Open API (vários em GitHub; escolher um com licença aberta) ou escrever o cliente GraphQL (é pequeno).

**Construir (é o nosso diferencial):**
- Coletor diário que **guarda série histórica** (hoje a SPEC-010 só guarda a última foto) — sem série não existe "aceleração".
- As duas notas (seções 4.2 e 4.3), com pesos em arquivo de configuração e recalibragem pelos resultados reais.
- A ficha de análise de vídeo (seção 5) ligada à receita de geração: o "roteiro-modelo" vira entrada direta da fábrica.
- A fila de sugestões no painel e o funil "sugestão → vídeo → postagem → resultado", que é o que ensina o agente.
- Travas: categoria proibida, marca que proíbe IA, limite de vídeos parecidos por semana por conta, rótulo de IA ligado por padrão.

---

## O que não deu para confirmar (dito com todas as letras)

- Se a **API de afiliado do TikTok Shop** está aberta para o **Brasil** (a página oficial não lista países).
- Se o filtro de região do **Creative Center** (Top Products/Top Ads) inclui o Brasil.
- **Preços oficiais** de Kalodata no site (exige cadastro; usei a App Store), EchoTik, Shoplus, Tabcut, PiPiADS, Minea, BigSpy, AdSpy e Dropispy (usei relatos de terceiros, vários de concorrentes).
- Se a EchoTik e a FastMoss cobrem o Brasil com **GMV por vídeo** (precisa abrir o plano grátis/teste).
- Campos exatos do `productOfferV2` da Shopee (vendas, nota, preço mínimo) e limites de taxa.
- Exigência de vendas da **Amazon Creators API** e se vale para a Amazon Brasil.
- Texto atual dos termos do **Instagram** sobre coleta automatizada (página não carregou).
- Regras do **TikTok Shop Brasil** sobre amostra grátis, uso de fotos do vendedor por afiliados e vídeo gerado por IA (a Academy brasileira não carregou; usei relatos dos EUA).
- **Pinterest Trends API** (página oficial não carregou).
- Direito de imagem/voz (Código Civil), CDC e CONAR: não pesquisados.
- A cota de buscas da sessão acabou antes de cobrir esses pontos; dá para continuar numa próxima rodada.

---

## Fontes (todas acessadas em 11/12/2026)

**Oficiais / primárias**
- TikTok Newsroom — 1 ano do TikTok Shop no Brasil (04/06/2026): https://newsroom.tiktok.com/tiktok-shop-cresce-102-vezes-em-seu-primeiro-ano-no-brasil?lang=pt-BR
- TikTok — Termos de Serviço (01/12/2025): https://www.tiktok.com/legal/page/row/terms-of-service/en
- TikTok — Diretrizes, Integridade e Autenticidade: https://www.tiktok.com/community-guidelines/en/integrity-authenticity
- TikTok for Developers — APIs de afiliado: https://developers.tiktok.com/blog/2024-tiktok-shop-affiliate-apis-launch-developer-opportunity
- TikTok — Commercial Content API: https://developers.tiktok.com/products/commercial-content-api
- TikTok Ads — Top Products: https://ads.tiktok.com/help/article/top-products ; Creative Center (jul/2026): https://ads.tiktok.com/help/article/creative-tips
- FastMoss — preços MCP/CLI: https://developers.fastmoss.com/mcp/pricing.html
- EchoTik (pt): https://echotik.live/pt
- Kalodata na App Store Brasil: https://apps.apple.com/br/app/id6670308912
- Shopee — API de afiliado: https://help.shopee.sg/10/article/191702-API-Access
- Mercado Livre — Tendências: https://developers.mercadolivre.com.br/pt-br/tendencias ; Mais vendidos: https://developers.mercadolivre.com.br/pt-br/mais-vendidos-no-mercado-livre
- Amazon — descontinuação da PA-API 5: https://affiliate-program.amazon.com/creatorsapi/docs/en-us/paapiv5-deprecation
- Google Trends API (alfa): https://developers.google.com/search/apis/trends
- Meta — `ads_archive`: https://developers.facebook.com/docs/graph-api/reference/ads_archive/
- YouTube Data API — cota: https://developers.google.com/youtube/v3/determine_quota_cost
- YouTube — Termos: https://www.youtube.com/static?template=terms ; política de monetização: https://support.google.com/youtube/answer/1311392
- Instagram — originalidade: https://creators.instagram.com/recommendations-and-originality
- Google — preços Gemini: https://aistudio.google.com/docs/pricing ; vídeo: https://aistudio.google.com/docs/video-understanding
- OpenAI — preços da API: https://developers.openai.com/api/docs/pricing
- Lei 9.610/98: https://www.planalto.gov.br/ccivil_03/leis/l9610.htm
- 17 U.S.C. cap. 1: https://www.copyright.gov/title17/92chap1.html
- Apify: https://apify.com/clockworks/tiktok-scraper ; https://apify.com/apify/instagram-reel-scraper ; https://apify.com/locaihost/tiktok-shop
- ScrapeCreators: https://scrapecreators.com/ ; EnsembleData: https://ensembledata.com/pricing ; Bright Data: https://brightdata.com/pricing/web-scraper
- GitHub: https://github.com/yt-dlp/yt-dlp ; https://github.com/davidteather/TikTok-Api ; https://github.com/instaloader/instaloader ; https://github.com/Evil0ctal/Douyin_TikTok_Download_API ; https://github.com/SYSTRAN/faster-whisper ; https://github.com/GeneralMills/pytrends

**Relatos de terceiros (peso menor)**
- Delzonic — preços Kalodata e EchoTik 2026: https://delzonic.com/blogs/kalodata-pricing-2026/ ; https://delzonic.com/blogs/echotik-pricing-2026/
- SmartScout — ferramentas de TikTok Shop (09/06/2026): https://smartscout.com/blog/tiktok-shop-analytics-tools
- Affmaven — PiPiADS e Minea: https://affmaven.com/pipiads-pricing/ ; https://affmaven.com/minea-pricing/
- TrendTrack — Minea, BigSpy: https://www.trendtrack.io/blog-post/minea-pricing ; https://www.trendtrack.io/blog-post/bigspy-2026-review
- Capterra — BigSpy, AdSpy: https://capterra.com/p/203036/BigSpy/ ; https://www.capterra.com/p/234038/AdSpy/
- BigSeller — conteúdo não original no TikTok (15/09/2025): https://www.bigseller.com/blog/articleDetails/3778/tiktok-unoriginal-content.htm
- PPC Land — requisitos de vídeo e LIVE do TikTok Shop (08/06/2026): https://ppc.land/tiktok-shops-quality-rules-ban-ai-voices-and-still-images-from-lives/ ; penalidades: https://ppc.land/tiktok-shop-creator-enforcement-bans-frozen-pay-and-a-90-day-violation/
- TechCrunch — Meta v. Bright Data (24/01/2024): https://techcrunch.com/2024/01/24/court-rules-in-favor-of-a-web-scraper-bright-data-which-meta-had-used-and-then-sued
- Tubefilter — Instagram e agregadores (30/04/2026): https://tubefilter.com/2026/04/30/instagram-removes-algorithm-recommendations-repost-content-aggregator
- Migalhas — STJ, ideias não protegidas: https://www.migalhas.com.br/quentes/200527/ideias--metodos-e-projetos-nao-sao-passiveis-de-protecao-autoral
- Apify (ator Shopee Affiliate, descrição da API GraphQL): https://apify.com/viralanalyzer/shopee-affiliate-products
