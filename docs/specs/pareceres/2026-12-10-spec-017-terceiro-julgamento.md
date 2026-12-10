# Parecer · SPEC-017 (kit do projeto, primeira entrega) · 3º julgamento (juiz novo)

**Juiz:** novo e independente, só leitura. Não escrevi a SPEC, não julguei as versões anteriores, não vi quem escreveu. **Data:** 2026-12-10.
**Arquivo julgado:** `docs/specs/SPEC-017-kit-do-projeto-produto-chamada-e-cenarios.md` (3ª versão, dividida, 486 linhas). A `SPEC-018-kit-do-projeto-segunda-entrega.md` foi lida só para conferir o corte.
**Regra:** `docs/PROTOCOLO.md` §1 (8 seções), §3 (presume reprovado; bloqueador = consertar muda o vídeo entregue, o custo, os dados ou a segurança).
**Marcas:** 📊 = conferi no código ou no arquivo (com o lugar); 🧮 = conta minha; 💭 = opinião minha.

## VEREDITO

**REPROVADA — nota 87/100, com 2 bloqueadores.**

O corte em duas entregas deu certo. Os três bloqueadores do 2º juiz foram resolvidos no **texto** e com critério testável. A lista de permitidos (K11, K13, K17a) tira o próprio kit das regras de menção. O rodízio saiu inteiro para a 018 (L8 reserva a sequência antes). O caminho local de terceiros existe na receita `acabar` (K24, K26). As decisões Q1–Q4 do dono estão escritas certas. Nada da 017 depende da 018.

Sobram dois furos que mudam o custo e o vídeo entregue. Nenhum dos dois foi criado pelo conserto: eles estavam escondidos pelos furos maiores das versões anteriores.

1. **A fábrica gasta num vídeo que ela já sabe que vai reprovar.** Na `modelar`, a fala do original fica (decisão desta entrega). Se essa fala tem "comenta EBOOK" ou "me segue no @…", a conferência final **sempre** reprova. Mesmo assim, nenhum critério manda parar antes das etapas pagas (quadro-chave e vídeo).
2. **Existem caminhos de criação que pulam o kit e a conferência**, mesmo num projeto com kit: `usar_padroes=false` na API, `--sem-padroes` na CLI, os comandos da CLI que chamam `engine.create_job` direto e as receitas fora das quatro do K5. O §1 promete "todo vídeo novo com kit … só é entregue depois de uma conferência". O K20 promete que nada desliga a conferência. Nenhum dos dois vale nesses caminhos.

Os dois têm conserto curto: uma regra e um critério cada.

## BLOQUEADORES

### BL1 — Gasto pago num vídeo que vai reprovar com certeza (fala original com menção na `modelar`)

**Trechos da SPEC:**
- §1: "**A fala do vídeo original não é trocada nesta entrega** (`fala.modo` = `original`): se o original fala o produto de outra pessoa, a conferência pega e o vídeo para."
- §4.3(c), tabela "Tratamento por lugar", linha "Fala do original": "**não troca nesta entrega**: a conferência reprova e para | refazer quando a SPEC-018 existir, ou escolher outro vídeo".
- K14: `mencoes/levantar` "para num portão de texto". Nenhum critério diz que as etapas pagas esperam por `mencoes/confirmar`. Nenhum critério diz o que a fábrica fala ao dono quando o achado está na fala que não será trocada.
- K17: a conferência transcreve de novo o entregue e aplica as regras. Ela roda **depois** de tudo pago.

