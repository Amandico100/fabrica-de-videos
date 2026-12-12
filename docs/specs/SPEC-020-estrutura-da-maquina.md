# SPEC-020 · Estrutura da máquina (ofertas, contas, formatos, qualidade, campanhas, lotes, pasta pronta)

**Estado:** construída em 2026-12-11 em duas fases (1ª: cadastro, lote e pasta; 2ª: estratégia de venda, tetos do lote e do dia, pausa e variações; sem juiz antes; revisão de código depois) · **Nível:** ALTO (cria N trabalhos de uma vez) · **Orçamento:** US$ 0 (tudo provado com provedor simulado).
Depende de: SPEC-016 (padrões e tetos, construída). Usa o desenho da SPEC-009 (lote) e da SPEC-011 (só a parte "pasta pronta"), em corte mínimo.
Contrato para o painel: **este arquivo é fiel ao código** (`fabrica/api_maquina.py`). Toda rota fica sob `/api`. Erros voltam como `{"detail": "mensagem em português dizendo o que fazer"}` com 400 (pedido errado), 404 (não existe) ou 409 (estado não permite).

## 1. Entidades

```
Projeto ─┬─ Ofertas (o que se vende) ── Materiais (fotos e vídeos reais, com origem)
         ├─ Contas (onde se posta; só cadastro)
         ├─ Padrões (SPEC-016) + campo novo "qualidade"
         └─ Campanhas = oferta × formato × contas
               └─ Lotes (N vídeos de uma vez) ── Itens ── Trabalho do motor (job)
Formatos: cartões fixos da instalação (código), ligados a uma receita do motor.
```

| Tabela | Campos | Notas |
|---|---|---|
| `ofertas` (`ofr_`) | `project_id`, `nome`, `tipo` (`produto_fisico`·`roupa`·`infoproduto`), `preco_brl` (número ou nulo), `links` {rede: url}, `chamada_final`, `pode_dizer` [texto], `nao_pode_dizer` [texto], `musica` {rede: texto}, `observacao`, `arquivada`, `criado_em`, `atualizado_em` | `links` aceita a chave `padrao` (vale para rede sem link próprio) |
| `oferta_materiais` (`omt_`) | `oferta_id`, `artifact_id`, `tipo` (`foto`·`video`), `origem` (`proprio`·`fornecedor`·`terceiros`), `nome`, `prova_origem` (texto: "nota de compra", "autorização do vendedor por mensagem"…), `criado_em` | arquivo no depósito (`dados/artefatos`), nunca no git. `terceiros` fica marcado como referência na procedência: o motor não manda para serviço de fora |
| `contas` (`cta_`) | `project_id`, `rede`, `arroba`, `titular`, `idioma`, `pais`, `limite_dia`, `saude` (`ok`·`atencao`·`parada`), `observacao`, `criado_em`, `atualizado_em` | **sem senha, sem token, sem login, sem criar conta por robô.** Única por (projeto, rede, arroba). Redes: `tiktok, instagram, facebook, youtube, kwai, shopee, mercadolivre, pinterest, x, threads, outra` (acrescentar rede = só acréscimo; nomes de colunas e rotas não mudam, a frente `fabrica/integracoes/` lê esta tabela) |
| `campanhas` (`cmp_`) | `project_id`, `nome`, `oferta_id`, `formato`, `contas` [ids], `qualidade` (nulo = padrão do projeto), `personagem_id`, `params` {}, `provedores` {capacidade: modelo}, `legenda`, `hashtags` [texto], `estado` (`ativa`·`arquivada`), `criado_em`, `estrategia` (nulo = a do formato) | contas e oferta precisam ser do mesmo projeto |
| `lotes_producao` (`lpr_`) | `campanha_id`, `project_id`, `quantidade`, `qualidade`, `params`, `teto_por_video_usd`, `estado` (`rascunho`·`confirmado`·`pausado`·`cancelado`), `estimativa` {}, `pasta` (última exportação), `confirmado_em`, `criado_em`, `teto_usd` (obrigatório para confirmar), `alteracoes_teto` [] | colunas da 2ª fase entram em banco antigo pelo `_NEW_COLUMNS` de `db.py` | |
| `itens_lote` (`itl_`) | `lote_id`, `ordem`, `entrada` {`fonte_id`?, `params`?, `variacao_de`?}, `job_id` (nulo até confirmar) | |

