# SPEC-009 · Fila de produção em lote

**Estado:** proposta, 2ª versão (aguarda segundo julgamento) · **Aberta em:** 2026-12-10 · **Nível:** CRÍTICO (gasta dinheiro em volume, sem o fundador olhar cada chamada; roda horas sozinha)

Orçamento: **US$ 0** para construir e aprovar (provedores simulados). Prova real opcional no fim: **até US$ 0,50**, só depois de avisar o fundador e com o teto do lote valendo.
Depende de: **SPEC-016** (fotografia dos padrões, `TetoAtingido`, `Status.PARADO`, `jobs.parada`, teto por vídeo — construídos lá) e SPEC-008 (juiz). Alimenta a SPEC-011.

## Objetivo (3 linhas)

1. O fundador manda **N vídeos de origem, N roteiros ou N temas de uma vez**; cada um vira um trabalho com os padrões do projeto.
2. Antes de começar, vê **quanto o lote pode custar e quantos dias leva** com os tetos dele, e confirma; depois a fila roda sozinha, respeitando teto por dia, quantidade por dia e o limite de cada provedor.
3. O que o juiz reprova até esgotar **vai para a revisão sem travar o resto**; falha não paga duas vezes; queda da máquina não perde nada; no fim sai um relatório de custo real × estimado, tempo e aprovação.

## O que já existe (conferido no código em 2026-12-10)

| Peça | Onde | Como o lote usa |
|---|---|---|
| Trabalho → tarefas → tentativas, portões, refação só do que depende | `engine.py` (`create_job`, `run_job`, `redo_task`) | **cada item é um trabalho comum**; o motor não ganha outro jeito de rodar |
| Juiz que refaz até `max_tentativas` e para na conferência | SPEC-008 | item com juiz esgotado fica "esperando você" |
| "Aprovar todos" sem conferência reprovada nem roteiro | `engine.approve_all` | revisão em lote (SPEC-011) |
| `retry_failed` recoloca só o que falhou | `engine.retry_failed` | base das novas tentativas |
| Recuperação depois de queda; reserva fica com "pode ter sido cobrado" | `recover_interrupted`, `recover_stuck_jobs`, `MAYBE_CHARGED` | retomada |
| Trava de gasto: soma e reserva dentro de `locks.spend_lock` (espera até 30 s; depois `locks.Busy`) | `gastos.py`, `locks.py`, `engine._prepare` | ganha os tetos de dia e de lote no mesmo lugar |
| Trava por trabalho (arquivo) | `locks.job_lock` | impede dois processos no mesmo trabalho |
| Estimativa sem gravar nada (plano numa transação desfeita), pior caso com juiz; antes mede o enquadramento da fonte (`services.ensure_framing`) | `POST /api/trabalhos/estimar` | estimativa de cada item |
| Fila de execução do painel | `api.Runner`: uma linha, um trabalho por vez, **só dentro do processo do painel** | vira o escalonador |
| Comandos da CLI | `cli._run` chama `engine.run_job` **no próprio processo** | hoje escapariam de qualquer fila |
| Erros de provedor | `providers/base.py`: `ProviderError`; `NotCharged` = "antes de qualquer cobrança (chave ausente, entrada recusada)"; provedores usam `NotCharged` também para "não consegui falar com o serviço" (ex.: `elevenlabs.py`) | **não diz se cabe nova tentativa** |
| Versões irmãs (`params.lote`) | SPEC-015 | **outra coisa** (grupo de versões de um vídeo). O lote de produção tem nome próprio: `lotes_producao`, ids `lpr_` |

## Decisões (com o porquê)

