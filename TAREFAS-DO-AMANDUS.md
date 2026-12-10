# Preciso de você

Esta é a lista do que só você pode fazer. Eu (Claude) mantenho este arquivo atualizado e ele também aparece no painel, na tela **Preciso de você**.

- **Nada aqui para o projeto.** Enquanto você não faz, eu sigo no que não depende de você.
- Está em ordem de importância: a de cima destrava mais coisa.
- Quando terminar uma, troque `[ ]` por `[x]` no título, clique em "Feito" no painel, ou só me avise no chat.
- Chaves e senhas vão **só** no arquivo `.env` (na raiz do projeto). Ele nunca entra no git.
- Custos em dólar são o **teto**. Eu aviso no chat cada vez que gastar.
- **Orçamento de agora (10/12/2026, noite):** RunPod US$ 5,96 (hoje à noite: US$ 1,05 nas provas da rodada 1, US$ 0,56 em 4 imagens-base, US$ 0,85 na rodada 2 e US$ 1,14 na rodada 3) · OpenAI ≈ US$ 5,77 · WaveSpeed US$ 0,04. Você disse que não põe mais dinheiro agora: eu uso só isso. Eu aviso no chat antes de cada gasto e depois digo quanto foi.

## [ ] Ouvir a sua voz na fala do Dr. Renan e ver os 3 vídeos da rodada 3 (5 minutos)
- **Para quê:** a troca de voz funcionou nas medidas (semelhança com a sua voz 0,81 a 0,85; duração idêntica à original), mas ruído, sotaque e "cara de robô" só o seu ouvido pega. E preciso da sua opinião sobre a boca a 24 quadros por segundo
- **Custo:** R$ 0 (a rodada custou US$ 1,14 do saldo e já está paga)
- **Tempo seu:** 5 minutos
- **Quando:** quando puder
- **Minha recomendação:** fazer (nota 96)

Arquivos em `dados/insumos/prova18/`:

1. `b/renan30_voz_dono_seedvc.wav` — 30 segundos da fala do Dr. Renan na sua voz. Parece você? Tem chiado, sotaque estranho, trecho robótico?
2. `b/medico_voz_dono_final.mp4` — vídeo completo: personagem novo, cenário novo, sua voz e corretor de boca.
3. `a/medico_24qps_lado.mp4` — o médico a 24 quadros por segundo (original à esquerda). A boca convence mais que a de ontem?
4. `a/medico_bar_scail2_lado.mp4` — o modelo concorrente no bar de praia.

## [ ] Decidir: abrir conta no Vast.ai e pôr cerca de US$ 5 (5 minutos)
- **Para quê:** a boca só fica fiel gerando 24 quadros por segundo, e isso custa R$ 5 por minuto de vídeo na placa do RunPod que conseguimos alugar (a opção barata do RunPod não tinha placa em nenhuma das 3 tentativas). No Vast.ai as placas mais rápidas (RTX 5090 e 4090) custam cerca de metade: a estimativa é R$ 2,5 por minuto, e R$ 1,3 a 1,7 com os ajustes de velocidade. Relatório: `docs/pesquisa/R18-placa-barata-e-confiavel.md`
- **Custo:** cerca de US$ 5 de depósito (o mínimo exato aparece na hora do cadastro)
- **Tempo seu:** 5 minutos: criar a conta em vast.ai, depositar e colar a chave de API no arquivo `.env` com o nome `VAST_API_KEY`
- **Quando:** nos próximos dias; enquanto isso eu meço a velocidade dessas placas no próprio RunPod, com o saldo que já existe
- **Minha recomendação:** fazer (nota 80). Efeito: abre o caminho mais provável para chegar perto dos R$ 2 por minuto com boca fiel. Sem a conta, fico restrito ao RunPod: boca fiel a R$ 4 a 5 por minuto, ou boca mediana a R$ 2,6

## [ ] Assistir os 5 vídeos da rodada 2 e dar nota (5 minutos)
- **Para quê:** você deu nota 6 ao médico no escritório e pediu boca mais fiel, cenário com vida, outros personagens e custo menor. A rodada 2 testou isso com o modelo aberto na placa alugada. Você pediu para avaliarmos juntos antes de mudar qualquer coisa: preciso do seu olho
- **Custo:** R$ 0 (a rodada custou US$ 0,85 do saldo do RunPod e já está paga)
- **Tempo seu:** 5 minutos
- **Quando:** quando puder; enquanto isso eu só pesquiso, não mudo a fábrica
- **Minha recomendação:** fazer (nota 98)

