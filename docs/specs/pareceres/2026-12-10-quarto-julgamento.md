# Parecer do juiz independente — quarto julgamento (2026-12-10)

SPECs 005, 006, 007, 008, 014 e 015, depois do commit `11ee85e` ("consertos do 3º parecer e do time vermelho 3"). A régua é a mesma do terceiro parecer (`2026-12-10-terceiro-julgamento.md`). Só leitura. Rodei **um** arquivo de teste: `tests/test_parecer3.py`, com **15 de 15 verdes**. `tests/test_vermelho3.py` (27 testes) não foi rodado por mim; vale o "512 passaram" informado pelo coordenador. `git status` está limpo.

Legenda: **[TEXTO]** · **[CÓDIGO]** · **[PROVA]** · **[FUNDADOR]**.

## O que conferi no código

- `tests/test_parecer3.py` existe e cobre o que as respostas dizem:
  - V7 da 005: tradução e voz com 1 chamada cada, custo igual, só `voz/encaixar` com 2 tentativas.
  - Z10 da 007.
  - E10 da 006.
  - F9 da 014: 9 casos + o da borda.
  - J7 da 008: pelo `worst_evidence(summarize())`.
  - Ajuda de `aprovar_sozinho`.
- `whisper_local._carregar` traduz qualquer falha de carga para um `ProviderError` em português, com o que fazer. O cache em memória só guarda o modelo quando ele carrega.
- `_texto_comum.decidir_parecer` está como descrito:
  - a nota que decide é o mínimo entre a média dos critérios e os críticos ("mesma pessoa", "dentes");
  - os nomes dos critérios são impostos pela posição em `validar_parecer`, então o modelo não escapa do piso trocando o nome.
- `engine.motivo_para_nao_seguir_sozinho` é chamado ao criar (linha 132) e antes de chamar o vídeo (linha 442). Recusa nos casos abaixo, sempre que nenhum humano aprova o quadro:
  - limiar abaixo do padrão;
  - juiz de teste com vídeo de verdade;
  - só `rosto` com vídeo pago;
  - vídeo pago com `JUIZ_LIBERADO_PARA_SEGUIR_SOZINHO = False` (linha 146).
- `dados/insumos/e2e-fotos5/` existe, com as 4 capturas do juiz citadas.
- `TAREFAS-DO-AMANDUS.md` tem as duas tarefas que a 005, a 006 e a 014 dizem depender dele:
  - "Gravar 2 clipes seus … falando em português" (linha 201);
  - "Ver os dois primeiros vídeos … e ouvir os efeitos" (linha 161).
- O teto por vídeo existe como proposta nas SPEC-009/016 (`teto_por_video_usd`). No código não existe; a SPEC-007 diz isso.

---

## SPEC-005 · Voz e idiomas — 87 → **91 · APROVADA**

Os 5 itens do 3º parecer estão no corpo do texto e são verdade no código e nos testes.

**Aberto, não impede 90:** V6 com fala humana. O que a SPEC entrega (encaixe, uma chamada de voz, tempos finais) está provado com chamada paga. A fala humana mexe na transcrição, que é assunto da 006, e está declarada com franqueza, com a tarefa do fundador registrada.

---

## SPEC-006 · Transcrição e legendas — 85 → **88 · reprovada (sem bloqueador)**

Itens 1, 2, 3 e 5 resolvidos e verdadeiros:
- E10 com código e teste;
- data dos testes atualizada;
- E4 reescrito para "sem áudio", e "áudio sem fala" passou para Riscos;
- E8 diz no próprio critério que não está cumprido.

**Falta:**
1. **[PROVA + FUNDADOR] — impede 90.** A promessa da SPEC é legendar os vídeos *dele*, que são em português. Os dois critérios de qualidade com fala humana (E8 e E11) estão sem nenhuma medida válida, e esta SPEC não tem outra prova de qualidade.
   - **Menor prova que destrava (grátis, local, ~5 min):**
     - os 2 clipes da tarefa da linha 201;
     - o fundador escreve (ou confirma, palavra por palavra) o que disse;
     - `fabrica legendar` com o `small`;
     - contar os erros a cada 100 palavras e olhar 3 quadros.
   - Fecha E7, E8 e E11 de uma vez.
2. **[TEXTO]** O cabeçalho ainda diz só "implementada (parte 1)". Listar E7 parcial, E8 não cumprido e E11 aberto, como já fazem a 005 e a 007.

---

## SPEC-007 · Roteiro e criar do zero — 84 → **90 · APROVADA**

