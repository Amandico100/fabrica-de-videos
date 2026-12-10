# R13 — Rodada de réguas no vídeo do dono: o salto de qualidade medido (2026-12-10)

**Marcas:** 📊 medido nesta rodada (com o comando ou o arquivo ao lado) · 🧮 calculado · 💭 opinião.

**Por que esta rodada existiu.** O dono assistiu ao teste da praia (prova 13, Wan 2.2 Animate) e deu **nota 4 de 10**: rosto de outra pessoa, boca parada ("só o som, sem sincronia labial"), cara de IA. Pediu um salto de qualidade "em qualquer tipo de vídeo" e perguntou se existe modelo melhor.

**Resposta curta.** Existe, e cabe no saldo que já temos. O problema de ontem não era um ajuste: eram **três escolhas erradas de processo**. Corrigidas as três, o mesmo trecho de 5 s saiu com o rosto dele, com a boca se mexendo e com aparência de filmagem. Tudo abaixo está em `dados/insumos/prova14/`.

## 1. O diagnóstico do vídeo de ontem 📊

| Defeito que o dono viu | O que medimos | Causa |
|---|---|---|
| "Não tem sincronia labial" | Boca abre **33%** do que abre no original e chega **0,3 s atrasada**; nota de ritmo 0,55 (`bancada/medir_boca.py`, calibração B) | O Wan 2.2 Animate lê a boca do vídeo original. No original o rosto tem ~120 px de largura, contra a luz da janela: **a boca é um borrão** (ver `boca_v4_kling_medio/folha_bocas.jpg`, linha de cima) |
| "Não sou eu" | Semelhança com as fotos reais dele: **0,21 a 0,27** (mínimo "mesma pessoa" 0,36) | A imagem-base foi feita a partir do rosto borrado do vídeo. Não havia foto nítida |
| "Cara de IA" | — | Imagem-base com tudo em foco e luz chapada (cartão-postal); modelo de vídeo de 2025 em 480p/720p |

Medida nova e importante 📊: **o próprio vídeo gravado, comparado com as fotos nítidas do dono, dá só 0,28 a 0,34** (`bancada/medir_identidade.py`, `clip5_1080.mp4` contra `avatar_*.jpg`). Ou seja: o rosto do vídeo de entrada **não serve como fonte de identidade**. A identidade tem de vir de fotos.

## 2. As três correções

1. **Identidade vem de fotos nítidas, não do vídeo.** As 22 fotos da pasta `VIDEOS EXEMPLOS/AVATAR AMANDUS/` (2 anos atrás, ele mais cheio) servem. Imagem-base nova feita com o **Nano Banana Pro Edit** (endpoint público do RunPod, US$ 0,14): primeiro a cena completa, depois "troque o rosto pelo das fotos, ~10% mais magro".
2. **Modelo de vídeo melhor para copiar a atuação.** **Kling v2.6 Motion Control** (endpoint público do RunPod): a imagem-base repete o movimento do vídeo, quadro a quadro, e mantém o som original.
3. **Enquadramento.** Além do plano aberto, um **plano fechado** (da cabeça ao joelho), recortado do mesmo vídeo: o rosto fica 2× maior e a boca passa a aparecer. Os dois planos, cortados um para o outro sobre a mesma fala, viram "duas câmeras".

## 3. O que cada modelo entregou (mesmo trecho de 5 s, 13,40 s a 18,40 s do `VIDEO GRAVADO.mp4`)

| # | Modelo | Resolução | Custo cobrado 📊 | Semelhança com as fotos reais 📊 | Som 📊 | Gestos | Observação |
|---|---|---|---|---|---|---|---|
| 0 | Ontem: Wan 2.2 Animate (WaveSpeed) | 720p | US$ 0,32 | 0,21–0,27 ✗ | voz original | copia | boca parada |
| 1 | **Pruna Video Edit** (edita o próprio vídeo) | **480×848** | **US$ 0,2268** | **0,46–0,53** ✔ | voz original, idêntica (correlação 1,00) | copia à risca | resolução baixa; trocou o Dell por outro notebook; pôs água na areia |
| 2 | **Kling v2.6 Motion Control**, plano aberto | 720×1280 | **US$ 0,35** | 0,30–0,40 (limite) | voz original (0,97) | copia à risca | cena estável, identidade igual à imagem-base (0,67) |
| 3 | Seedance 2.5 com vídeo + imagem + áudio de referência | 720×1280 | **US$ 2,42** | 0,34–0,45 | **voz refeita pela IA** (0,47): não é a gravação dele | **inventa gestos** nos 2 s iniciais | o mais "vivo", mas não obedece à atuação; 7× mais caro |
| 4 | **Kling v2.6 Motion Control**, plano fechado | 720×1280 | **US$ 0,35** | (mesma imagem-base) | voz original | copia à risca | o melhor resultado da rodada |

Comandos: `python bancada/medir_identidade.py --ampliar 2 --ref avatar_1.jpg ... --alvo v1_pruna_edit.mp4 v2_kling_mc.mp4 v3_seedance25.mp4`; custos lidos em `chamadas.jsonl` (campo `output.cost` do RunPod); saldo do RunPod antes US$ 13,3524, depois US$ 9,5856, diferença **US$ 3,7668** = soma exata dos custos devolvidos 📊.

