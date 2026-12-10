# SPEC-004 · Ficha de personagem: a mesma pessoa em todos os vídeos

**Estado:** revista depois dos pareceres de 56/100, 76/100 e 77/100; não implementada · **Aberta em:** 2026-12-09 · **Nível:** CRÍTICO (define a qualidade de tudo que vem depois; pede time vermelho antes de gerar a primeira ficha real)

Base de pesquisa: [R5](../pesquisa/R5-ficha-personagem-imagem.md). Orçamento desta SPEC: **US$ 0 do bolso** — o orçamento de agora (US$ 10) vai inteiro para a SPEC-003. Se o D6 rodar no Modal, gasta crédito grátis do degrau 2 da SPEC-003: não sai do bolso, mas o custo de tabela entra no teto acumulado (`FABRICA_SPEND_CAP_USD`).

## Resultado para o fundador

Crio uma personagem uma vez: descrevo em uma frase, a fábrica me mostra 8 rostos, escolho um. Recebo uma **ficha** com a mesma pessoa de frente, de lado e de corpo inteiro, cada imagem com uma nota de semelhança. Aprovo a ficha olhando. Daí em diante, cada tomada usa a imagem da ficha que mais combina com o enquadramento do original.

Hoje cada trabalho usa **uma imagem só** por personagem. O banco já aceita várias; quem escolhe uma é a API (`api.criar_trabalho`: a de papel `frente` ou, se não houver, a primeira), e a receita `modelar` recebe só `referencia_artifact` (`recipes._plan_modelar`). Basta para uma tomada de frente; não basta para virada de rosto e corpo inteiro.

## O que entra

1. **Rosto-mestre** — 8 candidatos gerados só de texto; o fundador escolhe um. Vira a imagem de papel `mestre`, que nunca mais muda.
2. **Ficha em dois tamanhos:** *mínima* (6 imagens: o `mestre`, que é a de frente, 3/4 esquerda, 3/4 direita, perfil, meio corpo, corpo inteiro) e *padrão* (20: + expressões, mãos, roupa assinatura). A *completa* (45–60, lista no R5 item 3.2) fica 💭 para uma personagem de cliente.
3. **Bíblia escrita** com formato fixo (tabela abaixo).
4. **Conferência de identidade** — toda imagem **com rosto visível** recebe nota de semelhança contra o mestre. Abaixo do limiar, é refeita sozinha, cada vez com semente diferente, até 3 tentativas no total; se continuar ruim, para em `aguardando` com as notas, para o fundador decidir (contrato no item 3 de "Mudanças no motor"). Imagens sem rosto (mãos, nuca) vão direto para revisão manual.
5. **Escolha da referência por tomada** — a receita `modelar` passa a escolher as imagens da ficha pelo enquadramento de cada tomada, medido quando a fonte é analisada (tabela abaixo).
6. **Proveniência** — cada imagem guarda tentativa, modelo, versão, pedido, semente, data, nota e estado.
7. **Tela "Personagem" no painel** — grade da ficha com nota por imagem, "refazer esta", "aprovar ficha", bíblia editável.

## O que fica de fora

- **Produto com rótulo real** → SPEC própria (composição com pixels reais; R5 itens 277–280).
- **Aumento de nitidez** (SeedVR2) → depende de placa alugada; entra depois da SPEC-003.
- **Régua paga** (Nano Banana 3, ~US$ 0,05 por imagem, preço não conferido) → só com verba nova e chave **própria da fábrica**, nunca a do AutoBrokers.
- **Treinar modelo próprio da personagem (LoRA)** → só se o D6 mostrar deriva que referência não resolve.
- Voz (SPEC-005). Checagem de semelhança com gente famosa por serviço pago.

## Formato da bíblia (`Character.bible`)

| Campo | Tipo | Obrigatório | Regra |
|---|---|---|---|
| `aparencia` | texto, 1 parágrafo | sim | reaproveitado em todo pedido de imagem e vídeo; sem ações, sem cenário |
| `idade_aparente` | número | sim | 21 ou mais; teste recusa menos |
| `profissao_declarada` | texto | não | teste recusa título regulamentado ("Dr.", "Dra.", CRM, CRO, OAB, CREA e semelhantes) |
| `nunca_muda` | lista de texto | sim | traços fixos: pinta, cor dos olhos, formato do rosto |
| `pode_mudar` | lista de texto | não | roupa, cabelo preso ou solto |
| `guarda_roupa` | lista de {nome, descricao} | não | o primeiro é o conjunto "assinatura" |
| `voz` | {tom, bordoes, velocidade} | não | preenchido na SPEC-005 |
| `nao_e_pessoa_real` | {declarado: sim, data} | sim para aprovar a ficha | ver D8 |
| `busca_reversa` | {feita: sim, data} | sim para aprovar a ficha | caixa marcada pelo fundador |

**Papéis de imagem** (lista fechada): `mestre`, `tres_quartos_esq`, `tres_quartos_dir`, `perfil`, `meio_corpo`, `corpo_inteiro`, `expressao:<nome>`, `maos`, `roupa:<nome>`. O `mestre` é a imagem de identidade e a de frente; a ficha nova não tem papel `frente`.

**Personagens antigos:** `frente` é tratado como `mestre` quando não há `mestre`. Nada é migrado nem apagado; o Pablo continua funcionando igual a hoje.

`CharacterAsset.meta` passa a guardar: `tentativa`, `modelo`, `versao`, `pedido`, `semente`, `data`, `nota_semelhanca`, `estado` (`aprovada`, `reprovada`, `manual`). A `nota_semelhanca` do `mestre` é nula por definição (ele é a régua). O `mestre` é imutável: trocar o rosto é criar outra personagem.

## Escolha da referência por enquadramento

**Medido na análise da fonte, não na hora do trabalho.** O plano do trabalho é montado uma vez em `engine.create_job` (chamada a `recipe.plan`), antes de existir qualquer quadro; por isso a receita não pode olhar quadro nenhum. Quando a fonte é cortada em tomadas (`services.import_source`), a fábrica mede o enquadramento de cada tomada com o medidor escolhido pelo catálogo para `image.framing` (hoje o detector de rosto local já instalado: classificador Haar do OpenCV, `_detector` e `foco_do_rosto` em `fabrica/media/cameras.py`) e grava em `Shot.meta["enquadramento"]` (o campo `Shot.meta` já existe): tipo (`close`, `meio`, `corpo`, `sem_rosto`), tamanho do rosto ÷ altura do quadro (mediana de alguns quadros), `lado` (`frente`, `esq`, `dir`, pelo classificador de perfil do mesmo pacote, com o quadro espelhado para o outro lado) e, como a medição roda fora do motor e não vira tentativa, também `medido_por` (id do catálogo), versão e tempo gasto. Tomada com rosto de perfil em ≥ 30% dos quadros amostrados conta como **de lado** (limiar 💭, calibrado no D5). A receita lê esse campo ao montar o plano. Fonte já importada sem o campo: a API ou a linha de comando mede e grava antes de criar o trabalho (a receita não mede nada).