Os vídeos estão em `dados/insumos/prova17/` (original à esquerda, IA à direita):

1. `medico_bar_v2_480_4p_lado.mp4` — o médico num bar de praia.
2. `medico_ny_v2_480_4p_lado.mp4` — o médico na Times Square.
3. `lia_v2_480_4p_lado.mp4` — a Lia no lugar da Maiara.
4. `medico_v2_480_4p_30qps_lado.mp4` — o médico com a boca a 30 quadros por segundo.
5. `medico_v2_480_4p_sr1080.mp4` — o médico ampliado para Full HD.

Me diga no chat, para cada um: nota de 0 a 10 e o que mais incomoda (boca, rosto, pele, fundo parado, mãos). E qual dos três cenários você usaria de verdade.

**O que eu medi:** a boca passou no meu critério na Lia e no médico a 30 quadros; reprovou nos outros três. O fundo dos cenários novos se mexe pouco (o modelo anima a pessoa, não o lugar). Custo: R$ 2,9 a 3,1 por minuto de vídeo em 480p; a versão a 30 quadros custa R$ 12,9 e a ampliação soma R$ 3,7 — as duas ainda precisam baratear.

## [ ] Decidir: os vídeos publicados levam o selo "feito com IA" da rede social? (1 minuto)
- **Para quê:** Instagram, TikTok e YouTube pedem que vídeo realista feito com IA seja marcado como tal na hora de postar. Isso não muda o vídeo (a meta "sem dar para dizer que é IA" continua sendo a régua de qualidade); muda só uma caixinha marcada na publicação. Preciso saber a sua regra para desenhar a etapa de publicação
- **Custo:** R$ 0
- **Tempo seu:** 1 minuto
- **Quando:** antes de a fábrica começar a publicar (não trava nada agora)
- **Minha recomendação:** marcar o selo da rede em toda publicação (nota 88). Efeito: protege as contas de punição ou queda de alcance por omissão; o vídeo em si não muda. A outra opção, não marcar, deixa as contas expostas a remoção de vídeo e bloqueio quando a rede detectar

Me responda no chat: "marcar" ou "não marcar".

## [ ] Decidir: pôr mais crédito no RunPod para as próximas rodadas? (2 minutos)
- **Para quê:** cada rodada de teste na placa custa de US$ 1 a 2,50. O saldo é US$ 5,96 depois da rodada 3; depois da rodada 4 devem sobrar uns US$ 4. As rodadas seguintes (trecho longo de 30 a 60 s com várias tomadas, e o primeiro vídeo completo) pedem mais
- **Custo:** US$ 10 a 20 (você escolhe)
- **Tempo seu:** 2 minutos
- **Quando:** nos próximos dias; eu aviso quando o saldo chegar perto de US$ 2
- **Minha recomendação:** depositar US$ 15 (nota 82). Efeito: garante umas 8 a 10 rodadas, sem interrupção. Sem depósito, eu paro os testes pagos quando o saldo chegar a US$ 1 e sigo só no que é grátis (pesquisa, medidores, código da fábrica)

## [ ] Assistir a versão nova do seu vídeo e escolher qual rosto "é você" (5 minutos) — função secundária, sem pressa
- **Para quê:** você deu nota 4 de 10 ao teste de ontem. Refiz o mesmo trecho com modelo melhor, com as suas fotos como fonte do rosto e com um plano mais fechado. Preciso do seu olho em duas coisas que nenhuma medição decide: **o rosto é você?** e **a boca convence?**
- **Custo:** R$ 0 (a rodada custou US$ 3,77 do saldo do RunPod e já está paga)
- **Tempo seu:** 5 minutos
- **Quando:** hoje, se puder
- **Minha recomendação:** fazer (nota 98)

1. Abra `dados/insumos/prova14/dono_praia_v2_duas_cameras_IA_kling.mp4` (5 segundos, duas câmeras, com a sua voz). É o melhor de hoje.
2. Abra os dois "antes e depois": `dados/insumos/prova14/v2_kling_lado.mp4` (plano aberto) e `dados/insumos/prova14/v4_kling_medio_lado.mp4` (plano fechado).
3. Abra `dados/insumos/prova14/imagens_base_comparacao.jpg`: da esquerda para a direita, o rosto de ontem, a versão **A** (puxada do seu vídeo: mais magro e mais marcado), a versão **C** (puxada das suas fotos de 2 anos atrás, um pouco mais magro) e uma foto sua real.
4. Me diga no chat: **A ou C?** (ou "nenhuma: quero mais magro / mais velho / cabelo assim"). A boca convence no plano fechado? De 0 a 10, quanto vale agora?

