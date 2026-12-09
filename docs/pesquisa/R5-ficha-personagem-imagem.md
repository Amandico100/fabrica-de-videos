# R5 — Ficha do personagem (character sheet): modelos de imagem, edição com identidade, LoRA e boas práticas

**Data da pesquisa:** 2026-12-09
**Método:** todas as afirmações abaixo foram checadas na web nesta data (model cards do Hugging Face, repositórios GitHub, páginas oficiais de preço/docs, benchmarks públicos). O que veio só de fonte secundária, de blog de fornecedor ou do conhecimento prévio do analista está marcado como **NÃO VERIFICADO**. Nenhum dado pessoal ou do projeto foi enviado em requisições.

**Legenda:** `[V]` = verificado em fonte primária nesta sessão · `[S]` = só fonte secundária (blog, revendedor, agregador) · `[NV]` = NÃO VERIFICADO.

---

## 0. Resumo executivo

1. **As hipóteses do levantamento anterior existem, mas o cenário mudou.** FLUX.2 klein 4B, Qwen-Image-Edit-2511, FLUX 3 Image Klein e MiniMax H3-Image existem e têm pesos abertos `[V]`. Do lado fechado, a geração atual é **Nano Banana 3** (`gemini-nano-banana-3`), **GPT Image 2.6** (Sunburst/Flare), **Seedream 5.5**, **FLUX 3.1 Image** (lançado em 03/12/2026) e outros `[V]`.
2. **Nenhum modelo de pesos abertos está no top 25** do ranking de texto-para-imagem da Artificial Analysis; em edição, só o H3-Image entra (19º) `[V]`. Para um ativo criado uma única vez, a API paga se justifica na etapa de **edição com identidade**.
3. **Escolha prática para a ficha:** Nano Banana 3 pela Gemini API (o dono já tem chave): US$ 0,0504 por imagem 2K, US$ 0,113 em 4K, metade disso em batch `[V]`. Uma ficha de 40 imagens em 2K custa cerca de US$ 2 (US$ 1 em batch), antes das repetições.
4. **A Gemini API não tem camada gratuita para nenhum modelo de imagem** — a coluna "Free tier" diz "Not available" em todos `[V]`. O caminho de custo zero são os Spaces do Hugging Face (ZeroGPU: 5 minutos de GPU por dia em conta gratuita) `[V]`.
5. **"Menos cara de IA": não existe benchmark independente.** Os rankings medem preferência geral, não naturalidade de pele. A evidência de praticantes é anedótica e aponta para Z-Image (Apache 2.0) do lado aberto. A recomendação é um teste cego próprio (seção 1.4).
6. **LoRA de personagem: não treinar no dia 1.** O README oficial do Wan2.2 desaconselha usar LoRAs treinadas em Wan 2.2 junto com o Wan-Animate `[V]`. LoRA continua útil como seguro (independência de API) e para fluxos I2V/T2V; custo medido de 1,3 a 2,2 horas em uma RTX 5090 para Wan 2.2 `[S]`.
7. **Wan-Animate:** editar o primeiro quadro do vídeo-fonte para colocar o nosso personagem e usar esse quadro como referência é o fluxo documentado (template oficial da Comfy e o próprio pré-processamento oficial fazem edição de imagem) `[V]`. Existe um **Wan2.2-Animate-2-14B** (julho/2026, Apache 2.0) `[V]`.
8. **Rótulo de produto:** o melhor modelo de edição passa em só 29% das checagens de fidelidade de produto (benchmark Photoroom, 850 produtos) `[S]`. Rótulo e logo devem ser **compostos com pixels reais**, não gerados.

---

## 1. Geração: pessoa original ultra-fotorrealista

### 1.1 Verificação das hipóteses

| Hipótese | Existe? | O que foi verificado | Fonte |
|---|---|---|---|
| FLUX.2 klein 4B | Sim `[V]` | Apache 2.0, uso comercial; ~13 GB de VRAM; variantes FP8/NVFP4. O klein **9B** é licença não comercial (FLUX NCL) | https://huggingface.co/black-forest-labs/FLUX.2-klein-4B · https://bfl.ai/blog/flux2-klein-towards-interactive-visual-intelligence |
| Qwen-Image-Edit-2511 | Sim `[V]` | Apache 2.0; 20B parâmetros; "character consistency has been significantly improved" | https://huggingface.co/Qwen/Qwen-Image-Edit-2511 |
| "FLUX 3 Image Klein" | Sim `[V]` | Lançado em 15/10/2026; 5,6B; FLUX Kommunity License v1.0 (saída comercial liberada abaixo de US$ 5M de receita anual) | https://bfl.ai/blog/flux-3-image-klein · https://huggingface.co/black-forest-labs/flux-3-image-klein |
| MiniMax H3-Image | Sim `[V]` | Lançado em 10–11/11/2026; DiT de 33,1B; licença comunitária própria com restrições (ver 1.3) | https://minimax.io/blog/minimax-h3-image · https://huggingface.co/MiniMaxAI/MiniMax-H3-Image |
| Nano Banana (Gemini) | Sim `[V]` | Família atual: Nano Banana 3, 2.1, 2, 2 Lite, Pro; o 2.5 Flash Image está obsoleto e será desligado em 15/03/2027 | https://aistudio.google.com/docs/pricing · https://aistudio.google.com/docs/image-generation |
| GPT Image | Sim `[V]` | Modelos listados: gpt-image-2, 2.5 (sunburst/flare), 2.6 (sunburst/flare) | https://developers.openai.com/api/docs/pricing |
| Seedream | Sim `[V]` parcial | Seedream 5.0 Pro e 5.5 aparecem nos rankings da Artificial Analysis; preços oficiais não puderam ser lidos na página da BytePlus | https://artificialanalysis.ai/image/leaderboard/editing |
| Higgsfield Soul ID | Sim `[V]` | Treino com 20–80 fotos; exige plano pago; personagem **não pode ser exportado** | https://higgsfield.ai/creator-hub/help-center/ai-models/how-do-i-create-and-use-a-soul-id-character |

### 1.2 Ranking público (Artificial Analysis, lido em 09/12/2026) `[V]`

Texto-para-imagem (Elo): GPT Image 2.6 Sunburst (max) 1266 · GPT Image 2.6 Flare (max) 1227 · GPT Image 2.5 Sunburst 1227 · **Nano Banana 3 1212** · MAI-Image-2.7 (Microsoft) 1206 · FLUX 3.1 Image Fast 1186 / Quality 1183 · Kling Image 4.0 1178 · Nano Banana 2.1 1171 · Seedream 5.5 1133 · FLUX 3 Image 1116 · Nano Banana Pro 1116.

Melhores de pesos abertos no mesmo ranking: Ming-Image-0.2-Design 1094 (26º) · **H3-Image 1066** (29º) · Qwen-Image-2.1 1046 · **FLUX 3 Image Klein 1038** · Fibo 2.0 1035 · FLUX.2 [dev] 1000.

Fonte: https://artificialanalysis.ai/image/leaderboard/text-to-image

