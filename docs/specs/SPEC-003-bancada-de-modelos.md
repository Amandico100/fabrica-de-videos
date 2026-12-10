# SPEC-003 · Bancada de modelos: escolher o campeão medindo, não achando

**Estado:** revista depois dos pareceres de 64/100, 77/100 e 81/100; passos 1–2 da ordem de construção construídos; resto não · **Aberta em:** 2026-12-09 · **Nível:** CRÍTICO (mexe com dinheiro; pede time vermelho e aviso ao fundador antes de ligar qualquer placa)

Base de pesquisa: [R1](../pesquisa/R1-video-transformacao.md), [R3](../pesquisa/R3-gpu-custos.md). Preços e regras de cobrança desta página foram conferidos nas páginas oficiais em 2026-12-09.

## Resultado para o fundador

Abro o painel e vejo o **mesmo clipe** refeito por cada modelo candidato, lado a lado com o original, sem saber qual é qual. Dou nota. Depois de salvar, a tela revela os nomes e mostra, para cada modelo: nota média, tempo para gerar e **R$ por minuto de vídeo medido de verdade**. A fábrica passa a usar o melhor por padrão — ou diz com todas as letras "nenhum serve ainda" e o que faltou.

Hoje esses números são estimativa de pesquisa (R$ 1,09 a R$ 19,15 por minuto, 💭). Esta SPEC troca a estimativa por medida (📊).

## Orçamento: US$ 10 no total, gastos por último

O fundador tem **US$ 10** agora. A rodada inteira foi redesenhada para começar pelo que é gratuito e só tocar nos US$ 10 quando cada minuto pago for geração, não acerto.

| Degrau | Onde | Custo do bolso | O que entrega | Exige do fundador |
|---|---|---|---|---|
| 0 | Hugging Face, cota gratuita | US$ 0 | quadro-chave de cada clipe e o Wan2.2-Animate em 360×640 (só prova de encanamento e primeira impressão; **não entra na decisão**) | token gratuito |
| 1 | WaveSpeed, US$ 1 grátis para conta nova, sem cartão | US$ 0 | Wan2.2-Animate **e** SCAIL-2, modo troca, 480p: 25 s de vídeo no total (US$ 0,04 por segundo) | conta + chave |
| 2 | Modal, US$ 30 grátis **por mês** | US$ 0 | a nossa própria instalação (ComfyUI + pesos) rodando numa L40S de 48 GB: 11 a 15 h por mês (US$ 1,99/h só a placa → 15 h; a reserva usa o pessimista de US$ 2,60/h → 11,5 h; se CPU e memória forem cobradas à parte, ≈ US$ 2,4–2,6/h segundo o R3 — **não conferido**) | conta, **cartão cadastrado**, limite de gasto travado, token |
| 3 | Viggle, US$ 1 grátis | US$ 0 | **régua**: Viggle Remake, 768p, 100 s de vídeo (US$ 0,01 por segundo) | conta + chave |
| 4 (opcional) | RunPod, pré-pago | **até US$ 9** | medida na placa de produção (RTX 5090 a US$ 0,69/h, nuvem comunitária) e primeiro lote do projeto real | depósito de US$ 10, recarga automática desligada, chave |

Regras de dinheiro, todas obrigatórias:

- **Exposição máxima = US$ 10** (o depósito do degrau 4), ou ≈ US$ 10,35 com o IOF do cartão internacional (3,5%, 💭 conferir na fatura). Nos degraus 0 a 3 o pior caso é US$ 0, desde que o limite do Modal esteja travado (abaixo).
- **Duas travas independentes, nenhuma depende da outra:** (1) o teto da fábrica, `FABRICA_SPEND_CAP_USD`, um só para a instalação inteira e **acumulado**; (2) o limite do próprio serviço, configurado pelo fundador na conta dele (Workspace budget no Modal, saldo pré-pago no RunPod). Se a fábrica errar a conta, o serviço para; se o serviço não parar, a fábrica recusa.
- **Modal:** exige cartão cadastrado e cobra o que passar dos US$ 30. Por isso o Workspace budget é definido em US$ 30 **antes** do primeiro uso; ao atingir, o Modal para o que geraria cobrança (regra lida na documentação em 2026-12-09, ainda não exercitada). A fábrica confere o limite pela conta antes de rodar e se recusa a rodar sem ele.
- **RunPod:** crédito pré-pago, recarga automática desligada (conferida pelo fundador, passo escrito na tarefa dele). Com saldo zero o RunPod para tudo. É preciso ter saldo de 1 hora da placa para ligar (US$ 0,69; regra lida na documentação oficial em 2026-12-09, ainda não exercitada): o teto da fábrica é US$ 9.
- **Crédito grátis conta no acumulado.** A fábrica soma o **custo de tabela** de tudo, mesmo quando quem paga é o crédito grátis (do Modal, do WaveSpeed, do Viggle). Por isso cada linha de custo aparece em duas colunas: **"custo de tabela"** (o que entra no teto) e **"saiu do bolso"** (o que de fato saiu do cartão ou do depósito).
- **Quem ajusta o teto:** antes de cada degrau, o **fundador** muda `FABRICA_SPEND_CAP_USD` no `.env` para o valor que a tarefa dele em `TAREFAS-DO-AMANDUS.md` indica ("gasto acumulado + teto do degrau"). O Claude nunca altera o `.env`.
- **Câmbio:** R$ calculado a 5,70, sem o IOF do cartão (3,5%).
- **Nada guardado cobrando aluguel.** No RunPod não há volume: os pesos são baixados a cada sessão (cerca de 29 GB, uns 10 minutos). No Modal os pesos ficam num Volume, que é gratuito até 1 TiB.

