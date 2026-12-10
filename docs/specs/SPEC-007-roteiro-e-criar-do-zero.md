# SPEC-007 · Roteiro e "criar do zero"

**Estado:** implementada; Z3 **parcial** (pedido real de imagem só com `openai-imagem`); Z10 cumprido por teste automático em 2026-12-10; teto por vídeo (antigo Z9) **saiu desta SPEC** e passou para a SPEC-009 (hoje só existe o teto geral); prova paga com portões e com fonte **aberta** · **aprovada no quarto julgamento (2026-12-10), nota 90** · **Aberta em:** 2026-12-09 · **Nível:** PAGO (roteiro, imagens e voz por serviços de fora)

Orçamento da prova real: **até US$ 0,60** (teto geral do `.env`: US$ 5).

## Resultado para o fundador

Rodo `fabrica criar --projeto <p> --tema "..." --roteiro-por openai-roteiro --imagem-por openai-imagem --voz-por elevenlabs-voz` (ou escolho "Criar vídeo do zero" no painel) e recebo um vídeo vertical novo: roteiro com gancho e chamada final, uma imagem por cena com **a mesma pessoa** (o personagem), narração, legenda com os tempos da própria voz, título curto de cada cena no alto e movimento de câmera lento sobre as imagens. Antes de gastar com imagens, leio e aprovo o roteiro; antes da montagem, vejo as imagens.

É **um vídeo de imagens geradas por IA com movimento de câmera feito na montagem**. Não é vídeo com movimento gerado por IA (não há modelo de vídeo disponível hoje), e a boca não acompanha a fala.

**O que NÃO funciona hoje:** movimento de verdade por IA; boca acompanhando a fala; desenhar as imagens pelo Gemini (sem crédito; só testado sem rede); roteiro e juiz pelo Claude (sem saldo); trilha gerada. **Desde 2026-12-10 a voz só é paga depois de você aprovar as imagens** (com o portão das imagens ligado; ver Z6). A prova paga foi feita antes dessa correção, sem portões e sem vídeo de origem: o caminho "com vídeo de origem" (transcrever e depois escrever o roteiro) nunca rodou pago de verdade.

## O que entra

1. **Receita `criar`** (`precisa_de_fonte = False`, aceita fonte opcional). Etapas:
   `[roteiro/transcrever]` → `roteiro/escrever` (portão `aprovar_roteiro`, padrão sim) → `cena1..N/imagem` (portão `aprovar_imagens`, padrão sim) → `voz/falar` → `final/montar-cenas` → `final/legendar` → `final/som`.
2. **Número de cenas fixo** (`cenas`, padrão 4, de 2 a 8). O motor cria as etapas antes de o roteiro existir, então o número vai para o roteirista como exigência; roteiro com outro número é recusado pela validação (uma nova tentativa, depois erro claro) e, se passar, a etapa de imagem da cena que falta para com "refaça o roteiro".
3. **Roteiro** (`text.script`, `openai-roteiro` ou `claude-roteiro`): `tema`/`oferta`, `publico`, `duracao_alvo_s` (padrão 20), `chamada_final`, `idioma`, `cenas`, `estilo_visual`. Com personagem, o roteirista é avisado para não descrever rosto/cabelo/idade (a aparência vem da foto). Com **fonte**, a fala do vídeo é transcrita nesta máquina (whisper) e o roteiro novo mantém a estrutura (gancho, desenvolvimento, chamada) sem copiar frases (a fábrica confere janelas de 6 palavras).
4. **Imagem por cena** (`image.generate`): a etapa recebe o JSON do roteiro e o número da cena; o pedido é a `descricao_visual` daquela cena + `estilo_visual` (padrão: foto realista de celular, 9:16) + "sem texto, sem marca d'água, mãos naturais" + a imagem do personagem como referência de identidade (rosto-mestre da ficha, ou `--referencia`). Vale para `openai-imagem` e `gemini-imagem` (mesmo código). Sem personagem: só texto.
5. **Voz** (`audio.speech`): o texto inteiro do roteiro numa chamada só (voz contínua), com tempo por palavra.
6. **Montagem** (`compose.stills`, provedor `ffmpeg`, rótulo `montagem`): 1080×1920, 30 qps (parâmetros). Cada cena dura o tempo em que a narração fala dela: as palavras do roteiro são casadas com as da transcrição da voz e a troca de cena cai no meio da pausa entre as falas; se menos de 60% das palavras baterem, a duração é repartida pelo número de caracteres (o caminho usado fica registrado). Movimento lento e variado (aproximar, deslizar para a direita, afastar, deslizar para a esquerda; a semente escolhe por onde começa), feito com `perspective` (interpola abaixo do pixel; sem o tremor do `zoompan`). Fusão de 0,25 s (`transicao=fusao`, padrão) ou corte seco. `texto_de_tela` de cada cena queimado no terço de cima, com caixa escura (`textos_de_tela`, padrão sim); a legenda fica a ~73% da altura e não se sobrepõe. Áudio = narração + 0,3 s de respiro.
7. **Acabamento**: legenda pela transcrição da voz (sem transcrever de novo), som (−14 LUFS), trilha do fundador (`trilha`) ou gerada (`trilha_descricao`, se houver provedor de música com crédito). Jogo de câmeras desligado (o movimento já vem da montagem).
8. **Escolha explícita** de quem escreve, desenha e fala (`provider_overrides`; linha de comando `--roteiro-por`, `--imagem-por`, `--voz-por`). Nenhum deles é campeão; sem escolha, erro em português listando as opções.
9. **Painel**: `Recipe.campos` agrupados em Ideia, Personagem e visual, Voz, Aprovações, Acabamento.