| Enquadramento gravado | Regra (limiares 💭, calibrados no D5) | Imagens enviadas (na ordem) |
|---|---|---|
| `close`, de frente | rosto ≥ 35% da altura, perfil em < 30% dos quadros | `mestre`, `tres_quartos_esq` |
| `close`, de lado | rosto ≥ 35%, perfil em ≥ 30% dos quadros | `tres_quartos_*` do lado certo, `perfil`, `mestre` |
| `meio` | rosto entre 12% e 35% | `meio_corpo`, `mestre` |
| `corpo` | rosto < 12% | `corpo_inteiro`, `mestre` |
| `sem_rosto` | nenhum rosto achado | `mestre` (comportamento de hoje) |

Se o papel não existe na ficha, cai para `mestre` e registra o motivo nos parâmetros da etapa. Provedor que aceita uma imagem só recebe a primeira da lista. É a regra "de lado" que faz o clipe de virada do D6 receber uma imagem diferente da imagem única (`tres_quartos_*` ou `perfil` em vez do `mestre`) e, com isso, torna a diferença mensurável.

## Mudanças no motor (cada uma com teste)

A primeira versão desta SPEC dizia que nada mudava. Muda, e é isto:

1. **Trabalho sem vídeo de origem.** `Job.source_id` já pode ser vazio no banco, mas `engine.create_job` exige fonte e tomadas (recusa "fonte não existe" e "sem tomadas") e o tipo de `Recipe.plan` recebe a fonte como obrigatória. Muda: a receita declara `precisa_de_fonte = não`, `create_job` deixa de exigir fonte para ela e `recipe.plan` passa a aceitar fonte opcional (`Source | None`).
2. **Duas receitas.** `rostos` gera N candidatos e termina. Escolher um é uma ação à parte (`escolher_mestre`), que grava a imagem como `mestre` — sem mexer no portão do motor. `ficha` só roda para personagem com `mestre`. Até haver campeão, os trabalhos de `rostos` e `ficha` são criados com `provider_overrides` apontando o candidato (quem passa é a API ou a linha de comando, como já acontece em `api.criar_trabalho` e no comando `modelar`).
3. **Laço "conferir e refazer", no motor.** Contrato:
   - `RunResult` (`fabrica/providers/base.py`) ganha o campo opcional `veredito: dict | None` = `{aprovado: bool, nota: float, limiar: float, motivo: str}`.
   - A etapa de conferência declara na receita qual etapa confere (`confere: "<chave>"`) e `max_tentativas` (padrão 3).
   - **Reprovado nunca libera a conferência:** nada depois dela roda. `engine._released` não muda (exige `concluido` e, se houver portão, aprovado); o que garante é que a conferência reprovada nunca fica `concluido` sem portão — ou volta a `desatualizado` junto com a refação, ou fica com o portão fechado (abaixo).
   - Reprovou e ainda há tentativa: o motor refaz a etapa conferida pelo mesmo caminho de `engine.redo_task` (que já invalida o que vem depois, inclusive a conferência), com semente nova (item 4), e confere de novo.
   - **Contador:** conta as tentativas automáticas da etapa conferida desde o último pedido de correção humano. Pedido de correção pelo painel ou pela linha de comando (`redo_task` com nota) **zera** o contador.
   - **Esgotou `max_tentativas`:** o motor liga o portão na **etapa de conferência** (não na conferida): `gate = True`, `approved = False`, com o veredito reprovado gravado. `engine.waiting_approval` a encontra e `engine._final_status` põe o trabalho em `aguardando` (`Status.WAITING`), do mesmo jeito que um quadro-chave esperando aprovação. O painel mostra as tentativas da etapa conferida, cada uma com nota e o motivo "reprovada pelo conferente". O fundador decide:
     - **Aprovar a melhor mesmo assim:** grava na etapa conferida `escolhida = <id da tentativa>` (coluna nova em `Task`) e aprova o portão (`engine.approve_task`). `Task.last_good_attempt` (`fabrica/db.py`) passa a devolver a tentativa `escolhida` quando existir, em vez da última concluída; como `engine._resolve_ref` e `engine._upstream_evidence` leem esse campo, a etapa seguinte recebe o arquivo e a evidência da escolhida. `redo_task` limpa `escolhida`.
     - **Pedir correção** (como hoje): `redo_task` na etapa conferida, com nota; zera o contador e desliga o portão da conferência (`gate = False`), para a próxima aprovação do conferente seguir sem parar.
   - A refação automática preserva `task.note` (hoje `redo_task` grava nota vazia por padrão): o pedido do fundador e o deslocamento de semente de `_note_offset` continuam valendo nas tentativas seguintes.
     - **Desistir:** a etapa conferida vai para `falhou` (e o trabalho, por `_final_status`, também).
   - **Nenhum estado novo.**
   - Por que no motor e não na receita `ficha`: o juiz automático da SPEC-008 usa o mesmo laço em vídeo; fazer duas vezes seria retrabalho.
4. **Semente por tentativa.** `RunContext` ganha o número da tentativa (o motor já o calcula em `engine._prepare`, ao abrir a tentativa). Semente efetiva = base + (número da tentativa − 1) + o deslocamento do pedido de correção que já existe (`_note_offset` em `fabrica/providers/hf_spaces.py`, usado por `HfFluxKleinKeyframe` e `HfZImage`). A primeira tentativa continua igual à de hoje; refazer sozinho deixa de repetir a mesma imagem.
5. **Simulado para as capacidades novas**, com veredito determinístico (derivado da semente), para testar o laço sem IA. Continua com rótulo `simulado`.
6. **Escolha da imagem sai da API e vai para a receita.** O plano da receita não recebe sessão de banco, então a receita continua pura: quem resolve a ficha é a API ou a linha de comando (que têm sessão). `api.criar_trabalho` (que já grava `personagem_id`) deixa de escolher uma imagem e passa para a receita `ficha = {papel: id do artefato}` nos parâmetros; a `modelar` escolhe, para cada tomada, pelo enquadramento gravado. Sem personagem, `referencia_artifact` continua valendo como hoje (comando `modelar` da linha de comando).
7. **Enquadramento na análise da fonte**, gravado em `Shot.meta["enquadramento"]` (seção acima).