**Limite desse dado:** o Elo mede preferência humana geral em comparações cegas, não "ausência de cara de IA". Modelos que ganham em estética polida podem perder em naturalidade.

### 1.3 Modelos de pesos abertos — licença, tamanho, VRAM, velocidade

| Modelo | Licença / uso comercial | Tamanho | VRAM | Velocidade | Fonte |
|---|---|---|---|---|---|
| **Z-Image** (base) e **Z-Image-Turbo** | Apache 2.0 `[V]` | 6B `[V]` | ~16 GB `[S]` | Turbo: 8 passos; base: 28–50 passos, CFG 3–5 `[V]` | https://huggingface.co/Tongyi-MAI/Z-Image |
| **FLUX 3 Image Klein** (destilado e base) | FLUX Kommunity License v1.0: saída comercial para quem fatura menos de US$ 5M/ano; "is not blanket permission for commercial fine-tuning or distribution"; repositório com gate `[V]` | 5,6B `[V]` | Gerador: 11,2 GB (BF16) / 5,6 GB (FP8); INT8 roda em 8 GB. Pico do pipeline completo em B200: 31 GB (BF16), 26 GB (FP8) `[V]` | ~4 s por imagem de 1 MP em RTX 5090 (destilado, INT8, 16 passos) `[V]` | https://bfl.ai/blog/flux-3-image-klein · https://huggingface.co/black-forest-labs/flux-3-image-klein |
| **FLUX.2 klein 4B** | Apache 2.0 `[V]` | 4B | ~13 GB `[V]` | destilado, poucos passos | https://huggingface.co/black-forest-labs/FLUX.2-klein-4B |
| FLUX.2 klein 9B / FLUX.2 dev | Não comercial `[V]` | 9B / 32B | dev: ~64 GB FP16 ou 18–20 GB em 4 bits `[S]` | — | https://bfl.ai/blog/flux2-klein-towards-interactive-visual-intelligence |
| **MiniMax H3-Image** | Licença comunitária MiniMax: comercial permitido, mas (a) território exclui UE, Reino Unido, Coreia do Sul e EUA; (b) autorização escrita obrigatória acima de US$ 1M de receita anual ou para serviço hospedado a terceiros; (c) produto comercial deve exibir "MiniMax-H3-Image" na interface; (d) proibido usar saídas para melhorar outros modelos de IA `[V]` | DiT 33,1B; pesos ~68,6 GB + codificador de texto de 66,7 GB `[V]` | Não declarada; pelo tamanho, exige GPU de classe 80–96 GB ou quantização `[NV]` | 6 passos, sem CFG; 4K em "menos de 10 s" (afirmação do fornecedor) `[V]` | https://huggingface.co/MiniMaxAI/MiniMax-H3-Image · https://huggingface.co/MiniMaxAI/MiniMax-H3-Image/blob/main/LICENSE |
| **Krea 2** (Raw e Turbo) | Licença comunitária própria; limite para uso comercial gratuito divergente entre fontes (50 assentos segundo VentureBeat; US$ 1M segundo um guia) `[NV]` | 12B `[S]` | Não declarada; "12 GB ou mais" `[S]` | Turbo: 8 passos, 1K–2K `[V]` | https://github.com/krea-ai/krea-2 · https://huggingface.co/krea/Krea-2-Raw |
| Qwen-Image-2.1 | **Qwen Research License** (pesquisa; comercial exige licença paga) `[V]` no card, detalhe comercial `[S]` | 7B `[V]` | Não declarada | 40 passos `[V]` | https://huggingface.co/Qwen/Qwen-Image-2.1 |
| Qwen-Image-2512 | Apache 2.0 `[S]` | 20B `[NV]` | "precisa de 48 GB" segundo um teste `[S]` | — | https://huggingface.co/spaces/Qwen/Qwen-Image-2512 |

Alerta de licença para o nosso caso: a cláusula do H3-Image que proíbe usar saídas para "melhorar qualquer outro modelo de IA" conflita com treinar uma LoRA de personagem a partir de imagens geradas por ele. Não foi verificado se a FLUX Kommunity License ou os termos da Gemini API têm cláusula equivalente `[NV]` — ler antes de usar as imagens como dataset de treino.

### 1.4 O que praticantes dizem sobre "cara de IA"

A evidência é fraca e em boa parte anedótica; não foi encontrado teste controlado de pele/assimetria/aparência de celular em dezembro de 2026.

- **Z-Image / Z-Image-Turbo** é o modelo aberto mais citado para realismo: a Decrypt o chamou de o mais fotorrealista para hardware doméstico (texto de dez/2025) `[S]`; relatos da comunidade dizem que o Turbo "is fine" em pele enquanto outras destilações deixam pele plástica, e que o Z-Image base é "the best model for realism" entre Klein 9B base, Chroma e SDXL (opinião de um usuário) `[S]`. Fontes: https://decrypt.co/350572 · https://t.me/s/rStableDiffusion/60104
- O mesmo Z-Image-Turbo, com prompt curto, gera "plastic, model-looking people"; o conserto relatado é prompt mais longo descrevendo aparência comum e cotidiana `[S]`. Fonte: https://t.me/s/rStableDiffusion/57891
- **FLUX 3 Image Klein:** um teste prático (MindStudio, 26/10/2026) diz que os ganhos são em texto, multi-referência e preservação de identidade, não em fotorrealismo; algumas cenas ficaram "plasticky and over-rendered" e mãos foram pouco confiáveis `[S]`. Fonte: https://www.mindstudio.ai/blog/flux-3-klein-image-tests/
- **Krea 2:** um comentário isolado diz que superou o Z-Image em pele, tecido e cabelo; o próprio Krea se posiciona como modelo de estética/estilo, não de realismo `[S]`. Fontes: https://huggingface.co/nphSi/Z-Image-Lora/discussions/51 · https://github.com/krea-ai/krea-2
- **Modelos fechados:** em teste de fornecedor, o GPT Image 2.6 mostrou "more visible facial retouching"; o Seedream foi descrito como o de imagens "most finished-looking" — acabamento que pode esconder desvio de identidade `[S]`. Fontes: https://www.media.io/comparison/seedream-5-5-vs-gpt-image-2-6.html · https://getimg.ai/blog/most-consistent-ai-image-model-test

**Recomendação:** fazer um teste cego próprio para o rosto-mestre. Gerar 20–30 candidatos em cada uma de três fontes (Z-Image-Turbo gratuito, FLUX 3 Image Klein gratuito, Nano Banana 3 pago), com o mesmo prompt de "foto de celular" (luz de janela, leve ruído, foco imperfeito, pele com poros e pequenas assimetrias, sem maquiagem de estúdio), e pedir a 3–5 pessoas que apontem quais parecem IA. Escolher o rosto, não o modelo.

### 1.5 Upscale e passe de detalhe de pele

