# R24 · Quem já faz a "máquina de vendas com vídeo de IA" e o que copiar

**Data:** 2026-12-11 · **Autor:** Claude (pesquisa de mercado e arquitetura) · **Tipo:** só leitura; nenhum código alterado, nenhuma conta criada, nenhum dado do projeto enviado para fora.

**Marcas:** 📊 número publicado (com endereço; todos acessados em 2026-12-11) · 🧮 calculado por mim · 💭 estimativa (a base vem junto). Câmbio usado nas contas: **R$ 5,70 por US$**, o mesmo da fábrica (`fabrica/config.py`, `usd_brl`).

**Limites desta pesquisa (leia antes):** a cota de buscas na web acabou no meio do trabalho. Por isso a maior parte dos dados vem de páginas oficiais abertas uma a uma. Isto **não** foi confirmado: o Reddit não deixa leitura automática, então não há relatos de operadores lidos hoje; as páginas de preço do Arcads, da Symphony do TikTok e de partes da HeyGen e do Pippit deram erro 404 ou pediram login; as regras do Kwai, da Amazon, da Hotmart e da Kiwify e os preços de cursos brasileiros ficaram 💭. Para os repositórios, estrelas, licença e data do último envio vêm da API do GitHub; quando eu não abri o README, está escrito "(só API)".

---

## Resumo em 15 linhas

1. **Ninguém vende a máquina inteira.** Cada produto faz um pedaço: criar o vídeo (MakeUGC, Creatify, Topview, Arcads, HeyGen, Higgsfield), postar (Blotato, post-bridge, Postiz) ou postar e medir num formato só (ReelFarm, com carrossel de fotos).
2. O que chega mais perto de "endereço do produto → 10 vídeos" é o **MakeUGC**: cerca de 8 a 10 cliques 💭, a US$ 1,74 a 2,75 por vídeo de 10 s 📊, o que dá **R$ 59 a 94 por minuto** 🧮.
3. O **Pippit** (da dona do TikTok) é o único que liga o vídeo ao link do TikTok Shop e mostra as vendas 📊. O **Creatify** é o único que publica direto em contas de anúncio pago.
4. O Higgsfield Genjutsu, a régua do dono, não publica o preço por rodada. Os créditos custam de US$ 0,02 a 0,049 🧮.
5. Todos os líderes organizam o trabalho do mesmo jeito: **marca/espaço (uma vez) → produto e ator/avatar (uma vez) → modelo de vídeo + roteiro + variações (a cada vídeo) → lote → publicação**. Nenhum põe o "tipo de vídeo" no topo.
6. **Hierarquia recomendada (opção C, nota 90):** Projeto (negócio) → Contas, Ofertas, Personagens e Biblioteca → Campanha (oferta × formato × contas) → Lote → Vídeo-base → Variações (idioma, gancho, chamada) → Publicações → Métricas. O "aplicativo" do dono vira **Formato**: uma receita plugável, escolhida dentro do projeto.
7. O motor atual (trabalhos, tentativas, portões, padrões do projeto) **já é a peça certa**. Não se troca por Temporal, Prefect ou n8n.
8. Peças abertas para usar inteiras: FFmpeg, whisperX, ComfyUI pela API, `worker-comfyui`, pycaps (legenda animada), Shlink (link rastreado), LittleLink (página de links), Cloudflare R2 (guardar mídia), Claude Agent SDK.
9. Armadilhas de licença para a revenda: n8n (só uso interno), tudo que é AGPL (Postiz, Dub, LinkStack, Windmill) se for modificado, Remotion (paga acima de 3 funcionários). O MinIO foi arquivado em abril de 2026 📊.
10. **Regras de 2026 que mudam a arquitetura:**
    - Instagram, desde 02/12/2026: post realista de IA sem selo deixa de ser recomendado para quem não segue 📊.
    - YouTube, desde 16/07/2026: corta o dinheiro de canal com "persona de IA dando conselho de saúde, finanças ou direito" 📊.
    - TikTok Shop: proíbe voz de IA em LIVE e vídeo só de imagens paradas sem o produto e sem rosto 📊.
11. O ponto mais frágil é o **nicho saúde com "Dr. de IA"**: YouTube, TikTok e ANVISA miram exatamente isso. É preciso decidir de propósito.
12. **Postar pelo TikTok exige auditoria:** sem ela, a API só posta em modo privado e para no máximo 5 usuários por dia 📊. O começo é a "pasta pronta" (já está na SPEC-011) ou um agendador.
13. **Preço de custo é uma posição forte:**
    - Dono: R$ 2 a 4 por minuto, que é US$ 0,35 a 0,70 🧮.
    - Concorrentes: R$ 10 a 94 por minuto (Topview R$ 10 a 41, Creatify R$ 13,5, MakeUGC R$ 59 a 94) 🧮.
    - Em centavos por minuto, isso é **cerca de 2,5 a 47 vezes mais barato**.
14. Dez ideias para copiar, cinco coisas para não construir e a ordem em fatias estão na seção 8. A primeira fatia vendável é "um projeto real, 10 vídeos por semana, postados à mão com link rastreado e métrica por vídeo".
15. A sobrevivência vem de cinco coisas: selo de IA ligado, variação de verdade (nada de cópia com o nome trocado), aprovação humana registrada, limite por conta e diversificação (mais de uma rede e mais de uma fonte de renda).

---

## 1. Quem já vende a máquina, ou pedaços grandes dela

### 1.1 Tabela geral

