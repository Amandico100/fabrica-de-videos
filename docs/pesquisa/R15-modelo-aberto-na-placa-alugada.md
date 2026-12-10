# R15 — Modelo aberto na placa alugada: trocar o especialista de um vídeo (2026-12-10, noite)

Marcas: 📊 medido · 🧮 calculado do medido · 💭 opinião. Câmbio US$ 1 = R$ 5,73. Vídeos e imagens ficam fora do git (`dados/insumos/prova14` a `prova17`).

## 0. Resumo

1. **A receita que troca tudo funciona com código aberto.** Imagem-base (primeiro quadro do vídeo refeito com personagem, roupa e cenário novos, legendas removidas) + modelo aberto que anima essa imagem com a atuação do vídeo original. Testado em 5 s do vídeo do Dr. Renan (`VIDEOS EXEMPLOS/`), que é o tipo de vídeo que o dono quer modelar. **Nota do dono: 6 no máximo** ("está melhor, estamos no caminho; precisa de boca mais fiel, cenário com vida, outros personagens e custo menor").
2. **Campeão provisório de produção: Wan-Animate-2 destilado, 4 passos, 480×832, com o nó de cache**, no ComfyUI, em placa alugada: 📊 199 s de placa para 5,06 s de vídeo numa RTX A6000 de US$ 0,69/h = 🧮 **US$ 0,45 = R$ 2,59 por minuto** só de geração. Com 10 passos custa R$ 5,6/min e a diferença de qualidade é pequena (💭 e 📊 boca igual).
3. **Reserva barata: Wan2.2-Animate + LoRA lightx2v, 4 passos**: 📊 96 a 111 s por 5 s = 🧮 R$ 1,25 a 1,44/min. Rosto menos estável (0,76 contra 0,86), expressão às vezes estranha, queixo mexe pouco.
4. **Kling Motion Control (régua paga): R$ 24/min.** No trecho do dono, a boca do Wan-Animate-2 empata com a dele (ritmo 0,64 contra 0,63).
5. **720p direto é caro** (R$ 4,6/min no v1; R$ 16,7/min no v2 com 10 passos). Caminho: gerar em 480p e ampliar (a medir).
6. **LatentSync 1.6 (boca pelo áudio, aberto) sozinho não serve:** acerta o tempo (atraso 0,27 s → 0,00 s; ritmo 0,63 → 0,68; lábios 0,72) mas borra a boca. Precisa de restauração depois ou de outro modelo.
7. **Nenhum vídeo passou ainda no critério rigoroso de boca** (ritmo do queixo ≥ 0,70 com amplitude 0,6 a 1,6). Melhor até agora: lábios 0,79 a 0,86 no par do médico.

## 1. Como foi feito

- Entrada: `prova16/renan5_720.mp4` (720×1280, 30 qps, 5,0 s; rosto ≈ 27% da altura, mãos perto da lente, objeto na mão, legenda queimada).
- Imagem-base: `prova16/base_medico.png`, Nano Banana Pro Edit pelo endpoint público do RunPod, 📊 US$ 0,14, um pedido, 65 s. Custo de imagem, não de vídeo.
- Vídeo: ComfyUI numa RTX A6000 48 GB SECURE (US$ 0,69/h); scripts `bancada/placa/wananimate_prova.py`, `wananimate_medico.py` e `bancada/placa/wananimate/`. Tempo fixo da sessão 📊 6,0 min até a primeira rodada (pesos de 17 GB baixam em 1,5 a 2,5 min).
- Voz: a original, recolocada. Troca de voz ainda não feita.

## 2. Medidas 📊 (vídeo de 81 quadros a 16 qps = 5,06 s)

