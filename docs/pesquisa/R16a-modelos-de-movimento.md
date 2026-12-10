# R16a — Modelos de movimento: SCAIL-2, Wan-Animate-2, LTX 2.5, novos candidatos e preço das placas (2026-12-10)

Só pesquisa na internet. Nenhum gasto, nenhuma placa ligada. Marcas: **[V]** conferido na fonte primária (GitHub, Hugging Face, docs.comfy.org, artigo); **[V2]** fonte secundária (blog, guia, terceiro); **[NV]** não conferido; 🧮 conta minha a partir de números com fonte; 💭 opinião minha. Câmbio US$ 1 = R$ 5,73.

## 0. Resumo em 10 linhas (para o dono)

1. **O Wan-Animate-2, que já usamos, continua sendo a melhor aposta para boca.** Ele lê o vídeo original direto, na resolução cheia. O SCAIL-2 lê o vídeo-guia em **metade da resolução**, e os próprios autores colocam "boca certa em cenas de fala" como trabalho futuro.
2. **Vale um teste curto do SCAIL-2**, no mesmo trecho, porque terceiros dizem que ele segura melhor o rosto em resolução baixa. Mas a expectativa para a boca é menor.
3. **O jeito mais barato de baixar o custo não é trocar de modelo, é trocar de placa ou de "nuvem".** Na nuvem segura do RunPod, o custo por minuto fica quase igual em A6000, 5090, L40S e RTX PRO 6000 (R$ 2,3 a 2,8/min). Na nuvem comunitária ele cai para R$ 0,74 a 1,78/min, mas as máquinas são menos confiáveis.
4. **A RTX PRO 6000 (96 GB) é cerca de 3,5 a 4 vezes mais rápida que a A6000** pelo mesmo custo por vídeo. Cabe tudo nela, até 720p e o cache do modelo dentro da placa. Serve para entregar mais rápido, não para economizar.
5. **O Wan-Animate-2 não tem entrada de áudio.** Para a boca ficar fiel, os controles são a força do guia (`pose_strength`), a resolução e a taxa de quadros. Não há controle específico de rosto.
6. **A versão "Lite" (tempo real) não saiu.** O artigo diz que ela precisa de 4 placas para ser tempo real. O controle de câmera é por texto, e não há arquivo extra.
7. **LTX 2.5 não serve como motor principal.** Não existe controle de movimento oficial para a 2.5 (só para a 2.3), terceiros dizem que o rosto humano de perto ainda é fraco, e a licença **obriga a avisar que o conteúdo foi feito por máquina**. A peça "LipDub" (versão 2.3) pode servir só como retoque de boca, mais tarde.
8. **Viggle Remake e MiniMax H3:** o Brasil é permitido, mas a licença proíbe usar os **resultados** fora do território (EUA, União Europeia, Reino Unido e Coreia ficam de fora). Para vídeo de rede social que circula no mundo, e gerado em servidor que pode estar nos EUA, o risco jurídico é alto. Fica fora.
9. **ReXMo** (artigo de 03/11/2026) não tem pesos. **HappyWan** não tem pesos. O **LongCat-Avatar 1.6** (novembro) tem pesos MIT, mas cria a pessoa a partir de foto e áudio: não copia a atuação do vídeo.
10. **Próximo passo:** uma sessão de A6000 (cerca de US$ 0,90) para ajustar o Wan-Animate-2 (força do guia, 24 e 30 qps) e comparar com o SCAIL-2. Depois, uma sessão curta numa placa rápida para medir a velocidade de verdade.

---

## 1. SCAIL-2 (zai-org)

### 1.1 Modo `animate`: o que ele copia do vídeo-guia

