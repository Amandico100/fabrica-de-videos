# Parecer · SPEC-017 (kit do projeto, primeira entrega) · 4º julgamento (juiz novo, confere o conserto)

**Juiz:** novo e independente, só leitura. Não escrevi a SPEC, não julguei nenhuma versão anterior e não vi quem escreveu. **Data:** 2026-12-10.
**Arquivo julgado:** `docs/specs/SPEC-017-kit-do-projeto-produto-chamada-e-cenarios.md` (4ª versão, 531 linhas), depois do conserto único pedido pelo 3º parecer (`docs/specs/pareceres/2026-12-10-spec-017-terceiro-julgamento.md`: 87/100, BL1 e BL2, P1–P14).
**A `SPEC-018` foi lida só para conferir o corte:** ela não está em julgamento.
**Regra:** `docs/PROTOCOLO.md` §1 (8 seções), §3 (presume reprovado; bloqueador = consertar muda o vídeo entregue, o custo, os dados ou a segurança; o juiz novo confere só o conserto e passa o olho no resto).
**Marcas:** 📊 = conferi no código ou no arquivo (com o lugar); 🧮 = conta minha; 💭 = opinião minha.

## VEREDITO

**APROVADA — nota 91/100, sem bloqueador.** Há 6 ajustes obrigatórios para a construção (A1–A6) e 6 menores (A7–A12). Nenhum deles pede novo julgamento da SPEC. O juiz e o time vermelho da **entrega** conferem esses ajustes contra o código.

Os dois bloqueadores do 3º parecer foram resolvidos no texto. Cada um tem critério com teste e guarda:
- **BL1:** K14b, K14c e D10b.
- **BL2:** K20b, D10c, M25 e M26.

📊 Conferi no código que a regra escolhida (`kit.proteger_plano` dentro de `engine.create_job`) é construível com o modelo de tarefas de hoje. Também conferi que o "contador pago = 0 enquanto o portão espera" é verificável.

As pendências P1–P14 foram tratadas. Duas delas ficaram só em parte:
- **P2:** ficou sem teste.
- **P11:** sobrou uma linha velha.

Achei também quatro furos de construção. Nenhum deles abre gasto ou publicação por si só:
- a troca de provedor depois da criação;
- a rota de "cancelar";
- o campo `seguir_mesmo_assim` na rota de confirmar;
- o "entregue" mostrado antes da conferência.

Esses quatro viraram A1–A4.

## BLOQUEADORES

Nenhum.

Pesei se A1 seria bloqueador, porque mexe com custo. A1 trata da etapa que nasce grátis ou sem modelo e depois é trocada para um modelo pago antes da confirmação. Não é bloqueador:
- 📊 Isso só acontece por uma ação explícita do dono, que escolhe um modelo pago (`engine.redo_task(provider=...)`, `engine.py:1181-1183`) enquanto o portão de menções espera.
- O teto de gasto do motor continua valendo (`engine.py:523`).
- O conserto é uma linha na regra (ver A1) e é conferível pelo guarda do K14b.

Fica como ajuste **obrigatório**.

## TABELA — item do 3º parecer → situação → onde

