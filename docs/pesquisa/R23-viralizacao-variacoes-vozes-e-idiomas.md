# R23 — Viralização, variações, vozes e idiomas (pesquisa de 2026-12-11)

Só pesquisa na web. Nenhum gasto. Nenhum dado do projeto foi enviado para fora.
Complementa o R2 (voz e idiomas), o R16b (voz e boca) e a SPEC-005 (dublar). O que já estava nesses três aparece só como referência.

**Marcas**

| Marca | Significado |
|---|---|
| 📊 | Publicado. Tem endereço; todos os endereços foram acessados em 11/12/2026. |
| 🧮 | Calculado por nós. A conta aparece ao lado. |
| 💭 | Estimativa. A base é dita. |
| **[OF]** | Documento oficial da plataforma. |
| **[EST]** | Estudo ou base grande de terceiros. |
| **[OP]** | Operador, agência ou fornecedor. "Dica de curso" sem dado entra aqui, como relato. |
| **[NC]** | Não confirmado. Veio de resumo de busca ou de memória, ou a página não abriu. |

Câmbio usado: US$ 1 = R$ 5,73 (o mesmo do R2, 09/12/2026). Placa alugada: US$ 0,70 por hora (R2/R3).

**Limite desta pesquisa.** A cota de buscas na web da sessão (200, somando todos os agentes) acabou no meio do trabalho. Ficaram sem confirmação:
- o Kwai (como recomenda e como paga);
- a lista oficial de países do TikTok Shop;
- as vendas por país;
- as comissões do Brasil por categoria;
- avaliação de vozes em pt-BR feita por brasileiros.

Tudo isso está marcado no texto e listado na seção "O que não foi confirmado".

---

## Resumo (15 linhas)

1. **As redes medem proporções e mostram o vídeo a quem não segue.**
   - O TikTok diz que número de seguidores "não é fator direto" 📊[OF].
   - O Instagram olha tempo assistido, curtidas por alcance e **envios por alcance** 📊[OF].
   - Vídeo de 8–25 s ganha quando é visto até o fim, revisto e enviado.
2. **Os primeiros 2–3 s decidem a maior parte.** No TikTok, 50% do efeito de um anúncio acontece nos 2 primeiros segundos 📊[OF]. O produto precisa aparecer já no primeiro quadro 📊[OF TikTok Shop].
3. **O gancho que mais vende produto é o de preço** ("SIM, custou só 23,90"). Na maior base de anúncios publicada, ele está no topo tanto em taxa de acerto quanto em gasto 📊[OP Motion, 550 mil anúncios].
4. **Trocar só o gancho de um vídeo-base é prática padrão** de quem testa criativos: 3 a 5 por vez 📊[OP]. Nenhuma rede publica "quantas variações viram repetido".
   - TikTok, Instagram e YouTube punem conteúdo "sem nada novo".
   - Instagram e YouTube punem **a conta ou o canal inteiro** 📊[OF].
   - Por isso a variação precisa mudar o que se **vê e ouve** no começo, não só o texto.
5. **Duração para vender: 8–25 s não perde.**
   - Venda por mil visualizações: US$ 120 abaixo de 15 s contra US$ 134 entre 30 e 60 s 📊[OP Hubfluence, 12,9 mil vídeos].
   - Pagamento por visualização no TikTok exige vídeo de mais de 1 minuto [NC]. Shorts paga em qualquer duração 📊[OF].
6. **Cauda longa é a regra.**
   - Só ~5% dos vídeos passam de 10× a mediana da própria conta 📊[OP viral.app, 3,3 mi vídeos].
   - Para ter 90% de chance de achar um vencedor são precisos ~45 vídeos por produto ou ângulo 🧮.
   - O vídeo de 9 s com 70% do resultado da amiga é o padrão, não sorte.
7. **Decidir em dois tempos.**
   - Em 24 h, pelo gancho e pela retenção, que estabilizam com poucas centenas de visualizações.
   - Em 72 h ou mais, pela venda por mil visualizações. Com ~1,2 venda por mil, um vídeo de 2 mil visualizações é ruído 🧮.
8. **Rosto ou sem rosto na roupa: não há estudo de conversão.**
   - Rosto dá mais engajamento em foto (+38% curtidas, 2014) 📊[EST].
   - Só o corpo é aceito pelo TikTok Shop se a peça real aparece.
   - Recomendação: testar 40% sem rosto, 40% com rosto (ambos "quarto de gente comum") e 20% editorial como controle 💭.
9. **Carrossel no Instagram ganha em salvamentos e engajamento; o Reels ganha em alcance novo** 📊[EST]. No TikTok, foto com link de produto existe ("Shoppable Photos"), mas não está confirmada no Brasil [NC].
10. **Sósia de atriz famosa: não fazer.**
    - No Brasil, uso comercial de imagem identificável gera indenização sem provar prejuízo (CC art. 20; Súmula 403 do STJ).
    - Nos EUA, a "evocação" já basta (Midler, Waits, White).
    - Meta e YouTube comparam rostos com famosos automaticamente 📊[OF].
11. **Rótulo de IA é obrigatório** no TikTok para pessoa ou cena realista desde 24/09/2026 📊[OF].
    - O TikTok Shop dos EUA proíbe IA que mostre efeito do produto que ele não tem 📊[OP citando OF].
    - O TikTok Shop dos EUA também proíbe voz de IA em LIVE. Para vídeo gravado a regra é ambígua; no Brasil, [NC].
12. **Vozes: VoxCPM2 (Apache, 48 kHz, voz por descrição, ~8 GB) é a base mais forte para criar 50–200 vozes originais.**
    - Desafiantes: Qwen3-TTS VoiceDesign, MOSS-TTS v1.5 e o novo **ZONOS3-Mini** (Apache, 43 idiomas com português).
    - Nenhum modelo aberto tem nota publicada em pt-BR: é preciso teste cego com ouvintes brasileiros.
13. **A voz "rouca/falhada" vem, provavelmente, da corrente fala sintética → Seed-VC 22 kHz** com referência curta e sintética, poucos passos e tom desalinhado.
    - Conserto principal: gerar direto na voz desenhada (48 kHz), ou treinar um RVC por personagem.
    - Ajustes no Seed-VC: `auto-f0-adjust`, 40–50 passos, referência de 15–30 s.
14. **Idiomas: dublar o mesmo vídeo custa ~R$ 0,25–0,40 por idioma num vídeo de 20 s** (tradução + voz + boca) 🧮💭. Regerar tudo custa o vídeo inteiro de novo. Além da fala, mudam texto, moeda, produto disponível, gírias, elenco e conta.
15. **Ordem sugerida de idiomas:** pt-BR → espanhol do México → inglês dos EUA 💭. Plano de vozes em 3 fases: US$ 1–2, US$ 8–12 e US$ 10–15 de placa 🧮💭.

---

## 1. Como os sistemas de recomendação decidem

### 1.1 O que as plataformas dizem

| Rede | Sinais declarados | Fonte |
|---|---|---|
| **TikTok** | Interações (curtir, compartilhar, seguir, comentar), informações do vídeo (legenda, som, hashtags) e, com peso menor, ajustes do aparelho. Exemplo de sinal forte: "se a pessoa termina de ver um vídeo mais longo". Seguidores e sucesso passado "não são fatores diretos". Conteúdo duplicado, já visto ou spam não é recomendado. | 📊[OF] https://newsroom.tiktok.com/en-us/how-tiktok-recommends-videos-for-you |
| **TikTok** (transparência) | Prevê se a pessoa vai "passar certo tempo vendo", curtir, compartilhar, comentar ou marcar "Não tenho interesse". Quando os primeiros da fila ficam "parecidos demais", troca alguns para dar variedade. | 📊[OF] https://www.tiktok.com/transparency/en-us/recommendation-system/ |
| **TikTok** (regras, em vigor desde 24/09/2026) | "Material não original ou reaproveitado sem nada novo" fica fora do Para Você. Conteúdo realista feito ou muito editado por IA **precisa de rótulo**; sem ele pode ser removido, restringido ou rotulado pela rede. Ferramentas de automação e scripts são proibidos. | 📊[OF] https://www.tiktok.com/community-guidelines/en/integrity-authenticity/ |
| **Instagram Reels** | Três sinais principais: tempo assistido, curtidas e envios. Nas estatísticas: "tempo médio assistido, curtidas por alcance, envios por alcance". Envios pesam mais para quem não segue. "A taxa importa mais que a contagem." Cerca de metade dos vídeos é vista sem som. Reels com logotipo de outro app são rebaixados. | 📊[OF, Mosseri via Buffer] https://buffer.com/resources/instagram-algorithms/ ; [NC] https://www.socialmediatoday.com/news/instagram-shares-algorithm-insights-2025/738034/ |
| **Instagram** (originalidade) | Bordas, marca d'água, mudança de velocidade e "trocar só a legenda" não tornam um post original. A punição é **por conta**: se a maioria dos posts não for original, a conta sai das recomendações para quem não segue. Ela volta quando "parcela significativa" dos posts dos últimos 30 dias for original. Vale também para fotos e carrosséis desde 30/04/2026. | 📊[OF] https://creators.instagram.com/original-content-guidelines/ ; 📊 https://www.socialmediatoday.com/news/instagram-expands-originality-reach-penalties/819016/ |
| **Instagram** (Reels de teste) | Mostra o Reel primeiro só para quem não segue. Se for bem nas **primeiras 72 h**, pode ir para os seguidores. É um teste A/B nativo. | 📊[OF] https://creators.instagram.com/blog/instagram-trial-reels [NC no texto completo] |
| **YouTube Shorts** | Desde 31/03/2025, visualização = "vezes que o Short começa a tocar ou repete". A métrica antiga virou "visualizações engajadas", que é a base do pagamento. A estatística "viu ou passou adiante" é o sinal principal. | 📊[OF] https://support.google.com/youtubecreatorstudio/answer/2991785 ; https://techcrunch.com/2025/03/26/youtube-is-changing-how-youtube-shorts-views-are-counted |
| **YouTube** (conteúdo "inautêntico", 15/07/2025) | Sem monetização: "conteúdo com cara de molde", "variação mínima entre vídeos" e "conteúdo de IA feito com moldes genéricos que dão impressão de produção em massa". Vale **por canal**. | 📊[OF] https://support.google.com/youtube/answer/1311392 |
| **Kwai** | Não confirmado. Sem documento oficial de ranqueamento encontrado antes do fim da cota de buscas. | [NC] |