**Formatos** não são tabela: são cartões em `fabrica/formatos.py` (os dez da tabela 5.1 do plano). A `situacao` é calculada na hora: `pronto` se a receita do cartão está registrada no motor, senão `em_construcao`. Assim, quando `produto_narrado`, `achadinhos` ou a nova `modelar` entrarem, o cartão vira `pronto` sozinho.

**Níveis de qualidade:** `rascunho`, `padrao`, `maximo`. Ficam no padrão do projeto (campo `qualidade` da SPEC-016, grupo "Qualidade") e podem ser trocados por campanha, por lote e por trabalho (`params.qualidade`). **Quem interpreta o nível são as receitas**; aqui só se guarda, valida e repassa. Ordem de precedência no lote: lote > campanha > padrão do projeto > `padrao`.

## 2. O que cada trabalho do lote recebe em `params`

```json
{
  "qualidade": "padrao",
  "oferta_id": "ofr_…",
  "oferta": {
    "id": "ofr_…", "nome": "Mop giratório", "tipo": "produto_fisico", "preco_brl": 49.9,
    "links": {"tiktok": "https://…", "padrao": "https://…"}, "chamada_final": "Link na bio",
    "pode_dizer": ["limpa em 2 minutos"], "nao_pode_dizer": ["mata 99% das bactérias"],
    "musica": {"shopee": "sem música"},
    "material": [{"artifact": "art_…", "tipo": "foto", "origem": "proprio", "nome": "frente"}]
  },
  "campanha_id": "cmp_…", "lote_producao": "lpr_…", "lote_item": 1,
  "...": "mais os params da campanha, do lote e do item (nessa ordem de prioridade: item > lote > campanha)"
}
```

Se a receita declara no formulário os campos `produto`, `preco`, `beneficios` ou `chamada_final` (é o caso das receitas de loja de `fabrica/receitas_loja.py`), o lote os preenche com a oferta (nome; "R$ 49,90"; `pode_dizer`, um por linha; chamada final), a não ser que o item, o lote ou a campanha já tragam o valor. Campos de lista própria da receita (`produtos` dos achadinhos, `referencias` da biblioteca) **não** são preenchidos: vão em `params` da campanha, do lote ou do item.

`oferta` é **preenchida só pelo servidor** (vale também para `POST /api/trabalhos`: mande `params.oferta_id` e a fábrica põe a fotografia da oferta; mandar `params.oferta` direto é recusado). Receitas de loja leem `params.oferta.material` (formato `{"artifact": id}`, o mesmo das entradas de tarefa).

## 3. Rotas

### 3.1 Listas de opções (para os formulários)

`GET /api/maquina/opcoes` →
```json
{"redes": ["tiktok","instagram","facebook","youtube","kwai","shopee","mercadolivre","pinterest","x","threads","outra"],
 "saude_conta": ["ok","atencao","parada"],
 "tipos_oferta": ["produto_fisico","roupa","infoproduto"],
 "origens_material": ["proprio","fornecedor","terceiros"],
 "qualidades": [{"id":"rascunho","nome":"Rascunho","descricao":"…"},{"id":"padrao",…},{"id":"maximo",…}],
 "limite_postagens_padrao": 2}
```

### 3.2 Ofertas

| Método e caminho | Corpo | Resposta |
|---|---|---|
| `GET /api/projetos/{slug}/ofertas?arquivadas=false` | — | `[Oferta]` |
| `POST /api/projetos/{slug}/ofertas` | `{nome*, tipo*, preco_brl, links, chamada_final, pode_dizer, nao_pode_dizer, musica, observacao}` | 201 `Oferta` |
| `GET /api/ofertas/{id}` | — | `Oferta` |
| `PATCH /api/ofertas/{id}` | qualquer campo do POST, mais `arquivada` | `Oferta` |
| `DELETE /api/ofertas/{id}` | — | `{"removida": id, "arquivada": bool}` (em uso por campanha → só arquiva) |
| `POST /api/ofertas/{id}/materiais` | multipart: `arquivo*` (imagem `.png .jpg .jpeg .webp` ou vídeo `.mp4 .mov .webm .mkv .m4v`), `origem*`, `nome`, `prova_origem` | 201 `Material` |
| `DELETE /api/ofertas/{id}/materiais/{material_id}` | — | `{"removido": material_id}` (o arquivo fica no depósito) |

