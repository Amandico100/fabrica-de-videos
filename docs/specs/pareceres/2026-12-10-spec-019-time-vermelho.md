# Laudo do TIME VERMELHO · SPEC-019 "Transformar o meu próprio vídeo" (1ª versão)

Data: 2026-12-10 · Nível: CRÍTICO · Modo: só leitura (nada rodado, nada editado, sem rede, sem `.env`, sem testes).

## VEREDITO

**REPROVADA nesta versão: 7 bloqueadores.** O desenho é bom e se apoia no motor de verdade: recusa no plano, portão antes do vídeo, conferente com no máximo 1 refação, custo cobrado no lugar da reserva, procedência conferida antes de mandar qualquer arquivo para fora, rótulo pela evidência. A maioria dos ataques **resiste** (lista abaixo). Os pontos que caem se concentram em três lugares:

1. **retomada do pedido pago** (P1): o pedido é herdado sem conferir se é o mesmo pedido; some o custo quando `output.cost` não vem; e não existe o estado "pedido incerto";
2. **portão do dono**: ele cai sozinho depois de um "refazer", porque a SPEC não manda gravar `portao_humano` e o motor não conhece a capacidade nova de vídeo;
3. **duas lacunas de mídia que mudam o vídeo entregue**: plano fechado montado de uma imagem diferente da aprovada, e vídeo de celular com rotação nos metadados.

Todos têm conserto de uma frase no papel, antes de construir.

---

## BLOQUEADORES

### B1 · O portão da imagem-base cai sozinho depois de um "refazer" (e o motor não protege `video.motion_control`)

**Cenário, passo a passo:**
1. O trabalho para no portão `base/conferir-rosto` com média SFace de 0,40 (aprovada pelo conferente).
2. O dono não gosta da cena e clica em "refazer `base/rosto`" com uma nota (`POST /api/trabalhos/{id}/refazer`).
3. `engine.redo_task` faz `task.gate = _human_gate(task)` em toda conferência cuja etapa conferida foi tocada (`fabrica/engine.py:1191-1197`). `_human_gate` só olha `params["portao_humano"]` (`engine.py:1300-1302`).
4. A SPEC diz "portão humano sempre" (C6, D6, §4 item 4), mas em lugar nenhum manda gravar `portao_humano: True` nos parâmetros. A `modelar` grava (`recipes.py:273-275`). Se o construtor puser só `gate=True` no `TaskSpec`, depois do refazer o portão vira `False`.
5. A nova imagem passa de 0,36 → `_apply_verdict` devolve "aprovada" (`engine.py:754-757`) → `tNNN/video` fica liberado (`_released`, `engine.py:308-310`). O Kling roda e cobra **todos os trechos sem o dono ver a imagem nova**.
6. A rede de segurança do motor também não pega: `motivo_para_nao_seguir_sozinho` só vale para `_ETAPAS_DE_VIDEO = {Cap.REPLACE_CHARACTER}` (`engine.py:166, 209-210`), e a capacidade nova `video.motion_control` (D7) fica de fora.
7. O mesmo vale para `give_up` (`engine.py:1277`) seguido de "continuar".

**Agravante:** com o conferente aprovando, o portão entra no "Aprovar todos" (`engine.approve_all`, `engine.py:1314-1347`, `_left_out_reason` devolve None). Um clique em lote libera o vídeo pago sem abrir a imagem, e a D6 diz que esse portão é "trava".

**Conserto:** a receita grava `portao_humano: True` (e `gate_tipo` de leitura obrigatória, fora do lote) em `base/conferir-rosto` e `final/conferir`, e a P1 acrescenta `Cap.MOTION_CONTROL` a `_ETAPAS_DE_VIDEO`, com teste "refazer `base/rosto` → portão continua ligado".

### B2 · A herança do pedido (retomada) não confere se é o mesmo pedido nem em que estado ele terminou

