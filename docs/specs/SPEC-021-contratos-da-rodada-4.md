# SPEC-021: contratos do motor para o painel (rodada 4, 12/12/2026)

Erros sempre em `{"detail": "mensagem em português"}`. Confira cada rota no código antes de usar (arquivo indicado).

## Redes (`fabrica/api_integracoes.py`)

**`POST /api/publicacoes/{id}/enviar`** (sem corpo) → a publicação. 409 em quatro casos: segundo clique; envio em andamento; já enviada; "incerta" (a conexão caiu; detalhe diz "confira na rede"). Estados novos de publicação: `enviando`, `incerta`.

**`POST /api/publicacoes/{id}/resolver`** (só para publicação "incerta"). Corpos:
- `{"acao":"saiu","endereco":"https://..."}` → "publicada"
- `{"acao":"nao_saiu"}` → "falhou"
- `{"acao":"reenviar","confirmo_que_nao_saiu":true}` → envia de novo
Sem a confirmação: 400. Publicação que não está "incerta": 409.

**`GET /api/projetos/{slug}/publicaveis?conta_id=&limite=100`**
```json
{"projeto":"casa",
 "contas":[{"conta_id":"cta_1","rede":"tiktok","arroba":"@a","saude":"ok","postagens_hoje":0,"limite_dia":2}],
 "videos":[{"job_id":"job_1","receita":"produto_narrado","criado_em":"...","evidencia":"generativo",
   "selo_ia":true,"selo_ia_motivo":"ligado: o vídeo tem etapa feita por IA (voz gerada)",
   "pode_publicar":false,"motivo":"a conta @a já tem 2 postagem(ns) hoje (limite 2 por dia): agende para outro dia",
   "contas":[{"conta_id":"cta_1","rede":"tiktok","arroba":"@a","pode_publicar":false,"pode_agendar":true,
              "motivo":"...","como":"pasta pronta (você posta no aplicativo)","postagens_hoje":2,"limite_dia":2}]}]}
```
Motivos possíveis: simulado, feito com material de terceiros, conta parada, limite do dia, já pedido nessa conta, sem conta ligada.

**`POST /api/publicacoes/pedir`**: `selo_ia` agora é opcional (vazio = a fábrica decide pelo vídeo; `false` em vídeo com IA dá 400).
**`POST /api/publicacoes`** (colar link): aceita `selo_ia` opcional, mesma regra.
**Campos novos em toda publicação:** `selo_ia_motivo`, `id_pedido`, `enviando_desde`.

**Números (`/api/contas/{id}/numeros`, `/api/projetos/{slug}/numeros`)**: por vídeo, `comissao_brl` agora é só a comissão **confirmada**; campos novos `comissao_estimada_brl`, `vendas_canceladas`; selo de 7 dias novo `promissor_com_venda` ("vencedor" só com 3+ vídeos com venda); lista de vendas com `tipo_comissao`.

**Sincronizar** (`POST /api/contas/{id}/sincronizar`, `/api/projetos/{slug}/sincronizar`, `/api/integracoes/sincronizar`): 409 "já estou sincronizando" se já houver uma rodando.

## Inteligência (`fabrica/api_inteligencia.py`)

**`DELETE /api/inteligencia/perfis/{id}`** → `{"id","endereco","removido":true}`; 404 se não existe ou já removido. `GET /api/inteligencia/perfis` traz também `origem`, `confirmado_em`, `ultimo_erro` e não lista os removidos.

**`GET /api/inteligencia/resumo`** (para a tela Início)
```json
{"ultima_varredura":{"id":"var_..","terminada_em":"..","situacao":"pronta"},"ultimo_dia_com_dados":"2026-12-11",
 "fontes":{"funcionando":3,"barradas":4,"esperando_chave":5,"com_erro":1,"nao_varridas":0,"pagas":3,"instaveis":1,
           "detalhe":[{"id":"google-trends","nome":"...","situacao":"funcionando"}]},
 "nichos":[{"nicho":"casa e cozinha","motivo":"...","formato":"...","paises":["BR"],"pontos":80.1,
            "acao":{"tipo":"criar_projeto","nicho":"casa e cozinha","formato":"...","paises":["BR"]}}],
 "produtos":[{"id":"..","titulo":"..","tipo":"..","nicho":"..","fonte":"..","miniatura":"..","motivo":"..","pontos":0,
              "acao":{"tipo":"criar_oferta","nome":"...","preco":59.9,"moeda":"R$","link":"...","fonte":"...",
                      "nicho":"...","descoberta_id":"dsc_..","preco_rotulo":"publicado pela fonte",
                      "vendas_30_dias":1200,"vendas_rotulo":"estimado pela fonte"}}],
 "videos":[{"id":"..","titulo":"..","autor":"..","nicho":"..","fonte":"..","miniatura":"..","visualizacoes":0,"duracao":0,"motivo":"..","pontos":0,
            "acao":{"tipo":"modelar_video","url":"...","duracao_s":20.0,"titulo":"...","descoberta_id":"dsc_..",
                    "plataforma":"tiktok","rota":"/api/inteligencia/descobertas/dsc_../modelar"}}],
 "sairam_do_ranking":1}
```
Até 3 nichos, 5 produtos, 5 vídeos.