### 1.2 O que os estudos dizem

- **Teste com contas-robô (2025, SIGIR):** "assistir é o fator de personalização mais forte, depois seguir". O efeito cresce com mais tempo assistido e com reprises. A semelhança entre feeds de robôs iguais caiu de ~35% para 10–11%, ou seja, o TikTok explora muito mais que antes 📊[EST] https://arxiv.org/html/2504.18140v1 .
- **Monolith (artigo da ByteDance):** o modelo aprende em tempo real com o retorno do serviço. Na prática, as primeiras horas de um vídeo realimentam a distribuição quase na hora 📊[EST] https://arxiv.org/abs/2209.07663 [NC: só o resumo].
- **"Teste em lotes" de audiência** (mostrar a 300, depois a 1.000, e assim por diante) é folclore de operador. O TikTok não confirma. O mais próximo de oficial são os Reels de teste do Instagram.

### 1.3 O que isso significa para vídeos de produto de 8–25 s

1. **Vídeo curto ganha em percentual assistido e reprise.**
   - Laço perfeito: o último quadro emenda no primeiro.
   - Informação pequena que pede segunda olhada: preço, detalhe, "olha o tamanho".
   - No Shorts, cada repetição conta como visualização 📊[OF].
2. **Envio é o passaporte para quem não segue** (Instagram). "Manda pra tua amiga que…", preço chocante e utilidade incomum fazem a pessoa enviar.
3. **Gancho enganoso volta contra o vídeo.** "Não tenho interesse" e passar adiante rápido são sinais negativos declarados.
4. **Legenda e texto viram busca.** O TikTok lê legenda, som e hashtags 📊[OF]. Colocar o nome do produto e o termo que o comprador digitaria ("luminária de mesa barata") 💭.
5. **Conta nova não é castigada por ter poucos seguidores** 📊[OF TikTok]. Mas no Instagram a originalidade é avaliada **por conta** 📊[OF]. Conta que só posta variações rasas perde o alcance de todas.

---

## 2. Ganchos

### 2.1 Evidência de que o começo decide

| Dado | Fonte |
|---|---|
| "50% do impacto de um anúncio no TikTok acontece nos 2 primeiros segundos"; os primeiros 6 s somam ~90% do efeito em lembrança do anúncio. Mede **lembrança**, não venda. | 📊[OF] TikTok Marketing Science e MediaScience, https://ads.tiktok.com/business/en/blog/resonance-key-factor-ad-effectiveness |
| "Gancho em 3 s" e "produto claramente visível no primeiro quadro" | 📊[OF] TikTok Shop Seller University (EUA), https://seller-us.tiktok.com/university/course?learning_id=5970955314923306&content_id=5970955314661162 |
| Facebook/Nielsen (2015): até 47% do valor da campanha em vídeo nos 3 primeiros segundos | [NC] número antigo, original não lido: https://www.marketingdive.com/news/facebook-offers-tips-for-converting-tv-ads-to-mobile/448510/ |
| "63% dos vídeos de maior clique mostram a mensagem em 3 s" e "73% dos anúncios falham em 3 s" | [OP][NC] circulam muito, sem fonte primária. **Não usar.** |

### 2.2 Que tipo de gancho vende produto

- **Motion Creative Benchmarks 2026** (anúncios na Meta, set/2025–jan/2026, mais de 550 mil anúncios, ~US$ 1,3 bi de gasto) 📊[OP] https://runneth.com/library/research/creative-benchmarks-2026/top-hook-tactics
  - **Maior taxa de acerto** (6–11% contra 4–8% da média): novidade, anúncio de promoção, **âncora de preço**, urgência.
  - **Mais gasto em relação à quantidade de criativos:** sorteio, **âncora de preço**, anúncio, só a oferta.
  - **A âncora de preço está no topo das duas listas.** Ressalva: o período inclui Black Friday e Natal.
- **Seller University do TikTok Shop** recomenda abrir com "curiosidade, afirmação ousada, pergunta ou benefício claro" 📊[OF] https://seller-es.tiktok.com/university/essay?knowledge_id=4697879566993172&lang=en-GB .
- **Os exemplos do dono se encaixam assim:**

| Texto | Tipo de gancho |
|---|---|
| "Sinto muito por quem comprou ontem" | urgência + medo de ter perdido |
| "Devia ter visto isso antes de comprar" | curiosidade + arrependimento |
| "SIM, essa luminária custou só 23,90" | âncora de preço + resposta a objeção |
| "POV: a saia de R$ 24,99 que vai com qualquer look" | identificação + preço |

**Atenção às regras do TikTok Shop para conteúdo de IA** (EUA, 02/09/2026) 📊[OP citando OF] https://www.auditsocials.com/blog/tiktok-shop-ai-generated-content-product-rules-us-2026
- É proibido usar IA para mostrar um efeito central que o produto real não tem.
- É proibido "antes e depois" com tempo comprimido.
- É proibido mudar quantidade ou kit.
- É proibido animar produto parado.

Consequência: **os ganchos "antes/depois" só podem usar imagem real do produto**, nunca efeito gerado.

### 2.3 Modelos de frase reaproveitáveis (54 modelos)

São modelos de trabalho tirados dos tipos acima, não dados. `[P]` = produto, `[R$]` = preço, `[X]` = dor ou uso.

**Universais por tipo (pt-BR → en)**

| Tipo | pt-BR | en |
|---|---|---|
| Preço chocante | "SIM, esse [P] custou só [R$]" | "Yes, this [P] was only [$]" |
| Preço chocante | "Achei o [P] de [R$] que parece de [R$×5]" | "Found the [$] [P] that looks like [$×5]" |
| Urgência / perda | "Sinto muito por quem comprou ontem" | "Sorry to everyone who bought this yesterday" |
| Arrependimento | "Devia ter visto isso antes de comprar o meu" | "Wish I'd seen this before buying mine" |
| Erro | "Para de comprar [P] errado: olha isso" | "Stop buying the wrong [P]" |
| Erro | "O erro que todo mundo comete com [X]" | "The mistake everyone makes with [X]" |
| Curiosidade | "Ninguém fala desse [P]…" | "Nobody talks about this [P]…" |
| Curiosidade | "Não esperava que isso fosse funcionar" | "I didn't expect this to work" |
| Prova social | "Esgotou 3 vezes e eu entendi por quê" | "Sold out 3 times and now I get why" |
| Prova social | "O [P] que tá todo mundo comprando" | "The [P] everyone's buying right now" |
| Antes/depois (só real) | "Meu [X] antes e depois desse [P]" | "My [X] before and after this [P]" |
| POV | "POV: você achou o [P] de [R$] que resolve [X]" | "POV: you found the [$] [P] that fixes [X]" |
| Pergunta | "Você ainda [faz X] desse jeito?" | "Are you still [doing X] like this?" |
| Negação | "Não compre [P] antes de ver isso" | "Don't buy a [P] until you see this" |
| Negação | "Isso não é propaganda, eu só tô chocada" | "Not sponsored, I'm just shocked" |

**Moda**
1. "POV: a [peça] de [R$] que vai com qualquer look"
2. "3 jeitos de usar a mesma [peça] de [R$]"
3. "Provando a [peça] mais vendida do TikTok Shop no corpo real"
4. "Tamanho [M/GG]: veste assim, ó"
5. "Parece de loja cara, mas custou [R$]"
6. "A calça que acabou com meu problema de [cintura/comprimento]"
7. "Tecido grosso ou fininho? Olha de perto"
8. "Devia ter comprado em todas as cores"

**Beleza e perfume**
1. "Cheiro de perfume importado por [R$]"
2. "Perguntaram 4 vezes que perfume era esse hoje"
3. "Esse [produto] durou [N] horas na minha pele"
4. "Para de gastar com [marca cara]: esse faz igual" (não citar marca de terceiro de forma enganosa)
5. "Minha rotina de [X] de [R$] no total"
6. "O [produto] que esgotou na [loja]"
7. "Pele oleosa, olha o teste de 8 horas" (só filmagem real)
8. "Se você tem [X], salva esse vídeo"

**Casa**
1. "SIM, essa [luminária] custou só [R$]"
2. "O achadinho que mudou meu [quarto/cozinha]"
3. "Coisas da casa que eu devia ter comprado antes"
4. "Montei em 2 minutos, sem ferramenta"
5. "Meu [cômodo] de [R$] em 15 segundos"
6. "Esse organizador cabe [N] coisas, olha"
7. "Visita achou que era planejado"
8. "Para de sofrer com [X]: [R$] resolve"

**Eletrônico**
1. "Fone de [R$] que faz o que o de [R$×10] faz"
2. "Testei a bateria: [N] horas ligada"
3. "O acessório que todo [celular/carro] devia ter"
4. "Não compre [carregador/fone] sem ver isso"
5. "Isso é de [R$]?"
6. "3 coisas que eu não sabia que esse [P] fazia"
7. "Comparei o barato com o caro, olha a diferença"
8. "Funciona mesmo? Testei por uma semana"

**Infoproduto** (sem promessa de ganho, que é regra das redes e do CONAR)
1. "O que eu queria saber quando comecei [X]"
2. "3 erros que te impedem de [resultado]"
3. "Você não precisa de [coisa cara] para [resultado]"
4. "Por que seu [X] não funciona (e o que fazer)"
5. "Salve isso antes de [ação]"
6. "Ninguém te conta isso sobre [X]"
7. "Em [N] segundos: o método que eu uso para [X]"
8. "Se você [situação], esse vídeo é pra você"

### 2.4 Teste de ganchos: prática, ganho e limite de variações

**É prática comum?** Sim, entre anunciantes.
- A Motion recomenda variar "só o gancho e manter o corpo idêntico", 3 a 5 por vez, com orçamento igual.
- Medir os 3 s e a taxa de clique todo dia.
- Ficar com os 2 melhores e aposentar o gancho que cair 20% ou mais 📊[OP] https://runneth.com/blog/best-dtc-meta-ad-hooks-2025 .

**A própria plataforma faz isso.** O TikTok Symphony Creative Studio gera "várias variações de conteúdo existente" e **rotula tudo como IA sozinho** 📊[OF] https://ads.tiktok.com/resources/help/article/about-symphony-creative-studio?lang=en [NC: lido via resumo].