| Item | Situação | Onde (📊 lido na SPEC) e conferência |
|---|---|---|
| **BL1** — gasto num vídeo que vai reprovar | **Resolvido** | §1 ("Nenhuma etapa paga roda antes de o dono confirmar as menções… o padrão é cancelar sem gastar"); tabela "Tratamento por lugar" (fala do original: "na confirmação, **antes de gastar**, aviso com o custo estimado; seguir exige `seguir_mesmo_assim`"); K14 (achado com lugar: `fala_original`, `fala_refeita`, `texto_na_imagem` da tomada N, `legenda_queimada`); **K14b** (contador pago = 0 e nenhuma reserva enquanto o portão espera, em `modelar`, `criar` com fonte e `dublar`; guarda); **K14c** (aviso com estimativa, `seguir_mesmo_assim {motivo}` em todos os caminhos de aprovar, motivo no retrato, texto na imagem = aviso sem bloquear); D10b. Atende (a)–(e) do 3º parecer. Ressalvas de construção: A1, A2, A3, A5. |
| **BL2** — caminhos que pulam o kit | **Resolvido** | §1 ("criado por **qualquer** caminho… com ou sem 'usar padrões'"); M25 (os quatro caminhos, 📊 conferidos: `api.py:519`, `:1154`; `padroes.py:561`; `cli.py:273`/`:281`; `create_job` direto em `cli.py:621`, `:694`, `:751`, `:830`); M26 (registro de receitas, 📊 `recipes.py:855…1688`); K5 ("ter kit" lido dos padrões em vigor, qualquer que seja `usar_padroes`); **K20b** (cinco casos, inclusive `create_job` direto; guarda por registro `RECEITAS_COM_VIDEO`/`RECEITAS_SEM_VIDEO`; tirar a chamada deixa vermelho); D10c com a alternativa "recusar" pontuada. Diz de onde vem a lista de permitidos sem padrões ("do kit em vigor"). Ressalvas: A4, A6, A9. |
| P1 — trava `referencia_nao_sai` | **Resolvido** | K20 (substituída por `terceiros`, texto pelo nível, nome antigo recusado como sinônimo, "nenhuma trava listada contém a frase antiga"); M27. 📊 Hoje está em `padroes.py:44` e é listada em `:754`. |
| P2 — avisos e guardas antigos no nível `servicos` | **Resolvido em parte** | §4.3(d) e partes C e F põem `procedencia.pode_sair` no aviso da estimativa (📊 `api.py:1598-1603`) e na guarda do medidor (📊 `services.py:182-188`). **Falta teste:** nenhum K cobre o texto do aviso nem a guarda (A8). |
| P3 — rótulo "estudo — não publicar" | **Resolvido** | §1; §4.3(d); K26 (em qualquer nível; casos `acabar` fechado, `acabar` em `servicos`, `legendar` em `servicos`). |
| P4 — sintaxe do K24 | **Resolvido** | K24 com `fabrica acabar <fonte_id>`, e o teste roda o comando impresso; M28. 📊 `cli.py:581-583`: a fonte é argumento posicional. |
| P5 — OCR em linhas | **Resolvido** | K17 (texto juntado do quadro; dublê devolve a cartela em duas linhas no caso (a)); §4.3(c). |
| P6 — forma da conferência no motor | **Resolvido** | K17 (`confere` = elo anterior, `max_tentativas = 1`, `gate_tipo="texto"`, portão no modo `sempre`); M29. 📊 `_apply_verdict`, `engine.py:758-771`: com `max_tentativas=1`, a 1ª reprovação liga o portão. Ver A10 (`portao_humano`). |
| P7 — trilha curta | **Resolvido** (por outro caminho, aceito) | Cartela depois do som: §4.2, §4.3(b), K17. 📊 A nova `DELIVERY_ORDER` não muda nenhum plano de hoje. `final/voz` (`recipes.py:1016`, `:1176`) e `final/montar` (`:481`) nunca estão na mesma receita, então inverter os dois é inofensivo. |
| P8 — `legendar` com kit | **Resolvido** | §4.3(d); K4, K14c, K20b, K26 citam `legendar`. |
| P9 — 20 primeiros com trabalhos simultâneos | **Resolvido** | K18 (decidido na criação; lado seguro; cada versão conta). |
| P10 — tempo de importação | **Resolvido** | K15 (máx. 60 quadros); K29 mede o tempo. |
| P11 — linhas desatualizadas | **Resolvido em parte** | 📊 Conferem: M9 (`recipes.py:1571`, `:1615`), M14 (`personagens.py:103`, `:500`), M21 (`ESTADO.md:148`), §3 ("44 s" em `ESTADO.md:104`). **Sobrou** a tabela "Números usados", que ainda diz `ESTADO.md:74` (linha 429 da SPEC). Pela regra do PROTOCOLO §5, isso é defeito (A12). |
| P12 — testes nascem fechados | **Resolvido** | M30 (📊 `tests/conftest.py:16`, `env_file=None`); §4.3(d) com `delenv`; parte T. |
| P13 — imagens por cena na `criar` | **Resolvido** | §4.3(b) (contagem conferida na criação). Sem K próprio: 💭 aceitável, porque o corte completo é da 018. |
| P14 — tamanho | **Sem mudança, aceito** | §4.5: a proteção saiu de `recipes.py` para `kit.py`, o que alivia E1. |

