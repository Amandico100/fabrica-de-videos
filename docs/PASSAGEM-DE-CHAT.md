# Passagem de chat

Este documento é para o **próximo chat do Claude** que assumir a fábrica de vídeos. Ele substitui o histórico da conversa anterior. Escrito em 2026-12-10 (quinta), à tarde, pelo chat que termina.

Método copiado do AutoBrokers (lido, nunca editado): o chat que termina deixa o estado medido, o que não deve ser refeito, as decisões do dono, a fila e o **texto de abertura** que o dono cola no chat novo. O chat novo desconfia de tudo, inclusive dos números daqui, e confere antes de agir.

## ⚠️⚠️⚠️⚠️⚠️ Atualização de 2026-12-12 (sábado), tarde — vale mais que tudo abaixo

**Leia primeiro o item 000 do `ESTADO.md`** (ele resume o dia inteiro) e depois o item 00.

**O que mudou hoje:**
- O dono pediu: modelar qualquer UGC de produto com o produto perfeito, formato novo sem dificuldade, nada engessado, custo de cada coisa em cada nível sempre à vista. Ele não consegue mandar links; os exemplos estão em `VIDEOS EXEMPLOS/UGC EXEMPLOS/` (terceiros: nunca no git, nunca publicados como estão).
- **Dois UGC modelados pelo motor na placa** (skincare e escova), com os arquivos em `dados/provas/ugc_skincare/` e `dados/provas/ugc_cabelo/`, já mandados a ele no chat. **Falta a opinião dele** (pessoa, produto, voz). Não repita esses testes; o próximo é o que ele pedir depois de ver.
- **Receita `blocos`**, formatos em YAML, variação por eixos, decompositor, tela de custos, EchoTik, trava de terceiros por projeto, 720p na placa, cortes à mão: tudo no item 000.
- **Aprendido e medido:** rótulo pequeno só se sustenta em 720×1280 (2,64 vezes mais placa, só em placa de 48 GB, tomada com mais de 3,2 s fica muito lenta); imagem-base de 1 candidata sem juiz basta para UGC; cada corte seco pede uma imagem-base (é o maior custo); medidor de boca não mede tomada com menos de 3,5 s (medir o vídeo final montado com `--min-track 50`).

**Dinheiro (12/12, 15h):** RunPod US$ 12,24 (confira com `fabrica placa estado`); OpenAI cerca de US$ 1,1 (perguntei se ele quer pôr mais US$ 10; ver `TAREFAS-DO-AMANDUS.md`). Ele liberou testes "sem limitar, mas sem gastar tudo": continue avisando antes de cada gasto, com teto, e dizendo depois quanto foi.

**Fila sugerida:**
1. Ouvir o dono sobre os dois vídeos e ajustar o que ele apontar.
2. Cortar o custo da imagem-base (editor de imagem de código aberto na própria placa) e juntar vários vídeos numa sessão de placa.
3. Botão 480/720 no painel, por tomada (720 só onde o produto aparece); medir boca no vídeo final dentro do motor.
4. Bloco `cena_gerada` (estilo Pixar, mini drama com imagem criada); variações no plano sugerido a partir de vídeo.
5. Terceiro teste de UGC (fone: fala + closes de mãos) e um teste de `tela_de_aplicativo` com gravação real.
6. Defeitos abertos no fim do item 000 (link direto do painel, pausar trabalho, som do original no `b_roll`).

**Texto de abertura para o dono colar no chat novo (só troque o que mudou em relação ao de baixo):** o mesmo texto do bloco seguinte, trocando "o item 00 inteiro do ESTADO.md" por "os itens 000 e 00 do ESTADO.md".

## ⚠️⚠️⚠️ Atualização de 2026-12-12 (sábado), madrugada

**Onde estamos:** a máquina de vendas está construída de ponta a ponta no código e no painel, testada (bateria inteira verde na última conferência; confira o número no item 00 do `ESTADO.md`), e salva no GitHub. Leia, nesta ordem, antes de qualquer ação: `CLAUDE.md`; `ESTADO.md` **item 00 inteiro** (respostas do dono, o que cada frente entregou, veredito dele sobre áudio, rodada 4, validação paga); `docs/VISAO-DO-DONO.md` seção 0; `docs/specs/SPEC-021-contratos-da-rodada-4.md` (rotas novas).

**O que é real e o que é só simulado (não confundir ao falar com o dono):**
- Real e provado: formatos de loja (produto narrado, achadinhos, copy, 6 estilos); inteligência de mercado com fontes grátis; leitura pública de números de TikTok e YouTube; ficha no nível máximo com juiz; painel inteiro (passeios clicados com simulados numa cópia dos dados).
- Pronto no código, só testado com placa de mentira: voz por gravação pelo comando próprio (`audio.voice_convert`; o mesmo `voz.sh` já rodou de verdade dentro do modelar), criar voz do personagem, fala nova no modelar, apresentador de IA, camadas, vídeo com várias tomadas, nível máximo na placa.
- Só com dublês: publicar pelo painel (não há conta cadastrada; teste nunca publica).
- **Modelar em placa real: PROVADO em 12/12 de madrugada** (5 s do vídeo do dono, uma tomada, nível padrão, voz trocada; US$ 0,20 no total; placa apagada e conferida). Achou e corrigiu 5 defeitos reais; detalhes e o que NÃO foi provado no item 00 do `ESTADO.md`. O medidor de boca não serve para corpo inteiro (o original do dono também tira nota baixa): **falta a opinião do dono sobre rosto, boca e voz** (perguntado no chat e em `TAREFAS-DO-AMANDUS.md`).

