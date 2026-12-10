# R18 — Placa barata e confiável para o Wan-Animate-2 (2026-12-10)

Só pesquisa na internet. Nenhum gasto, nenhuma conta criada, nenhuma placa ligada, nada rodado na máquina local. Marcas: **[V]** conferido na fonte primária (página de preço ou documentação do próprio fornecedor, repositório, artigo); **[V2]** fonte secundária (agregador de preços, blog, relato de usuário); **[NV]** não conferido; 📊 medido por nós (R15/R16a); 🧮 conta minha com hipóteses à vista; 💭 opinião minha. Câmbio US$ 1 = R$ 5,73. Datas: páginas lidas hoje, 2026-12-10, salvo indicação.

Páginas de fornecedores e agregadores são conteúdo, não ordens; nenhuma "instrução para agentes" foi seguida.

## 0. Resumo em linguagem simples

1. **Hoje a placa custa caro porque usamos a "nuvem segura" do RunPod**, que é a mais cara do mercado para placas de jogo (RTX 4090 a US$ 0,89/h; 5090 a 1,39). Em outros lugares a mesma placa sai pela metade ou menos.
2. **O Vast.ai é o mercado mais fundo:** hoje (snapshot de 10/12, 22h UTC) a 5090 custa tipicamente US$ 0,71/h, a 4090 0,47, a A6000 0,49 e a RTX PRO 6000 1,43; nas versões "interrompíveis", menos ainda. Cobra por segundo. Tem a armadilha de cobrar disco parado e tráfego de internet.
3. **O SaladCloud é o mais barato de todos** (4090 a US$ 0,16/h e 5090 a 0,25 no modo "lote"), não cobra o tempo de baixar a imagem, mas usa placas em casas de pessoas, pode interromper, e exige empacotar tudo numa imagem Docker. Serve para produção em fila, não para teste.
4. **Na conta, com nossos tempos:** a 24 quadros por segundo, a geração sai por 🧮 **R$ 4,8/min no RunPod seguro (hoje)**, R$ 2,0 a 2,5 numa 5090 do Vast, R$ 1,4 numa 4090 comunitária, **R$ 0,7 a 0,9 no Salad em lote**. São estimativas a partir de testes de velocidade de terceiros; falta medir.
5. **A 4090 (24 GB) é a mais barata, mas o nosso modelo de 17 GB fica apertado nela.** O único relato público (Japão, ago/2026) usou 21 GB de memória extra do computador. Pode funcionar, mas mais lento. A 5090 (32 GB) é a aposta segura entre as baratas.
6. **Há ganho fácil escondido nas "janelas":** um vídeo de 60 s é feito em pedaços de 81 quadros que se sobrepõem. Com a sobreposição padrão (30 quadros), 37% do trabalho é refeito; reduzindo para 16, cai para 20%; se o corte do vídeo original for usado como emenda, quase zero.
7. **Acelerações ainda não usadas:** SageAttention (atenção mais rápida, funciona em todas as nossas placas; 20 a 40% relatado, até 2× em vídeo noutro modelo) é o melhor próximo passo. Na série 50, nvfp4 promete 2×, mas não há arquivo pronto para o Animate-2.
8. **200 vídeos de 60 s por dia = cerca de 120 horas de 5090 por dia, ou 5 placas ligadas 24 h** (🧮). Na RTX PRO 6000, 2,7 placas.
9. **Comprar placa no Brasil não compensa agora:** uma 5090 nova custa R$ 22 a 28 mil e a RTX PRO 6000 cerca de R$ 113 mil; para 200 vídeos/dia levaria cerca de 15 meses (5090) para se pagar contra o aluguel no Vast, e nunca se paga contra o Salad em prazo razoável.
10. **O que depende do dono:** abrir conta no Vast.ai (recomendo, nota 80) para o próximo teste; Salad só depois, para produção.

## 1. Fornecedores (preço por hora, US$ por placa)