1. **Item do lote = um trabalho comum, criado na confirmação**, com a fotografia dos padrões daquele momento (SPEC-016). Mudar o padrão depois não muda o lote; há a ação explícita "reaplicar" (decisão 14).
2. **Escalonador único por instalação**, com trava de arquivo `escalonador.lock`: roda dentro de `fabrica servir` ou em `fabrica fila rodar`. Substitui `api.Runner` e atende também os trabalhos avulsos (lote implícito de 1 item, prioridade normal). **O escalonador também é quem dispara as publicações da SPEC-011:** a cada volta, depois de distribuir trabalho, ele chama o disparo de publicações vencidas (gancho `disparar_publicacoes(agora)`, vazio até a SPEC-011 existir). Nenhum outro processo envia publicação.
3. **A CLI não fura o escalonador.** Para saber se o escalonador está ligado, a CLI **não tenta pegar** `escalonador.lock` (pegar por um instante recusaria um escalonador que estivesse subindo naquela hora): o escalonador grava a hora num arquivo de batimento (`escalonador.batimento`) a cada volta (💭 a cada 5 s), e a CLI o considera ligado se o batimento tem menos de 30 s. Com o escalonador ligado, os comandos que hoje rodam na hora (`modelar`, `criar`, `continuar`, `aprovar`…) **só criam/alteram o trabalho e o entregam**: gravam `jobs.pedido_rodar_em` e o escalonador, que confere o banco a cada volta, pega. A CLI diz "entregue à fila; acompanhe com `fabrica trabalho <id>`" e, com `--esperar`, acompanha até terminar. Com o escalonador desligado, a CLI roda no próprio processo como hoje, **mas pelas mesmas vagas por provedor e os mesmos contadores do dia** (decisões 4 e 7), que moram em arquivo e no banco, não na memória. Se esse trabalho avulso terminar `parado`, a CLI diz o motivo e o que fazer; com `parada.tipo="trava"`: "a trava de gasto estava ocupada; rode de novo em 1 minuto (`fabrica continuar <job>`)".
4. **Vagas por provedor valem entre processos.** Linha do catálogo ganha `concorrencia` (padrão 1). A vaga é uma trava de arquivo (`vagas/<provedor>.<n>.lock`, n = 1..concorrencia) e é pega **antes de `_prepare`**, dentro de `_run_task`: ainda **sem tentativa aberta e sem reserva de custo**. Para isso, `_run_task` resolve antes o provedor da etapa (`catalog.choose`, sem efeito no banco); só com a vaga na mão chama `_prepare` (que abre a tentativa e reserva) e `provider.run`, e solta a vaga no fim. Sem vaga livre, o trabalhador espera em intervalos curtos sem nada gravado; se o processo cair nessa espera, não sobra tentativa "rodando" nem reserva, e portanto nenhum "pode ter sido cobrado" falso. A vaga some sozinha se o processo cair (mesmo mecanismo de `job_lock`). Locais pesados (`whisper-local`, ffmpeg de legenda e acabamento) ficam em 1: disputam a mesma CPU. O valor de cada serviço externo será lido na documentação dele e anotado no catálogo com a fonte.
5. **Tabela única de tetos e estados** (a mesma regra vale na SPEC-016). Todos são conferidos em `gastos.autorizar`, dentro de `spend_lock`, e lançam `TetoAtingido` com o `tipo`; o motor deixa o trabalho `parado` (`jobs.parada`) sem abrir tentativa e encerra `run_job` (mecanismo da SPEC-016, decisão 10).

   | Teto (`tipo`) | Onde se define | Estado do item | O que destrava |
   |---|---|---|---|
   | Gasto pago desligado (`gasto_desligado`): teto da instalação = 0, padrão de instalação nova | `FABRICA_SPEND_CAP_USD=0` | parado pelo teto, com "defina FABRICA_SPEND_CAP_USD no .env" | fundador define o teto no `.env`; o escalonador relê a cada volta e solta sozinho |
   | Total da instalação (`instalacao`) | `FABRICA_SPEND_CAP_USD` | parado pelo teto | fundador aumenta no `.env`; o escalonador relê a cada volta e solta sozinho |
   | Dia da instalação (`dia_instalacao`) | `FABRICA_TETO_DIARIO_USD` | parado pelo teto | **vira o dia** (00:00 no fuso), sozinho; ou fundador aumenta |
   | Dia do projeto (`dia_projeto`) | `teto_por_dia_usd` (SPEC-016) | parado pelo teto | vira o dia, sozinho; ou fundador aumenta o padrão |
   | Lote (`lote`) | confirmação do lote | parado pelo teto | fundador aumenta o teto do lote (`PATCH`, com confirmação) |
   | Por vídeo (`video`) | `teto_por_video_usd` (SPEC-016) | **esperando você** (aparece na revisão) | fundador aumenta o teto daquele trabalho (`POST /api/trabalhos/{id}/teto`) ou desiste |
   | Trava de gasto ocupada (`trava`) | — | na fila | sozinho, 1 min depois |

