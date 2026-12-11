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

## 6. Rodada 2 (`prova17`, 2026-12-10, fim da tarde): cenário com vida, outro personagem, 30 qps, ampliação

Mesma placa da rodada 1 (RTX A6000 SECURE, US$ 0,69/h): nenhuma RTX 5090 apareceu disponível em 6 minutos de espera. Modelo: Wan-Animate-2 destilado int8, 480×832, 4 passos, cache na RAM, salvo indicação. O arquivo final é sempre salvo a 30 qps: nas rodadas de 16 qps isso é **repetição de quadros** (filtro `fps=30`, sem interpolação), então o movimento real continua a 16 qps; só a rodada "30 qps" gerou 153 quadros de verdade, com o vídeo-guia a 30 qps. Orquestrador: `bancada/placa/wananimate17_prova.py`. Arquivos em `dados/insumos/prova17/` (fora do git).

| Rodada | 📊 Geração | 📊 VRAM | 🧮 R$/min de vídeo | 📊 Identidade | 📊 Boca: queixo / lábios (melhor defasagem) |
|---|---|---|---|---|---|
| médico, escritório (1ª, carrega o modelo) | 236 s | 34,8 GB | 3,07 | 0,84 | 0,43 / 0,86 |
| médico no bar de praia | 225 s | 34,3 GB | 2,92 | 0,84 | 0,63 / 0,80 |
| médico na Times Square | 227 s | 34,4 GB | 2,96 | 0,87 | 0,47 / 0,82 |
| **Lia no lugar da Maiara** | 229 s | 34,7 GB | 2,98 | 0,80 (base) / 0,74 (rosto-mestre) | **0,94 / 0,96 — passa** |
| bar, texto pedindo mais movimento, 6 passos | 314 s | 34,4 GB | 4,08 | 0,81 | 0,50 / 0,76 |
| médico a 30 qps (153 quadros, em janelas) | 1001 s | 35,3 GB | 12,94 | 0,83 | **0,72 / 0,86 — passa** |
| médico, 6 passos | 338 s | 34,6 GB | 4,40 | 0,84 | 0,46 / 0,84 |
| médico, cache na placa | 221 s | 40,5 GB | 2,87 | 0,84 | 0,44 / 0,86 |
| ampliação SeedVR2 3B para 1080×1920 (soma ao gerado) | 286 s | 45,5 GB | +3,72 | 0,81 | 0,48 / 0,83 |
| médico em 720×1280 | 690 s | 37,2 GB | 8,98 | 0,84 | 0,47 / 0,78 |

O que a rodada ensinou:

1. **O modelo anima o personagem, não o cenário.** O cenário novo fica firme e acompanha o balanço da câmera, mas o fundo quase não se mexe (movimento medido nas laterais: 1,5 no bar e 2,7 na Times Square, contra 0,5 no cenário parado). Pedir mais movimento no texto, com 6 passos, não mudou (1,6). Cenário com vida pede outro caminho: compor o personagem sobre um vídeo de fundo, ou outro modelo.
2. **A boca depende do vídeo-guia e da taxa de quadros.** Com a Lia (rosto de frente, nítido, enquadramento mais aberto) a boca passou com folga. Com o médico, só passou a 30 qps — e 30 qps custou 4,4 vezes mais. Ressalva: parte do ganho pode vir da medida, porque o vídeo de 16 qps é interpolado para 30 antes da comparação.
3. **6 passos e cache na placa não melhoram nada.** Ficam os 4 passos.
4. **480p + ampliação é melhor negócio que 720p direto**: R$ 6,6/min contra R$ 9/min, e o rosto sai mais nítido (nitidez 260 contra 30). Defeito: o SeedVR2 3B exagera rugas da testa e a identidade cai de 0,84 para 0,81. A ampliação sozinha custa mais que a geração; é o próximo ponto a baratear.
5. **O custo por minuto desta placa é R$ 2,9 a 3,1** nas rodadas quentes (225 a 236 s), não os R$ 2,59 da rodada 1 (199 s). A diferença é variação entre máquinas do mesmo tipo.

Gasto 📊: 73 min de placa = US$ 0,84; saldo 7,952 → 7,101 (variação 0,85). Zero máquinas e zero volumes, conferido pela API.

