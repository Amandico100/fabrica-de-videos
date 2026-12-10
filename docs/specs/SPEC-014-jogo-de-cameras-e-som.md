# SPEC-014 · Acabamento local, parte 2: jogo de câmeras e som

**Estado:** implementada; reprovada no quarto julgamento (2026-12-10), nota 89, só por texto · **Aberta em:** 2026-12-09 · **Nível:** NORMAL; opções pagas opcionais (`efeitos_ia` e `trilha_descricao`, item 6), desligadas por padrão, pela trava do teto

Orçamento: **US$ 0** no padrão — tudo roda nesta máquina, com ffmpeg em CPU. As duas opções pagas do item 6 só rodam se escolhidas, com custo por uso e pela trava do teto geral; nenhuma prova paga foi feita nesta SPEC.

## Resultado para o fundador

Rodo `fabrica acabar <fonte>` (ou marco "Jogo de câmeras" e "Acabamento de som" no painel) e recebo o vídeo com cara de editado: a câmera alterna entre o plano aberto e um plano fechado no rosto nos fins de frase, a legenda fica por cima sem ser aproximada junto, o volume fica no padrão das redes (−14 LUFS) e cada corte tem um "whoosh" ou "pop" discreto. No padrão é grátis e o vídeo não sai do computador (as opções pagas de som por IA, desligadas por padrão, estão no item 6).

**Cortes e frases:** na prova com fala humana, 9 de 28 cortes caíram no meio da frase, porque o corte seguia os pedaços do transcritor. **Desde 2026-12-10 o corte prefere fim de frase, depois vírgula, depois pausa**; refazendo só a etapa de câmeras da mesma prova com a regra nova, **3 de 23 cortes caem no meio da frase** (📊 contado no `planos` real da etapa refeita, 1 vídeo; o vídeo refeito não foi assistido). **O que NÃO funciona hoje:** frase com mais de 5 s sem vírgula ainda leva corte no meio (cada plano dura no máximo 5 s); o foco do rosto é um só para o vídeo inteiro (não segue a pessoa); ninguém ouviu os efeitos nem a trilha (o abaixamento da trilha sob a voz só foi medido com tons sintéticos); efeitos e música **gerados por IA** (opções pagas) não rodam hoje — a chave do ElevenLabs não tem permissão de efeitos e o Gemini está sem crédito.

## O que entra

1. **Jogo de câmeras** (`compose.multicam`, provedor `ffmpeg`, rótulo `montagem`). Cortes pela transcrição, por ordem de preferência: **fim de frase** (. ! ? …) > **vírgula** (e ; : —) > **pausa** ≥ 0,25 s entre palavras > **emenda** de dois pedaços do transcritor sem pontuação nem pausa (só como último recurso). Dentro da janela de cada plano vale o ponto mais forte; entre pontos iguais, o mais perto de um alvo sorteado de 2 a 3,5 s. Se não houver ponto nenhum na janela e o resto do vídeo não couber num plano, o **teto de 5 s força um corte no meio da fala** (no alvo sorteado). Sem transcrição, partes iguais de ~3 s. Plano de 1,5 s a 5 s, começa sempre no aberto, alterna aberto/fechado, mesma semente → mesmos cortes. `zoom` 1,0–1,6 (padrão 1,25); `movimento` `corte` (padrão) ou `suave` (aproxima de 1,0× ao zoom dentro do plano fechado). Rosto achado pelo detector Haar frontal que vem dentro do `opencv-python-headless` (mediana de 8 quadros); sem rosto ou sem o pacote, usa `foco` (padrão x=0,5, y=0,38). O rosto fica a 40% da altura do recorte; o recorte nunca sai do quadro. Mesma resolução, fps e duração; áudio copiado sem recodificar. Saídas: `video` e `planos` (JSON).
2. **Acabamento de som** (`audio.master`, provedor `ffmpeg`, rótulo `montagem`). `loudnorm` em duas passadas (mede a mistura pronta, normaliza em modo linear) para −14 LUFS, pico −1 dBTP. Efeitos nos cortes (`efeitos`: `nenhum`, `sutil` padrão, `marcado`): whoosh quando a câmera fecha, pop quando abre, gerados pelo próprio ffmpeg (ruído rosa com varredura de filtro; seno com queda de tom) numa pasta de cache em `dados/trabalho/_cache/efeitos-sonoros`. `trilha` opcional (arquivo do fundador) com `volume_trilha` (padrão 0,12), repetida/cortada na duração, fade no fim e abaixada pela voz (`sidechaincompress`). Imagem em cópia direta. Sem faixa de áudio: copia e registra o motivo.
3. **Cadeia de acabamento** única nas receitas: `final/transcrever` → `final/cameras` → `final/legendar` → `final/som`, cada elo ligado por `cameras`, `legendas`, `som`. Receita nova `acabar` (os três ligados por padrão). `legendar` virou atalho da cadeia só com legendas. `modelar` sem os parâmetros novos tem o mesmo plano de antes.
4. **Saída final** = último elo pronto (`engine.summarize().delivered`); a exportação chama esse vídeo de `video.mp4` e o montado cru de `video-sem-acabamento.mp4`. O painel mostra o entregue em "Só o novo".
5. **Linha de comando e painel**: `fabrica acabar` e as opções `--cameras/--sem-cameras`, `--som/--sem-som`, `--zoom`, `--movimento`, `--efeitos`, `--trilha` (também na `modelar`); caixas "Jogo de câmeras" e "Acabamento de som".
6. **Opções PAGAS de som por IA** (desligadas por padrão; só rodam com escolha explícita e teto de gasto):
   - `efeitos_ia` (`--efeitos-ia`): sons de corte gerados por IA pelo ElevenLabs (`elevenlabs-efeito`, capacidade `audio.sfx`), gerados uma vez por trabalho no lugar dos sintetizados pelo ffmpeg. **Exige chave com permissão de efeitos (`sound_generation`); a chave atual não tem**, então hoje falha com o erro do serviço, sem cobrança.
   - `trilha_descricao` (`--trilha-descricao "lo-fi calmo, sem vocal"` + `--musica-por`): música de fundo gerada por IA. **Só o Gemini (`gemini-musica`) está no catálogo, e a conta está sem crédito hoje.**