**Cenário A (vídeo errado entregue):**
1. A tentativa 1 de `t002/video` passa do prazo de 30 min. Fica "falhou", com `pedido_runpod`, sem resultado.
2. O dono vê o quadro e pede "refazer `base/rosto`" com outra nota. `t002/video` volta a desatualizado.
3. Pela regra da P1 ("tentativa nova da mesma etapa recebe o pedido da anterior que falhou com `pedido_runpod` e sem resultado"), a tentativa 2 herda o pedido antigo, feito com a **imagem-base antiga**, e entrega esse vídeo como se fosse da imagem nova.
4. O mesmo acontece com `refazer --provedor`: a herança vai para outro endpoint (`GET /v2/<outro>/status/<id>` → 404).

**Cenário B (trabalho preso para sempre):**
1. O RunPod devolve `FAILED`, por exemplo por moderação de rosto de pessoa real. A tentativa fica "falhou", com id e sem resultado.
2. "Tentar de novo" (`api.py:1666-1667`, `engine.retry_failed`) → a nova tentativa herda o id → `GET` → `FAILED` de novo → nunca cria pedido novo.

**Cenário C (status expirado ou 404):** a SPEC não diz o que fazer. Se o 404 virar "cria outro", paga duas vezes. Se virar erro, prende o trabalho.

**Prova:** SPEC §4, tabela de partes, linha P1; D10; §10 ("Status do pedido no RunPod pode expirar"). O motor hoje não guarda nada disso (`engine.py:485-493`, a tentativa nasce só com provedor e modelo).

**Conserto:** herdar só quando (a) a impressão do pedido (provedor, endpoint, ids dos arquivos de entrada, parâmetros e nota) é idêntica e (b) a falha anterior foi "sem desfecho" (prazo, queda, interrupção), nunca `FAILED`, `CANCELLED` ou `TIMED_OUT`; 404 vira "pedido perdido, pode ter sido cobrado" e só o dono libera um pedido novo.

### B3 · Na retomada, sem `output.cost`, o custo pago some da conta

**Cenário:**
1. A tentativa 1 cai depois do POST e fica com a reserva de US$ 0,42 e o aviso "pode ter sido cobrado".
2. A tentativa 2 herda o pedido com **reserva zero** (P1) e o RunPod devolve `COMPLETED` sem `output.cost`.
3. Em `_store_result`: `medido=False`; a regra "sem custo medido fica a reserva" (`engine.py:681-689`) compara com a reserva da tentativa 2, que é 0, e cai no `else` (`engine.py:690-694`). Registra o que o provedor informou (0 ou nada).
4. A P1 então "zera a reserva da anterior, transferida para `att_x`".
5. Resultado: uma chamada paga registrada como **US$ 0,00**. A trava de gasto (`gastos.gasto_pago_usd`, `gastos.py:25-34`) passa a somar a menos.

Isso contradiz o próprio C8 ("sem `output.cost`, fica a reserva") e a regra "a conta erra para cima, nunca para baixo" (`gastos.py:7-10`).

**Conserto:** na retomada, a reserva da anterior **passa** para a nova tentativa, e a anterior só é zerada quando a nova grava um custo igual ou maior que essa reserva (cobrado > 0 ou reserva transferida); teste com `output.cost` ausente, 0 e negativo na retomada.

### B4 · Não existe o estado "pedido incerto": queda durante o POST leva a cobrança dupla no "Tentar de novo"

**Cenário:**
1. O `POST /run` sai, o RunPod cria o pedido, mas a resposta não chega: queda de rede, 502 do balanceador ou o programa fecha antes de `registrar_pedido` gravar.
2. A tentativa fica "falhou" com a reserva (como hoje no WaveSpeed, `wavespeed.py:306-312`), **sem id**.
3. O dono clica em "Continuar/Tentar de novo" (`api.py:1657-1668`) → `retry_failed` → tentativa nova → sem pedido para herdar → POST novo → **o RunPod cobra os dois**.

O §6 da própria SPEC lista "pedido criado duas vezes (queda logo depois do POST)" como ataque obrigatório, mas o C7 só testa "queda **depois** do aceite = erro com o id". Também não está dito o que acontece se `registrar_pedido` falhar (banco ocupado) depois do aceite.

**Conserto:** o provedor marca a tentativa como `pedido_incerto` (POST sem resposta, 5xx no POST ou falha ao gravar o id). A retomada recusa criar pedido novo nessa etapa até o dono confirmar no painel ("conferi o extrato, pode pedir de novo"), e uma falha ao gravar o id nunca descarta o id (segue esperando e leva o id no erro).