**Ganho publicado de "trocar só o gancho":** nenhum número confiável encontrado. O que existe é concentração:
- em jogos, 2% das variações de criativo ficam com 53% do gasto 📊[OP] AppsFlyer, https://appsflyer.com/resources/reports/creative-optimization [NC: via resumo];
- os 10% melhores vídeos de TikTok Shop fazem 54% da venda 📊[OP] Hubfluence, https://www.hubfluence.io/blog/tiktok-shop-benchmarks .

**Quantas variações antes de virar repetido?** Nenhuma rede publica número.
- **TikTok:** troca vídeos "parecidos demais" no mesmo feed e tira do Para Você o que não tem "nada novo" 📊[OF].
- **Instagram:** trocar a legenda não conta, e a avaliação é por conta em 30 dias 📊[OF].
- **YouTube:** "variação mínima entre vídeos" tira o dinheiro do canal 📊[OF].
- **Meta Ads (Andromeda):** agências relatam que anúncios parecidos são agrupados como um só; o limiar "60% de semelhança" é deles, não da Meta [OP][NC] https://www.jonloomer.com/meta-andromeda/ .

**Regra prática (💭, com base no acima):**
- até **5 variações de gancho por vídeo-base**;
- cada uma muda a **primeira cena** (enquadramento, ação, cenário ou personagem) **e** a primeira fala, não só o texto por cima;
- no máximo 1 variação do mesmo vídeo-base por conta a cada 48 h;
- as demais vão para outras contas ou outros dias;
- cada conta precisa ter a maior parte dos posts do mês claramente diferentes entre si.

---

## 3. Estrutura que converte em 8–25 s

### 3.1 Roteiro oficial do TikTok Shop

Fontes 📊[OF]: https://seller-es.tiktok.com/university/essay?knowledge_id=4697879566993172&lang=en-GB e https://seller-us.tiktok.com/university/course?learning_id=5970955314923306&content_id=5970955314661162

| Momento | O que fazer |
|---|---|
| 0–3 s, gancho | Produto visível no primeiro quadro; texto grande |
| até 5 s, demonstração | "Mostre o produto rápido, nos primeiros 5 segundos" |
| Benefício e prova | Produto em uso resolvendo a dor; rosto ou mãos usando |
| Preço e escassez | Frete grátis, desconto, tempo limitado |
| Chamada final | Dizer exatamente o que fazer, com seta para o link |

Também recomendado:
- legenda sempre;
- sons em alta (veja 3.2);
- renomear a etiqueta do produto ("Mais barato no TikTok Shop");
- evitar imagem parada sem produto e promessa enganosa.

**Para roupa** 📊[OF] https://seller-us.tiktok.com/university/course?learning_id=5015540801488686&content_id=6742106066110254 : mostrar frente, lado e costas, detalhe do tecido, como veste e que tamanho, e combinar com outras duas peças.

**Regra de qualidade (EUA, 23/05/2026)** 📊[OP citando OF] https://ppc.land/tiktok-shops-quality-rules-ban-ai-voices-and-still-images-from-lives/
- Pelo menos 3 s de imagem em movimento.
- Proibido vídeo só de fotos paradas sem rosto e sem o produto físico.
- Proibida voz de IA ou gravada em LIVE. O mesmo artigo diz que vale para "LIVEs e vídeos compráveis", mas só detalha a regra para LIVE.
- **Brasil: não confirmado.** Fica como risco (seção 10).

**Ritmo de cortes** 💭 (relato comum de operadores, sem número publicado confiável): troca de plano a cada 1–2 s, texto que muda junto com a fala, nada parado mais de 2 s.

### 3.2 Música em alta ou som original

- **Empresas não podem usar a biblioteca geral de músicas** em uso comercial. A Biblioteca de Música Comercial tem ~1 milhão de faixas liberadas 📊[OF] https://ads.tiktok.com/help/article/commercial-music-library .
- Se isso vale para afiliado em conta pessoal é afirmação de fornecedores, **não confirmada no texto oficial** [NC].
- **Shopee Vídeo proíbe música com direito autoral** 📊[OF] https://shopee.com.br/blog/shopee-video-o-que-e-como-usar/ .
- No YouTube, usar música divide a receita do Short com a indústria musical 📊[OF] https://support.google.com/youtube/answer/12504220 .
- **Recomendação:** voz do personagem + trilha da biblioteca comercial ou trilha própria. Nunca música da biblioteca geral em vídeo de venda.
- Como metade das pessoas vê sem som (Instagram), o **texto na tela carrega a mensagem sozinho**.

### 3.3 Duração ótima por objetivo

| Objetivo | Duração | Base |
|---|---|---|
| Venda no TikTok Shop | 15–40 s pelo guia oficial; **8–25 s não perde** | 📊[OF] guia; 📊[OP] Hubfluence (12.881 vídeos que venderam, EUA, out/2026), venda por mil visualizações: <15 s **US$ 120** · 15–30 s US$ 129 · 30–60 s US$ 134 · 1–3 min US$ 127 · >3 min US$ 90; mediana de duração 31 s |
| Shopee Vídeo | até 30 s recomendado; produto inserido no vídeo para ganhar comissão | 📊[OF] blog Shopee, 08/10/2026 |
| Clique no link da bio (infoproduto) | 15–30 s 💭 | sem dado publicado; mesma lógica do gancho e da prova |
| Pagamento por visualização no TikTok (Creator Rewards) | **mais de 1 min**, 10 mil seguidores, 100 mil visualizações em 30 dias, sem publicidade | [OP][NC] https://buffer.com/resources/tiktok-creativity-program/ ; vídeo de venda não entra |
| YouTube Shorts (Programa de Parcerias) | qualquer duração; 45% da parte proporcional às visualizações engajadas | 📊[OF] https://support.google.com/youtube/answer/12504220 (a ferramenta de leitura citou uma exigência nova de 10 mi de visualizações em 90 dias a partir de 01/02/2027: **reconferir na página**) |
| Kwai e Facebook | — | [NC] |

**Leitura:** venda e monetização por visualização pedem formatos diferentes. A máquina deve ter dois moldes:
- "venda": 9–20 s;
- "monetização": mais de 60 s, sem link de venda.

---

## 4. Roupa: rosto ou sem rosto? simples ou glamouroso? carrossel?

### 4.1 O que existe de dado

- **Rosto em foto (2014):** 1,1 milhão de fotos do Instagram. Com rosto, +38% de chance de curtidas e +32% de comentários. Número, idade e gênero dos rostos não mudaram nada. Não mede vídeo nem venda 📊[EST] https://www.news.gatech.edu/news/2014/03/20/face-it-instagram-pictures-faces-are-more-popular .
- **Rosto contra só o corpo em vídeo de roupa, medindo venda:** **nenhum estudo encontrado.** Um guia de fornecedor de 2026 diz que o TikTok "incentiva mostrar o rosto" e que contas sem rosto "abrem mão de alguma confiança", sem dado [OP] https://www.hubfluence.io/blog/faceless-tiktok-shop-affiliate .
- **Por que tantas afiliadas mostram só o corpo** (Digiday, 30/06/2025) 📊[OP] https://digiday.com/media/wtf-is-behind-the-explosion-of-faceless-creators :
  - querem criar sem virar figura pública;
  - as marcas pagam por desempenho;
  - as redes pesam menos seguidores;
  - a IA facilita ter várias contas.
  - Exemplo citado: uma rede de afiliados foi de 5 mil a 21 mil membros em 3 meses; o fundador fala em "100, 200 posts por dia" por operador [relato extremo].
  - "Identificação do público" e "foco na peça" são raciocínio, sem dado. O primeiro tem apoio indireto no estudo de tamanhos de corpo abaixo.
- **"Gente comum" contra produção caprichada:**
  - Anúncios feitos por criadores têm +70% de clique e +159% de engajamento contra anúncios comuns no mesmo custo 📊[OF via eMarketer] https://emarketer.com/content/creator-led-ads-drive-70--higher-ctr-159--higher-engagement [NC: página não abriu].
  - Estudo do TikTok na Ásia (2026): "3 em 4 pulam o que parece produzido ou falso demais" [NC: só resumo].
  - System1 × TikTok (887 anúncios): anúncios "sem graça" convertem 27% menos 📊[EST] https://lbbonline.com/news/System1-TikTok-Short-Form-Platform-Success [NC].
  - Nenhum estudo compara diretamente "quarto" com "editorial" em venda.
- **Diversidade de corpos (resultados mistos, medindo atitude e não venda):**
  - Mulheres preferiram e tiveram mais intenção de compra com modelo plus size sem retoque (Journal of Advertising Research, ~200 mulheres) [EST][NC].
  - Outro estudo mostra que o efeito depende da distância entre o corpo de quem vê e o da modelo 📊[EST] https://news.asu.edu/20100316_business_admodelsize .
- **Relato de operador:** uma criadora de provador em vários tamanhos (126 mil seguidores) fala em ~US$ 5 mi de vendas desde nov/2024, com "sistema repetível" e não com viral avulso [OP] https://www.glossy.co/fashion/what-works-to-drive-sales-on-tiktok-shop-has-changed-creators-say/ .

### 4.2 Recomendação para a máquina (💭, a partir do acima)

| Braço | Parcela inicial | Como é |
|---|---|---|
| A. Só o corpo, provador "de verdade" | 40% | Espelho do quarto, luz de janela, celular na mão, mão mexendo no tecido, frente, lado e costas |
| B. Com rosto, mesmo cenário simples | 40% | Personagem original (nunca sósia), expressão de reação ao gancho |
| C. Editorial ou "glamour" | 20% | Controle: estúdio, luz bonita, modelo posando |
| Corpo | em A e B | 1 a 2 tipos de corpo por peça; plus size sempre que a peça tiver tamanho grande |

Depois de ~30 posts por braço, redistribuir pelo que vence em **venda por mil visualizações** e clique no produto, não em curtidas.

**Atenção:** no TikTok Shop a peça mostrada precisa ser a peça entregue. Roupa "vestida por IA" tem de corresponder ao produto real em cor, caimento e tecido 📊[OP citando OF] https://cedcommerce.com/blog/tiktok-shop-updates-ai-labeling-guidance-for-cross-border-sellers/ .

### 4.3 Carrossel de "fotos de revista" depois do vídeo

**Instagram:**

