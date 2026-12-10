# SPEC-019 · Transformar o meu próprio vídeo

**Estado:** proposta, 1ª versão, **REPROVADA em 2026-12-10** (juiz 79, time vermelho 72; laudos em `docs/specs/pareceres/2026-12-10-spec-019-*.md`) e **fora da frente da fila**: o dono esclareceu que o uso principal é modelar vídeos de especialistas (`docs/VISAO-DO-DONO.md`) e que produção é código aberto em placa alugada. Antes de construir: reescrever o passo de vídeo (sai o endpoint pago, entra a sessão de placa da SPEC-003) e tratar os 11 bloqueadores dos laudos · **Aberta em:** 2026-12-10 · **Nível:** **CRÍTICO** pelo `docs/PROTOCOLO.md` §2: cria duas chamadas pagas novas (imagem e vídeo no RunPod) e mexe no registro de custo do motor. Exige testes + juiz + time vermelho e **aviso ao dono no chat antes de ligar**.

Orçamento da construção: **US$ 0** (tudo com dublês e provedores simulados). Orçamento da prova de aceite: **até US$ 2,00** do saldo do RunPod (hoje US$ 9,59 📊, `docs/pesquisa/R13`, §3: saldo depois da rodada US$ 9,5856).

Base: `docs/pesquisa/R13-rodada-de-reguas-no-video-do-dono.md` (o que foi medido hoje) e `docs/pesquisa/R12-endpoints-publicos-do-runpod.md` (como chamar e quanto custa). Pedido original: `docs/PASSAGEM-DE-CHAT.md`, §5. A regra de gravação vem do relatório `docs/pesquisa/R11-regua-dos-exemplos.md` (régua medida nos vídeos de exemplo do dono, 2026-12-10) 📊: nos exemplos em que a pessoa vira outro personagem e fala, o rosto ocupa **16% a 40% da altura do quadro** (152 a 418 px de largura em 720p) com nitidez 222 a 303; no vídeo de teste do dono ocupa 9,9% com nitidez 86. **Regra de gravação desta SPEC:** rosto com pelo menos **15% da altura do quadro e 150 px de largura**, de frente para a luz; abaixo disso a conferência da entrada (C4) grava o aviso em português e o trabalho segue.

## 1. Resultado

O dono entrega um vídeo que ele mesmo gravou falando, três ou mais fotos nítidas do rosto e uma frase do que muda (cenário, roupa, objetos, cabelo), mais referências se quiser. A fábrica devolve o mesmo vídeo "transformado": a mesma voz (a gravação dele, sem retoque), os mesmos gestos e a mesma fala, com o rosto dele e a boca se mexendo, em dois planos (aberto e fechado) cortados um para o outro nas pausas da fala, em 1080×1920 (vertical). Antes de gastar com vídeo, ele aprova a imagem-base (a "foto" da cena nova, que custa centavos). Antes de dar o vídeo por pronto, ele vê os números de identidade ("é ele?") e de boca ("a boca acompanha a fala?"), sempre, mesmo quando são ruins.

**O que esta SPEC não promete:** boca "certificada". Hoje nenhum vídeo passa no critério rigoroso de boca (melhor 0,63 contra mínimo 0,70 📊, R13 §4), porque a boca no vídeo original é um borrão. A fábrica mede, mostra e nunca esconde. O conserto definitivo é a SPEC-020 (passe de boca guiado pelo áudio).

## 2. O que já medimos

Tudo em `dados/insumos/prova14/` e `prova13/` (fora do git). 📊 = medido; comando ao lado.

| Fato | Número | Como foi medido |
|---|---|---|
| Vídeo de entrada é **horizontal** | 1920×1080, 30 qps, 69,5 s 📊 | `ffprobe "VIDEOS EXEMPLOS/VIDEO TESTE/VIDEO GRAVADO.mp4"`; a bancada recortou em 9:16 (`clip5_1080.mp4` = 1080×1920 📊) |
| Rosto no vídeo de entrada | ~120 px de largura, contra a luz 📊 | R13 §1 |
| Vídeo de entrada contra as fotos nítidas | 0,28 a 0,34 (mínimo "mesma pessoa" 0,36) 📊 | `python bancada/medir_identidade.py --ref avatar_*.jpg --alvo clip5_1080.mp4` |
| Imagem-base C (troca direta do rosto pelas fotos) | 0,32 a 0,42 contra as fotos 📊 | mesmo comando, alvo `quadro_c.png` |
| Kling v2.6 Motion Control, plano aberto | identidade 0,30–0,40; voz devolvida 0,97 de correlação; boca ritmo 0,55 📊 | `medir_identidade.py --ampliar 2`; `medir_boca.py` |
| Kling v2.6 Motion Control, plano fechado | boca ritmo 0,63, atraso 0,27 s, rosto 141 px 📊 | `dados/insumos/prova14/boca_v4_kling_medio/resultado.json` |
| Custo cobrado (campo `output.cost`) | Nano Banana Pro Edit US$ 0,14; Kling 5 s US$ 0,35 (a tabela dizia 0,42); Seedance 2.5 US$ 2,42 (a tabela dizia 1,80) 📊 | `dados/insumos/prova14/chamadas.jsonl` |
| Soma registrada = queda do saldo | US$ 3,7668 = 13,3524 − 9,5856 📊 | R13 §3 |
| Tempo de execução no RunPod | imagem 50–153 s; Kling 145–151 s por trecho de 5 s 📊 | `tempo_ms` em `chamadas.jsonl` |
| Envio dos arquivos de entrada | o envio gratuito do WaveSpeed funcionou (endereço vale 7 dias) 📊 | R12 §3; `bancada/endpoint_runpod.py:_enviar` |
| O motor já tem | portão de aprovação, conferente com refação automática, trava de gasto, reserva de custo, recorte do rosto (YuNet), medidor SFace contra **uma** imagem, ajuste do clipe ao som original, montagem e lado a lado | `engine.py:_apply_verdict`, `gastos.py:autorizar`, `opencv_local.py:run`, `ffmpeg.py:conform` |

