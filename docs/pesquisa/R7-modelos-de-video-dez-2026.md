# R7 — Modelos de vídeo para "modelar" vídeos (conferência de 2026-12-10)

Pesquisa feita na web em 2026-12-10. Cada fato traz **[conferido em <url>]** quando li a página, **[busca]** quando veio só do resumo de uma busca (fonte secundária) ou **[incerto]** quando não achei confirmação. Preços de páginas de fornecedores mudam; conferir de novo antes de gastar.

## 0. Resumo em 6 linhas

1. **Achado novo e importante:** o **JoyAI-Video-Edit 1.1** (JD.com) é aberto (Apache 2.0), lançado em 2026-11-09, e troca personagem por imagem de referência mantendo o movimento do vídeo original. Edita em fluxo contínuo, pedaço a pedaço, então serve para vídeo longo. Roda numa RTX 5090 de 32 GB. Ainda **não está em nenhuma API por chamada**: para testar é preciso alugar GPU, o que custa dinheiro e pede aviso antes.
2. **Wan-Animate-2 continua sem modo de troca dentro da cena** (a decisão antiga continua valendo). Ele só anima a imagem de referência.
3. **Alerta para o catálogo:** a página do fal diz que o endpoint `fal-ai/wan/v2.2-14b/animate/replace` **será removido em 2027-01-04**. O WaveSpeed continua oferecendo Wan 2.2 Animate e SCAIL-2 (os dois com modo replace) a US$ 0,04/s em 480p e US$ 0,08/s em 720p, com até 120 s.
4. **"Happy Magic" não existe com esse nome.** Os mais parecidos: **HappyHorse 1.0 Video Edit** (Alibaba, fechado, edição por instrução com até 5 referências) e **HappyWan** (Alibaba, fechado, editor com até 50 referências). Do lado "Magic", existe o **Magic Hour Character Replace** (produto pago construído sobre Wan-Animate).
5. **MAGI-2 (Sand AI)** gera vídeo do zero com som. Não edita vídeo existente e não serve para nós. Só a versão "Preview" tem pesos (Apache 2.0, 8 GPUs Hopper).
6. Recomendação: **campeão aberto = Wan2.2-Animate-14B (replace) no WaveSpeed**; **candidato forte novo = JoyAI-Video-Edit 1.1** (teste em GPU alugada, com teto); manter SCAIL-2; réguas pagas = MiniMax H3 Max Recast e HappyHorse/HappyWan.

## 1. Tabela dos cinco nomes

| Nome pedido | O que é de fato | Aberto? Licença | Serve para nós? | Onde roda e preço | Nota |
|---|---|---|---|---|---|
| "JoyAI video edit 1.1" | **JoyAI-Video-Edit-1.1**, da JD.com, 2026-11-09. Edição de vídeo por instrução, em tempo real, e troca de personagem por imagem de referência mantendo o movimento | Sim, Apache 2.0 (código e pesos; uso comercial permitido pela Apache) | Sim: personagem, roupa, objeto e cenário. Feito para vídeo longo | Só código local e um Space de demonstração no HF. Nenhum provedor por chamada. RTX 5090 32 GB: 840×480 a 24 qps | **75** |
| "Wan Animate 2" | **Wan-Animate-2** (Alibaba Wan), 2026-08-07. Anima a imagem de referência com o movimento de um vídeo; controle de câmera por texto | Sim, Apache 2.0 | Só (e) manter movimento. **Não troca dentro da cena** | Local: padrão pensado para 8× A800; 480p testado em 2× A800. API por chamada: não achei | **35** |
| "Wan 2.2 Animate" | **Wan2.2-Animate-14B**, 2025-09-19, modos animate e **replace** | Sim, Apache 2.0 | Sim para (a) personagem; (b) roupa vem junto com a referência; não troca objeto nem cenário | WaveSpeed US$ 0,04/s (480p) e 0,08/s (720p), até 120 s; fal US$ 0,04 a 0,08/s, **sai do ar em 2027-01-04**; Replicate sem preço na página | **80** |
| "Happy Magic" | Não existe. Mais parecidos: **HappyHorse 1.0 Video Edit** (Alibaba) e **HappyWan edit-video** (Alibaba) | HappyHorse: pesos **não confirmados** (fontes se contradizem). HappyWan: fechado | Sim, como régua paga: instrução + referências; troca rosto, roupa, objeto, estilo; pode manter o áudio | fal HappyHorse: US$ 0,14/s em 720p (a página também mostra 0,28/s, contando entrada e saída); entrada de 3 a 60 s, saída limitada a 15 s. fal HappyWan: US$ 0,05/0,10/0,20 por s (480/720/1080p), até 45 s, até 50 imagens | **60** |
| "MAGI-2" | **MAGI-2** da Sand AI. A Preview (114B MoE) saiu em 2026-08-05; a versão completa (cerca de 480B) saiu em 2026-11-24. Gera do zero, de texto ou imagem, com som | Preview: Apache 2.0, cerca de 307 GB, 8 GPUs Hopper. Completo: só API | **Não**: não edita vídeo existente; máximo de 10 s | Só a API da Sand AI e revendas; preço não conferido | **10** |

