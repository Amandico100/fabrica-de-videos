# SPEC-006 · Acabamento local, parte 1: transcrição e legendas

**Estado:** implementada (parte 1); E7 **parcial** (português só com voz sintética; fala humana só em inglês); E8 **não cumprido** (a régua usada não foi escrita por pessoa); E11 **aberto** (nenhuma prova com fala humana em português); reprovada no quarto julgamento (2026-12-10), nota 88 · **Menor prova que destrava os três (grátis, local, ~5 min):** os 2 clipes do fundador falando em português (tarefa "Gravar 2 clipes seus de 10 a 15 segundos, falando em português" em `TAREFAS-DO-AMANDUS.md`), com ele escrevendo ou confirmando palavra por palavra o texto falado; `fabrica legendar <fonte>` com o modelo `small` (o padrão); contar os erros a cada 100 palavras e olhar 3 quadros · **Aberta em:** 2026-12-09 · **Nível:** NORMAL (não gasta dinheiro, não sai da máquina)

Orçamento: **US$ 0** — tudo roda nesta máquina, em CPU.

## Resultado para o fundador

Marco "Colocar legendas no vídeo novo" (ou rodo `fabrica legendar <fonte>` em qualquer vídeo meu) e recebo o vídeo com legenda curta, 1 a 3 palavras por vez, na parte de baixo da tela, a cerca de 73% da altura da tela (regra de mercado para ficar fora dos botões do Reels/TikTok; 💭 não medida em cada aplicativo). No estilo "destaque" a palavra falada fica amarela. Não custa nada e o áudio não sai do computador.

**O que NÃO funciona hoje:** não dá para corrigir a transcrição à mão antes de legendar (palavra errada vira legenda errada); se o vídeo de origem **já tem legenda queimada**, desde 2026-12-10 a fábrica percebe e põe a nossa numa faixa que não encosta na antiga, mas **o vídeo continua com duas legendas visíveis** (a opção de cobrir a antiga funciona, porém deixa uma tarja aparente); o primeiro uso precisa de internet e baixa ~480 MB (sem internet, desde 2026-12-10 a etapa para com uma mensagem em português dizendo isso); a faixa segura de cada app não foi medida. A prova com fala humana foi feita em **inglês** (vídeo de terceiros, só régua local); em português só houve voz sintética.

## O que entra

1. **Transcrição** (`audio.transcribe`) — provedor `whisper-local`: Whisper via faster-whisper em CPU, int8, modelo `small` por padrão (`tiny`/`base` aceitos em `modelo_whisper`). Devolve `transcricao.json` com idioma, duração, texto e segmentos com tempo por palavra. Rótulo `generativo` (é IA), custo 0, base do custo `cpu-local`. Vídeo sem áudio ou sem fala: transcrição vazia, sem erro.
2. **Legendas** (`compose.captions`) — provedor `ffmpeg`: blocos de até 3 palavras / 20 caracteres seguindo o tempo das palavras; arquivo ASS nosso; fonte Arial Black (ou Segoe UI Black / Arial), contorno preto, tamanho 8,5% do menor lado, base do texto a 73% da altura. Estilos `bloco` e `destaque` (`cor_destaque`, padrão amarelo). Transcrição vazia: copia o vídeo e registra o motivo. Rótulo `montagem`.
3. **Receitas** — `modelar` ganha `legendas` (padrão não): depois de `final/montar` entram `final/transcrever` e `final/legendar`, e a comparação usa o legendado. Receita nova `legendar`: fonte → transcrever → legendar.
4. **Saída** — com legenda, `video.mp4` é o legendado (o último elo de acabamento pronto) e, quando existe o montado cru da `modelar`, ele vai ao lado como `video-sem-acabamento.mp4` (conferido em `fabrica/cli.py`, `_export`; o nome antigo `video-sem-legenda.mp4` não existe mais). Na `legendar`/`acabar`, que partem de um vídeo pronto, só sai `video.mp4`. O painel mostra o legendado em "Só o novo".
5. **Painel** — caixa "Colocar legendas no vídeo novo" e escolha do estilo; rótulos "Transcrição" e "Legendas".