Custo por minuto do caminho escolhido 🧮: Kling US$ 0,35 / 5 s = US$ 0,07/s → US$ 4,20 por minuto de vídeo, mais US$ 0,28 a 0,42 de imagem-base por vídeo ≈ **R$ 24/min**, 12× a meta de R$ 2 (R13 §5, aceito pela regra "qualidade primeiro").

## 3. Metas medíveis

| # | Meta | Número | Como se mede |
|---|---|---|---|
| C1 | Plano da receita `transformar`: etapas, dependências e portões certos; nenhum modelo escrito no plano | estrutura exata | `tests/test_transformar.py::test_plano_*` |
| C2 | Recusa antes de gastar: fonte que não é `proprio`; menos de 3 fotos de rosto; foto sem declaração; trecho acima de 9 s; `aprovar_quadro=false` | 5 recusas em português | `tests/test_transformar.py::test_recusa_*` |
| C3 | Fotos que não são da mesma pessoa param o trabalho antes da primeira etapa paga | semelhança entre fotos < 0,36 → falha com o nome da foto | `tests/test_medidores_fala.py::test_kit_com_foto_de_outra_pessoa` |
| C4 | Conferência da entrada grava largura do rosto, fração de quadros com rosto e semelhança vídeo × fotos, e o aviso com a regra de gravação quando o rosto é pequeno ou fraco; nunca bloqueia | relatório presente em 100% dos trabalhos | `tests/test_medidores_fala.py::test_relatorio_da_entrada` |
| C5 | Imagem-base: conferência de identidade contra **todas** as fotos (média), mínimo 0,36; reprovou → refaz o passo 2 **uma** vez; reprovou de novo → para no portão com o aviso | 2 tentativas no máximo | `tests/test_transformar.py::test_imagem_base_refaz_uma_vez` |
| C6 | Portão do dono na imagem-base, sempre; nenhuma etapa de vídeo roda antes da aprovação | 0 chamadas de vídeo sem aprovação | `tests/test_transformar.py::test_video_espera_a_imagem_base` |
| C7 | Provedor RunPod: saldo conferido antes; pedido criado **uma vez**; id gravado na tentativa **antes** da primeira consulta; retomada pelo id sem criar pedido novo | 1 POST por tentativa; 0 POST na retomada | `tests/test_runpod_endpoint.py` |
| C8 | Custo registrado = `output.cost` devolvido, com base "cobrado pelo provedor"; sem `output.cost`, fica a reserva | igualdade exata | `tests/test_runpod_endpoint.py::test_custo_cobrado` + `tests/test_engine_retomada.py` |
| C9 | Trava `FABRICA_SPEND_CAP_USD`, teto por vídeo e saldo baixo barram antes de enviar qualquer arquivo | 0 envios, 0 POST | `tests/test_runpod_endpoint.py::test_trava_*` |
| C10 | Segredo (chave, endereço de envio) nunca aparece em erro, registro ou tela | 0 ocorrências | `tests/test_runpod_endpoint.py::test_sem_segredo` |
| C11 | Plano fechado e aberto: caixa 9:16 calculada pelo rosto, igual em vídeo e imagem-base; vídeo horizontal vira aberto 9:16 centrado na pessoa | caixa dentro do quadro, proporção 9:16 ± 1 px | `tests/test_planos.py` |
| C12 | Divisão nas pausas: trechos de 4 a 9 s cortados em silêncio; sem pausa útil, partes iguais com aviso | 100% dos trechos ≤ 9 s | `tests/test_divisao_fala.py` |
| C13 | Medidores no portão final: identidade do vídeo contra as fotos (com ampliação quando o rosto < 112 px) e boca por trecho; sem MediaPipe → "não medido", nunca "aprovado"; nunca refaz vídeo pago sozinho | veredito com `medido` e números | `tests/test_medidores_fala.py::test_boca_*` |
| C14 | Voz do vídeo final = gravação original (nunca a voz devolvida pelo modelo) | correlação ≥ 0,99 | `tests/test_transformar.py::test_voz_original` (montagem sintética) e na prova paga |
| C15 | Entrega em 1080×1920 e lado a lado com rótulo "GERADO POR IA" (simulado aparece "SIMULADO") | ffprobe; rótulo no quadro | `tests/test_transformar.py::test_entrega_1080_e_rotulo` |
| C16 | Estimativa antes de criar mostra cada etapa paga (imagem, refação possível, Kling por trecho) e o total "até US$ X" | estimativa ≥ custo real | `tests/test_transformar_api.py::test_estimativa` |
| C17 | Painel e API chamam o mesmo caminho: trabalho criado por `POST /api/trabalhos` com simulados chega ao portão da imagem-base e, aprovado, ao portão final | fluxo inteiro sem rede | `tests/test_transformar_api.py::test_fluxo_simulado` + `web/e2e` |
| C18 | Prova paga (§4, Parte 6): um trabalho real no `VIDEO GRAVADO.mp4`, 15 s, 3 trechos | gasto ≤ US$ 2,00; saldo antes − depois = soma registrada (± US$ 0,01) | `fabrica custos` + consulta de saldo |
| C19 | Prova paga: identidade média no plano fechado ≥ 0,36; números de boca mostrados no portão | 📊 no relatório do trabalho | relatório do `final/conferir` |
| C20 | Prova paga: régua AAA (seção 9) aplicada pelo juiz com as referências abertas | nota registrada, dimensão sem prova = "não avaliada" | laudo do juiz |

