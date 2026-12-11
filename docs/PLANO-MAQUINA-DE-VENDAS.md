# Plano da máquina completa de vendas

Escrito em 2026-12-11 pelo líder técnico (Claude), a pedido do Amandus. Responde à mensagem dele de 11/12 (registrada na seção 0 de `docs/VISAO-DO-DONO.md`).

**Como foi feito:** seis pesquisas independentes em paralelo (R19 a R24, em `docs/pesquisa/`), síntese do líder técnico, um juiz e um time vermelho novos (pareceres em `docs/specs/pareceres/`), uma rodada de correção e a conferência de um juiz novo. Gasto: US$ 0.

**Como ler os números:** 📊 medido ou publicado · 🧮 calculado (a conta está no relatório citado) · 💭 estimativa. Câmbio usado nas nossas medidas: R$ 5,73 por dólar.

**Limite desta versão:** a cota de buscas na web das pesquisas acabou no meio. O que ficou sem confirmar está na seção 14 e em cada relatório. Nenhuma decisão de dinheiro deste plano depende de um ponto não confirmado sem que isso esteja dito.

---

## 1. O plano em uma página

1. **A máquina que você descreveu não existe pronta no mercado.** Quem gera vídeo não posta nem mede; quem posta não gera. Os concorrentes cobram de R$ 10 a 94 por minuto de vídeo 🧮 (R24). A sua meta (R$ 2 a 4) é de 2,5 a 47 vezes mais barata. O espaço é real.
2. **O dinheiro mais rápido está em afiliado do TikTok Shop Brasil**, com moda feminina/plus size e casa/cozinha (nota 82). É o que a sua amiga já provou: 📊 R$ 6,1 mil de comissão em um mês, com um vídeo de 9 segundos, rotulado como IA, fazendo 70% do resultado.
3. **Decisão principal: parar de afunilar o vídeo do especialista e construir a máquina agora**, começando pelos formatos mais baratos e de menor risco. A qualidade do especialista continua evoluindo em paralelo, com testes pequenos. Motivo na seção 3.
4. **Quase todo o resultado vem de poucos vídeos.** Só uns 5% passam de 10 vezes a mediana da conta (R23). Por isso o que dá dinheiro é o ciclo "testar barato → medir em 24 a 72 horas → repetir o que pegou", e não um vídeo perfeito.
5. **O que limita a escala são as regras das redes, não o custo do vídeo.** O volume seguro é de 1 a 3 vídeos por dia por conta 💭. Os 200 vídeos por dia vêm de muitos projetos × várias redes × idiomas, e não de 200 vídeos numa conta.
6. **Organização do painel:** o seu "aplicativo" vira **Formato** (um cartão que você escolhe). No topo fica o **Projeto** (o negócio), com contas, ofertas e personagens. Assim personagem, voz e produto são feitos uma vez e servem a todos os formatos (seção 6).
7. **Custo por vídeo (seção 2 e 5):** de R$ 0,01 a 0,40 nos formatos de montagem, R$ 0,15 a 1,60 no manequim, R$ 0,50 a 1,00 no produto na mão, e cerca de R$ 1 a 3 por vídeo de 15 a 20 segundos no especialista modelado. A sua ideia "primeiro vídeo R$ 1,50, variações R$ 0,20" fecha a conta nos formatos sem rosto.
8. **Quatro coisas que eu não vou construir, e o que entra no lugar** (seção 11): robô que cria contas, sósia de famoso, "doutor" de IA dando conselho de saúde e reaproveitamento das cenas de vídeo dos outros. Todas derrubam contas ou geram processo; cada uma tem uma alternativa que funciona.
9. **Dinheiro para começar:** os US$ 10 no RunPod e cerca de US$ 5 no Vast.ai que você já tinha previsto, mais R$ 200 a 500 em amostras de produto 💭. As provas pagas dos formatos novos somam cerca de US$ 3,6 a 5,1 (seção 12).
10. **Primeira fatia que já pode vender: cerca de 2 semanas de construção** 💭 (seção 12). As suas decisões estão na seção 13, cada uma com recomendação e nota.

---

## 2. Onde estamos e quanto custa cada vídeo

### 2.1 O que já existe e funciona

| Peça | Situação | Serve para |
|---|---|---|
| Motor (trabalhos, etapas, refazer um trecho, portões de aprovação, custo por tentativa) | pronto | todos os formatos |
| Painel (projetos, fontes, personagens, padrões, comparação lado a lado) | pronto | base das telas novas |
| Catálogo de modelos e trava de gasto | pronto | trocar de modelo sem mexer no resto |
| Mineração de perfis (acha vídeos fora da curva e baixa) | pronto para YouTube; falta TikTok e Instagram | agente de inteligência |
| Legenda palavra por palavra, jogo de câmeras, acabamento de som | pronto | todos os formatos |
| Narração, tradução e dublagem em inglês e espanhol | funciona; falta a boca acompanhar | vozes e idiomas |
| Ficha de personagem (mesma pessoa em todos os vídeos) | construída; falta gerar de verdade | formatos com pessoa |
| Juiz automático do quadro | pronto | revisão em massa |
| **Receita do especialista modelado** (personagem + cenário vivo + voz de IA) | provada em bancada, 5 segundos; **ainda fora do motor** | formato 1 |
| Fila em lote, kit do projeto, revisão em lote e publicação | especificadas e aprovadas por juiz; **não construídas** | a "máquina" |

Em uma frase: a fábrica de um vídeo existe; a máquina (lote, variações, postagem, métricas, inteligência) está desenhada e falta construir.

### 2.2 Quanto custa hoje o vídeo do especialista (formato 1)

Medido nas rodadas 4 e 5 (R15), por **minuto** de vídeo:

| Parte | Hoje, no RunPod | Com placa de preço Vast.ai |
|---|---|---|
| Gerar o personagem com a boca fiel | R$ 3,63 📊 | R$ 1,86 🧮 (falta medir lá) |
| Recorte para o fundo com vida (só em cena externa) | R$ 1,39 🧮 | R$ 1,39 🧮 |
| Imagem-base (uma por tomada) | R$ 0,80 cada 📊 (serviço pago) | R$ 0,01 a 0,10 cada 🧮 com modelo aberto (a provar) |
| Fundo com vida | R$ 0,35 🧮, uma vez por cenário | igual |
| Voz do personagem | menos de R$ 0,02 🧮 | igual |
| Full HD | grátis no modo simples; o modo bom e barato ainda está em aberto | igual |