**O que eu medi:** semelhança com as suas fotos reais: ontem 0,21 a 0,27 (outra pessoa); hoje 0,30 a 0,40 no Kling e 0,46 a 0,53 no Pruna (mínimo "mesma pessoa" 0,36; foto sua contra foto sua dá 0,55 a 0,62). A boca voltou a se mexer e acompanha a fala na maior parte do trecho, mas ainda **não passou** no meu critério mais rigoroso.

## [ ] Mandar 3 fotos ATUAIS do seu rosto (2 minutos)
- **Para quê:** as fotos de 2 anos atrás já tiraram o rosto de "outra pessoa" para "parecido". Para ficar "sou eu", o modelo precisa ver você como está hoje (mais magro, cabelo diferente). No vídeo gravado o rosto é pequeno e borrado: medi, e ele não serve como fonte
- **Custo:** R$ 0
- **Tempo seu:** 2 minutos
- **Quando:** quando puder; o projeto segue com as fotos antigas
- **Minha recomendação:** fazer (nota 92)

1. Com o celular, de frente para uma janela (luz no rosto, não atrás): uma de frente séria, uma de frente sorrindo, uma meio de lado. Sem óculos escuros, rosto ocupando boa parte da foto.
2. Salve na pasta `VIDEOS EXEMPLOS/AVATAR AMANDUS/` com "HOJE" no nome e me avise no chat.

## [ ] Regravar 20 segundos de teste, de perto e de frente para a luz (5 minutos)
- **Para quê:** é a mudança que mais pesa na boca e no rosto, e só você pode fazer. Medi os vídeos da sua pasta de exemplos: quando a pessoa vira outro personagem e fala, **o rosto ocupa de 16% a 40% da altura da tela**. No seu vídeo de teste ocupa 9,9%, com a janela atrás: a boca vira um borrão que nenhum modelo consegue copiar. Nenhum dos exemplos faz corpo inteiro com fala
- **Custo:** R$ 0 para gravar; uns US$ 0,70 do saldo do RunPod para eu rodar o teste (aviso antes)
- **Tempo seu:** 5 minutos
- **Quando:** quando puder; enquanto isso eu sigo com o vídeo que já tenho
- **Minha recomendação:** fazer (nota 96)

1. Fique **de frente para a janela** (a luz bate no rosto). Nada de janela atrás da cabeça.
2. Celular parado, em pé (vertical), na altura dos olhos, a uns 60 a 80 cm: aparece **da cabeça até a cintura**.
3. Fale por 20 segundos, com gestos, como no vídeo de teste. Pode ser qualquer texto.
4. Salve em `VIDEOS EXEMPLOS/VIDEO TESTE/` com "PERTO" no nome e me avise no chat.

**O que muda:** com o rosto grande e nítido, o modelo copia a boca de verdade e eu consigo medir a sincronia. O plano de corpo inteiro na praia eu gero a partir desse; o contrário não funciona. Relatório com as medidas: `docs/pesquisa/R11-regua-dos-exemplos.md`.

## [ ] Assistir a primeira troca de corpo inteiro e dizer o que achou (3 minutos)
- **Para quê:** é a primeira vez que a fábrica troca a pessoa toda (rosto, cabelo e corpo) mantendo gestos, fala e fundo. A sua opinião calibra a régua: está no caminho do nível Higgsfield ou falta o quê?
- **Custo:** R$ 0
- **Tempo seu:** 3 minutos
- **Quando:** hoje, se puder
- **Minha recomendação:** fazer (nota 95)

1. Abra `dados/saidas/job_ced28a89fc61/v2/comparacao.mp4` (original à esquerda, Lia à direita; modelo Wan 2.2 Animate pelo WaveSpeed, 480p).
2. Abra `dados/insumos/prova12/original_wan_scail_folha.jpg`: linha 1 o original, linha 2 o Wan, linha 3 o SCAIL-2 (o segundo modelo aberto, que perdeu: refez o fundo e errou expressões).
3. Me diga no chat: o rosto convence? os dentes? o cabelo? o que tem cara de IA?