A régua fechada cara (MiniMax H3 Max Recast no fal.ai: US$ 1,08 por clipe de 5 s e US$ 2,25 por 10 s; os 6 clipes dariam US$ 8,82) **fica para verba nova**. O Viggle Remake é a régua desta rodada.

## Régua de teste

Seis clipes com **duração fixa**, de fonte com direito de uso (`proprio`, `licenciado` ou `sintetico`; nunca `referencia`). Cada clipe guarda a URL e o texto da licença.

| # | Caso | Duração | Por que quebra modelo |
|---|---|---|---|
| 1 | Rosto de frente falando | 5 s | boca e identidade |
| 2 | Mãos cruzando o corpo e o rosto | 5 s | dedos, oclusão |
| 3 | Objeto na mão, mostrado à câmera | 5 s | objeto some ou derrete |
| 4 | Virada de cabeça até o perfil | 5 s | identidade de lado |
| 5 | Meio corpo andando | 10 s | pés, fundo, **emenda entre trechos** |
| 6 | Aproximação de câmera até close | 10 s | escala, nitidez, **emenda** |

Total: 40 s. Um clipe de 5 s cabe num trecho só do Wan (77 quadros ≈ 4,8 s); por isso a emenda só é avaliada nos clipes 5 e 6.

No degrau 1 o crédito gratuito paga 25 s: entram os clipes 1 e 4 (5 s cada) nos dois modelos, e sobram 5 s de folga. Os seis clipes completos por modelo rodam no degrau 2.

**Mesma entrada para todos:** o personagem é o Pablo; o quadro-chave de cada clipe é gerado uma vez (degrau 0), aprovado pelo fundador **antes** de qualquer placa ligar, e o mesmo arquivo serve a todos os modelos que aceitam quadro-chave, pelo parâmetro `quadro_chave_artifact` da `modelar` (item 6 de "O que muda no motor"). Modelo que só aceita a foto do personagem recebe a foto, e isso fica escrito na coluna "entrada" da tabela.

## Candidatos e configuração

| Modelo | Licença dos pesos | Onde roda nesta rodada | Papel |
|---|---|---|---|
| Wan2.2-Animate-14B, modo troca | Apache-2.0 | degraus 0, 1, 2 e 4 | candidato a campeão |
| SCAIL-2, modo troca | MIT | degraus 1, 2 e 4 | candidato a campeão |
| Viggle Remake (modo normal) | fechado, por API | degrau 3 | régua |

O degrau 4 (RunPod) é **opcional nesta rodada**: só acontece se os degraus 1–2 deixarem uma dúvida que só a placa de produção cheia responde (por exemplo, se o fluxo cabe nos 32 GB da 5090) ou se o fundador não abrir o Modal (ver "Regra de decisão").

A configuração de cada modelo é **travada antes da rodada** e gravada em cada linha de resultado. Valores de partida (da configuração de referência do R3; o que mudar na primeira sessão é registrado aqui antes da rodada valer):

| Modelo | Resolução | Quadros/s | Passos | Pesos | Acelerador |
|---|---|---|---|---|---|
| Wan2.2-Animate-14B | 480×832 e, no clipe 1, também 720×1280 (só no degrau 2) | 16 (a etapa "ajustar" devolve a taxa do original) | 6, CFG 1 | fp8 (conjunto ≈ 29 GB) | LoRA LightX2V |
| SCAIL-2 | 480×832 (704p no clipe 1, só no degrau 2) | o nativo do modelo | os do fluxo oficial | os do fluxo oficial | o do fluxo oficial |