6. **Trava de gasto ocupada não é falha.** `spend_lock` passa a lançar `GastoOcupado` (filho de `locks.Busy`, para não confundir com o `Busy` do `job_lock`). `_run_task` trata como os tetos: sem tentativa falha, `parada.tipo="trava"`, `libera_em` = agora + 1 min. Hoje isso viraria "não consegui preparar a etapa" (tentativa falha).
7. **Dia e contadores.** Dia = 00:00–23:59 em `FABRICA_FUSO` (padrão `America/Sao_Paulo`). O gasto do dia soma custo cobrado e reservado das tentativas **pelo `started_at`**: uma reserva aberta às 23:59 e fechada às 00:05 conta inteira no dia em que começou. `max_videos_dia` (instalação e projeto) conta trabalhos **iniciados** no dia (primeira tentativa), de lote ou avulsos, pela CLI ou pelo painel.
8. **Portão e juiz nunca travam a fila.** Item parado em portão (quadro, roteiro, conferência esgotada) ou em teto por vídeo fica "esperando você" e o trabalhador pega o próximo. Aprovou na revisão: volta para a fila com a mesma prioridade.
9. **Classe da falha explícita, não deduzida do tipo de erro.** `ProviderError` ganha o campo `classe`:
   - `nao_cobrado_transitorio`: falhou com certeza antes de enviar e pode dar certo depois (sem conexão antes do envio, resposta 429 "muitos pedidos", 5xx na hora de enviar). Nova tentativa automática até 3 vezes, esperando 1, 5 e 15 min.
   - `talvez_cobrado` (**padrão** de `ProviderError` e de qualquer erro inesperado): falhou depois de enviar. Se o provedor devolveu número de pedido remoto, ele passa a ser **gravado na tentativa antes de esperar o resultado** (`cost_basis.pedido_remoto`) e a retomada **consulta o mesmo pedido**; sem número, **nenhuma nova tentativa automática**: "falhou — pode ter sido cobrado; confira".
   - **Gasto pago desligado (teto da instalação = 0) não é falha nem entra em classe nenhuma**: é `TetoAtingido` com `tipo="gasto_desligado"`, o trabalho fica `parado` com a mensagem "defina FABRICA_SPEND_CAP_USD no .env", e a estimativa e a criação já avisam antes (mesma regra da SPEC-016, decisão 10). Só se algum provedor repetir essa checagem por conta própria e ela for alcançada é que vale a classe abaixo.
   - `configuracao` (**padrão** de `NotCharged`): chave ausente, entrada recusada pela validação, sem campeão, vídeo de terceiros com modelo externo, imagens demais. Nenhuma nova tentativa; o item falha com o motivo e o lote segue.
   Cada provedor marca explicitamente os erros transitórios que conhece (ex.: o "não consegui falar com o ElevenLabs" antes do envio vira `nao_cobrado_transitorio`); o que não for marcado cai no padrão mais seguro. A classe fica gravada em `cost_basis.classe_falha`. O que já ficou pronto nunca roda de novo (`retry_failed`).
10. **Pausa dentro de `run_job`.** `run_job` ganha o parâmetro `deve_parar` (função), consultado **antes de cada `_run_task`**. O escalonador passa uma função que olha pausa geral, lote pausado/cancelado e item cancelado. Se for parar: `parada.tipo="pausa"` (ou `"cancelado"`), trabalho `parado`, laço encerrado. A etapa que já estava rodando termina (chamada paga enviada não se desfaz). Retomar limpa a parada e devolve à fila.
11. **Retomada depois de queda:** ao ligar, `recover_stuck_jobs` (existe) fecha o que ficou "rodando"; o escalonador relê lotes `rodando`, recoloca os itens não terminados, solta paradas vencidas (`libera_em` passado) e retoma pela consulta as tentativas `talvez_cobrado` com pedido remoto.
12. **Entradas aceitas:**
    - **N vídeos de origem**: fontes já importadas ou vários arquivos enviados (cada um com direitos). Fonte `referencia` com modelo externo é barrada na estimativa, item por item; o lote não confirma com ela.
    - **N roteiros prontos** (`criar`): blocos separados por `---`, ou `.txt`/`.csv`. O texto foi escrito pelo fundador: a API grava cada um como artefato de texto (direitos `proprio`, `params.roteiro_origem="fundador"`, `roteiro_enviado_em`), e a `criar` vai aceitar `roteiro_pronto` (id do artefato) **no lugar** da etapa `roteiro/escrever` — não há roteiro de IA para ler.
    - **N temas** (`criar` com roteiro escrito por IA): cada roteiro continua com o portão de leitura (`gate_tipo="texto"`). A estimativa avisa "200 roteiros para você ler um a um". **A confirmação recusa `aprovar_roteiro=false`** nos parâmetros do lote (trava da SPEC-016).
13. **Ordem da fila:** prioridade do lote (alta, normal, baixa) → prioridade do item → data de confirmação → ordem do item.
14. **Mudar lote confirmado só por ação explícita:** "reaplicar padrões vN / trocar modelo nos não começados" cancela esses trabalhos e cria novos, com nova estimativa e nova confirmação.
15. **Estimativa "velha".** O `estimativa_id` é o sha256 de: receita; entradas (ids e sha256 dos arquivos das fontes e roteiros); parâmetros do lote; provedores; versão dos padrões; versão da ficha; conteúdo de `catalogo/modelos.yaml` (onde estão os preços); teto restante da instalação arredondado ao centavo. Vale **24 h**. Na confirmação, a fábrica recalcula o hash: diferente ou vencido = 409 "a estimativa mudou; veja a nova". A estimativa de muitos itens roda **em segundo plano**, com barra de progresso ("estimando 37 de 200"); a medição de enquadramento fica gravada na fonte (já é assim) e não se repete. O tempo de estimar 200 itens nesta máquina é 💭 desconhecido e será medido (L15b).
16. **Alugar placa de vídeo (RunPod) fica fora** desta SPEC (a carta previa aqui): pede aviso, teto e SPEC própria. Mas a pergunta de custo ao fundador (Q3) já traz essa opção, porque é a mais barata para 200/dia.

## Modelo de dados