## O que fica de fora

- **Movimento de verdade por IA** (imagem → vídeo): falta modelo de vídeo disponível; quando houver, entra como etapa por cena no lugar do movimento de câmera.
- **Boca acompanhando a fala** (lip-sync).
- **Número de cenas decidido pelo roteirista**: o motor não cria etapas depois de começar; hoje o número é fixo.
- **Modelar roteiro de vídeo de terceiros**: fonte marcada como `referencia` é barrada pelo motor em qualquer etapa que manda dados para fora (o texto da transcrição iria para o roteirista). Para liberar com segurança seria preciso resumir a estrutura **nesta máquina** (ex.: só tempos, número de falas e função de cada trecho — gancho, prova, chamada — sem nenhuma frase do original) e mandar só esse resumo; isso pede um modelo de texto local e uma regra nova no motor para dizer que "estrutura" não é "conteúdo".
- Personagem com várias imagens por cena (só o rosto-mestre vai como referência).
- Escolha de voz/estilo por cena; trilha gerada (Gemini sem crédito hoje).
- **Teto de custo por vídeo** (antigo Z9 desta SPEC): passou para a **SPEC-009 (fila em lote com teto)**, onde faz sentido junto com muitos vídeos de uma vez; lá ele é conferido na mesma trava do teto geral (`gastos.autorizar`), com o valor por vídeo vindo dos padrões do projeto (SPEC-016). **Hoje só existe o teto geral** (`FABRICA_SPEND_CAP_USD`, conferido antes de cada chamada paga por `gastos.autorizar`); nenhum trabalho tem teto próprio.
- **Não funciona hoje, com todas as letras:** `gemini-imagem` e `claude-roteiro` nunca rodaram com chamada real; nenhum teto de custo por vídeo além do teto geral; a marca de origem C2PA das imagens da OpenAI some na montagem; a fábrica não marca o selo de IA na rede (é o fundador quem marca ao publicar).

## Aceite