### O que os juízes anteriores deram como atendido continua de pé?

| Item | Continua? | Conferência |
|---|---|---|
| 2º juiz BL1 — o kit dispara as próprias regras | **Sim** | K11, K13, K17(a). Sem padrões, os permitidos continuam vindo do kit em vigor (K20b), então não nasce falso alarme novo. |
| 2º juiz BL2 — rodízio gravado por último | **Sim** (fora da 017) | §1 "Fica para a SPEC-018"; D4. |
| 2º juiz BL3 — caminho local de terceiros | **Sim** | K24 e K26. Com `proteger_plano`, a `acabar` ganha `mencoes/*` locais (`whisper-local`, `rapidocr-local`), que continuam dentro do caminho local. |
| Q1 — confirmar menções nos 20 primeiros | **Sim** | K18 e K14 (modo `sempre` para mesmo vazio). |
| Q2 — chamada falada + cartela de 2,5 s | **Sim**, com uma contradição de texto | §4.3(b) `cta.cartela_s` padrão 2,5. Sem padrões não há cartela (K20b), mas o §1 promete cartela "com ou sem usar padrões" (A9). |
| Q3 — produto físico com fotos reais | **Sim** | Perguntas; K3. |
| Q4 — terceiros a serviços nesta instalação | **Sim** | K25 (`FABRICA_TERCEIROS_NIVEL_PADRAO`; sem ela, `fechado`), K25b (só o trecho), K26 (rótulo em qualquer nível), §4.3(d) (nunca git, nunca publicado como está). |
| A 017 depende da 018? | **Não** | 📊 As citações à 018 na 017 são mensagens (K6, K14) e "fica para". A 018 se declara "depende da SPEC-017 construída" (`SPEC-018…md:3`). |

## Conferência contra o código (pergunta 2)

**Pergunta:** a regra `kit.proteger_plano` dentro de `engine.create_job` consegue fazer toda etapa paga ou externa depender de `mencoes/confirmar`?

**Resposta: sim.** 📊 Como o motor funciona hoje:
- `create_job` chama `recipe.plan` (`engine.py:88`).
- Depois calcula as chaves (`:89`) e valida cada `depends_on` contra as chaves conhecidas (`:95-97`).
- Por fim grava as `Task` com `depends_on=spec.depends_on` (`:121`).

O que isso pede da construção:
- `proteger_plano` precisa rodar **entre** `:88` e `:89`. É o que o texto diz ("logo depois de `recipe.plan`"). Assim, as etapas `mencoes/*` novas entram em `known`, e a dependência acrescentada passa na validação.
- 📊 Uma etapa só roda quando todas as dependências estão "concluídas e, se portão, aprovadas" (`_runnable`/`_released`, `engine.py:302-310`). Então a etapa paga espera `mencoes/confirmar`, e `mencoes/confirmar` espera a aprovação do portão de `mencoes/levantar`.
- 📊 `mencoes/confirmar` não entra nas entradas da etapa paga, então ela "só espera" (`_uses_result_of`, `:1137-1147`). Refazer a confirmação não invalida o que foi pago. Isso é coerente com o 409 do K14.
- 📊 `motivo_para_nao_seguir_sozinho` (`:202`) olha só dependências que são conferências (`confere`). A nova dependência não interfere.
- 📊 "Pago" e "externo" se resolvem com o que existe: `metered_ids()` (`providers/__init__.py:56`), o atributo `externo` dos provedores (ex.: `hf_spaces.py:126`) e `catalog.choose(cap, override)`.

**Pergunta:** "zero chamadas pagas e nenhuma reserva enquanto o portão espera" é verificável?