| Produto | Fluxo resumido | O que o usuário entrega | Tipos de vídeo | Preço 📊 | Custo por vídeo ou minuto | Postagem e métricas | Limites |
|---|---|---|---|---|---|---|---|
| **MakeUGC** | ator, prompt, endereço do produto ou anúncio de referência → roteiro (pode vir da página do produto) → foto do produto na mão → editor → "lote de 10 variações" | endereço ou foto do produto; roteiro opcional | ator falando, produto na mão, controle de movimento, cinema, desenho | US$ 59 / 79 / 149 por mês (no plano trimestral, 41,30 / 55,30 / 104,30) [makeugc.ai/pricing] | US$ 2,75 / 1,84 / 1,74 por vídeo de 10 s (Seedance 2.5) 📊 → R$ 59 a 94/min 🧮 | não mostra postagem | plano de entrada só em 720p; API e MCP a partir do Growth |
| **Creatify** | colar endereço (Amazon, Shopify, Etsy...) → a IA extrai benefícios → avatar → fundo e música → "quantas versões quiser" → **Ad Launcher** | endereço do produto, kit de marca | anúncio com avatar, vídeo de produto, catálogo de produtos | US$ 10 a 136/mês (anual, promoção); API US$ 99 por 500 créditos [creatify.ai/pricing] | ≈ US$ 0,59 por avatar de 15 s no Pro 🧮 → ≈ R$ 13,5/min 🧮 | publica em **anúncio pago** (Meta, Google, TikTok e mais 6) 📊; agente "Max" pesquisa, cria e otimiza, e **"você aprova cada mudança"**; relatório de 30 dias | grátis tem marca d'água; espaços de marca de 1 a 10 por plano |
| **Topview** | colar endereço ou briefing → "Video Agent" planeja as cenas e escolhe os modelos → tela editável; "copiar vídeo de referência"; lote | endereço, briefing, vídeo de referência | anúncio a partir de endereço, avatar até 100 min, avatar com o produto, réplica de viral | US$ 36 a 56/mês (anual) [topview.ai/pricing] | 30 s: Seedance 2.5 US$ 3,60, Wan 3.0 US$ 1,20, MiniMax US$ 0,90 📊 → R$ 10 a 41/min 🧮 | não mostra postagem | os créditos e as quantidades por plano não batem na página |
| **Arcads** | escolher ator → roteiro com emoção em texto → modelo → edição | roteiro, foto do produto | ator falando, produto na mão, abrindo caixa, "trocar ou animar ator" | créditos de 8 mil a 192 mil/mês; preço em dólar fora do site oficial [ajuda do Arcads] | 800 créditos por vídeo falado de até 2 min 📊; ≈ US$ 10–11 por vídeo 💭 (guias de terceiros, sem conferência) | não mostra postagem | Starter e Creator perdem o crédito não usado |
| **HeyGen** | roteiro → avatar → render | roteiro, foto ou vídeo para o avatar | Avatar 6 (de uma foto, até 2K), avatar por foto, avatar próprio; Seedance e Veo dentro | US$ 0 / 29 / 49 / 149 por mês [heygen.com/pricing] | crédito por minuto não publicado | integração com n8n, Make e Zapier no plano Business | grátis: 3 vídeos com marca d'água; páginas de "endereço para vídeo" deram 404 |
| **Captions (empresa: Mirage)** | editor + "criadores de IA", anúncio, gêmeo digital, "Reddit vira Reel" | roteiro ou vídeo longo | ator de IA, gêmeo, cortes de vídeo longo | US$ 29,99 a 279,99/mês [captions.ai/pricing] | não publicado | não mostra postagem | crédito acumula até 3 vezes |
| **Higgsfield** | "Marketing Studio" com projetos e modelos de vídeo (produto, UGC, TikTok, anúncio, marketplace); **Genjutsu**: vídeo de 4 a 30 s + até 30 imagens, modos "transferir movimento" e "trocar objeto" | vídeo de referência e imagens | foto e vídeo de produto, UGC, vídeo para vídeo | US$ 19 a 375/mês; equipe US$ 60 a 120 por pessoa [higgsfield.ai/pricing.md] | US$ 0,020 a 0,049 por crédito 🧮; o custo por rodada do Genjutsu aparece só na hora de rodar | não mostra postagem | planos "ilimitados" só no site, não pelo MCP 📊 |
| **Google Flow / Veo** | prompt ou quadros → clipe | texto e imagens | clipe de 4 a 8 s (Veo 3.1 Lite) | Plus, Pro e Ultra: de 200 a 25.000 créditos/mês [support.google.com/labs/answer/16526234] | Veo 3.1 Lite: 10 créditos por clipe (5 no Ultra) 📊 | não posta | crédito não acumula; não tem produto, marca nem postagem |
| **Pippit (CapCut/ByteDance)** | modelo + link ou arquivo + prompt → espera; "usar roteiro e estrutura de um vídeo em alta" | link do produto, mídia | avatar, foto falante, remix de referência, tradução | R$ 513 / 1.252 / 11.180 por ano [pippit.ai/pricing] | não dá para calcular | **agenda e publica em várias redes, põe link do TikTok Shop e mostra as vendas do TikTok Shop por vídeo** 📊 | a tabela de planos não pôde ser lida |
| **TikTok Symphony** | — | — | — | páginas 404 ou com login | — | — | **não confirmado** |
| **AdCreative.ai** | foto ou endereço → "Instant Ads" → nota de criativo | endereço, kit de marca | vídeo a partir de foto do produto, "estilo UGC" | US$ 39 / 249 / 999 por mês [adcreative.ai] | ≈ US$ 1,95 por crédito no Starter 🧮 | integração com plataformas de anúncio | a página se contradiz nos preços |
| **Predis.ai** | marca → gera → posta sozinho | marca, produto | vídeo de produto, posts | US$ 19 / 40 / 212 por mês; 10 a 60 contas sociais [predis.ai/pricing] | não publicado | **postagem automática** (TikTok, Shorts, Instagram) a partir do plano Rise | o plano Core não posta |
| **ReelFarm** | conectar o agente (MCP) ou usar o app → escolher formato → posta em agenda; "copiar um TikTok viral" | tema ou link de viral | **só carrossel de fotos** | US$ 19 (25) a 349 (1.500 carrosséis)/mês [reel.farm] | US$ 0,23 a 0,76 por carrossel 🧮 | **posta direto no TikTok ou deixa em rascunho**; por post: visualizações, curtidas, comentários, compartilhamentos e salvos; compara formatos contra a sua média de 30 dias | sem teste grátis; carrossel não entra no Creator Rewards nem no TikTok Shop (seção 7) |
| **Blotato** | gera ou envia → agenda → API, MCP e n8n | o vídeo pronto | imagem e vídeo de IA | US$ 29 (5 contas) / 97 (50) / 197 (100) [blotato.com/pricing] | créditos extras US$ 6 por 1.000 | **12 redes**; analítica pela API em 8 | limites de postagem próprios, "mais rígidos que os das redes" 📊 |
| **post-bridge** | envia → posta em várias redes, agenda em lote | o vídeo pronto | só agendador | grátis (5 posts) / US$ 39 / US$ 99 por mês [post-bridge.com] | — | 10 redes, API, MCP | — |
| **Icon (icon.com)** | **voltou a ser humano**: briefing → criadores reais → 12 a 16 dias | briefing | UGC humano em 18 formatos | US$ 1.000 por 6 anúncios 📊 [icon.com/pricing] | ≈ US$ 167 por anúncio 🧮 | só envia ao gerenciador de anúncios | "sem IA, 100% real" 📊 |
| **Glambase** (influenciadora virtual) | cria a personagem → bio → fotos e vídeos → conversa e venda de imagens | descrição da personagem | fotos e vídeos de uma personagem de IA | não publicado [glambase.app] | — | não posta ("objetivo futuro") | promessa de "US$ 200 a 100.000 por mês", sem garantia |

### 1.2 O que se aprende com a tabela

- **Quem gera não posta, e quem posta não gera.** As exceções são Pippit, Predis e ReelFarm, e o ReelFarm só faz carrossel. Ninguém faz "achar produto vencedor → modelar vídeo de especialista → postar em contas próprias → medir → refazer o que vendeu".
- **O único produto que modela vídeo existente com qualidade é o Higgsfield Genjutsu**, e ele não automatiza nada depois de gerar. O lugar do dono no mercado é exatamente esse vazio.
- **O preço por minuto dos concorrentes fica entre R$ 10 e R$ 94** 🧮, e é caro porque eles revendem modelos fechados por segundo de vídeo. Isso confirma a régua do dono: Kling e Seedance só servem para comparar.
- **Sinal contrário:** a Icon, que foi uma das pioneiras do UGC por IA, passou a vender só UGC humano. O mercado de anúncio pago já desconfia do avatar genérico. Modelar a atuação de um humano real, como o dono faz, é a resposta certa a isso.

### 1.3 "Fábricas sem rosto" com n8n e Make

Os modelos mais vistos na galeria oficial do n8n são quase todos do mesmo autor. O número de visualizações não aparece na página.

| Modelo | Cadeia | Revisão humana |
|---|---|---|
| n8n #8270 | Telegram → NanoBanana (fal) → roteiro OpenAI → Veo 3 → legenda GPT → planilha → Blotato (9 redes) → aviso no Telegram | **nenhuma** ("totalmente automático") |
| n8n #8642 | agenda diária → ideias GPT-5 → Veo 3 → planilha → Blotato no TikTok | nenhuma |
| n8n #10000 | foto no Telegram → tendências (Perplexity) → roteiro de 10 s → voz clonada ElevenLabs → boca sincronizada (Veed Fabric) → Blotato | nenhuma |

💭 Custo de US$ 0,40 a 3 por clipe de 8 s (base: preço de terceiros do Veo 3.1 mais centavos de texto e voz; não conferido hoje).

**Lição:** é exatamente o tipo de conteúdo "gerado em massa e repetitivo" que YouTube, TikTok e Meta passaram a punir em 2026 (seção 7). Vale copiar a cadeia, que é simples e legível. Não vale copiar a falta de revisão.

### 1.4 Operações de "afiliado de IA" no TikTok Shop

**Não confirmado hoje** (sem buscas e sem Reddit). O que dá para afirmar pelas fontes oficiais e pela imprensa do setor:

- **A IA é permitida se for declarada e não enganar.** É proibido distorcer tamanho, cor ou desempenho do produto, inventar resultado, fazer depoimento falso e usar imagem ou voz de alguém sem permissão 📊 [affiversemedia.com, 17/07/2026].
- **Marcas podem proibir IA nos próprios produtos** e retirar a comissão (caso SharkNinja) 📊.
- **Desde 11/05/2026 há limite diário de vídeos com produto** nos EUA. Cinco ou mais vídeos "não interativos" com produto em 7 dias podem gerar 7 dias de restrição. O pagamento fica retido 15 dias, e até 31 dias para contas sinalizadas 📊 [ppc.land].

---

## 2. Como os líderes organizam o trabalho

### 2.1 Os conceitos que se repetem