**Por que bloqueia (pelo custo):**
- 📊 Na `modelar`, cada tomada põe de volta o som do original: `tNNN/ajustar` recebe `original` (`fabrica/recipes.py:453-460`). Portanto um achado de alta confiança na fala (regra `chamada`, `arroba`, `cupom`…) reaparece **sempre** no entregue, e a conferência reprova sempre.
- 📊 As etapas pagas da `modelar` podem custar caro. `wavespeed-wan22-animate` cobra US$ 0,04–0,08 por segundo, os quadros-chave pagos (`gemini-quadro`, `wavespeed-quadro-*`) custam US$ 0,01–0,05 por imagem (`catalogo/modelos.yaml`, entradas de `video.replace_character` e `image.keyframe`).
- 🧮 Um vídeo de 30 s a 480p sai por ≈ US$ 1,20 só de vídeo. O teto total do dono é US$ 5.
- 💭 Quase todo vídeo minerado de venda tem chamada falada ("comenta", "link na bio", "me segue"). Então o fluxo principal desta entrega fica assim: paga, reprova, e o dono é empurrado para "aprovar mesmo assim com motivo" para não perder o dinheiro. Isso publica a chamada de outra pessoa e destrói o valor da trava.
- É o mesmo desenho que o 1º juiz barrou no B2 ("a trava final pega, mas só depois do gasto mais caro").
- O mesmo vale, com menos certeza, para texto do original já lido pelo OCR na importação (K15, `texto_na_imagem` por tomada) fora da faixa de legenda. Com `hf-wan22-animate`, que só troca o rosto, cenário e objetos ficam os do original (📊 `catalogo/modelos.yaml`, observação do `hf-wan22-animate`).

**O que precisa mudar:**
- (a) Escrever em §4.3(c) que, quando há kit, **toda etapa paga depende de `mencoes/confirmar`**. Critério novo, ou um caso no K14: enquanto o portão espera, o contador de chamadas pagas do dublê fica em 0.
- (b) `mencoes/levantar` marca cada achado com o lugar onde foi achado (`fala_original`, `texto_na_imagem` da tomada N, legenda queimada).
- (c) Com `fala.modo=original` e achado de alta confiança (ou termo confirmado) na **fala original**, a confirmação mostra a frase: "a fala original cita X e não será trocada nesta entrega. A conferência final vai reprovar. Seguir gasta até US$ Y (estimativa)". Seguir exige escolha explícita (`seguir_mesmo_assim` com motivo, que fica no retrato). O padrão recomendado é cancelar.
- (d) Achado em `texto_na_imagem` fora da faixa de legenda gera **aviso** com a mesma estimativa, sem bloquear: depende do modelo de troca.
- (e) Critério com teste: fonte cuja transcrição tem "comenta EBOOK", projeto com kit, modo `quando_houver_achado` → para no portão com o aviso. Sem `seguir_mesmo_assim`, nenhuma etapa paga roda (contador = 0).

### BL2 — Caminhos de criação que pulam o kit e a conferência num projeto com kit

**Trechos da SPEC:**
- §1: "**Todo vídeo novo com kit** … só é entregue depois de uma **conferência do arquivo entregue**".
- K20: "`mencoes.conferir` e `terceiros` são travas … **nenhuma receita tem parâmetro que desligue a conferência**".
- K5: "**Projeto com kit** = padrões em vigor com ao menos um de `produto.id`, `cta.falada`, …". A lista de receitas cobre só `modelar`, `criar`, `legendar`, `acabar`.
- §4.2: o kit entra só pelo caminho `padroes.preparar ─► kit.resolver ─► kit.conferir_terceiros ─► engine.create_job`.

**Por que bloqueia (pelo vídeo entregue e pela segurança):** 📊 No código de hoje há quatro portas por fora desse caminho.
1. A API aceita `usar_padroes: bool = True` no corpo do pedido (`fabrica/api.py:519`) e repassa como `usar=body.usar_padroes` (`api.py:1154`). Com `False`, `padroes.preparar` lê `(0, {})` em vez dos padrões em vigor (`fabrica/padroes.py:545-566`, linha `versao, valores = vigentes(...) if usar else (0, {})`). Resultado: sem kit, sem `mencoes/*`, sem cartela, sem conferência. `usar_padroes` não está na lista do K27 (não é "parâmetro de receita"), então o K20 passa verde com o buraco aberto.
2. A CLI tem `--sem-padroes` (`fabrica/cli.py:273`, `:281`, usado em `:525`, `:570`, `:978`). Mesmo efeito.
3. Os comandos `acabar`, `narrar`, `traduzir` e `dublar` da CLI chamam `engine.create_job` direto, sem `_criar_com_padroes` (`cli.py:621`, `:694`, `:751`, `:830`). Em especial, o `fabrica acabar` de hoje **não aplica padrão nenhum**: é justamente o comando que a mensagem do K24 manda o dono usar.
4. As receitas `narrar`, `traduzir` e `dublar` num projeto com kit ficam sem regra: K5 e K4 só falam das quatro.

