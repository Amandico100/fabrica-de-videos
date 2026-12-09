# R2 — Voz, conversão de voz, lip-sync, avatar e idiomas

**Data da pesquisa:** 2026-12-09
**Escopo:** TTS em PT-BR, conversão de voz (speech-to-speech), lip-sync, avatar dirigido por áudio, ASR/alinhamento, tradução para dublagem, preços ElevenLabs e caminhos de teste gratuitos.
**Método:** cada afirmação foi conferida hoje em fonte primária (repositório GitHub, model card do Hugging Face, página de preços) sempre que possível. Onde só encontrei fonte secundária ou nenhuma, está marcado **NÃO VERIFICADO**.

Convenções:

- **[V]** = verificado hoje em fonte primária (URL ao lado).
- **[S]** = só fonte secundária (blog, agregador, snippet de busca).
- **[NV]** = NÃO VERIFICADO (sem fonte, ou memória de treino sem confirmação hoje).

---

## 0. Resumo executivo

1. **Não existe hoje nenhum teste de escuta independente de PT-BR** comparando os modelos abertos. Procurei em fóruns, issues e artigos: os relatos de falantes nativos são poucos e esparsos. O ranking de TTS abaixo é uma **hipótese ordenada por evidência indireta** (checkpoint dedicado, licença, benchmark do próprio autor, manutenção) e precisa de um A/B de escuta antes de virar decisão. Os Spaces para isso estão na seção 9.
2. **Chatterbox foi aposentado.** O repositório oficial declara: "As of August 2026, Chatterbox is retired research and is no longer maintained". Os pesos continuam públicos sob MIT, incluindo o checkpoint dedicado `Chatterbox-Multilingual-pt-br`, mas sem correções futuras.
3. **Entraram modelos novos que a pesquisa anterior não tinha:** LongCat-Video-Avatar **1.6** (15/nov/2026), Kandinsky S2V 1.0 (out/2026), X-Dub da Kling (lip-sync, mar/2026), Fish Audio Drama 3 (out/2026), Higgs TTS 3 (jun/2026), MOSS-TTS v1.5 (mai/2026), Audio8-TTS-Realistic-Air (out-nov/2026), OmniVoice (abr/2026), IndexTTS-2.5 (ago/2026), Hy-MT2 (mai/2026).
4. **O custo da voz é irrelevante perto do custo do vídeo.** Fala self-hosted sai por centavos de real por minuto; ElevenLabs via API sai por cerca de R$ 0,44/min. Lip-sync por difusão custa de R$ 1 a mais de R$ 5 por minuto de vídeo. A escolha de voz deve ser feita por qualidade, não por preço.
5. **Ordem do pipeline depende de o tempo da fala mudar ou não.** Mesmo idioma com conversão de voz preserva o tempo original, então a boca transferida pelo motion-transfer já bate com o áudio. Com TTS novo ou outro idioma, a boca precisa ser regenerada a partir do áudio (seção 5).

---

## 1. TTS para português brasileiro

### 1.1 Tabela ranqueada (uso comercial permitido e cabe em RTX 5090 32 GB)

| # | Modelo | Licença | Tamanho / VRAM | Velocidade | PT-BR | Clonagem / Voice design | Riscos |
|---|---|---|---|---|---|---|---|
| 1 | **Chatterbox-Multilingual-pt-br** (ResembleAI) | MIT [V] | 500M; checkpoint 2,14 GB; VRAM não informada | não informada | **Checkpoint dedicado pt-BR** ("optimized for Portuguese as spoken in Brazil") [V] | Clonagem zero-shot; controle `exaggeration` / `cfg_weight`; sem voice design | Projeto **aposentado em ago/2026** [V]; marca d'água Perth em toda saída [V]; sem dados de treino documentados |
| 2 | **VoxCPM2** (OpenBMB) | Apache-2.0 [V] | 2B; ~8 GB [V] | RTF ~0,30 em RTX 4090; ~0,13 com Nano-vLLM [V] | "Portuguese" entre 30 idiomas; variante BR/PT não especificada [V] | Clonagem + **voice design por texto** + clonagem com instrução de estilo; saída 48 kHz [V] | Resultado varia entre execuções (autores sugerem 1 a 3 tentativas) [V]; sotaque BR vs PT **[NV]** |
| 3 | **Qwen3-TTS 1.7B** (Base + VoiceDesign) | Apache-2.0 [V] | 1,7B; VRAM não informada | ~1x tempo real em produção relatada [S] | Português entre 10 idiomas; WER 1,526 e SIM 0,817 em PT no benchmark do autor [V] | Clone em 3 s (Base); voice design por descrição (VoiceDesign) [V] | Relato de usuário brasileiro: "entonação plana, ritmo uniforme" [S]; sem tags de emoção |
| 4 | **MOSS-TTS v1.5** / Local-Transformer v1.5 (OpenMOSS) | Apache-2.0 [V] | 8B / 4B; llama.cpp cabe em 8 GB [V] | Realtime 1.7B: RTF 0,51 em L20 [V] | `pt` entre 31 idiomas [V] | Clonagem; voice design (MOSS-VoiceGenerator); **controle de duração por tokens**; pausas explícitas; IPA [V] | Modelo grande; nenhum relato PT-BR encontrado **[NV]** |
| 5 | **Audio8-TTS-Realistic-Air** (Edge0) | Apache-2.0 [V] | 0,6B; ~1,2 GB em BF16 [S] | não medida pelos autores [S] | `pt` entre 23 idiomas [V] | Clonagem zero-shot com transcrição da referência [S] | Muito novo (out-nov/2026); falhas conhecidas: repetição, omissão, parada precoce; limite de 2.048 posições de contexto [S] |

