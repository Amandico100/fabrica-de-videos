# SPEC-005 · Voz e idiomas: narrar, traduzir e dublar

**Estado:** implementada (dublar sem sincronia de boca) · **Aberta em:** 2026-12-09 · **Nível:** PAGO (centavos por vídeo; teto da prova: US$ 0,15)

## Resultado para o fundador

Pego um vídeo meu em português e recebo o mesmo vídeo falando inglês (ou espanhol, ou outro idioma), com legenda no idioma novo, no mesmo tempo do original. A boca da pessoa **não** acompanha a fala nova: é uma "dublagem de TV", não uma troca de boca. Custa cerca de US$ 0,02 por vídeo de 20 s.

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

## Aceite

| # | Prova | Como se mede |
|---|---|---|
| V1 | Encaixe: cabe sem mexer; acelera ≤ 15%; invade a pausa; empurra; passa do fim; fala curta = silêncio; nunca < 1,0× | teste automático (conta pura) |
| V2 | Frases cortadas no meio pelo transcritor viram uma frase só | teste automático |
| V3 | Cada pedaço soa no instante planejado (sem adiantar) | teste com ffmpeg + `silencedetect` |
| V4 | Receita de ponta a ponta com transcritor, tradutor e voz falsos: plano certo, uma transcrição, uma chamada de voz, áudio final = dublagem, legenda no idioma novo nos tempos finais, vídeo só cresce quando congela | teste automático |
| V5 | Sem tradutor/voz escolhidos: erro claro com as opções (motor e linha de comando); planos de `narrar`, `traduzir`, `acabar` iguais | teste automático |
| V6 | Prova real paga pelo motor, ≤ US$ 0,15: fala certa e inteira (whisper no resultado × tradução), tempos por frase, legenda bate com a fala | medido |

## Riscos

- **Transcritor sem pontuação** (fala corrida): tudo vira uma frase só; o encaixe ainda funciona (no máximo 1,15× e empurra), mas perde o "respiro" das pausas originais.
- **Idioma mais longo que o original** (ex.: alemão): mais aceleração e congelamento no fim; 1,15× é o limite antes de soar apressado.
- **Mapeamento aproximado**: se o serviço de voz mudar o texto (normalizar números), as palavras são repartidas por tamanho e o corte pode cair um pouco fora; fica registrado em `cost_basis.mapeamento`.
- Vozes "Default" do ElevenLabs expiram em 31/12/2026 (a voz padrão pode mudar).

## Conferência

| Item | Medido? | Resultado |
|---|---|---|
| V1–V5 | 📊 `tests/test_dublar.py` (14 testes) + `tests/test_voz_e_musica.py` | verdes em 2026-12-10 |
| V3 achado | 📊 | o `amix` sozinho jogava fora o silêncio inicial (tudo saía 0,3 s adiantado); corrigido com base de silêncio desde o zero e teste de regressão |
| V2 achado | 📊 prova real | whisper cortou "com cobertura \| de chocolate."; antes da correção ficavam 3,2 s de silêncio no meio da frase em inglês |
| V6 inglês | 📊 `job_c5db9181f418` (v1), fonte `src_491b0ab6b012` (fala sintética pt-BR, 19,7 s) | frase 1: 13,80 s original → 8,94 s nova, 1,0×, deslocamento 0; frase 2: 2,72 → 2,02 s, 1,0×, 0. Duração final 19,667 s (= original, nada congelado) |
| V6 inglês: o que saiu | 📊 whisper `small` no vídeo final | "Hey everyone! Today I'll show you how to make a fluffy carrot cake with chocolate frosting. It's super easy and ready in 40 minutes. Save this video so you don't forget." = a tradução, palavra por palavra |
| V6 legenda × fala | 📊 2 quadros olhados | 3,0 s: destaque em "fluffy" (whisper ouviu "fluffy" em 2,84 s, "carrot" em 3,20 s); 15,5 s: destaque em "video" (ouvido em 15,39 s) |
| V6 espanhol | 📊 `job_b7e2a49038da` | 13,80 → 10,28 s e 2,72 → 2,19 s, 1,0×; whisper no resultado = a tradução (só "vídeo" com acento e vírgulas diferentes) |
| V6 custo | 📊 | inglês US$ 0,0152 (tradução 0,0016 real × 0,0068 estimado; voz 0,0136, 170 caracteres cobrados = estimativa); espanhol US$ 0,0165 (0,0017 + 0,0148, 185 caracteres). **Total US$ 0,0317** |
| Voz soa natural ao ouvido | não medido | quem testou não ouve áudio; o dono precisa ouvir |