```json
// Oferta
{"id":"ofr_1a2b3c4d5e6f","projeto_id":"prj_…","nome":"Mop giratório","tipo":"produto_fisico",
 "preco_brl":49.9,"links":{"tiktok":"https://…"},"chamada_final":"Toca no carrinho",
 "pode_dizer":["limpa em 2 minutos"],"nao_pode_dizer":["mata 99% das bactérias"],
 "musica":{"shopee":"sem música com direito autoral"},"observacao":"","arquivada":false,
 "materiais":[{"id":"omt_…","tipo":"foto","origem":"proprio","nome":"frente",
               "prova_origem":"comprei e fotografei","artefato_id":"art_…",
               "url":"/api/artefatos/art_…","criado_em":"…"}],
 "materiais_por_origem":{"proprio":1},"avisos":[],
 "criado_em":"2026-12-11T…","atualizado_em":"2026-12-11T…"}
```
`avisos` traz, por exemplo, "sem material real" ou "material de terceiros: use só como apoio".

### 3.3 Contas

| Método e caminho | Corpo | Resposta |
|---|---|---|
| `GET /api/projetos/{slug}/contas` | — | `[Conta]` |
| `POST /api/projetos/{slug}/contas` | `{rede*, arroba*, titular, idioma="pt-BR", pais="BR", limite_dia=2, saude="ok", observacao}` | 201 `Conta` |
| `GET /api/contas/{id}` · `PATCH /api/contas/{id}` · `DELETE /api/contas/{id}` | PATCH: qualquer campo | `Conta` · `Conta` · `{"removida": id}` (em uso por campanha → 409) |

```json
{"id":"cta_…","projeto_id":"prj_…","rede":"tiktok","arroba":"@achadosdacasa","titular":"Amiga",
 "idioma":"pt-BR","pais":"BR","limite_dia":2,"saude":"ok","observacao":"",
 "avisos":[],"criado_em":"…","atualizado_em":"…"}
```
Corpo com `senha`, `token`, `cookie`, `login` etc. é recusado (400: "a fábrica não guarda senha de rede social…"). `limite_dia` acima de 3 gera aviso (plano 7.3); fora de 1 a 15 é recusado.

### 3.4 Formatos

`GET /api/formatos` → `[Formato]`; `GET /api/formatos/{id}` → `Formato`.
```json
{"id":"produto_narrado","ordem":1,"nome":"Filmagem do produto + texto + música ou narração",
 "descricao":"…português simples…","receita":"produto_narrado","receita_registrada":true,
 "situacao":"pronto","bloqueio":null,
 "pede_do_dono":["fotos e vídeos reais do produto (a oferta)","o link de afiliado"],
 "custo":{"min_brl":0.01,"max_brl":0.35,"por":"vídeo","marca":"calculado","simbolo":"🧮","texto":"R$ 0,01 a 0,35 por vídeo 🧮"},
 "tem_rosto":false,"selo_ia":"so_se_houver_ia","precisa_de_fonte":true,
 "estrategia":{ …ver 3.4.1… }}
```
`marca`: `medido` 📊 · `calculado` 🧮 · `estimado` 💭. `receita` é a receita do motor que executa o formato (pode existir no cartão e ainda não estar registrada: `receita_registrada=false` e `situacao="em_construcao"`); `null` = nem planejada agora (`bloqueio` diz por quê). `precisa_de_fonte`: se `true`, cada vídeo do lote precisa de um `fonte_id` (vídeo de origem). `bloqueio` diz, em português simples, só o que falta de verdade (ex.: "falta a receita no motor e a prova de que a peça sai igual à foto (prova P2)"); não existe mais lista de "congelados".

#### 3.4.1 Estratégia de venda (`estrategia`, em todo cartão)

