# R10 — Catálogo do WaveSpeed para "modelar" vídeo, réguas e custo por minuto (2026-12-10)

Pesquisa feita em 2026-12-10, sem gerar nenhum vídeo nem imagem.

**Marcas usadas:** 📊 conferido (na página ou na API do WaveSpeed) · 🧮 calculado por mim · 💭 estimado ou opinião minha.

**De onde vêm os preços:**
- **Lista de modelos:** `GET https://api.wavespeed.ai/api/v3/models` (gratuito, só leitura). Devolveu 1.221 modelos, cada um com `base_price` e o formulário de entrada. 📊 2026-12-10.
- **Preço exato:** `POST https://api.wavespeed.ai/api/v3/model/price`. Ele calcula o preço de um pedido **sem executar nada**. Mandei um vídeo sintético de teste de 5 s e outro de 60 s (barras de cor geradas com o ffmpeg, sem conteúdo de terceiros) e uma imagem sintética. O envio de arquivo é gratuito. Nas tabelas, "5 s" é o valor que essa consulta devolveu, já **com o desconto do dia**. 📊 2026-12-10.
- **Regras de cobrança e limites:** páginas `https://wavespeed.ai/models/<caminho>` e documentação `https://wavespeed.ai/docs/...`. Os endereços aparecem em cada item. 📊 2026-12-10.
- **Câmbio:** US$ 1 = R$ 5,68, fechamento de 2026-12-07 (https://brasil61.com/n/dolar-fecha-em-queda-de-0-43-e-e-cotado-a-r-5-68-bras2617580.amp). Não achei a cotação de hoje. Pagando com cartão internacional entra também o IOF; com ele, o dólar fica em uns R$ 5,90. 💭
- **Meta:** R$ 2 por minuto. 🧮 Com esse câmbio, dá **US$ 0,35 por minuto = US$ 0,0059 por segundo**. O teto de R$ 3 por minuto dá US$ 0,0088 por segundo.

> ⚠️ **Alerta de saldo.** Às 10h21 o saldo era US$ 1,00. Às 10h40 estava em **US$ 0,52**. O histórico (`POST /api/v3/predictions`, só leitura) mostra dois pedidos que **não fui eu que fiz**: `wavespeed-ai/wan-2.2/animate` (criado às 13:21:38 UTC, concluído) e `wavespeed-ai/scail-2` (criado às 13:25:07 UTC, ainda processando). Eu só chamei listagem, preço, saldo e envio de arquivo. Depois, quem coordena confirmou que fez hoje uma prova de 5 s em 480p com esses dois modelos. Ela explica o gasto (US$ 0,48 no total, os dois pedidos juntos). Quando o SCAIL-2 terminar, o saldo pode cair mais. **Lição:** com mais de um processo usando a mesma conta, "saldo antes − saldo depois" não serve para medir o custo de uma chamada (ver seção 6).

---

## 1. Resumo em 8 linhas

1. O WaveSpeed tem hoje **quase todas as réguas que o dono citou**: Seedance 2.5, Kling V4.0, Wan 3.0, HappyWan, HappyHorse 1.0 e Runway Aleph 2. Tem também um **clone do Genjutsu** ("Openjutsu", troca de personagem e de objeto mantendo o áudio).
2. **Nenhum modelo cobrado por chamada chega à meta de R$ 2 por minuto.** O mais barato que troca o corpo inteiro custa uns R$ 10 por minuto (Pruna P-Video Replace a US$ 0,03/s). Os de qualidade de ponta custam de R$ 30 a R$ 135 por minuto. 🧮 A meta só fecha com placa alugada rodando modelo aberto. 💭
3. Os modelos feitos de propósito para **trocar pessoa** custam US$ 0,04 a 0,10/s: Openjutsu Character Swap, Pruna P-Video-2-Pro Replace, Wan 2.2 Animate e SCAIL-2.
4. Os editores por instrução de ponta custam US$ 0,09 a 0,40/s e quase todos param em 10 a 30 s por chamada: Wan 3.0 (1º lugar no ranking de edição), Seedance 2.5 (2º) e Kling V4.0.
5. Nomes do dono: **HappyWan existe** (`alibaba/happywan/...`, Alibaba). **H3 Recast não está no WaveSpeed** (está no fal). **Runway Act, JoyAI e Lucy Edit não estão no WaveSpeed.** O equivalente ao "Luma modify" é o `luma/ray-3.2/video-edit`. "Kling mais novo" = Kling V4.0, mas o V4.0 só tem edição por instrução; o controle de movimento parou no V3.0.
6. Rodada de réguas sugerida, 5 testes de 5 s: **≈ US$ 3,75 (R$ 21)** 🧮. Precisa de recarga, porque o saldo atual é US$ 0,52.
7. Candidato a produção por chamada, enquanto a placa não fica pronta: **Pruna P-Video-2-Pro Replace**. Vai até 120 s, a boca segue o áudio original, US$ 0,05/s em 480p e US$ 0,10/s em 768p. A qualidade ainda **não foi vista** 💭. A reserva é o Wan 2.2 Animate, que já está integrado.
8. Quadro-chave com identidade por menos de US$ 0,02: existe. Os candidatos são **FLUX.2 [klein] 9B Edit (US$ 0,016)**, Pruna P-Image Edit (US$ 0,01), MAI-Image-2.7 Flash (US$ 0,013) e Meta Muse Edit (US$ 0,011).

---

## 2. Catálogo: vídeo → vídeo (troca de personagem, controle de movimento, edição por instrução)

Legenda da entrada: **V** = vídeo de origem · **I** = imagem(ns) de referência (quantas) · **T** = texto.
Na coluna "US$/s", o valor vem da consulta de preço com o vídeo de 15 a 30 s, ou seja, é o preço por segundo **já somando entrada e saída** quando o modelo cobra as duas. 🧮 O custo por minuto supõe cortar o vídeo em pedaços dentro do limite de cada modelo.

### 2.1 Feitos para trocar a pessoa mantendo cena e movimento

| Modelo (caminho na API) | Entrada | Limites | US$/s (desconto do dia) | 5 s custa 📊 | R$/min 🧮 | Fonte |
|---|---|---|---|---|---|---|
| `wavespeed-ai/wan-2.2/animate` (mode=replace) | V + 1 I + T | 3 a 120 s; 480p/720p | 0,04 (480p) · 0,08 (720p) | 0,20 · 0,40 | 13,63 · 27,26 | API de preço; https://wavespeed.ai/models/wavespeed-ai/wan-2.2/animate |
| `wavespeed-ai/scail-2` (mode=replace) | V + 1 I + T | até 120 s; 480p/720p | 0,04 · 0,08 | 0,20 · 0,40 | 13,63 · 27,26 | API de preço; https://wavespeed.ai/models/wavespeed-ai/scail-2 |
| `wavespeed-ai/openjutsu/character-swap` | V + 1 a 4 I + papéis por texto | **só os 15 s iniciais**; mínimo cobrado de 3 s; pessoa visível no 1º quadro; mantém o áudio | 0,076 (480p) · 0,10 (768p) · 0,20 (1080p). **50% de desconto, sem data de fim** (preço cheio é o dobro) | 0,385 · 0,51 · 1,01 | 25,80 · 34,32 | API de preço; https://wavespeed.ai/models/wavespeed-ai/openjutsu/character-swap |
| `pruna-ai/p-video-2-pro/replace` | V + 1 ou 2 I + T | 1 a **120 s**; 480p, 768p nativo; 1080p a 4k são ampliados; a boca segue o áudio; mantém a trilha | 0,05 (480p) · 0,10 (768p) · 0,12 (1080p) | 0,25 · 0,50 · 0,60 | 17,04 · 34,08 | API de preço; https://wavespeed.ai/models/pruna-ai/p-video-2-pro/replace |
| `pruna-ai/p-video/replace` (geração anterior) | V + 1 a 3 I + T | 720p/1080p; não achei limite de duração (a consulta de 60 s cobrou os 60 s) | 0,03 (720p) · 0,06 (1080p) | 0,15 · 0,30 | **10,22** · 20,45 | API de preço |
| `pixverse/swap` (modo person/object/background) | V + 1 I | 360p a 720p | ~0,12 (720p) 💭 | 0,62 (720p) | ~41 💭 | API de preço |
| `wavespeed-ai/video-body-swap` | V + 1 I | — | 0,08 | 0,40 | 27,26 | API de preço |
| `wavespeed-ai/video-head-swap` | V + 1 I (rosto) + T | 480p/720p | 0,04 · 0,08 | 0,20 · 0,40 | 13,63 · 27,26 | API de preço |
| `wavespeed-ai/video-face-swap` | V + 1 I (rosto) | troca **só o rosto** | **0,01** | 0,05 | **3,41** | API de preço |

### 2.2 Controle de movimento (o personagem da imagem repete o movimento do vídeo)

| Modelo | Entrada | Limites | US$/s | 5 s custa 📊 | R$/min 🧮 | Fonte |
|---|---|---|---|---|---|---|
| `bytedance/seedance-2.5/motion-control` | V + até 30 I (1ª = personagem; depois roupa, objetos, lugar) + T | 4 a 30 s (abaixo de 4 s cobra 4); 480p/720p/1080p; segue câmera e fundo do vídeo | 0,198 (480p) · 0,396 (720p); 10% de desconto | 0,99 · 1,98 | 67,48 · 134,96 | API de preço; descrição na lista de modelos |
| `bytedance/seedance-2.5-flash/motion-control` | V + até 10 I + T | 4 a 30 s; 1080p é 720p ampliado | 0,135 · 0,27 | 0,675 · 1,35 | 46,01 · 92,02 | API de preço |
| `alibaba/happywan/motion-control` | V + até **50 I** + T | 2 a **45 s**; 480p a 1080p | 0,10 (480p) · 0,20 (720p) | 0,50 · 1,00 | 34,08 · 68,16 | API de preço |
| `alibaba/happywan-prime/motion-control` | igual | igual | 0,112 · 0,224 | 0,56 · 1,12 | 38,17 · 76,34 | API de preço |
| `kwaivgi/kling-v3.0-pro/motion-control` | V + 1 I + T | 3 a 30 s; opção de manter o som | 0,168 | 0,84 | 57,26 | API de preço |
| `kwaivgi/kling-v3.0-std/motion-control` | V + 1 I + T | 3 a 30 s | 0,126 | 0,63 | 42,94 | API de preço |
| `kwaivgi/kling-v2.6-std/motion-control` | V + 1 I + T | — | 0,07 | 0,35 | 23,86 | API de preço |
| `wavespeed-ai/wan-2.2/animate-2` | V + 1 I + T (aparência e fundo) | até 120 s | 0,04 · 0,08 | 0,20 · 0,40 | 13,63 | API de preço. **O fundo é gerado pelo texto: não troca dentro da cena** (confirma o R7) |
| `bytedance/dreamactor-v2` | V + 1 I | até 30 s; bom com não humanos | 0,05 | 0,25 | 17,04 | API de preço |
| `wavespeed-ai/minimax-h3/controlnet-union` | V + até 9 I + T; escolhe pose, profundidade ou bordas | só os 15 s iniciais | 0,05 (480p) · 0,10 (768p); 50% de desconto | 0,26 · 0,51 | 17,04 · 34,08 | API de preço |
| `pruna-ai/p-video/animate` | V + 1 I + T | 720p/1080p; parece limitar a ~20 s 💭 | 0,03 | 0,15 | 10,22 | API de preço |

### 2.3 Edição de vídeo por instrução (com ou sem imagem de referência)

| Modelo | Entrada | Limites | US$/s | 5 s custa 📊 | R$/min 🧮 | Fonte |
|---|---|---|---|---|---|---|
| `alibaba/wan-3.0/video-edit` (**1º no ranking de edição**) | V + até 10 I + até 5 áudios + T | só os 15 s iniciais; saída de 2 a 15 s; **cobra entrada + saída** | 0,09 (480p) · 0,18 (720p) · 0,36 (1080p); 10% de desconto | 0,45 · 0,90 · 1,80 | 30,67 · 61,34 | API de preço; https://wavespeed.ai/models/alibaba/wan-3.0/video-edit |
| `alibaba/wan-3.0-prime/video-edit` | igual | igual | 0,126 · 0,252 | 0,63 · 1,26 | 42,94 · 85,88 | API de preço |
| `bytedance/seedance-2.5/video-edit` (**2º**) | V + até 30 I + T | até 30 s (abaixo de 4 s cobra 4); 480p a 4k | 0,198 · 0,396 | 0,99 · 1,98 | 67,48 · 134,96 | API de preço |
| `bytedance/seedance-2.5/video-edit-turbo` | V + até 30 I + T | 720p/1080p | 0,216 (720p) | 1,08 | 73,61 | API de preço |
| `bytedance/seedance-2.5-flash/video-edit(-turbo)` | V + até 10 I + T | até 30 s | 0,135 (480p) · 0,153 (720p, turbo) | 0,675 · 0,765 | 46,01 · 52,14 | API de preço |
| `bytedance/seedance-2.0-mini/video-edit` | V + até 9 I + T | só os 15 s iniciais | 0,06 (480p) · 0,12 (720p) | 0,30 · 0,60 | 20,45 · 40,90 | API de preço |
| `bytedance/seedance-2.0-mini/video-edit-turbo` | igual | 720p/1080p | 0,076 (720p) | 0,38 | 25,90 | API de preço |
| `google/gemini-omni-1.2-flash/video-edit` (**3º**) | V + T (**sem imagem de referência**) | parece cortar em 10 s 💭 | 0,104 (720p) · 0,048 (360p) | 0,52 · 0,24 | 35,44 | API de preço |
| `wavespeed-ai/minimax-h3/video-edit` (**5º**, "pesos abertos") | V + até 9 I + T | só os 15 s iniciais | 0,05 (480p) · 0,10 (768p); 50% de desconto | 0,26 · 0,51 | 17,04 · 34,08 | API de preço |
| `alibaba/happywan/video-edit` | V + até 50 I + T | 2 a 45 s; cobra entrada + saída | 0,095 (480p) · 0,19 (720p) | 0,475 · 0,95 | 32,38 · 64,76 | API de preço |
| `alibaba/happyhorse-1.0/video-edit` (8º) | V + até 5 I + T | 720p/1080p. **A consulta de 60 s cobrou US$ 16,80**: cobra todos os segundos de entrada | 0,28 (720p) | 1,40 | 95,42 | API de preço |
| `kwaivgi/kling-v4.0/video-edit` | V + até 10 I + 3 áudios + T | 3 a 30 s; 720p a 4k | 0,169 (720p); 10% de desconto | 0,846 | 57,60 | API de preço |
| `kwaivgi/kling-v4.0-flash/video-edit` | V + até 10 I + T | 3 a 20 s; 720p | 0,126 | 0,63 | 42,94 | API de preço |
| `kwaivgi/kling-video-o3-pro/video-edit` (9º) / `o3-std` | V + até 4 I + T | 3 a 15 s | 0,168 / 0,126 | 0,84 / 0,63 | 57,26 / 42,94 | API de preço |
| `kwaivgi/kling-video-o1/video-edit-fast` | V + até 4 I + T | 3 a 10 s | ~0,11 a 0,18 (a consulta não fecha por segundo) | 0,54 | ~37 a 61 💭 | API de preço |
| `alibaba/wan-2.7/video-edit` | V + até 3 I + T | até 10 s; 720p/1080p | 0,20 | 1,00 | 68,16 | API de preço |
| `black-forest-labs/flux-3.1-video/video-edit` | V + até 7 I + T ("troque o homem pela mulher da imagem 1") | até 20 s; 720p a 4k | 0,13 (720p) | 0,65 | 44,30 | API de preço |
| `black-forest-labs/flux-3/video-edit` | V + T (sem imagem) | até 15 s | 0,03 | 0,15 | 10,22 | API de preço |
| `runwayml/aleph-2` (o Aleph antigo está em 12º) | V + até 5 quadros-chave + T | 2 a 30 s; menos de 16 MB | 0,37 | 1,85 | 126,10 | API de preço |
| `luma/ray-3.2/video-edit` | V + quadro inicial opcional + T | saída de 5 ou 10 s | 0,144 (540p) · 0,216 (720p) | 0,72 · 1,08 | 49,08 | API de preço |
| `x-ai/grok-imagine-video/edit-video` | V + T | 854×480 | 0,065 | 0,325 | 22,15 | API de preço |
| `wavespeed-ai/wan-2.2/video-edit` | V + T | até 120 s | 0,04 (480p) | 0,20 | 13,63 | API de preço |

**Ranking de qualidade em edição de vídeo** (Arena, página com data de 2026-11-10, conferida hoje em https://arena.ai/leaderboard/video/video-edit) 📊: 1º Wan 3.0 (1424) · 2º Seedance 2.5 720p (1419) · 3º Gemini Omni 1.2 Flash (1396) · 4º Gemini Omni Flash · 5º MiniMax H3 (1378) · 6º Seedance 2.0 · 7º SkyReels V4 · 8º HappyHorse 1.0 · 9º Kling O3 Pro · 10º Grok Imagine · 11º Kling O1 Pro · 12º Runway Gen-4 Aleph. O Kling V4.0, o HappyWan e o Openjutsu ainda **não aparecem** no ranking.

### 2.4 Boca e avatar (para corrigir a sincronia labial depois)

| Modelo | Entrada | US$/s | R$/min 🧮 |
|---|---|---|---|
| `wavespeed-ai/infinitetalk/video-to-video` | V + áudio | 0,03 (480p) · 0,06 (720p) | 10,22 |
| `wavespeed-ai/infinitetalk-fast/video-to-video` | V + áudio | 0,015 | 5,11 |
| `veed/lipsync` / `sync/lipsync-2` / `sync/lipsync-3` | V + áudio | 0,03 / 0,05 / 0,135 | 10,22 / 17,04 / 46,01 |
| `wavespeed-ai/ltx-2.3/lipsync` | **imagem** + áudio (5 a 20 s) | 0,02 (480p) | 6,82 |
| `bytedance/omni-human-2.0` / `avatar-omni-human-1.5` | **imagem** + áudio (não é vídeo → vídeo) | `base_price` 0,10 / 0,16 (não conferi o preço por segundo) | — |

Fonte: API de preço com um áudio de 5 s, 2026-12-10 📊.

---

## 3. Os nomes que o dono usou: o que são de fato

| Nome | O que existe no WaveSpeed (2026-12-10) |
|---|---|
| Higgsfield Genjutsu | Não está lá (é da Higgsfield). O WaveSpeed tem o **Openjutsu** (`openjutsu/character-swap` e `openjutsu/object-swap`), que se apresenta como "Genjutsu-style". A página **não diz qual modelo roda por trás** 📊 |
| Google Flow | Não está lá (o Flow é um aplicativo do Google). Há `google/veo3.1/reference-to-video` (base US$ 3,20, gera do zero) e `google/gemini-omni-1.2-flash/video-edit` (3º no ranking, mas **não aceita imagem de referência**, então não troca pela *nossa* personagem) |
| Seedance 2.5 | **Existe**: `video-edit`, `video-edit-turbo`, `motion-control`, `reference-to-video` e `talking-avatar`, nas versões normal e Flash. É a "referência de vídeo" que o dono queria |
| Kling mais novo | **Kling V4.0**: `video-edit`, `reference-to-video` e `video-extend` (normal e Flash). **Não há V4.0 com controle de movimento**: esse para no `v3.0-pro/std` e no `v2.6`. Linha "O": O3 e O1 `video-edit` |
| HappyWan / "HappyHorse" | Os dois existem. **HappyWan** (`alibaba/happywan` e `happywan-prime`): `video-edit` (até 50 imagens, 45 s), `motion-control`, `talking-avatar`. **HappyHorse 1.0** `video-edit` (até 5 imagens). O HappyHorse 1.1 só tem geração e extensão, sem edição |
| MiniMax H3 Recast | **Não está no WaveSpeed** (o "H3 Max Recast" é do fal, R7). O WaveSpeed tem `wavespeed-ai/minimax-h3/video-edit` e `controlnet-union`, chamados de "Open Weights" |
| Wan 2.5 / 2.6 | Só geração (texto/imagem/referência → vídeo) e extensão. **Nenhum edita vídeo** |
| Wan 2.7 | Tem `video-edit` (até 3 imagens, 10 s) |
| Wan 3.0 | Tem `video-edit` (até 10 imagens, 15 s). **Não existe "Wan 3.0 Animate"** |
| Runway Act (Act-Two) | **Não está no WaveSpeed.** Só `runwayml/aleph-2`, `gen4-turbo` e `upscale-v1` |
| Luma modify | Para vídeo é o `luma/ray-3.2/video-edit`. O `luma/photon-modify` é só imagem |
| OmniHuman | `bytedance/omni-human-2.0` e `avatar-omni-human-1.5`: imagem + áudio → avatar falando. Não refaz um vídeo existente |
| JoyAI-Video-Edit | **Não está no WaveSpeed** (continua só com os pesos abertos, como no R7) |
| Lucy Edit (Decart) | **Não está no WaveSpeed** |

---

## 4. Conta 🧮: custo por minuto contra a meta

Meta: R$ 2/min = US$ 0,0059/s. "× meta" mostra quantas vezes o modelo passa da meta.

| Faixa | Modelos | R$/min | × meta |
|---|---|---|---|
| Perto da meta | `video-face-swap` (só o rosto) | 3,41 | 1,7× |
| Barato, troca o corpo | Pruna P-Video Replace 720p · FLUX 3 Video Edit (sem referência) | 10,22 | 5× |
| Abertos, feitos para trocar | Wan 2.2 Animate / SCAIL-2 480p | 13,63 | 7× |
| | Pruna P-Video-2-Pro 480p · MiniMax H3 edit 480p | 17,04 | 8,5× |
| Réguas "médias" | Openjutsu 480p 25,80 · Seedance 2.0 Mini 480p 20,45 · Wan 3.0 480p 30,67 · HappyWan 480p 32–34 | 20–35 | 10–17× |
| Réguas de ponta | Kling V4.0 720p 57,60 · Wan 3.0 720p 61,34 · Seedance 2.5 480p 67,48 / 720p 134,96 · HappyHorse 95,42 · Aleph 2 126,10 | 57–135 | 29–68× |

**Conclusão** 💭: por chamada, o melhor possível hoje fica em **R$ 10 a 17 por minuto**, se o Pruna for bom. Isso dá 5 a 8 vezes a meta. A meta de R$ 2 a 3 por minuto só fecha rodando um modelo aberto numa placa alugada (Wan 2.2 Animate, SCAIL-2, JoyAI ou MiniMax H3 com pesos abertos). Por isso as réguas servem para **mostrar até onde a qualidade chega**, não para produzir.

---

## 5. Recomendações

### (a) Rodada de réguas: 5 testes de 5 s, mesmo vídeo e mesma personagem

Use um pedaço de **exatamente 5,0 s**, porque a cobrança arredonda para cima. O Seedance cobra no mínimo 4 s.

| # | Modelo | Resolução | Custo do teste 📊 | Por que entra |
|---|---|---|---|---|
| 1 | `wavespeed-ai/openjutsu/character-swap` | 768p (nativa) | **US$ 0,51** (480p: 0,385) | Clone do Genjutsu, a referência do dono; mantém o áudio |
| 2 | `pruna-ai/p-video-2-pro/replace` | 768p (nativa) | **US$ 0,50** (480p: 0,25) | Candidato a produção: 120 s por chamada, boca segue o áudio |
| 3 | `alibaba/wan-3.0/video-edit` | 720p | **US$ 0,90** (480p: 0,45) | 1º no ranking de edição; 10 referências |
| 4 | `bytedance/seedance-2.5/motion-control` | 480p | **US$ 0,99** (720p: 1,98) | 2º no ranking; até 30 referências (personagem + roupa + objetos + lugar) |
| 5 | `kwaivgi/kling-v4.0/video-edit` | 720p | **US$ 0,846** | O "Kling mais novo" |
| — | Wan 2.2 Animate replace 480p | — | já testado hoje por outra rodada (ver alerta) | Linha de base aberta |

**Total: ≈ US$ 3,75 (≈ R$ 21)** 🧮. Saldo atual: US$ 0,52.
- **Recomendo recarregar US$ 5** (nota 85). Qualquer recarga sobe a conta de Bronze (5 pedidos por minuto, 2 ao mesmo tempo) para Silver (500 por minuto, 300 ao mesmo tempo), segundo https://wavespeed.ai/docs/account-levels 📊.
- Sem recarga, cabem os testes 1 e 2 em 480p (US$ 0,635), mas isso **passa** do saldo de US$ 0,52. Com o saldo atual, só cabe um deles.
- Extra barato, se sobrar: HappyWan Motion Control 480p (US$ 0,50) ou Seedance 2.0 Mini Video Edit 480p (US$ 0,30).

### (b) Melhor candidato a produção por chamada (enquanto a placa não fica pronta)

**Pruna P-Video-2-Pro Replace a 768p (US$ 0,10/s = R$ 34/min) ou 480p (US$ 0,05/s = R$ 17/min).** 💭 Nota 70, que depende do teste 2.
- **Por quê:** é o único feito para trocar pessoa que junta até 120 s por chamada (menos emendas), boca guiada pelo áudio original, trilha mantida e preço baixo.
- **Plano B:** Wan 2.2 Animate replace a 480p (R$ 13,63/min, já integrado).
- **Se a qualidade do Openjutsu for muito superior:** usar o Openjutsu (R$ 26 a 34/min), lembrando que ele **para em 15 s por chamada** e que o desconto de 50% não tem data de fim (o preço cheio dobra).

### (c) Quadro-chave com identidade por menos de US$ 0,02 a imagem

Existe. Preços conferidos na API de preço, com 1 imagem de referência, em 2026-12-10 📊.

| Modelo | US$/imagem | Referências |
|---|---|---|
| `pruna-ai/p-image/edit` | 0,010 | 1 a 5 |
| `meta/muse-image/edit` | 0,011 | 1 a 10 |
| `microsoft/mai-image-2.7-flash/edit` | 0,0129 | 1 a 5 |
| **`wavespeed-ai/flux-2-klein-9b/edit`** | **0,016** | 1 a 3 |
| `wavespeed-ai/flux-3-klein-image-distilled/edit` | 0,016 | 1 a 3 |
| `wavespeed-ai/qwen-image/edit-2511` | 0,020 (no limite) | 1 a 3 |
| `wavespeed-ai/image-face-swap` | 0,010 | só troca o rosto |

**Recomendação** 💭 (nota 65): **FLUX.2 [klein] 9B Edit**, com Pruna P-Image Edit como segunda opção. Antes de fixar, vale um minitorneio de 3 imagens (≈ US$ 0,04).

Lembrete da régua do CLAUDE.md: a **ficha** da personagem é custo de uma vez por projeto. Ali vale pagar mais: Seedream 5.5 Edit sai a US$ 0,027, Nano Banana 2.1 Edit a US$ 0,038 e Nano Banana 3 Edit a US$ 0,050, este com até 14 referências. O barato fica para os quadros-chave que se repetem em todo vídeo.

---

## 6. Cuidados de integração × nosso `fabrica/providers/wavespeed.py`

| Cuidado | O que a documentação diz 📊 | Nosso código hoje | Falta |
|---|---|---|---|
| Não repetir o POST que cria o pedido | Não repetir o envio automaticamente. Se a conexão cair, o pedido **pode ter sido criado e cobrado**. Não há chave de idempotência; a recomendação é consultar o histórico (`POST /api/v3/predictions` com `created_after`) — https://wavespeed.ai/docs/errors-retries-timeouts | Não repete (bom) e avisa que pode ter cobrado | **Reconciliar:** depois da queda, procurar no histórico o pedido do mesmo modelo criado naquele minuto e retomar com o id dele |
| Conferir saldo antes | `GET /api/v3/balance` | Já confere (`_saldo`), contra a nossa tabela de preço | Usar `POST /api/v3/model/price` com a entrada real (o servidor calcula, já com desconto). Hoje a tabela fixa erra quando há promoção ou mudança de preço |
| Guardar o id para retomar | Com o id em mãos, continue consultando em vez de mandar de novo | O id fica só na memória | **Gravar o id na tentativa antes de começar a consultar**, e ter um caminho "retomar pedido X" depois de queda ou de reinício |
| Prazo máximo de espera | Prazo por requisição de 30 a 60 s. "Tempo esgotado do lado do cliente não quer dizer que o pedido falhou" | Prazo total de 30 min e de 120 s por requisição; quando o prazo estoura, dá erro | Quando o prazo estourar, **deixar o pedido como "pendente, retomar"** com o id salvo, em vez de marcar como falha |
| Registrar custo por chamada | O preço final é o que o servidor cobra | Registra só a estimativa pela tabela | Registrar o preço da `/model/price` e, se possível, conferir no histórico. **Não usar "saldo antes − saldo depois"**: hoje mesmo outro processo gastou da mesma conta ao mesmo tempo |
| Tratar 429 | Erro temporário: esperar cada vez mais e respeitar `Retry-After`. Repetir 429/5xx/queda **na consulta**. Bronze: 5 pedidos por minuto e 2 ao mesmo tempo | Qualquer erro de 400 para cima **na consulta** derruba a espera e o pedido vira falha. No envio, o 429 vira "não cobrado" (correto) | Na consulta, repetir 429/5xx/queda com espera crescente e respeitando `Retry-After`. Ter uma fila que respeite o limite de 2 pedidos ao mesmo tempo |
| Webhooks | Parâmetro `?standard_webhook=<https>`; 3 tentativas; resposta 2xx em até 10 s; assinatura no padrão Standard Webhooks — https://wavespeed.ai/docs/how-to-use-webhooks | Não usa | Opcional: pede um endereço HTTPS público, que a máquina local não tem. Continuar consultando é o certo por enquanto 💭 |
| Validade dos endereços | Endereço de envio: ~10 min (vem com `expires_at`; hoje deu 10 min). Arquivo enviado: guardado por 7 dias. Resultado: "até 7 dias" — https://wavespeed.ai/docs/upload-files-api e https://wavespeed.ai/docs/data-retention-policy | Baixa o resultado na hora (bom) e reenvia os arquivos a cada pedido | Guardar o endereço já enviado (com a data) e **reaproveitar a mesma imagem de referência em todos os pedaços por até ~6 dias**. Se o download falhar, buscar de novo pelo id dentro de 7 dias |

**Em 5 linhas, o que falta no provedor:**
1. Gravar o id do pedido assim que ele for aceito e saber retomar a consulta, inclusive depois de prazo estourado ou reinício.
2. Reconciliar pelo histórico quando o POST cair, sem nunca repetir o POST às cegas.
3. Repetir 429/5xx/queda **durante a consulta**, com espera crescente e `Retry-After`, e respeitar o limite da conta Bronze (2 pedidos ao mesmo tempo, 5 por minuto).
4. Preço pela `/model/price` em vez da tabela fixa (promoções mudam o valor), registrado na tentativa.
5. Reaproveitar os arquivos já enviados (válidos por 7 dias). Webhook fica para quando houver servidor público.

---

## 7. Parâmetros exatos do Wan 2.2 Animate e do SCAIL-2 (pergunta extra)

**Fontes:**
- O esquema de entrada (`api_schema.request_schema`) que a listagem `GET https://api.wavespeed.ai/api/v3/models` devolveu em 2026-12-10 📊.
- As páginas https://wavespeed.ai/models/wavespeed-ai/wan-2.2/animate e https://wavespeed.ai/models/wavespeed-ai/scail-2 📊.

| Parâmetro | `wavespeed-ai/wan-2.2/animate` | `wavespeed-ai/scail-2` |
|---|---|---|
| `mode` | **`"animate"` ou `"replace"`** (só esses dois); padrão no esquema: `"animate"` | **`"animate"` ou `"replace"`**; padrão: `"animate"` |
| `image` | endereço da imagem do personagem (PNG/JPG; evitar WEBP) | idem; o esquema avisa que a imagem é redimensionada para ~0,5 MP em 480p ou ~1 MP em 720p |
| `video` | endereço do vídeo que guia o movimento | idem |
| `prompt` | texto opcional | texto opcional (padrão vazio) |
| `resolution` | `"480p"` ou `"720p"`; padrão `"480p"` | `"480p"` ou `"720p"`; padrão `"480p"` |
| `seed` | inteiro; `-1` = aleatória | inteiro; padrão `-1` |
| Outros | **não existe** `negative_prompt`, `move`, `animation`, máscara nem escolha de pessoa | idem |

**Significado dos modos, nas palavras das páginas:**
- **Wan, `replace`:** "replaces the main performer in the video with the person or object from the image, keeping the original motion, scene, and camera". O fundo do vídeo é mantido.
- **Wan, `animate`:** "The person or object in the input image is animated to follow the motion in the driving video". No esquema: "animate the character in input image with movements from the input video".
- **SCAIL-2, `replace`:** "replace the driving video's subject with the reference character while preserving the original scene".
- **SCAIL-2, `animate`:** "animate the reference character using the driving video's motion".

**Sobre o modo em que a cena inteira vem da imagem:** no WaveSpeed ele se chama **`"animate"`**. É o equivalente ao modo animation/move do Wan-Animate original. **Não existem os valores `"move"` nem `"animation"`.** Nenhuma das duas páginas diz com todas as letras que o fundo vem da imagem no modo `animate`. Pelo artigo do Wan-Animate, nesse modo a imagem inteira (personagem, roupa e cenário) é animada e só o movimento vem do vídeo. 💭 Isso é coerente com o nome do modo, mas o WaveSpeed não confirma. Vale um teste de 5 s em 480p (US$ 0,20) para ver.

Atenção a um parente: o `wavespeed-ai/wan-2.2/animate-2` **não tem `mode`**. Nele, o fundo vem do **texto** (`prompt` = aparência + fundo; `motion_prompt` = movimento), não da imagem. Então ele também não serve para "cena inteira da imagem".

**Sobre a prova de hoje** (Wan manteve fundo e expressões; SCAIL-2 refez o fundo, trocou os textos e errou as expressões): a página do SCAIL-2 promete "preserving the original scene" no `replace`, mas não diz nada sobre refazer o fundo ou sobre expressões. Uma explicação provável 💭: o SCAIL-2 recorta a pessoa com máscaras do SAM3 e gera a área toda de novo em ~0,5 MP. Com isso, textos pequenos do cenário saem refeitos. Fico com o **Wan 2.2 Animate `replace` como campeão aberto por chamada**, e o SCAIL-2 só como comparação.

O nosso provedor manda `mode: "replace"` de forma explícita. Isso está certo, porque o padrão do serviço é `"animate"`: um pedido sem `mode` faria outra coisa.

---

Observação para quando entrarem modelos novos: cada um usa nomes de campo diferentes (`images`, `reference_images`, `roles`, `keep_original_sound`, `generate_audio=false` para manter o áudio). O provedor atual só sabe montar o pedido do par `video` + `image` + `mode`.
