# R17 — Cenário vivo em camadas: personagem gerado + fundo com movimento (2026-12-10)

Só pesquisa na internet. Nenhum gasto, nenhuma placa, nenhum dado do projeto enviado a serviço. Marcas: **[V]** conferido na fonte primária (GitHub, Hugging Face, página oficial, texto da licença); **[V2]** fonte secundária (blog, guia, resumo de terceiro); **[NV]** não conferido; 🧮 conta minha a partir de números com fonte; 💭 opinião minha. Câmbio US$ 1 = R$ 5,73. Placa de referência: RTX A6000 SEGURA US$ 0,69/h = **R$ 0,066 por minuto de placa** (COMUNITÁRIA US$ 0,33/h = R$ 0,032).

## 0. Resumo em 10 linhas (para o dono)

1. **Produzir em camadas resolve o "cenário parado".** O Wan-Animate-2 continua fazendo só a pessoa (que ele faz bem); o movimento do fundo vem de um vídeo de verdade ou de um vídeo de cenário gerado uma vez e reaproveitado.
2. **Primeira a testar: V1, "placa real".** Um quadro de um vídeo de banco de imagens (praia, rua) vira o cenário da imagem-base; o personagem nasce com a luz certa; depois recortamos o personagem e colamos sobre o vídeo real em movimento.
3. **O recorte (tirar a pessoa do fundo) tem ferramenta aberta, rápida e com licença limpa:** BiRefNet e BEN (MIT) e Robust Video Matting (GPL-3, que pode rodar no nosso servidor sem obrigação nenhuma). O MatAnyone 2, que o ChatGPT sugeriu, **proíbe uso comercial** sem contrato.
4. **Acertar a luz quase não custa nada** quando o personagem já nasce com o cenário certo: basta casar cor, borda e grão com FFmpeg/OpenCV. Os modelos de "reiluminação" (Light-A-Video, IC-Light) ficam de reserva.
5. **O balanço da câmera** se copia medindo o movimento do fundo do vídeo gerado e aplicando no vídeo do cenário. Não existe nó pronto; são umas 60 linhas de OpenCV.
6. **Cenário gerado por IA (V2):** usar Wan 2.2 (licença Apache) ou Kandinsky 6 (MIT). **Fugir do LTX** (a licença obriga avisar que é IA) e do HunyuanVideo (licença proíbe usar os vídeos na Europa, Reino Unido e Coreia).
7. **Bancos de vídeo grátis** (Pexels, Pixabay, Mixkit, Coverr) permitem uso comercial com edição, mas **logos e telões não estão licenciados** e não se pode sugerir que as pessoas do fundo apoiam o produto. Times Square com telões de marca é arriscada; preferir fundos sem marca à vista.
8. **A ampliação para Full HD, que hoje custa mais que a geração, pode cair para cerca de 1/5 a 1/15 do custo** com o FlashVSR (Apache), e o fundo já nasce em Full HD na composição.
9. 🧮 **Custo total previsto da V1:** cerca de R$ 3,4 a 3,9 por minuto em placa segura e **R$ 1,6 a 2,0 em placa comunitária**, contra R$ 6,6 de hoje (geração + SeedVR2).
10. **Teste proposto:** uma sessão de A6000 de 60 a 80 min (US$ 0,69 a 0,92) mais 2 a 3 imagens-base (US$ 0,28 a 0,42): **cerca de US$ 1,0 a 1,35** no total, comparando V1 com V3 (tela verde) no mesmo trecho.

---

## 1. Comparação das variantes

Hipóteses comuns 🧮 (à vista): geração do personagem igual à de hoje (Wan-Animate-2 destilado, 4 passos, 480×832, 16 qps; 📊 225 s por 5,06 s na A6000 = R$ 2,93/min, R15 seção 6). "Custo extra" = o que se soma a isso, por minuto de vídeo pronto, na A6000 segura. Vídeo de 1 min a 16 qps = 960 quadros (a 30 qps, 1.800).