As variantes maiores só rodam no degrau 2: no WaveSpeed, 720p custa US$ 0,08 por segundo, ou US$ 0,40 por clipe de 5 s, e estouraria o US$ 1 grátis do degrau 1.

Memória: o R3 traz duas informações que não batem (24–32 GB numa fonte, "48 GB na prática" em outra). Por isso o acerto é feito primeiro na L40S de 48 GB (degrau 2); a 5090 de 32 GB só entra depois, e a placa usada aparece em cada linha da tabela.

**Licença de cada peça do fluxo** (pesos, pré-processadores de pose e de máscara, nós do ComfyUI) listada antes da promoção: o R1 alerta para peças não comerciais e AGPL nesse caminho.

Fora desta rodada: JoyAI-Video-Edit (só tem servidor próprio, não cabe no ComfyUI), Viggle auto-hospedado (21 GB, lento na 5090), H3 Max Recast (verba nova).

## Sessão de placa

O contrato de provedor do motor só tem "rodar uma tentativa". Placa alugada precisa de mais: alguém liga, alguém desliga, e o tempo ligada custa dinheiro mesmo sem gerar nada. Esta seção define isso.

- **Quem liga e desliga:** só os comandos `fabrica placa ligar`, `fabrica placa desligar`, `fabrica placa estado` e `fabrica placa limpar` (e os botões equivalentes no painel). **O provedor nunca liga placa sozinho:** sem sessão aberta, a tentativa falha sem cobrança com a mensagem "ligue a placa".
- **Registro:** tabela nova `sessoes_de_placa` com id, serviço, placa, US$ por hora, início, fim, teto de minutos, id da máquina no serviço e custo.
- **O custo da sessão entra no teto.** Para ligar, o motor reserva "teto de minutos × US$ por hora" contra `FABRICA_SPEND_CAP_USD`, do mesmo jeito que reserva uma chamada paga. Sessão aberta conta pela reserva. Ao desligar, no RunPod (cobrança por relógio), troca a reserva pelo tempo real × preço. No Modal, a reserva usa US$ 2,60/h (o pessimista do R3: placa + CPU + memória) até o primeiro extrato confirmar o preço real, para a reserva nunca ficar abaixo do extrato; o custo real ao fechar é o consumo do aplicativo lido na conta do Modal (GPU + CPU + memória), porque o Modal cobra pelo tempo em que o contêiner está ativo, não pelo nosso relógio. Se a fábrica não conseguir ler, o fundador digita o valor do extrato no painel e a sessão fica marcada "custo digitado". Ao atingir o teto de minutos (padrão 30; quem cria a sessão pode pedir outro valor, e ele aparece no aviso de gasto antes de ligar), a fábrica não abre nova tentativa na sessão e a encerra: apaga a máquina no RunPod, despublica o aplicativo no Modal (lá não existe `stopAt`; a trava de fora é o limite da conta). Como isso entra na soma está no item 7 de "O que muda no motor".
- **Ordem obrigatória:** quadros-chave aprovados → `placa ligar` → gerar → `placa desligar`. Assim a placa não fica ligada esperando o fundador aprovar imagem.
- **Caminho normal: a fábrica apaga a máquina** ao fim da sessão (`DELETE /v2/pods/{id}`), não só para.
- **Rede de segurança no RunPod, se a fábrica morrer no meio:**
  1. `stopAt` na criação da máquina: data e hora em que o RunPod para a máquina por conta própria. A máquina é criada **sem disco persistente** (`volumeInGb = 0`), então parada não cobra disco.
  2. O programa principal da máquina roda dentro de um limite de tempo, com a política "encerrar a máquina quando o programa terminar" (`restarts.policy = NEVER`, `terminateOnExit = true`).
  3. **Limpeza:** todo início de sessão e o comando `fabrica placa limpar` apagam qualquer máquina com prefixo `fabrica-` que tenha sobrado, ligada ou parada.