## 4. Ficha de execução

**Nível:** CRÍTICO. **Constrói:** agentes construtores (Opus). **Julga:** um juiz novo e um time vermelho novo, às cegas, só leitura. **Aviso ao dono:** no chat, antes da prova paga, com teto de US$ 2,00 e o que acontece se der errado (o trabalho para; o pior caso é perder o que já foi cobrado).

### Caminho real do dado (arquivo:função em cada elo)

1. **Fotos do rosto** → `POST /api/projetos/{slug}/referencias` com `tipo=rosto` e a declaração "é o meu rosto, ou tenho autorização escrita da pessoa" (`api.py`, rota de referências → `referencias.py:adicionar`, tipo novo `rosto`; procedência por `procedencia.py:registrar_envio`).
2. **Vídeo** → `services.py:import_source(..., rights="proprio", dividir_na_fala=True)` → `media/divisao_fala.py:pontos_de_corte` (pausas por `ffmpeg silencedetect`, local) → tomadas de 4 a 9 s gravadas como `Shot`.
3. **Criar** → `api.py:criar_trabalho` (ou `cli.py:transformar`) → `api.py` resolve `referencias` em `referencias_por_papel` (inclui `rosto`) → `engine.py:create_job` → `receita_transformar.py:_plan_transformar`.
4. **Plano** (uma vez por trabalho, depois por trecho `tNNN`):
   - `kit/conferir` — `video.face_report`, `opencv-local`: semelhança entre as fotos; falha em português se alguma não for a mesma pessoa (C3).
   - `entrada/conferir` — `video.face_report`: rosto do vídeo (largura, fração, semelhança × fotos) e o aviso (C4).
   - `base/quadro0` — `media.frame` no segundo `quadro_base_s` (padrão: início do primeiro trecho) do vídeo já recortado em 9:16 (`base/aberto` — `media.reframe`, `ffmpeg-local`, `media/planos.py:caixa_aberta`).
   - `base/cena` — `image.keyframe` (passo 1: cena completa na pose do quadro, pela instrução e pelas referências; modo `movimento`; `_imagem_por_referencia.py:Quadro`).
   - `base/rosto` — `image.face_swap` (passo 2: "troque o rosto pelo das fotos", pedido curto e fixo no provedor), entradas: `base/cena` + até 4 fotos.
   - `base/conferir-rosto` — `image.face_similarity` com `mestre` = **lista** de fotos (média), `confere="base/rosto"`, `max_tentativas=2`, **portão humano sempre** (C5, C6).
   - `base/fechada` — `media.reframe` da imagem-base pela caixa fechada (`media/planos.py:caixa_fechada`, pelo rosto da própria imagem).
   - Por trecho: `tNNN/recortar` (`media.cut`) → `tNNN/plano` (`media.reframe`: aberto ou fechado, alternando, a partir do primeiro aberto) → `tNNN/video` (`video.motion_control`: imagem-base do plano + vídeo do plano) → `tNNN/ajustar` (`media.conform`: duração, qps e **som original** do recorte, `ffmpeg.py:conform`).
   - `final/montar` (`compose.concat`, 1080×1920; as emendas caem nas pausas) → `final/original` (`compose.concat` dos recortes) → `final/conferir` (`video.face_report` com originais por trecho, gerados por trecho e fotos; `confere="final/montar"`, `max_tentativas=1`, portão humano) → `final/comparar` (`compose.compare`, rótulo pela evidência).
5. **Execução** → `engine.py:run_job` → `_prepare` (catálogo, procedência, `gastos.autorizar`, reserva) → `runpod_endpoint.py:run` → `envio_publico.py:enviar` → `POST https://api.runpod.ai/v2/<endpoint>/run` → `ctx.registrar_pedido({"pedido_runpod": id, ...})` grava no banco **antes** de esperar → `GET /status/<id>` → baixa `output.result` → `RunResult(cost_usd=output.cost, cost_basis={"custo_medido": True, "tipo": TIPO_CUSTO_COBRADO, ...})` → `engine.py:_store_result`.
6. **Portão final** → o painel mostra o veredito do `final/conferir` (nota de identidade, números de boca por trecho, avisos) → `engine.py:approve_task`.