**Resposta: sim, com duas condições.**
- 📊 A reserva é o `Attempt.cost_usd` aberto em `_prepare` (`engine.py:523-533`). Não existe tabela `gastos` (📊 `fabrica/gastos.py:25-34` soma `Attempt.cost_usd`). Então "nenhuma reserva" é verificável como "nenhuma tentativa de provedor pago" ou `gastos.gasto_do_trabalho_usd(...) == 0`.
- **Condição 1:** o teste precisa ligar o teto de gasto (`FABRICA_SPEND_CAP_USD > 0`). Sem isso, o motor barra toda etapa paga com `TetoAtingido`, sem tentativa (`gastos.py:37-44`). O contador fica 0 de qualquer jeito, e a guarda "tirar a dependência deixa vermelho" **não consegue falhar** (PROTOCOLO §4). Ver A5.
- **Condição 2:** os dublês pagos precisam ser registrados com `metered = True`.

**Pergunta:** o "padrão cancelar" tem uma rota?

**Resposta: hoje, não.** 📊 A rota `POST /api/trabalhos/{id}/desistir` (`api.py:1815-1827`) tem dois caminhos:
- `engine.give_up`, que exige uma **conferência** (`_waiting_conference`, `engine.py:1222-1233`). `mencoes/levantar` não é conferência.
- `desistir_do_parado`, que exige parada por teto (`:1113-1114`).

O K14c diz "rota de desistir, sem gasto" como se ela já servisse. Ver A2.

**Pergunta:** a rota principal de confirmar aceita `seguir_mesmo_assim`?

**Resposta: não, no texto.** O corpo de `POST /api/trabalhos/{id}/mencoes` é `{mencoes, aprovar, versao_base}` no K14 e no §4.4. A CLI `fabrica mencoes confirmar <job> [arquivo.json]` também não tem a opção. Mas o K14c exige a escolha em todos os caminhos de aprovar.

Como a trava fica no motor (§4.3(c): `approve_task`/`approve_best`/`approve_all` recusam), o lado é seguro: não gasta. Mas o dono não conseguiria seguir pelo caminho principal. Isso piora se o termo que causa a reprovação for **confirmado no mesmo envio**. Ver A3.

**Pergunta:** o "entregue" antes da conferência está protegido?

**Resposta: não.** 📊 `summarize` (`engine.py:1419-1427`) escolhe como entregue o primeiro elo `final/*` **concluído** da `DELIVERY_ORDER`. Duas consequências:
- Enquanto `final/conferir-mencoes` não roda, o "entregue" é a saída de `final/cartela` (vídeo não conferido).
- Depois de reprovada, a conferência está `DONE` com portão. A saída dela aparece como entregue enquanto espera o dono.

O K17 testa só o plano completo ("`delivered_key == "final/conferir-mencoes"`"). Ver A4.

**Pergunta:** quem grava o kit quando `create_job` é chamado direto?

**Resposta: o texto não diz.** 📊 `padroes.gravar` só é chamado por `api._criar_um` (`api.py:1255`) e `cli._criar_com_padroes` (`cli.py:305`). `create_job` não recebe a junção (`engine.py:54-63`). Então, no caso K20b(v), nada grava o bloco `kit` (permitidos, produto da versão, modo do K18), e nada diz se há cartela.

O K27 já trata `kit`, `permitidos` e `produto_artefatos` como parâmetros do servidor. 💭 Isso indica que o caminho natural é `proteger_plano` escrever isso nos parâmetros das etapas novas. Ver A6.

## AJUSTES (durante a construção, sem novo julgamento)

**Obrigatórios** (o juiz da entrega cobra; cada um com caso de teste):