## Modelos (entram pelo catálogo)

Os geradores entram como `candidato` e são escolhidos por `provider_overrides`. Os medidores locais (enquadramento por Haar e, na conferência, YuNet + SFace) entram como `campeao`: rodam sem escolha explícita (o enquadramento roda na importação) e `catalog.choose` exige campeão.

Ao fim do trabalho `ficha`, a ação "Aprovar ficha" (painel e linha de comando) grava os `CharacterAsset` com papel, nota e tentativa de origem; antes disso nada entra na bíblia. Quando falta um papel e a escolha cai para o `mestre`, o motivo vai nos parâmetros da etapa (a receita não escreve na tentativa).

| Etapa | Capacidade | Candidatos | Custo |
|---|---|---|---|
| Rosto-mestre | `image.generate` (já existe) | Z-Image-Turbo · FLUX.2 klein 4B | grátis com token do Hugging Face |
| Variações mantendo o rosto | `image.edit_identity` (nova) | FLUX.2 klein 4B (já usado no quadro-chave) · Qwen-Image-Edit-2511 (memória não verificada: só depois de testado) | grátis na cota |
| Nota de semelhança (comparar rostos) | `image.face_similarity` (nova) | detector YuNet + reconhecedor SFace do OpenCV Zoo, em CPU | grátis, local |
| Medir enquadramento | `image.framing` (nova, outra capacidade e outro provedor; roda na importação, fora do motor, mas o medidor é escolhido pelo catálogo) | classificadores Haar de frente e de perfil que já vêm no OpenCV instalado (`fabrica/media/cameras.py`) | grátis, local, nada a baixar |

**Licença do modelo de semelhança:** o InsightFace (`buffalo_l`) é só para pesquisa não comercial (R1, itens 105 e 331) e **não entra**. YuNet e SFace são distribuídos com licença permissiva, mas a licença de cada arquivo de pesos é conferida e registrada no catálogo antes de instalar (critério D9). Sem licença comercial clara, a peça não entra.

**Prazo do caminho gratuito:** a conta gratuita do Hugging Face dá cerca de 5 minutos de placa por dia (R5, itens 291 e 313) — algo como 20 imagens. Rostos + ficha mínima cabem em um dia; a padrão, com refações, leva de 2 a 3 dias. Os vídeos do D6 (3 clipes × 2 versões = 6 vídeos) gastam a mesma cota diária: 💭 1 a 2 vídeos por dia, ou seja, mais 3 a 6 dias.

**Divergência assumida em relação ao R5:** a pesquisa recomenda 20–30 candidatos de rosto em três geradores, com voto cego. Aqui são 8, em um gerador gratuito, porque o orçamento é zero. O risco "cara de IA" fica coberto pelo D1 (voto do fundador) e reabre com verba.

## Aceite

| # | Prova | Como se mede |
|---|---|---|
| D1 | Rosto-mestre escolhido entre 8 candidatos gerados **dentro do motor** | tentativas `generativo` de `image.generate`; escolha gravada com data |
| D2 | Ficha mínima gerada pelo motor, com proveniência completa em cada imagem | `CharacterAsset.meta` com os 8 campos; teste falha se faltar algum. `nota_semelhanca` é nula no `mestre` e nas imagens que o medidor não consegue medir (sem rosto, como `maos`, ou rosto menor que ~112 px): essas ficam com estado `manual` e vão para a revisão do fundador |
| D3 | Limiar de semelhança definido com gabarito de verdade | pares de três origens: (a) rótulo do fundador numa telinha "é a mesma pessoa? sim/não", mínimo 30 pares, metade de cada; (b) certamente diferentes: a personagem contra rostos de outras pessoas dos clipes licenciados; (c) certamente iguais: o `mestre` contra recortes e espelhamentos leves dele mesmo. No total, mínimo de **40 pares "pessoas diferentes"** (os do tipo (b) entram na conta), para que um único falso aceite fique em 2,5%. Limiar = o menor valor em que o falso aceite fica ≤ 5% nesses pares; a taxa de falsa rejeição é registrada junto, por ângulo (frente, 3/4, perfil). Tabela 📊 nesta SPEC. Até o fundador rotular, vale o limiar padrão publicado do SFace, marcado 💭 |
| D4 | Imagem ruim é refeita sozinha com semente nova e, se persistir, para para o fundador | testes automáticos com conferente falso: reprova 2× e aprova na 3ª → etapa concluída, 3 tentativas com 3 sementes; enquanto reprovado, nenhuma etapa depois da conferência roda; reprova sempre → depois da 3ª, portão ligado na **conferência** (não na conferida), trabalho `aguardando`, sem laço infinito, cada tentativa registrada com nota e motivo; "aprovar a melhor" com `escolhida` = a 1ª tentativa → a etapa seguinte recebe o arquivo da 1ª, não o da última; pedido de correção humano zera o contador (mais 3 tentativas automáticas); "desistir" → etapa `falhou` |
| D5 | A receita escolhe a referência certa | 9 tomadas rotuladas à mão (3 por enquadramento), de fonte que **não** seja `referencia`: 9 de 9 certas; calibra os limiares 💭 (35%, 12%, 30% de perfil). Teste: importar grava `Shot.meta["enquadramento"]` com `medido_por`, versão e tempo; fonte antiga sem o campo é medida pela API/linha de comando antes de criar o trabalho e gravada; a receita recebe `ficha` nos parâmetros e não abre sessão de banco |
| D6 | A ficha melhora a consistência em vídeo | 3 clipes com direito de uso (frente, virada até perfil, corpo inteiro), cada um gerado com a ficha e com a imagem única, em 480×832 ou mais (no Space gratuito, se aceitar essa resolução; senão espera a placa do degrau 2 da SPEC-003, dentro do crédito grátis: US$ 0 do bolso, custo de tabela no teto acumulado). Semelhança média do rosto contra o mestre em 10 quadros por clipe: **maior com a ficha por margem de pelo menos 0,03 (💭, a mesma tolerância do clipe de frente)** nos clipes de virada/3-4 (que, pela regra "de lado" do enquadramento, recebem `tres_quartos_*`/`perfil` primeiro, e não o `mestre`) e de corpo inteiro; no clipe de frente, **igual dentro da tolerância** (💭 diferença ≤ 0,03), porque a entrada é a mesma imagem `mestre`; e acima do limiar do D3. Limite do medidor: rosto com menos de ~112 px de largura não é medido com confiança (o SFace trabalha em 112×112); quadro assim sai como "não medido", nunca como nota baixa. O fundador vota às cegas (A/B). Tabela 📊 |
| D7 | Custo e tempo medidos por ficha | mínima e padrão no caminho gratuito: tempo de placa e dias de cota. A completa fica 💭 |
| D8 | Nenhuma pessoa real vira rosto-mestre | o `mestre` só aceita a saída de `image.generate` de um trabalho `rostos` sem NENHUMA imagem de entrada (nem referência, nem quadro de vídeo), com evidência `generativo` (o provedor `arquivo` também atende `image.generate` e marca `externo`: recusado). Quadro-chave da `modelar` nunca pode virar `mestre`. Testes: envio manual para `mestre` e tentativa de promover um quadro-chave a `mestre` são recusados com mensagem em português. Envio para outros papéis fica `externo` e exige `nao_e_pessoa_real` gravado com data |
| D9 | Licença de cada peça nova registrada | campo `licenca` no catálogo para o modelo de semelhança, o medidor de enquadramento e cada gerador |
| D10 | Bíblia validada | teste recusa idade < 21 e título regulamentado; ficha não é aprovada sem `nao_e_pessoa_real` e `busca_reversa` |