### B5 · O plano fechado pode sair de uma imagem-base diferente da aprovada

**Cenário:**
1. `base/rosto` reprova duas vezes. O portão abre e o dono usa "aprovar a melhor" escolhendo a **tentativa 1**.
2. `approve_best` grava `escolhida` e aprova (`engine.py:1236-1262`), **sem invalidar o que vem depois**.
3. `base/fechada` (`media.reframe` da imagem-base) depende só de `base/rosto` no texto da SPEC (§4, item 4) e já rodou sobre a **tentativa 2**.
4. Os trechos abertos leem `base/rosto` → tentativa 1 (`last_good_attempt` respeita `escolhida`, `db.py:258-267`). Os fechados leem `base/fechada` → tentativa 2.
5. Resultado: o vídeo entregue alterna dois rostos ou cenas a cada emenda, e o dono pagou por isso.

**Conserto:** `base/fechada` depende de `base/conferir-rosto` (só roda depois da aprovação, sobre a tentativa escolhida), com teste "aprovar a melhor = tentativa 1 → fechada feita da 1".

### B6 · Resultado pago perdido: o endereço do resultado (vale 7 dias) não é guardado

**Cenário:**
1. O Kling termina (`COMPLETED`, `output.result`, `output.cost`).
2. O download falha (rede, disco cheio) ou o programa cai entre o `COMPLETED` e o fim do download.
3. A SPEC guarda só o id (P1). A retomada depende de `GET /status/<id>` continuar respondendo, e a SPEC admite que esse prazo não foi medido (§10, "💭").
4. Se a retenção do status for curta, como nos endpoints serverless comuns do RunPod, o arquivo **já pago e ainda válido por 7 dias** (R12 §3) fica inalcançável.

**Conserto:** ao ver `COMPLETED`, o provedor grava, por `registrar_pedido` e antes de baixar, o endereço do resultado e o `output.cost` num campo que não vai para a tela (não em `cost_basis`, que o painel mostra inteiro, `api.py:254`), e a retomada tenta esse endereço antes de consultar o status.

### B7 · Vídeo de celular com rotação nos metadados sai com plano errado

**Cenário:**
1. O dono segue a regra de gravação e grava em pé no celular. iPhone e muitos Android gravam o quadro deitado (1920×1080) com uma marca de rotação de 90°.
2. `ffmpeg.probe` lê só `width,height` da faixa de vídeo (`fabrica/media/ffmpeg.py:59-84`) e não lê rotação. `grep -i rotat fabrica/` não acha nada.
3. A D15 trata o vídeo como horizontal e calcula a caixa 9:16 "centrada na pessoa" em coordenadas deitadas. Os quadros que o ffmpeg decodifica já vêm girados (ele gira sozinho), e o detector de rosto lê pelo caminho de bytes. As caixas de rosto, aberto e fechado não batem com o quadro real.
4. Saem imagem-base e trechos cortados no lugar errado. O C11 só testa vídeo horizontal sem rotação.

Esse é o próximo vídeo real mais provável. O portão segura o gasto, mas a entrega fica errada, e o dono passa a gastar em refações.

**Conserto:** a P4 lê a rotação (`side_data` / `displaymatrix` no ffprobe), normaliza o vídeo uma vez na importação (ou trabalha só em coordenadas já giradas), e o C11 ganha um caso de vídeo sintético 1920×1080 com rotação de 90°.

---

## PENDÊNCIAS (não travam, mas vão para a construção)