| | **V1 – placa real** | **V2 – placa gerada** | **V3 – tela verde** | **V4 – sem camadas (refazer o fundo com máscara)** | **V5 – substituição dentro do modelo** (achado desta pesquisa, seção 6) |
|---|---|---|---|---|---|
| Como | Quadro do vídeo real vira cenário da imagem-base → Wan-Animate-2 → recorte → cola sobre o vídeo real | Imagem-base sem pessoa → modelo imagem→vídeo anima o fundo (uma vez) → mesmo recorte e composição da V1 | Imagem-base com fundo verde → Wan-Animate-2 → croma → composição + ajuste de luz | Vídeo já gerado → Wan VACE refaz só a região do fundo (máscara) a partir de texto | Wan2.2-Animate (v1) ou SCAIL-2 em modo **substituição**: o vídeo de fundo (placa) entra no modelo, a máscara marca onde está a pessoa, a LoRA de reiluminação casa a luz |
| Realismo esperado 💭 | **Alto**: movimento real (ondas, gente, carros) e luz coerente | Médio-alto: movimento plausível, mas gente gerada pode deformar e o laço pode aparecer | Médio: luz e reflexos não vêm do lugar; verde vaza na borda | Médio: fundo refeito em 480p, gente e telões gerados; costura no contorno | Médio-alto no fundo; rosto e boca do v1 piores que do v2 (R15: rosto 0,76 contra 0,86) |
| Risco de borda do recorte | Médio, **mas disfarçado**: o halo tem a cor do mesmo lugar | Igual à V1 | Baixo no croma limpo; alto se houver sombra ou derramamento de verde | Médio: o modelo pode "comer" cabelo e dedos | Baixo: o próprio modelo faz a costura |
| Risco de luz | Baixo (nasce com a luz da placa) | Baixo | **Alto** (precisa reiluminar) | Baixo-médio | Baixo (LoRA de reiluminação) |
| Risco de câmera | Médio: copiar o balanço para a placa (seção 4) | Igual à V1 | Igual à V1 | Baixo (o vídeo já tem o balanço) | Baixo se a placa já entrar com o balanço aplicado |
| 🧮 Custo extra por minuto | Recorte R$ 0,01 a 0,15 + composição R$ 0,03 a 0,07 = **R$ 0,05 a 0,22** | Igual à V1 + diluição do custo do cenário (≈ R$ 0) | Croma ≈ R$ 0,01 + reiluminação R$ 0 a 3 (se precisar de Light-A-Video, [NV]) | **≈ R$ 2,9 a 3,5** (uma segunda passada de modelo 14B a 480p, ordem de grandeza da geração) | Troca o motor: v1 custa R$ 1,25 a 1,44/min (R15), **economia** de ≈ R$ 1,5/min, mas perde rosto |
| Custo de uma vez por cenário | Imagem-base (≈ US$ 0,14) + achar o vídeo (grátis) | Imagem-base limpa (≈ US$ 0,14) + 🧮 ≈ US$ 0,3 a 1,0 de placa para 10 a 20 s de cenário em 720p com laço | Imagem-base verde (≈ US$ 0,14) | — | Achar ou gerar a placa |
| Esforço de construção 💭 | Médio: recorte + composição + câmera + grão (scripts Python/FFmpeg) | Médio + gerar e fechar o laço | Baixo-médio | Baixo (fluxo pronto do ComfyUI), mas caro em todo vídeo | Médio: fluxo "Mix" pronto do ComfyUI; trocar o vídeo de fundo |
| Nota 💭 (0 a 100) | **80** | 65 | 45 | 25 | 55 |

Leitura 💭: V1 e V2 são a mesma máquina (recortar + compor); só muda de onde vem a placa. Por isso testar a V1 primeiro já constrói 90% da V2. A V3 entra no teste como controle barato. A V4 dobra o custo de todo vídeo e entrega fundo em 480p; fica de fora. A V5 merece um teste próprio depois, porque transfere a costura e a luz para o modelo.

---

## 2. Recorte de pessoa em vídeo (pergunta 1)

| Ferramenta | O que é | Licença | Velocidade / VRAM | Cabelo e mão borrada | ComfyUI | Veredito |
|---|---|---|---|---|---|---|
| **SAM 3.1** (Meta, 27/03/2026) | **Segmentação** (máscara dura), não recorte fino. Segue por texto: "person", "table", vários alvos separados por vírgula, até 32 tokens [V, docs.comfy.org/tutorials/utility/video-segment-sam3] | "SAM License": licença própria, mundial, sem royalties, **sem proibição de uso comercial**; obriga citar em publicação e repassar a licença se redistribuir; proíbe uso militar/ITAR [V, github.com/facebookresearch/sam3 LICENSE]. Download com cadastro no HF [V2] | SAM 3: 30 ms por imagem com 100+ objetos numa H200; SAM 3.1 sobe de 16 para 32 qps numa H100 com vários objetos [V, ai.meta.com blog]. 848 M parâmetros [V]. VRAM [NV] | Máscara dura: **não resolve cabelo** sozinho; serve para dizer "o que é pessoa + mesa + objeto" e alimentar o recorte fino | Nativo (`sam3.1_multiplex_fp16.safetensors`) [V] | **Usar como guia** (máscara inicial, incluir mesa e objeto na mão) |
| **Robust Video Matting** (2021) | Recorte fino recorrente (usa memória entre quadros: menos tremor) | **GPL-3.0** [V]. Rodar no nosso servidor **não é distribuição**: a FAQ da GNU diz que se pode modificar e usar sem nunca distribuir, e que a saída do programa não é coberta pela licença [V, gnu.org/licenses/gpl-faq.html, "UnreleasedMods" e "GPLOutput"]. Só obrigaria abrir o código se entregássemos o programa a terceiros (não é AGPL) | **172 qps em 1080p** e 154 qps em 4K numa RTX 3090, FP16, só o modelo [V, README]. MobileNetV3 pequeno | Modelo de 2021: bom em pessoa de corpo, mais fraco em fio de cabelo e borrão do que os de 2025-26 💭/[NV] | Nós de terceiros [V2] | **Reserva rápida** e base de comparação |
| **BiRefNet / BiRefNet_HR-matting** | Recorte fino por quadro (imagem); a versão HR-matting foi treinada em 2048×2048 com transparência [V, HF] | **MIT** (código e o card do HR-matting) [V]. Atenção: o RMBG-2.0 da Bria, treinado com BiRefNet, **não é comercial** [V, README] | BiRefNet-V2 1024²: 18,4 qps / 3,2 GB; Lite 34,1 qps / 2,0 GB numa RTX 5090 [V, README]. HR: sem número [NV] | Melhor em cabelo que o RVM (💭/[V2]); por ser quadro a quadro, **pode tremer** na borda: precisa suavização no tempo | Integração oficial da Comfy-Org e nós de terceiros [V, README] | **Candidato a campeão** (com suavização temporal) |
| **BEN2 Base** (Prama) | Recorte fino; tem `segment_video` | **MIT** só no modelo Base; o modelo "completo" (melhor em cabelo e 4K) é **comercial pago** [V, huggingface.co/PramaLLC/BEN2] | Sem número [NV]; lote ≤ 3 em placa doméstica [V] | [NV] | Nós de terceiros [V2] | Alternativa |
| **BEN3** (Prama, ≈ 01/12/2026) | Recorte fino imagem + vídeo, um só modelo | **MIT** "sujeito a licenças de terceiros" [V, huggingface.co/PramaLLC/BEN3] | Sem velocidade nem VRAM no card [V]; blog fala em 8 a 12 GB numa 4090 [V2] | Blog diz que "borrão de movimento extremo ainda pode pedir ajuste manual" [V2] | [NV] | **Testar junto** (novíssimo, sem avaliação independente) |
| **MatAnyone** e **MatAnyone 2** (CVPR 2026) | Recorte de vídeo com memória; o 2 é o estado da arte acadêmico | **S-Lab License 1.0: só uso não comercial**; uso comercial = "contate os autores" [V, LICENSE do MatAnyone; README do MatAnyone2 cita a mesma licença]. A Beeble roda o MatAnyone com "acordo direto de licença" [V2] | [NV] | Melhor do grupo segundo o artigo [V2] | Nós de terceiros [V2] | **Fora** sem contrato. Pode-se pedir licença aos autores (pergunta para o dono) |
| **VideoMaMa** (jan/2026, Adobe/KAIST) | Transforma máscara do SAM em recorte fino usando um modelo de vídeo (Stable Video Diffusion) | Código **CC BY-NC 4.0** (não comercial); pesos sob a Stability AI Community License [V, GitHub] | Pesado (difusão) [NV] | Bom em casos difíceis (artigo) [V2] | Nó de terceiro (ComfyUI-VideoMaMa) [V] | **Fora** (código não comercial) |
| **SAM2Matting** (25/06/2026, ECCV) | Recorte fino em cima do rastreador SAM2/SAM3 | Código e pesos **não confirmados** [V, arXiv 2606.27339] | — | — | — | Acompanhar |
| **LTX-2.5 Alpha Gen** (Lightricks, set/2026) | Extrai recorte de vídeo existente com o LTX 22B | Licença comunitária LTX [V2] (mesma que obriga declarar conteúdo gerado; ver R16a) | 24 GB em 832×480; 80 GB em Full HD [V2] | [NV] | [NV] | **Fora**: caro e licença |