Fontes:

- Chatterbox: https://github.com/resemble-ai/chatterbox · https://huggingface.co/ResembleAI/Chatterbox-Multilingual-pt-br (criado 2026-04-22, modificado 2026-06-10, licença `mit` via API do HF)
- VoxCPM2: https://github.com/OpenBMB/VoxCPM · https://huggingface.co/openbmb/VoxCPM2 (modificado 2026-11-09; ~1,15 M downloads/mês)
- Qwen3-TTS: https://github.com/QwenLM/Qwen3-TTS · https://huggingface.co/Qwen/Qwen3-TTS-12Hz-1.7B-Base · https://huggingface.co/Qwen/Qwen3-TTS-12Hz-1.7B-VoiceDesign
- MOSS-TTS: https://github.com/OpenMOSS/MOSS-TTS
- Audio8: https://huggingface.co/Edge0/Audio8-TTS-Realistic-Air · https://explainx.ai/blog/edge0-audio8-tts-realistic-air-0-6b-open-voice-cloning-23-languages-apache-2-0-2026

**Por que essa ordem.** O Chatterbox pt-br é o único checkpoint do fornecedor original treinado especificamente para o dialeto brasileiro, com licença MIT e baixo custo de inferência; o risco é a falta de manutenção. VoxCPM2 é o melhor conjunto técnico mantido (48 kHz, voice design, clonagem controlável, LoRA com 5 a 10 minutos de áudio para adaptar sotaque) mas não declara a variante do português. Qwen3-TTS tem os melhores números próprios em PT, porém o único relato de produção em PT-BR é negativo quanto à prosódia.

### 1.2 Modelos com restrição de licença ou que não servem

| Modelo | Situação | Fonte |
|---|---|---|
| **Fish Audio Drama 3** (35B MoE, out/2026) | Topo do ranking open-weights da Artificial Analysis (Elo 1279) [V]. Fish Audio Community License v1.0: uso comercial gratuito **enquanto a receita anual for menor que US$ 500 mil**; proibido oferecer como serviço hospedado [V]. 83 idiomas; português não detalhado. Precisa de ~48 GB em FP8 [S], portanto **não cabe em uma RTX 5090**. | https://huggingface.co/fishaudio/drama-3 · https://huggingface.co/fishaudio/drama-3/resolve/main/LICENSE |
| **Higgs TTS 3 (4B)** (Boson AI, jun/2026) | Licença Research and Non-Commercial, **mas com "Creator Use Grant"**: criadores podem produzir e monetizar podcasts, vídeos e posts gratuitamente com crédito a "Boson AI's Higgs Audio"; hospedar como serviço ou embutir em produto exige licença [V]. Português na faixa "polida" (<5 WER) [V]. 21 tags de emoção. RTF 0,147 em H100 [V]. Vale revisão jurídica: uma fábrica de vídeos próprios pode se enquadrar no grant. | https://huggingface.co/bosonai/higgs-tts-3-4b |
| **Fish Audio S2 Pro** (5B, mar/2026) | Fish Audio Research License: só pesquisa e não comercial [V]. Português em Tier 2 [V]. | https://huggingface.co/fishaudio/s2-pro |
| **OmniVoice** (k2-fsa / Xiaomi, abr/2026) | Código Apache-2.0, **pesos CC-BY-NC** por causa dos dados de treino (Emilia) [V]. `pt` suportado [V]. RTF até 0,025. Voice design treinado só em chinês e inglês; numerais lidos dígito a dígito sem normalização [V]. | https://huggingface.co/k2-fsa/OmniVoice · https://github.com/k2-fsa/OmniVoice |
| **omnivoice-brpt-v15** (fine-tune comunitário PT-BR) | Marcado Apache-2.0, mas deriva de pesos CC-BY-NC: **risco de licença**. 40 locutores; WER 0,040 em 20 frases; "experimental" [V]. | https://huggingface.co/edwixx/omnivoice-brpt-v15 |
| **Voxtral TTS** (Mistral, mar/2026) | CC BY-NC 4.0; pesos abertos limitados a 20 vozes fixas, clonagem só pela API [S]. | https://huggingface.co/mistralai/Voxtral-4B-TTS-2603 · https://mistral.ai/news/voxtral-tts |
| **F5-TTS-pt-br** (firstpixel) | CC-BY-NC-4.0; o próprio card diz "preliminary test"; discussão aberta "Pronuncia errada" e sugestão de vírgulas quando perde palavras [S]. | https://huggingface.co/firstpixel/F5-TTS-pt-br |
| **IndexTTS-2.5** (bilibili, ago/2026) | **Sem português** (chinês, inglês, japonês, espanhol, árabe); licença bilibili, uso comercial sob contato [V]. Útil depois para espanhol: tem `duration_factor` 0,5x a 2,0x. | https://github.com/index-tts/index-tts |
| **CosyVoice 3** (Fun-CosyVoice3-0.5B-2512) | Apache-2.0, mas **português não está nos 9 idiomas** [S]. | https://github.com/FunAudioLLM/CosyVoice |
| **Breeze TTS 2** | Só inglês e chinês; pesos não comerciais [S]. | https://huggingface.co/BreezeBlue/Breeze-TTS-2 |
| **XTTS v2** | Elo 915, penúltimo grupo do ranking [V]; licença CPML não comercial **[NV]**. Superado. | https://artificialanalysis.ai/text-to-speech/leaderboard/open-weights |
| Kyutai, Orpheus | Não pesquisados em profundidade nesta rodada **[NV]**. | — |