| # | Prova | Como se mede |
|---|---|---|
| Z1 | Plano do zero: N etapas de imagem = `cenas`; portões; voz lê o roteiro; legenda usa a transcrição da voz; sem câmeras | teste automático |
| Z2 | Plano com fonte: transcrever antes do roteiro, roteirista recebe a transcrição; fonte `referencia` barrada | teste automático |
| Z3 | Cada imagem recebe a descrição da SUA cena, o estilo e a referência do personagem | teste automático (mesmo código dos provedores reais) |
| Z4 | Duração de cada cena segue os tempos da fala; proporcional quando não dá para casar, com o caminho registrado | teste automático |
| Z5 | Vídeo final na resolução, qps e duração pedidas; áudio = narração; cenas diferentes diferem; há movimento dentro da cena | teste com ffmpeg |
| Z6 | Portões de roteiro e de imagens param e continuam; nada gasto em imagem antes de aprovar o roteiro; **regra nova: nada gasto em voz antes de aprovar as imagens** (a voz passa a depender da aprovação das imagens) — corrigido em 2026-12-10 | teste automático |
| Z7 | Sem escolher provedor → erro claro com as opções (motor e linha de comando); roteiro com nº de cenas errado → erro claro | teste automático |
| Z8 | Prova real paga: mesma pessoa nas cenas, cena combina com a fala, legenda e texto de tela legíveis sem sobrepor, custo dentro do teto | quadros olhados + transcrição do áudio final |
| Z9 | **Saiu do aceite desta SPEC (2026-12-10):** o teto de custo por vídeo passou para a SPEC-009 (fila em lote com teto). Aqui vale só o teto geral, que já é testado no núcleo | — |
| Z10 | Se a montagem falhar, "Tentar de novo" refaz só a etapa que falhou: roteiro, imagens e voz já pagos **não são cobrados de novo** | teste automático (contagem de chamadas e custo antes × depois) |

## Riscos

- **Identidade entre cenas**: cada imagem é gerada à parte; a referência segura rosto e cabelo, mas roupa e idade aparente podem variar. Portão de imagens ligado por padrão.
- **Texto inventado na imagem**: o pedido proíbe texto, mas modelos de imagem às vezes escrevem; o fundador vê no portão.
- **Roteiro com promessa indevida**: as regras do roteirista proíbem "garantido", depoimento inventado e número sem fonte; o portão de roteiro é a segunda trava.
- **Imagem 864×1536 ampliada** para 1080×1920 e aproximada até 10%: fica um pouco mais macia que uma foto nativa em 1080p (dá para pedir `tamanho=2K`, custa mais).
- **Estimativa de custo muito acima do real**: na prova paga, o roteiro foi estimado em US$ 0,3622 e custou 0,0127 (🧮, ~28× acima); as imagens, 0,0611 contra ~0,0358 cada. Como o motor reserva a estimativa antes de cada chamada, um teto geral curto pode **recusar um trabalho que caberia** ("teto curto") sem precisar. Risco conhecido; a estimativa do roteiro não foi recalibrada.
- **Máquina fraca**: a montagem com `perspective` em 1080×1920 leva da ordem de um minuto para 20 s de vídeo.
- **Pessoa fotorrealista gerada por IA falando:** publicar com o selo de IA da rede. As imagens da OpenAI saem com C2PA, mas a montagem com ffmpeg apaga essa marca. O rosto-mestre não pode ser foto de pessoa real sem autorização dela. (O painel mostra o aviso antes de criar e junto do vídeo.)

## Conferência

Legenda: 📊 **medido** (um instrumento mediu) · 🧮 **calculado** (uso informado pelo serviço × preço de tabela; **não** é a cobrança do extrato — conferir no extrato) · 💭 **estimado** (tabela de preço ou conta nossa). **Parcial** = cumprido só com simulado, só com um dos provedores ou só em parte.