Nota do dono para a rodada 1: 6 em 10, "estamos no caminho". Rodada 2 enviada a ele para avaliação; nenhuma mudança no motor antes dessa avaliação.

## 7. Medidor de sincronia padrão (SyncNet) na máquina local — 2026-12-10, noite

`bancada/medir_sincronia.py` (nosso) usa o SyncNet original (`joonson/syncnet_python`, MIT; código e pesos em `dados/ferramentas/`, fora do git). Roda em CPU, de graça: 40 a 90 s por vídeo de 5 s, mais cerca de 70 s para abrir o processo. Dá o atraso em quadros (a 25 qps), LSE-C (confiança; maior é melhor) e LSE-D (distância; menor é melhor). Como os nossos originais ficam abaixo dos 7 a 8 dos artigos, **a medida honesta é a diferença contra o original do mesmo trecho**.

| Vídeo | Atraso (quadros / ms) | 📊 LSE-C | 📊 LSE-D | Diferença de LSE-C contra o original |
|---|---|---|---|---|
| Dr. Renan, **original** | +1 / 40 | 6,43 | 8,14 | — |
| médico, Wan-Animate-2, 480p, 10 passos (rodada 1) | −1 / −40 | 4,13 | 10,49 | −2,30 |
| médico, Wan 2.2 Animate, 480p (rodada 1) | +1 / 40 | 5,07 | 9,47 | −1,36 |
| médico, Wan-Animate-2, 480p, 4 passos, 16 qps | 0 | 4,14 | 10,21 | −2,29 |
| **médico, 30 qps de verdade (153 quadros)** | +2 / 80 | **6,59** | **8,33** | **+0,16** |
| médico no bar | 0 | 3,56 | 10,69 | −2,87 |
| médico na Times Square | +1 / 40 | 3,87 | 10,17 | −2,56 |
| médico ampliado para 1080p | 0 | 4,05 | 10,28 | −2,38 |
| médico em 720p, 16 qps | +3 / 120 | 5,40 | 8,98 | −1,03 |
| Maiara, **original** | 0 | 5,30 | 7,53 | — |
| Lia no lugar da Maiara, 16 qps | −2 / −80 | 3,23 | 9,96 | −2,07 |
| dono na praia, **original** (plano médio) | 0 | 2,84 | 8,29 | — |
| Kling Motion Control, plano médio | 0 | 1,78 | 10,30 | −1,06 |
| Kling + LatentSync | 0 | 4,07 | 8,44 | +1,23 |

Leituras:

1. **A boca depende de quadros de verdade por segundo.** A 16 qps todo vídeo gerado perde 2 a 3 pontos; a 30 qps empata com o original. A fala tem movimentos de boca mais rápidos do que 16 quadros por segundo conseguem mostrar. A resolução ajuda menos (720p: −1,03).
2. **A ampliação não muda a boca** (4,05 contra 4,14): confirma que a boca se resolve na geração ou num corretor, não no ampliador.
3. **A Lia não está aprovada.** O medidor caseiro aprovou (o queixo abre e fecha no ritmo), mas o SyncNet mostra queda de 2,07: o formato da boca não bate com o som. Os dois medidores andam juntos; nenhum sozinho aprova.
4. **O atraso fica em ±3 quadros em todos**: o defeito é boca fraca, não boca adiantada ou atrasada.
5. **Armadilha confirmada:** o LatentSync passa do original (+1,23) borrando a boca. O SyncNet premia quem foi treinado com ele e não vê borrão. Serve como alerta automático, não como aprovação final.

Regra proposta para a fábrica (alerta automático): atraso de no máximo ±2 quadros e LSE-C de pelo menos o do original menos 1,0; junto com o medidor caseiro (ritmo ≥ 0,70) e com o olho humano.

## 8. Rodada 3 (`prova18`, 2026-12-10, noite): botões de boca, SCAIL-2, corretores de boca e troca de voz

Duas placas em paralelo na nuvem segura do RunPod (A6000 a US$ 0,69/h e A40 a US$ 0,59/h; a comunitária não tinha placa). Gasto 📊 US$ 1,14 (0,66 + 0,46 + arredondamentos); saldo 7,101 → 5,957; zero máquinas e volumes ao fim. Scripts: `bancada/placa/wananimate18_prova.py`, `wananimate18_extra.py`, `bocavoz18_prova.py`. Arquivos em `dados/insumos/prova18/a/` e `b/`. Medidor padrão: `dados/insumos/prova18/sincronia_rodada3.jsonl`. Original do Dr. Renan: LSE-C 6,43.