Ranking open-weights da Artificial Analysis (arena majoritariamente em inglês, lido hoje): Drama 3 (1279) > Breeze TTS 2 (1227) > Ming-3.0-tts (1175) > S2 Pro (1103) ≈ Step Audio EditX (1099) ≈ Voxtral TTS (1096) > Kokoro (1058) > Higgs V3 (1032) > Chatterbox (1022) > Zonos (1000) > OpenVoice v2 (955) > XTTS v2 (915). Fonte: https://artificialanalysis.ai/text-to-speech/leaderboard/open-weights

### 1.3 O que falantes nativos de PT-BR relatam

Evidência encontrada (pouca):

- **Qwen3-TTS em produção, autor brasileiro (Fabio Akita, abr/2026):** "Flat intonation, uniform rhythm"; em trechos longos "you can feel it's a machine talking"; termos em inglês (MCP, RAG, GPT-5) saem com sotaque brasileiro; velocidade ~1x tempo real com cold start de 5 a 15 min no RunPod. Conclusão dele: "In practice, Qwen3 doesn't even beat ElevenLabs' v2 model". [S] https://akitaonrails.com/en/2026/04/09/how-elevenlabs-was-not-killed-by-qwen3-tts/
- **ElevenLabs v3 também falha:** no mesmo relato, um bloco de ~1.500 caracteres gerou 9 minutos de áudio em vez de 90 s. Mitigação usada: blocos de até 700 caracteres, `stability` 0,9 e rejeitar saída maior que 1,8x a duração esperada. URLs e hashes derrubam a velocidade de ~16 para ~9 caracteres/s. [S]
- **Chatterbox:** existe a discussão "Some phonemes are wrong in Portuguese" (#34) no repo principal (só o título foi lido) [S]. O README avisa que, se o idioma do áudio de referência diferir do idioma alvo, o sotaque da referência vaza; mitigação `cfg_weight=0` [V]. https://huggingface.co/ResembleAI/chatterbox/discussions
- **Artigo STIL 2026** (avaliação de TTS em PT-BR, XTTS-v2 vs ElevenLabs): modelos neurais ficam abaixo em vozes infantis, prosódia emocional e fonemas sublexicais [S; o PDF não pôde ser lido]. https://aclanthology.org/2026.stil-1.29.pdf
- **Vazamento de sotaque de Portugal, tonicidade errada, números e marcas:** **não encontrei relato verificável** para VoxCPM2, Qwen3-TTS, MOSS-TTS ou Audio8. **[NV]** O risco estrutural existe: todos usam o código genérico `pt`, sem variante regional. Só o Chatterbox separa `pt-br` de `pt-pt`.

Mitigações recomendadas independentemente do modelo:

1. Áudio de referência sempre em PT-BR nativo (5 a 15 s, limpo), com a transcrição exata quando o modelo aceita.
2. Normalização de texto antes do TTS: números, datas, moeda e siglas por extenso; marcas e estrangeirismos com grafia fonética em um dicionário próprio.
3. Blocos curtos (até ~700 caracteres) e checagem automática: ASR de volta (WER) mais limite de duração esperada.
4. Se o sotaque escorregar, LoRA no VoxCPM2 com 5 a 10 minutos de áudio PT-BR.

---

## 2. Conversão de voz (speech-to-speech) preservando a atuação original

| # | Modelo | Licença | Como funciona | Qualidade / artefatos | Observações |
|---|---|---|---|---|---|
| 1 | **Chatterbox VC** (`ChatterboxVC`) | MIT [V] | Zero-shot: áudio fonte + áudio de referência da voz alvo; saída 24 kHz [S] | Mantém tempo, ritmo e entonação da fonte; não acrescenta emoção [S] | Mesmo repo aposentado; marca d'água Perth. `example_vc.py` confirmado hoje [V] |
| 2 | **Seed-VC** (v1 offline / v1 44,1 kHz / v2) | **GPL-3.0** [V] | Zero-shot com referência de 1 a 30 s; fine-tune a partir de 1 enunciado (100 passos, ~2 min em T4) [V] | Autor reporta similaridade de locutor maior que RVCv2 e DNSMOS um pouco menor [S]; v2 tem `--convert-style` para sotaque/emoção, desligável [V] | **Repositório arquivado em 21/nov/2025** [V]. GPL só pesa se o código for distribuído |
| 3 | **RVC v2** | MIT [V] | Treina um modelo por voz (≥10 min de áudio limpo) [V] | Prosódia vem da fonte (F0 extraído por RMVPE); risco de timbre metálico com overtraining [S] | Bom para personagem fixo: treinar uma vez com 10 a 30 min gerados pelo próprio TTS |
| 4 | **OpenVoice v2** (MyShell) | MIT **[NV]** | Conversor de "tone color" zero-shot | Elo 955 na arena TTS [V]; similaridade inferior **[NV]** | Reserva |
| — | MeanVC2 (ASLP-lab) | Apache-2.0 [V] | Streaming, 18M parâmetros | Saída **16 kHz**, treinado em inglês e chinês [V] | Não serve para qualidade final |
| — | Vevo2 (Amphion) | **CC-BY-NC-ND-4.0** [V] | VC com estilo preservado ou convertido | — | Licença bloqueia uso comercial |

Fontes: https://raw.githubusercontent.com/resemble-ai/chatterbox/master/example_vc.py · https://github.com/Plachtaa/seed-vc · https://github.com/RVC-Project/Retrieval-based-Voice-Conversion-WebUI · https://huggingface.co/ASLP-lab/MeanVC2 · https://huggingface.co/RMSnow/Vevo2 · https://arxiv.org/pdf/2508.04996 (REF-VC, comparação de prosódia com Seed-VC)

**Qualidade em PT-BR: [NV].** Não encontrei nenhuma avaliação de conversão de voz em português. Esses modelos operam sobre representações de conteúdo (HuBERT, Whisper, ContentVec, tokens S3) e tendem a ser agnósticos de idioma, mas isso é inferência minha, não medição.

**Referência paga:** ElevenLabs Voice Changer a US$ 0,12/min (seção 8).

**Recomendação.** Testar Chatterbox VC e Seed-VC v1 (modelo offline e o de 44,1 kHz com F0) nos mesmos 5 clipes reais, contra o Voice Changer da ElevenLabs. Se o personagem for fixo e a qualidade zero-shot não bastar, treinar um RVC com áudio sintético do próprio personagem. A conversão mantém a duração original, o que simplifica muito o lip-sync (seção 5).

---

## 3. Lip-sync para re-dublar vídeo existente (720p a 1080p vertical)

| # | Modelo | Licença | Resolução da face / VRAM | Velocidade (RTX 5090 quando houver) | Pontos fortes | Problemas conhecidos |
|---|---|---|---|---|---|---|
| 1 | **LatentSync 1.6** (ByteDance) | Código Apache-2.0 [V]; pesos `openrail++` [V] | 512×512; mínimo 18 GB [V] | ~81 s para 121 frames; 2,4 min para 241 frames [S] | Altera só a região da boca; 1.6 foi retreinado em 512 para corrigir dentes e lábios borrados da 1.5 [V] | Distorceu o rosto em personagem estilizado [S]; tremor causado pelo recorte por frame, corrigível suavizando landmarks [S]; `guidance_scale` alto gera jitter [V]. Usa InsightFace para landmarks [V]: **os modelos InsightFace são de uso não comercial [NV]** |
| 2 | **InfiniteTalk (V2V)** (MeiGen-AI) | Apache-2.0 [V] | 480p / 720p; base Wan2.1-I2V-14B [V] | mediana 11,4 min por clipe em 720p; 4,8 min em 480p [S] | Maior nota de sincronia no teste prático (5,68 a 6,07 SyncNet) [S]; regenera cabeça, corpo e expressão; V2V sem limite de duração [V] | Move a boca em silêncio (9 a 20% dos frames) e inventa movimento/objetos [S]; movimento de câmera não é idêntico ao original [V]; LoRA FusionX reduz identidade e aumenta desvio de cor após 1 min [V] |
| 3 | **X-Dub** (Kling AI Research, ICML 2026) | Apache-2.0 [V] | recorte 512×512 colado de volta; ~21 GB; base Wan2.2-TI2V-5B [V] | "~2x mais lento" sem aceleração [V] | Sem máscara; generaliza para cartoon e animais [V] | Flicker ocasional; deriva de identidade/cor; ~2% de casos com frames ruidosos; **só uma pessoa**; perde o rosto em movimento rápido de cabeça [V] |
| 4 | **MuseTalk 1.5** (Tencent Lyra Lab) | Código MIT; pesos "for any purpose, even commercially" [V] | **256×256**; roda em 4 GB [V] | 30 fps+ em V100 (tempo real) [V] | Barato e rápido; bom para rascunho | README admite: "mustache, lip shape and color" não preservados e jitter por geração frame a frame [V]. Dependências com licença própria: DWPose, S3FD, face-parsing, SyncNet [V] |

Fontes: https://github.com/bytedance/LatentSync · https://huggingface.co/ByteDance/LatentSync-1.6 · https://github.com/MeiGen-AI/InfiniteTalk · https://github.com/KlingAIResearch/X-Dub · https://huggingface.co/KlingTeam/X-Dub · https://github.com/TMElyralab/MuseTalk · teste prático em RTX 5090: https://optracloud.com/self-hosted-animated-pilot-pass-2-references-chant-lip-sync/

Alternativas dirigidas por áudio que também servem para "dublar":

- **Wan2.2-S2V-14B** (Apache-2.0): aceita `--pose_video`, ou seja, segue a pose de um vídeo e sincroniza com o áudio [V]. O README oficial fala em "at least 80GB VRAM" em GPU única [V], mas o teste prático rodou em RTX 5090 a ~4,2 min por clipe 720p [S]. Mantém a composição e a boca fechada em silêncio; perfil e ângulos extremos têm rastreio de boca fraco [S]. https://github.com/Wan-Video/Wan2.2
- **HuMo 17B** (ByteDance): poucos artefatos de dentes [S], mas limitado a 97 frames (3,9 s) por geração; 5,3 a 5,6 min por 97 frames em RTX 5090, usando 27 de 32 GB em 193 frames [S]. https://github.com/Phantom-video/HuMo
- **MultiTalk, OmniAvatar, EchoMimicV3, Hallo:** não reavaliados; InfiniteTalk reporta Sync-C 8,34 contra 8,13 do MultiTalk no próprio artigo [S]. Licença e VRAM **[NV]**.

**Dentes, barba, perfil e oclusão.** Não há benchmark independente. O que está documentado: MuseTalk perde bigode e forma do lábio (ruim para barba); LatentSync 1.6 melhora dentes mas pode deformar o rosto; modelos Wan têm boca fraca em perfil; oclusão (mão, microfone) é ponto fraco geral e X-Dub perde o rosto em movimento rápido. Em 1080p vertical com close, a face passa de 512 px e o recorte reescalado fica mais macio que o resto do quadro; planeje um passo de restauração facial e confira a licença dele **[NV]**.

**Recomendação.** LatentSync 1.6 como passe padrão de boca (barato e local), X-Dub como segunda opção a testar, InfiniteTalk V2V quando o passe de boca deformar ou quando for preciso refazer expressão e cabeça, MuseTalk só para pré-visualização. Antes de uso comercial, trocar ou licenciar o detector de face do LatentSync.

---

## 4. Avatar dirigido por áudio para tomadas longas (minutos)

| # | Modelo | Licença | Longa duração | Notas |
|---|---|---|---|---|
| 1 | **LongCat-Video-Avatar 1.6** (Meituan, 15/nov/2026) | MIT nos pesos (não concede marcas nem patentes) [V] | Model card afirma vídeos "exceeding 10 minutes" com menos acúmulo de erro (pós-treino por RL, rollouts longos) [V] | 8 passos (4 DMD + 4 OPSD); encoder Whisper-large-v3; INT8 e FP8 opcionais; 480p/720p; base de 13,6B [V]. **VRAM não informada: caber em 32 GB é [NV].** A página do projeto diz que o conteúdo demonstrado é "for academic use only" [V] |
| 2 | **InfiniteTalk** | Apache-2.0 [V] | I2V bom até ~1 min, depois desvio de cor; V2V sem limite [V] | Truque documentado: transformar a imagem em um vídeo curto com zoom/pan e usar V2V |
| 3 | **Wan2.2-S2V-14B** | Apache-2.0 [V] | Encadeia janelas; comprimento segue o áudio [V] | Mais barato em GPU que InfiniteTalk no teste (176 contra 433 GPU-min no mesmo filme) [S] |
| 4 | **Kandinsky S2V 1.0** (out/2026) | MIT (código e checkpoints, segundo o abstract) [V] | "long-form 25 FPS" [V] | Lite 2B e Pro 21B; versão destilada em 16 passos (5,4x mais rápida). Treinado com legendas em inglês e russo. Memória ~46 a 57 GiB citada em página de terceiros **[NV]** |

Fontes: https://github.com/meituan-longcat/LongCat-Video · https://huggingface.co/meituan-longcat/LongCat-Video-Avatar-1.6 · https://meigen-ai.github.io/LongCat-Video-Avatar-1.6-Page/ · https://arxiv.org/abs/2610.19290 · https://github.com/kandinskylab/kandinsky-s2v

O model card do LongCat 1.6 avisa que o desempenho "may vary across languages". Sincronia labial em português não foi avaliada por ninguém que eu tenha encontrado **[NV]**.

---

## 5. Ordem do pipeline: motion-transfer + lip-sync, ou vídeo dirigido por áudio desde o início?

O que os praticantes relatam:

- **Wan2.2-Animate copia a boca do vídeo original**, não do áudio. O workflow público de troca de personagem usa keypoints do corpo e recortes da face por frame para a articulação labial; o áudio só é remixado no final [S]. https://www.runcomfy.com/comfyui-workflows/wan-2-2-animate-swap-characters-lip-sync-workflow-comfyui
- **Cineasta que testou Wan 2.2 Animate:** rostos deformam em relação à referência, planos abertos quebram, e ele recorreu ao **InfiniteTalk para lip-sync** quando o Wan "derreteu" o rosto. Conclusão dele: ingrediente poderoso, não pipeline completo [S; artigo de 2025]. https://www.vp-land.com/stories/filmmaker-stress-tests-wan-2-2-animate
- **Piloto self-hosted em RTX 5090 (set/2026):** o passe de pós-processamento (LatentSync 1.6) foi descartado por deformar o rosto; modelos dirigidos por áudio venceram. InfiniteTalk teve a maior sincronia mas mexe a boca no silêncio e inventa movimento; Wan2.2-S2V foi o escolhido por manter a composição. Lição deles: grande parte da "boca mexendo na pausa" era silêncio mal cortado no áudio de entrada [S]. Ressalva: era personagem animado estilizado, não talking-head realista.

**Recomendação (parte inferência minha, a validar):**

| Caso | Ordem recomendada | Motivo |
|---|---|---|
| **A. Mesmo idioma, voz trocada por conversão de voz** | 1) motion-transfer do personagem com o vídeo original; 2) converter a voz; 3) medir sincronia (SyncNet) e só aplicar passe de boca nos trechos ruins | A conversão preserva a duração e os fonemas. A boca transferida do original já corresponde ao áudio novo. Menos passes generativos, menos degradação |
| **B. TTS novo ou outro idioma** | 1) motion-transfer para corpo/cabeça/cena; 2) regenerar a boca a partir do áudio: LatentSync/X-Dub (barato, só boca) ou InfiniteTalk V2V (caro, refaz expressão) | O tempo da fala muda; a boca original não serve |
| **C. Alternativa "tudo de uma vez"** | Wan2.2-S2V com `--pose_video` (pose do original + áudio novo) ou LongCat 1.6 a partir de imagem | Evita dois passes, mas perde fidelidade ao movimento original e tem menos controle |

