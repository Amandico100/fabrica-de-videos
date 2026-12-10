# SPEC-005 · Voz e idiomas: narrar, traduzir e dublar

**Estado:** implementada (dublar sem sincronia de boca); V6 **parcial** (prova real só com voz sintética, falta fala humana); V7 cumprido por teste automático em 2026-12-10 · **aprovada no quarto julgamento (2026-12-10), nota 91** · **Aberta em:** 2026-12-09 · **Nível:** PAGO (centavos por vídeo; teto da prova: US$ 0,15)

## Resultado para o fundador

Pego um vídeo meu em português e recebo o mesmo vídeo falando inglês (ou espanhol, ou outro idioma), com legenda no idioma novo, no mesmo tempo do original. A boca da pessoa **não** acompanha a fala nova: é uma "dublagem de TV", não uma troca de boca. Nos registros da fábrica, custou de US$ 0,015 a 0,017 por vídeo de 20 s (tradução 🧮 calculada pelo uso × tabela; voz 💭 pela tabela de preço); conferir no extrato.

**O que NÃO funciona hoje:** a voz nova é de **outra pessoa** (uma voz pronta do ElevenLabs), não a voz original de quem aparece no vídeo; a boca não acompanha; com mais de uma pessoa falando, todas saem com a mesma voz; a música de fundo do original não é preservada sem vazar a voz original. A única prova real foi feita com um vídeo cuja fala era **voz sintética do Windows**, não gente de verdade.

```
fabrica dublar <fonte> --para en --traduzir-por openai-traducao --voz-por elevenlabs-voz [--voz <id>]
```

## O que já existia

1. **`narrar`** — voz nova sobre o vídeo: [transcrever] → `voz/falar` (`audio.speech`) → `final/voz` (`compose.voice`: troca o áudio; fala mais longa congela o último quadro) → acabamento com a legenda nos tempos da própria voz.
2. **`traduzir`** — legenda em outro idioma: `final/transcrever` (whisper local, grátis) → `idioma/traduzir` (`text.translate`, segmento a segmento, tempos do original mantidos) → legenda queimada.

## O que entra (dublar)

1. **Receita `dublar`**: `final/transcrever` → `idioma/traduzir` → `voz/falar` (no idioma de destino, **uma chamada para o texto todo**) → `voz/encaixar` (NOVO: `compose.dub`, ffmpeg, grátis) → `final/voz` (a etapa de sempre) → `final/legendar` (tempos FINAIS da fala encaixada) → `final/som`. Uma transcrição só; a legenda não transcreve de novo.
2. **Encaixe** (`fabrica/media/dublagem.py`). A unidade é a **frase**: segmentos vizinhos se juntam até fechar a frase (o whisper às vezes corta no meio — visto na prova real). A fala nova é cortada nos limites das frases pelo tempo de cada palavra (o ElevenLabs devolve; a tradução tem o mesmo texto, então a palavra *i* da fala é a palavra *i* do texto; se o número não bater, reparte proporcional e avisa "aproximado"). Cada pedaço vai para o início da frase original e:
   - cabe na frase → 1,0×; fala mais curta → silêncio no resto (nunca desacelera);
   - não cabe → acelera até **1,15×** (`atempo`, o tom não muda);
   - nem assim → fica a 1,15× e **invade a pausa** até a próxima frase;
   - nem assim → **empurra** as seguintes; na última, passa do fim e o `final/voz` **congela o último quadro** o que faltar.
   - Saídas: `audio` (WAV mono) + `transcricao` com os tempos finais (`tempos: medidos` se vieram do serviço, `estimados` se não) + relatório por frase em `cost_basis` (duração original, nova, fator, deslocamento, regra).
3. **Por que uma chamada de voz só** (e não uma por frase): voz contínua, entonação natural entre as frases, uma cobrança e um pedido só (menos falha). O custo do corte é ter de mapear palavras → frases, que o alinhamento por caractere resolve com exatidão. Uma chamada por frase daria encaixe trivial, mas entonação "recomeçando" a cada frase e N pedidos.
4. **Parâmetros**: `idioma_destino` (obrigatório), `voz`, `manter_som_original` (padrão não; mistura o original baixo, volume 0,15 — **a voz original vaza junto**), `legendas` (sim), `estilo` (destaque), `som` (sim), `cameras` (não).
5. **Sem campeão** de `text.translate` e `audio.speech`: sem escolha explícita (`provider_overrides`; na linha de comando `--traduzir-por` e `--voz-por`), erro em português com as opções. `compose.dub` tem campeão (`ffmpeg-dublagem`, local e grátis).
6. **Honestidade**: título "Dublar vídeo (sem sincronia de boca)"; o aviso fica no `cost_basis` do encaixe e na linha de comando. Fonte marcada `referencia` é barrada pelo motor (tradutor e voz mandam dados para fora).
7. **Painel**: `campos` com grupos "Idioma" (para onde, quem traduz), "Voz" (quem fala, voz, manter som original) e "Acabamento" (legendas, estilo, som).

