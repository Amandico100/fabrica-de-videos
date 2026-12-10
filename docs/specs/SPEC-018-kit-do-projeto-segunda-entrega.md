# SPEC-018 · Kit do projeto — segunda entrega: voz do projeto, produto na imagem, mockup por IA, vistas, rodízio e painel

**Estado:** **rascunho, ainda não julgada; depende da SPEC-017 construída.** · **Aberta em:** 2026-12-10 · **Nível:** CRÍTICO (gasta dinheiro: voz, quadro-chave, molde, ângulos e vistas; decide o que vai falado e mostrado em centenas de vídeos)
**Origem:** parte da SPEC-017 2ª versão (85/100), separada pela troca de estratégia do PROTOCOLO §3 (duas reprovações com bloqueador). O texto abaixo veio da 2ª versão da SPEC-017, com as exigências 2, 4, 5 e as pendências P5 e P7 do 2º parecer (`docs/specs/pareceres/2026-12-10-spec-017-segundo-julgamento.md`) já escritas. Critérios com prefixo **L**. Julgada depois, sozinha, com a SPEC-017 construída (os nomes de arquivo e funções da 017 são a base).
**Respostas do dono que valem aqui (2026-12-10, tarde):** Q2 chamada falada + cartela de 2,5 s; Q3 produto físico com fotos reais e digital com molde por IA + capa real; Q4 vídeo de terceiros liberado — a trava nasce `servicos` nesta instalação (SPEC-017 K25), então tudo desta SPEC também roda em vídeo minerado, mandando para fora só o trecho necessário (SPEC-017 K25b). O dono autorizou provas com **produto de demonstração criado pela fábrica**.

Orçamento das provas: **teto total US$ 0,30**, a fazer com aviso ao fundador (4.6).

---

## 1. Resultado

Com o kit da SPEC-017 já funcionando, o vídeo novo passa a **falar com a voz do projeto** o texto do original com os nomes trocados (nome do personagem, produto, @, endereço, cupom e a chamada do kit); o **produto do projeto aparece na mão/na tela** nas tomadas em que o original mostrava o produto dele, e cada clipe é conferido antes de pagar o resto; o produto digital ganha **mockups com cara profissional** (molde gerado uma vez por IA + a capa real por cima) e o físico usa as fotos reais do dono; o cenário pode ter **vistas laterais** e o projeto pode ter **de 1 a 5 cenários e chamadas alternando** de vídeo para vídeo, de forma previsível e registrada; o dono pode **corrigir as menções** depois de rodar sem pagar tudo de novo; e o painel ganha as telas do kit.

---

## 2. O que já medimos

Herdado da SPEC-017 §2 (M1–M24, conferidos por dois juízes). Específicos desta entrega (📊 leitura do código, 2026-12-10):

| # | Fato | Onde |
|---|---|---|
| N1 | Na `modelar` o vídeo novo mantém o som do original | `fabrica/recipes.py:452-461` |
| N2 | A cadeia falar → encaixar frase a frase → aplicar existe na `dublar`; o encaixe acelera no máximo 1,15× e depois empurra/congela o último quadro | `fabrica/recipes.py:1126-1190`; `fabrica/media/dublagem.py:7-11` |
| N3 | O quadro-chave já sabe pôr um produto na cena ("Include the product … keeping its exact shape") | `fabrica/providers/_imagem_por_referencia.py:25`, `:237-243` |
| N4 | Wan-Animate modo Replace preserva o fundo; `hf-joyai-video-edit` troca a cena pelo quadro-chave | `docs/pesquisa/R5-ficha-personagem-imagem.md:274`; `catalogo/modelos.yaml:81-90` |
| N5 | A parada de trabalho da SPEC-016 só conhece teto: `_parar` recebe `gastos.TetoAtingido`; `condicao_continua` trata tipo desconhecido como "continua parado" | `fabrica/engine.py:777-791`, `:1036-1060` |
| N6 | A ficha escolhe a vista por lado do **rosto**; o significado de `lado` é 💭 | `fabrica/ficha.py:259`, `:565`, `:593`; `fabrica/media/enquadramento.py:26-29` |
| N7 | A refação invalida quem depende da etapa (`_downstream`) | `fabrica/engine.py:1150` |
| N8 | Preços de tabela (💭): edição Gemini 1K US$ 0,0336; ElevenLabs US$ 0,08/1.000 letras; Gemini voz ≈ US$ 0,000225/s; quadro-chave 🧮 ≈ US$ 0,051 (SPEC-015) | `catalogo/modelos.yaml:344`, `:432`, `:442` |
| N9 | Editores acertam todos os detalhes do produto em ~29% | R5:277-283 |

