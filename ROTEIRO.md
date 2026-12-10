# O que falta até os 200 vídeos por dia

Esta lista aparece no painel em **O que falta**. Quem atualiza é o Claude, ao fim de cada bloco de trabalho.
Situações possíveis: `pronto`, `em andamento`, `esperando você`, `a fazer`.
"Tamanho" é estimativa de esforço do Claude (💭), não promessa de data.

## Motor da fábrica
- **Situação:** pronto
- **Entrega:** trabalhos divididos em tomadas, refazer só um trecho, aprovação do quadro antes do vídeo, registro de custo, tempo e classe de evidência
- **Documento:** SPEC-001

Funciona de ponta a ponta com o modelo simulado (sem IA). Falta só a prova com IA de verdade, que é a etapa "Primeiro vídeo transformado de verdade".

## Painel
- **Situação:** pronto
- **Entrega:** projetos, fontes, trabalhos, comparação lado a lado, pedir correção, catálogo de modelos, listas "Preciso de você" e "O que falta"
- **Documento:** SPEC-002

Conferido por teste automático da API e por um navegador de verdade clicando o caminho inteiro (criar projeto, enviar vídeo, aprovar quadro, pedir correção, ver a versão 2). Falta o seu olhar: o que está confuso para quem não é técnico.

## Trava de gasto e segurança
- **Situação:** pronto
- **Entrega:** nenhum modelo pago roda sem chave e sem teto; o painel só atende nesta máquina; chaves nunca aparecem em tela nem em erro
- **Documento:** SPEC-001, revisão independente

## Primeiro vídeo transformado de verdade
- **Situação:** esperando você
- **Entrega:** o mesmo clipe com outra pessoa, gerado por IA dentro da fábrica, com som e duração do original
- **Depende de:** token gratuito do Hugging Face (tarefa 1 em "Preciso de você")
- **Tamanho:** 1 a 2 horas depois do token
- **Documento:** SPEC-001, itens A7 a A9

O trabalho já está criado. Com o token no lugar é clicar em "Tentar de novo", aprovar o quadro e assistir.

## Escolher o modelo campeão medindo
- **Situação:** esperando você
- **Entrega:** o mesmo clipe refeito por cada modelo candidato, lado a lado, com nota, tempo e R$ por minuto medidos
- **Depende de:** três contas gratuitas (WaveSpeed, Modal e Viggle, em "Preciso de você"). Os seus US$ 10 só entram no fim, no RunPod, quando eu avisar
- **Tamanho:** 3 a 4 dias
- **Documento:** SPEC-003 (reescrita para o orçamento de US$ 10)

É aqui que o custo por minuto deixa de ser estimativa (R$ 1 a R$ 19) e vira número medido. Já prontos e testados sem internet: os provedores do WaveSpeed e do Viggle e a trava que impede vídeo de terceiros de sair desta máquina.

## Ficha de personagem
- **Situação:** em andamento
- **Entrega:** a mesma pessoa de frente, de lado e de corpo inteiro, com nota de semelhança em cada imagem; cada tomada usa a imagem que combina com o enquadramento
- **Tamanho:** falta cerca de 1 dia (calibrar a nota com o seu olho e medir em vídeo)
- **Documento:** SPEC-004 (aprovada por juiz independente, 90/100)

Pronto e testado: os dados do personagem (com as regras de não ser pessoa real, maior de 21 anos e sem título profissional), a conferência automática de semelhança que manda refazer sozinha a imagem ruim e para em você se não resolver, e o medidor de rosto local. **Primeira ficha de verdade feita (10/12/2026):** a personagem de demonstração "Lia", 4 rostos gerados por IA, 1 escolhido, e as 5 imagens da ficha mínima, todas aprovadas pelo conferente na primeira tentativa (notas de 0,58 no perfil a 0,89 no meio corpo), por US$ 0,31. Veja `dados/insumos/prova5/ficha.jpg`. **A tela "Personagem" no painel está pronta**: criar do zero, gerar rostos, escolher o rosto-mestre, montar e aprovar a ficha, com o custo antes. Falta: você fazer a busca reversa do rosto da Lia (ver "Preciso de você"), calibrar o limiar da nota com o seu olho (D3) e medir a ficha em vídeo (D6, precisa de modelo de vídeo).