| Estudo | O que mediu |
|---|---|
| Socialinsider (67,5 mi de posts) 📊[EST] https://www.socialinsider.io/instagram-benchmarks | Taxa de engajamento: carrossel 0,55% contra Reels 0,52% (2025); 0,50% contra 0,48% no 3º tri/2026 |
| Socialinsider (out/2025–mar/2026, 21,3 mi de posts) 📊[EST] https://www.socialinsider.io/social-media-benchmarks/instagram-engagement-report | Mediana por post: Reels 33 comentários, 35 salvamentos, 5 compartilhamentos; carrossel 25, **37**, 3 |
| Buffer (~4 mi de posts, 2022–2024) 📊[EST] https://buffer.com/resources/instagram-reach-engagement-analysis/ | Reels têm +36% de alcance que carrossel; carrossel tem +12% de engajamento que Reels |

**Leitura:** o Reels busca gente nova; o carrossel guarda e engaja quem já viu. Desde 30/04/2026 a regra de originalidade vale também para carrossel 📊[OF].

**TikTok:**
- Carrossel de fotos contra vídeo: +3% de alcance, +81% de taxa de engajamento, −1/3 de compartilhamentos 📊[EST] https://www.fanpagekarma.com/insights/carousel-vs-video-performance-tiktok-instagram/ .
- **"Shoppable Photos"** (2 ou mais fotos com link de produto) existe 📊[OP] https://lindseygamble.com/blog/tiktok-shop-expands-to-shoppable-photos . Disponibilidade no Brasil e comissão padrão: [NC].
- Lembrete: vídeo só de fotos paradas, sem rosto nem produto físico, é proibido como **vídeo comprável** nos EUA.

**Recomendação 💭:**
- O carrossel não vai "colado" no fim do vídeo. Ele entra como **post separado**, no dia seguinte ao vídeo que for bem: 3 a 5 fotos do mesmo personagem e da mesma peça, e a última com preço e chamada.
- No Instagram, publicar como carrossel misto (vídeo + fotos) é permitido, mas não há dado sobre ele [NC].
- As fotos precisam ser originais. Fotos de catálogo do vendedor contam como reaproveitamento.

---

## 5. Sósia de celebridade (não é parecer jurídico)

### 5.1 Brasil

| Norma ou caso | O que diz | Fonte |
|---|---|---|
| Constituição, art. 5º X e XXVIII "a" | Imagem inviolável, com indenização; protege "a reprodução da imagem e voz humanas" | [NC: texto conhecido, não reaberto] |
| **Código Civil, art. 20** | O uso da imagem pode ser proibido a pedido da pessoa, com indenização se atingir honra ou boa fama **"ou se se destinarem a fins comerciais"**. Fim comercial basta | 📊[OF] https://www.planalto.gov.br/ccivil_03/leis/2002/l10406compilada.htm |
| Código Civil, art. 12 | Pode-se exigir que cesse a ameaça ou lesão e pedir perdas e danos | idem |
| **Súmula 403 do STJ** | "Independe de prova do prejuízo a indenização pela publicação não autorizada de imagem de pessoa com fins econômicos ou comerciais" | [NC: texto visto em resumo; a página do STJ recusou a leitura] |
| Carolina Ferraz × Editora Três | R$ 240 mil de dano moral + R$ 120 mil de dano material por uso publicitário da imagem | [NC] https://www.migalhas.com.br/quentes/168277/editora-indenizara-carolina-ferraz-por-uso-indevido-de-imagem |
| REsp 1.772.593 | Sem dano para torcedor no meio da multidão. O teste é a pessoa estar **individualizada e identificável** | [NC] Migalhas |
| Deepfake de cantora falecida (TJSP) | 150 salários mínimos (~R$ 198 mil) à filha | [NC] https://www.migalhas.com.br/depeso/390642/memoria-da-pessoa-falecida-em-deepfake-de-elis-regina |
| CONAR, guia de influenciadores (desde 13/05/2026) | Conteúdo feito ou editado com IA segue as mesmas regras éticas da publicidade comum; pede transparência | 📊[OP] https://propmark.com.br/digital/conar-atualiza-guia-de-publicidade-com-influenciadores-e-inclui-regras-sobre-ia/ |
| PL 2338/2023 (lei de IA) | **Ainda não é lei**: aguarda parecer do relator na comissão especial da Câmara | 📊[OF] https://www.camara.leg.br/proposicoesWeb/fichadetramitacao?idProposicao=2487262 |
| Lei 15.123/2025 | Aumenta a pena de violência psicológica contra a mulher feita com IA que altera imagem ou voz | 📊[OF] https://planalto.gov.br/ccivil_03/_Ato2023-2026/2025/Lei/L15123.htm |
| LGPD | Dado biométrico é sensível; treinar rosto com fotos de pessoa real exige base legal (em geral consentimento) | [NC] |

**Caso específico de sósia em propaganda no STJ:** não encontrado. Pela regra (fim comercial + pessoa identificável), um rosto feito para ser "muito parecido" com uma atriz e usado para vender é exatamente o caso que o art. 20 e a Súmula 403 cobrem. Isso é inferência, não decisão.

### 5.2 Estados Unidos e Europa

- **Evocação basta** [NC: fontes de escritórios, não os acórdãos] https://www.reedsmith.com/en/perspectives/ai-in-entertainment-and-media/2024/02/rights-of-publicity :
  - Midler × Ford (1988): cantora imitadora.
  - Waits × Frito-Lay (1992): imitador de voz; US$ 2,5 mi.
  - White × Samsung (1992): robô que "lembrava" a apresentadora.
- **Nova York (GBL §396-b, em vigor desde 09/06/2026):** anúncio com "intérprete sintético" exige aviso visível; multa de US$ 1.000 e depois US$ 5.000. Fica de fora a IA usada só para **traduzir** um intérprete humano. Réplica de pessoa conhecida cai no direito de imagem 📊[OP] https://www.morganlewis.com/pubs/2026/12/digitally-created-performers-in-ads-new-yorks-new-disclosure-rule .
- **Califórnia:** AB 2602 e AB 1836, sobre réplicas digitais [NC]. **Tennessee:** ELVIS Act [NC].
- **Lei federal NO FAKES:** aprovada na comissão do Senado em 18/06/2026, travada no plenário em 30/09/2026. **Não é lei** 📊[OP] https://www.afterlife.ai/no-fakes-act-explained .
- **União Europeia:** a regra de aviso de deepfake (AI Act, art. 50) vale desde 02/08/2026 e não foi adiada 📊[OP] https://www.joneswalker.com/en/insights/blogs/ai-law-blog/yes-august-2-still-matters-the-eu-approved-a-high-risk-ai-delay-but-most-trans.html [NC no EUR-Lex].

### 5.3 Plataformas

- **TikTok:** rótulo obrigatório para IA realista 📊[OF].
  - Proíbe semelhança de figura pública usada em **endosso** 📊[OF] https://www.tiktok.com/safety/en/policies-and-engagement/protecting-elections .
  - O TikTok Shop proíbe "uso não autorizado da semelhança ou voz de outra pessoa e endosso fabricado" 📊[OP citando a Seller Academy, 13/11/2026] https://cedcommerce.com/blog/tiktok-shop-updates-ai-labeling-guidance-for-cross-border-sellers/ .
- **Meta:**
  - "Info de IA" automática em anúncios desde 01/06/2026 📊[OF] https://about.fb.com/news/2026/02/meta-prepares-for-2026-us-midterms/ .
  - **Reconhecimento facial contra "isca de celebridade"** em anúncios [OF][NC] https://about.fb.com/news/2024/10/testing-new-ways-to-combat-scams-and-help-restore-access-to-compromised-accounts/ .
- **YouTube:**
  - Aviso obrigatório de conteúdo sintético realista 📊[OF] https://support.google.com/youtube/answer/14328491 .
  - **Detecção de semelhança** aberta a celebridades e agências em 03/2026 e a todos os adultos em 05/2026; o resultado vira pedido de remoção [OP][NC] https://www.ghacks.net/2026/05/19/youtube-expands-ai-likeness-detection-to-all-creators-aged-18-and-over/ .

### 5.4 Conclusão prática

**Não usar rosto "muito parecido" com pessoa famosa, nem em carrossel.** O risco é triplo:
1. indenização sem provar prejuízo no Brasil;
2. a "evocação" já basta nos EUA;
3. derrubada automática por comparação de rosto (Meta e YouTube), com punição da conta.

O selo "feito com IA" **não cura** violação de imagem.

**Alternativa segura:**
- personagens originais criados por **ficha de estilo** (faixa de idade, "vibe", cabelo, maquiagem, roupa), nunca a partir de fotos de uma pessoa;
- proibir nome de famoso no comando;
- antes de publicar, comparar o rosto gerado com um banco de rostos famosos e reprovar acima de um limiar 💭 (regra de engenharia, não padrão jurídico);
- guardar a origem de cada personagem;
- rótulo de IA sempre ligado.

---

## 6. Cadência e contas

### 6.1 Quanto postar

| Dado | Fonte |
|---|---|
| TikTok, 11,4 mi de posts: frente a 1 post por semana, visualizações por post +17% com 2–5/semana, +29% com 6–10 e +34% com 11 ou mais. **A mediana não muda** (~460–506); o 10% melhor sobe de 3,7 mil para 14,4 mil. Postar mais compra mais bilhetes, não melhora o vídeo típico | 📊[EST] Buffer, 08/10/2025, https://buffer.com/resources/how-often-should-you-post-on-tiktok/ |
| Instagram, 2,1 mi de posts: alcance por post +12% com 3–5/semana, +18% com 6–9 e +24% com 10 ou mais | 📊[EST] Buffer, 13/08/2025, https://buffer.com/library/how-often-to-post-on-instagram/ |
| "TikTok recomenda 1–4 posts por dia" | [NC] repetido por terceiros; não achado em página oficial atual |
| Operadores de afiliado: "consistência e quantidade"; redes de contas sem rosto com 100–200 posts por dia | [OP] Glossy; Digiday |

### 6.2 Várias contas: o que é permitido

- **TikTok:** pode ter várias contas, mas **não** para enganar nem para fugir de punição; a punição pode alcançar as outras contas.
  - **Ferramentas de automação e scripts são proibidos** 📊[OF] https://www.tiktok.com/community-guidelines/en/integrity-authenticity/ .
  - Consequência para nós: publicar só pelas **APIs oficiais** de postagem (R4), nunca por robô que imita gente.