### Partes do trabalho (arquivos de cada uma)

| Parte | O quê | Arquivos | Anda em paralelo? |
|---|---|---|---|
| P1 Motor | `RunContext.registrar_pedido` e `RunContext.pedido_anterior`; gravação imediata do id na tentativa (sessão curta própria); retomada: tentativa nova da mesma etapa recebe o pedido da anterior que falhou com `pedido_runpod` e sem resultado, reserva **zero** e, se concluir, zera a reserva da anterior com a nota "transferida para att_x"; rótulo `TIPO_CUSTO_COBRADO = "cobrado pelo provedor (output.cost)"`; capacidades novas em `Cap` | `fabrica/engine.py`, `fabrica/providers/base.py`, `tests/test_engine_retomada.py` | primeiro; a interface está escrita aqui, então P2 começa junto contra ela |
| P2 Provedor RunPod + catálogo | `runpod_endpoint.py` (classes por modelo, ver Decisão 8); `envio_publico.py` (o envio do WaveSpeed sai de `wavespeed.py:_enviar_arquivo` para cá e os dois usam); registro em `providers/__init__.py`; todas as entradas novas do catálogo | `fabrica/providers/runpod_endpoint.py`, `fabrica/providers/envio_publico.py`, `fabrica/providers/wavespeed.py` (só a troca do import), `fabrica/providers/__init__.py`, `catalogo/modelos.yaml`, `tests/test_runpod_endpoint.py` | com P3 e P4 |
| P3 Medidores | `media/boca.py` (vem de `bancada/medir_boca.py`, roda sozinho em processo isolado); `media/identidade_video.py` (vem de `bancada/medir_identidade.py`: quadros, ampliação, várias fotos); `opencv_local.py` atende `video.face_report` e aceita lista em `mestre` | `fabrica/media/boca.py`, `fabrica/media/identidade_video.py`, `fabrica/providers/opencv_local.py`, `tests/test_medidores_fala.py` | com P2 e P4 |
| P4 Planos e divisão | caixas 9:16 aberta e fechada pelo rosto; `media.reframe` no `ffmpeg-local` (vídeo e imagem); divisão nas pausas na importação e no `redividir` | `fabrica/media/planos.py`, `fabrica/media/divisao_fala.py`, `fabrica/providers/ffmpeg_local.py`, `fabrica/services.py`, `tests/test_planos.py`, `tests/test_divisao_fala.py` | com P2 e P3 |
| P5 Receita, API, CLI, painel | receita nova; tipo `rosto` com declaração; recusas; `fabrica transformar` e `fabrica importar --dividir-na-fala`; simulados das capacidades novas; três ajustes pequenos no painel (tipo `rosto` na lista e no rótulo; seletor de tomadas também na `transformar`) | `fabrica/receita_transformar.py` (novo), `fabrica/recipes.py` (só o import no fim), `fabrica/referencias.py`, `fabrica/api.py`, `fabrica/cli.py`, `fabrica/providers/simulado.py`, `web/src/api.ts`, `web/src/telas/Referencias.tsx`, `web/src/telas/NovoTrabalho.tsx`, `tests/test_transformar.py`, `tests/test_transformar_api.py` | depois de P1 a P4 |
| P6 Prova paga | aviso no chat, um trabalho real, laudo, números neste arquivo | nenhum arquivo de código; `dados/insumos/prova15/` | por último, depois do juiz ≥ 90 |

**Referência que o juiz abre (§6):** `dados/insumos/prova14/dono_praia_v2_duas_cameras_IA_kling.mp4` (o melhor de hoje), `dados/insumos/prova13/dono_praia_720_com_som.mp4` (o reprovado, nota 4/10 do dono), `dados/insumos/prova14/boca_v4_kling_medio/resultado.json` e a tabela do R13 §3.

**Portões:** seção 6. **Faixa de tempo 💭:** construção de 2 a 3 dias de agentes; prova paga ~25 min de relógio (🧮: 2 a 3 imagens de 50–153 s + 3 trechos de ~150 s, todos 📊 R13, mais envios e medições locais lentas nesta máquina).

**Custo máximo:** construção US$ 0. Prova: **US$ 2,00** (🧮 pior caso pela tabela: 3 imagens × 0,14 = 0,42 + 3 trechos × 0,42 = 1,26 → **US$ 1,68**; esperado pelo cobrado hoje: 2 × 0,14 + 3 × 0,35 = **US$ 1,33**).

## 5. Decisões

