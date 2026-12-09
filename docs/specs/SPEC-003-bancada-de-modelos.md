# SPEC-003 · Bancada de modelos: escolher o campeão medindo, não achando

**Estado:** reescrita depois do primeiro parecer (64/100) e do orçamento de US$ 10; não implementada · **Aberta em:** 2026-12-09 · **Nível:** CRÍTICO (mexe com dinheiro; pede time vermelho e aviso ao fundador antes de ligar qualquer placa)

Base de pesquisa: [R1](../pesquisa/R1-video-transformacao.md), [R3](../pesquisa/R3-gpu-custos.md). Preços e regras de cobrança desta página foram conferidos nas páginas oficiais em 2026-12-09.

## Resultado para o fundador

Abro o painel e vejo o **mesmo clipe** refeito por cada modelo candidato, lado a lado com o original, sem saber qual é qual. Dou nota. Depois de salvar, a tela revela os nomes e mostra, para cada modelo: nota média, tempo para gerar e **R$ por minuto de vídeo medido de verdade**. A fábrica passa a usar o melhor por padrão — ou diz com todas as letras "nenhum serve ainda" e o que faltou.

Hoje esses números são estimativa de pesquisa (R$ 1,09 a R$ 19,15 por minuto, 💭). Esta SPEC troca a estimativa por medida (📊).

## Orçamento: US$ 10 no total, gastos por último

O fundador tem **US$ 10** agora. A rodada inteira foi redesenhada para começar pelo que é gratuito e só tocar nos US$ 10 quando cada minuto pago for geração, não acerto.

| Degrau | Onde | Custo do bolso | O que entrega | Exige do fundador |
|---|---|---|---|---|
| 0 | Hugging Face, cota gratuita | US$ 0 | quadro-chave de cada clipe e o Wan2.2-Animate em 360×640 | token gratuito |
| 1 | WaveSpeed, US$ 1 grátis para conta nova, sem cartão | US$ 0 | Wan2.2-Animate **e** SCAIL-2, modo troca, 480p: 25 s de vídeo no total (US$ 0,04 por segundo) | conta + chave |
| 2 | Modal, US$ 30 grátis **por mês** | US$ 0 | a nossa própria instalação (ComfyUI + pesos) rodando numa L40S de 48 GB: cerca de 15 h por mês (US$ 1,99/h) | conta, **cartão cadastrado**, limite de gasto travado, token |
| 3 | Viggle, US$ 1 grátis | US$ 0 | **régua**: Viggle Remake, 768p, 100 s de vídeo (US$ 0,01 por segundo) | conta + chave |
| 4 | RunPod, pré-pago | **até US$ 9** | medida na placa de produção (RTX 5090 a US$ 0,69/h, nuvem comunitária) e primeiro lote do projeto real | depósito de US$ 10, recarga automática desligada, chave |

Regras de dinheiro, todas obrigatórias:

- **Exposição máxima = US$ 10** (o depósito do degrau 4). Nos degraus 0 a 3 o pior caso é US$ 0, desde que o limite do Modal esteja travado (abaixo).
- **Modal:** exige cartão cadastrado e cobra o que passar dos US$ 30. Por isso o "Workspace budget" é definido em US$ 30 **antes** do primeiro uso; ao atingir, o Modal para o que geraria cobrança. A fábrica confere o limite pela conta antes de rodar e se recusa a rodar sem ele. Além disso, a fábrica tem o próprio teto mensal para o Modal (US$ 25), abaixo do crédito.
- **RunPod:** crédito pré-pago, recarga automática desligada (conferida pelo fundador, passo escrito na tarefa dele). Com saldo zero o RunPod para tudo. É preciso ter saldo de 1 hora da placa para ligar (US$ 0,69): o teto da fábrica é US$ 9.
- **Teto do motor:** `FABRICA_SPEND_CAP_USD` é um só para a instalação inteira e acumulado. Antes de cada degrau pago ele é ajustado para "gasto acumulado + teto do degrau". Crédito gratuito também conta no teto (é dinheiro que acaba).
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

**Mesma entrada para todos:** o personagem é o Pablo; o quadro-chave de cada clipe é gerado uma vez (degrau 0), aprovado pelo fundador **antes** de qualquer placa ligar, e o mesmo arquivo serve a todos os modelos que aceitam quadro-chave. Modelo que só aceita a foto do personagem recebe a foto, e isso fica escrito na coluna "entrada" da tabela.