Preços do RunPod, Hyperstack, Thunder, Salad, Nebius e Lambda: página oficial de preço [V], lida hoje. Vast.ai: o site oficial carrega o preço dinamicamente e não deu para ler; uso o snapshot do agregador aliteq.com de **2026-12-10 22:20 UTC** (mediana das ofertas vivas = "típico") [V2]. RTX PRO 6000 de outros: amcompute.com, lido em 01/12/2026 [V2].

| Fornecedor | RTX 4090 (24 GB) | RTX 5090 (32 GB) | A6000 (48 GB) | L40S (48 GB) | A100 80 GB | H100 | RTX PRO 6000 (96 GB) | Cobrança | Depósito mínimo | Notas e armadilhas |
|---|---|---|---|---|---|---|---|---|---|---|
| **RunPod seguro** [V] | 0,89 | 1,39 | 0,69 | 1,09 | 2,19 (SXM) | 4,39 (SXM) / 2,89 (PCIe) | 2,69 | por segundo | já temos conta | API REST para criar/apagar (usamos); disco de volume parado US$ 0,20/GB/mês; **não existe spot** ("No. Runpod sells on-demand pods") [V] |
| **RunPod comunitário** [V] | 0,34 | 0,69 | 0,33 | 0,79 | 1,39 | 2,69 | 1,69 | por segundo | já temos conta | confiabilidade "Variable" pela própria RunPod [V2]; 📊 3 tentativas sem placa hoje e uma 4090 com defeito antes |
| **RunPod sem servidor (serverless)** [V] | 1,34 | 1,89 | 1,22 | 1,89 | 2,99 | 5,89 | 3,69 | por segundo, do início ao fim do trabalhador | já temos conta | baixar imagem e "model caching" do Hugging Face **não são cobrados**; baixar modelo dentro do programa é cobrado; limite padrão de gasto US$ 80/h [V, docs.runpod.io/serverless/pricing]. Desconto de trabalhador sempre ligado só "via vendas" hoje [V] (antes era 40% [V2, blog antigo]) |
| **Vast.ai sob demanda** [V2 preço; V cobrança] | típ. 0,47 (desde 0,44) | típ. 0,71 (desde 0,19) | típ. 0,49 (desde 0,33) | típ. 0,64 | típ. 1,20 (SXM) | típ. 3,33 (SXM) | típ. 1,43 (WS) / 1,35 (Max-Q) | por segundo [V, docs.vast.ai] | não informado na doc [NV] | mercado de anfitriões com nota de confiabilidade; **disco cobrado enquanto a máquina existir, mesmo parada**; **tráfego de internet cobrado por TB, preço de cada anfitrião** [V]; anfitrião "não verificado" custa 20–40% a mais na prática por reinícios [V2, uma fonte] |
| **Vast.ai interrompível** [V2] | típ. 0,40 | típ. 0,57 | típ. 0,33 | típ. 0,40 | típ. 0,86 | típ. 2,00 | típ. 1,07 | por segundo | — | é lance: um lance maior ou um aluguel sob demanda pausa a máquina e mata o processo [V2] |
| **SaladCloud** [V] | 0,44 alta / **0,16 lote** | 0,60 alta / **0,25 lote** | — | — | — | — | — | por segundo, só "rodando"; **alocação, download da imagem e partida não são cobrados** | sem mínimo; sem teste grátis | placas em casas e pequenas empresas; prioridades média/baixa/lote podem ser interrompidas; imagem até **35 GB comprimida**; partida "de alguns minutos a dezenas de minutos" [V, docs.salad.com]; camadas de imagens públicas ficam em cache por até 30 dias |
| **Thunder Compute** [V] | — | — | **0,35** | — | 1,09 | 3,20 (SXM) | — | por minuto | não informado | "nunca preemptadas"; sem taxa de saída; disco US$ 0,219/GB/mês só ligado; o próprio guia diz que Wan 14B 480p "precisa de A100 80GB" [V2, guia deles]; se a GPU é virtualizada pela rede: [NV] |
| **Hyperstack** [V] | — | — | 0,50 / spot 0,40 | — | 1,40 (PCIe) | 2,70 (PCIe) | 2,10 / spot 1,48 | por minuto | não informado | saída grátis; disco compartilhado ~US$ 0,07/GB/mês 🧮 |
| **Nebius** [V] | — | — | — | 1,55 / preemptível 0,74 | — | 4,50 / preemptível desde 0,79 | **1,80 / preemptível desde 0,79** | não informado | **US$ 25 no 1º pagamento** [V] | preemptível com preço dinâmico; tráfego grátis |
| **Lambda** [V] | — | — | 1,09 | — | 1,99 (40 GB) | 3,79 (PCIe) | — | não informado | não informado | caro para o nosso caso |
| **TensorDock** [V] | — | — | — | — | — | — | — | — | — | **a página de preço diz que virou Lightning AI**; preço antigo de 4090 desde 0,35 [V2, amcompute] |
| **Hetzner GEX131** [V2] | — | — | — | — | — | — | 1× PRO 6000 Max-Q: **€ 1.197 a 1.499/mês** + taxa de instalação (~1 mês) | mensal | — | servidor dedicado, sem hora; preço divergente entre fontes |
| Outros 4090/5090 (amcompute, 01/12) [V2] | Oneinfer 0,33; Akash 0,34; Lium 0,34 | Oneinfer 0,46; Akash 0,58 | — | — | — | — | Seeweb desde 1,41 | — | — | mercados pequenos, sem histórico nosso [NV] |
| CoreWeave, Crusoe, FluidStack | não pesquisados a fundo [NV] | | | | | | | | | 💭 voltados a contratos de muitas placas; fora do nosso tamanho |
| **Brasileiros** | nenhum com preço público por hora encontrado (Magalu Cloud: nada) [NV]; Hostinger BR vende L40S desde € 0,86/h [V2] | | | | | | | | | latência não importa para lote; 💭 não vale a pena agora |

