# SPEC-016 · Padrões do projeto (as configurações que valem para todo vídeo)

**Estado:** proposta, 2ª versão (aguarda segundo julgamento) · **Aberta em:** 2026-12-10 · **Nível:** CRÍTICO (cria o teto por vídeo e o estado "parado" no motor; decide o que entra em centenas de vídeos sem o fundador olhar campo a campo)

Orçamento: **US$ 0**. Tudo se prova com provedores simulados e testes automáticos; nenhuma chamada paga.
Depende de: SPEC-004 (ficha versionada, já construída), SPEC-006 (legendas), SPEC-008 (juiz), SPEC-015 (referências e versões). É pré-requisito da SPEC-009 (fila em lote) e da SPEC-011 (revisão e publicação). **O mecanismo de parada por teto (`TetoAtingido`, estado `parado`) nasce aqui**; a SPEC-009 só acrescenta os tetos de dia e de lote em cima dele.

## Objetivo (3 linhas)

1. O fundador define **uma vez por projeto** personagem (e versão da ficha), roupa, cenário, voz, idioma, legenda, juiz, versões, modelos e tetos; todo vídeo novo nasce com isso.
2. Ele troca qualquer item **só para um vídeo** (ex.: cenário novo) sem mudar o padrão, e muda o padrão sem mexer nos vídeos já criados.
3. Cada trabalho **grava os padrões que usou**, para o vídeo 500 poder ser comparado campo a campo com o vídeo 1.

## O que já existe (conferido no código em 2026-12-10)

| Peça | Onde | Situação hoje |
|---|---|---|
| `Project.settings` (JSON) | `fabrica/db.py` | existe, sempre vazio; a API só devolve como `config` (`api.py`, `_project`) |
| `Project.language` | `db.py` | existe (`pt-BR`), nenhuma receita lê |
| Padrão de cada campo do formulário | `Campo.padrao` em `recipes.py` | um dos dois "padrões da fábrica" |
| Padrão escrito dentro do plano | `recipes.py`: `params.get("aprovar_quadro", True)`, `_inteiro(params, "max_tentativas", 3, …)`, `params.get("juiz") or "nenhum"`, `params.get("aprovar_roteiro", True)` | o outro "padrão da fábrica"; hoje nada garante que é igual ao `Campo.padrao` |
| Campeão por capacidade | `catalogo/modelos.yaml` + `catalog.choose` | lido **na hora de rodar**; `video.replace_character` **não tem campeão** (só `candidato`/`bancada`) |
| Escolha de modelo por trabalho | `Task.provider_override` | existe |
| **Ficha versionada** | `personagens.py`: `aprovar_ficha` cria a versão N+1; as imagens antigas **não são apagadas**, ganham `meta.substituida_na_versao`; cada imagem nova grava `meta.ficha_versao` e `meta.grupo`; a bíblia guarda `ficha_versao` e o histórico `ficha_versoes` (versão, data, trabalho, papéis, ids das tentativas). `versao_da_ficha` trata a ficha antiga como v1 | **já existe** |
| Versão da ficha gravada no trabalho | `params_do_personagem` grava `ficha`, `personagem_id`, `ficha_versao` (e `dentes`) em todo trabalho com personagem; `api.py` (`_PARAMS_SO_DO_SERVIDOR`) recusa `ficha_versao` vindo do cliente | **já existe** |
| Ficha da versão N | `ficha_do_personagem` só enxerga as imagens **ativas** (versão atual); o histórico só lista os papéis tocados em cada versão | **falta**: montar a ficha completa de uma versão antiga |
| Roupa assinatura e cenário padrão na ficha | `ficha.py`: papéis `roupa:assinatura_meio_corpo`, `roupa:assinatura_corpo_inteiro`, `cenario:frente`, `cenario:esquerda`, `cenario:direita` (grupos `roupa` e `cenario` da ficha `completa`) | existem como imagens da ficha; **a `modelar` ainda não os usa** |
| Portão de roteiro | `criar`: `gate=bool(params.get("aprovar_roteiro", True))`, `gate_tipo="texto"`; a CLI tem a opção `aprovar_roteiro` | **furo**: `aprovar_roteiro=false` desliga a leitura do roteiro escrito por IA |
| Teto de gasto | `gastos.autorizar` lança `NotCharged` dentro de `engine._prepare`; `_run_task` grava isso como **tentativa falha** (`_record_cannot_start`) | não há teto por vídeo; teto estourado vira falha |
| Laço de execução | `run_job`: `while True` pega a primeira etapa `pendente`/`desatualizado` com dependências liberadas | se uma etapa barrada só voltasse a `pendente`, o laço a pegaria de novo **sem fim** |
| Tamanho das tomadas | decidido **na importação**: `services.import_source(max_shot_seconds=…)`, padrão `config.max_shot_seconds = 10` | antes de existir trabalho |
| Opções da linha de comando | `cli.py` | têm padrão fixo (ex.: `--juiz` cai em `nenhum`), o que passaria por cima do projeto |

## Decisões (com o porquê)