- **TikTok Shop (política de criadores, 02/06/2026):**
  - "Usar várias contas para escapar de punição" é manipulação.
  - "Conteúdo não original" é um dos 8 tipos de violação.
  - **6 violações do mesmo tipo em 90 dias tiram a permissão de vender** 📊[OP citando OF] https://ppc.land/tiktok-shop-creator-enforcement-bans-frozen-pay-and-a-90-day-violation/ .
- **Contas por CPF no TikTok Shop Brasil:** [NC]. Um terceiro fala em até 5 contas de criador por documento.
- **Requisitos de afiliado no Brasil:** 1.000 seguidores e um post nos últimos 30 dias [OP][NC] https://www.correio24horas.com.br/economia/como-milhoes-de-brasileiros-buscam-renda-extra-no-tiktok-shop-1126 .

### 6.3 Quando abrir conta nova 💭

Regras, com base nas punições por conta acima:
- uma conta por **nicho × idioma × país** (o feed e a afiliação são regionais [NC]);
- abrir conta nova quando o nicho muda de público (moda feminina ≠ eletrônico);
- abrir conta nova quando o idioma muda;
- abrir conta nova quando a conta atual recebe aviso de "não original" (nunca para fugir de punição, o que é proibido);
- conta nova começa com 1–2 posts por dia e sobe para 3–5 quando a mediana se firmar.

### 6.4 Repostar o mesmo vídeo em várias redes

- **Nunca subir o arquivo baixado de outra rede.** O Instagram rebaixa Reels com logotipo de outro app 📊[OF] https://www.socialmediatoday.com/news/instagram-clarifies-including-your-own-logo-on-a-reel-is-ok/730852 . A Shopee proíbe marca de outras plataformas e vídeo reaproveitado sem autorização 📊[OF].
- **A máquina exporta um arquivo limpo por rede, a partir do original.** A versão pode variar:
  - legenda e chamada próprias de cada rede ("link na bio", "carrinho laranja", "toque no produto");
  - Shopee até 30 s.
- **O público difere.**
  - O Kwai é forte no Brasil: ~60 mi de usuários por mês 📊[OP] https://blog.bling.com.br/kwai-shop/ .
  - O Kwai Shop foi lançado em out/2024, com comissão definida por produto [OP]. O pagamento do Kwai por visualização ficou [NC].

### 6.5 Horários

- Sprout Social 2026 (2 bi de interações, horário local de cada conta) 📊[EST] https://www.sproutsocial.com/insights/best-times-to-post-on-social-media/ :
  - **TikTok:** seg 15–17 h, ter 14–18 h, qua 13–20 h, qui 13–17 h, sex 15–17 h.
  - **Instagram:** ter 13–19 h, qua 12–21 h.
  - Fim de semana e madrugada são os piores.
- **Sem dado específico do Brasil.** A máquina deve aprender o horário de cada conta pelo próprio histórico (seção 7).

---

## 7. Aprender com as métricas

### 7.1 Números por vídeo que dizem "faça mais disto"

| Métrica | O que mostra | Quando estabiliza 💭 |
|---|---|---|
| Retenção em 2–3 s (ou "viu contra passou adiante" no Shorts) | Gancho | ~300–500 visualizações |
| Tempo médio e percentual concluído; reprises | Corpo do vídeo | ~500 visualizações |
| Envios e salvamentos por alcance | Chance de ir para quem não segue | ~1.000 visualizações |
| Clique no produto por mil visualizações | Interesse de compra | ~2.000–5.000 visualizações |
| **Venda por mil visualizações** (vendas atribuídas ÷ visualizações × 1.000) e comissão por mil | O que paga as contas | dezenas de milhares de visualizações |

**Referências publicadas** (EUA, out/2026) 📊[OP] Hubfluence:
- mediana de venda por mil visualizações: **US$ 129,57**;
- **3,64 unidades por mil visualizações**;
- por categoria: eletrodomésticos US$ 198, saúde US$ 171, roupa feminina US$ 126.

**Não há referência oficial do TikTok, nem do Brasil.**

**Caso da amiga** 🧮:
- 1.300 itens ÷ 1,1 mi = **1,18 item por mil visualizações** (um terço da mediana dos EUA, coerente com produto de R$ 20–30);
- R$ 6.100 ÷ 1.100 = **R$ 5,55 de comissão por mil visualizações**;
- R$ 4,69 por item.

Esses três números viram a **régua inicial** da máquina no Brasil.

### 7.2 Cauda longa: quanto testar

Base viral.app (3,3 mi de vídeos de ~81 mil contas, out/2025–ago/2026) 📊[OP] https://viral.app/blog/guides/how-many-views-is-viral :

| | TikTok | Reels | Shorts |
|---|---|---|---|
| Mediana | 866 | 1.513 | 1.016 |
| Corte dos 10% melhores | 18,2 mil | 35,9 mil | 5,7 mil |
| Corte do 1% melhor | 807 mil | 1,06 mi | 95 mil |
| Abaixo de 10 mil | 87% | 82% | 92% |

Em relação à mediana da própria conta: 19–25% passam de 2×, **4,7–6,2% passam de 10×** e 0,7–1,1% passam de 100×.