O que isso dá por vídeo pronto 🧮, antes de refações (somar cerca de 30% 💭):

| Vídeo | Hoje | Com placa barata e imagem-base aberta |
|---|---|---|
| 1 minuto, 4 tomadas, cena externa | cerca de R$ 8,20 | cerca de **R$ 3,65** |
| 1 minuto, 4 tomadas, cena interna | cerca de R$ 6,80 | cerca de **R$ 2,30** |
| 15 segundos, 2 tomadas, cena externa | cerca de R$ 2,90 | cerca de **R$ 1,00** |

**O que falta para o formato 1 ficar "incrível e barato":** (a) placa pelo preço certo (conta no Vast.ai); (b) imagem-base por modelo aberto, na mesma sessão; (c) trecho longo com várias tomadas; (d) **fala nova sobre o vídeo modelado** (roteiro reescrito e outros idiomas, com a boca certa), que hoje é o ponto mais importante e ainda não foi testado; (e) Full HD barato; (f) levar a receita para dentro do motor.

### 2.3 Quanto custa cada um dos outros formatos

Calculado no R22 para uma placa de US$ 0,70 por hora. **Nenhum destes foi medido por nós ainda**; os quatro últimos precisam de prova em placa antes de eu prometer qualidade.

| Formato | Custo por peça 🧮 | Precisa de prova paga? |
|---|---|---|
| Texto + música ou narração sobre vídeo e fotos reais do produto | R$ 0,01 a 0,35 | não |
| Roupa dobrada com mãos; "achadinhos" em lista | R$ 0,05 a 0,40 | não |
| Carrossel "de revista" (3 a 8 fotos) | R$ 0,03 a 0,30 | pequena (US$ 0,15) |
| Produto na mão, com fundo e mãos trocados e o produto real colado de volta (15 s) | R$ 0,50 a 1,00 | sim (cerca de US$ 0,90) |
| Manequim com a roupa (10 s) | R$ 0,15 a 1,60, mais R$ 0,10 a 1,60 uma vez por peça | sim (cerca de US$ 1,16) |
| Apresentador de IA criado do zero (20 s) | R$ 0,30 a 2,80 | sim (cerca de US$ 0,90) |

Para comparar: um vídeo desses feito por uma pessoa custa de R$ 100 a 250 no Brasil 📊 (R22), e os serviços de IA prontos cobram de R$ 10 a 94 por minuto 🧮 (R24).

---

## 3. A decisão: afunilar mais ou construir a máquina?

**Decisão do líder técnico: construir a máquina agora.** Nota 92. Motivos:

1. **O dinheiro provado está em outro formato.** O resultado da sua amiga veio de vídeo de roupa e de produto, de 9 a 25 segundos, sem fala sincronizada. São formatos mais baratos e mais fáceis que o do especialista.
2. **Você já aprovou o nível do especialista** ("ficou bom, estamos num nível muito melhor"). O que falta nele são décimos no meu medidor e três peças de produção (trecho longo, fala nova, preço da placa). Nenhuma delas justifica segurar o resto.
3. **O que decide o resultado é o número de tentativas bem medidas.** Com 5% de vídeos vencedores, são precisos cerca de 45 vídeos por produto para ter 90% de chance de achar um (R23 🧮). Isso pede fila, variação, postagem e métrica. É exatamente o que ainda não está construído.
4. **As regras das redes mudam o desenho.** Selo de IA, variação de verdade e limite por conta precisam nascer dentro da máquina. Quanto antes ela existir, antes aprendemos com conta real.

**O que não muda:** o formato 1 continua sendo o diferencial técnico (ninguém mais modela vídeo a esse preço). Ele segue em trilha paralela, com uma pergunta paga por sessão, e entra na máquina na fatia 5 (seção 12).

**O que eu descarto com isso:** a rodada 6 como estava escrita (mais décimos de boca na mesma fala). No lugar dela entram as provas dos formatos novos e o teste da fala nova.

---

## 4. De onde vem o dinheiro

### 4.1 Ordem de ataque (R19)

| # | Fonte | Nota | Primeiro real 💭 | O que você fornece | Risco principal |
|---|---|---|---|---|---|
| 1 | **Afiliado TikTok Shop Brasil**: moda feminina e plus size, casa e cozinha | **82** | 3 a 6 semanas em conta nova; antes, numa conta que já vende | conta habilitada, CPF, material real dos produtos | produto no vídeo diferente do real |
| 2 | **Vender pacotes de vídeos para lojistas** (Brasil agora; em dólar depois) | **75** | 1 a 3 semanas | definir preço, oferecer a 3 lojistas | cliente usar o vídeo de forma enganosa (resolve-se em contrato) |
| 3 | **O mesmo vídeo com link de Shopee e Mercado Livre** em Reels, Shorts e Kwai | **70** | 4 a 8 semanas | contas de afiliado | comissão menor; link fora do aplicativo converte menos |
| 4 | **Infoproduto próprio com personagem em nicho seguro** (cozinha, organização, idiomas, uso de IA no trabalho, pets) | 65 | 4 a 8 semanas | tema, conta na Kiwify ou Hotmart, revisar o ebook | página prometer demais |
| 5 | Campanhas que pagam por visualização (Whop / Content Rewards) | 55 | 1 a 3 semanas | conta e meio de receber em dólar | campanha acabar; algumas proíbem IA |
| 6 | ClickBank e Digistore24 em inglês e espanhol, nicho seguro | 50 | 6 a 10 semanas | conta e Payoneer | os campeões de lá são saúde e dinheiro: ficar fora |
| 7 | Amazon EUA em canais em inglês | 40 | 2 a 3 meses | cadastro e conta para receber | comissão baixa |
| 8 | Monetização das plataformas (YouTube, TikTok) | 35 | 3 a 6 meses | contas | paga pouco e pune canal "em massa" |

**Fica fora por enquanto:** afiliado do TikTok Shop nos EUA e no Reino Unido (não dá sem morar lá; o caminho limpo para o dólar é o item 2 e os itens 5 a 7), loja própria e dropshipping (capital e logística), Kwai como foco (regras não confirmadas) e monetização por visualização como objetivo (o YouTube Shorts paga cerca de R$ 0,25 por mil visualizações no Brasil 🧮).