- **`lotes_producao`**: `id` (`lpr_`), `project_id`, `nome`, `receita`, `params_trabalho`, `provedores`, `padroes_versao`, `prioridade`, `estado` (`rascunho` → `confirmado` → `rodando` ⇄ `pausado` → `concluido`/`cancelado`), `estimativa` (JSON: `id`, `criada_em`, mínimo, pior caso, por item, não estimado, dias previstos, avisos, itens bloqueados, progresso), `teto_usd`, `alteracoes_teto` [{de, para, quando, por}], `confirmado_em`, `criado_em`, `terminado_em`.
- **`itens_lote`**: `id`, `lote_id`, `ordem`, `entrada` (`{"fonte_id"}` · `{"roteiro_artifact"}` · `{"tema"}`), `job_id`, `prioridade`, `cancelado`, `novas_tentativas`, `proxima_tentativa_em`, `estimativa_usd` {mínimo, pior caso}.
- **Estado do item** (derivado, não gravado, exceto `cancelado`): `na_fila` (trabalho pendente, ou `parado` com `tipo=trava`, que solta sozinho) · `rodando` · `esperando_voce` (`aguardando` em portão, ou `parado` com `tipo=video`) · `parado_pelo_teto` (`parado` com `gasto_desligado`/`instalacao`/`dia_*`/`lote`) · `pausado` (`parado` com `pausa`) · `nova_tentativa_em` (falhou com `nao_cobrado_transitorio` e contador < 3) · `falhou` · `pronto` · `cancelado`.
- **`jobs.pedido_rodar_em`** (coluna nova): entrega da CLI ao escalonador.
- **Catálogo**: `concorrencia` (opcional).
- **`ProviderError.classe`** (`providers/base.py`).
- **`.env`** (nomes; valores só no arquivo local): `FABRICA_TETO_DIARIO_USD` (0 = sem teto diário), `FABRICA_MAX_VIDEOS_DIA` (padrão 10), `FABRICA_TRABALHADORES` (padrão 2), `FABRICA_FUSO`.

## Contrato da API

| Rota | O que faz |
|---|---|
| `POST /api/projetos/{slug}/lotes` | cria o rascunho `{nome, receita, entradas[], params, provedores, prioridade}`; dispara a estimativa em segundo plano |
| `GET /api/lotes/{id}` | detalhe; enquanto estima, traz o progresso |
| `POST /api/lotes/{id}/estimar` | refaz a estimativa |
| `POST /api/lotes/{id}/confirmar` | `{estimativa_id, teto_usd}`; 409 se a estimativa mudou ou venceu; recusa item bloqueado, `aprovar_roteiro=false`, teto acima do restante da instalação, capacidade sem modelo numa etapa do plano. Cria os trabalhos e põe na fila |
| `PATCH /api/lotes/{id}` | `{prioridade}` ou `{teto_usd, confirmacao: "AUMENTAR TETO"}` (aumentar exige a frase; não passa do restante da instalação; fica em `alteracoes_teto`; solta itens parados por teto do lote) |
| `POST /api/lotes/{id}/pausar` · `/retomar` · `/cancelar` (`{"confirmacao": "CANCELAR"}`) | |
| `POST /api/lotes/{id}/itens/{item}/tentar-de-novo` · `/cancelar` · `PATCH …/itens/{item}` `{prioridade}` | |
| `POST /api/lotes/{id}/reaplicar` | `{padroes_versao?, provedores?}` nos não começados; nova estimativa para confirmar |
| `GET /api/lotes?projeto=` · `GET /api/lotes/{id}/relatorio` (`?formato=csv`) | |
| `GET /api/fila` | rodando agora por provedor, vagas, gasto de hoje (cobrado e **reservado**) × teto do dia, vídeos de hoje × máximo, paradas e quando soltam |
| `POST /api/fila/pausar` · `/retomar` | pausa geral |

## Contrato da CLI

- `fabrica lote criar -p <projeto> --receita modelar (--fontes … | --pasta <dir> --direitos proprio | --roteiros arquivo.txt | --temas arquivo.txt) [--prioridade alta]` → mostra a estimativa e o id; **não começa**.
- `fabrica lote confirmar <lpr_…> --estimativa <id> --teto 3.00` · `fabrica lote teto <lpr_…> 5.00 --sim` · `fabrica lote ver|listar|pausar|retomar|prioridade|reaplicar <lpr_…>` · `fabrica lote cancelar <lpr_…> --sim` · `fabrica lote relatorio <lpr_…> [--csv arquivo]`.
- `fabrica fila ver` · `fabrica fila pausar|retomar` · `fabrica fila rodar` (recusa se já houver escalonador).
- Comandos de receita com escalonador ligado: entregam e saem (decisão 3); `--esperar` acompanha.

## Telas

1. **Aba "Lotes"** no projeto: barra por estado (na fila · rodando · esperando você · parado pelo teto · pausado · prontos · falhou), gasto × teto, botões.
2. **"Novo lote"** em três passos: entradas → "Usando os padrões do projeto (versão 4)" e o que muda só neste lote → estimativa (mínimo, pior caso, não estimado, dias previstos, bloqueados, avisos; barra "estimando 37 de 200"), caixa obrigatória **"Entendi: este lote pode custar até US$ X (R$ Y)"**, teto do lote preenchido com o pior caso, **Confirmar e começar**.
3. **Tela do lote**: itens com estado, motivo, custo; "esperando você" leva à revisão; "Aumentar teto do lote" pede a frase; "Relatório".
4. **Faixa "Fila"** no topo: rodando agora, gasto de hoje (com "reservado agora") × teto do dia, vídeos de hoje × máximo, "Pausar tudo".