1. **Precedência: o que o trabalho diz > padrão do projeto > padrão da fábrica.** É a regra que o fundador pediu ("usar sempre as configurações do projeto, a não ser que eu troque neste vídeo").
2. **Padrão da fábrica não é materializado.** Quando nem o trabalho nem o projeto dizem nada, a junção **não escreve valor** em `params`: grava só a origem `fabrica` na fotografia e deixa o plano decidir, como hoje. Para o painel mostrar o valor certo, um teste obriga `Campo.padrao` a ser igual ao padrão escrito no plano para cada campo da tabela de campos. Por quê: com duas fontes de padrão, materializar uma delas poderia gravar um valor que o plano não usa.
3. **Travas não são padrões e não são parâmetros que se desligam.** Lista fechada: selo de IA; "referência não sai da máquina"; teto da instalação; **portão de leitura do roteiro escrito por IA (`aprovar_roteiro`)**; "sem queda silenciosa para simulado". A API, a CLI, `PUT /padroes` e o lote (SPEC-009) **recusam `aprovar_roteiro=false`** com a mensagem "o roteiro escrito por IA sempre passa pela sua leitura". Única exceção: roteiro escrito pelo próprio fundador (`roteiro_pronto`, SPEC-009), que não tem etapa de escrita por IA. A opção `aprovar_roteiro` sai da CLI. O teto do projeto só pode ser menor ou igual ao da instalação.
4. **Padrões versionados e imutáveis.** Salvar cria a versão N+1 (tabela própria); nenhuma versão é editada depois.
5. **Fotografia completa na criação** (`Job.padroes`), lida **na mesma transação** que cria o trabalho: versão dos padrões, valor efetivo e origem (`trabalho`, `projeto`, `fabrica`) de cada campo, personagem e `ficha_versao`, ids da ficha usada, modelo resolvido por capacidade, semente-base, tetos. Mudar o padrão depois não muda trabalho já criado. `PUT /padroes` grava a versão nova com conferência de versão base (409 se mudou); a criação lê `padroes_versao` e a linha da versão na mesma sessão em que cria o trabalho, então o trabalho fica inteiro numa versão, nunca metade em cada.
6. **Modelos congelados na criação.** Com `congelar_modelos = sim` (padrão), a API grava em `Task.provider_override` o modelo resolvido (preferido do projeto ou campeão do momento). **Capacidade sem campeão e sem preferido** (hoje `video.replace_character`): a fotografia grava `null` com o motivo "sem campeão no catálogo"; a estimativa lista a etapa em "não estimado" com esse motivo; o painel avisa ao criar; ao chegar nessa etapa o motor falha como hoje ("nenhum campeão definido… escolha uma"), com classe "configuração" (SPEC-009: sem nova tentativa automática). Nada é escolhido sozinho.
7. **Provedor preferido do projeto que não está no catálogo, está aposentado, é de outra capacidade ou não tem chave = erro claro ao salvar e ao criar.** Nunca troca por outro.
8. **Ficha: usar a versão que já existe e acrescentar só o que falta.** O padrão do projeto guarda `personagem_id` + `ficha_versao` (número). Quando sai uma ficha nova, o padrão **não pula sozinho**: o painel avisa "há ficha v3; seus vídeos usam a v2 — [Usar a v3]". Falta uma função, `ficha_da_versao(character, n) → {papel: artifact_id}`, com estas regras:
   - entra cada imagem com `meta.ficha_versao ≤ n` cuja `meta.substituida_na_versao` está vazia ou é `> n`;
   - o rosto-mestre entra em **todas** as versões (ele é imutável, SPEC-004). É a única imagem que a receita `rostos` grava no personagem (o candidato escolhido vira `mestre` com `origem="rostos"`); os outros candidatos de rosto não viram imagem do personagem e não entram;
   - imagem sem `ficha_versao` com `origem="ficha"` (ficha aprovada antes das versões) conta como **v1**;
   - imagem sem `ficha_versao` que não é o mestre nem veio de ficha (envio à mão por `POST /api/personagens/{id}/imagens`): se o personagem **não tem** `ficha_versoes` (só ficha antiga), conta como v1; se já tem versões, **fica fora** de qualquer versão congelada e a função devolve um aviso ("imagem enviada fora de uma versão da ficha: aprove uma versão nova para incluí-la"), porque não dá para saber em que versão ela entrou. `services.add_character_asset` passa a gravar `meta.fora_de_versao=true` nesses envios. `params_do_personagem` ganha o argumento opcional `versao` e, com ele, usa `ficha_da_versao` em vez de `ficha_do_personagem`. Versão pedida maior que a atual ou inexistente = erro.
9. **O painel e a CLI mandam só o que foi mudado neste vídeo.** O formulário vem preenchido com os padrões, mas o pedido leva só os campos tocados. Valor igual ao do projeto mandado pelo cliente é gravado com origem `projeto` e a marca "repetido pelo pedido". Na CLI, as opções passam a ter padrão "não informado" (`None`).
10. **Teto por vídeo e o estado "parado" nascem aqui, com mecanismo no motor:**
    - Erro novo `TetoAtingido(NotCharged)` com `tipo` (nesta SPEC: `gasto_desligado`, `instalacao` e `video`; a SPEC-009 acrescenta `dia_instalacao`, `dia_projeto` e `lote`; lá, a trava de gasto ocupada vira a parada `trava` por outro erro, `GastoOcupado`, e a pausa e o cancelamento viram as paradas `pausa` e `cancelado`), texto em português e `libera_em` (data ou vazio).
    - `gastos.autorizar` recebe o trabalho e confere, dentro de `locks.spend_lock`: **gasto pago desligado** (teto da instalação = 0, o padrão de toda instalação nova), teto da instalação (como hoje) e **teto por vídeo** = soma do custo cobrado ou reservado das tentativas do trabalho + estimativa da próxima ≤ `teto_por_video_usd` da fotografia.
    - **Teto da instalação igual a zero não é falha.** Hoje `gastos.autorizar` lança o mesmo `NotCharged` para "teto zero" e para "teto estourado"; os dois passam a lançar `TetoAtingido`. Com teto zero: `tipo="gasto_desligado"`, trabalho `parado`, motivo "gasto pago desligado: para liberar, defina o teto em dólares no arquivo .env, por exemplo FABRICA_SPEND_CAP_USD=5". A estimativa já avisa isso hoje (`_resumir_estimativa`); a criação passará a devolver o mesmo aviso junto com o trabalho criado. As mesmas checagens repetidas dentro de alguns provedores (ex.: `elevenlabs.py`, `claude_texto.py`) não são alcançadas, porque o motor confere antes de chamar o provedor; se alguma for alcançada, continua `NotCharged` de classe `configuracao` (SPEC-009).
    - `_run_task` trata `TetoAtingido` **antes** de `_record_cannot_start`: **não abre tentativa**, a etapa continua `pendente`, e o trabalho recebe o estado novo `Status.PARADO = "parado"` e a coluna nova `jobs.parada` (JSON: `tipo`, `motivo`, `desde`, `libera_em`). `_run_task` devolve "parar" e o laço de `run_job` **encerra na hora** (nenhuma outra etapa do trabalho roda nessa volta).
    - `run_job` ao começar: se `jobs.parada` existe e a condição continua valendo, devolve `parado` sem rodar nada; se a condição mudou, limpa `parada` e segue. `_final_status` devolve `parado` enquanto houver `parada`.
    - **Como se confere "a condição continua valendo"**, sem abrir tentativa nem chamar provedor: `gasto_desligado` → o teto da instalação ainda é 0; `instalacao` → gasto pago total + estimativa da próxima etapa paga executável > teto; `video` → custo do trabalho até agora + estimativa da próxima etapa paga executável > `teto_por_video_usd` da fotografia. "Estimativa da próxima etapa" usa o mesmo cálculo de `POST /api/trabalhos/estimar` (`_estimar_tarefa`) sobre a primeira etapa que `run_job` pegaria; etapa que não dá para estimar conta pelo valor que a reserva do provedor usaria.
    - **Quem libera:** teto por vídeo → só o fundador, aumentando o teto daquele trabalho (rota abaixo) ou desistindo; teto da instalação e gasto desligado → o fundador muda `FABRICA_SPEND_CAP_USD` no `.env` e clica "Tentar de novo" (o escalonador da SPEC-009 passa a conferir isso sozinho a cada volta).
    - O teto da instalação estourado também deixa de virar tentativa falha (hoje vira); o texto da mensagem é o mesmo de hoje.