**Campeão e reserva (licença limpa) 💭:** máscara-guia do **SAM 3.1** ("person, table" e o objeto) → recorte fino do **BiRefNet_HR-matting** (MIT) ou do **BEN3** (MIT), com suavização no tempo; **reserva: Robust Video Matting** (GPL-3, uso interno). Os três rodam em 1080p numa placa de 24 a 48 GB com folga (o RVM foi medido em 4K [V]; o BiRefNet roda em 1024² e 2048² [V]).

💭 Detalhe que joga a nosso favor: na V1/V2, o vídeo gerado já tem atrás da pessoa **um quadro da própria placa**. Onde o recorte errar alguns pixels (fio de cabelo, dedo borrado), o que vaza é a cor do mesmo lugar, não um verde ou um escritório. O erro só aparece onde a placa se mexe logo atrás da borda (alguém passando atrás da cabeça). Isso torna o recorte bem mais tolerante do que numa composição comum.

---

## 3. Luz e cor entre camadas (pergunta 2)

| Ferramenta | O que é | Licença | Custo de tempo | Precisa? |
|---|---|---|---|---|
| **Light-A-Video** (bcmi) | Reilumina vídeo de primeiro plano sem treino, usando IC-Light (SD 1.5) + modelo de vídeo (AnimateDiff, CogVideoX-2b ou Wan2.1-1.3B); tem modo "recorta com SAM2, reilumina e gera fundo" (`lav_paint.py`) [V, GitHub] | Código **Apache-2.0** [V]. Pesos herdam IC-Light e SD 1.5 (CreativeML OpenRAIL-M) [NV] | Sem números [V]; é difusão de vídeo: 💭 minutos por clipe | **Não na V1/V2.** Só na V3 |
| **IC-Light v1** (`iclight_sd15_fbc`: luz condicionada a frente + fundo) | Reilumina imagem conforme o fundo [V, GitHub] | Repositório Apache-2.0; o removedor de fundo padrão (RMBG 1.4) é não comercial, troque por BiRefNet [V] | Por quadro, sem estabilidade no tempo 💭 | Útil para **imagem-base** da V3, não para vídeo |
| **IC-Light v2** | Versão Flux citada pelo autor; **pesos não publicados** no repositório [V: o README só aponta "modelo alternativo" e discussão] | — | — | Fora |
| **RelightVid / HarmoVid (CVPR 2026) / Lumen / AnyPortal / GenCompositor** | Harmonização de vídeo com modelo de difusão | HarmoVid e AnyPortal: **código não encontrado** [V2]; GenCompositor: repositório TencentARC citado, licença e pesos [NV] | — | Acompanhar |
| **LoRA de reiluminação do Wan2.2-Animate** e do **SCAIL-2** | Casar a luz do personagem com o fundo **dentro** do modelo, no modo substituição [V: card do Wan2.2-Animate-14B usa `--use_relighting_lora`; arquivo `wan2.1_SCAIL_2_relight_lora_bf16` no Comfy-Org/SCAIL-2, ver R16a] | Apache-2.0 / MIT [V] | Já incluso na geração | É a base da **V5** |
| **Clássico (FFmpeg + OpenCV)** | Casamento de cor por estatística (média e desvio por canal em Lab, estilo Reinhard), "light wrap" (borrar a placa e misturar alguns pixels dela na borda do recorte), desfoque de fundo, grão uniforme por cima de tudo | Livre | 💭 CPU, perto do tempo real em 1080p; cabe dentro do tempo de composição | **Sim, sempre** |