## O que fica de fora

- **Sincronia de boca.** Exige modelo de vídeo em placa de vídeo alugada (custo e etapa à parte). Opções abertas do R6: X-Dub (Apache 2.0, ~21 GB, dublagem sem máscara), LatentSync 1.6 (Apache 2.0, 18 GB), MuseTalk 1.5 (MIT, conferir a licença do dataset HDTF; 4 GB), InfiniteTalk (Apache 2.0). Entraria como etapa nova depois do `final/voz`, sem mudar o resto.
- **Clone da voz original.** A chave atual do ElevenLabs só tem `text_to_speech`. Seria preciso: chave com `create_instant_voice_clone`, plano **Starter** ou acima, 10 s+ de voz limpa da pessoa (recomendado 1–2 min) e **autorização da pessoa** dona da voz. Alternativa aberta: Qwen3-TTS (Apache 2.0, clona com 3 s, português entre os idiomas), em GPU.
- **Separação de voz e fundo** (manter a música e tirar só a voz). Sem isso, `manter_som_original` vaza a voz original. Caminho: isolamento de voz do ElevenLabs (US$ 0,12/min, exige permissão `audio_isolation`) ou separador aberto (ex.: Demucs) em CPU/GPU.
- Dublagem pronta do ElevenLabs (`/v1/dubbing`, US$ 2,20/min no v2): faz tudo, mas é ~100× mais cara e a chave não tem a permissão.
- Mais de uma pessoa falando (uma voz só para todos).
- **Não funciona hoje, com todas as letras:** manter a voz original da pessoa; boca sincronizada; música de fundo sem a voz original; prova com fala humana de verdade (só houve com voz sintética do Windows); marcar o selo de IA na rede social (é o fundador quem marca ao publicar).

## Aceite

| # | Prova | Como se mede |
|---|---|---|
| V1 | Encaixe: cabe sem mexer; acelera ≤ 15%; invade a pausa; empurra; passa do fim; fala curta = silêncio; nunca < 1,0× | teste automático (conta pura) |
| V2 | Frases cortadas no meio pelo transcritor viram uma frase só | teste automático |
| V3 | Cada pedaço soa no instante planejado (sem adiantar) | teste com ffmpeg + `silencedetect` |
| V4 | Receita de ponta a ponta com transcritor, tradutor e voz falsos: plano certo, uma transcrição, uma chamada de voz, áudio final = dublagem, legenda no idioma novo nos tempos finais, vídeo só cresce quando congela | teste automático |
| V5 | Sem tradutor/voz escolhidos: erro claro com as opções (motor e linha de comando); planos de `narrar`, `traduzir`, `acabar` iguais | teste automático |
| V6 | Prova real paga pelo motor, ≤ US$ 0,15: fala certa e inteira (whisper no resultado × tradução), tempos por frase, legenda bate com a fala | medido |
| V7 | Falha depois da tradução: se uma etapa local (ex.: o encaixe) falhar, o que já foi cobrado (tradução e voz) fica registrado e **não é cobrado de novo** ao "Tentar de novo" (só a etapa que falhou volta para a fila; as saídas pagas são reaproveitadas) | teste automático (contagem de chamadas e custo antes × depois) |
| V8 | Tempo nesta máquina: etapas locais em **no máximo 60 s para 20 s de vídeo**, separado em etapas locais e chamadas pagas, registrado por tentativa | 📊 durações das tentativas no banco |

## Riscos

- **Transcritor sem pontuação** (fala corrida): tudo vira uma frase só; o encaixe ainda funciona (no máximo 1,15× e empurra), mas perde o "respiro" das pausas originais.
- **Idioma mais longo que o original** (ex.: alemão): mais aceleração e congelamento no fim; 1,15× é o limite antes de soar apressado.
- **Mapeamento aproximado**: se o serviço de voz mudar o texto (normalizar números), as palavras são repartidas por tamanho e o corte pode cair um pouco fora; fica registrado em `cost_basis.mapeamento`.
- Vozes "Default" do ElevenLabs expiram em 31/12/2026 (a voz padrão pode mudar).
- **Rede social:** vídeo em que uma pessoa real parece falar outro idioma com voz sintética exige o selo de conteúdo alterado/IA (YouTube "conteúdo alterado ou sintético", TikTok "gerado por IA", Meta "Info de IA"). Só dublar quem autorizou por escrito. A fábrica não marca isso sozinha: o fundador marca ao publicar. **O aviso antes de criar é só um texto: a fábrica não trava a criação e não guarda prova de que a autorização existe. Guarde o documento de autorização por fora.** (O painel mostra esse aviso fixo junto do vídeo e antes de criar.)