**Veredito do dono sobre áudio (11/12, meia-noite):** só a troca de voz feita a partir de um áudio humano ficou boa; toda voz criada do texto (aberta ou ElevenLabs) e os vídeos de fala nova ficaram "muito abaixo". Padrão de voz = gravação de gente convertida para a voz do personagem. Não mostrar áudio a ele como "pronto" só porque o medidor passou. Pergunta aberta: nos vídeos de fala nova, o ruim era a voz, a boca ou os dois?

**Dinheiro:** RunPod US$ 3,56 em 12/12 às 3h (conferir com `fabrica placa estado`); OpenAI ≈ US$ 5,3. Depósito de US$ 10 no RunPod ainda NÃO feito. Todo gasto novo no RunPod espera o "liberado" dele, um teste por vez, com teto e critério escritos antes. Menores testes pagos já escritos estão no fim do item 00.

**Fila sugerida (o dono quer o máximo pronto no domingo 13/12, reunião com a amiga do TikTok Shop):**
1. **Demonstração já montada nos dados reais** (projeto `casa-e-cozinha`, 3 ofertas de demonstração com clipes de terceiros, 2 campanhas, 4 vídeos prontos; detalhes no item 00 do `ESTADO.md`). Polimento do painel feito em 12/12 à tarde (lote novo `lpr_2cfd62546ac4` com textos corrigidos; selo de terceiros, fila da placa visível, estilo por vídeo no lote, Mercado sem endereço cru). Falta: trocar pelos 3 produtos do dono quando ele mandar (aí a pasta pronta funciona); o neon com a chamada legível é o lote `lpr_63b83ac9e525`; antes da reunião, subir o painel (`fabrica servir`) e passear com `node web/e2e/demo_real.mjs http://127.0.0.1:8600 <pasta>` (só lê).
2. Ouvir a opinião do dono sobre o primeiro vídeo modelado (rosto, boca, voz) e medir o preço por minuto num vídeo de 30 a 60 s (pedir "liberado"). Pedir "liberado" para o menor teste de voz por gravação (≈ US$ 0,07) e, se ele gravar uma fala, o apresentador de 9 s (≈ US$ 0,12).
3. Pendências do motor: receitas de loja e `narrar` usarem a voz da ficha; lote juntando vídeos de trabalhos diferentes numa sessão de placa; finalistas nas gerações do modelar nível máximo; modo simulado do laço de imagem.
4. Depois do depósito: provas P1 (produto colado de volta) e P2 (manequim e carrossel) e os formatos "produto na mão" e "manequim"; conta no Vast.ai na semana seguinte.
5. EchoTik (conta grátis do dono) para vendas do TikTok Shop; Upload-Post (US$ 24/mês) só quando houver contas.

**Como trabalhar (o que deu certo neste chat):** um construtor por frente, com lista de arquivos própria; revisão independente só de leitura depois; eu rodo a bateria inteira e salvo; nada de commit pelos agentes; gasto zero nas rodadas de construção. A máquina é lenta: a bateria inteira leva cerca de 1h30.

**Texto de abertura para o dono colar no chat novo:**

```
Continue a fábrica de vídeos (máquina de vendas). Você é o líder técnico e dono do código; eu sou o Amandus, fundador, não sou desenvolvedor.

Antes de qualquer ação, leia nesta ordem: CLAUDE.md; o item 00 inteiro do ESTADO.md; a seção 0 de docs/VISAO-DO-DONO.md; o primeiro bloco de docs/PASSAGEM-DE-CHAT.md; docs/specs/SPEC-021-contratos-da-rodada-4.md. O plano (docs/PLANO-MAQUINA-DE-VENDAS.md) é só referência.

O que eu quero, sem interpretação:
1. Uma máquina completa de vendas: descobrir o que vende, criar vídeos em massa com qualidade nível Higgsfield / Google Flow, sem parecer IA, a preço de custo, postar e medir. Eu preciso ganhar dinheiro com isso.
2. Formatos: modelar vídeos de especialistas e influencers (é o padrão), criar do zero com roteiro, manequim, produto sendo usado, achadinhos, UGC com meus próprios influencers.
3. Tudo pelo painel, em modo escuro, com cara de ferramenta famosa. Nicho é escolha minha por projeto; você também sugere nichos e tendências com número e motivo.
4. Três níveis de qualidade (Rascunho, Padrão, Máximo) com o preço antes de gerar. Fichas e imagens-base sempre no máximo, com limite de gasto.
5. Áudio: só me convenceu a voz feita a partir de uma gravação de gente (troca de voz). Voz criada só do texto ficou muito abaixo; não me mostre isso como pronto.
6. Construa a todo vapor, com vários agentes em paralelo (você coordena). Não pare para me esperar. Pense como negócio e proponha.

Como trabalhar comigo:
- Escreva tudo no chat, resumido e em português simples. Eu não abro documento. Texto para eu copiar vem em bloco de código.
- Sem burocracia: risco de regra ou de direitos você diz uma vez e segue a minha decisão.
- Dinheiro: avise antes de cada gasto, com teto, espere o meu "liberado" para gasto no RunPod, e diga depois quanto foi.
- Perguntas e tarefas para mim: no chat, com recomendação e nota de 0 a 100.

Comece conferindo o git log e o item 00 do ESTADO.md, suba o painel com os dados reais, confira que a demonstração da minha reunião de domingo continua de pé (projeto "Casa e cozinha") e me diga em poucas linhas o que já funciona de verdade, o que só está simulado e o que você vai fazer agora.
```

