# R16b — Boca, medição de sincronia e troca de voz (pesquisa de 2026-12-10)

Só pesquisa na internet: nenhuma placa ligada, nenhum gasto, nenhum dado do projeto enviado para fora.
Marcas: **[V]** conferido na fonte primária (GitHub, Hugging Face, artigo) · **[V2]** fonte secundária (blog, notícia, resumo) · **[NV]** não verificado ou conta nossa.
Complementa o R2 (`R2-voz-lipsync-idiomas.md`), o R14 e o R15. O que já estava lá e não mudou aparece só como referência.

## Resumo em 10 linhas (para o dono)

1. Apareceram em set–nov/2026 três modelos abertos novos que consertam a boca de um vídeo já pronto, todos com licença que permite vender: **TaoMate-FVSR**, **TBDub** e **Lip Forcing**.
2. O mais parecido com o nosso problema é o **TaoMate-FVSR** (02/11/2026): ele foi feito justamente para "boca borrada ou errada em vídeo gerado por IA", usa o áudio para guiar a boca e devolve nitidez ao mesmo tempo. Trabalha em 512 ou 1024 pixels no rosto.
3. O **TBDub** (set/2026) é a versão melhorada e acelerada do X-Dub da Kling: 2 passos, rosto 512, cabe em 15–28 GB. É a licença mais limpa (tudo Apache).
4. O **MuseTalk 1.5**, que o ChatGPT sugeriu, **não** é bom primeiro teste: trabalha com o rosto em 256 pixels (metade do LatentSync, que já borrou) e o próprio autor diz que não preserva formato e cor dos lábios.
5. Restaurador de rosto comum (CodeFormer, GFPGAN, SeedVR2, FlashVSR) devolve nitidez mas **piora o sincronismo** da boca, segundo a tabela do artigo do TaoMate. Por isso a restauração precisa "ouvir" o áudio.
6. Para medir a sincronia de verdade, o padrão continua sendo o **SyncNet** (gratuito, roda até em processador comum). Vídeo real dá nota de confiança perto de 7 a 8 e deslocamento 0. É uma régua imperfeita, mas é a que todo mundo usa.
7. Para trocar a voz mantendo o jeito de falar: **Seed-VC** continua o melhor aberto sem treino (1 a 30 s de voz de referência), mas o projeto foi congelado em nov/2025 e a licença é GPL (pode usar comercialmente no nosso servidor).
8. Reserva de voz: **Chatterbox VC** (MIT, congelado em ago/2026, põe marca d'água invisível). Para personagem fixo, o caminho mais firme a longo prazo é **treinar um RVC** (10–30 min de voz do personagem, uma vez só).
9. Antes de trocar a voz, separar a voz da música com **RoFormer** (via `audio-separator`, MIT) e devolver a música por baixo no fim.
10. Ordem de teste proposta: medidor SyncNet → TaoMate-FVSR → TBDub → voz (Seed-VC e Chatterbox). Custo previsto ≈ US$ 2,50 de placa, teto US$ 3.

---

## 1. Passada de boca guiada por áudio em vídeo pronto (vídeo → vídeo)

### 1.1 Tabela comparativa

| Modelo | Data | Pesos e licença | Resolução do rosto | VRAM | Velocidade | Identidade / dentes | Recorta e cola? | Nota (0–100) para "corrigir só a boca" |
|---|---|---|---|---|---|---|---|---|
| **TaoMate-FVSR** (TaoLive) | artigo 02/11/2026, código 03/11/2026 [V] | código Apache-2.0 [V]; pesos Apache-2.0 (etiqueta do HF) [V]. **Dependências:** GPEN (licença não publicada; autor cita "commercial issues") [V], RetinaFace, ParseNet, DWPose [V] | 512×512 (1×) ou 1024×1024 internos (2×) [V] | alvo 16 GB medido em H20 com teto de memória; 2× pede mais; `--cpu-offload` [V2/V] | não publicada [V] | usa fotos de referência do rosto para manter identidade; no artigo, dentes mais nítidos que FlashVSR [V] | sim: vídeo inteiro entra, rosto é colado de volta; ou `--cropped` [V] | **82** — é restauração + boca pelo áudio num passo só, feito para vídeo gerado |
| **TBDub** (TaoLive; extensão do X-Dub) | arXiv 05/09/2026; versão V1.1 [V] | código e pesos Apache-2.0 [V]; usa MediaPipe, HuBERT e VAE do Wan2.2 [V] | 512×512 [V] | 28 GB padrão; 15–19,5 GB com `--cpu-offload` (376 quadros, RTX PRO 5000) [V] | Student de 2 passos: 7,13 qps numa H20 a 512 [V] → 💭 ~20–40 s de placa por 5 s de vídeo [NV] | MOS maior que X-Dub em identidade (+0,95) e qualidade (+0,90) [V]; dentes não citados | sim (MediaPipe), só uma pessoa [V] | **78** — licença mais limpa e rápido; sem foco em restaurar |
| **Lip Forcing** (KAIST) | artigo 09/06/2026; pesos 07/07/2026 [V] | código e pesos Apache-2.0 [V]; usa InsightFace `buffalo_l` (uso não comercial) e máscara do LatentSync [V] | alinhamento 512×512, 25 qps [V] | ~37 GB de pico (14B) com textos pré-calculados; ~50 GB sem; "48 GB funcionam" [V]; a mesma página diz que a memória cresce ~5 GB por segundo de saída [V] — contraditório | 39,8× mais rápido que o professor; 1.3B a 31 qps ainda não saiu [V] | não declarado [V] | sim, automático [V] | **65** — modelo grande (14B), cabe apertado na A6000, troca de detector necessária para vender |
| **LatentSync 1.6** | 11/06/2025; nenhuma versão mais nova [V] | código Apache-2.0 [V]; pesos openrail++ e InsightFace (R2) | 512×512 [V] | ≥18 GB [V] | ~15–17 s por s (R2) | **já medido por nós: acerta o tempo, borra a boca** (R15) | sim | 45 sozinho; 70 se seguido de restauração que ouve o áudio |
| **MuseTalk 1.5** | 28/03/2025; nenhuma versão nova (sem "MuseTalk 2") [V] | código MIT; pesos "para qualquer uso, inclusive comercial" [V]; DWPose/S3FD/face-parsing com licenças próprias (R2) | **256×256** [V] | 4 GB [V] | 30+ qps em V100 [V]; 8 s em ~5 min numa 3050 Ti de 4 GB [V] | README: não preserva "bigode, formato e cor dos lábios"; tremor por gerar quadro a quadro [V] | sim | **35** — mais borrado que o LatentSync no nosso tamanho de rosto |
| **X-Dub** (Kling) | pesos 19/03/2026; ICML 2026 [V] | Apache-2.0 [V] | 512×512 [V] | ~21 GB [V] | "~2× mais lento" sem aceleração [V] | cintilação ocasional, deriva de cor/identidade, ~2% quadros ruidosos [V] | sim (DWPose), só uma pessoa [V] | 50 — **substituído pelo TBDub** |
| **InfiniteTalk V2V** | 19/08/2025 [V] | Apache-2.0 [V] | 480p / 720p (quadro inteiro) [V] | modo pouca VRAM e quantizado [V] | 4 passos com lightx2v [V] | refaz cabeça, corpo e expressão; câmera "não idêntica"; SDEdit melhora câmera mas muda cor [V] | não: refaz o quadro todo | 40 — mexe demais para "só a boca" |
| **LTX-2.3 IC-LoRA LipDub** (Lightricks) | coleção atualizada em mai/2026 [V2] | Licença Comunitária LTX-2 [V]; termos 💭 gratuitos abaixo de um teto de receita [NV]; acesso com cadastro [V] | exemplo em 1280×720 (quadro inteiro) [V2] | modelo de 22B [V]; VRAM não publicada [NV] | não publicada | etiquetado "beta" [V2] | não informado | 40 — promissor mas beta, quadro inteiro, licença com condição |
| LipDub (ShmuelRonen, sobre LTX-Video) | blog de mai/2026 [V2] | licença não declarada [V2] | melhor em resolução baixa [V2] | 16 GB+ [V2] | — | qualidade abaixo dos pagos [V2] | — | 20 |
| **Wan-S2V** | ago/2025 | Apache-2.0 (R2) | 480p/720p | — | — | entrada é **imagem** + áudio (+ vídeo de pose opcional [V2]); modo de dublagem de vídeo pronto não documentado [V2] | não | 15 — não é passada de boca |
| MultiTalk, HunyuanVideo-Avatar, OmniAvatar, FantasyTalking | 2025 | vários | — | — | — | todos geram a partir de **imagem** + áudio; nenhum modo vídeo→vídeo documentado [V2]. A exceção é o **OmniAvatar-LS** (adaptador V2V), que só existe dentro do Lip Forcing como "professor" [V] | — | não se aplicam |
| **LongCat-Video-Avatar 1.6** | nov/2026 (13 ou 15/11, fontes divergem) [V2] | pesos MIT [V] | não informada | exemplo usa 2 placas [V] | 8 passos [V] | — | modos: áudio+texto, áudio+imagem, **continuação de vídeo**; **nenhum modo de dublagem de vídeo existente** [V] | não | 10 — não serve para este uso |

Fontes: https://github.com/TaoLiveAIGC/TaoMate-FVSR · https://huggingface.co/TaoLiveAIGC/TaoMate-FVSR · https://arxiv.org/abs/2611.03393 · https://github.com/TaoLiveAIGC/TBDub · https://huggingface.co/TaoLiveAIGC/TBDub · https://arxiv.org/abs/2609.06144 · https://github.com/cvlab-kaist/LipForcing · https://huggingface.co/JinhyukJang/lipforcing · https://arxiv.org/abs/2606.11180 · https://github.com/bytedance/LatentSync · https://github.com/TMElyralab/MuseTalk · https://github.com/KlingAIResearch/X-Dub · https://github.com/MeiGen-AI/InfiniteTalk · https://huggingface.co/Lightricks/LTX-2.3-22b-IC-LoRA-LipDub · https://www.mindstudio.ai/blog/lipdub-open-source-multilingual-lip-sync-ai-video · https://huggingface.co/meituan-longcat/LongCat-Video-Avatar-1.6 · https://comfyui-wiki.com/en/news/2026-11-14-taomate-fvsr · https://github.com/yangxy/GPEN

### 1.2 Observação importante sobre o nosso caso (conta nossa [NV])

- Nosso vídeo sai a 480×832. Num close vertical o rosto deve ocupar ~200–300 pixels de largura. Todos os modelos bons trabalham o rosto em **512**, ou seja, **ampliam** o nosso rosto antes de mexer. O borrão do LatentSync não vem só da resolução: vem também do VAE dele.
- Por isso a ordem sugerida é **ampliar primeiro (para ~1080×1920, rosto ~500 px) e só depois passar a boca**, para o modelo trabalhar no tamanho nativo dele. O TaoMate tem ainda o modo 2× (1024 interno), que pode substituir a ampliação genérica na região do rosto.
- Estratégia A do R2 continua válida: como a voz trocada por conversão mantém a duração, a boca transferida do vídeo original já está no tempo. Medir com SyncNet e **só passar a boca nos trechos ruins**.

### 1.3 Melhor aposta

**TaoMate-FVSR, com o áudio original, no vídeo já ampliado.** Ele foi treinado em duas fases: restaurar rosto degradado e depois corrigir a boca guiado pelo áudio em vídeos dublados degradados [V]. É exatamente "boca do Wan-Animate meio certa e meio mole". Reserva imediata: **TBDub Student** (mais rápido, licença limpa), seguido de restauração. Lip Forcing fica como terceira opção.

**Alerta de licença:** antes de vender, o TaoMate precisa ter o GPEN conferido ou trocado (a página do GPEN não mostra licença e cita "commercial issues" [V]); o Lip Forcing usa InsightFace (não comercial). O TBDub é o único sem pendência conhecida.

---

## 2. Restauração depois da passada de boca

### 2.1 O dado que muda a decisão

Tabela 1 do artigo do TaoMate-FVSR (rosto falando, áudio original) [V, https://arxiv.org/html/2611.03393]:

| Método | Tipo | LPIPS ↓ | Sync-C ↑ | Sync-D ↓ |
|---|---|---|---|---|
| **TaoMate-FVSR** | restauração que ouve o áudio | **0,079** | **7,41** | **7,56** |
| GPEN | rosto, imagem a imagem | 0,227 | 6,31 | 8,29 |
| CodeFormer | rosto, imagem a imagem | 0,220 | 5,86 | 8,69 |
| SeedVR2-7B | vídeo geral | 0,205 | 6,36 | 8,32 |
| FlashVSR-Full | vídeo geral | 0,165 | 6,47 | 8,32 |
| SparkVSR | vídeo geral | 0,176 | 6,55 | 8,17 |

Leitura: **restaurar com CodeFormer ou ampliador comum devolve nitidez mas tira sincronia** (Sync-C cai de ~7,4 para 5,9–6,5). Na dublagem com áudio trocado, a melhor cascata "ampliador + passada de boca" foi FlashVSR + Lip Forcing (Sync-C 7,92), e o TaoMate+ ficou em 8,18 [V]. Números do próprio autor; falta prova independente.

### 2.2 Opções

| Ferramenta | Licença | Consistência no tempo | Comentário |
|---|---|---|---|
| **TaoMate-FVSR** | Apache-2.0 (+ GPEN a conferir) [V] | sim (usa quadros já gerados como memória) [V] | Tem ramo `comfyui` com 4 fluxos prontos, **experimental**, instalação manual [V2] |
| CodeFormer | **S-Lab License 1.0 (não comercial)** [V2] | não (imagem a imagem) | Comunidade usa no LatentSync (fork com `--superres`), mas tira movimento da boca [V2]. Não serve para vender |
| GFPGAN | Apache-2.0 [V2] | não | Sugerido pelo próprio MuseTalk [V]; mesmo problema de tremor e de "boca congelada" [NV] |
| DicFace (ICCV 2025) | NTU S-Lab License 1.0 [V] | sim (vídeo) | Não comercial |
| KEEP, PGTFormer, BFVR-STC | — | sim | Pesquisa de 2024–25; licenças não conferidas [NV] |
| SeedVR2 / FlashVSR | Apache-2.0 / — (R14) | sim | Ampliação geral. Comunidade acha SeedVR2 mais natural em dentes [V2]; artigo do TaoMate mostra FlashVSR com dentes moles [V] |

**Fluxo pronto no ComfyUI de "boca + restauração com consistência no tempo":** o único encontrado que faz as duas coisas num passo é o ramo `comfyui` do TaoMate-FVSR [V2]. Os demais são encadeamentos de LatentSyncWrapper + CodeFormer/GFPGAN (sem consistência temporal) [V2]. Para nós, rodar pelo script Python oficial é mais simples e controlável que ComfyUI.

---

## 3. Medição de sincronia de verdade

### 3.1 Implementações

| Opção | O que mede | Roda em CPU? | Exigências | Licença | Recomendação |
|---|---|---|---|---|---|
| **joonson/syncnet_python** (original, 2016) | deslocamento áudio↔boca em quadros (AV offset), distância mínima (LSE-D) e confiança (LSE-C) | **sim**: usa GPU se houver, senão CPU; tem `environment-cpu.yml` [V] | converte para **25 qps** e áudio 16 kHz mono por ffmpeg [V]; detector S3FD; `min_track=100` quadros (≥ 4 s de rosto contínuo) [V] | MIT [V] | **Usar este** como régua principal (é o que os artigos citam) |
| `eval/eval_sync_conf.py` do LatentSync | mesma coisa (mesmo `syncnet_v2.model`) com `min_track=50` (≥ 2 s) [V] | sim, cai para CPU [V] | pesos em `checkpoints/auxiliary/syncnet_v2.model` [V] | Apache-2.0 | Equivalente; já temos o repositório instalado nos scripts da placa |
| StableSyncNet do LatentSync (`stable_syncnet.pt`) | rede treinada pelo LatentSync, 94% de acerto em VoxCeleb2/HDTF [V] | — | — | — | É para **treino**; o artigo do LatentSync avalia com o SyncNet original [V]. Não usar como régua |
| LipScore (projeto KeySync/KeyFace) | correlação boca↔áudio via leitura labial | — | — | — | Mais estável a deslocamento e rotação que SyncNet, segundo o artigo KeyFace [V2]; código não conferido (página deu erro 429) [NV] |
| AV-HuBERT como métrica | semelhança áudio-vídeo com rede mais moderna | — | — | — | Proposto em 2024; menos sensível a pequeno deslocamento do rosto [V2] |

### 3.2 Valores de referência (escala do SyncNet original)

| Fonte | Vídeo | LSE-D ↓ | LSE-C ↑ |
|---|---|---|---|
| Wav2Lip, Tabela 1 [V] | vídeo real LRS2 | 6,74 | 7,84 |
| idem [V] | vídeo real LRS3 | 6,96 | 7,59 |
| idem [V] | vídeo real LRW | 7,01 | 6,93 |
| idem [V] | Wav2Lip (LRS2) | 6,39 | 7,79 |
| LatentSync, Tabela 1 [V] | LatentSync em HDTF / VoxCeleb2 | — | 8,9 / 7,3 |
| idem [V] | MuseTalk em HDTF / VoxCeleb2 | — | 6,8 / 5,9 |

**Meta prática para nós [NV]:** deslocamento **0 (±1 quadro)**, LSE-C ≥ 7 e LSE-D ≤ 7,5, sempre **comparando com o mesmo número medido no vídeo original do especialista** (essa é a régua honesta, porque cada câmera e compressão muda a nota).

### 3.3 Armadilhas conhecidas

- Modelos treinados com SyncNet (Wav2Lip) ganham nota igual ou **maior que vídeo real** (tabela acima) — a nota não é qualidade, é "agrada o juiz" [V].
- Trocar só o formato do áudio (mp4a → mpga) mudou a nota em ~0,4 em média e até 1,2, sem diferença visível; H.264 vs H.265 também mexe [V2, suplemento THEval CVPR 2026].
- Pequeno deslocamento do recorte do rosto e margem em volta mudam LSE-C/LSE-D [V2].
- Correlação fraca com avaliação humana [V2]. Usar SyncNet para **atraso** e para comparar versões entre si, e olho humano para aprovar.
- Nosso vídeo sai a 16 qps: ao converter para 25 qps, o ffmpeg duplica quadros e a nota cai por isso. Medir **depois** da interpolação (32 qps → 25) ou no vídeo final [NV].

### 3.4 Passo a passo na placa (Linux, CUDA) — mais simples

```bash
git clone https://github.com/joonson/syncnet_python && cd syncnet_python
pip install torch torchvision opencv-python scipy python_speech_features scenedetect  # ou: conda env create -f environment.yml
sh download_model.sh        # baixa syncnet_v2.model e sfd_face.pth (robots.ox.ac.uk)
python run_pipeline.py --videofile /root/v.mp4 --reference v --data_dir /root/sn
python run_syncnet.py  --videofile /root/v.mp4 --reference v --data_dir /root/sn
# imprime AV offset, Min dist (LSE-D) e Confidence (LSE-C)
```
Pesos: `http://www.robots.ox.ac.uk/~vgg/software/lipsync/data/syncnet_v2.model` e `.../sfd_face.pth` [V].
Lista exata de pacotes pip: tirada do environment.yml de memória [NV]; o caminho conda é o documentado [V].

**Na máquina Windows fraca, em CPU:** deve rodar (o código cai para CPU sozinho [V]); o mais pesado é o detector S3FD por quadro. Tempo para 5 s (125 quadros): 💭 de 1 a 5 minutos [NV]. Recomendo rodar localmente com `facedet_scale 0.25` (padrão) — custo zero — e deixar a placa só para gerar.

---

## 4. Conversão de voz (voz → voz) em português do Brasil

| Modelo | Licença (código / pesos) | Sem treino? Referência | Português | Mantém a duração? | VRAM / velocidade | Situação | Nota |
|---|---|---|---|---|---|---|---|
| **Seed-VC v1** (offline `whisper-small` 22 kHz; ou `whisper-base` 44 kHz com F0) | **GPL-3.0** [V]; pesos GPL-3.0 segundo espelho do HF [V2] | sim, 1 a 30 s [V]; ajuste fino opcional com pouco áudio (R2) | não declarado [V]; usa Whisper como codificador de conteúdo (multilíngue) [V] → 💭 deve funcionar [NV] | sim com `--length-adjust 1.0` (padrão) [V para o parâmetro; NV para "exato ao quadro"] | não publicado; testado em 3060 de notebook [V]; 💭 < 6 GB [NV] | **arquivado em 21/11/2025** [V] | **80** |
| Seed-VC v2 | GPL-3.0 [V] | sim [V] | idem | só com `--convert-style false`; com o modo de estilo ligado (modelo autorregressivo) o ritmo pode mudar [NV] | — | arquivado | 70 |
| **Chatterbox VC** | MIT [V] | sim (fonte + referência) (R2) | não declarado para VC [V] | mantém tempo e entonação da fonte [V2, R2] | — | **aposentado em ago/2026** [V]; marca d'água Perth em toda saída [V] | **72** |
| **RVC v2 / Applio** | MIT [V] | **não**: treina por voz; mínimo 10 min limpos, ideal ~30 min; 200–400 épocas [V2, docs Applio] | prosódia vem da fonte (F0 RMVPE) (R2) → independe do idioma [V2] | sim (converte quadro a quadro) [NV] | treino 💭 30–90 min de placa [NV] | Applio em manutenção reduzida [V] | 75 para personagem fixo |
| OpenVoice v2 | MIT, uso comercial livre [V] | sim | idiomas nativos: en, es, fr, zh, ja, ko — **sem português** [V] | — | — | parado desde abr/2024 [V] | 40 |
| MeanVC2 (ASLP) | Apache-2.0 [V] | sim | só en/zh [V] | — | 18M parâmetros; RTF < 0,63 em 1 núcleo de CPU [V] | jun/2026 | 35 (sem português) |
| Vevo / Vevo1.5 / Vevo2 (Amphion) | **CC-BY-NC(-ND)** [V2/R2] | sim | — | Vevo-Timbre preserva estilo [V2] | — | — | 0 (não comercial) |
| CosyVoice 3 (modo VC) | Apache-2.0 | sim | português fora dos idiomas (R2) | — | — | — | 20 |
| IndexTTS-2 / 2.5 | licença bilibili, comercial sob contato (R2) | é TTS, não conversor | sem português (R2) | `duration_factor` (R2) | — | — | 10 |
| FreeVC | — | sim | — | — | — | antigo (2022) [NV] | 20 |
| Lançamentos de 2026 | — | OneVoice (arXiv 2601.18094) sem pesos confirmados [V2]; OmniVoice é TTS com pesos não comerciais [V2] | — | — | — | — | — |

Fontes: https://github.com/Plachtaa/seed-vc · https://huggingface.co/rtikw/Seed-VC · https://github.com/resemble-ai/chatterbox · https://github.com/IAHispano/Applio · https://applio-docs-tests.pages.dev/getting-started/training · https://github.com/RVC-Project/Retrieval-based-Voice-Conversion-WebUI/wiki/FAQ-(Frequently-Asked-Questions) · https://github.com/myshell-ai/OpenVoice · https://huggingface.co/ASLP-lab/MeanVC2 · https://huggingface.co/amphion/Vevo1.5 · https://arxiv.org/abs/2601.18094

**Sobre a GPL do Seed-VC:** GPL-3.0 não proíbe uso comercial; a obrigação de abrir código só nasce se **distribuirmos** o programa. Rodar no nosso servidor/placa para gerar vídeos não é distribuição (a GPL não é a AGPL) [V2, leitura comum da licença; não é parecer jurídico].

**Campeão:** Seed-VC v1 (modelo offline, e o de 44 kHz com F0 para comparar).
```bash
git clone https://github.com/Plachtaa/seed-vc && cd seed-vc   # arquivado; fixar o commit e guardar cópia dos pesos
pip install -r requirements.txt                                # Python 3.10 sugerido [V]
python inference.py --source voz_original.wav --target ref_personagem.wav --output out/ \
  --diffusion-steps 30 --length-adjust 1.0 --inference-cfg-rate 0.7 --fp16 True
# variante 44 kHz: --f0-condition True (baixa o checkpoint whisper-base/44k)
```
Valores de `diffusion-steps` e `cfg-rate` são sugestão nossa [NV]; os nomes dos parâmetros estão no README [V].

**Reserva:** Chatterbox VC (`pip install chatterbox-tts`, depois `example_vc.py` do repositório [V para o arquivo; nome do pacote NV]). Plano de longo prazo para personagem fixo: gerar 20–30 min de fala do personagem uma vez e treinar um RVC (Applio).

**Conferência obrigatória depois da conversão [NV]:** comparar a duração do arquivo convertido com a do original (diferença ≤ 1 quadro, 40 ms) e rodar o SyncNet de novo.

---

## 5. Limpeza de áudio antes da conversão

| Ferramenta | Uso | Licença | Situação | Recomendação |
|---|---|---|---|---|
| **audio-separator** + **BS-RoFormer** (`model_bs_roformer_ep_317_sdr_12.9755.ckpt`) ou **MelBand RoFormer** (Kim) | separar voz e música | ferramenta MIT [V]; pesos MelBand Kim: etiqueta MIT no HF [V]; BS-RoFormer (UVR): licença dos pesos não conferida [NV] | ativo; GPU e CPU (`pip install "audio-separator[gpu]"` ou `[cpu]`) [V] | **1º passo** quando houver música. Guardar a faixa instrumental e recolocá-la por baixo da voz convertida |
| Demucs (`htdemucs_ft`, `--two-stems=vocals`) | separar voz e música | MIT [V] | **arquivado em 01/01/2025**; segue em github.com/adefossez/demucs [V] | reserva |
| **DeepFilterNet 3** | tirar ruído residual de fala | MIT ou Apache-2.0 [V] | só WAV 48 kHz no binário; `pip install deepfilternet` [V] | 2º passo, só se sobrar ruído |
| Resemble Enhance | remover ruído + "melhorar" (amplia banda) | MIT [V] | sem versões publicadas [V] | evitar **antes** da conversão: o "melhorador" pode mexer no timbre [NV]; testar só no fim, se faltar brilho |

Ordem: separar (RoFormer) → limpar (DeepFilterNet, opcional) → converter voz → mixar de volta com a música original.

---

## 6. O ChatGPT sugeriu MuseTalk 1.5 para a boca e Seed-VC para a voz. Concordo?

- **MuseTalk 1.5 como primeiro teste de boca: discordo.** Rosto em 256×256 [V], metade dos 512 do LatentSync 1.6, que já testamos e borrou (R15). O próprio README admite que não preserva formato e cor dos lábios e que treme por gerar quadro a quadro [V]. No artigo do LatentSync ele também tem a pior nota de sincronia entre os comparados (Sync-C 6,8 vs 8,9) [V]. É rápido e barato, mas para close de especialista vai piorar o que temos. Melhor primeiro teste: **TaoMate-FVSR**, depois **TBDub**.
- **Seed-VC para a voz: concordo, com ressalvas.** É o conversor aberto sem treino mais forte que achamos, com 1 a 30 s de referência [V] e parâmetro de duração [V]. Ressalvas: repositório congelado desde 21/11/2025 [V] (fixar versão e guardar pesos), licença GPL-3.0 [V] (ok para uso interno), e português não está documentado (precisa do teste de ouvido).

---

## 7. O que testar na placa, em que ordem

Placa: A6000 48 GB a US$ 0,69/h. Clipe de teste: 5 s do vídeo do dono (fonte `proprio`). Tempos e custos são previsão nossa [NV].

| # | Teste | Onde | VRAM prevista | Tempo de sessão previsto | Custo previsto | Critério de aprovação |
|---|---|---|---|---|---|---|
| 0 | **Medidor SyncNet** no vídeo original, no Wan-Animate atual e no LatentSync de R15 | **máquina local, CPU** (ou de carona na placa) | < 2 GB (ou CPU) | 20 min de instalação + ~5 min por vídeo | **US$ 0** | ter a régua: offset e LSE-C do original como referência |
| 1 | **TaoMate-FVSR** 1× e 2× com o áudio original, no vídeo ampliado | placa | 16 GB (1×); 💭 24–32 GB (2×) | ~60 min (baixar ~15 GB + 2 rodadas) | **~US$ 0,70** | offset 0; LSE-C ≥ 90% do original; dentes nítidos no olho |
| 2 | **TBDub Student** (2 passos) no mesmo clipe | placa | 15–28 GB | ~45 min (baixar ~15 GB) | **~US$ 0,55** | idem; comparar lado a lado com o 1 |
| 3 | Voz: separação RoFormer + **Seed-VC v1** (22 kHz e 44 kHz) + **Chatterbox VC** | placa (mesma sessão do 2, se der) | 💭 < 8 GB | ~30 min | **~US$ 0,35** | duração igual ao original (≤ 40 ms); ouvido do dono; SyncNet não pode piorar |
| 4 | (Só se 1 e 2 falharem) **Lip Forcing 14B** | placa | ~37 GB com textos pré-calculados | ~75 min (modelo grande) | **~US$ 0,90** | idem ao 1 |
| | **Total (0–3)** | | | | **≈ US$ 1,60; com o 4, ≈ US$ 2,50; teto US$ 3** | |

Avisar o dono antes de ligar a placa (regra de gastos).

---

## 8. Riscos e lacunas

- Números de qualidade do TaoMate e do TBDub são do próprio autor (mesma empresa, TaoLive) e quase todos em autorreconstrução, não em troca de pessoa [V]. Não achei teste independente de nenhum dos três modelos novos [V2].
- Nenhum dos modelos de boca declara treino em português; TBDub mostra demo em 7 idiomas [V].
- Licenças escondidas: GPEN (TaoMate), InsightFace (Lip Forcing, LatentSync), pesos BS-RoFormer.
- Seed-VC e Chatterbox estão congelados: guardar cópia dos pesos no nosso armazenamento.
- SyncNet é régua imperfeita: usar para atraso e comparação, não como aprovação final.
