# Parecer do juiz independente — quinto julgamento (2026-12-10)

SPECs 006, 008, 014 e 015, depois das "Respostas ao quarto parecer". A régua é a mesma (`2026-12-10-quarto-julgamento.md`).

O trabalho foi só de leitura: não rodei testes, porque há outro agente construindo. A árvore de trabalho tem mudanças **sem commit** (`git status`: as SPECs, `_texto_comum.py`, `engine.py`, `gastos.py`, `test_vermelho3.py` e outros). Julguei o que está no disco agora.

---

## SPEC-006 · Transcrição e legendas — 88 → **88 · reprovada (sem bloqueador)**

O item 2 (cabeçalho) foi feito. Agora o cabeçalho lista E7 parcial, E8 não cumprido, E11 aberto e a menor prova que destrava.

O item 1 continua aberto e **continua impedindo 90**, pelo mesmo motivo do quarto parecer: a SPEC promete legendar os vídeos do fundador, que são em português, e não há nenhuma medida válida de acerto com fala humana em português.

**Exigências que restam:**
1. **[PROVA + FUNDADOR]** Os 2 clipes da tarefa "Gravar 2 clipes seus de 10 a 15 segundos, falando em português".
   - O texto falado é escrito ou confirmado pelo fundador, palavra por palavra.
   - Rodar `fabrica legendar` com o `small`.
   - Na Conferência, registrar:
     - erros a cada 100 palavras, por clipe e somados (E8/E11: no máximo 3);
     - 3 quadros olhados (E7);
     - tempo de transcrição (E9).
   - É grátis, local e não depende de crédito em serviço nenhum.

---

## SPEC-008 · Juiz automático — 87 → **89 · reprovada (sem bloqueador, só texto)**

Os 7 itens do quarto parecer foram feitos:
- cabeçalho;
- seção "Time vermelho" com a redação pedida e B1 marcado como resolvido;
- Resultado ("só segue sozinho com vídeo grátis ou de teste");
- recusa do `rosto` reconhecida;
- aviso de que as provas são anteriores à regra;
- orçamento e o desvio de registro;
- a constante não se liga só com a aprovação desta SPEC.

**Conferi a regra em vigor no código** (`fabrica/providers/_texto_comum.py`, `decidir_parecer`, chamada na linha 799 com `dados["nota"]`):
- a nota é o mínimo entre a média dos critérios, os críticos ("mesma pessoa", "dentes") e a nota geral do modelo;
- crítico abaixo do limiar reprova;
- não crítico abaixo do piso (limiar − `FOLGA_DO_PISO` = 2,0) reprova;
- `aprovado = nota >= limiar and not reprovados`.

Os dois testes citados existem e dizem o que a SPEC diz:
- `tests/test_vermelho3.py::test_v2_a_nota_geral_do_modelo_so_pode_baixar`: geral 3 com critérios 8 reprova; geral 10 com critérios 7 dá 7, e não 10;
- `::test_criterio_muito_abaixo_do_minimo_reprova_mesmo_com_media_boa`: boca 4,2 reprova com "piso 5"; 5,5 passa.

Refiz à mão os recálculos da linha 80, e eles estão certos:
- `job_8bad3cf31bd4` t1: mínimo(6,9; 8,2; 6,8) = 6,8, boca 4,8 abaixo do piso → reprovada;
- `job_ced28a89fc61` t1: mínimo(7,2; 8,8; 7,4; 6,6) = 6,6, boca 4,2 abaixo do piso → reprovada;
- `job_ced28a89fc61` t2: mínimo(7,4; 8,5; 7,0; 7,4) = 7,0, nenhum abaixo do piso → aprovada no limite.

**Exigências que restam:**
1. **[TEXTO] Item 6 de "O que entra" se contradiz sobre o número que decide.** O mesmo parágrafo diz que a nota geral do modelo "entra no mínimo (só pode baixar)" e, no fim, que ela "fica gravada como `nota_modelo`, **só para consulta**". Isso não é mais verdade: ela decide quando é a menor. Trocar a última frase por:

   > "A nota geral do modelo fica gravada à parte como `nota_modelo` e entra no mínimo: só pode baixar a decisão."

   **[CÓDIGO, comentário]** A docstring de `JuizComum` (`_texto_comum.py`, logo depois de `decidir_parecer`) repete o "só para consulta": corrigir junto.
