# Parecer · SPEC-017 (kit do projeto: produto, chamada final, troca de menções, cenários, roupa) · 1º julgamento

**Juiz:** independente, só leitura (não vi quem escreveu). **Data:** 2026-12-10. **Arquivo julgado:** `docs/specs/SPEC-017-kit-do-projeto-produto-chamada-e-cenarios.md` (379 linhas).
**Regra usada:** `docs/PROTOCOLO.md` §1 (8 seções), §3 (presume reprovado, cita prova, refaz 3 números, bloqueador = muda vídeo/custo/dados/segurança).

## VEREDITO

**REPROVADA nesta rodada — nota 80/100, com 4 bloqueadores.** A SPEC é muito boa no encanamento: as 8 seções estão lá, "O que já medimos" confere com o código linha a linha, os critérios K1–K21 dá para testar sem rede, o rodízio é determinístico e registrado, dinheiro e evidência estão bem amarrados, e as partes para agentes em paralelo têm arquivos separados. O que falha é o miolo do pedido do dono: (1) a troca de produto/CTA de **vídeo de outra pessoa** — que é exatamente o caso dele — não funciona para vídeo minerado e a SPEC não leva essa decisão a ele; (2) a troca do produto na imagem é conferida só no quadro-chave, mas no modo de troca que preserva o fundo o produto antigo volta no vídeo; (3) o padrão de `fala.modo` muda o plano e o custo de projetos que já existem sem ninguém pedir; (4) o mockup do produto digital, desenhado pelo código, não tem régua de qualidade nem a alternativa "molde gerado uma vez por IA".

## BLOQUEADORES

**B1 — O caso principal do dono (vídeo de terceiro) é recusado, e a SPEC não diz isso no Resultado nem pergunta a ele.**
- Prova: vídeo minerado entra **sempre** como `referencia` (`docs/specs/SPEC-010-coleta-e-mineracao.md:19`). O motor recusa provedor externo quando a fonte é `referencia` (`fabrica/engine.py:462-469`). A própria SPEC decide recusar na criação qualquer plano com etapa externa nessa fonte (D15, §4.3(c) linha 180) e põe "vídeo de terceiros com voz/quadro de fora" em "fica de fora" (§8). Com o padrão `fala.modo = voz_do_projeto` (voz paga, externa) e quadro-chave pago, **todo** `modelar` de vídeo minerado com kit será recusado.
- Ao mesmo tempo o Resultado (§1) promete "todo vídeo novo sai com o produto, a chamada, o cenário e a roupa do projeto", e o fundador já foi informado de que "vídeo de terceiros entra como referência: modelamos o formato e trocamos pessoa, voz, cenário e texto" (`TAREFAS-DO-AMANDUS.md:234`). O pedido dele fala do produto e da CTA "de OUTRA pessoa".
- Por que é bloqueador: muda o vídeo entregue (para o caso dele, nenhum). É decisão de negócio/risco (PROTOCOLO §10/§12), não técnica; a SPEC não pode resolvê-la sozinha, mas tem de apresentá-la.

**B2 — No modo de troca que preserva o fundo, o produto antigo volta no vídeo; a SPEC só confere o quadro-chave.**
- Prova: a pesquisa interna diz que no Wan-Animate "no modo Replace … o fundo do vídeo é preservado" (`docs/pesquisa/R5-ficha-personagem-imagem.md:274`). Na `modelar`, o clipe final de cada tomada vem de `tNNN/transformar` (`Cap.REPLACE_CHARACTER`, entradas `video` + `quadro`, `fabrica/recipes.py:442-451`). K17 confere só `tNNN/conferir-texto` **do quadro-chave**; o vídeo gerado só é lido em `final/conferir-mencoes`, depois de pago o vídeo de todas as tomadas.
- Efeito: embalagem/tela do original pode reaparecer no clipe; a trava final pega (bom), mas só depois do gasto mais caro, e o fundador recebe um portão sem conserto possível.
- Por que é bloqueador: muda custo (GPU de vídeo gasto à toa) e o vídeo entregue (produto alheio no fundo).