| Ferramenta | Papel | Licença | Observações | Fonte |
|---|---|---|---|---|
| **SeedVR2** (3B e 7B; FP16/FP8/INT8) | Upscale fiel (não reinventa o sujeito) | Apache 2.0 segundo os model cards `[V]` parcial (um espelho do código menciona permissão da ByteDance — conferir o arquivo LICENSE oficial) | Suporte nativo documentado no ComfyUI. Em close de rosto pode deixar pele "plasticky or scaly"; sugerem passe de rosto separado. Dica da Comfy: reduzir a imagem para 0,35 MP e então ampliar `[S]` | https://docs.comfy.org/tutorials/utility/seedvr2 · https://huggingface.co/ByteDance-Seed/SeedVR2-7B · https://blog.comfy.org/p/upscaling-in-comfyui |
| **SUPIR** | Restauração de fonte degradada (reinventa mais) | `[NV]` — licença não confirmada nesta sessão | Indicado para imagens com compressão ou desfoque, não para preservar identidade `[S]` | https://comfy.icu/node/SeedVR2 |
| LoRAs de realismo/pele (ex.: ProSkin no Civitai; Spaces de realismo para Z-Image-Turbo) | Passe de textura | varia | Sem teste independente encontrado `[NV]` | https://civitai.com/models/2848683 · https://huggingface.co/spaces/linoyts/Z-Image-Turbo-Realism |

Regra para a ficha: qualquer upscale deve ser seguido de checagem de identidade contra o rosto-mestre (similaridade de embedding facial + inspeção visual), porque o upscaler pode alterar traços.

---

## 2. Edição com preservação de identidade

### 2.1 Evidência comparativa

**Artificial Analysis — edição de imagem (Elo, lido em 09/12/2026)** `[V]`: MAI-Image-2.7 1217 · GPT Image 2.6 Sunburst 1211 · GPT Image 2.6 Flare 1207 · GPT Image 2.5 Sunburst 1205 · **Nano Banana 3 1189** · Kling Image 4.0 1183 · FLUX 3.1 Image Quality 1170 / Fast 1161 · Seedream 5.5 1157 · Nano Banana 2.1 1151 · Seedream 5.0 Pro 1136.
Abertos: **H3-Image 1131** (19º) · Fibo 2.0 1089 · Qwen-Image-2.1 1082 · **FLUX 3 Image Klein 1066** · HunyuanImage 3.0 Instruct 1062 · FLUX.2 klein 9B 1011 · FLUX.2 dev 1000 · **Qwen Image Edit 2511 992**.
Fonte: https://artificialanalysis.ai/image/leaderboard/editing

**Teste getimg.ai (20/10/2026)** — uma imagem de referência, quatro composições, uma execução cada; nota de identidade facial (máx. 30) `[S]`: Nano Banana 2.1 **29** · Seedream 5.0 Pro 28 · FLUX 3 28 · GPT Image 2.5 Flare 25. Observação útil: o rosto deriva mais em plano aberto, quando fica pequeno no quadro; no GPT Image "the same type of person, not always the exact same person". Fonte: https://getimg.ai/blog/most-consistent-ai-image-model-test

**Benchmark img.ly** — consistência a partir de descrição em texto (sem imagem de referência), 26 modelos, 9 execuções `[S]`: Seedream 5.0 Pro 4,86/5 · GPT Image 2.5 Sunburst 4,72 · Nano Banana 2.1 3,89 · FLUX 3 Image Klein 3,75. Conclusão dos autores: todo modelo deriva; tratar o personagem como ativo reutilizável. Fonte: https://img.ly/ai-benchmarks/findings/consistency/

**Abertos entre si** `[S]`: "Qwen Edit has better character consistency, but it loses skin details; Flux Klein can sometimes affect character consistency, but it preserves details better" (criador no Civitai). No Qwen-Image-Edit-2511, closes seguram a identidade melhor que planos distantes e fluxos "lightning" são menos fiéis (RunComfy). Fontes: https://civitai.com/models/2677884 · https://www.runcomfy.com/trainer/ai-toolkit/qwen-image-edit-2511-likeness-custom-lora

### 2.2 Limites de referência por modelo

| Modelo | Imagens de referência | Fonte |
|---|---|---|
| Nano Banana 3 / 2.1 / 2 | Até 14 no total; "Up to 4 images of characters to maintain character consistency"; até 10 objetos em alta fidelidade `[V]` | https://aistudio.google.com/docs/image-generation |
| Nano Banana Pro | Até 14 no total; até 5 personagens; até 6 objetos `[V]` | idem |
| FLUX 3 Image / Klein | Até 10; "reference images anchor content, they do not lock structure" `[V]` | https://huggingface.co/black-forest-labs/flux-3-image-klein |
| H3-Image | Até 16 `[V]` | https://huggingface.co/MiniMaxAI/MiniMax-H3-Image |
| Qwen-Image-2.1 | Até 10; "preserve identity for people and products" `[V]` | https://huggingface.co/Qwen/Qwen-Image-2.1 |
| Qwen-Image-Edit-2511 | Exemplos oficiais com 2 imagens; 40 passos, true_cfg 4,0 `[V]` | https://huggingface.co/Qwen/Qwen-Image-Edit-2511 |

Todas as imagens do Gemini levam marca-d'água SynthID `[V]`.

### 2.3 Preços por imagem das APIs fechadas

**Gemini API (página oficial, lida em 09/12/2026)** `[V]` — https://aistudio.google.com/docs/pricing

| Modelo | ID | 1K | 2K | 4K | Batch | Camada gratuita |
|---|---|---|---|---|---|---|
| **Nano Banana 3** | `gemini-nano-banana-3` | US$ 0,0336 | US$ 0,0504 | US$ 0,113 (8K: US$ 0,3402) | metade | "Not available" |
| Nano Banana 2.1 | `gemini-nano-banana-2.1` | US$ 0,0336 | US$ 0,0504 | US$ 0,113 | metade | "Not available" |
| Nano Banana 2 | `gemini-3.1-flash-image` | US$ 0,067 | US$ 0,101 | US$ 0,151 | não listado | "Not available" |
| Nano Banana 2 Lite | `gemini-3.1-flash-lite-image` | US$ 0,0336 | — | — | US$ 0,0168 | "Not available" |
| Nano Banana Pro | `gemini-3-pro-image` | US$ 0,134 | US$ 0,134 | US$ 0,24 | não listado | "Not available" |

A documentação diz "Use Nano Banana 3 for new projects" `[V]`.

**Outras APIs**

