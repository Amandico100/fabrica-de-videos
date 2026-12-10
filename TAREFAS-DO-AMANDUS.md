# Preciso de você

Esta é a lista do que só você pode fazer. Eu (Claude) mantenho este arquivo atualizado e ele também aparece no painel, na tela **Preciso de você**.

- **Nada aqui para o projeto.** Enquanto você não faz, eu sigo no que não depende de você.
- Está em ordem de importância: a de cima destrava mais coisa.
- Quando terminar uma, troque `[ ]` por `[x]` no título, clique em "Feito" no painel, ou só me avise no chat.
- Chaves e senhas vão **só** no arquivo `.env` (na raiz do projeto). Ele nunca entra no git.
- Custos em dólar são o **teto**. Eu aviso no chat cada vez que gastar.
- **Orçamento de agora: US$ 10 no total** (você me disse em 09/12/2026). **Não deposite ainda.** As quatro primeiras contas abaixo são gratuitas e cobrem toda a primeira rodada de testes; os US$ 10 entram só na tarefa do RunPod, quando eu avisar que chegou a hora.

## [ ] Trocar o token do Hugging Face por um só de leitura (2 minutos)
- **Para quê:** o token que você mandou em 10/12/2026 tem todas as permissões e foi usado em dois serviços de terceiros (cópias não oficiais dos modelos). Não há prova de vazamento, mas esses serviços recebem o token junto com o pedido. Um token só de leitura não deixa ninguém escrever nem mexer em nada seu
- **Custo:** R$ 0
- **Tempo seu:** 2 minutos
- **Quando:** hoje, se puder
- **Minha recomendação:** fazer (nota 90)

1. Abra https://huggingface.co/settings/tokens e apague o token `VideoFactory`.
2. Clique em **Create new token**, escolha o tipo **Read** (não o "Fine-grained"), nome `fabrica-leitura`, **Create token**, **Copy**.
3. No VS Code, abra o arquivo `.env` e troque o valor depois de `HF_TOKEN=` pelo novo. Salve. (Ou me mande no chat.)

Enquanto você não troca, eu não chamo serviço de terceiros com o token.

## [x] Criar o token gratuito do Hugging Face
- **Feito em 10/12/2026:** você mandou o token; está guardado só no `.env`. O quadro-chave do trabalho parado já saiu com ele.
- **Para quê:** destrava o primeiro vídeo realmente transformado (o trabalho já está criado, parado por falta de cota)
- **Custo:** R$ 0
- **Tempo seu:** 5 minutos
- **Quando:** assim que puder — é a única coisa que trava a prova hoje
- **Minha recomendação:** fazer (nota 98)

O Hugging Face empresta alguns minutos de placa de vídeo por dia para contas gratuitas. Sem conta, a cota acabou no meio do teste.

1. Abra https://huggingface.co/join e crie a conta (e-mail e senha). Confirme o e-mail.
2. Abra https://huggingface.co/settings/tokens e clique em **Create new token**.
3. Escolha o tipo **Read**, dê o nome `fabrica`, clique em **Create token** e depois em **Copy**.
4. No VS Code, abra o arquivo `.env` (raiz do projeto) e cole logo depois de `HF_TOKEN=`, sem espaço e sem aspas. Salve.
5. Me diga no chat: "token pronto". Eu rodo, confiro o quadro e gero o vídeo.

Se quiser ver acontecer você mesmo: dê dois cliques em `ABRIR-PAINEL.bat`, entre no projeto **Bancada**, abra o trabalho que está com "Deu erro" e clique em **Tentar de novo**. Em cerca de 20 segundos aparece o quadro-chave para você aprovar; depois de aprovar, o vídeo leva uns 2 minutos.

## [ ] Responder 10 perguntas rápidas sobre padrões, lote e postagem
- **Para quê:** são as escolhas de negócio das três especificações aprovadas pelo juiz em 10/12/2026 (padrões do projeto, fila em lote, revisão e publicação). Enquanto você não responde, eu construo com a minha recomendação e tudo fica trocável depois
- **Custo:** R$ 0
- **Tempo seu:** 5 minutos
- **Quando:** quando puder; não trava nada
- **Minha recomendação:** responder (nota 85). Pode ser só "concordo com tudo" ou "muda a 3 e a 7"