- **A1 — Regra sem brecha de provedor trocado (K14b).** Trocar "toda etapa cujo provedor resolvido é pago ou externo" por **"toda etapa fora da cadeia `mencoes/*` depende de `mencoes/confirmar`"**. Se não, no mínimo: "etapa sem modelo resolvido (sem campeão) conta como paga".
  - 📊 Motivos: `redo_task(provider=...)` troca o modelo depois da criação (`engine.py:1181-1183`). Sem `congelar`, o campeão é lido de novo na execução (`engine.py:457`). O aviso "sem campeão… escolha um modelo" (`padroes.py:650-654`) leva o dono justamente a esse caminho.
  - Caso de teste: etapa sem campeão + `redo_task` com provedor pago antes de confirmar → contador pago = 0.
- **A2 — Cancelar existe.** Escrever que `desistir` passa a aceitar o portão de `mencoes/levantar` (trabalho vai para "falhou", sem gasto). Isso é comportamento novo em `engine.give_up` ou numa função irmã, com teste no K14c.
- **A3 — `seguir_mesmo_assim` na confirmação.** Acrescentar `seguir_mesmo_assim {motivo}` ao corpo de `POST /api/trabalhos/{id}/mencoes`, à CLI `fabrica mencoes confirmar` (`--seguir-mesmo-assim "motivo"`) e ao §4.4. Um termo confirmado no próprio envio que aparece na `fala_original` gera a mesma recusa, com o aviso e a estimativa.
- **A4 — Nada aparece como entregue antes da conferência.** Com kit, `summarize`/`delivered` só aponta um vídeo quando `final/conferir-mencoes` está aprovada (pela máquina, ou pelo dono com motivo). Enquanto isso, o vídeo aparece como "em conferência" ou "reprovado, aguardando você". Caso novo no K17 com o estado intermediário.
- **A5 — Guarda do K14b que consegue falhar.** No teste, ligar o teto (`FABRICA_SPEND_CAP_USD > 0`) e registrar os dublês pagos com `metered = True`. Medir "nenhuma reserva" como `gastos.gasto_do_trabalho_usd(...) == 0` (não existe tabela `gastos`).
- **A6 — Kit gravado em qualquer caminho.** Escrever que `kit.proteger_plano` grava ele mesmo o retrato mínimo do kit nos parâmetros das etapas novas (permitidos, termos proibidos, produto e versão, modo do K18) e no bloco `kit` quando `padroes.gravar` não roda. Dizer também como `create_job` sabe se há preferências. Sugestão: um argumento `preferencias: bool = False`, de modo que o `create_job` direto fique "sem padrões", sem cartela, e isso fique escrito no caso (v).

**Menores:**
- **A7 — `criar` sem fonte** (📊 `precisa_de_fonte=False`, `recipes.py:1734`). Dizer o que `proteger_plano` faz quando não há fonte. Sugestão: sem `mencoes/transcrever`/`levantar`; ficam a validação do roteiro (K13) e a conferência do entregue. As etapas pagas não esperam um portão vazio.
- **A8 — Teste do P2.** Um caso no K25: no nível `servicos`, o aviso da estimativa não diz "vai recusar". O medidor de enquadramento continua só local, com a mensagem nova.
- **A9 — §1 × K20b.** O §1 promete cartela "com ou sem usar padrões"; o K20b tira a cartela sem padrões. Ajustar o §1: a proteção vale em qualquer caminho, e a cartela e a chamada vêm com os padrões. Dizer também se a cobertura da legenda antiga (K16) é proteção ou preferência. 💭 Proteção é o lado seguro.
- **A10 — `portao_humano` na conferência.** 📊 `redo_task` religa o portão só se `params["portao_humano"]` (`engine.py:1196`, `:1300-1302`). A conferência no modo `sempre` precisa desse parâmetro, senão um refazer apaga o portão humano.
- **A11 — CLI pelos padrões muda o plano de projeto sem kit.** Passar `acabar`/`narrar`/`traduzir`/`dublar` da CLI por `_criar_com_padroes` aplica as preferências do projeto também em projeto **sem** kit. Isso contraria a letra do K5 ("plano idêntico ao de hoje"). Escrever que é mudança querida (CLI igual à API) e pôr um caso no teste.
- **A12 — Linha velha.** "Números usados": `ESTADO.md:74` → `ESTADO.md:104`.