| Conceito | Quem usa | Vale uma vez ou muda a cada vídeo? |
|---|---|---|
| **Marca, espaço ou kit de marca** (logo, cores, fontes, diretrizes, concorrentes) | Creatify (1 a 10 "brand spaces" + Brand Kit), Predis ("Brands", US$ 5 a mais por marca), AdCreative (importa a marca em um clique), Icon ("Context Engine": diretrizes, concorrentes, Shopify) | uma vez |
| **Produto** (importado pelo endereço da loja ou por catálogo) | Creatify (endereço e catálogo de produtos), Pippit ("gestão de produtos"), MakeUGC e Topview (endereço), Topview ("Product Avatars" ilimitados) | uma vez por produto |
| **Ator, avatar ou gêmeo digital** | Arcads (ator próprio custa 1.600 créditos, uma vez), HeyGen (1 a 10 avatares próprios por plano), Creatify (3, 6 ou 10), Captions (gêmeo) | uma vez, às vezes com custo |
| **Voz clonada** | Topview (5, 30 ou 60 vozes por plano), HeyGen | uma vez |
| **Modelo de vídeo ("template" ou formato)** | Higgsfield Marketing Studio (categorias), Icon (18 formatos), ReelFarm (formatos com nota de desempenho) | escolhido a cada lote |
| **Roteiro, gancho, emoção, idioma** | todos | a cada vídeo |
| **Variações** ("lote de 10", "quantas versões quiser", Genjutsu: "muitas versões de uma montagem só e depois mais do que funcionou") | MakeUGC, Creatify, Higgsfield | a cada vídeo |
| **Rotina ou agente** (refaz sozinho) | Creatify "Max" com "routines" (1 a ilimitadas), ReelFarm "autopilot" | uma vez por campanha |
| **Calendário e contas** | Blotato, post-bridge, Predis, ReelFarm, Pippit | uma vez por conta (horários) |
| **Aprendizado** (qual formato ganhou) | ReelFarm (formato contra a sua média de 30 dias), Creatify (relatório de criativos), AdCreative (nota prevista) | contínuo |

### 2.2 Quantos cliques do endereço do produto até 10 vídeos

Estimativas 💭, tiradas dos passos descritos nas páginas oficiais:

- **MakeUGC:** cerca de 8 a 10 cliques (endereço → ator → roteiro automático → produto na mão → "lote de 10").
- **Creatify:** cerca de 5 a 8 cliques no primeiro vídeo e 2 a 3 por variação, ou seja, uns 25 a 30 para 10 vídeos.
- **Arcads:** um vídeo por vez, sem lote anunciado.
- **ReelFarm:** zero por dia depois de configurado (posta sozinho).

**A meta para a fábrica:** com o projeto já configurado, colar 10 endereços de vídeos de especialista (ou escolher 10 da aba Mineração), apertar "Criar lote" e, no dia seguinte, aprovar em lote. Isso dá **3 a 5 cliques por lote**, mais a revisão.

### 2.3 Onde entra a revisão humana

- **Creatify:** "você aprova cada mudança" do agente.
- **Icon:** aprova o roteiro antes de pagar.
- **ReelFarm:** opção de deixar em rascunho.
- **Modelos do n8n:** nenhuma revisão.
- **O padrão bom:** aprovar o *roteiro e o quadro* antes de gastar e o *vídeo* antes de publicar. A fábrica já faz isso com os portões (SPEC-001 e SPEC-008), e a SPEC-011 exige aprovação registrada.

### 2.4 Tendência de 2026

Quase todos abriram **MCP** (o conector que deixa um agente de IA usar o produto): ReelFarm, Blotato, post-bridge, MakeUGC, Higgsfield, HeyGen. A SPEC-012 ("fábrica como conector") está no caminho certo.

---

## 3. Peças abertas prontas no GitHub

Estrelas, licença e último envio conferidos pela API do GitHub em 2026-12-11. "Fraca local" quer dizer: roda nesta máquina Windows fraca sem servidor extra?

### 3.1 Orquestração e filas

| Repositório | Estrelas | Licença | Último envio | Roda na máquina fraca? | Veredito |
|---|---|---|---|---|---|
| temporalio/temporal | 25,0 mil | MIT | 2026-12-11 | não (servidor + banco) | **evitar**: exagero para uma máquina |
| PrefectHQ/prefect | 24,3 mil | Apache-2.0 | 2026-12-11 | sim (SQLite) (só API) | inspiração: duplicaria o motor |
| dagster-io/dagster | 16,5 mil | Apache-2.0 | 2026-12-11 | pesado | evitar: feito para dados |
| hatchet-dev/hatchet | 8,4 mil | MIT | 2026-12-11 | não (Postgres + Docker, pelo README) | **inspiração**: novas tentativas com espera crescente, limite de concorrência e de ritmo, prioridade |
| windmill-labs/windmill | 19,1 mil | AGPLv3 + edição paga | 2026-12-11 | não | evitar: revender pede licença paga |
| n8n-io/n8n | 213,8 mil | **Sustainable Use** | 2026-12-11 | sim, mas pesado | **evitar como núcleo**: a licença só permite uso interno; não pode ir dentro de algo vendido |
| celery, rq, arq, dramatiq | 3 a 29 mil | BSD, MIT, LGPL | 2026 | precisam de Redis; o rq não roda no Windows | evitar |
| coleifer/huey | 6,1 mil | MIT | 2026-12-11 | **sim**: SQLite embutido, sem dependências (README) | **opcional, usar inteiro** se quiser agenda tipo relógio e limite de ritmo prontos; testar no Windows |
| dbos-inc/dbos-transact-py | 1,7 mil | MIT | 2026-12-10 | só Postgres | inspiração: pontos de salvamento por etapa |

**Decisão:** **manter o motor próprio em SQLite** (`fabrica/engine.py`). Ele já tem tentativas, portões, recuperação depois de queda e trava de gasto. Do Hatchet e do DBOS, copiar quatro ideias:

1. "aluguel com batimento" para trabalho em placa alugada;
2. limite de concorrência por provedor;
3. espera crescente entre tentativas;
4. ponto de salvamento por etapa.

### 3.2 Montagem de vídeo por código

| Repositório | Estrelas | Licença | Último envio | Veredito |
|---|---|---|---|---|
| FFmpeg | 69,2 mil | LGPL/GPL | 2026-12-11 | **usar inteiro** (já usado) |
| Zulko/moviepy | 15,3 mil | MIT | 2026-08-26 | usar em composição simples; mais lento que o FFmpeg direto |
| kkroening/ffmpeg-python | 11,0 mil | Apache-2.0 | **2024-08-04** | evitar (parado) |
| remotion-dev/remotion | 79,0 mil | **Remotion License** | 2026-12-11 | grátis para quem tem até 3 funcionários; empresa maior paga; não pode revender; "vai mudar levemente no 5.0" (LICENSE.md). Pesado (Node + Chrome) |
| heygen-com/hyperframes (criado em 03/2026) | 98,6 mil | **Apache-2.0** | 2026-12-11 | **inspiração e possível substituto do Remotion**: composições em HTML puro, cerca de 450 blocos com legendas (README). Muito novo; as estrelas cresceram rápido demais 💭 |
| redotvideo/revideo | ≈ 4,3 mil | MIT | não confirmado | inspiração (telemetria ligada por padrão) |
| mifi/editly | 5,7 mil | MIT | 2025-05-12 | inspiração: **formato de edição em JSON**, bom para copiar como "plano de montagem" |
| nexu-io/openmotion (2026) | 19,6 mil | Apache-2.0 | 2026-12-11 | inspiração: vídeo de referência → movimento editável (README não aberto) |

### 3.3 Legendas animadas

| Repositório | Estrelas | Licença | Último envio | Veredito |
|---|---|---|---|---|
| m-bain/whisperX | 26,7 mil | BSD-2 | 2026-11-21 | **usar inteiro** na placa alugada (tempo por palavra) |
| francozanardi/pycaps | 238 | MIT | 2026-09-30 | **usar inteiro, com versão fixada**: legenda com estilo em CSS e efeitos por palavra (pop, deslizar, máquina de escrever, emoji); Python 3.10–3.12 (README). O autor diz "muito alfa" |
| jianfch/stable-ts | 2,3 mil | MIT | **arquivado em 2026-05-30** | evitar |
| captacity, auto-subtitle | 0,1 a 2,3 mil | MIT | 2024 | evitar (abandonados) |
| remotion-dev/template-tiktok | 316 | regras do Remotion | 2026-11-24 | só se adotar o Remotion |