**B3 — O padrão de `fala.modo` muda o plano e o custo de projetos que já existem, e contradiz o K11.**
- Prova: §4.3(c) linha 157: `fala.modo = voz_do_projeto` "(padrão quando há voz no projeto)". Os padrões da SPEC-016 já têm `voz.provedor`/`voz.id` (`fabrica/padroes.py:83-85`). Logo, um projeto da SPEC-016 com voz salva e **sem nenhum campo do kit** passa a ganhar, no `modelar`, a cadeia de menções, um portão de texto e uma voz paga por vídeo. O K11 exige "projeto sem kit gera o mesmo plano de hoje", mas a SPEC não define o que é "sem kit".
- Por que é bloqueador: muda custo por vídeo (🧮 até US$ 0,067/min com ElevenLabs) sem pedido.

**B4 — Mockup do produto digital: sem alternativa de qualidade e sem régua visual.**
- Prova: D3 e §4.3(a) linha 140: mockups por "perspectiva da capa sobre 4 moldes **desenhados pelo próprio código** (livro com lombada, celular, dois ângulos de 3/4)". A única alternativa citada em D3 é "gerar todos os ângulos por IA". Falta a alternativa que a própria SPEC já usa para `produto:na_mao` (linha 141): **gerar uma vez por IA a cena/molde com uma superfície verde e compor a capa real em cima**. É custo de uma vez por projeto, que o CLAUDE.md permite ("custo de uma vez por projeto (ficha, mockup do produto) … pode ser gasto"). K3 mede só a fidelidade dos pixels (< 8 níveis de cinza), não se o mockup parece profissional; §4.7 não traz referência visual de mockup que o juiz abra.
- Por que é bloqueador: o mockup entra na cartela de todo vídeo e nos quadros-chave com produto: muda o vídeo entregue, e a régua do dono é "sem cara de amador".

## PENDÊNCIAS (não travam; anotar e corrigir junto)

- P1 — Limite total de imagens por quadro-chave: com personagem (até `max_refs`), cenário (até 2), produto (mestre + `na_mao`), roupa e expressão, pode passar do limite do provedor (Gemini `max_imagens: 14`, `catalogo/modelos.yaml:343`; OpenAI menor). A SPEC limita só o cenário (K10). Definir a ordem de corte.
- P2 — D13 cria uma tabela de lado própria, mas o significado de `lado` ainda é 💭 ("qual lado é qual fica para conferir", `fabrica/media/enquadramento.py:26-29`) e a ficha já escolhe vista por lado em `ficha.referencias_do_quadro` (`fabrica/ficha.py:593`). Usar a mesma regra para personagem e cenário, senão um conserto conserta só um dos dois.
- P3 — Tentativas extras de quadro-chave reprovado por `conferir-texto` (até `max_tentativas` = 5, a US$ 0,051 cada 🧮 SPEC-015) não entram na tabela de custo da §3 nem na estimativa; dizer que a estimativa conta o pior caso ou que o teto por vídeo corta.
- P4 — Custo em reais: a §3 não compara com a meta. 🧮 US$ 0,067/min ≈ R$ 0,37/min (câmbio 💭 R$ 5,5) = ~18% da meta de R$ 2/min só com voz ElevenLabs; Gemini voz ≈ R$ 0,07/min. Escrever isso e dizer qual é a recomendação para o custo que se repete.
- P5 — K8 em SQLite: o "refaz até 3 vezes" num erro de número repetido derruba a transação inteira (inclusive o trabalho recém-criado) se não usar ponto de salvamento (`begin_nested`). Escrever isso para o construtor.
- P6 — Divisão de arquivos: `fabrica/providers/fabrica_local.py` nasce na parte E1, mas o registro (`providers/__init__.py`) e o catálogo são da parte C; a tabela `rodizio_registro` mora em `db.py` (parte A) mas é descrita junto do rodízio (parte D). Dizer explicitamente quem escreve cada um.
- P7 — `criar` já tem o campo `chamada_final` (`fabrica/recipes.py:1645`). Dizer como ele convive com `cta.variacoes` (proposta: vira variação de nível "trabalho" na precedência).
- P8 — D15 (recusar na criação) pode quebrar testes atuais que criam `modelar` em fonte `referencia` com provedor externo e esperam o erro só na execução; listar no passo F a conferência desses testes.
- P9 — Excesso leve: 5 produtos por projeto, CLI completa e `GET /rodizio` podem esperar; não pesam no custo, ficam como estão se o construtor quiser.

## EVIDÊNCIA (o que conferi e como)

Fatos de "O que já medimos" conferidos no código:

| Afirmação | Comando / leitura | Resultado |
|---|---|---|
| M7 — `modelar` mantém o som do original (`recipes.py:452`) | `sed -n 440,470p fabrica/recipes.py`; `sed -n 299,330p fabrica/media/ffmpeg.py` | **Confere.** `tNNN/ajustar` (`Cap.CONFORM`) recebe `original`; `conform()` faz `-map 1:a:0` quando o recorte tem som (`audio = "original"`). |
| M9 — `chamada_final` só como desejo; voz lê `texto` | `grep -n chamada_final fabrica/recipes.py fabrica/providers/_texto_comum.py`; `grep -rn chamada_final fabrica/media` | **Confere.** `_texto_comum.py:410-411` (desejo), `:473-474` (`texto` = falas), `recipes.py:1605-1606`; nada em `fabrica/media`. |
| M10 — janela de 6 palavras | `sed -n 305,350p fabrica/providers/_texto_comum.py` | **Confere** (`JANELA_COPIA = 6`, linha 311). |
| M1/M2 — padrões sem produto/CTA; cenário único | `grep -n "produto\|cta\|mencao" fabrica/padroes.py` → vazio; `sed -n 69,127p` | **Confere.** |
| M5 — tipos e limite 30 | `sed -n 15,25p fabrica/referencias.py`; `sed -n 341,353p fabrica/db.py` | **Confere**; `Referencia` sem versão nem meta. |
| M11 — trava de terceiros | `sed -n 455,470p fabrica/engine.py` | **Confere** (linhas 462-469). |
| M13 — tarja até 16% | `grep -n 0.16 fabrica/media/legendas.py` | **Confere** (`COBRIR_ALTURA_MAX = 0.16`, linha 157). |
| M19 — preços | `sed -n 340,346p` e `428,445p catalogo/modelos.yaml` | **Confere** (0,0336 na 344; 0,08/1.000 na 432; ≈0,000225/s na 442). |
| M21 — gasto ≈ US$ 1,21 | `sed -n 116,120p ESTADO.md` | **Confere** (linha 118). |
| Tabelas novas sem `_NEW_COLUMNS` | `sed -n 383,392p fabrica/db.py` | **Confere** (`create_all` na 388). |
| Estimar não grava | `grep -n rollback fabrica/api.py` | **Confere** (`api.py:1492`), e a medida da fonte é gravada antes (`:1470`). |
| Travas recusadas em `PUT /padroes` | `grep -n TRAVAS fabrica/padroes.py` | **Confere** (`:41`, `:259-260`), o mecanismo que K19 usa existe. |

Os 3 números refeitos por mim (`python -c "print(840*0.08/1000, 60*0.000225, 4*0.0336, 0.10+0.05+0.022, 0.12+0.12+0.04)"`):
1. 📊 21 testes da SPEC-016: `grep -c "^def test_" tests/test_padroes_do_projeto.py` → **21**. Confere.
2. 🧮 Voz por minuto: 840 × 0,08/1.000 = **0,0672** (SPEC: ≤ 0,07) e 60 × 0,000225 = **0,0135** (SPEC: ≈ 0,014). Confere; `CARACTERES_POR_SEGUNDO = 14` em `fabrica/providers/gemini_audio.py:37`.
3. 🧮 Provas pagas: 0,10 + 0,05 + 0,022 = **0,172** (SPEC ≈ 0,17); tetos 0,12 + 0,12 + 0,04 = **0,28** ≤ 0,30. Ângulos físicos 4 × 0,0336 = **0,1344** (SPEC 0,13). Confere.

Conferência das demais perguntas do coordenador:
- **8 seções do §1:** todas presentes e na ordem (Resultado, Medido, Metas, Ficha, Decisões, Portões, Estado da arte com 7 referências e as 5 colunas, Fora). ✓
- **Testável sem rede:** K1–K21 têm teste nomeado em 7 arquivos separados, com dublê só na borda; K22–K24 são medições declaradas como tal. ✓
- **Dinheiro:** K5 (estimar sem gravar, `gastos.autorizar` antes de cada chamada, teto 0 = parado), PP1–PP3 com teto e aviso. ✓
- **Evidência honesta:** K3 (`montagem` + origem `externo`), K4 (`generativo` + portão), K21 (simulado contamina). ✓
- **Direitos:** K16 e trava `mencoes.terceiros_local`; molde de mockup sem arte de terceiros; PP só com produto próprio/sintético. ✓ (o problema é de escopo, B1, não de segurança).
- **Decisões com alternativa e nota:** D1–D18 todas com alternativa e nota. ✓ (exceto a alternativa que falta em D3, B4).
- **Paralelo:** A, B, C, E2 em arquivos separados; ordem D → E1 → F → G → H. ✓ com os ajustes de P6.
- **Contradições:** com o código, nenhuma nos fatos medidos; com SPEC-016, B3 (K11 × padrão de `fala.modo`) e P2; com SPEC-007, P7; com SPEC-010/CLAUDE.md, B1.