## O que fica de fora

- Acompanhar o rosto quando a pessoa anda (o foco é um só por vídeo).
- Mais de um rosto / escolher quem fala; vídeo horizontal com duas pessoas.
- Biblioteca de efeitos e músicas; escolha de efeito por cena.
- Ajuste fino da legenda ao plano fechado (ela fica igual nos dois planos).
- **Não funciona hoje, com todas as letras:** cortar só em fim de frase (na prova com fala humana, refeita só a etapa de câmeras com a regra nova: 3 de 23 cortes no meio da frase, 📊; o vídeo refeito não foi assistido); seguir o rosto; efeitos por IA (`efeitos_ia`: chave sem permissão) e música por IA (`trilha_descricao`: Gemini sem crédito); conferência de ouvido dos efeitos e da trilha.

## Aceite

| # | Prova | Como se mede |
|---|---|---|
| F1 | Plano de cortes: mínimo 1,5 s, máximo 5 s, começa aberto, alterna, determinístico; com transcrição corta nas pausas | teste automático |
| F2 | Recorte dentro do quadro para focos nos cantos e zooms 1,0–1,6 | teste automático |
| F3 | `compose.multicam` real: duração (±0,1 s), resolução, fps e áudio mantidos; plano aberto igual ao original, fechado diferente | teste com ffmpeg no clipe sintético |
| F4 | Efeitos gerados (arquivos curtos); `audio.master` mantém duração, termina perto de −14 LUFS | teste automático |
| F5 | Vídeo sem áudio não quebra câmeras nem som | teste automático |
| F6 | Receita `acabar` termina pelo motor; entregue = `final/som`; `modelar` sem parâmetros novos = 12 etapas | teste automático |
| F7 | Prova real com pessoa de verdade: rosto achado, plano fechado sem cortar a cabeça | quadros conferidos a olho |
| F8 | Trilha abaixada pela voz (`sidechaincompress`): com voz, o volume da trilha cai | teste automático |
| F9 | Rosto a 40% da altura do recorte no plano fechado (±1 px, quando o recorte não encosta na borda) | teste automático |
| F10 | Vídeo de 60 s com câmeras, legendas e som: tempo total nesta máquina registrado | 📊 relógio |
| F11 | Cortes em fim de frase: pelo menos 80% dos cortes caem depois de ponto final, vírgula ou pausa ≥ 0,25 s | 📊 conferência pela transcrição |

## Riscos