A fábrica já queima legenda palavra por palavra (SPEC-006). O pycaps entra se o dono quiser estilos "de criador", como os do Submagic.

### 3.4 Geradores de vídeo curto completos

| Repositório | Estrelas | Licença | Último envio | Veredito |
|---|---|---|---|---|
| harry0703/MoneyPrinterTurbo | 148,8 mil | MIT | 2026-12-11 | **inspiração**: tem .exe para Windows, painel, API, lote e envio automático para TikTok, Instagram e Shorts (README). Faz vídeo de banco de imagens, que não é o nosso produto |
| FujiwaraChoki/MoneyPrinterV2 | 32,7 mil | AGPL-3.0 | 2026-09-15 | evitar |
| RayVentura/ShortGPT | 8,3 mil | MIT | 2025-02-10 | evitar (parado) |
| gyoridavid/short-video-maker | 1,5 mil | MIT | **arquivado em 2026-12-01** | inspiração: a mesma porta de entrada por MCP e REST |
| mutonby/openshorts (12/2025) | 10,5 mil | MIT (a pasta `cloud/` é comercial) | 2026-12-10 | **inspiração**: mesma forma da fábrica (FastAPI + React/Vite + faster-whisper + MCP + webhooks); reenquadra para 9:16 seguindo o rosto (README) |
| zhouxiaoka/autoclip | 23,8 mil | MIT | 2026-12-11 | inspiração: corte de vídeo longo no estilo OpusClip (só a descrição lida) |
| SamurAIGPT/AI-Youtube-Shorts-Generator | — | — | — | **não confirmado** (limite da API) |

**Alerta:** em 2026 apareceram muitos repositórios "sem rosto" novos, com poucos commits e curva de estrelas estranha. Nenhum entra sem ler o código antes.

### 3.5 Agendar e postar

| Repositório | Estrelas | Licença | Último envio | Veredito |
|---|---|---|---|---|
| gitroomhq/postiz-app | 43,6 mil | **AGPL-3.0** | 2026-12-11 | **usar depois, sem modificar, como serviço separado** num servidor pequeno. Cobre TikTok, Instagram, YouTube, Facebook, X, Threads, LinkedIn, Pinterest e Bluesky, com API, webhooks e MCP (README). Pede Docker, Postgres e Redis: pesado demais para esta máquina |
| inovector/mixpost | 4,0 mil | MIT (Lite) | 2026-03-16 | evitar (PHP; a versão grátis é limitada) |
| dreammis/social-auto-upload | 17,5 mil | MIT | 2026-11-27 | **só inspiração**: posta por navegador automatizado com login salvo (README), o que aumenta o risco de banimento. O TikTok proíbe ferramentas automáticas que contornam os seus sistemas |
| wkaisertexas/tiktok-uploader | 790 | MIT | 2026-02-12 | evitar em produção |

O envio pelo YouTube é fácil de fazer na mão, com a API oficial. No TikTok e no Instagram, o caminho é o Postiz hospedado pelo próprio dono, um agendador pago (Blotato a US$ 29, post-bridge a US$ 39) ou a pasta pronta para postar à mão.

### 3.6 Painel, analítica e links

| Repositório | Estrelas | Licença | Último envio | Veredito |
|---|---|---|---|---|
| metabase, grafana | 51 e 79 mil | AGPL | 2026-12-11 | evitar: o painel React da fábrica já faz esse papel |
| PostHog | 41,5 mil | MIT + `ee` pago | 2026-12-10 | evitar hospedar em casa (ClickHouse, Kafka) |
| umami-software/umami | 40,7 mil | MIT | 2026-12-10 | usar quando houver página de venda própria (Node + Postgres) |
| plausible/analytics | 30,1 mil | AGPL | 2026-12-11 | evitar |
| dubinc/dub | 25,3 mil | AGPL + `/ee` comercial | ativo | evitar hospedar em casa (depende de vários serviços na nuvem) |
| **shlinkio/shlink** | ≈ 5,5 mil | MIT | não confirmado | **usar inteiro**: link curto com contagem de cliques e API; aceita SQLite (README) |
| thedevs-network/kutt | 11,2 mil | MIT | 2026-10-19 | alternativa ao Shlink |
| LinkStackOrg/LinkStack | 4,0 mil | AGPL-3.0 | 2026-12-02 | evitar |
| **sethcottle/littlelink** | 3,2 mil | MIT | 2026-07-29 | **usar inteiro**: página de links estática, gerada pela fábrica, hospedagem grátis |
| "Lynx" | — | — | — | o `getlynx/Lynx` é outro projeto (C++, 2 estrelas): **não confirmado** como página de links |

### 3.7 Agentes e MCP

| Repositório | Estrelas | Licença | Último envio | Veredito |
|---|---|---|---|---|
| anthropics/claude-agent-sdk-python | 8,8 mil | MIT | 2026-12-11 | **usar inteiro** para o "agente de inteligência" |
| pydantic/pydantic-ai | 21,7 mil | MIT | 2026-12-11 | alternativa leve |
| langchain-ai/langgraph | 46,2 mil | MIT | 2026-12-11 | inspiração: o motor já é um grafo de estados |
| crewAIInc/crewAI | 61,7 mil | MIT | 2026-12-11 | evitar |
| artokun/comfyui-mcp | 1,0 mil | MIT | 2026-12-10 | usar no desenvolvimento: 38 ferramentas para um ComfyUI remoto (README) |

### 3.8 ComfyUI na placa alugada

| Repositório | Estrelas | Licença | Último envio | Veredito |
|---|---|---|---|---|
| Comfy-Org/ComfyUI | 150,9 mil | GPL-3.0 | 2026-12-11 | **usar inteiro pela API HTTP**; chamar pela rede não contamina o código 💭 |
| runpod-workers/worker-comfyui | 751 | **AGPL-3.0** | 2026-09-21 | **usar sem modificar**: recebe o fluxo e as imagens, devolve o resultado ou um link S3; limite de 10 a 20 MB por pedido, então vídeo precisa de S3 ou volume de rede (README) |
| SaladTechnologies/comfyui-api | 465 | **MIT** | 2026-09-18 | alternativa MIT para modificar (só a descrição lida) |
| comfyui-deploy | 1,5 mil | AGPL ou GPL | o código completo parou em 2025-09 | evitar |
| skypilot-org/skypilot | 11,0 mil | Apache-2.0 | 2026-12-11 | depois: RunPod, Vast e mais de 20 nuvens, desliga máquina parada (README); no Windows, só via WSL 💭 |
| dstackai/dstack | 2,3 mil | MPL-2.0 | 2026-12-11 | evitar (o README não lista RunPod nem Vast) |
| vast-ai/vast-cli | 235 | MIT | 2026-12-11 | **usar inteiro** (o `vast-sdk` foi arquivado) |
| Comfy-Org/comfy-cli | 1,1 mil | GPL-3.0 | 2026-12-11 | usar na placa para instalar modelos e nós |
| bentoml/comfy-pack | 217 | Apache-2.0 | arquivado | evitar |

### 3.9 Guardar mídia

| Opção | Situação | Veredito |
|---|---|---|
| minio/minio | **arquivado em 25/04/2026**, "não é mais mantido" (README) | evitar |
| seaweedfs | 36,5 mil estrelas, Apache-2.0, ativo | só se um dia precisar de S3 próprio |
| **Cloudflare R2** | US$ 0,0185 por GB/mês para contas novas a partir de 01/01/2027 (era 0,015); 10 GB grátis; **saída grátis** 📊 [developers.cloudflare.com/r2/pricing] | **usar** |
| Backblaze B2 | US$ 6,95 por TB/mês; saída grátis até 3 vezes o guardado 📊 | cópia de segurança |

🧮 Mil vídeos de cerca de 30 MB (💭) ocupam 30 GB e custam uns US$ 0,37 por mês no R2. Guardar mídia não é problema de custo.

---

## 4. Arquitetura de referência

### 4.1 As três opções de hierarquia