1. **Fotos do dono vão a serviços que a SPEC não nomeia.** Os endpoints públicos do RunPod para Nano Banana Pro (Google) e Kling (Kuaishou) repassam o arquivo ao dono do modelo, e o WaveSpeed guarda por 7 dias. O aviso ao dono (§4, ficha) só fala de teto e de "o que acontece se der errado". Pôr a cadeia inteira (WaveSpeed 7 dias, RunPod, Google, Kuaishou) no aviso e em `TAREFAS-DO-AMANDUS.md`.
2. **Rosto de terceiro pela autodeclaração.** A brecha "trocar o rosto de **qualquer** vídeo" não existe: só fonte `proprio` (D3) e `services.py:251-266` não muda (D2 mantém a recusa; resiste). Resta o caminho "rosto de outra pessoa real no vídeo do dono", aberto por uma caixinha de declaração. Recomendações:
   - gravar na declaração quem é a pessoa ("eu" ou o nome) e a data;
   - repetir a confirmação no trabalho;
   - usar o número vídeo × fotos que a C4 já mede como alerta forte quando ficar muito abaixo do medido para o próprio dono (0,28–0,34), por exemplo < 0,15, parando no portão com o texto "o rosto das fotos não parece a pessoa do vídeo".
3. **Onde fica a declaração?** `Referencia` não tem campo `meta` (`fabrica/db.py:341-353`), e nenhuma parte lista `db.py`. Decidir antes (por exemplo, em `Artifact.meta["origens"]`, sem migração). Pôr a recusa em `referencias.adicionar` (camada de serviço), não só na rota: a linha de comando também envia referência (`cli.py:35`, `cli.py:1464`).
4. **O painel não tem onde marcar a declaração.** P5 lista só "tipo `rosto` na lista e no rótulo". Sem campo de declaração em `Referencias.tsx`, o envio de foto de rosto pelo painel falha (o fluxo C17 passa pela API e não pega isso).
5. **Números de boca não aparecem no painel.** `Trabalho.tsx:840-843` mostra só `nota`, `limiar` e `motivo`. O §1 promete "ele vê os números de identidade e de boca, sempre". Ou o `motivo` traz os números por trecho, ou entra um ajuste pequeno em `Trabalho.tsx`. Hoje nenhum dos dois está na P5.
6. **Endereço do resultado e erros do httpx.** O C10 protege chave e endereço de envio. `httpx.HTTPStatusError` (`raise_for_status` no download) põe a URL do resultado no texto, que vai inteiro para `attempt.error` (`engine.py:820`; `scrub` só tira segredos conhecidos, `config.py:110-123`). Ampliar o C10: tirar qualquer `https://…` assinado de erro e `cost_basis`, inclusive o texto de `error` que o RunPod devolve em `FAILED`, que pode repetir a URL de entrada.
7. **Prova paga sem teto no motor.** O C18 promete ≤ US$ 2,00, mas o único teto automático é `FABRICA_SPEND_CAP_USD`, que é acumulado da instalação (`gastos.py:25-34`). A P6 deve criar o trabalho com `teto_por_video_usd = 2.00` (`engine.aumentar_teto` / padrões) e conferir que a estimativa cabe.
8. **Saldo do RunPod não enxerga pedidos em andamento.** Dois trabalhos ao mesmo tempo passam pela trava (reserva sob `locks.spend_lock`, `engine.py:452`), mas a conferência de saldo do provedor (C9) não desconta pedidos já aceitos e ainda não cobrados. Comparar o saldo com estimativa + reservas abertas dos `runpod-*` e dizer o limiar exato ("saldo baixo" não tem número na SPEC).
9. **Cobrança acima da reserva se repete por trecho.** Se o RunPod passar a cobrar mais (como o Seedance, 34%), cada trecho reserva a tabela e registra mais. A trava segura no total (soma o cobrado), mas a reserva dos próximos trechos deveria subir para o último cobrado, ou o trabalho parar no 1º estouro.
10. **Faixa do Kling na borda.** Trecho de 6,0 s cortado vira 6,03 s depois de recodificar. Se o serviço arredondar para cima, cai na faixa de 0,63 contra 0,42 estimado. A estimativa da API usa `task.shot.duration` (`api.py:1452-1457`). Afastar os cortes das bordas (4/6/7 s) ou estimar pela faixa seguinte perto da borda. O provedor precisa ter `estimate(segundos, resolucao)` com essa assinatura, senão a estimativa sai "não estimada".
11. **Capacidades pagas sem campeão.** D19 diz que só `image.keyframe` exige escolha, mas `video.motion_control` e `image.face_swap` também entram como `candidato`, e `catalog.choose` sem escolha recusa (`catalog.py:67-86`). A linha de comando e o painel precisam pedir os três. O plano não pode escolher (C1).
12. **Padrão do projeto contra a trava D6.** Se a `transformar` declarar `aprovar_quadro` nos campos, um padrão de projeto `aprovar_quadro=false` (`padroes.py:112-113`) faz **todo** trabalho ser recusado com uma mensagem confusa. A receita não deve declarar esse campo. A recusa vale só para o pedido explícito.
13. **Entradas estranhas sem regra escrita:**
    - vídeo **sem áudio**: a importação ou o plano devem recusar, porque `conform` cai para o "som do clipe gerado" quando o original não tem som (`ffmpeg.py:315-320`), contra a D16;
    - **2 s**: falta trecho mínimo (o Kling pode recusar abaixo de ~3 s), e o C2 só tem o máximo;
    - **sem rosto ou dois rostos** no vídeo: falta a regra da caixa (maior rosto, ou centro com aviso) e o comportamento do fechado sem rosto;
    - **foto sem rosto ou com dois rostos** no kit: falhar com o nome da foto, hoje só o caso "< 0,36" está escrito;
    - **mesma foto 3 vezes**: contar fotos distintas (o depósito é por sha256, então o mesmo arquivo vira o mesmo artefato) e recusar quase-cópias.