## Candidatos e configuração

| Modelo | Licença dos pesos | Onde roda nesta rodada | Papel |
|---|---|---|---|
| Wan2.2-Animate-14B, modo troca | Apache-2.0 | degraus 0, 1, 2 e 4 | candidato a campeão |
| SCAIL-2, modo troca | MIT | degraus 1, 2 e 4 | candidato a campeão |
| Viggle Remake (modo normal) | fechado, por API | degrau 3 | régua |

A configuração de cada modelo é **travada antes da rodada** e gravada em cada linha de resultado. Valores de partida (da configuração de referência do R3; o que mudar na primeira sessão é registrado aqui antes da rodada valer):

| Modelo | Resolução | Quadros/s | Passos | Pesos | Acelerador |
|---|---|---|---|---|---|
| Wan2.2-Animate-14B | 480×832 e, no clipe 1, também 720×1280 | 16 (a etapa "ajustar" devolve a taxa do original) | 6, CFG 1 | fp8 (conjunto ≈ 29 GB) | LoRA LightX2V |
| SCAIL-2 | 480×832 (704p no clipe 1) | o nativo do modelo | os do fluxo oficial | os do fluxo oficial | o do fluxo oficial |

Memória: o R3 traz duas informações que não batem (24–32 GB numa fonte, "48 GB na prática" em outra). Por isso o acerto é feito primeiro na L40S de 48 GB (degrau 2); a 5090 de 32 GB só entra depois, e a placa usada aparece em cada linha da tabela.

**Licença de cada peça do fluxo** (pesos, pré-processadores de pose e de máscara, nós do ComfyUI) listada antes da promoção: o R1 alerta para peças não comerciais e AGPL nesse caminho.

Fora desta rodada: JoyAI-Video-Edit (só tem servidor próprio, não cabe no ComfyUI), Viggle auto-hospedado (21 GB, lento na 5090), H3 Max Recast (verba nova).

## Sessão de placa

O contrato de provedor do motor só tem "rodar uma tentativa". Placa alugada precisa de mais: alguém liga, alguém desliga, e o tempo ligada custa dinheiro mesmo sem gerar nada. Esta seção define isso.

- **Quem liga e desliga:** só os comandos `fabrica placa ligar`, `fabrica placa desligar` e `fabrica placa estado` (e os botões equivalentes no painel). **O provedor nunca liga placa sozinho:** sem sessão aberta, a tentativa falha sem cobrança com a mensagem "ligue a placa".
- **Registro:** tabela nova `sessoes_de_placa` com id, serviço, placa, US$ por hora, início, fim, teto de minutos, id da máquina no serviço e custo.
- **O custo da sessão entra no teto.** Para ligar, o motor reserva "teto de minutos × US$ por hora" contra `FABRICA_SPEND_CAP_USD`, do mesmo jeito que reserva uma chamada paga. Ao desligar, troca a reserva pelo tempo real. Sessão aberta conta pela reserva.
- **Ordem obrigatória:** quadros-chave aprovados → `placa ligar` → gerar → `placa desligar`. Assim a placa não fica ligada esperando o fundador aprovar imagem.
- **Desligamento sozinho, duas travas independentes no RunPod** (conferidas na documentação):
  1. `stopAt` na criação da máquina: data e hora em que o RunPod para a máquina por conta própria. Sem volume, máquina parada não cobra nada.
  2. O programa principal da máquina roda dentro de um limite de tempo, com a política "encerrar a máquina quando o programa terminar" (`restarts.policy = NEVER`, `terminateOnExit = true`). Quando o limite estoura, a máquina some.
- **No Modal** não existe máquina para esquecer ligada: o serviço desliga sozinho depois de um tempo ocioso (60 s por padrão) e cada chamada tem prazo máximo. "Ligar" e "desligar" ali significam publicar e despublicar o aplicativo; o registro de sessão é o mesmo.
- **Conferência no fim:** `placa desligar` consulta a API do serviço e só dá a sessão por encerrada quando não existe mais nenhuma máquina com o prefixo `fabrica-`.
- **Acesso:** o endereço público da máquina pode ser alcançado por qualquer um que o conheça, e o ComfyUI não tem senha. Na máquina, o ComfyUI escuta só por dentro e o que fica exposto é uma porta com senha sorteada por sessão. A senha e a chave do serviço entram em `Settings` e na limpeza de texto de erro (`scrub`).