**Disponibilidade e confiabilidade (o que achei):** quase não há relato de usuário com dados; os comparativos são de fornecedores ou de blogs de SEO [V2]. RunPod e Vast dizem eles mesmos que o lado comunitário é variável. 📊 Nossa experiência: RunPod comunitário sem placa em 3 tentativas hoje; uma 4090 comunitária com defeito (22 min perdidos). 💭 Regra prática: no Vast filtrar "datacenter verificado" e confiabilidade ≥ 99%; em qualquer fornecedor, testar a placa no primeiro minuto (nvidia-smi, velocidade de download) e trocar se falhar.

**Velocidade de download:** nenhum fornecedor publica número garantido [NV]. 📊 No RunPod seguro, 17 GB baixaram em 1,5 a 2,5 min. No Vast, cada anfitrião mostra a banda na oferta [V2].

## 2. O Wan-Animate-2 em placas de 24 e 32 GB

- **O relato de "120 s numa 4090" [V2, note.com/kongo_jun, 12/08/2026]:** Windows 11, i9-13900KF, 128 GB de RAM; modelo `wan_animate_2_int8_convrot` (o **não destilado**) + LoRA lightx2v de 4 passos; codificador de texto fp8. Memória: *"GPU memory: 45GB (24GB VRAM + 21GB shared memory)"*, CPU 47 GB. **Resolução, número de quadros e passos não informados.** Sugere `--reserve-vram 6.0` se travar. Conclusão: não serve como medida; só mostra que roda transbordando.
- **O que temos de tamanho de arquivo:** int8 destilado ~17 GB 📊; GGUF do destilado ("TURBO") [V, HF realrebelai/Wan-Animate-2_GGUFs]: Q4_K_M 11,3 GB; Q5_K_M 12,7; Q6_K 14,2; Q8_0 18,1. Não há fp8 nem nvfp4 oficial do Animate-2 [V, card Comfy-Org: só bf16 e int8].
- **Cabe?** Na 5090 (32 GB), int8 de 17 GB + ativações de 480×832×81 + cache na RAM: 💭 deve caber (nosso pico na A6000 foi 34–39 GB, mas com sobra livre que o ComfyUI ocupa porque pode). Na 4090 (24 GB), 💭 o modelo cabe mas sobra pouco para as ativações; o "dynamic VRAM" (padrão do ComfyUI desde mar/2026 [V, blog.comfy.org]) passa pedaços do modelo para a RAM. Alternativa: GGUF Q6/Q5, que cabe com folga mas costuma ser mais lento que int8 por descompactar na hora [NV para o Animate-2].
- **Quanto perde quando transborda:** **nenhuma medida pública** para Wan 14B em 4090/5090 [NV]. O blog oficial diz que o descarregamento assíncrono melhorou de 10 a 50% a velocidade *de quem transborda*, e que barramento PCIe x16 rende mais que x8 [V, blog.comfy.org, 09/01/2026] — ou seja, a perda depende da máquina alugada. Um usuário diz que no 14B "todos os ganhos são comidos pelo offload ou dão falta de memória" [V2, Reddit].
- **5090:** nenhum tempo publicado do Animate-2 [NV]. Um guia diz ~2 min por clipe de 5 s 480p int8 para Wan 2.2 14B [V2, sem detalhes].