2. **[TEXTO] A tabela da Conferência (linhas 72–75) e a resposta ao item 5 ainda chamam de "regra nova" a regra que já foi substituída.**
   - A coluna "Nota pela regra nova" e a linha "tentativa 1 → 7,2 **aprovada** … pela regra nova não haveria refação" descrevem a regra do primeiro conserto (só média e críticos), que **não está mais em vigor**. Quem lê a tabela antes do parágrafo da linha 80 sai com a conclusão errada.
   - Conserto mínimo: renomear a coluna para "Nota pela regra do 1º conserto (substituída)" e acrescentar uma coluna "Pela regra em vigor" (6,8 reprovada · 6,6 reprovada · 7,0 aprovada).
   - Na tabela "Resposta ao quarto parecer", item 5, acrescentar: "a regra foi endurecida depois; pela regra em vigor a tentativa 1 é reprovada (6,6, boca abaixo do piso)".
3. **[TEXTO + commit] A seção "Time vermelho" atribui ao commit `11ee85e` uma suíte que não incluiu a regra em vigor.** Ela diz que "depois dos consertos, a suíte inteira deu 512 passaram … no commit `11ee85e`".
   - O endurecimento (nota geral no mínimo, `FOLGA_DO_PISO`) e os dois testes novos **não estão nesse commit**: `git diff` mostra `_texto_comum.py` e `test_vermelho3.py` modificados, e `test_criterio_muito_abaixo…` não existe em `11ee85e`.
   - Escrever que o piso e a nota geral no mínimo vieram depois de `11ee85e`. Fazer o commit só com `ruff` e a suíte verdes e citar o novo commit.

Com os 3 itens, a nota sobe para cerca de 92. A folga de 2 pontos e o limiar 7 estão declarados como 💭: isso basta. A regra em vigor ainda não rodou numa chamada paga, e isso está declarado e não impede 90.

---

## SPEC-014 · Câmeras e som — 89 → **91 · APROVADA**

Os dois itens de texto estão no corpo e são verdade:
- o cabeçalho diz "NORMAL; opções pagas opcionais (`efeitos_ia` e `trilha_descricao`), desligadas por padrão, pela trava do teto";
- a resposta cita a tarefa de ouvir os efeitos que existe em `TAREFAS-DO-AMANDUS.md` (abrir `dados/saidas/job_b9236a081c5f/v0/video.mp4` com som).

O F10 passou a cumprido pelo critério escrito, com 1080×1920 como lacuna declarada na Conferência (linha 80).

Abertos e declarados, não impedem: ouvir os efeitos e a trilha (fundador); F7 parcial; seguir o rosto.

---

## SPEC-015 · Criar por referência — 86 → **90 · APROVADA**

Os dois itens foram feitos.

**Seção "Time vermelho" (linhas 83–91)**, verdadeira:
- o teste do núcleo citado existe (`test_api_recusa_ids_de_artefato_mandados_direto_pelo_cliente`, `tests/test_revisao_nucleo.py` 266–282, as duas rotas, com `referencias_por_papel`);
- o time vermelho 3 cobriu as várias imagens do personagem e a procedência (V3);
- diz com franqueza que versões, `lote` e `variacao` não foram atacadas.

A anotação nova é honesta e correta: a `variacao` mandada pelo cliente vai como texto livre (a API só preenche quando ela vem vazia, `api.py:1133`), igual à `instrucao`. Não mexe em dinheiro nem em procedência.

**H10 dividido:**
- H10a, a variação chega ao pedido, tem teste citado que existe;
- H10b, a diferença ser visível, é lacuna declarada, com a menor prova (~US$ 0,12) e o motivo de não ter rodado (conta da OpenAI sem crédito, tarefa registrada).

Com o padrão de 1 versão e o aviso na ajuda do campo, isso basta.

**Recomendações (não impedem a aprovação):**
- rodar o H10b quando houver crédito, com aviso ao fundador;
- fazer o time vermelho curto sobre `versoes`/`lote`/`variacao` antes de o painel oferecer várias versões como padrão.

---

## Tabela-resumo

| SPEC | 4º | 5º | Veredito | Bloqueador | Exigências que restam |
|---|---|---|---|---|---|
| 006 | 88 | **88** | reprovada | — | 1. PROVA + FUNDADOR: 2 clipes em português, texto confirmado por ele, erros a cada 100 palavras ≤ 3 (grátis, local) |
| 008 | 87 | **89** | reprovada | — | 1. TEXTO: item 6 "só para consulta" (e a docstring); 2. TEXTO: a tabela da Conferência e a resposta 5 com a regra substituída; 3. TEXTO + commit: suíte e commit da regra em vigor |
| 014 | 89 | **91** | **aprovada** | — | — |
| 015 | 86 | **90** | **aprovada** | — | — (recomendações: H10b quando houver crédito; time vermelho curto sobre versões) |