"Um formato tem que ter uma estratégia de vendas; e aí eu posso replicar isso" (dono). Fontes: R23 §2–3, §6–7, §10; R22 §1; R19 §4–7; R21 §2; plano 5 e 7. Ganchos e chamadas são modelos de trabalho (R23 §2.3), não dados. Tudo o que é estimativa leva 💭; o que não está confirmado diz "não confirmado".
```json
{"serve_para":"topo de funil, compra por impulso; …",
 "tipos_oferta":["produto_fisico"], "nichos":["casa e cozinha","eletrônicos","beleza"],
 "estrutura":[{"parte":"gancho","segundos":"0–3","o_que":"produto no 1º quadro + frase …"},
              {"parte":"prova","segundos":"3–15","o_que":"…"},
              {"parte":"chamada","segundos":"últimos 2–3","o_que":"… com seta para o link 📊"}],
 "ganchos":["SIM, esse [P] custou só [R$]","3 coisas que eu não sabia que esse [P] fazia","POV: …"],
 "ganchos_regra":"cada rodada testa pelo menos 1 gancho de preço, 1 de curiosidade ou erro e 1 de POV 💭 …",
 "chamadas":["Toca no carrinho laranja e garante o seu antes que acabe","O link está aqui embaixo: …"],
 "link_por_rede":{"tiktok":"marque o produto do TikTok Shop no app …","shopee":"insira o produto no vídeo … 📊", "…":"…"},
 "redes":["tiktok","shopee","instagram","facebook","youtube","kwai","mercadolivre"],
 "cadencia":{"conta_nova":"1 a 2 vídeos por dia; no máximo 3 💭","depois":"…","horario_inicial":"…","variacoes":"no máximo 3 … 48 horas …"},
 "duracao":{"min_s":10,"max_s":25,"marca":"estimado","texto":"de 10 a 25 segundos 💭"},
 "medicao":{"regua":"a mediana da própria conta nos últimos 30 posts …","24h":"…","72h_promissor":"3 vezes a mediana …",
            "7d_vencedor":"… comissão por mil visualizações … mediana …","vencedor_dispara":"…","arquivar":"… 40 a 60 vídeos … 🧮",
            "aviso_nao_original":"…","marca":"💭","fonte":"plano 7.4; R23 §7.3 e §10.1"},
 "regras":["selo de IA ligado sempre que houver … 📊","aviso de publicidade (#publi) …","nada de vídeo idêntico …",
           "sem depoimento de cliente inventado …","…"]}
```
Campos (lista fechada, para sobrepor): `serve_para, tipos_oferta, nichos, estrutura, ganchos, ganchos_regra, chamadas, link_por_rede, redes, cadencia, duracao, medicao, regras`.

### 3.5 Qualidade

`GET /api/qualidades` → a mesma lista de `opcoes.qualidades`. O padrão do projeto vai pela rota que já existe: `PUT /api/projetos/{slug}/padroes` com `{"valores": {"qualidade": "maximo"}}`. Por trabalho: `params.qualidade` em `POST /api/trabalhos` (valor fora da lista → 400).

### 3.6 Campanhas

| Método e caminho | Corpo | Resposta |
|---|---|---|
| `GET /api/projetos/{slug}/campanhas` | — | `[Campanha]` |
| `POST /api/projetos/{slug}/campanhas` | `{oferta_id*, formato*, contas=[] ou "todas", nome, qualidade, personagem_id, params={}, provedores={}, legenda, hashtags=[], estrategia=null}` | 201 `Campanha` |
| `GET /api/campanhas/{id}` · `PATCH /api/campanhas/{id}` | PATCH: qualquer campo, mais `estado` | `Campanha` |

```json
{"id":"cmp_…","projeto_id":"prj_…","nome":"Mop × produto narrado","oferta_id":"ofr_…",
 "oferta_nome":"Mop giratório","formato":"produto_narrado","formato_nome":"…",
 "formato_situacao":"pronto","contas":["cta_…"],"contas_detalhe":[{"id":"cta_…","rede":"tiktok","arroba":"@…"}],
 "qualidade":null,"qualidade_efetiva":"padrao","personagem_id":null,"params":{},"provedores":{},
 "legenda":"","hashtags":[],"estado":"ativa","lotes_total":0,"criado_em":"…",
 "estrategia":null,"estrategia_efetiva":{ …a do formato com o que a campanha trocou… }}
```
Campanha pode ser criada com formato `em_construcao` (para planejar); o lote é que recusa. `contas: "todas"` = todas as contas do projeto que não estão com saúde `parada` (cadastrar a mesma campanha em todas as redes de uma vez). `estrategia`: só os campos que a campanha quer trocar (troca campo a campo; em `cadencia`, `medicao`, `link_por_rede` e `duracao`, chave a chave); `null` volta à do formato. Campo fora da lista → 400.

### 3.7 Lotes (o "em massa")