Em todos os casos: cortar o silêncio do áudio com precisão e alinhar a duração do áudio dublado ao vídeo antes de gerar.

---

## 6. ASR, timestamps por palavra e diarização

| Opção | Licença | Idiomas | Timestamps por palavra | Custo |
|---|---|---|---|---|
| **Qwen3-ASR-1.7B + Qwen3-ForcedAligner-0.6B** | Apache-2.0 [V] | ASR: 30 idiomas incluindo português. Aligner: 11 idiomas incluindo **português, espanhol e inglês**; até 5 min de fala [V] | Erro médio 42,9 ms contra 133,2 ms do WhisperX e 129,8 ms do NFA (teste dos autores) [V] | VRAM e CPU não informados [V]. Versão 0.6B para máquinas fracas |
| **faster-whisper large-v3-turbo + WhisperX** | MIT / BSD **[NV]** | ~100 idiomas | Alinhamento forçado com wav2vec2 por idioma [S] | Roda em CPU para clipes curtos **[NV: sem número medido hoje]** |
| **NVIDIA Parakeet-TDT-0.6b-v3** | **[NV]** | 25 idiomas europeus, com timestamps nativos [S] | ~83 a 95 ms de erro médio (fonte de terceiros) [S] | Card avisa que o treino usou **português europeu** [S] |
| **pyannote speaker-diarization-community-1** | CC-BY-4.0, acesso com aceite de termos no HF [S] | independente de idioma | — | CPU por padrão; ~31 s por hora de áudio em hardware não especificado [S] |
| **ElevenLabs Scribe** (pago, referência) | — | — | sim | US$ 0,20 por **hora** [V] |