| Modelo | Par | Resolução / passos | Geração | VRAM | 🧮 s de placa por s de vídeo | 🧮 US$ (R$) por minuto na A6000 |
|---|---|---|---|---|---|---|
| Wan2.2-Animate + lightx2v ("v1") | dono | 480×832 / 4 | 96 a 104 s | 30 GB | 19 a 20,5 | 0,22 a 0,24 (1,25 a 1,35) |
| v1 | médico | 480×832 / 4 | 111 s | — | 21,9 | 0,25 (1,44) |
| v1 | médico | 720×1280 / 4 | 351 s | 38,5 GB | 69,2 | 0,80 (4,56) |
| Wan-Animate-2 destilado + cache ("v2") | dono | 480×832 / 10 | 433 s | 35 GB | 85,5 | 0,98 (5,63) |
| v2 + cache | dono | 480×832 / **4** | 199 s | 36 GB | 39,4 | **0,45 (2,59)** |
| v2 + cache | médico | 480×832 / 10 | 429 s | 35 GB | 84,8 | 0,98 (5,59) |
| v2 + cache | médico | 720×1280 / 10 | 1282 s | 38,5 GB | 253 | 2,91 (16,7) |

Qualidade do par do médico (📊 `bancada/medir_boca.py` e `bancada/medir_identidade.py`):

| | v2 480p/10 | v1 480p/4 | v2 720p/10 | v1 720p/4 |
|---|---|---|---|---|
| Rosto contra a imagem-base (média; mín) | 0,86; 0,82 | 0,76; 0,65 | 0,84; 0,80 | 0,77; 0,71 |
| Lábios: correlação (melhor atraso) | 0,79 (−0,03 s) | 0,86 (0,00 s) | 0,73 (+0,07 s) | 0,84 (0,00 s) |
| Ritmo do queixo: correlação | 0,49 | 0,72 | 0,57 | 0,62 |
| Amplitude do queixo | 1,02 | 0,37 | 1,23 | 0,65 |

Par do dono (trecho da praia, plano médio): ritmo v2 0,64, Kling 0,63, v1 0,47 (v1 atrasa 0,5 s e abre 17%); identidade contra as fotos reais 0,36 a 0,38 nos dois.

## 3. O que falta medir (próxima rodada, `prova17`)

1. v2 com 4 passos numa placa rápida (RTX 5090 ou 4090): 💭 R$ 0,6 a 1,3/min.
2. v2 a 30 qps com janelas (taxa do treino oficial): 💭 boca mais fluida.
3. Cenário com vida: mesma pessoa num bar de praia e na Times Square, com o pedido de texto descrevendo o movimento do fundo.
4. Personagem com ficha: a Lia no lugar da Maiara.
5. 480p + ampliação aberta para 1080p contra 720p direto.
6. Voz do personagem sobre a fala original.

## 4. Gasto da noite 📊

| Item | US$ |
|---|---|
| LatentSync: 4 sessões de placa (3 falharam por instalação ou máquina com defeito) | 0,265 |
| Wan Animate v1 e v2: 2 sessões (65 min de A6000 + 1 tentativa) | 0,79 |
| Imagem-base do médico | 0,14 |
| 3 imagens-base da rodada seguinte | 0,42 |
| **Total** | **≈ 1,62** |

Saldo do RunPod: 9,5856 (antes das placas) → 8,3913 depois das duas sessões e da primeira imagem (diferença 1,1943 = 0,265 + 0,79 + 0,14, 📊 confere a US$ 0,001). Zero máquinas e zero volumes ao fim de cada sessão, conferido pela API.

## 5. Lições

- Nuvem comunitária do RunPod: uma 4090 de US$ 0,34/h veio com defeito de placa e rede lenta (22 min perdidos). Para prova, SECURE; para produção, testar a placa no primeiro minuto e trocar.
- Envio de arquivo pelo `exec` em partes pequenas e reenviáveis (um envio grande deu 504).
- A imagem do RunPod liga `hf_transfer` sem tê-lo instalado; `mediapipe==0.10.11` saiu do PyPI.
- Modo "animar a imagem" resolve de graça a legenda queimada: o vídeo novo nasce sem ela.