**Ranking e sugestões:** `GET /api/inteligencia/ranking`: cada item ganhou `acao`; campo novo `sairam_do_ranking`. Busca em alta usa `criar_oferta` com a observação "é uma busca em alta, não um produto: escolha o produto exato antes de criar a oferta". `POST/GET /api/inteligencia/sugestoes`: cada sugestão traz `acao` (ou `null`). Texto de ganho agora é "+X visualizações por dia, desde DD/MM".

## Placa alugada (`fabrica/api_placa.py`)

**`GET /api/placa/estado`** → `{tem_chave, saldo_usd, maquinas:[{id, nome, estado, da_fabrica}], sobras_da_fabrica:[...], volumes:[...], erros:[...], aviso, zero}`. Sem chave: `{tem_chave:false, o_que_fazer}`. Quando `sobras_da_fabrica` não está vazia, `aviso` diz "há máquina ligada cobrando": mostrar em destaque (vermelho) com botão "Apagar agora".

**`POST /api/placa/limpar`** (sem corpo) → `{apagadas:[{id, nome}], falhas:[{id, nome, erro}], restam:[...], erro?, o_que_fazer?}`. Sem chave: 400.

Segundo vídeo que tenta usar a placa enquanto outro usa é recusado na hora, sem cobrança, com a mensagem "já há um vídeo usando a placa alugada neste computador… rode-o de novo quando o outro terminar".

## Fala nova e apresentador (`fabrica/receitas_fala.py`, receita `modelar`)

- **Receita `apresentador_ia`** pelo `POST /api/trabalhos` de sempre. Parâmetros: `gravacao_artifact` (áudio gravado: 1ª opção, "gravação sua (mais natural)"), `fonte_fala` (`gravacao` ou `voz_criada` = "voz criada do texto (mais sintética)"), `texto`, `oferta_id`/`produto`/`beneficios`, `imagem_artifact`, `descricao_personagem`, `roupa`, `cenario`, `qualidade`, `teto_placa_usd`, `aprovar_imagens`, `aprovar_copy`, `converter_voz`, `voz`.
- Sem gravação: o trabalho escreve a copy da oferta e para no portão de texto, para o dono ler em voz alta e gravar; o painel precisa de um campo para ENVIAR ÁUDIO (tipo de artefato `"audio"`, que o painel ainda não desenha) e, de preferência, gravar pelo microfone do navegador.
- O provedor de `video.talking_head` é obrigatório no pedido (não tem padrão): `runpod-placa-infinitetalk-i2v` (real, candidato) ou `simulado-placa-fala`.
- **`modelar`** aceita `audio_novo_artifact` (gravação) ou `fala_nova` (texto, voz criada); entrega o vídeo `placa/animar` → `video_fala`. Fala nova junto com camadas é recusado com mensagem clara. Aviso fixo: "refaz também mãos e cabeça".
- Todo resultado traz a medida de boca ou o aviso "não medida, olhe antes de postar".
- Honestidade no formulário: os dois provedores do InfiniteTalk são `candidato`; "o dono reprovou em 11/12 com voz criada do texto; a testar com áudio humano".

## Voz do personagem e narração por gravação (`fabrica/api_placa.py`)

Caminho aprovado pelo dono: **gravação de gente → a fábrica troca só o timbre pela voz do personagem** (ritmo e emoção ficam os da gravação). Voz criada do texto é rascunho ("soa sintética").