Imagens-base (Nano Banana Pro, US$ 0,14 cada) 📊: A (rosto puxado do vídeo borrado) 0,09–0,20 contra as fotos, envelhecida; B (pedido longo) quase igual à A, mesa cortada do lado errado — **tentativa perdida**; **C (troca direta do rosto pelas fotos) 0,32–0,42**, a escolhida. Folha: `imagens_base_comparacao.jpg`.

## 4. Sincronia labial: o que dá para afirmar e o que não dá

- 📊 Ontem a boca abria 33% do original. No Kling abre 84% a 112% (plano aberto) e mais que o original no plano fechado: **a boca voltou a se mexer**, com os picos nos mesmos instantes da fala na maior parte do trecho (`boca_v4_kling_medio/curvas.png`).
- 📊 Pelo critério rigoroso do medidor (ritmo ≥ 0,70), **nenhum vídeo passou**: Kling aberto 0,55; Kling fechado 0,63; Seedance 0,13 (esperado: ele refez a fala); Pruna 0,42 com rosto de 59 px (medida pouco confiável).
- 💭 O limite é o vídeo de entrada: a boca original é um borrão, então nem o modelo consegue copiá-la direito nem o medidor tem um original confiável para comparar. Tentei medir a boca contra o **som** da voz: não serve (o próprio original dá correlação ~0) 📊.
- **Conclusão honesta:** a sincronia melhorou muito e no plano fechado convence a olho, mas **não está certificada**. O conserto definitivo tem duas partes: (a) gravar com o rosto maior e de frente para a luz (regra de gravação); (b) um **passe de boca guiado pelo áudio** (LatentSync, InfiniteTalk V2V ou sync lipsync) sobre o vídeo gerado — é o próximo teste.

> **⚠️ Revisão de 2026-12-10, noite (correção do dono).** As decisões abaixo foram tomadas com "qualidade primeiro" e aceitavam R$ 24 por minuto no Kling. O dono reprovou: o produto precisa custar **R$ 2,50 a 3 por minuto, com código aberto**. Fica valendo: **Kling, Seedance e Pruna são réguas de comparação, não campeões de produção.** O que continua de pé desta rodada é a *receita* (identidade por fotos nítidas, imagem-base, plano mais fechado, dois planos, voz original, medidores de boca e de identidade) e a regra de gravação. O passo de vídeo passa a ser disputado por modelos de pesos abertos em placa alugada (prova 15 e R14).

## 5. Decisões que saem desta rodada

| Decisão | Nota | Alternativa descartada |
|---|---|---|
| **Campeão provisório de "transformar o próprio vídeo": imagem-base com identidade por fotos (Nano Banana Pro) + Kling Motion Control**, em dois planos | 88 | Wan 2.2 Animate (4/10 do dono); Seedance 2.5 com referências (refaz a voz, inventa gestos, 7× o preço) |
| Pruna Video Edit vira **candidato barato** (melhor identidade medida, voz exata, US$ 0,045/s), a testar com ampliação para 1080p e pedido mais firme sobre objetos | 75 | descartar por ser 480p |
| Seedance 2.5 fica para **criar do zero** (roteiro → vídeo com fala nativa), não para copiar a atuação de um vídeo | 80 | usá-lo como motor de transformação |
| **Trava nova:** nenhum vídeo com fala vai ao dono sem passar pelo medidor de boca e pelo medidor de identidade contra fotos | 95 | confiar no olho |
| **Regra de gravação** do vídeo de entrada: rosto de frente para a luz, ocupando pelo menos ~15% da altura do quadro (ver R11) | 90 | aceitar qualquer vídeo |
| Custo: Kling a US$ 0,07/s = **R$ 24/min** (12× a meta de R$ 2). Aceito agora pela regra "qualidade primeiro"; o caminho barato (placa alugada) passa a ser comparado contra esta régua | 85 | voltar ao modelo barato que o dono reprovou |

## 6. Gasto da rodada 📊

| Item | US$ |
|---|---|
| 3 imagens-base (Nano Banana Pro) | 0,42 |
| Pruna Video Edit, 5 s | 0,2268 |
| Kling Motion Control, 5 s × 2 | 0,70 |
| Seedance 2.5, 5 s 720p com referências | 2,42 |
| **Total** | **3,7668** |

Avisei no chat teto de US$ 3,00 (1ª rodada) e US$ 1,00 (2ª). A 1ª rodada fechou em **US$ 3,42**: passou US$ 0,42 porque o Seedance cobrou US$ 2,42 e a tabela oficial dizia US$ 1,80 (não mostra o acréscimo pelo vídeo de referência). **Lição:** com referência de vídeo, o Seedance 2.5 em 720p custa ~US$ 0,48/s; a previsão pela tabela não é teto — o script precisa de uma margem ou de consulta de preço antes.

## 7. O que falta para dizer "nível Higgsfield"

1. Passe de boca guiado pelo áudio (ver §4).
2. Foto **atual** do rosto do dono (as fotos têm 2 anos): só ele pode dizer qual das imagens-base "é ele".
3. Trecho longo: emendar pedaços de 5 a 10 s com a mesma imagem-base (o Kling aceita até 30 s com `character_orientation=video`).
4. Som: tirar o eco da sala (isolador de voz) e som ambiente de praia de verdade.
5. Detalhes da imagem-base: mesinha inteira no quadro; no plano fechado a barra da calça ficou no joelho.
6. Kling mais novo (v3.0 Pro Motion Control existe no WaveSpeed a US$ 0,168/s; no RunPod só o v2.6 Std).