14. **Duração devolvida diferente.** `conform` congela o último quadro quando o clipe gerado é mais curto (`ffmpeg.py:309-312`). Acima de ~0,5 s de diferença, gravar aviso no veredito final.
15. **`conform` precisa usar o recorte com som.** A referência do `tNNN/ajustar` tem de ser `tNNN/recortar`, não `tNNN/plano` (o `media.reframe` novo pode sair mudo). Passar parâmetro "exigir som original" e recusar sem ele.
16. **MediaPipe sem hash.** O motor confere sha256 dos modelos de rosto (`rosto.py:46-72`). A D18 baixa o pacote e `face_landmarker.task` pela rede sem hash. Fixar o sha256 do `.task` (e, se der, o hash do pacote).
17. **Identidade "aprovada" com ampliação 2×.** O limiar 0,363 foi publicado para rosto ≥ 112 px. Medida com ampliação deveria sair com o rótulo "menos confiável" e nunca contar como "aprovado" sozinha. O portão é humano, então não trava.
18. **Provedores pagos sem uso registrados.** Pruna e Seedance (D8) entram em `metered_ids()` sem receita, e a estimativa ×1,4 do Seedance não foi medida com vídeo de referência. Deixar para a SPEC que os usa.
19. **Paralelismo da construção:**
    - P2, P3 e P4 não mexem em arquivo comum (conferido nas listas do §4);
    - P3 e P4 dependem das constantes novas de `Cap` (P1, `base.py`) e das entradas do catálogo (P2, dono único de `modelos.yaml`), inclusive as de `media.reframe`, `video.face_report` e dos simulados que a P5 escreve;
    - ordem real: P1 (constantes e rótulo) → P2 publica o catálogo inteiro primeiro → P3 e P4 → P5;
    - escrever isso na tabela ("P3 e P4 começam depois da P1 e do catálogo da P2").
20. **Rota `/entregar` em `base/cena`.** `POST /api/trabalhos/{id}/entregar` aceita imagem de fora em qualquer `image.keyframe` (`api.py:1849-1862`). Dizer se vale na `transformar` (recomendo recusar: a cena deve vir do quadro do próprio vídeo).

---

## ATAQUES QUE RESISTEM (com a proteção)

**Gasto sem aviso, acima do teto, refação em laço**
- **Gasto sem aviso:** a trava está no motor para todo provedor pago (`engine.py:513-533`; `gastos.autorizar`, `gastos.py:83-126`).
- **Acima do teto:** a reserva é gravada sob trava (`engine.py:452`) e o C9 manda barrar antes do envio.
- **Refação automática em laço:** `max_tentativas` fica entre 1 e 5 no motor (`engine.py:105-111`); a `transformar` fixa 2 na imagem e 1 no final.
- **Vídeo pago refeito sem o dono:** o final é conferente com `max_tentativas=1` (D17). Mesmo se refizesse, só refaria `final/montar` (montagem grátis), porque `tNNN/video` não está "depois" dele (`engine._downstream`, `engine.py:1150-1159`).