Estudo antigo (#TulsaFlop, ~80 mil vídeos): o 1% melhor ficou com 76% das reproduções [EST][NC: só resumo] https://arxiv.org/abs/2012.07716 .

**Contas** 🧮 (premissa: ~5% de chance de cada vídeo ser "vencedor", isto é, mais de 10× a mediana da conta):
- chance de pelo menos um vencedor em N vídeos = 1 − 0,95^N;
- N = 20 → 64%; N = 45 → 90%; N = 90 → 99%.
- Logo: **40–60 vídeos por produto ou ângulo antes de concluir "não vai"**.

**Por que a venda é ruído em vídeo pequeno** 🧮:
- a 1,2 venda por mil visualizações, um vídeo de 2 mil visualizações espera ~2,4 vendas;
- o desvio natural (Poisson) é ±1,5;
- separar uma variação 2× melhor só pela venda exige dezenas de milhares de visualizações por variação.

Por isso: **o gancho se decide pela retenção; o produto se decide pela venda somada de todos os vídeos dele.**

**Sempre comparar com a mediana da conta, nunca com a média.** A média é puxada por um único vídeo, como o de 9 s da amiga.

### 7.3 Laço automático (desenho)

```
gerar → publicar → medir 24 h → medir 72 h → medir 7 dias → decidir
```

| Momento | Regra (💭, com base nas seções acima) |
|---|---|
| Publicar | Cada vídeo-base sai com até 5 ganchos diferentes na **imagem e fala de abertura**, espalhados por contas e dias. No Instagram, usar Reels de teste (72 h com quem não segue) |
| 24 h | Corta ganchos: retenção em 3 s abaixo de 70% da mediana da conta → gancho não ganha mais variações. Os 2 melhores ganchos seguem |
| 72 h | "Promissor" = visualizações ≥ 3× a mediana da conta **ou** envios por alcance no quartil de cima |
| 7 dias (a venda demora a entrar) | "Vencedor" = promissor **e** venda por mil visualizações ≥ mediana da conta (ou ≥ R$ 5,5 de comissão por mil, a régua da amiga) |
| Vencedor | Gerar 3–5 variações novas: mesmo corpo com gancho novo, **e** 1–2 ângulos novos (outra dor, outro público, outro personagem, outro cenário). Repostar o vencedor limpo nas outras redes |
| Perdedor | Arquivar o ângulo depois de 40–60 vídeos sem vencedor. Nunca apagar em massa nem repostar igual |
| Saúde da conta | Se aparecer "não elegível / não original", parar variações rasas nessa conta por 30 dias (a janela do Instagram) |

---

## 8. Biblioteca de vozes em escala, barata e humana

### 8.1 Modelos abertos em dez/2026 (páginas abertas em 11/12/2026)

Licenças de venda e português conferidos na página de cada modelo. **Nenhum tem nota publicada em pt-BR.**

| Modelo | Português | Clona? Cria por descrição? | Licença para vender conteúdo | Tamanho e velocidade | Marca d'água | Nota (0–100) para nós |
|---|---|---|---|---|---|---|
| **VoxCPM2** (OpenBMB) | sim, "pt" em 30 idiomas (BR ou PT não dito) | clona; **cria por descrição**; "clonagem completa" com transcrição; **LoRA com 5–10 min** | Apache-2.0 | 2B; **~8 GB**; tempo de cálculo 0,30 do tempo do áudio numa 4090 (0,13 com Nano-vLLM); **48 kHz** | não citada | **85** |
| **Qwen3-TTS 1.7B** Base + VoiceDesign | sim (10 idiomas) | clona com 3 s; **cria por descrição** | Apache-2.0 | ~2B; nenhuma versão aberta mais nova | não | **75** (relato de entonação plana, R2) |
| **MOSS-TTS v1.5** / Local-Transformer (48 kHz) | sim, "pt" em 31 | clona; **controla a duração** | Apache-2.0 | 8B; cabe em 8 GB via llama.cpp | não citada | **72** (bom para dublagem com tempo fixo) |
| **ZONOS3-Mini** (Zyphra, novo) | sim, "pt" em 43 | clona com 5–10 s; controles de volume e velocidade | Apache-2.0 | 800M (~100M ativos); leve | não citada | **70** (testar) |
| **Chatterbox Multilingual pt-br** | **checkpoint próprio para pt-BR** | clona; não cria por descrição | MIT | 0,5B | **Perth sempre ligada** (fork Extended desliga) | **68** (aposentado em ago/2026) |
| Kokoro-82M | sim, só 3 vozes (pf_dora, pm_alex, pm_santa) | não clona; **mistura vozes por peso** | Apache-2.0 | 82M; roda em processador comum | não | 45 (poucas vozes) |
| Parler-TTS mini multilingual | sim (2 locutores) | cria por descrição | Apache-2.0 | 0,9B | não | 35 (geração antiga) |
| Higgs TTS 3 (Boson) | sim (grupo "polido") | clona + 21 marcas de emoção | não comercial **+ licença de criador**: pode monetizar vídeos próprios com crédito "Higgs Audio"; produto ou serviço exige licença paga | ~4–5B | não citada | 40 (só com leitura jurídica) |
| **Fish Audio Drama 3** | 83 idiomas; **português não confirmado** | clona + controle por texto | licença comunitária: grátis abaixo de US$ 500 mil/ano; **proibido usar a saída para treinar outro modelo de voz; proibido tirar a marca d'água** | 35B (~3B ativos); **não cabe numa 5090** | sim (pela licença) | 45 (régua de teto aberto: Elo 1280, o melhor aberto) |
| MOSS-VoiceGenerator, Ming-3.0, Breeze-2, Spark, Step-EditX, Dia2, IndexTTS-2.5, CosyVoice 3, NeuTTS, Kani | **sem português** | — | várias | — | — | fora |
| F5-TTS, OpenAudio S1-mini, OmniVoice, Phonon, Voxtral | sim em parte | — | **não comercial** | — | — | fora |
| VibeVoice (Microsoft) | vozes PT "experimentais" | código de fala removido em 05/09/2025 | MIT "só pesquisa" | — | — | fora |
| XTTS v2 | sim | clona | CPML (situação incerta desde o fechamento da Coqui) | — | — | 20 (superado; Elo 914) |
| NVIDIA Magpie Multilingual | sim (pt em jul/2026) | **sem clonagem**, 5 vozes | licença NVIDIA (comercial) | 357M | — | 30 |

Ranking aberto da Artificial Analysis (arena quase toda em inglês) 📊 https://artificialanalysis.ai/text-to-speech/leaderboard :

| Modelo aberto | Elo |
|---|---|
| Drama 3 | 1280 |
| Breeze 2 | 1230 |
| Ming-3.0 | 1175 |
| Fish S2 Pro | 1102 |
| Kokoro | 1059 |
| Higgs V3 | 1031 |
| Chatterbox | 1021 |

O topo geral é fechado: Qwen-Audio-3.1-TTS-Plus 1355, ElevenLabs v4 Turbo 1346. **VoxCPM2, MOSS e ZONOS3 não estão na arena:** a régua pública não ranqueia nossos candidatos.

Páginas: https://huggingface.co/openbmb/VoxCPM2 · https://github.com/QwenLM/Qwen3-TTS · https://github.com/OpenMOSS/MOSS-TTS · https://huggingface.co/Zyphra/ZONOS3-Mini · https://huggingface.co/ResembleAI/Chatterbox-Multilingual-pt-br · https://huggingface.co/hexgrad/Kokoro-82M/blob/main/VOICES.md · https://huggingface.co/bosonai/higgs-tts-3-4b · https://huggingface.co/fishaudio/drama-3

### 8.2 Como criar 50–200 vozes ORIGINAIS

Cada ferramenta citada foi conferida; a receita é nossa.

1. **Grade de descrições** para variar de propósito:
   - sexo × 5 faixas de idade × altura do tom (grave, médio, agudo);
   - textura (lisa, levemente rouca, brilhante, anasalada);
   - ritmo (calmo, médio, acelerado) e energia;
   - sotaque (paulista, carioca, nordestino, gaúcho, mineiro);
   - jeito de falar (amiga contando, especialista, vendedora animada, médico calmo);
   - sempre "gravação limpa, microfone próximo".

   Exemplo no VoxCPM2: `(Mulher de 30 anos, voz média e calorosa, sotaque paulistano, fala como amiga contando um achado)`.
2. **3 a 5 tomadas por descrição.** A própria página do VoxCPM2 avisa que o resultado varia entre execuções. Escolher a melhor por:
   - transcrição automática de volta (erro de palavras);
   - nota automática de naturalidade (UTMOS) 💭;
   - uma escuta humana rápida.
3. **Travar o timbre.** A tomada escolhida (15–30 s, 48 kHz) vira a **referência fixa** da voz. Tudo o mais é gerado com "clonagem completa" (referência + transcrição exata) no mesmo modelo. Para as 20–50 vozes mais usadas, treinar **LoRA com 5–10 min** de áudio dela.
4. **Preencher lacunas por mistura:**
   - Kokoro mistura por peso, mas tem só 3 vozes pt-BR;
   - RVC funde dois modelos de voz;
   - interpolar "impressões de voz" no Qwen ou Chatterbox é possível na teoria, mas não documentado [NC].
5. **Variações pequenas:** ±1–2 semitons de tom e ±3–5% de formante **só na referência**, depois clonar de novo. Mudança maior soa robótica [OP][NC].
6. **Garantir que não é cópia de gente real:**
   - calcular a impressão de voz de cada voz (ECAPA, da SpeechBrain, ou similar);
   - comparar com o resto da biblioteca (para não ter vozes gêmeas) e com um banco de vozes famosas e dos especialistas modelados;
   - reprovar similaridade acima de ~0,6 💭 (calibrar com nossos dados).
   - **Nunca desenhar voz a partir de gravação de pessoa real.**
7. **Ligar voz ↔ personagem (ficha da voz):**
   - id, modelo, versão e hash do arquivo de pesos;
   - descrição usada, semente e parâmetros;
   - referência WAV 48 kHz + transcrição;
   - caminho da LoRA;
   - impressão de voz, faixa de tom e velocidade;
   - resultado do teste de originalidade e data;
   - licença; marca d'água sim ou não.

   A ficha do personagem (SPEC de personagem) aponta para **uma** voz por idioma. A cada vídeo, medir a impressão de voz e alertar se cair abaixo de ~0,75 de semelhança com a ficha 💭.

**Custo de criar a biblioteca** 🧮 (VoxCPM2, tempo de cálculo 0,3 do tempo do áudio, US$ 0,70/h):
- 200 vozes × 5 tomadas × 30 s = 500 min de áudio → 150 min de placa → **US$ 1,75**; com folga de ligar e baixar (×2), **~US$ 3,5 (≈ R$ 20)**;
- LoRA para 20 vozes: gerar 200 min de áudio (~US$ 0,70) + treino 💭 20–40 min por voz (tempo não publicado) → **US$ 5–9**.

**Custo por minuto de fala no uso diário** 🧮: US$ 0,0035, ou ~R$ 0,02; com 5 tomadas e folga, ~R$ 0,10. **Voz não é problema de custo, é de qualidade.**

### 8.3 Por que a conversão voz→voz soou "humana, mas rouca/falhada"

Fatos do Seed-VC 📊[OF] https://github.com/Plachtaa/seed-vc :
- os modelos de fala trabalham a **22.050 Hz**; só o de canto é 44,1 kHz com tom;
- passos de difusão padrão = **25**; o autor recomenda **30–50** para qualidade;
- `--auto-f0-adjust` vem **desligado**;
- referência de 1 a 30 s (o resto é ignorado);
- o próprio autor lista "resistência a ruído na fonte" como pendência;
- repositório arquivado em 21/11/2025.

**Causas prováveis** 💭:
1. **22 kHz + vocoder** perdem o "ar" dos agudos e sobra uma camada áspera. A respiração vira chiado.
2. **Referência curta ou sintética:** artefatos da voz de texto-para-fala de origem são copiados e ampliados. Voz desenhada "soprosa" vira rouca.
3. **Tom desalinhado** (fonte aguda numa voz alvo grave) sem `auto-f0-adjust`; erros do rastreador de tom "quebram" vogais (pulos de oitava, voz crepitante).
4. **Poucos passos (25)** com cfg alto dão textura áspera.
5. **Corrente dupla** (texto-para-fala → conversão → compressão da rede) soma dois conjuntos de defeitos.

**Consertos, em ordem:**

| # | O que fazer | Quando |
|---|---|---|
| 1 | **Gerar direto na voz desenhada** (VoxCPM2 com clonagem completa ou LoRA, 48 kHz). Some o problema todo | Quando a fala é nova (roteiro próprio, outro idioma) |
| 2 | Para manter o ritmo do especialista original (troca de voz no mesmo vídeo, caso A do R2): referência **limpa de 15–30 s a 48 kHz** gerada pelo VoxCPM2; `--auto-f0-adjust`; 40–50 passos; cfg ~0,5; separar a voz da música antes (RoFormer, R16b) | Teste barato, mesma sessão |
| 3 | **RVC por personagem** (MIT): treinar com 10–30 min da voz desenhada, rastreador de tom RMVPE, 40/48 kHz. Conversor fixo, sem referência curta. **Não pode usar áudio do Drama 3** (a licença proíbe) | Personagens que se repetem |
| 4 | Alternativa ao caso A: texto-para-fala com **duração controlada** (MOSS-TTS por tokens) seguindo o tempo de cada frase do original, depois passada de boca (R16b) | Se a conversão não ficar limpa |
| 5 | Acabamento leve: corte abaixo de 70 Hz, redutor de "s", pequeno corte em 2–4 kHz se áspero, redução de ruído leve; Resemble Enhance (MIT) com cuidado (pode mudar o timbre) | Sempre por último |

### 8.4 Réguas pagas (só comparação; páginas de preço lidas em dez/2026)

Base: ~900 caracteres ≈ 1 minuto de fala 🧮.

| Serviço | Preço de tabela | US$/min 🧮 | R$/min 🧮 |
|---|---|---|---|
| ElevenLabs v4/v3 | US$ 0,08 por mil caracteres | 0,072 | 0,41 |
| ElevenLabs v4 Turbo/Flash | US$ 0,04 por mil | 0,036 | 0,21 |
| MiniMax speech-2.8 hd/turbo | US$ 100 / 60 por milhão de caracteres; criar voz US$ 3 | 0,09 / 0,054 | 0,52 / 0,31 |
| Cartesia Sonic 3.6 | US$ 37–50 por milhão de caracteres | 0,028–0,038 | 0,16–0,22 |
| Gemini 3.8 Flash TTS | US$ 9 por milhão de tokens de áudio (**US$ 18 a partir de 01/01/2027**) | 0,0135 | 0,08 |
| Fish API s3-pro | US$ 15 por milhão de bytes | 0,015–0,019 | 0,09–0,11 |
| OpenAI tts-1-hd | US$ 30 por milhão de caracteres | 0,027 | 0,15 |
| **Aberto na placa (VoxCPM2)** | US$ 0,70/h | **0,0035** (1 tomada) | **0,02** |

Fontes 📊: https://elevenlabs.io/pricing/api · https://platform.minimax.io/docs/guides/pricing · https://cartesia.ai/pricing · https://aistudio.google.com/docs/pricing · https://fish.audio/pricing · https://developers.openai.com/api/docs/pricing . Azure, Google Chirp 3 HD e Hume: [NC] (preço não carregou).

### 8.5 Marca d'água

- **Perth** (Chatterbox, NeuTTS) é legível por programa e diz sobreviver a MP3.
- A licença do Drama 3 proíbe tirar a marca.
- VoxCPM2, Qwen3, MOSS, ZONOS3 e Kokoro não citam marca.
- Nenhuma rede diz publicamente que lê marca d'água de áudio 📊[OF YouTube] https://support.google.com/youtube/answer/14328491 [NC TikTok].
- Como o selo de IA já vem ligado por padrão (decisão do dono), a marca d'água não é risco de negócio.

---

## 9. Idiomas

### 9.1 Dublar o mesmo vídeo ou regerar por idioma?

| Caminho | Como | Custo para um vídeo de 20 s, por idioma | Quando usar |
|---|---|---|---|
| **Dublar** (SPEC-005 + boca) | Transcrever → traduzir com controle de duração → voz do **mesmo personagem** no idioma novo → encaixe → passada de boca (TBDub ou TaoMate, R16b) → texto na tela refeito | Tradução US$ 0,0016 📊 (SPEC-005); voz ~US$ 0,001–0,004 🧮; boca 💭 80–160 s de placa (base: 20–40 s por 5 s de vídeo, R16b) → US$ 0,016–0,031; ×2 de folga → **~US$ 0,04–0,07 ≈ R$ 0,25–0,40** | **Padrão**: o vídeo vencedor em pt-BR vira semente nos outros idiomas |
| **Regerar** | Roteiro adaptado e vídeo novo com elenco local | O vídeo inteiro de novo (referência do dono: R$ 2–4 por minuto → ~R$ 0,70–1,30 por 20 s) 💭 | Quando o elenco ou o cenário precisa mudar (outra etnia, outro clima) ou quando o vencedor é muito local |
| Dublagem paga (ElevenLabs Dubbing v2) | Tudo pronto | US$ 2,20/min → ~US$ 0,73 por 20 s (R2) | Só como régua |

**Ordem:** testar o **vencedor** brasileiro dublado no idioma novo. Se ele também vencer lá, regerar uma versão "nativa" com elenco e cenário locais.

### 9.2 O que muda além da fala (lista de conferência da máquina)

1. Texto na tela e legenda (refeitos, não traduzidos no automático sem revisão).
2. Moeda, preço e formato ("R$ 24,99" → "$24.99" / "MX$ 249").
3. **Produto disponível no país**, com o link local. No TikTok Shop o produto mostrado tem de ser o entregue.
4. Medidas e tamanhos (P/M/G → S/M/L; cm → polegadas nos EUA).
5. Gírias e ritmo: revisão de nativo nos primeiros 20 roteiros por idioma 💭.
6. Elenco: o personagem compatível com o público local.
7. Chamada e pagamento (Pix → cartão; pagamento na entrega no México e na Indonésia [NC]).
8. **Conta separada por idioma e país**: a afiliação do TikTok Shop é ligada ao país da conta [OP]. Que o feed dependa da região da conta é [NC].
9. Regras locais:
   - aviso de deepfake na UE (art. 50);
   - aviso de "intérprete sintético" em anúncio em Nova York;
   - regras de alegação de saúde.

### 9.3 Regras das redes sobre dublagem por IA

- **YouTube:**
  - Dublagem automática ligada por padrão para canais elegíveis; aparece como "dublado automaticamente"; sincronia de boca é experimental 📊[OF] https://support.google.com/youtube/answer/15569972 .
  - Clonar **a própria voz** para dublar não exige aviso 📊[OF] https://support.google.com/youtube/answer/14328491 .
- **TikTok Shop:** edição que "muda o que alguém diz" precisa de rótulo de IA [OP citando OF].
- **Nova York:** IA usada só para traduzir um intérprete humano fica fora do aviso obrigatório 📊[OP].
- **Meta:** traduções de Reels por IA (inglês ↔ espanhol, com sincronia de boca opcional) [NC: página oficial não abriu].
- **Para nós:** personagem 100% de IA já sai com o rótulo de IA ligado, então a dublagem não muda nada. O vídeo do próprio dono dublado precisa do rótulo e da autorização dele (SPEC-005).

### 9.4 Que idiomas e países dão mais retorno por esforço

**Confirmado:**
- TikTok Shop Brasil: venda diária ×102 no primeiro ano; afiliados ativos ×46; categorias do topo: moda, beleza, casa e eletrônico 📊[OF] https://newsroom.tiktok.com/tiktok-shop-cresce-102-vezes-em-seu-primeiro-ano-no-brasil?lang=pt-BR .
- Hotmart vende em 188 países, 22 moedas, com sites em espanhol para ES/CO/MX 📊[OF] https://hotmart.com/en/about .
- Venda por mil visualizações nos EUA: US$ 129 📊[OP].

**Não confirmado:** lista oficial de países do TikTok Shop em dez/2026, venda por país, comissões e valor de anúncio por país.

**Ordem sugerida** 💭 (raciocínio: mercado com TikTok Shop, idioma próximo, custo de entrada e régua de venda):

| # | Idioma/país | Por quê | Cuidado |
|---|---|---|---|
| 1 | **pt-BR** | Já é a casa; régua da amiga; mercado crescendo ×102 | — |
| 2 | **Espanhol do México** (e hispânicos dos EUA) | TikTok Shop no México [NC: lançado em 2025]; Hotmart forte na América Latina; cultura e produtos parecidos; dublagem pt→es é a mais curta | Ticket médio menor [NC] |
| 3 | **Inglês dos EUA** | Maior venda por mil visualizações publicada (US$ 129) e maior mercado de afiliado | Regras mais duras: TikTok Shop EUA sobre IA, lei de Nova York, direito de imagem; concorrência alta |
| 4 | Inglês do Reino Unido / alemão / francês / espanhol da Espanha | TikTok Shop na Europa [NC] | Aviso de deepfake da UE (art. 50) |
| 5 | Indonésio | Grande mercado do TikTok Shop [NC] | Idioma e cultura distantes; ticket baixo |

---

## 10. Recomendação

### 10.1 Manual de variação e viralização (regras programáveis, uma página)

```
REGRAS DO VÍDEO
V1  Produto visível no 1º quadro; texto-gancho ≤ 8 palavras visível desde 0,0 s até ≥ 2,5 s.
V2  Molde "venda": 9–20 s = gancho (0–3 s) → demonstração (até 5 s) → benefício/prova
    → preço/escassez → chamada. Molde "monetização": > 60 s, sem link de venda.
V3  Plano muda a cada 1–2 s; nada parado > 2 s; ≥ 3 s de movimento real (TikTok Shop).
V4  Legenda sempre; a mensagem precisa funcionar sem som.
V5  Música só da biblioteca comercial ou própria; nunca da biblioteca geral em vídeo de venda.
V6  Rótulo de IA LIGADO em toda publicação com pessoa ou cena realista.
V7  Nunca: rosto parecido com pessoa famosa (checar semelhança antes de publicar);
    efeito de produto gerado por IA; "antes/depois" gerado; quantidade ou kit diferente do vendido.
V8  Arquivo limpo por rede, exportado do original (sem logotipo de outra rede); Shopee ≤ 30 s.

REGRAS DE VARIAÇÃO
X1  Por vídeo-base: até 5 ganchos; cada um muda a 1ª cena E a 1ª fala (não só o texto).
X2  Tipos de gancho por rodada: ≥ 1 de preço, 1 de curiosidade/erro, 1 de POV/identificação.
X3  Mesmo vídeo-base: ≤ 1 variação por conta a cada 48 h.
X4  Roupa: 40% só o corpo (quarto simples) · 40% com rosto (quarto simples) · 20% editorial;
    1–2 tipos de corpo por peça; plus size quando a peça tiver.
X5  Personagem: só da biblioteca de originais; voz fixa por personagem e idioma.
X6  Carrossel: post separado no dia seguinte a um vídeo "promissor" (3–5 fotos, última com preço).

REGRAS DE MEDIÇÃO
M1  Comparar sempre com a MEDIANA da própria conta (últimos 30 posts).
M2  24 h: retenção em 3 s < 70% da mediana → gancho sai da fila de variações.
M3  72 h: promissor = visualizações ≥ 3× a mediana OU envios/alcance no quartil de cima.
M4  7 dias: vencedor = promissor E (venda por mil ≥ mediana da conta OU comissão ≥ R$ 5,5 por mil).
M5  Vencedor → 3–5 ganchos novos + 1–2 ângulos novos + repostar limpo nas outras redes
    + candidato a dublagem (es-MX, depois en-US).
M6  Produto ou ângulo: decidir só depois de 40–60 vídeos; sem vencedor → arquivar.
M7  Aviso de "não original" numa conta → 30 dias sem variação rasa nessa conta.

REGRAS DE CONTA
C1  Uma conta por nicho × idioma × país; publicar só por API oficial (sem robô).
C2  Conta nova: 1–2 posts/dia; 3–5/dia quando a mediana firmar (≥ 30 posts).
C3  Horário inicial: tarde de dia útil (13–18 h, horário local); depois, o melhor horário medido da conta.
```

Os números das regras são escolhas iniciais 💭, baseadas nas seções 1–7. Recalibrar com os dados reais depois de ~300 vídeos.

### 10.2 Plano de vozes e idiomas em 3 fases

| Fase | O quê | Placa 🧮💭 | Critério para passar |
|---|---|---|---|
| **1. Prova de voz (agora)** | Teste cego em pt-BR: VoxCPM2 (descrição + clonagem completa), Qwen3-TTS VoiceDesign, ZONOS3-Mini, MOSS-TTS v1.5 e Chatterbox pt-br, contra ElevenLabs v4 como régua (conta grátis). 10 frases do protocolo do R2 + 3 frases de venda. Repetir a conversão do vídeo do dono com referência VoxCPM2 de 30 s a 48 kHz, `auto-f0-adjust` e 40–50 passos, para tirar o "rouco" | **US$ 1–2** (uma sessão de ~2 h) | O dono e mais 2 ouvintes não acham a voz "rouca" nem "de robô"; erro de palavras ≤ 3% |
| **2. Biblioteca pt-BR + 2 idiomas** | 50–100 vozes originais pela grade; teste de originalidade; LoRA nas 20 mais usadas; fichas voz ↔ personagem. Ligar dublagem com boca (SPEC-005 + TBDub/TaoMate) para es-MX e en-US só nos vencedores | **US$ 8–12** (vozes ~US$ 2, LoRA US$ 5–9) | Dublado vence ≥ 50% da mediana da conta nova em 30 dias |
| **3. Escala** | 200 vozes; RVC por personagem fixo nos casos de troca de voz em vídeo existente; mais idiomas pela ordem da 9.4; revisão de nativo nos 20 primeiros roteiros de cada idioma | **US$ 10–15** de criação; depois ~R$ 0,02–0,10 por minuto de fala e ~R$ 0,25–0,40 por vídeo de 20 s dublado | Venda por mil no idioma novo ≥ régua do Brasil |

Toda fase paga passa antes pelo aviso ao dono (regra de gastos).

---

## Riscos principais

1. **Punição por conta, não por vídeo.** Instagram (originalidade em 30 dias), YouTube ("variação mínima" e "produção em massa com IA") e TikTok Shop (6 violações em 90 dias tiram a venda) atingem a conta inteira. Variação rasa em massa é o maior risco do produto.
2. **Regras de IA do TikTok Shop:**
   - proibido efeito de produto gerado por IA;
   - proibido animar produto parado;
   - proibida voz de IA em LIVE;
   - em vídeo gravado, ambíguo (EUA). No Brasil, [NC].

   Precisa de confirmação na Central de Afiliados do Brasil antes de escalar.
3. **Voz em pt-BR sem prova independente.** Nenhum modelo aberto tem avaliação publicada em pt-BR; o único relato (Qwen3) é desfavorável. A decisão depende do ouvido do dono.
4. **Rosto parecido com famoso:** indenização no Brasil e derrubada automática nas redes.
5. **Automação de postagem:** o TikTok proíbe scripts. Só APIs oficiais.

## O que não foi confirmado

- Kwai: como recomenda, como paga por visualização, regras de afiliado (cota de buscas acabou).
- Lista oficial de países do TikTok Shop em dez/2026; venda por país; comissões e preço de anúncio por país.
- Comissões do TikTok Shop Brasil por categoria; contas por CPF; "Shoppable Photos" no Brasil.
- Se a regra de voz de IA do TikTok Shop vale para vídeo gravado e para o Brasil.
- Ganho medido de "trocar só o gancho"; limite de variações antes de virar repetido (não existe publicado).
- Estudos de conversão "rosto × sem rosto" e "simples × editorial" em moda (não achados).
- Horários de postagem específicos do Brasil.
- Qualidade de qualquer voz aberta em pt-BR por ouvintes brasileiros; português no Drama 3; tempo de treino de LoRA no VoxCPM2.
- Texto exato da Súmula 403 na página do STJ (vista em resumo); caso de sósia em propaganda no STJ; artigo do código do CONAR sobre imitação de personalidades.
- Exigência nova do YouTube de 10 mi de visualizações em 90 dias (a partir de 01/02/2027).
- Requisito "mais de 1 minuto" do Creator Rewards (fonte de terceiros).

## Fontes (acesso em 11/12/2026)

Lidas por inteiro:
- **TikTok:**
  - https://newsroom.tiktok.com/en-us/how-tiktok-recommends-videos-for-you
  - https://www.tiktok.com/transparency/en-us/recommendation-system/
  - https://www.tiktok.com/community-guidelines/en/integrity-authenticity/
  - https://ads.tiktok.com/business/en/blog/resonance-key-factor-ad-effectiveness
  - https://ads.tiktok.com/help/article/commercial-music-library
  - https://seller-us.tiktok.com/university/course?learning_id=5970955314923306&content_id=5970955314661162
  - https://seller-es.tiktok.com/university/essay?knowledge_id=4697879566993172&lang=en-GB
  - https://seller-us.tiktok.com/university/course?learning_id=5015540801488686&content_id=6742106066110254
  - https://newsroom.tiktok.com/tiktok-shop-cresce-102-vezes-em-seu-primeiro-ano-no-brasil?lang=pt-BR
  - https://ads.tiktok.com/help/article/faqs-affiliate-creatives-authorization?lang=pt
- **Instagram e Meta:**
  - https://creators.instagram.com/original-content-guidelines/
  - https://creators.instagram.com/blog/rewarding-original-creators-on-instagram
  - https://www.socialmediatoday.com/news/instagram-expands-originality-reach-penalties/819016/
  - https://buffer.com/resources/instagram-algorithms/
  - https://about.fb.com/news/2026/02/meta-prepares-for-2026-us-midterms/
- **YouTube:**
  - https://support.google.com/youtube/answer/1311392
  - https://support.google.com/youtube/answer/12504220
  - https://support.google.com/youtube/answer/14328491
  - https://support.google.com/youtube/answer/15569972
  - https://techcrunch.com/2025/03/26/youtube-is-changing-how-youtube-shorts-views-are-counted
- **Estudos e bases:**
  - https://arxiv.org/html/2504.18140v1
  - https://www.hubfluence.io/blog/tiktok-shop-benchmarks
  - https://viral.app/blog/guides/how-many-views-is-viral
  - https://runneth.com/library/research/creative-benchmarks-2026/top-hook-tactics
  - https://runneth.com/blog/best-dtc-meta-ad-hooks-2025
  - https://buffer.com/resources/how-often-should-you-post-on-tiktok/
  - https://buffer.com/library/how-often-to-post-on-instagram/
  - https://buffer.com/resources/instagram-reach-engagement-analysis/
  - https://www.socialinsider.io/instagram-benchmarks
  - https://www.socialinsider.io/social-media-benchmarks/instagram-engagement-report
  - https://www.fanpagekarma.com/insights/carousel-vs-video-performance-tiktok-instagram/
  - https://www.sproutsocial.com/insights/best-times-to-post-on-social-media/
  - https://blog.hootsuite.com/experiment-carousels-vs-reels/
- **Mercado:**
  - https://digiday.com/media/wtf-is-behind-the-explosion-of-faceless-creators
  - https://www.glossy.co/fashion/what-works-to-drive-sales-on-tiktok-shop-has-changed-creators-say/
  - https://www.hubfluence.io/blog/faceless-tiktok-shop-affiliate
  - https://lindseygamble.com/blog/tiktok-shop-expands-to-shoppable-photos
  - https://ppc.land/tiktok-shops-quality-rules-ban-ai-voices-and-still-images-from-lives/
  - https://ppc.land/tiktok-shop-creator-enforcement-bans-frozen-pay-and-a-90-day-violation/
  - https://www.auditsocials.com/blog/tiktok-shop-ai-generated-content-product-rules-us-2026
  - https://cedcommerce.com/blog/tiktok-shop-updates-ai-labeling-guidance-for-cross-border-sellers/
  - https://shopee.com.br/blog/shopee-video-o-que-e-como-usar/
  - https://forbes.com.br/forbes-mkt/2025/10/shopee-quer-tornar-afiliados-milionarios-com-videos-online/
  - https://blog.bling.com.br/kwai-shop/
  - https://hotmart.com/en/about
- **Direito:**
  - https://www.planalto.gov.br/ccivil_03/leis/2002/l10406compilada.htm
  - https://planalto.gov.br/ccivil_03/_Ato2023-2026/2025/Lei/L15123.htm
  - https://www.camara.leg.br/proposicoesWeb/fichadetramitacao?idProposicao=2487262
  - https://confidata.com.br/blog/pl-2338-camara-o-que-ja-obriga-uso-de-ia
  - https://propmark.com.br/digital/conar-atualiza-guia-de-publicidade-com-influenciadores-e-inclui-regras-sobre-ia/
  - https://agenciabrasil.ebc.com.br/direitos-humanos/noticia/2026-08/lei-que-aumenta-punicao-crimes-digitais-contra-criancas-e-sancionada
  - https://www.morganlewis.com/pubs/2026/12/digitally-created-performers-in-ads-new-yorks-new-disclosure-rule
  - https://www.afterlife.ai/no-fakes-act-explained
  - https://www.joneswalker.com/en/insights/blogs/ai-law-blog/yes-august-2-still-matters-the-eu-approved-a-high-risk-ai-delay-but-most-trans.html
- **Vozes:**
  - https://github.com/OpenBMB/VoxCPM
  - https://huggingface.co/openbmb/VoxCPM2
  - https://github.com/QwenLM/Qwen3-TTS
  - https://huggingface.co/Qwen/Qwen3-TTS-12Hz-1.7B-VoiceDesign
  - https://github.com/OpenMOSS/MOSS-TTS
  - https://huggingface.co/OpenMOSS-Team/MOSS-VoiceGenerator
  - https://huggingface.co/Zyphra/ZONOS3-Mini
  - https://github.com/resemble-ai/chatterbox
  - https://huggingface.co/ResembleAI/Chatterbox-Multilingual-pt-br
  - https://github.com/petermg/Chatterbox-TTS-Extended
  - https://huggingface.co/hexgrad/Kokoro-82M/blob/main/VOICES.md
  - https://github.com/remsky/Kokoro-FastAPI
  - https://github.com/SWivid/F5-TTS
  - https://huggingface.co/fishaudio/openaudio-s1-mini
  - https://huggingface.co/fishaudio/drama-3
  - https://github.com/index-tts/index-tts
  - https://github.com/microsoft/VibeVoice
  - https://huggingface.co/bosonai/higgs-tts-3-4b
  - https://github.com/FunAudioLLM/CosyVoice
  - https://github.com/canopyai/Orpheus-TTS
  - https://github.com/nari-labs/dia2
  - https://huggingface.co/maya-research/maya1
  - https://huggingface.co/parler-tts/parler-tts-mini-multilingual-v1.1
  - https://huggingface.co/nvidia/magpie_tts_multilingual_357m
  - https://huggingface.co/coqui/XTTS-v2
  - https://artificialanalysis.ai/text-to-speech/leaderboard
  - https://github.com/Plachtaa/seed-vc
  - https://github.com/RVC-Project/Retrieval-based-Voice-Conversion-WebUI
  - https://github.com/IAHispano/Applio
  - https://github.com/resemble-ai/resemble-enhance
  - https://github.com/resemble-ai/Perth
  - https://github.com/facebookresearch/audioseal
- **Preços:**
  - https://elevenlabs.io/pricing/api
  - https://cartesia.ai/pricing
  - https://aistudio.google.com/docs/pricing
  - https://developers.openai.com/api/docs/pricing
  - https://fish.audio/pricing
  - https://platform.minimax.io/docs/guides/pricing

Vistas só em resultado de busca (marcadas [NC] no texto):
- Georgia Tech 2014; eMarketer; estudo do TikTok na Ásia; System1/LBB; ASU.
- Reels de teste do Instagram; Monolith; #TulsaFlop; AppsFlyer; Symphony.
- Migalhas (casos); STJ Súmula 403; Reed Smith; Meta 2024 (isca de celebridade); ghacks (YouTube); Correio 24 Horas.
