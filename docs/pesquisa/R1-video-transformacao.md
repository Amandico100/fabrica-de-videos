# R1 — Transformação de vídeo (troca de personagem, edição e geração) com modelos de pesos abertos

Data da pesquisa: 2026-12-09. Autor: agente de pesquisa (desk research na web ao vivo; nenhum modelo foi executado).

## 0. Como ler este relatório

Marcação de confiança usada em todo o texto:

- **[V]** verificado hoje em fonte primária (repositório oficial, model card, API do Hugging Face, página de preço do provedor).
- **[V2]** visto apenas em fonte secundária ou de fornecedor com interesse comercial (Viggle, Floyo, JutsuStudio, blogs). Tratar como alegação.
- **[NV]** não verificado. Inclui estimativas minhas.

Limites desta rodada, que afetam as conclusões:

1. **O orçamento de buscas da sessão acabou antes do fim.** Ficaram sem busca dedicada: declaração oficial sobre Wan 3.0 em redes sociais, tempos medidos de Wan2.2-Animate e SCAIL-2 em RTX 5090, e preço do Replicate.
2. **Reddit e YouTube não foram alcançados.** A busca não devolveu threads de r/StableDiffusion ou r/comfyui, e o acesso direto ao Reddit foi bloqueado. A pergunta 6 (opinião da comunidade) está respondida com fontes indiretas.
3. **Nenhuma geração foi rodada.** "Space funcionando" significa: estado `RUNNING` na API do Hugging Face e esquema de API acessível hoje. Não significa que um vídeo foi produzido de ponta a ponta.
4. A API do GitHub bateu no limite de requisições. Datas e licenças de repositórios vêm das páginas e READMEs lidos, não da API.

---

## 1. Resumo executivo

- **A lista da pesquisa anterior existe quase toda, mas tem um erro que muda o plano:** o **Wan-Animate-2 não tem modo de substituição**. Ele só faz animação: transfere o movimento para a imagem de referência e gera um fundo novo a partir do prompt. Quem troca a pessoa dentro do vídeo original, mantendo o cenário, continua sendo o **Wan2.2-Animate-14B** (2025) ou o **SCAIL-2**.
- **Apareceram candidatos mais fortes que não estavam na lista:** **SCAIL-2** (zai-org, MIT), **Viggle Remake** e **Viggle-Animate** (LoRAs e finetune sobre o MiniMax H3), **Openjutsu** (clone aberto do Genjutsu, sobre H3) e **Bernini-R** (ByteDance, Apache 2.0, edição com referência).
- **O melhor resultado aberto para "trocar a pessoa" hoje passa pelo MiniMax H3**, cuja licença exclui EUA, UE, Reino Unido e Coreia do Sul e exige exibir "MiniMax H3" em produtos comerciais. A alternativa de licença limpa é SCAIL-2 (MIT) ou Wan2.2-Animate (Apache 2.0).
- **A alegação de tempo real do JoyAI na RTX 5090 é real, mas só em 840×480 a 24 fps**, com FP8, SageAttention compilado da fonte, modo low-VRAM e o prompt enhancer desligado. 720p não cabe na 5090 (cerca de 46,5 GB).
- **HappyWan e Wan 3.0: não há declaração oficial de abertura de pesos.** O repositório oficial do HappyWan tem só um README.
- **Teste mais barato hoje:** API do Viggle Remake a US$ 0,01 por segundo no modo Normal, com 100 créditos grátis (US$ 1,00) em conta nova; ou SCAIL-2 em modo `replace` no WaveSpeedAI a US$ 0,04 por segundo (5 s = US$ 0,20). De graça: Spaces ZeroGPU listados na seção 9.
- **Não existe benchmark independente** comparando esses pipelines abertos com Genjutsu, Kling Motion Control ou Runway. A taxa de aprovação, que define o custo por segundo aprovado, só sai de teste próprio.

---

## 2. Verificação da lista proposta

| Item da hipótese | Existe? | Fatos verificados | Correção |
|---|---|---|---|
| JoyAI-Video-Edit 1.1 | Sim [V] | github.com/jd-opensource/JoyAI-Video-Edit; pesos em huggingface.co/jdopensource/JoyAI-Video-Edit; Apache 2.0; lançado em 2026-08-05; v1.1 em 2026-11-09 (`joyai_video_edit_dit_1101_face++.pth`); MMDiT de 16B | Nenhuma |
| Wan-Animate-2 base e destilado | Sim [V] | github.com/Wan-Video/Wan-Animate-2; huggingface.co/Wan-AI/Wan2.2-Animate-2-14B, mais `-Diffusers` e `-Distilled-Diffusers`; Apache 2.0; 2026-08-07 | **Só animação, sem modo replace.** O ID `Wan-AI/Wan-Animate-2-14B` não existe na API do HF |
| Wan2.2-Animate-14B | Sim [V] | huggingface.co/Wan-AI/Wan2.2-Animate-14B; Apache 2.0; 2025-09-19; modos animation e replacement | Nenhuma |
| Wan2.1-VACE-14B | Sim [V] | huggingface.co/Wan-AI/Wan2.1-VACE-14B; Apache 2.0; maio de 2025 | Nenhuma |
| Wan2.2 A14B | Sim [V] | `Wan-AI/Wan2.2-T2V-A14B` e `Wan2.2-I2V-A14B`; Apache 2.0; julho de 2025 | Nenhuma |
| LTX-2.5 | Sim [V] | huggingface.co/Lightricks/LTX-2.5; cerca de 22B; repositório com aceite de licença | Licença é a LTX-2.x Community License (grátis abaixo de US$ 10M de receita anual), não Apache |
| Kandinsky 6.0 Video | Sim [V] | github.com/kandinskylab/kandinsky-6; MIT; aberto em 2026-10-06; Lite 3B e Pro 29B | Nenhuma |
| MiniMax H3 | Sim [V] | huggingface.co/MiniMaxAI/MiniMax-H3; 33B; licença de 2026-08-02 | Restrição territorial confirmada no texto da licença |
| HappyWan e Wan 3.0 | Sim, fechados [V] | Só API (Alibaba Model Studio, fal, WaveSpeed). HappyWan foi lançado em 2026-12-07 [V2] | Nenhuma |

