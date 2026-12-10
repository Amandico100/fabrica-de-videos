# R14 — Pilha aberta e barata para "transformar o próprio vídeo" (pesquisa de 2026-12-10)

**Marcas:** [conferido em <url>] = li a página primária hoje · [busca] = só resumo de busca ou fonte secundária · [incerto] = sem confirmação · 🧮 = conta minha a partir de números com fonte · 💭 = estimativa ou opinião minha.
**Câmbio:** US$ 1 = R$ 5,70 (o mesmo do R3). Meta do dono: R$ 2,50 a 3 por minuto = **US$ 0,44 a 0,52 por minuto de vídeo**.
**Placa de referência:** RTX 5090 comunitária do RunPod a US$ 0,69/h = US$ 0,0115 por minuto de placa [conferido em https://www.runpod.io/pricing]. 🧮 O teto da meta dá **38 a 45 minutos de placa por minuto de vídeo**, somando todas as etapas.

## 0. Resposta direta (10 linhas)

1. **Dá para chegar perto de R$ 2,50–3/min, mas hoje isso é aposta, não medição.** Ninguém publicou o tempo do modo "animar a imagem com a atuação do vídeo" numa 5090. O único número medido por terceiros é de uma RTX 3090.
2. **A pilha candidata:** imagem-base com identidade (já temos: Nano Banana Pro, custo por projeto) → **Wan-Animate-2 destilado** (Apache 2.0, 4 passos, int8, 480p) → ampliação para 1080p (FlashVSR ou SeedVR2) → interpolação de 16 para 32 qps (RIFE) → **passe de boca guiado pelo áudio** (LatentSync 1.6) → voz original recolocada.
3. 🧮 Conta esperada: cerca de **42 min de placa por minuto de vídeo = US$ 0,48 = R$ 2,76/min** em 5090 comunitária, em lote. Faixa: R$ 1,14 (otimista) a R$ 4,13 (pessimista). Detalhe na seção 3.
4. **Medido por terceiros:** Wan-Animate-2 destilado int8, 4 passos, 480×832, 89 quadros = 248 s numa RTX 3090 [conferido em https://huggingface.co/yashikota/Wan2.2-Animate-2-14B-Distilled-4step-int8]. O nó de cache do ComfyUI corta o tempo "aproximadamente pela metade" (alegação do próprio ComfyUI) [conferido em https://blog.comfy.org/p/wan-animate-2-is-now-available-in].
5. **Aposta minha (💭):** o fator 5090/3090 (2 a 2,5×), o custo do passe de boca e o efeito do cache junto com int8.
6. **Só fecha em lote numa placa comunitária.** Na placa por chamada (serverless, US$ 1,89/h) a mesma conta dá cerca de R$ 7,50/min.
7. **O maior risco é qualidade, não custo.** A boca é o ponto fraco (R13). Os artigos do Wan-Animate-2 e do SCAIL-2 dizem empatar com o Kling Motion Control, mas essas são alegações dos próprios autores.
8. **Teste mais barato e mais útil:** rodar **os mesmos pesos abertos pelo WaveSpeed** (Wan-Animate-2 e SCAIL-2, US$ 0,40 por 5 s em 720p) no mesmo trecho do R13 e passar pelos nossos medidores. Isso decide a qualidade antes de gastar com placa.
9. O JoyAI 1.1 é o mais barato medido (1,2 s de placa por segundo de vídeo, R9), mas a qualidade ficou em 4/10 e ele não faz o modo "animar". MiniMax H3, HappyWan e Wan 3.0 **não servem** como pesos abertos para este modo.
10. Matriz de 4 testes com teto total de **US$ 3,80** na seção 4.

## 1. Tabela de candidatos (modo "animar a imagem com a atuação do vídeo" e etapas de apoio)

Custo 🧮 por minuto de vídeo na 5090 comunitária (US$ 0,0115 por min de placa). Só a etapa da linha, sem retomadas. Conta na seção 3.

| # | Candidato | Função | Licença | VRAM / placa | Velocidade com fonte | 🧮 US$/min de vídeo (só esta etapa) | Nota para nós |
|---|---|---|---|---|---|---|---|
| 1 | **Wan-Animate-2 destilado** (int8, 4 passos, 480p) | animar a imagem com a atuação | Apache 2.0 [conferido em https://github.com/Wan-Video/Wan-Animate-2] | DiT int8 = 12,8 GB de pesos, rodou numa 3090 de 24 GB; o processo usou 47,9 GB de RAM da máquina [conferido no card yashikota] | 248 s por 89 quadros (480×832, 4 passos, 3090) [conferido] | 💭 0,10–0,25 (9–22 min de placa) | **78** |
| 2 | Wan2.2-Animate-14B (v1) + LoRA lightx2v de 4 passos | animar ou substituir | Apache 2.0 | fp8 Kijai; segmentos de 77 quadros [conferido em https://docs.comfy.org/tutorials/video/wan/wan2-2-animate]; GGUF existe [busca: https://huggingface.co/QuantStack/Wan2.2-Animate-14B-GGUF] | sem medição em 5090 [incerto] | 💭 parecido com o #1 | 60 (o dono já deu 4/10 no R13, mas a culpa principal era a entrada borrada) |
| 3 | **SCAIL-2** (14B) + LoRA lightx2v de 8 passos + LoRA DPO | animar ou substituir | MIT no HF [conferido em https://huggingface.co/zai-org/SCAIL-2]; Apache 2.0 no GitHub [conferido em https://github.com/zai-org/SCAIL-2] | sem número oficial; descarga para a CPU ligada por padrão; versão comunitária "VRAM-friendly" (SCAIL-2-Tuner); GGUF de 6 a 17 GB [busca: https://floyo.ai/models/scail-2] | sem medição; 40 passos por padrão, 8 com lightx2v; 512p ou 704p [conferido] | 💭 0,25–0,60 (2× os passos do #1, resolução maior) | **70** (a LoRA DPO "melhorou a sincronia de lábios e olhos" [conferido no GitHub]) |
| 4 | Wan-Animate-2 **Lite** (tempo real) | animar em fluxo | Apache 2.0 | **pesos não publicados**: o HF lista só a base e a destilada [conferido em https://huggingface.co/Wan-AI/Wan2.2-Animate-2-14B e na listagem de arquivos de https://huggingface.co/Comfy-Org/Wan-Animate-2] | "tempo real" sem número oficial; uma fonte fala em 24 qps a 400×720 [busca] | — | 20 (não dá para usar hoje) |
| 5 | JoyAI-Video-Edit 1.1 | substituir dentro da cena / editar por instrução | Apache 2.0 | 26,6 GB em 480p, 32,1 GB em 720p (📊 nosso R9) | 1,2 s de placa por s de vídeo em 480p (📊 R9) | 0,014 + tempo fixo | 35 (qualidade 4/10 no R9; não há versão depois da 1.1 [conferido em https://raw.githubusercontent.com/jd-opensource/JoyAI-Video-Edit/main/README.md]) |
| 6 | Wan2.2-S2V-14B com `--pose_video` | pose do vídeo + boca pelo áudio, numa passada só | Apache 2.0 (R2) | README fala em 80 GB; rodou numa 5090 segundo um teste prático [busca, ver R2] | ~4,2 min por clipe de 720p na 5090; duração do clipe não informada [busca, R2] | [incerto] | 50 (não copia o rosto e a expressão do vídeo; só a pose) |
| 7 | **LatentSync 1.6** | passe de boca (vídeo → vídeo) | código Apache 2.0 [conferido em https://github.com/bytedance/LatentSync]; pesos openrail++ e InsightFace de uso não comercial (R2) | mínimo de 18 GB; rosto 512×512 [conferido] | ~15–17 s de placa por s de vídeo [busca, R2] | 💭 0,17–0,20 | **70** (é o passe padrão; versão mais nova continua sendo a 1.6, de 2025-06-11 [conferido]) |
| 8 | X-Dub (Kling Research) | passe de boca | Apache 2.0 | ~21 GB; recorte 512×512 [conferido em https://github.com/KlingAIResearch/X-Dub] | "~2× mais lento" sem aceleração; aceleração ainda é TODO [conferido] | [incerto] | 55 (só uma pessoa; perde o rosto em movimento rápido) |
| 9 | InfiniteTalk V2V | refaz boca, cabeça e expressão pelo áudio | Apache 2.0 [conferido em https://github.com/MeiGen-AI/InfiniteTalk] | modo de pouca VRAM e fp8 em 1 placa [conferido]; número em GB não publicado | 4,8 min por clipe em 480p, 11,4 min em 720p (40 passos, teste de terceiros) [busca, R2]; lightx2v reduz para 4 passos [conferido] | [incerto] | 50 (mexe câmera e corpo; boca se mexe no silêncio [busca, R2]) |
| 10 | MuseTalk 1.5 | passe de boca rápido | MIT; pesos para qualquer uso (R2) | 4 GB; rosto 256×256 (R2) | 30+ qps numa V100 (R2) | 💭 0,01–0,02 | 45 (rosto 256 fica mole em close; serve para rascunho) |
| 11 | LongCat-Video-Avatar 1.6 | avatar falando a partir de **imagem + áudio** | MIT [conferido em https://huggingface.co/meituan-longcat/LongCat-Video-Avatar-1.6] | DiT bf16 ~30 GB, int8 ~15 GB [busca]; exemplos usam 2 placas [conferido em https://github.com/meituan-longcat/LongCat-Video] | 8 passos; sem número de tempo [conferido] | [incerto] | 35 (não copia a atuação do vídeo; serve para "criar do zero") |
| 12 | FlashVSR v1.1 / FlashVSR+ | ampliar 480p → 1080p | Apache 2.0 [conferido em https://github.com/OpenImagingLab/FlashVSR] | sem número oficial; atenção esparsa testada em A100/A800; **RTX 40/50 "compatibilidade desconhecida"** [conferido] | ~17 qps a 768×1408 numa A100 [conferido] | 💭 0,01–0,03 | 65 |
| 13 | SeedVR2 3B / 7B | ampliar e restaurar | Apache 2.0 [busca]; pesos fp8: 3,4 GB (3B) e 8,2 GB (7B) [conferido em https://docs.comfy.org/tutorials/utility/seedvr2] | um passo; troca de blocos para a CPU | sem número de velocidade [conferido] | [incerto] | 60 (pode exagerar a nitidez, R7) |
| 14 | RIFE (e GIMM-VFI) | interpolar de 16 para 32 qps | [incerto] | pequena | GIMM fica ~4× mais lento que o RIFE em teste comunitário [busca: https://comfy.icu/node/GIMMVFI_interpolate] | 💭 0,01–0,03 | 70 (RIFE por padrão; GIMM só em movimento rápido) |
| 15 | FLUX.2 klein 4B | imagem-base com identidade | Apache 2.0; ~13 GB; 4 passos; menos de 1 s [conferido em https://huggingface.co/black-forest-labs/FLUX.2-klein-4B] | — | — | custo de projeto, ~0 | 55 (o 9B é **não comercial** [busca]) |
| 16 | Qwen-Image-Edit-2511 | imagem-base com identidade | Apache 2.0; 20B; aceita várias imagens [conferido em https://huggingface.co/Qwen/Qwen-Image-Edit-2511] | VRAM não publicada | — | custo de projeto | 55 |

**Por que a imagem-base não precisa ser aberta:** é custo de uma vez por projeto (régua do dono). O Nano Banana Pro custou US$ 0,14 e já foi medido (R13). Os abertos (#15, #16) ficam como reserva.

## 2. Respostas por pergunta

### 2.1 Animar imagem com a atuação de um vídeo, pesos abertos, uma placa

- **Wan-Animate-2** (Alibaba, 2026-08-07): base com 40 passos, destilado com 10 passos e sem CFG. O padrão foi pensado para 8× A800 em 720p, e 480p foi testado em 2× A800. O README não traz número de VRAM nem modo de uma placa [conferido em https://github.com/Wan-Video/Wan-Animate-2]. O ComfyUI suporta nativamente e tem o nó `WanAnimate2Cache` (≈ metade do tempo, gastando RAM) e janela de contexto para vídeo longo [conferido no blog do ComfyUI]. Arquivos para o ComfyUI: bf16 = 32,8 GB e **int8 = 16,7 GB**, para a base e para a destilada [conferido em https://huggingface.co/api/models/Comfy-Org/Wan-Animate-2/tree/main/diffusion_models]. A NVIDIA, no serviço NIM dela, pede 80 GB [conferido em https://docs.nvidia.com/nim/visual-genai/1.9.0/support-matrix.html]. Isso vale para o NIM; a 3090 de 24 GB rodou o int8, com 47,9 GB de RAM da máquina.
  - **Lite:** descrita no artigo como de "tempo real", treinada com Self-Forcing [conferido em https://arxiv.org/abs/2608.06009], **sem pesos publicados**. VRAM: [incerto].
  - **Qualidade da boca:** o artigo diz copiar expressões melhor que o Kling Motion Control (alegação dos autores) [busca: https://arxiv.org/pdf/2608.06009]. Uma comparação de blog diz que ele vai bem "quando o rosto do vídeo de entrada é claro e grande" [busca: https://www.seedance.tv/blog/wan-animate-2-vs-scail-2], que é exatamente o nosso problema do R13.
  - Duração no WaveSpeed: até 120 s, saída a 30 qps, **sem modo de substituição** [conferido em https://wavespeed.ai/models/wavespeed-ai/wan-2.2/animate-2].
- **SCAIL-2** (Zhipu/zai-org, 2026-06-09): modos animar e substituir; LoRA de reiluminação (2026-07-15); LoRA DPO; LoRA lightx2v com 8 passos; ComfyUI desde o lançamento [conferido no GitHub]. Os autores dizem ficar "perto do Kling 3.0 Motion Control" em estudo cego [busca: https://arxiv.org/pdf/2606.10804]. No WaveSpeed: animar ou substituir, US$ 0,04/s (480p) e 0,08/s (720p), mantém o áudio [conferido em https://wavespeed.ai/models/wavespeed-ai/scail-2].
- **Wan2.2-Animate-14B (v1):** continua aberto e com fluxo pronto no ComfyUI (fp8 + LoRA lightx2v de 4 passos) [conferido]. Nenhum tempo medido em 5090 foi encontrado [incerto].
- **JoyAI-Video-Edit:** a 1.1 (2026-11-09) é a última versão. O README só diz que "um modelo mais forte está em desenvolvimento" [conferido].
- **MiniMax H3 "aberto":** os pesos abertos são só dois pontos de geração (FL2VA e Ref2VA), com 33B parâmetros. **Não há video-edit, recast nem controlnet-union abertos**, e o 2K não foi liberado. A licença é a "MiniMax H3 Community License", com formulário "only for USA/EU/UK/South Korea". VRAM não publicada; o exemplo usa 4 placas [conferido em https://huggingface.co/MiniMaxAI/MiniMax-H3]. Os termos para o Brasil são [incerto]. **Não serve para este modo.**
- **Outros de 2026 olhados:** Wan-Dancer-14B (dança a partir de música, sem vídeo de condução [conferido em https://huggingface.co/Wan-AI/Wan-Dancer-14B]); SkyReels-V3 (avatar guiado por áudio e extensão de vídeo [busca: https://huggingface.co/Skywork/SkyReels-V3-A2V-19B]); LTX-2.x com IC-LoRA de pose (licença comunitária, grátis abaixo de US$ 10 mi de receita; sem modelo oficial de pose para a 2.5 [busca]). Nenhum faz "copiar rosto, corpo e boca de um vídeo para uma imagem" melhor que os acima.
- **Wan 3.0 / HappyWan:** a lista de modelos da Wan-AI no HF termina no Wan2.2-Animate-2 (2026-08-06). Não há HappyWan nem Wan 3 [conferido em https://huggingface.co/api/models?author=Wan-AI&sort=createdAt&direction=-1&limit=15].

### 2.2 Boca guiada pelo áudio sobre vídeo já gerado

- **Ordem recomendada:** LatentSync 1.6 (só mexe na boca, 512 px) → X-Dub (512 px, sem máscara, mais lento) → InfiniteTalk V2V (refaz a cabeça e a expressão; mais caro e mais arriscado) → MuseTalk (rascunho). **Não achei nenhum passe de boca aberto novo em 2026 que supere esses** [busca]. O LTX "Dub-It" IC-LoRA refaz a fala **a partir de texto** (gera voz nova), então não serve para manter a voz original; validado só no LTX-2.3, download com acesso controlado [busca: https://ltx.io/blog/open-source-lip-sync-models].
- **Alerta de licença:** os detectores de rosto (InsightFace no LatentSync; DWPose/S3FD no MuseTalk e no X-Dub) têm licenças próprias (R2). Precisa trocar ou licenciar antes de vender.
- **Alerta de qualidade:** um piloto em 5090 descartou o LatentSync por deformar o rosto, mas era personagem estilizado [busca, R2]. Para rosto real e plano fechado, a medição é nossa (teste T2).

### 2.3 Truques de custo

| Truque | Ganho relatado | Risco | Fonte |
|---|---|---|---|
| Destilação (4 a 8 passos) | Wan 2.2 I2V 720p na 5090: 2.685 s (40 passos) → 26,7 s (4 passos + NVFP4 + atenção esparsa, no framework LightX2V) | Esse é o melhor caso, fora do ComfyUI comum; menos variedade de movimento | [conferido em https://huggingface.co/lightx2v/LightWan2.2-A14B] |
| Destilação no ComfyUI comum | Wan 2.2 14B fp8 640×640, 81 quadros: 513 s (20 passos) → 71 s (4 passos) numa placa de 24 GB | — | R3, guia RunPod |
| Cache entre passos (`WanAnimate2Cache`) | ≈ metade do tempo | gasta RAM; efeito somado ao destilado não medido | [conferido no blog do ComfyUI] |
| TeaCache / MagCache | MagCache 2,68× no Wan 2.1 (autores); em comparação de terceiros, TeaCache 1,78× com PSNR 21,7 e MagCache 1,54× com PSNR 24,0 | **Com 4 passos quase não sobra passo para pular**: não achei teste em modelo destilado | [busca: https://arxiv.org/pdf/2506.09045, https://arxiv.org/pdf/2512.05134] |
| int8 / fp8 | int8 contra bf16: PSNR 35,5 dB, "quase idênticos a olho"; 248 s contra 404 s (bf16 com descarga) | testado em 1 clipe | [conferido no card yashikota] |
| NVFP4 (só Blackwell, ex.: 5090) | entra no ganho do LightX2V acima | config pronta só para I2V, não para Animate | [busca: https://huggingface.co/Kijai/WanVideo_comfy_nvfp4] |
| Gerar em 480p e ampliar | 720p tem 2,25× mais pixels: 💭 ~2,5–3× mais tempo de geração | ampliador pode inventar detalhe e mudar o rosto; **medir identidade depois** | FlashVSR [conferido]; SeedVR2 [conferido] |
| Interpolar 16 → 32 qps | RIFE é o mais rápido; GIMM ~4× mais lento e melhor em movimento rápido | fantasma em mãos rápidas | [busca] |
| Processar só o rosto | LatentSync, X-Dub e MuseTalk já recortam e colam o rosto | costura e tremor no recorte | R2 |
| Gerar só o que aparece na edição | com dois planos alternados, cada plano só precisa dos trechos em que aparece (💭 ~55–60% da duração cada, com margem) | cortes mínimos de 3 a 5 s | 💭 meu |

### 2.4 Como servir pagando só pelo uso

- **Preços de hoje** [conferido em https://www.runpod.io/pricing]: 5090 comunitária US$ 0,69/h, segura 1,39/h, serverless 1,89/h; 4090 0,34 / 0,89 / 1,34; A6000 0,33 / 0,69 / 1,22; A100 80 GB 1,19 / 2,09 / 2,99. **Iguais aos do R3.**
- **Serverless:** o tempo de carregar o modelo na placa é cobrado. Puxar a imagem e o "cache de modelo" não são. O tempo ocioso padrão é de 5 s [conferido em https://docs.runpod.io/serverless/pricing]. **Novidade em relação ao R3:** "cached models", em que o RunPod deixa um modelo do Hugging Face já guardado na máquina e a partida fria cai para "poucos segundos". Limites: **um modelo por endpoint**, e repositório com várias quantizações baixa todas [conferido em https://docs.runpod.io/serverless/endpoints/model-caching]. Como a nossa pilha tem vários modelos, o resto vai dentro da imagem Docker ou num volume.
- **Conta:** 🧮 42 min de placa × US$ 1,89/h = US$ 1,32/min = **R$ 7,54/min** no serverless, contra **R$ 2,76/min** num pod comunitário em lote. **A meta só fecha em lote numa placa comunitária.** O serverless fica para vídeo avulso e urgente.
- **Pod comunitário em lote** (sem reserva, apagado no fim, como no R9): não aceita volume de rede (R3), então cada sessão baixa os pesos de novo (o R9 baixou 51 GB em cerca de 7 min). Com imagem Docker já compilada, o tempo fixo cai de 41 min para 💭 6–8 min (R9 §4). Num lote de 10 min de vídeo, isso pesa 💭 ~0,7 min de placa por minuto.

## 3. Conta do custo por minuto (pilha recomendada, 5090 comunitária, US$ 0,0115 por min de placa)

Premissas: geração a 16 qps [incerto para o Animate-2]; 60 s = 960 quadros ≈ 11 segmentos de 89 quadros (mais sobreposição).

1. **Geração (Wan-Animate-2 destilado int8, 480×832, 4 passos):** 248 s por 89 quadros na 3090 [conferido] = 44,6 s de placa por s de vídeo se forem 16 qps. A 5090 seria 💭 2 a 2,5× mais rápida → 18–22 s/s. Com o nó de cache (metade) → 9–11 s/s. **Faixa: 9 a 22 min por minuto de vídeo.**
2. **Retomadas e sobreposição:** +30% (premissa do R3); +50% no pessimista.
3. **Ampliação para 1080p:** FlashVSR a ~17 qps numa A100 → 960 quadros ≈ 1 min; 💭 1–3 min na 5090.
4. **Interpolação RIFE:** 💭 1–3 min [incerto].
5. **Passe de boca:** LatentSync 15–17 min [busca, R2]; MuseTalk 💭 ~1 min.
6. **Preparação, ffmpeg, medidores:** 💭 2–3 min.
7. **Tempo fixo da sessão rateado:** 💭 0,7 min (lote de 10 min) a 4 min (lote pequeno).

| Cenário | Geração ×retomada | Ampliar | Interpolar | Boca | Resto | Fixo | **Placa (min)** | **US$/min** | **R$/min** |
|---|---|---|---|---|---|---|---|---|---|
| Otimista | 9 × 1,3 = 11,7 | 1 | 1 | 1 (MuseTalk) | 2 | 0,7 | **17,4** | 0,20 | **1,14** |
| Esperado | 15 × 1,3 = 19,5 | 2 | 2 | 16 (LatentSync) | 2 | 0,7 | **42,2** | 0,49 | **2,77** |
| Pessimista | 22 × 1,5 = 33 | 3 | 3 | 17 | 3 | 4 | **63** | 0,72 | **4,13** |

- **Dois planos ("duas câmeras"):** se cada plano for gerado inteiro, a geração dobra (esperado → 61,7 min = R$ 4,05). Se cada plano for gerado só nos trechos em que aparece (💭 ~60% cada), fica em ~46 min = R$ 3,00.
- **Comparação:** os mesmos pesos pelo WaveSpeed custam US$ 2,40/min (480p) = R$ 13,7, ou US$ 4,80/min (720p) = R$ 27,4. O Kling 2.6 Motion Control custa R$ 24/min (R13). A placa própria sai de **5 a 10× mais barata**, se a qualidade passar.
- **O que mais pesa na conta:** o passe de boca (16 min) e o fator 5090/3090. Se a boca vier boa direto do gerador (plano fechado com o rosto grande), dá para pular o passe e cair para ~26 min = R$ 1,70.

## 4. Matriz de testes recomendada (em ordem; teto total US$ 3,80)

| # | O quê | Onde | Tempo de máquina previsto | Custo previsto (teto) | O que decide |
|---|---|---|---|---|---|
| **T1** | Mesmo trecho de 5 s do R13 (plano fechado) + imagem-base C → **Wan-Animate-2** (720p) e **SCAIL-2 modo animar** (720p). Passar pelos medidores de boca e de identidade e comparar com o Kling (ritmo 0,63; identidade 0,30–0,40) | WaveSpeed por chamada (os mesmos pesos abertos; vídeo do dono, fonte `proprio`, serviço já usado no R13) | ~10 min de espera, zero placa | **US$ 0,80** (2 × US$ 0,40) | Se algum aberto empata com o Kling, o caminho barato está vivo e já sabemos qual modelo. Se os dois perdem feio, paramos aqui e o dinheiro de placa fica guardado |
| **T2** | **Passe de boca LatentSync 1.6** sobre o vídeo do Kling do R13 e sobre o vencedor do T1. Medir o ritmo (meta ≥ 0,70), deformação do rosto e segundos de placa por segundo de vídeo | 5090 comunitária (segura, se faltar) | ~45 min (instalar, baixar ~10 GB, 2 rodadas) | **US$ 1,00** (comunitária ~0,55; segura ~1,05) | Se o passe de boca aberto resolve a boca que nenhum gerador acertou. Se passar, vale também para o caminho caro (Kling) |
| **T3** | **Vazão real na 5090:** Wan-Animate-2 destilado int8 no ComfyUI com `WanAnimate2Cache`, 480×832, um clipe de 5 s e um de 30 s; depois ampliar com FlashVSR (ou SeedVR2, se o FlashVSR não rodar na série 50) e RIFE | 5090 comunitária, uma sessão | ~90 min (o R9 gastou 41 min de tempo fixo; com scripts prontos 💭 ~25) | **US$ 1,50** (comunitária ~1,05) | O número que falta: minutos de placa por minuto de vídeo. Substitui o 💭 da seção 3 e diz se R$ 2,50–3 fecha |
| **T4** | Na mesma sessão do T3 (ou numa curta logo depois): **720p nativo contra 480p + ampliação**, mesmo trecho, medindo a identidade contra as fotos | 5090 comunitária | +20–30 min | **US$ 0,50** | Se a ampliação estraga o rosto (aí 720p nativo vira obrigatório, ~2,5× a geração) ou se 480p + ampliação basta |

Regras: rodar T2 a T4 só depois de o T1 mostrar qualidade; sem volume guardado, sem reserva; máquina apagada no fim, com conferência de zero máquinas pela API (como no R9). **Aviso de gasto ao dono antes**, conforme a regra.

## 5. O que o ChatGPT disse e o que confere

| Nome citado | Existe? | O que é de fato | Serve para nós? |
|---|---|---|---|
| "LongCat Video Avatar 1.6" | **Sim.** Lançado em 2026-11-15, MIT, pesos no HF [conferido em https://github.com/meituan-longcat/LongCat-Video e https://huggingface.co/meituan-longcat/LongCat-Video-Avatar-1.6] | Avatar falando a partir de áudio + imagem (ou texto) e continuação de vídeo; mais de 10 min estável; 8 passos; 13,6B. **O README não fala em dublar um vídeo existente** [conferido]. ComfyUI ainda está na 1.5 [busca] | Só para "criar do zero" um apresentador falando. Não copia a atuação do dono |
| "InfiniteTalk" | **Sim.** MeiGen-AI, Apache 2.0, de 2025-08-19, sem versão nova; o mesmo repositório agora anuncia o LongCat-Video-Avatar [conferido em https://github.com/MeiGen-AI/InfiniteTalk] | **Tem modo vídeo-para-vídeo** guiado pelo áudio: refaz boca, cabeça, postura e expressão; imita a câmera "mas não exatamente"; 480p e 720p; 4 passos com lightx2v [conferido] | Reserva para o passe de boca, quando o LatentSync falhar. Risco de mudar corpo e câmera |
| "HappyWan" | Existe como produto da Alibaba, **sem pesos abertos** [conferido: não aparece na lista da Wan-AI no HF; busca: https://wavespeed.ai/blog/ai-news/happywan-alibaba-video-model-what-we-know/] | Editor de vídeo fechado, até 50 referências (R7) | Só como régua paga |
| "Qwen Image Edit" | Sim. **Última versão aberta: Qwen-Image-Edit-2511** (2025-12-23), Apache 2.0, 20B, várias imagens de entrada [conferido em https://huggingface.co/Qwen/Qwen-Image-Edit-2511 e no README do Qwen-Image]. O Qwen-Image-2.0 (2026-02-10) **não teve pesos confirmados** [conferido no README]. VRAM oficial: [incerto] | Imagem-base com identidade | Reserva aberta para a imagem-base |
| "FLUX.2 klein" | Sim. 4B: Apache 2.0, ~13 GB, 4 passos, menos de 1 s, edição com várias referências [conferido em https://huggingface.co/black-forest-labs/FLUX.2-klein-4B]. 9B: licença não comercial, ~29 GB [busca] | Imagem-base | Só o 4B, por causa da licença |

## 6. O que ficou sem confirmar

1. **Tempo do Wan-Animate-2 (ou do v1) numa 5090:** nenhum número publicado. O único dado é da 3090 (um teste, um clipe).
2. Quadros por segundo nativos do Wan-Animate-2 e tamanho do segmento (a conta assume 16 qps).
3. Se o nó `WanAnimate2Cache` funciona junto com o int8 destilado de 4 passos e quanto ganha nesse caso.
4. VRAM e pesos do **Wan-Animate-2-Lite** (não publicados).
5. VRAM oficial do SCAIL-2; a licença diverge entre MIT (HF) e Apache (GitHub), mas as duas permitem uso comercial.
6. Se o **FlashVSR** roda bem numa RTX 5090 (o README diz "desconhecido" para as séries 40/50). O SeedVR2 é o plano B.
7. Velocidade do LatentSync 1.6, do X-Dub e do InfiniteTalk V2V em 5090 com rosto real (só há testes de terceiros com personagem estilizado).
8. Licença do RIFE e dos detectores de rosto para uso comercial.
9. Termos da licença do MiniMax H3 para o Brasil.
10. Qualidade real de boca e rosto de todos os abertos no **nosso** vídeo: só os testes T1 e T2 respondem.
11. Se o WaveSpeed roda os pesos completos ou uma versão acelerada. O T1 mede o serviço, não o peso cru.

**Páginas com "instruções para agentes" (ignoradas):** https://ltx.io/blog/open-source-lip-sync-models (mandava usar um endpoint de busca do site) e https://docs.runpod.io/serverless/pricing (instruções sobre reportar erros na documentação). Nenhuma foi seguida.

**Nenhum dado do dono foi enviado a serviço nenhum nesta pesquisa.** Só foram lidas páginas públicas.