| Modelo | Preço | Status | Fonte |
|---|---|---|---|
| GPT Image 2 / 2.5 / 2.6 | Por token: US$ 30 por 1M de tokens de imagem de saída, US$ 8 por 1M de entrada de imagem, US$ 5 por 1M de texto; batch pela metade `[V]`. Por imagem (gpt-image-2, 1024×1024): ~US$ 0,006 / 0,053 / 0,211 em baixa/média/alta `[S]` | Imagens de referência cobram tokens de entrada | https://developers.openai.com/api/docs/pricing |
| FLUX 3.1 Image | Fast: US$ 0,015 (1K), 0,04 (2K), 0,11 (4K). Quality: US$ 0,03 (1K), 0,06 (2K), 0,28 (4K). **50% de desconto até 17/12/2026.** Referências sem custo extra `[V]` | Lançado em 03/12/2026 `[S]` | https://bfl.ai/pricing |
| FLUX 3 Image | US$ 0,048 (1K), 0,10 (2K), 0,607 (4K) `[V]` | | https://bfl.ai/pricing |
| FLUX 3 Image Klein (API) | US$ 0,009 (1K), 0,014 (2K), 0,036 (4K) `[V]` | | https://bfl.ai/pricing |
| Seedream 5.0 Pro | US$ 0,045 por imagem até ~2,36 MP, US$ 0,09 acima; primeira referência grátis, US$ 0,003 por referência extra `[S]` | Página oficial não pôde ser lida | https://ai.byteplus.com/product/Seedream |
| Seedream 5.5 | US$ 0,020 (1K/1,5K), US$ 0,035 (2K) segundo revendedor `[NV]` | | https://docs.apiyi.com/en/api-capabilities/seedream-image/seedream-5-5-pricing |
| MiniMax H3-Image (API) | ~US$ 0,022 (1K), ~US$ 0,023 (2K) em exemplos da página oficial `[S]` | Cobrança por token | https://platform.minimax.io/docs/guides/pricing-paygo |

### 2.4 Recomendação para edição com identidade

1. **Nano Banana 3 (Gemini API)** para montar a ficha: até 4 imagens do personagem como âncora, 2K ou 4K, chave já disponível, preço baixo.
2. **Segunda opinião fechada** para os planos em que o NB3 derivar: Seedream 5.x ou FLUX 3.1 Image Quality (em promoção até 17/12).
3. **Aberto, para volume** (edição do primeiro quadro em centenas de vídeos): FLUX 3 Image Klein auto-hospedado (até 10 referências, ~4 s na 5090, licença válida abaixo de US$ 5M) ou Qwen-Image-Edit-2511 (Apache 2.0, sem teto de receita). H3-Image tem a melhor nota entre os abertos, mas é pesado e a licença tem amarras.

---

## 3. O que uma ficha profissional contém

### 3.1 Requisitos encontrados em guias de fornecedores e praticantes

| Fonte | Requisito | URL |
|---|---|---|
| Higgsfield Soul ID `[V]` | 20 a 80 fotos de uma só pessoa; variar ângulos de cabeça e expressões; rosto bem iluminado, sem sombras duras; ao menos uma foto de corpo inteiro; sem óculos escuros, chapéu ou rosto cortado; não usar só closes; treino em poucos minutos; plano pago; não exportável | https://higgsfield.ai/creator-hub/help-center/ai-models/how-do-i-create-and-use-a-soul-id-character |
| Kling Element Library `[S]` | Cada elemento: mínimo 2, máximo 4 imagens (1 principal + até 3 suplementares); mais imagens melhoram a consistência multi-vista | https://kling.ai/quickstart/klingai-element-library-3-user-guide |
| Veo 3.1 "Ingredients to Video" `[S]` | Até 3 imagens de referência de personagem, objeto ou cena; suporte a 9:16 | https://developers.googleblog.com/en/introducing-veo-3-1-and-new-creative-capabilities-in-the-gemini-api/ |
| Gemini (imagem) `[V]` | Até 4 imagens de personagem para consistência (NB3); 14 referências no total | https://aistudio.google.com/docs/image-generation |
| Wan 2.2 Animate (Scenario) `[S]` | Enquadramento da imagem parecido com o primeiro quadro do vídeo; proporções corporais parecidas com as da pessoa substituída; funciona melhor com imagens realistas | https://help.scenario.com/articles/7564346085-wan-2-2-animate-models-the-essentials |
| Guia de dataset para LoRA (RunComfy, Z-Image) `[S]` | 15–30 imagens distintas; plano ilustrativo de 24: ~10 closes (frente, 3/4, perfil, mais de uma expressão), ~8 meio corpo (roupa, postura, mãos), ~6 corpo inteiro; remover quase-duplicatas | https://www.runcomfy.com/trainer/ai-toolkit/z-image-character-lora-dataset-guide |
| Guias de turnaround `[S]` | Travar primeiro o rosto frontal e derivar os outros ângulos dele; frente, 3/4, perfil e costas com iluminação consistente | https://invideo.io/faq/how-do-you-create-a-character-reference-sheet-using-nano/ · https://help.scenario.com/en/articles/generate-character-turnarounds/ |

### 3.2 Especificação proposta da ficha (checklist)

**A. Rosto-mestre (1 imagem, a "fonte da verdade")**
- [ ] Retrato frontal, expressão neutra, olhar para a câmera, cabeça e ombros.
- [ ] Luz difusa e uniforme, sem sombra dura; fundo neutro cinza-claro.
- [ ] Resolução mínima 2K no lado maior; versão 4K arquivada.
- [ ] Sem óculos, chapéu, mão no rosto ou cabelo cobrindo traços.
- [ ] Assimetrias e marcas próprias (pinta, cicatriz leve, sardas) definidas aqui e repetidas em tudo.

**B. Turnaround de rosto (8 imagens)**
- [ ] Frente, 3/4 esquerda, 3/4 direita, perfil esquerdo, perfil direito.
- [ ] Levemente de cima, levemente de baixo, nuca/costas da cabeça.
- [ ] Mesma luz, mesmo fundo, mesma roupa neutra.

**C. Expressões (8–10 imagens, close)**
- [ ] Neutra, sorriso fechado, sorriso aberto com dentes, riso.
- [ ] Falando (boca entreaberta), surpresa, concentração/séria, preocupação, olhos fechados.
- [ ] Dentes definidos e iguais em todas (ponto comum de deriva).

**D. Corpo (6 imagens)**
- [ ] Corpo inteiro em pé: frente, 3/4, perfil, costas — pose reta e relaxada, braços levemente afastados (o guia do Wan-Animate pede "front-facing, stretched pose" para retargeting básico).
- [ ] Meio corpo frontal e meio corpo sentado.
- [ ] Altura e proporções registradas por escrito (altura em cm, tipo físico, ombros, comprimento de cabelo).

**E. Mãos (2–3 imagens)**
- [ ] Mãos em close (dorso e palma), unhas, anéis/relógio se houver.
- [ ] Mão segurando objeto genérico do tamanho do produto.

**F. Figurinos (3–5 conjuntos × 2 imagens cada: meio corpo e corpo inteiro)**
- [ ] Um conjunto "assinatura" (o padrão dos vídeos).
- [ ] Variações: casual, profissional, casa/cozinha, estação fria.
- [ ] Cada conjunto descrito por escrito (peças, cores em hex, tecido).

**G. Cenários próprios (3 cenários × 3 imagens)**
- [ ] Estúdio, cozinha, escritório: placa vazia aberta, plano médio, contraplano.
- [ ] Uma imagem do personagem em cada cenário, no enquadramento típico de vídeo (9:16, meio corpo).
- [ ] Planta/descrição escrita de cada cenário (objetos fixos, cor de parede, fonte de luz, hora do dia).

**H. Produto (por produto)**
- [ ] Fotos **reais** do produto: frente, verso, laterais, 3/4, sobre fundo neutro, em alta resolução.
- [ ] Arquivo vetorial ou PNG do rótulo/logo para composição.
- [ ] Imagem do personagem segurando o produto, com rótulo composto e conferido a 100% de zoom.