## Riscos

- **O modelo aberto deriva o rosto em perfil e de baixo.** Ponto fraco conhecido; o D6 mede. Se falhar, as saídas são a régua paga ou LoRA, ambas com verba.
- **A nota de semelhança é menos confiável em perfil** (💭 hipótese: não há fonte no repositório). Por isso o D3 registra os erros por ângulo.
- **Rosto pequeno não é medido.** Abaixo de ~112 px de largura o SFace não é confiável; tomada assim sai "não medido" (D6).
- **Rosto parecido com alguém real por acaso.** A fábrica não promete detectar. A caixa "fiz a busca reversa", com data, é obrigatória para aprovar a ficha.
- **Regra de publicidade.** Avatar de IA em anúncio pede identificação clara (regra do CONAR; texto não conferido na fonte). Aviso fixo na tela da ficha. Não é parecer jurídico.
- **Resolução.** O R5 pede 2K; os serviços gratuitos entregam cerca de 1 megapixel. Suficiente para vídeo em 360–720p; registrado como limitação.
- **"Refazer igual" não é garantido** no serviço gratuito: o que fica gravado é o nome do serviço, não a versão exata dos pesos.

## Ordem de construção

Os passos 1 a 5 não dependem de chave nem de dinheiro. O 6 e o 7 pedem o token gratuito do Hugging Face.

1. Formato da bíblia, lista fechada de papéis (`frente` antigo lido como `mestre`), `meta` das imagens, validações (D10) e regra do `mestre` (D8).
2. Motor: trabalho sem fonte (`plan` com fonte opcional); semente por tentativa.
3. Motor: laço "conferir e refazer" com o campo `veredito` e conferente falso (D4).
4. Receitas `rostos` e `ficha` com simulado; ação `escolher_mestre`.
5. Enquadramento medido na análise da fonte (`image.framing`, `Shot.meta`); a API passa `ficha = {papel: id do artefato}` e a `modelar` escolhe a referência (D5). Nota de semelhança local (`image.face_similarity`). Licenças conferidas antes (D9).
6. Provedores reais gratuitos; D1, D2, D3, D7.
7. Tela "Personagem" no painel, com a telinha de rótulo do D3; D6.

## Histórico de julgamento

| Data | Nota | O que mudou depois |
|---|---|---|
| 2026-12-09 | 56/100 | Seção "Mudanças no motor"; InsightFace fora por licença; D6 e D8 com número e teste; produto e nitidez fora do escopo; nomes de capacidade iguais aos do código; formato da bíblia; tabela de enquadramento; orçamento US$ 0 |
| 2026-12-09 | 76/100 | Ver parecer abaixo |
| 2026-12-09 | 77/100 | Ver segundo parecer abaixo |

## Parecer do juiz independente (2026-12-09)

Nota recebida: **76/100**. Bloqueadores e como foram resolvidos nesta revisão:

- Receita "olhava o primeiro quadro", que não existe na hora do plano → enquadramento medido na análise da fonte e gravado em `Shot.meta["enquadramento"]`.
- D6 impossível no clipe de frente → maior com a ficha nos clipes de lado e corpo inteiro, igual dentro da tolerância de frente; rosto < ~112 px sai "não medido".
- Laço "conferir e refazer" sem contrato → campo `veredito`, `confere` + `max_tentativas`, refação pelo caminho do `redo_task`, parada em `aguardando` sem estado novo (D4).
- Código atual descrito errado → quem escolhe a imagem hoje é a API; a receita passa a escolher; `frente` antigo vale como `mestre`; ficha nova só com `mestre`.
- D3 sem gabarito → pares rotulados pelo fundador + pares certamente diferentes e certamente iguais; falso aceite ≤ 5%; padrão do SFace 💭 até rotular.
- Menores → semente base + (tentativa − 1); `nota_semelhanca` nula no `mestre`; D8 pela evidência; `image.framing` separado de `image.face_similarity`; cota do D6 estimada; preço e CONAR marcados como não conferidos; `Job.source` já anulável, `plan` com fonte opcional.

## Segundo parecer (2026-12-09)

Nota recebida: **77/100**. Bloqueadores e como foram resolvidos:

- Laço "conferir e refazer" com buracos → reprovado não libera a conferência; ao esgotar, portão na etapa de conferência e trabalho `aguardando`; "aprovar a melhor" grava `escolhida` e `last_good_attempt` passa a respeitá-la; correção humana zera o contador; "desistir" → `falhou` (D4 cobre tudo com conferente falso).
- D6 sem diferença mensurável no clipe de virada → `lado` no enquadramento (perfil em ≥ 30% dos quadros = de lado, 💭), que manda `tres_quartos_*`/`perfil` primeiro.
- Brecha do D8 → `mestre` só aceita saída de `image.generate` de trabalho `rostos` sem nenhuma imagem de entrada; quadro-chave da `modelar` recusado (teste).
- Menores → citações por nome de função; `image.framing` grava `medido_por`, versão e tempo e é escolhido pelo catálogo; `provider_overrides` até haver campeão; receita pura, ficha resolvida pela API/linha de comando; limiares 💭; "US$ 0 do bolso" com custo de tabela no teto; D3 com 40 pares "pessoas diferentes".

**Terceiro parecer (2026-12-09): 90/100, aprovada, sem bloqueador.** Melhorias aplicadas nesta revisão: correção humana desliga o portão da conferência; a refação automática preserva a nota do fundador; medidores locais entram como `campeao`; quem grava a ficha é a ação "Aprovar ficha"; margem mínima no D6.

## Conferência (2026-12-10): primeira ficha com gerador real