Candidatos novos, fora da lista:

| Modelo | Repositório e pesos | Licença | Data |
|---|---|---|---|
| SCAIL-2 | github.com/zai-org/SCAIL-2; huggingface.co/zai-org/SCAIL-2; reempacotado em huggingface.co/Comfy-Org/SCAIL-2 | Pesos MIT [V]; código Apache 2.0 [V2] | HF criado em 2026-06-09 [V]; arXiv 2606.10804 |
| Viggle-Animate | huggingface.co/Viggle/Viggle-Animate | Pesos sob a licença do H3; código Apache 2.0 [V] | 2026-09-04 [V2] |
| Viggle Remake | huggingface.co/Viggle/Viggle-Remake | Pesos sob a licença do H3; código Apache 2.0 [V] | HF criado em 2026-10-22 [V]; anúncio em 2026-11-04 [V2] |
| Openjutsu | github.com/D3voz/openjutsu | Código MIT [V]; modelos com licenças próprias | 2026-10-26 [V2] |
| Bernini-R | github.com/bytedance/Bernini; huggingface.co/ByteDance/Bernini-R | Apache 2.0 [V] | 2026-06-01 [V] |
| EverAnimate | github.com/vita-epfl/EverAnimate; huggingface.co/epfl-vita/everanimate | MIT, "para pesquisa" [V] | arXiv 2605.15042, maio de 2026 |

---

## 3. Pergunta 1 — Troca de personagem e transferência de movimento

### 3.1 Tabela de candidatos

| Campo | Viggle Remake (LoRA `swap` sobre H3) | SCAIL-2 (modo replace) | Wan2.2-Animate-14B (Mix/replace) | Wan-Animate-2 |
|---|---|---|---|---|
| Faz replace mantendo o cenário original? | Sim [V] | Sim, `replace_mode=true` com máscara SAM 3.1 [V] | Sim [V] | **Não** [V] |
| Licença | MiniMax H3 Community License: exclui EUA, UE, Reino Unido e Coreia; exige exibir "MiniMax H3" em produto comercial; autorização acima de US$ 20M de receita [V] | MIT [V] | Apache 2.0 [V] | Apache 2.0 [V] |
| Base | MiniMax H3 `ref2va` + 2 LoRAs rank 256 [V] | Wan 2.1 14B [V] | Wan 2.2 I2V 14B [V] | Wan 2.2 14B [V] |
| Entrada | Vídeo fonte + 1 a 4 frames pintados + prompt de 6 seções [V] | Vídeo + imagem de referência; prompt opcional [V] | Vídeo + imagem; exige pré-processamento (DWPose e máscara) [V] | Vídeo + imagem + prompt [V] |
| Resolução | Exemplos em 832×480 e 1280×736 [V] | 512p e 704p; replace "melhor em 704p"; lados múltiplos de 32 [V] | Área alvo 1280×720; lados múltiplos de 16 [V] | 480p e 720p [V] |
| Frames por rodada | 90 a 345 frames a 24 fps (3,75 a 14,4 s); contagem = 17n+5; recomendado até 294 [V] | 81 frames por segmento [V] | 77 frames por segmento, cerca de 4,8 s a 16 fps [V] | 81 frames por fragmento [V] |
| Encadeamento | Janelas cortadas nas trocas de cena; frames de referência "pinados" em cada janela [V] | Subgrafos Base + Extend; 5 frames de sobreposição; 76 frames novos por segmento; cada segmento é enfileirado à mão no template [V] | Grupo "Video Extend" repetido; `refert_num` 1 frame de condicionamento [V] | Loop nativo; último frame como âncora; 80 frames novos por pedaço [V] |
| VRAM cheio | bf16 + LoRA pede 80 GB e cerca de 130 GB de RAM [V] | fp16 de 32,8 GB em disco [V2] | Sem número no model card; guias citam 24 GB confortável [V2] | Padrão do repo: 8× A800 para 720p, 2× A800 para 480p [V] |
| VRAM quantizado | int8 de 21,0 GB; GGUF Q4_K_M 14,3 GB, Q6_K 17,6 GB, Q8_0 22,3 GB; roda de 12 a 32 GB com 47 a 80 GB de RAM [V] | fp8 de 17,7 GB; GGUF de comunidade de 9 a 18 GB [V2] | fp8 scaled do Kijai; GGUF da QuantStack [V] | int8 e destilado int8 oficiais do Comfy-Org [V] |
| Velocidade medida | B200: 832×480, 226 frames, cerca de 85 s (6 passos). RTX 5090 int8: 1280×736, 345 frames, cerca de 260 s por passo, cerca de 28 min por janela [V] | Sem tempo publicado [NV] | B200: 160 s para 124 frames em 480×832 com 40 passos [V2, dado do Viggle] | RTX 3090 Ti: 5 s em 480×848 em cerca de 3 min; RTX 3060 12 GB: 81 frames em 10,5 min [V2] |
| ComfyUI | Node pack e workflows oficiais do Viggle no próprio repo [V] | Nativo, node `WanSCAILToVideo`, sem custom nodes [V] | Nativo (`WanAnimateToVideo`) + KJNodes + controlnet_aux; wrapper do Kijai [V] | Nativo, exige ComfyUI 0.36.0 ou mais novo [V] |
| Falhas relatadas | Personagens não humanoides em takes longos; artefatos em detalhe fino; deriva temporal em clipes multi-shot sem pins [V] | Nada listado pelos autores; depende do tracking do SAM [V2] | Só uma pessoa; variação entre segmentos; mãos fracas; deriva de identidade em sequências longas; cenas escuras e motion blur [V e V2] | Fundo "vaga" por ser regenerado; mãos fracas [V2] |