- **Pessoa que se move muito:** o foco é a mediana; num plano fechado a pessoa pode ficar fora do centro.
- **Detector Haar** erra com rosto de perfil, escuro ou pequeno; aí cai no foco padrão (registrado em `cost_basis.foco.origem`).
- **OpenCV 5** tirou o detector Haar do pacote: a dependência está presa em `<5`.
- **Efeito sonoro** é sintético e simples; gosto é subjetivo (dá para desligar com `efeitos=nenhum`).
- **Direito da trilha:** a `trilha` enviada pelo fundador precisa ter direito de uso (própria, comprada com licença para redes, ou de biblioteca livre). Música protegida faz a rede **derrubar ou silenciar** o vídeo, e pode render aviso na conta. A fábrica não confere isso.
- **Opções pagas** (`efeitos_ia`, `trilha_descricao`): custam por uso; só rodam com provedor escolhido e teto de gasto.

## Conferência

Legenda: 📊 **medido** (um instrumento mediu) · 🧮 **calculado** (conta sobre dados gravados, sem rodar a etapa de novo) · 💭 **estimado**. **Parcial** = cumprido só com voz sintética, só com simulado ou só em parte.

| Item | Situação | Resultado |
|---|---|---|
| F1–F6 | 📊 testes automáticos (`tests/test_cameras_e_som.py`, 54 casos em 2026-12-10) | verdes em 2026-12-10 |
| F7 no geral | **parcial** (era só voz sintética; agora há prova com pessoa real, ainda com ressalvas) | 1ª prova (abaixo): clipe **mudo** com voz sintética posta por cima. 2ª prova (2026-12-10, abaixo): pessoa de verdade falando, rosto achado e plano fechado sem cortar a cabeça. Fica parcial só por ser vídeo de 480×854 e de uma pessoa parada |
| F8 trilha abaixada pela voz | **cumprido por teste com tons sintéticos; ninguém ouviu** | 📊 `tests/test_defeitos_abertos.py::test_trilha_cai_10_db_com_voz_baixa_ou_alta_e_volta_sem_voz`: desde 2026-12-10 o abaixamento não depende do volume da voz (a voz entra na chave do compressor levada a −16 LUFS). Medido: com voz a −30 LUFS a trilha caía 0,1 dB e agora cai 18 dB; com voz a −16 LUFS caía 9,7 dB e agora cai 18 dB; a trilha volta nos trechos sem voz e o volume final fica em −14,0 LUFS. Falta alguém ouvir com música de verdade |
| F9 rosto a 40% do recorte | **cumprido por teste** | 📊 `tests/test_parecer3.py::test_f9_rosto_fica_a_40_por_cento_da_altura_do_recorte` (9 casos: 1080×1920, 720×1280 e 480×854 com zoom 1,1, 1,25 e 1,6; foco y=0,45): o rosto cai a 40% da altura do recorte ±1 px, pela função `cameras.recorte` que o plano fechado `corte` usa. `test_f9_rosto_perto_da_borda_o_recorte_nao_sai_do_quadro`: perto da borda o recorte encosta nela e o rosto sai dos 40% (esperado). O movimento `suave` usa a mesma constante numa expressão do ffmpeg, sem teste próprio |
| F7 rosto | 📊 Mixkit 42323 (licenciado), 13 s, 720×1280 | achado em 8 de 8 quadros, x=0,505, y=0,287; 4,0 s para detectar |
| F7 planos | 📊 | 4 planos pela fala (1,75 / 4,08 / 4,17 / 3,01 s) |
| F7 enquadramento | 📊 olhado em quadros PNG | fechado 1,25× com rosto inteiro e topo do cabelo no quadro; legenda sem zoom; `suave` aproxima de 1,0× a 1,25× |
| F7 tempos (13 s de vídeo) | 📊 | transcrever 24,3 s · câmeras 9,2 s (5,1 s só o ffmpeg; 6,8 s no `suave`) · legendar 6,2 s · som 3,2 s |
| F7 volume | 📊 | −23,8 → −14,3 LUFS; 3 efeitos colocados |
| 1ª prova: fala | — | o clipe é mudo; a voz da prova é a sintética "Maria" do Windows, posta por cima |
| 2ª prova, com fala humana | 📊 `job_1c49945e27c3` (`fabrica acabar`, padrões: câmeras + legendas + som, efeitos `sutil`, sem trilha, sem IA paga), fonte `src_8f4351f43546`: short "About the memes" do canal Blender (CC-BY informada pelo YouTube), 77,2 s, 480×854, homem falando inglês para a câmera intercalado com montagens de memes. **Vídeo de terceiros: só régua local**, baixado pela fábrica como `referencia`, não enviado a serviço nenhum, fora do git | concluído, 4/4 etapas, US$ 0 |
| 2ª prova: rosto | 📊 `cost_basis.foco` | achado em **4 de 8 quadros** (os outros 4 caíram nas montagens de memes, sem rosto); foco x=0,541, y=0,384 |
| 2ª prova: planos | 📊 | 29 planos pela fala (1,5 a 4,4 s), 28 cortes |
| 2ª prova: cortes × frases | 📊 conferido pela transcrição (palavra antes do corte) | **11 em fim de frase** (ponto final), **7 em vírgula**, 1 em pausa sem pontuação, **9 no meio da frase** sem pausa (ex.: "the Blender social media account \| has started"). Causa: o corte segue o fim de cada pedaço do Whisper, que às vezes quebra no meio da frase. Com a regra daquele dia: F11 não cumprido (19 de 28 = 68%) |
| F11 com a regra nova (2026-12-10) | 📊 **etapa refeita**: a etapa `final/cameras` do `job_1c49945e27c3` rodou de novo com o código de hoje (provedor `ffmpeg`, mesmos parâmetros: zoom 1,25, `corte`, **semente 0**, a mesma do trabalho original, que não tinha semente e usa o padrão 0), sobre o mesmo vídeo e a transcrição gravada (`art_7a3fb58b9a7df447`), numa pasta de rascunho fora do banco (o trabalho não foi alterado; tudo local, nada saiu da máquina). Cortes contados no `planos.json` real pela palavra antes e depois de cada corte. 23,4 s de CPU para a etapa | 24 planos (1,84 a 4,51 s), **23 cortes: 11 em fim de frase, 8 em vírgula, 1 em pausa ≥ 0,25 s, 3 no meio da frase** ("campaign \| with", "people \| that", "Blender \| with", todos sem pausa) = **20 de 23 (87%)**, acima dos 80%. **Cumprido em 1 vídeo (amostra pequena), contado no plano real; o vídeo refeito não foi assistido.** Bate com o cálculo anterior (🧮, mesmos 23 cortes). Teste: `test_cortes_caem_em_fim_de_frase_e_nunca_na_emenda_do_meio_da_frase` (6 sementes, fala sintética pontuada) |
| 2ª prova: enquadramento | 📊 olhado em 3 quadros (6,5 s aberto; 9,0 s e 45,0 s fechados) | fechado 1,25× com o rosto inteiro, topo do cabelo dentro do quadro, sem cortar a cabeça; no plano aberto das montagens não há rosto (esperado). A legenda do próprio vídeo original, queimada, é ampliada junto no plano fechado |
| 2ª prova: volume | 📊 `loudnorm` + conferência à parte com `ebur128` | −23,1 → **−14,2 LUFS** (ebur128 independente: −14,1 LUFS, LRA 3,3 LU); 28 efeitos colocados |
| 2ª prova: tempos (77,2 s de vídeo) | 📊 | transcrever 56,9 s · câmeras 18,4 s · legendar 14,8 s · som 17,6 s · **~109 s de relógio** pelo banco (início da 1ª tentativa ao fim da última; 107,7 s somando as etapas). F10 **cumprido** pelo critério escrito ("vídeo de 60 s … tempo registrado"), com um vídeo de 77 s em 480×854 (leitura do 4º parecer). **Lacuna declarada:** em 1080×1920 não foi medido (exigência que esta SPEC acrescentou depois; vídeo maior deve levar mais tempo nesta máquina) |
| Gosto do whoosh/pop e da trilha ao ouvido | não medido | — |