**(A) Aplicativo → Projeto → Vídeo** (como o dono pensou). **Nota 55.**
- Bom: é fácil de entender ("abro o app Influencer, escolho o projeto").
- Ruim: um mesmo negócio (por exemplo, "Suplemento X, Brasil") usa vários formatos. Hoje é especialista modelado; amanhã, produto na mão e chamada no fim. Com o formato no topo, o personagem, a voz, o produto, a conta e as métricas ficam **repetidos em cada aplicativo**, e a pergunta "o que vende mais neste negócio?" passa a cruzar aplicativos.
- Nenhum líder organiza assim: todos põem a marca no topo e o modelo de vídeo dentro (seção 2).

**(B) Projeto → Produtos e Personagens → Formatos (receitas plugáveis) → Lotes e Variações.** **Nota 82.**
- Bom: é o padrão dos líderes e encaixa no que já existe (o projeto já guarda padrões, fontes e personagens; as receitas já existem).
- Falta: (1) o personagem às vezes serve a vários projetos (a "Lia" em dois nichos), então precisa de uma **biblioteca compartilhada**; (2) não há onde guardar "o que estou testando" (campanha e experimento), que é o que alimenta o "faça mais disto"; (3) idioma e conta ficam sem lugar claro.

**(C) Projeto com Biblioteca e Campanhas** (B melhorada). **Nota 90. É a recomendada.**

```
INSTALAÇÃO (uma pasta = um dono; já é assim)
├── Biblioteca (compartilhada entre projetos)
│     Personagens (+ ficha versionada + voz), Vozes, Cenários, Roupas, Mockups, Músicas, Referências
├── Formatos (receitas plugáveis, globais: "modelar especialista", "produto na mão",
│     "criar do zero", "transformar meu vídeo", "carrossel"...) → cada um diz o que exige
└── Projetos (um por NEGÓCIO: nicho + oferta principal + mercado)
      ├── Padrões do projeto (SPEC-016: personagem, voz, cenário, legenda, juiz, tetos)
      ├── Contas/Canais (rede + idioma + país + limites + saúde)
      ├── Ofertas/Produtos (link de afiliado ou do infoproduto, mockup, chamada, regras do anúncio)
      ├── Fontes (minerados e enviados; direitos)
      └── Campanhas = Oferta × Formato × Contas (+ hipótese) 
            └── Lotes → Vídeo-base → Variações (idioma, gancho, chamada, cenário) → Publicações → Métricas
```

Por que C ganha:
- O "aplicativo" do dono continua existindo como **Formato**: um cartão no painel ("Novo lote → escolha o formato"). Formatos novos entram como plugin sem mexer no resto, que era o pedido dele ("arquitetura que aceita aplicativos novos").
- Personagem, voz, cenário e mockup são feitos **uma vez** e usados em qualquer projeto.
- A **Campanha** junta o que vende (oferta), como (formato) e onde (contas), e é por ela que o "faça mais disto" funciona.

### 4.2 Os objetos

| Objeto | O que é | Configurado quando | Já existe? |
|---|---|---|---|
| **Projeto** | um negócio: nicho, mercado (país), idioma principal, oferta principal, padrões, tetos de gasto | uma vez | sim (`Project` + `settings` da SPEC-016) |
| **Conta/Canal** | perfil numa rede: rede, @, idioma, país, tipo de renda (afiliado TikTok Shop, Creator Rewards...), agenda, limite por dia, selo de IA, estado de saúde | uma vez por conta | não (a SPEC-011 prevê agenda por conta) |
| **Oferta/Produto** | o que se vende: nome, link de afiliado ou do infoproduto, link rastreado (Shlink), mockup, chamada final, **o que pode e o que não pode ser dito** (alegações permitidas) | uma vez por produto | parcial (kit do projeto, SPEC-017) |
| **Personagem + Voz** | na biblioteca: rosto-mestre, ficha versionada, voz, roupa assinatura, dentes | uma vez | sim (SPEC-004); passar a viver na biblioteca e ser ligado ao projeto |
| **Formato (receita)** | modelo de produção plugável: o que pede (fonte? produto? roteiro?), as etapas, as capacidades do catálogo, o juiz | global, uma vez | sim (`recipes.py`); falta o "manifesto do formato" |
| **Fonte/Referência** | vídeo minerado ou enviado, com direitos e métricas do original | por vídeo | sim (SPEC-010, `sources.meta`) |
| **Roteiro** | texto falado e na tela, com menções trocadas pela oferta e o idioma | por vídeo-base | parcial (SPEC-006, 007, 017) |
| **Campanha** | oferta × formato × contas + hipótese ("especialista em cozinha vende mais que em consultório") | quando se quer testar | não |
| **Lote** | N itens de uma campanha, com estimativa e teto (SPEC-009) | por produção | especificado |
| **Vídeo-base** | a atuação refeita: personagem, cenário e roupa, **ainda sem idioma nem chamada final** | por fonte | sim (o trabalho do motor) |
| **Variação** | vídeo-base + idioma (voz, boca, legenda) + gancho + chamada + selo → o arquivo final | barata, por conta | parcial (versões irmãs, `params.lote`) |
| **Publicação** | variação × conta × horário, com quem aprovou, se foi assistida, id externo e estado | por postagem | especificado (SPEC-011) |
| **Métrica** | leituras por publicação ao longo do tempo (visualizações, curtidas, cliques do link rastreado, vendas e comissão informadas) | contínuo | não |
| **Experimento** | comparação entre variações ou campanhas com regra de vencedor ("o dobro da mediana da conta em 72 h") e ação ("faça mais disto": novo lote com a mesma fonte, o mesmo formato e o gancho vencedor) | quando se quer | não |

### 4.3 Uma vez por projeto, e o que muda por vídeo

- **Uma vez:** personagem e voz, roupa e cenário padrão, oferta e chamada final, contas e agendas, idioma principal, juiz e tetos, selo de IA, regras do que não se pode dizer.
- **Por vídeo:** a fonte (qual especialista), o roteiro adaptado, o gancho, o cenário (se em rodízio), o idioma da variação, a conta de destino e o horário.
- Tudo o que muda por vídeo fica **gravado no trabalho**, como a SPEC-016 já faz, para comparar o vídeo 500 com o vídeo 1.

### 4.4 Idiomas

- **Um projeto por negócio, não por país**, enquanto a oferta for a mesma (um infoproduto traduzido, por exemplo).
- **Um projeto separado por país** quando a oferta, a loja ou a regra muda. O TikTok Shop e a Shopee são por país: a comissão, o produto e a lei são outros.
- **Uma conta por idioma, sempre.** Misturar idiomas numa conta confunde a distribuição 💭 (base: as redes recomendam pelo idioma e pelo país da audiência).
- **O idioma é atributo da Variação, não do vídeo-base.** Um vídeo-base caro (personagem e cenário) gera variações em português, espanhol e inglês a custo de voz + passe de boca + legenda.
- **Atenção técnica:** hoje a boca boa sai da geração a 24 quadros por segundo junto com o vídeo (ROTEIRO, rodada 3). Se cada idioma precisar regerar o vídeo inteiro, a variação deixa de ser barata. Vale medir na bancada um passe de boca só no rosto por idioma.

### 4.5 Como o dono intervém quando quiser

1. **Em qualquer portão:** roteiro, quadro e vídeo (já existe).
2. **Em qualquer campo do vídeo, antes de rodar:** troca o cenário só deste (SPEC-016).
3. **Na revisão em lote:** aprova, reprova, pede correção ou edita a legenda (SPEC-011).
4. **Na agenda:** arrasta, pausa uma conta, "postar agora" ou "não postar".
5. **Nas sugestões do agente:** aceita, recusa ou edita ("faça mais disto, mas em espanhol").
6. **Interruptor de modo por projeto:** "manual" (tudo espera), "semiautomático" (o juiz aprova o quadro; o vídeo espera) ou "automático" (só a publicação espera). A publicação **sempre** pede aprovação registrada.

### 4.6 O caminho do dado, de ponta a ponta