| # | Decisão | Alternativa descartada | Nota |
|---|---|---|---|
| D1 | **Receita nova `transformar`**, em arquivo próprio (`fabrica/receita_transformar.py`), reaproveitando `ref`, `select_shots` e `_referencias_por_papel` de `recipes.py`. Entradas, capacidades, portões obrigatórios e regra de fonte são diferentes da `modelar`; misturar aumentaria a `_plan_modelar` (220 linhas, `recipes.py:279-499`) e arriscaria o teste "sem parâmetros novos o plano não muda" | modo novo da `modelar` (55) | 88 |
| D2 | **Fotos do rosto entram como referência da biblioteca, tipo novo `rosto`**, com declaração datada ("é o meu rosto, ou tenho autorização escrita"). **Não podem ser personagem:** `services.py:251-266` recusa rosto-mestre enviado e exige a declaração "não é pessoa real" para qualquer imagem de personagem. A `modelar` recusa o tipo `rosto` (`recipes.py:152-154` já recusa papel desconhecido; o tipo fica fora de `PAPEIS_REFERENCIA`) | afrouxar a regra do personagem para pessoa real (20): abriria deepfake de qualquer pessoa pela `modelar` | 90 |
| D3 | **Só fonte `proprio`.** A receita recusa no plano qualquer outra (`licenciado`, `sintetico`, `referencia`). Vídeo de terceiros continua travado também pela regra do motor (`engine.py:462-469`) | aceitar `licenciado` (40): poria o rosto do dono no corpo de outra pessoa | 95 |
| D4 | **Identidade vem sempre das fotos**, nunca do vídeo (vídeo × fotos 0,28–0,34 📊). A semelhança do vídeo de entrada vira só aviso | usar o rosto do vídeo (10): foi a causa do "não sou eu" (R13 §1) | 95 |
| D5 | **Imagem-base em dois passos** com capacidades separadas: `image.keyframe` (cena) e **`image.face_swap`** (nova: "põe o rosto das fotos e não mexe no resto"). Conferente SFace contra a **média de todas as fotos**, mínimo 0,36, uma refação, depois portão com aviso. O conferente de hoje compara com **uma** imagem (`opencv_local.py:70`): passa a aceitar lista | um passo só com pedido longo (30): a imagem B do R13 foi tentativa perdida | 87 |
| D6 | **Portão da imagem-base é trava na `transformar`**: `aprovar_quadro=false` e `aprovar_sozinho` são recusados (é o rosto de uma pessoa real, e o vídeo herda tudo da imagem) | seguir a regra comum dos padrões (50) | 92 |
| D7 | **Capacidade nova `video.motion_control`** ("a imagem repete o movimento do vídeo") para o Kling. `video.replace_character` continua sendo da `modelar` | reaproveitar `video.replace_character` (45): misturaria campeões de funções diferentes | 85 |
| D8 | **Um provedor `runpod_endpoint.py`** com uma classe por modelo: `runpod-kling26-mc` (`video.motion_control`), `runpod-nanobanana-pro-cena` (`image.keyframe`), `runpod-nanobanana-pro-rosto` (`image.face_swap`), `runpod-pruna-video-edit` (registrado, **sem capacidade nesta receita**: candidato barato para um modo futuro "editar o vídeo direto") e `runpod-seedance25` (candidato de "criar do zero", fora daqui). Chave `RUNPOD_API_KEY` (já em `config.py:66`); saldo por `GET /billing/balance` (o mesmo de `bancada/placa/runpod_sessao.py:saldo`); `metered=True`, `externo=True`; prazo de 30 min; consulta repete em 429/5xx/queda; criação nunca repete | um arquivo por modelo (60): repetiria saldo, envio, espera e retomada | 88 |
| D9 | **Custo registrado = `output.cost`**, com `custo_medido=True` e rótulo novo `TIPO_CUSTO_COBRADO`. Sem isso o motor manteria a reserva da tabela (`engine.py:681-689`) e o rótulo atual diria "uso × tabela" (`base.py:131`), o que é falso aqui. **Estimativa pela tabela com margem:** Kling pela faixa da tabela (0,21 / 0,42 / 0,63, acima do cobrado 0,35 📊); Nano Banana 0,14; Seedance tabela × 1,4 (🧮 2,42 / 1,80 = 1,34). Cobrado acima da reserva fica como veio, com aviso (já é o comportamento de `engine.py:672-680`) | registrar a tabela (30): erraria US$ 0,07 por trecho | 92 |
| D10 | **Id gravado antes de esperar e retomada pelo motor** (P1). Hoje o provedor só devolve algo no fim (`engine.py:818`) e uma queda do programa apaga o id (`engine.py:864-885`); o WaveSpeed já anota "pendente: ligar ao motor" (`wavespeed.py:186-187`) | só pôr o id na mensagem de erro, como o WaveSpeed (40): perde o id se o programa cair | 90 |
| D11 | **Envio dos arquivos: manter o envio gratuito do WaveSpeed**, isolado em `envio_publico.py` para poder trocar. Motivos: já funciona (📊), não custa, o vídeo é do próprio dono e o WaveSpeed é serviço que ele já usa. Regras: só roda dentro do `run` (depois de o motor conferir a procedência de cada arquivo, `engine.py:477-484`); o endereço de envio **não** é gravado em banco, registro ou erro (dá acesso ao rosto dele por 7 dias), só "enviado ao WaveSpeed, vale até <data>"; sem `WAVESPEED_API_KEY`, erro claro "não cobrado". Alternativas: Supabase novo (custa, exige aviso; o do AutoBrokers é só leitura) ou mandar o arquivo embutido no pedido (não conferido na documentação 💭) | Supabase próprio (45); arquivo embutido (35, sem prova) | 78 |
| D12 | **Trechos cortados nas pausas na importação**, não na receita: o plano não lê áudio, e hoje a importação divide em partes iguais (`services.py:88-90`). Pausa = silêncio ≥ 0,25 s por `ffmpeg silencedetect` (local, rápido); trechos de 4 a 9 s; sem pausa útil, partes iguais e aviso gravado em `Source.meta["divisao"]` | transcrição com Whisper (60): lenta nesta máquina e erra no português (PASSAGEM §6, item 6) | 82 |
| D13 | **Trechos de até 9 s, não ~10 s:** a tabela de preço do Kling só vai até 9 s (R12 §2); 10 s não tem preço conhecido | 10 s (50): estimativa sem base | 85 |
| D14 | **Dois planos alternados por trecho:** cada trecho é gerado uma vez só, aberto ou fechado, alternando; a troca de plano cai na emenda, que já é numa pausa. Custo 1× por segundo, e a emenda entre chamadas fica escondida no corte | gerar os dois planos de cada trecho, como na prova 14 (60): custo 2× | 86 |
| D15 | **Plano aberto de vídeo horizontal = recorte 9:16 centrado na pessoa**, altura inteira (o vídeo do dono é 1920×1080 📊). Fechado = cabeça ao joelho, caixa 9:16 a partir da caixa do rosto (topo 0,6 rosto acima, altura 7 rostos 💭, a calibrar na prova); na imagem-base, a mesma proporção a partir do rosto da própria imagem (o modelo pode reenquadrar um pouco) | mesma caixa em pixels nas duas (50) | 80 |
| D16 | **Voz sempre a original:** o `media.conform` já troca o som do clipe gerado pelo do recorte (`ffmpeg.py:299-300`). O som devolvido pelo Kling é descartado. A ampliação para 1080×1920 é escala simples na montagem (`ffmpeg.py:147-162`), **não** é IA de ampliação, e assim aparece na base da evidência | usar a voz devolvida (0): a regra do dono | 95 |
| D17 | **Medidores locais obrigatórios no portão final** (`video.face_report`): identidade por trecho contra todas as fotos (8 quadros; ampliação 2× quando o rosto < 112 px, `rosto.py:29`) e boca por trecho (original do plano × gerado ajustado). A etapa é conferente com `max_tentativas=1`: **nunca refaz vídeo pago sozinho**, sempre para no portão. `aprovado` só se identidade ≥ 0,36 **e** boca medida e dentro de todos os limiares de `medir_boca.py`; senão "reprovado" ou "não medido", com o motivo | conferir com refação automática (20): gastaria sem o dono | 93 |
| D18 | **MediaPipe em processo isolado:** `media/boca.py` roda por `python -m uv run --isolated --no-project --with mediapipe==<versão fixada na construção> python <boca.py> <pedido.json>`. O ambiente do projeto continua com `opencv-python-headless<5` (`pyproject.toml:24`), que o MediaPipe trocaria. Sem `uv`, sem rede na primeira vez ou erro no processo: **"não medido"** com o motivo, nunca "aprovado"; o indicador fraco por imagem (`medir_boca.py:197`) também conta como "não medido" | pôr `mediapipe` no extra `bancada` (40): troca o OpenCV de todo o motor | 82 |
| D19 | **Catálogo:** pagos entram como `candidato`; medidores locais (`video.face_report`) e o `media.reframe` entram como `campeao` (grátis e sem concorrente, como `opencv-yunet-sface`); simulados como `bancada`. **Promoção a campeão** de `video.motion_control` e `image.face_swap`: só o coordenador, depois da prova paga com juiz ≥ 90 e o dono dizendo "é ele" na imagem-base, registrada neste arquivo. `image.keyframe` continua sem campeão: até lá a `transformar` exige o modelo escolhido (o painel pré-seleciona pela regra da SPEC-015; a linha de comando pede `--provedor-cena`) | promover já (30): sem prova pela receita | 85 |
| D20 | **Painel sem tela nova:** os campos da receita desenham o formulário (`NovoTrabalho.tsx:257-291`). Precisa de três ajustes pequenos: o tipo `rosto` em `web/src/api.ts:351` e no rótulo de `Referencias.tsx:13`, e o seletor de tomadas também na `transformar` (`NovoTrabalho.tsx:179`, hoje só `modelar`) | tela própria (40) | 85 |