💭 Observação sem ajuste: em `traduzir`/`dublar`, a conferência relê a fala **traduzida** com regras escritas para português ("comenta…"). Os termos confirmados ainda pegam; as regras de chamada podem não pegar. O aviso antes de gastar (K14c, sobre a fala original) cobre o caso principal. Fica como limite conhecido.

## EVIDÊNCIA (3 números refeitos)

1. 📊 `grep -c "^def test_" tests/test_padroes_do_projeto.py` → **21**. Confere com M4 e com o portão 2.
2. 📊 `grep -n "engine.create_job\|_criar_com_padroes(" fabrica/cli.py` → `_criar_com_padroes` em 522, 568, 974 e `create_job` direto em 296 (dentro do auxiliar), 621, 694, 751, 830. Confere com M25.
3. 📊 `sed -n 505,506p fabrica/recipes.py` → a ordem atual tem `final/montar` antes de `final/voz`, e `grep '"final/voz"\|"final/montar"'` mostra os dois em receitas diferentes (`:481` × `:1016`/`:1176`). A nova ordem do K17 não muda nenhum entregue sem kit.

Outras conferências:
- 📊 `padroes.py:44` e `:754` (P1).
- 📊 `api.py:1598-1603` e `services.py:182-188` (P2).
- 📊 `cli.py:581-583` (P4).
- 📊 `engine.py:750-771` (M29/P6).
- 📊 `conftest.py:16` (M30).
- 📊 `personagens.py:103`/`:500` e `recipes.py:1571` (P11).
- 📊 `api.py:1112-1114` (M22).

## Notas por seção

| Seção | Nota | Por quê |
|---|---|---|
| 1 Resultado | 90 | Claro e honesto. Contradição pequena com o K20b sobre a cartela (A9). |
| 2 O que já medimos | 93 | M25–M30 novos e certos (📊). Uma linha velha fora do §2 (A12). |
| 3 Metas e critérios | 90 | K14b, K14c e K20b testáveis e com guarda. Faltam os casos de A2–A5 e A8. |
| 4 Ficha de execução | 89 | O caminho do dado põe a regra no lugar certo. A gravação do kit no `create_job` direto e a forma de saber "com preferências" ficaram em aberto (A6). |
| 5 Decisões | 93 | D10b e D10c com alternativas e notas honestas. |
| 6 Portões | 91 | Completos. A guarda do K14b precisa do teto ligado (A5). |
| 7 Estado da arte | 86 | Sem mudança; 5 referências com as colunas. |
| 8 O que fica de fora | 92 | Sem mudança. |
| **Geral** | **91** | Bloqueadores resolvidos, construível, sem regressão nas decisões do dono. |

## MAIOR LACUNA

A regra do BL1 decide "pago ou externo" **na criação**. Mas o modelo de uma etapa pode mudar depois: pelo refazer com outro modelo, ou pelo campeão do catálogo quando o trabalho não foi congelado. A1 fecha isso com uma regra mais simples: tudo fora de `mencoes/*` espera a confirmação.

## PRÓXIMA AÇÃO

1. O construtor leva A1–A6 como parte dos critérios (K14b, K14c, K17, K20b) e A7–A12 no texto e nos testes.
2. O juiz e o time vermelho da entrega cobram A1–A6 nos ataques "gasto sem teto ou sem registro" e "o painel/a API chama mesmo este caminho?".

## CONFIANÇA

Média-alta (≈ 80%). Conferi no código:
- o modelo de tarefas (`create_job`, `_runnable`, `_released`, `_uses_result_of`, `_apply_verdict`, `redo_task`, `give_up`, `summarize`);
- as rotas e comandos citados;
- a forma de contar gasto.

Não rodei testes (só leitura).

Não medi:
- se o OCR lê português nesta máquina (K29);
- o tempo de importação;
- se existe hoje alguma capacidade com campeão grátis e alternativa paga que o dono trocaria no meio do portão. A1 vale de qualquer jeito.

## NOTA

**91 / 100 — APROVADA** (meta 90; nenhum bloqueador; ajustes obrigatórios A1–A6 cobrados na entrega).