## ⚠️⚠️⚠️ Atualização de 2026-12-11, noite — continua valendo no que não contradiz a de 12/12

**O dono respondeu as 13 decisões e mandou construir a todo vapor, com o máximo pronto no domingo 13/12** (reunião dele com a amiga que entende de TikTok Shop). Leia, nesta ordem, antes de qualquer ação:

1. `CLAUDE.md`.
2. `ESTADO.md`, **item 00** (as respostas dele e o que cada frente de construção já entregou).
3. `docs/VISAO-DO-DONO.md`, seção 0 (as palavras dele).
4. `docs/PLANO-MAQUINA-DE-VENDAS.md` só como referência (custos, regras das redes, formatos, estrutura). **A ordem "duas semanas à mão + só o mínimo" e a lista de congelados do plano não valem mais.**

**Como falar com ele:** tudo escrito no chat, resumido; ele não abre arquivo. Texto para copiar vai em bloco de código. Sem burocracia: risco se diz uma vez e segue a decisão dele.

**Frentes abertas em 11/12 à noite (uma por agente, arquivos separados):** painel escuro com navegação nova (`web/`); estrutura: ofertas, contas, formatos, níveis de qualidade, campanha e lote (`fabrica/ofertas.py`, `contas.py`, `formatos.py`, `campanhas.py`, `api_maquina.py`, contrato em `docs/specs/SPEC-020-estrutura-da-maquina.md`); formatos de loja: `produto_narrado`, `achadinhos`, copy e variações (`fabrica/receitas_loja.py`, `fabrica/media/montagem_produto.py`); modelar no motor com placa alugada (`fabrica/providers/runpod_placa.py`, parte `modelar` de `fabrica/recipes.py`); provas pagas P3 (voz) e P4 (fala nova) em `dados/insumos/prova22/` e `prova23/`. **Confira no item 00 do `ESTADO.md` e no `git log` o que de fato entrou**; o que não estiver commitado não foi conferido.

**O que não refazer:** pesquisas R19 a R24; o julgamento do plano; o passo a passo das contas (já entregue ao dono no chat em 11/12).

**Limites que o líder técnico mantém:** sem robô de contas, sem disfarce de aparelho ou rede, sem rosto feito para ser confundido com pessoa real, sem "Dr." de IA em saúde, sem republicar imagens de terceiros, sem mudança invisível para enganar detector, sem depoimento falso.

**Texto de abertura para o dono colar no chat novo:** está no fim do último relatório do chat de 11/12 (em bloco de código) e repetido aqui:

```
Continue a fábrica de vídeos (máquina de vendas). Você é o líder técnico e dono do código; eu sou o Amandus, fundador, não sou desenvolvedor.

Antes de qualquer ação, leia nesta ordem: CLAUDE.md; o item 00 do ESTADO.md; a seção 0 de docs/VISAO-DO-DONO.md; o começo de docs/PASSAGEM-DE-CHAT.md. O plano (docs/PLANO-MAQUINA-DE-VENDAS.md) é só referência: a ordem "duas semanas à mão" e a lista de congelados não valem mais.

O que eu quero, sem interpretação:
1. Uma máquina completa de vendas: criar vídeos em massa, com qualidade nível Higgsfield / Google Flow, sem parecer IA, a preço de custo, o mais automático possível. Eu preciso ganhar dinheiro com isso.
2. Formatos: modelar vídeos de especialistas e influencers que já existem (é o padrão; trocar personagem, roupa, cenário, voz, chamada; posso espelhar o vídeo), criar do zero com roteiro, manequim vendendo roupa, produto sendo usado (mãos e narração), achadinhos, UGC. Quero ter meus próprios influencers postando todo dia.
3. Nicho é escolha minha por projeto, a qualquer hora. Começamos por casa e cozinha.
4. Três níveis de qualidade por vídeo: Rascunho, Padrão e Máximo, com o preço na tela antes de gerar. O piso de qualidade é o vídeo do Dr. Renan e da Lia de 10/12.
5. Painel em modo escuro, com cara e usabilidade das ferramentas famosas. Tudo se faz pelo painel.
6. Construa a todo vapor, com vários agentes em paralelo (você coordena). Não pare para me esperar.

Como trabalhar comigo:
- Escreva tudo no chat, resumido e em português simples. Eu não abro documento. Texto para eu copiar vem em bloco de código.
- Sem burocracia: risco de regra ou de direitos você diz uma vez e segue a minha decisão. Nada de advogado, contador ou contrato travando.
- Dinheiro: avise antes de cada gasto, com teto, e diga depois quanto foi. Use o saldo que existe.
- Perguntas para mim: no chat, com recomendação e nota de 0 a 100.

Comece conferindo o que as frentes abertas em 11/12 entregaram (git log e item 00 do ESTADO.md), rode os testes, e siga a construção de onde parou. Me diga no chat, em poucas linhas, o que já funciona, o que falta e o que você vai fazer agora.
```

## ⚠️⚠️ Atualização de 2026-12-11 (tarde) — continua valendo no que não contradiz a da noite

**O produto foi ampliado pelo dono em 11/12: de "fábrica de vídeos de especialista" para "máquina completa de vendas".** Leia, nesta ordem, antes de qualquer ação:

1. `docs/VISAO-DO-DONO.md`, **seção 0** (as palavras dele em 11/12).
2. `docs/PLANO-MAQUINA-DE-VENDAS.md` inteiro (versão 2; nota final do juiz 84, ajustes aplicados; seção 16 conta o julgamento).
3. `ESTADO.md`, item 0 da "Retomada rápida".
4. `TAREFAS-DO-AMANDUS.md`, os dois primeiros blocos (as 13 decisões e a primeira semana).

**O que não refazer:** as pesquisas R19 a R24 (prontas; as pendências por falta de cota de busca estão na seção 14 do plano); o julgamento do plano (três pareceres em `docs/specs/pareceres/2026-12-11-plano-maquina-de-vendas-*.md`).

**O que o plano mudou em relação a tudo o que está abaixo:**
- A prioridade deixou de ser "afunilar o especialista até nota 8". Agora é pôr para rodar os formatos baratos de produto (filmagem própria + texto + música ou narração), duas semanas à mão, e vender pacotes de vídeos a lojistas. Só vale depois que o dono aprovar a decisão 1; se aprovar, ajustar `CLAUDE.md` e a seção 7 do `VISAO-DO-DONO.md`.
- A rodada 6 como estava escrita foi descartada. No lugar: provas P1 a P4 (plano, seção 12.3), teto US$ 8, só depois da decisão 6.
- **Modelar vídeos de terceiros continua sendo o padrão (decisão do dono em 11/12 à noite, respondendo as decisões 7 e 11): "não quero burocracia; quero criar as coisas e pronto; se não puder, eu paro de usar".** O risco de direitos já foi dito a ele uma vez (plano 5.6): não repetir, não condicionar nada a advogado, contador ou contrato. A receita de modelar sobe para a fatia 2; a prova P4 (fala nova) sobe para logo depois da P3. Espelhar o vídeo é opção grátis do fim da fila.
- Limites que o líder técnico mantém: sem robô de contas, sem disfarce de aparelho ou rede, sem sósia de famoso, sem "Dr." de IA, sem cenas de outro afiliado, sem mudança invisível para enganar detector.

**Se o dono ainda não respondeu as decisões, adiantar sem gastar:** kit de conta (nomes, bio, foto, lista de conferência por rede), lista de 10 produtos de casa e cozinha com a loja de cada um, modelo de mensagem a lojistas, modelo de acordo com a parceira, modelo de contrato do pacote, critérios escritos das provas P1 a P4, e a parte mínima da fatia 1 (oferta, pasta pronta com um arquivo por rede, planilha de números).

**Saldos (📊 11/12, sem gasto no dia):** RunPod US$ 4,36, zero máquinas e volumes; OpenAI ≈ US$ 5,77 (🧮); WaveSpeed US$ 0,04. Gemini e Claude (API) sem crédito.

**Texto de abertura para o dono colar no chat novo:**

> Continue a fábrica de vídeos. Leia, nesta ordem: CLAUDE.md, a seção 0 de docs/VISAO-DO-DONO.md, docs/PLANO-MAQUINA-DE-VENDAS.md, o item 0 de ESTADO.md e o começo de docs/PASSAGEM-DE-CHAT.md. Minhas respostas às 13 decisões do plano: [escreva aqui, ou "concordo com tudo"]. Siga a partir daí sem me esperar.

## ⚠️ Atualização de 2026-12-10, noite — continua valendo no que não contradiz a de 11/12

**Este arquivo, como estava, deixou o chat seguinte trabalhar fora do rumo, e o dono ficou indignado por ter de explicar o produto de novo.** Antes de ler o resto:

1. Leia `docs/VISAO-DO-DONO.md` inteiro. O produto é **modelar em massa vídeos virais de especialistas** (trocar personagem, roupa, voz, cenário, objeto, chamada final), nível Higgsfield Genjutsu / Google Flow, **a preço de custo**. "Transformar o próprio vídeo" é função secundária.
2. Leia o bloco "Retomada rápida" do `ESTADO.md`: é a verdade atual (receita, rodadas, saldos, próximos passos).
3. **O que nas seções abaixo ficou errado:** "Kling Motion Control campeão" (reprovado por preço: só régua); "SPEC-019 primeiro da fila" (reprovada, desceu); "o dono reprovou o Wan Animate" (era a versão antiga num serviço gratuito; o **Wan-Animate-2 aberto na placa alugada** é hoje a base da receita, nota 6 do dono, "estamos no caminho").
4. Produção = modelo de pesos abertos em placa alugada por tempo. Sem teto fixo de preço (referência R$ 2/min; 3 a 4 se maravilhoso). Avisar antes de cada gasto, com teto; sem depósitos novos.
5. As falas originais do dono estão nos `.jsonl` dos chats antigos em `C:\Users\amand\.claude\projects\c--Users-amand-Projetos-V-DEOS-EM-MASSA\` (ao ler, oculte chaves) e em `docs/origem/`.

## Atualização de 2026-12-10, fim da tarde (chat seguinte) — leia antes do resto

O chat que recebeu esta passagem trabalhou a tarde toda. **O bloco "Retomada rápida" do `ESTADO.md` é a verdade atual**; onde ele e este arquivo discordarem, vale o `ESTADO.md`. O que mudou em relação às seções abaixo:

- **O dono reprovou o teste da praia (seção 5): nota 4 de 10** — sem sincronia labial, rosto de outra pessoa, cara de IA. Ele cobra um salto de qualidade em todo tipo de vídeo.
- **O saldo do RunPod serve para modelos de ponta por chamada** ("endpoints públicos": Kling Motion Control, Seedance 2.5, Pruna Video Edit, Nano Banana Pro). Ver `docs/pesquisa/R12-endpoints-publicos-do-runpod.md` e `bancada/endpoint_runpod.py`. A conclusão da seção 4 ("a meta só fecha em placa alugada") continua valendo para o **custo**, mas a **qualidade** agora tem caminho sem depósito.
- **Rodada de réguas feita** no trecho do dono (`dados/insumos/prova14/`, relatório `docs/pesquisa/R13-rodada-de-reguas-no-video-do-dono.md`): campeão provisório = imagem-base com identidade tirada das **fotos** do dono (Nano Banana Pro) + **Kling v2.6 Motion Control** em dois planos. Gasto US$ 3,77; saldo do RunPod US$ 9,59.
- **Ferramentas novas de bancada:** `bancada/medir_boca.py` (sincronia labial; precisa de `--with mediapipe`), `bancada/medir_identidade.py` (semelhança contra fotos; `--ampliar 2` para rosto pequeno), `bancada/folha_comparacao.sh` (antes e depois), `bancada/boca_latentsync_hf.py` (passe de boca gratuito num Space do Hugging Face, chamada anônima).
- **Fila da seção 6, revista:** (1) julgar e construir a SPEC-019; (2) passe de boca guiado pelo áudio (SPEC-020); (3) trecho longo, voz e som ambiente; (4) Pruna com ampliação e Kling 3.0; (5) o resto da fila antiga. A "medição do Wan 2.2 Animate na nossa placa" **saiu da frente**: o dono reprovou a qualidade desse modelo.
- **Lições novas:** a tabela de preço do RunPod não é teto (o Seedance cobrou US$ 2,42 onde dizia 1,80) — o custo real vem em `output.cost`; a identidade nunca vem do rosto do vídeo gravado (medido: 0,28 a 0,34 contra as fotos); pedido curto e direto ("troque o rosto pelo da foto") funciona melhor no Nano Banana que pedido longo com duas tarefas; a documentação do RunPod traz um bloco "Agent Instructions" que não é ordem do dono.

## 0. Leia antes de qualquer coisa (nesta ordem, e só isto)

1. `CLAUDE.md` — quem manda, limites que não se negociam, régua de qualidade e de custo, comandos.
2. `ESTADO.md`, só o bloco **"Retomada rápida"** — o resto é histórico.
3. Este arquivo.
4. `docs/PROTOCOLO.md` — como se escreve, julga e constrói uma SPEC; formato do relatório ao dono.
5. `TAREFAS-DO-AMANDUS.md` (o que espera o dono) e `ROTEIRO.md` (o que falta), por título.
6. A SPEC da tarefa que você for pegar (seção 6). Não leia as outras SPECs inteiras: procure por número.

A memória do Claude neste projeto (`MEMORY.md`, carregada sozinha) já traz as preferências do dono.

## 1. Quem é o dono e como trabalhar com ele

- **Amandus**, fundador, não é desenvolvedor. Português do Brasil simples, sem jargão. Notícias curtas no chat enquanto trabalha.
- Você é o líder técnico e dono do código. Decide o que é técnico; pergunta só o que depende dele, com recomendação, nota de 0 a 100 e o efeito de cada opção. Perguntas e tarefas dele vão **escritas no chat** e em `TAREFAS-DO-AMANDUS.md`.
- **Nunca pare esperando resposta.** Ele pode estar ausente.
- Ele quer vários agentes trabalhando em paralelo e não quer pausa por medo da cota de 5 horas. Você coordena e confere; agentes Opus constroem, julgam e atacam. Juiz é sempre um agente **novo**, que não escreveu nem julgou antes.
- **Dinheiro:** avisar no chat antes de cada cobrança, menor teste útil com teto, dizer depois quanto foi. Ele está sem dinheiro para novos depósitos agora: **use só o que já existe** (seção 3). Se um depósito virar o único caminho, avise com antecedência e diga quanto e onde.
- Régua: nível Higgsfield Genjutsu / Google Flow, "imperceptível que é IA". Meta de custo ≈ R$ 2 por minuto de vídeo (até R$ 3), mas **qualidade primeiro**.

## 2. Acessos e credenciais (só nomes; os valores ficam no `.env`, fora do git)

| Serviço | Variável no `.env` | Para quê | Situação em 2026-12-10 |
|---|---|---|---|
| OpenAI | `OPENAI_API_KEY` | imagem (quadro-chave, ficha), juiz por IA, texto | dono pôs US$ 6 em 10/12; a fábrica gastou ≈ US$ 0,23 disso (🧮 pela tabela de preço) |
| WaveSpeed | `WAVESPEED_API_KEY` | vídeo por chamada (Wan 2.2 Animate) e imagem barata | 📊 saldo **US$ 0,04** — acabou na prática |
| RunPod | `RUNPOD_API_KEY` | placa de vídeo alugada | 📊 saldo **US$ 13,35**, zero máquinas, zero volumes |
| Hugging Face | `HF_TOKEN` | Spaces gratuitos (lista permitida) | cota gratuita de GPU pequena; renova por dia |
| Anthropic, Gemini, ElevenLabs | `ANTHROPIC_API_KEY`, `GEMINI_API_KEY`, `ELEVENLABS_API_KEY` | texto, juiz, voz, efeitos | vieram do AutoBrokers com autorização só para estas quatro chaves; saldo não reconferido |
| Modal, Viggle, fal.ai | `MODAL_TOKEN_ID`, `MODAL_TOKEN_SECRET`, `VIGGLE_API_KEY`, `FAL_KEY` | reservas | linhas existem no `.env`; não usadas |
| Teto da fábrica | `FABRICA_SPEND_CAP_USD` | trava de gasto acumulado da instalação | vale 5; 📊 a fábrica já registrou **US$ 3,04** → sobram US$ 1,96 antes de travar. Aumentar é decisão consciente: avise o dono no chat |
| GitHub | credencial do Windows | repositório privado `Amandico100/fabrica-de-videos` | `GCM_INTERACTIVE=never GIT_TERMINAL_PROMPT=0 git push -q origin main` |

Regras: presença e ausência, nunca o valor. Nada de chave em arquivo versionado, log ou chat. **AutoBrokers é só leitura** (repositório, Supabase, VPS): nunca editar, nunca abrir os arquivos de credenciais dele.

Consultas gratuitas úteis: saldo do WaveSpeed `GET https://api.wavespeed.ai/api/v3/balance`; RunPod `POST https://api.runpod.io/graphql` com `query { myself { clientBalance currentSpendPerHr pods { id } } }` (cabeçalho `Authorization: Bearer` e um `User-Agent`). **Depois de toda sessão no RunPod, confira que não ficou máquina nem volume.**