## [ ] RunPod: conferir que a recarga automática está desligada (1 minuto)
- **Nota de 10/12/2026:** você disse que não quer recarga automática. Falta só você olhar na tela se o botão está mesmo desligado.
- **Para quê:** é a trava de fora. Se a fábrica errar a conta, o saldo pré-pago acaba e tudo para; com recarga automática ligada, não para
- **Custo:** R$ 0
- **Tempo seu:** 1 minuto
- **Quando:** hoje
- **Minha recomendação:** fazer (nota 95)

1. Abra https://www.runpod.io/console/user/billing.
2. Veja se **Auto-Pay** (recarga automática) está **desligado**. Se estiver ligado, desligue.

## [x] URGENTE: a conta da OpenAI ficou sem crédito (conferir o AutoBrokers e decidir a recarga)
- **Feito em 10/12/2026:** você pôs US$ 6. Eu uso com cuidado e aviso cada gasto.
- **Para quê:** em 10/12/2026, por volta das 12h, a OpenAI passou a responder "You have no credits remaining" para a chave que veio do documento de credenciais do AutoBrokers. **Se o AutoBrokers usa essa mesma conta, ele também está sem crédito agora.** Sem crédito, a fábrica não gera imagem, ficha, quadro-chave nem nota do juiz por IA (o resto continua: cortes, legendas, som, vídeo pelo Hugging Face)
- **Custo:** o valor da recarga que você escolher (mínimo da OpenAI: US$ 5)
- **Tempo seu:** 5 minutos
- **Quando:** hoje
- **Minha recomendação:** conferir o extrato já (nota 95); recarregar US$ 10 numa conta ou chave só da fábrica (nota 85)

1. Abra https://platform.openai.com/settings/organization/billing e veja o saldo e o extrato de uso (Usage).
2. **Confira o gasto da fábrica:** pelas minhas contas (uso informado × tabela de preço), a fábrica gastou cerca de **US$ 1,52** nesta chave entre 09/12 e 10/12. Se o extrato mostrar muito mais do que isso em imagens (`gpt-image`), me avise: quer dizer que a minha tabela de preço está errada.
3. Se o AutoBrokers usa esta conta, recarregue para ele voltar.
4. Para a fábrica, o ideal é uma chave separada (em https://platform.openai.com/api-keys, "Create new secret key", nome `fabrica`), com limite de gasto próprio. Cole no `.env` depois de `OPENAI_API_KEY=` ou me mande.

## [ ] Apagar o token antigo do Hugging Face (`VideoFactory`)
- **Para quê:** o token novo (limitado) que você mandou em 10/12/2026 já está em uso. O antigo tinha todas as permissões e passou por dois serviços de terceiros; apagá-lo encerra o assunto
- **Custo:** R$ 0
- **Tempo seu:** 2 minutos
- **Quando:** hoje, se puder
- **Minha recomendação:** fazer (nota 90)

1. Abra https://huggingface.co/settings/tokens.
2. Na linha do token `VideoFactory`, clique nos três pontinhos e em **Delete**. Deixe só o token novo.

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

## [x] Responder as perguntas em aberto (padrões, lote, postagem, ficha, produto, vídeo de terceiros)
- **Respondido em 10/12/2026:** você segue as 13 recomendações. Na 12, eu crio um produto de teste realista. Na 13, vídeo de outras pessoas pode ir à placa alugada e a serviços de geração quando melhora a qualidade (nunca entra no git e nunca é publicado como está).
- **Para quê:** são as escolhas de negócio que só você pode fazer. Enquanto você não responde, eu construo com a minha recomendação e tudo fica trocável depois — menos a 13, que eu não mudo sem você
- **Custo:** R$ 0
- **Tempo seu:** 5 minutos
- **Quando:** quando puder; só a 13 trava alguma coisa (modelar vídeo de outras pessoas)
- **Minha recomendação:** responder (nota 90). Pode ser só "concordo com tudo" ou "muda a 3 e a 7". As mesmas perguntas estão escritas no chat de 10/12/2026

| # | Pergunta | Minha recomendação | Nota |
|---|---|---|---|
| 1 | Roupa padrão do personagem | a "roupa assinatura" da ficha, trocável em qualquer vídeo | 80 |
| 2 | Cenário (você disse "você define") | cada projeto guarda de 1 a 5 cenários padrão, em modo fixo ou rodízio; em qualquer vídeo dá para pedir outro | 85 |
| 3 | Teto de gasto por vídeo nesta fase de testes | US$ 1 por vídeo de teste (até 15 s); em produção o teto sai da meta de R$ 2 a 3 por minuto | 75 |
| 4 | Teto de gasto por dia nesta fase | US$ 3 por dia | 75 |
| 5 | Quadro aprovado pelo juiz automático segue sozinho? | sim, depois de calibrar com você (uns 20 quadros); depois, 1 em cada 10 vai para você olhar | 75 |
| 6 | Caminho para 200 vídeos por dia | placa alugada (RunPod) com modelo aberto; serviço por chamada fica como régua e reforço | 85 |
| 7 | Como publicar | agora: pasta pronta + agenda por conta (a cada 30 min, 1 h, 5 h ou horários fixos); postagem automática entra na SPEC profunda de postagem | 80 |
| 8 | Por onde começar a postar | 1 marca, 3 redes, 3 posts por dia por conta | 75 |
| 9 | Aviso de IA | selo oficial da rede sempre ligado (protege a conta); frase extra "feito com IA" na descrição: não precisa | 70 |
| 10 | Nas 2 primeiras semanas, publicar só o que você assistiu inteiro? | sim | 80 |
| 11 | Ficha do personagem feita no seu ChatGPT e importada | sim, enquanto a API da OpenAI estiver sem saldo: eu entrego os pedidos prontos, você gera e joga as imagens numa pasta, a fábrica importa e confere | 85 |
| 12 | Produto do primeiro projeto de verdade | preciso de você: nome do produto, frase da chamada final (CTA) e a imagem da capa/mockup — ou me autorize a gerar o mockup (custo de uma vez, centavos) | — |
| 13 | **Vídeo de outras pessoas pode sair desta máquina para ser modelado?** Hoje a regra é "nunca". Só que a troca de pessoa acontece em placa de vídeo fora daqui | **A)** liberar só para a placa alugada (máquina nossa, temporária, apagada no fim): modela qualquer vídeo e o original não fica com ninguém — **nota 85, recomendo**. **B)** liberar também para serviços por chamada (WaveSpeed etc.): mais modelos, mas o original passa por servidor de terceiros — nota 60. **C)** manter: só vídeo seu ou licenciado — nota 30 | 85 |