- **Campos da API do RunPod** (`stopAt`, `restarts.policy`, `terminateOnExit`, regra de 1 hora de saldo): lidos na documentação oficial em 2026-12-09 (docs.runpod.io), **ainda não exercitados — o C8 é a prova**.
- **No Modal** não existe máquina para esquecer ligada: o serviço desliga sozinho depois de um tempo ocioso (60 s por padrão) e cada chamada tem prazo máximo. "Ligar" e "desligar" ali significam publicar e despublicar o aplicativo; o registro de sessão é o mesmo.
- **Conferência no fim:** `placa desligar` consulta a API do serviço e só dá a sessão por encerrada quando não existe mais nenhuma máquina com o prefixo `fabrica-`.
- **Acesso:** o endereço público da máquina pode ser alcançado por qualquer um que o conheça, e o ComfyUI não tem senha. Na máquina, o ComfyUI escuta só por dentro e o que fica exposto é uma porta com senha sorteada por sessão. A senha entra na limpeza de texto de erro (`scrub`); as chaves dos serviços já estão lá (item 5 de "O que muda no motor").

## Custo medido (dois números, nenhum deles é a reserva)

Em provedor pago por chamada, o motor guarda o **maior** entre a estimativa e o custo informado — bom para o teto, ruim para medir. Na bancada vale outra conta:

- **Só geração** = segundos de placa da tentativa × US$ por hora da sessão, gravados em `cost_basis` (`segundos_de_placa`, `usd_por_hora`, `placa`, `usd_rateado`), só para informação. Esse provedor não é "pago por chamada" (`metered = False`): o dinheiro dele entra no teto pela sessão, nunca pela tentativa.
- **Completo** = custo da sessão inteira (ligar, baixar pesos, carregar, ociosidade) ÷ minutos de vídeo gerados nela.

A tela mostra os dois. O R$/minuto oficial da fábrica é o **completo**. Toda linha de custo traz também as colunas "custo de tabela" e "saiu do bolso" (ver Orçamento).

Para WaveSpeed e Viggle (pagos por chamada), o custo é o da tabela de preço do serviço, e a tela diz "preço de tabela", não "medido".

## O que muda no motor (cada item com teste)

1. Sessões de placa: tabela, comandos (incluindo `placa limpar`), reserva no teto, apagar a máquina no fim, conferência no fim. Teste: sessão que atinge o teto de minutos não abre nova tentativa e é encerrada (RunPod: máquina apagada; Modal: aplicativo despublicado). No RunPod, `stopAt` = início + teto de minutos. O preço de reserva do Modal fica no catálogo (US$ por hora da linha `comfy-*` no Modal); depois do primeiro extrato o Claude atualiza esse número, que só sobe: nunca fica abaixo do que o extrato mostrou.
2. Tipo de custo `placa` no catálogo, ao lado de `pago`: o motor exige sessão aberta em vez de reserva por tentativa.
3. **FEITO — Direitos de uso:** o motor recusa, sem cobrança e com mensagem em português, provedor `externo` em fonte `referencia` (`engine._prepare`, bloco da trava de direitos: fonte `Rights.REFERENCE` + provedor `externo` → recusa). `externo = True` já declarado em `FalWan22Animate` e `FalH3MaxRecast` (`fabrica/providers/fal_ai.py`) e em `HfFluxKleinKeyframe` e `HfWan22Animate` (`fabrica/providers/hf_spaces.py`). Teste: `test_video_de_terceiros_nao_sai_da_maquina` em `tests/test_servicos_por_chamada.py`.
4. Tabela `avaliacoes` (trabalho, tomada, notas de 0 a 10, quem avaliou, data).
5. **FEITO — Chaves novas:** `wavespeed_api_key`, `viggle_api_key`, `modal_token_id`, `modal_token_secret` e `runpod_api_key` em `SECRET_FIELDS` (`fabrica/config.py`), daí na limpeza de texto (`scrub`) e em `/api/saude` (só presença). Teste de vazamento: `test_chaves_novas_nao_vazam`. Falta só a senha da porta da sessão, que entra com o item 1.
6. **Mesmo quadro-chave para todos.** Hoje, com `referencia_artifact`, a `modelar` cria por tomada `quadro0` e `quadro-chave` (este com portão, `aprovar_quadro`, padrão sim), e a troca usa a saída do quadro-chave (`recipes._plan_modelar`, bloco "com personagem"). Novo parâmetro opcional `quadro_chave_artifact` (id de artefato): quando presente, a tomada não tem `quadro0`, e a etapa `quadro-chave` não gera nada — devolve esse arquivo, custo 0 — e nasce sem portão, porque a aprovação já aconteceu no trabalho de origem. Vale para trabalho de uma tomada só; com mais de uma, `create_job` recusa com mensagem em português.
   - **Quem executa o repasse é um provedor do catálogo:** linha nova `repasse-quadro` (capacidade `image.keyframe`, provedor `repasse`, custo `cpu-local`, estado `bancada`). A receita não escolhe provedor (o `TaskSpec` não tem esse campo): quem cria o trabalho (API, linha de comando, bancada) passa `provider_overrides = {"image.keyframe": "repasse-quadro"}` junto com o parâmetro, e `create_job` recusa um sem o outro, com mensagem em português.
   - **Evidência herdada:** o motor (em `engine._prepare`) procura as tentativas concluídas cujo `outputs` contém o id do artefato; com mais de uma, vale o pior rótulo (simulado > externo > generativo > montagem, a mesma ordem de `engine._worst`); com nenhuma, `externo`. O resultado vai no `RunContext`, e o `repasse` só o copia para a tentativa. O `repasse` copia o arquivo para a pasta da tentativa; nunca devolve o caminho do depósito (`artifacts.put_file(..., move=True)` apagaria o quadro-chave aprovado).
   - **Exceção única à trava "arquivo idêntico à entrada":** o `repasse` devolve o mesmo arquivo que recebeu (mesmo id no depósito), o que `engine._store_result` recusaria num provedor `generativo`. Ele se declara no provedor (`repasse = True`, custo 0) e só para ele a trava não vale; o rótulo vem do motor (evidência herdada), nunca do provedor. Teste: qualquer outro provedor `generativo` que devolva a entrada continua recusado.
   - **Degrau 0 termina limpo:** parâmetro `so_quadro_chave` na `modelar` — o plano vai só até o quadro-chave (`recortar` → `quadro0` → `quadro-chave`, sem `transformar` nem montagem), e o trabalho conclui com o quadro aprovado como saída.
   - Testes: com `quadro_chave_artifact`, nenhum `quadro0`, custo 0, evidência herdada (pior rótulo; `externo` sem origem), a troca roda sem parar no portão, e `create_job` recusa sem o `provider_overrides`. Com `so_quadro_chave`, o plano não tem etapa de vídeo, o trabalho termina `concluido` depois da aprovação e nenhum provedor de `video.replace_character` é consultado.