Personagem de demonstração **Lia** (`chr_05007785aa28`, projeto `bancada`), sintética: criada só de texto, sem foto de ninguém. Tudo pela linha de comando da fábrica (trava de gasto e registro de tentativas valendo). O caminho gratuito (Hugging Face) seguia sem token; foi usado o gerador pago da OpenAI, com teto de US$ 0,90 para esta prova. Para a ficha entrou o provedor `openai-identidade` (`image.edit_identity`, mesmo modelo do `openai-imagem`, com o rosto-mestre como referência de identidade), registrado no catálogo como `candidato`.

- Rostos: `job_eb619e2ec7d2`: 4 candidatos com `openai-imagem` (gpt-image-2.6-sunburst, 864×1536, qualidade medium), cerca de 10 s e US$ 0,028 cada. O escolhido foi o `rosto01`: o cabelo na altura do ombro bate com a bíblia, a pele tem textura real e o rosto está inteiro e nítido; tem leve inclinação de cabeça. Montagem: `dados/insumos/prova5/rostos.jpg`.
- Ficha mínima: `job_f9fd5e3337e7`. Conferente YuNet + SFace local, limiar 0,363 (padrão publicado, 💭 até o D3). Montagem com as notas: `dados/insumos/prova5/ficha.jpg`.
- Quadro-chave com a ficha em uso: `job_a76f21330b39` (clipe `src_262264050c71`, tomada t000 medida como `meio`, de frente), `openai-quadro`, 17 s, US$ 0,047. Parado no portão, sem aprovar. Como a ficha ainda não foi aprovada, entrou só o `mestre`, e o motivo ficou nos parâmetros da etapa ("a ficha não tem meio_corpo; usei mestre"): é a regra de queda para o mestre funcionando. Montagem: `dados/insumos/prova5/quadro_lia.jpg`.

📊 Por papel (custo medido pelo uso informado pela OpenAI):

| Papel | Tentativas | Nota (SFace) | Largura do rosto | Tempo | Custo |
|---|---|---|---|---|---|
| mestre (rosto01 de 4) | 1 | régua | — | 10,5 s | US$ 0,0282 |
| tres_quartos_esq | 1 | 0,839 | 387 px | 12,8 s | US$ 0,0388 |
| tres_quartos_dir | 1 | 0,763 | 389 px | 14,3 s | US$ 0,0388 |
| perfil | 1 | 0,576 | 333 px | 13,4 s | US$ 0,0388 |
| meio_corpo | 1 | 0,890 | 266 px | 12,3 s | US$ 0,0388 |
| corpo_inteiro | 1 | 0,844 | 125 px | 11,5 s | US$ 0,0388 |

Total: rostos US$ 0,113 + ficha US$ 0,194 + quadro-chave US$ 0,047 = **US$ 0,354**. A conferência rodou de verdade: 5 notas, em 0,1 a 1,8 s cada, em CPU. Nenhuma imagem foi refeita, porque todas passaram do limiar logo na primeira tentativa. Por isso o laço de refação real não chegou a ser exercitado com o gerador pago; ele já é coberto pelo D4.

Olhando cada imagem ao lado do mestre: as cinco são a mesma pessoa. Sardas, brincos de argola, a pinta no pescoço, as sobrancelhas e o cabelo se mantêm. A 3/4 direita parece um pouco mais velha (mais marcas nos olhos) e com o cabelo mais avermelhado, e é a de nota mais baixa entre as de frente. O perfil tem a nota mais baixa (0,58), o que concorda com o risco "nota menos confiável em perfil": a olho é a mesma pessoa. No corpo inteiro, o rosto tem 125 px, perto do limite de medição (~112 px). Não vi defeito nas mãos: braços cruzados no meio corpo e mãos no bolso no corpo inteiro. A calça muda de cor (jeans azul no meio corpo, preto no corpo inteiro); a roupa está em "pode mudar". A nota concordou com o olho na ordem (perfil < 3/4 dir < 3/4 esq ≈ corpo < meio).

Critérios, com o que foi provado de verdade:

| # | Situação |
|---|---|
| D1 | **Parcial:** rosto-mestre escolhido dentro do motor entre candidatos `generativo` de `image.generate`, com data gravada; foram 4 candidatos, não os 8 da SPEC (economia), e por gerador pago, não gratuito |
| D2 | **Cumprido na geração:** ficha mínima gerada pelo motor, com tentativa, modelo, versão, pedido e nota em cada tentativa. A gravação nos `CharacterAsset` espera a aprovação da ficha, que espera a caixa de busca reversa (do fundador, não marcada por mim) |
| D3 | **Não cumprido:** vale o limiar padrão 0,363 (💭); nenhum par rotulado ainda |
| D5 | **Parcial:** o enquadramento medido escolheu o caminho certo na tomada t000 (`meio` → `meio_corpo`, `mestre`, com a queda registrada); as 9 tomadas rotuladas à mão continuam faltando |
| D7 | **Medido no caminho pago:** ficha mínima com 1 tentativa cada = 66,9 s de máquina e US$ 0,19 (US$ 0,31 com os 4 rostos); pior caso, se todas fossem refeitas 3 vezes, ≈ US$ 0,58 + rostos. O caminho gratuito segue sem medida (sem token) |
| D9 | **Cumprido:** `licenca` no catálogo para YuNet/SFace, o Haar, os geradores e o `openai-identidade` |
| D6 | Não feito (precisa de modelo de vídeo) |

Tela "Personagem" no painel (passo 7): pronta, conferida com simulados pelo passeio no navegador (`web/e2e/fluxo.mjs`, passo 3b). A telinha de rótulo do D3 ainda não existe.

## Ficha completa (versão 2), 2026-12-10

Por quê: o dono quer a mesma influenciadora do vídeo 1 ao 500, com vários ângulos, corpo inteiro e dentes bonitos e naturais. Na prova de 2026-12-10 os dentes do quadro-chave copiaram o espaço entre os dentes da atriz do vídeo original. Pesquisa: [R8](../pesquisa/R8-ficha-consistencia-e-agendamento.md). Esta seção descreve **só o que o código faz hoje**. Legenda: 📊 medido · 🧮 calculado · 💭 estimado/não calibrado.

### O que o código faz