Os itens 1, 2, 4 e 5 estão no corpo e são verdade:
- Z9 saiu para a SPEC-009, com "hoje só existe o teto geral" escrito com todas as letras;
- Z10 tem teste;
- o risco da estimativa 28× acima está escrito;
- o cabeçalho lista as pendências.

**Aberto, não impede 90:** a prova paga com portões e com fonte (até US$ 0,20). A ordem "voz depois das imagens" e o caminho "com fonte" estão testados com falsos pelo mesmo motor. Cada peça real (whisper, `openai-roteiro`, `openai-imagem`, voz) já rodou paga. O Z8 foi cumprido pela prova antiga, e a SPEC diz que ela é anterior à regra nova. Manter declarado até rodar.

---

## SPEC-008 · Juiz automático — 78 → **87 · reprovada (sem bloqueador)**

**O bloqueador B1 caiu de fato.** O time vermelho 3 (`docs/specs/pareceres/2026-12-10-time-vermelho-3.md`) foi independente e mirou nesta SPEC:
- `aprovar_sozinho`, nota do juiz, reserva, laço de refação, juiz simulado;
- 8 achados, todos com conserto e teste em `tests/test_vermelho3.py`;
- conferi no código os dois que importam aqui: V1 (recusa de "seguir sem me esperar") e V2 (nota que decide calculada pelo código).

Mas a SPEC **ainda diz o contrário**, e uma SPEC que se desmente não aprova.

**Falta, tudo [TEXTO]:**
1. **Cabeçalho** diz "NÃO aprovada: falta o time vermelho … agendado". Redação certa:

   > "Estado: implementada; time vermelho 3 feito em 2026-12-10 (8 achados, consertados com teste); limiares não calibrados com o fundador; 'seguir sem me esperar' recusado para vídeo pago (`JUIZ_LIBERADO_PARA_SEGUIR_SOZINHO = False`)".

2. **Seção "Time vermelho"** diz "Nenhum time vermelho foi feito … agendado para depois da ficha completa". Isso contradiz os Riscos e o item 6 da própria SPEC, que citam o time vermelho 3 (V1, V2). Trocar por:

   > "Feito em 2026-12-10 por agente independente, só leitura (`docs/specs/pareceres/2026-12-10-time-vermelho-3.md`). Achados que tocam esta SPEC: V1 (alto: seguir sem humano com juiz simulado ou limiar 0 → `engine.motivo_para_nao_seguir_sozinho`, ao criar e antes de chamar o vídeo) e V2 (médio: nota livre do modelo decidia → `decidir_parecer`, mínimo entre a média e os críticos 'mesma pessoa' e 'dentes'); mais o `limiar_rosto = 0` que sumia. Testes: `tests/test_vermelho3.py::test_v1_*`, `test_v2_*`, `test_limiar_zero_explicito_nao_some`. Não furou: o laço além de `max_tentativas`, a cobrança dupla, a estimativa abaixo do pior caso e o motivo do juiz voltando para o juiz."

   Na tabela de respostas, trocar "B1 … Aberto" por "Resolvido".
3. **Resultado** ainda diz que, com "seguir sem me esperar", o quadro "segue direto para o vídeo". Hoje isso só vale para vídeo grátis ou de teste: com vídeo pago, a fábrica recusa ao criar. Escrever isso.
4. **Resposta ao item 5** diz que a recusa de `aprovar_sozinho` com `juiz=rosto` "não foi feita". Ela foi feita (`engine.py`, ramo "o juiz 'rosto' só compara o rosto … não libera um vídeo pago"). Corrigir.
5. **Conferência:** todas as provas pagas (6,8 / 6,6 / 7,6 / 6,6 → 7,4) foram decididas pela **nota do modelo**, antes de `decidir_parecer`.
   - Pela regra nova, a tentativa 2 do `job_ced28a89fc61` daria 7,0: média 7,4, dentes 7,0, aprovada no limite.
   - Declarar que a regra nova nunca rodou numa chamada paga.
6. **Orçamento:** o gasto somado (US$ 0,4681) passou do teto escrito no topo (US$ 0,40), e está declarado. Falta dizer se o fundador foi avisado antes da 3ª prova. Se não foi, escrever isso e registrar um teto novo antes da próxima.
7. **Condição explícita:** aprovar esta SPEC **não** libera `JUIZ_LIBERADO_PARA_SEGUIR_SOZINHO = True`. A troca é ligar o nível CRÍTICO e exige:
   - calibração do limiar com o fundador;
   - aviso ao fundador e decisão dele registrada em `TAREFAS-DO-AMANDUS.md`.

   A SPEC deve dizer isso. Hoje a constante "aponta a SPEC-008", e isso dá a entender que basta a SPEC ser aprovada.