- `GET /api/personagens/{id}/voz` → `tem_amostra`, `amostra`, `origem`, `qualidade`, `aviso` (ex.: "abafada, como áudio de telefone…"), `finalistas[]` (com `atual`), `criacao` (estado `rodando` | `pronta` | `falhou`), `como_funciona`.
- `POST /api/personagens/{id}/voz` (enviar amostra; existente) → agora devolve também `aviso` e `qualidade`.
- `POST /api/personagens/{id}/voz/criar` corpo JSON `{descricao, tomadas?, teto_placa_usd?, so_estimar?, provedor?}` → `{estimativa, criado, trabalho?}`. A voz desenhada serve de TIMBRE-ALVO; a naturalidade vem da gravação (campos `como_funciona`, `para_que_serve`).
- `POST /api/personagens/{id}/voz/escolher` corpo `{amostra}` → estado da voz (troca a amostra pela finalista escolhida).
- `POST /api/personagens/{id}/voz/converter` multipart: `audio` (gravação), `so_estimar?`, `teto_placa_usd?`, `provedor?`, `idioma?` → `{estimativa, gravacao, avisos[], como_funciona, criado, trabalho?}`.
- `POST /api/placa/estimar` aceita `personagem_id` e devolve `aviso_voz`.
- Receitas novas: `voz-da-gravacao` (gravação → transcrever → converter; modo encadeado "voz do texto → troca de voz" é candidato, "ainda não testado no ouvido"), `voz-personagem` (desenhar a voz).
- Capacidade nova `audio.voice_convert` (provedor real `runpod-placa-seedvc-fala`, simulado `simulado-placa-seedvc-fala`).
- Custo típico: ≈ US$ 0,07 para converter ~10 s (quase tudo é ligar a placa; cada minuto a mais ≈ US$ 0,026): mostrar a estimativa e pedir o teto ANTES de gerar, sempre.

## Loja, lotes e finalistas (`fabrica/api.py`, `api_loja.py`, `api_maquina.py`, `api_midia.py`)

**Escolher a finalista:** `POST /api/trabalhos/{id}/finalista` corpo `{"tarefa": "t000/quadro", "finalista": 2}` → o trabalho completo + `"troca": {"etapa", "finalista", "refazer": [chaves], "mudou": bool}`. 409 se a etapa não tem finalistas ou o trabalho está rodando; 400 se o número não existe; 404 se o trabalho não existe. A troca não gera nem cobra de novo; só as etapas que usam aquela imagem rodam de novo.

**Finalistas no `GET /api/trabalhos/{id}`:** cada tarefa traz `finalistas`: `[{numero, artefato_id, url, candidata, nota_do_juiz, aprovada_pelo_juiz, motivo_do_juiz, medidas, situacao, em_uso}]` (vazia quando a etapa não tem). Só as etapas do laço de qualidade de imagem (imagem-base, ficha) têm finalistas. O resumo do trabalho ganhou `entregues` (todas as saídas `final/loja*`, uma por variação).

**Estilos:** `GET /api/loja/estilos` → `{padrao, estilos: [{id, nome, descricao, fonte, fonte_legenda, animacao, jeito_de_entrar, maiusculas, padrao, amostra_url, cores: {texto, fundo, caixa (bool), destaque, item, texto_item, chamada, contorno_legenda} (#RRGGBB), emoji (bool), emojis}]}`. `GET /api/loja/estilos/{id}/amostra.png` → PNG 540×960 renderizado pelo próprio motor.

**Prévia da copy com várias ofertas:** `POST /api/loja/copy` aceita `"ofertas_ids": ["ofr_…", …]`, só no formato `achadinhos` (400 nos outros).

**Copy editada na prévia chega ao vídeo:** ao criar o trabalho, mande `params.copy_editada = {"variacoes": [...]}` no mesmo formato de `GET /api/loja/trabalhos/{id}/copy`. Recusado com 400 se houver frase proibida, preço diferente do da oferta ("o preço da sua copy (R$ X) é diferente do da oferta (R$ Y)") ou menos variações do que o vídeo usa.

**Item do lote** (`GET /api/lotes/{id}`): campos novos por item: `miniatura` (url; antes de haver resultado mostra o material do produto, rotulado "origem"), `videos: [{tarefa, url}]`, `selo_ia` (bool ou null). A pasta pronta traz `tarefa` em cada vídeo e a `agenda.csv` tem a coluna `selo_ia`. Vídeo feito com material de terceiros vai para `pulados` com o motivo. Lote de N itens agora sai com vídeos diferentes (semente e variação da copy por item). Teto por vídeo ≤ 0 é recusado.

**Saúde:** `GET /api/saude` ganhou `receitas_com_erro: {módulo: erro}`: se não estiver vazio, mostrar aviso no painel.

**Mensagens sem jargão:** falta de provedor padrão agora vem como "Falta escolher quem faz a voz. Abra 'Quem fala' no formulário e escolha uma opção (…)". Mostrar o `detail` como veio.

**Cartão `apresentador_ia`** agora aparece como pronto (com a ressalva "ainda não provado em placa de verdade dentro do motor").

**Lote parado pelo teto do dia** volta sozinho quando o dia vira (com o servidor no ar); pausa pedida pelo dono nunca volta sozinha.