7. **Uma fonte só para o dinheiro de placa.** `gasto_pago_usd` (`fabrica/gastos.py`) passa a somar (a) as tentativas dos provedores pagos por chamada, como hoje, + (b) as sessões de placa (a reserva, enquanto aberta; ao fechar, o custo real: segundos × preço no RunPod, consumo lido ou digitado no Modal — ver "Sessão de placa"). As tentativas do `comfy` dentro de uma sessão registram o custo rateado só para informação (`cost_basis`), com `metered = False`, e **não** entram na soma: a sessão é a única fonte. Teste: sessão com 3 tentativas conta uma vez só.

O resto — portão, refazer um trecho, painel de trabalho — não muda. Das receitas, só a `modelar` muda (item 6). A bancada gera o quadro-chave uma vez por clipe (trabalho com `so_quadro_chave` e portão, degrau 0) e cria os trabalhos de cada modelo com `quadro_chave_artifact`. Como nenhum candidato é campeão ainda, todo trabalho da bancada escolhe o modelo por `provider_overrides`.

## Provedores novos

| Provedor | Capacidade | Custo no catálogo | Serviço |
|---|---|---|---|
| `wavespeed-wan22-animate`, `wavespeed-scail2` | `video.replace_character` | `pago` | WaveSpeed, por chamada |
| `viggle-remake` | `video.replace_character` | `pago` | Viggle, por chamada |
| `comfy-wan22-animate`, `comfy-scail2` | `video.replace_character` | `placa` | ComfyUI numa sessão de placa (Modal ou RunPod), um arquivo de fluxo por modelo |
| `repasse-quadro` | `image.keyframe` | `cpu-local` | nenhum: devolve o quadro-chave já aprovado (item 6) |

Todos entram como `candidato`, menos o `repasse-quadro` (`bancada`). **FEITO:** `fabrica/providers/wavespeed.py` e `fabrica/providers/viggle.py`, com linhas no catálogo e testados sem rede em `tests/test_servicos_por_chamada.py`. Um ComfyUI falso, que só existe dentro dos testes, permite construir e testar o provedor `comfy` sem placa.

## Tela "Bancada" e avaliação