Efeito: num projeto com kit, um vídeo (inclusive de fonte `referencia`, no nível `servicos` desta instalação) sai sem conferência e sem cartela por um caminho que o painel não mostra, mas a API (o "contrato único do painel e do futuro MCP", `CLAUDE.md`) aceita. É o ataque do PROTOCOLO §3 ("a API chama mesmo este caminho?") e o mesmo tipo do M7 do time vermelho: a trava vale pelo nome, não pelo efeito.

**O que precisa mudar (uma regra e um teste):**
- Escrever a regra: em projeto com kit em vigor, **qualquer** criação de trabalho que produz vídeo entregue ganha `final/conferir-mencoes` como último elo. A etapa não depende da receita: ela recebe o entregue e repassa. Também ganha a checagem de terceiros na criação, colocada em `engine.create_job` ou num ponto por onde todo caminho passa. Isso vale para qualquer valor de `usar_padroes`/`--sem-padroes` e para os comandos que chamam `engine.create_job` direto.
- Alternativa: recusar `usar_padroes=false`, `--sem-padroes`, `narrar`, `traduzir` e `dublar` em projeto com kit, com mensagem em português.
- Na regra, dizer de onde vem a lista de permitidos quando o pedido não usa padrões: do retrato do kit em vigor, ou vazia, e então a cartela e a chamada não entram.
- Critério novo (K20b): projeto com kit + (i) `POST /api/trabalhos` com `usar_padroes=false`, (ii) `fabrica acabar <fonte>`, (iii) `fabrica narrar <fonte>`. Em todos, o plano termina em `final/conferir-mencoes` (ou é recusado, conforme a regra escolhida).
- Guarda: tirar a regra deixa o teste vermelho.

## PENDÊNCIAS (não travam sozinhas; corrigir no mesmo conserto)

**Altas** (💭 mexem no que o dono vê; consertar junto evita uma 4ª rodada):
- **P1 — A trava antiga `referencia_nao_sai` contradiz a Q4.** 📊 `fabrica/padroes.py:41-47` tem a trava `"referencia_nao_sai": "vídeo de terceiros (referência) nunca sai desta máquina"`, e o painel lista as travas (`padroes.py:754`). Com o nível `servicos`, essa frase fica falsa na tela. A SPEC cria a trava `terceiros` e não diz o que acontece com a antiga. Escrever: troca o texto (ou substitui a trava) e põe um teste.
- **P2 — Avisos e guardas antigos que ficam mentindo no nível `servicos`.**
  - 📊 A estimativa avisa "a fábrica vai recusar" para todo modelo externo com fonte `referencia` (`fabrica/api.py:1598-1603`).
  - 📊 `services.measure_framing` repete a recusa fora do motor (`fabrica/services.py:182-188`).
  - Listar na parte T/F que os dois passam a usar `procedencia.pode_sair`. O medidor de enquadramento pode continuar só local, mas dito assim.
- **P3 — "Estudo — não publicar" só aparece com a trava fechada.** O K26 e o §4.3(d) marcam o estudo só no caminho fechado. Nesta instalação o nível é `servicos`, então uma `acabar` (ou `legendar`) com kit sobre vídeo minerado entrega a pessoa e a voz do original com cartela e **sem** o rótulo.
  - O dado está certo: o K25b mantém procedência `referencia` e a postagem vai recusar.
  - Mas a Q4 diz "nunca publicado como está". O rótulo deve depender de "receita sem transformação (`acabar`/`legendar`) + fonte `referencia`", **em qualquer nível**.
  - Uma linha no K26.