| Método e caminho | Corpo | Resposta |
|---|---|---|
| `POST /api/campanhas/{id}/lotes` | `{quantidade=1..50, qualidade, params={}, itens=[{fonte_id, params}], teto_por_video_usd, teto_usd, confirmar=false, iniciar=true}` | 201 `Lote` (rascunho com estimativa e `estimativa.teto_sugerido_usd`; com `confirmar=true` já cria os trabalhos, e aí `teto_usd` é obrigatório) |
| `POST /api/lotes/{id}/confirmar` | `{teto_usd, iniciar=true}` | `Lote`. **Sem teto em dólar (no corpo ou já no lote) → 400** "defina o teto do lote em dólares antes de confirmar (teto_usd); a sugestão pela estimativa é US$ X". Teto ≤ 0 ou acima de `FABRICA_SPEND_CAP_USD` (quando este é > 0) → 400. Cria um trabalho por item na mesma transação; falhou um → nenhum criado, 400 com o item citado |
| `POST /api/lotes/{id}/teto` | `{teto_usd*, motivo}` | `Lote` (registra em `alteracoes_teto`; solta os vídeos parados pelo teto do lote que agora cabem e devolve-os à fila) |
| `POST /api/lotes/{id}/pausar` · `POST /api/lotes/{id}/retomar` | — | `Lote` (pausar: só confirmado; retomar: só pausado; senão 409) |
| `POST /api/lotes/{id}/variacoes` | `{job_id*, quantidade=1, iniciar=true}` | 201 `Lote` com os itens novos (ver 3.7.2) |
| `POST /api/lotes/{id}/cancelar` | — | `Lote` (só rascunho; confirmado → 409) |
| `GET /api/lotes/{id}` | — | `Lote` com itens, estado e custo de cada trabalho |
| `GET /api/campanhas/{id}/lotes` · `GET /api/projetos/{slug}/lotes` | — | `[Lote]` (sem itens) |

Com `itens`, `quantidade` = número de itens. Formato com `precisa_de_fonte` exige `fonte_id` em todo item. Formato sem receita registrada → 409 "formato em construção".

```json
{"id":"lpr_…","campanha_id":"cmp_…","projeto_id":"prj_…","formato":"produto_narrado","receita":"produto_narrado",
 "quantidade":3,"qualidade":"padrao","estado":"confirmado","teto_por_video_usd":null,
 "teto_usd":0.19,"alteracoes_teto":[{"de":0.19,"para":0.3,"por":"painel","quando":"…","motivo":""}],
 "gasto_pago_usd":0.08,
 "estimativa":{"min_brl":0.03,"max_brl":1.05,"marca":"calculado","simbolo":"🧮",
               "texto":"de R$ 0,03 a R$ 1,05 para 3 vídeos 🧮 (tabela do formato; o real aparece por vídeo)"},
 "situacao":"rodando",
 "contagem":{"rascunho":0,"na_fila":1,"rodando":1,"esperando_voce":0,"parado":0,"pausado":0,"falhou":0,"pronto":1},
 "custo_usd":0.0,"custo_brl":0.0,"custo_simulado_usd":0.0,"evidencia":"simulado",
 "itens":[{"id":"itl_…","ordem":1,"entrada":{},"job_id":"job_…","estado":"pronto",
           "estado_motor":"concluido","parada":null,"erro":"","custo_usd":0.0,"custo_brl":0.0,
           "custo_simulado_usd":0.0,"evidencia":"simulado","video":"/api/artefatos/art_…"}],
 "pasta":null,"confirmado_em":"…","criado_em":"…","avisos":[]}
```
Estado do item (derivado): `rascunho` (sem trabalho) · `na_fila` (pendente/desatualizado) · `rodando` · `esperando_voce` (portão ou teto por vídeo) · `parado` (outro teto; ver `parada.tipo` e `parada.motivo`) · `pausado` (lote pausado) · `falhou` · `pronto` (concluído). `situacao` do lote: `rascunho` · `cancelado` · `pausado` · `rodando` (algo na fila ou rodando) · `esperando_voce` · `concluido` (todos prontos) · `com_falha` (nada rodando e algum falhou ou parou).

#### 3.7.1 Tetos e pausa (todos aplicados pelo motor, em `gastos.autorizar`, antes de qualquer chamada paga)