### 4.2 A conta das metas (com a régua da sua amiga)

📊🧮 A conta dela rende **R$ 5,55 de comissão por mil visualizações** (R$ 6,1 mil ÷ 1,1 milhão). Conta nova deve render menos no começo 💭 (usei 40% disso no cenário fraco).

| Meta por mês | Visualizações necessárias | Vídeos (média de 3 mil cada 💭) | Custo de produção |
|---|---|---|---|
| R$ 5 mil | 0,9 a 2,3 milhões | 300 a 750 | R$ 60 a 900 |
| R$ 20 mil | 3,6 a 9 milhões | 1.200 a 3.000 | R$ 240 a 3.600 |
| R$ 100 mil | 18 a 45 milhões | 6.000 a 15.000 | R$ 1.200 a 18.000 |

**Leitura honesta:**
- O custo dos vídeos cabe em qualquer meta. O que trava é quantas contas reais existem e quanto cada uma pode postar.
- Uma conta com 1 a 3 vídeos por dia faz de 30 a 90 vídeos por mês. R$ 5 mil por mês pede várias contas, ou um vídeo que estoure. Não há como garantir qual vídeo estoura; dá para garantir o número de tentativas.
- Os primeiros 30 a 60 dias são de aprendizado, não de renda. Quem prometer outra coisa está chutando.
- R$ 100 mil por mês já é operação com gente revisando e dezenas de contas legítimas. É possível, mas é a etapa 3, não a 1.

### 4.3 Nichos para atacar primeiro (R19)

| Nicho | Nota | Observação |
|---|---|---|
| Moda feminina, plus size, conjuntos | 85 | prova real da sua amiga; devolução alta se a peça sair diferente do real |
| Casa e cozinha (utensílios, organizadores, garrafas) | 80 | devolução baixa; precisa do produto real em cena |
| Beleza e perfumaria (perfume árabe, body splash) | 75 | frasco tem de ser idêntico; conferir se o vendedor é regular |
| Moda praia e fitness | 70 | sazonal (praia: setembro a fevereiro) |
| Pet | 70 | funciona com mascote, sem risco de "pessoa falsa" |
| Eletrônicos e acessórios | 60 | público desconfia de imagem gerada |
| Infantil | 50 | não gerar criança realista |
| Saúde e suplementos | 15 | armadilha: regras das lojas, da Anvisa e do Código do Consumidor |

---

## 5. Os formatos: os seus três e mais sete

### 5.1 A tabela dos dez

Dificuldade para a IA: 0 = fácil, 100 = muito difícil (R22). "Ordem" é a ordem em que entram na máquina.

| Ordem | Formato | O que aparece | Custo por peça 🧮 | Dificuldade | Reaproveita |
|---|---|---|---|---|---|
| 1 | **Produto real + texto + música ou narração** (inclui "3 motivos") | vídeo ou fotos reais do produto, frases curtas, voz | R$ 0,01 a 0,35 | 10 a 20 | legenda, voz, montagem (já existem) |
| 2 | **"Achadinhos" em lista** | 3 a 6 produtos em sequência | R$ 0,05 a 0,40 | 25 | o mesmo |
| 3 | **Roupa como produto** (mãos e peças dobradas) | a peça real sobre superfície decorada | R$ 0,05 a 0,40 | 25 | fundo gerado |
| 4 | **Carrossel "de revista"** | 3 a 8 fotos do personagem com a peça | R$ 0,03 a 0,30 | 15 | ficha do personagem |
| 5 | **SEU FORMATO 3 — Produto na mão, sem rosto** (perfume no carro, moedor, quebra-ovo) | mãos usando o produto; fundo e mãos trocados; produto real | R$ 0,50 a 1,00 por 15 s | 55 | recorte e camadas da rodada 4 |
| 6 | **SEU FORMATO 2 — Manequim com a roupa** | corpo com a peça, giro, troca de cor | R$ 0,15 a 1,60 por 10 s | 65 | imagem-base, ficha |
| 7 | **Receita curta com o utensílio** | mãos cozinhando com o produto | como o 5 | 55 | o mesmo do 5 |
| 8 | **Mascote ou animal falante** (pet) | personagem claramente não humano | R$ 0,30 a 2,80 por 20 s | 60 | voz, ficha |
| 9 | **Apresentador de IA criado do zero** (é aqui que entra o "UGC") | pessoa falando para a câmera com o produto | R$ 0,30 a 2,80 por 20 s | 75 | ficha, voz, produto colado |
| 10 | **SEU FORMATO 1 — Especialista modelado** | o nosso personagem com a atuação de um vídeo real | cerca de R$ 1 a 3 por 15 a 20 s | 65 | tudo o que já provamos |

Os "cinco formatos fáceis a mais" que você pediu são os de ordem 1, 2, 3, 4 e 7 (e ainda o 8). Outros dois ficam como serviço, não como formato: **dublar vídeos campeões de lojistas para espanhol e inglês** (nota 65) e **vídeos para negócios locais** (nota 60).

**Formatos que a máquina não faz com IA:** antes e depois de beleza ou saúde, depoimento de "cliente" inventado e bastidor de pedidos inventado. São proibidos pelas lojas e pelo Código do Consumidor. Só com material real.

### 5.2 A regra do produto idêntico (seu formato 3)

Você disse: "o produto não pode ser mudado". A pesquisa confirma que a IA não consegue garantir isso sozinha: os modelos de vídeo inventam de 36% a 54% do texto em volta do rótulo 📊, e o melhor acerta 56 de 100 ao copiar um texto 📊 (R22). As lojas também exigem o produto fiel.

**Como a máquina resolve:** o produto entra sempre com imagem real e nunca é redesenhado.

1. Parte-se de um vídeo ou de fotos reais do produto (do vendedor, de amostra, ou 20 segundos filmados no celular).
2. A IA troca o que pode mudar: fundo, bancada, luz, mãos, cor de pele, voz, texto, gancho.
3. O produto real é recortado e colado de volta por cima, quadro a quadro.
4. Antes de publicar, um leitor automático compara o texto do rótulo no vídeo final com a foto real. Se houver diferença, o vídeo é recusado.

Isso pede **material real de cada produto**. É uma pergunta para você na seção 13.

**De onde não pode vir o produto:** do vídeo de outro afiliado. Usar as cenas de outra pessoa, mesmo trocando fundo e voz, é reprodução e precisa de autorização (Lei 9.610, art. 29; R20), e o TikTok Shop pune conteúdo não original com comissão congelada e banimento.