### 3.2 O que é de fato o estado da arte

Não encontrei benchmark independente entre esses modelos. A ordenação abaixo é julgamento meu a partir destes sinais:

- O MiniMax H3 é o modelo aberto mais bem colocado nos rankings de vídeo [V2]. O clone aberto mais adotado do Genjutsu, o Openjutsu (cerca de 2.800 estrelas), foi construído sobre H3, e os projetos de troca de personagem premiados no desafio #OpenSourceHiggsfield do ComfyUI também [V2].
- O Viggle Remake é o único pacote aberto que cobre, no mesmo modelo, troca de várias pessoas, objetos, cenário, clima e luz, com janelas de até 14 s e áudio original preservado [V].
- O SCAIL-2 é o melhor candidato com licença limpa: mantém a placa de fundo original via máscara e mira uma pessoa entre várias [V e V2].

**Ranking para troca de personagem:**

1. **Viggle Remake `swap`** (ou o pipeline Openjutsu, mesmo modelo base). Maior capacidade. Bloqueios: licença do H3 e lentidão na 5090.
2. **SCAIL-2 em modo replace.** MIT, nativo no ComfyUI, preserva o cenário. Lacuna: nenhum tempo ou relato de qualidade medido por terceiros.
3. **Wan2.2-Animate-14B.** Apache 2.0, ecossistema mais maduro (wrapper do Kijai, GGUF, LoRA de relighting). Limitado a uma pessoa e exige pré-processamento.
4. **JoyAI-Video-Edit 1.1 com imagem de referência.** Só como camada de rascunho barato em 480p (ver seção 4).

O **Wan-Animate-2** fica fora desta lista. Ele serve para outro caso: quando o plano já é trocar pessoa **e** cenário ao mesmo tempo. Nesse caso o objeto na mão e a bancada da cozinha se perdem, porque não vêm do vídeo fonte.

Sobre o Viggle-Animate: o próprio model card diz que o Remake é o sucessor. Ele exige mais de 80 GB em bf16 (pico de 80,1 GiB em 480×832 com 124 frames) e perde qualidade com vários personagens, interação próxima e cortes [V].

### 3.3 Openjutsu como referência de pipeline

O README do Openjutsu documenta um pipeline completo sobre H3 [V]: SAM 3.1 para rastrear pessoas, Qwen3-VL 8B para descrever cenas, H3 `ref2va` em int8 com LoRA de 4 passos, nó de detecção de cortes, loop de contexto com checkpoint por clipe e pós-processamento de rosto.

- Testado em RTX 4060 Ti 16 GB com 64 GB de RAM: clipe de 6 s em 480p leva de 6 a 13 minutos. Padrão é 736p; 1080p é cerca de 2,5 vezes mais lento.
- Falhas declaradas: espelhos e reflexos não funcionam; pessoas com menos de 12 frames em cena ou menos de 2% do quadro ficam sem troca; palavras de roupa no prompt vazam para o resultado; rostos pequenos saem ruins.
- **Armadilha de licença:** o passo "Fix faces" usa InsightFace `buffalo_l` (só pesquisa não comercial) e pesos YOLO sob AGPL-3.0.

---

## 4. Pergunta 2 — Edição de vídeo por instrução e referência

### 4.1 Tabela de candidatos

| Campo | Viggle Remake (LoRA `edit`) | JoyAI-Video-Edit 1.1 | Bernini-R | Wan2.1-VACE-14B |
|---|---|---|---|---|
| O que edita | Roupa, fundo, objetos, clima, luz, estilo; insere e remove elementos [V] | Sujeito (adicionar, remover, trocar), edição local, fundo, estilo, movimento; edição guiada por imagem (RV2V) [V] | `v2v`, `mv2v`, `rv2v` (troca de peça de roupa por imagem, inserção de conteúdo), `r2v` [V] | Inpainting e controle por máscara; não é editor por instrução [V2] |
| Licença | Licença do H3 [V] | Apache 2.0, sem limite territorial [V] | Apache 2.0 [V] | Apache 2.0 [V] |
| Data | 2026-11-04 [V2] | 2026-08-05; v1.1 em 2026-11-09 [V] | 2026-06-01 [V] | Maio de 2025 [V] |
| Resolução e duração | Igual ao `swap`: até 1280×736, 90 a 345 frames [V] | 840×480 e 720p; causal, sem duração predefinida; blocos de 8 frames com cache KV [V] | Padrão 480p a 16 fps; exemplo em 720p a 24 fps com 121 frames [V] | Não revisado nesta rodada [NV] |
| VRAM | Igual ao `swap` [V] | 480p a 24 fps: cerca de 21,5 GiB residentes e 28 GiB de pico; 720p a 16 fps: cerca de 46,5 GB [V] | Dois especialistas de 14B, cerca de 56 GB em bf16; há fp8 e GGUF para 24 GB [V2] | Não revisado [NV] |
| Velocidade | Igual ao `swap` [V] | Tempo real: 1 s de GPU por 1 s de vídeo nas condições abaixo [V] | Sem número publicado [NV] | Não revisado [NV] |
| ComfyUI | Node pack oficial do Viggle [V] | Só integração não oficial da comunidade, testada em WSL2 + 5090 com o checkpoint 0811; v1.1 não testada [V] | Template nativo oficial [V] | Nativo há mais de um ano [NV] |
| Falhas relatadas | Mesmas do `swap` [V] | Issues abertas: #36 flicker e inconsistência temporal; #22 consistência de expressão facial; #44 perda de nitidez após treino [V] | Nenhuma seção de limitações [V] | Não revisado [NV] |