1. **Bíblia com campos novos, todos opcionais** (`ficha._erros_campos_v2`): `dentes` (texto até 600 letras; vazio = padrão `DENTES_PADRAO`), `tracos_a_ignorar` (lista de textos), `roupa_assinatura` (texto; vazio = 1º item do `guarda_roupa`), `cenario_padrao` (texto), `voz` (`provedor`, `modelo`, `voz_id`, `ajustes` {nome: número/texto/sim-não}, `amostra`; o formato antigo `tom/bordoes/velocidade` continua aceito). A voz só é guardada e validada; nenhum serviço é chamado. Personagem antiga sem esses campos continua válida.
2. **Ficha em níveis** (`ficha.papeis_do_nivel`). `minima` e `padrao`: as mesmas listas de antes, com os mesmos pedidos. `completa`: 31 poses + o rosto-mestre = **32**, em 7 grupos (`ficha.POSES_COMPLETA`): `giro` 7 (3/4 esq., 3/4 dir., perfil esq., perfil dir., de cima, de baixo, nuca), `expressoes` 9 (sorriso fechado, sorriso com dentes de frente, sorriso com dentes 3/4, riso, falando "A", falando "O", surpresa, séria, olhos fechados), `dentes` 1 (close da boca), `corpo` 6 (inteiro de frente, 3/4, perfil, costas; meio corpo; sentada), `maos` 3, `roupa` 2 (roupa assinatura), `cenario` 3 (cenário padrão vazio). Cada pose tem chave estável (o papel), grupo, rótulo em português, pedido em inglês (fundo cinza-claro, luz difusa, roupa neutra igual em todas menos as da roupa assinatura) e tipo de conferência. Toda pose de boca aberta leva no pedido a descrição `dentes` da bíblia ou o padrão; `tracos_a_ignorar` entra como "Never add these traits". Roupa ou cenário pedidos sem texto na bíblia: erro que diz qual campo escrever.
3. **Âncoras** (`recipes._plan_ficha`). Toda imagem tem como entrada `referencia` = o rosto-mestre congelado; nenhuma é gerada a partir de outro resultado. **Única exceção declarada:** as 5 poses do grupo `corpo` depois do `corpo_inteiro` recebem também `corpo` = o corpo inteiro de frente (o "corpo-mestre"): o do mesmo trabalho, só depois de ele passar pela conferência (`depends_on` inclui `corpo_inteiro/conferir`), ou o já aprovado numa versão anterior (`corpo_mestre`). Sem nenhum, a pose usa só o mestre e grava `motivo_ancora`. O `openai-identidade` manda o corpo-mestre como 2ª imagem de personagem.
4. **Conferência honesta por tipo** (`ficha.conferencia_de`). `rosto` (frente e 3/4, expressões, meio corpo, corpo de frente/3/4, sentada, roupa): YuNet+SFace local com o limiar do conferente (0,363, 💭 até o D3). `angulo` (perfil esq./dir., de cima, de baixo, corpo de perfil e o `perfil` antigo da mínima): o mesmo medidor com **limiar próprio 0,30, 💭 não calibrado**, configurável por `limiar_angulo` (o `limiar` geral vale para ângulo só se for o único informado); a etapa grava `limiar_calibrado: false`. `olho` (nuca, costas, mãos, close de dentes, cenário): **não há medidor local**; a imagem para num portão e, ao aprovar a ficha, fica `conferido_por: "olho"`, `estado: "manual"`, sem nota. Gancho do juiz por IA (`juiz_olho = "ia"` + modelo de `judge.vision`): acrescenta uma etapa `conferir-ia` com critérios próprios por tipo (dentes, mãos, cenário, costas), e o portão passa para ela; **desligado por padrão**, e ligar sem escolher o modelo dá erro antes de gastar.
5. **Gerar por grupo, com custo antes.** CLI: `fabrica personagem ficha <id> --nivel completa --grupos expressoes,dentes [--so-estimar]`; API: `POST /api/personagens/{id}/ficha` e `/ficha/estimar` com `tamanho: "completa"` e `grupos`; painel: caixas por grupo com o custo de cada uma. A estimativa usa o mesmo cálculo de antes (`_estimar_tarefa`), devolve `por_grupo` com mínimo (1 tentativa) e pior caso (cada imagem medida refeita até 3 vezes; as de "olho" não têm refação automática). Tudo roda pela trava de gasto do motor.
6. **Versão da ficha** (`personagens.aprovar_ficha`). Cada aprovação cria a versão seguinte (1, 2, 3…), gravada na bíblia (`ficha_versao`, `ficha_aprovada.versao`, histórico `ficha_versoes` com trabalho, papéis e tentativas usadas). Imagem de papel refeito **não é apagada**: fica com `substituida_na_versao = N`, fora de uso; os papéis não tocados seguem na versão nova. Trabalho criado depois de uma aprovação é o rascunho da versão seguinte (`ficha_versao_base`); a versão anterior continua em uso até a nova ser aprovada. Aprovar de novo o mesmo trabalho sem nada mudado é recusado. Salvar a bíblia pelo painel nunca apaga nem troca essas chaves. Todo trabalho que usa o personagem (`modelar` e `criar`, pela API e pela linha de comando) grava `ficha_versao` nos parâmetros; `ficha_versao` e `dentes` vindos do cliente da API são recusados (como `ficha`).
7. **Uso da ficha no quadro-chave da `modelar`** (`ficha.referencias_do_quadro`). Até `referencias_personagem` imagens (padrão 4, de 1 a 8): o ângulo mais próximo do enquadramento medido (continua sendo a imagem principal, para provedor de uma imagem só), o rosto-mestre sempre, o sorriso com dentes de frente e o close de dentes quando existirem, o corpo inteiro quando a tomada é de corpo. Na ficha completa o perfil é o do lado certo (`perfil_esq/dir`); na mínima, o resultado é igual ao de antes. As imagens vão em `personagens` e o provedor de quadro (OpenAI e Gemini) passou a lê-las (antes só a principal era enviada). A API recusa antes de gastar se passar do limite do provedor (`max_personagens` do Gemini: 4). `dentes` da bíblia vai em `params["dentes"]` do quadro-chave. O juiz `conferir-ia` recebe o sorriso com dentes e o close de dentes como PERSONAGEM, mesmo se o corte de imagens do quadro os deixou de fora.
8. **Painel** (`Personagem.tsx`): progresso "N de 32" por grupo, versão em uso, quantas imagens foram conferidas pelo medidor × "para conferir no olho" (e pelo juiz por IA, se houver), caixas de grupo com custo antes de gerar, rótulo "Rascunho da versão N+1", "Aprovar de novo como versão N+1", e os campos novos da bíblia. Imagem sem medidor mostra "sem medidor: conferir no olho", nunca uma nota.

### Números

- 🧮 Custo estimado com `openai-identidade` (864×1536, medium; tabela de tokens do provedor, que **erra para cima**: na prova5 a estimativa era US$ 0,061 por imagem e o medido 📊 US$ 0,039):