Qwen3-ASR-1.7B contra Whisper-large-v3 em WER multilíngue (autores): MLS 8,55 vs 8,62; CommonVoice 9,18 vs 10,77; Fleurs 4,90 vs 5,27 [V]. Não há WER só de português.

Fontes: https://github.com/QwenLM/Qwen3-ASR · https://github.com/m-bain/whisperx · https://huggingface.co/pyannote/speaker-diarization-community-1 · https://elevenlabs.io/pricing/api

**Recomendação.** Qwen3-ASR-1.7B + ForcedAligner como padrão (clipes de 30 s a 5 min cabem exatamente no limite do aligner). faster-whisper turbo + WhisperX como plano B em CPU. Para talking-head de um locutor só, a diarização é dispensável; ligar o pyannote apenas quando houver mais de uma voz.

---

## 7. Tradução para dublagem com controle de duração (isocronia)

- **Hy-MT2-7B** (Tencent, 21/mai/2026): Apache-2.0 no card [V]; português, espanhol, inglês e francês listados [V]; suporta terminologia, contexto, estilo e preservação de formato; **sem controle de comprimento** [V]. Família 1.8B / 7B / 30B-A3B. https://huggingface.co/tencent/Hy-MT2-7B
- **TranslateGemma** (Google, jan/2026): 4B / 12B / 27B; licença Gemma (não é open source clássico) [V]; 55 idiomas; aceita códigos regionais no formato `xx-YY` (a página não confirma `pt-BR` explicitamente) [V]; contexto de 2K tokens [V]. https://huggingface.co/google/translategemma-12b-it
- **Literatura:** tradução baseada em duração com LLM (prever contagem de fonemas alvo a partir da duração da fala e ajustar iterativamente) funciona sem ajuste por idioma [S] https://aclanthology.org/2025.emnlp-demos.37 . Outro trabalho mostra que só prompt não basta, porque o LLM não "sente" duração de fala [S] https://arxiv.org/html/2508.08550