### 8.1 Geração (placa A) — médico no escritório, 480×832, 4 passos, salvo indicação

| Rodada | 📊 Tempo | 🧮 R$/min | 📊 Identidade | 📊 Queixo / lábios (caseiro) | 📊 LSE-C (diferença para o original) |
|---|---|---|---|---|---|
| referência: 16 qps, força do guia 1,0 (rodada 2) | 224 s | 2,92 | 0,84 | 0,43 / 0,86 | 4,14 (−2,29) |
| força do guia 1,3 | 204 s | 2,65 | 0,82 | 0,45 / 0,84 | não medido |
| força do guia 1,6 | 198 s | 2,57 | 0,81 | 0,48 / 0,83 | 4,48 (−1,95) |
| **24 qps** (121 quadros, 2 janelas) | 386 s | 5,05 | 0,83 | 0,67 / 0,86 | **6,36 (−0,07)** |
| 30 qps em 2 trechos de 77 quadros emendados | 377 s | 4,84 | 0,84 | 0,56 / 0,86 | 5,67 (−0,76); pulo visível na emenda |
| 576×1024, 16 qps | 317 s | 4,12 | 0,83 | 0,48 / 0,86 | 4,25 (−2,18) |
| SCAIL-2, 6 passos, 16 qps | 308 s | 4,01 | 0,83 | 0,64 / 0,82 (abre 65%) | 5,92 (−0,51) |
| SCAIL-2 no bar de praia | 334 s | 4,35 | 0,83 | 0,43 / 0,67 | 4,83 (−1,60) |
| Wan-Animate-2 base, 12 passos, bar | 508 s | 6,61 | 0,82 | 0,37 / 0,46 | não medido |
| Lia, força do guia 1,0 (repetição) | 201 s | 2,62 | 0,79 | 0,94 / 0,96 | 3,17 (original da Maiara 5,30: −2,13) |

- **24 qps empata com o original no medidor padrão** por 1,9 vez o custo dos 16 qps (são duas janelas inteiras de 81 quadros; é o esperado para 121 quadros, não desperdício).
- Força do guia e resolução maior não melhoram a boca. Fica em 1,0 e 480p.
- SCAIL-2: boca melhor que o Wan-Animate-2 a 16 qps no escritório (5,92 contra 4,14), pior no bar, 40% mais caro, fundo quase tão parado. Não substitui; vale um teste a 24 qps.
- Modelo base (sem destilação): fundo mais vivo (movimento 3,7 contra 1,5), mas cabeça borrada e boca muito pior. Não serve.
- Movimento do fundo no bar: destilado 1,5; SCAIL-2 1,7; base 3,7. Nenhum modelo sozinho dá cenário vivo: confirma o caminho das camadas (R17).

### 8.2 Corretores de boca guiados pelo áudio (placa B), sobre o médico a 16 qps

| Corretor | 🧮 R$/min | 📊 Identidade | 📊 Queixo (caseiro) | 📊 LSE-C | A olho (recortes da boca) |
|---|---|---|---|---|---|
| sem corretor, 480p | — | 0,835 | 0,43 | 4,14 | — |
| TBDub, 480p | 1,0 | 0,813 | 0,56 | 6,61 | segue o som; boca mole, cor um pouco mais quente |
| TBDub, 1080p | 1,15 | 0,793 | 0,48 | 7,09 | degrau de nitidez visível na boca |
| TaoMate 2×, 480p | 6,2 | 0,801 | 0,52 | 6,57 | dentes nítidos; apaga a barba, deixa pontos escuros, muda o rosto |
| TaoMate 1×, 1080p | 2,1 | 0,762 | 0,65 | 6,79 | lábios inchados, risco vertical no queixo |
| bar: TBDub / TaoMate 2× | 1,0 / 6,2 | 0,71 / 0,71 | 0,56 / 0,49 | 6,87 / 6,88 | sem ganho visível |