## Custo medido (dois números, nenhum deles é a reserva)

Em provedor pago por chamada, o motor guarda o **maior** entre a estimativa e o custo informado — bom para o teto, ruim para medir. Na bancada vale outra conta:

- **Só geração** = segundos de placa da tentativa × US$ por hora da sessão, gravados em `cost_basis` (`segundos_de_placa`, `usd_por_hora`, `placa`). É o `cost_usd` da tentativa de um provedor de placa. Esse provedor não é "pago por chamada" (`metered`): o dinheiro dele entra no teto pela sessão, não pela tentativa, para não contar duas vezes.
- **Completo** = custo da sessão inteira (ligar, baixar pesos, carregar, ociosidade) ÷ minutos de vídeo gerados nela.

A tela mostra os dois. O R$/minuto oficial da fábrica é o **completo**.

Para WaveSpeed e Viggle (pagos por chamada), o custo é o da tabela de preço do serviço, e a tela diz "preço de tabela", não "medido".

## O que muda no motor (cada item com teste)

1. Sessões de placa: tabela, comandos, reserva no teto, conferência no fim.
2. Tipo de custo `placa` no catálogo, ao lado de `pago`: o motor exige sessão aberta em vez de reserva por tentativa.
3. **Direitos de uso:** provedor que manda mídia para fora da máquina se declara `externo`; o motor recusa, sem cobrança e com mensagem em português, qualquer trabalho cuja fonte seja `referencia`. Vale também para os provedores que já existem (Hugging Face, fal).
4. Tabela `avaliacoes` (trabalho, tomada, cinco notas de 0 a 10, quem avaliou, data).
5. `RUNPOD_API_KEY`, `MODAL_TOKEN_ID`, `MODAL_TOKEN_SECRET`, `WAVESPEED_API_KEY` e `VIGGLE_API_KEY` em `Settings`, na limpeza de texto de erro e em `/api/saude` (só presença).

O resto — receitas, portão, refazer um trecho, painel de trabalho — não muda.

## Provedores novos

| Provedor | Capacidade | Custo no catálogo | Serviço |
|---|---|---|---|
| `wavespeed-wan22-animate`, `wavespeed-scail2` | `video.replace_character` | `pago` | WaveSpeed, por chamada |
| `viggle-remake` | `video.replace_character` | `pago` | Viggle, por chamada |
| `comfy-wan22-animate`, `comfy-scail2` | `video.replace_character` | `placa` | ComfyUI numa sessão de placa (Modal ou RunPod), um arquivo de fluxo por modelo |

Todos entram como `candidato`. Um ComfyUI falso, que só existe dentro dos testes, permite construir e testar o provedor `comfy` sem placa.

## Tela "Bancada" e avaliação

- Grade clipe × modelo com player e comparação com o original.
- **Às cegas:** os modelos aparecem como A, B, C, em ordem sorteada por clipe, até a nota ser salva.
- Cinco notas de 0 a 10 por célula: rosto, mãos, boca, fundo, emenda (emenda só nos clipes 5 e 6). Nota do modelo = média de tudo.
- Limitação declarada: uma amostra por célula mede qualidade, não taxa de acerto. Taxa de acerto é assunto da SPEC-008.

## Regra de decisão

- **Campeão** = modelo aberto com nota média ≥ 7,0 **e** nota de rosto ≥ 6 nos seis clipes. Empate (diferença menor que 0,5): ganha o menor R$/minuto completo.
- Se nenhum atingir, o resultado válido é **"sem campeão"**, com a distância de cada um para a régua e o item que derrubou. Nada é promovido.
- A promoção muda `estado: campeao` em `catalogo/modelos.yaml`, com os números registrados nesta SPEC. Com campeão do tipo `placa` e sem placa ligada, o trabalho falha sem cobrança com a instrução de ligar; nunca liga sozinho.

## Aceite