Com os 7 itens de texto, a nota sobe para cerca de 92.

---

## SPEC-014 · Câmeras e som — 80 → **89 · reprovada (sem bloqueador, só texto)**

Itens 1, 2, 3, 4 e 6 resolvidos e verdadeiros:
- F11 agora é 📊, com a etapa refeita na semente 0 e contada no `planos` real;
- F9 tem teste;
- a legenda do 🧮 foi corrigida;
- a regra de cortes está descrita.

**Falta:**
1. **[TEXTO]** A resposta ao item 7 diz "Não achei tarefa específica" para ouvir os efeitos. Ela existe: `TAREFAS-DO-AMANDUS.md`, linha 161 ("ouvir os efeitos"; item 3, `job_b9236a081c5f`). Corrigir e citar.
2. **[TEXTO]** O cabeçalho diz "NORMAL (não gasta dinheiro …)", mas o item 6 oferece `efeitos_ia` e `trilha_descricao`, que são pagos. Escrever "NORMAL; opções pagas opcionais, desligadas por padrão, pela trava do teto".

**Abertos, não impedem 90:**
- **F10:** o critério escrito ("vídeo de 60 s … tempo registrado") foi cumprido com 77 s; a resolução 1080×1920 é exigência que a própria SPEC acrescentou e declarou parcial.
- **Ouvir os efeitos:** declarado, e a tarefa do fundador existe.

---

## SPEC-015 · Criar por referência — 84 → **86 · reprovada (sem bloqueador formal, mas com pendência de processo)**

Itens 1, 2 e 3 estão no corpo e são verdade:
- H10 reescrito, sem "ângulo/expressão";
- ajuda citada palavra por palavra (`recipes.py:731–734`);
- `variacao` e `rosto-original` descritos.

O item 4 virou "PAGO · CRÍTICO" e a própria SPEC diz que **não há time vermelho**.

**Falta:**
1. **[TEXTO] — impede 90 enquanto a SPEC disser "sem time vermelho".** O time vermelho do núcleo (achados 1 a 10, resumidos no `ESTADO.md` e testados em `tests/test_revisao_nucleo.py`) atacou justamente as superfícies de dinheiro e de terceiros desta SPEC:
   - `referencias_por_papel` vindo do cliente é recusado em `/api/trabalhos` e em `/api/trabalhos/estimar` (linhas 269–277);
   - estimativa pelo pior caso;
   - procedência antes de mandar para fora.

   Registrar isso numa seção "Time vermelho" com a referência. O que ele **não** cobriu são as versões e a `variacao`: são trabalhos separados, cada um pela trava, então o risco é baixo. Dizer isso. Se o coordenador preferir, um time vermelho curto só sobre `versoes`/`lote`/`variacao` resolve de vez.
2. **[TEXTO ou PROVA] — H10 impede 90 do jeito que está escrito.** O aceite exige que a diferença fique "visível", e ninguém mediu. Duas saídas:
   - **(a) PROVA paga, ~US$ 0,12, com aviso ao fundador:** 2 versões de 1 tomada com `openai-quadro`, olhadas lado a lado. É a menor prova que destrava.
   - **(b) TEXTO:** dividir em H10a (a variação chega ao pedido; cumprido, `test_versoes_ganham_variacao_que_chega_ao_quadro_chave`) e H10b ("visível"; lacuna declarada). O padrão já é 1 versão e a ajuda do campo avisa que pode sair sutil.

   Qualquer uma basta.

**Abertos, não impedem 90 se seguirem declarados:**
- H6 e H8 parciais;
- H7 parcial (o motivo de adiar está escrito);
- licença do Mixkit não conferida, com a regra de não publicar.

---

## Tabela-resumo

| SPEC | 3º parecer | 4º parecer | Veredito | Bloqueador | O que falta |
|---|---|---|---|---|---|
| 005 | 87 | **91** | **aprovada** | — | — (V6 declarado, depende do fundador) |
| 006 | 85 | **88** | reprovada | — | PROVA+FUNDADOR: 2 clipes em português + transcrição escrita por ele (grátis); TEXTO: cabeçalho |
| 007 | 84 | **90** | **aprovada** | — | — (prova paga declarada como aberta) |
| 008 | 78 | **87** | reprovada | B1 resolvido no fato | 7 itens de TEXTO (a SPEC ainda diz "sem time vermelho") |
| 014 | 80 | **89** | reprovada | — | 2 itens de TEXTO (tarefa de ouvir existe; nível com opções pagas) |
| 015 | 84 | **86** | reprovada | — | TEXTO: registrar o time vermelho do núcleo; H10 dividido (texto) ou prova de ~US$ 0,12 |