**I. Bíblia escrita (um arquivo de texto/JSON versionado)**
- [ ] Nome fictício, idade aparente, origem, profissão declarada (sem título regulamentado que ela não possa ter).
- [ ] Descrição física canônica em um parágrafo fixo, reutilizado como legenda/prompt (o Wan-Animate-2 recomenda legendar a imagem de referência com aparência e fundo, sem ações).
- [ ] Guarda-roupa, paleta, acessórios permitidos e proibidos.
- [ ] Voz e fala: tom, vocabulário, bordões, velocidade, sotaque; ID da voz sintética.
- [ ] O que nunca muda (traços, pinta, cor de olho) e o que pode mudar (roupa, cabelo preso/solto).
- [ ] Registro de proveniência: modelo, versão, prompt, seed, data de cada imagem; resultado da checagem de semelhança com pessoas reais.

**J. Padrões técnicos**
- [ ] PNG sem perdas; 2K mínimo, 4K para rosto-mestre e corpo inteiro; versões 9:16, 1:1 e 16:9 recortadas do mesmo original.
- [ ] Nomes de arquivo padronizados (`personagem_angulo_expressao_figurino_v01.png`).
- [ ] Nota de similaridade facial de cada imagem contra o rosto-mestre; descartar abaixo do limiar definido no teste.
- [ ] Subconjuntos prontos por destino: 4 imagens para o Gemini, 2–4 para Kling Elements, 3 para Veo, 1 por enquadramento para Wan-Animate, 20–30 para LoRA.

Total: cerca de 45–60 imagens por personagem.

---

## 4. LoRA de personagem em dezembro de 2026

### 4.1 O que foi verificado

- **Wan-Animate e LoRA não combinam bem.** O README oficial do Wan2.2 diz, sobre o Wan-Animate: "we do not recommend using LoRA models trained on `Wan2.2`", porque as mudanças de peso "may lead to unexpected behavior" `[V]`. Fonte: https://github.com/Wan-Video/Wan2.2
- **Custo medido em RTX 5090 (Wan 2.2 A14B, ai-toolkit)** `[S]`: checkpoint utilizável em ~1,3 h; execução completa de 2.500 passos em ~2,2 h; treino em 4 bits, um "expert" por vez; dataset de 28 imagens geradas com Z-Image-Turbo a partir de uma referência, sem legendas, só palavra-gatilho. Resultado relatado: identidade mantida em giro de costas e caminhada. Sem comparação com método só-referência. Fonte: https://ai-muninn.com/en/blog/train-character-lora-wan22-rtx5090
- **Z-Image:** 15–30 imagens; 1.200 passos ≈ 50 apresentações por imagem em um conjunto de 24 `[S]`. Tempo de "30–40 minutos em uma 5090" vem de fonte fraca `[NV]`. Fonte: https://www.runcomfy.com/trainer/ai-toolkit/z-image-character-lora-dataset-guide
- **Qwen-Image-Edit-2511 com LoRA de identidade:** rank ~32, resolução 1024, 80–100 repetições por imagem `[S]`. Fonte: https://www.runcomfy.com/trainer/ai-toolkit/qwen-image-edit-2511-likeness-custom-lora
- **Wan 2.2 I2V:** a imagem de referência dá "broad facial familiarity", não consistência; recomenda-se usar LoRA **e** referência juntas, treinando os dois estágios (alto e baixo ruído) `[S]`. Fonte: https://www.runcomfy.com/trainer/ai-toolkit/wan-2-2-i2v-character-consistency-lora
- **Ganho medido:** não foi encontrado benchmark rigoroso. Único número: teste de um desenvolvedor em quadrinhos (600 painéis) com referência congelada passando em 84% contra 78% de uma LoRA de 30 minutos `[NV]`. Fonte: https://dev.to/qcrao/character-consistency-in-ai-comics-3-tricks-that-beat-lora-training-for-me-3ad7
- **Ferramentas:** ai-toolkit (Ostris) cobre FLUX.2 klein, Qwen-Image, Qwen-Image-Edit, Z-Image e Wan 2.2, e tem suporte ao FLUX 3 Image Klein desde o lançamento `[V]` para o FLUX 3 (blog da BFL), `[S]` para os demais. musubi-tuner é citado pela Krea para o Krea 2 `[V]`. diffusion-pipe: suporte atual não verificado `[NV]`. Fontes: https://bfl.ai/blog/flux-3-image-klein · https://github.com/krea-ai/krea-2

### 4.2 Recomendação

| Situação | LoRA? |
|---|---|
| Substituição de personagem com Wan-Animate | Não. Usar referência (primeiro quadro editado). |
| Montar a ficha | Não. Condicionamento por referência em modelo de edição. |
| Geração de imagens em volume sem API (thumbnails, stills, primeiros quadros) | Sim, opcional: uma LoRA de imagem (Z-Image ou FLUX 3 Klein base) depois de a ficha estar congelada. Serve também de seguro contra mudança de preço ou descontinuação da API. |
| Vídeo I2V/T2V com Wan 2.2 e deriva de rosto em giros | Sim, se a deriva aparecer: 1,3–2,2 h de 5090 por personagem. |

Ordem sugerida: ficha por referência → medir deriva nos vídeos reais → treinar LoRA só onde a deriva for observada.

---

## 5. Imagem de referência para modelos da classe Wan-Animate

### 5.1 O que as fontes dizem

- **Guia oficial de pré-processamento (UserGuider.md)** `[V]`: no modo animação, o retargeting de pose é "highly recommended" quando as proporções diferem; o retargeting básico só serve se referência e primeiro quadro estiverem em pose frontal e esticada; nos outros casos recomenda-se `retarget_flag` + `use_flux`, que usa o FLUX.1 Kontext para editar as imagens e alinhar a pose — e o guia sugere "a stronger image editing model". No modo substituição, o retargeting vem desligado e diferenças grandes de proporção causam artefatos. Máscara maior dá mais consistência ao personagem e menos ao fundo. Fonte: https://github.com/Wan-Video/Wan2.2/blob/main/wan/modules/animate/preprocess/UserGuider.md
- **Scenario** `[S]`: no modo Move, "It is recommended that the framing of the image is similar to the first frame of the reference video"; o cenário da imagem vira o cenário do vídeo. No modo Replace, o fundo do vídeo é mantido e as proporções do personagem devem ser parecidas com as da pessoa substituída. Em sequências longas há risco de pequenas mudanças de identidade. Fonte: https://help.scenario.com/articles/7564346085-wan-2-2-animate-models-the-essentials
- **Template oficial da Comfy (Purz)** `[V]`: "Uses Nano Banana 2 to generate a reference image from the first frame, then swaps the full scene" — extrai o primeiro quadro, edita com modelo de imagem mantendo a composição, e usa o resultado como referência do Wan2.2 Animate 14B (6 passos com LoRA lightx2v, LoRA de relight, SAM2 para máscara). Fonte: https://www.comfy.org/workflows/templates_purz_wan22_animate_auto_full_scene
- **Wan2.2-Animate-2-14B** `[V]`: publicado em 14/07/2026, Apache 2.0; consome o vídeo-guia diretamente, "eliminating intermediate motion extractors"; controle de ponto de vista por texto; recomenda legendar a imagem de referência com um LLM (aparência e fundo, sem ações); versão destilada em 10 passos; integração com ComfyUI ainda na lista de pendências do card; VRAM não declarada `[NV]`. Fonte: https://huggingface.co/Wan-AI/Wan2.2-Animate-2-14B
- O Wan 3.0 não aparece com pesos abertos na organização Wan-AI do Hugging Face (lista lida em 09/12/2026) `[V]`. Fonte: https://huggingface.co/Wan-AI