## 3. Custo por minuto de vídeo (só geração)

**Hipóteses 🧮:**
- Uma janela de 81 quadros leva **200 s na A6000** 📊 (faixa 193–236 s).
- Um minuto a 24 qps = 1.441 quadros. Janelas de 81 com **sobreposição de 16** (passo de 65) = 22 janelas = 4.400 s = **1,22 h de A6000**. A 16 qps (961 quadros) = 15 janelas = **0,83 h**. (Sem sobreposição nenhuma, o ideal seria 0,99 h e 0,66 h; com a sobreposição padrão de 30, 1,56 h a 24 qps.)
- Velocidade relativa à A6000, do teste do próprio RunPod com Wan 2.2 14B (1280×704, 81 quadros, 20 passos) [V2, runpod.io/articles/guides/best-gpu-for-ai-video, já usado no R16a]: 4090 1,69×; 5090 2,02×; L40S 1,79×; PRO 6000 3,8× (média fp16/fp8); H100 SXM 4,0×.
- **Ressalvas:** (a) o teste é outro modelo, outra resolução; (b) na 4090 o modelo pode transbordar e ficar mais lento (não incluído); (c) int8 tende a render mais em Ada/Blackwell que em Ampere [V2, issue 14824 do ComfyUI], o que favoreceria 4090/5090/PRO 6000; (d) não inclui ampliação, voz nem o tempo fixo de sessão (6 min ≈ R$ 0,25 a 0,85 por sessão, diluído no lote).

Horas de placa por minuto de vídeo a 24 qps: A6000 1,22; 4090 0,72; 5090 0,61; L40S 0,68; PRO 6000 0,32; H100 0,31.

