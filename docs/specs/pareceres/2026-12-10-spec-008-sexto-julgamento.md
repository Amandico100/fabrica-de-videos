# SPEC-008 · Juiz automático do quadro-chave: sexto julgamento (2026-12-10)

Juiz novo e independente, só leitura (escreveu apenas este arquivo). Régua: `docs/PROTOCOLO.md` §3 (aprova com 90 ou mais; bloqueador é o que muda vídeo, custo, dados ou segurança). Não reabri o que os pareceres anteriores já deram como resolvido; não achei prova nova contra eles.

## VEREDITO

**Aprovada, 91/100.** Os três consertos de texto pedidos no quinto julgamento estão feitos e corretos. Refiz à mão os três recálculos e eles batem com o código e com os testes. Sobrou uma frase que afirma um pouco mais do que aconteceu na conferência do commit `34c6fe2` (pendência 1) e três detalhes de texto. Nenhum deles muda vídeo, custo, dados ou segurança.

Lembrete que a própria SPEC já traz (linha 7): aprovar a SPEC **não** libera trocar `JUIZ_LIBERADO_PARA_SEGUIR_SOZINHO` para verdadeiro.

## BLOQUEADORES

Nenhum.

## PENDÊNCIAS

1. **[TEXTO] A seção "Time vermelho" diz um pouco mais do que a conferência mostrou.** A linha 142 diz que o endurecimento "entrou no commit seguinte, feito com `ruff` e a suíte inteira verdes de novo". A mensagem do `34c6fe2` diz outra coisa: "suíte inteira 534 passaram, 1 pulado, 1 falhou (536 coletados); a falha foi consertada e os dois arquivos afetados rodaram de novo verdes (30 passaram). ruff sem erros". Ou seja, a suíte inteira **não** rodou verde numa única passada depois do conserto: rodaram de novo só os dois arquivos afetados. Trocar por:
   > "entrou no commit `34c6fe2`: `ruff` sem erros; suíte inteira com 536 coletados, 534 passaram, 1 pulado e 1 falha; a falha foi consertada e os dois arquivos afetados rodaram de novo verdes (30 passaram), sem rodar a suíte inteira outra vez."

   Quem dá o número também precisa citar o commit pelo nome, em vez de "o commit seguinte".
2. **[TEXTO] O cabeçalho (linha 3) está velho.** Ele ainda diz "reprovada no quarto julgamento (2026-12-10), nota 87". Depois veio o quinto (89, só texto) e agora este. Atualizar o estado.
3. **[TEXTO] Falta a "Resposta ao quinto parecer".** Os consertos foram feitos, mas não há tabela item → o que mudou, como existe para o 3º e o 4º (linhas 152–180). Só rastreio, não muda conteúdo.
4. **[CÓDIGO, só comentário e texto] Duas frases do código vão envelhecer:**
   - `fabrica/providers/_texto_comum.py:826-827` diz que quem aprova é o código, pela "nota calculada dos critérios ≥ limiar". Isso está incompleto: falta dizer que a nota geral do modelo também entra no mínimo e que existe o piso.
   - `fabrica/engine.py:248`: a mensagem que chega ao fundador diz "SPEC-008 em revisão". Depois desta aprovação, o certo é "o juiz ainda não foi calibrado com você".

   Nenhuma das duas muda o comportamento.

## EVIDÊNCIA

### (a) Os três consertos

**Conserto 1: "só para consulta"**
- `grep "só para consulta|regra nova"` na SPEC e em `_texto_comum.py` não encontrou nada.
- Item 6 (SPEC, linha 29): diz que a nota que decide é a menor entre a média, os críticos ("mesma pessoa" e "dentes") e a nota geral do modelo, e que a geral só pode baixar. Diz também que nenhum critério pode ficar abaixo do piso, que é a nota mínima menos 2 (`FOLGA_DO_PISO`). E fecha com: "A nota geral livre do modelo fica gravada como `nota_modelo` e **entra na decisão**: quando ela é a menor das três, é ela que vale." Correto.
- Docstring de `JuizComum` (`_texto_comum.py:660-665`): "a nota geral do modelo fica gravada e entra na decisão quando é a menor (só pode baixar a nota, nunca subir)". Correto.

**Conserto 2: tabela da Conferência e resposta ao item 5**
- A tabela (linhas 72–76) agora tem a coluna "Nota pelo 1º conserto (substituído)" e a coluna "Regra em vigor (🧮)".
- O aviso da linha 70 nomeia as duas regras. A resposta ao item 5 (linha 178) fala em "1º conserto (só média e críticos)" e "regra em vigor".

**Recálculo à mão da coluna "Regra em vigor"**

Regra: mínimo entre média, críticos e nota geral do modelo; nenhum não crítico abaixo do piso 7 − 2 = 5; crítico abaixo de 7 reprova.

| Prova | Média | Críticos | Geral | Mínimo | Piso | Decisão | SPEC |
|---|---|---|---|---|---|---|---|
| `8bad3cf31bd4` t1 | (8,2+7,4+4,8+7,3)/4 = 6,9 | pessoa 8,2 | 6,8 | **6,8** | boca 4,8 < 5 | reprovada | 6,8, reprovada ✔ |
| `ced28a89fc61` t1 | 35,8/5 = 7,16 → 7,2 | 8,8; dentes 7,4 | 6,6 | **6,6** | boca 4,2 < 5 | reprovada | 6,6, reprovada ✔ |
| `ced28a89fc61` t2 | 37,0/5 = 7,4 | 8,5; dentes 7,0 | 7,4 | **7,0** | nenhum < 5; dentes 7,0 não é < 7 | aprovada no limite | 7,0, aprovada ✔ |