## Estimativa e relatório

- **Estimativa do lote** = soma das estimativas de cada item pelo mesmo cálculo de `POST /api/trabalhos/estimar`. Mostra mínimo, pior caso, não estimado (com faixa 💭 quando houver) e **dias previstos** 🧮 = maior entre (pior caso ÷ teto diário) e (itens ÷ máximo por dia). Rotulada "estimativa 💭".
- **Relatório**: itens por estado; custo real (🧮 uso informado × tabela; reservas "pode ter sido cobrado" separadas); simulado à parte (como `summarize`); estimado × real; tempo de relógio e de máquina; juiz (de primeira · depois de refazer · esgotou); humano (aprovou · corrigiu · desistiu); custo por vídeo pronto e por minuto; evidência por item ("contém simulação" no lote se houver uma). CSV, uma linha por item.

## Degraus e contas para decidir verba (vídeo de 2 min)

| Degrau | Como prova | Situação |
|---|---|---|
| 10/dia | lote de 10, simulados, tetos valendo | alvo desta SPEC |
| 30/dia | lote de 30 simulados + lote real de 3 itens curtos (≤ US$ 0,50) | alvo desta SPEC |
| 200/dia | 200 itens com provedor de mentira instantâneo (só encanamento) | **produção real não cabe nesta máquina nem no orçamento atual** |

**Premissas das contas por API:** "refazer com personagem" (`modelar`); vídeo de 2 min; 12 a 24 tomadas; Wan 2.2 Animate no WaveSpeed a 💭 US$ 0,04/s (480p) ou US$ 0,08/s (720p), preço de tabela nunca rodado por nós (R7); quadro-chave 🧮 ~US$ 0,05 e juiz IA 🧮 ~US$ 0,03 por quadro, uma olhada (SPEC-008); **tudo de primeira**; sem voz, sem boca e sem roteiro. Com o pior caso do juiz (3 tentativas), quadros e juiz triplicam: + US$ 1,92–3,84 por vídeo 🧮. No fal, a cobrança é por bloco de 16 quadros: vídeo a 30 qps sai ~1,9× (R7).

| Por API (🧮 sobre preço 💭) | Por vídeo | 30/dia | 200/dia |
|---|---|---|---|
| 480p | US$ 5,76–6,72 | US$ 173–202 | US$ 1.152–1.344 |
| 720p | US$ 10,56–11,52 | US$ 317–346 | US$ 2.112–2.304 |

**Por placa alugada** (💭 estimativa do R3 §6.3, 720p, já com novas tentativas, tempo parado, voz e boca; **não medida**), somando quadros e juiz por API (US$ 0,96–1,92 por vídeo): cenário esperado ≈ **US$ 70–100/dia para 30 vídeos** e ≈ **US$ 460–650/dia para 200 vídeos**, supondo o preço mediano do Vast (US$ 0,71/h); no RunPod Secure (US$ 1,39/h) ou Serverless (US$ 1,89/h), só a placa sai a US$ 528–718/dia para 200. O R3 tem também um cenário otimista (bem menor) e um pessimista (perto do custo por API).

**Criar do zero com imagens e movimento de câmera (`criar`):** 🧮 US$ 0,14 por 20 s (uma prova, SPEC-007); extrapolando em linha reta 💭, 2 min ≈ US$ 0,84 e 200/dia ≈ US$ 170/dia.

**Horas desta máquina nas etapas locais grátis** (legenda, câmeras, som): 📊 13 s de vídeo em menos de 1 min (SPEC-014) → 🧮 2 min ≈ 9,2 min (teto, não média); **30/dia ≈ 4,6 h**; **200/dia ≈ 30,8 h por dia: não cabe em 24 h**. Não inclui a transcrição local da `modelar`; com concorrência 1 nesses passos, tudo é em fila. O degrau 200 pede outra máquina (SPEC-013).

**Reserva do juiz e teto diário:** cada olhada do juiz IA reserva 📊 US$ 0,385 (pior caso, SPEC-008) até trocar pelo real; com teto diário de US$ 1, só cabem 2 olhadas ao mesmo tempo. A faixa "Fila" mostra o reservado.

## Regras de dinheiro, evidência e direitos

- Nada começa sem confirmação explícita com o valor na tela; a confirmação fica gravada (`confirmado_em`, teto, `estimativa_id`). Aumentar teto do lote pede a frase e fica registrado.
- O teto do lote nunca passa do restante da instalação; bater nele para o item, não falha.
- Toda tentativa continua registrando provedor, modelo, tempo, custo, base do custo e evidência.
- Vídeo de terceiros com modelo externo barrado na estimativa e de novo no motor.
- Item com etapa simulada sai rotulado simulado no lote, no relatório e na revisão.