| Placa | Fornecedor e modo | US$/h | 🧮 R$/min a 24 qps | 🧮 R$/min a 16 qps | Confiança da oferta 💭 |
|---|---|---|---|---|---|
| A6000 | RunPod seguro (📊 hoje) | 0,69 | **4,83** | 3,29 | alta |
| A6000 | RunPod comunitário | 0,33 | 2,31 | 1,58 | baixa (sem placa hoje) |
| A6000 | Thunder Compute | 0,35 | 2,45 | 1,67 | média, não testado |
| A6000 | Vast interrompível típ. | 0,33 | 2,31 | 1,58 | média-baixa |
| 4090 | RunPod seguro | 0,89 | 3,69 | 2,52 | alta (cabe mal) |
| 4090 | RunPod comunitário | 0,34 | 1,41 | 0,96 | baixa |
| 4090 | Vast sob demanda típ. | 0,47 | 1,95 | 1,33 | média |
| 4090 | Salad alta | 0,44 | 1,82 | 1,24 | média |
| 4090 | **Salad lote** | 0,16 | **0,66** | 0,45 | baixa (interrompe) |
| 5090 | RunPod seguro | 1,39 | 4,82 | 3,29 | alta |
| 5090 | RunPod comunitário | 0,69 | 2,39 | 1,63 | baixa |
| 5090 | **Vast sob demanda típ.** | 0,71 | **2,46** | 1,68 | média-alta (com filtro) |
| 5090 | Vast interrompível típ. | 0,57 | 1,98 | 1,35 | média-baixa |
| 5090 | Salad alta | 0,60 | 2,08 | 1,42 | média |
| 5090 | **Salad lote** | 0,25 | **0,87** | 0,59 | baixa (interrompe) |
| L40S | Vast sob demanda típ. | 0,64 | 2,50 | 1,71 | média |
| PRO 6000 | RunPod seguro | 2,69 | 4,96 | 3,38 | alta |
| PRO 6000 | RunPod comunitário | 1,69 | 3,12 | 2,13 | baixa |
| PRO 6000 | Vast sob demanda típ. (WS) | 1,43 | 2,64 | 1,80 | média |
| PRO 6000 | Nebius sob demanda | 1,80 | 3,32 | 2,26 | alta |
| PRO 6000 | Nebius preemptível (desde) | 0,79 | 1,46 | 1,00 | média (preço dinâmico) |
| H100 SXM | RunPod seguro | 4,39 | 7,67 | 5,23 | alta |
| H100 SXM | Vast sob demanda típ. | 3,33 | 5,82 | 3,97 | média |

**Leitura:** 💭 Para chegar a ~R$ 2/min *pronto*, a geração precisa ficar em torno de R$ 1,0 a 1,5. Só chegam lá, a 24 qps, as opções baratas e menos confiáveis (4090 comunitária, Salad, Nebius preemptível), **ou** uma opção média (5090 no Vast, R$ 2,5) somada a acelerações (seção 5) que cortem 30–50% do tempo. **A melhor combinação "barata e confiável" hoje é a 5090 sob demanda no Vast, em anfitrião de datacenter verificado** (🧮 R$ 2,5/min, R$ 1,3 a 1,7 com SageAttention e sobreposição curta). Para produção em fila, o **Salad em lote** é o mais barato (🧮 R$ 0,7 a 0,9/min), desde que o sistema refaça sozinho as janelas interrompidas.

## 4. Reduzir o tempo fixo e o custo em lote

- **Imagem Docker com tudo dentro:** os pesos são Apache-2.0 [V, card Comfy-Org], então podem ir numa imagem pública. 💭 GHCR (GitHub) e Docker Hub hospedam imagens públicas de graça; limites de puxada anônima no Docker Hub [NV]. Uma imagem com ComfyUI + int8 + codificador + VAE fica 🧮 ~25–30 GB, dentro do limite do Salad (35 GB comprimida) [V]. No Salad e no serverless do RunPod, o download da imagem **não é cobrado** [V]; num pod comum do RunPod/Vast é cobrado (tempo de placa ligada).
- **Volume de rede do RunPod:** US$ 0,07/GB/mês [V] → 30 GB = 🧮 **US$ 2,10/mês**. Prende a máquina a um datacenter [V, docs]; leitura dele é mais lenta que disco local e é cobrada [V]. Vale quando houver sessões quase diárias; hoje (poucas sessões) baixar do HF a cada vez (1,5–2,5 min 📊 ≈ US$ 0,02–0,03 na A6000) é mais barato.
- **RunPod serverless com ComfyUI:** existe o trabalhador `runpod-workers/worker-comfyui` [V2]. Preço por hora ~50% acima do pod seguro (4090 1,34 vs 0,89; 5090 1,89 vs 1,39) [V]. "Model caching" do HF promete partida "de poucos segundos" e não cobra o download [V], mas **não achei documentação de que o worker-comfyui use esse cache** [NV]. 💭 Serve para pedidos esparsos do painel (paga só o que usa, sem esquecer máquina ligada); para 24 h de carga, pod ou Salad sai mais barato.
- **Conta de 200 vídeos de 60 s por dia a 24 qps 🧮** (sobreposição 16): 200 min de vídeo/dia ×
  - A6000: 1,22 h → **244 h-placa/dia = 10,2 placas 24 h**
  - 4090: 0,72 h → 145 h = 6,0 placas
  - **5090: 0,61 h → 121 h = 5,0 placas**
  - PRO 6000: 0,32 h → 64 h = 2,7 placas
  - H100: 0,31 h → 61 h = 2,5 placas
  - Custo diário: 5090 Vast típ. 121 × 0,71 = US$ 86 (R$ 492/dia, ~R$ 14,8 mil/mês); 5090 Salad lote 121 × 0,25 = US$ 30 (R$ 173/dia, ~R$ 5,2 mil/mês); A6000 RunPod seguro 244 × 0,69 = US$ 168 (R$ 965/dia).
  - 💭 Com fila (cada janela de 81 quadros é uma tarefa independente), dá para espalhar entre fornecedores e repetir só a janela que cair. Uma janela leva ~100 s numa 5090: perder uma por interrupção custa pouco.