## Parecer do juiz independente (2026-12-10)

Nota recebida: **82/100** (meta ≥ 90).

| Ponto do parecer | Como foi resolvido |
|---|---|
| F7: clipe mudo com voz sintética por cima | 2ª prova com pessoa real falando (`job_1c49945e27c3`, régua local): rosto achado, plano fechado sem cortar a cabeça, volume −14,2 LUFS. Segue **parcial** (480×854, pessoa parada) |
| "Trilha abaixada pela voz" prometida sem teste | F8: teste incluído em 2026-12-10; marcado **parcial** (limiar a calibrar, ninguém ouviu) |
| "Rosto a 40% do recorte" sem teste | F9, dito na Conferência que só a constante existe |
| Opções `efeitos_ia` e `trilha_descricao` não documentadas | Item 6 de "O que entra": pagas; chave do ElevenLabs sem permissão de efeitos; música só Gemini, sem crédito |
| Direito de uso da `trilha` | Riscos: música protegida derruba ou silencia o vídeo |
| Faltava vídeo de 60 s com tempo | F10 parcial; 📊 77 s de vídeo em ~109 s de relógio (480×854) |
| (achado da prova) 9 de 28 cortes no meio da frase | Resultado, "O que fica de fora", F11 (a fazer) e Conferência |