**Recomendação.** Usar um LLM de fronteira com laço fechado, não um modelo de tradução dedicado:

1. Para cada segmento do ASR, passar ao LLM: texto fonte, duração em segundos, alvo de sílabas/caracteres, glossário e contexto dos segmentos vizinhos.
2. Sintetizar, **medir a duração real** do áudio e, se sair da faixa de ±8 a 10%, pedir reescrita mais curta ou mais longa (2 a 3 iterações).
3. Fechar a diferença residual com time-stretch leve ou com controle de duração do TTS (MOSS-TTS por tokens; IndexTTS-2.5 `duration_factor` para espanhol/inglês).

O custo de LLM por minuto de fala é de poucos milhares de tokens, desprezível frente ao vídeo. Hy-MT2-7B fica como alternativa offline ou primeiro rascunho.

---

## 8. ElevenLabs como régua: preços atuais e custo por minuto

Lido hoje em https://elevenlabs.io/pricing/api e https://elevenlabs.io/pricing

### 8.1 Preços de API [V]

| Produto | Preço |
|---|---|
| TTS Eleven v4, v3, Multilingual v2 | US$ 0,08 por 1.000 caracteres |
| TTS v4 Turbo, v3 Conversational, Flash/Turbo | US$ 0,04 por 1.000 caracteres |
| Voice Changer (speech-to-speech) | US$ 0,12 por minuto |
| Voice Isolator | US$ 0,12 por minuto |
| Dubbing v1 | US$ 0,33/min com marca d'água; US$ 0,50/min sem |
| Dubbing v2 | US$ 2,20 por minuto |
| Speech-to-text Scribe (batch) | US$ 0,20 por hora |
| Voice Design | **preço não listado** nas páginas [NV]; incluído no plano Free segundo a página de planos |