- **Condicionamento:** no modo "ponta a ponta", o próprio vídeo-guia entra como condição. Não precisa de esqueleto: *"For animation mode, `--pose` can be an end-to-end driving video or a pose-rendered video"* [V, github.com/zai-org/SCAIL-2]. O artigo diz que o modelo concatena a informação visual latente direto na sequência, sem esqueleto nem fundo mascarado [V, arxiv.org/abs/2606.10804]. Também aceita, como opção, malha 3D (SAM3D-Body) ou esqueleto NLF [V, tabela 3 do artigo].
- **A máscara é obrigatória, mesmo no modo animar:** *"The mask is a critical input to SCAIL-2 even in Animation Mode"*. Sem máscara correta, *"Animation mode collapse into Replacement-Mode behavior"* [V, GitHub]. Na prática, entra o SAM 3.1 no fluxo.
- **O vídeo-guia entra em metade da resolução:** no nó nativo, `pose_video` é *"downscaled to half the main resolution"* [V, docs.comfy.org/built-in-nodes/WanSCAILToVideo]. 💭 Saindo em 512×896 com o rosto em 27% da altura, a boca do guia chega ao modelo com poucos pixels. Esse é o motivo técnico mais forte para esperar boca pior que a do Wan-Animate-2, que recebe o guia na resolução cheia (seção 2.7).
- **Rosto e boca:** o artigo **não mede expressão nem boca**. Nas limitações, diz que quer estender o método para *"accurate lip-syncing for talking scenes"* [V, arxiv.org/html/2606.10804v3]. A LoRA DPO *"also improved the synchronization of the lips and eyes"* [V, GitHub]. **Resposta:** ele transfere o corpo e, de forma implícita, o rosto, porque o vídeo entra inteiro. Os autores, porém, admitem que a boca em fala ainda não está resolvida.

### 1.2 Configuração acelerada

- **No README oficial:** LoRA `lightx2v_I2V_14B_480p_cfg_step_distill_rank128_bf16.safetensors` (repo Lightx2v), `--lora_alpha 1.0 --sample_steps 8 --sample_shift 1 --sample_guide_scale 1.0` [V, GitHub]. **Os 8 passos existem.**
- **No modelo pronto do ComfyUI ("SCAIL-2 Int8: Substituição de personagens"):** LoRA lightx2v rank64 com força 0,8, **6 passos**, CFG 1, euler/simple, shift 5. Sem a LoRA: 40 passos, CFG 5. LoRA DPO com força 1,0. Resolução 896×512, segmentos de 81 quadros com 5 de sobreposição [V, comfy.org/pt-BR/hub/workflows/scail-2-int8-character-replacement].
- **Arquivos em `Comfy-Org/SCAIL-2`** [V, API do HF; bytes exatos]:

| Arquivo | Tamanho |
|---|---|
| `diffusion_models/wan2.1_14B_SCAIL_2_fp16.safetensors` | 32,79 GB |
| `diffusion_models/wan2.1_14B_SCAIL_2_fp8_scaled.safetensors` | 17,69 GB |
| `diffusion_models/wan2.1_14B_SCAIL_2_int8_convrot.safetensors` | 16,65 GB |
| `diffusion_models/wan2.1_14B_SCAIL_2_mxfp8.safetensors` | 17,15 GB |
| `diffusion_models/wan2.1_14B_SCAIL_2_nvfp4_mxpf8_mix.safetensors` | 11,02 GB (só placas Blackwell: 5090, RTX PRO 6000) |
| `loras/wan2.1_SCAIL_2_DPO_lora_bf16.safetensors` | 1,23 GB |
| `loras/wan2.1_SCAIL_2_relight_lora_bf16.safetensors` | 1,23 GB |

  A LoRA lightx2v rank64 (0,74 GB) vem de outro repositório. O mesmo arquivo está em `Comfy-Org/Wan-Animate-2/loras` [V]. Também é preciso o `sam3.1_multiplex_fp16.safetensors` [V, docs.comfy.org/tutorials/video/zai/scail2].
- **VRAM:** nenhum número oficial [NV]. 🧮 Os pesos int8 têm o mesmo tamanho dos do Wan-Animate-2 (16,65 GB). 💭 O pico deve ficar parecido com o nosso (35 a 39 GB na A6000), somando o SAM 3.1.
- **Nó e versão:** nós nativos `WanSCAILToVideo` e `SCAIL2ColoredMask`, mais o rastreamento SAM3. A doc só diz "atualize para a versão mais recente", sem número mínimo [V]. A integração entrou pelo PR 14373 (09/06/2026) e as várias referências pelo PR 14509 (17/06/2026) [V, GitHub].
- **Segmento:** 81 quadros, passo de 76 (5 de âncora). Lados múltiplos de 32 no nó (a doc do tutorial diz 16). 512p e 704p [V]. **O ComfyUI não enfileira os segmentos sozinho:** cada segmento é rodado à parte [V, doc do tutorial]. Para vídeo de 30 a 60 s, isso pede o nosso próprio laço de script.
- **Tempos de terceiros (5090, 4090, A6000):** **nenhum encontrado** [NV]. A única pergunta pública sobre a 5090, no fórum do repositório, ficou sem resposta [V, huggingface.co/Comfy-Org/SCAIL-2/discussions/1].
- **Alerta sobre int8 em placa Ampere (A100, A6000):** um relato no ComfyUI diz que int8 convrot ficou mais lento que fp8 na A100. O mantenedor explicou que o int8 da A100 é só cerca de 2× mais rápido que fp16, contra cerca de 4× nas séries 30, 40 e 50. Na A6000, o int8 do LTX-2.3 empatou com bf16 (22 s/it) [V2, github.com/Comfy-Org/ComfyUI/issues/14824]. 💭 Parte da nossa lentidão na A6000 pode vir daí. Numa placa Blackwell, fp8 ou nvfp4 deve render mais.