**Aguarda rejulgamento.**

## Segundo parecer do juiz independente (2026-12-10, rejulgamento)

Nota: **76/100**. Pontos levantados e o que foi feito:

| Ponto | Resposta |
|---|---|
| SPEC descrevia a regra antiga de cortes (o código já mudou) | Resultado, F11 e Conferência reescritos: regra nova, 3 de 23 no meio da frase por cálculo, vídeo não refeito |
| "118 s de relógio" sem origem | Corrigido para ~109 s, pelo banco |
| F10 "coberto" em 480p | Marcado **parcial** (revisto no 4º parecer: cumprido pelo critério escrito; 1080×1920 é lacuna declarada) |
| Contagem de testes desatualizada | 54 casos em 2026-12-10 |

Aguarda novo julgamento.

## Resposta ao terceiro parecer (2026-12-10)

Nota recebida: **80/100**, sem bloqueador.

| Item do parecer | O que foi feito |
|---|---|
| 1. "O que fica de fora" ainda dizia "~1/3 cai no meio" | Reescrito com o número de hoje (3 de 23, 📊 na etapa refeita) e a ressalva de que o vídeo refeito não foi assistido |
| 2. Rótulo de F11 e semente | Legenda do 🧮 corrigida ("conta sobre dados gravados"). F11 agora é 📊: etapa refeita de verdade com **semente 0**, a mesma do `job_1c49945e27c3` (o trabalho não tinha semente; vale o padrão 0) |
| 3. F9 sem teste | Testes novos `tests/test_parecer3.py::test_f9_rosto_fica_a_40_por_cento_da_altura_do_recorte` (9 casos) e `test_f9_rosto_perto_da_borda_o_recorte_nao_sai_do_quadro`. F9 marcado cumprido (movimento `suave` sem teste próprio, dito na Conferência) |
| 4. Prova grátis: refazer `final/cameras` do `job_1c49945e27c3` e contar no `planos` real | **Feito**: etapa rodada de novo pelo provedor `ffmpeg` com o código de hoje, numa pasta de rascunho (o banco só foi lido; o trabalho não mudou). 23 cortes, 20 em ponto bom (87%), 3 no meio da frase. Vídeo refeito não assistido |
| 5. F10 em 1080×1920 com 60 s | **Aberto**: não rodado nesta revisão (fica para o coordenador; é grátis e local, mas pesado nesta máquina). F10 seguia parcial (77 s em 480×854); no 4º parecer passou a cumprido pelo critério escrito, com 1080×1920 como lacuna declarada |
| 6. "O que entra" item 1 com a regra antiga | Reescrito: ordem fim de frase > vírgula > pausa > emenda, e o teto de 5 s que força corte no meio |
| 7. Ouvir whoosh/pop e a trilha | **Aberto, depende do fundador.** (Corrigido no 4º parecer: a tarefa existe, ver abaixo.) |

## Resposta ao quarto parecer (2026-12-10)

Nota recebida: **89/100**, reprovada sem bloqueador, só por texto.

| Item do parecer | O que mudou |
|---|---|
| 1. A resposta ao item 7 dizia "Não achei tarefa" para ouvir os efeitos | Corrigido: a tarefa existe em `TAREFAS-DO-AMANDUS.md`, "Ver os dois primeiros vídeos com movimento por IA e ouvir os efeitos" (item 3: abrir `dados/saidas/job_b9236a081c5f/v0/video.mp4` com som e dizer se os efeitos e o volume agradam). Segue aberto, dependendo do fundador |
| 2. Cabeçalho dizia "NORMAL (não gasta dinheiro …)", mas o item 6 tem opções pagas | Cabeçalho: "NORMAL; opções pagas opcionais (`efeitos_ia` e `trilha_descricao`), desligadas por padrão, pela trava do teto". Orçamento e Resultado dizem "grátis no padrão" |
| (aberto) F10 | Seguida a leitura do parecer: F10 **cumprido** pelo critério escrito (77 s, tempo registrado); 1080×1920 fica como **lacuna declarada** na Conferência |