```
[1] Inteligência
    Mineração (SPEC-010) lê perfis → acha vídeos que estouraram (≥ 5 vezes a mediana)
    + Métricas próprias → Agente sugere: "modelar estes 10 vídeos do Dr. X para a Oferta Y no formato Z"
        ↓ o dono aceita (ou a regra do projeto aceita sozinha até N por dia)
[2] Campanha e Lote
    Campanha (Oferta × Formato × Contas) → Lote com estimativa (R$, dias) → confirma o teto
        ↓
[3] Produção (motor atual)
    Para cada fonte: baixa → divide em tomadas → transcreve → troca as menções pela Oferta
    → quadro-chave do personagem → [portão/juiz] → vídeo-base na placa alugada (sessão em lote)
    → juiz de rosto e de boca → montagem (câmeras, som, legenda)
        ↓
[4] Variações
    vídeo-base × idiomas × ganchos × chamadas → selo de IA + #publi → arquivo final + texto da postagem + link rastreado
        ↓
[5] Revisão em lote (SPEC-011): aprova ou corrige; fica registrado quem aprovou e se assistiu
        ↓
[6] Publicação: agenda por conta (limite por dia, janela, variação de minutos) → pasta pronta
    ou API oficial ou agendador; grava o id externo
        ↓
[7] Medição: a cada 1 h, 24 h, 72 h e 7 dias, lê visualizações, curtidas e cliques (Shlink)
    + vendas e comissões (importação do painel do afiliado ou digitadas)
        ↓
[8] Aprendizado: experimento decide o vencedor → "faça mais disto" cria um novo lote
    (mesmo formato e gancho, fontes parecidas) → volta para [2]
    Painel de gastos: R$ por minuto aprovado, por vídeo, por projeto e por venda.
```

---

## 5. Painel

### 5.1 Telas que os melhores têm e o que copiar

| Tela | Referência | O que copiar |
|---|---|---|
| Criação de marca ou projeto em 1 clique | AdCreative (importa a marca do site), Creatify (Brand Kit) | assistente: "cole o link da sua oferta" → preenche nome, mockup e chamada |
| Endereço do produto → vídeos | MakeUGC, Creatify | um campo, um botão, "lote de 10" |
| Biblioteca de atores e avatares | Arcads (1.000+ atores, filtros), HeyGen | grade com filtros (idade, nicho, idioma), "usar neste projeto" |
| Tela livre de montagem | Arcads "Create Workflow" (tela infinita), Topview Canvas | inspiração para o modo avançado, não para o dono |
| Agente que propõe e espera aprovação | Creatify "Max" ("você aprova cada mudança") | fila de sugestões com Aceitar, Recusar e Editar |
| Desempenho por formato | ReelFarm (formato × média de 30 dias, com multiplicador) | **"vezes a sua mediana"**, o mesmo critério que a Mineração já usa para os outros, agora para os nossos vídeos |
| Calendário por conta | Blotato, post-bridge, Postiz | semana × contas, arrastar para mudar |
| Vendas por vídeo | Pippit (vendas do TikTok Shop por conteúdo) | coluna "vendeu" e "comissão" em cada vídeo |
| Nota prévia do criativo | AdCreative "Creative Scoring" | já é o juiz (SPEC-008); mostrar a nota no cartão |

### 5.2 As telas de que o dono precisa (ordem de importância)

1. **Hoje:** o que precisa dele (revisões, sugestões, tarefas), gasto do dia contra o teto, publicações do dia por conta, alertas de saúde das contas.
2. **Revisão em lote:** antes e depois lado a lado, teclado, nota do juiz e motivo, editar a legenda (SPEC-011).
3. **Sugestões do agente:** cartões "modelar estes 10" ou "faça mais disto", com custo previsto.
4. **Linha de produção:** lotes e trabalhos com estado, custo real × estimado, R$ por minuto aprovado (já existe em parte).
5. **Projeto:** padrões, ofertas, contas, campanhas e resultados (abas).
6. **Biblioteca:** personagens, vozes, cenários, roupas e mockups, usados em vários projetos.
7. **Calendário:** por conta, com limites e janelas.
8. **Resultados:** por vídeo, por oferta, por formato e por projeto; botão "faça mais disto".
9. **Saúde das contas:** postagens nos últimos 7 dias contra o limite, quedas de alcance (mediana caindo), avisos e remoções, dias desde a criação.
10. **Gastos:** por dia, por projeto e por provedor; placa ligada à toa; R$ por minuto aprovado; R$ gasto por R$ de comissão.

---

## 6. Vender a estrutura depois, "a preço de custo"

### 6.1 Modelos possíveis

| Modelo | Como funciona | Nota 💭 | Por quê |
|---|---|---|---|
| **Instalação própria por cliente + taxa de atualização** (o que está em `VISAO-DO-DONO.md` §8) | a fábrica roda na máquina ou servidor do cliente; ele usa as próprias chaves e a própria placa | **85** | encaixa no "uma instalação = uma pasta"; sem risco de vazar dados entre clientes; o custo de placa e de API é do cliente, então o preço de custo é real |
| Licença + suporte (anual) | a mesma coisa com contrato e suporte formal | 75 | bom depois do 10º cliente |
| Comunidade ou curso com a ferramenta | acesso à instalação + aulas + grupo | 70 | é o canal de venda mais comum no Brasil, mas a regra do CONAR e do CDC pune promessa de ganho (seção 7) |
| Hospedado para vários clientes (SaaS) | um servidor, vários clientes | 40 agora | exige separar dados, contas, cobrança e segurança; vira um "Creatify" e deixa de ser preço de custo |

### 6.2 O mínimo a respeitar desde já (sem construir agora)

1. **Uma instalação = uma pasta de dados + um `.env`** (já é assim). Nada de caminho fixo da máquina do dono no código.
2. **Segredos só no `.env`.** A API informa presença, nunca o valor (já é regra).
3. **Custo gravado por tentativa, somado por projeto** (já existe). Falta somar por oferta e por conta.
4. **Exportar e importar um projeto inteiro** (padrões, biblioteca usada, formatos), para levar a um cliente.
5. **Formatos como plugins com manifesto** (nome, versão, o que exige, capacidades). A atualização troca o formato sem mexer nos dados.
6. **Auditoria de licenças:** nada de n8n dentro do produto; nada de AGPL modificado; Remotion fora (ou com licença paga). A lista está em §3.
7. **Campo "dono" em projeto e em conta**, preenchido com "local". Custa uma coluna e evita uma migração difícil se um dia o produto virar multiusuário 💭.

### 6.3 Onde o "preço de custo" posiciona o dono

| Concorrente | R$ por minuto 🧮 |
|---|---|
| MakeUGC | 59 a 94 |
| Topview | 10 a 41 |
| Creatify (avatar Aurora) | ≈ 13,5 |
| Higgsfield | crédito de US$ 0,02 a 0,049 + assinatura de US$ 19 a 375 por mês |
| **A fábrica (meta do dono)** | **2 a 4** (≈ US$ 0,35 a 0,70) |

Isso dá **2,5 a 47 vezes menos** por minuto 🧮. Os cursos brasileiros de "TikTok Shop com IA" ou "influencer de IA" ficam entre R$ 97 e R$ 497, e mentorias de R$ 997 a R$ 3.000 ou mais 💭 (não conferido hoje). Uma instalação com taxa de atualização compete pelo mesmo bolso, com uma ferramenta de verdade no lugar de "segredos".

---

## 7. Lições de quem tentou e quebrou

### 7.1 O que mudou em 2025–2026 (fontes na lista final)

- **TikTok:**
  - Exige selo em IA realista; sem selo, o vídeo pode ser removido.
  - Coloca o selo sozinho quando o arquivo traz credenciais C2PA.
  - Testa detecção de "contas dedicadas a spam de IA" em política, finanças e medicina.
  - Removeu 86 milhões de contas falsas no 1º trimestre de 2026 📊.
  - Proíbe "ferramentas de automação feitas para contornar os nossos sistemas".
  - Conteúdo "sem nada novo" fica fora da página Para Você 📊.
- **TikTok Shop:**
  - Proíbe voz de IA em LIVE.
  - O vídeo com produto precisa de pelo menos 3 s de conteúdo dinâmico.
  - Proíbe vídeo só de imagens paradas sem o produto e sem rosto.
  - Tem limite diário de vídeos com produto.
  - A nota de saúde da conta (desde julho de 2026) pode restringir comissões 📊.