## Critérios de aceite

| # | Critério | Como será testado |
|---|---|---|
| L1 | Rascunho de 5 fontes: estimativa por item e total; **nenhum trabalho criado** antes de confirmar | teste da API |
| L2 | Confirmar: estimativa com hash diferente ou com mais de 24 h → 409; fonte `referencia` + modelo externo → recusado com o item citado; teto acima do restante → recusado; **`aprovar_roteiro=false` num lote de temas → recusado**; capacidade sem modelo → recusado | teste da API |
| L3 | Confirmar cria um trabalho por item com a fotografia; mudar o padrão depois não muda; `reaplicar` só nos não começados, com nova confirmação | teste |
| L4 | Teto diário US$ 0,10 e etapas de mentira pagas a US$ 0,04: a 3ª não sai, item "parado pelo teto", **sem tentativa falha**, `run_job` termina; virar o dia (relógio falso) solta sozinho; reserva aberta às 23:59 e fechada às 00:05 conta no dia anterior | teste com relógio controlado |
| L4b | A tabela de tetos: cada `tipo` leva ao estado do item da tabela e é destravado pelo que a tabela diz (6 casos, incluindo **teto da instalação = 0 → `gasto_desligado`, sem tentativa falha**, + trava ocupada) | teste por linha |
| L5 | `max_videos_dia=3` e 5 itens: 3 começam hoje, 2 amanhã; trabalho avulso da CLI conta no mesmo contador | teste com relógio controlado |
| L6 | Provedor com `concorrencia=1` nunca tem 2 chamadas ao mesmo tempo com 2 trabalhadores e 4 itens | teste com provedor que registra entrada/saída |
| L6b | Com o escalonador ligado, `fabrica modelar` entrega o trabalho (não roda no próprio processo); com o escalonador desligado, a CLI roda pela mesma vaga de arquivo e **não abre uma 2ª chamada** num provedor com `concorrencia=1` ocupado por outro processo | teste com dois processos |
| L7 | Juiz reprova até esgotar no item 2: item 2 "esperando você", itens 3–5 terminam | teste |
| L8 | `nao_cobrado_transitorio` tentado de novo até 3 vezes com espera; **chave ausente (`configuracao`) não é tentada de novo**; `talvez_cobrado` sem pedido remoto não é tentado sozinho; erro inesperado sem classe cai em `talvez_cobrado`; o resto do lote segue | teste com provedores de cada tipo |
| L9 | `talvez_cobrado` com pedido remoto: depois de queda, a retomada consulta o mesmo pedido, sem 2º envio | teste com provedor que conta envios |
| L10 | Queda entre etapas e dentro de uma etapa: ao religar, nenhuma etapa pronta roda de novo; o lote termina; nº de tentativas = esperado | teste que interrompe e religa o escalonador |
| L10b | Queda **enquanto espera a vaga** do provedor (outro processo segura a única vaga): ao religar, não existe tentativa daquela etapa, nem reserva, nem aviso "pode ter sido cobrado"; a etapa roda normalmente quando a vaga solta | teste que mata o trabalhador durante a espera |
| L11 | Pausar o lote: `deve_parar` é consultado antes de cada etapa; a que rodava termina; nenhuma nova começa; trabalho `parado` com `tipo=pausa`; retomar continua; cancelar marca os não começados e mantém o custo do que rodou | teste |
| L11b | Trava de gasto ocupada por mais de 30 s: sem tentativa falha, `parada.tipo="trava"`, solta sozinha depois de 1 min | teste segurando `spend_lock` em outra linha |
| L12 | Lote "alta" confirmado depois passa na frente dos itens ainda na fila de um "normal" | teste |
| L13 | Segundo escalonador é recusado com mensagem em português | teste |
| L13b | A CLI decide pelo batimento, sem tocar em `escalonador.lock`: escalonador subindo ao mesmo tempo que um `fabrica modelar` não é recusado; batimento com mais de 30 s = desligado; avulso que termina `parado/trava` imprime "rode de novo em 1 minuto" | teste com dois processos |
| L14 | Relatório com números conhecidos; simulado à parte; CSV uma linha por item | teste |
| L14b | Aumentar o teto do lote sem a frase → 400; com a frase → registrado e itens parados por teto do lote voltam | teste da API |
| L15 | 200 itens com provedor de mentira instantâneo terminam sem "database is locked", com o tempo medido | 📊 teste longo, em segundo plano, uma vez |
| L15b | Estimativa de 100 itens em segundo plano com progresso, tempo medido nesta máquina | 📊 medido uma vez |
| L16 | Painel: Novo lote → estimativa com "Entendi" → confirmar → barra andando → item esperando leva à revisão | passo novo em `web/e2e/fluxo.mjs`, provedores simulados |
| L17 | Prova real opcional (aviso antes): 3 itens curtos, teto US$ 0,50; real × estimado no relatório | conferência com 📊 tempo e 🧮 custo |