## Conferência

Legenda: 📊 **medido** (um instrumento mediu: tempo, duração, palavras, volume) · 🧮 **calculado** (uso informado pelo serviço × preço de tabela; **não** é a cobrança do extrato — conferir no extrato) · 💭 **estimado** (tabela de preço ou conta nossa). **Parcial** = cumprido só com voz sintética, só com simulado ou só em parte.

| Item | Situação | Resultado |
|---|---|---|
| V1–V3, V5 | 📊 `tests/test_dublar.py` (**15 testes**, contados em 2026-12-10) + `tests/test_voz_e_musica.py` | última rodada verde registrada: 2026-12-10, antes do terceiro parecer (os dois arquivos não mudaram nesta revisão e não foram rodados de novo por ela) |
| V4 | **cumprido com serviços falsos** | o plano de ponta a ponta com falsos está testado; o caso "a fala cabe e o vídeo **não** cresce" ganhou teste próprio em 2026-12-10 (`tests/test_dublar.py::test_dublar_de_ponta_a_ponta_com_fala_que_cabe_nao_aumenta_o_video`). Falta repetir com serviço pago de verdade |
| V6 no geral | **parcial** | a fonte da prova foi **voz sintética do Windows** ("Maria", pt-BR), não fala humana; a voz nova é uma voz pronta do ElevenLabs (outra pessoa) |
| V3 achado | 📊 | o `amix` sozinho jogava fora o silêncio inicial (tudo saía 0,3 s adiantado); corrigido com base de silêncio desde o zero e teste de regressão |
| V2 achado | 📊 prova real | whisper cortou "com cobertura \| de chocolate."; antes da correção ficavam 3,2 s de silêncio no meio da frase em inglês |
| V6 inglês | 📊 `job_c5db9181f418` (v1), fonte `src_491b0ab6b012` (fala **sintética** do Windows, pt-BR, 19,7 s — "vídeo meu" aqui é um vídeo de teste com voz de computador) | frase 1: 13,80 s original → 8,94 s nova, 1,0×, deslocamento 0; frase 2: 2,72 → 2,02 s, 1,0×, 0. Duração final 19,667 s (= original, nada congelado) |
| V6 inglês: o que saiu | 📊 whisper `small` no vídeo final | "Hey everyone! Today I'll show you how to make a fluffy carrot cake with chocolate frosting. It's super easy and ready in 40 minutes. Save this video so you don't forget." = a tradução, palavra por palavra |
| V6 legenda × fala | 📊 **conferido em só 2 quadros** (amostra pequena; não é uma conferência do vídeo inteiro) | 3,0 s: destaque em "fluffy" (whisper ouviu "fluffy" em 2,84 s, "carrot" em 3,20 s); 15,5 s: destaque em "video" (ouvido em 15,39 s) |
| V6 espanhol | 📊 `job_b7e2a49038da` | 13,80 → 10,28 s e 2,72 → 2,19 s, 1,0×; whisper no resultado = a tradução (só "vídeo" com acento e vírgulas diferentes) |
| V6 custo da tradução | 🧮 calculado pelo uso que a OpenAI informou × preço por token | inglês US$ 0,0016 (a estimativa antes de rodar dizia 0,0068); espanhol US$ 0,0017 |
| V6 custo da voz | 💭 **estimado pela tabela de preço; conferir no extrato** (o ElevenLabs não devolve o valor cobrado; contamos os caracteres × preço de tabela) | inglês US$ 0,0136 (170 caracteres); espanhol US$ 0,0148 (185 caracteres) |
| V6 custo total | 🧮 + 💭 | **US$ 0,0317** registrado (não é o extrato) |
| V7 falha depois da tradução | **cumprido por teste automático** (serviços falsos, sem rede) | 📊 `tests/test_parecer3.py::test_v7_dublar_encaixe_falha_e_tentar_de_novo_nao_paga_traducao_nem_voz`: o encaixe falha na 1ª vez; depois de "Tentar de novo" (`retry_failed` + `run_job`) o trabalho conclui com **1** transcrição, **1** chamada de tradução e **1** de voz, custo total igual antes e depois, e só `voz/encaixar` ganha 2ª tentativa. O histórico de tentativas é o que o painel mostra; a tela em si não foi conferida por este teste |
| V8 tempo nesta máquina | 📊 durações das tentativas no banco (`dados/fabrica.db`) | `job_c5db9181f418`, 1ª passada: etapas locais **29,0 s** (transcrever 17,0 · encaixar 0,2 · voz no vídeo 2,6 · legenda 4,1 · som 5,1) + chamadas pagas 5,6 s; 35,6 s de relógio para 19,7 s de vídeo. `job_b7e2a49038da`: locais 46,9 s (legenda 10,7 e som 14,0 nessa rodada) + pagas 5,4 s; 71,5 s de relógio. Ou seja, **~30 a 47 s de etapas locais para 20 s de vídeo**; varia com a carga da máquina (amostra: 2 rodadas) |
| V8 contra a meta (etapas locais ≤ 60 s para 20 s de vídeo) | 📊 | **cumprido** nas duas provas: 29,0 s e 46,9 s |
| Voz soa natural ao ouvido | não medido | quem testou não ouve áudio; o dono precisa ouvir |