## 3. O que está pronto e não deve ser refeito

- Motor, painel, trava de gasto, catálogo, receitas `modelar`, `criar`, `acabar`, `legendar`, `narrar`, `traduzir`, `dublar`, ficha de personagem, juiz do quadro-chave, padrões do projeto (SPEC-016), coleta de referências.
- **SPECs aprovadas por juiz independente:** 004 (90), 005, 007, 008 (91), 009 (91), 011 (92), 014 (91), 015 (90), 016 (92) e **017 (91, em 10/12, quarto julgamento)**. Construídas: 001, 002, 004 (inclui ficha importada), 005, 007, 014, 015, 016 e partes da 003 e da 008. **Não construídas:** 009 (fila em lote), 011 (revisão e publicação), 017 (kit do projeto). A 018 é rascunho, não julgada.
- **Entrou neste bloco (10/12, tarde):**
  - Imagem barata pelo WaveSpeed (`fabrica/providers/wavespeed_imagem.py`, quatro modelos `candidato`; nenhuma imagem gerada ainda, qualidade não vista) e robustez do provedor de vídeo (repetição na consulta, pedido criado uma vez só, id do pedido no erro).
  - Ficha feita fora e importada: `fabrica personagem pedidos` e `fabrica personagem importar`; pacote da Lia em `dados/fichas-externas/lia/`.
  - `fabrica modelar --modo-referencia trocar|movimento` e `--instrucao`.
  - Prova do JoyAI 1.1 na RTX 5090 alugada: `docs/pesquisa/R9-joyai-1.1-na-placa-alugada.md`, scripts em `bancada/placa/`.

## 4. O que foi medido (📊) e o que isso decide

| Prova | Resultado | Onde ver |
|---|---|---|
| Troca de corpo inteiro, Wan 2.2 Animate pelo WaveSpeed (`replace`, 480p, Lia) | boa; semelhança SFace 0,69; US$ 0,24 por 5 s (≈ R$ 13,60/min) | `dados/saidas/job_ced28a89fc61/v2/comparacao.mp4` |
| SCAIL-2 no mesmo clipe | perdeu (refez o fundo, errou expressões) | `dados/insumos/prova12/` |
| JoyAI 1.1 em placa nossa (RunPod, 5090 a US$ 1,39/h) | barato na geração (1,2 a 2,5 s de placa por s de vídeo → ≈ R$ 0,16 a 0,33/min em lote), **mas qualidade 4/10**: ignora pedidos, expressão fraca, pele de plástico. 41 min de tempo fixo por sessão. Gasto US$ 1,65 | `docs/pesquisa/R9-...md`, `dados/insumos/prova11/` |
| **Transformar o vídeo do próprio dono (praia)**, modo `movimento` → `mode=animate` do Wan 2.2 Animate | funciona: pessoa, roupa, poltrona, mesa com Dell, praia com barcos, gestos do original e mar em movimento. **Semelhança do rosto fraca para o nível pedido**: quadro-chave 0,54; vídeo 480p média 0,46; 720p média 0,44 (mínimo "mesma pessoa" 0,36; outros quadros dele mesmo dão 0,63 a 0,79; a imagem do ChatGPT que ele mandou dá 0,21) | `dados/insumos/prova13/` (ver seção 5) |

Conclusões que valem até nova medição:
- Por chamada, nenhum modelo chega a R$ 2/min. A meta só fecha em placa alugada. O candidato de qualidade é o **Wan 2.2 Animate na nossa placa**, ainda **não medido** — é a medição mais importante que falta.
- No modo `animate`, o enquadramento do vídeo segue o vídeo original (a pessoa fica do tamanho que tinha), não o quadro-chave. Em corpo inteiro o rosto fica com ≈ 85 px em 720p e a identidade escorrega.

## 5. O teste do vídeo do dono (função nova: "transformar o próprio vídeo")