11. **Aumentar o teto de um trabalho criado:** `POST /api/trabalhos/{id}/teto {teto_por_video_usd, motivo}` e `fabrica trabalho teto <job> 1.50`. Grava o valor novo na fotografia, acrescenta em `padroes.alteracoes` {campo, de, para, por (`painel`/`cli`), quando, motivo} e limpa a parada se o teto novo cobrir a próxima etapa. Não pode passar do teto da instalação.
12. **Tamanho de tomada é padrão de importação, não de trabalho.** O campo `importacao.tomada_max_s` (5 a 10) do projeto é usado por `import_source` ao importar uma fonte e fica gravado em `Source.meta["divisao"]` = {`max_s`, `versao_padroes`}. Não entra na precedência do trabalho nem na fotografia (a fotografia só copia, para leitura, o `max_s` da fonte usada). Mudar o padrão **não redivide** fontes já importadas; `POST /api/fontes/{id}/redividir` refaz a divisão só de fonte que nenhum trabalho usa (senão recusa e diz quais trabalhos usam).
13. **Vídeo longo (2–5 min) = muitas tomadas curtas com a mesma fotografia.** Mesma ficha (ids congelados), mesmas referências, mesma voz (provedor, id da voz, estilo), mesma semente-base, mesma instrução e mesmo modelo em todas as tomadas; **nenhuma tomada usa imagem gerada por outra tomada como referência de identidade** (o R7 e o R8 mostram que isso acumula deriva). Detalhes na seção própria.

## Campos do padrão do projeto

✚ = campo novo; os demais já são parâmetros de receita. Campo que a receita não usa fica na fotografia como "não se aplica".

| Grupo | Campo | Valores | Padrão da fábrica | Vira parâmetro |
|---|---|---|---|---|
| Personagem | `personagem_id` | id do projeto ou vazio | vazio | `params_do_personagem` |
| | ✚ `ficha_versao` | número ≥ 1 | a versão atual no momento em que o padrão foi salvo | `params_do_personagem(…, versao=n)` |
| Roupa | ✚ `roupa.modo` | `assinatura` · `original` · `referencia` | `original` (comportamento de hoje) | `assinatura` = imagens `roupa:assinatura_*` da ficha congelada (a `modelar` vai passar a mandá-las como referência de roupa); `referencia` = id da biblioteca |
| | `roupa.referencia_id` / `roupa.texto` | id / texto | vazio | `referencias` / `roupa` |
| Cenário | ✚ `cenario.modo` | `padrao` · `original` · `novo_por_video` | `original` | `padrao` = imagens `cenario:*` da ficha **ou** uma referência de tipo `cenario` do projeto; `novo_por_video` = o formulário **exige** cenário em cada trabalho |
| | `cenario.referencia_id` / `cenario.texto` | id / texto | vazio | `referencias` / `cenario` |
| Voz | `voz.provedor`, `voz.id`, `voz.estilo` | id do catálogo (`audio.speech`), id da voz, texto | vazio (sem voz nova) | `provedor_voz`, `voz`, `estilo_voz` |
| Idioma | `idioma` | `pt-BR`, `en`, `es`… | `Project.language` | `idioma_voz` / `idioma` / `idioma_destino` conforme a receita |
| Legenda | `legenda.ligada`, `legenda.estilo`, `legenda.cor`, `legenda.posicao`, `legenda.existente` | como hoje | os da receita | `legendas`, `estilo_legenda`, `cor_destaque`, `legenda_posicao`, `legenda_existente` |
| | ✚ `legenda.vocabulario` | lista de palavras do projeto | vazia | dica para a transcrição e conferência de grafia |
| Acabamento | `cameras`, `som`, `efeitos` | como hoje | os da receita | iguais |
| Juiz | `juiz.tipo`, `juiz.limiar_rosto`, `juiz.limiar_ia`, `juiz.max_tentativas`, `juiz.aprovar_sozinho`, `juiz.provedor` | como na SPEC-008 | os do plano | iguais |
| Portões comuns | `aprovar_quadro`, `aprovar_imagens` | sim/não | sim | iguais (estes **são** padrões; `aprovar_roteiro` não é) |
| Versões | `versoes` | 1 a 4 | 1 | `versoes` |
| Modelos | `provedores`, ✚ `congelar_modelos`, `resolucao` | {capacidade: id}, sim/não, `baixa`/`media`/`alta` | campeão, sim, `baixa` | `provider_override`, `resolucao` |
| Semente | ✚ `semente_base` | inteiro ou vazio | vazio = **nada é materializado**: o plano usa a semente de hoje (ex.: `criar` usa `params.get("semente", 3000)`) e a fotografia só **copia a semente que o plano de fato usou**, com origem `fabrica` | `semente` (as regras de soma por tentativa, por cena e por versão continuam as de hoje) |
| Dinheiro | ✚ `teto_por_video_usd` | > 0 ou vazio | vazio = só o teto da instalação | decisão 10 |
| | ✚ `teto_por_dia_usd` | > 0, ≤ teto da instalação | vazio | aplicado pela SPEC-009 |
| Importação | ✚ `importacao.tomada_max_s` | 5 a 10 | 10 (`max_shot_seconds`) | `import_source` (decisão 12) |

Validação ao salvar (erro em português que diz o que fazer): personagem de outro projeto; `ficha_versao` inexistente; `roupa.modo=assinatura` com ficha sem `roupa:assinatura_*` ("gere o grupo Roupa assinatura na ficha"); `cenario.modo=padrao` sem imagens `cenario:*` nem referência; referência de outro projeto ou de tipo errado; modelo fora do catálogo, aposentado ou de capacidade errada; juiz `ia` sem modelo; `aprovar_sozinho` sem juiz; tetos negativos ou acima do da instalação; qualquer nome de trava.

## Modelo de dados

- **Tabela nova `padroes_projeto`**: `id`, `project_id`, `versao` (único por projeto), `valores` (JSON, só os campos definidos), `nota`, `criado_em`. Nunca alterada nem apagada.
- **`Project.settings["padroes_versao"]`** (0 = sem padrões).
- **Colunas novas em `jobs`** (em `_NEW_COLUMNS`): `padroes` (JSON: `versao_projeto`, `campos` {nome: {valor?, origem}}, `ficha` {personagem_id, versao, artefatos}, `modelos` {capacidade: id ou null + motivo}, `semente_base`, `tetos`, `fonte_divisao`, `alteracoes` []) e `parada` (JSON ou nulo). Trabalho antigo: `{}` e o painel diz "criado antes dos padrões".
- **`Status.PARADO = "parado"`** em `db.Status`.
- Nada novo na bíblia: a ficha usa `ficha_versao`, `ficha_versoes` e o meta das imagens que já existem.