- **P4 — Mensagem do K24 aponta para uma sintaxe que não existe.** 📊 `fabrica acabar` recebe a fonte como argumento posicional e não tem `--fonte` nem `-p` (`fabrica/cli.py:581-603`). Mudar a mensagem para `fabrica acabar <fonte_id>` (o projeto vem da fonte), ou dizer em F que as opções nascem. Ver também BL2(3).

**Médias:**
- **P5 — Permitidos e OCR com quebra de linha.** A cartela escreve a chamada, o endereço, o cupom e o @. O OCR devolve uma caixa por linha. Se a chamada "Comenta PABLO que eu te mando o ebook" quebra em duas linhas, a linha "Comenta PABLO" cai na regra `chamada` e não está "inteira dentro de um trecho permitido". Isso é falso alarme em todo vídeo com kit. O dublê de OCR do K17(a) precisa devolver a cartela em linhas separadas, e a SPEC precisa dizer que a busca de permitidos no OCR usa o texto juntado do quadro.
- **P6 — Forma da conferência no motor.** A SPEC não diz se `final/conferir-mencoes` é uma conferência no sentido do motor (`Task.confere`). 📊 Se for, a reprovação refaz sozinha a etapa conferida até `max_tentativas` (`fabrica/engine.py:758-768`). Isso é inútil aqui, porque a entrada é a mesma. Escrever: `confere` = elo anterior, `max_tentativas = 1` (reprovou = portão), `gate_tipo="texto"` e portão ligado no modo `sempre` mesmo quando a máquina aprova (o K18 pede isso). Sem isso, o construtor adivinha.
- **P7 — Cartela muda a duração e a trilha não sabe.** 📊 A trilha gerada mede a duração "no vídeo de partida (a cadeia não muda a duração)" (`fabrica/recipes.py:638`). A cartela acrescenta 1,5–4 s antes do som, então a trilha fica curta. Uma linha no K21 ou no §4.3(b).
- **P8 — `legendar` com kit sem regra própria.** O K5 cita `legendar`, o §4.2 lista "acabar / legendar", mas o K4 e o K26 só falam de `modelar`, `criar` e `acabar`. Dizer que a `legendar` com kit ganha a mesma cadeia da `acabar` (ela é atalho dela, 📊 `recipes.py:913-916`).
- **P9 — Contagem dos 20 primeiros (K18) com trabalhos simultâneos.** Dizer que o modo é decidido na criação pela contagem daquele momento: vários criados juntos no 19º ficam todos em `sempre`, o lado seguro. Dizer também que cada versão de um lote conta como um trabalho.
- **P10 — Tempo de importação.** OCR de 1 quadro por segundo mais dHash em **toda** importação (K15, K1b) pesa na mineração em lote nesta máquina lenta. Pôr a medição do tempo de importação junto com o K29 (📊 com data) e um limite (por exemplo, no máximo 60 quadros por fonte).

**Baixas:**
- **P11 — Linhas citadas que mudaram desde a escrita.**
  - M9: `recipes.py:1561`/`:1605` hoje são outras coisas. `chamada_final` está em `:1571`.
  - M14: `ficha_da_versao` está em `personagens.py:103` e `aprovar_ficha` em `:500`.
  - M21 e "44 s por minuto": `ESTADO.md:118`/`:74` hoje estão em `:148`/`:104`.
  - Pela regra do comando (PROTOCOLO §5), atualizar.