---

## 3. Metas medíveis

**AAA:** o vídeo fala com a voz do projeto sem nenhuma menção do original, mostra o produto do projeto onde o original mostrava o dele, com rótulo legível igual ao mestre, e custa o que a estimativa disse.

**Custo que esta entrega acrescenta, contra a meta de R$ 2 por minuto** (câmbio 💭 R$ 5,50):

| Item | Por minuto | Em reais | % da meta |
|---|---|---|---|
| Voz relida, ElevenLabs | 🧮 840 letras × US$ 0,08/1.000 = US$ 0,067 | R$ 0,37 | 18% |
| Voz relida, Gemini voz | 🧮 60 × US$ 0,000225 = US$ 0,0135 | R$ 0,07 | 4% |
| Refação de quadro-chave por texto do original que sobrou | só tomadas com menção escrita; 🧮 +US$ 0,051 por refação; padrão 1 refação | R$ 0,28 por tomada afetada | depende |
| Lote de N versões | voz paga uma vez por lote (L4) | — | — |
| Uma vez por projeto | molde 🧮 4 × 0,0336 = US$ 0,134; ângulo físico US$ 0,0336 cada; vistas 2 × 0,0336 por cenário | — | — |

### Critérios de aceite (sem rede, motor de verdade, dublês na borda)