Os dois medidores discordam aqui, e a discordância ensina: **os corretores acertam o som (LSE-C igual ou acima do original), mas desenham uma boca diferente da atuação original e deixam marca visível**. O medidor padrão premia esse tipo de modelo (armadilha da seção 7). Conclusão provisória: corretor não substitui gerar a 24 qps; o TBDub em 480p **antes** da ampliação fica como candidato barato a testar com o olho do dono (16 qps + TBDub = R$ 3,9/min contra R$ 5,05 dos 24 qps).

### 8.3 Troca de voz (placa B): fala do Dr. Renan → voz do dono

| Modelo | 📊 Diferença de duração | 📊 Semelhança com a voz-alvo (trecho não usado como referência) | Custo |
|---|---|---|---|
| voz original do Dr. Renan | — | 0,58 a 0,60 | — |
| **Seed-VC v1** | 7,7 ms (5 s) e 11,4 ms (30 s) | **0,81 a 0,85** | 14 s de placa por minuto de áudio; 2 a 3 GB |
| Chatterbox VC | 0 ms | 0,77 a 0,78 (põe marca d'água) | parecido |
| teto prático (dono contra dono) | — | 0,92 a 0,96 | — |

- Separação de voz e fundo antes (54 s) e fundo recolocado depois.
- **A troca de voz baixa a nota do medidor padrão por si só:** o vídeo ORIGINAL do Dr. Renan com a voz convertida dá LSE-C 4,91 (contra 6,43 com a voz dele). Para vídeo com voz trocada, a referência passa a ser esse controle. O vídeo completo (personagem + cenário + voz + TaoMate) dá 4,97: empata com o controle.
- Falta o ouvido do dono (ruído, sotaque) e testar com voz de personagem que não seja a dele.

### 8.4 O que fica decidido para a rodada 4

1. Boca: gerar a 24 ou 25 qps é o caminho de qualidade; baratear por placa mais rápida e mais barata (R18) e por aceleração (SageAttention), não por corretor.
2. Voz: Seed-VC v1 entra na receita.
3. Fundo com vida: camadas (R17), variante com placa de vídeo real.
4. Ampliação: trocar o SeedVR2 por ampliador rápido e ampliar só a camada do personagem.

## 9. Rodada 4 (`prova19`, 2026-12-10, fim da noite): placa rápida, cenário vivo em camadas e voz de IA

Regra nova do dono aplicada: **uma pergunta por sessão paga, com critério escrito antes**. Duas placas, duas perguntas. Gasto total 📊 **US$ 1,01** (saldo de US$ 5,957 para US$ 4,942; teto anunciado US$ 2,20): imagem do fundo limpo US$ 0,14, sessão de velocidade US$ 0,54, sessão de camadas US$ 0,33. Mais cerca de US$ 0,03 🧮 da cota do ElevenLabs para a amostra de voz. Câmbio usado: 5,73.

### 9.1 Pergunta A: quanto custa a boca fiel (24 qps) numa placa rápida?

RTX 5090 SECURE do RunPod (US$ 1,39/h; a comunitária de US$ 0,69/h não apareceu), mesmo fluxo, mesma semente, 121 quadros a 24 qps, 480×832, 4 passos. Nada transbordou para a memória comum (pico de 28 a 29 GB dos 32).

| Rodada | 📊 Tempo | 🧮 R$/min na placa usada | 📊 Identidade | 📊 Queixo / lábios (caseiro) | 📊 LSE-C (original 6,43) |
|---|---|---|---|---|---|
| A6000, rodada 3 (US$ 0,69/h) | 386 s | 5,05 | 0,83 | 0,67 / 0,86 | 6,36 |
| 5090 sem acelerador, quente | 166 s | 4,37 | 0,82 | 0,58 / 0,86 | 6,35 |
| 5090 + SageAttention 2.2, 1ª rodada | 152 s | 4,00 | 0,82 | 0,62 / 0,87 | 6,44 |
| **5090 + SageAttention 2.2, quente** | **138 s** | **3,63** | 0,82 | 0,60 / 0,85 | 6,18 |
| idem, sobreposição de janelas pedida 16 | 138 s | 3,63 | 0,82 | 0,64 / 0,86 | 6,27 |
| bar de praia, 5090 + Sage | 137 s | 3,62 | 0,83 | 0,53 / 0,80 | 5,43 (a 16 qps era 3,56) |

- **A 5090 é 2,3 vezes mais rápida que a A6000; com SageAttention, 2,8 vezes.** O acelerador corta 17% e não muda rosto nem boca (LSE-C 6,18 a 6,44 contra 6,35 sem ele: dentro da variação entre rodadas). Compilar o SageAttention na placa levou cerca de 7 minutos: tem de ir pronto na imagem.
- **O preço da hora decide.** O mesmo tempo (138 s por 5 s de vídeo = 27,4 s de placa por segundo de vídeo) custa 🧮: R$ 3,63/min a US$ 1,39/h (RunPod SECURE); **R$ 1,86/min a US$ 0,71/h (5090 típica do Vast.ai)**; R$ 1,80 a US$ 0,69/h (RunPod comunitária, quando houver); R$ 0,65 a US$ 0,25/h (Salad, interrompível). Falta medir fora do RunPod.
- A "sobreposição 16" não mudou nada em 5 s: as janelas continuam as mesmas duas. Só importa em vídeo longo.
- O medidor caseiro do queixo dá 0,53 a 0,64 na 5090 contra 0,67 na A6000 com a mesma semente (o modelo em int8 varia um pouco de placa para placa); o SyncNet não vê diferença. Nenhum dos dois aprova sozinho.
- Não rodou: `torch.compile` (acabou o prazo).
- Erros de processo corrigidos nos scripts: regra de escolha pegou uma A6000 na 1ª tentativa (apagada em 1,3 min, US$ 0,015); teste de importação do SageAttention deu falso negativo por rodar de dentro da pasta do código; medidas automáticas chamavam o `bash` errado no Windows.

### 9.2 Pergunta B: o fundo ganha vida em camadas?

A40 SECURE (US$ 0,59/h), 33,3 min. Receita: fundo sem o personagem (imagem, US$ 0,14, uma vez) → placa de vídeo do fundo com Wan 2.2 I2V + LoRA de 4 passos, 720×1280, 81 quadros → recorte do personagem e da mesa (SAM 3.1 por texto + BiRefNet em 2048) → composição local em CPU (`bancada/compor_camadas.py`: mede o balanço da câmera no vídeo do personagem e aplica na placa, iguala cor e nitidez, grão).

| Medida | Um modelo só (rodada 2) | Camadas |
|---|---|---|
| 📊 Movimento próprio do fundo (mesma base, 16 qps) | 1,54 | **2,80** (meta era ≥ 4: **não batida**; a placa sozinha mede 2,97) |
| 📊 Identidade | 0,838 | 0,825 |
| 📊 Queixo / lábios (caseiro) | 0,63 / 0,80 | 0,65 / 0,79 |

- **A olho (quadros em tamanho cheio):** o barman trabalha e muda de lugar, a moça bebe, as ondas quebram, as palmeiras balançam. Borda do recorte invisível no cabelo, na mão borrada e na mesa — porque atrás da pessoa está a mesma cena. O balanço da câmera colou (até 59 px, 0,6°, 4,7% de aproximação).
- **O que ainda denuncia:** o fundo anda aos trancos (16 qps repetidos para 30); o movimento é moderado; a cena tem só 5 s (laço não testado); o personagem ampliado por método simples fica mais macio que o fundo.
- A semente 7 do fundo desobedeceu "câmera parada" (a câmera andou de lado) e foi descartada: **placa de fundo precisa de conferência automática de câmera parada.**
- Os três recortes (SAM, SAM + RVM, SAM + BiRefNet) ficaram quase iguais; a diferença só aparece na mão borrada.

| Camada | 📊 Tempo para 5 s | 🧮 Custo |
|---|---|---|
| Placa de fundo (Wan 2.2 I2V) | 318 s | uma vez por cenário: R$ 0,35 |
| Recorte SAM (homem + mesa) + BiRefNet 2048 | 32 + 21 + 89 s | R$ 1,85/min |
| Recorte RVM (reserva; GPL-3) | 6,5 s | R$ 0,08/min |
| Ampliação do personagem com FlashVSR v1.1 | 335 s | R$ 4,36/min |
| Composição | 148 s em CPU local | ≈ 0 |

- **FlashVSR v1.1 não é o ampliador barato que o R17 estimava:** estourou a memória na primeira tentativa, funcionou com atenção em pedaços e levou 335 s (SeedVR2: 286 s). Sem o kernel esparso (só há versão pronta para Windows) fica caro. Qualidade boa (pele e cabelo nítidos sem exagerar rugas). A ampliação continua sem solução barata.
- **O recorte fino também pesa** (R$ 1,85/min). Caminhos: BiRefNet em 1024, recorte só por SAM, ou rodar o recorte na mesma placa logo depois da geração (o modelo é pequeno).

### 9.3 Voz de IA para o personagem

Pedido do dono: "recriar o áudio com alguma IA que tenha bom desempenho e seja muito realista". A chave do ElevenLabs só tem texto para fala; a troca de voz deles foi recusada (sem cobrar). Solução: amostra de 21 s da voz "George" por texto para fala (343 caracteres, ≈ US$ 0,03) usada como voz-alvo no Seed-VC v1 sobre a fala do Dr. Renan.

- 📊 Duração idêntica à entrada (220.500 e 1.323.000 amostras); 78 s de placa para os dois trechos (5 s e 30 s).
- 📊 Semelhança com a voz-alvo: 0,62 / 0,65 antes → **0,92 (5 s) / 0,95 (30 s)**; teto 0,95. Medida otimista (compara com a mesma amostra usada na conversão).
- 📊 Sincronia: o vídeo ORIGINAL com a voz de IA dá LSE-C 6,98 (voz limpa sobe a nota; com a voz do dono dava 4,91). O vídeo gerado a 24 qps com a voz de IA dá **6,35**: 0,63 abaixo do controle, dentro da regra (até 1,0).
- Falta o ouvido do dono.

### 9.4 O que fica decidido para a rodada 5

1. **Geração:** 5090 + SageAttention a 24 qps é a configuração; a conta fecha em placa de até cerca de US$ 0,75/h. Próxima medida paga é no Vast.ai (conta do dono em 11/12), com SageAttention pré-compilado.
2. **Cenário vivo:** camadas aprovadas como arquitetura. Melhorias sem custo novo: interpolar só o fundo para a cadência final; laço mais longo; conferência de câmera parada; testar placa de vídeo real de banco livre (V1 do R17).
3. **Vídeo integrado (ainda não existe):** personagem a 24 qps no bar (`v_bar_24qps`, já gerado) + recorte + placa de fundo já gerada (`fundo_s42`) + voz de IA. Só o recorte precisa de placa (cerca de 2,5 min).
4. **Ampliação:** em aberto. Candidatos: ampliar só o rosto; gerar o personagem em 576 e ampliar por método simples; FlashVSR com kernel esparso compilado.
5. **Entrega:** gravar na cadência nativa (24 ou 25 qps) em vez de `fps=30` com quadros repetidos.

## 10. Rodada 5A (`prova20`, 2026-12-10, noite): primeiro vídeo integrado — não passou no critério, e o motivo foi achado de graça

**Pergunta (escrita antes, `dados/insumos/prova20/criterio.txt`):** juntando boca fiel (24 qps), cenário vivo e voz de IA num vídeo só, ele passa nos medidores e não tem cara de montagem? Nada novo foi gerado: personagem `v_bar_24qps` e placa de fundo `fundo_s42` da rodada 4; a placa de fundo foi interpolada de 16 para 24 qps na CPU local (ffmpeg `minterpolate`, 45 s, quadros limpos). A sessão paga fez só o recorte.

| Item do critério | 📊 Número | Resultado |
|---|---|---|
| SyncNet, atraso ≤ ±2 quadros | −2 | passou no limite (ver "cadência" abaixo) |
| SyncNet, LSE-C ≥ 5,98 | **5,36** | **não passou** |
| Identidade ≥ 0,80 | 0,832 | passou |
| Movimento do fundo ≥ 2,8 | **2,35** | **não passou** (medida por quadro: a 24 qps o mesmo fundo dá número menor que a 16; o critério estava mal escrito, a medida tem de ser por segundo) |
| 24 qps nativos sem quadro repetido | 120 quadros, 0 repetidos | passou |
| Nenhuma borda visível | cabelo, mão e mesa limpos | passou |

Sessão 📊: US$ 0,115 (teto 0,35). A RTX 4090 comunitária (US$ 0,34/h) ficou 7 min em "starting" e nunca respondeu (US$ 0,04 perdidos); a A40 SECURE fez tudo em 7,5 min. A trava de prazo do contêiner apaga a máquina exatamente no prazo: o arquivo do BiRefNet 2048 se perdeu no meio do download (o tempo dele ficou medido).

**Custo do recorte (📊 tempo para 121 quadros na A40; 🧮 a US$ 0,59/h):** SAM "homem" 46,5 s (R$ 0,52/min); SAM "mesa" 34,4 s (R$ 0,38); BiRefNet 1024 44,2 s (R$ 0,49); BiRefNet 2048 132,5 s (R$ 1,48); RVM 21,8 s (R$ 0,24). **Padrão: SAM + BiRefNet 1024 = R$ 1,39/min** (antes R$ 2,38 com 2048); a olho os três recortes ficam quase iguais. Próximo corte: SAM a cada N quadros.

### 10.1 Diagnóstico de graça (SyncNet local): quem derruba a boca no bar?

| Vídeo | 📊 LSE-C | Atraso |
|---|---|---|
| bar 24 qps, voz original (arquivo a 30 qps) | 5,43 | 0 |
| bar 24 qps, **voz de IA** (30 qps) | 5,64 | 0 |
| bar 24 qps bruto, voz original (arquivo a 24 qps) | 5,68 | −2 |
| **integrado**, voz original (24 qps) | 5,72 | −2 |
| integrado, voz de IA (24 qps) | 5,36 | −2 |
| integrado, voz de IA, cópia a 25 qps / a 30 qps | 5,06 / 5,22 | −2 / 0 |
| referência: escritório 24 qps | 6,18 a 6,44 | 0 |

- **Nem a voz de IA nem a montagem em camadas derrubam a boca.** Todas as variantes do bar ficam entre 5,1 e 5,7 (ruído da medida ±0,2 a 0,3 conforme cadência e tamanho do arquivo). O bar já nasce cerca de 0,8 abaixo do escritório.
- **O "atraso de −2 quadros" é do medidor:** o mesmo vídeo dá 0 em arquivo de 30 qps e −2 em 24 ou 25 qps. Regra: comparar sempre na mesma cadência de arquivo (30 qps, como o original).
- **Causa provável (medida de graça com o MediaPipe):** a imagem-base do bar tem a **boca fechada** (abertura 0,018; queixo 0,013) e o primeiro quadro do original tem a boca aberta (0,076; 0,121). A imagem do escritório, que dá boca boa, bate com o original (0,070; 0,156). A do bar foi feita por edição da do escritório com "mouth slightly open" no pedido — o editor fechou a boca e ninguém mediu.
- **Regra nova da receita (grátis):** antes de gastar vídeo, medir a abertura da boca da imagem-base contra o primeiro quadro do original; fora da faixa, refazer a imagem.

### 10.2 Preparação da rodada 5B (US$ 0,28 em duas imagens, 📊)

- `dados/insumos/prova21/base_medico_bar_so_boca.png`: edição só da boca sobre a imagem antiga do bar (mesma cena). Abertura 0,098; identidade 0,88 contra a antiga. É o teste limpo.
- `dados/insumos/prova21/base_medico_bar_boca.png`: pedido refeito a partir do escritório com instrução forte de boca. Abertura 0,077, mas o editor mudou a cena inteira (outro bar). Fica como segundo caso.
- Lição de precisão: para testar uma variável, editar só essa variável; o pedido "refaça a cena mantendo a boca" troca duas coisas ao mesmo tempo.

## 11. Rodada 5B (`prova21`, 2026-12-10, fim da noite) e o ruído do medidor

**Pergunta (escrita antes, `dados/insumos/prova21/criterio.txt`):** com a imagem-base de boca igual à do primeiro quadro do original, o vídeo do bar a 24 qps recupera a boca fiel e o integrado passa? Uma placa (A40 SECURE, 19,1 min, 📊 **US$ 0,19**; teto 0,50): geração A (mesma cena, só a boca editada), geração B (cena de bar diferente, boca certa) e o recorte de A; composição e medidas na CPU local. Mais US$ 0,28 das duas imagens (seção 10.2).

**Resultado pelo critério, medida única (como estava escrito):** A = 5,83 (meta 6,0: **não passou**); identidade 0,838 (passou); integrado de A com voz de IA = 5,18 (meta 5,98: **não passou**); bordas limpas (passou); B = 6,11 (informativo).

### 11.1 O medidor oscila: toda nota passa a ser média de cinco cópias

As medidas únicas se contradiziam (a composição "tirava 0,4" na 5B e "não tirava nada" na 5A). Medi o ruído de graça com `bancada/medir_sincronia_repetida.py`: cinco cópias equivalentes de cada vídeo (540, 480, 720 px, corte de 6% na borda, brilho levemente alterado), todas a 30 qps.

| Vídeo (voz original, salvo indicação) | 📊 LSE-C média ± desvio (n=5) | de — a |
|---|---|---|
| original do Dr. Renan | 6,45 ± 0,08 | 6,37 — 6,57 |
| escritório, 24 qps | 6,38 ± 0,16 | 6,10 — 6,48 |
| bar, imagem-base antiga (boca fechada) | 5,36 ± 0,12 | 5,26 — 5,56 |
| **bar A** (mesma cena, só a boca corrigida) | 5,47 ± 0,18 | 5,29 — 5,76 |
| **bar B** (outra cena de bar, boca certa) | **6,21 ± 0,12** | 6,05 — 6,38 |
| integrado 5A (imagem antiga) | 5,25 ± 0,10 | 5,10 — 5,33 |
| integrado 5B (imagem A) | 5,60 ± 0,13 | 5,46 — 5,76 |
| integrado 5B com voz de IA | 5,46 ± 0,05 | 5,41 — 5,54 |
| controle: original com voz de IA | 6,98 ± 0,06 | 6,91 — 7,06 |

- **Ruído de uma medida em trecho de 5 s: desvio de 0,05 a 0,18.** Diferença menor que cerca de 0,35 entre dois vídeos não é diferença. Vários "achados" de décimos das seções 7 a 10 estão dentro do ruído (por exemplo SageAttention, sobreposição, voz de IA no arquivo de 480).
- **Corrigir só a boca da imagem-base não muda o SyncNet** (5,47 contra 5,36: dentro do ruído). A hipótese da seção 10.1 **não se confirmou neste medidor**. No medidor caseiro (pontos do rosto) a correção aparece: amplitude dos lábios 0,66 → 1,03 e correlação 0,80 → 0,87; a boca passa a abrir tanto quanto a do original.
- **A cena B dá boca de nível escritório (6,21).** B difere de A na luz do rosto (luz uniforme, sol por trás, contra luz dourada lateral forte em A) e no enquadramento. Hipótese nova, a testar com uma variável só: **a luz do rosto na imagem-base** pesa na boca gerada — ou pesa no próprio medidor (o SyncNet lê o recorte da boca; sombra dura pode baixar a nota sem a boca estar pior). Os dois medidores discordam sobre A; só o olho do dono desempata.
- **A composição em camadas não derruba a boca** (5,25 contra 5,36 e 5,60 contra 5,47: dentro do ruído). **A voz de IA também não** em valor absoluto (5,46 contra 5,60); mas o controle com voz de IA sobe para 6,98 (voz limpa), então a regra "até 1,0 abaixo do controle" fica mais dura com voz trocada.

### 11.2 Regras de medida que ficam (grátis)

1. Nota de sincronia = **média de cinco cópias** a 30 qps; critério escrito como média, com o desvio ao lado. Diferença menor que 0,35 não justifica teste pago.
2. Imagem-base: medir antes do vídeo a abertura da boca contra o primeiro quadro do original (melhora a amplitude da boca) e preferir rosto com luz uniforme (a cena B deu +0,85).
3. Para testar uma causa, mudar uma coisa só. A rodada 5B fez isso (A) e por isso a hipótese pôde ser descartada por US$ 0,19 em vez de virar regra errada.
4. O medidor não substitui o olho: A melhora num medidor e não no outro.

### 11.3 Situação do vídeo integrado

Existe (versões 1 e 2 em `dados/insumos/prova20/` e `prova21/`): personagem a 24 qps, fundo vivo, voz de IA, 1080×1920, 24 qps nativos, sem borda. Pela regra do controle com voz de IA (6,98 − 1,0 = 5,98) ainda **não passa** com a cena A (5,46). Com a cena B a geração pura dá 6,21: um integrado sobre a cena B passaria, mas exige placa de fundo da cena B (imagem limpa US$ 0,14 + placa de vídeo ≈ US$ 0,06 + recorte ≈ US$ 0,05). Decisão: esperar o olho do dono nas versões 1 e 2 antes de gastar.