### 4.2 A alegação de tempo real do JoyAI na 5090

**É real, com condições estreitas.** Tudo abaixo vem do README e do guia de deployment oficiais [V]:

- **O que foi anunciado:** suporte a RTX 5090 em 2026-08-24, em **840×480 a 24 fps**.
- **O número de 30 fps em 720×1248** é de uma única Nvidia B200, não da 5090.
- **Configuração exigida na 5090:** FP8 com "fast accum"; SageAttention compilado da fonte com o patch incluído (`TORCH_CUDA_ARCH_LIST=12.0`); flash-attn-4 desligado, porque o JIT não suporta `sm_120`; `JOYOMNI_LOW_VRAM=1`; prompt enhancer desligado (`JOYOMNI_PE_BACKEND=none`); biblioteca CUDA própria `joyomni_ops` compilada com nvcc 12.8 ou mais novo.
- **720p não cabe:** o layout completo pede cerca de 46,5 GB em 720p a 16 fps. Isso é território de placa de 48 a 96 GB (a RTX PRO 6000 Blackwell faz 720p a 16 fps).
- **Só existe servidor de streaming por WebSocket.** Não há CLI de arquivo para arquivo. Para a fábrica, será preciso escrever um cliente que empurre os frames do arquivo.
- **Qualidade segundo o próprio artigo dos autores** [V2]: em preferência humana, empata com o Bernini-R (48% contra 44%) e perde para Kling 3.0 Omni e Seedance 2.0 (44% contra 56%). O demo usa 2 passos de flow-matching por bloco.

**Ranking para edição:**

1. **JoyAI-Video-Edit 1.1** como primeira tentativa. Licença limpa e custo quase nulo por segundo gerado. Risco: flicker e 480p na 5090.
2. **Bernini-R** quando o JoyAI reprovar. Offline, Apache 2.0, nativo no ComfyUI. Lacuna: sem tempos publicados.
3. **Viggle Remake `edit`** quando a qualidade pesar mais que a licença.
4. **Wan2.1-VACE-14B** como ferramenta determinística por máscara (fundo, objeto na mão), não como editor por instrução.

A ordem 1 e 2 é uma aposta de custo, não um veredito de qualidade: ninguém publicou comparação independente entre eles.

---

## 5. Pergunta 3 — Estratégia para vídeos de 1 a 2 minutos

Técnicas com fonte concreta:

| Técnica | Onde está documentada | Números |
|---|---|---|
| Sobreposição de frames entre segmentos | Template nativo do SCAIL-2 (docs.comfy.org) [V] | 81 frames por segmento, 5 de sobreposição, 76 novos; segmentos = teto(frames totais / 76) |
| Condicionamento pelo último frame | Loop nativo do Wan-Animate-2 (docs.comfy.org) [V] | Fragmento de 81 frames (padrão 4n+1); cada pedaço extra soma 80 frames; corta a cauda para casar com o vídeo guia |
| Segmentos com frames de referência do anterior | Wan2.2-Animate oficial [V] | `clip_len` 77, `refert_num` 1; no ComfyUI, grupo "Video Extend" duplicado |
| Janelas de contexto com fusão | Workflow da Floyo para Wan Animate 2 [V2] | Janelas de 21 frames, 8 de sobreposição, fusão piramidal |
| Reinjeção de referência por janela (pins) | Viggle Remake [V] | 1 a 4 frames pintados, cada um fixado em um frame de saída; janelas cortadas nas trocas de cena |
| Passada única longa | MiniMax H3 [V] | Até 15 s (cerca de 360 frames a 24 fps) sem emenda |
| Loop com checkpoint e detector de cortes | Openjutsu, com `ComfyUI-MiniMaxH3-Context-Loop` [V] | Retoma do último clipe concluído; "Fix faces" em blocos de 6,5 s com crossfade |
| Streaming causal | JoyAI-Video-Edit [V] | Blocos de 8 frames com cache KV rolante; a imagem de referência condiciona o fluxo inteiro |
| LoRA pós-treino contra deriva | EverAnimate, sobre Wan2.2-Animate [V] | Checkpoint 480p; voltado a pesquisa |
| Correção de cor na emenda | Páginas de nodes da comunidade [V2] | Color match depois do VAE decode; continuações curtas e frequentes derivam menos |

Pontos de atenção:

- **LoRA de personagem no Wan-Animate é desaconselhado pelo próprio time:** "não recomendamos usar LoRAs treinados no Wan2.2" com o Wan-Animate [V]. No H3 existe treinador hospedado (`minimax/h3/ref2va/trainer` no fal, US$ 0,015 por passo, US$ 15 por 1.000 passos) [V].
- **Limite prático relatado:** um autor que encadeia clipes Wan mantém a corrente em "dois ou três elos" e não promete nada para 60 s [V2]. O Replicate avisa que vídeos longos são processados em segmentos, "com leve variação entre segmentos" [V].
- **Ângulos:** guias recomendam manter perfil e costas por pouco tempo no vídeo guia [V2].

Receita que eu testaria para falante em vertical com cortes (proposta minha, não validada [NV]):

1. Detectar cortes e dividir por plano. Cada plano vira uma unidade independente.
2. Para cada plano, pintar o personagem no primeiro frame com um modelo de edição de imagem, a partir da ficha canônica do personagem. Isso reancora a identidade a cada plano em vez de deixá-la derivar.
3. Rodar o modelo de vídeo por plano. Planos acima da janela do modelo usam sobreposição ou pins.
4. Manter o áudio original e remontar na linha do tempo original.
5. Aplicar color match nas emendas internas e revisar rosto em planos abertos.

---