| Grupo | Imagens | Mínimo (1 tentativa) | Pior caso (refações) |
|---|---|---|---|
| giro | 7 | US$ 0,43 | US$ 1,16 |
| expressões | 9 | US$ 0,55 | US$ 1,65 |
| dentes | 1 | US$ 0,06 | US$ 0,06 |
| corpo | 6 (5 com corpo-mestre: 2 imagens de entrada) | US$ 0,45 | US$ 1,19 |
| mãos | 3 | US$ 0,18 | US$ 0,18 |
| roupa | 2 | US$ 0,12 | US$ 0,37 |
| cenário | 3 | US$ 0,18 | US$ 0,18 |
| **ficha completa** | **31 + mestre** | **US$ 1,97** | **US$ 4,79** |

  Pelo custo medido da prova5 (📊 US$ 0,039 por imagem), a completa sem refações ficaria 💭 perto de US$ 1,2–1,4.
- 💭 Limiar de ângulo 0,30: não calibrado (o único dado é o perfil da prova5, 📊 0,576 com SFace).
- **Nenhuma ficha completa foi gerada com gerador pago ainda.** Tudo acima foi testado com provedores simulados e conferentes falsos.

### Aceite (cada critério com o teste que cobre)

| # | Critério | Teste |
|---|---|---|
| V1 | Bíblia aceita os campos novos, recusa formato errado com erro por campo; personagem antiga continua válida | `tests/test_ficha_completa.py::test_biblia_aceita_campos_novos_e_recusa_formato_errado` |
| V2 | Salvar a bíblia não apaga nem troca a versão da ficha | `test_salvar_biblia_nao_apaga_a_versao_da_ficha` |
| V3 | Completa = 32 imagens em 7 grupos (7/9/1/6/3/2/3); mínima igual a antes; grupo inválido recusado | `test_ficha_completa_tem_32_imagens_em_7_grupos` |
| V4 | Toda imagem parte do mestre congelado; só as poses de corpo depois da 1ª usam o corpo-mestre, depois da conferência dele | `test_toda_imagem_parte_do_mestre_congelado_e_so_o_corpo_ancora_no_corpo_mestre` |
| V5 | Conferência por tipo: rosto com o limiar do conferente; ângulo com 0,30 não calibrado e configurável; sem medidor = portão, nenhuma nota inventada; juiz IA desligado por padrão | `test_conferencia_honesta_por_tipo_de_pose`, `test_gancho_do_juiz_ia_nas_imagens_sem_medidor` |
| V6 | Dentes da bíblia (ou o padrão) em toda pose de boca aberta e só nelas; roupa e cenário da bíblia; erro claro se faltarem | `test_pedido_leva_os_dentes_so_com_boca_aberta_e_usa_a_biblia` |
| V7 | Quadro-chave com até 4 imagens (ângulo, mestre, dentes, corpo); juiz recebe os dentes; `dentes` no quadro-chave; mínima igual a antes | `test_quadro_chave_recebe_ate_4_imagens_com_mestre_e_dentes`, `test_modelar_passa_dentes_e_imagens_da_ficha_ao_quadro_e_ao_juiz`, `tests/test_ficha.py::test_receita_modelar_escolhe_por_tomada_sem_abrir_banco` |
| V8 | Provedores enviam de fato as várias imagens (quadro: lista `personagens`; ficha: mestre + corpo-mestre) | `test_provedores_mandam_as_varias_imagens_da_ficha` |
| V9 | Versão: aprovar cria v1, v2…; rascunho não mexe na aprovada; a substituída fica guardada; aprovar sem mudança é recusado; "olho" nunca aparece como medido | `test_versao_da_ficha_congela_e_rascunho_nao_mexe_na_aprovada` |
| V10 | Trabalhos gravam `ficha_versao` e `dentes`; o cliente não consegue mandá-los | `test_trabalhos_que_usam_o_personagem_gravam_a_versao_da_ficha` |
| V11 | Custo por grupo antes de gerar (mínimo e pior caso), sem gravar nada; juiz IA sem modelo dá erro antes | `test_estimativa_por_grupo_antes_de_gerar` |

### Lacunas abertas

- **LoRA por personagem** (segundo trilho do R8, ~US$ 2–6 por treino na fal): não feito; só depois de uma ficha completa congelada e aprovada, e com aviso de gasto.
- **Juiz só de boca com refação local** (recorte da boca comparado com o close de dentes, perguntas sim/não, refazer só a região da boca): não feito. Hoje há o critério de dentes no juiz do quadro-chave inteiro e o gancho do juiz IA para o close de dentes da ficha.
- **Identidade a partir de vídeo curto** (jeito, gestos; HeyGen/Kling/Sora no R8): não feito.
- Limiar de ângulo e o do D3 sem calibrar; canário de regressão por versão de modelo (R8 item 3.4) não existe.
- Imagem enviada pelo painel para um papel (`adicionar_imagem`) ainda não cria versão nova da ficha.

## Ficha feita fora e importada (2026-12-10)

Por quê: o dono quer a ficha "triplo A", feita uma vez por projeto, e sugeriu gerar as imagens no plano de assinatura do ChatGPT (sem custo extra; a API da OpenAI estava sem saldo) e importar. Esta seção descreve só o que o código faz hoje.

### Resultado para o fundador

1. `fabrica personagem pedidos <chr_id> [--nivel completa] [--grupos giro,corpo] [--pasta <destino>] [--todos]` cria uma pasta (padrão `dados/fichas-externas/<nome>/`) com `LEIA-ME.md` (passo a passo em português simples), `PEDIDOS.md` (pedidos numerados, cada um com nome do arquivo a salvar, o que anexar, como será conferido e o texto em inglês) e o rosto-mestre como `00-rosto-mestre.png`. Sem rede, sem custo. Poses já aprovadas na ficha em uso ficam de fora (`--todos` inclui). Pose cujo pedido precisa de um campo vazio da bíblia (cenário, roupa assinatura) fica de fora com o motivo escrito.
2. `fabrica personagem importar <chr_id> <pasta> [--provedor-conferente ...] [--todos]` casa cada arquivo com a pose pelo nome, recusa com motivo o que não casar ou não for imagem (sem parar no primeiro erro), lista o que falta, confere cada imagem com rosto contra o rosto-mestre pelo motor e deixa o trabalho `ficha` pronto para o passo que já existia: `fabrica personagem aprovar-ficha` (declarações da bíblia, versão nova).
3. `fabrica modelar ... --modo-referencia trocar|movimento --instrucao "o que muda"` (antes só pela API).

### Decisões