## MAIOR LACUNA

B1. A SPEC resolve com cuidado a troca de produto e CTA, mas o vídeo que o dono descreve — de outra pessoa, achado pela mineração — é exatamente o que a fábrica recusa. Sem uma decisão dele (licenciar, usar só fontes próprias/licenciadas, ou aceitar que só o formato é estudado e o vídeo nasce pela `criar`), o centro da SPEC fica sem uso no fluxo real.

## PRÓXIMA AÇÃO — exigências numeradas (verificáveis)

1. **(B1)** Reescrever o Resultado (§1) dizendo com todas as letras para que tipo de fonte o kit troca fala e imagem (`proprio`, `licenciado`, `sintetico`) e o que acontece com vídeo minerado (`referencia`). Acrescentar em "Perguntas para o fundador" uma Q4 com recomendação, nota e efeito de cada opção, por exemplo: (a) vídeo minerado serve só de molde e o vídeo nasce pela `criar` com roteiro novo — que hoje também é barrado, então dizer o que muda; (b) o dono marca a fonte como `licenciado` quando tiver autorização escrita; (c) manter só local. Conferência: `grep -n "Q4" SPEC-017` e o texto do §1 citando `referencia`.
2. **(B1)** Acrescentar um critério (K16b) que prove a mensagem de recusa para fonte `referencia` **com o kit padrão** (voz do projeto + quadro-chave pago), com a sugestão do caminho escolhido na Q4.
3. **(B2)** Acrescentar a etapa local `tNNN/conferir-texto-video` (OCR em 1 quadro/s do clipe de `tNNN/transformar`, antes de `final/montar`), com critério K17b: clipe em que um termo confirmado continua legível reprova e para a tomada antes de pagar as demais tomadas (ou vira portão), com contador de chamadas pagas no teste. E escrever em §4.3(c) qual modo de troca leva o produto do quadro-chave para o vídeo e qual preserva o fundo (citar `R5:274`).
4. **(B3)** Definir "projeto sem kit" (lista exata de campos) e trocar o padrão de `fala.modo` para `original` sempre que o projeto não tiver produto **nem** CTA salvos; o padrão `voz_do_projeto` só quando houver produto ou CTA. Critério novo no K11: projeto com `voz.provedor` salvo e sem produto/CTA → plano da `modelar` idêntico ao de hoje (nenhuma etapa `mencoes/*`, nenhuma `voz/falar`).
5. **(B4)** Em D3, acrescentar a alternativa "molde de mockup gerado uma vez por IA (superfície verde) + capa composta com pixels reais" com nota e custo 🧮 (≈ 4 × US$ 0,0336 por projeto), e a escolha final com justificativa pela régua de qualidade. Acrescentar em §4.7 uma referência visual que o juiz abra (`dados/insumos/prova17/mockups_lado_a_lado.jpg`: mockups gerados × um mockup profissional de referência), e dizer que, sem ela, "qualidade do mockup" sai **não avaliada**.
6. **(P1)** Escrever o limite total de imagens por quadro-chave e a ordem de corte (personagem → produto → cenário → roupa, ou outra), com um caso a mais no K10.
7. **(P2–P8)** Corrigir os pontos das pendências no texto (regra única de lado, custo do pior caso de tentativas, custo em R$ por minuto contra a meta, ponto de salvamento no K8, dono de cada arquivo cruzado, convivência com `chamada_final` da `criar`, testes antigos afetados por D15).

Depois do conserto, um juiz **novo** confere só as exigências 1–7.

## CONFIANÇA

Média-alta (≈ 80%) no que foi conferido: todos os fatos de "O que já medimos" que abri bateram com o código, e os números refeitos bateram. Não medi: se o RapidOCR instala e lê português nesta máquina (K23 é medição futura); se algum modelo de troca disponível (`video.replace_character` sem campeão) leva o produto do quadro-chave para o vídeo (B2 se apoia na pesquisa R5, 💭 não medido aqui); qualidade real dos mockups desenhados por código (nada gerado ainda). Não rodei testes (pedido do coordenador).

## NOTA

**80 / 100 — reprovada** (meta 90; 4 bloqueadores abertos).