### 8.2 Planos

| Plano | Preço/mês | Página de API: caracteres TTS v4 | Página de planos: créditos |
|---|---|---|---|
| Free | US$ 0 | 10.000 | 10 mil (~10 min) |
| **Starter** | **US$ 6** (1º mês US$ 1) | 75.000 | 30 mil (~30 min) |
| Creator | US$ 22 | 275.000 | 121 mil |
| Pro | US$ 99 | 1.238.000 | 600 mil |
| Scale | US$ 299 | 3.738.000 | 1,8 M |
| Business | US$ 990 | 12.375.000 | 6 M |

**Atenção:** as duas páginas dão franquias diferentes para o mesmo preço (75 mil caracteres contra 30 mil créditos no Starter). Parecem ser duas tabelas de cobrança distintas (API e plataforma criativa). Confirmar no painel da conta qual se aplica à chave existente. **[NV]**

**Starter (menor plano pago) inclui** [V]: licença comercial, clonagem instantânea de voz, Dubbing Studio, 20 projetos no Studio, 10 vozes customizadas, concorrência 3, áudio 128 kbps 44,1 kHz. Clonagem profissional só a partir do Creator. A página de API também lista no Starter: 30 h de Scribe, 50 min de Voice Changer/Isolator e 18 min de Dubbing v1 com marca d'água.

### 8.3 Custo por minuto de fala

Premissas: câmbio **US$ 1 = R$ 5,73** (open.er-api.com, 09/dez/2026); ~960 caracteres por minuto de fala (16 caracteres/s medidos no relato de produção com v3); RTX 5090 a **US$ 0,70/h** (mediana on-demand ~US$ 0,72 em 03/dez/2026; faixa US$ 0,29 a 1,39) — https://getdeploying.com/gpus/nvidia-rtx-5090 , https://www.runpod.io/gpu-models/rtx-5090

| Item | US$/min | R$/min | Base |
|---|---|---|---|
| ElevenLabs TTS v3/v4 via API | 0,077 | **0,44** | 960 caracteres × US$ 0,08/1k |
| ElevenLabs TTS Flash/Turbo via API | 0,038 | 0,22 | US$ 0,04/1k |
| ElevenLabs plano Starter (plataforma) | 0,20 | 1,15 | US$ 6 / 30 min; minuto extra ~US$ 0,20 |
| ElevenLabs Voice Changer | 0,12 | 0,69 | tabela |
| ElevenLabs Dubbing v1 sem marca d'água | 0,50 | 2,87 | tabela |
| ElevenLabs Dubbing v2 | 2,20 | 12,61 | tabela |
| **TTS self-hosted** (RTF 0,3, 1 tomada) | 0,0035 | **0,02** | cálculo |
| TTS self-hosted com 3 tomadas + ociosidade (×5) | ~0,018 | ~0,10 | estimativa |
| TTS self-hosted a 1x tempo real (Qwen3 relatado) | 0,012 | 0,07 | cálculo |
| Lip-sync LatentSync 1.6 | ~0,18 a 0,20 | ~1,00 a 1,12 | 15 a 17 s de GPU por segundo de vídeo, assumindo 25 fps |
| HuMo 17B | ~0,98 | ~5,6 | 97 frames em ~5,45 min |
| InfiniteTalk 720p | não calculável | **[NV]** | duração dos clipes do teste não informada |

Referência cruzada: o relato de produção cita ~US$ 0,08 de GPU por episódio com Qwen3 contra ~US$ 2,70 em créditos ElevenLabs (cerca de 30x) [S].

**Leitura.** Voz self-hosted é 4 a 20 vezes mais barata que a API da ElevenLabs, mas a diferença absoluta é de ~R$ 0,30 a 0,40 por minuto. Mil minutos por mês na API custam ~US$ 77. O gasto real está no vídeo. Se a ElevenLabs soar melhor em PT-BR no A/B, usá-la para a voz final é financeiramente razoável.

---

## 9. Como testar vozes PT-BR hoje sem custo

Spaces do Hugging Face confirmados **RUNNING** hoje pela API do HF (todos Gradio; chamar com `gradio_client.Client("<id>")` e inspecionar `client.view_api()`, pois não conferi os nomes dos endpoints):

