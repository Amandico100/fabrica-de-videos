# R22 — Formatos de vídeo curto que vendem e como produzi-los barato com modelo aberto (2026-12-11)

Só pesquisa na internet e leitura do que já foi medido (R5, R15, R16a, R17, R18). Nenhum gasto, nenhuma placa ligada, nenhum dado do projeto enviado a serviço. Marcas: 📊 publicado (endereço na tabela ou na lista de fontes, acesso em 11/12/2026) ou medido por nós (R15, com a seção); 🧮 calculado (conta à vista); 💭 estimativa ou opinião (base dita). Além disso: **[V]** página primária aberta; **[V2]** fonte secundária; **[NV]** não confirmado. Câmbio US$ 1 = R$ 5,73.

**Placa de referência das contas:** RTX 5090 a US$ 0,70/h (típica do Vast.ai, R18 seção 1) → 🧮 US$ 0,000194 por segundo de placa = **R$ 0,00111 por segundo de placa**. As contas não incluem o tempo fixo de sessão (📊 6 min no R15 seção 1); em lote ele se dilui.

**Limite desta pesquisa:** a cota de buscas na web (200 por rodada, somando todos os agentes) acabou antes do fim. O que ficou sem confirmar está marcado [NV] e listado na seção 10.

## 0. Resumo (para o dono)

1. **Há pelo menos 19 formatos de vídeo curto que vendem** (seção 1). Os mais fáceis para IA não são os de pessoa: são os de **produto real + mãos + texto + narração + música**.
2. **Regra de ouro confirmada pelas lojas:** o produto não pode ser redesenhado pela IA. Os artigos de 2026 mostram que os modelos de vídeo **inventam texto** em volta do rótulo (36 a 54% das regiões de texto vizinhas inventadas) e o melhor modelo acerta só 56,5/100 em copiar texto de referência. **O produto entra com pixels reais** (recortado e colado por cima), nunca gerado.
3. **TikTok Shop e Shopee exigem o selo de IA** em conteúdo realista. Na Shopee, postar sem o selo custa 12 pontos de penalidade e a remoção do vídeo; com 15 pontos, a conta perde vídeos e comissão. O TikTok diz que o selo sozinho não reduz o alcance. **O selo ligado por padrão (decisão do dono) está certo.**
4. **O TikTok Shop proíbe "vídeos promocionais repetidos ou quase idênticos"**. A árvore de variações (seção 6) precisa mudar de verdade gancho, cena e narração; trocar só a música não basta.
5. **Desde 19/10/2026 (TikTok Shop EUA) é proibido usar IA para mostrar o efeito principal** de produtos de beleza e saúde [V2]. Nesses casos, o efeito tem de vir de filmagem real.
6. **Roupa no corpo (manequim):** os provadores famosos (CatVTON, IDM-VTON, FitDiT, OOTDiffusion, MagicTryOn) **proíbem uso comercial**. O caminho limpo é editar a imagem com **Qwen-Image-Edit-2511 ou FLUX.2 klein 4B** (Apache) e animar o giro com **Wan 2.2 I2V** (Apache). 🧮 Cerca de **R$ 0,15 a 1,60 por vídeo de 10 s** na 5090, mais cerca de R$ 0,80 uma vez por peça. Régua paga: FASHN US$ 0,15 (480p) por 10 s; Kling US$ 1,82 a 2,38 por 10 s.
7. **Apresentador de IA falando (UGC criado do zero):** abertos com licença comercial: InfiniteTalk, StableAvatar, OmniAvatar, HuMo, EchoMimic v3 (Apache ou MIT), LongCat-Video-Avatar 1.6 e Kandinsky S2V (MIT). 🧮 Cerca de **R$ 0,20 a 2,80 por 20 s**. Régua paga: Creatify US$ 3,9 a 5,5 por minuto; MakeUGC US$ 10 a 16,5 por minuto.
8. **Nenhum modelo aberto faz "pessoa segurando o produto certo"**. O produto entra na imagem-base e é colado de volta por cima no vídeo.
9. **Imagem gerada custa quase nada:** FLUX.2 klein 4B ≈ 1,2 s por imagem na 5090 = 🧮 **US$ 0,0002**. Carrossel e fundo saem por centavos; o custo real é a sessão de placa e as refações.
10. **Música:** **ACE-Step 1.5 (MIT)**, cuja página diz que a música gerada pode ser usada comercialmente. MusicGen, MMAudio, AudioX e ThinkSound são **não comerciais**. No TikTok, conta comercial só usa a **Biblioteca de Música Comercial** dele, que só vale dentro do TikTok.
11. **Montagem:** MoneyPrinterTurbo (MIT, 149 mil estrelas) é a melhor pedreira de código. **Remotion é pago** acima de 3 pessoas (mínimo US$ 100 por mês).
12. **Ordem de construção recomendada:** (1) montagem com mãos e produto reais + narração + legenda + música; (2) roupa dobrada e "achadinhos"; (3) manequim com a peça; (4) apresentador falando; (5) produto na mão gerado com o produto colado de volta. Todos usam as mesmas peças (imagem-base, recorte, voz, legenda, montagem).
13. **Provas em placa antes de prometer:** provador em vídeo (≈ US$ 1,2), produto colado de volta (≈ US$ 0,9), apresentador do zero (≈ US$ 0,9), carrossel e música (≈ US$ 0,15). **Total ≈ US$ 3,2**, uma pergunta por sessão.
14. **Preço de mercado no Brasil:** um vídeo UGC feito por pessoa custa R$ 100 a 250 (mediana R$ 150, levantamento com 428 criadores [V2]). Nossa meta (R$ 0,20 a 1,50) é 100 a 1.000 vezes menor.
15. **Sem confirmação:** se a proibição de voz de IA do TikTok Shop vale para vídeo gravado ou só para live (as fontes discordam); a versão brasileira das regras de IA da Shopee; velocidade medida da maioria dos modelos numa 5090.

---

## 1. Catálogo de formatos

Fontes oficiais que nomeiam formatos:
- **Guia do TikTok for Business:** cinco padrões (tendência, problema→solução, dicas, demonstração, desembalagem) e a estrutura gancho → prova do produto → chamada [V, ads.tiktok.com].
- **Guia da Academia TikTok Shop EUA, mai/2026:** avaliação pessoal, antes/depois, desembalagem, tutorial; o gancho ocupa os primeiros 3 a 6 s e tem de ser sobre o produto [V2, ppc.land].
- **Blog da Shopee Brasil:** "prefira vídeos de até 30 segundos", vertical, um produto por vídeo, produto vinculado ao vídeo para comissionar [V, shopee.com.br/blog].
- **Desempenho por formato:** nenhum dado público confiável [NV].

**Duração e "quando vende mais":** 💭 julgamento prático, salvo quando há fonte. **Dificuldade para IA:** 0 = fácil, 100 = muito difícil; 💭 minha, pela peça mais difícil do formato.