## Criar por referência, no estilo Genjutsu
- **Situação:** em andamento
- **Entrega:** vídeo + personagem + referências de roupa, cenário e objeto + a frase "o que muda"; dois jeitos de refazer; várias versões; custo antes de gerar; comparação antes e depois arrastando uma barra
- **Depende de:** o vídeo final depende de um modelo de vídeo (token do Hugging Face ou WaveSpeed). O quadro já sai hoje
- **Tamanho:** falta 1 dia depois de haver modelo de vídeo
- **Documento:** SPEC-015

Pronto: a tela "Novo trabalho" nova, a aba "Referências" (até 30 imagens por projeto) e a troca no quadro. Provas reais com a chave da OpenAI: o personagem de teste na pose, roupa e cenário do original, e depois com a roupa de uma imagem de referência, em duas versões (cerca de US$ 0,05 por imagem). Veja `dados/insumos/prova2/comparar_quadros_openai.jpg` e `dados/insumos/prova3/comparar_roupa.jpg`. Falta: o quadro virar vídeo (modelo de vídeo), botão para escolher a versão vencedora e você dizer se o rosto convence.

## Criar vídeo do zero
- **Situação:** em andamento
- **Entrega:** você escreve o tema; a fábrica escreve o roteiro, desenha cada cena com o mesmo personagem, narra, monta com movimento de câmera, põe título, legenda e som
- **Tamanho:** falta 1 a 2 dias (trilha de fundo, tela de aprovar roteiro e imagens no painel)
- **Documento:** SPEC-007

Primeira prova real: vídeo de 20 segundos, três cenas, mesma pessoa nas três, por US$ 0,14. Assista em `dados/saidas/job_07d2a0bfdac3/v0/video.mp4`. Hoje é vídeo de imagens paradas com movimento de câmera; pessoa se mexendo e falando depende de um modelo de vídeo. Também aceita um vídeo existente para "modelar o roteiro" (mesma estrutura, conteúdo novo), só de vídeo seu ou licenciado.

## Voz e idiomas
- **Situação:** em andamento
- **Entrega:** narração nova, legenda traduzida e dublagem em outro idioma, com a boca acompanhando
- **Depende de:** a boca acompanhar a fala depende de um modelo de vídeo
- **Tamanho:** falta 2 a 3 dias depois de haver modelo de vídeo
- **Documento:** SPEC-005

Funciona de verdade hoje: narração (ElevenLabs), legenda traduzida e dublagem em inglês e espanhol com a fala encaixada no tempo de cada frase (cerca de US$ 0,015 por dublagem de 20 segundos). Ouça em `dados/saidas/job_c5db9181f418/v1/video.mp4` (inglês). Faltam: a boca acompanhar, clonar a voz original (a chave atual não permite) e você ouvir e aprovar.

## Análise em camadas do vídeo original
- **Situação:** em andamento
- **Entrega:** transcrição, legenda nova, cartões e textos de tela refeitos no lugar certo
- **Tamanho:** falta 1 a 2 dias (cartões e textos de tela; corrigir a transcrição à mão)
- **Documento:** SPEC-006

Já funciona nesta máquina, de graça: a fábrica ouve o vídeo, escreve o que foi falado e queima a legenda com a palavra do momento em destaque. Testado com voz sintética em português; falta testar com fala de gente de verdade.

## Jogo de câmeras e acabamento de som
- **Situação:** pronto
- **Entrega:** um vídeo de câmera única passa a alternar plano aberto e plano fechado no rosto, com corte nos fins de frase; volume no padrão das redes, efeitos sonoros nos cortes e trilha de fundo que abaixa sozinha quando há fala
- **Documento:** SPEC-014