| # | Critério | Prova |
|---|---|---|
| L1 | `fala.modo = voz_do_projeto` (só quando o dono escolhe): cadeia `mencoes/*` (SPEC-017) → `fala/trocar` → `voz/falar` → `voz/encaixar` → `final/voz`; voz e quadros-chave dependem da confirmação; legenda usa a transcrição do encaixe; `pronuncia` vai para a voz e a legenda volta ao `nome`; `manter_som_original=true` recusado; duração final ≤ original + `cta.cartela_s` + 0,5 s; a conferência do entregue (SPEC-017 K17) continua o último elo | `test_kit_voz.py::test_l1_cadeia_da_fala` |
| L2 | Troca sem sobra: "Eu sou a Maiara. Comenta EBOOK que eu te mando o link do Método Maiara, de R$ 47 por R$ 19 com o cupom MAI10, me segue no arroba maiara ponto vitta" → sem termo confirmado, sem @/cupom/preço do original; @ vira `perfil.arroba` (vazio = frase marcada para edição); chamada vira a do kit; nome vira o do personagem; tempos mantidos | `test_kit_voz.py::test_l2_troca_sem_sobra` |
| L2b | Preço do original sem `preco_texto` não é inventado: trecho "precisa da sua edição", confirmação recusa | `test_kit_voz.py::test_l2b_preco_nao_inventado` |
| L3 | Chamada falada mais longa que o trecho trocado + 1,5 s → aviso; excedente na cartela/sobreposição; nunca congela o último quadro | `test_kit_voz.py::test_l3_cta_longa` |
| L4 | Lote de 3 versões: uma confirmação; a voz das versões 2 e 3 reaproveita a da 1ª (mesmo texto, voz e parâmetros) sem chamada paga, com "reaproveitado da tentativa X"; **se a versão 2 chega em `voz/falar` antes da 1ª, ela espera** (fica pendente) e nunca paga em dobro (P5 do 2º parecer) | `test_kit_voz.py::test_l4_lote_paga_a_voz_uma_vez` |
| L5 | Projeto com voz salva e sem `fala.modo = voz_do_projeto` → nenhuma `voz/falar` (mantém SPEC-017 K6); com ela, a estimativa mostra a faixa da voz no pior caso por vídeo | `test_kit_voz.py::test_l5_voz_so_quando_escolhida` |
| L6 | **Rodízio de cenário e chamada, uma sequência por projeto**, com a conta explícita (exigência 5 do 2º parecer). Fórmula: cenário = `seq mod n_cen`; chamada = `(seq // n_cen) mod n_cta` quando os dois estão em rodízio, `seq mod n_cta` quando só a chamada. Com 2 cenários (A, B) e 2 chamadas (1, 2): seq 0 → cenário 0 mod 2 = A, chamada (0 // 2) mod 2 = 1 · seq 1 → 1 mod 2 = B, (1 // 2) mod 2 = 1 · seq 2 → A, (2 // 2) mod 2 = 2 · seq 3 → B, (3 // 2) mod 2 = 2 ⇒ **(A,1) (B,1) (A,2) (B,2)**; o teste confere essa tabela linha a linha | `test_kit_rodizio.py::test_l6_tabela_da_sequencia` |
| L7 | 3 cenários, 7 trabalhos → `0,1,2,0,1,2,0`; lote de 3 versões consome **uma** posição; `/estimar` não consome; cenário pedido no trabalho não consome e grava origem `trabalho`; refazer/continuar nunca sorteia de novo. Guarda: estragar o `mod` → vermelho | `test_kit_rodizio.py::test_l7_rodizio_deterministico` |
| L8 | **Sequência reservada antes de escolher (BL2 do 2º parecer):** a criação reserva a sequência (linha em `rodizio_registro`, única por projeto) **antes** de `kit.resolver` escolher cenário e chamada; no conflito (duas criações leram o mesmo máximo), a criação **inteira** é desfeita e refeita do começo (nova sessão: plano, imagens e retrato), até 3 vezes; nenhum trabalho se perde; para os dois trabalhos, `padroes.kit.cenario.sequencia == rodizio_registro.sequencia` e as imagens de cenário do plano são as do índice registrado | `test_kit_rodizio.py::test_l8_conflito_refaz_a_criacao_inteira` |
| L9 | Mudar a lista de cenários não zera a sequência; o retrato guarda nome e imagens | `test_kit_rodizio.py::test_l9_lista_nova_continua_a_sequencia` |
| L10 | Vistas laterais do cenário por tomada pela **mesma função de lado da ficha**; falta a vista → frente; máx. 2 imagens de cenário; **se a prova PP2 reprovar o mapeamento no olho, o cenário volta a usar só a vista `frente`** (um parâmetro de catálogo, não código novo) (P7 do 2º parecer) | `test_kit_vistas.py::test_l10_vista_pelo_lado` |
| L10b | Limite total de imagens por quadro-chave = o do provedor; ordem de corte: 2ª vista do cenário → 2ª roupa → `produto:na_mao` → personagem além de 2; nunca saem quadro, rosto-mestre e `produto:mestre` em tomada com produto; a contagem inclui os papéis do kit; produto da biblioteca pedido no trabalho vence o do kit | `test_kit_vistas.py::test_l10b_limite_e_ordem_de_corte` |
| L11 | Vistas só pela rota `POST /api/projetos/{slug}/cenarios/{nome}/vistas[/estimar]` (receita `vistas_cenario`, `image.edit` escolhido, portão); a criação de vídeo nunca gera vista | `test_kit_vistas.py::test_l11_vistas_so_pela_rota` |
| L12 | **Produto na imagem e clipe conferido:** só tomadas com menção escrita (SPEC-017 `texto_na_imagem`) recebem as imagens do produto e a instrução de troca; `tNNN/conferir-texto` relê o quadro-chave e refaz até `max_tentativas` (padrão 2); `tNNN/conferir-texto-video` lê 1 quadro/s do clipe antes de `tNNN/ajustar`; reprovado → **parada `mencao_no_video`** e nenhuma outra etapa paga roda (contador = nº de tomadas já iniciadas); aviso na criação quando o provedor tem `preserva_fundo: true` e há texto fora da pessoa | `test_kit_imagem.py::test_l12_quadro_e_clipe_conferidos` |
| L12b | **Saída da parada `mencao_no_video`** (exigência 4 do 2º parecer). Mudanças em `engine.py`: `_parar(job_id, parada)` passa a receber uma `Parada` (tipo, motivo, dados, libera_em), da qual `TetoAtingido` é um caso; nova `ParadaPorConferencia(tipo="mencao_no_video", tomada, termos, tempos)` levantada pela conferência do clipe **depois** de gravar a tentativa reprovada; `condicao_continua` ganha o tipo: continua parado até uma ação do dono; nova `engine.liberar_parada(job, acao, por, motivo)`. Saídas: (a) **aprovar o clipe mesmo assim** — motivo obrigatório (SPEC-017 K19), limpa a parada, segue; (b) **refazer a tomada** — com estimativa, refaz `quadro-chave` → `conferir-texto` → `transformar` → `conferir-texto-video` só daquela tomada, limpa a parada e segue; (c) **trocar o modelo de vídeo da tomada** e refazer, idem; (d) **desistir** (rota existente). Teste: depois de (b), o trabalho continua e o contador de chamadas pagas sobe **só** pela tomada refeita; (a) sem motivo é recusado; tipo desconhecido continua parado | `test_kit_imagem.py::test_l12b_saidas_da_parada` |
| L13 | Mockup digital: molde gerado uma vez por IA (dublê pago, estimativa e portão) + capa composta → capa volta com diferença média < 8 níveis de cinza; evidência **`generativo`**, selo "molde gerado por IA; capa com pixels reais"; molde reaproveitado por outro produto digital do projeto sem nova chamada paga | `test_kit_mockup_ia.py::test_l13_molde_por_ia_mais_capa_real` |
| L14 | Ângulo físico por IA: `generativo`, portão sempre, conferência local de texto contra o mestre (💭 limiar 0,8, calibrar na PP1) e refação até `max_tentativas`; fotos reais do dono são o caminho padrão (Q3) | `test_kit_mockup_ia.py::test_l14_angulo_por_ia` |
| L15 | Nada pago sem trava e sem estimativa (molde, ângulos, vistas, voz, quadro com produto): `/estimar` sem gravar; teto 0 → parado sem tentativa; `gastos.autorizar` antes de cada chamada paga; teto por vídeo respeitado | `test_kit_mockup_ia.py::test_l15_trava_e_estimativa` |
| L16 | **Refazer menções depois de rodar:** `POST /mencoes` com etapa já rodada → 409 com a oferta "refazer as menções" e estimativa; `engine.refazer_mencoes(job, lista)` marca como desatualizado só `fala/trocar` → voz → encaixe → acabamento → conferência e as tomadas cujo `texto_na_imagem` contém termo **novo** (sem o `_downstream` genérico); contador de quadros pagos refeitos = nº de tomadas afetadas | `test_kit_api2.py::test_l16_raio_de_invalidacao` |
| L17 | Painel: aba "Padrões" com produto, chamadas, cenários, menções; tela do produto com selo por imagem; tela do trabalho com a lista de menções (transcrição inteira), o bloco "Kit usado" e a caixa de motivo; `npm run build` verde e passo "kit" no `web/e2e/fluxo.mjs` (só simulados, teto 0) | passeio com capturas |
| L18 | Provas pagas PP0–PP3 com teto escrito, gasto registrado, total ≤ US$ 0,30 | medição, a fazer com aviso |

---

## 4. Ficha de execução

### 4.1 Nível: CRÍTICO — gasta dinheiro (voz, quadro-chave, molde, ângulos, vistas) e decide o que vai falado e mostrado. Testes + juiz + time vermelho + aviso antes das provas.

### 4.2 Caminho do dado (sobre o da SPEC-017)

```
criação: rodizio.reservar (1ª escrita, ponto de salvamento) ─► kit.resolver (cenário/chamada do índice reservado) ─► aplicar_imagens (vistas, produto nas tomadas com menção, limite)
         ─► engine.create_job ─► padroes.gravar ─► [conflito na reserva: desfaz tudo e recomeça]
execução: mencoes/* ─► fala/trocar ─► voz/falar (pago; lote reaproveita) ─► voz/encaixar ─► final/voz
          tNNN/quadro-chave (pago) ─► tNNN/conferir-texto ─► tNNN/transformar (pago) ─► tNNN/conferir-texto-video (reprova = parada)
          ─► final/montar ─► final/voz ─► acabamento ─► final/cartela ─► final/conferir-mencoes (SPEC-017)
```

### 4.3 Partes e arquivos

| Parte | O que | Arquivos | Depende de |
|---|---|---|---|
| V Voz | troca do texto, cadeia da fala, lote | `fabrica/mencoes.py` (função `trocar`), `fabrica/recipes.py` (cadeia), `tests/test_kit_voz.py` | SPEC-017 |
| R Rodízio | reserva antes, conflito refaz tudo | `fabrica/rodizio.py` (novo), `fabrica/db.py` (`rodizio_registro`), `fabrica/kit.py`, `fabrica/api.py` (laço de criação), `tests/test_kit_rodizio.py` | SPEC-017 |
| I Imagem | produto no quadro-chave, conferência do clipe, parada | `fabrica/engine.py` (Parada, `liberar_parada`, `refazer_mencoes`), `fabrica/recipes.py`, `tests/test_kit_imagem.py` | V (recipes.py em sequência) |
| M Mockup e ângulos | molde por IA, ângulos, receita `ficha_produto` | `fabrica/produtos.py`, `fabrica/media/mockup.py`, `tests/test_kit_mockup_ia.py` | SPEC-017 |
| C Vistas | rota, receita, lado, limite | `fabrica/ficha.py` (função de lado), `fabrica/padroes.py`, `tests/test_kit_vistas.py` | SPEC-017 |
| P Painel | telas | `web/src/telas/*` | todas |
| H Provas | PP0–PP3 | `dados/` | todas; aviso |

`recipes.py`: V antes de I (mesmo arquivo, em sequência). R, M e C em paralelo com V.

### 4.4 Tempo e custo: 💭 4 a 6 dias. **Custo máximo: US$ 0,30** (provas).

### 4.5 Juiz e referências: juiz novo + time vermelho; abre `dados/insumos/prova18/mockups_lado_a_lado.jpg` (molde por IA + capa × molde por código × mockup profissional de referência), `produto_lado_a_lado.jpg` (mestre × ângulos, 100%), `quadro_produto.jpg` (original × quadro-chave). Sem elas, "fidelidade do produto" e "qualidade do mockup" saem não avaliadas.

### 4.6 Provas pagas (a fazer com aviso ao fundador)

Todas com **produto de demonstração criado pela fábrica** (autorizado pelo dono), pelo motor (estimativa → trava → custo na tentativa), `teto_por_video_usd` = teto da prova. Conta sem crédito → prova aberta e anotada.

| Prova | O que | 💭 Estimado | Teto |
|---|---|---|---|
| PP0 | 1 molde por IA (mão com celular de tela verde) + capa do produto de demonstração; comparar com o molde por código | US$ 0,034 | US$ 0,04 |
| PP1 | 2 ângulos do produto físico de demonstração + conferência local de texto | 2 × 0,0336 = US$ 0,067 | US$ 0,08 |
| PP2 | 1 quadro-chave da `modelar` com produto + cenário (vistas) + roupa do kit; confere também o mapeamento de lado (L10) | US$ 0,05–0,09 | US$ 0,12 |
| PP3 | troca de fala de 20 s com `elevenlabs-voz` | 280 × 0,08/1.000 = US$ 0,022 | US$ 0,04 |
| **Total** | | **≈ US$ 0,17–0,21** | **US$ 0,28** |

---

## 5. Decisões

| # | Escolha | Alternativa descartada | Nota |
|---|---|---|---|
| E1 | Fala trocada = voz do projeto relendo o texto trocado, com o encaixe da `dublar` | bipe/silêncio 25; clonar a voz original 0 | 85 |
| E2 | Mockup digital: molde por IA uma vez + capa real (`generativo`) | só molde por código 60; tudo por IA 30 | 88 |
| E3 | Rodízio com sequência **reservada antes** de escolher; conflito refaz a criação inteira | reservar no fim e repetir só o insert (descasa vídeo e registro — BL2) 20; recalcular dentro do ponto de salvamento 60 | 88 |
| E4 | CTA desacoplada do cenário (fórmula de L6) | sequências separadas (andam juntas) 55 | 85 |
| E5 | Clipe conferido por tomada; reprovado = parada com quatro saídas | só no fim 35 | 85 |
| E6 | Parada generalizada (`Parada`), teto como um caso | tipo novo só para menção, código duplicado 50 | 85 |
| E7 | Lote: voz paga uma vez; versão adiantada espera | pagar N vezes 30 | 85 |
| E8 | Regra de lado única, com queda para `frente` | tabela própria do cenário 45 | 80 |

---

## 6. Portões

`pytest tests/test_kit_voz.py tests/test_kit_rodizio.py tests/test_kit_imagem.py tests/test_kit_mockup_ia.py tests/test_kit_vistas.py tests/test_kit_api2.py` (L1–L16) verdes; testes da SPEC-016 e da SPEC-017 verdes; suíte inteira e `ruff`; `npm run build` e passeio (L17); juiz ≥ 90 e time vermelho sem bloqueador; aviso registrado antes das provas.

---

## 7. O que o estado da arte faz e o que copiamos

| Referência | O que faz | O que trazemos | O que rejeitamos | Como conferir |
|---|---|---|---|---|
| **Higgsfield Product-to-Video** — https://higgsfield.ai/blog/Turn-Your-Sketch-Into-a-Cinema | anúncio a partir da imagem do produto, "Product Placement" | produto como imagem de referência | raspar a página; fidelidade não confirmada | abrir a página |
| **Arcads** — https://intercom.help/arcads/en/articles/13281882-how-to-show-a-product-in-a-video | imagem do ator com o produto antes do vídeo | quadro-chave aprovado antes do vídeo | um ator por produto | abrir o artigo |
| **HeyGen Product Placement** — https://community.heygen.com/public/resources/product-placement-create-avatars-including-products | produto + avatar em variações | variações para escolher | preencher pelo site | abrir a página |
| **Qwen-Image-Edit-2509** — https://huggingface.co/Qwen/Qwen-Image-Edit-2509 | editor aberto multi-imagem, "pessoa + produto" | candidato aberto para quadro-chave e molde, com placa alugada | campeão agora (não medido) | cartão do modelo |
| **Photoroom (R5)** — https://photoroom.com/blog/top-editing-image-models-maintain-product-details-only-28-of-the-time | ~29% de acerto total | rótulo com pixels reais | confiar no modelo para o rótulo | artigo |

---

## 8. O que fica de fora

Lip-sync da fala trocada (a boca segue o original); clonar a voz do original (proibido); apagar texto/logo do vídeo por pintura (licença não confirmada); logo sem letras (juiz por visão, SPEC-008); produto acompanhando o movimento quadro a quadro (sem campeão de vídeo); reaproveitar voz fora do mesmo lote (SPEC-009); separar voz e música (SPEC-005/006); CTA por idioma (SPEC-005); roupas do guarda-roupa com imagens (SPEC-004); provedor de placa alugada (SPEC-003).