| # | Pergunta | Minha recomendação | Nota |
|---|---|---|---|
| 1 | Roupa padrão do personagem | a roupa assinatura da ficha (trocável por vídeo) | 75 |
| 2 | Cenário | um cenário fixo do projeto, trocando por vídeo quando você quiser | 80 |
| 3 | Teto de gasto por vídeo | US$ 0,50 | 70 |
| 4 | Teto de gasto por dia | US$ 1 por enquanto | 75 |
| 5 | Quadro aprovado pelo juiz segue sozinho no lote? | sim, com juiz de rosto, e 1 em cada 10 para você olhar | 70 |
| 6 | Caminho para 200 vídeos por dia | decidir depois de medir o degrau de 30 por dia; a tendência é placa alugada | 80 |
| 7 | Como publicar | pasta pronta + agenda agora (você posta à mão); serviço Upload-Post (US$ 24/mês) depois, se ele repassar o selo de IA nas três redes | 72 |
| 8 | Por onde começar | 1 marca, 3 redes, 3 posts por dia por conta | 75 |
| 9 | Escrever "Conteúdo feito com IA." na descrição, além do selo oficial | sim | 70 |
| 10 | Nas 2 primeiras semanas, publicar só o que você assistiu inteiro | sim | 75 |

Os detalhes e o efeito de cada opção estão em `docs/specs/SPEC-016-padroes-do-projeto.md`, `SPEC-009-fila-em-lote.md` e `SPEC-011-revisao-e-publicacao.md`, seção "Perguntas para o fundador".

**Um número para você ter em mente (conta do juiz, estimativa):** um vídeo de 2 minutos refeito com personagem custa de US$ 5,76 a 11,52 pelo preço por chamada. Duzentos por dia dariam mais de US$ 1.100 por dia por chamada, ou cerca de US$ 460 a 650 por dia com placa alugada. Trinta por dia: cerca de US$ 70 a 100 por dia com placa alugada. Nada disso foi medido ainda; mede-se no primeiro lote de verdade.

## [ ] Fazer a busca reversa do rosto da Lia (personagem de demonstração)
- **Para quê:** liberar a primeira ficha de personagem feita por IA de verdade. Sem essa caixa marcada a fábrica não aprova a ficha (é regra da SPEC-004, para nenhuma personagem parecer alguém real por acaso)
- **Custo:** R$ 0
- **Tempo seu:** 3 minutos
- **Quando:** quando puder; não trava o resto
- **Minha recomendação:** fazer (nota 85)

A Lia foi criada só a partir de texto. A ficha dela ficou boa (veja `dados/insumos/prova5/ficha.jpg`), mas a busca reversa é uma caixa sua: eu não marquei no seu lugar.

1. Abra `dados/insumos/prova5/rostos.jpg` e olhe o primeiro rosto (rosto01), que é o rosto-mestre.
2. Envie essa imagem em https://lens.google.com/ e em https://tineye.com/. Veja se aparece alguma pessoa real muito parecida.
3. Se não aparecer ninguém: no painel, abra o projeto **Bancada**, depois **Personagens** e **Lia**. Lá embaixo, marque as duas caixas e clique em **Aprovar ficha**. (Ou me diga no chat "busca feita, pode aprovar".)
4. Se aparecer alguém parecido: me avise. A gente cria outra personagem, porque o rosto-mestre não muda.

## [ ] Criar a conta gratuita do WaveSpeed (US$ 1 de crédito, sem cartão)
- **Para quê:** ver os dois modelos abertos candidatos (Wan 2.2 Animate e SCAIL-2) trocando a pessoa em 480p, sem instalar nada
- **Custo:** R$ 0. A conta nova ganha US$ 1 de crédito e não pede cartão: não tem como passar disso
- **Tempo seu:** 5 minutos
- **Quando:** junto com o token do Hugging Face, se der
- **Minha recomendação:** fazer (nota 92)

Com US$ 1 dá para gerar 25 segundos de vídeo (US$ 0,04 por segundo, preço conferido em 09/12/2026): o mesmo clipe de 5 segundos em cada modelo, duas vezes, e ainda sobra. É a primeira comparação lado a lado.

1. Abra https://wavespeed.ai e crie a conta (Google ou e-mail).
2. Procure **API Keys** no menu da conta, crie uma chave e copie.
3. No VS Code, abra o arquivo `.env` e cole logo depois de `WAVESPEED_API_KEY=`.
4. No mesmo arquivo, troque `FABRICA_SPEND_CAP_USD=0` por `FABRICA_SPEND_CAP_USD=2`. É o teto de gasto da fábrica; com 0 nenhum serviço por uso roda, nem com crédito grátis. Salve e me avise.