## 6. Pergunta 4 — HappyWan e Wan 3.0 serão abertos?

**Não. Não encontrei nenhuma declaração oficial, datada e crível de abertura de pesos.**

Evidência:

- github.com/AlibabaCloud-Official/HappyWan contém só `README.md`, sem licença, sem pesos e sem roadmap; o texto fala apenas de acesso por API [V, lido hoje].
- A organização `Wan-AI` no Hugging Face não lista Wan 3.0 nem HappyWan. Os repositórios mais novos são `Wan2.2-Animate-2-14B` (agosto de 2026) e `Wan-Dancer-14B` (julho de 2026) [V, API do HF consultada hoje].
- TheNextWeb, em 2026-08-24, relata que os pesos do Wan 3.0 são fechados e não traz nenhuma fala da Alibaba sobre abertura futura [V2].
- O último carro-chefe aberto continua sendo o Wan 2.2, de 2025-07-28 [V2].

Ressalva: a busca dedicada por um post oficial em redes sociais não pôde ser feita. A conclusão correta é "nenhuma declaração encontrada", não "comprovado que não existe".

---

## 7. Pergunta 5 — Geração do zero para B-roll

| Modelo | Licença | VRAM | Velocidade | Observação |
|---|---|---|---|---|
| **Kandinsky 6.0 Video** (Lite 3B, Pro 29B) | **MIT** [V] | Roda em 16, 24 e 32 GB com offload [V] | RTX 5090, clipe de 5 s com áudio: Lite Distill 480p 44,2 s; Pro Distill 480p 174,5 s; Pro Distill Full HD 269,5 s; Pro 50 passos 768 s [V] | Base 480×864, Full HD via super-resolução; clipes de 5 s; áudio 44 kHz; ComfyUI e Diffusers [V] |
| LTX-2.5 (cerca de 22B) | LTX-2.x Community License: grátis abaixo de US$ 10M de receita anual [V] | Mínimo de 16 GB citado em material de lançamento [V2] | Sem número de 5090 verificado [NV] | Destilado em 8 passos, NVFP4 para Blackwell, áudio nativo, ComfyUI no dia zero [V] |
| MiniMax H3 (33B) | Licença do H3, com exclusão territorial [V] | 5090 com arquivos NVFP4 ou int8 [V2] | RTX 5090: 124 frames em 1344×768, 14 passos, 99,6 s; 362 frames (15 s) em 518 s [V2, blog independente] | Melhor qualidade aberta nos rankings [V2]; até 15 s; áudio estéreo |
| Wan2.2 T2V/I2V A14B | Apache 2.0 [V] | Comando oficial pede 80 GB; TI2V-5B roda em 24 GB [V] | 81 frames em 480×832 com 4 passos em cerca de 2 min numa 3090 Ti [V2] | Sem áudio; ecossistema de LoRAs mais amplo |

**Escolha:** **Kandinsky 6.0 Video Pro Distill** é o melhor modelo estritamente permissivo (MIT) e tem tempos oficiais na 5090. Se a licença comunitária da Lightricks for aceitável para o porte do negócio, o **LTX-2.5** merece teste lado a lado pela velocidade.

Ponto a levar ao jurídico: o Kandinsky Lab é ligado ao Sber, entidade sob sanções em várias jurisdições. Usar pesos MIT não é, em princípio, uma transação com a entidade, mas isso não é parecer jurídico [NV].

---

## 8. Pergunta 6 — Quão perto o aberto chega do fechado

**Resposta honesta: ninguém mediu de forma independente, e os sinais disponíveis apontam para uma distância real.**

O que existe de evidência:

- A JutsuStudio (fornecedor) afirma que não há benchmark de qualidade entre Openjutsu e Genjutsu [V2].
- **Genjutsu:** clipes de 4 a 30 s, até 30 imagens de referência, saída até 1080p [V, blog da Higgsfield]. Preço no app para 15 s: cerca de US$ 2,21 em 480p, US$ 5,15 em 720p e US$ 14,70 em 1080p [V]. Preço de API relatado: US$ 0,154 por segundo em 480p e US$ 0,3446 em 720p [V2].
- **Aberto:** resolução nativa de 480p a 736p; o próprio Openjutsu lista falhas com espelhos, pessoas pequenas e rostos pequenos [V].
- O artigo do JoyAI admite derrota para Kling 3.0 Omni e Seedance 2.0 em preferência humana [V2].
- O Viggle admite queda de qualidade com vários personagens, interação próxima e cortes [V].
- A Kapwing nota que nem as ferramentas fechadas resolvem interação física difícil: abraços, entregas rápidas de objeto, corpos que se cruzam e oclusão causam deriva de identidade [V2].

Leitura minha [NV]:

| Situação | Distância provável |
|---|---|
| Uma pessoa falando, fundo simples, plano médio | Pequena o bastante para valer o teste |
| Gestos amplos e mãos em destaque | Média; mãos são o ponto fraco citado da família Wan |
| Segurando objeto ou cozinhando | Grande; é onde até os fechados falham |
| Vídeo de 1 a 2 min com cortes | Depende do pipeline por plano, não do modelo |
| Resolução final 1080p | Exige upscale no aberto |

Lacuna assumida: Reddit, YouTube e X não foram consultados. Este é o item mais fraco do relatório.

---

## 9. Pergunta 7 — Caminhos mais rápidos para um primeiro teste

### 9.1 Spaces gratuitos (estado conferido hoje pela API do Hugging Face)

