# Parecer · SPEC-017 (kit do projeto) · 2º julgamento (juiz novo, só o conserto)

**Juiz:** novo e independente, só leitura (não escrevi a SPEC, não vi quem escreveu, não participei da 1ª rodada). **Data:** 2026-12-10.
**Arquivo julgado:** `docs/specs/SPEC-017-kit-do-projeto-produto-chamada-e-cenarios.md` (2ª versão, 515 linhas).
**Regra:** `docs/PROTOCOLO.md` §1 e §3 — presume reprovado até ver prova; bloqueador = consertar muda o vídeo entregue, o custo, os dados ou a segurança.
**Base:** `pareceres/2026-12-10-spec-017-primeiro-julgamento.md` (7 exigências) e `pareceres/2026-12-10-spec-017-time-vermelho.md` (C1, A1–A6, M1–M12, B1–B7).

## VEREDITO

**REPROVADA nesta rodada — nota 85/100, com 3 bloqueadores.** O conserto foi sério: as 7 exigências do 1º juiz e C1, A1–A6 estão no **texto** (não só na tabela de resposta), quase todas com critério numerado e testável sem rede, e as quatro decisões do coordenador estão bem escritas. O que trava são três furos, dois deles **criados pelo próprio conserto**:

1. **As regras de menção pegam o próprio kit.** A conferência final (K19) e a validação do roteiro (K14) aplicam as regras de "chamada", "@", "cupom" e "endereço" ao texto novo, e o texto novo **tem** a CTA do kit, o @ do projeto e a cartela com endereço/cupom. Do jeito que está escrito, todo vídeo com kit reprova, e a `criar` com kit nunca passa.
2. **Rodízio sorteado no fim, usado no começo.** O cenário e a CTA dependem da sequência, mas a sequência só é gravada na última escrita, e o K8 manda repetir com outro número em caso de conflito — o vídeo fica com o cenário de um número e o registro/retrato com outro.
3. **O caminho de vídeo de terceiros com a trava fechada não existe como está escrito.** O §1 promete as partes locais (menções, cobrir legenda, cartela, conferência) e a mensagem do K16b manda o dono "criar só com as partes locais"; mas na `modelar` a troca da pessoa é sempre por serviço de fora e nenhuma receita/critério diz onde essas partes locais rodam.

Todos os três têm conserto curto (uma regra e um ou dois critérios cada).

## BLOQUEADORES

### BL1 — As regras de menção não excluem o próprio kit: a conferência final reprova todo vídeo com kit e a `criar` com kit não consegue passar (furo novo; M5 do time vermelho só meio fechado)

- **Prova (SPEC):**
  - Regras de alta confiança (§4.3(c), linhas 224–229): `chamada` = "comenta/comente X", "clica no link", "me segue"; `arroba` = `@`+2–30; `endereco` = domínio `.com…`, "link na bio"; `cupom` = 4–15 após "cupom/código/use".
  - K19 (linha 146): a conferência final "transcreve de novo o vídeo entregue … e lê 1 quadro/s, **aplicando regras escritas e faladas**, termos confirmados e proibidos".
  - A cartela mostra "chamada escrita, endereço/cupom/@" (§4.3(b), linha 215) e a CTA falada do kit vai na fala (K13, K15). Exemplo do próprio texto: CTA "Comenta PABLO que eu te mando o ebook" (time vermelho M5) cai na regra `chamada`; `perfil.arroba` "@pablo" (JSON linha 270) cai em `arroba`; cupom `PABLO10` falado como "cupom pablo dez" cai em `cupom` depois da normalização (K12b).
  - K14 (linha 127): no roteiro da `criar`, "sobra" de regra de alta confiança → nova tentativa e depois erro; **e** "sem a CTA falada do kit na última cena → recusado". A CTA obrigatória é, ela mesma, uma "sobra" pela regra `chamada`.
  - O único lugar que trata colisão com o kit é K13c, **na confirmação** (o dono não pode confirmar um termo que está no kit). Nada diz que as regras automáticas ignoram as ocorrências do kit na conferência final e no roteiro. A linha 239 ("Legenda nova: sem menção **por construção**") supõe o contrário do que as regras fazem.
  - K19 só lista casos que **reprovam**; não há caso "vídeo limpo com CTA, @ e cartela do kit → aprova".