### 5.2 Conclusão

Sim: **editar o primeiro quadro do vídeo-fonte para inserir o nosso personagem é melhor que usar um retrato genérico**, e é o fluxo que os materiais oficiais adotam. Motivo: a referência passa a coincidir com o vídeo em enquadramento, pose, escala e luz, que é exatamente o que os guias pedem.

Ajuste necessário ao template da Comfy: ele descreve o novo personagem só por texto. Para o nosso caso, a edição do primeiro quadro deve receber **o primeiro quadro + 2 a 4 imagens da ficha** (rosto-mestre, 3/4, corpo inteiro com o figurino), com instrução para manter pose, enquadramento e luz e trocar a pessoa. Depois, conferir a similaridade facial do quadro editado contra o rosto-mestre antes de rodar o vídeo.

Regras práticas:
- Enquadramento igual ao do vídeo: close para close, corpo inteiro para corpo inteiro.
- Modo Replace: fundo da referência é irrelevante; proporções corporais parecidas com as do ator-guia.
- Modo Move: a referência já deve estar no cenário-preset, porque o fundo dela vira o fundo do vídeo.
- Rosto grande no quadro segura identidade melhor; em plano aberto, esperar deriva e revisar.
- Não aplicar LoRA de Wan 2.2 no Wan-Animate.

---

## 6. Cenários-preset e produto na mão

**Cenários.** O benchmark do img.ly recomenda tratar o personagem como ativo reutilizável posicionado sobre cenas, gerando só os fundos `[S]`. Na prática: (1) gerar uma vez as "placas" de cada cenário (aberto, médio, contraplano) e congelá-las na ficha; (2) compor personagem + placa no modelo de edição (o Nano Banana 3 aceita até 4 imagens de personagem e até 10 de objeto na mesma chamada `[V]`); (3) no Wan-Animate modo Move, usar essa composição como referência; no modo Replace, gravar ou gerar o vídeo-guia já no cenário, porque o fundo do vídeo é preservado. Fontes: https://img.ly/ai-benchmarks/findings/consistency/ · https://aistudio.google.com/docs/image-generation

**Produto.** Benchmark Photoroom (06/07/2026, 850 produtos, 10 anotadores) — taxa de gerações sem nenhum problema de fidelidade `[S]`: Nano Banana 2 29,0% · Nano Banana Pro 28,2% · GPT Image 2 Medium 27,2% · FLUX.2 Klein 9B 16,8%. Distorção de logo e texto foi a falha mais comum (20,1% das gerações). Fonte: https://photoroom.com/blog/top-editing-image-models-maintain-product-details-only-28-of-the-time

Consequências:
- Rótulo, logo e texto pequeno: **compor com pixels reais** (foto real ou arte do rótulo), alinhar e mascarar; gerar só mão, cena e luz.
- Conferir sempre na resolução total, não na miniatura.
- Em vídeo, texto pequeno em movimento tende a deformar: preferir produto com rótulo grande e frontal, planos curtos, e fechar com packshot real ou composto.
- Manter revisão humana em toda peça com produto.

---

## 7. Custo zero: gerar um personagem de teste hoje

### 7.1 Hugging Face Spaces

Cotas do ZeroGPU `[V]`: sem login 2 min/dia · **conta gratuita 5 min/dia** · PRO 40 min/dia (excedente a US$ 1 por 10 min). A cota zera 24 h após o primeiro uso. Fonte: https://huggingface.co/docs/hub/spaces-zerogpu

| Space | Estado em 09/12/2026 | Endpoint (gradio_client) | Uso |
|---|---|---|---|
| https://huggingface.co/spaces/Tongyi-MAI/Z-Image-Turbo | RUNNING `[V]` | `/generate` (prompt, resolution, seed, steps=8, shift=3.0, random_seed) `[V]` | Candidatos de rosto |
| https://huggingface.co/spaces/black-forest-labs/flux-3-image-klein | RUNNING `[V]` | `/generate` (prompt, input_images, mode_choice, seed, width, height, num_inference_steps=16, guidance_scale, prompt_upsampling) `[V]` | Geração e edição com referências |
| https://huggingface.co/spaces/Qwen/Qwen-Image-Edit-2511 | RUNNING `[V]` | `/infer` (images, prompt, seed, true_guidance_scale=4.0, num_inference_steps=40, height, width, rewrite_prompt) `[V]` | Turnaround, expressões, troca de roupa |
| https://huggingface.co/spaces/black-forest-labs/FLUX.2-klein-4B | RUNNING `[V]` | não inspecionado | Alternativa Apache 2.0 |
| https://huggingface.co/spaces/MiniMaxAI/minimax-h3-image | existe; estado não checado `[NV]` | não inspecionado | Melhor aberto em edição |
| https://huggingface.co/spaces/multimodalart/qwen-image-multiple-angles-3d-camera | existe `[V]` | não inspecionado | Ângulos de câmera |
| https://huggingface.co/spaces/linoyts/Qwen-Image-Edit-Angles | existe `[V]` | não inspecionado | Ângulos |
| https://huggingface.co/spaces/tori29umai/Qwen-Image-2509-CharacterSheet | existe `[V]` | não inspecionado | Ficha em uma chamada |
| https://huggingface.co/spaces/Qwen/Qwen-Image-2.1 | existe `[V]` | não inspecionado | Só teste (licença de pesquisa) |

Os três primeiros expõem `/gradio_api/info` com endpoints nomeados, portanto são chamáveis por `gradio_client`; passar o token da conta para usar a cota de 5 minutos. Uma chamada real via `gradio_client` não foi executada nesta pesquisa `[NV]`.

### 7.2 Gemini API

Saída de imagem **não é elegível à camada gratuita** para nenhum modelo Nano Banana (coluna "Free tier: Not available") `[V]`. Limites de geração gratuita na interface do AI Studio ou no app Gemini mudam com frequência e não foram confirmados `[NV]`. Fonte: https://aistudio.google.com/docs/pricing

### 7.3 Caminho mais barato

1. **US$ 0:** Z-Image-Turbo (Space) para 20–30 rostos candidatos → escolher um → FLUX 3 Image Klein ou Qwen-Image-Edit-2511 (Spaces) para 3/4, perfil, corpo inteiro e uma troca de roupa. Limite: 5 min de GPU por dia.
2. **~US$ 1–2:** mesma ficha de 40 imagens no Nano Banana 3 em 2K (US$ 0,0504 cada; US$ 0,0252 em batch).
3. **Até 17/12/2026:** FLUX 3.1 Image Quality a US$ 0,015 por imagem 1K, com referências grátis.