## O que fica de fora

- Alugar placa de vídeo sob demanda (RunPod) e desligar quando a fila esvazia (pede SPEC própria e aviso).
- Escolha automática do provedor mais barato por item; "melhor horário" de produção.
- Várias máquinas na mesma fila (SPEC-013).
- Matriz "gancho × personagem × chamada final" (ideia do Arcads, R4).

## Riscos

- **SQLite com vários trabalhadores:** "database is locked" apesar do WAL e da espera de 30 s; L15 mede. Remédio: menos trabalhadores ou Postgres na SPEC-013.
- **Reserva alta prende o teto do dia** (US$ 0,385 por olhada do juiz): vazão baixa com teto diário baixo; mostrado na faixa "Fila".
- **Classe errada num provedor** faria pagar duas vezes; por isso o padrão é `talvez_cobrado` e só erros marcados um a um viram transitórios.
- **Fila parada esperando revisão:** com `aprovar_quadro` ligado e sem juiz que segue sozinho, todo item para no 1º quadro; a estimativa avisa.
- **Máquina dormindo ou desligada** pausa a fila; a retomada cobre, mas o dia perde horas.
- **CLI antiga em outro terminal** durante a troca de versão: a vaga em arquivo e o `job_lock` seguram o pior caso (duas chamadas no mesmo provedor).

## Perguntas para o fundador

| # | Pergunta | Recomendação | Nota | Efeito de cada opção |
|---|---|---|---|---|
| Q1 | **Teto por dia** enquanto o orçamento é US$ 10? | US$ 1 por dia | 75 | US$ 1: a verba dura ao menos 10 dias e um erro custa no máximo US$ 1/dia; só 2 olhadas do juiz IA cabem ao mesmo tempo. US$ 3: 3× mais rápido, um dia ruim come 30% da verba. Sem teto diário: só o teto total segura |
| Q2 | Em lote, quadros **aprovados pelo juiz seguem sozinhos** para o vídeo? | Sim, com o juiz `rosto` (grátis) e 1 em cada 10 para você olhar | 70 | Sim: a fila anda sem você; o juiz pode errar para cima. Não: você aprova todo quadro; seguro, mas o lote vira centenas de cliques |
| Q3 | Para chegar a 200 vídeos de 2 min/dia, qual caminho estudar? **(a)** só API (480p ≈ US$ 1.150–1.350/dia; 720p ≈ US$ 2.100–2.300/dia) · **(b)** placa alugada (💭 ≈ US$ 460–650/dia em 720p, não medida, **supondo o preço mediano do Vast, US$ 0,71/h**; no RunPod Secure ou Serverless só a placa já vai a US$ 528–718/dia, antes dos quadros e do juiz; exige SPEC própria, aviso e montar o modelo na placa) · **(c)** mais "criar do zero" com imagens (💭 ≈ US$ 170/dia; sem pessoa se mexendo de verdade) | Decidir depois do degrau 30 medido; a tendência é **(b) para o vídeo + (c) para parte do volume** | 80 | (a) mais simples, sem montar nada, mas o mais caro. (b) cerca de 3 a 5× mais barato que (a) no mesmo 720p, mas é estimativa e dá trabalho de montagem; risco de placa parada cobrando. (c) o mais barato e já funciona, mas é outro tipo de vídeo (imagens com movimento de câmera) |

Vão para `TAREFAS-DO-AMANDUS.md` quando a SPEC for aprovada; até lá: sem teto diário além do total, `max_videos_dia=10` e nada começa sem confirmação dele.

## Números usados

| Número | Tipo | Fonte |
|---|---|---|
| Quadro ~US$ 0,05; juiz ~US$ 0,03 | 🧮 uso informado × tabela | SPEC-008 |
| Vídeo US$ 0,04/s (480p), 0,08/s (720p) | 💭 tabela, não rodado | R7 |
| Custos por vídeo e por dia por API | 🧮 conta sobre os números acima (refeita pelo juiz) | parecer de 2026-12-10 |
| Placa alugada US$ 70–100/dia (30) e 460–650/dia (200) | 💭 R3 §6.3 extrapolado + 🧮 | parecer de 2026-12-10 |
| `criar` US$ 0,14 por 20 s | 🧮 uma prova | SPEC-007 |
| 13 s de acabamento em < 1 min; 4,6 h e 30,8 h por dia | 📊 / 🧮 | SPEC-014; parecer |
| Reserva do juiz US$ 0,385 | 📊 gravado na prova | SPEC-008 |

## Ordem de construção (cada passo com teste escrito antes)