- **P12 — Os testes nascem fechados.** 📊 `tests/conftest.py:15-16` desliga o `.env`, então os testes leem nível `fechado` (sem a variável). Isso é bom. Escrever isso na SPEC e acrescentar `monkeypatch.delenv("FABRICA_TERCEIROS_NIVEL_PADRAO")` para uma variável do sistema não vazar para os testes.
- **P13 — Imagens por cena na `criar`.** O §4.3(b)/(e) passa o cenário e a roupa a cada `cenaN/imagem`. Dizer que a contagem de imagens do provedor é conferida na criação (a ordem de corte completa está na 018, L10b).
- **P14 — Tamanho.** São 34 critérios (K1–K31, mais K1b, K2b e K25b) em 9 partes. 💭 Não cabe num bloco de trabalho de um construtor só. Com 3–4 agentes em paralelo, como o §4.5 propõe, é construível: E1 tem 6 testes e um arquivo, e as dependências estão escritas. Não reprovo por isso.

## TABELA — exigência anterior → atendida? onde

### 2º juiz (as que esta rodada devia fechar)

| Exigência | Atendida? | Onde (📊 conferido na SPEC) |
|---|---|---|
| Ex.1 / BL1 — kit dispara as próprias regras | **Sim** | §4.3(c) "Permitidos do kit"; D6; K11 (zero com a lista, ≥ 4 sem ela; confirmados e proibidos nunca ignorados; proibido no kit recusado); K13 ("válido na 1ª tentativa", contador = 1); K17 caso (a). Ressalva: P5 (OCR em linhas). |
| Ex.2 / BL2 — rodízio gravado por último | **Sim, por corte** | Rodízio fora da 017 (§1 "Fica para a SPEC-018"; D4). Chamada e cenário fixos; o retrato grava o usado (K7). Na 018: L8 reserva antes e o conflito refaz a criação inteira. |
| Ex.3 / BL3 — caminho local de terceiros | **Sim, com ressalvas** | Receita `acabar` (§4.3(d), D14; 📊 `recipes.py:941-946` confirma câmeras, legenda e som, sem IA de vídeo); K26 com provedores externos armados para falhar; K24 com comando. Ressalvas: P4 (sintaxe), BL2(3) (a CLI `acabar` não aplica padrões), P3 (rótulo só no nível fechado). |
| Ex.4 / P1 — saída da parada `mencao_no_video` | **Sim, por corte** | Não existe parada nova na 017. Na 018: L12b. |
| Ex.5 / P2 — exemplo × fórmula do rodízio | **Sim (na 018)** | L6 com a tabela. 🧮 Refiz: seq 0→(A,1), 1→(B,1), 2→(A,2), 3→(B,2) com cenário = `seq mod 2` e chamada = `(seq//2) mod 2`. A conta do autor está certa; a do 2º parecer trocou os papéis. |
| Ex.6 / P3 — dHash e recorte | **Sim** | K1b (quadro inteiro + 10 recortes, na importação, limite escrito); D17. |
| Ex.6 / P4 — corpus falado de verdade | **Sim (honesto)** | K30, com a gravação do dono; sem ela fica "aberto" e dito assim; D18. |
| Ex.6 / P5 — ordem do lote na voz | **Sim (na 018)** | L4. |
| Ex.6 / P6 — mensagem com comando | **Parcial** | K24 traz um comando, mas com sintaxe inexistente (P4). |
| Ex.6 / P7 — lado do cenário | **Sim (na 018)** | L10, com a queda para `frente`. |
| Ex.6 / P8 — quem usa a rota de terceiros | **Sim** | §4.3(d) "Quem muda o nível"; K25 (só pela rota/CLI com confirmação, grava quem e quando). |
| Ex.6 / P9 — `final/voz` duplicado | **Sim** | §4.2 sem `final/voz` na execução. |

### 1º juiz