- Grade clipe × modelo com player e comparação com o original.
- **Às cegas:** os modelos aparecem como A, B, C, em ordem sorteada por clipe, até a nota ser salva.
- Notas de 0 a 10 por célula: rosto, mãos, boca, fundo; emenda só nos clipes 5 e 6; **objeto** (o objeto continua inteiro e na mão) só no clipe 3. Nota do modelo = média de tudo.
- Limitação declarada: uma amostra por célula mede qualidade, não taxa de acerto. Taxa de acerto é assunto da SPEC-008.
- Limitação declarada: a avaliação às cegas **não esconde o Viggle**, que sai sempre em 768p e se denuncia pela resolução.

## Regra de decisão

- **Campeão** = modelo aberto com nota média ≥ 7,0 **e** nota de rosto ≥ 6 nos seis clipes. Empate (diferença menor que 0,5): ganha o menor R$/minuto completo.
- Se nenhum atingir, o resultado válido é **"sem campeão"**, com o item que derrubou cada um e, se houver chave do Viggle, a distância de cada um para a régua. **Sem chave do Viggle não há "distância para a régua"**: vale só o limite absoluto das notas acima. Nada é promovido.
- **Sem o degrau 2 (Modal)**, a rodada completa (os seis clipes por modelo) pode ser feita no RunPod com os US$ 10 (teto de gasto US$ 9), desde que a estimativa de horas caiba, e sempre com aviso ao fundador antes de qualquer cobrança. Conta 💭: esta SPEC não traz tempo de geração por clipe e o degrau 1 (WaveSpeed, por chamada) não mede tempo de placa; por isso a conta usa o R3, cenário esperado na 5090 (57 min de placa por minuto de vídeo, já com retentativas e ociosidade): 40 s × 2 modelos ≈ 1,33 min de vídeo → ≈ 76 min, + ligar e baixar pesos (≈ 10 min por sessão × 2) ≈ 1,6 h × US$ 0,69 ≈ **US$ 1,10**, + C8 (≈ US$ 0,15). No pessimista do R3 (R$ 19,15/min ≈ US$ 3,36/min) ≈ US$ 4,60. Cabe nos US$ 9; o primeiro clipe depois do C8 confere a conta, e se o tempo medido indicar que os seis não cabem, a rodada para ali. Se não couber, ou sem depósito: "sem campeão — falta a rodada completa", e o que se publica é só a comparação parcial do degrau 1 (clipes 1 e 4), com esse rótulo.
- **Qual linha é promovida:** a linha `comfy-*` do modelo, que foi a medida nos seis clipes. As linhas `hf-*` e `wavespeed-*` do mesmo modelo continuam `candidato`: são outro caminho de entrega, com outro preço.
- A promoção muda `estado: campeao` em `catalogo/modelos.yaml`, com os números registrados nesta SPEC, incluindo **em qual placa** o R$/minuto foi medido (L40S ou 5090); o número vale só para essa placa até nova medição. Com campeão do tipo `placa` e sem placa ligada, o trabalho falha sem cobrança com a instrução de ligar; nunca liga sozinho.

## Aceite