### 5.3 Variações: a sua conta de R$ 1,50 e R$ 0,20

A ideia fecha, com uma condição. O vídeo-base guarda as camadas separadas (personagem ou mãos, produto, fundo, voz, música, legenda). Cada variação mexe só no que é barato (R22 🧮):

| O que muda | Custo |
|---|---|
| Texto na tela, legenda, música, ordem dos cortes, chamada final, capa | até R$ 0,02 |
| Voz e narração novas (vídeo sem rosto) | R$ 0,01 a 0,20 |
| Idioma (vídeo sem rosto) | R$ 0,02 a 0,20 |
| Gancho novo nos 3 primeiros segundos | R$ 0,05 a 0,40 |
| Fundo e cenário novos | R$ 0,05 a 0,40 |
| Voz ou idioma com a boca aparecendo | R$ 0,25 a 0,50 |
| Cor da peça no manequim | R$ 0,10 a 0,80 |
| Personagem, mãos ou corpo novos | custo cheio (R$ 0,60 a 1,60) |

**A condição:** o TikTok Shop proíbe vídeos "quase idênticos" e as redes punem a conta inteira por variação rasa. Cada variação publicada muda **pelo menos duas coisas de verdade**: primeira cena, primeira fala, voz, cenário ou ordem. Trocar só a música não conta. Mudança invisível para enganar o detector é violação e a máquina não faz.

**Formatos sem rosto variam mais barato**, porque a voz muda sem tocar no vídeo.

### 5.4 Respostas diretas às suas perguntas

- **Vale pôr ganchos virais? Sim.** Metade do efeito de um vídeo acontece nos 2 primeiros segundos 📊 (TikTok, R23). O gancho de preço ("SIM, custou só 23,90") é o que mais aparece entre os vencedores na maior base publicada. A máquina testa de 3 a 5 ganchos por vídeo-base, de tipos diferentes (preço, curiosidade ou erro, identificação), sempre mudando a primeira cena e a primeira fala. O R23 traz 54 modelos de frase.
- **Versão com e sem gancho?** Não vale gastar tentativa em versão sem gancho. Vale testar ganchos diferentes entre si.
- **Vídeos de roupa sem rosto: é porque vende mais ou porque é mais fácil?** Não existe estudo publicado. O motivo provável é praticidade e privacidade de quem grava 💭. Para nós, sem rosto é mais barato e tem menos regra (não há boca nem "pessoa de IA"). Mas o campeão da sua amiga tem rosto. A máquina começa com 40% só o corpo, 40% com rosto e 20% editorial, e as métricas decidem.
- **Simples ou glamouroso?** A mesma coisa: o teste decide. O quarto simples parece "gente como a gente", que é o que os perfis de afiliado usam.
- **Carrossel com 3 fotos "de revista"?** Custa centavos e vale como post separado, no dia seguinte a um vídeo que foi bem. Atenção: carrossel de fotos **não entra** como vídeo vendável do TikTok Shop (a loja exige movimento) 📊. Ele serve para Instagram e para crescer a conta.
- **Modelo parecida com atriz famosa?** Não. Explicação na seção 11.
- **Onde entra o UGC?** É o formato 9 (apresentador criado do zero) e o 10 (modelado de um vídeo real). Entram depois dos formatos sem rosto, porque são os mais difíceis.
- **Duração?** De 9 a 20 segundos para vender (não perde venda para vídeo mais longo 📊, R23). Acima de 1 minuto só para os programas que pagam por visualização.

### 5.5 O formato 1 daqui para a frente: modelar com palavras novas

Dois cuidados que a pesquisa trouxe para o especialista modelado:

1. **A fala do especialista é obra dele.** A lei protege palestras e falas (Lei 9.610, art. 7º) e não protege a ideia nem a estrutura (art. 8º). Por isso, em produção, a máquina **reescreve o roteiro**: mesma estrutura, mesmo ritmo, mesmas ideias, palavras novas, produto e chamada do seu projeto. Era a regra 1 que eu já tinha proposto ("trocamos pessoa, voz, cenário e texto"). Um advogado precisa confirmar o limite.
2. **Fala nova pede boca nova.** Com o roteiro reescrito (ou em outro idioma), a boca do vídeo original deixa de servir. Existem modelos abertos, com uso comercial permitido, que refazem a boca e a cabeça de um vídeo a partir de um áudio novo (R22). **Esse é o próximo teste do formato 1** e vale por dois: libera o roteiro reescrito e os idiomas.

Há um terceiro caminho, sem risco nenhum de direitos: uma pessoa (você ou um ator) grava o roteiro novo no celular e a máquina transforma no personagem. É a função "transformar o próprio vídeo", que você já pediu.

---

## 6. Como a máquina se organiza

### 6.1 A estrutura (nota 90; a sua ideia original ficaria com 55)

Você pensou em "aplicativo → projeto → vídeos". O problema: um mesmo negócio usa vários formatos, e com o formato no topo o personagem, a voz, o produto, a conta e as métricas teriam de ser repetidos em cada aplicativo. Nenhum dos líderes organiza assim (R24).

```
INSTALAÇÃO (uma pasta = um dono)
├── Biblioteca (serve a todos os projetos)
│     personagens com ficha e voz · vozes · cenários · roupas · músicas · referências
├── Formatos (os seus "aplicativos": cartões que você escolhe ao criar vídeos)
│     especialista modelado · manequim · produto na mão · achadinhos · carrossel · ...
└── Projetos (um por NEGÓCIO: nicho + mercado)
      ├── Padrões (personagem, voz, cenário, legenda, juiz, tetos de gasto)
      ├── Contas (rede + idioma + país + limite por dia + saúde)
      ├── Ofertas (produto ou infoproduto: link, material real, chamada, o que pode e não pode ser dito)
      ├── Fontes (vídeos de referência, com direitos)
      └── Campanhas = oferta × formato × contas
            └── Lotes → Vídeo-base → Variações → Publicações → Métricas
```

**Por que evita retrabalho:** formato novo entra como um cartão a mais, sem mexer no resto. Personagem, voz e cenário são feitos uma vez. A campanha junta o que se vende, como e onde, e é por ela que o botão "faça mais disto" funciona. Tudo isso encaixa no que já está construído (projeto, padrões, receitas, portões).