## [ ] Criar a conta do Modal (US$ 30 de placa de vídeo grátis por mês)
- **Para quê:** rodar a nossa própria instalação dos modelos — o caminho do "preço de custo" — sem gastar os seus US$ 10 com acerto
- **Custo:** R$ 0, **se** o limite do passo 3 estiver travado. O Modal exige cartão cadastrado e cobraria o que passasse do crédito grátis; o limite impede isso
- **Tempo seu:** 10 minutos
- **Quando:** quando tiver 10 minutos com o cartão em mãos
- **Minha recomendação:** fazer (nota 90)

O crédito de US$ 30 renova todo mês e paga cerca de 15 horas de uma placa de 48 GB. É mais do que os seus US$ 10 comprariam, e de graça. Eu ainda travo a fábrica em US$ 25 por mês, abaixo do crédito.

1. Abra https://modal.com e crie a conta (Google ou GitHub).
2. Em **Settings → Usage and Billing**, cadastre o cartão.
3. **O passo que protege o seu bolso:** na mesma tela, procure **Workspace budget** e defina **30** dólares. Com isso o Modal para sozinho antes de cobrar qualquer coisa. Tire uma foto dessa tela e guarde.
4. Em **Settings → API Tokens**, clique em **New Token**. Aparecem dois textos: o *token id* e o *token secret*.
5. No `.env`, cole o primeiro depois de `MODAL_TOKEN_ID=` e o segundo depois de `MODAL_TOKEN_SECRET=`. Salve e me avise.

Se algum nome de menu estiver diferente, me mande uma foto da tela que eu te digo onde clicar.

## [x] Olhar a prova do juiz automático e dizer se concorda com as notas
- **Feito em 10/12/2026:** você disse que as provas estão boas e no caminho, e que os dentes (separados, arredondados) precisam ficar bonitos e naturais por padrão. Regra dos dentes já entrou no pedido da imagem e no juiz.
- **Para quê:** decidir se o juiz pode deixar o quadro aprovado seguir sozinho ("seguir sem me esperar"), que é o que permite fazer muitos vídeos por dia
- **Custo:** R$ 0
- **Tempo seu:** 3 minutos
- **Quando:** quando puder; não trava nada (por padrão o quadro continua esperando você)
- **Minha recomendação:** fazer (nota 70)

Abra `dados/insumos/prova6/juiz.jpg`. Cada linha mostra o quadro original, a personagem e o quadro novo, com a nota que o juiz deu. Me diga no chat, para cada linha: "concordo" ou "o juiz errou porque...". Com 2 ou 3 rodadas dessas eu acerto a nota mínima.

Abra também `dados/insumos/prova7/expressao.jpg`: é o mesmo quadro ANTES e DEPOIS de eu ensinar a fábrica a copiar a boca e os olhos do vídeo original (o juiz subiu de 6,8 para 7,6). Me diga se o "depois" está bom para você e se o espaço entre os dentes (que veio da atriz original) incomoda.

## [ ] Me contar o primeiro projeto real
- **Para quê:** a qualidade da modelagem depende de eu saber quem é o personagem e o que ele vende
- **Custo:** R$ 0
- **Tempo seu:** 10 minutos (pode ser por áudio transcrito, do seu jeito)
- **Quando:** quando der — até lá eu uso o personagem de teste "Pablo"
- **Minha recomendação:** fazer (nota 92)

Responda no chat, sem formalidade:

1. Nome do projeto e nicho (ex.: emagrecimento, finanças, imóveis).
2. O que o vídeo vende: oferta, link e a chamada final (CTA).
3. Idioma dos vídeos (só português? inglês e espanhol depois?).
4. Como é o personagem: homem ou mulher, idade, estilo, roupa, cenário típico.
5. De 3 a 5 perfis que você quer modelar.
6. Os 2 ou 3 vídeos da pasta de exemplos que você mais quer ver refeitos primeiro.

## [x] Confirmar o uso das chaves que já existem no AutoBrokers
- **Para quê:** usar o que você já paga, sem contratar nada novo
- **Custo:** teto de US$ 5 no total, avisando cada uso
- **Situação:** feito — você autorizou no chat em 09/12/2026 ("pode usar por enquanto o que temos de crédito lá")