| Exigência | Atendida? | Onde |
|---|---|---|
| Ex.1 (B1) Resultado por direito + Q4 | **Sim** | §1 (cita `SPEC-010:19`); Q4 respondida; D13. |
| Ex.2 (B1) recusa com caminho | **Sim** (com P4) | K23, K24. |
| Ex.3 (B2) clipe conferido | **Na 018** (L12). Na 017 o produto não é trocado na imagem, mas o gasto antes de uma reprovação certa continua: **BL1** desta rodada. | — |
| Ex.4 (B3) `fala.modo` / "projeto com kit" | **Sim** | K5 (definição), K6. A definição tem o furo de caminho do BL2. |
| Ex.5 (B4) mockup com alternativa e régua | **Sim** | D3; K3 (molde por código, rótulo exato, livro só explícito); §4.7 com `mockup_codigo.jpg` e "não avaliada" sem ele; molde por IA na 018 (L13). |
| Ex.6 (P1) limite de imagens | **Na 018** (L10b). Ver P13. | — |
| Ex.7 (P2–P8) | **Sim** | P2→018 L10; P3/P4→custo 0 aqui; P5→018 L8; P6→§4.5; P7→K13; P8→§4.6 passo 9 + portão 3. |

### Time vermelho (26 achados)

| Achado | Atendido? | Onde |
|---|---|---|
| C1 entregue com a voz original / conferência que não ouve | **Sim** | K17: `DELIVERY_ORDER` refeito, conferência como último elo, retranscreve o entregue. 📊 A ordem proposta bate com a cadeia câmeras→legenda→cartela→som. |
| A1 "fica para você" nunca chega | **Sim** | K14, K18 (modo `sempre` nos 20 primeiros, para mesmo vazio). |
| A2 formas faladas | **Sim** | §4.3(c) normalização; K10; K30. |
| A3 motivo em uma rota só | **Sim** | K19 (motor, API, CLI, guarda em `approve_best`). 📊 Hoje `approve_best` não tem motivo (`engine.py:1236`). |
| A4 dados do produto sem versão | **Sim** | K2, K7, K8. |
| A5 gasto novo por padrão | **Sim** | K6 (`fala.modo` só `original`). |
| A6 OCR dentro da transação | **Sim** | K15 (na importação, ou em sessão própria antes, como `ensure_framing`). 📊 `api.py:1468-1475`. |
| M1 selo | **Sim** | K22. |
| M2 editar menções depois | **Parcial / na 018** | K14 dá 409 com mensagem; L16 na 018. |
| M3 lote | **Sim (confirmação)**; voz na 018 | K14; L4. |
| M4 falsos positivos | **Sim** | K9 (≥ 100 frases neutras com as armadilhas). |
| M5 colisão com o kit | **Sim** | K11, K12. |
| M6 vistas sem rota | **Na 018** | L11. |
| M7 parâmetros só do servidor | **Sim**, mas um caminho parecido ficou aberto (`usar_padroes`) | K27; **BL2**. |
| M8 `criar` com fonte | **Sim** | K13. |
| M9 chamada longa | **Na 018** | L3. |
| M10 print do concorrente | **Sim** | K1, K1b. |
| M11 itens apagados | **Sim** | K28. |
| M12 conflito do rodízio | **Na 018** | L8. |
| B1 chamada × cenário andam juntos | **Na 018** | L6. |
| B2 @ do projeto | **Sim** | `perfil.arroba`; K11. |
| B3 livro | **Sim** | K3. |
| B4 entrada hostil | **Sim** | K1 (limites, PNG via `_save_image`, 📊 `api.py:485`), K21 (ASS escapado, 📊 `legendas.py:109`), delimitadores §4.3(a). |
| B5 contagem de imagens | **Na 018** | L10b (ver P13). |
| B6 `referencia` com voz | **Sim** | K24 (recusa com caminho), K6. |
| B7 `final/comparar` | **Sim** | §4.3 "Travas novas"; §8. |

## Conferências pedidas pelo coordenador