## Contrato da API

| Rota | O que faz |
|---|---|
| `GET /api/projetos/{slug}/padroes` | versão em vigor, valores, valor efetivo e origem de cada campo, avisos ("há ficha v3", "modelo de vídeo sem campeão") |
| `PUT /api/projetos/{slug}/padroes` | `{valores, nota, versao_base}`; grava N+1; `versao_base` velha → **409**; resposta diz quantos trabalhos não começados seguem na versão antiga |
| `GET /api/projetos/{slug}/padroes/versoes` · `/versoes/{n}` | histórico |
| `POST /api/trabalhos` · `POST /api/trabalhos/estimar` | mesmo corpo de hoje + `usar_padroes` (padrão `true`); junção trabalho > projeto > fábrica antes de planejar; a estimativa devolve `padroes` e "pior caso por vídeo × teto por vídeo" |
| `GET /api/trabalhos/{id}` | traz `padroes` e `parada` |
| `POST /api/trabalhos/{id}/teto` | `{teto_por_video_usd, motivo}` (decisão 11) |
| `POST /api/trabalhos/{id}/continuar` | como hoje; se o trabalho está `parado` e a condição continua, responde **409** com o motivo, sem rodar nada |
| `POST /api/fontes/{id}/redividir` | `{tomada_max_s}`; só fonte sem trabalho |
| `GET /api/padroes/comparar?a=&b=` | só os campos diferentes entre duas fotografias + modelo e versão de cada tentativa entregue |

## Contrato da CLI

- `fabrica padroes ver|historico -p <projeto>` · `fabrica padroes definir -p <projeto> cenario.modo=padrao juiz.tipo=rosto [--nota "..."]` · `fabrica padroes comparar <job_a> <job_b>`.
- `fabrica trabalho teto <job> <valor> [--motivo "..."]` · `fabrica fonte redividir <src> --max 7`.
- Receitas (`modelar`, `criar`, `legendar`, `acabar`, `narrar`, `traduzir`, `dublar`) usam os padrões do projeto; opção não dada = padrão; `--sem-padroes` ignora o projeto. A opção `aprovar_roteiro` deixa de existir na `criar`. Ao final: "Padrões do projeto v4; mudados neste vídeo: cenário".

## Telas

1. **Aba "Padrões" no projeto** (`Projeto.tsx` ganha a aba; tela nova `Padroes.tsx`), em grupos. Cada campo mostra o valor e, em cinza, "padrão da fábrica" quando o projeto não definiu. Cenário em três cartões ("Cenário do projeto", com foto; "Cenário do vídeo original"; "Escolher um cenário novo em cada vídeo"); roupa em três cartões ("Roupa assinatura", "Roupa do vídeo original", "Roupa de uma referência"). Personagem com "Ficha v2 (há v3 — Usar a v3)". Aviso vermelho quando um modelo escolhido é simulado ou quando o vídeo não tem modelo campeão. Ao salvar: "Padrões salvos (versão 4). Valem para os próximos vídeos. 12 já criados continuam na versão 3 — [Ver quais]".
2. **"Novo trabalho"**: campos preenchidos com etiqueta **"do projeto"**; o que o fundador mexe ganha **"só neste vídeo"** e "voltar ao padrão".
3. **Tela do trabalho**: bloco "Configurações usadas" (versão dos padrões, ficha vN, o que foi "só neste vídeo", alterações de teto) e, quando `parado` por teto do vídeo, a faixa "Parado: este vídeo chegou ao teto de US$ X. Já gastou US$ Y; a próxima etapa custa cerca de US$ Z. [Aumentar o teto deste vídeo] [Desistir]".

## Vídeo longo (2–5 min)

- **Divisão:** pelo `importacao.tomada_max_s` da fonte (decisão 12). 🧮 2 min = 12 a 24 tomadas; 5 min = 30 a 60.
- **Mesma fotografia em todas as tomadas:** ficha (ids), referências, voz, semente-base, instrução e modelo saem da fotografia, resolvida uma vez. A `modelar` já usa a mesma ficha e as mesmas referências em todas as tomadas; esta SPEC torna isso regra testada e estende para voz, semente e modelo.
- **Proibido encadear identidade:** nenhuma entrada `personagem`, `roupa`, `cenario` (ou papéis `roupa:*`/`cenario:*`) de uma tomada pode apontar para a saída de outra tomada; o motor confere o plano na criação e recusa com erro.
- **`criar` longa:** hoje aceita 2–8 cenas e 5–120 s. Vai aceitar até 300 s e até 60 cenas; nº de cenas padrão = duração ÷ `tomada_max_s` do projeto; cada imagem de cena recebe o mesmo rosto-mestre (como hoje) e, quando o padrão pedir, a roupa assinatura e o cenário padrão da ficha congelada.
- **Fora desta SPEC:** sobreposição de 0,5–1 s entre pedaços de vídeo e fusão gradual (técnica do R7 para o modelo de vídeo, quando houver campeão).

## Legenda sem erro (o que esta SPEC garante e o que não garante)

- **Texto conhecido** — `criar` (roteiro aprovado), `narrar` com `texto` dado, `dublar` (tradução gerada e gravada como artefato): a legenda deverá usar esse texto, com tempos da voz; a grafia não depende de transcrição. Os testes P13a–c conferem, em cada uma, que o texto queimado é o texto que a voz leu.
- **Texto vindo da transcrição** — `modelar`, `legendar`, `acabar`, `narrar` sem `texto`: o `legenda.vocabulario` vai como dica para a transcrição local, e uma conferência local marca palavras parecidas com o vocabulário escritas diferente. **Reduz, não zera, o erro**; a correção à mão fica na revisão (SPEC-011). Medido hoje: 📊 ~2,6 palavras divergentes a cada 100, em inglês (SPEC-006, E8); em português com fala humana, não medido.

## Regras de dinheiro, evidência e direitos

- Padrão de projeto nunca liga gasto: teto da instalação 0 = pago desligado (o trabalho fica `parado/gasto_desligado`, decisão 10).
- Teto por vídeo conferido antes de cada chamada paga, na mesma trava de gasto; aumentar exige ação registrada (decisão 11).
- Padrão que aponta para provedor simulado deixa o vídeo "simulado" como hoje, com aviso vermelho na aba.
- Imagens da ficha e referências continuam passando por `procedencia.motivo_para_nao_enviar` antes de sair para provedor externo.