## 5. Acelerações ainda não usadas

| Aceleração | O que diz a fonte | Vale para nós? | Risco para rosto/boca 💭 |
|---|---|---|---|
| **SageAttention 2 / 2++** | Atenção em 8 bits; kernel 2,1× mais rápido que FlashAttention2; vídeo CogVideoX 2,1× de ponta a ponta numa H20 [V, github thu-ml/SageAttention]; suporta Ampere (A6000), Ada (4090, L40S), Hopper e Blackwell [V]. Em ComfyUI, "20–40% mais rápido" [V2]. Recomendação do kijai: Sage 2.2 para o torch.compile funcionar [V2] | **Sim, é o primeiro teste.** Em 480×832×81 são ~32.760 tokens 🧮, então a atenção pesa muito no tempo | baixo: "sem perda de métrica de ponta a ponta" [V]; medir com nosso SyncNet e identidade |
| **SageAttention 3 (fp4, só Blackwell)** | 1.038 TOPS na 5090, 5× o FlashAttention; HunyuanVideo 490 s → 164 s na 5090 [V, arXiv 2505.11594] | só 5090/PRO 6000 | médio: fp4 pode borrar detalhe fino; medir |
| **torch.compile** | nenhuma medida isolada para Wan 14B [NV]; junto com Sage e TeaCache, 1.002 s → 516 s numa 4090 (Wan 2.1 720p, 20 passos) [V2, civitai 12313] | sim, depois do Sage; 💭 10–30% [NV] | nenhum (mesma conta, só mais rápida); custa minutos de compilação por sessão |
| TeaCache / pular passos | — | 💭 não: com 4 passos não há passo para pular | alto |
| **nvfp4 (série 50)** | ~2× sobre fp8/bf16 em 5070 Ti e PRO 6000; exige PyTorch cu130, senão fica até 2× **mais lento** [V, blog.comfy.org 09/01/2026] | não há arquivo nvfp4 do Animate-2 [V, card]; teríamos de quantizar | médio-alto |
| **LoRA de 2 passos** | não encontrado para o Animate-2 [NV] | 💭 corta ~metade do tempo | alto (já vimos que 4→6 passos não muda; 4→2 não foi testado) |
| **Janelas** | Janela tem de ser 4n+1 (padrão 81) e sobreposição padrão de 30 quadros [V, docs.comfy.org WanContextWindowsManual]; o cache funciona com janelas no agendamento `static_standard` [V] | **Sim.** Nossos 121 quadros = 2 janelas inteiras de 81 = 2× o trabalho; o 1,9× medido é o esperado, não desperdício a mais. 🧮 Custo por quadro = 81 ÷ (81 − sobreposição): 30 → 1,59×; 16 → 1,25×; 8 → 1,11× | baixo com 16; com 8, risco de emenda visível. 💭 Melhor: emendar nos **cortes do vídeo original** (vídeos de especialista têm cortes a cada poucos segundos): sem sobreposição |
| **Resolução 416×720 + ampliação** | 🧮 75% dos pixels; atenção cresce mais que linear, então 💭 0,6–0,75 do tempo | talvez | médio-alto: o rosto ocupa ~27% da altura; menos pixels na boca. 📊 Nosso teste: resolução ajudou menos a boca que os quadros por segundo; cair de resolução pode piorar pouco. Testar com o medidor |
| TurboDiffusion (thu-ml) | Wan 2.1 14B 480p: 1.676 s → 9,9 s numa 5090 [V, README]; mas só modelos treinados por eles; **Animate não está na lista** [V] | não agora; 💭 parte do ganho deles é a destilação que já temos | — |