| # | Formato | O que aparece | Duração típica 💭 | Quando vende mais 💭 | Dificuldade IA | Por quê |
|---|---|---|---|---|---|---|
| 1 | **Texto na tela + música** sobre fotos ou vídeo real do produto | Produto real, frases curtas, batida | 7–15 s | Topo de funil, impulso | **10** | Nada gerado além de fundo e música |
| 2 | **Slideshow/carrossel** (modo foto do TikTok) | 4–10 fotos + música + texto | 10–20 s ou carrossel | Moda, decoração | **15** | Imagem gerada é barata. Risco de regra: vídeo só de fotos sem rosto e sem produto físico é proibido no TikTok Shop [V2] |
| 3 | **Roupa como produto** (mãos e peças dobradas) | Mãos mostram shorts e saias numa superfície decorada | 8–15 s | Moda básica, lojas pequenas | **25** | Peça real filmada ou fotografada; IA só troca superfície, decoração e mãos |
| 4 | **"Achadinhos" em lista** | 3–6 produtos em sequência, texto e narração | 20–60 s | Afiliados Shopee, compra por impulso | **25** | Montagem de clipes curtos reais + voz + legenda |
| 5 | **Narração com cenas de apoio** | Voz em cima de clipes do produto e de banco livre | 15–30 s | Produtos que pedem explicação | **20** | Montagem, voz e legenda; cenas de banco têm limites de licença (R17 seção 6) |
| 6 | **"3 motivos" / lista de benefícios** | Texto numerado + cortes rápidos | 15–30 s | Comparar e decidir | **20** | Igual ao 5 |
| 7 | **Tela verde com avaliação** | Pessoa ou mão diante de um print de avaliação | 15–30 s | Confiança | **35** | Montagem simples. **Risco:** sobrepor print da página do produto é proibido no TikTok Shop [V2] |
| 8 | **Bastidor de embalagem de pedido** | Mãos embalando pedidos, etiquetas | 15–30 s | Lojas pequenas, prova social | **45** | Pedidos e etiquetas falsos geram vídeo enganoso. 💭 Só com filmagem real do vendedor |
| 9 | **Desembalagem** | Caixa aberta, produto tirado e ligado | 15–40 s | Perfume, eletrônico, presente | **60** | Mãos abrindo a caixa real: a física da tampa e do plástico é difícil. Caminho: filmagem real com mãos e fundo trocados |
| 10 | **Produto na mão com narração, sem rosto** (perfume no carro, moedor, aquecedor, quebra-ovo) | Mãos pegam e usam o produto | 15–30 s | A maior parte dos exemplos do dono | **55** (com filmagem real) / **85** (gerado) | Com filmagem real e produto colado de volta é viável; gerar o produto inteiro viola a regra de fidelidade |
| 11 | **Demonstração problema→solução** | Dor do cliente e o produto resolvendo | 15–30 s | Casa e cozinha | **60** | O momento "funciona" (ovo quebrando, toalha aquecendo) precisa de física real |
| 12 | **ASMR** | Sons de mexer e abrir em close | 15–40 s | Cozinha, beleza | **50** | Som pode vir de banco CC0; imagem em close denuncia IA. Filmagem real é melhor |
| 13 | **Antes/depois** | Contraste do resultado | 10–20 s | Limpeza, beleza | **70** (regra) | Gerar o "depois" é proibido para beleza e saúde no TikTok Shop EUA desde 19/10/2026 [V2] e na Shopee se exagerado [V]. Só com resultado real |
| 14 | **Comparação** | Produto contra alternativa | 20–40 s | Eletrônicos | **40** | A Shopee proíbe mostrar marca concorrente [V]; comparar com objeto genérico |
| 15 | **Manequim com a roupa** (corpo inteiro ou pescoço para baixo, girando) | Peça no corpo, quarto ou provador, giro, troca de cor | 8–15 s | Moda, inclusive plus size (um dos mais vendidos do dono já tem o selo de IA) | **65** | Peça fiel na imagem é viável; giro de 360° obriga a inventar as costas; estampa e texto deformam |
| 16 | **POV** ("você chegando em casa e...") | Primeira pessoa, mãos, ambiente | 10–20 s | Estilo de vida | **60** | Mãos em primeira pessoa com o produto real |
| 17 | **Apresentador falando com o produto (UGC)** | Pessoa fala para a câmera segurando o produto, com cortes para o produto em uso | 15–45 s | Meio de funil, qualquer categoria | **75** (do zero) / **65** (modelado de vídeo real) | Boca, mãos e produto juntos. Modelar de vídeo real é o que já provamos (R15) |
| 18 | **Depoimento** | Pessoa comum contando a experiência | 15–45 s | Confiança | **75** + risco | Depoimento inventado de "cliente" é enganoso; a Shopee proíbe história inventada para vender [V]. 💭 Só como personagem declarado, nunca como "cliente real" |
| 19 | **Avatar/influenciador 100% IA** | Personagem próprio recorrente | 15–60 s | Marca própria, infoproduto | **70** | Consistência do personagem entre vídeos (ficha, R5) |

**Ressalvas de regra** (seção 3.5 e fontes):
- **Selo de IA:** em conteúdo realista é obrigatório no TikTok [V] e na Shopee [V].
- **Voz de IA:** o TikTok Shop proíbe voz não ao vivo em live; para vídeo gravado as fontes discordam [V2, conflito não resolvido]. Até resolver, ter uma voz humana gravada como opção (a do dono pelo Seed-VC, R15 seção 8.3) e preferir formatos que funcionam só com texto e música.
- **Movimento:** vídeo vendável precisa de pelo menos 3 s de imagem em movimento, sem foto parada nem laço [V2, regra do TikTok Shop de 23/05/2026].

**Brasil:** o TikTok Shop cresceu 102 vezes em GMV diário no primeiro ano, e os afiliados ativos 46 vezes. Subcategorias de topo: body splash e perfume masculino, panelas, lençóis, garrafas térmicas, fones e relógios inteligentes [V, newsroom.tiktok.com, jun/2026]. A Shopee diz ter mais de 5 milhões de afiliados [V, conteúdo patrocinado na Forbes MKT]. 💭 Os exemplos do dono (perfume árabe, cozinha, moda) estão nas categorias que mais vendem.

---

## 2. Roupa no corpo (provador virtual em vídeo)

### 2.1 Modelos de imagem (vestir a peça)

| Modelo | Pesos | Licença | VRAM e velocidade | Observação |
|---|---|---|---|---|
| CatVTON | sim | **CC BY-NC-SA 4.0: não comercial** [V, HF zhengchong/CatVTON] | < 8 GB em 1024×768 | Fora |
| IDM-VTON | sim | **CC BY-NC-SA 4.0** [V, GitHub yisol] | — | Fora |
| FitDiT (Tencent) | sim | **CC BY-NC-SA 4.0**; comercial só pela Tencent Cloud [V] | — | Fora |
| OOTDiffusion | sim | **CC BY-NC-SA 4.0** [V] | — | Fora |
| OmniTry | LoRA sobre FLUX.1-Fill-dev | código Apache; base FLUX.1 dev **não comercial** [V] | ≥ 28 GB | Fora pela base |
| Flux-Kontext-TryOn (LoRA da comunidade) | sim | base FLUX.1 Kontext dev **não comercial**; a licença comercial avulsa da BFL não cobre o Kontext dev [V, help.bfl.ai] | cabe numa 4090 em 8 bits | Fora |
| **Leffa** | sim | **MIT** no card [V] | 📊 ≈ 6 s por imagem numa A100 | Permitido no papel; treinado em VITON-HD/DressCode, bases de uso acadêmico [NV]. 💭 Risco baixo-médio |
| **Qwen-Image-Edit-2511** (20B) | sim | **Apache 2.0** [V] | 40 passos; LoRA Lightning de 4 passos (lightx2v) [V2]; 📊 4 passos: 3,45 s (NVFP4) ou 9,8 s (BF16) numa placa não informada [V2] | **Candidato a campeão**: várias imagens de entrada (peça + manequim + cenário), melhor consistência de personagem que a 2509 |
| **DSR-Tryon** (ajuste do Qwen-Image para provador) | sim | **Apache 2.0** [V, HF plwang/DSR-Tryon] | — | Candidato especializado; testar junto |
| **FLUX.2 klein 4B** | sim | **Apache 2.0** [V] | ≈ 13 GB; 📊 ≈ 1,2 s por imagem na 5090 (4 passos, texto→imagem) [V2, blog do Comfy] | Edição com várias referências; rápido. Reserva |
| FLUX.2 klein 9B | sim | **não comercial** [V] | — | Fora |
| FLUX 3 Image Klein (5,6B, out/2026) | sim | FLUX Kommunity: saída comercial só abaixo de US$ 5 milhões de receita por ano [V, R5] | 📊 ≈ 4 s por imagem na 5090 (INT8, 16 passos) | Permitido hoje; cláusula de receita |
| Qwen-Image-2.1 (set/2026) | sim | **Qwen Research License: pesquisa** [V] | — | Fora |
| Oxygen-TryOn (JD, jul/2026) | autores "pretendem publicar" | **não confirmada** [NV]; base JoyAI-Image-Edit é Apache | 16B | Acompanhar (diz superar o Qwen-Edit-2511 em provador, por medida dos próprios autores) |
| Any2AnyTryon, OrthoTryOn | [NV] | [NV] | — | Não confirmados |
| **Nano Banana Pro Edit** (pago, via endpoint público do RunPod) | — | serviço pago | 📊 US$ 0,14 por imagem (R15 seção 1) | Já usado no projeto. 💭 Aceitável como custo único por peça ou personagem |

**Plus size, estampa e texto:** nenhum card publica medida [NV]. É a primeira coisa a testar.

### 2.2 Modelos de vídeo (animar o giro)

