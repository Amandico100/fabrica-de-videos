# SPEC-007 · Roteiro e "criar do zero"

**Estado:** implementada · **Aberta em:** 2026-12-09 · **Nível:** PAGO (roteiro, imagens e voz por serviços de fora)

Orçamento da prova real: **até US$ 0,60** (teto geral do `.env`: US$ 5).

## Resultado para o fundador

Rodo `fabrica criar --projeto <p> --tema "..." --roteiro-por openai-roteiro --imagem-por openai-imagem --voz-por elevenlabs-voz` (ou escolho "Criar vídeo do zero" no painel) e recebo um vídeo vertical novo: roteiro com gancho e chamada final, uma imagem por cena com **a mesma pessoa** (o personagem), narração, legenda com os tempos da própria voz, título curto de cada cena no alto e movimento de câmera lento sobre as imagens. Antes de gastar com imagens, leio e aprovo o roteiro; antes da montagem, vejo as imagens.

É **um vídeo de imagens geradas por IA com movimento de câmera feito na montagem**. Não é vídeo com movimento gerado por IA (não há modelo de vídeo disponível hoje), e a boca não acompanha a fala.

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

## Aceite

| # | Prova | Como se mede |
|---|---|---|
| Z1 | Plano do zero: N etapas de imagem = `cenas`; portões; voz lê o roteiro; legenda usa a transcrição da voz; sem câmeras | teste automático |
| Z2 | Plano com fonte: transcrever antes do roteiro, roteirista recebe a transcrição; fonte `referencia` barrada | teste automático |
| Z3 | Cada imagem recebe a descrição da SUA cena, o estilo e a referência do personagem | teste automático (mesmo código dos provedores reais) |
| Z4 | Duração de cada cena segue os tempos da fala; proporcional quando não dá para casar, com o caminho registrado | teste automático |
| Z5 | Vídeo final na resolução, qps e duração pedidas; áudio = narração; cenas diferentes diferem; há movimento dentro da cena | teste com ffmpeg |
| Z6 | Portões de roteiro e de imagens param e continuam; nada gasto em imagem antes de aprovar o roteiro | teste automático |
| Z7 | Sem escolher provedor → erro claro com as opções (motor e linha de comando); roteiro com nº de cenas errado → erro claro | teste automático |
| Z8 | Prova real paga: mesma pessoa nas cenas, cena combina com a fala, legenda e texto de tela legíveis sem sobrepor, custo dentro do teto | quadros olhados + transcrição do áudio final |

## Riscos

- **Identidade entre cenas**: cada imagem é gerada à parte; a referência segura rosto e cabelo, mas roupa e idade aparente podem variar. Portão de imagens ligado por padrão.
- **Texto inventado na imagem**: o pedido proíbe texto, mas modelos de imagem às vezes escrevem; o fundador vê no portão.
- **Roteiro com promessa indevida**: as regras do roteirista proíbem "garantido", depoimento inventado e número sem fonte; o portão de roteiro é a segunda trava.
- **Imagem 864×1536 ampliada** para 1080×1920 e aproximada até 10%: fica um pouco mais macia que uma foto nativa em 1080p (dá para pedir `tamanho=2K`, custa mais).
- **Máquina fraca**: a montagem com `perspective` em 1080×1920 leva da ordem de um minuto para 20 s de vídeo.

## Conferência

| Item | Medido? | Resultado |
|---|---|---|
| Z1–Z7 | 📊 testes automáticos (`tests/test_criar.py`, 10 testes) | verdes em 2026-12-10; imagem/texto existentes (`test_openai_imagem`, `test_gemini_imagem`, `test_openai_texto`, `test_claude_texto`) seguem verdes |
| Z8 trabalho | 📊 `job_07d2a0bfdac3` (projeto bancada, 3 cenas, personagem sintético `pablo_base_0.png`, sem portões) | concluído na 1ª tentativa, 8/8 etapas |
| Z8 vídeo | 📊 ffprobe | 1080×1920, 30 qps, 19,83 s, com áudio |
| Z8 tempos das cenas | 📊 | "pela fala", 100% das palavras casadas: 6,66 / 5,94 / 7,22 s; movimentos deslizar-esquerda, aproximar, deslizar-direita |
| Z8 identidade | 📊 olhado (`dados/insumos/prova4/cenas.jpg`) | mesma pessoa nas 3 cenas e parecida com a referência (cabelo, barba, camiseta verde); mãos sem defeito visível; nenhum texto inventado nas imagens |
| Z8 cena × fala | 📊 olhado | cena 2 (tripé na altura dos olhos) e 3 (aponta para a lente) combinam; cena 1 ("de frente para a luz") mostra a janela AO LADO, luz lateral — combina pela metade |
| Z8 textos | 📊 olhado | título e legenda legíveis e sem se sobrepor; o título (14% da altura) cobre o alto do cabelo nas cenas em plano médio |
| Z8 áudio final | 📊 whisper-local (small), 17,4 s | igual ao roteiro, palavra por palavra (só vírgulas e "debaixo") |
| Z8 tempos de etapa | 📊 | roteiro 5,6 s · imagens 12,6 / 17,3 / 12,0 s · voz 6,7 s · montagem 73,4 s · legenda 15,6 s · som 4,9 s |
| Z8 custo | 📊 estimado × registrado (medido pelo uso que o serviço devolveu) | roteiro 0,3622 × 0,0127 (483 + 344 tokens) · imagens 3 × 0,0611 × 0,0357/0,0358/0,0358 · voz 0,0226 × 0,0226 (282 caracteres; tabela) · **total US$ 0,1426** (estimado 0,57) |
| Gosto do movimento e da voz, ao assistir | não medido | quadros parados não mostram tremor; precisa assistir |