**Números para você ter em mente (10/12/2026):** a troca de corpo inteiro pelo WaveSpeed custa US$ 0,04 por segundo em 480p (📊 medido: US$ 0,24 por um clipe de 5 s), ou cerca de R$ 13,60 por minuto. A sua meta de R$ 2 por minuto só fecha com modelo aberto em placa alugada; é o que estou medindo no RunPod.

## [ ] Fazer a busca reversa do rosto da Lia (personagem de demonstração)
- **Nota de 10/12/2026:** você disse "isso ficou bom" sobre a Lia. Entendi como aprovação do rosto. A busca reversa (passos 2 e 3 abaixo) continua sendo sua; se já fez, me diga "busca feita, pode aprovar".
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

## [x] Criar a conta gratuita do WaveSpeed (US$ 1 de crédito, sem cartão)
- **Feito em 10/12/2026:** você mandou a chave; está só no `.env`. Com o crédito grátis saiu a primeira troca de corpo inteiro (ver a tarefa "Assistir a primeira troca de corpo inteiro").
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

## [x] Gravar 2 clipes seus de 10 a 15 segundos, falando em português
- **Resolvido em 10/12/2026:** você liberou usar qualquer vídeo; o seu vídeo de teste (69 s falando) serve para a prova da legenda.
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

## [x] Só quando eu avisar: colocar os US$ 10 no RunPod (a placa de produção)
- **Feito em 10/12/2026:** você depositou US$ 10 (+ US$ 5 de bônus) e mandou a chave; está só no `.env`. Primeira prova (JoyAI 1.1 numa RTX 5090) rodou no mesmo dia com teto de US$ 3.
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

## [x] Ligar o GitHub (cópia de segurança do código)
- **Feito em 10/12/2026:** com a sua autorização, criei o repositório **privado** https://github.com/Amandico100/fabrica-de-videos e enviei o código (sem chaves e sem vídeos). Envio de novo a cada commit conferido.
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