### 6.2 O que você configura uma vez e o que muda por vídeo

- **Uma vez por projeto:** nicho e país, personagem e voz, roupa e cenário padrão, ofertas com link e chamada final, contas e agenda, tetos de gasto, modo de automação, frases proibidas.
- **Por vídeo (a máquina preenche; você pode mexer):** a referência, o roteiro, o gancho, o cenário, o idioma, a conta e o horário.
- **Três modos por projeto:** manual (tudo espera você), semiautomático (o juiz aprova o quadro; o vídeo espera você) e automático (só a publicação espera). A publicação sempre fica com aprovação registrada.

### 6.3 Idiomas e países

- **O idioma é uma variação, não um vídeo novo.** O vídeo-base caro é feito uma vez; cada idioma custa voz, boca e legenda: cerca de R$ 0,25 a 0,40 por vídeo de 20 segundos 🧮 (R23), ou centavos quando não há boca na tela.
- **Uma conta por idioma e país, sempre.**
- **Projeto separado por país quando a loja muda** (TikTok Shop e Shopee são por país: produto, comissão e regra são outros).
- **Além da fala, a máquina troca:** texto na tela, moeda e preço, tamanhos, link local e chamada.
- **Ordem:** português do Brasil → espanhol do México → inglês dos EUA 💭. Dubla-se só o vídeo que já venceu aqui.

---

## 7. O ciclo completo, etapa por etapa

```
[1] Inteligência → [2] Campanha e lote → [3] Produção → [4] Variações
→ [5] Revisão em lote → [6] Publicação → [7] Medição → [8] "Faça mais disto" → volta ao [2]
```

### 7.1 Inteligência: o agente que sugere o que criar (R20)

**O que ele entrega:** uma fila de sugestões no painel. Cada cartão traz o produto (preço, comissão, link), três vídeos de referência com o gancho transcrito, o formato recomendado, de onde vem a imagem real do produto, o custo previsto e uma faixa de ganho estimado, sempre rotulada como estimativa. Quando aparecem três produtos fortes num nicho sem projeto, ele sugere o projeto novo. Você aceita, recusa ou edita.

**Como ele acha produto "antes de estourar":** uma nota de 0 a 100 que soma vendas acelerando, criadores novos entrando, vídeo pequeno vendendo muito, produto novo, boa comissão e preço, boa avaliação e pouca concorrência. A fórmula está pronta no R20. Falta uma peça: guardar o histórico diário (hoje o coletor guarda só a última leitura).

**Como ele estuda um vídeo vencedor:** transcreve, identifica o gancho, a estrutura em segundos, o texto na tela e o enquadramento. Custa de US$ 0,001 a 0,009 por vídeo 🧮, cerca de R$ 18 por mil vídeos.

**Quanto custa por mês:**

| Nível | O que usa | Custo | O que entrega |
|---|---|---|---|
| 0 | fontes oficiais grátis (afiliados Shopee, Mercado Livre, YouTube), os perfis que você indicar e os números da conta da sua amiga | R$ 0 | fila de produtos e de referências; sem vendas por vídeo do TikTok Shop |
| 1 | o nível 0 mais uma ferramenta de dados do TikTok Shop que o agente lê sozinho e um serviço de coleta terceirizado | cerca de R$ 280 🧮 | histórico diário, criadores novos, vídeos com venda estimada |
| 2 | duas ferramentas cruzadas, Brasil e EUA | cerca de R$ 1.370 🧮 | só quando houver vários projetos pagando a conta |

**Recomendação:** duas a quatro semanas no nível 0, depois o nível 1 quando houver a primeira comissão. Ferramentas de espionar anúncio pago (PiPiADS, Minea e parecidas) não servem para afiliado de vídeo orgânico.

**Limite:** coletar dados raspando as redes viola os termos delas. O agente usa API oficial e serviço terceirizado, nunca a conta que posta nem a internet da sua casa para raspar.

### 7.2 Contas: o que é automático e o que é seu (R21)

Você pediu criação automática de contas e configuração automática "para viralizar". A resposta honesta:

- **Criar conta por robô é proibido** pelos termos de TikTok, Meta, YouTube e Pinterest. O TikTok removeu 86 milhões de contas falsas em um trimestre 📊. Quando uma cai, caem as ligadas à mesma pessoa: todos os projetos de uma vez. **Não vou construir isso**, nem disfarce de aparelho ou de rede.
- **Ter várias contas legítimas, uma por marca, é permitido.** Criar à mão leva cerca de 10 minutos por projeto com 3 redes e de 25 a 40 minutos com 5 a 7 redes 💭.
- **"Configuração que faz viralizar" é quase toda dica de curso.** Não achamos base oficial para "aquecer conta". O que pesa de verdade é o próprio vídeo (quanto foi visto, revisto e enviado).

**O que a máquina faz por você (o "kit de conta"):** para cada projeto novo ela gera nome e sugestões de @, bio com as palavras que as pessoas buscam, foto de perfil, página de links com link rastreado, e uma lista de conferência por rede (tipo de conta, categoria, selo de perfil de IA, aviso de publicidade). Você cria a conta seguindo a lista, conecta uma vez, e daí em diante a máquina cuida de legenda, capa, selo de IA, aviso de publicidade, horário e limite diário em cada postagem.

### 7.3 Publicação em três fases (R21)

| Fase | Como posta | Custo por mês | Quando |
|---|---|---|---|
| 1 | pasta pronta com agenda por conta; no TikTok, o vídeo chega como rascunho e uma pessoa marca o produto da loja, escolhe a música e publica (cerca de 2 minutos por post 💭) | US$ 0 a 24 | já na primeira fatia |
| 2 | serviço de postagem já aprovado pelas redes, que repassa o selo de IA em TikTok, Instagram, YouTube, X e Threads; a pessoa só aprova | US$ 24 a 50 | com 2 a 6 projetos ativos |
| 3 | o mesmo em plano maior, ou dois fornecedores | cerca de US$ 147 a 200 | dezenas de projetos |

Regras fixas da máquina: nada é publicado sem aprovação registrada; selo de IA ligado por padrão (sua decisão; desde 2/12/2026 o Instagram tira das recomendações o vídeo realista de IA sem selo 📊); aviso de publicidade em toda postagem de afiliado (guia do CONAR de 2026 📊); arquivo limpo para cada rede, sem logotipo de outra.