| Modelo | Pesos | Licença | O que faz | Observação |
|---|---|---|---|---|
| **Wan 2.2 I2V A14B + LoRA de 4 passos** | sim | **Apache 2.0** [V] | Imagem → vídeo de 5 s; primeiro e último quadro no ComfyUI (`WanFirstLastFrameToVideo`, R17 seção 5) | **Campeão para o giro.** Tempo na 5090: 📊 10,7 s por 5 s em 480p com o motor LightX2V otimizado (R17 seção 5, [V]); 📊 ≈ 2 min em ComfyUI int8 [V2] |
| **Wan 2.1 VACE 14B** | sim | **Apache 2.0** [V] | Referência + máscara: a peça como referência, o manequim se mexendo | Reserva para manter a peça entre cortes |
| Eevee (LoRA sobre o VACE-14B, abr/2026) | sim | **não informada** [NV] | Provador em vídeo em close | Acompanhar |
| **Wan2.2-Animate (v1), modo substituição** | sim | **Apache 2.0** [V] | Troca a pessoa de um vídeo-guia de "girar" pela imagem com a peça | Usar vídeo real de giro como guia (movimento humano) |
| **Wan-Animate-2** (nosso campeão) | sim | Apache 2.0 (R16a) | Anima a imagem-base com a atuação de um vídeo original | Para modelar um TikTok de provador já existente (o caminho "modelagem" do dono) |
| MagicTryOn | sim | **CC BY-NC-SA 4.0** [V] | Provador em vídeo | Fora |
| CatV2TON | repositório 404 | [NV] | — | Não confirmado |
| DreamVVT, Dress&Dance, Fashion-VDM, Vanast | pesos não encontrados | — | — | Não confirmados |
| Kandinsky 6.0 Video | sim | MIT [V2] | Texto→vídeo; **sem** modo de referência no HF [V] | Reserva para fundo |
| Wan 2.5/2.6/2.7 | 2.6 aparentemente só por API; 2.7 aberto só segundo um blog [NV] | — | — | Não confirmado |

### 2.3 Fluxo recomendado (aberto e comercial) 💭

1. **Fotos do anúncio → imagem-base com a peça fiel** (Qwen-Image-Edit-2511 com peça + manequim sem rosto + quarto). Gerar **frente, perfil e costas** (as costas a partir da foto de costas do anúncio, quando houver).
2. **Conferência automática antes de animar:** OCR da estampa ou texto contra a foto real; diferença de cor (média em Lab) dentro de uma faixa; recusar a imagem fora disso. Mesma regra do R15 seção 10.1: medir a imagem-base antes de gastar vídeo.
3. **Giro:** Wan 2.2 I2V com **primeiro quadro = frente e último quadro = costas** (ou perfil), 480×832, 4 passos, dois trechos de 5 s encadeados. A outra opção é um vídeo real de pessoa girando no quarto, de banco livre, como guia do Wan-Animate (movimento humano real, com menos cara de IA).
4. **Troca de cor no meio do vídeo:** editar só a cor da peça na imagem-base (uma variável por vez, R15 seção 10.2) e gerar o segundo trecho a partir dela; o corte no meio esconde a troca.
5. **Embalagem plástica na frente do corpo:** foto real da embalagem recortada e colada por cima (seção 3), não gerada.
6. **Modos de falha conhecidos** (artigos Vanast, Eevee, TripVVT [V2]): a peça muda entre a imagem e o vídeo; textura perdida em close; **estampa e logo deformam quando o corpo gira**; costas inventadas; mãos deformadas. Nenhuma fonte mede a taxa de falha do giro de 360° [NV]. 💭 Preferir giro de meia volta (frente → perfil → frente) quando a peça tem estampa.

### 2.4 Custo 🧮 de um vídeo de 10 s na 5090 (US$ 0,70/h)

| Etapa | Conta | Custo |
|---|---|---|
| Imagem-base (Qwen-Edit-2511, 4 passos) | 📊 ≈ 10 s por imagem [V2] × 3 vistas × 3 tentativas = 90 s × R$ 0,00111 | **R$ 0,10** por peça (uma vez) |
| ou imagem-base paga (Nano Banana Pro) | 📊 US$ 0,14 × 1 a 2 tentativas | **R$ 0,80 a 1,60 por peça** (uma vez) |
| Giro, 2 trechos de 5 s em 480p | otimista 2 × 10,7 s = 21 s; ComfyUI 2 × 120 s = 240 s. × 3 tentativas = 64 a 720 s | **R$ 0,07 a 0,80** |
| Ampliação para 1080p | 📊 FlashVSR R$ 4,36/min (R15 seção 9.2) × 1/6 = R$ 0,73; ampliação simples ≈ R$ 0 | **R$ 0 a 0,73** |
| Texto, legenda, música, montagem | CPU | ≈ R$ 0 |
| **Total por vídeo** | | **≈ R$ 0,15 a 1,60** + custo da peça (uma vez) |

**Réguas pagas, só para comparar:**

| Serviço | Preço | Fonte |
|---|---|---|
| FASHN | foto US$ 0,075. Vídeo de 10 s: **US$ 0,15** (480p, = R$ 0,86), US$ 0,45 (720p), US$ 0,90 (1080p) | [V] help.fashn.ai, fashn.ai/pricing |
| Kling | provador por imagem **US$ 0,112**; "AI Apparel Replicator" em vídeo US$ 0,182 a 0,238/s em 720p → 🧮 **US$ 1,82 a 2,38 por 10 s** (R$ 10 a 14) | [V] kling.ai/document-api |
| Google Vertex virtual-try-on | US$ 0,06 por imagem | [V2] agregador |
| Veo 3.1 Fast (Vertex) | US$ 0,15/s → 🧮 US$ 1,50 por 10 s | [V2] agregador |
| Higgsfield | US$ 19/mês (270 créditos) a 375/mês; crédito por geração não informado | [V] higgsfield.ai/pricing.md |
| Botika | ≈ US$ 0,92 por foto (estimativa de terceiro) | [V2] |
| Pic Copilot | 5 a 10 Pcoins por geração; planos de US$ 7,99 e 14,90 | [V2] |

💭 **Leitura:** o FASHN a US$ 0,15 por 10 s em 480p é a régua mais dura: barato, pronto e comercial. O nosso caminho aberto só ganha se a peça sair fiel com menos refações e com o nosso enquadramento (quarto, sem rosto, embalagem). Vale um teste de comparação de US$ 0,30 a 0,45 no FASHN na mesma prova (seção 9).

---

## 3. Produto na mão com fidelidade total

### 3.1 O que a pesquisa mostra sobre texto em vídeo gerado

| Achado | Fonte |
|---|---|
| Modelos de vídeo a partir de imagem (4 modelos, 3 fornecedores) mantêm bem o texto principal (0,90 a 0,94), mas **36 a 54% das regiões de texto em volta são inventadas**, mesmo com o pedido proibindo texto novo; as medidas comuns (VBench) não percebem | 📊 [V] arxiv.org/abs/2611.00079 |
| Copiar texto de imagens de referência para o vídeo: o melhor tira **56,51/100** e piora quando há mais textos | 📊 [V] arxiv.org/abs/2610.13412 |
| Melhor modelo de edição de imagem passa em só 29% das conferências de fidelidade de produto (Photoroom, 850 produtos) | 📊 [V2] R5 |

**Conclusão:** rótulo com texto (árabe é o pior caso) **não pode ser redesenhado pela IA**. Isso fecha com a regra das lojas: o TikTok Shop proíbe IA que "altere os atributos do produto" [V, página de IA do TikTok Shop Reino Unido], e a Shopee exige que o vídeo represente "com precisão o produto real" [V, help.shopee.sg].

### 3.2 Os quatro caminhos

| Caminho | Como | Texto do rótulo | Mãos | Física (líquido, tampa, botão) | 🧮 Custo por 15 s na 5090 | Risco de "produto diferente" |
|---|---|---|---|---|---|---|
| **(a) Recortar o produto real e compor em camadas** | Filmagem ou foto real → SAM 3.1 segue o produto → recorte fino (BiRefNet) → cola sobre cena gerada, com casamento de cor, sombra e grão (mesma máquina do R17) | **Perfeito** (pixels reais) | Difícil se as mãos forem novas: segurar e cobrir dedos quebra fácil. Fácil se as mãos vierem junto do recorte | Só a que existe na filmagem | Recorte 📊 R$ 1,39/min na A40 (R15 seção 10) → 15 s ≈ **R$ 0,35**; fundo gerado uma vez por cenário 📊 R$ 0,35 (R15 seção 9.2) | **O menor** |
| **(b) Imagem→vídeo a partir da foto do produto** | Wan 2.1 VACE (referência), Phantom-Wan, MAGREF, SkyReels-V3-R2V, Bernini-R | **Ruim ou não provado** (seção 3.1) | Boas a médias (ponto forte desses modelos) | Plausível, inventada | 🧮 ≈ 3 trechos de 5 s × 30 a 120 s 💭 × 2 tentativas = 180 a 720 s = **R$ 0,20 a 0,80** | **Alto** |
| **(c) Editar vídeo real trocando só fundo e mãos** | VACE com máscara (refaz fundo e mãos) ou Wan-Animate em substituição → **colar de volta os pixels originais do produto** em cada quadro | Bom **se** o produto ficar fora da máscara e for colado de volta (o modelo passa tudo pelo codificador e amolece o texto [V2]) | Boas; o movimento real das mãos é mantido | **Real** (vem da filmagem) | Segunda passada de modelo 14B: 💭 ordem de grandeza da geração do R15, 📊 R$ 1,86/min na 5090 a US$ 0,71/h (R15 seção 9.1) → 15 s ≈ **R$ 0,47** + recorte R$ 0,35 = **≈ R$ 0,80** | Baixo a médio |
| **(d) LoRA do produto** | Treinar uma LoRA com fotos do produto | Aprende forma e cor; **continua redesenhando o rótulo** 💭 | como (b) | como (b) | Treino [NV]; para o Wan 2.2, R5 cita 1,3 a 2,2 h de 5090 [V2] = 🧮 US$ 0,9 a 1,5 por produto | Alto no texto |