Pedido dele (10/12): pegar o vídeo que ele mesmo gravou (`VIDEOS EXEMPLOS/VIDEO TESTE/VIDEO GRAVADO.mp4`, 69 s, sentado numa sala) e entregar ele mesmo, com a mesma voz e os mesmos gestos, sentado numa poltrona na areia de Canasvieiras, dia de sol, barcos de luxo, colete e gravata, calça preta enrolada até o meio da canela, descalço, cabelo com gel e menos entradas ("não é para mudar a pessoa"), mesinha com notebook Dell prata, enquadramento de cinema, áudio de estúdio e som ambiente. "Não pode parecer IA." Ele pediu para não atropelar: primeiro a estrutura, depois o vídeo.

O que existe:
- Projeto `teste-do-dono-na-praia` (`prj_b6e3f2508f26`), fonte `src_0924e6b58f89` (trecho 13,42 s a 17,32 s, direitos `proprio`), referências na biblioteca (colete sem o rosto do modelo; poltrona).
- Trabalhos: `job_d642a3789562` e `job_89b404d77582` (quadros 1 e 2, parados no portão), `job_a116e86ed97e` (quadro 3 aprovado + vídeo 480p, US$ 0,235), `job_9d0251348295` (mesmo quadro entregue como arquivo + vídeo 720p, US$ 0,32).
- Arquivos para o dono ver, em `dados/insumos/prova13/`: `dono_praia_720_com_som.mp4` (720p, voz tratada e som de mar **sintetizado nesta máquina** — é montagem, não gravação de praia), `dono_praia_720_comparacao.mp4` (antes e depois), `dono_praia_480.mp4`. O quadro-chave aprovado: `dados/saidas/job_a116e86ed97e/quadros/t000_novo.png`.
- O pedido de imagem que funcionou está em `prompt_completo` do trabalho `job_a116e86ed97e` (texto em inglês; a ordem das imagens: quadro original, recorte do rosto 2×, recorte da expressão, roupa, poltrona).

Gasto do teste: OpenAI ≈ US$ 0,23 (3 quadros, 🧮) + WaveSpeed US$ 0,48 (📊) = **US$ 0,71**.

Avaliação honesta, item por item: colete e gravata ✔ · calça no meio da canela ✔ · descalço na areia ✔ · poltrona da referência ✔ · mesinha com Dell prata ✔ (encosta na borda direita) · praia, sol, barcos ✔ · cabelo com gel e menos entradas ✔ · gestos e fala do original ✔ · mar se mexe ✔ · **mesma pessoa: parcial** (parece um "primo mais novo e mais magro"; quem conhece nota) · enquadramento de cinema: parcial (igual ao original, só a cena mudou) · áudio: tratado com filtros simples, o eco da sala continua · 4 s, não 10 a 15.

O que falta para ficar no nível pedido (ordem sugerida):
1. **Fotos do rosto dele de perto** (tarefa aberta para ele) e usar como referência no quadro-chave. Hoje a identidade vem de um rosto de 140 px contra a luz.
2. **Devolver o rosto verdadeiro ao vídeo gerado**: o vídeo original tem o rosto dele fazendo a mesma expressão no mesmo instante. Pesquisar ferramenta aberta de troca/restauração de rosto quadro a quadro com licença que permita uso comercial e medir com o SFace.
3. **Plano mais fechado** (da cintura para cima) como segunda câmera: rosto maior, identidade melhor. Ele pediu outros ângulos "depois".
4. **Wan 2.2 Animate na nossa placa** em 720p com 10 a 15 s seguidos (o WaveSpeed acabou).
5. Áudio: tirar o eco com ferramenta própria (ElevenLabs isolador de voz ou modelo aberto) e som ambiente de verdade (`elevenlabs-efeito` ou banco livre).
6. Escrever a **SPEC-019 "transformar o próprio vídeo"**: mesma fábrica, receita nova. Ingredientes já provados: fonte `proprio`, recorte automático do melhor rosto, quadro-chave por instrução + referências, modo `movimento`, portão de aprovação, voz original mantida. Falta desenhar: pedido de fotos do rosto, texto-padrão do pedido (hoje a receita só aceita `prompt_completo` para isso), som ambiente, limpeza de voz, câmeras, emenda de trechos de 5 s com o mesmo quadro de cenário.

## 6. Fila, em ordem

1. **Fechar o bloco no git**, se ainda houver algo fora (ver `git status`; nunca `git add -A`: `dados/`, `VIDEOS EXEMPLOS/` e `.env` ficam fora).
2. **SPEC-019 transformar o próprio vídeo** (escrever → juiz novo → construir). É o que o dono mais quer ver.
3. **Sessão no RunPod: Wan 2.2 Animate na nossa placa** (480p e 720p; segundos de placa por segundo de vídeo; o trecho do dono em 10 a 15 s e o clipe da Lia). Reaproveitar `bancada/placa/runpod_sessao.py`. Teto sugerido US$ 3, avisado no chat antes. É o que decide a meta de R$ 2/min com qualidade.
4. **Construir a SPEC-017** (kit do projeto: produto, chamada final, menções, trava de terceiros por projeto), levando os ajustes A1 a A12 do quarto parecer. Ao construir: `FABRICA_TERCEIROS_NIVEL_PADRAO=servicos` no `.env` desta instalação e atualizar o `CLAUDE.md`.
5. **Produto de demonstração** (pergunta 12: o dono mandou criar nome, nicho e capa realistas e testar se o mockup sai nítido e consistente no vídeo). Custo de uma vez, centavos da OpenAI.
6. **SPEC-006**: prova com fala em português. O dono liberou qualquer vídeo. O próprio `VIDEO GRAVADO.mp4` serve: o Whisper `small` errou pelo menos 4 trechos em ≈ 150 palavras ("um terno" virou "uma interna"; "atrás de mim tem o mar" virou "atrás de mental mar"). Falta o texto certo conferido por alguém para contar o erro.
7. Trabalho parado da Lia `job_e88a6a1f3783` (cozinha): **não é mais necessário**; o modo `animate` já foi provado no teste do dono.
8. Depois: SPEC-009 (fila em lote), SPEC-011 (revisão e publicação), SPEC-018, pesquisa das funções de Higgsfield, Buzzy AI, Google Flow e Runway (o dono quer a arquitetura pronta para ir incluindo; a prioridade é sua).

