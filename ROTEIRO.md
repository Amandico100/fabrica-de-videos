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
- **Situação:** a fazer
- **Entrega:** a mesma pessoa de frente, de lado e de corpo inteiro, com nota de semelhança em cada imagem; cada tomada usa a imagem que combina com o enquadramento
- **Depende de:** token do Hugging Face para gerar as imagens de verdade. Custo: R$ 0
- **Tamanho:** 4 a 5 dias (a parte que não depende de chave vem primeiro)
- **Documento:** SPEC-004 (reescrita)

Hoje a fábrica guarda uma imagem só por personagem. Basta para uma tomada de frente; não basta para virada de rosto e corpo inteiro.

## Voz e boca
- **Situação:** a fazer
- **Entrega:** voz nova da personagem, em português ou outro idioma, com a boca acompanhando
- **Depende de:** modelo campeão escolhido
- **Tamanho:** 3 a 4 dias
- **Documento:** SPEC-005 (a escrever)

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

Roda nesta máquina, de graça (13 s de vídeo ficam prontos em menos de 1 minuto). Prova feita com rosto de pessoa de verdade e voz sintética. Falta: você ouvir os efeitos e dizer se gosta, e testar com fala de gente de verdade. No painel, são as caixas "Jogo de câmeras" e "Acabamento de som" ao criar um trabalho.

## Roteiro novo e chamada final
- **Situação:** a fazer
- **Entrega:** texto reescrito para a sua oferta, chamada final do projeto, versões por idioma
- **Depende de:** saber qual é o primeiro projeto real (tarefa 4)
- **Tamanho:** 2 dias
- **Documento:** SPEC-007 (a escrever)

## Juiz automático de qualidade
- **Situação:** a fazer
- **Entrega:** cada vídeo recebe nota antes de chegar em você; o que sai ruim é refeito sozinho
- **Tamanho:** 3 dias
- **Documento:** SPEC-008 (a escrever)

Sem isto, 200 vídeos por dia significam 200 vídeos para você assistir.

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