**O que é realmente necessário na V1/V2 💭:** o personagem já nasce iluminado pela placa (foi gerado sobre um quadro dela). Falta só: (1) casamento leve de cor e contraste do personagem com a placa ao longo do vídeo (a placa muda de luz; um quadro fixo não muda); (2) "light wrap" de 2 a 6 pixels na borda; (3) mesmo desfoque e (4) mesmo grão nos dois. Tudo em CPU, custo ≈ zero. Modelo de reiluminação só se a placa tiver luz que muda muito (telão piscando no rosto).

---

## 4. Câmera, desfoque e grão (pergunta 3)

- **Ferramenta pronta para "transferir balanço"**: **não encontrei nó de ComfyUI** que faça isso [NV]. O mais perto:
  - **vid.stab** (o motor do `vidstabdetect`/`vidstabtransform` do FFmpeg; LGPL 2.1+ [V]) tem `tripod=1` (tudo relativo ao 1º quadro, sem suavizar) e `invert=1` (inverte as transformações) [V, github.com/georgmartius/vid.stab]. 💭 Em teoria, `detect tripod` no vídeo de referência + `transform tripod invert` na placa **aplica** o balanço em vez de tirar. Mas o detector olha o quadro inteiro (a pessoa se mexendo engana a medida) e não aceita máscara. Bom para **estabilizar a placa** (deixá-la parada antes de usar), fraco para copiar o balanço.
  - **Caminho recomendado 💭 (umas 60 linhas de OpenCV):** no vídeo **gerado** (é ele que vai por cima), pegar pontos só no fundo (fora da máscara do recorte, dilatada) → `calcOpticalFlowPyrLK` → `estimateAffinePartial2D` com RANSAC (translação + giro + escala) → acumular → aplicar com `warpAffine` numa placa **8 a 10% maior** que o quadro (para não aparecer borda). Medir no gerado, e não no original, garante que fundo e personagem balançam juntos.
  - Escolher placas filmadas **paradas** (tripé) ou estabilizá-las antes com vid.stab `tripod`.
- **Desfoque de fundo de celular:** o vídeo de referência tem fundo levemente borrado (câmera perto do rosto). 💭 Medir a nitidez (variância do Laplaciano) do fundo do vídeo gerado e borrar a placa até igualar (`gblur` do FFmpeg ou `GaussianBlur`). Sem modelo de profundidade: o fundo inteiro está "longe".
- **Grão e compressão:** aplicar o mesmo grão (filtro `noise` do FFmpeg, temporal) **depois** da composição, nas duas camadas juntas, é o que "cola" a imagem 💭. Codificar uma vez só no fim.

---

## 5. Placas de cenário geradas, V2 (pergunta 4)

| Modelo | Licença | Tempo para 5 s | Observação |
|---|---|---|---|
| **Wan 2.2 I2V A14B + LoRA de 4 passos (lightx2v)** | Apache-2.0 (Wan e LoRA) [V, huggingface.co/lightx2v/Wan2.2-Lightning] | 📊 de terceiro: **26,7 s em 720p e 10,7 s em 480p, 4 passos, numa RTX 5090** com o motor LightX2V (NVFP4 + atenção esparsa) [V, huggingface.co/lightx2v/LightWan2.2-A14B]. No ComfyUI padrão, A6000: 2.616 s para 1280×704, 81 quadros, **20** passos [V2, RunPod] → 🧮 4 passos ≈ 520 a 600 s ≈ US$ 0,10 a 0,12 por clipe de 5 s em 720p | **Campeão para placa.** Tem modo primeiro-e-último quadro nativo no ComfyUI (`WanFirstLastFrameToVideo`) [V2, blog.comfy.org] → base do laço |
| Wan 2.2 TI2V 5B | Apache-2.0 [V2] | Mais rápido [NV] | Qualidade menor; injetar o último quadro "suja" os 4 quadros finais, que precisam ser refeitos [V2, Civitai] |
| **Kandinsky 6.0 Pro Distill** (29B, out/2026) e Lite Distill (3B) | **MIT** [V, card do HF] | 10 passos, 480×864, 5 s a 24 qps; super-resolução própria para Full HD [V]; tempo e VRAM [NV] | **Reserva** com licença limpa; também gera áudio ambiente (útil para o critério 6) [V2] |
| HunyuanVideo 1.5 | Tencent Hunyuan Community License: território **exclui União Europeia, Reino Unido e Coreia do Sul**, inclusive para os **resultados** [V2, vários resumos; texto da 1.5 não conferido] | — | **Fora** (vídeo de rede social circula no mundo) |
| LTX-2.x / LTX-2.5 destilado | LTX-2 Community License: anexo A, item 5, proíbe publicar conteúdo gerado por máquina sem **"expressly and intelligibly disclaiming"** que é gerado por máquina [V, conferido no R16a, seção 3] | Muito rápido (LTX-2.3 destilado: 22,2 s na A6000 para 3,9 s a 768×512 [V2, RunPod]) | **Fora, mesmo só para cenário**: a placa entra no vídeo publicado, então a obrigação de aviso vale |
| Wan 3.0 | Serviço pago da Alibaba, sem pesos [V2] | — | Fora |