**Modelos do caminho (b) e (c), licenças conferidas:**

| Modelo | Licença | VRAM | Fonte |
|---|---|---|---|
| Wan 2.1 VACE 14B | Apache 2.0 | não informada | [V] HF Wan-AI |
| Phantom-Wan 1.3B/14B | Apache 2.0; até 4 referências | exemplos com 8 placas | [V] GitHub Phantom-video |
| MAGREF | Apache 2.0 | **≈ 70 GB numa H100** (80 recomendados) | [V] GitHub |
| SkyReels-V3-R2V-14B | "skywork-license" (texto [NV]); a do A2 permite uso comercial mas pede "revisão de segurança" para serviço na internet | modo FP8 abaixo de 24 GB | [V] |
| Bernini-R (ByteDance) | Apache 2.0; referência→vídeo, inserção em vídeo, reiluminação | H100 de referência | [V] |
| HunyuanCustom | Tencent: **exclui UE, Reino Unido e Coreia** | 80 GB | [V] → **Fora** (mesmo critério do R17) |
| LTX "Ingredients" | Licença LTX: **obriga declarar conteúdo gerado** | — | [V] → Fora (R16a) |
| Lucy Edit Dev | **não comercial** | — | [V] → Fora |
| Ditto/Editto | **CC BY-NC-SA** | — | [V2] → Fora |
| OmniInsert, Smart-Insertion-V (inserir produto em vídeo com harmonização) | código "será publicado" | — | [V]/[V2] → Acompanhar |

### 3.3 Caminho mais seguro por tipo de produto 💭

| Tipo | Caminho | Por quê |
|---|---|---|
| **Rígido com rótulo** (caixa de perfumes árabes, quebra-ovo) | **(c) com colagem de volta**, ou (a). Filmar o produto real sendo manuseado (o vendedor costuma ter esse vídeo); o modelo troca fundo, luz e mãos; o produto volta com os pixels reais. (b) só em tomadas onde o rótulo não é legível | Texto inventado é a falha mais provável |
| **Eletrônico com tela ou botão** (moedor, luminária, aquecedor ligado) | **(c)** mantendo a tela, o LED e o apertar de botão reais | Mostrar função que o produto não tem viola "alterar atributos" |
| **Tecido** (toalha, roupa dobrada) | (b) ou (c) aceitáveis | Pouco texto; dobra e caimento são o ponto forte; conferir cor e padrão |
| **Líquido ou cosmético em uso** | **Só filmagem real no efeito**; a IA troca cenário e apresentador | Regra de beleza e saúde do TikTok Shop EUA desde 19/10/2026 [V2] e física de líquido inventada |

**Conferência obrigatória antes de publicar (todos os tipos):** OCR do rótulo em quadros do vídeo final contra a foto real; recusar se houver diferença. Isso vira uma classe de evidência própria na fábrica ("produto: pixels reais" contra "produto: gerado").

**De onde vem o material real do produto:** vídeo e fotos do próprio vendedor ou fornecedor (o afiliado normalmente recebe), ou uma filmagem de celular de 20 s. 💭 Pergunta para o dono: os vendedores dele fornecem vídeo do produto? Se sim, o caminho (c) é o padrão.

---

## 4. Apresentador de IA falando com o produto (UGC)

### 4.1 Modelos abertos (imagem + áudio → pessoa falando)

| Modelo | Licença | VRAM | Resolução e duração | Velocidade publicada | Mãos, corpo e produto |
|---|---|---|---|---|---|
| **LongCat-Video-Avatar 1.6** (Meituan, 13/11/2026) | **MIT** [V] | bf16 ≈ 30 GB, int8 ≈ 15 GB [V2]; demonstração com 2 placas | "mais de 10 minutos" por continuação [V] | sem números; 8 passos [V] | Texto→vídeo e imagem→vídeo; mãos e objeto não citados. ComfyUI só até a 1.5 [V2] |
| **Kandinsky S2V 1.0** Lite 2B / Pro 21B | **MIT** [V] | **≥ 48 GB** (pico 46 a 57 GiB); ≈ 28 GB com VAE em ladrilhos, que deixa costuras leves | 512×768 e 1280×768, 25 qps, trechos de 5 s encadeados | 📊 segundos de placa por segundo de vídeo numa H100: Lite destilado 8,7; Pro destilado 41,5 [V] | Aceita texto; juízes preferiram o Pro nas mãos [V] |
| **InfiniteTalk** (MeiGen) | **Apache 2.0** [V] | modo de pouca VRAM [V] | 480p e 720p; imagem→vídeo "bom até 1 minuto", depois a cor desvia [V] | 4 passos com LoRA lightx2v [V]; endpoint público do RunPod: 📊 **US$ 0,25 por vídeo em 480p**, US$ 0,50 em 720p [V] | Cabeça, corpo e expressão; "menos distorção de mão que o MultiTalk" (sem medida) |
| MultiTalk | Apache 2.0 [V] | 480p numa 4090 | até 15 s | — | Várias pessoas conversando |
| **HuMo** 1.7B / 17B (ByteDance) | **Apache 2.0** [V] | 1.7B em 32 GB | treinado em 97 quadros (≈ 3,9 s) | 📊 1.7B: 8 min por vídeo 480p numa placa de 32 GB, 50 passos [V] | Segue bem o texto; cita imagens de referência para "objetos de cena" |
| OmniAvatar 14B | **Apache 2.0** [V] | 36 / 21 / 8 GB | só 480p | 📊 16 s por passo numa A800 (sem o número de passos) | Comportamento pelo texto |
| Wan2.2-S2V 14B | Apache 2.0 [V] | **≥ 80 GB** numa placa | 480p/720p | — | Aceita vídeo de pose |
| **StableAvatar 1.3B** | **MIT** [V] | ≈ 18 GB; ≈ 3 GB com descarregamento | 480×832, "duração infinita" | 📊 **5 s em 480×832 em 3 min numa RTX 4090** [V] | — |
| EchoMimic v3 / Flash | Apache 2.0 [V] | 12 GB | até 768×768 | 8 passos | — |
| FantasyTalking v1 | Apache 2.0 [V] | 40 / 20 / 5 GB | 512×512 | 15,5 s por passo numa A100 | — |
| HunyuanVideo-Avatar | Tencent: **exclui UE, Reino Unido e Coreia** [V] | — | — | — | **Fora** |
| Sonic, TalkVerse | **não comerciais** [V]/[V2] | — | — | — | **Fora** |
| FantasyTalking2, Hallo4, Talker-T2AV, Live Avatar | [NV] | — | — | — | Não confirmados |

**Sincronia de boca (Sync-C, maior é melhor; números dos autores do Kandinsky, não independentes)** [V, arXiv 2610.19290]:
- **Base HDTF:** LongCat 1.5 = 8,48; Kandinsky Pro = 8,12; InfiniteTalk = 7,70; Wan-S2V = 7,49; OmniAvatar = 7,25.
- **Não comparar com o nosso LSE-C (R15):** é outro recorte e outra base.

**Segurar o produto:** **nenhum modelo aberto tem entrada de "referência de produto"** [V, nas páginas abertas]. 💭 Caminho:
1. O produto entra **na imagem-base**, na mão do personagem (edição de imagem com a foto real; custo único por produto e personagem).
2. O modelo de fala anima.
3. O produto é **colado de volta** com recorte seguido quadro a quadro (seção 3), porque o modelo vai amolecer o rótulo.
4. **Cortes para o produto em uso** vêm de filmagem real (como no exemplo da luminária).

### 4.2 Custo 🧮 de 20 s na 5090 (US$ 0,70/h = US$ 0,01167 por minuto de placa)