**Cadência:** conta nova, 1 a 2 vídeos por dia; de 3 a 5 quando a conta tiver uns 30 posts e uma mediana firme 💭. O mesmo vídeo vencedor é repostado nas outras redes: isso é permitido e multiplica o alcance sem custo.

### 7.4 Métricas e o botão "faça mais disto" (R23)

- **A régua é a mediana da própria conta** (últimos 30 posts), não um número absoluto.
- **24 horas:** decide-se o gancho. Retenção nos 3 primeiros segundos abaixo de 70% da mediana tira aquele gancho da fila.
- **72 horas:** "promissor" é o vídeo com 3 vezes a mediana de visualizações, ou com envios no quarto de cima.
- **7 dias:** "vencedor" é o promissor que também vendeu na mediana da conta ou acima (régua inicial: R$ 5,5 de comissão por mil visualizações).
- **Vencedor dispara:** 3 a 5 ganchos novos, 1 a 2 ângulos novos, repostagem nas outras redes e candidatura a dublagem.
- **Produto sem vencedor depois de 40 a 60 vídeos:** arquivar.
- **Aviso de "conteúdo não original" numa conta:** 30 dias sem variação rasa nela.

De onde vêm os números: visualizações e retenção pelas APIs oficiais e pelo serviço de postagem; cliques por link rastreado próprio; vendas e comissão do TikTok Shop por arquivo exportado do painel do afiliado (não confirmei API para isso no Brasil); Hotmart e Kiwify por aviso automático de venda (a confirmar). Todos esses limites iniciais são 💭 e serão recalibrados com cerca de 300 vídeos reais.

---

## 8. Vozes e idiomas, passo a passo (R23)

**Por que a voz de teste saiu "um pouco rouca":** o conversor que usei trabalha com qualidade de som baixa (22 kHz), recebeu uma amostra curta e sintética, com poucos passos e sem ajuste de tom 💭. São causas conhecidas e têm conserto.

**O plano:**

1. **Prova de voz (uma sessão, US$ 1 a 2):** teste cego em português do Brasil com quatro ou cinco modelos abertos de licença comercial (VoxCPM2, Qwen3-TTS, ZONOS3-Mini, MOSS-TTS, Chatterbox), contra o ElevenLabs como régua. Dez frases comuns e três de venda. Você e mais dois ouvintes escolhem sem saber qual é qual. Na mesma sessão, refaço a conversão do vídeo que você ouviu com os consertos. Critério: ninguém achar a voz rouca nem de robô.
2. **Biblioteca de 50 a 100 vozes originais (US$ 8 a 12):** cada voz nasce de uma descrição ("mulher de 30 anos, voz calorosa, sotaque paulistano, fala como amiga contando um achado"), variando sexo, idade, tom, ritmo, sotaque e jeito. A melhor tomada vira a referência fixa daquela voz. Um teste automático garante que nenhuma voz é parecida com gente real nem com outra da biblioteca. **Nenhuma voz é copiada de pessoa real** sem autorização escrita.
3. **Ficha da voz ligada ao personagem:** uma voz por personagem e por idioma, a mesma do vídeo 1 ao 500.
4. **Humanização:** vem da voz desenhada com jeito de falar, do texto escrito como fala (pausas, hesitação leve) e de um acabamento de som leve. Fala nova é gerada direto na voz do personagem, sem a corrente dupla que causou a rouquidão.
5. **Idiomas:** dublar só os vencedores, com a mesma personagem falando o idioma novo; revisão de um nativo nos 20 primeiros roteiros de cada idioma.

**Custo no uso diário:** cerca de R$ 0,02 a 0,10 por minuto de fala 🧮. Voz é questão de qualidade, não de custo.

**Ponto em aberto:** se o TikTok Shop proíbe voz de IA em vídeo gravado ou só em transmissão ao vivo (as fontes discordam; no Brasil não foi confirmado). Enquanto não fecharmos, os primeiros vídeos de loja usam texto e música, ou uma voz humana gravada (a sua, que já converti bem).

---

## 9. O painel

Você pediu fazer e acompanhar tudo pelo painel. As telas, em ordem de importância (R24):

1. **Hoje:** o que precisa de você, gasto do dia contra o teto, publicações do dia por conta, alertas.
2. **Revisão em lote:** vídeos lado a lado com nota do juiz; aprovar, reprovar ou pedir correção pelo teclado.
3. **Sugestões do agente:** cartões "crie estes" e "faça mais disto", com custo previsto.
4. **Linha de produção:** lotes e vídeos, custo real contra o estimado.
5. **Projeto:** padrões, ofertas, contas, campanhas, resultados.
6. **Biblioteca:** personagens, vozes, cenários, roupas, músicas.
7. **Calendário:** semana por conta, arrastar para mudar, pausar uma conta.
8. **Resultados:** por vídeo, oferta, formato e projeto, sempre em "vezes a mediana da conta".
9. **Saúde das contas:** postagens contra o limite, quedas de alcance, avisos.
10. **Gastos:** por dia, projeto e provedor; reais gastos por real de comissão.

As telas 1 a 4 e 7 a 10 são novas. A 5 e a 6 crescem a partir do que já existe.

---

## 10. O que copiamos de quem já faz e o que usamos pronto (R24)

**Ideias copiadas dos líderes:**

| Ideia | De quem | Onde entra |
|---|---|---|
| Marca no topo, formato dentro | todos (Creatify, Arcads, MakeUGC, HeyGen) | estrutura da seção 6 |
| "Cole o link do produto" e saem 10 vídeos | MakeUGC, Creatify | cadastro de oferta e lote de 10 |
| Lote de variações de um vídeo-base | MakeUGC, Higgsfield Genjutsu | variações |
| Desempenho contra a própria média | ReelFarm | tela Resultados |
| Agente que propõe e espera aprovação | Creatify "Max" | tela Sugestões |
| Vendas por vídeo | Pippit (CapCut) | métricas |
| Personagem como bem de biblioteca | Arcads, HeyGen | Biblioteca |
| Rascunho como modo seguro de postagem | ReelFarm | publicação fase 1 |

**Peças abertas usadas inteiras:** FFmpeg (montagem), WhisperX e faster-whisper (transcrição e tempo das palavras), ComfyUI na placa alugada, pycaps (legenda animada), Shlink (link com contagem de cliques), LittleLink (página de links), yt-dlp (baixar a referência), ACE-Step (música com uso comercial declarado), Claude Agent SDK (o agente).