Copiei só quatro chaves para o `.env` deste projeto (que não entra no git): OpenAI, Claude, Gemini e ElevenLabs. Conferi sem gastar: as quatro respondem. O teto de US$ 5 é escolha minha para proteger o seu saldo; se quiser outro valor, me diga. Não mexi em nada do AutoBrokers.

O que elas destravam: imagens de personagem, roupa e cenário (Gemini), voz e idiomas (ElevenLabs e OpenAI), música de fundo (Gemini), roteiro, tradução e juiz automático (Claude). **Não** destravam a troca de personagem em vídeo: essa continua dependendo do token do Hugging Face (primeira tarefa) ou do WaveSpeed.

Um detalhe: a chave do ElevenLabs é do tipo restrito e não deixa ver o saldo da conta. Se quiser que eu veja quanto de voz ainda há, crie lá uma chave com a permissão "User: Read" — não é urgente.

## [ ] Ver e ouvir as duas primeiras provas reais (5 minutos, sem custo)
- **Para quê:** só você pode dizer se o rosto e a voz estão no nível que você quer
- **Custo:** R$ 0
- **Tempo seu:** 5 minutos
- **Quando:** quando der
- **Minha recomendação:** fazer (nota 92)

1. **Imagem:** abra `dados/insumos/prova2/comparar_quadros_openai.jpg`. Da esquerda para a direita: o vídeo original (licenciado), a foto do personagem de teste e dois quadros novos feitos pela fábrica com a sua chave da OpenAI. Me diga: o rosto convence? O que incomoda?
2. **Voz:** abra `dados/saidas/job_54370517386a/v0/video.mp4`. É um clipe licenciado com narração nova do ElevenLabs, legenda e som acabados. Me diga se a voz está natural. (A voz é uma das prontas do ElevenLabs; a boca da pessoa não acompanha a fala, porque isso depende do modelo de vídeo.)

## [ ] Ver os dois primeiros vídeos com movimento por IA e ouvir os efeitos (5 minutos, sem custo)
- **Para quê:** só o seu olho e o seu ouvido dizem se o movimento convence e se os sons de corte agradam. O juiz independente cobrou (10/12/2026) que ninguém ouviu ainda os efeitos e a trilha
- **Custo:** R$ 0
- **Tempo seu:** 5 minutos
- **Quando:** quando der; não trava nada
- **Minha recomendação:** fazer (nota 85)

1. **Troca só de rosto (Wan, grátis):** abra `dados/saidas/job_0ed37645a3d7/v0/comparacao.mp4`. O movimento e a boca acompanham? (Roupa e cenário não mudam nesse modelo gratuito: é limitação conhecida.)
2. **Troca de roupa e cenário (JoyAI, grátis):** abra `dados/insumos/prova9/joyai_folha.jpg` e o vídeo em `dados/saidas/job_56f6e9adf6f8/v2/comparacao.mp4`. A roupa e a cozinha convencem? (A pessoa ainda não é o personagem: falta a versão 1.1 do modelo, em placa alugada.)
3. **Sons de corte e volume:** abra `dados/saidas/job_b9236a081c5f/v0/video.mp4` com som. Os efeitos nos cortes agradam ou incomodam? O volume está bom?

## [ ] Opcional: crédito nas contas do Gemini e do Claude
- **Para quê:** música de fundo gerada (Gemini), uma segunda opção de imagem e de voz (Gemini) e uma segunda opção de roteiro, tradução e juiz (Claude)
- **Custo:** mínimo de cada serviço (cerca de US$ 5 cada). **Não é necessário agora**
- **Tempo seu:** 5 minutos cada
- **Quando:** só se sobrar orçamento
- **Minha recomendação:** não fazer agora (nota 30 para fazer já)

Testei as quatro chaves em 10/12/2026. ElevenLabs (voz) e OpenAI (imagem) funcionam e têm saldo. Gemini e Claude respondem, mas estão **sem crédito**: o Google e a Anthropic recusaram a primeira chamada, sem cobrar nada. Como a OpenAI já cobre imagem e texto, eu sigo com ela. Se um dia quiser recarregar: Gemini em https://ai.studio (Faturamento); Claude em https://console.anthropic.com (Plans & Billing).