- **YouTube:**
  - Política de "conteúdo inautêntico" desde 15/07/2025, esclarecida em 16/07/2026.
  - Não monetiza conteúdo genérico, repetitivo ou feito por modelo, nem **"persona de IA dando conselho de saúde, jurídico, financeiro ou político"** 📊.
  - Janeiro de 2026: 16 canais de IA encerrados, somando cerca de 35 milhões de inscritos (XDA, citado por SocialPilot; fonte secundária) 📊.
- **Instagram e Facebook:**
  - Desde agosto de 2026, perfil com pessoa de IA precisa do rótulo "perfil gerado por IA".
  - Desde 02/12/2026, post realista sem selo não é recomendado para quem não segue; quem repete perde a recomendação do perfil inteiro 📊.
  - O selo em si não corta alcance 📊.
- **Shopee:**
  - Selo de IA obrigatório: sem ele, perde 12 pontos e o vídeo é removido.
  - Com 15 pontos ou mais, a conta perde a postagem e as comissões para sempre (central de ajuda de Singapura; não achei a página brasileira) 📊.
  - Comissão cancelada se o comprador e o afiliado dividem IP ou pagamento 📊.
- **Brasil:**
  - Guia do CONAR de 13/05/2026: comissão de afiliado é publicidade; o "#publi" tem de aparecer sem tocar em "mais"; vale para avatares 📊.
  - ANVISA, alerta de 21/07/2026: "médicos fictícios" de IA vendendo suplemento 📊.
  - PL 2338 (lei de IA) ainda está na Câmara 📊.
  - 2026 é ano de eleição: ficar longe de política.
- **Dependência de uma rede:** o TikTok dos EUA mudou de dono (joint venture, por volta de janeiro de 2026) e teve oscilação de alcance 💭 (não conferido hoje).
- **Formatos que morreram para dinheiro:** carrossel de fotos (o ReelFarm continua no ar e vendendo) não entra no Creator Rewards nem no TikTok Shop, como dito acima. Serve para crescer conta, não para vender.

### 7.2 O que a arquitetura deve fazer para sobreviver

1. **Selo de IA ligado por padrão** em todo vídeo e toda conta, mantendo o C2PA no arquivo (a SPEC-011 já prevê o selo ligado por padrão).
2. **Trava de nicho sensível:** em saúde, finanças, direito e política, a fábrica avisa e exige uma decisão explícita do dono por projeto. Um "Dr. de IA" receitando suplemento é o caso que YouTube, TikTok e ANVISA caçam. É **a decisão mais importante desta pesquisa para o dono**, porque o exemplo dele (Dr. Renan, saúde) está bem nesse alvo.
3. **Variação de verdade:** cada vídeo tem roteiro adaptado, gancho e cenário diferentes, e um verificador de quase-duplicata entre vídeos da mesma conta.
4. **Limite por conta, começando baixo** (1 a 3 por dia nas primeiras semanas 💭, base: consenso de operadores, não regra oficial). Respeitar os tetos das APIs: no TikTok, privado e 5 usuários sem auditoria, e uns 15 posts por dia por criador com auditoria; no Instagram, 100 por 24 h; no YouTube, 100 envios por dia por projeto 📊 [developers.google.com/youtube/v3/docs/videos/insert]. Nada de emulador ou navegador "antidetecção".
5. **Uma conta = uma identidade.** Registrar de qual aparelho e rede cada conta é operada. Nunca usar o mesmo IP ou pagamento de um comprador.
6. **Aprovação humana registrada** antes de publicar: quem, quando e se assistiu (a SPEC-011 já prevê).
7. **"#publi" ou marcação de parceria automáticos** em toda postagem de afiliado.
8. **Pelo menos 3 redes e 2 fontes de renda** (afiliado e produto próprio), nenhuma acima de cerca de 40% 💭. Os originais ficam guardados no próprio armazenamento.
9. **Lista de marcas que proíbem IA** na Oferta (caso SharkNinja). A oferta vem marcada "IA permitida: sim/não".
10. **Custo por minuto aprovado, não por hora de placa.** No RunPod, a RTX 5090 custa US$ 0,69/h na comunidade e US$ 1,89/h sem servidor fixo (serverless) 📊. 🧮 O serverless só compensa se a placa fixa ficaria ocupada menos de uns 37% do tempo (0,69 ÷ 1,89). Desligar placa parada; a placa parada a 30% de uso triplica o custo real. A SaladCloud cobra de US$ 0,25 a 0,60/h por uma 5090, sem cobrar a partida 📊, e entra como candidata na bancada.

---

## 8. Recomendação

### 8.1 As 10 ideias que mais valem copiar

1. **Marca ou projeto no topo e formato dentro** (todos os líderes). Adotar a hierarquia C.
2. **"Lote de 10 variações" de um vídeo-base** (MakeUGC, Genjutsu): o caro é feito uma vez e as variações são baratas (idioma, gancho, chamada).
3. **Oferta importada por endereço** (Creatify, MakeUGC): colar o link preenche nome, imagem e benefícios. Usar o yt-dlp e a leitura da página, que já são ferramentas da casa.
4. **Desempenho por formato contra a própria média** (ReelFarm): o mesmo "vezes a mediana" da Mineração, aplicado aos nossos vídeos.
5. **Agente que propõe e espera aprovação** (Creatify Max): fila de sugestões em vez de automação cega.
6. **Vendas por vídeo** (Pippit): cada publicação ligada a um link rastreado (Shlink) e à comissão informada.
7. **Avatar e personagem como bem de biblioteca, feito uma vez** (Arcads, HeyGen): a ficha versionada já é melhor que a deles; falta ela viver fora do projeto.
8. **Rascunho como modo seguro de postagem** (ReelFarm): a pasta pronta e o rascunho primeiro; postar direto só depois.
9. **Porta de entrada por MCP** (ReelFarm, Blotato, MakeUGC, short-video-maker): a SPEC-012.
10. **Plano de montagem em JSON** (editly) e **limites por provedor e por conta** (Hatchet): tudo declarado, nada escondido no código.

### 8.2 As 5 coisas que NÃO vale construir

1. **Orquestrador novo** (Temporal, Prefect, n8n como núcleo): o motor atual já serve. No máximo Huey em SQLite.
2. **Postador próprio para TikTok e Instagram por navegador automatizado:** risco de banimento e contra as regras. Usar a pasta pronta, depois Postiz hospedado ou um agendador barato (Blotato US$ 29, post-bridge US$ 39; avisar o dono antes).
3. **Analítica própria pesada** (Metabase, Grafana, PostHog): bastam o painel React, uma tabela de métricas e o Shlink para cliques.
4. **Encurtador e página de links próprios:** Shlink e LittleLink prontos.
5. **Multiusuário hospedado (SaaS) e o modelo de "fábrica sem rosto" sem revisão:** o primeiro é caro e precoce; o segundo é o que as redes estão punindo.

### 8.3 Ordem de construção em fatias pequenas

A regra do `VISAO-DO-DONO.md` continua valendo: **a qualidade da modelagem com nota 8+ vem antes de tudo.** As fatias abaixo correm em paralelo só no que não compete com isso.

| Fatia | O que entrega | Gera dinheiro? | Tamanho 💭 |
|---|---|---|---|
| **0** (em andamento) | modelagem nota 8+ (rodada 6 e seguintes), receita `modelar` dentro do motor | habilita tudo | conforme o ROTEIRO |
| **1: primeira vendável** | **Conta** e **Oferta** no projeto (link de afiliado + link rastreado no Shlink + "#publi" + selo); **lote pequeno** (SPEC-009 mínima, 10 vídeos); **revisão em lote** com aprovação registrada; **pasta pronta** com agenda por conta para postar à mão; tabela de **métricas por vídeo** (digitadas ou importadas por CSV) com cliques do Shlink | **sim**: um projeto real, 10 vídeos por semana, comissão rastreada por vídeo | **2 semanas** |
| 2 | variações por idioma (voz + boca + legenda) e **Campanha**; Resultados com "faça mais disto" (cria lote) | mais alcance por vídeo-base | 1 semana |
| 3 | sugestões do agente a partir da Mineração e das métricas (Claude Agent SDK); tela "Hoje" | menos trabalho do dono | 1 semana |
| 4 | publicação por API: YouTube oficial primeiro; TikTok e Instagram via Postiz ou agendador, depois de pedir a auditoria do TikTok | escala de postagem | 1 a 2 semanas |
| 5 | Biblioteca compartilhada entre projetos, formatos com manifesto, exportar e importar projeto | prepara a venda | 1 semana |
| 6 | instalação para o primeiro cliente (SPEC-013) | receita de instalação | 1 semana |