**Usadas como fonte de ideias, sem adotar inteiras:** MoneyPrinterTurbo (fluxo de narração com cenas de apoio).

**Evitadas por licença ou risco:** n8n (a licença proíbe revender), Remotion (pago para automação), programas AGPL modificados, provadores virtuais famosos (CatVTON, IDM-VTON e outros: uso não comercial), modelos de som não comerciais.

**Não vale construir:** orquestrador novo (o motor atual serve), postador por navegador automatizado, painel de analítica pesado, encurtador próprio, versão hospedada para vários clientes.

**Vender a estrutura depois:** o modelo que combina com "preço de custo" é a instalação própria por cliente com taxa de atualização (nota 85): o cliente paga a própria placa e as próprias chaves. O que já respeitamos desde agora: uma instalação = uma pasta, segredos fora do código, custo por projeto, formatos como peças trocáveis. Nada disso é construído agora.

---

## 11. O que eu não vou fazer, por quê, e o que entra no lugar

| Você pediu ou cogitou | Por que não | O que entra no lugar |
|---|---|---|
| Criar as contas automaticamente | proibido pelos termos das redes; o banimento leva todas as contas ligadas | kit de conta + criação guiada de 10 a 40 minutos por projeto; depois, tudo automático |
| Configurações "para viralizar" e aquecimento por robô | sem base oficial; automação desse tipo é proibida | lista de conferência por rede e foco no que as redes medem: o vídeo |
| Modelo "muito parecida" com atriz famosa | no Brasil, usar imagem identificável para vender gera indenização mesmo sem provar prejuízo (Código Civil art. 20; Súmula 403 do STJ, texto a conferir); nos EUA, "lembrar" a pessoa já basta; Meta e YouTube comparam rostos com famosos automaticamente (R23) | personagens originais com estilo definido (idade, biotipo, estética), conferidos por busca reversa antes de aprovar |
| "Dr." de IA vendendo em saúde, como perfil próprio | YouTube não monetiza persona de IA dando conselho de saúde ou finanças; TikTok Shop proíbe "médico" de IA; a Anvisa alertou em 21/07/2026 sobre médicos fictícios; personagem que se diz médico cai no Código do Consumidor e pode cair no Código Penal (R19, R24) | (a) o mesmo formato em nicho sem jaleco: cozinha, organização, idiomas, pets, uso de IA no trabalho; (b) em saúde ou finanças, parceria com profissional de verdade, que empresta rosto, voz e registro, aprova os roteiros e divide a receita |
| Reaproveitar as cenas do produto do vídeo de outro afiliado | reprodução sem autorização; conteúdo não original congela comissão | material real do vendedor, amostra, ou geração a partir das fotos do anúncio com o produto real colado |
| Repetir a fala do especialista palavra por palavra | a fala é protegida; a ideia e a estrutura não | roteiro reescrito (seção 5.5) |
| Mudanças invisíveis para o vídeo "parecer único" | o YouTube nomeia como violação; Instagram e TikTok rebaixam | variação criativa de verdade, que é o que a máquina sabe fazer barato |
| Depoimento de personagem ("eu usei e amei") | experiência inventada é publicidade enganosa | personagem apresenta o produto sem fingir experiência pessoal |

Nada disso é parecer jurídico. Os pontos que pedem advogado ou contador estão na seção 13.

---

## 12. Ordem de construção e provas pagas

### 12.1 Fatias (cada uma já deixa algo utilizável; tamanhos são 💭)

| Fatia | O que entrega | Tamanho |
|---|---|---|
| **1. Primeira venda** | Oferta e Conta no projeto (link de afiliado, link rastreado, aviso de publicidade, selo de IA); formatos 1 a 3 (produto real + texto, música ou narração; achadinhos; roupa dobrada); lote de 10; revisão em lote com aprovação registrada; pasta pronta com agenda por conta; métricas por vídeo (digitadas ou importadas) | cerca de 2 semanas |
| **2. Formatos da loja** | sessão de placa dentro do motor; produto na mão (formato 5) e manequim (formato 6), se passarem nas provas; carrossel; conferência automática do rótulo; variações em camadas com ganchos | 2 semanas |
| **3. Aprender sozinho** | campanha e experimento; tela Resultados com "faça mais disto"; agente de inteligência nível 0 com histórico diário; telas Hoje e Sugestões; kit de conta | 1 a 2 semanas |
| **4. Postar sozinho** | serviço de postagem aprovado, com selo de IA; métricas lidas por API; calendário e saúde das contas | 1 a 2 semanas |
| **5. Gente falando** | especialista modelado dentro do motor, com roteiro reescrito e fala nova; apresentador criado do zero; biblioteca de vozes; idiomas nos vencedores | 2 a 3 semanas |
| **6. Preparar a venda da estrutura** | biblioteca compartilhada, exportar e importar projeto, instalação para o primeiro cliente | 1 a 2 semanas |

A fatia 1 não depende de nenhuma prova paga: usa peças que já existem e material real do produto. As provas abaixo correm em paralelo a ela.

### 12.2 Provas pagas (uma pergunta por sessão, critério escrito antes)

| Prova | Pergunta | Custo 🧮 |
|---|---|---|
| P1 Produto colado de volta | num vídeo real de mãos com um produto de rótulo, dá para trocar fundo e mãos e devolver o produto real sem costura visível e com o rótulo igual? | US$ 0,71 a 0,90 |
| P2 Manequim | com três peças (uma estampada, uma plus size, um vestido), sai um giro de 10 segundos com a peça fiel em até três tentativas? Inclui comparação com um serviço pago | cerca de US$ 1,16 |
| P3 Vozes | teste cego de vozes em português e conserto da rouquidão | US$ 1 a 2 |
| P4 Fala nova | sobre o nosso vídeo modelado, um áudio novo (roteiro reescrito) fica com a boca certa? E um apresentador do zero de 20 segundos? | US$ 0,60 a 0,90 |
| P5 Carrossel e música | 8 fotos com o rosto consistente e a peça fiel; 10 músicas | cerca de US$ 0,15 (junto com a P2) |

**Total: cerca de US$ 3,6 a 5,1.** O saldo de hoje no RunPod é US$ 4,36. Com o seu depósito de US$ 10 sobra folga para repetir uma prova e para o primeiro lote de verdade. Cada sessão só roda depois de eu avisar no chat, e eu digo quanto custou.