## [ ] Opcional: chave do ElevenLabs com permissão para efeitos sonoros
- **Para quê:** efeitos sonoros gerados por IA nos cortes (hoje a fábrica já gera efeitos simples, de graça)
- **Custo:** R$ 0 (usa o mesmo plano)
- **Tempo seu:** 3 minutos
- **Quando:** quando der
- **Minha recomendação:** fazer quando puder (nota 60)

A chave atual só tem permissão para voz. No site do ElevenLabs: **Developers → API Keys → Create key**, marque **Text to Speech**, **Sound Effects** (sound_generation), **Music**, **Voices: Read** e **User: Read**. Copie a chave nova para o `.env`, na linha `ELEVENLABS_API_KEY=`, e me avise.

## [ ] Criar a conta gratuita do Viggle (US$ 1 de crédito: a régua de qualidade)
- **Para quê:** comparar os nossos modelos com um dos melhores modelos fechados de troca de personagem
- **Custo:** R$ 0. A conta nova ganha US$ 1 de crédito, que paga 100 segundos de vídeo
- **Tempo seu:** 5 minutos
- **Quando:** quando der; só faz falta na hora de dar nota aos modelos
- **Minha recomendação:** fazer (nota 80)

1. Abra https://docs.viggle.ai/v1/introduction e siga o link para criar a conta de API.
2. Crie uma chave de API e copie. Se pedir cartão, **não cadastre** e me avise.
3. No `.env`, cole depois de `VIGGLE_API_KEY=`. Salve e me avise.

## [ ] Gravar 2 clipes seus de 10 a 15 segundos, falando em português
- **Para quê:** material 100% seu para testar casos difíceis sem risco de direito autoral. O juiz independente (10/12/2026) apontou que ainda não existe nenhuma prova com **fala humana em português**: é o que falta para fechar a transcrição, as legendas e a dublagem (SPEC-005 e SPEC-006)
- **Custo:** R$ 0
- **Tempo seu:** 10 minutos
- **Quando:** quando puder; não trava o resto
- **Minha recomendação:** fazer (nota 80)

Fale em português, frases normais, e salve os dois arquivos na pasta `dados/insumos/meus-clipes/` (ou me mande pelo chat). Ao me entregar, diga "pode usar minha voz e imagem nos testes".

1. Celular em pé (vertical), boa luz, você falando para a câmera, da cintura para cima.
2. Clipe 1: fala normal, gesticulando.
3. Clipe 2: segurando um objeto (copo, caixa, celular) e mostrando para a câmera.
4. Salve os arquivos na pasta `dados/insumos/meus-clipes/` e me avise.

## [ ] Ler as 4 regras que eu assumi e dizer se concorda
- **Para quê:** são decisões de negócio e de risco — são suas, não minhas
- **Custo:** R$ 0
- **Tempo seu:** 3 minutos
- **Quando:** antes de publicarmos qualquer vídeo
- **Minha recomendação:** manter as quatro (nota 90)

1. **Direitos:** todo vídeo importado tem um campo "direitos de uso". Vídeo de terceiros entra como *referência*: modelamos o formato (ritmo, estrutura, enquadramento) e trocamos pessoa, voz, cenário e texto. Republicar o vídeo de outra pessoa quase igual dá derrubada e processo.
2. **Selo de IA:** todo vídeo publicado sai marcado como feito com IA. Instagram, TikTok e YouTube exigem, e a Meta anunciou punição para quem esconde.
3. **Sem título falso:** personagem sintético não se apresenta como "Dr." nem como profissional com registro que não existe.
4. **Contas:** não crio contas de rede social em massa por robô. As contas são suas, conectadas por você.

## [ ] Só quando eu avisar: colocar os US$ 10 no RunPod (a placa de produção)
- **Para quê:** rodar os modelos abertos por conta própria — é o caminho do "preço de custo" e dos 200 vídeos por dia
- **Custo:** US$ 10 pré-pagos (cerca de R$ 57, mais o IOF do cartão). É o orçamento inteiro de agora; eu travo a fábrica em US$ 9 e deixo US$ 1 de folga
- **Tempo seu:** 10 minutos
- **Quando:** **não agora.** Só depois que a nossa instalação estiver funcionando de graça no Modal. Eu aviso aqui e no chat
- **Minha recomendação:** guardar os US$ 10 para este passo, e não gastar antes (nota 90)

**Por que aqui.** Com US$ 10 no RunPod alugamos uma placa RTX 5090 por cerca de 14 horas (US$ 0,69 por hora, preço pesquisado em 09/12/2026). Isso paga a comparação dos modelos abertos e ainda sobra para dezenas de clipes. O que eu construir para isso é o mesmo caminho da produção: nada é jogado fora depois.