| # | Prova | Como se mede |
|---|---|---|
| C1 | Régua pronta e com direito de uso | 6 clipes com a duração da tabela, direitos ≠ `referencia`, URL e licença gravadas. Teste automático: provedor `externo` recusa fonte `referencia` com mensagem em português |
| C2 | Cada candidato aberto gerou os 6 clipes dentro do motor | 2 modelos × 6 tentativas `generativo`, cada saída com a duração do original (± 0,2 s), a resolução pedida e não idêntica à entrada. Régua Viggle: obrigatória só se houver chave |
| C3 | O dinheiro registrado bate com a conta do serviço | soma das sessões e das chamadas pagas contra o extrato de cada serviço: erro < 10% |
| C4 | Nada fica ligado nem cobrando | ao fim de cada sessão: nenhuma máquina com prefixo `fabrica-` no RunPod, nenhum volume no RunPod, aplicativo do Modal despublicado |
| C5 | Dois números de custo por modelo e placa | tabela 📊: só geração e completo, em R$/minuto, com a placa e a resolução de cada linha |
| C6 | Decisão registrada pela regra | campeão ou "sem campeão", com notas às cegas, números e a lista de licenças de cada peça do fluxo |
| C7 | Testes sem rede cobrem os provedores novos | cada um: custo = segundos × preço; recusa sem chave ou sem teto, sem cobrança; prazo por chamada; falha no meio mantém a reserva; `comfy` nunca liga placa; o ComfyUI falso não existe fora de `tests/` |
| C8 | A placa desliga sozinha se a fábrica cair | no RunPod: ligo com teto de 10 minutos, mato a fábrica; pela API, a máquina deixa de existir sozinha. Custo ≈ US$ 0,15. É o **primeiro** gasto do degrau 4: sem C8, nada mais roda lá |
| C9 | Limite do Modal travado | a fábrica lê o limite da conta e se recusa a rodar se não houver, ou se passar de US$ 30 |
| C10 | Gasto do bolso dentro do orçamento | extrato do RunPod ≤ US$ 9; demais serviços US$ 0 |

## Riscos

- **O limite do Modal pode não ser legível por API.** Nesse caso C9 vira conferência manual do fundador, com foto da tela, antes do primeiro uso — e o teto mensal da própria fábrica (US$ 25) continua valendo.
- **Fluxo do ComfyUI que funciona na L40S pode não caber na 5090** (32 GB). Por isso o degrau 4 começa por um clipe só, depois do C8.
- **Nenhum modelo aberto atinge a nota.** Resultado válido ("sem campeão"); a saída é testar o próximo candidato ou ajustar a configuração, com verba nova.
- **Licença do banco de vídeos** (Mixkit): "permite modificação" não foi conferido para troca de pessoa por IA nem para envio a serviço externo. Até conferir, a régua usa clipes `sintetico` e os clipes próprios do fundador; o Mixkit só entra depois de a licença ser lida e citada.
- **O Viggle pode trocar o fundo.** A documentação não diz se mantém o cenário original. Se trocar, serve de régua para pessoa e movimento, não para fundo, e isso fica escrito na tabela.
- **Crédito gratuito pode mudar de regra.** Os valores são de 2026-12-09. Se um degrau gratuito sumir, a rodada pula para o próximo, sem passar do orçamento.

## Ordem de construção

Passos 1 a 5 não dependem de chave nem de dinheiro.

1. Trava de direitos de uso para provedor externo (vale já para o que existe).
2. Provedores WaveSpeed e Viggle, testados sem rede.
3. Sessão de placa: tabela, comandos, reserva no teto; provedor `comfy` contra o ComfyUI falso.
4. Tabela de avaliações e tela "Bancada" com dados simulados, às cegas.
5. Aplicativo do Modal (ComfyUI + pesos num Volume) e arquivo de fluxo de cada modelo, escritos.
6. Degrau 0 e 1: quadros-chave, depois os dois modelos abertos no WaveSpeed (precisa das chaves gratuitas).
7. Degrau 2: acerto do fluxo no Modal; os 6 clipes por modelo.
8. Degrau 3: régua Viggle.
9. Degrau 4: C8, depois um clipe, depois a medida na 5090 e o primeiro lote do projeto real.

## Histórico de julgamento

| Data | Nota | O que mudou depois |
|---|---|---|
| 2026-12-09 | 64/100 | Orçamento refeito (US$ 10, gratuito primeiro); duração fixa por clipe; seção "Sessão de placa" com desligamento conferido na documentação; dois números de custo separados da reserva; sem volume pago; regra de decisão com "sem campeão"; configuração por modelo; C8 a C10; trava de direitos; avaliação às cegas; ordem de construção |