---

## 8. Higiene legal

**Rosto que não seja de pessoa real.** Gerar o rosto só a partir de descrição em texto, sem nome de pessoa real, sem foto real como entrada e sem LoRA de pessoa real. Antes de congelar a ficha: (a) busca reversa de imagem do rosto-mestre e de dois ângulos em mais de um buscador; (b) busca em serviços de reconhecimento facial e comparação por embedding facial contra conjuntos de celebridades — a eficácia dessas ferramentas não foi verificada nesta pesquisa `[NV]`, e a literatura mostra que a busca reversa gera tanto falsos negativos quanto identificações erradas, então resultado serve de indício, não de prova `[S]`; (c) se aparecer alguém parecido, alterar traços e repetir; (d) guardar proveniência (modelo, prompt, seed, data, capturas das buscas) como evidência de criação independente; (e) escolher nome fictício que não coincida com profissional real da área. Direito de imagem no Brasil (Constituição, art. 5º, X; Código Civil, art. 20) citado de conhecimento geral, não conferido nesta sessão `[NV]`. Fonte sobre limites da busca reversa: https://arxiv.org/pdf/2603.27747v1

**Divulgação de "especialista" sintético em anúncio.** Brasil: o CONAR atualizou em 2026 o Guia de Publicidade por Influenciadores, incluindo IA — conteúdo gerado ou alterado por IA, influenciadores virtuais e avatares devem ser apresentados com transparência, a identificação publicitária deve ser clara, ostensiva e imediata, e o uso de IA não reduz a responsabilidade do anunciante `[S]` (vigência: 13/05/2026 segundo o Propmark, 01/06/2026 segundo escritórios — fontes divergem; texto oficial não lido). O Código do CONAR tem anexo próprio para testemunhais (Anexo Q) e para profissionais de saúde (Anexo G); o teor não foi lido `[NV]`. CDC arts. 36 e 37 (publicidade identificável; vedação de publicidade enganosa) citados de conhecimento geral `[NV]`. O PL 2338/2023 seguia na Câmara em agosto de 2026; situação atual não confirmada `[NV]`. Regra prática: identificar a peça como publicidade, informar que a personagem é gerada por IA, não atribuir a ela título profissional, registro ou experiência pessoal que não existem, e não fabricar depoimentos de clientes. **Meta:** aplica o rótulo "AI info" a anúncios criados ou muito editados com IA, detectando também ferramentas de terceiros por sinais padrão da indústria; quando há humano fotorrealista gerado por IA, o rótulo aparece ao lado de "Patrocinado"; autodeclaração é obrigatória em anúncios políticos e de temas sociais `[S]` (página de ajuda da Meta não pôde ser lida integralmente). **TikTok** (política de anúncios atualizada em novembro de 2026) `[V]`: conteúdo totalmente gerado por IA ou muito modificado só é permitido com divulgação — "Apply the AIGC label, or by adding a clear disclaimer, caption, watermark, or sticker of your own"; sem divulgação, "your ad will be rejected or restricted"; proibido uso indevido da imagem de figura pública. Fontes: https://propmark.com.br/digital/conar-atualiza-guia-de-publicidade-com-influenciadores-e-inclui-regras-sobre-ia/ · https://cesconbarrieu.com.br/marketing-de-influencia-conar/ · https://www.meta.com/help/artificial-intelligence/355108217670024/ · https://about.fb.com/news/2025/02/gen-ai-transparency-metas-ads-products/ · https://ads.tiktok.com/help/article/tiktok-ads-policy-misleading-and-false-content

Isto é levantamento de regras práticas, não parecer jurídico.

---

## 9. Escolhas ranqueadas

| Etapa | 1ª | 2ª | 3ª |
|---|---|---|---|
| **Gerar o rosto-mestre** | Teste cego entre Z-Image-Turbo (aberto, grátis), Nano Banana 3 e FLUX 3.1 Image — escolher o rosto | GPT Image 2.6 Sunburst (maior Elo; relatos de rosto "retocado") | Krea 2 / FLUX 3 Image Klein auto-hospedados |
| **Edição com identidade (ficha)** | Nano Banana 3 — US$ 0,0504 (2K) | Seedream 5.x ou FLUX 3.1 Image Quality | Aberto: FLUX 3 Image Klein (< US$ 5M) ou Qwen-Image-Edit-2511 (Apache 2.0) |
| **Upscale / detalhe** | SeedVR2 + passe de rosto separado | LoRA de pele em passe img2img de baixa força `[NV]` | SUPIR só para fonte degradada |
| **LoRA** | Não no início; referência primeiro | LoRA de imagem como seguro após congelar a ficha | LoRA Wan 2.2 só se houver deriva em I2V/T2V |

---

## 10. Riscos principais

1. **Sem prova independente de "não parecer IA".** A escolha do gerador depende do teste cego próprio.
2. **Deriva de identidade em plano aberto e em vídeo longo.** Todos os modelos derivam; é preciso limiar de similaridade facial e revisão humana.
3. **Licenças com teto e amarras.** FLUX 3 Klein (US$ 5M; não cobre fine-tuning comercial irrestrito), H3-Image (US$ 1M, território, marca na interface, proibição de treinar outros modelos com as saídas), Krea 2 (limite incerto), Qwen-Image-2.1 (pesquisa). Sem amarras: Z-Image, FLUX.2 klein 4B, Qwen-Image-Edit-2511, Wan2.2-Animate(-2), SeedVR2.
4. **Dependência de API fechada.** Modelos do Gemini são descontinuados (o 2.5 Flash Image sai em 15/03/2027); por isso a ficha deve ser arquivada em PNG 4K e, opcionalmente, virar LoRA.
5. **SynthID e rotulagem automática.** Imagens do Gemini carregam SynthID e a Meta detecta sinais de IA de terceiros; planejar a divulgação em vez de contar com passar despercebido. Se o SynthID sobrevive ao pipeline de vídeo não foi verificado `[NV]`.
6. **Fidelidade de produto.** Menos de 30% de acerto nos melhores modelos; exige composição e revisão.
7. **Regulação brasileira em movimento.** Guia do CONAR recém-atualizado e PL 2338 em tramitação; revisar antes de escalar anúncios com "especialista".
8. **Preços e promoções voláteis.** FLUX 3.1 com 50% só até 17/12/2026; preços de Seedream e H3-Image não confirmados em fonte oficial.

---

## 11. Não verificado (lista consolidada)