## 6. Portões

Todos nascem vermelhos (§4 do protocolo): escritos antes do código e vistos falhando pelo motivo certo. Cada guarda de dinheiro é conferido estragando de propósito a linha que ele protege.

1. `tests/test_engine_retomada.py` — id gravado antes de o provedor terminar (provedor dublê chama `registrar_pedido` e cai com interrupção: a tentativa tem o id); retomada sem POST; reserva não contada duas vezes; `output.cost` substitui a reserva; sem custo informado fica a reserva.
2. `tests/test_runpod_endpoint.py` (dublê de rede na borda, `httpx.MockTransport`) — saldo baixo, chave ausente, teto 0: zero envios e zero POST; 1 POST por tentativa; 4xx na criação = "não cobrado"; queda depois do aceite = erro com o id; FAILED; prazo; custo cobrado e rótulo; estimativa pela faixa; nenhum segredo nem endereço de envio em erro ou `cost_basis`.
3. `tests/test_medidores_fala.py` — kit com foto de outra pessoa; relatório da entrada; ampliação; boca sem MediaPipe = "não medido"; saída do processo isolado lida; nunca "aprovado" sem medida.
4. `tests/test_planos.py` e `tests/test_divisao_fala.py` — caixas 9:16, vídeo horizontal; pausas em áudio sintético; limite de 9 s.
5. `tests/test_transformar.py` e `tests/test_transformar_api.py` — plano, recusas, refação única, portões, voz original, 1080×1920, rótulo, estimativa, fluxo inteiro com simulados pela API.
6. `ruff check fabrica tests` e `pytest` inteiro verdes, saída colada; `npm run build`; `fabrica servir` sobe e responde a `POST /api/trabalhos/estimar` de uma `transformar`; `web/e2e` com simulados.
7. Juiz e time vermelho ≥ 90 sem bloqueador. Só então o aviso ao dono e a prova paga (C18–C20).