**Pergunta ao dono (para a fila de tarefas, não decidida aqui):** o primeiro projeto real deve ser saúde com especialista de IA?
- **Recomendação:** começar por um nicho **não sensível** (casa, cozinha, beleza, tecnologia, finanças pessoais *sem* conselho de investimento) com afiliado de produto físico. **Nota 80.**
- **Efeito:** foge da regra do YouTube, do alvo do TikTok e da ANVISA, e o produto aparece na mão, como o TikTok Shop exige.
- **Alternativa:** saúde com "especialista" de IA. **Nota 35.** Só com oferta sem alegação de cura, selo de IA e personagem que não se apresenta como médico.

---

## Fontes (todas acessadas em 2026-12-11)

**Produtos**
- MakeUGC: https://www.makeugc.ai/pricing · https://www.makeugc.ai/
- Creatify: https://creatify.ai/pricing · https://creatify.ai/features/url-to-video
- Topview: https://www.topview.ai/pricing
- Arcads: https://www.arcads.ai/ · https://intercom.help/arcads/en/articles/17595066-how-does-arcads-pricing-work · preço de terceiros: https://www.eesel.ai/en/blog/arcads-ai-pricing
- Icon: https://icon.com/ · https://icon.com/pricing
- HeyGen: https://www.heygen.com/pricing
- Captions: https://www.captions.ai/pricing
- Higgsfield: https://higgsfield.ai/pricing.md · https://higgsfield.ai/genjutsu · https://higgsfield.ai/marketing-studio
- Google Flow: https://support.google.com/labs/answer/16526234 · https://one.google.com/about/ai-premium/
- Pippit: https://www.pippit.ai/ · https://www.pippit.ai/pricing
- AdCreative: https://www.adcreative.ai/
- Predis: https://predis.ai/pricing/
- ReelFarm: https://reel.farm/
- Blotato: https://www.blotato.com/pricing
- post-bridge: https://www.post-bridge.com/
- Glambase: https://www.glambase.app/
- Modelos do n8n: https://n8n.io/workflows/8270 · /8642 · /10000

**Repositórios** (estrelas, licença e último envio pela API do GitHub; endereço `https://github.com/` + nome)
- temporalio/temporal · PrefectHQ/prefect · dagster-io/dagster · hatchet-dev/hatchet · windmill-labs/windmill · n8n-io/n8n · celery/celery · rq/rq · python-arq/arq · coleifer/huey · Bogdanp/dramatiq · dbos-inc/dbos-transact-py · litements/litequeue · procrastinate-org/procrastinate · timgit/pg-boss
- FFmpeg/FFmpeg · Zulko/moviepy · kkroening/ffmpeg-python · remotion-dev/remotion · heygen-com/hyperframes · redotvideo/revideo · motion-canvas/motion-canvas · mifi/editly · mltframework/mlt · nexu-io/openmotion
- m-bain/whisperX · jianfch/stable-ts · francozanardi/pycaps · unconv/captacity · m1guelpf/auto-subtitle · remotion-dev/template-tiktok
- harry0703/MoneyPrinterTurbo · FujiwaraChoki/MoneyPrinterV2 · RayVentura/ShortGPT · gyoridavid/short-video-maker · mutonby/openshorts · zhouxiaoka/autoclip · ClipsAI/clipsai
- gitroomhq/postiz-app · inovector/mixpost · dreammis/social-auto-upload · wkaisertexas/tiktok-uploader · anwerj/youtube-uploader-mcp
- metabase/metabase · grafana/grafana · PostHog/posthog · umami-software/umami · plausible/analytics · dubinc/dub · shlinkio/shlink · thedevs-network/kutt · YOURLS/YOURLS · LinkStackOrg/LinkStack · sethcottle/littlelink
- anthropics/claude-agent-sdk-python · pydantic/pydantic-ai · langchain-ai/langgraph · crewAIInc/crewAI · artokun/comfyui-mcp · video-db/Director
- Comfy-Org/ComfyUI · runpod-workers/worker-comfyui · SaladTechnologies/comfyui-api · BennyKok/comfyui-deploy · comfy-deploy/comfydeploy · skypilot-org/skypilot · dstackai/dstack · vast-ai/vast-cli · pydn/ComfyUI-to-Python-Extension · bentoml/comfy-pack · Comfy-Org/comfy-cli
- minio/minio · seaweedfs/seaweedfs · deuxfleurs-org/garage

**Armazenamento e placas**
- Cloudflare R2: https://developers.cloudflare.com/r2/pricing/
- Backblaze B2: https://www.backblaze.com/cloud-storage/pricing
- RunPod: https://www.runpod.io/pricing
- SaladCloud: https://salad.com/pricing
- Vast.ai: https://vast.ai/pricing

**Políticas e casos**
- TikTok:
  - https://www.tiktok.com/community-guidelines/en/integrity-authenticity
  - https://support.tiktok.com/en/using-tiktok/creating-videos/ai-generated-content
  - https://newsroom.tiktok.com/helping-people-spot-and-understand-aigc-on-tiktok?lang=en-150
  - https://developers.tiktok.com/doc/content-sharing-guidelines
- TikTok Shop:
  - https://www.affiversemedia.com/tiktok-shop-ai-generated-videos-affiliate-trust/
  - https://ppc.land/tiktok-shops-quality-rules-ban-ai-voices-and-still-images-from-lives/
  - https://ppc.land/tiktok-shops-tightening-grip-new-rules-that-could-freeze-your-account/
  - https://www.change.org/p/ban-ai-generated-shoppable-videos-on-tiktok-shop
- Creator Rewards: https://www.sirency.com/blog/tiktok-creator-rewards-program-eligibility · https://stackinfluence.com/blog/tiktok-pay-per-view-what-creators-earn-in-2026
- YouTube:
  - https://techcrunch.com/2026/07/20/youtube-clarifies-policies-around-ai-slop-and-upsetting-videos/
  - https://www.tubefilter.com/2026/07/13/youtube-inauthentic-content-monetization-policy-update/
  - https://vidiq.com/blog/post/youtube-ai-monetization/
  - https://developers.google.com/youtube/v3/docs/videos/insert
- Meta:
  - https://techcrunch.com/2026/12/02/instagram-cracks-down-on-undisclosed-realistic-ai-generated-content/
  - https://techcrunch.com/2026/08/31/instagram-puts-new-limits-on-undisclosed-ai-profiles/
  - https://www.emarketer.com/content/instagram-s-algorithm-clamps-down-on-repurposed--unoriginal-photos-posts
  - https://developers.facebook.com/docs/instagram-platform/content-publishing
- Resumo de várias redes: https://www.socialpilot.co/blog/how-social-media-platforms-handle-ai-slops
- Shopee:
  - https://help.shopee.sg/portal/10/article/201777
  - https://www.divulganinja.com.br/blog/shopee-afiliados-10-perguntas-frequentes-erros
  - https://consumidormoderno.com.br/shopee-live-commerce-estrategia-vendas/
- Brasil:
  - CONAR: https://www.migalhas.com.br/depeso/456124/guia-conar-2026-o-que-todo-influenciador-precisa-saber-agora · https://propmark.com.br/digital/conar-atualiza-guia-de-publicidade-com-influenciadores-e-inclui-regras-sobre-ia/
  - PL 2338: https://www.congressonacional.leg.br/web/atividade/materias/-/materia/157233 · https://www.moneytimes.com.br/camara-vai-votar-a-ia-diz-motta-expectativa-e-apresentar-o-relatorio-no-dia-9-de-junho-gaep/
  - ANVISA: https://agenciagov.ebc.com.br/noticias/202607/viu-alguem-indicando-medicamento-ou-suplemento-alimentar-cuidado-pode-nao-ser-seguro · https://ictq.com.br/varejo-farmaceutico/medicos-de-ia-e-deepfakes-de-celebridades-as-estrategias-da-venda-irregular-de-suplementos-online
- Infoproduto: https://hotmart.com/pt-br/marketplace/produtos/i-a-afiliada/G104478454I