| Space | Modelo | Estado | Limites | API para `gradio_client` |
|---|---|---|---|---|
| huggingface.co/spaces/alexnasa/Wan2.2-Animate-ZEROGPU | Wan2.2-Animate-14B, modo "Character Swap" | RUNNING, ZeroGPU [V] | Duração de 2 a 20 s; resolução "Low Res" por padrão [V] | Sim: `/animate_scene` (`input_video`, `max_duration_s`, `edited_frame`, `rc_str`, `resolution_choice`) [V] |
| huggingface.co/spaces/hugging-apps/jdopensource-joyai-video-edit | JoyAI-Video-Edit, com imagem de referência opcional | RUNNING, ZeroGPU [V] | 0,5 a 4 s; 1 a 4 passos por bloco [V] | Sim: `/edit_video_1` (`video_path`, `instruction`, `seconds`, `seed`, `num_inference_steps`, `reference_image`) [V] |
| huggingface.co/spaces/Viggle/viggle-remake | Viggle Remake, `swap` e `edit` | RUNNING, ZeroGPU [V] | 2 a 5,2 s a 24 fps; exige prompt de 6 seções e 1 a 3 imagens de referência [V] | Sim: `/remake` (`mode`, `video`, `prompt`, `refs`, `pins`, `seed`) [V] |
| huggingface.co/spaces/Viggle/viggle-animate | Viggle-Animate | RUNNING, ZeroGPU [V] | 4 a 10 s; o Space avisa que o render pede mais cota do que um dia grátis oferece, "na prática PRO"; repaint limitado a 5 por dia [V] | Sim: `/prepare`, `/render`, `/finish` [V] |
| huggingface.co/spaces/wxDai/joyai-video-edit | JoyAI ao vivo por webcam (demo oficial) | RUNNING [V] | Streaming de webcam | Sem endpoints nomeados [V] |
| huggingface.co/spaces/fffiloni/SCAIL-2 | SCAIL-2 | **RUNTIME_ERROR** [V] | Fora do ar | Não |
| huggingface.co/spaces/Wan-AI/Wan2.2-Animate | Demo oficial citado no model card | Não acessível pela API [NV] | Alternativa: modelscope.cn/studios/Wan-AI/Wan2.2-Animate | Não verificado |

Para geração, existem `kandinskylab/Kandinsky-6.0-Pro-distill-5s`, `Lightricks/LTX-2.5` e `multimodalart/minimax-h3`; o estado individual deles não foi conferido [NV]. As cotas do ZeroGPU por tipo de conta também não foram conferidas [NV].

Exemplo de chamada, montado a partir do esquema de API lido hoje e **não executado**:

```python
from gradio_client import Client, handle_file

client = Client("hugging-apps/jdopensource-joyai-video-edit")
resultado = client.predict(
    video_path=handle_file("entrada.mp4"),
    instruction="replace the person with the woman in the reference image",
    seconds=4.0,
    seed=42,
    randomize_seed=False,
    num_inference_steps=2,
    reference_image=handle_file("personagem.png"),
    api_name="/edit_video_1",
)
```

### 9.2 Endpoints pagos por uso dos mesmos modelos abertos

| Provedor e endpoint | Modelo | Preço | Teste de 5 s | Teste de 10 s |
|---|---|---|---|---|
| **Viggle API, Remake modo Normal** (docs.viggle.ai/v1/introduction) | Viggle Remake, saída 768p | US$ 0,01 por segundo do vídeo guia; Planner US$ 0,05 (5 a 16 s); Agent US$ 0,10 (5 a 60 s); **100 créditos grátis = US$ 1,00** [V] | US$ 0,05 | US$ 0,10 |
| **WaveSpeedAI** `POST api.wavespeed.ai/api/v3/wavespeed-ai/scail-2` com `mode=replace` | SCAIL-2 | US$ 0,04/s em 480p; US$ 0,08/s em 720p; mínimo cobrado 3 s; máximo 120 s [V] | US$ 0,20 | US$ 0,40 |
| WaveSpeedAI `.../wavespeed-ai/wan-2.2/animate` com `mode=replace` | Wan2.2-Animate | Igual ao acima [V] | US$ 0,20 | US$ 0,40 |
| fal `fal-ai/wan/v2.2-14b/animate/replace` | Wan2.2-Animate | US$ 0,04/s em 480p; US$ 0,06 em 580p; US$ 0,08 em 720p; segundos = frames ÷ 16 [V] | US$ 0,20 | US$ 0,40 |
| fal `minimax/h3/reference-to-video` | MiniMax H3 base; aceita vídeos de referência de 2 a 15 s | US$ 0,05/s em 480p; US$ 0,06/s em 768p [V] | US$ 0,30 em 768p | US$ 0,60 |
| WaveSpeedAI `.../wavespeed-ai/wan-2.2/animate-2` | Wan-Animate-2 (só animação) | US$ 0,04/s em 480p; US$ 0,08/s em 720p [V] | US$ 0,20 | US$ 0,40 |
| fal `fal-ai/kandinsky6-pro/text-to-video` | Kandinsky 6 Pro | 5 s em 480p: US$ 1,35 com 50 passos; US$ 0,56 com 20; US$ 0,24 com 8 [V] | US$ 0,24 | não se aplica |
| fal `lightricks/ltx-2.5/text-to-video/fast` | LTX-2.5 | US$ 0,09/s em 720p [V] | US$ 0,45 | US$ 0,90 |

Não confirmados: a página `fal-ai/scail-2` devolveu 404 hoje [NV]; o Replicate tem `wan-video/wan-2.2-animate-replace`, mas a página não mostra preço [NV]; não achei JoyAI-Video-Edit hospedado em fal, WaveSpeed ou Replicate [NV]; o endpoint de Bernini-R no fal devolveu 404 [NV]; Runware não foi consultado [NV].

Referência de preço dos fechados, do catálogo do fal [V]: HappyWan `edit-video` US$ 0,05/s em 480p cobrando entrada mais saída; Gemini Omni Flash 1.2 `edit` US$ 0,0819/s em 720p; Kling v4 `video-to-video/edit` US$ 0,094 por segundo cobrável em 720p; FLUX 3 `edit-video` US$ 0,03/s em 720p; H3 Max `recast` US$ 0,085/s em 768p. Não verifiquei o que cada um desses entrega.