| Modelo | Conta | Custo por 20 s |
|---|---|---|
| StableAvatar | 3 min por 5 s (4090) × 4 = 12 min × 0,01167 | US$ 0,14 = **R$ 0,80** (💭 a 5090 deve ser mais rápida) |
| HuMo 1.7B | 20 ÷ 3,9 ≈ 5,1 trechos × 8 min = 41 min | US$ 0,48 = **R$ 2,75** |
| Kandinsky S2V Lite destilado | 20 × 8,7 s = 174 s (H100) → placa de 48 GB a ≈ US$ 0,49/h (A6000 no Vast, R18), supondo 2× mais lenta que a H100 💭 = 348 s | US$ 0,05 = **R$ 0,27** |
| InfiniteTalk pelo endpoint do RunPod (pago por vídeo) | US$ 0,25 (480p) | **R$ 1,43** |
| **Nosso fluxo de modelagem** (Wan-Animate-2, 24 qps) | 📊 27,4 s de placa por s de vídeo (R15 seção 9.1) × 20 = 548 s; + recorte 📊 R$ 1,39/min × 1/3 | **R$ 0,61 + 0,46 ≈ R$ 1,07** |

Somar a voz: ElevenLabs 📊 ≈ US$ 0,03 por 21 s (R15 seção 9.3) = R$ 0,17; ou Seed-VC 📊 14 s de placa por minuto de áudio (R15 seção 8.3) ≈ R$ 0,005.

**Réguas pagas (só comparar):**

| Serviço | Conta | Por minuto |
|---|---|---|
| Creatify | US$ 15 por 11 vídeos de 15 s; Pro US$ 55 por 56 | 🧮 **US$ 5,45 / 3,93** [V] |
| MakeUGC | US$ 2,75 a 1,74 por vídeo de 10 s | 🧮 **US$ 16,50 a 10,44** [V] |
| Synthesia (avatar de estúdio, não UGC) | US$ 19 por ≈ 12 min a US$ 708/ano por ≈ 720 min | 🧮 **US$ 1,58 a 0,98** [V] |
| Gemini Omni 1.2 Flash (Google AI Studio) | US$ 0,07/s em 720p | 🧮 **US$ 4,20** [V] |
| HeyGen, Topview, Higgsfield, Captions | planos de US$ 29 a 375 por mês; crédito por minuto não publicado | [NV] |
| Arcads, Veo 3.x (preço oficial) | página de preço não encontrada | [NV] |

### 4.3 Quando usar cada um 💭

- **Criar do zero** (roteiro → imagem com o produto na mão → modelo de fala). Usar quando:
  - não existe vídeo original bom;
  - precisa de volume em vários idiomas;
  - o formato é "falando parado para a câmera".

  A boca é o ponto forte (Sync-C alto). Os gestos são genéricos e as mãos imprevisíveis, por isso convém manter as mãos fora da tela ou paradas segurando o produto.
- **Modelar um vídeo original** (Wan-Animate-2, o que o R15 provou). Usar quando:
  - existe um TikTok que já vendeu;
  - a atuação, os gestos e o manuseio do produto importam.

  É o uso principal do dono (VISAO-DO-DONO seção 2) e tem menos cara de IA, porque o movimento é humano.
- **Teste que decide:** o mesmo roteiro de 20 s nos dois caminhos, medidos com os nossos medidores (SyncNet com média de 5 cópias, identidade) e pelo olho do dono.

---

## 5. Formatos baratíssimos sem geração pesada de vídeo

### 5.1 Imagem gerada: custo por imagem na 5090 (US$ 0,000194 por segundo de placa)

| Modelo | Velocidade | 🧮 US$ por imagem (≈ 1 MP) | Licença |
|---|---|---|---|
| **FLUX.2 klein 4B** (destilado) | 📊 ≈ 1,2 s, 4 passos [V2, docs.comfy.org] | 1,2 × 0,000194 = **0,00023** | **Apache 2.0** [V] |
| **Z-Image-Turbo** (6B) | 📊 ≈ 2,3 s numa 4090, 8 passos [V2]; um usuário mediu 7,2 s | **0,00045** (a 1,4) | **Apache 2.0** [V] |
| FLUX 3 Image Klein | 📊 ≈ 4 s, INT8, 16 passos [V] | **0,00078** | Kommunity (< US$ 5 milhões por ano) [V] |
| Qwen-Image-2512 | 50 passos; tempo não publicado [NV] | [NV] | Apache 2.0 [V] |
| HiDream-I1 | [NV] | [NV] | MIT, mas usa Llama 3.1 como codificador de texto (licença Llama) [V] |
| FLUX.2 dev, klein 9B, Qwen-Image-2.1 | — | — | **não comerciais ou pesquisa** → Fora |

💭 Em 1080×1920 contar 2× ou mais. Mesmo com 4× de folga e 4 tentativas, a imagem sai a menos de **US$ 0,01**. O que pesa é ligar a placa: **gerar imagens em lote, na mesma sessão do vídeo**.

### 5.2 Movimento barato sobre foto

| Ferramenta | Licença | Uso |
|---|---|---|
| Ken Burns (zoom e deslize) | FFmpeg `zoompan` | Grátis, CPU |
| Depth Anything 3: **DA3MONO-LARGE, SMALL e BASE** | **Apache 2.0** (Giant e Large são **não comerciais**) [V] | Profundidade para parallax 2,5D |
| Depth Anything V2 | só o Small é Apache; o resto é **não comercial** [V] | — |
| DepthFlow | **AGPL-3.0** [V] | Usar como ferramenta separada, sem modificar, ou escrever o deslocamento próprio |

**Atenção à regra do TikTok Shop:** vídeo vendável precisa de pelo menos 3 s de movimento real, sem foto parada nem laço [V2]. 💭 Ken Burns provavelmente conta como "foto parada"; colocar pelo menos um clipe real do produto ou um trecho gerado.

### 5.3 Ferramentas abertas de montagem

| Ferramenta | Estrelas (11/12/2026) | Licença | O que aproveitar |
|---|---|---|---|
| **MoneyPrinterTurbo** | 148.800 | **MIT** | Fluxo inteiro: roteiro por modelo de linguagem → cenas de Pexels/Pixabay/Coverr → voz (Edge, Kokoro, Chatterbox, ElevenLabs...) → legenda (faster-whisper) → FFmpeg; tem API e linha de comando [V]. **Melhor pedreira** |
| **WhisperX** | 26.680 | BSD-2 | Tempo por palavra para legenda animada [V] |
| MoviePy | 15.299 | MIT | Composição em Python [V] |
| ShortGPT | 8.259 | MIT | Parado desde fev/2025; só ideias [V] |
| Editly | 5.677 | MIT | Vídeo declarado em JSON → FFmpeg; slideshow, títulos, abaixar a música sob a voz [V] |
| Revideo | ≈ 4,3 mil | MIT | Vídeo por código (TypeScript) sem a licença do Remotion [V]; manutenção [NV] |
| short-video-maker | 1.539 | MIT (mas depende do Remotion) | **Arquivado** [V] |
| **Remotion** | 78.958 | **Própria**: grátis só para empresas de até 3 pessoas; automação US$ 0,01 por renderização com mínimo de **US$ 100/mês** [V] | **Evitar** |

💭 A fábrica já tem montagem em FFmpeg (composição do R17). Recomendo **não adotar** MoneyPrinterTurbo inteiro, e sim copiar dele, como receitas próprias no catálogo: busca de cenas de banco, legenda palavra por palavra, música com volume que abaixa sob a voz e modelos de texto na tela.

### 5.4 Custo 🧮 por peça

| Peça | Conta | Custo |
|---|---|---|
| Carrossel de 6 imagens | 6 × 4 tentativas × 1,2 s = 29 s de 5090 | **R$ 0,03** |
| Slideshow de 15 s com narração e legenda | imagens R$ 0,03 + voz ElevenLabs R$ 0,17 (ou voz aberta ≈ R$ 0) + legenda e montagem em CPU | **R$ 0,05 a 0,20** |
| Narração com cenas de banco (30 s) | cenas grátis (Pexels/Pixabay, R17 seção 6) + voz + legenda | **R$ 0,05 a 0,35** |
| Texto + música sobre vídeo real do produto | música gerada (ACE-Step, < 10 s numa 3090 [V]) + CPU | **≈ R$ 0,01** |

Tempo fixo de sessão (📊 6 min no R15) = 🧮 US$ 0,07 por sessão na 5090; dividido por 50 peças, R$ 0,01 cada.

---

## 6. Variações baratas de um mesmo vídeo-base

**Restrição nova:** o TikTok Shop pede "não gerar vídeos promocionais repetitivos ou quase idênticos" [V, página de IA do TikTok Shop Reino Unido], e o TikTok tira do "Para você" conteúdo "reaproveitado sem nada novo" [V, diretrizes]. Variar só a música ou a cor da legenda é arriscado. 💭 Cada variação publicada deve mudar **pelo menos dois** dos itens: gancho, narração/voz, cena/fundo, ordem dos cortes.