## Critérios de aceite

| # | Critério | Como será testado |
|---|---|---|
| P1 | Precedência trabalho > projeto > fábrica, com a origem certa gravada, para `juiz.tipo`, `cenario.modo` e `estilo_legenda` | teste automático dos três casos |
| P2 | Projeto sem padrões gera **o mesmo plano de hoje** para `modelar`, `criar` e `legendar` (chaves, parâmetros, entradas) e origem `fabrica` sem valor materializado | teste antes/depois |
| P2b | Para cada campo da tabela, `Campo.padrao` = padrão escrito no plano | teste que percorre os campos |
| P3 | Salvar cria N+1 sem tocar N; `versao_base` velha → 409 | teste da API |
| P3b | Criação concorrente com um `PUT`: o trabalho fica inteiro numa versão (versão gravada bate com todos os valores) | teste com gancho que salva v4 no meio da criação |
| P4 | Trabalho criado na v3 e não iniciado segue igual depois da v4 (parâmetros, entradas, `provider_override`) | teste |
| P5 | `comparar` entre o 1º e o 500º trabalho lista só os campos diferentes | teste com troca de padrão entre os dois |
| P6 | Trocar o campeão depois de criar não muda o modelo do trabalho criado; trabalho novo usa o novo | teste com catálogo de teste |
| P6b | Capacidade sem campeão: fotografia com `null` + motivo, estimativa em "não estimado", etapa falha com a mensagem de hoje | teste |
| P7 | Preferido inexistente, aposentado ou de outra capacidade → erro ao salvar e ao criar | teste |
| P8 | `ficha_da_versao(n)`: com fichas v1 e v2 (v2 refez só `perfil`), v1 devolve o `perfil` antigo e o resto igual; v2 devolve o novo; imagem de ficha antiga sem `ficha_versao` conta como v1; mestre (de `rostos`) sempre presente; imagem enviada à mão depois de existir `ficha_versoes` fica fora com aviso; versão inexistente dá erro; trabalho com padrão na v1 recebe os ids da v1 | teste do serviço |
| P9 | Teto por vídeo US$ 0,10, etapas de mentira pagas a US$ 0,04: a 3ª não abre tentativa, o trabalho fica `parado` com `parada.tipo="video"`, `run_job` termina com **no máximo 3 chamadas a `_run_task`**; `continuar` sem aumentar → 409 e nenhuma chamada; `POST /teto` com US$ 0,20 → roda a 3ª e grava a alteração | teste com provedor de mentira pago |
| P9b | Teto da instalação estourado: não grava tentativa falha, trabalho `parado` com `tipo="instalacao"`. **Teto da instalação = 0** (instalação nova) com etapa paga: nenhuma tentativa falha, trabalho `parado` com `tipo="gasto_desligado"` e a mensagem que manda definir `FABRICA_SPEND_CAP_USD`; a criação devolve o aviso; mudar o teto e "Tentar de novo" roda | teste |
| P9c | "Condição continua valendo" conferida sem chamar provedor: com o trabalho `parado/video`, `continuar` não abre tentativa nem chama o provedor de mentira (contador de chamadas = 0) e usa a estimativa da próxima etapa | teste |
| P10 | Teto do projeto ou do trabalho acima do da instalação → recusado | teste da API |
| P11 | Fonte de 150 s importada com `tomada_max_s=7`: tomadas de até 7 s e `Source.meta["divisao"]` gravado; trocar o padrão não redivide; `redividir` recusa fonte usada por trabalho | teste |
| P11b | Plano da `modelar` com 15+ tomadas: todas as tarefas de quadro-chave com os mesmos ids de ficha e referências e a mesma semente-base — a que o plano de fato usou e a fotografia copiou (só a soma por tentativa/versão de hoje muda); projeto sem `semente_base` não ganha semente nova no plano; nenhuma entrada de identidade aponta para saída de outra tomada (plano artificial que encadeia é recusado) | teste do plano |
| P11c | Todas as etapas de voz de um trabalho com o mesmo `provider_override`, `voz` e `estilo_voz` | teste do plano (`criar` longa e `narrar`) |
| P12 | `criar` com 300 s planeja o nº de cenas pela regra, cada imagem com o mesmo rosto-mestre | teste do plano |
| P13a–c | Texto queimado = texto lido pela voz em `criar`, `narrar` com `texto` e `dublar` | teste com provedores simulados lendo o arquivo de legenda |
| P14 | O painel manda só os campos mexidos; origem `projeto` para os outros | teste da API + passo "padroes" em `web/e2e/fluxo.mjs` com capturas |
| P15 | `fabrica modelar` sem `--juiz` usa o juiz do projeto; `--sem-padroes` usa o da fábrica | teste da CLI |
| P16 | `aprovar_roteiro=false` recusado em `POST /api/trabalhos`, `POST /api/trabalhos/estimar`, `PUT /padroes` e na CLI; outros nomes de trava recusados em `PUT /padroes` | teste da API e da CLI (o do lote está na SPEC-009, L2) |

## O que fica de fora

- Padrões compartilhados entre projetos; copiar padrões.
- Canário de consistência (pedidos fixos a cada versão de ficha/modelo, R8 item 3.4).
- LoRA de personagem e voz clonada (verba e SPEC-005). A voz do catálogo, com o mesmo id em todas as tomadas, está dentro (P11c).
- Sobreposição entre pedaços de vídeo longo.
- Formato 9:16 × 16:9 como padrão (hoje segue a fonte).

## Riscos

- **Fotografia grande em 200 vídeos/dia:** 💭 alguns KB por trabalho; medir no teste de 200 itens da SPEC-009.
- **Congelar modelos prende um lote num modelo que saiu do ar** (o fal tira o Wan 2.2 replace em 2027-01-04, R7): ação "reaplicar" da SPEC-009, com nova estimativa.
- **Tirar `aprovar_roteiro` da CLI quebra quem usava** (testes e comandos antigos): os testes que usam `aprovar_roteiro=false` serão trocados por `roteiro_pronto` ou por aprovar o roteiro no teste.
- **A `modelar` ainda não usa `roupa:*`/`cenario:*`:** os modos `assinatura` e `padrao` dependem disso; se o modelo de quadro-chave não seguir bem as imagens de cenário, o efeito pode sair fraco (💭 a medir com a primeira ficha completa).

## Perguntas para o fundador