### 1.3 Comparação honesta SCAIL-2 × Wan-Animate-2 em pessoa falando de perto

- **Nenhuma comparação controlada de terceiros** com o Wan-Animate-**2** em rosto de perto [NV].
- **Dreamerland** (sem data, não diz qual Wan-Animate): para *"close-ups, talking, singing"*, o Wan-Animate *"looks the most natural"*. O SCAIL-2 pode ser menos detalhado em *"tiny, subtle facial expressions"*. Por outro lado, *"Face is always degraded in Wan-Animate in low res"*, e o SCAIL-2 seria mais estável em resolução baixa [V2, docs.dreamerland.ai].
- **Um usuário no X** comparou o SCAIL **1** com o Wan 2.2 Animate: *"SCAIL performs worse in both lip sync and hand track"* [V2, anterior ao SCAIL-2].
- **Artigo do SCAIL-2:** em métricas de dança e estúdio, empata ou passa o Wan-Animate (v1). Exemplo: FVD 287 contra 305 [V]. Nenhuma métrica de boca. A comparação com o Kling 3.0 aparece só num gráfico de preferência, sem números no texto [V].
- 💭 **Conclusão:** para boca, o SCAIL-2 provavelmente perde. Vale um teste de 5 s só para confirmar, e porque ele pode ganhar em estabilidade de rosto a 480p.

### 1.4 Licença

- **Código: Apache 2.0** [V, GitHub]. **Pesos: MIT** no card do HF (zai-org e Comfy-Org) [V]. As duas permitem uso comercial.

---

## 2. Wan-Animate-2

**(a) Lite e câmera.** O **Lite não foi publicado.** A lista de modelos da Wan-AI no HF termina em `Wan2.2-Animate-2-14B-Distilled-Diffusers` (06/08/2026), e `Comfy-Org/Wan-Animate-2/diffusion_models` tem só 4 arquivos: bf16 e int8 da base e da destilada, de 32,79 GB e 16,65 GB [V, API do HF]. O blog do Comfy cita o Lite, mas não há arquivo dele [V]. O artigo diz que o Lite chega a **24 qps em 400×720 usando 4 placas** em paralelo, com 3 passos e blocos de 8 quadros [V, arxiv.org/html/2608.06009]. Mesmo publicado, não é para placa única. **Câmera:** o artigo descreve uma LoRA de ponto de vista (48 ângulos, controlada por texto como "right 60-degree view"), mas **ela não está publicada**. O ComfyUI só cita controle de câmera "por texto" [V].

**(b) Tempos de terceiros em 5090 e 4090.**
- **RTX 4090**, int8 convrot + LoRA lightx2v: *"Generation time: 120 seconds"*, com *"GPU memory: 45GB (24GB VRAM + 21GB shared memory)"* [V2, note.com/kongo_jun]. Resolução e número de quadros não informados. **Não coube nos 24 GB:** transbordou para a memória do sistema (no Windows).
- **RTX 5090:** nenhum tempo publicado [NV].
- **GGUF:** existe `realrebelai/Wan-Animate-2_GGUFs`, com pasta `Distilled` [V, API do HF; tamanhos não listados]. fp8 oficial: não há, só bf16 e int8. NVFP4 do Animate-2: não encontrado [NV].
- 💭 Para 24 GB: int8 com descarregamento na memória do sistema, ou GGUF Q4/Q5. Na 5090 (32 GB), int8 + cache na memória do sistema deve caber em 480p.