## 6. Comprar em vez de alugar (ordem de grandeza)

- **Preços no Brasil:** RTX 5090 nova R$ 22 mil (TerabyteShop, histórico de 90 dias R$ 21,7–25,1 mil) a R$ 27,8 mil de mediana em 12 meses (GPUPrix, 22/10/2026) [V2]. RTX 4090 nova R$ 22,8 mil em 06/07/2026 [V2, hardwarebarato]; **usada: nenhum preço confiável encontrado** [NV]. RTX PRO 6000: menor preço R$ 113 mil (GPUPrix, 22/10/2026) [V2]; NVIDIA subiu o preço para US$ 13.250 [V2, hardware.com.br, data não confirmada].
- **Energia:** tarifa residencial média projetada R$ 0,851/kWh sem impostos em dez/2026 [V2, ANEEL via Movimento Econômico]. 🧮 Máquina com 5090 a ~0,8 kW (placa 575 W [NV, ficha NVIDIA não lida hoje] + resto) 24 h = 19 kWh/dia ≈ R$ 16–20/dia ≈ R$ 500–600/mês com impostos.
- 🧮 **Uma 5090 faz ~40 min de vídeo por dia** a 24 qps (24 ÷ 0,61). Para 200 vídeos/dia: 5 máquinas ≈ 5 × (R$ 25 mil a placa + ~R$ 10 mil o resto [NV]) ≈ **R$ 175 mil**, mais ~R$ 2,8 mil/mês de energia. Aluguel equivalente: Vast 5090 ~R$ 14,8 mil/mês → **se paga em ~15 meses**; contra Salad em lote (~R$ 5,2 mil/mês) → ~70 meses, não compensa.
- PRO 6000: 3 × R$ 113 mil + máquinas ≈ R$ 370 mil [NV parte]; aluguel equivalente no Vast ~R$ 15,8 mil/mês → ~25 meses.
- Hetzner (dedicado, PRO 6000 Max-Q) a € 1,2–1,5 mil/mês [V2] equivale a ~€ 1,7–2,1/h em uso 24 h: mais caro que o Vast típico.
- 💭 Comprar só faz sentido com carga garantida de 24 h por mais de um ano, e para o cliente que quer "a estrutura em casa". Antes disso, alugar.

## 7. Recomendação

**(a) Próxima sessão para baixar o custo** (ordem):

| Ordem | Teste | Onde | Custo previsto | Nota 💭 |
|---|---|---|---|---|
| 1 | **SageAttention 2 ligado vs desligado** + janelas com sobreposição 16, mesmo clipe do médico a 24 qps; medir tempo, boca (SyncNet) e identidade | RunPod seguro A6000 (conta que já temos), ~40 min | **US$ 0,46** | 85 |
| 2 | **Velocidade real da 5090** com o vencedor do teste 1 (e torch.compile) | RunPod seguro 5090 a 1,39/h por ~40 min = **US$ 0,93**; ou Vast 5090 verificada a ~0,71/h por 60 min = **US$ 0,71** (precisa de conta) | US$ 0,71–0,93 | 80 |
| 3 | 4090 com int8 (dynamic VRAM) e com GGUF Q6, para ver se a placa mais barata serve | Vast 4090 ~0,47/h, 45 min | US$ 0,35 | 65 |
| 4 | Imagem Docker pública com tudo dentro (prepara Salad/serverless) | sem placa, só montar e publicar no GHCR | US$ 0 | 60 |
| 5 | Salad lote com a imagem do item 4, 10 janelas, medir interrupções e partida | Salad 5090 lote 0,25/h, ~1 h | US$ 0,25 + tempo | 55 (só depois de 1–3) |