**Custo cobrado**
- **`output.cost` zero ou negativo:** `medido` exige > 0 (`engine.py:663`) e fica a reserva. Isso vale fora da retomada; na retomada, ver B3.
- **`output.cost` maior que a reserva:** fica como veio, com aviso (`engine.py:672-680`), e entra na trava.
- **Erro depois de pago:** a reserva fica com "pode ter sido cobrado" (`engine.py:609-611`, `_fail_attempt`).

**Cliques e trabalhos simultâneos**
- **Dois cliques em "refazer":** a API recusa com o trabalho na fila (`api.py:1836-1837`). Trava por trabalho (`locks.job_lock`) e `_runnable` não deixam rodar a etapa duas vezes.
- **Mesma entrada duas vezes:** são dois trabalhos, cada um com sua estimativa. O depósito por sha256 não duplica o arquivo.

**Simulado × real**
- **Simulado com cara de real:** o simulado queima "SIMULADO - sem IA" no quadro (`simulado.py:129-130`). A evidência herda o pior rótulo (`engine._upstream_evidence`, `_worst`). O lado a lado é rotulado pela evidência (C15). Não há queda silenciosa para simulado (`catalog.py:67-86`).
- **Rótulo sumindo no 1080×1920:** a tarja está nos pixels e sobrevive ao `concat` com escala (`ffmpeg.py:147-162`).
- **"Não medido" virando "aprovado":** `medido=False` liga o portão (`engine.py:759-763`) e fica fora do "aprovar todos" (`_left_out_reason`). A D18 trata falta de MediaPipe e indicador fraco como "não medido".

**Fonte e procedência**
- **Fonte de terceiros:** a receita recusa o que não é `proprio` (D3). O motor recusa referência em provedor externo (`engine.py:462-469`). A procedência barra arquivo que descende de referência, mesmo reenviado com os mesmos bytes (`procedencia.py:88-98, 262-285`).
- **Arquivo de outro projeto:** barrado em etapa local e no envio (`engine.py:473-484`). As referências são conferidas por projeto (`referencias.agrupar_por_papel`, `api.py:1189`).
- **`rosto` na `modelar`:** cai em "papéis inválidos" (`recipes.py:152-154`). `services.py:251-266` não muda: rosto não vira personagem (D2).

**Portão e envio**
- **`aprovar_quadro=false` / `aprovar_sozinho`:** recusados na receita, então valem para API, linha de comando e qualquer lote futuro, porque todos passam por `create_job` → `recipe.plan` (`engine.py:88`). Ver pendência 12 sobre os padrões.
- **Painel e API chamam o caminho real:** `POST /api/trabalhos` → `_criar_um` → `engine.create_job` (`api.py:1240-1260`), e o formulário é desenhado pelos campos da receita. O C17 e o `web/e2e` cobrem, com as ressalvas das pendências 4 e 5.
- **Arquivo de envio expira no meio do trabalho:** cada execução envia de novo dentro do `run` (D11), e a retomada herda o pedido já com as entradas. Um trabalho parado semanas no portão não quebra.
- **Provedor:** fora do ar (4xx = não cobrado; o resto, ver B4), lento ou fila cheia (prazo de 30 min mais retomada, ver B2 e B6), vídeo sem áudio (`conform` põe o som original), tamanho diferente (`concat` escala e completa as bordas).

---

## EVIDÊNCIA (o que foi lido)

SPEC-019 inteira; `PROTOCOLO.md` §2–§10; `CLAUDE.md`; R12; R13. Código lido:

| Arquivo | Trechos |
|---|---|
| `fabrica/engine.py` | 1–1478 inteiro: `_prepare` 445-550, `_fail_attempt` 577-616, `_store_result` 619-705, `_apply_verdict` 725-771, `_run_task` 794-861, `recover_*` 864-921, `redo_task` 1162-1199, `approve_*` 1236-1373, `_human_gate` 1300 |
| `fabrica/providers/base.py` | inteiro |
| `fabrica/providers/wavespeed.py` | inteiro |
| `bancada/endpoint_runpod.py` | inteiro |
| `fabrica/gastos.py` | inteiro |
| `fabrica/services.py` | inteiro |
| `fabrica/referencias.py` | inteiro |
| `fabrica/procedencia.py` | inteiro |
| `fabrica/recipes.py` | 1-300 |
| `fabrica/catalog.py` | inteiro |
| `fabrica/config.py` | inteiro |
| `fabrica/api.py` | 225-320, 1045-1070, 1090-1670, 1771-1864 |
| `fabrica/providers/opencv_local.py` | inteiro |
| `fabrica/media/rosto.py` | 1-140 |
| `fabrica/media/ffmpeg.py` | inteiro |
| `fabrica/padroes.py` | 80-380 |
| `fabrica/db.py` | trechos de Source, Task, Attempt, Referencia, `last_good_attempt` |
| `fabrica/providers/__init__.py` | inteiro |

Buscas (`grep`): `portao_humano|aprovar_quadro`; `referencias_por_papel`; `rotat|side_data|displaymatrix` (nenhum resultado em `fabrica/`); `_enviar_arquivo`; `veredito` em `web/src` (`Trabalho.tsx:840-843` mostra só `nota`, `limiar` e `motivo`); `externo` em `hf_spaces.py`.

Referências de linha da SPEC conferidas e certas (com ±2 linhas): `engine.py:462-469, 477-484, 672-680, 681-689, 818, 864-885`; `services.py:88-90, 251-266`; `recipes.py:152-154`; `opencv_local.py:70`; `base.py:131`; `wavespeed.py:186-187`; `config.py:66`; `rosto.py:29`; `pyproject.toml:24`; `Referencias.tsx:13`; `NovoTrabalho.tsx:179, 257`. `api.ts:351` está certo com ±2.

Não rodei nenhum comando de teste, nem rede, nem `.env`.

## MAIOR LACUNA

**A retomada do pedido pago (P1) está desenhada só para o caminho feliz** ("caiu na espera, herda o id, termina"). Faltam:
- a impressão do pedido (B2);
- os estados terminais e o 404 (B2);
- a transferência da reserva (B3);
- o estado "incerto" do POST (B4);
- a guarda do endereço do resultado (B6).

É exatamente onde se paga duas vezes ou se perde o que já foi pago, e é a parte mais nova do motor.

## PRÓXIMA AÇÃO

Uma revisão única da SPEC (2ª versão) com:
- uma subseção "Retomada: regras" na P1 (B2, B3, B4, B6), com testes nomeados no Portão 1;
- `portao_humano` + `gate_tipo` + `Cap.MOTION_CONTROL` em `_ETAPAS_DE_VIDEO` (B1);
- dependência de `base/fechada` em `base/conferir-rosto` (B5);
- rotação na P4 e no C11 (B7);
- as pendências 1, 3, 4, 5, 7, 11, 13 e 19 escritas nas partes.

Depois, juiz e time vermelho **novos** só sobre a revisão.

## CONFIANÇA

**Alta** em B1, B3, B5: o caminho está no código e a SPEC não fecha.

**Alta** em B2 e B4: o texto da P1 e do C7 é explícito e não cobre esses casos.

**Média** em B6: depende de quanto tempo o RunPod guarda o status dos endpoints públicos, e a SPEC admite que isso não foi medido.

**Média-alta** em B7: depende do formato do celular do dono, mas a rotação é o padrão de iPhone e de muitos Android.

O que ficou sem medir:
- a retenção real do `/status` do RunPod;
- se o Kling cobra por segundo arredondado para cima (pendência 10);
- se o `error` de `FAILED` do RunPod repete a URL de entrada;
- o comportamento do RunPod com saldo insuficiente (pendência 8).

Não li `hf_spaces.py` por inteiro (só os marcadores `externo`) nem `cli.py` por inteiro.

## NOTA

**72 / 100.** Desenho sólido e honesto, com boa reutilização do motor e boa parte dos ataques obrigatórios resistindo com prova no código. Os 7 bloqueadores são baratos de consertar no papel, mas três deles (B2, B3, B4) mexem diretamente em pagar duas vezes ou registrar a menos, e um (B1) deixa o vídeo pago rodar sem o dono olhar.