| # | Pergunta | Recomendação | Nota | Efeito de cada opção |
|---|---|---|---|---|
| Q1 | Roupa padrão: **assinatura** do personagem ou **do vídeo original**? | Assinatura | 75 | Assinatura: o personagem fica reconhecível em todos os vídeos; exige o grupo "Roupa assinatura" na ficha (centavos). Original: zero trabalho extra, mas cada vídeo veste algo diferente |
| Q2 | Cenário padrão: **fixo do projeto**, **o do original**, ou **escolher em cada vídeo**? | Fixo, trocando por vídeo quando quiser | 80 | Fixo: consistência e menos decisão (bom para lote). Original: variedade, menos cara de marca. Escolher sempre: trava o lote esperando você |
| Q3 | Teto por vídeo no começo? | US$ 0,50 por vídeo curto enquanto o orçamento é US$ 10 | 70 | Mais baixo: nenhum vídeo gasta muito sozinho, mas vídeo longo para no meio esperando você. Mais alto: menos paradas, mais risco de um vídeo ruim gastar sozinho |

Vão para `TAREFAS-DO-AMANDUS.md` quando a SPEC for aprovada; até lá valem os padrões da fábrica (roupa e cenário do original, sem teto por vídeo), que é o comportamento de hoje.

## Números usados

| Número | Tipo | Fonte |
|---|---|---|
| Quadro-chave US$ 0,047–0,056; juiz IA US$ 0,028–0,032 por olhada | 🧮 uso informado × tabela | SPEC-008 |
| 2 min = 12–24 tomadas; 5 min = 30–60 | 🧮 120 ou 300 s ÷ 5 a 10 s | — |
| ~2,6 palavras divergentes a cada 100 (inglês) | 📊 | SPEC-006, E8 |
| Tamanho da fotografia | 💭 | a medir |

## Ordem de construção (cada passo com teste escrito antes)

1. `Status.PARADO`, `jobs.parada`, `TetoAtingido`; `_run_task` e `run_job` param sem tentativa falha; gasto desligado e teto da instalação passam a parar; conferência da condição sem chamar provedor (P9b, P9c).
2. Tabela `padroes_projeto`, coluna `jobs.padroes`, junção pura que grava origem sem materializar a fábrica (P1, P2, P2b).
3. `GET/PUT /padroes` com validação, travas e 409; `aprovar_roteiro` como trava (P3, P7, P10, P16).
4. Criação e estimativa com a fotografia na mesma transação; modelos congelados; capacidade sem campeão (P3b, P4, P6, P6b).
5. `ficha_da_versao` e `params_do_personagem(…, versao)` (P8).
6. Teto por vídeo + `POST /teto` + `continuar` com 409 (P9).
7. Comparar fotografias; CLI sem padrões fixos (P5, P15).
8. Importação com `tomada_max_s`, `redividir`; vídeo longo, voz e semente iguais, sem encadear identidade; `criar` longa (P11, P11b, P11c, P12).
9. Legenda com texto conhecido em `criar`, `narrar`, `dublar` (P13a–c).
10. Painel: aba Padrões, etiquetas, bloco e faixa de parada; passeio (P14).

## Resposta ao primeiro parecer (2026-12-10)

Nota recebida: **76/100** (bloqueadores B16-1, B16-2, B16-3).

| Item do parecer | O que mudou e onde |
|---|---|
| B16-1 · a ficha versionada já existe | Tabela "O que já existe" reescrita com os nomes do código (`ficha_versao`, `ficha_versoes`, `substituida_na_versao`, `params_do_personagem`, `_PARAMS_SO_DO_SERVIDOR`); decisão 8 pede só `ficha_da_versao(character, n)`, com regra para imagens sem `ficha_versao` e para o mestre; P8 testa a função; nada novo na bíblia (Modelo de dados) |
| B16-2 · `aprovar_roteiro=false` fura o portão | Decisão 3 (trava, recusada em API/CLI/padrões/lote; exceção só `roteiro_pronto`); opção sai da CLI (Contrato da CLI); P16 cobre trabalho, estimativa, padrões e CLI; o lote está no L2 da SPEC-009; risco de testes antigos |
| B16-3 · teto por vídeo sem mecanismo e na SPEC errada | Decisão 10: `TetoAtingido` nasce aqui, `Status.PARADO`, `jobs.parada`, `_run_task` não abre tentativa, `run_job` encerra, quem libera; decisão 11 e rota `POST /api/trabalhos/{id}/teto` com registro; P9 conta as chamadas a `_run_task`; passo 1 da ordem de construção |
| Outro 1 · `tomada_alvo_s` no lugar errado | Virou `importacao.tomada_max_s`, padrão de importação gravado em `Source.meta["divisao"]`, fora da precedência (decisão 12); rota `redividir`; P11 refeito |
| Outro 2 · duas fontes de padrão da fábrica | Decisão 2: origem `fabrica` sem materializar valor + P2b obriga `Campo.padrao` = padrão do plano |
| Outro 3 · congelar sem campeão | Decisão 6 e P6b |
| Outro 4 · corrida criação × PUT | Decisão 5 (mesma transação) e P3b |
| Outro 5 · legenda de `narrar`/`dublar` | Seção "Legenda sem erro" e P13a–c |
| Outro 6 · voz e semente | Campo `semente_base`, decisão 13, P11b (semente) e P11c (voz) |
| Coerência com a 009 | O estado de cada teto está na tabela única da SPEC-009 (decisão 5 dela), igual a esta: teto por vídeo → `parado` com `tipo=video` → item "esperando você" |

## Resposta ao segundo parecer (2026-12-10)

Nota recebida: **88/100**, sem bloqueador.

| Item do parecer | O que mudou e onde |
|---|---|
| Obrigatório 1 · `semente_base` sorteada contradiz P2 e a decisão 2 | Tabela de campos: vazio não materializa nada; a fotografia só copia a semente que o plano usou, com origem `fabrica`; P11b confere com base nela e que projeto sem padrão não ganha semente nova |
| Obrigatório 2 · teto igual a zero | Decisão 10: `tipo="gasto_desligado"`, trabalho `parado` (não é falha), mensagem que manda definir `FABRICA_SPEND_CAP_USD`, aviso na estimativa e na criação; escrito igual na SPEC-009 (decisões 5 e 9); P9b |
| Melhoria · como se confere "a condição continua valendo" | Decisão 10: regra por tipo, com a estimativa da próxima etapa pelo cálculo de `/estimar`, sem abrir tentativa; P9c |
| Melhoria · imagens da `rostos` em `ficha_da_versao` | Decisão 8: só o mestre vem da `rostos` e entra em todas as versões; envio à mão depois das versões fica fora com aviso (`meta.fora_de_versao`); ficha antiga conta como v1; P8 |
| Coerência | Releitura das três: tipos de parada (`gasto_desligado`, `instalacao`, `video`, `dia_instalacao`, `dia_projeto`, `lote`, `trava`, `pausa`, `cancelado`) com os mesmos nomes e destinos na 016 e na 009; a 011 lê `params.ficha_versao` com a mesma regra da v1 legada |