## 2. Detalhe por nome

### 2.1 JoyAI-Video-Edit 1.1 (JD.com)
- **O que é:** um modelo de 16B, de "difusão autorregressiva". Edita vídeo enviado ou câmera ao vivo quadro a quadro, sem precisar do vídeo inteiro. Faz edição de sujeito, edição local, troca de fundo, estilo, mudança de movimento e edição guiada por referência. A versão 1.1 (2026-11-09) traz o arquivo `joyai_video_edit_dit_1101_face++.pth` e foca em "substituição de personagem guiada por imagem de referência, preservando o movimento da fonte". Histórico: 2026-08-05 lançamento inicial; 2026-08-14 checkpoint 0811; 2026-08-24 suporte a RTX 5090; 2026-10-09 scripts de treino e o conjunto de teste LongV2VBench. [conferido em https://raw.githubusercontent.com/jd-opensource/JoyAI-Video-Edit/main/README.md e https://huggingface.co/jdopensource/JoyAI-Video-Edit]
- **Licença:** Apache 2.0 na página do modelo e no README. [conferido nas mesmas URLs]. Artigo: https://arxiv.org/abs/2608.03974.
- **Requisitos:** RTX PRO 6000 Blackwell: 840×480 a 24 qps ou 720p a 16 qps. RTX 5090 32 GB: 840×480 a 24 qps. Pede SageAttention e flash-attn-4. Sem VRAM mínima publicada. [conferido]
- **Vídeo longo:** inferência com memória limitada, custo estável por pedaço e otimização de longo prazo contra deriva. Duração máxima não informada. [conferido]
- **Onde roda:** a página do HF diz que nenhum provedor de inferência hospeda o modelo. Há um Space de demonstração (`wxDai/joyai-video-edit`) e integração não oficial no ComfyUI (testada só no checkpoint 0811). Não achei no fal, WaveSpeed nem Replicate. [conferido no HF; busca nos provedores]
- **Qualidade:** só há alegações da própria JD. Não achei avaliação independente. Mãos, boca, iluminação e defeitos: **[incerto]**. A resolução em tempo real (480p) é baixa e pede ampliação depois.

### 2.2 Wan-Animate-2
- Sai em 2026-08-07 com código, pesos base e destilados, em Apache 2.0. Anima o personagem da imagem a partir do vídeo, sem extrator de pose intermediário, e permite mudar o ponto de vista da câmera por texto. Existe também a variante Lite, para tempo real. **Nenhuma menção a modo de substituição.** Padrão pensado para 8× A800; 480p testado em 2× A800; 720p é o padrão. [conferido em https://github.com/Wan-Video/Wan-Animate-2 e https://huggingface.co/Wan-AI/Wan2.2-Animate-2-14B]
- **Veredito:** a decisão antiga "Wan-Animate-2 não troca personagem dentro da cena" **continua verdadeira** em 2026-12-10.

### 2.3 Wan2.2-Animate-14B (replace)
- Troca o personagem do vídeo pelo da imagem e ajusta luz e tom de cor ao cenário. Há um LoRA opcional de reiluminação; sem ele, luz colorida pode deixar o personagem com cara de recortado. [busca: https://arxiv.org/abs/2509.14055v1, https://mixpeek.com/human-video-models/wan2-2-animate-14b.md]
- **fal:** US$ 0,08/s (720p), 0,06/s (580p), 0,04/s (480p), cobrados a cada 16 quadros, ou seja, vídeo a 30 ou 60 qps sai mais caro. **"This model will be removed on January 4, 2027"**: a página sugere migrar para o H3 Max Recast. [conferido em https://fal.ai/models/fal-ai/wan/v2.2-14b/animate/replace]
- **WaveSpeed:** US$ 0,04/s (480p) e 0,08/s (720p); cobrança entre 3 e 120 s; modos animate e replace. [conferido em https://wavespeed.ai/models/wavespeed-ai/wan-2.2/animate]
- **Replicate:** existe `wan-video/wan-2.2-animate-replace`. "Very long videos process in segments", com pequenas variações entre os segmentos. Preço não aparece na página. [conferido em https://replicate.com/wan-video/wan-2.2-animate-replace]
- **Serve para:** (a) sim; (b) roupa só se vier na imagem de referência; (c) e (d) não; (e) sim, no modo animate.

### 2.4 "Happy Magic" → HappyHorse 1.0 Video Edit / HappyWan / Magic Hour
- **HappyHorse 1.0 Video Edit (fal `alibaba/happy-horse/video-edit`):** edita por instrução, com até 5 imagens de referência (@Image1 a @Image5). Faz edição global e local (trocar objeto, mudar roupa), preservando estrutura e movimento. `audio_setting="origin"` mantém o áudio original. Entrada de 3 a 60 s, saída limitada a 15 s, 720p ou 1080p. Preço: a página mostra US$ 0,14/s em 720p e 0,28/s em 1080p na seção de preço, e no topo 0,28/0,56 (somando entrada e saída). [conferido em https://fal.ai/models/alibaba/happy-horse/video-edit]
- **Pesos do HappyHorse:** as fontes se contradizem. Uma revisão de abril/2026 diz que não há pesos para baixar; revendedores dizem que há. Nenhuma fonte primária encontrada. **[incerto, tratar como fechado]** [busca: https://filmora.wondershare.com/video-editor-review/happyhorse-1-0-review.html, https://llm-stats.com/models/happyhorse-1.0]
- **HappyWan edit-video (fal):** US$ 0,05/0,10/0,20 por s (480/720/1080p). Cobra a saída, o vídeo de origem e os vídeos de referência; imagens são grátis. Até 50 imagens de referência, total de até 45 s, áudio de referência opcional. 50% de desconto até 2026-12-14. Pesos não informados (fechado segundo o R1). [conferido em https://fal.ai/models/alibaba/happy-wan/edit-video/llms.txt]
- **Magic Hour Character Replace:** produto pago; a página da empresa sobre Wan-Animate sugere que o produto usa esse modelo. [busca: https://magichour.ai/products/character-replace]

### 2.5 MAGI-2 (Sand AI)
- **Preview:** 114B MoE (cerca de 6B ativos), texto→vídeo e imagem→vídeo com som, 10 s fixos, 512×896 com refinador até 1080×1920, cerca de 307 GB de pesos, "8 NVIDIA Hopper GPUs", Apache 2.0. [conferido em https://huggingface.co/sand-ai/MAGI-2-preview]
- **Versão completa:** lançada em 2026-11-24, cerca de 480B, só por API. [busca: https://www.domoai.app/blog/what-is-magi-2]
- **Não serve:** não edita vídeo existente.

## 3. Réguas pagas conferidas hoje
- **MiniMax H3 Max Recast (fal):** troca as pessoas por fotos de referência, preservando "motion, camera, cuts, and audio". US$ 0,085/s (768p), 0,17/s (1080p), mais tokens do vídeo de entrada (cerca de US$ 0,13/s acima da franquia); mínimo de 5 s; 10 s saem por cerca de US$ 2,25. [conferido em https://fal.ai/models/minimax/h3-max/recast]
- **SCAIL-2 (WaveSpeed):** modo replace, US$ 0,04/s (480p) e 0,08/s (720p), até 120 s, mantém o áudio, cerca de 475 s por pedido. [conferido em https://wavespeed.ai/models/wavespeed-ai/scail-2]
- **Ranking de edição de vídeo (Arena, 2026-11-10):** 1º Wan 3.0, 2º Seedance 2.5, 3º Gemini Omni 1.2 Flash, 5º MiniMax H3 ("melhor aberto"), 8º HappyHorse 1.0, 9º Kling O3 Pro, 12º Runway Gen-4 Aleph. [conferido em https://arena.ai/leaderboard/video/video-edit]
- **Wan 3.0:** pesos fechados. [busca: https://thenextweb.com/news/alibaba-wan3-video-model-after-share-sale]

## 4. Melhores abertos por função (dez/2026)

| Função | Melhores abertos | Licença | Fonte |
|---|---|---|---|
| (i) Troca de personagem guiada por vídeo | Wan2.2-Animate-14B (replace); SCAIL-2 (MIT); **JoyAI-Video-Edit 1.1** (novo); Viggle Remake/Animate sobre H3 (licença do H3 com restrições, ver R1) | Apache / MIT / Apache / restrita | conferido acima e R1 |
| (ii) Edição por referência ou instrução | **Bernini-R** (ByteDance, 2026-06-01, Apache 2.0; modos V2V e RV2V; testado em H100); JoyAI-Video-Edit; MiniMax H3 (aberto, licença restrita); LTX-2.5 com IC-LoRA (licença comunitária, grátis abaixo de US$ 10 mi de receita anual); Wan2.1-VACE-14B (mais antigo); Lucy Edit Dev (só uso **não comercial**) | — | [busca: https://huggingface.co/ByteDance/Bernini-R, https://github.com/bytedance/Bernini]; [busca LTX: https://huggingface.co/Lightricks/LTX-2.5]; [busca Lucy: https://huggingface.co/decart-ai/Lucy-Edit-Dev] |
| Régua fechada | Wan 3.0, Seedance 2.5, Gemini Omni, Kling O3, Runway Aleph, HappyHorse, HappyWan | fechadas | Arena acima |
| (iii) Sincronia labial | **LatentSync 1.6** (ByteDance, Apache 2.0, 18 GB, 512×512); MuseTalk (rápido, menos nítido); VideoReTalking (Apache). InfiniteTalk: **[incerto, não conferido hoje]** | Apache | [conferido em https://github.com/bytedance/LatentSync]; [busca: https://sync.so/blog/what-is-musetalk] |
| (iv) Restauração e ampliação | **SeedVR2** (ByteDance, melhor qualidade, pesado; pode exagerar a nitidez em vídeo de IA); **FlashVSR** (rápido, 4×, cerca de 17 qps em A100, cerca de 24 GB) | SeedVR2 3B Apache [busca]; FlashVSR [incerto] | [busca: https://github.com/IceClear/SeedVR2, https://github.com/OpenImagingLab/FlashVSR] |
| (iv) Interpolação de quadros | RIFE e GIMM-VFI continuam as opções conhecidas | **[incerto: não conferido hoje]** | — |
| (v) Vídeo longo consistente | Modelos de fluxo contínuo (JoyAI); pedaços com sobreposição e mesma imagem de referência em todos (Wan Animate no Replicate e no WaveSpeed já processam em segmentos); pesquisa: EverAnimate, Context Forcing, FadeMem, BlockVid. Consenso: sobreposição e memória reduzem a deriva, mas não acabam com ela | — | [busca: https://arxiv.org/html/2605.15042, https://arxiv.org/pdf/2602.06028, https://arxiv.org/pdf/2606.10671] |

**Técnica prática para 2 a 5 min (a nossa receita):** cortar o vídeo nas mudanças de cena; dentro de cada cena, fazer pedaços de 5 a 10 s com 0,5 a 1 s de sobreposição; usar **a mesma imagem de referência fixa** em todos os pedaços (nunca o último quadro gerado como nova referência, porque isso acumula deriva); mesma semente e mesmo prompt; mesclar a sobreposição com fusão gradual; manter o **áudio original** fora do modelo e recolocá-lo no fim; sincronia labial só onde a boca falhar. (Esta receita é recomendação técnica minha, não fato conferido.)

## 5. Como funcionam o Higgsfield Genjutsu e o Google Flow (público)
- **Genjutsu:** dois modos, Motion Transfer (20 estilos prontos ou estilo próprio por imagem) e Object Swap. Um vídeo de 4 a 30 s, **até 30 referências**. Versão Lite (2026-10-20) com até 10 referências, 720p/1080p, também por API, MCP e CLI. Preço para 15 s: Motion Transfer 720p cerca de US$ 5,15; Object Swap 720p cerca de US$ 5,49; Lite 720p cerca de US$ 4,70. **O modelo por trás não é revelado.** Áudio e sincronia labial: não mencionados. [conferido em https://higgsfield.ai/blog/higgsfield-genjutsu]. Hipótese (não confirmada): o Openjutsu, clone aberto, usa o H3 (ver R1).
- **Google Flow:** usa os modelos Veo 3.1. "Ingredients to Video" aceita até 3 imagens de referência (personagem, objeto, estilo), e a consistência de identidade melhorou em janeiro/2026. Pela ferramenta de lápis dá para inserir objeto num vídeo com sombra e luz; a remoção estava anunciada como experimental, e a disponibilidade atual é **[incerta]**. Segundo a página de suporte, a edição vídeo→vídeo não está disponível no Veo 3.1 Fast. [busca: https://blog.google/technology/ai/veo-updates-flow/, https://support.google.com/flow/answer/16352836]. O Flow **não** é um troca-personagem guiado pelo vídeo original como o Genjutsu: ele gera clipes novos a partir de ingredientes.

## 6. Recomendação para o catálogo
1. **Campeão aberto para troca de personagem: Wan2.2-Animate-14B (replace) pelo WaveSpeed.** Motivo: licença limpa, preço baixo (5 s em 480p = US$ 0,20) e até 120 s por chamada. **Tirar o fal deste caminho antes de 2027-01-04.**
2. **Candidato 1 (novo): JoyAI-Video-Edit 1.1.** Motivo: o único aberto que junta troca de personagem por referência, edição por instrução (roupa, objeto, cenário) e vídeo longo nativo, e roda numa GPU de 32 GB. Bloqueio: não tem API por chamada; testar pede GPU alugada (ex.: 1 h de RTX 5090, com teto). **Precisa de aviso e aprovação de gasto do dono.**
3. **Candidato 2: SCAIL-2 (WaveSpeed).** Mesmo preço do Wan; manter para comparar.
4. **Réguas pagas:** MiniMax H3 Max Recast (fal) para troca de pessoa com áudio; HappyWan edit-video (fal, barato em 480p, até 50 referências) e HappyHorse Video Edit para trocar roupa, objeto e cenário por instrução.
5. **Descartar:** Wan-Animate-2 para troca dentro da cena (fica só para "manter só o movimento"); MAGI-2 (gera do zero).
6. **Funções auxiliares:** LatentSync 1.6 para corrigir a boca; SeedVR2 ou FlashVSR para ampliar; RIFE para interpolar (conferir antes de instalar).