### Árvore de variação (vídeo-base de 15 a 20 s; custo de cada ramo 🧮)

```
Vídeo-base (R$ 1,50 — referência do dono)
│  guarda: camadas separadas (personagem recortado, produto real recortado, fundo, voz, música, legenda)
│
├─ Ramo A — só montagem (CPU, ≈ R$ 0,00 a 0,02)
│    texto na tela · cor e estilo da legenda · música (outra faixa do ACE-Step ≈ R$ 0,01)
│    ordem dos cortes · chamada final · capa
│
├─ Ramo B — voz nova (≈ R$ 0,01 a 0,20)
│    nova narração por texto→fala (ElevenLabs 📊 ≈ R$ 0,17 por 20 s) ou voz trocada (Seed-VC ≈ R$ 0,005)
│    · sem rosto (mãos, produto): pronto, sem custo extra
│    · com boca na tela: + corretor de boca (TBDub 📊 R$ 1,0/min → R$ 0,33 por 20 s, R15 seção 8.2)
│      ou regerar o personagem (ramo E)
│
├─ Ramo C — idioma (R$ 0,02 a 0,55)
│    tradução + voz (≈ R$ 0,17) + legenda; com boca na tela, + corretor (R$ 0,33)
│
├─ Ramo D — gancho novo nos 3 primeiros segundos (R$ 0,05 a 0,40)
│    · texto ou cena de banco: ≈ R$ 0,05
│    · 3 s gerados (imagem→vídeo 480p, 1 trecho de 5 s × 2 tentativas, 20 a 240 s de 5090): R$ 0,02 a 0,27
│    · 3 s de personagem modelado: 📊 27,4 s/s × 3 × R$ 0,00111 ≈ R$ 0,09 (+ recorte)
│
├─ Ramo E — fundo/cenário novo em camadas (R$ 0,05 a 0,40)
│    reusa o recorte do personagem e do produto; troca a placa de fundo
│    · placa de banco: grátis · placa gerada: 📊 R$ 0,35 uma vez por cenário (R15 seção 9.2)
│    · composição em CPU ≈ R$ 0; a luz do personagem fica a da cena original (só cenários de luz parecida)
│
├─ Ramo F — cor da peça (manequim) (R$ 0,10 a 0,80)
│    editar só a cor na imagem-base (≈ R$ 0,01) e REGERAR o giro (R$ 0,07 a 0,80)
│
└─ Ramo G — personagem, mãos ou corpo novos (custo cheio: R$ 0,60 a 1,60)
     regerar a pessoa; reusar roteiro, voz, música, produto colado e montagem
```

🧮 **Variação típica a R$ 0,20:** ramo A + ramo B sem rosto (R$ 0,17) ou ramo A + ramo D com cena de banco + ramo E com placa de banco (≈ R$ 0,05). **Com rosto falando na tela, a variação de voz custa R$ 0,35 a 0,50** por causa da boca. 💭 Por isso, para variar barato, os formatos sem rosto (mãos, manequim sem cabeça, produto) são os melhores: a voz muda sem tocar no vídeo.

**O que exige regerar:** personagem, mãos novas, corpo, roupa (inclusive a cor, no manequim), e qualquer ação nova com o produto.

**O que precisa ser guardado do vídeo-base:** as camadas separadas (personagem recortado com máscara, produto recortado, fundo, faixas de áudio separadas, legenda como texto e não queimada). 💭 É decisão de arquitetura da fábrica: o trabalho deve gravar as camadas como artefatos, não só o MP4 final.

---

## 7. Carrossel "de revista"

**Fluxo aberto recomendado 💭** (licenças conferidas na seção 2.1):
1. **Ficha do personagem** (R5): 5 a 10 fotos de referência do rosto, geradas uma vez.
2. **Cada foto do carrossel:** Qwen-Image-Edit-2511 com várias imagens (rosto da ficha + foto da peça + descrição da luz editorial: "luz de janela suave, fundo liso, 85 mm"); reserva: FLUX.2 klein 4B com várias referências (Apache).
3. **Consistência do rosto:** referência fixa da ficha em todas as fotos; se não bastar, LoRA do personagem sobre Qwen-Image ou klein 4B (herda a licença da base, Apache). **Evitar InstantID/PuLID**: o código é Apache, mas os modelos de rosto InsightFace que eles carregam são **não comerciais** [V2].
4. **Fidelidade da peça:** a mesma conferência da seção 2.3 (OCR da estampa, cor). Peça com logo ou texto: colar o recorte da foto real por cima, com ajuste de perspectiva, em vez de deixar o modelo redesenhar.
5. **Ampliação:** imagem parada pode usar ampliador generativo sem o custo do vídeo.

🧮 **Custo:** Qwen-Edit 4 passos ≈ 10 s por imagem [V2] × 8 fotos × 3 tentativas = 240 s = **R$ 0,27 por carrossel de 8 fotos**; com klein 4B ≈ R$ 0,03. Com Nano Banana Pro (pago) seria 📊 US$ 0,14 × 8 × 1,5 ≈ US$ 1,7 = R$ 9,60. **Aberto, R$ 0,03 a 0,30.**

**Regra de plataforma:** carrossel de fotos no modo foto do TikTok é uma postagem diferente de vídeo vendável. Para vídeo vendável, a regra exige movimento [V2]. A regra de selo de IA vale para os dois.

**Sósia de celebridade:** não pesquisado aqui, a pedido. O risco legal é tratado em outro relatório. 💭 Os personagens do projeto são próprios; não usar rosto parecido com pessoa real conhecida até aquele relatório dizer o contrário. O TikTok Shop também proíbe usar rosto ou voz de alguém sem permissão [V2].

---

## 8. Áudio: música e efeitos livres

### 8.1 Música gerada por modelo aberto

| Modelo | Licença dos pesos | A música gerada pode ser usada comercialmente? |
|---|---|---|
| **ACE-Step 1.5** (+ XL 4B, abr/2026) | **MIT** [V] | **Sim**: a página diz textualmente que a música gerada pode ser usada para fins comerciais; diz ter sido treinado com dados licenciados, livres e sintéticos (afirmação dos autores). < 10 s por música numa RTX 3090 [V]. **Campeão** |
| HeartMuLa (oss-3B) | Apache 2.0 desde 20/01/2026 [V] | A licença permite; a página não fala da saída [NV]. Reserva |
| DiffRhythm 1.2 | Apache 2.0 [V] | Permite; pede conferir originalidade. Reserva |
| Stable Audio Open 1.0 / Small | Stability Community: grátis abaixo de **US$ 1 milhão de receita por ano** [V] | Sim, abaixo do limite. Bom para **efeitos** curtos |
| YuE / YuE2 | pesos **CC BY-NC 4.0** com exceção para criador individual; empresas precisam falar com os autores [V] | **Não** para nós |
| MusicGen | **CC BY-NC 4.0** [V] | **Não** |
| SongBloom | página 404 [NV] | — |

### 8.2 Efeitos sonoros e som a partir do vídeo

| Modelo ou banco | Licença | Usar? |
|---|---|---|
| MMAudio | **CC BY-NC 4.0** [V] | Não |
| ThinkSound / PrismAudio | diz Apache, mas também "uso comercial NÃO permitido" [V] | Não |
| AudioX | CC BY-NC, com marca d'água [V] | Não |
| HunyuanVideo-Foley | Tencent: **exclui UE, Reino Unido e Coreia**; exige rotular conteúdo de IA [V] | **Fora** (mesmo critério do R17) |
| Kling-Foley | sem pesos [V] | Não |
| **Stable Audio Open** | < US$ 1 milhão por ano [V] | Sim |
| **Freesound** | CC0 livre; CC-BY com crédito; **CC-BY-NC proibido** [V] | Sim, filtrando por licença |
| **Pixabay** (música e efeitos) | uso comercial sem crédito; **cópia em massa ou sistemática proibida sem permissão** (termos, item 8) [V] | Sim, mas montar a biblioteca **à mão, uma vez**, não por robô |
| YouTube Audio Library | só descrita para uso dentro do YouTube [V] | Não para TikTok/Shopee |
| Mixkit, Uppbeat | termos não lidos [NV] | — |

💭 **Biblioteca da fábrica:** 200 a 500 efeitos CC0 (Freesound) e de Pixabay, escolhidos à mão, com a origem e a licença de cada arquivo guardadas (mesma regra de prova de origem do R17); música gerada pelo ACE-Step por projeto (dezenas de faixas por centavos).