**(c) Acelerações.**
- **`WanAnimate2Cache`** guarda as ativações do ramo do vídeo-guia e *"roughly halves generation time"*. Custa cerca de 12,5 GB de memória do sistema em 480×832×81 quadros; com `dtype` int8 a metade, com int4 um quarto. Pode ficar `cpu` ou `gpu`; a doc diz que na GPU *"may be faster"*, mas normalmente não cabe. Com janelas de contexto, use o agendamento `static_standard` [V, docs.comfy.org/built-in-nodes/WanAnimate2Cache]. 💭 Numa placa de 96 GB, o cache na GPU deve caber e acelerar mais.
- **Cache de passos (EasyCache nativo, TeaCache, MagCache):** o EasyCache é nativo e "experimental", sem números [V, docs.comfy.org/built-in-nodes/EasyCache]. 💭 Com só 4 passos, esse tipo de cache quase não tem o que pular. Não priorizar.
- **SageAttention e torch.compile:** comuns no ecossistema Wan, mas **nenhuma medição com o Animate-2** foi encontrada [NV].
- **LoRA de 2 passos:** nada encontrado para o Animate-2 [NV].
- **Troca de blocos (block swap):** existe no wrapper do Kijai para Wan 2.x [V2]. Não achei confirmação de que o wrapper suporte o Animate-2 [NV]. O caminho oficial é o nativo.

**(d) Vídeo longo.**
- **ComfyUI:** o fluxo modelo usa um laço nativo (`StartLoop`/`EndLoop`, **exige ComfyUI 0.36.0+**). Cada volta faz 81 quadros e as seguintes acrescentam 80, até cobrir o vídeo-guia inteiro [V, docs.comfy.org/tutorials/video/wan/wan-animate-2]. O nó tem `continue_motion` (usa o último quadro da volta anterior) e `video_frame_offset` [V].
- **Código oficial:** janela de 81 quadros, **1 quadro de sobreposição** (`first_num = 1`), e o último quadro decodificado vira âncora da janela seguinte [V, pipelines/wan_animate_2_pipeline.py]. O blog do Comfy também cita janelas de contexto junto com o cache [V].
- **Deriva de identidade em 30 a 60 s:** nenhum número publicado para o Animate-2 [NV]. Dicas de terceiros: imagem-base nítida e no mesmo enquadramento do guia; evitar rosto pequeno e mão na frente do rosto [V2]. 💭 Com âncora de um quadro só, a deriva tende a acumular. `reference_image_strength` acima de 1 *"reduces drift"* (doc do nó) [V]. Nos cortes do vídeo, o certo é cortar o guia por cena e gerar cada cena a partir da imagem-base.