| # | Prova | Como se mede |
|---|---|---|
| C1 | Régua pronta e com direito de uso | 6 clipes com a duração da tabela, direitos ≠ `referencia`, URL e licença gravadas. Teste automático: provedor `externo` recusa fonte `referencia` com mensagem em português |
| C2 | Cada candidato aberto gerou os 6 clipes dentro do motor | 2 modelos × 6 tentativas `generativo`, cada saída com a duração do original (± 0,2 s), a resolução pedida e não idêntica à entrada. Régua Viggle: obrigatória só se houver chave |
| C3 | O dinheiro registrado bate com a conta do serviço | soma das sessões e das chamadas pagas contra o extrato de cada serviço, com a diferença registrada. RunPod e serviços por chamada: erro < 10%. Modal: o custo real é o consumo lido na conta (ou "custo digitado"), e o C3 exige só que a nossa reserva nunca fique **abaixo** do extrato |
| C4 | Nada fica ligado nem cobrando | ao fim de cada sessão: nenhuma máquina `fabrica-` ligada; máquina parada que sobrou é apagada por `fabrica placa limpar` e a listagem volta vazia; nenhum volume no RunPod; aplicativo do Modal despublicado |
| C5 | Dois números de custo por modelo e placa | tabela 📊: só geração e completo, em R$/minuto, com a placa e a resolução de cada linha |
| C6 | Decisão registrada pela regra | campeão ou "sem campeão", com notas às cegas, números e a lista de licenças de cada peça do fluxo |
| C7 | Testes sem rede cobrem os provedores novos | cada um: custo = segundos × preço; recusa sem chave ou sem teto, sem cobrança; prazo por chamada; falha no meio mantém a reserva (no `comfy`, a reserva da sessão); sessão que atinge o teto de minutos não abre nova tentativa e é encerrada; `comfy` nunca liga placa; o ComfyUI falso não existe fora de `tests/` |
| C8 | A placa desliga sozinha se a fábrica cair | no RunPod: ligo com teto de 10 minutos, mato a fábrica; pela API, nenhuma máquina `fabrica-` ligada depois do prazo; máquina parada que sobrou é apagada por `fabrica placa limpar` e a listagem volta vazia. Prova os campos lidos na documentação. Custo ≈ US$ 0,15. É o **primeiro** gasto do degrau 4: sem C8, nada mais roda lá |
| C9 | Limite do Modal travado | a fábrica lê o limite da conta e se recusa a rodar se não houver, ou se o limite mensal for maior que US$ 30 |
| C10 | Gasto do bolso dentro do orçamento | coluna "saiu do bolso": extrato do RunPod ≤ US$ 9; demais serviços US$ 0. Coluna "custo de tabela" ≤ `FABRICA_SPEND_CAP_USD` |
| C11 | Mesmo quadro-chave para todos os modelos | testes automáticos do item 6: trabalho com `quadro_chave_artifact` (via `repasse-quadro`) não cria `quadro0`, o quadro-chave custa 0, herda o pior rótulo das tentativas de origem (`externo` sem nenhuma), passa pela exceção do `repasse` à trava de arquivo idêntico (e outro provedor `generativo` devolvendo a entrada continua recusado) e a troca roda sem parar no portão; trabalho com `so_quadro_chave` não tem etapa de vídeo, termina `concluido` e não consulta provedor de vídeo; na rodada, todas as células de um clipe usam o mesmo arquivo (mesmo id) |
| C12 | Placa conta uma vez só no teto | teste automático: sessão com 3 tentativas `comfy` soma no `gasto_pago_usd` exatamente o custo da sessão (reserva enquanto aberta, tempo real depois de fechada) |

## Riscos

- **O limite do Modal pode não ser legível por API.** Nesse caso C9 vira conferência manual do fundador, com foto da tela, antes do primeiro uso — e o teto acumulado da fábrica (`FABRICA_SPEND_CAP_USD`) continua valendo como trava independente.
- **Fluxo do ComfyUI que funciona na L40S pode não caber na 5090** (32 GB). Por isso o degrau 4 começa por um clipe só, depois do C8.
- **RTX 5090 indisponível na nuvem comunitária do RunPod.** Plano B: outra placa da lista do R3, com o preço e o nome dela em cada linha da tabela; se nenhuma servir dentro do teto, o degrau 4 é adiado (ele é opcional).
- **Nenhum modelo aberto atinge a nota.** Resultado válido ("sem campeão"); a saída é testar o próximo candidato ou ajustar a configuração, com verba nova.
- **Licença do banco de vídeos** (Mixkit): "permite modificação" não foi conferido para troca de pessoa por IA nem para envio a serviço externo. Até conferir, a régua usa clipes `sintetico` e os clipes próprios do fundador; o Mixkit só entra depois de a licença ser lida e citada.
- **O Viggle pode trocar o fundo.** A documentação não diz se mantém o cenário original. Se trocar, serve de régua para pessoa e movimento, não para fundo, e isso fica escrito na tabela.
- **Crédito gratuito pode mudar de regra.** Os valores são de 2026-12-09. Se um degrau gratuito sumir, a rodada pula para o próximo, sem passar do orçamento.

## Ordem de construção

Passos 1 a 5 não dependem de chave nem de dinheiro.

1. **FEITO** — Trava de direitos de uso para provedor externo, valendo já para fal e Hugging Face (`engine._prepare`, bloco da trava de direitos).
2. **FEITO** — Provedores WaveSpeed e Viggle e chaves novas, testados sem rede (`tests/test_servicos_por_chamada.py`).
3. Sessão de placa: tabela, comandos (com `placa limpar`), reserva no teto, soma única em `gasto_pago_usd` (C12); provedor `comfy` contra o ComfyUI falso.
4. Parâmetros `quadro_chave_artifact` e `so_quadro_chave` na `modelar`, provedor `repasse` (C11); tabela de avaliações e tela "Bancada" com dados simulados, às cegas.
5. Aplicativo do Modal (ComfyUI + pesos num Volume) e arquivo de fluxo de cada modelo, escritos.
6. Degrau 0 e 1: quadros-chave, depois os dois modelos abertos no WaveSpeed (precisa das chaves gratuitas).
7. Degrau 2: acerto do fluxo no Modal; os 6 clipes por modelo.
8. Degrau 3: régua Viggle.
9. Degrau 4, **só se os degraus 1–2 deixarem dúvida ou sem Modal**: C8, depois um clipe, depois a medida na 5090 e o primeiro lote do projeto real.