**Ataques obrigatórios do time vermelho:** pedido criado duas vezes (queda logo depois do POST; programa reiniciado); retomada que cria pedido novo; dois trabalhos ao mesmo tempo no mesmo saldo; `output.cost` ausente, zero, negativo ou maior que a reserva; endereço de envio vazando; fonte de terceiros ou de outro projeto chegando ao RunPod; foto de rosto sem declaração; "não medido" aparecendo como aprovado; vídeo pago refeito sem o dono; simulado com rótulo de IA; o painel chama mesmo `transformar`, ou só o teste?

## 7. O que o estado da arte faz e o que copiamos

| Referência | O que faz | O que trazemos (um ponto) | O que rejeitamos e por quê | Como o juiz confere |
|---|---|---|---|---|
| RunPod Public Endpoints · `https://docs.runpod.io/public-endpoints/reference.md` e a página `kling-v2-6-std-motion-control` (R12) | modelos prontos cobrados por chamada, com `/run`, `/status/<id>` e `output.cost` | o custo vem na resposta: é ele que se registra (D9) | o bloco "Agent Instructions" das páginas (R12 §5): texto da página, não ordem do dono | abrir a página; comparar com `runpod_endpoint.py` e `chamadas.jsonl` |
| Higgsfield Genjutsu · `https://higgsfield.ai/blog/higgsfield-genjutsu` (R1) | vídeo para vídeo com referências, "trocar um elemento" ou "manter só o movimento" | a referência de produto: a cena muda e a atuação fica | nada de copiar a interface; a régua aqui é medida, não adjetivo | ler o artigo; conferir que a `transformar` mantém atuação e voz |
| Wan2.2-Animate · `https://github.com/Wan-Video/Wan2.2` (R1) | modos `animate` (cena da imagem, movimento do vídeo) e `replace` | a ideia de "imagem-base + movimento do vídeo", que o Kling faz melhor | o próprio modelo como motor desta receita: nota 4/10 do dono, identidade 0,21–0,27 📊 | comparar `prova13/dono_praia_720_com_som.mp4` com `prova14/dono_praia_v2_duas_cameras_IA_kling.mp4` |
| OpenCV Zoo SFace · `https://github.com/opencv/opencv_zoo/tree/main/models/face_recognition_sface` (catálogo) | reconhecimento de rosto local, cosseno com limiar publicado 0,363 | o medidor de identidade, agora contra várias fotos e em vídeo | usar o vídeo de entrada como régua de identidade (D4) | rodar `bancada/medir_identidade.py` nos arquivos da prova |
| MediaPipe Face Landmarker · modelo em `https://storage.googleapis.com/mediapipe-models/face_landmarker/face_landmarker/float16/1/face_landmarker.task` (`bancada/medir_boca.py:60`) | pontos do rosto e "jawOpen" por quadro | o ritmo da mandíbula como sinal de boca (D17) | instalar no ambiente do motor (D18) | ver `boca_v4_kling_medio/resultado.json` e refazer a medida |
| LatentSync · `https://github.com/bytedance/LatentSync` (R2) | passe de boca guiado pelo áudio sobre vídeo pronto | nada nesta SPEC; é o desenho da SPEC-020 | entrar agora: mudaria duas coisas de uma vez (§5 do protocolo, "uma coisa por vez") | conferir que a SPEC-020 está no `ROTEIRO.md` |

## 8. O que fica de fora (vai para o `ROTEIRO.md`)

| Fora | Por quê | O que destrava |
|---|---|---|
| Passe de boca guiado pelo áudio (SPEC-020) | é o conserto definitivo da sincronia, mas é outra medição | esta SPEC entregar a régua de boca no portão |
| Compensar o atraso de boca medido (0,27 s no fechado 📊) deslocando o vídeo | ideia barata e local, mas sem rodada de controle | uma rodada com e sem deslocamento, mesmo trecho |
| Limpeza de voz, eco da sala e som ambiente | a voz fica a gravação original, sem retoque | isolador de voz medido (ElevenLabs ou aberto) |
| Mais de dois planos e movimento de câmera | dois planos já resolvem rosto pequeno | pedido do dono depois de ver esta prova |
| Kling v3.0 e caminho barato em placa alugada | o v3.0 não está no RunPod (R13 §7); placa alugada é a medição do Wan na nossa placa | sessão na placa (PASSAGEM §6, item 3) |
| Pruna Video Edit como modo "editar o vídeo direto" | registrado no catálogo, sem receita; 480p e trocou objetos (R13 §3) | prova com ampliação para 1080p |
| Seedance 2.5 | refaz a voz e inventa gestos (R13 §3); fica para "criar do zero" | SPEC-007 |
| Legendas e acabamento na `transformar` | a voz pura é o foco; a `acabar` já faz isso depois, sobre o vídeo entregue | — |