| Pergunta | Resposta |
|---|---|
| 8 seções na ordem | 📊 Sim: §1 Resultado, §2 Medido, §3 Metas, §4 Ficha, §5 Decisões, §6 Portões, §7 Estado da arte (5 referências, 5 colunas), §8 Fora. |
| Funções, rotas, tabelas e etapas citadas existem ou estão marcadas como novas? | 📊 As que existem conferem: `padroes.preparar/aplicar_imagens/gravar/_achatar/comparar` (`padroes.py:545`, `:576`, `:627`, `:767`, `:782`); `TRAVAS` (`:41`, `:259`); `DELIVERY_ORDER`/`delivered_key` (`recipes.py:505-511`); `_finishing_specs` (`:530`); `_plan_acabar`/`_plan_legendar` (`:913`, `:941`); `engine.approve_best/approve_all/_left_out_reason` (`engine.py:1236`, `:1314`, `:1328`); `_PARAMS_SO_DO_SERVIDOR` (`api.py:1112`); `ensure_framing` (`services.py:194`); rotas `PUT /padroes`, `/aprovar`, `/aprovar-melhor`, `DELETE /referencias/{id}` (`api.py:1701`, `:1771`, `:1799`, `:1082`); `Source.meta` e `Project.settings` (`db.py:165`, `:103`); `create_all` (`db.py:388`); `escapar_ass` (`legendas.py:109`); `COBRIR_ALTURA_MAX = 0.16` (`legendas.py:157`); `JANELA_COPIA = 6` (`_texto_comum.py:311`). As novas estão marcadas "(novo)" no §4.5: `produtos.py`, `versoes_ficha.py`, `mencoes.py`, `kit.py`, `leitura_texto.py`, `rapidocr_local.py`, `fabrica_local.py`, `cartela.py`, `mockup.py`, mais as tabelas `produtos`/`produto_imagens`, as Caps e as rotas do §4.4. `fabrica/mencoes*.py` **não existe** hoje (📊 listagem de `fabrica/`), e a SPEC o trata como novo. Linhas mudadas: P11. |
| Critérios testáveis, cada um com teste concreto | 📊 Sim: K1–K28 apontam para `arquivo::teste`; K29–K31 são medições com comando. |
| Contradição interna | Sim. §1/K20 contra os caminhos sem padrões (**BL2**). A tabela "Fala do original — a conferência reprova" contra "Confirmação antes de seguir" sem dependência nem aviso (**BL1**). O texto da trava antiga contra a Q4 (P1). |
| Depende da 018? | 📊 Não. As citações à 018 são só mensagens (K6, K14) e o "Fica para". Nenhum critério da 017 precisa de algo que só nasce na 018. |
| Decisões do dono respeitadas | Q1: sim (K18). Q2: sim, honesto (falada só na `criar`; cartela de 2,5 s padrão). Q3: sim (capa real ou molde por código aqui; molde por IA na 018). Q4: sim (K25 com `FABRICA_TERCEIROS_NIVEL_PADRAO`, `fechado` sem a variável, `servicos` nesta instalação, só o trecho sai no K25b; 📊 a `modelar` manda para fora só `tNNN/recortar` e o quadro, `recipes.py:343-352`, `:377`). Ressalvas: P1 e P3. |
| Tamanho | Ver P14. |

## EVIDÊNCIA (3 números refeitos)

1. 📊 `grep -c "^def test_" tests/test_padroes_do_projeto.py` → **21**. Confere com M4.
2. 📊 `sed -n 505,506p fabrica/recipes.py` → `("final/som", "final/legendar", "final/cameras", "final/montar", "final/voz")` + `("final/montar-cenas",)`. Confere com M17. A nova ordem do K17 é coerente com a cadeia nova.
3. 🧮 Rodízio L6 (018): (A,1) (B,1) (A,2) (B,2). Confere com o autor (ver tabela).

Outras conferências: M8 ✓ (`recipes.py:915`, `:943`); M11 ✓ (`engine.py:462-469`, `:477-484`; `procedencia.py:262-285`); M22 ✓; M23 ✓; M24 ✓; M13 (16%) ✓; M5 ✓ (`referencias.py:19-20`). Os caminhos do BL2 vêm de `grep -n "engine.create_job\|_criar_com_padroes(\|sem_padroes\|usar_padroes" fabrica/cli.py fabrica/api.py`.