**Laço sem emenda 💭 (técnica):** (1) gerar 2 a 4 clipes encadeados (o último quadro de um é o primeiro do outro) para ter 10 a 20 s de cenário; (2) fechar com um clipe primeiro-e-último quadro do Wan 2.2 indo do último quadro de volta ao primeiro; (3) se sobrar emenda, cortar os quadros "sujos" e refazer só a ponte [V2, Civitai]. Laço de 5 s repetido 12 vezes num vídeo de 1 min vai ser notado em ondas e pessoas; por isso 10 a 20 s. Pedir câmera parada no texto e conferir. 🧮 Custo de uma vez: 3 a 6 clipes de 720p ≈ US$ 0,3 a 0,7 + ampliação da placa para 1080×1920 uma vez (SeedVR2 aceitável aqui, porque é uma vez só) ≈ US$ 0,1 a 0,2. **Total ≈ US$ 0,4 a 1,0 por cenário**, reutilizável em milhares de vídeos.

Risco 💭: gente gerada no fundo (andando, mãos) é onde modelo aberto mais erra; preferir cenários onde o movimento é "natureza e tráfego" (ondas, folhas, carros ao longe, gente desfocada).

---

## 6. Placas reais, V1 (pergunta 5)

| Banco | Permite | Proíbe / atenção | API grátis |
|---|---|---|---|
| **Pexels** | Uso grátis, sem crédito, modificar [V, pexels.com/license] | Mostrar pessoas identificáveis "de forma ofensiva ou em má luz"; **sugerir que pessoas ou marcas da imagem apoiam o seu produto**; vender cópia sem alteração; usar como marca [V]. Termos da API proíbem mineração/raspagem "para aprendizado de máquina" [V2] | Sim: 200 pedidos/h, 20.000/mês; ilimitado com crédito visível [V2, documentação da API] |
| **Pixabay** | Uso grátis, sem crédito, modificar [V] | Conteúdo com **marca/logo reconhecível não pode ser usado comercialmente em relação a produtos e serviços**; uso enganoso; insinuar apoio de pessoa ou marca; usos imorais "especialmente com pessoa reconhecível"; raspagem "para aprendizado de máquina" [V, pixabay.com/service/terms] | Sim [NV detalhes] |
| **Mixkit** (Envato) | Licença grátis de vídeo cobre uso comercial (YouTube, redes, anúncios) sem crédito [V2] | **Alguns clipes têm licença "Restricted" (só pessoal)**: conferir clipe a clipe [V2]. Texto completo da licença não carregou [NV] | Não encontrada [NV] |
| **Coverr** | "Qualquer projeto, comercial ou pessoal", inclusive anúncios [V, coverr.co/license] | **"Logos e marcas na filmagem não estão licenciados"**; "pessoas reconhecíveis, lugares privados e marcas podem pedir permissão à parte"; nada da Coverr pode treinar IA [V]. Diz ter autorização das pessoas filmadas, mas não as entrega [V] | Há API, sem baixar em massa [V] |
| **Videvo** | Clipes grátis com licença de atribuição (exige crédito) ou Royalty-Free nos planos pagos [V2, help.videvo.net] | Clipes marcados "Editorial Use Only" não podem ser usados comercialmente [V2] | [NV] |

Resolução típica: Pexels e Pixabay oferecem vários tamanhos por clipe, muitas vezes até 4K, e há clipes verticais; duração típica de 10 a 30 s [V2/💭, conferir clipe a clipe].

**Riscos 💭:** (1) **Times Square** = telões de marca: Coverr e Pixabay dizem com todas as letras que a marca não vem licenciada; e "sugerir apoio" é proibido em Pexels e Pixabay. Em vídeo de especialista vendendo algo, isso é risco real. Escolher placas sem logo legível, ou borrar/trocar telões. (2) **Pessoas reais identificáveis no fundo**: a licença permite uso, mas não em contexto que sugira que elas apoiam o produto; preferir gente desfocada ou de costas, o que o desfoque de celular já ajuda. (3) Guardar a página da licença e o identificador de cada clipe usado (prova de origem). (4) Nenhum banco proíbe **compor** o clipe com imagem gerada por IA; os bancos proíbem usar o acervo para **treinar** IA [V].

---

## 7. V4 e V5: refazer dentro do modelo (pergunta 6)

- **Wan VACE (2.1, 1.3B e 14B):** faz edição de vídeo com máscara a partir de texto ("masked video-to-video editing", máscara fixa ou que acompanha) [V2, artigo e guia do VACE]; "todos os modelos herdam a licença do modelo original" (Apache-2.0) [V, wiki do VACE]. **Wan2.2-VACE-Fun-A14B** (alibaba-pai): Apache-2.0, controles de pose, profundidade, bordas, trajetória e referência; **o card não cita preenchimento por máscara** [V]. **VACE 2.x / 2.5: não encontrado** [V2: busca sem resultado; pode existir e não estar indexado]. Custo 💭/🧮: uma segunda passada de modelo 14B do tamanho da geração (≈ R$ 2,9 a 3,5/min a 480p), e o fundo refeito sai em 480p e precisa ampliar. A pessoa fica intacta fora da máscara só se recolarmos os pixels originais por cima (o modelo passa tudo pelo codificador). **Fora.**
- **V5, a alternativa que esta pesquisa achou:** o **Wan2.2-Animate (v1)** tem **modo substituição**: recebe `background_video` e `character_mask`, coloca o personagem no lugar da pessoa e mantém o cenário do vídeo; tem **LoRA de reiluminação** treinada só para esse modo (`--replace_flag --use_relighting_lora`) [V, huggingface.co/Wan-AI/Wan2.2-Animate-14B; V, docs.comfy.org/tutorials/video/wan/wan2-2-animate, modo "Mix"]. O **SCAIL-2** (MIT) também tem modo substituição e LoRA de reiluminação (R16a). 💭 Ideia: entregar como "fundo" a **placa real já com o balanço aplicado** e como máscara a silhueta da pessoa do vídeo original (SAM 3.1). O modelo gera o personagem já costurado e iluminado pelo fundo vivo; depois recolamos a placa Full HD fora da máscara. **O Wan-Animate-2 não tem esse modo** (o nó não tem entrada de fundo nem de máscara) [V, docs.comfy.org/built-in-nodes/WanAnimate2ToVideo]. Contra: o v1 teve rosto pior (0,76 contra 0,86) e boca que abre pouco (amplitude 0,37) no R15. Vale como segundo teste.