- **Efeito:** muda o vídeo entregue e o custo — na `criar`, gasto de texto em tentativas que nunca passam e nenhum vídeo; na `modelar`, toda conferência reprovada, "aprovar mesmo assim com motivo" virando rotina (o que destrói o valor da trava) e a Q1 ("segue sozinha") impossível de ligar.

### BL2 — O rodízio é gravado na última escrita, mas o cenário e a CTA já foram escolhidos antes por ele; o repetir do K8 descasa vídeo, retrato e registro (furo novo, da junção A6 + P5)

- **Prova (SPEC):**
  - §4.2 (linhas 187–190): `kit.resolver (… CTA, cenário)` → `padroes.aplicar_imagens (… cenário por tomada …)` → `engine.create_job` → `padroes.gravar (fotografia + "kit")` → `rodizio.proximo (begin_nested, ÚLTIMA escrita)`.
  - O índice do cenário e da CTA vem da sequência (K6, K7: `seq mod n_cenarios`), e o retrato grava `sequencia` e `indice` (JSON linhas 271–272).
  - K8 (linha 109): duas criações "que leram o mesmo máximo" → o insert é "repetido só ali, até 3 vezes; as duas recebem sequências diferentes". O segundo trabalho já montou o plano e as imagens com o cenário da sequência N e é registrado com N+1.
  - Nenhum critério exige que o retrato e o plano sejam refeitos quando a sequência muda, nem que `padroes.kit.cenario.sequencia == rodizio_registro.sequencia` depois do conflito.
- **Efeito:** muda os dados (retrato e registro mentem sobre o cenário/CTA usados, e o K9 trata o retrato como fonte única) e o vídeo (dois vídeos seguidos com o mesmo cenário, quebrando o `0,1,2,0…` do K7).

### BL3 — Vídeo de terceiros com a trava fechada: o caminho "só partes locais" do §1 e do K16b não existe em receita nem em critério (Ex.2 do 1º juiz só meio fechado)

- **Prova:**
  - §1 (linha 16): com fonte `referencia`, "hoje só as partes que rodam nesta máquina funcionam — achar as menções, cobrir a legenda antiga, a cartela final e a conferência".
  - K16b (linha 136): a recusa sugere "criar só com as partes locais (fala original, sem trocar a imagem — use `fala_modo=original` e sem quadro-chave pago)".
  - Código: a `modelar` sempre tem `tNNN/transformar` com `Cap.REPLACE_CHARACTER` (`fabrica/recipes.py:341`, `:445`), e todo provedor real dessa capacidade manda o vídeo para fora: `hf-wan22-animate` e `hf-joyai-video-edit` (`catalogo/modelos.yaml:71-90`) são de `fabrica/providers/hf_spaces.py`, `externo = True` (`hf_spaces.py:126, 209, 327`); o único local é `simulado-troca` (`modelos.yaml:35-41`, "Não usa IA. Marca o vídeo com a faixa SIMULADO"). Pelo K16, seguir a sugestão do K16b dá **outra recusa** (ou um vídeo SIMULADO).
  - Nenhum critério diz em qual receita (por ex. `legendar`) o kit acrescenta, para fonte `referencia`, `mencoes/*`, a cobertura da legenda antiga, `final/cartela` e `final/conferir-mencoes`; o K11 só cita `legendar` no caso "sem kit".
- **Efeito:** muda o vídeo entregue do caso que o dono mais usa hoje (vídeo minerado): ou não sai nada, ou o construtor inventa o caminho. A decisão do coordenador (trava fechada até a Q4) **não** está em discussão; o que falta é escrever o caminho que ela deixa aberto e a mensagem certa.

## PENDÊNCIAS (não travam; corrigir junto)