---

## 10. Custo por segundo gerado em GPU alugada

Preços de GPU lidos hoje em runpod.io/pricing [V]: RTX 5090 a US$ 1,39/h (Secure) e US$ 0,69/h (Community); RTX PRO 6000 Blackwell 96 GB a US$ 2,69/h e US$ 1,69/h; B200 a US$ 8,99/h e US$ 5,98/h.

Custo = (segundos de GPU por segundo de vídeo) × (preço por hora ÷ 3600). Não inclui carga de modelo, ociosidade nem reprovações.

| Pipeline | Medição de origem | s de GPU por s de vídeo | Custo por s de vídeo |
|---|---|---|---|
| JoyAI 840×480 na 5090 | Tempo real [V] | 1 | US$ 0,0002 a 0,0004 |
| Kandinsky 6 Lite Distill 480p na 5090 | 44,2 s por 5 s [V] | 8,8 | US$ 0,0017 a 0,0034 |
| H3 base T2V 1344×768 na 5090 | 99,6 s por 5,17 s [V2] | 19 | US$ 0,0037 a 0,0074 |
| Kandinsky 6 Pro Distill 480p na 5090 | 174,5 s por 5 s [V] | 35 | US$ 0,0067 a 0,0135 |
| Viggle Remake 832×480 na B200 | 85 s por 9,4 s [V] | 9 | US$ 0,015 a 0,023 |
| Viggle Remake 1280×736 na 5090 | Cerca de 1.560 s por 14,4 s [V] | 108 | US$ 0,021 a 0,042 |
| Wan2.2-Animate ou SCAIL-2 480p na 5090 | Sem medição; estimativa minha a partir de 3 min por 5 s numa 3090 Ti | 15 a 40 [NV] | US$ 0,003 a 0,015 [NV] |

Duas consequências:

- **Hospedar o Viggle Remake em 5090 própria não sai mais barato que a API do Viggle** no modo Normal (US$ 0,01/s contra US$ 0,021 a 0,042/s em 736p). A auto-hospedagem do stack H3 só compensa por controle, privacidade ou volume em 480p.
- **Para a família Wan e para o JoyAI, auto-hospedar deve ser de 5 a 100 vezes mais barato que a API**, desde que a GPU fique ocupada. O número do Wan é estimativa e precisa de medição.

---

## 11. Recomendação ranqueada

| Tarefa | 1ª escolha | 2ª escolha | 3ª escolha | Por quê |
|---|---|---|---|---|
| Troca de personagem | Viggle Remake `swap` (H3) | SCAIL-2 replace (MIT) | Wan2.2-Animate-14B (Apache 2.0) | A 1ª tem mais capacidade; a 2ª é a melhor com licença limpa |
| Edição (roupa, fundo, objeto) | JoyAI-Video-Edit 1.1 (Apache 2.0) | Bernini-R (Apache 2.0) | Viggle Remake `edit` (H3) | Custo quase nulo primeiro; subir de nível quando reprovar |
| Geração para B-roll | Kandinsky 6.0 Pro Distill (MIT) | LTX-2.5 (licença comunitária) | MiniMax H3 (licença restrita) | MIT com tempos oficiais na 5090 |

Sequência de teste sugerida, do mais barato ao mais caro:

1. **Grátis, hoje:** o mesmo clipe de 4 a 5 s em três Spaces: `alexnasa/Wan2.2-Animate-ZEROGPU`, `hugging-apps/jdopensource-joyai-video-edit` e `Viggle/viggle-remake`.
2. **Centavos:** o mesmo clipe de 10 s na API do Viggle Remake (US$ 0,10, coberto pelos créditos grátis) e no SCAIL-2 replace do WaveSpeedAI (US$ 0,40).
3. **Só depois:** alugar uma 5090 e medir tempo real de SCAIL-2 e Wan2.2-Animate em 480p e 704p, que é o dado que falta para fechar a conta de custo.
4. **Antes de adotar o stack H3:** resolver a questão de licença (seção 12, risco 1).

---

## 12. Riscos

1. **Licença do MiniMax H3.** Exclui EUA, UE, Reino Unido e Coreia do Sul, e o texto não define se o teste é a localização do usuário, do servidor ou da distribuição. GPU alugada em datacenter americano ou europeu, ou vídeo distribuído nesses mercados, fica em zona cinzenta. Há ainda a exigência de exibir "MiniMax H3" em produto comercial, a proibição de usar saídas para melhorar outros modelos, e o aviso de que a licença pode mudar. Somam-se o InsightFace não comercial e o YOLO AGPL no "Fix faces" do Openjutsu.
2. **Taxa de aprovação desconhecida.** Mãos, objeto na mão, cozinha, rosto de perfil, rosto pequeno e cortes são os pontos fracos citados. Sem teste próprio não há custo por segundo aprovado.
3. **Continuidade em vídeo longo.** A família Wan deriva e marca emenda a cada segmento; o template nativo do SCAIL-2 exige enfileirar cada segmento à mão, o que pede automação pela API do ComfyUI.
4. **Vazão e fragilidade na 5090.** Stack H3 lento em 736p (cerca de 28 min por janela de 14 s), com 47 a 80 GB de RAM e build CUDA 13. JoyAI em 720p não cabe, só tem servidor de streaming e depende de compilar operações CUDA próprias.
5. **Qualidade da evidência.** A maior parte dos números vem de fornecedores. Não há benchmark independente. Reddit e YouTube não foram consultados. O HappyWan saiu há dois dias e os preços têm promoção com prazo.
6. **Direitos e consentimento.** Trocar a pessoa de um vídeo existente envolve direitos sobre o vídeo fonte e as regras de rotulagem de mídia sintética das plataformas. Fora do escopo técnico, mas precisa de dono.