## Histórico de julgamento

| Data | Nota | O que mudou depois |
|---|---|---|
| 2026-12-09 | 64/100 | Orçamento refeito (US$ 10, gratuito primeiro); duração fixa por clipe; seção "Sessão de placa" com desligamento conferido na documentação; dois números de custo separados da reserva; sem volume pago; regra de decisão com "sem campeão"; configuração por modelo; C8 a C10; trava de direitos; avaliação às cegas; ordem de construção |
| 2026-12-09 | 77/100 | Ver parecer abaixo |
| 2026-12-09 | 81/100 | Ver segundo parecer abaixo |

## Parecer do juiz independente (2026-12-09)

Nota recebida: **77/100**. Bloqueadores e como foram resolvidos nesta revisão:

- Estado desatualizado → cabeçalho, "O que muda no motor" e "Ordem de construção" marcam o que já existe, com arquivo e nome da função.
- Dois tetos para o Modal → sobra um teto da fábrica (acumulado) + o limite do próprio serviço, duas travas independentes; colunas "custo de tabela" e "saiu do bolso"; o fundador ajusta o `.env`.
- Sessão de placa fora da soma do teto → `gasto_pago_usd` soma sessões; tentativas `comfy` não entram (C12).
- Desligamento incerto → a fábrica apaga a máquina; `stopAt` + disco zero como rede; `placa limpar`; campos da API marcados como lidos e não exercitados (C4, C8).
- Regra de decisão incompleta → linha `comfy-*` promovida; sem Modal, "sem campeão — falta a rodada completa"; sem Viggle, só o limite absoluto.
- "Mesma entrada" sem mecanismo → `quadro_chave_artifact` na `modelar` (C11).
- Menores → 720p só no degrau 2; nota "objeto"; Viggle não fica às cegas; risco da 5090; degrau 4 opcional.

## Segundo parecer (2026-12-09)

Nota recebida: **81/100**. Bloqueadores e como foram resolvidos:

- Custo real do Modal não é o nosso relógio → reserva por relógio, custo real = consumo lido na conta (ou "custo digitado"); C3 com erro < 10% só no RunPod e, no Modal, reserva nunca abaixo do extrato; preço da L40S com CPU e memória marcado "não conferido"; parada do Workspace budget marcada "lida, não exercitada".
- `quadro_chave_artifact` incompleto → provedor `repasse-quadro` no catálogo, escolhido por `provider_overrides`; regra de evidência herdada (pior rótulo, `externo` sem origem); `so_quadro_chave` fecha o degrau 0 sem etapa de vídeo (C11).
- Sem Modal não havia saída → rodada completa no RunPod se a conta 💭 de horas couber nos US$ 9, com aviso antes; senão "sem campeão".
- Menores → citações por nome de função em vez de número de linha; "reserva da sessão" no C7; bancada por `provider_overrides`; Wan 360×640 fora da decisão; placa registrada na promoção; IOF na exposição máxima.

**Terceiro parecer (2026-12-09): 84/100, reprovada por dois pontos.**
- Reserva do Modal podia ficar abaixo do extrato e nada encerrava a sessão no teto de minutos → reserva a US$ 2,60/h até o primeiro extrato; no teto de minutos a fábrica para de abrir tentativas e encerra a sessão ("Sessão de placa").
- O repasse do quadro-chave esbarrava na trava "arquivo idêntico à entrada" → exceção única e declarada (`repasse = True`), com teste de que os demais continuam recusados (item 6 e C11).
- Menores aplicados: C9 "limite mensal"; origem do teto de minutos.

**Quarto parecer (2026-12-09): 89/100, sem bloqueador.** Os dois pontos foram dados como resolvidos. O juiz escreveu que duas melhorias de uma linha bastavam para passar de 90; as quatro que ele listou foram aplicadas nesta revisão (teste do encerramento no teto de minutos; o `repasse` copia o arquivo e nunca devolve o caminho do depósito; onde mora o preço de reserva do Modal; `stopAt` ligado ao teto e horas do degrau 2 alinhadas). Esta última revisão não foi rejulgada: a nota registrada continua 89.