**(e) Taxa de quadros.** **Não há taxa de treino declarada.** Os arquivos de configuração oficiais usam **16 qps** (base e destilada). O código oficial usa **24 qps por padrão** e a interface web usa **30**. O vídeo-guia é **reamostrado para a taxa pedida**, escolhendo quadros sem interpolar [V, infer/*.yaml, infer/wan_animate_2_demo.py e pipeline]. Nenhuma recomendação oficial para a boca [V]. 💭 A nossa medida (ritmo do queixo 0,72 a 30 qps contra 0,43 a 0,57 a 16 qps) é a melhor evidência disponível. Corrigindo o R15: o "30 qps" não é a taxa oficial de treino, é o padrão da interface web. O custo sobe na proporção: 30 qps gera 1,9 vez mais quadros que 16 qps.

**(f) Áudio.** **Não existe entrada de áudio.** O código só extrai o áudio e o recoloca no fim [V, pipeline].

**(g) Parâmetros que mexem no rosto e na boca** (nó `WanAnimate2ToVideo`) [V, docs.comfy.org/built-in-nodes/WanAnimate2ToVideo]:
- `pose_strength` (padrão 1,0; até 10): *"higher amplifies"* a aderência ao guia. 💭 É o primeiro botão a testar para a boca (1,2 e 1,5).
- `pose_start_percent` e `pose_end_percent`: terminar antes *"can loosen fine detail"*. Manter 0 a 1.
- `reference_image_strength`: mais alto reduz a deriva. Mais baixo solta a aparência.
- `positive_pose`: um texto só para o ramo do movimento. 💭 Dá para descrever "falando, articulando bem a boca".
- `clip_vision_output_pose`: CLIP do primeiro quadro do guia.
- **Não há recorte de rosto nem controle específico de rosto**, nem no nó nem no código oficial [V]. O guia entra na mesma área da saída (`resize_by_area`). Logo, **gerar em resolução maior aumenta os pixels da boca no guia**. 💭 Alternativa barata: recortar o vídeo-guia mais fechado no rosto, gerar e recompor (a testar).

---

## 3. LTX 2.5 (Lightricks)

- **Lançamento:** anunciado em 11/08/2026 [V2, VentureBeat e NYU Shanghai RITS]. O repositório no HF foi criado em 23/07/2026 [V, API do HF]. São 22B parâmetros, com vídeo e áudio gerados juntos [V, huggingface.co/Lightricks/LTX-2.5].
- **Caminho aberto de "vídeo-guia + imagem + áudio original":** **não existe pronto para a 2.5.**
  - O controle de movimento oficial (IC-LoRA "Union", com bordas, profundidade e pose, mais "Motion Track") é da **LTX-2.3**. O guia entra em **metade da resolução** [V, ltx.io/model/capabilities/video-motion-control].
  - Lista de modelos da Lightricks no HF: as IC-LoRAs da 2.5 são de detalhe, restauração, HDR, dia para noite, "Ingredients" e outras. **Nenhuma de pose ou movimento** [V, API do HF].
  - Há a **IC-LoRA LipDub (base 2.3)**, com controle "Video & Audio" e referência na mesma resolução da saída. Usa o fluxo dub-it, e o pipeline do repositório a descreve como *"rephrasing while matching speaker identity and lip movements"* [V, huggingface.co/lightricks/ltx-2.3-22b-ic-lora-lipdub e github.com/Lightricks/LTX-2]. Não está claro se aceita **o áudio original** para só ressincronizar [NV]. Alguém diz que LoRAs da 2.3 funcionam na 2.5, mas isso não está confirmado [V2].
  - Há também o pipeline A2V, que gera vídeo a partir de áudio [V, GitHub].
- **Roda local:** 5090: 720p, 24 qps, 4 s em cerca de 25 s (dado da NVIDIA). Com 8 s, cerca de 3 min, porque os pesos não cabem e são transferidos aos pedaços [V2, runaihome.com]. 4090: int8 com cerca de 22,7 GiB no pico; clipes de 10 s podem travar na decodificação [V2]. A6000: o int8 não ficou mais rápido que bf16 [V2, issue 14824]. Versões: bf16 de cerca de 42 GB, int8 convrot e NVFP4 [V, card do HF].
- **Qualidade de rosto de perto:** *"isn't yet suitable for a hero shot of a human face"*; o Wan seria mais fotorrealista em rosto, pele e cabelo [V2, runaihome.com]. Nenhuma medida de boca [NV].
- **Licença (LTX-2 Community License, 05/01/2026):** grátis abaixo de **US$ 10 milhões de receita anual**, somando afiliadas e coligadas [V, texto da licença em scancode-licensedb]. Os resultados são do usuário [V]. Hospedar para terceiros é permitido [V]. Uma agência que vende vídeos cabe no limite de receita. 💭 Uma cláusula proíbe produto que *"directly compete with Licensor's commercial products"*, e uma fábrica de vídeo concorre com o app da Lightricks. É risco interpretativo. **Ponto crítico: o anexo A, item 5, proíbe publicar conteúdo gerado por máquina sem *"expressly and intelligibly disclaiming"* que é gerado por máquina** [V]. Isso conflita com "sem dar para dizer que é IA". Na prática, obriga o rótulo de IA nos vídeos em que entrar LTX. O Wan e o SCAIL (Apache e MIT) não têm essa cláusula.
- 💭 **Veredito:** não é motor principal. A LipDub 2.3 entra no máximo como passe de boca futuro, e com o rótulo obrigatório.

---

## 4. Outros candidatos abertos de 2026

| Candidato | Pesos públicos | Licença | VRAM | Vale teste? |
|---|---|---|---|---|
| **ReXMo** (troca de personagem preservando expressão; arXiv 2611.04633, v1 em 03/11/2026, v2 em 09/12/2026) | **Não**: nenhum link de código ou pesos [V, arxiv.org/abs/2611.04633] | — | — | **Não.** Só acompanhar. O "adaptador de expressão" é exatamente o que queremos |
| **HappyWan** | **Não**: não aparece na lista da Wan-AI no HF [V]; guia de terceiros diz "sem pesos, código ou licença" em 07/12/2026 [V2] | Fechado | — | **Não.** No máximo régua paga |
| **Viggle Remake / Viggle-Animate** (sobre o MiniMax H3) | Sim [V, huggingface.co/Viggle/Viggle-Remake] | MiniMax H3 Community License: território = mundo **menos UE, Reino Unido, Coreia e EUA**; **o uso dos resultados fora do território "is not authorized"** (seção V.4); autorização prévia acima de US$ 20 mi de receita; arquivo NOTICE obrigatório ao distribuir [V, LICENSE do MiniMax-H3] | Remake: bf16 com 80 GB ou mais; GGUF de 14,3 a 22,3 GB numa placa de 12 a 24 GB; 5090 com cerca de 60 GB de RAM. Tempo na 5090: janela de 345 quadros a 1280×736 em cerca de 28 min [V] | **Não, por licença.** O Brasil é permitido, mas vídeo de rede social é visto nos EUA e na UE, e a placa do RunPod pode estar nos EUA (a licença não fala do local do servidor) [V]. O Animate antigo aceita `--audio`, que faz a boca seguir a fala [V], ponto técnico interessante. 🧮 Custo: 28 min de 5090 por 14,4 s = cerca de 117 min de placa por minuto de vídeo ≈ US$ 1,34/min na comunitária (R$ 7,7) em 720p |
| **Openjutsu** (H3 + LoRA) | Código MIT; modelo H3 | Mesma trava do H3 | — | **Não**, mesmo motivo |
| **Bernini-R** (ByteDance) | Sim | Apache 2.0 [V] | Referência: H100; exemplos em 8 placas; 480p a 16 qps por padrão [V, huggingface.co/ByteDance/Bernini-R] | **Não agora.** É editor geral (troca de roupa, objeto por referência). Não fala de boca nem de expressão. 💭 Pode servir para trocar roupa ou objeto mantendo o movimento, em outra frente |
| **LongCat-Video-Avatar 1.6** (Meituan; 13/11/2026 [V2, comfyui-wiki]) | Sim [V] | MIT [V] | bf16 cerca de 30 GB, int8 cerca de 15 GB [V2]; exemplos com 2 placas; 8 passos [V] | **Não para este caso.** Faz pessoa falando a partir de foto e áudio e não copia a atuação do vídeo. Ficou em 2º numa votação de 6 sistemas, atrás de um fechado [V]. 💭 Candidato para "criar do zero" ou para cenas sem vídeo-guia; ainda sem nó no ComfyUI [V2] |
| **Lançamentos de out a dez/2026 no HF** com "animate" | Só LoRAs de estilo para o H3 (out e nov) [V, busca na API do HF] | — | — | Nada novo relevante para trocar pessoa com boca |

---

## 5. Preço e velocidade das placas no RunPod (hoje)

**Preços por hora** [V, runpod.io/pricing; a página diz que não há instância "spot"]:

| Placa | VRAM | SEGURA | COMUNITÁRIA |
|---|---|---|---|
| RTX A6000 | 48 GB | 0,69 | 0,33 |
| A40 | 48 GB | 0,59 | 0,35 |
| L40S | 48 GB | 1,09 | 0,79 |
| L40 | 48 GB | 0,82 | 0,69 |
| RTX 6000 Ada | 48 GB | 1,09 | 0,74 |
| RTX 4090 | 24 GB | 0,89 | 0,34 |
| RTX 5090 | 32 GB | 1,39 | 0,69 |
| A100 PCIe / SXM | 80 GB | 2,09 / 2,19 | 1,19 / 1,39 |
| H100 PCIe / SXM / NVL | 80 / 80 / 94 GB | 2,89 / 4,39 / 3,19 | 1,99 / 2,69 / 2,59 |
| RTX PRO 6000 | 96 GB | 2,69 | 1,69 |
| H200 | 141 GB | 5,29 | 3,59 |
| B200 | 180 GB | 8,99 | 5,98 |

**Velocidade relativa em Wan 2.2 14B** (teste do próprio RunPod: 1280×704, 81 quadros, 20 passos, modelo pronto do ComfyUI; segundos por clipe) [V2, runpod.io/articles/guides/best-gpu-for-ai-video]: A6000 2.616 s (fp16) e 2.654 s (fp8); A40 2.810; L40S 1.464; 5090 1.297 (fp16); 4090 1.546 (fp8); A100 SXM 1.290; H100 SXM 652; **RTX PRO 6000 734 (fp16) e 656 (fp8)**; B200 538.

🧮 **Custo provável por minuto de vídeo** do nosso campeão (Wan-Animate-2 destilado, 4 passos, 480p; 199 s na A6000 para 5,06 s), escalado pela velocidade relativa acima. Só geração, sem o tempo fixo de 6 min por sessão:

| Placa | Fator vs A6000 | R$/min SEGURA | R$/min COMUNITÁRIA |
|---|---|---|---|
| A6000 | 1,0 (medido) | **2,59** (medido) | 1,24 |
| A40 | 0,93 | 2,38 | 1,41 |
| RTX 5090 | 2,0 | 2,59 | 1,28 |
| RTX 4090 (24 GB, cabe mal) | 1,7 | 1,95 | **0,74** |
| L40S | 1,8 | 2,29 | 1,66 |
| RTX PRO 6000 (fp16 / fp8) | 3,6 / 4,0 | 2,83 / 2,50 | 1,78 / 1,57 |
| H100 SXM | 4,0 | 4,11 | 2,52 |
| A100 SXM | 2,0 | 4,06 | — |

Ressalvas: o fator vem de outro modelo, 720p, 20 passos e fp16/fp8. O nosso caso é int8, 480p e 4 passos. O int8 rende relativamente menos em Ampere (A6000, A100) e mais nas séries 40 e 50 (issue 14824) [V2], o que favoreceria 4090, 5090 e PRO 6000 além da tabela. 💭 **Leitura:** na nuvem segura, o custo por vídeo é quase igual entre placas; trocar de placa só muda a rapidez. O menor custo provável é a **4090 ou a A6000 comunitárias** (R$ 0,74 a 1,24/min). A 4090 tem o risco dos 24 GB e o histórico de máquina defeituosa (R15). A **RTX PRO 6000** é a melhor para produção rápida e sem aperto de memória: cache na GPU, 720p e nvfp4 do SCAIL-2.

---

## 6. O que o ChatGPT afirmou × o que eu consegui confirmar

| Afirmação | Situação |
|---|---|
| SCAIL-2 "lançado em junho/2026" | **Confirmado**: 09/06/2026 [V] |
| SCAIL-2 "8 passos com LightX2V" | **Confirmado** no README (8 passos, rank128, alpha 1,0) [V]. O fluxo pronto do ComfyUI usa **6 passos**, rank64, força 0,8 [V] |
| SCAIL-2 "múltiplas referências" | **Confirmado** (13/06; ComfyUI em 17/06) [V] |
| SCAIL-2 "vídeo longo" | **Em parte**: há encadeamento com 5 quadros de âncora, mas o ComfyUI **não enfileira sozinho** [V]. Nenhuma medida de deriva [NV] |
| LTX 2.5 "lançado em 11/08/2026" | **Confirmado** como data do anúncio [V2]; repositório criado em 23/07 [V] |
| LTX 2.5 "áudio e vídeo juntos" | **Confirmado** [V] |
| LTX 2.5 "controle de movimento + condicionamento por áudio" | **Não confirmado para a 2.5.** O controle de movimento oficial é da 2.3; a 2.5 não tem IC-LoRA de pose. O A2V existe no repositório, mas não combinado com pose [V] |
| LongCat Video Avatar 1.6 "lançado em novembro/2026" | **Confirmado por fonte secundária** (13/11) [V2]. O card do HF não traz data |
| Wan-Animate-2 "lançado em 07/08/2026" | **Confirmado** [V] |
| Wan-Animate-2 "usa o vídeo original direto como condicionamento" | **Confirmado** no artigo e no código: sem extrator de pose, guia na resolução cheia [V] |
| Wan-Animate-2 "Lite sem pesos confirmados" | **Confirmado**: não há pesos do Lite [V] |
| ReXMo "03/11/2026, sem pesos confirmados" | **Confirmado**: v1 em 03/11/2026, nenhum link de pesos [V] |

---

## 7. O que vale testar na placa, em que ordem, com custo previsto

Base: A6000 SEGURA US$ 0,69/h, sessão de 60 a 80 min = **US$ 0,69 a 0,92 por sessão**. O mesmo trecho de 5 s do médico (`prova16/renan5_720.mp4`) e a mesma imagem-base, medidos com `medir_boca.py` e `medir_identidade.py`.

| Ordem | Teste | O que decide | Placa / tempo | Custo previsto | Nota 💭 |
|---|---|---|---|---|---|
| 1 | **Wan-Animate-2: ajuste de boca.** 4 passos, 480p; `pose_strength` 1,0 / 1,3 / 1,6; guia e saída a 24 e a 30 qps; `positive_pose` descrevendo a fala; `reference_image_strength` 1,0 e 1,3 | Se dá para passar do ritmo de queixo de 0,70 sem mudar de modelo, e quanto custa cada qps | A6000 segura, uma sessão (8 a 10 rodadas de cerca de 200 a 380 s) | **US$ 0,80 a 0,92** | 85 |
| 2 | **SCAIL-2 modo animar** (`replacement_mode=false`), int8 + lightx2v 6 e 8 passos + DPO, 512×896, mesmo trecho; anotar o pico de VRAM e o tempo | Se ele empata ou passa na boca e no rosto, e o custo por minuto | A6000 segura; pode ir **na mesma sessão** do teste 1 se ela já tiver o ComfyUI atualizado (+17 GB de pesos e SAM 3.1, cerca de 3 min a mais para baixar) | **US$ 0,35 a 0,50** a mais (ou 0,69 a 0,92 numa sessão própria) | 55 |
| 3 | **Velocidade real numa placa rápida:** o vencedor dos testes 1 e 2, com cache na **GPU**, em RTX PRO 6000 (fp8/nvfp4 quando houver) **ou** 5090; 480p e 720p | Substitui o fator estimado da seção 5 por medida: segundos de placa por segundo de vídeo | PRO 6000 segura a US$ 2,69/h por cerca de 30 min = **US$ 1,35**; ou 5090 comunitária a US$ 0,69/h por 60 min = **US$ 0,69** (testar a máquina no 1º minuto) | **US$ 0,69 a 1,35** | 75 |
| 4 | **Vídeo de 30 s com cortes:** laço nativo do Wan-Animate-2 (ComfyUI 0.36+), uma geração por cena a partir da imagem-base; medir a deriva da identidade ao longo do vídeo | Consistência em vídeo de verdade | A6000 segura, uma sessão | **US$ 0,69 a 0,92** | 70 |
| 5 | **A6000 ou 4090 comunitária** com o mesmo fluxo, só para medir a confiabilidade e o tempo | Se a faixa de R$ 0,74 a 1,24/min é real | Comunitária, cerca de 40 min | **US$ 0,25 a 0,35** | 60 |
| — | LTX-2.3 LipDub como passe de boca | Só depois, se nada passar de 0,70; exige rótulo de IA por licença | — | — | 30 |
| — | Viggle Remake / H3 | Fora, por licença (uso dos resultados fora do território) | — | — | 10 |

**Total dos testes 1 a 4:** 🧮 cerca de **US$ 2,5 a 3,6**.

---

## Fontes principais

- github.com/zai-org/SCAIL-2 · huggingface.co/zai-org/SCAIL-2 · huggingface.co/Comfy-Org/SCAIL-2 · arxiv.org/html/2606.10804v3
- docs.comfy.org/tutorials/video/zai/scail2 · docs.comfy.org/built-in-nodes/WanSCAILToVideo · comfy.org/pt-BR/hub/workflows/scail-2-int8-character-replacement
- huggingface.co/Wan-AI/Wan2.2-Animate-2-14B · github.com/Wan-Video/Wan-Animate-2 (yaml, demo, pipeline) · arxiv.org/html/2608.06009 · huggingface.co/Comfy-Org/Wan-Animate-2
- docs.comfy.org/tutorials/video/wan/wan-animate-2 · docs.comfy.org/built-in-nodes/WanAnimate2ToVideo · docs.comfy.org/built-in-nodes/WanAnimate2Cache · docs.comfy.org/built-in-nodes/EasyCache · blog.comfy.org/p/wan-animate-2-is-now-available-in
- github.com/Comfy-Org/ComfyUI/issues/14824 · note.com/kongo_jun/n/nf13ff1236f98 · docs.dreamerland.ai/video/wan2.2-video/character-animation/wan-animate-vs-scail2
- huggingface.co/Lightricks/LTX-2.5 · github.com/Lightricks/LTX-2 · ltx.io/model/capabilities/video-motion-control · huggingface.co/lightricks/ltx-2.3-22b-ic-lora-lipdub · scancode-licensedb.aboutcode.org/ltx-2-cla-2026.LICENSE · venturebeat.com (LTX-2.5) · runaihome.com/blog/ltx-2-5-local-ai-video-hardware-guide-2026
- arxiv.org/abs/2611.04633 (ReXMo) · huggingface.co/MiniMaxAI/MiniMax-H3 (LICENSE e QA) · huggingface.co/Viggle/Viggle-Remake · huggingface.co/Viggle/Viggle-Animate · huggingface.co/ByteDance/Bernini-R · huggingface.co/meituan-longcat/LongCat-Video-Avatar-1.6 · comfyui-wiki.com/news/2026-11-13-longcat-avatar-1-6
- runpod.io/pricing · runpod.io/articles/guides/best-gpu-for-ai-video