## Notas por seção

| Seção | Nota | Por quê |
|---|---|---|
| 1 Resultado | 90 | 💭 Claro e honesto sobre o que não troca; a promessa "todo vídeo com kit é conferido" tem o furo do BL2. |
| 2 O que já medimos | 86 | 📊 Fatos certos; quatro referências de linha desatualizadas (P11). |
| 3 Metas e critérios | 83 | Testáveis e numerados; faltam o critério de "não gastar antes de reprovação certa" (BL1) e o de caminhos sem padrões (BL2); P4, P5. |
| 4 Ficha de execução | 84 | Partes, arquivos e ordem bons; a CLI `acabar`/`--sem-padroes` não aparece na parte F; forma da conferência no motor (P6). |
| 5 Decisões | 90 | Todas com alternativa e nota; D0 bem justificada. |
| 6 Portões | 90 | Completos; portão 3 cobre os testes antigos. |
| 7 Estado da arte | 86 | 5 referências com as colunas; a licença dos pesos do RapidOCR fica "a conferir" (ok para candidato). |
| 8 O que fica de fora | 92 | Claro, com o que destrava. |
| **Geral** | **87** | Dois bloqueadores de conserto curto. |

## MAIOR LACUNA

BL1. Nesta entrega a fala do original fica, e a fábrica já sabe, **antes** de gastar, quando essa fala vai reprovar o vídeo. Mesmo assim ela gasta primeiro e conta depois. No caso mais comum (vídeo minerado com chamada falada), isso transforma a trava em despesa e empurra o "aprovar mesmo assim".

## PRÓXIMA AÇÃO (exigências numeradas)

1. **(BL1)** Fazer as etapas pagas dependerem de `mencoes/confirmar` (com teste de contador = 0). Marcar o lugar de cada achado. Com achado na fala original e `fala.modo=original`: aviso com a estimativa, escolha explícita `seguir_mesmo_assim` com motivo (no retrato) e padrão cancelar. Aviso sem bloqueio para texto na imagem. Critério novo com teste.
2. **(BL2)** Regra única: em projeto com kit, toda criação com vídeo entregue termina em `final/conferir-mencoes` e passa pela checagem de terceiros na criação, inclusive `usar_padroes=false`, `--sem-padroes`, os comandos da CLI que chamam `engine.create_job` direto e `narrar`/`traduzir`/`dublar`. Ou então esses caminhos são recusados com mensagem. Critério K20b com os três casos e a guarda.
3. **(P1–P4)** Trava antiga `referencia_nao_sai`; aviso da estimativa e guarda do medidor; rótulo "estudo — não publicar" em qualquer nível para `acabar`/`legendar` de `referencia`; sintaxe do comando no K24.
4. **(P5–P14)** Corrigir no texto.

Depois do conserto, um juiz **novo** confere só 1–3 (e passa o olho em 4). 💭 Os dois bloqueadores são de texto mais um critério cada. Não vejo motivo para nova troca de estratégia.

## CONFIANÇA

Média-alta (≈ 80%). Conferi no código os fatos que sustentam os dois bloqueadores: som original na `modelar`, preços do catálogo, `usar_padroes`, `--sem-padroes`, os `create_job` diretos e o `preparar` com `usar=False`. Não rodei testes (só leitura).

Não medi:
- quanto custa de verdade um vídeo minerado típico na `modelar` (🧮 só a conta pelo catálogo);
- se o RapidOCR lê português nesta máquina (é o K29);
- quantos vídeos minerados têm chamada falada (💭 "quase todos" é opinião baseada no tipo de vídeo, não contagem).

## NOTA

**87 / 100 — REPROVADA** (meta 90; 2 bloqueadores abertos: BL1 gasto antes de reprovação certa; BL2 caminhos que pulam o kit e a conferência).