- As médias foram conferidas com `python -c "print(round(...,1))"`, que deu `6.9 7.2 7.4`.
- A coluna do 1º conserto também confere: mín(6,9; 8,2) = 6,9; mín(7,2; 8,8; 7,4) = 7,2; mín(7,4; 8,5; 7,0) = 7,0.

**Conferência com o código** (`_texto_comum.py`):
- 622-656, `decidir_parecer`:
  - `partes = [media, *críticos]` mais `nota_modelo`, e `nota = min(partes)`;
  - `piso = limiar - FOLGA_DO_PISO` (619: 2.0);
  - crítico `< limiar` reprova; não crítico `< piso` reprova;
  - `aprovado = nota >= limiar and not reprovados`.
- 611: `PREFIXOS_CRITICOS = ("mesma pessoa", "dentes")`. Bate com o começo de `CRITERIO_QC_PESSOA` (496) e de `CRITERIO_QC_DENTES` (500).
- 800: `decidir_parecer(dados["por_criterio"], pedido["limiar"], dados["nota"])`, então a geral entra de fato.

**Conferência com os testes** (`tests/test_vermelho3.py`):
- 269-277: geral 3 com critérios 8 dá nota 3, reprovada; geral 10 com critérios 7 dá 7, aprovada (a geral não sobe a nota).
- 280-288: boca 4,2 com o resto 8 reprova com "piso 5" e "boca" no motivo; boca 5,5 passa.
- Rodei: `python -m uv run --extra bancada pytest -p no:cacheprovider -q tests/test_vermelho3.py -k "nota_geral or muito_abaixo"` deu `...  [100%]`. Os 3 passaram: o filtro pega também `test_v2_nota_geral_alta_com_criterios_zero_reprova`, linha 248.

**Conserto 3: commit da suíte de 512**
- A linha 142 agora diz que a suíte de 512 é do `11ee85e` e que o endurecimento e os dois testes vieram depois, fora daquela contagem. Correto.
- A frase sobre o commit seguinte ficou exagerada: ver a pendência 1.

### (b) O endurecimento está em commit

- `git log --oneline -3` mostra `34c6fe2` (regra do juiz endurecida), `11ee85e` e `9fb54ba`.
- `git show --stat 34c6fe2` inclui `fabrica/providers/_texto_comum.py` (41 linhas), `tests/test_vermelho3.py` (20) e `docs/specs/SPEC-008-juiz-automatico.md` (66).
- O diff de `test_vermelho3.py` nesse commit troca `test_v2_a_nota_que_decide_e_a_calculada_pelo_codigo` (que aceitava geral 3 com nota 8, aprovada) pelos dois testes novos.
- `git diff --stat HEAD -- docs/specs/SPEC-008-juiz-automatico.md fabrica tests` saiu vazio: a SPEC julgada é a do commit.
- Mensagem do commit: 536 coletados, 534 passaram, 1 pulado, 1 falhou, consertada, 2 arquivos rodados de novo (30 passaram), `ruff` sem erros.
- A SPEC afirma "suíte inteira verdes de novo", o que é um pouco mais do que isso (pendência 1). A mensagem não diz qual teste falhou.

### (c) Outras contradições entre a SPEC e o código

- **`JUIZ_LIBERADO_PARA_SEGUIR_SOZINHO = False`** (`engine.py:164`), com a recusa para vídeo pago em 245-250. Bate com o Resultado (linha 11), com Riscos (linha 65) e com a linha 7.
- **`CRITERIOS_QUADRO_CHAVE`** (504-511) tem 6 critérios: pessoa, pose, boca/expressão/olhar, dentes, pedido e defeitos. A remoção sem personagem ou sem pedido (717-721) bate com o item 6.
- **`AVISO_QUADRO_CHAVE`** (512-527) tem as três regras do item 6:
  - o que já é assim no original não é defeito;
  - cabelo, traços e corpo são do PERSONAGEM;
  - os dentes são a exceção.
- **`veredito` devolvido** (828-838) e `nota_modelo` gravada (809). Batem com a SPEC.
Não achei outra contradição. Só os comentários que vão envelhecer (pendência 4).

## MAIOR LACUNA

Fora do texto: a regra em vigor **nunca rodou numa chamada paga**, e a nota mínima 7 e a folga 2 são 💭. A SPEC declara isso honestamente (linhas 70 e 80). Isso não tira pontos agora, mas impede ligar o nível CRÍTICO.

## PRÓXIMA AÇÃO

Fazer as pendências 1 a 4 num conserto único de texto. Não precisa de novo julgamento: são só texto e comentários.

## CONFIANÇA

Alta para (a) e (c): li o código e rodei os testes citados. Média para (b): confio na mensagem do commit, não rodei a suíte (como pedido) e não sei qual teste falhou.

## NOTA

**91/100: aprovada.**