## O que fica de fora

- Corrigir a transcrição à mão antes de legendar (parte 2).
- Emojis, animação de entrada, caixa atrás do texto, legendas em duas linhas.
- Tradução e dublagem (SPEC-005 cuida de voz).
- Modelos Whisper maiores (`medium`, `large-v3`): lentos demais nesta máquina.
- **Não funciona hoje, com todas as letras:** revisão manual da transcrição; tirar de verdade a legenda já queimada no original (dá para desviar dela ou cobri-la com tarja, não apagá-la); uso sem internet na primeira vez (baixa ~480 MB do Hugging Face); prova com fala humana **em português** (a de fala humana foi em inglês).

## Capacidades e modelos

| Capacidade | Entrada do catálogo | Peça | Licença | Custo |
|---|---|---|---|---|
| `audio.transcribe` | `whisper-local` (campeão) | faster-whisper + pesos Whisper `small` | MIT · MIT | grátis, CPU local |
| `compose.captions` | `ffmpeg-legendas` (campeão) | ffmpeg + libass | LGPL/GPL | grátis, CPU local |

## Aceite

| # | Prova | Como se mede |
|---|---|---|
| E1 | Blocos de no máximo 3 palavras / 20 caracteres, na ordem e sem sobreposição | teste automático |
| E2 | ASS seguro: `{`, `\`, quebra de linha neutralizados; acentos mantidos | teste automático |
| E3 | Legenda queimada mantém duração (±0,1 s), resolução, fps e áudio, e muda a faixa da legenda | teste com ffmpeg no clipe sintético |
| E4 | Vídeo **sem áudio** não quebra: transcrição vazia, sem chamar o modelo, motivo registrado ("vídeo sem áudio"); transcrição vazia na legenda copia o vídeo e registra "sem fala" | teste automático |
| E5 | Receita `legendar` termina pelo motor e o resumo diz `generativo` | teste automático |
| E6 | `modelar` com legendas e simulado continua `simulado`; sem legendas, plano igual ao de antes (12 etapas no clipe de teste) | teste automático |
| E7 | Prova real: fala em português, transcrita e legendada nesta máquina | tempo medido, quadro conferido a olho |
| E8 | Acerto em fala humana: **no máximo 3 palavras erradas a cada 100**, contra uma referência escrita por pessoa. **Atenção:** a única medição até hoje (2,6/100, inglês) usou como régua a legenda queimada pelo autor, de origem desconhecida e lida por IA — isso **não** é "referência escrita por pessoa", então o critério **não está cumprido** | 📊 comparação palavra a palavra |
| E9 | Tempo de transcrição registrado por minuto de vídeo (meta nesta máquina: até 60 s por minuto no `small`) | 📊 `cost_basis.segundos_de_processamento` ÷ duração |
| E10 | Primeiro uso: precisa de internet e baixa ~480 MB (modelo `small`); sem internet, erro em português dizendo isso e o que fazer | teste automático |
| E11 | **(a fazer)** Acerto em fala humana em **português**: no máximo 3 palavras erradas a cada 100, contra transcrição feita por uma pessoa (o modelo `small` costuma errar mais em português do que em inglês) | 📊 comparação palavra a palavra |

## Riscos

- **Tempo de CPU.** Máquina fraca; o `small` pode ficar lento em vídeo longo. Saída: `modelo_whisper=base`.
- **Erro de transcrição em gíria e nome próprio.** Sem revisão manual nesta parte; vira legenda errada.
- **Fonte.** Depende das fontes do Windows; em outra máquina cai para Arial/DejaVu.
- **Legenda dupla.** Vídeo que já vem com legenda queimada: um detector local de texto (PP-OCRv3 do opencv_zoo, Apache-2.0, 2,4 MB baixados uma vez; sem o modelo ele diz "não sei" e nada muda) acha a faixa da legenda antiga; `legenda_posicao=auto` (padrão) põe a nossa numa faixa que não encosta nela nem no rosto; `legenda_existente=cobrir` desfoca a antiga com uma tarja (só quando a faixa é baixa; a tarja aparece). Continuam duas legendas na tela se a antiga for mantida: para um vídeo limpo, desligar `legendas` ou usar um original sem legenda. Legenda antiga alinhada à esquerda pode escapar do detector.
- **Primeiro uso baixa o modelo** do Hugging Face (~480 MB no `small`); sem internet na primeira vez, a etapa falha com a mensagem "não consegui carregar o modelo de transcrição … precisa de internet: conecte e use 'Tentar de novo', ou escolha modelo_whisper=tiny" (o erro original da biblioteca vai no fim, como detalhe técnico). Qualquer falha ao carregar o modelo (não só falta de internet) cai nessa mesma mensagem.
- **Vídeo com áudio mas sem fala** (só música, ruído ou silêncio gravado): nunca foi passado pelo Whisper de verdade; o Whisper pode "ouvir" palavras que não existem e gerar legenda fantasma. Lacuna declarada (era parte do E4).

## Conferência

Legenda: 📊 **medido** (um instrumento mediu) · 🧮 **calculado** (não se aplica: custo zero) · 💭 **estimado**. **Parcial** = cumprido só com voz sintética, só com simulado ou só em parte.

| Item | Situação | Resultado |
|---|---|---|
| E1–E3, E5, E6 | 📊 testes automáticos (`tests/test_acabamento.py`, 15 testes) | verdes em **2026-12-10** (rodada depois da mudança em `whisper_local.py` desta revisão: 15 de 15) |
| E4 (critério reescrito em 2026-12-10: "sem áudio") | **cumprido por teste** | 📊 `tests/test_acabamento.py::test_video_sem_audio_da_transcricao_vazia_sem_chamar_o_modelo` (vídeo mudo de verdade: transcrição vazia, modelo não chamado, motivo "vídeo sem áudio") e `test_transcricao_vazia_copia_o_video_e_registra_o_motivo`. "Áudio sem fala" passou para Riscos como lacuna: não foi passado pelo Whisper |
| E7 | **parcial** | em português, só com voz sintética do Windows (abaixo). Com fala humana: feito em inglês (prova de 2026-12-10, abaixo) — falta fala humana em português |
| E7 tempo de transcrição (voz sintética) | 📊 | `small` int8: **12,7 s para 19,7 s de fala** (voz sintética "Maria" do Windows, pt-BR), modelo já baixado. A primeira tentativa (download anônimo do modelo incluído) levou 429 s e falhou no achado abaixo; o tempo só do download não foi separado |
| E7 texto | 📊 | 32 palavras, idioma `pt`, sem erro de palavra; "quarenta" virou "40" |
| E7 legenda legível e no lugar | 📊 olhado em 3 quadros (720×1280) | Arial Black, contorno preto, base a ~72% da altura; destaque amarelo na palavra certa; "Olá" com acento correto; 12 blocos |
| E7 legendagem (ffmpeg) | 📊 | 4,8 s para 19,7 s de vídeo 720×1280 |
| Prova com fala humana | 📊 `job_1c49945e27c3` (receita `acabar`, 2026-12-10), fonte `src_8f4351f43546`: short "About the memes" do canal Blender (licença CC-BY informada pelo YouTube), 77,2 s, 480×854, homem falando inglês para a câmera, com trechos de montagem de memes. Baixado pela própria fábrica como `referencia`: **só régua local**, não foi enviado a serviço nenhum e não entra no git | idioma detectado `en`; 237 palavras; 97 blocos de legenda |
| E9 tempo por minuto (fala humana) | 📊 `cost_basis.segundos_de_processamento` | **56,8 s para 77,2 s = ~44 s por minuto de vídeo** (`small` int8, modelo já baixado). Com a voz sintética: 12,7 s para 19,7 s = ~39 s/min |
| E8 acerto (fala humana) — **parcial: medido só em inglês** | 📊 comparação palavra a palavra contra a **legenda queimada pelo autor no próprio vídeo** (origem desconhecida: pode ter saído de ferramenta automática; lida quadro a quadro por um agente de IA, não por uma pessoa), lida em 37 quadros, um a cada 2 s: amostra de ~192 palavras (~80% do texto) | **5 divergências em ~192 palavras ≈ 2,6 a cada 100**: "a goal" → "the goal"; "And while" → "While"; "donations" → "donation"; "place" → "placed"; "on the blender.org" → "on Blender.org". Nenhuma muda o sentido. A legenda do autor pode não ser literal ("placed" parece ser o que foi dito), então é um teto, não a taxa exata. Segunda régua: a legenda **automática** do YouTube (também é máquina, não serve de verdade): 6 divergências em ~235 palavras, das quais 1 é "uh" (o Whisper omite hesitação) |
| E8 nomes e números | 📊 | "Blender", "Blender Foundation", "Development Fund", "20 million", "1%", "2%", "200%" e "Blender.org" certos |
| E7 legenda legível (fala humana) | 📊 olhado em 3 quadros (6,5 s, 9,0 s, 45,0 s) | legível, palavra falada em amarelo, não é ampliada no plano fechado. **Defeito:** o original já tinha legenda queimada (branca, embaixo) e a nossa ficou logo acima dela — **legenda dupla** |
| Legenda dupla (correção de 2026-12-10) | 📊 detector conferido em 19 vídeos locais (12 com texto queimado, dos quais só 4 com legenda de terceiros e 8 com legendas nossas — amostra otimista; 7 sem legenda, 3 deles com texto no cenário): 19 de 19 certos, 2,5 a 6 s por vídeo. Conferido a olho em 3 quadros da etapa de legenda refeita sobre a saída do `job_1c49945e27c3` (o trabalho inteiro não foi refeito) | legenda antiga achada em 9 de 10 quadros; a nova foi para a faixa 0,605–0,682 da altura, cerca de uma linha acima da antiga, sem encostar, fora do rosto e legível. Num quadro de gravação de tela a legenda fica sobre texto do fundo (legível pelo contorno). Com `cobrir`, a antiga fica ilegível mas aparecem duas tarjas. Vídeo sem legenda: posição igual à de antes. Testes em `tests/test_defeitos_abertos.py` |
| E7 legendagem (fala humana) | 📊 | 14,8 s para 77,2 s de vídeo 480×854 |
| E10 primeiro uso sem internet | **cumprido por teste** (falha simulada, sem rede) | 📊 `tests/test_parecer3.py::test_e10_sem_internet_no_primeiro_uso_vira_erro_em_portugues`: a biblioteca levanta erro de conexão ao baixar; sai `ProviderError` em português ("precisa de internet", "conecte", "Tentar de novo", "modelo_whisper=tiny") com o detalhe técnico no fim, e nada quebrado fica guardado no cache. Código: `fabrica/providers/whisper_local.py` (`_carregar` e `sem_modelo`). Não foi provado desligando a internet de verdade |
| E11 fala humana em português | **a fazer** | nenhuma prova com gente falando português até hoje (só voz sintética em português e gente falando inglês) |
| Faixa segura em cada app (Reels, TikTok, Shorts) | não medido; 73% é regra de mercado (💭) | — |

**Achado:** o decodificador de áudio embutido do faster-whisper 1.2.1 quebra com o PyAV 19 (`metadata_errors`). O áudio passou a ser decodificado pelo nosso ffmpeg (16 kHz mono) e entregue pronto ao Whisper.

## Parecer do juiz independente (2026-12-10)

Nota recebida: **82/100** (meta ≥ 90).

| Ponto do parecer | Como foi resolvido |
|---|---|
| Item 4 de "O que entra" desatualizado (`video-sem-legenda.mp4`) | Corrigido para `video-sem-acabamento.mp4`, conferido em `fabrica/cli.py` (`_export`) |
| E4 só testado com transcrição vazia injetada | Marcado **parcial** na Conferência (depois, no 3º parecer, o E4 foi reescrito para "sem áudio" e está cumprido por teste) |
| E7 só com voz sintética | Prova com fala humana feita (`job_1c49945e27c3`, inglês, régua local); E7 segue **parcial** até haver fala humana em português |
| Faltava critério de acerto em fala humana | E8: no máximo 3 palavras erradas a cada 100; 📊 medido ~2,6 a cada 100 contra a legenda do autor (depois reconhecido: essa régua não serve, e o E8 **não** está cumprido) |
| Faltava tempo por minuto de vídeo | E9; 📊 ~44 s por minuto com fala humana |
| Faltava dizer que o primeiro uso precisa de internet e baixa ~480 MB | Resultado, "O que fica de fora" e E10 |
| (achado da prova) legenda dupla em vídeo que já tem legenda | Resultado, Riscos e Conferência |

**Aguarda rejulgamento.**

## Segundo parecer do juiz independente (2026-12-10, rejulgamento)

Nota: **84/100**. Pontos levantados e o que foi feito:

| Ponto | Resposta |
|---|---|
| E8 medido só em inglês e marcado como cumprido | Marcado **parcial**; critério novo E11 para português, a fazer |
| Régua do E8 tratada como "escrita por gente" | Corrigido: origem desconhecida, lida por agente de IA |
| "Fora da área dos botões" dito como fato | Trocado por "a cerca de 73% da altura (regra de mercado, não medida em cada aplicativo)" |

Aguarda novo julgamento.

## Resposta ao terceiro parecer (2026-12-10)

Nota recebida: **85/100**, sem bloqueador.

| Item do parecer | O que foi feito |
|---|---|
| 1. E10 sem tratamento (erro cru da biblioteca, em inglês) | Código: `whisper_local._carregar` envolve o carregamento do modelo e levanta `ProviderError` em português dizendo que o 1º uso baixa o modelo, precisa de internet, e o que fazer (conectar e "Tentar de novo", ou `modelo_whisper=tiny`). Teste novo `tests/test_parecer3.py::test_e10_sem_internet_no_primeiro_uso_vira_erro_em_portugues`. E10 marcado cumprido por teste (falha simulada) |
| 2. Data da rodada de E1–E3, E5, E6 desatualizada | `tests/test_acabamento.py` rodado de novo em 2026-12-10, depois da mudança no `whisper_local.py`: 15 de 15 verdes. Data atualizada na Conferência |
| 3. E4 parcial | Escolhida a saída de texto: E4 passa a ser "sem áudio" (já testado em `test_video_sem_audio_da_transcricao_vazia_sem_chamar_o_modelo`); "áudio sem fala pelo Whisper de verdade" entrou em Riscos como lacuna. Motivo: o teste com Whisper de verdade baixaria o modelo `tiny` na primeira rodada (rede) e deixaria a suíte mais lenta nesta máquina |
| 4. E7, E8 e E11 dependem de fala humana em português; "tarefa não existe" | **A tarefa já existe** em `TAREFAS-DO-AMANDUS.md` ("Gravar 2 clipes seus de 10 a 15 segundos, falando em português", cita SPEC-005 e SPEC-006 e pede a autorização de uso). Seguem **abertos, dependem do fundador** |
| 5. E8: dizer no próprio critério que a régua usada não serve | Escrito no critério E8 do Aceite: a régua (legenda do autor, lida por IA) não é "referência escrita por pessoa"; o 2,6/100 **não** cumpre o E8 |

## Resposta ao quarto parecer (2026-12-10)

Nota recebida: **88/100**, reprovada sem bloqueador.

| Item do parecer | O que mudou |
|---|---|
| 1. [PROVA + FUNDADOR] E8 e E11 sem medida válida com fala humana em português | **Aberto, depende do fundador.** Nada foi medido. O cabeçalho agora diz qual é a menor prova que destrava E7, E8 e E11 de uma vez (grátis, local): os 2 clipes da tarefa "Gravar 2 clipes seus de 10 a 15 segundos, falando em português", o fundador escrevendo ou confirmando o texto falado, `fabrica legendar` com o `small` e a contagem de erros a cada 100 palavras, mais 3 quadros olhados |
| 2. [TEXTO] Cabeçalho dizia só "implementada (parte 1)" | Cabeçalho lista E7 parcial, E8 não cumprido e E11 aberto, como a 005 e a 007 |