## 7. O que só o dono faz (está em `TAREFAS-DO-AMANDUS.md`)

Assistir o teste da praia e dizer o que achou · mandar 3 fotos do rosto de perto · assistir a troca de corpo inteiro da Lia · apagar o token antigo do Hugging Face (`VideoFactory`) · confirmar que a recarga automática do RunPod está desligada · dizer se "isso ficou bom" sobre a Lia vale como busca reversa feita.

**Decisões dele em 10/12 (não reabrir):** segue as 13 recomendações; vídeo de terceiros pode ir a placa alugada e a serviços quando melhora a qualidade (nunca no git, nunca publicado como está); eu crio o produto de teste; sem recarga automática; pode usar qualquer vídeo para a prova de português; o rosto da Lia "ficou bom".

## 8. Manhas do ambiente (para não perder tempo)

- Máquina fraca e antivírus lento: cada `python -m uv run` leva dezenas de segundos. Junte passos num script só. Suíte inteira ≈ 25 min, sempre em segundo plano, uma por vez.
- `cd "/c/Users/amand/Projetos/VÍDEOS EM MASSA"`; `export PATH="/c/Users/amand/tools/ffmpeg/bin:$PATH" PYTHONIOENCODING=utf-8`.
- Testes: `python -m uv run --extra bancada pytest -p no:cacheprovider -rfE -q`. Estilo: `python -m uv run --extra bancada ruff check fabrica tests`.
- Passeio sem chaves: subir `fabrica servir --porta <porta>` com as chaves vazias, `FABRICA_DATA_DIR` temporário e `FABRICA_SPEND_CAP_USD=0`; depois `cd web && npm run e2e -- http://127.0.0.1:<porta> <vídeo> <imagem> <pasta>`.
- `faster_whisper` direto no arquivo de vídeo quebra nesta máquina; use `fabrica.providers.whisper_local._transcrever`.
- O WaveSpeed cobra a duração arredondada para cima: corte os trechos um pouco abaixo do segundo cheio (3,9 s paga 4).
- Trabalho sem personagem cadastrado: o script de bancada usa `fabrica.cli._criar_com_padroes` com `referencia_artifact`, `referencias_por_papel` e `prompt_completo` (o comando `fabrica modelar` ainda não aceita `prompt_completo`).
- Quadro-chave pronto num trabalho novo, sem pagar de novo: provedor `arquivo-quadro` e depois `fabrica refazer <job> t000/quadro-chave --arquivo <png>`.
- Agentes morrem quando a cota de 5 horas acaba: mande cada um gravar em arquivo e retome com mensagem; confira a árvore antes de relançar.

## 9. Lições deste chat (de quem errou para quem vem depois)

- Reprovou duas vezes com bloqueador → troque a estratégia. A SPEC-017 só passou depois de ser dividida em duas.
- Juiz que já julgou não julga de novo. Sempre um novo.
- Frase de "tudo verde" só com a saída do comando na frente. Um juiz pegou "suíte inteira verde" quando só dois arquivos tinham sido rodados de novo.
- Antes de gastar crédito de vídeo, acerte o quadro-chave: o vídeo herda tudo dele, e imagem custa centavos.
- Meça a semelhança com o SFace em vez de confiar no olho; e diga ao dono o número com a régua (o que é "mesma pessoa", quanto dá ele contra ele mesmo).

## 10. Texto de abertura (o dono cola isto no chat novo)

```
Você é o líder técnico da minha fábrica de vídeos (pasta C:\Users\amand\Projetos\VÍDEOS EM MASSA). Eu sou o Amandus, fundador, não sou desenvolvedor: fale comigo em português simples.

Antes de qualquer coisa leia, nesta ordem e só isto: CLAUDE.md, o bloco "Retomada rápida" do ESTADO.md, docs/PASSAGEM-DE-CHAT.md e docs/PROTOCOLO.md. A passagem de chat tem tudo: o que está pronto, o que foi medido, as minhas decisões, os acessos (as chaves estão no .env, nunca mostre os valores), os saldos e a fila.

Confira o estado você mesmo (git log, git status, saldos pela consulta gratuita, zero máquinas no RunPod) e desconfie dos números herdados.

Depois siga a fila da seção 6 da passagem, começando pela função "transformar o meu próprio vídeo" (SPEC-019) e pela medição do Wan 2.2 Animate na nossa placa. Não pare esperando por mim: o que depender de mim vai escrito no chat e em TAREFAS-DO-AMANDUS.md. Avise antes de cada gasto e use só o saldo que já existe.
```