---

## 8. Ampliação barata (pergunta 7)

| Opção | Licença | Tempo [fonte] | 🧮 R$/min na A6000 segura (hipóteses) | Nota |
|---|---|---|---|---|
| SeedVR2 3B (hoje) | Apache-2.0 [V2] | 📊 286 s por 5,06 s → 1080×1920 (R15) | **3,72** | Exagera rugas, identidade 0,84 → 0,81 (R15) |
| SeedVR2 com lote maior, fp8/GGUF, torch.compile | Apache-2.0 | Lote maior = "melhor qualidade e velocidade" (múltiplos 4n+1); torch.compile +20 a 40% no DiT [V, README do nó numz, que diz ser hoje **nativo no ComfyUI 0.28+**] | 🧮 ≈ 2,2 a 3,0 (se os ganhos de 20 a 40% valerem aqui) [NV] | Pouco ganho |
| **FlashVSR v1.1** (um passo, base Wan2.1 1.3B) | Apache-2.0 (código e card do HF) [V] | **≈ 17 qps em 768×1408 numa A100** [V, artigo/README]; 14,4 a 15 qps em 1408×768 numa 4090 D com operadores próprios [V2]; 1080p ≈ 19 GB de pico num nó [V2]. Feito para **4×** [V] | 🧮 Hipótese A6000 ≈ 0,5 × A100 (proporção do teste RunPod) e saída 1080×1920 ≈ 1,9× os pixels de 768×1408 → ≈ 4,4 qps → 960 quadros ≈ 220 s = **R$ 0,24/min**. Se precisar rodar em 4× (480×832 → 1920×3328) e reduzir: ≈ 6× os pixels → ≈ 1,4 qps → **≈ R$ 0,75/min**. A 30 qps, quase o dobro | **Testar primeiro.** A atenção esparsa é otimizada para A100/A800; "desempenho desconhecido em outras placas" [V]; qualidade em rosto [NV] |
| Real-ESRGAN / modelos compactos (não generativos) | BSD-3 [NV nesta pesquisa] | Muito rápidos [NV] | ≈ 0,05 a 0,2 [NV] | Não inventa detalhe: rosto 480p ampliado fica macio. Bom para **fundo**, que na V1 não precisa |
| NVIDIA RTX Video SDK / Maxine VFX Video Super Resolution | Maxine: "pronto para uso comercial", licença NVIDIA, versão Linux feita para servidor [V2, catálogo NGC]; RTX Video SDK: licença do driver GeForce, Linux [NV] | Tempo real [V2] | ≈ 0 [NV] | Licença fechada da NVIDIA; investigar só se o FlashVSR falhar |
| Kandinsky 6.0 VSR (super-resolução própria) | MIT (família) [V2] | [NV] | [NV] | Acompanhar |

**"Ampliar só a pessoa" 💭:** na V1 o fundo **já é Full HD** (vídeo real); o que precisa de ampliação é a camada do personagem. Em close, a pessoa ocupa 60 a 80% do quadro, então recortar a caixa da pessoa economiza pouco (20 a 40%). O ganho grande vem de trocar SeedVR2 por FlashVSR.

---

## 9. Interpolação 16 → 30 qps (pergunta 8)