## Parecer do juiz independente (2026-12-10)

Nota recebida: **79/100** (meta ≥ 90), com um bloqueador.

| Ponto do parecer | Como foi resolvido |
|---|---|
| Bloqueador: selo de IA e consentimento na rede social | Riscos: parágrafo "Rede social" (selo de cada rede, só dublar quem autorizou por escrito, o fundador marca ao publicar). No painel: aviso fixo junto do vídeo e linha de aviso antes de criar a `dublar` |
| V6: custo da voz não é medido | Conferência separa 🧮 tradução (uso × tabela) de 💭 voz (tabela; conferir no extrato) |
| V4: caso "cabe e não cresce" de ponta a ponta sem teste | Teste incluído em 2026-12-10 (`test_dublar_de_ponta_a_ponta_com_fala_que_cabe_nao_aumenta_o_video`) |
| V6 "vídeo meu" era voz sintética | Dito no Resultado, em "O que fica de fora" e na Conferência |
| "Legenda bate com a fala" só em 2 quadros | Dito na Conferência |
| A voz é de outra pessoa | Dito no Resultado |
| Faltava critério para o que já foi cobrado quando falha depois da tradução | V7 (a fazer) |
| Faltava tempo nesta máquina | V8 (a fazer como critério); 📊 medido no banco: 29,0 s e 46,9 s de etapas locais para 19,7 s de vídeo |

**Aguarda rejulgamento.**

## Segundo parecer do juiz independente (2026-12-10, rejulgamento)

Nota: **88/100**. Pontos levantados e o que foi feito:

| Ponto | Resposta |
|---|---|
| V8 sem meta | Meta escrita (etapas locais ≤ 60 s para 20 s de vídeo); cumprida nas duas provas |
| Consentimento é só texto, sem registro | Dito em Riscos com todas as letras |
| Custo do Resultado misturava duas bases | Reescrito: US$ 0,015 a 0,017 registrados, tradução 🧮 e voz 💭 |

Aguarda novo julgamento.

## Resposta ao terceiro parecer (2026-12-10)

Nota recebida: **87/100**, sem bloqueador.

| Item do parecer | O que foi feito |
|---|---|
| 1. V8 com a frase velha "Critério com meta ainda não definido" | Apagada; a linha diz a amostra (2 rodadas) e a seguinte mostra a meta cumprida |
| 2. `test_dublar.py` tinha 15 testes, não 14 | Corrigido para 15, com a data da última rodada verde registrada (2026-12-10) |
| 3. V7 sem teste | Teste novo `tests/test_parecer3.py::test_v7_dublar_encaixe_falha_e_tentar_de_novo_nao_paga_traducao_nem_voz` (encaixe falha uma vez; tradução e voz com 1 chamada cada; custo igual antes e depois). V7 reescrito com o que o teste prova e marcado cumprido |
| 4. Cabeçalho "implementada" com aceite aberto | Cabeçalho diz: V6 parcial (só voz sintética), V7 cumprido por teste |
| 5. V6 com fala humana depende do fundador; "tarefa não existe" | **A tarefa já existe** em `TAREFAS-DO-AMANDUS.md` ("Gravar 2 clipes seus de 10 a 15 segundos, falando em português", cita SPEC-005 e SPEC-006 e pede a frase de autorização "pode usar minha voz e imagem nos testes"). V6 segue **aberto, depende do fundador** gravar os clipes |