| Modelo | Space | Hardware |
|---|---|---|
| Chatterbox pt-BR | https://huggingface.co/spaces/ResembleAI/Chatterbox-Multilingual-TTS-pt-br | ZeroGPU |
| Chatterbox Multilingual V3 | https://huggingface.co/spaces/ResembleAI/Chatterbox-Multilingual-TTS | ZeroGPU |
| VoxCPM2 | https://huggingface.co/spaces/openbmb/VoxCPM-Demo | cpu-basic (lento) |
| Qwen3-TTS | https://huggingface.co/spaces/Qwen/Qwen3-TTS | ZeroGPU |
| MOSS-TTS | https://huggingface.co/spaces/OpenMOSS-Team/MOSS-TTS | ZeroGPU |
| MOSS-VoiceGenerator (voice design) | https://huggingface.co/spaces/OpenMOSS-Team/MOSS-VoiceGenerator | cpu-basic |
| Audio8-TTS-Realistic-Air | https://huggingface.co/spaces/Edge0/Audio8-TTS-Realistic-Air | ZeroGPU |
| OmniVoice (não comercial) | https://huggingface.co/spaces/k2-fsa/OmniVoice | ZeroGPU |
| Higgs TTS 3 (não comercial + grant de criador) | https://huggingface.co/spaces/multimodalart/higgs-audio-v3-tts | ZeroGPU |
| Fish Drama 3 (teto de qualidade) | https://huggingface.co/spaces/fishaudio/Drama-3 | ZeroGPU |
| Seed-VC (conversão de voz) | https://huggingface.co/spaces/Plachta/Seed-VC | ZeroGPU |
| LatentSync (lip-sync) | https://huggingface.co/spaces/fffiloni/LatentSync | ZeroGPU |

Fora do ar: `TMElyralab/MuseTalk` está em RUNTIME_ERROR.

Outros caminhos gratuitos:

- **ElevenLabs Free** [V]: 10 mil créditos/mês (~10 min), Voice Design incluído; pela página de API, também 8,3 min de Voice Changer e 2,53 min de Dubbing v1 com marca d'água. Sem licença comercial. Suficiente para gerar as amostras de referência do A/B.
- **OmniVoice no Colab**: https://colab.research.google.com/github/k2-fsa/OmniVoice/blob/master/docs/OmniVoice.ipynb
- Cotas do ZeroGPU para contas gratuitas são limitadas por dia; o valor exato não foi conferido **[NV]**.

**Protocolo de A/B sugerido.** 10 frases fixas cobrindo: números e moeda, datas, siglas, marcas estrangeiras, palavras com tonicidade ambígua (por exemplo "público/publico", "sábia/sabia/sabiá"), pergunta, exclamação e uma frase longa. Mesma referência de voz PT-BR para todos. Avaliação cega por 3 falantes nativos em naturalidade, sotaque e erros; ASR de volta para WER. Incluir ElevenLabs v3/v4 como régua.

---

## 10. Riscos principais

1. **Qualidade real em PT-BR é desconhecida** para todos os modelos abertos; o único relato de produção (Qwen3) é desfavorável. Decidir só após A/B.
2. **Chatterbox aposentado e Seed-VC arquivado:** os dois candidatos mais diretos para voz e conversão não terão correções. Fixar versões e guardar cópia dos pesos.
3. **Licenças escondidas nas dependências:** pesos `openrail++` e InsightFace no LatentSync; DWPose/S3FD no MuseTalk; fine-tunes "Apache" derivados de pesos CC-BY-NC (omnivoice-brpt). Os melhores TTS do ranking (Drama 3, Higgs 3, S2 Pro) têm restrição comercial.
4. **Marca d'água Perth** em toda saída do Chatterbox; avaliar se interfere em plataformas.
5. **Lip-sync em close 1080p, barba, perfil e oclusão** continuam frágeis em todos os modelos abertos; prever revisão humana e fallback.
6. **VRAM:** LongCat 1.6, Kandinsky S2V Pro e Wan2.2-S2V não têm requisito oficial compatível com 32 GB documentado; depender de quantização comunitária.
7. **Alucinação e duração descontrolada** em blocos longos (visto até na ElevenLabs v3): blocos curtos e validação automática são obrigatórios.
8. **Consentimento e uso de voz:** clonar voz de terceiros sem autorização é vedado pelas licenças e traz risco legal; usar voz desenhada ou voz própria licenciada.

---

## 11. Hipóteses da pesquisa anterior: situação

| Hipótese | Situação |
|---|---|
| Chatterbox-Multilingual-pt-br | Existe, MIT [V]; **projeto aposentado em ago/2026** |
| VoxCPM2 | Existe, Apache-2.0, português incluído [V] |
| Qwen3-TTS VoiceDesign/Base | Existe, Apache-2.0, português incluído [V] |
| Fish Audio S2 Pro (licença restrita) | Confirmado [V]; já há sucessor Drama 3 com licença comunitária |
| MuseTalk 1.5 | Existe; nenhuma versão mais nova [V] |
| LatentSync 1.6 | Existe; nenhuma versão mais nova [V] |
| LongCat-Video-Avatar-1.5 | Existe; **já saiu a 1.6** (15/nov/2026) [V] |
| InfiniteTalk | Existe, Apache-2.0 [V] |
| Qwen3-ASR-1.7B + ForcedAligner | Existe, Apache-2.0, PT/ES/EN no aligner [V] |
| Whisper large-v3/turbo | Não reconferido hoje **[NV]** |
| pyannote community-1 | Existe, CC-BY-4.0 [S] |
| Hy-MT2-7B | Existe, Apache-2.0 [V] |
| TranslateGemma | Existe, licença Gemma [V] |