| Modelo | Licença | Velocidade | Observação |
|---|---|---|---|
| **RIFE 4.25/4.26** (Practical-RIFE) | **MIT** [V] | "30+ qps para 2× em 720p numa 2080 Ti" (README do RIFE do ECCV) [V2] | Recomendado 4.25 [V]; há relato de rosto "piscando" quadro sim, quadro não em um caso [V2, issue #34] |
| **FILM** | Apache-2.0 [V2] | Mais lento que RIFE [NV] | Fluxo pronto no ComfyUI com `film_net_fp16` [V] |
| **GIMM-VFI** | **S-Lab License 1.0 (não comercial)** [V, LICENSE] | — | **Fora** |

**Boca:** **não encontrei medição pública** de artefato de lábio por interpolação em vídeo de fala [NV]. 💭 Risco real: a boca abre e fecha em 2 a 4 quadros a 16 qps; o interpolador inventa o meio do caminho e pode borrar ou "derreter" lábios e dentes. O R15 mostrou que gerar **de verdade** a 30 qps passou no critério de boca, mas custou 4,4×. Proposta de medida barata: na mesma sessão, interpolar com RIFE o vídeo de 16 qps e rodar `medir_boca.py` contra o de 30 qps real. Custo: segundos de placa.

---

## 10. Como os produtos de referência fazem e projetos abertos aproveitáveis (pergunta 9)

- **Higgsfield Genjutsu:** a própria Higgsfield diz que "movimento e câmera ficam exatamente como filmados"; os guias mandam preservar o fundo, e troca de lugar aparece como um uso possível, não como o centro [V2, higgsfield.ai/blog/higgsfield-genjutsu e guias]. **Nenhum indício público de composição em camadas** [NV].
- **Runway Act-Two:** com **vídeo** de personagem, mantém "sujeito, ambiente e movimento de câmera do original"; com **imagem** de personagem, "adiciona movimento de ambiente automaticamente" [V2, resumo da central de ajuda; a página deu 403]. 💭 Indica geração do quadro inteiro com movimento de ambiente aprendido, não composição.
- **Runway Aleph, Google Flow, Kling Motion Control:** nada público sobre arquitetura em camadas [NV].
- 💭 Leitura: os produtos fechados geram tudo junto com modelos muito maiores. No aberto, o atalho realista é compor, como faz o cinema.
- **Estruturas abertas prontas mais próximas:**
  1. **Fluxos "Mix / Character Replacement" do Wan2.2-Animate no hub do ComfyUI** (SAM2 para máscara, `background_video` + `character_mask`, LoRA de reiluminação) [V2, comfy.org/hub]: é a base pronta da **V5**; basta trocar o vídeo de fundo pela placa.
  2. **Light-A-Video** (Apache-2.0): recorta com SAM2, reilumina e gera fundo [V]: só se a V3 for adiante.
  3. **Wan VACE** (Apache-2.0): edição por máscara [V].
  4. **Nenhum projeto aberto completo de "trocar cenário com fundo vivo, mantendo a pessoa"** com licença comercial encontrado [NV]. AnyPortal (ICCV 2025) e HarmoVid (CVPR 2026) não têm código público achado [V2]; GenCompositor (TencentARC) tem repositório citado, licença e pesos não conferidos [NV].

---

## 11. Recomendação: o que testar primeiro na placa

**Testar a V1 (placa real), com a V3 (tela verde) como controle, no mesmo trecho de 5 s do médico** (`prova16/renan5_720.mp4`) e um trecho da Lia. Montagem rotulada como **"composição de vídeo real de banco + personagem gerado"** (classe de evidência própria, diferente de "geração por IA").

**Ferramentas (todas com licença que permite vender os vídeos):**

| Etapa | Ferramenta | Repositório / pesos | Licença |
|---|---|---|---|
| Placa | 2 clipes verticais de Pexels/Coverr (bar de praia; rua sem telão de marca), filmados parados | pexels.com, coverr.co (baixados à mão, fora do git) | Pexels License / Coverr License [V] |
| Imagem-base | Nano Banana Pro Edit (já usado) com o 1º quadro do vídeo + 1 quadro da placa como cenário; 1 versão com fundo verde | endpoint público do RunPod | Pago, ≈ US$ 0,14 cada (R15) |
| Personagem | Wan-Animate-2 destilado int8, 4 passos, 480×832 (receita atual) | Comfy-Org/Wan-Animate-2 | Apache-2.0 [V] |
| Máscara-guia | SAM 3.1 ("person, table" + objeto) | `sam3.1_multiplex_fp16.safetensors` (nativo ComfyUI) | SAM License (comercial permitido) [V] |
| Recorte fino (comparar 3) | BiRefNet_HR-matting; BEN3; Robust Video Matting (MobileNetV3) | ZhengPeng7/BiRefNet_HR-matting; PramaLLC/BEN3; PeterL1n/RobustVideoMatting | MIT; MIT; GPL-3 uso interno [V] |
| Câmera, cor, borda, desfoque, grão | Script próprio Python: OpenCV (LK + `estimateAffinePartial2D` + `warpAffine`), casamento de cor Lab, light wrap; FFmpeg (`gblur`, `noise`, `overlay`) | — | Livres |
| Ampliação (comparar 2) | FlashVSR v1.1 (nó smthemex/ComfyUI_FlashVSR) contra SeedVR2 3B nativo | JunhaoZhuang/FlashVSR-v1.1; SeedVR2 | Apache-2.0 [V]; Apache-2.0 [V2] |
| Interpolação (medida de boca) | RIFE 4.25 | hzwer/Practical-RIFE | MIT [V] |

**Tempo de placa previsto 🧮 (A6000 segura):** preparação e downloads 8 a 10 min (ComfyUI + Wan-Animate-2 17 GB como no R15, + ≈ 1 a 3 GB de recorte, + FlashVSR com base de 1,3B) → 3 gerações de 5 s (praia, rua, verde) ≈ 11 min → recortes 3 ferramentas × 3 vídeos ≈ 3 a 5 min → composição em CPU ≈ 3 min → ampliação FlashVSR e SeedVR2 num vídeo ≈ 6 min → RIFE + medidas ≈ 3 min → folga para erro 20 a 30 min. **Total 55 a 80 min = US$ 0,63 a 0,92 de placa**, mais **US$ 0,42** de 3 imagens-base → **≈ US$ 1,05 a 1,35.** Teto proposto: US$ 1,50.

**O que decide (medido e olhado):** movimento nas laterais (no R15: 1,5 a 2,7; meta: o mesmo nível da placa real), borda do recorte em cabelo e mão perto da lente (olho + quadro a quadro), identidade e boca iguais às de hoje (o recorte não deve mexer nelas), e custo por minuto.

**Depois, se a V1 passar:** (a) gerar 1 placa de cenário com Wan 2.2 I2V + lightx2v em laço (V2), ≈ US$ 0,4 a 1,0; (b) testar a V5 (Wan2.2-Animate em modo substituição sobre a placa, com reiluminação) para comparar costura e boca.

🧮 **Custo por minuto da V1 em produção** (geração + recorte + composição + FlashVSR): segura R$ 2,93 + 0,15 + 0,07 + 0,24 a 0,75 = **≈ R$ 3,4 a 3,9**; comunitária (R$ 1,24 a 1,40 de geração, R16a; demais × 0,48) ≈ **R$ 1,6 a 2,0**. A referência de R$ 2 a 2,50 só fecha em placa comunitária ou placa mais rápida; voz e boca ainda não estão nessa conta.

---

## 12. O que o ChatGPT sugeriu × o que conferi

| Sugestão | Situação |
|---|---|
| **SAM 3.1** | **Confirma**: existe (27/03/2026), segue por texto, licença própria que permite uso comercial [V]. **Corrige**: é segmentação (máscara dura), não recorte de cabelo; precisa de um recorte fino depois |
| **Robust Video Matting** | **Confirma** que serve: GPL-3 não obriga nada rodando no nosso servidor e a saída não é coberta [V, FAQ da GNU]; muito rápido [V]. **Ressalva**: modelo de 2021, mais fraco em cabelo e borrão; fica de reserva |
| **Light-A-Video** | Existe, código Apache-2.0 [V]. **Corrige**: é pesado e desnecessário se o personagem nasce com a luz da placa (V1/V2); só faz sentido na V3 |
| **MatAnyone 2** | Existe (CVPR 2026). **Corrige**: licença S-Lab 1.0, **só não comercial**; uso comercial exige contrato com os autores [V] |
| **LTX-Video Distilled só para cenários** | **Corrige**: a licença LTX obriga avisar que o conteúdo é gerado por máquina, e a placa entra no vídeo publicado [V, R16a]. Usar Wan 2.2 I2V + lightx2v (Apache-2.0) ou Kandinsky 6 Distill (MIT) |
| **FFmpeg + OpenCV** | **Confirma**: composição, câmera, cor, desfoque e grão; não há nó pronto para copiar o balanço da câmera [NV] |
| **Biblioteca de cenários** | **Confirma** a ideia (custo de uma vez, dilui em milhares de vídeos). **Acrescenta**: laço de 10 a 20 s para não se notar a repetição; e placa real de banco costuma ser melhor que placa gerada em gente e ondas 💭 |
| Não consegui verificar | Velocidade real de BiRefNet-HR, BEN3 e FlashVSR numa A6000; qualidade de recorte com mão borrada perto da lente; efeito do RIFE na boca; se o Genjutsu compõe em camadas |

---

## Fontes principais

- SAM 3.1: github.com/facebookresearch/sam3 (README e LICENSE) · ai.meta.com/blog/segment-anything-model-3 · docs.comfy.org/tutorials/utility/video-segment-sam3
- Recorte: github.com/PeterL1n/RobustVideoMatting · gnu.org/licenses/gpl-faq.html · github.com/ZhengPeng7/BiRefNet · huggingface.co/ZhengPeng7/BiRefNet_HR-matting · huggingface.co/PramaLLC/BEN2 · huggingface.co/PramaLLC/BEN3 · studio.aifilms.ai/blog/ben3-open-source-video-image-background-removal · github.com/pq-yang/MatAnyone (LICENSE) · github.com/pq-yang/MatAnyone2 · github.com/cvlab-kaist/VideoMaMa · arxiv.org/abs/2606.27339 · studio.aifilms.ai/blog/ltx-2-5-alpha-gen-open-source-video-matting
- Luz: github.com/bcmi/Light-A-Video · github.com/lllyasviel/IC-Light · arxiv.org/pdf/2605.28811 (HarmoVid) · arxiv.org/html/2509.07472 (AnyPortal) · gencompositor.github.io
- Câmera: github.com/georgmartius/vid.stab
- Placas geradas: huggingface.co/lightx2v/Wan2.2-Lightning · huggingface.co/lightx2v/LightWan2.2-A14B · runpod.io/articles/guides/best-gpu-for-ai-video · blog.comfy.org/p/wan22-flf2v-comfyui-native-support · civitai.com/models/1931348 · huggingface.co/kandinskylab/Kandinsky-6.0-Pro-distill-5s-Diffusers · huggingface.co/tencent/HunyuanVideo-1.5 · R16a seção 3 (licença LTX)
- Bancos: pexels.com/license · pexels.com/api/documentation · pixabay.com/service/license-summary · pixabay.com/service/terms · mixkit.co/license · coverr.co/license · help.videvo.net/article/27-license-types-and-usage
- V4/V5: github.com/ali-vilab/VACE (wiki) · huggingface.co/alibaba-pai/Wan2.2-VACE-Fun-A14B · huggingface.co/Wan-AI/Wan2.2-Animate-14B · docs.comfy.org/tutorials/video/wan/wan2-2-animate · docs.comfy.org/built-in-nodes/WanAnimate2ToVideo · comfy.org/hub (fluxos Wan2.2 Animate Character Replacement)
- Ampliação: github.com/OpenImagingLab/FlashVSR · huggingface.co/JunhaoZhuang/FlashVSR-v1.1 · comfy.icu/extension/aireet__flashvsr-sm89-ops · github.com/numz/ComfyUI-SeedVR2_VideoUpscaler · catalog.ngc.nvidia.com (Maxine VFX Video Super Resolution)
- Interpolação: github.com/hzwer/Practical-RIFE · github.com/GSeanCDAT/GIMM-VFI (LICENSE) · docs.comfy.org/tutorials/utility/frame-interpolation
- Referências: higgsfield.ai/blog/higgsfield-genjutsu · help.runwayml.com (Act-Two, via resumo de busca)