- VRAM real de H3-Image, Qwen-Image-Edit-2511, Krea 2 e Wan2.2-Animate-2.
- Preços oficiais de Seedream 5.0 Pro / 5.5 e do H3-Image por imagem.
- Preço por imagem do GPT Image 2.6 (só a tabela por token foi lida).
- Limite de receita da licença do Krea 2; licença do SUPIR; licença do Qwen-Image-2512.
- Existência e natureza do "Qwen Image 3.0" que aparece no benchmark do img.ly.
- Disponibilidade e preço da API do MAI-Image-2.7 (Microsoft) e do Kling Image 4.0.
- Tempo de treino de LoRA em Z-Image/Qwen/FLUX 3 Klein na 5090; preço de aluguel de 5090; suporte atual do diffusion-pipe.
- Qualquer ganho quantitativo de LoRA sobre referência.
- Eficácia de LoRAs de realismo/pele específicas.
- Chamada real via `gradio_client` aos Spaces; estado de execução do Space do H3-Image.
- Limites gratuitos atuais do AI Studio / app Gemini para imagem.
- Cláusulas sobre uso de saídas para treino na FLUX Kommunity License e nos termos da Gemini API.
- Texto oficial do guia do CONAR, Anexos G e Q, CDC, Código Civil e situação do PL 2338.
- Texto integral da página de ajuda da Meta sobre "AI info".
- Persistência do SynthID após edição e codificação de vídeo.

---

## 12. Fontes

**Google / Gemini**
- https://aistudio.google.com/docs/pricing
- https://aistudio.google.com/docs/image-generation
- https://developers.googleblog.com/en/introducing-veo-3-1-and-new-creative-capabilities-in-the-gemini-api/

**Black Forest Labs**
- https://bfl.ai/blog/flux-3-image-klein
- https://bfl.ai/pricing
- https://huggingface.co/black-forest-labs/flux-3-image-klein
- https://huggingface.co/black-forest-labs/flux-3-image-klein-base
- https://huggingface.co/black-forest-labs/FLUX.2-klein-4B
- https://bfl.ai/blog/flux2-klein-towards-interactive-visual-intelligence
- https://the-decoder.com/black-forest-labs-launches-flux-3-image-with-multi-step-editing-that-leaves-the-rest-of-your-picture-alone/
- https://www.mindstudio.ai/blog/flux-3-klein-image-tests/

**Alibaba (Qwen, Z-Image, Wan)**
- https://huggingface.co/Qwen/Qwen-Image-Edit-2511
- https://huggingface.co/Qwen/Qwen-Image-2.1
- https://rits.shanghai.nyu.edu/ai/qwen-image-2-1-native-transparency-and-10-image-editing/
- https://huggingface.co/Tongyi-MAI/Z-Image
- https://github.com/Wan-Video/Wan2.2
- https://github.com/Wan-Video/Wan2.2/blob/main/wan/modules/animate/preprocess/UserGuider.md
- https://huggingface.co/Wan-AI/Wan2.2-Animate-2-14B
- https://huggingface.co/Wan-AI
- https://docs.comfy.org/tutorials/video/wan/wan2-2-animate
- https://www.comfy.org/workflows/templates_purz_wan22_animate_auto_full_scene
- https://help.scenario.com/articles/7564346085-wan-2-2-animate-models-the-essentials

**MiniMax, Krea, OpenAI, ByteDance**
- https://minimax.io/blog/minimax-h3-image
- https://huggingface.co/MiniMaxAI/MiniMax-H3-Image
- https://huggingface.co/MiniMaxAI/MiniMax-H3-Image/blob/main/LICENSE
- https://platform.minimax.io/docs/guides/pricing-paygo
- https://github.com/krea-ai/krea-2
- https://huggingface.co/krea/Krea-2-Raw
- https://developers.openai.com/api/docs/pricing
- https://ai.byteplus.com/product/Seedream
- https://docs.apiyi.com/en/api-capabilities/seedream-image/seedream-5-5-pricing

**Benchmarks e testes**
- https://artificialanalysis.ai/image/leaderboard/text-to-image
- https://artificialanalysis.ai/image/leaderboard/editing
- https://img.ly/ai-benchmarks/findings/consistency/
- https://getimg.ai/blog/most-consistent-ai-image-model-test
- https://photoroom.com/blog/top-editing-image-models-maintain-product-details-only-28-of-the-time
- https://www.media.io/comparison/seedream-5-5-vs-gpt-image-2-6.html
- https://decrypt.co/350572

**Upscale**
- https://docs.comfy.org/tutorials/utility/seedvr2
- https://blog.comfy.org/p/upscaling-in-comfyui
- https://huggingface.co/ByteDance-Seed/SeedVR2-7B
- https://github.com/ByteDance-Seed/SeedVR
- https://comfy.icu/node/SeedVR2

**Ficha de personagem e LoRA**
- https://higgsfield.ai/creator-hub/help-center/ai-models/how-do-i-create-and-use-a-soul-id-character
- https://kling.ai/quickstart/klingai-element-library-3-user-guide
- https://invideo.io/faq/how-do-you-create-a-character-reference-sheet-using-nano/
- https://invideo.io/faq/lora-fine-tuning-vs-reference-sheets-for-ai-character/
- https://help.scenario.com/en/articles/generate-character-turnarounds/
- https://ai-muninn.com/en/blog/train-character-lora-wan22-rtx5090
- https://www.runcomfy.com/trainer/how-tos
- https://www.runcomfy.com/trainer/ai-toolkit/z-image-character-lora-dataset-guide
- https://www.runcomfy.com/trainer/ai-toolkit/wan-2-2-i2v-character-consistency-lora
- https://www.runcomfy.com/trainer/ai-toolkit/qwen-image-edit-2511-likeness-custom-lora
- https://dev.to/qcrao/character-consistency-in-ai-comics-3-tricks-that-beat-lora-training-for-me-3ad7
- https://civitai.com/models/2677884
- https://t.me/s/rStableDiffusion/60104
- https://t.me/s/rStableDiffusion/57891

**Hugging Face Spaces**
- https://huggingface.co/docs/hub/spaces-zerogpu
- https://huggingface.co/spaces/Tongyi-MAI/Z-Image-Turbo
- https://huggingface.co/spaces/black-forest-labs/flux-3-image-klein
- https://huggingface.co/spaces/Qwen/Qwen-Image-Edit-2511
- https://huggingface.co/spaces/black-forest-labs/FLUX.2-klein-4B
- https://huggingface.co/spaces/MiniMaxAI/minimax-h3-image
- https://huggingface.co/spaces/multimodalart/qwen-image-multiple-angles-3d-camera
- https://huggingface.co/spaces/linoyts/Qwen-Image-Edit-Angles
- https://huggingface.co/spaces/tori29umai/Qwen-Image-2509-CharacterSheet

**Legal**
- https://propmark.com.br/digital/conar-atualiza-guia-de-publicidade-com-influenciadores-e-inclui-regras-sobre-ia/
- https://cesconbarrieu.com.br/marketing-de-influencia-conar/
- https://www.migalhas.com.br/depeso/456124/guia-conar-2026-o-que-todo-influenciador-precisa-saber-agora
- https://portal.cfm.org.br/wp-content/uploads/2025/06/Forum_Codame_Laissa-Shimabucoro-Publicidade-Medica-A-visao-do-CONAR.pdf
- https://www.meta.com/help/artificial-intelligence/355108217670024/
- https://about.fb.com/news/2025/02/gen-ai-transparency-metas-ads-products/
- https://ads.tiktok.com/help/article/tiktok-ads-policy-misleading-and-false-content
- https://www25.senado.leg.br/web/atividade/materias/-/materia/157233
- https://arxiv.org/pdf/2603.27747v1