| Item | Situação | Resultado |
|---|---|---|
| Z1, Z2, Z4, Z5, Z7 | 📊 testes automáticos (`tests/test_criar.py`, 10 testes) | verdes em 2026-12-10; imagem/texto existentes (`test_openai_imagem`, `test_gemini_imagem`, `test_openai_texto`, `test_claude_texto`) seguem verdes |
| Z3 | **parcial** | o pedido real (pago) de imagem por cena só foi exercitado com `openai-imagem`; com `gemini-imagem` na cena há teste com serviço falso desde 2026-12-10 (`tests/test_revisao_nucleo.py::test_cena_da_criar_com_gemini_imagem_monta_o_pedido_certo`), mas nenhuma chamada de verdade (conta sem crédito) |
| Z6 | **cumprido com serviços falsos** | portão do roteiro segura as imagens; desde 2026-12-10 a voz só roda depois de as imagens serem aprovadas (`test_criar_voz_paga_so_depois_de_aprovar_as_imagens`), e o "aprovar todas" não aprova o roteiro (`test_aprovar_todos_nao_aprova_o_roteiro_da_criar`). A prova paga de 2026-12-10 foi feita ANTES dessa correção, com a ordem antiga |
| Z9 teto por vídeo | **fora desta SPEC** (vai para a SPEC-009) | hoje só existe o teto geral (`FABRICA_SPEND_CAP_USD`) |
| Z10 montagem falhou | **cumprido por teste automático** (serviços pagos falsos, sem rede) | 📊 `tests/test_parecer3.py::test_z10_criar_montagem_falha_e_tentar_de_novo_nao_paga_roteiro_imagens_nem_voz`: `final/montar-cenas` falha na 1ª vez; depois de "Tentar de novo" (`retry_failed` + `run_job`) o trabalho conclui com **1** chamada de roteiro, **2** de imagem (uma por cena) e **1** de voz, custo registrado igual antes e depois (US$ 0,08 nos falsos), e só a montagem ganha 2ª tentativa. Testado com legenda e som desligados; falha na legenda ou no som segue a mesma regra do motor (`retry_failed` recoloca só o que falhou), mas não tem teste próprio |
| Refazer uma imagem não paga a voz de novo (correção de 2026-12-10) | teste automático (`tests/test_revisao_nucleo2.py::test_refazer_uma_imagem_da_criar_nao_paga_a_voz_de_novo`) | a voz espera a aprovação das imagens mas lê só o roteiro: refazer uma imagem refaz a montagem, não a voz. Refazer o roteiro refaz voz e imagens (`test_refazer_o_roteiro_da_criar_refaz_a_voz_e_as_imagens`). Achado da segunda revisão independente; antes, a voz era cobrada de novo sem aviso |
| Z8 trabalho | 📊 `job_07d2a0bfdac3` (projeto bancada, 3 cenas, personagem sintético `pablo_base_0.png`, sem portões) | concluído na 1ª tentativa, 8/8 etapas |
| Z8 vídeo | 📊 ffprobe | 1080×1920, 30 qps, 19,83 s, com áudio |
| Z8 tempos das cenas | 📊 | "pela fala", 100% das palavras casadas: 6,66 / 5,94 / 7,22 s; movimentos deslizar-esquerda, aproximar, deslizar-direita |
| Z8 identidade | 📊 olhado (`dados/insumos/prova4/cenas.jpg`) | mesma pessoa nas 3 cenas e parecida com a referência (cabelo, barba, camiseta verde); mãos sem defeito visível; nenhum texto inventado nas imagens |
| Z8 cena × fala | 📊 olhado | cena 2 (tripé na altura dos olhos) e 3 (aponta para a lente) combinam; cena 1 ("de frente para a luz") mostra a janela AO LADO, luz lateral — combina pela metade |
| Z8 textos | 📊 olhado | título e legenda legíveis e sem se sobrepor; o título (14% da altura) cobre o alto do cabelo nas cenas em plano médio |
| Z8 áudio final | 📊 whisper-local (small), 17,4 s | igual ao roteiro, palavra por palavra (só vírgulas e "debaixo") |
| Z8 tempos de etapa | 📊 durações das tentativas no banco | roteiro 5,6 s · imagens 12,6 / 17,3 / 12,0 s · voz 6,7 s · montagem 73,4 s · legenda 15,6 s · som 4,9 s |
| Z8 tempo total | 📊 relógio do banco (início da 1ª tentativa → fim da última) | **150 s (~2,5 min)** para 19,8 s de vídeo com 3 cenas; 94 s em etapas locais, 54 s em chamadas pagas |
| Z8 custo do roteiro e das imagens | 🧮 calculado: uso informado pela OpenAI (tokens) × preço de tabela por token. **O preço por imagem não é publicado para o gpt-image-2.6**, então a estimativa antes de rodar erra para cima | roteiro US$ 0,0127 (483 + 344 tokens; estimado antes 0,3622) · imagens 0,0357 / 0,0358 / 0,0358 (estimado antes 0,0611 cada) |
| Z8 custo da voz | 💭 pela tabela de preço (282 caracteres × preço; o ElevenLabs não devolve o valor) — conferir no extrato | US$ 0,0226 |
| Z8 custo total | 🧮 + 💭 | **US$ 0,1426** registrado (estimado antes 0,57); dentro do teto da prova (0,60). Não é o extrato |
| Gosto do movimento e da voz, ao assistir | não medido | quadros parados não mostram tremor; precisa assistir |