### 8.3 Por que usar a biblioteca da própria rede

- **TikTok:** conta comercial só pode usar a **Biblioteca de Música Comercial**; a geral "não está disponível para nenhuma marca ou empresa" [V, ads.tiktok.com]. São cerca de 1 milhão de faixas liberadas, grátis, mas **só para uso dentro do TikTok** ("usos comerciais fora do TikTok não são permitidos") [V, termos da biblioteca]. A regra de qualidade do TikTok Shop diz que a música tem de vir da biblioteca interna [V2].
- **Consequência:**
  - **No TikTok Shop:** postar com faixa da Biblioteca Comercial escolhida na hora da postagem (manual ou pelo agendador, se a API permitir [NV]), ou sem música.
  - **Na Shopee, no Kwai e no Reels:** música do ACE-Step ou CC0. A Shopee Brasil proíbe música com direito autoral [V].
  - 💭 A música gerada pelo ACE-Step no TikTok Shop fica em zona cinzenta, porque a regra fala em biblioteca interna. Não confirmado.
- **Por que vale:** a faixa da biblioteca já está liberada (sem derrubada por direitos), é a que o algoritmo reconhece como tendência, e a conta comercial não tem outra opção legal dentro do TikTok.

---

## 9. Tabela final e ordem de construção

### 9.1 Formato × receita × custo × qualidade × risco

Peças comuns (todas já existem ou estão no R15/R17): **IB** imagem-base (edição com referência) · **RC** recorte SAM 3.1 + BiRefNet · **CP** composição em camadas (FFmpeg/OpenCV) · **PR** produto real colado de volta · **VZ** voz (texto→fala ou Seed-VC) · **LG** legenda palavra por palavra (WhisperX) · **MS** música (ACE-Step ou biblioteca da rede) · **MT** montagem · **I2V** imagem→vídeo (Wan 2.2) · **WA** Wan-Animate-2 (modelagem) · **FL** modelo de fala.

| Ordem | Formato (seção 1) | Receita técnica | 🧮 Custo por peça | Qualidade esperada 💭 | Risco principal |
|---|---|---|---|---|---|
| **1** | Texto + música; narração com cenas; "3 motivos" (1, 5, 6) | material real do produto + cenas de banco + VZ + LG + MS + MT | R$ 0,01 a 0,35 | Alta (nada gerado em close) | Voz de IA no TikTok Shop [NV]; licença das cenas de banco (marcas e pessoas) |
| **2** | Roupa dobrada; "achadinhos" (3, 4) | fotos ou vídeo real da peça + fundo gerado (IB) + CP + VZ + LG + MS | R$ 0,05 a 0,40 | Alta | Mãos geradas se trocadas; "quase idêntico" em massa |
| **3** | Carrossel de revista; slideshow (2, seção 7) | IB com ficha + peça; Ken Burns ou parallax | R$ 0,03 a 0,30 | Média-alta | Regra de "só fotos" no vídeo vendável; rosto consistente |
| **4** | Produto na mão sem rosto; desembalagem; demonstração; ASMR (9 a 12) | filmagem real do produto → VACE ou Wan-Animate troca fundo e mãos → PR + CP + VZ + LG | R$ 0,50 a 1,00 por 15 s | Média-alta (**precisa de prova**) | Mão que segura mal; costura do produto colado; regra de beleza e saúde |
| **5** | Manequim com a roupa (15) | IB (peça fiel, 3 vistas) → I2V primeiro e último quadro → (FlashVSR) → MS + texto | R$ 0,15 a 1,60 por 10 s + R$ 0,10 a 1,60 por peça | Média (**precisa de prova**) | Estampa deformada; costas inventadas; régua FASHN a R$ 0,86 |
| **6** | Apresentador falando com produto, do zero (17, 19) | IB (personagem + produto na mão) → FL (InfiniteTalk, StableAvatar ou LongCat) → PR + cortes reais do produto + LG | R$ 0,30 a 2,80 por 20 s | Média (**precisa de prova**) | Cara de IA; mãos; consistência do personagem |
| **7** | Apresentador modelado de TikTok real (17) | WA (R15) + RC + CP + VZ + PR | ≈ R$ 1,07 por 20 s + voz | Média-alta (R15: nota do dono ainda < 8) | Boca em cena com luz dura (R15 seção 11) |
| — | Antes/depois de beleza e saúde; depoimento de "cliente"; bastidor de pedidos inventado (13, 18, 8) | só com material real | — | — | **Regra das lojas**; não fazer com IA |

**Por que esta ordem:** os formatos 1 a 3 não dependem de nenhuma prova nova de qualidade (a montagem já existe) e geram a infraestrutura comum: legenda, voz, música, biblioteca de efeitos, selo de IA, conferência de OCR do produto e camadas guardadas para as variações. O 4 reaproveita o recorte e a composição do R17 e cobre a maioria dos exemplos do dono. O 5 e o 6 precisam de modelo novo (I2V e fala) e de prova. O 7 é a frente principal do projeto e já tem fila própria (ESTADO.md); este relatório não muda a prioridade dela (VISAO-DO-DONO seção 7).

💭 **Observação para o dono:** os formatos 1 a 4 só ficam bons com **material real do produto** (vídeo ou fotos do vendedor ou fornecedor, ou 20 s filmados no celular). Sem isso, a regra "produto idêntico" não se cumpre com segurança.

### 9.2 Provas em placa antes de prometer (uma pergunta por sessão, critério escrito antes)

| Prova | Pergunta | Onde e quanto tempo | 🧮 Custo |
|---|---|---|---|
| **P1 — Manequim** | Com 3 peças (uma com estampa ou texto, uma plus size, um vestido), Qwen-Edit-2511 + Wan 2.2 I2V dão giro de 10 s com a peça fiel (OCR e cor) em até 3 tentativas? | 5090 no Vast, ≈ 1 h | US$ 0,71 + régua FASHN em 480p, 3 vídeos de 10 s (US$ 0,45) = **≈ US$ 1,16** |
| **P2 — Produto colado de volta** | Num vídeo real de mãos com o produto (perfume com rótulo), trocar fundo e mãos (VACE com máscara) e colar o produto de volta deixa costura visível? OCR do rótulo igual ao real? | 5090, ≈ 1 h (VACE 14B em fp8/int8 deve caber em 32 GB 💭 [NV]) + recorte | **≈ US$ 0,71 a 0,90** |
| **P3 — Apresentador do zero** | Num roteiro de 20 s com o produto na mão: InfiniteTalk × StableAvatar (× Kandinsky S2V Lite, se a placa tiver 48 GB) dão boca (SyncNet, média de 5 cópias) e mãos aceitáveis? Comparar com o nosso WA no mesmo roteiro | A6000 ou A40 (48 GB), ≈ 1 h, US$ 0,49 a 0,59/h; ou o endpoint InfiniteTalk do RunPod (US$ 0,25 por vídeo) como atalho | **≈ US$ 0,60 a 0,90** |
| **P4 — Carrossel e música** | 8 fotos de revista com rosto consistente e peça fiel; 10 faixas do ACE-Step | Na mesma sessão da P1 (mesma imagem e peças), ≈ 10 min a mais | **≈ US$ 0,15** |
| — Formatos 1 a 3 | Nenhuma prova paga: montagem em CPU local | — | US$ 0 (só a voz, se for ElevenLabs) |

**Total das provas: ≈ US$ 2,6 a 3,1** (≈ R$ 15 a 18). Teto sugerido: US$ 3,50. Cada prova com critério escrito antes, como no R15.

---

## 10. O que não consegui confirmar

- **Regras:** se a proibição de voz de IA do TikTok Shop vale para vídeo gravado ou só para live (as fontes discordam; o artigo do ppc.land diz "vídeos vendáveis" no título, mas o texto detalhado trata só de live); o texto oficial da página de IA do TikTok Shop EUA (precisa de JavaScript) e a regra de beleza e saúde de 19/10/2026 (só fontes secundárias); a versão brasileira das regras de IA da Shopee e se os pontos de Singapura valem no Brasil; regras do Kwai; se a música do ACE-Step é aceita em vídeo vendável do TikTok; se a API de postagem do TikTok permite escolher música da Biblioteca Comercial.
- **Desempenho:** nenhum dado público de vendas por formato; nenhum estudo sobre alcance de vídeos com selo de IA (só a frase do TikTok de que o selo sozinho não restringe [V2]).
- **Velocidade medida numa 5090:** Qwen-Image-Edit-2511, Wan 2.2 I2V no ComfyUI com configuração conhecida, VACE 14B, InfiniteTalk, LongCat 1.6, Kandinsky S2V. Todas as contas desta seção usam tempo de outra placa ou de terceiros.
- **Licenças:** Oxygen-TryOn, Eevee, CatV2TON, Any2AnyTryon, SkyReels-V3 (texto completo), Kandinsky 6 (página primária), FantasyTalking2, Hallo4, Talker-T2AV, Mixkit, Uppbeat; se o "SAM License" nomeia uso comercial (o R17 leu que não proíbe).
- **Qualidade:** nenhuma medida pública de fidelidade de estampa, plus size ou costas no giro de 360°; nenhuma medida de quanto uma LoRA de produto segura texto.
- **Preços:** Veo 3.x oficial; Arcads; crédito por minuto de HeyGen, Topview, Higgsfield e Captions; Botika e Pic Copilot oficiais.
- **A cota de buscas acabou**; uma nova rodada de pesquisa pode fechar os itens de regra (os mais importantes para o negócio).