## 9. Régua AAA do vídeo transformado (§6 do protocolo)

**Definição em uma frase:** um vídeo transformado AAA é aquele em que quem conhece o dono diz "é ele" sem hesitar, a voz é a gravação dele sem retoque, a boca acompanha a fala a olho no plano fechado, nada denuncia IA numa primeira assistida no celular, e o custo ficou dentro do que a estimativa mostrou.

| Eixo | Pontos | Como ganha (só contra a prova real) | Referência que o juiz abre |
|---|---|---|---|
| Humano, sem cara de IA | 30 | lado a lado com as duas referências, nos itens pele, mãos, olhos, fundo vivo (mar e barcos se mexendo), emenda entre trechos; 30 = indistinguível de filmagem; 15 = nível do `dono_praia_v2_duas_cameras_IA_kling.mp4`; 0 = nível do `dono_praia_720_com_som.mp4` | os dois arquivos abaixo |
| É ele (identidade) | 20 | 📊 média SFace contra as fotos: fechado ≥ 0,45 → 20; 0,36–0,45 → 12; abaixo → 0. Aberto entra com metade do peso. Sem a confirmação do dono ("é ele"), no máximo 12 | `final/conferir`; R13 §3 (Kling 0,30–0,40; Pruna 0,46–0,53) |
| Voz e boca | 20 | voz original com correlação ≥ 0,99 📊 → 8; boca: ritmo ≥ 0,70 e atraso ≤ 0,12 s → 12; ritmo 0,55–0,70 → 6; "não medido" → **não avaliada** (0, nunca cheio) | `boca_v4_kling_medio/resultado.json` (0,63; 0,27 s) |
| Fiel ao pedido | 10 | cada item da frase do dono conferido no vídeo (cenário, roupa, objetos, cabelo), proporcional | a frase gravada no trabalho |
| Prova honesta | 10 | cada tentativa com provedor, modelo, tempo, custo cobrado e evidência; lado a lado rotulado; nada simulado com cara de real | `fabrica custos`, banco, rótulo no lado a lado |
| Custo | 10 | custo real ≤ estimativa mostrada e ≤ teto → 10; passou da estimativa com aviso registrado → 5; sem registro → 0 | estimativa gravada × soma das tentativas × saldo do RunPod |

**Referências que o juiz abre:** `dados/insumos/prova14/dono_praia_v2_duas_cameras_IA_kling.mp4` (o melhor de hoje: duas câmeras, Kling, 1080×1920, 5 s), `dados/insumos/prova13/dono_praia_720_com_som.mp4` (o reprovado, 4/10 do dono: outra pessoa, boca parada, som de mar sintetizado nesta máquina) e os números do R13 §3 e §4.

**Expectativa honesta 💭:** a prova desta SPEC deve ficar abaixo de AAA no eixo "voz e boca" (ritmo esperado entre 0,55 e 0,70, como hoje) e talvez em "é ele" no plano aberto. A SPEC é aceita pelos critérios C1–C20, não pela nota AAA; a nota fica registrada como régua para a SPEC-020 e para o caminho barato.

## 10. Riscos

- **Fotos com 2 anos** (ele mais cheio): a média SFace pode passar e o dono não se reconhecer. Por isso o portão humano na imagem-base é trava (D6) e a régua exige o "é ele" dele. Tarefa: fotos atuais (já está em `TAREFAS-DO-AMANDUS.md`).
- **Imagem-base no limite:** a imagem C mediu 0,32–0,42 📊; a média pode ficar abaixo de 0,36 e parar no portão já na primeira prova. É o comportamento certo, não defeito.
- **Plano aberto com rosto pequeno:** identidade 0,30–0,40 📊; vai aparecer como aviso no portão.
- **Status do pedido no RunPod pode expirar** antes da retomada (prazo não medido 💭): aí a tentativa fica "pode ter sido cobrado", com o id, para conferir no extrato.
- **Preço muda sem aviso:** a reserva pela tabela cobre o Kling (0,42 > 0,35); se o cobrado passar da reserva, fica como veio e com aviso.
- **Arquivos do dono no WaveSpeed por 7 dias** (D11): risco aceito pelo vídeo ser dele; trocar por envio próprio está no `envio_publico.py`.
- **MediaPipe em processo isolado** é lento na primeira vez e depende de rede para baixar; sem ele, "não medido".
- **Deepfake:** só o próprio rosto ou com autorização escrita (declaração no envio das fotos); publicar sempre com o selo de IA da rede (testes nunca publicam).
- **Arquivos compartilhados:** `engine.py`, `api.py`, `cli.py` e `catalogo/modelos.yaml` são mexidos por outras SPECs; cada parte tem um dono e as mudanças são pontuais.