| # | Decisão | Alternativa | Nota |
|---|---|---|---|
| E1 | O texto de cada pedido é `ficha.pedido_completo` (mesma fonte do motor); a bíblia do pedido sai de `personagens.biblia_do_pedido`, usada também por `criar_ficha` | Pedidos reescritos "para o ChatGPT" | 95 (uma verdade só; a alternativa, 60) |
| E2 | Número FIXO por pose = posição em `POSES_COMPLETA` (01 a 31; 00 = rosto-mestre). O corpo-mestre (18) vem antes das poses que ancoram nele (19 a 23). Nome `NN-<papel>.png`, ':' vira '-'; a volta é única (`ficha.papel_do_nome`); maiúsculas e extensão .jpg/.jpeg/.webp também casam | Numerar pela ordem do pacote | 90 (o nome não muda quando o pacote pula grupos; a alternativa, 55) |
| E3 | Poses de corpo saem com a frase da "Image 2" e o LEIA-ME manda anexar `18-corpo_inteiro.png` (ou `00-corpo-mestre.png`, cópia do corpo já aprovado) | Só o rosto-mestre | 85 |
| E4 | Importar cria um trabalho `ficha` normal (completa, só as poses presentes, `params.externa`, `max_tentativas = 1`) e grava cada imagem como a tentativa da etapa `.../gerar` por `engine._store_result`: provedor `arquivo`, modelo "arquivo externo", tempo, custo 0 com a base escrita, evidência `externo`, procedência registrada. A conferência roda pelo motor (`run_job`) | Rodar o provedor `arquivo` pelo motor (`refazer --arquivo`, rota `entregar`) | 75. **Divergência do pedido:** o provedor `arquivo` só atende `image.keyframe` no catálogo e no código (`arquivo.py` não aceita `image.edit_identity`), e `catalogo/modelos.yaml` estava bloqueado (outro agente). Próximo passo: entrada `arquivo-ficha` (`image.edit_identity`, provedor `arquivo`) no catálogo + a capacidade em `arquivo.py`; aí `_entregar_arquivo` passa a usar o motor sem mudar o resultado |
| E5 | Reprovada pelo conferente NÃO entra: com 1 tentativa, ela para no portão; `aprovar_ficha` (só em trabalho `externa`) ignora essas etapas e aceita o trabalho "aguardando" só por elas. A orientação diz "gere de novo e salve com o mesmo nome". "Aprovar a melhor mesmo assim" naquela etapa (ação explícita) a traz de volta, marcada como reprovada e aceita | Recusar a importação inteira | 85 |
| E6 | Imagem aprovada leva `evidencia` = pior entre `externo` e a do mestre, `procedencia` = "feita fora (ChatGPT) e enviada por você", `feita_fora: true`, provedor `arquivo` | Rotular como `generativo` | 100 (regra de evidência honesta) |
| E7 | Segurança da pasta: só o 1º nível; atalho/link/junção, subpasta, nome fora do formato, dois arquivos para a mesma pose, arquivo > 25 MB, assinatura que não é PNG/JPG/WEBP e arquivo que o ffmpeg não lê são recusados com motivo; a imagem é regravada como PNG antes de entrar | Confiar na extensão | 95 |
| E8 | Só nível completa | Também mínima/padrão | 80 (a régua do dono é a completa) |
| E9 | `--modo-referencia` aceita só `trocar` e `movimento` (nomes antigos ficam só para trabalhos já criados); `--instrucao` vazia não entra | Aceitar os nomes antigos | 85 |

### Aceite

| # | Critério | Teste (`tests/test_ficha_externa.py`) |
|---|---|---|
| X1 | Nomes de arquivo únicos e reversíveis para os 31 papéis; número errado, extensão perigosa e caminho não casam; dica com o nome certo | `test_nomes_de_arquivo_reversiveis_para_os_31_papeis` |
| X2 | Pacote pela linha de comando: 31 pedidos com o MESMO texto de `pedido_completo`, numerados, corpo-mestre antes das poses que ancoram nele (e pedindo o anexo dele), rosto-mestre copiado, LEIA-ME; filtro por grupo | `test_pacote_tem_os_mesmos_pedidos_da_ficha_na_ordem_certa` |
| X3 | Pacote lista o que falta na bíblia e pula o já aprovado (`todos` inclui) | `test_pacote_avisa_o_que_falta_na_biblia_e_pula_o_ja_aprovado` |
| X4 | Importação grava `externo` (nunca `generativo`), provedor `arquivo`, custo 0 em todas as tentativas, sem refação; pedido da etapa = do pacote; conferência pelo motor com o conferente pedido; reprovada não entra, com nota e orientação; a ficha importada é aprovada como v1 e a reimportação da reprovada vira v2 | `test_importacao_grava_externo_sem_custo_e_reprovada_nao_entra` |
| X5 | Arquivo que não é imagem (mesmo com extensão .png ou cabeçalho falso), nome desconhecido, número errado, `.lnk` e subpasta são listados com motivo; arquivos do pacote ignorados; "Faltam N" | `test_importacao_recusa_o_que_nao_e_imagem_e_lista_o_que_sobrou` |
| X6 | Nenhuma imagem válida (GIF disfarçado, arquivo grande demais) ou pasta inexistente: erro claro e nenhum trabalho criado | `test_importacao_sem_nenhuma_imagem_valida_nao_cria_trabalho` |
| X7 | Link na pasta não é seguido (pulado se o Windows não deixa criar link) | `test_link_na_pasta_nao_e_seguido` |
| X8 | Conferente simulado não julga rosto-mestre de verdade (regra existente vale na importação) | `test_conferente_simulado_nao_julga_rosto_mestre_de_verdade` |
| X9 | `modelar --modo-referencia movimento --instrucao` chega em `params["modo"]`/`params["instrucao"]`; modo inválido recusado | `test_modelar_cli_passa_modo_de_referencia_e_instrucao` |

Prova real: pacote da Lia (`chr_05007785aa28`) gerado em `dados/fichas-externas/lia/` com 28 pedidos (o grupo cenário ficou de fora: a bíblia não tem `cenario_padrao`).

### O que fica de fora

- Botão no painel ("Baixar pacote" e "Importar pasta"): próximo passo; `web/` não foi tocado. A API também não tem rota ainda.
- Provedor `arquivo` para `image.edit_identity` no catálogo (ver E4).
- Se alguém usar "refazer" numa etapa `.../gerar` de um trabalho importado, o motor gera com o campeão de `image.edit_identity` (pode ser pago). A refação automática não acontece (`max_tentativas = 1`).
- Trabalho importado com reprovada continua "aguardando" no painel depois de aprovado.
- Nenhuma importação real feita ainda (falta o dono gerar as imagens no ChatGPT).