| `parada.tipo` | De onde vem | O que acontece | O que destrava |
|---|---|---|---|
| `video` | `teto_por_video_usd` do lote (vira o teto por vídeo de cada trabalho) | item `esperando_voce` | `POST /api/trabalhos/{id}/teto` |
| `lote` | `teto_usd` do lote; soma do gasto pago (cobrado ou reservado) de todos os vídeos do lote | o vídeo para **sem abrir tentativa**; motivo: "o lote parou porque chegou ao teto de US$ X (…). Aumente o teto do lote ou desista dos vídeos que faltam." | `POST /api/lotes/{id}/teto` (solta e devolve à fila) |
| `dia_projeto` | `teto_por_dia_usd` dos padrões do projeto (SPEC-016; agora aplicado), gasto pago do projeto desde 00:00 em Brasília, pelo início da tentativa | para com `libera_em` = meia-noite seguinte | sozinho no dia seguinte (o vídeo volta a rodar quando for chamado de novo), ou aumentar o teto nos padrões |
| `pausa` | `POST /api/lotes/{id}/pausar` | os vídeos na fila param na hora; o que está rodando termina a etapa atual e para antes da próxima etapa paga | `POST /api/lotes/{id}/retomar` |

Etapa grátis (local) não passa pelo teto: só o que cobra. Execução: fila única do painel (`api.runner`), um vídeo por vez. Cada vídeo nasce pelo mesmo caminho de `POST /api/trabalhos` (padrões, portões, teto da instalação). O teto do lote nunca passa do teto da instalação.

#### 3.7.2 Variações (plano 5.4)

`POST /api/lotes/{id}/variacoes {job_id, quantidade}`: a partir de um vídeo **pronto** do lote, cria itens novos no mesmo lote (mesmo teto), cada um um trabalho da mesma receita com `params.variacao` = número da variação (2, 3…) e `params.variacao_de` = o vídeo-base; `entrada` do item traz `variacao_de`. Hoje só as receitas de loja (`produto_narrado`, `achadinhos`, de `fabrica/receitas_loja.py`) fazem variação (campo `variacao` do formulário, 3 variações de copy). Regras: no máximo **3 versões do mesmo vídeo-base** (contando o base) → 400 com quantas ainda cabem; variação de variação → 400; base não pronto → 409; receita sem o campo `variacao` → 409 "a receita '…' ainda não faz variação"; base que já saiu com `variacoes` > 1 → 409.

### 3.8 Pasta pronta (fase 1 da publicação)

`POST /api/lotes/{id}/pasta` `{incluir_simulados=false}` → grava em `dados/publicar/<projeto>/<lote>/`:
- `NNN_<job>.mp4` — o vídeo entregue de cada item **pronto**;
- `NNN_<rede>.txt` — um por rede das contas da campanha: legenda, chamada final, link da oferta para aquela rede (ou `padrao`), hashtags, aviso de publicidade (`#publi`), aviso "Conteúdo feito com IA." quando o vídeo tem etapa gerada por IA, música sugerida e o lembrete de ligar a opção de IA no app;
- `agenda.csv` — `arquivo, rede, conta, limite_dia, legenda_arquivo`; `LEIA-ME.txt`.

Resposta: `{"pasta": "…/dados/publicar/…", "videos": [{"ordem":1,"job_id":"…","arquivo":"001_job_….mp4","redes":["tiktok"],"aviso_ia":true}], "pulados": [{"ordem":2,"job_id":"…","motivo":"ainda não está pronto"}]}`.
Pulados: item não pronto; vídeo **simulado** (a não ser com `incluir_simulados=true`, e aí o nome do arquivo começa com `SIMULADO_` e o texto diz "NÃO POSTAR"). Nada sai da máquina. "Aprovado" = trabalho concluído (todos os portões passados); a tabela de aprovações da SPEC-011 ainda não existe.

## 4. O que ainda não existe (fica de fora desta entrega)

- Escalonador da SPEC-009 (vagas por provedor, nova tentativa automática, prioridade, teto do dia da instalação). O lote usa a fila única do painel. Vídeo parado pelo teto do dia não volta sozinho para a fila à meia-noite: ele roda quando for chamado de novo (continuar, retomar ou novo envio à fila).
- Estimativa do lote pelo catálogo (por etapa); hoje a estimativa vem da faixa do cartão do formato.
- Distribuir as variações entre contas (cada conta recebe no máximo 3 do mesmo vídeo-base, 48 h entre elas): a regra está na estratégia e no limite por vídeo-base, mas a pasta pronta ainda não reparte por conta.
- Agenda com horários por conta, aprovações da SPEC-011, publicador por API (frente `fabrica/integracoes/`), métricas, "faça mais disto", kit de conta.
- Reaplicar padrões num lote confirmado; editar itens depois de confirmar.