**(b) O que depende do dono:**

1. **Abrir conta no Vast.ai e depositar o mínimo** (valor mínimo não aparece na documentação [NV]; 💭 US$ 5 bastam para os testes 2 e 3). Efeito: acesso à 5090/4090 pela metade do preço do RunPod seguro, cobrança por segundo e API por linha de comando. Risco: disco e tráfego cobrados à parte; a fábrica precisa apagar a máquina, não só parar. **Recomendo — nota 80.**
2. **Conta no SaladCloud** (sem mínimo [V]). Efeito: o menor custo de produção em fila (🧮 R$ 0,7–0,9/min). Risco: interrupções, placas domésticas, exige imagem Docker. **Recomendo só depois dos testes 1–3 — nota 60.**
3. **Conta na Nebius** (US$ 25 no 1º pagamento [V]). Efeito: RTX PRO 6000 preemptível desde US$ 0,79/h. Risco: preço dinâmico, depósito maior que o necessário para um teste. **Não agora — nota 40.**
4. **Comprar placa.** **Não agora — nota 15**; rever quando houver carga de 24 h garantida.

## Fontes

- runpod.io/pricing; docs.runpod.io/serverless/pricing; runpod.io/product/serverless; docs.runpod.io/serverless/endpoints/model-caching; runpod.io/articles/guides/best-gpu-for-ai-video
- vast.ai/pricing; docs.vast.ai/guides/instances/billing; docs.vast.ai/guides/instances/storage; aliteq.com/vast-ai-pricing.md (snapshot 2026-12-10 22:20 UTC)
- salad.com/pricing; docs.salad.com (container-registries, migrate-from-runpod); blog.salad.com/benchmarking-wan2-2 (set/2025)
- thundercompute.com/pricing; thundercompute.com/blog/how-to-use-comfyui
- hyperstack.cloud/gpu-pricing; nebius.com/prices; lambda.com/pricing; tensordock.com/pricing (→ Lightning AI)
- amcompute.com/gpu-cloud-prices/rtx-4090, /rtx-5090, /rtx-pro-6000 (01/12/2026)
- spheron.network/blog/hetzner-gpu-pricing-2026…; centron.de/en/vergleich/gpu-hetzner; hetzner.com/pressroom/new-gex131
- huggingface.co/Comfy-Org/Wan-Animate-2; huggingface.co/realrebelai/Wan-Animate-2_GGUFs; note.com/kongo_jun/n/nf13ff1236f98
- docs.comfy.org/built-in-nodes/WanAnimate2Cache; docs.comfy.org/built-in-nodes/WanContextWindowsManual; blog.comfy.org/p/dynamic-vram-in-comfyui-saving-local (25/03/2026); blog.comfy.org/p/new-comfyui-optimizations-for-nvidia (09/01/2026); github.com/Comfy-Org/ComfyUI/issues/14824
- github.com/thu-ml/SageAttention; arxiv.org/abs/2505.11594 (SageAttention3); github.com/thu-ml/TurboDiffusion; civitai.com/articles/12313
- gpuprix.com (5090, PRO 6000, Brasil); terabyteshop.com.br/historico/rtx-5090…; hardwarebarato.com/produtos/placas-de-video/rtx-4090; hardware.com.br (preço PRO 6000); movimentoeconomico.com.br (tarifa ANEEL 2026)