1. (Pré-requisito: passos 1 e 6 da SPEC-016.) Tetos `dia_instalacao`, `dia_projeto`, `lote` em `gastos.autorizar` com relógio injetável; `GastoOcupado` (L4, L4b, L11b).
2. `ProviderError.classe`, padrões seguros e marcação dos erros transitórios conhecidos, provedor por provedor (L8).
3. Tabelas `lotes_producao`, `itens_lote`; rascunho e estimativa em segundo plano com `estimativa_id` (L1, L2, L15b).
4. Confirmar, aumentar teto, `reaplicar` (L3, L14b).
5. Escalonador com trava única, arquivo de batimento, N trabalhadores, prioridade, `deve_parar`, pausa geral, máximo por dia e o **gancho `disparar_publicacoes(agora)` chamado a cada volta** (vazio aqui; preenchido no passo 7 da SPEC-011); substitui `api.Runner` sem mudar as rotas atuais (L5, L11, L12, L13).
6. Vagas por provedor em arquivo, pegas antes de `_prepare`; CLI entrega ao escalonador (pelo batimento) ou usa as mesmas vagas (L6, L6b, L10b).
7. Novas tentativas por classe; pedido remoto gravado no WaveSpeed (L7, L9).
8. Retomada depois de queda (L10).
9. Relatório e CSV; teste de 200 itens (L14, L15).
10. Painel; passeio (L16).
11. Prova real pequena, só com aviso e confirmação (L17).

## Resposta ao primeiro parecer (2026-12-10)

Nota recebida: **74/100** (bloqueadores B09-1 a B09-4).

| Item do parecer | O que mudou e onde |
|---|---|
| B09-1 · "parado pelo teto" × "esperando você" | Tabela única na decisão 5 (igual à da SPEC-016): teto por vídeo → esperando você; dia/lote/instalação → parado pelo teto; quem destrava cada um; mecanismo no motor vem da SPEC-016 (`TetoAtingido`, `Status.PARADO`, `jobs.parada`); L4b testa linha a linha |
| B09-2 · classe da falha | Decisão 9: `ProviderError.classe` com padrões seguros (`talvez_cobrado`; `NotCharged` = `configuracao`), marcação explícita dos transitórios; L8 testa chave ausente sem nova tentativa |
| B09-3 · CLI fura o escalonador | Decisão 3 (CLI entrega via `jobs.pedido_rodar_em`, ou roda pelas mesmas vagas) e decisão 4 (vagas em arquivo, entre processos); L6b com dois processos; contador do dia vale para avulsos (L5) |
| B09-4 · lote de temas desliga o roteiro | Decisão 12 e rota `confirmar`: recusa `aprovar_roteiro=false`; L2; `roteiro_pronto` substitui a etapa só quando o texto é do fundador |
| Outro 1 · aumentar teto do lote | `PATCH /api/lotes/{id}` com `teto_usd` e frase; CLI `fabrica lote teto`; L14b |
| Outro 2 · `estimativa_id` e desempenho | Decisão 15 (o que entra no hash, validade 24 h, estimativa em segundo plano com progresso); L2, L15b |
| Outro 3 · pausa em `run_job` | Decisão 10 (`deve_parar` antes de cada `_run_task`); L11 |
| Outro 4 · `Busy` da trava de gasto | Decisão 6 (`GastoOcupado`, sem tentativa falha); tabela; L11b |
| Outro 5 · reserva que atravessa a meia-noite | Decisão 7 (conta pelo `started_at`); L4 |
| Outro 6 · Q3 sem placa alugada | Q3 com três opções, números, nota e efeito |
| Outro 7 · premissas dos números | Seção "Degraus e contas" com premissas escritas, 720p, pior caso do juiz, fal 1,9×, reserva do juiz; números trocados pela conta refeita do parecer |

## Resposta ao segundo parecer (2026-12-10)

Nota recebida: **86/100**, sem bloqueador.

| Item do parecer | O que mudou e onde |
|---|---|
| Obrigatório 1 · vaga pega depois da reserva e com a tentativa aberta | Decisão 4: a vaga é pega antes de `_prepare`, sem tentativa nem reserva; queda na espera não deixa "pode ter sido cobrado"; L10b; passo 6 |
| Obrigatório 2 · teto igual a zero diverge da 016 | Decisão 5 (linha `gasto_desligado` na tabela) e decisão 9 (não é falha nem classe; `parado` com a mensagem do `.env`), com a mesma frase da SPEC-016, decisão 10; L4b |
| Obrigatório 3 · o escalonador também publica | Decisão 2 (gancho `disparar_publicacoes(agora)` a cada volta; nenhum outro processo envia) e passo 5 da construção, ligado ao passo 7 da SPEC-011 |
| Melhoria · CLI × escalonador subindo | Decisão 3: arquivo de batimento; a CLI nunca pega `escalonador.lock`; L13b |
| Melhoria · avulso que termina `parado/trava` | Decisão 3: a CLI avisa "rode de novo em 1 minuto"; L13b |
| Melhoria · Q3 e o preço do Vast | Q3 e seção "Degraus e contas": US$ 460–650 supõem o Vast (US$ 0,71/h); RunPod Secure/Serverless só a placa = US$ 528–718/dia |
| Coerência | Releitura das três: tabela de tetos igual à da 016 (agora com `gasto_desligado`); estado `trava` aparece como "na fila"; o escalonador é o único que dispara publicações, como diz a SPEC-011 (decisão 11) |