---

## Fontes (acesso em 11/12/2026)

**Projeto:** docs/VISAO-DO-DONO.md · R5 · R15 (seções 1, 8.2, 8.3, 9.1, 9.2, 10, 11) · R16a · R17 (seções 5 e 6) · R18 (seção 1).

**Formatos e regras:**
- ads.tiktok.com/business/en-US/blog/tiktok-short-video-best-practice
- ppc.land/tiktok-shops-shoppable-video-content-guide-tells-creators-what-actually-works/
- ppc.land/tiktok-shops-quality-rules-ban-ai-voices-and-still-images-from-lives/ (regra de 23/05/2026)
- shopee.com.br/blog/shopee-video-o-que-e-como-usar/
- newsroom.tiktok.com/tiktok-shop-cresce-102-vezes-em-seu-primeiro-ano-no-brasil
- forbes.com.br/forbes-mkt/2025/10/shopee-quer-tornar-afiliados-milionarios-com-videos-online/
- tiktok.com/community-guidelines/en/integrity-authenticity
- newsroom.tiktok.com/more-ways-to-spot-shape-and-understand-ai-content
- ads.tiktok.com/help/article/tiktok-ads-policy-misleading-and-false-content
- seller-uk.tiktok.com/university/essay?knowledge_id=5234615598237462
- seller-us.tiktok.com/university/essay?knowledge_id=491489038501663 (via resumos)
- cedcommerce.com/blog/tiktok-shop-updates-ai-labeling-guidance-for-cross-border-sellers/
- socialmediatoday.com/news/tiktok-bans-ai-generated-voices-in-shopping-livestreams/822977/
- shopifreaks.com/?p=19132
- affiversemedia.com/tiktok-shop-ai-generated-videos-affiliate-trust/
- help.shopee.sg/portal/10/article/201777
- empreender.com.br/quanto-cobrar-por-video-ugc/
- ttcalculator.net/data/engagement/completion-rate-by-video-length/
- printify.com/blog/tiktok-metrics/

**Provador:**
- huggingface.co/zhengchong/CatVTON
- github.com/yisol/IDM-VTON
- huggingface.co/franciszzj/Leffa
- github.com/BoyuanJiang/FitDiT
- huggingface.co/levihsu/OOTDiffusion
- github.com/Kunbyte-AI/OmniTry
- huggingface.co/sean96t/Flux-Kontext-TryOn
- help.bfl.ai/articles/9272590838-self-serve-dev-license-overview-pricing
- huggingface.co/Qwen/Qwen-Image-Edit-2511
- huggingface.co/lightx2v/Qwen-Image-Edit-2511-Lightning
- huggingface.co/ANXS1/Qwen-Image-Edit-2511-NVFP4
- huggingface.co/plwang/DSR-Tryon
- raw.githubusercontent.com/QwenLM/Qwen-Image-2.1/main/README.md
- huggingface.co/black-forest-labs/FLUX.2-klein-4B
- blog.comfy.org/p/flux2-klein-4b-fast-local-image-editing
- huggingface.co/papers/2607.21694
- huggingface.co/Wan-AI/Wan2.1-VACE-14B
- github.com/AMAP-ML/Eevee
- huggingface.co/Wan-AI/Wan2.2-Animate-14B
- huggingface.co/Wan-AI/Wan2.2-I2V-A14B
- huggingface.co/LuckyLiGY/MagicTryOn
- arxiv.org/html/2604.04934v2
- arxiv.org/abs/2604.27958
- dev.to/thurmon_demich/best-gpu-for-wan-22-in-2026-5-picks-ranked-14b-ready-120l
- help.fashn.ai/plans-and-pricing/api-pricing
- fashn.ai/pricing
- kling.ai/document-api/pricing/solutions/ecommerce.md
- getmaxim.ai (Vertex virtual-try-on e Veo 3.1 Fast)
- higgsfield.ai/pricing.md
- kive.ai/learn/kive-vs-botika-vs-lalaland
- piccopilot.com/learn/pcoins-credits-guide
- huggingface.co/InstantX/InstantID/discussions/2

**Produto:**
- arxiv.org/abs/2611.00079
- arxiv.org/abs/2610.13412
- arxiv.org/html/2505.20292v4
- arxiv.org/html/2601.17323v1
- github.com/Phantom-video/Phantom
- github.com/MAGREF-Video/MAGREF
- github.com/SkyworkAI/SkyReels-A2
- huggingface.co/Skywork/SkyReels-V3-R2V-14B
- huggingface.co/tencent/HunyuanCustom
- huggingface.co/Lightricks/LTX-2.3-22b-IC-LoRA-Ingredients
- huggingface.co/ByteDance/Bernini-R
- huggingface.co/decart-ai/Lucy-Edit-Dev
- huggingface.co/QingyanBai/Ditto_models
- huggingface.co/papers/2509.17627
- arxiv.org/html/2605.23891
- github.com/facebookresearch/sam3

**Fala:**
- huggingface.co/meituan-longcat/LongCat-Video-Avatar-1.6
- comfyui-wiki.com/en/news/2026-11-13-longcat-avatar-1-6
- github.com/kandinskylab/kandinsky-s2v
- arxiv.org/html/2610.19290v1
- github.com/MeiGen-AI/InfiniteTalk
- github.com/MeiGen-AI/MultiTalk
- github.com/Phantom-video/HuMo
- github.com/Omni-Avatar/OmniAvatar
- huggingface.co/Wan-AI/Wan2.2-S2V-14B
- github.com/Fantasy-AMAP/fantasy-talking
- github.com/antgroup/echomimic_v3
- github.com/Francis-Rings/StableAvatar
- huggingface.co/tencent/HunyuanVideo-Avatar
- github.com/jixiaozhong/Sonic
- docs.runpod.io/public-endpoints/models/infinitetalk
- creatify.ai/pricing
- makeugc.ai/pricing
- synthesia.io/pricing
- heygen.com/pricing
- topview.ai/pricing
- captions.ai/pricing
- aistudio.google.com/docs/pricing

**Montagem e imagem:**
- github.com/harry0703/MoneyPrinterTurbo
- github.com/RayVentura/ShortGPT
- github.com/gyoridavid/short-video-maker
- remotion.dev/docs/license/pricing
- github.com/redotvideo/revideo
- github.com/mifi/editly
- github.com/Zulko/moviepy
- github.com/m-bain/whisperX
- docs.comfy.org/tutorials/flux/flux-2-klein
- bfl.ai/blog/flux-3-image-klein
- huggingface.co/Tongyi-MAI/Z-Image-Turbo
- huggingface.co/Qwen/Qwen-Image-2512
- huggingface.co/HiDream-ai/HiDream-I1-Full
- github.com/DepthAnything/Depth-Anything-V2
- github.com/ByteDance-Seed/Depth-Anything-3
- github.com/BrokenSource/DepthFlow

**Áudio:**
- github.com/ace-step/ACE-Step-1.5
- huggingface.co/ACE-Step/Ace-Step1.5
- github.com/HeartMuLa/heartlib
- github.com/multimodal-art-projection/YuE
- github.com/ASLP-lab/DiffRhythm
- huggingface.co/stabilityai/stable-audio-open-1.0
- stability.ai/license
- huggingface.co/facebook/musicgen-large
- huggingface.co/hkchengrex/MMAudio
- github.com/Tencent-Hunyuan/HunyuanVideo-Foley (LICENSE)
- github.com/FunAudioLLM/ThinkSound
- github.com/ZeyueT/AudioX
- github.com/klingfoley/Kling-Foley
- pixabay.com/service/terms/
- freesound.org/help/faq/
- support.google.com/youtube/answer/3376882
- ads.tiktok.com/help/article/commercial-music-library
- tiktok.com/legal/page/global/commercial-music-library-user-terms/en
- ads.tiktok.com/business/en-US/blog/audio-library-royalty-free-music