Roda nesta máquina, de graça (13 s de vídeo ficam prontos em menos de 1 minuto). Provas feitas com voz sintética e, em 10/12, com fala de gente de verdade (vídeo de 77 s): os cortes agora preferem o fim da frase. Falta: você ouvir os efeitos e dizer se gosta; e resolver a legenda dupla quando o vídeo original já vem com legenda. No painel, são as caixas "Jogo de câmeras" e "Acabamento de som" ao criar um trabalho.

## Roteiro novo e chamada final
- **Situação:** em andamento
- **Entrega:** texto reescrito para a sua oferta, chamada final do projeto, versões por idioma
- **Depende de:** saber qual é o primeiro projeto real (tarefa 4)
- **Tamanho:** 2 dias
- **Documento:** SPEC-007 (a escrever)

## Juiz automático de qualidade
- **Situação:** em andamento
- **Entrega:** cada vídeo recebe nota antes de chegar em você; o que sai ruim é refeito sozinho
- **Tamanho:** 3 dias
- **Documento:** SPEC-008

Sem isto, 200 vídeos por dia significam 200 vídeos para você assistir.

**Pronto para o quadro-chave (10/12/2026):** em "Novo trabalho" há a seção "Juiz automático". Você escolhe quem confere cada quadro antes de você: ninguém, o **rosto** (grátis, nesta máquina: confere se é o rosto do personagem), a **IA** (pago, centavos: um modelo olha o quadro original, o personagem e o quadro novo e dá nota de 0 a 10) ou os dois. Quadro reprovado é refeito sozinho, com o motivo escrito ("boca fechada; corrija"), até o limite de tentativas; se não resolver, para e espera você. O quadro chega até você com nota e motivo; ligando "seguir sem me esperar quando o juiz aprovar", o aprovado segue direto (é o que vai permitir lote). O custo antes de criar mostra o pior caso (todas as tentativas usadas). Falta: o juiz no vídeo pronto (precisa de modelo de vídeo), calibrar a nota mínima com o seu olho e uma prova com mais tomadas.

## Produção em lote
- **Situação:** a fazer
- **Entrega:** fila com placas alugadas só enquanto há trabalho, teto de gasto por dia, degraus de 10, 30 e 200 vídeos por dia
- **Depende de:** modelo campeão e juiz automático
- **Tamanho:** 4 a 5 dias
- **Documento:** SPEC-009 (a escrever)

## Coleta de vídeos de referência
- **Situação:** pronto
- **Entrega:** acompanhar perfis, guardar métricas e apontar os vídeos fora da curva para modelar
- **Documento:** SPEC-010

No projeto, aba "Mineração": cole o endereço de um perfil, veja quais vídeos estouraram (5 vezes ou mais acima do normal daquele perfil) e baixe os melhores como referência. Grátis. Prova feita no canal público da Blender no YouTube: 15 vídeos com visualizações, curtidas e comentários em 1 minuto, e um vídeo curto baixado em 7 segundos. Falta: testar TikTok e Instagram de verdade (o Instagram costuma pedir login; há uma tarefa sua para isso, só se precisar).

## Revisão em lote e publicação
- **Situação:** a fazer
- **Entrega:** aprovar muitos vídeos de uma vez e publicar com selo de IA
- **Depende de:** produção em lote
- **Tamanho:** 3 dias
- **Documento:** SPEC-011 (a escrever)

## Fábrica como conector
- **Situação:** a fazer
- **Entrega:** pedir vídeos à fábrica de dentro do Claude e de outras ferramentas
- **Tamanho:** 1 a 2 dias
- **Documento:** SPEC-012 (a escrever)

## Instalação para clientes
- **Situação:** a fazer
- **Entrega:** a fábrica instalada para um cliente pagante, com os dados dele separados dos seus
- **Depende de:** produção em lote
- **Tamanho:** 3 a 4 dias
- **Documento:** SPEC-013 (a escrever)