## Construção (2026-12-10)

Construída sobre o commit `11ee85e`, só com provedores simulados ou falsos e testes sem rede (US$ 0). Arquivo de testes: `tests/test_padroes_do_projeto.py` (21 testes).

### O que foi construído

- **Passo 1 — parar sem falhar.** `gastos.TetoAtingido(NotCharged)` com `tipo` (`gasto_desligado`, `instalacao`, `video`), `libera_em` e `dados` (teto, gasto, próxima). `gastos.autorizar(..., job=)` confere, na trava de gasto, gasto desligado → teto da instalação → teto por vídeo (`Job.padroes.tetos.por_video_usd`). `engine._run_task` trata `TetoAtingido` **antes** do tratamento genérico: não abre tentativa, grava `jobs.parada` e devolve `PARAR`; `run_job` sai do laço na hora. No começo, `run_job` usa `condicao_continua` (sem abrir tentativa nem chamar provedor; a estimativa da próxima etapa é o mesmo `estimate_cost` da reserva) e, se a parada ainda vale, devolve `parado` sem rodar nada; se mudou, limpa e segue. `_final_status` devolve `parado` enquanto houver parada. `Status.PARADO`, colunas `jobs.padroes` e `jobs.parada` (migração leve em `_NEW_COLUMNS`).
- **Passo 2 — junção pura.** `fabrica/padroes.py`: tabela `CAMPOS` (os campos da SPEC), `juntar()` (trabalho > projeto > fábrica; a fábrica nunca é materializada; marca "repetido pelo pedido"; "não se aplica" quando a receita não usa o campo). Tabela `padroes_projeto` (`PadroesProjeto`) e `Project.settings["padroes_versao"]`.
- **Passo 3 — salvar, validar, travas.** `GET/PUT /api/projetos/{slug}/padroes` (409 com `versao_base` velha; resposta diz quantos não começados seguem na versão antiga), `GET .../padroes/versoes` e `/versoes/{n}`. Validação em português de todos os itens da lista da SPEC; nomes de trava recusados. `aprovar_roteiro=false` recusado em `POST /api/trabalhos`, `/estimar` e `PUT /padroes`; a opção `--aprovar-roteiro/--sem-aprovar-roteiro` saiu da CLI e o campo saiu do formulário da `criar`.
- **Passo 4 — fotografia na criação.** `padroes.preparar()` lê versão e valores na mesma sessão que cria o trabalho; `padroes.gravar()` grava a fotografia (versão, campos com origem, ficha, modelos, semente usada, tetos, divisão da fonte, alterações, avisos) e congela os modelos em `Task.provider_override` (campeão do momento ou preferido). Capacidade sem campeão: `null` + "sem campeão no catálogo", aviso na criação, "não estimado" na estimativa, falha na etapa com a mensagem de hoje. Preferido aposentado, fora do catálogo, de outra etapa ou sem chave: erro ao salvar e ao criar. A estimativa devolve `padroes`, `pior_caso_por_video_usd` e aviso quando passa do teto por vídeo; a criação devolve `avisos` (inclui o de gasto desligado).
- **Passo 5 — ficha da versão.** `personagens.ficha_da_versao(character, n) → ({papel: id}, avisos)` com as regras da decisão 8; `params_do_personagem(..., versao)` e `params_para_modelar(..., versao)`; `services.add_character_asset` grava `fora_de_versao=true` quando já há `ficha_versoes`.
- **Passo 6 — teto por vídeo.** `engine.aumentar_teto` + `POST /api/trabalhos/{id}/teto` (registra em `padroes.alteracoes`, nunca passa do teto da instalação, limpa a parada e põe na fila se cobrir a próxima etapa); `continuar` responde 409 com o motivo quando a parada continua; `POST /desistir` sem tarefa desiste do trabalho parado.
- **Passo 7 — comparar e CLI.** `GET /api/padroes/comparar?a=&b=` e `fabrica padroes ver|historico|definir|comparar`; `fabrica trabalho teto <job> <valor> [--motivo]`; `fabrica fonte redividir <src> --max N`; `modelar`, `criar` e `legendar` na CLI passam pelos padrões (opções com padrão "não informado", `--sem-padroes`, linha "Padrões do projeto vN; mudados neste vídeo: ...").
- **Passo 8 — importação e vídeo longo.** Importação pelo painel usa `importacao.tomada_max_s` e grava `Source.meta["divisao"]` (`max_s`, `versao_padroes`); `POST /api/fontes/{id}/redividir` recusa fonte usada (lista os trabalhos). O motor recusa na criação plano em que uma entrada de identidade (`personagem`, `personagens`, `roupa`, `cenario`, `roupa:*`, `cenario:*`) aponta para a saída de outra tomada. `criar` aceita até 300 s e 60 cenas; sem número de cenas e acima de 2 min, cenas = ⌈duração ÷ tomada do projeto (padrão 10 s)⌉.
- **Passo 10 — painel.** Aba "Padrões" (`web/src/telas/Padroes.tsx`): versão em vigor, grupos, "padrão da fábrica" em cinza, roupa e cenário em três cartões, "Ficha vN (há vM — Usar a vM)", modelos com aviso de simulado, avisos em vermelho, travas com cadeado (não editáveis), mensagem ao salvar. "Novo trabalho": valores do projeto já preenchidos, etiquetas "do projeto" / "padrão da fábrica" / "só neste vídeo" com "voltar ao padrão", e o pedido leva só os campos mexidos. Trabalho: estado "Parado no teto de gasto", faixa "Parado: este vídeo chegou ao teto de US$ X. Já gastou US$ Y; a próxima etapa custa cerca de US$ Z" com [Aumentar o teto deste vídeo] [Desistir] (ou [Tentar de novo] para os tetos da instalação), e bloco "Configurações usadas". `npm run build` verde.

### Critério → teste (`tests/test_padroes_do_projeto.py`)