**O que esperar, sem promessa.** Pela pesquisa, cada minuto de vídeo pronto deve custar entre R$ 1 e R$ 19 (o mais provável é perto de R$ 4). Parte do crédito vai embora ligando a máquina e baixando os modelos a cada sessão (uns US$ 0,25 por vez). Minha estimativa: de 5 a 12 minutos de vídeo pronto com esses US$ 10. O número de verdade só sai medindo — e medir é justamente o objetivo.

**Proteções.** O crédito é pré-pago: quando acaba, para. A placa é criada com hora marcada para desligar e eu confiro que desligou. Nada fica guardado cobrando aluguel entre uma sessão e outra.

1. Abra https://www.runpod.io e crie a conta.
2. Em **Billing**, adicione US$ 10 com cartão de crédito comum. **Deixe a recarga automática desligada** ("Auto-Pay" / "Automatic payments").
3. Em **Settings → API Keys**, crie uma chave com permissão de leitura e escrita e copie.
4. No VS Code, abra o arquivo `.env` e cole depois de `RUNPOD_API_KEY=`.
5. Me avise. Eu te digo o novo valor de `FABRICA_SPEND_CAP_USD` (o teto da fábrica) para cobrir os US$ 9 deste passo.

## [ ] Só quando houver mais orçamento: US$ 10 no fal.ai (régua de qualidade)
- **Para quê:** ver até onde a qualidade chega hoje, usando o melhor modelo fechado do mercado como comparação
- **Custo:** US$ 10 de recarga (cerca de R$ 57). Eu gasto no máximo US$ 5 sem perguntar de novo
- **Tempo seu:** 5 minutos
- **Quando:** não agora. Fica para a próxima verba; nesta rodada a régua é o Viggle, que é grátis
- **Minha recomendação:** esperar (nota 85 para esperar; 60 para fazer agora)

Por que não agora: US$ 10 no fal.ai compram de 4 a 13 clipes de 10 segundos e acabam. O modelo aberto que existe lá sai do ar em 04/01/2027, e o modelo fechado (H3 Max Recast, cerca de US$ 2,25 por 10 segundos) é caro demais para produção. Serve de **régua**, e régua pode esperar.

1. Abra https://fal.ai e entre com Google ou e-mail.
2. Em **Billing**, adicione US$ 10 de crédito (pré-pago: não cobra além disso).
3. Em **Keys**, crie uma chave e copie.
4. No `.env`, cole depois de `FAL_KEY=`. Se o teto `FABRICA_SPEND_CAP_USD` já estiver em uso, eu combino o novo valor com você antes. Salve e me avise.

## [ ] Ligar o GitHub (cópia de segurança do código)
- **Para quê:** hoje o código só existe nesta máquina
- **Custo:** R$ 0
- **Tempo seu:** 3 minutos
- **Quando:** opcional, esta semana
- **Minha recomendação:** fazer (nota 75)

1. No terminal do VS Code, digite `gh auth login` e siga as perguntas (GitHub.com → HTTPS → entrar pelo navegador).
2. Me avise. Eu crio um repositório **privado** e envio o código.

## [ ] Só se for minerar Instagram ou TikTok: arquivo de cookies para a coleta
- **Para quê:** o Instagram (e às vezes o TikTok) só mostra a lista de vídeos para quem está logado; o YouTube funciona sem isso
- **Custo:** R$ 0
- **Tempo seu:** 10 minutos
- **Quando:** só quando a tela **Mineração** disser que a rede "pediu login"
- **Minha recomendação:** esperar até precisar (nota 60). Use uma conta secundária, não a sua principal: a rede pode bloquear contas que fazem coleta.

1. No Chrome, entre na rede com a conta secundária.
2. Instale a extensão "Get cookies.txt LOCALLY" e, com a rede aberta, exporte o arquivo `cookies.txt`.
3. Guarde o arquivo numa pasta sua, fora do projeto (ex.: `C:\Users\amand\segredos\cookies.txt`).
4. No `.env`, acrescente a linha `FABRICA_COOKIES_FILE=` seguida do caminho do arquivo. Salve.
5. Esse arquivo vale como senha: não mande para ninguém. Quando a coleta voltar a pedir login, repita os passos 2 e 3 (ele vence).