## Parecer do juiz independente (2026-12-10)

Nota recebida: **81/100** (meta ≥ 90), com um bloqueador.

| Ponto do parecer | Como foi resolvido |
|---|---|
| Bloqueador: pessoa fotorrealista por IA, selo, C2PA e rosto-mestre | Riscos: parágrafo novo (selo de IA; C2PA da OpenAI some na montagem; rosto-mestre não pode ser pessoa real sem autorização). No painel: linha "Personagem gerado por IA: publique com o selo de IA" antes de criar, e aviso fixo junto do vídeo |
| Z8: custo descrito como "medido" | Separado: 🧮 roteiro e imagens (uso × tabela; preço por imagem do gpt-image-2.6 não publicado), 💭 voz (tabela) |
| Z3: só exercitado com `openai-imagem` | Marcado **parcial**; teste com serviço falso incluído em 2026-12-10 |
| Z6: voz paga antes de aprovar as imagens | Regra nova escrita no Z6 e no Resultado; corrigido no motor com teste em 2026-12-10 |
| Faltava teto por vídeo e tempo total | Z9 (a fazer); 📊 tempo total da prova: 150 s |
| Faltava o que acontece se a montagem falhar | Z10 (a fazer): nada pago é cobrado de novo |
| Painel não mostrava o roteiro no portão | Tela do trabalho mostra o roteiro (cenas, fala, imagem, texto de tela, duração, chamada final) com "Aprovar roteiro" e "Pedir correção" próprios; o vídeo final da `criar` passou a aparecer |

**Aguarda rejulgamento.**

## Segundo parecer do juiz independente (2026-12-10, rejulgamento)

Nota: **83/100**. Pontos levantados e o que foi feito:

| Ponto | Resposta |
|---|---|
| Resultado dizia que a voz é paga antes de aprovar as imagens (o código já corrigiu) | Resultado reescrito com a regra de hoje e com a ressalva de que a prova paga é anterior e sem portões |
| Z10 podia ser parcial | Marcado **parcial**, com a base no código e o teste que falta |
| Z9 sem número | Teto padrão proposto: US$ 0,50 para até 5 cenas (segue a fazer) |
| Caminho "com fonte" nunca pago de verdade | Dito no Resultado |

Aguarda novo julgamento.

## Resposta ao terceiro parecer (2026-12-10)

Nota recebida: **84/100**, sem bloqueador.

| Item do parecer | O que foi feito |
|---|---|
| 1. Z9 (teto por vídeo) é aceite e não existe | Saída (b), de texto: Z9 saiu do aceite e foi para a **SPEC-009** (fila em lote com teto), dito em "O que fica de fora". Escrito com todas as letras que **hoje só existe o teto geral**. Nada foi implementado |
| 2. Z10 sem teste | Teste novo `tests/test_parecer3.py::test_z10_criar_montagem_falha_e_tentar_de_novo_nao_paga_roteiro_imagens_nem_voz` (montagem falha uma vez; roteiro, imagens e voz com 1 chamada cada por cena; custo igual). Z10 marcado cumprido |
| 3. Prova paga com portões ligados e com fonte própria (teto ≤ US$ 0,20) | **Aberto: prova paga a fazer pelo coordenador**, com aviso ao fundador antes (regra de dinheiro). Nenhuma chamada paga foi feita nesta revisão |
| 4. Estimativa do roteiro 28× acima do real | Escrito em Riscos como risco conhecido (pode recusar trabalho por "teto curto" sem precisar) |
| 5. Cabeçalho "implementada" sem as pendências | Cabeçalho lista: Z3 parcial, Z10 cumprido por teste, Z9 movido para a SPEC-009, prova paga aberta |