| # | Teste | Situação |
|---|---|---|
| P1 | `test_p1_precedencia_trabalho_projeto_fabrica_com_origem` | ✅ |
| P2 | `test_p2_projeto_sem_padroes_gera_o_mesmo_plano_de_hoje` (modelar, legendar, criar: API × motor direto) | ✅ |
| P2b | `test_p2b_campo_padrao_igual_ao_padrao_escrito_no_plano` (percorre receitas × campos; ≥ 20 pares) | ✅ |
| P3 | `test_p3_salvar_cria_versao_nova_sem_tocar_a_anterior_e_409` | ✅ |
| P3b | `test_p3b_criacao_concorrente_com_put_fica_inteira_numa_versao` | ✅ |
| P4 | `test_p4_trabalho_criado_na_v3_nao_muda_com_a_v4` | ✅ |
| P5 | `test_p5_comparar_lista_so_os_campos_diferentes` (dois trabalhos, troca de padrão entre eles) | ✅ |
| P6 | `test_p6_trocar_o_campeao_depois_nao_muda_o_trabalho_criado` | ✅ |
| P6b | `test_p6b_etapa_sem_campeao_fica_null_nao_estimada_e_falha_como_hoje` | ✅ (sem a classe "configuração", que é da SPEC-009) |
| P7 | `test_p7_modelo_preferido_inexistente_aposentado_ou_de_outra_etapa` | ✅ |
| P8 | `test_p8_ficha_da_versao` | ✅ |
| P9 | `test_p9_teto_por_video_para_no_teto_continuar_409_e_aumentar_roda` | ✅ |
| P9b | `test_p9b_teto_da_instalacao_estourado_para_sem_tentativa_falha`, `test_p9b_gasto_desligado_para_com_o_que_fazer_e_tentar_de_novo_roda` | ✅ |
| P9c | `test_p9c_condicao_conferida_sem_chamar_provedor_e_pela_estimativa` | ✅ |
| P10 | `test_p10_teto_acima_do_da_instalacao_e_recusado` | ✅ |
| P11 | `test_p11_importacao_usa_tomada_do_projeto_e_redividir_recusa_fonte_usada` | ✅ com fonte de 30 s (não 150 s), para caber na máquina |
| P11b | `test_p11b_tomadas_do_video_longo_usam_a_mesma_fotografia_sem_encadear` (16 tomadas) | ✅ |
| P11c | `test_p11c_e_p12_criar_longa_cenas_pela_regra_mesmo_mestre_e_mesma_voz` | ✅ (criar e narrar têm uma etapa de voz por trabalho; o teste confere que todas são iguais) |
| P12 | mesmo teste acima | ✅ |
| P13a–c | — | ❌ aberto |
| P14 | API: P2/P4 (origem `projeto` para o que não veio); painel manda só o mexido | ⚠️ parcial: sem passo novo no passeio `web/e2e/fluxo.mjs` |
| P15 | `test_p15_cli_sem_juiz_usa_o_do_projeto_e_sem_padroes_usa_o_da_fabrica` (+ `fabrica trabalho teto`) | ✅ |
| P16 | `test_p16_aprovar_roteiro_e_trava_e_nomes_de_trava_sao_recusados` | ✅ |

Testes existentes ajustados porque o comportamento mudou de propósito: `tests/test_gastos.py` (teto zero e teto estourado agora deixam o trabalho `parado`, sem tentativa falha) e `tests/test_criar.py` (limite de cenas 8 → 60).

### O que ficou aberto

- **P13a–c (legenda com texto conhecido):** não construído. Hoje `criar`, `narrar` e `dublar` já legendam com a transcrição devolvida pela própria etapa de voz, mas não há teste lendo o arquivo de legenda contra o texto lido.
- **`legenda.vocabulario`:** salvo e gravado na fotografia como "não se aplica (ainda não usado pela transcrição)"; a dica para o Whisper e a conferência de grafia não foram feitas.
- **Passeio do navegador (P14):** nenhum passo novo; os 19 passos atuais não foram alterados nem rodados aqui.
- **CLI de `acabar`, `narrar`, `traduzir` e `dublar`:** ainda não passam pelos padrões (opções com valor fixo). `modelar`, `criar` e `legendar` passam.
- **`teto_por_dia_usd`:** só guardado (SPEC-009 aplica).
- Roteirista de verdade com 30+ cenas pode recusar (os provedores de roteiro têm limite próprio de cenas); só o plano longo foi provado.

### Divergências da SPEC (implementado o mais próximo)

1. **`aprovar_roteiro`** é recusado nas entradas (API, estimativa, `PUT /padroes`, CLI), mas a receita ainda lê o parâmetro quando o trabalho é criado direto pelo motor (`engine.create_job`), caminho interno usado por testes antigos. Fechar isso exige trocar esses testes por `roteiro_pronto` (SPEC-009).
2. **`fabrica trabalho teto <job> <valor>`**: `trabalho` já era um comando que mostra o trabalho; virou `fabrica trabalho <job>` **ou** `fabrica trabalho teto <job> <valor>` (o primeiro argumento "teto" escolhe a ação).
3. **Origem de modelos**: o modelo congelado do campeão aparece com origem `fabrica` e `congelado: true`; `Task.provider_override` passa a vir preenchido em todo trabalho criado pela API (antes, vazio = campeão na hora de rodar).
4. **Nº de cenas padrão da `criar`** pela regra "duração ÷ tomada" só vale acima de 2 min; até 2 min continua 4 (senão o P2 — "mesmo plano de hoje" — quebraria: 20 s ÷ 10 s = 2 cenas).
5. **Roupa/cenário do projeto** viram imagens em `referencias_por_papel` só na `modelar` (a `criar` não tem entrada de referência por papel); na `criar` esses campos ficam "não se aplica".
6. **P11** usou fonte de 30 s em vez de 150 s (mesma regra; 150 s deixaria o teste lento demais nesta máquina).

### Banco real (somente leitura, 2026-12-10)

📊 `dados/fabrica.db`: 3 imagens de personagem — 2 com papel `frente` e `meta` vazio (sem `origem`), 1 `mestre` com `origem="rostos"`; nenhum personagem tem ficha aprovada nem `ficha_versoes`. Não existe imagem com `origem="ficha"` sem `ficha_versao`. `ficha_da_versao` trata `frente` como mestre da v1 e imagem sem versão de personagem sem `ficha_versoes` como v1 (testado no P8 com um personagem "antigo" artificial).

### Números

| Número | Tipo |
|---|---|
| 21 testes novos verdes; `test_gastos.py` + `test_engine.py` verdes (32) | 📊 medido |
| 2 min = 12 cenas (tomada 10 s); 5 min = 30 cenas (10 s) ou 43 (7 s) | 🧮 calculado (⌈s ÷ tomada⌉) |
| Tamanho da fotografia por trabalho: alguns KB | 💭 estimado (não medido) |