---

## 13. Fontes

Repositórios e model cards oficiais:

- https://github.com/jd-opensource/JoyAI-Video-Edit
- https://raw.githubusercontent.com/jd-opensource/JoyAI-Video-Edit/main/README.md
- https://github.com/jd-opensource/JoyAI-Video-Edit/blob/main/DEPLOYMENT.md
- https://github.com/jd-opensource/JoyAI-Video-Edit/issues
- https://huggingface.co/jdopensource/JoyAI-Video-Edit
- https://arxiv.org/abs/2608.03974
- https://github.com/Wan-Video/Wan-Animate-2
- https://huggingface.co/Wan-AI/Wan2.2-Animate-2-14B
- https://huggingface.co/Wan-AI/Wan2.2-Animate-14B
- https://github.com/Wan-Video/Wan2.2
- https://huggingface.co/Wan-AI/Wan2.1-VACE-14B
- https://huggingface.co/Wan-AI/Wan2.2-T2V-A14B
- https://github.com/zai-org/SCAIL-2
- https://huggingface.co/zai-org/SCAIL-2
- https://huggingface.co/Comfy-Org/SCAIL-2
- https://arxiv.org/abs/2606.10804
- https://huggingface.co/MiniMaxAI/MiniMax-H3
- https://huggingface.co/MiniMaxAI/MiniMax-H3/blob/main/LICENSE
- https://huggingface.co/MiniMaxAI/MiniMax-H3/blob/main/docs/QA-about-License.md
- https://platform.minimax.io/docs/guides/local-deploy-h3.md
- https://huggingface.co/Viggle/Viggle-Animate
- https://huggingface.co/Viggle/Viggle-Remake
- https://huggingface.co/Viggle/Viggle-Remake/blob/main/COMFYUI.md
- https://github.com/D3voz/openjutsu
- https://github.com/bytedance/Bernini
- https://huggingface.co/ByteDance/Bernini-R
- https://github.com/vita-epfl/EverAnimate
- https://huggingface.co/epfl-vita/everanimate
- https://arxiv.org/abs/2605.15042
- https://github.com/kandinskylab/kandinsky-6
- https://huggingface.co/Lightricks/LTX-2.5
- https://github.com/AlibabaCloud-Official/HappyWan
- https://huggingface.co/QuantStack/Wan2.2-Animate-14B-GGUF

Documentação do ComfyUI:

- https://docs.comfy.org/tutorials/video/zai/scail2
- https://docs.comfy.org/tutorials/video/wan/wan2-2-animate
- https://docs.comfy.org/tutorials/video/wan/wan-animate-2
- https://docs.comfy.org/tutorials/video/bytedance/bernini-r
- https://comfy.icu/extension/hiroki-abe-58__ComfyUI-JoyAI-Video-Edit

Spaces e APIs consultadas:

- https://huggingface.co/spaces/alexnasa/Wan2.2-Animate-ZEROGPU
- https://huggingface.co/spaces/hugging-apps/jdopensource-joyai-video-edit
- https://huggingface.co/spaces/wxDai/joyai-video-edit
- https://huggingface.co/spaces/Viggle/viggle-remake
- https://huggingface.co/spaces/Viggle/viggle-animate
- https://huggingface.co/spaces/fffiloni/SCAIL-2
- https://huggingface.co/api/models?author=Wan-AI&sort=lastModified&direction=-1

Preços:

- https://fal.ai/models/fal-ai/wan/v2.2-14b/animate/replace/llms.txt
- https://fal.ai/models/fal-ai/wan-motion/llms.txt
- https://fal.ai/models/minimax/h3/reference-to-video/llms.txt
- https://fal.ai/api/models (catálogo público, consultado por palavra-chave)
- https://wavespeed.ai/models/wavespeed-ai/scail-2
- https://wavespeed.ai/models/wavespeed-ai/wan-2.2/animate
- https://wavespeed.ai/models/wavespeed-ai/wan-2.2/animate-2
- https://viggle.ai/developers
- https://replicate.com/wan-video/wan-2.2-animate-replace
- https://www.runpod.io/pricing
- https://higgsfield.ai/blog/higgsfield-genjutsu

Fontes secundárias e de fornecedor:

- https://floyo.ai/blog/wan-animate-vs-wan2-1-scail-2-vs-minimax-h3-motion-transfer
- https://viggle.ai/vs/wan-animate
- https://viggle.ai/blog/viggle-animate-character-replacement-from-a-repainted-frame
- https://jutsustudio.com/blog/openjutsu/
- https://github.com/jutsuhq/open-source-higgsfield
- https://www.kapwing.com/resources/5-best-higgsfield-genjutsu-alternatives-in-2026/
- https://samefacekit.tech/blog/longer-ai-videos-comfyui-chaining-clips/
- https://ai-muninn.com/en/blog/minimax-h3-rtx5090-config-stack
- https://ai-muninn.com/en/blog/minimax-h3-rtx5090-character-lock
- https://oakgen.ai/blog/happywan
- https://wavespeed.ai/blog/ai-news/happywan-alibaba-video-model-what-we-know/
- https://www.jxp.com/wan/blog/is-wan-3-0-open-source
- https://thenextweb.com/news/alibaba-wan3-video-model-after-share-sale
- https://www.deeplearning.ai/the-batch/minimaxs-state-of-the-art-video-model-is-only-minimally-open
- https://the-decoder.com/chinas-minimax-h3-is-the-first-open-model-to-top-an-ai-video-ranking/
- https://comfyui-wiki.com/en/news/2026-11-04-viggle-remake
- https://comfyui-wiki.com/en/news/2026-08-04-joyai-video-edit