- **P1 — Saída da parada `mencao_no_video` não definida (K17b).** O mecanismo da SPEC-016 nasceu para teto: `_parar` recebe `gastos.TetoAtingido` (`fabrica/engine.py:777-791`) e `condicao_continua` diz "tipo desconhecido continua parado" (`engine.py:1036-1060`). A SPEC não diz como o dono sai dessa parada (refazer a tomada? trocar o modelo? cancelar?). Sem isso, o trabalho fica parado para sempre.
- **P2 — K6: o exemplo contradiz a fórmula.** Com `CTA = (seq // n_cenarios) mod n_cta` e cenário `seq mod n_cenarios` (como no K7), 4 trabalhos dão (A,1) (A,2) (B,1) (B,2), não (A,1) (B,1) (A,2) (B,2) como está escrito. Conta: seq 0→(0//2=0,A; 0 mod 2=1º) · 1→(A, 2º) · 2→(B, 1º) · 3→(B, 2º). O teste não consegue cumprir os dois.
- **P3 — K1b só pega print de quadro inteiro.** dHash do quadro inteiro contra a imagem enviada não acha a capa **recortada** de um quadro (o caso real do M10). Além disso, o dHash só existe para fontes cuja leitura de texto já rodou (§4.3(a), linha 209). Escrever o limite com honestidade (a defesa principal é a declaração) ou comparar com recortes; calcular o dHash na importação de toda fonte `referencia`.
- **P4 — K12b: corpus falado é digitado.** O time vermelho pediu frases ditas e transcritas pelo whisper (A2); a SPEC aceita frases digitadas "como o whisper escreve". Acrescentar uma medição (tipo K27) com ≥ 10 frases sintetizadas pela voz local e transcritas pelo whisper local.
- **P5 — K15b: ordem no lote.** Se a versão 2 chegar em `voz/falar` antes da 1ª, ela espera, paga ou falha? Dizer (proposta: espera a 1ª; nunca paga em dobro).
- **P6 — K16b com a mensagem já certa (ver BL3)**: incluir o comando exato da receita local.
- **P7 — Regra única de lado para cenário (K10):** o `lado` da ficha é a direção do **rosto** (`fabrica/ficha.py:259`, `:565`), não o lado da **câmera**; usar a mesma função para escolher a vista do cenário é suposição 💭. Está marcada para conferir no olho na PP2 — manter, mas escrever que, se a PP2 reprovar, o cenário volta a usar só a vista `frente`.
- **P8 — Rota `POST /terceiros` aceita `servicos` antes da Q4,** enquanto o `CLAUDE.md` proíbe vídeo de terceiros em serviço externo. Escrever que só o dono usa essa rota e que, enquanto o `CLAUDE.md` não for atualizado, agente nenhum a chama fora de banco temporário de teste.
- **P9 — Detalhe de texto:** §4.2 (linhas 193 e 195) põe `final/voz` duas vezes na cadeia; deixar uma.

## Conferência ponto a ponto do conserto

### As 7 exigências do 1º juiz

| Ex. | No texto? | Critério numerado e sem rede? | Fecha o furo? |
|---|---|---|---|
| 1 (B1) Resultado e Q4 | Sim: §1 (linhas 15–16) separa `proprio/licenciado/sintetico` de `referencia` citando `SPEC-010:19`; Q4 com A/B/C, recomendação e nota (linha 450) | K16c (níveis) | **Sim**, quanto a dizer e perguntar. O caminho local prometido é BL3. |
| 2 (B1) recusa com kit padrão | Sim: K16b | Sim | **Parcial** — a sugestão aponta um caminho que é recusado de novo (BL3). |
| 3 (B2) clipe conferido | Sim: §4.3(c) linha 243 (`preserva_fundo`, cita R5:274), K17b | Sim, com contador de chamadas pagas | **Sim**; falta a saída da parada (P1). |
| 4 (B3) `fala.modo` | Sim: §4.3(c) linha 219; "projeto com kit" definido em K11; K11b | Sim | **Sim.** Mais restrito que o pedido (nasce `original` mesmo com kit) — é a decisão do coordenador, bem escrita. |
| 5 (B4) mockup | Sim: D3 com as 3 opções e notas; §4.3(a) linha 207; §4.7 com `mockups_lado_a_lado.jpg` e "sem elas … não avaliadas" | K3, K21, PP0 | **Sim.** |
| 6 (P1) limite de imagens | Sim: K10b, D17 | Sim | **Sim.** |
| 7 (P2–P8) | P2: K10/D16 · P3: §3 linha 80 (pior caso, 1 refação) · P4: tabela R$/min · P5: K8 · P6: §4.5 (C esqueleto, A tabela) · P7: K14 · P8: §4.6 passo 8 + portão 3 | Sim | **Sim**, exceto que P5 junto com A6 criou BL2. |

### C1 e A1–A6 do time vermelho

| Achado | No texto? | Critério | Fecha? |
|---|---|---|---|
| C1 entregue com voz original | `DELIVERY_ORDER` refeito, conferência último elo que repassa o vídeo e retranscreve; `manter_som_original` recusado (§4.3(c) linha 245; D12) | K15, K19 (todas as combinações, `delivered_key == "final/conferir-mencoes"`) | **Sim** — mas a regra aplicada ao entregue gerou BL1. |
| A1 "fica para você" nunca chega | Modo `sempre`: para com lista vazia, transcrição inteira; conferência sempre portão humano (§4.3(c) linha 232; D7) | K19b | **Sim.** |
| A2 formas faladas | Normalização antes das regras (linha 220) | K12b, K13 | **Sim**, com P4. |
| A3 motivo em uma rota só | Motivo no motor (D13) | K19c lista `approve_task`, `approve_best`, `approve_all`, as rotas e os dois comandos da CLI; guarda em §4.6 passo 5 | **Sim.** Conferido: hoje `approve_best` não tem motivo (`engine.py:1236`) e `_left_out_reason` deixa de fora `gate_tipo` texto (`engine.py:1314-1325`), o mecanismo que o K19c usa existe. |
| A4 dados do produto sem versão | `dados_versao`, cópia para o retrato (linha 205; D20) | K9, K9b (cupom PABLO10/PABLO20) | **Sim.** |
| A5 gasto novo por padrão | = Ex.4 | K11b (com faixa da voz na estimativa) | **Sim.** |
| A6 OCR dentro da transação | Sessão própria antes do plano, memória, rodízio última escrita (§4.2) | K23 (contador do dublê, gancho que falha) | **Sim** para o OCR; a "última escrita" gerou BL2. |

### Médios (amostra de 7)

| Achado | Fecha? | Onde |
|---|---|---|
| M1 selo esconde IA | **Sim** — evidência = pior da cadeia, selo "molde gerado por IA; capa com pixels reais" | K3, K21 |
| M2 editar menções depois | **Sim** — `versao_base`, 409 no clique duplo, 409 com oferta de refazer e estimativa, raio de invalidação com contador; ação própria `engine.refazer_mencoes` sem o `_downstream` genérico (`engine.py:1150`) | K22; §4.3(c) linha 244 |
| M5 termo que colide com o kit | **Parcial** — só na confirmação (K13c); nas regras automáticas, não (BL1) | K13c |
| M7 parâmetros só do servidor | **Sim** — 10 nomes, um teste por nome; conferência sem parâmetro de desligar | K24, K19d |
| M9 CTA longa | **Sim** — aviso, excedente para cartela, duração medida | K13d, K15 |
| M10 print do concorrente | **Sim** na declaração; **fraco** no dHash (P3) | K1, K1b |
| M12 = P5 | **Sim** quanto ao ponto de salvamento; ver BL2 | K8 |

## Contradições novas

- **Dentro da SPEC:** BL1 (K14 × regra `chamada`; K19 × cartela/CTA do kit), BL2 (§4.2 × K8), P2 (K6 exemplo × fórmula), P9.
- **Com a SPEC-016 e o código:** o kit estende `padroes.py` sem quebrar o P2 e o P8 (`tests/test_padroes_do_projeto.py:292`, `:556`); `TRAVAS` existe e recusa em `PUT /padroes` (`padroes.py:41`, `:259-260`); `Source.meta` e `Project.settings` já existem (`fabrica/db.py:165`, `:103`), então `texto_na_imagem`, `dhash` e `terceiros` não pedem coluna nova. O único choque é P1 (parada pensada para teto).
- **Com SPEC-004/006/007/014/015:** nenhuma nova encontrada. A K16 muda o momento da recusa para fonte `referencia` mesmo sem kit (hoje recusa só na execução, `engine.py:462-469`); a SPEC reconhece e manda conferir os testes antigos (§4.6 passo 8, portão 3). OK.

## Decisões do coordenador (só a escrita)

| Decisão | Bem escrita? |
|---|---|
| Terceiros barrado até a Q4, trava por projeto nasce fechada | **Sim**: §1, §4.3(d), D18, K16/K16c, Q4 e "Até as respostas: … Q4 na opção C". Ressalvas: BL3 (caminho local) e P8. |
| `fala.modo` nasce `original` | **Sim**: §4.3(c) linha 219, D9, K11b. |
| Mockup = molde por IA uma vez + capa real, rótulo `generativo` | **Sim**: §4.3(a) linha 207, D3, K3, K21, PP0. |
| Lista de menções passa pelo portão mesmo vazia no modo `sempre` | **Sim**: §4.3(c) linha 232, D7, K19b. |

## Construível em paralelo? Tamanho

Sim: A, B, C, E2 e T têm arquivos separados; D depois de A; E1 depois de tudo; testes nascem vermelhos com guardas (§4.6). Mas é **grande para uma entrega**: 29 critérios principais + ~20 sub-critérios, 10 partes, e a parte E1 (só `recipes.py`, 13 testes) é um gargalo de um agente só. Não reprovo por isso. **Corte mínimo recomendado para a 1ª entrega** (o que já dá vídeo com kit, sem gasto novo):
1. A (produto com dados versionados e só a capa enviada; sem ficha por IA), B (menções puras, com o conserto do BL1), C (OCR/dHash), T (trava de terceiros + motivo obrigatório).
2. D com CTA e cenário **fixos** + retrato completo (K9, K9b, K11, K11b); rodízio (K6–K8) fica para a 2ª.
3. E2 só a cartela (K20); E1 com `fala.modo=original`, cobertura da legenda antiga (K18), cartela e a conferência do entregue (K19, K19b), mais o caminho local de terceiros (BL3); F com as rotas disso (K24, K25, K19c/d, K23).
4. **2ª entrega:** voz do projeto (K15, K15b, K13d), troca no quadro-chave e no clipe (K17, K17b), molde de mockup e ângulos por IA (K3, K4, K5, PP0–PP1), vistas (K26), rodízio, refazer menções (K22), painel.

## EVIDÊNCIA (comandos e saídas)

Três afirmações de "O que já medimos" conferidas no código:

| Afirmação | Comando | Resultado |
|---|---|---|
| M17 — entregue = primeiro de `DELIVERY_ORDER`, `final/montar` antes de `final/voz`, sem cartela | `sed -n 500,515p fabrica/recipes.py` | **Confere**: linha 503 `("final/som", "final/legendar", "final/cameras", "final/montar", "final/voz")`, `delivered_key` na 507. |
| M23 — aprovar não pede motivo; "aprovar todos" deixa de fora só conferência e texto | `sed -n 1230,1240p` e `1310,1355p fabrica/engine.py` | **Confere**: `approve_best(session, job_id, task_key, attempt_number)` na 1236 sem motivo; `_left_out_reason` 1314–1325. |
| M24 — medida em sessão própria antes do plano; `rollback` no fim | `sed -n 1465,1495p fabrica/api.py` | **Confere**: `ensure_framing` em sessão própria (1468–1475), `session.rollback()` na 1492. |

Outras conferidas: M22 `_PARAMS_SO_DO_SERVIDOR` (`api.py:1112-1114`) ✓; M25 `_downstream` (`engine.py:1150`) ✓; M1/M2/M3 campos de `padroes.py:69-85` ✓ (nenhum de produto/CTA; cenário único; voz); M4 `grep -c "^def test_" tests/test_padroes_do_projeto.py` → **21** ✓; parada da SPEC-016 em `engine.py:777-791` e `:1036-1060` ✓.

Números refeitos (conta de cabeça conferida linha a linha):
1. 🧮 Voz ElevenLabs: 840 × 0,08/1.000 = 0,0672 US$/min × 5,5 = R$ 0,37 = 18% de R$ 2 ✓. Gemini: 60 × 0,000225 = 0,0135 × 5,5 = R$ 0,074 ✓.
2. 🧮 Provas: estimado 0,034 + 0,067 + (0,05–0,09) + 0,022 = 0,173–0,213 ✓ (SPEC "≈ 0,17–0,21"); tetos 0,04 + 0,08 + 0,12 + 0,04 = **0,28** ≤ 0,30 ✓.
3. 🧮 Molde 4 × 0,0336 = 0,1344 ✓; refação 0,051 × 5,5 = R$ 0,28 ✓. K6: fórmula × exemplo **não** confere (P2).

## MAIOR LACUNA

BL1. A régua AAA da SPEC é "zero menção do original no arquivo entregue", e a máquina que mede isso não sabe distinguir a menção do original da chamada do próprio kit. Sem uma lista de "permitidos do kit" aplicada às regras, a trava central vira portão que sempre reprova.

## PRÓXIMA AÇÃO — exigências numeradas (verificáveis)

1. **(BL1)** Escrever em §4.3(c) que as regras automáticas (no roteiro da `criar`, em `mencoes/levantar` e em `final/conferir-mencoes`) **ignoram** as ocorrências que batem com os "permitidos do retrato": CTA (falada e escrita), `perfil.arroba`, nome/`pronuncia`/`apelidos`, endereço, cupom e `preco_texto` do kit, inclusive nas formas faladas normalizadas; termos confirmados e proibidos **nunca** são ignorados. Critérios: (a) K19 ganha o caso "vídeo limpo com CTA falada do kit, @ do projeto e cartela com endereço/cupom → **aprova** pela máquina"; (b) K14 ganha "roteiro com a CTA do kit na última cena e nenhuma menção do original → válido na 1ª tentativa"; (c) um teste em `test_mencoes.py` com a CTA do kit que contém "comenta X" e "me segue no @…": zero achados quando passada a lista de permitidos, achados sem ela. Conferência: `grep -n "permitid" SPEC-017`.
2. **(BL2)** Escrever em §4.3(e)/§4.2 uma de duas regras: (a) a sequência é reservada **antes** de escolher cenário/CTA e o conflito refaz a criação inteira (plano, imagens e retrato) — não só o ponto de salvamento; ou (b) no conflito, recalcular a escolha e reaplicar imagens e retrato dentro do ponto de salvamento. K8 ganha a afirmação: para os dois trabalhos, `padroes.kit.cenario.sequencia == rodizio_registro.sequencia` e as imagens de cenário do plano são as do índice registrado.
3. **(BL3)** Dizer em qual receita roda o caminho local de terceiros com a trava fechada (proposta: `legendar` com kit = `mencoes/*` + cobrir legenda + `final/cartela` + `final/conferir-mencoes`, tudo local), com critério novo (K16d): fonte `referencia`, trava fechada, projeto com kit → plano só com etapas locais, contador de chamadas externas = 0, a cartela e a conferência no plano. Reescrever a mensagem do K16b para apontar esse comando (e dizer, com todas as letras, que a troca de pessoa e de voz de vídeo de terceiros só existe com a trava aberta).
4. **(P1)** Escrever como se sai da parada `mencao_no_video` (refazer a tomada com estimativa, trocar o modelo de vídeo ou cancelar) e acrescentar ao K17b "depois de refazer a tomada, o trabalho continua e o contador de chamadas pagas sobe só pela tomada refeita".
5. **(P2)** Corrigir o exemplo do K6 para bater com a fórmula — (A,1) (A,2) (B,1) (B,2) — ou trocar a fórmula; os dois não podem ficar.
6. **(P3–P9)** Corrigir no texto: limite honesto do dHash e cálculo na importação (P3); medição com corpus falado de verdade (P4); ordem do lote na voz (P5); P7 com a queda para `frente` se a PP2 reprovar; P8 (quem usa a rota de terceiros antes da Q4); P9 (`final/voz` duplicado).

Depois do conserto, um juiz **novo** confere só as exigências 1–6.

## CONFIANÇA

Média-alta (≈ 80%). Conferi no código os fatos que sustentam os bloqueadores (cadeia de entrega, aprovação, estimativa, provedores de troca e `externo`, mecanismo de parada). Não medi: OCR em português (K27), qualidade do mockup (PP0), se algum modelo leva o produto do quadro-chave ao clipe (R5, 💭). Não rodei testes (pedido do coordenador). BL2 depende de duas criações lerem o mesmo máximo — raro nesta máquina, mas é exatamente o caso que o próprio K8 manda testar.

## NOTA

**85 / 100 — reprovada** (meta 90; 3 bloqueadores abertos, todos de conserto curto no texto).