### 12.3 Quanto custa manter a máquina por mês na etapa 1 (💭)

| Item | Valor |
|---|---|
| Produção: 300 vídeos dos formatos baratos | R$ 60 a 450 |
| Postagem | US$ 0 a 24 |
| Inteligência | R$ 0 |
| Leitura de vídeos e textos por IA | menos de R$ 30 |
| Amostras de produto (uma vez) | R$ 200 a 500 |

Menos de R$ 700 no primeiro mês, com as amostras. Nada disso é contratado sem aviso antes.

---

## 13. O que eu preciso de você

Cada item tem a minha recomendação, a nota e o efeito de cada opção. Nada disso para o projeto: enquanto você decide, eu começo a fatia 1 com a minha recomendação.

| # | Decisão | Recomendação e nota | Efeito de cada opção |
|---|---|---|---|
| 1 | Aprovar a ordem deste plano | **Construir a máquina agora, formatos baratos primeiro, especialista em paralelo (92)** | Sim: primeira fatia em cerca de 2 semanas. Continuar só afunilando o especialista (40): vídeo melhor, mas nada postando nem medindo |
| 2 | Primeiro projeto real | **Piloto com a sua amiga (90):** ela entra com a conta que já vende, a escolha de produtos e as amostras; a máquina entra com volume de vídeos; vocês combinam a divisão | Conta nova do zero (70): 3 a 6 semanas até poder vender. Pacotes de vídeos para lojistas (75): dinheiro mais rápido, pede você vendendo; pode correr junto |
| 3 | Material real dos produtos | **Pedir vídeos e fotos aos vendedores e separar R$ 200 a 500 para amostras dos 3 a 5 primeiros produtos (88)** | Sem material real, só os formatos de roupa a partir das fotos do anúncio; produto com rótulo fica fora |
| 4 | Perfil de especialista | **Nicho sem jaleco com personagem original (80)**, ou **parceria com profissional de verdade para saúde e finanças (85 nesses nichos)** | "Dr." de IA em saúde: eu não construo o personagem se apresentando como médico |
| 5 | Modelo parecida com famosa | **Não; personagens originais (95)** | Sósia: risco de indenização e de perder a conta |
| 6 | Contas | **Você (ou um assistente) cria as contas com o kit, 10 a 40 minutos por projeto (90)** | Robô de contas: eu não construo |
| 7 | Depósitos | **US$ 10 no RunPod e cerca de US$ 5 no Vast.ai agora (90)** | Sem eles: o saldo cobre só parte das provas e nenhum lote |
| 8 | Ferramenta paga de dados do TikTok Shop | **Esperar a primeira comissão (85)**; depois cerca de R$ 280 por mês | Assinar já (50): dado melhor antes de ter para onde postar |
| 9 | Chave nova do ElevenLabs e conta grátis para a régua de voz | **Fazer quando puder (70)** | Sem ela, a régua do teste de voz fica menor |
| 10 | Advogado e contador | **Uma consulta quando entrar a primeira comissão (80):** modelagem com roteiro reescrito, contrato de pacote de vídeos, como declarar renda de afiliado (MEI ou outro) | Sem consulta: seguimos só no que as regras escritas permitem com folga |
| 11 | Idiomas | **Português agora; espanhol do México e inglês quando houver o primeiro vencedor (85)** | Começar em três idiomas (45): triplica contas e revisão antes de saber o que vende |

---

## 14. O que não foi confirmado

A cota de buscas das pesquisas acabou antes do fim. Os pontos abaixo ficam como pendência de uma segunda rodada curta, e nenhum trava a fatia 1:

- Exigência oficial de seguidores e limite diário de vídeos do afiliado do TikTok Shop **Brasil** (relatos: 1.000 seguidores).
- Se a proibição de voz de IA do TikTok Shop vale para vídeo gravado (só confirmada para transmissão ao vivo).
- Se a marcação de produto por API e a API de afiliado do TikTok Shop estão abertas no Brasil.
- Regras e API do Kwai e da Shopee Vídeo; versão brasileira das regras de IA da Shopee.
- Preços oficiais de várias ferramentas pagas (alguns vieram de relatos).
- Velocidade real dos modelos novos numa placa RTX 5090 (as contas da seção 2.3 usam números de terceiros): é o que as provas P1 a P5 medem.
- Nenhum modelo de voz aberto tem avaliação publicada em português do Brasil: decide o teste cego.
- Texto atual de alguns termos (Instagram, CONAR, Súmula 403): conferir na fonte oficial.
- Relatos de operadores de "afiliado de IA" não puderam ser lidos (Reddit bloqueia leitura automática).

---

## 15. Onde está a resposta de cada pedido seu

| O que você pediu | Seção |
|---|---|
| Panorama e custo de cada vídeo | 2 |
| Afunilar ou já montar a máquina | 3 |
| Monetizações e nichos mais rentáveis | 4 |
| Os 3 formatos, mais 5 fáceis, UGC, rosto ou sem rosto, carrossel, ganchos | 5 |
| Produto idêntico e variações baratas | 5.2 e 5.3 |
| Aplicativo → projeto → vídeos, ou melhor | 6 |
| Idiomas e países | 6.3 e 8 |
| Mineração, espionagem e agente que sugere | 7.1 |
| Contas por projeto e configurações | 7.2 |
| Postagem automática | 7.3 |
| Métricas e "faça mais" | 7.4 |
| Vozes, humanização | 8 |
| Tudo pelo painel | 9 |
| O que copiar do mundo e do GitHub | 10 |
| O que fica fora e por quê | 11 |
| Sequência e o que entra agora | 12 |
| As suas tarefas | 13 |

## Relatórios de base

- `docs/pesquisa/R19-monetizacao-e-nichos.md`
- `docs/pesquisa/R20-mineracao-de-produtos-e-videos.md`
- `docs/pesquisa/R21-contas-postagem-e-regras-das-plataformas.md`
- `docs/pesquisa/R22-formatos-de-video-e-producao-barata.md`
- `docs/pesquisa/R23-viralizacao-variacoes-vozes-e-idiomas.md`
- `docs/pesquisa/R24-quem-ja-faz-e-o-que-copiar.md`
- Medidas próprias: `docs/pesquisa/R15-modelo-aberto-na-placa-alugada.md` (seções 9 a 11)
