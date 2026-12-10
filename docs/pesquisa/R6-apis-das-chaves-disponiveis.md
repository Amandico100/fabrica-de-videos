# R6 — APIs das chaves que já temos (Gemini, OpenAI, Anthropic, ElevenLabs) + código aberto de ponta

**Data da pesquisa:** 2026-12-09
**Método:** documentação oficial de cada serviço, lida na web nesta data. Nenhuma chave foi usada e nenhuma chamada autenticada foi feita. Nenhum dado pessoal ou do projeto foi enviado nas buscas.

**Legenda:** 📊 = lido na fonte oficial hoje · 💭 = estimativa ou inferência minha (a conta aparece) · ⚠️ = fontes oficiais se contradizem · "não encontrado na fonte oficial" = procurei e não está lá.

**Aviso de URL:** todo `ai.google.dev/gemini-api/docs/*` agora redireciona (301) para `aistudio.google.com/docs/*`. Para ver os exemplos com `generateContent` (e não com a nova Interactions API) é preciso acrescentar `?generate-content=true` no endereço 📊.

---

## 0. Resumo para quem vai programar amanhã

1. **Imagem com identidade: `gemini-nano-banana-3`.** Aceita até 14 referências (até 4 personagens + 10 objetos), faz 9:16 e custa US$ 0,0504 por imagem 2K (US$ 0,0252 em batch) 📊. **Não é o mesmo modelo que `gemini-3-pro-image`**, que tem outro preço (US$ 0,134 por imagem 1K/2K) e outros limites 📊.
2. **Voz barata e boa em português: `gemini-3.8-flash-tts`.** Custa US$ 9 por 1M de tokens de áudio (25 tokens por segundo), ou seja, **US$ 0,000225 por segundo** até 31/12/2026. **O preço dobra em 01/01/2027** 📊.
3. **Música: `lyria-3.5` a US$ 0,08 por música**, sem parâmetro de duração (a duração vai no texto do pedido) e com marca d'água SynthID 📊.
4. **OpenAI tem prazos curtos:** `gpt-4o-mini-tts` desliga em **06/01/2027**, `gpt-image-2` em 10/02/2027, `gpt-4o-transcribe` em 26/02/2027. Sora e a Videos API já foram desligadas (24/09/2026) 📊. **Não escreva integração nova com `gpt-4o-mini-tts`.**
5. **OpenAI imagem 2.6:** Sunburst e Flare custam o mesmo por token. A edição aceita até 16 imagens. **Não há preço por imagem publicado para 2.5/2.6** (só para `gpt-image-2`) 📊.
6. **Claude:** Opus 5.5 custa US$ 4 / US$ 20 por 1M (entrada/saída), Sonnet 5.5 US$ 2 / 10, Haiku 5.5 US$ 0,10 / 0,50, Fable 5.2 US$ 8 / 40 📊. A nova versão da API (`2026-10-21`) **recusa `temperature`, `top_p` e `top_k` com erro 400** 📊.
7. **ElevenLabs:** a chave restrita pode ter até ~55 permissões. Falta de permissão volta como **401 `missing_permissions`** ou **403 `insufficient_permissions`** ⚠️. O código de erro vem em `detail.code` 📊. TTS na API custa US$ 0,08 por 1.000 caracteres (v4/v3/Multilingual v2) ou US$ 0,04 (Flash/Turbo) 📊.
8. **Vídeo continua dependendo de outro serviço.** Veo foi desligado na Gemini API e Sora na OpenAI 📊. A substituta do Veo indicada pelo Google (`gemini-omni-1.2-flash`) não aparece na listagem da nossa conta.

---

## 1. Gemini — imagem com referências

Fontes: [preços](https://aistudio.google.com/docs/pricing) · [guia de imagem](https://aistudio.google.com/docs/image-generation?generate-content=true) · [modelos](https://aistudio.google.com/docs/models) · [desativações](https://aistudio.google.com/docs/deprecations)

**Chamada** 📊
- `POST https://generativelanguage.googleapis.com/v1beta/models/{modelo}:generateContent`. Os exemplos básicos usam `v1`, mas `v1beta` é obrigatório para `imageConfig.task` (ampliar resolução, camadas SVG), para edição com máscara (`Part.imageMetadata`) e para 8K.
- Cabeçalhos: `x-goog-api-key: $GEMINI_API_KEY` e `Content-Type: application/json`.

```json
{
  "contents": [{"parts": [
    {"text": "Foto vertical: a mulher da imagem 1 vestindo a roupa da imagem 2, no cenário da imagem 3, segurando o objeto da imagem 4. Mantenha rosto e cabelo idênticos."},
    {"inline_data": {"mime_type": "image/png", "data": "<BASE64 pessoa>"}},
    {"inline_data": {"mime_type": "image/png", "data": "<BASE64 roupa>"}},
    {"inline_data": {"mime_type": "image/jpeg", "data": "<BASE64 cenário>"}},
    {"inline_data": {"mime_type": "image/png", "data": "<BASE64 objeto>"}}
  ]}],
  "generationConfig": {
    "responseModalities": ["TEXT", "IMAGE"],
    "imageConfig": {"aspectRatio": "9:16", "imageSize": "2K"},
    "thinkingConfig": {"thinkingLevel": "medium"}
  }
}
```
- Para gerar do zero, mande só a parte `text`.
- `imageSize` aceita `"1K"` (padrão), `"2K"`, `"4K"` e `"8K"` (este só no Nano Banana 3). No 3.1 Flash existe também `"512"`, sem K. Use sempre K maiúsculo 📊.
- O pensamento ("thinking") fica sempre ligado e é cobrado mesmo sem `includeThoughts`. `maxOutputTokens` não é aceito 📊.
- Níveis de `thinkingLevel`: minimal, medium ou high (padrão medium) no Nano Banana 3 e no 2.1; minimal ou high (padrão minimal) no 3.1 Flash e no 3.1 Flash Lite 📊.

**Resposta** 📊
- A imagem vem em `candidates[0].content.parts[].inlineData.data`, em base64. O tipo vem em `inlineData.mimeType`: o padrão é `image/jpeg`, e fundo transparente no Nano Banana 3 sai em `image/png`. Leia o `mimeType` antes de salvar.
- Pode vir texto junto, e nem sempre vem o número de imagens pedido.
- Em 4K/8K com thinking alto a resposta pode levar minutos: use timeout de pelo menos 300 s no httpx.
- Não há campo documentado para escolher o formato de saída: não encontrado na fonte oficial.

**Modelos, limites e preços** 📊 (Standard; nenhum modelo de imagem tem camada gratuita)

| Modelo (nome comercial) | Referências | Proporções (todos fazem 9:16) | Preço por imagem | Batch | Entrada por 1M tokens |
|---|---|---|---|---|---|
| `gemini-nano-banana-3` (Nano Banana 3, dez/2026) | até 14: 10 objetos + 4 personagens | 14 proporções, de 1:8 a 8:1 | 1K US$ 0,0336 · 2K US$ 0,0504 · 4K US$ 0,113 · 8K US$ 0,3402 | metade | US$ 1,50 |
| `gemini-nano-banana-2.1` | 10 objetos + 4 personagens | 14 proporções | 1K US$ 0,0336 · 2K US$ 0,0504 · 4K US$ 0,113 | metade | US$ 1,50 |
| `gemini-3.1-flash-image` (Nano Banana 2) | 10 objetos + 4 personagens; "otimizado para consistência com várias referências" | 14 proporções | 0,5K US$ 0,045 · 1K US$ 0,067 · 2K US$ 0,101 · 4K US$ 0,151 | sem coluna de batch | US$ 0,50 |
| `gemini-3.1-flash-lite-image` (Nano Banana 2 Lite) | "não otimizado para várias referências" | lista não encontrada na fonte oficial | 1K US$ 0,0336 | US$ 0,0168 | US$ 0,25 |
| `gemini-3-pro-image` (Nano Banana Pro, nov/2025) | 6 objetos + 5 personagens + 3 de estilo ("5 com alta fidelidade, até 14 no total") | 10 proporções | 1K/2K US$ 0,134 · 4K US$ 0,24 | sem coluna de batch | US$ 2,00 + US$ 0,0011 por imagem de entrada |
| `gemini-2.5-flash-image` (legado) | "funciona melhor com até 3" | 10 proporções | US$ 0,039 (1024 px) | US$ 0,0195 | US$ 0,30 |

- **Tamanhos em 9:16 (tokens de saída entre colchetes):**
  - Nano Banana 3: 1K = 756×1344 [1.120], 2K = 1530×2720 [1.680], 4K = 3060×5440 [3.780], 8K = 6120×10880 [11.340].
  - Nano Banana 2.1 e 3.1 Flash: 2K = 1536×2752 [1.680].
  - 3 Pro: 2K = 1536×2752 [1.120] 📊.
- **Por que não são o mesmo modelo:** `gemini-nano-banana-3` aceita 131.072 tokens de entrada e 65.536 de saída e foi atualizado em dez/2026. `gemini-3-pro-image` aceita 65.536 / 32.768 e foi atualizado em nov/2025. Os preços também diferem, e nenhuma das duas páginas cita a outra como apelido 📊 ([NB3](https://aistudio.google.com/docs/models/gemini-nano-banana-3), [3 Pro](https://aistudio.google.com/docs/models/gemini-3-pro-image)).
- **O melhor para manter o personagem:** o Google não aponta um vencedor. 💭 Recomendo o **Nano Banana 3**: é o mais novo, aceita 4 personagens + 10 objetos e custa menos da metade do Pro. O Pro só ganha se a cena tiver 5 pessoas. O guia recomenda edição em várias rodadas e reaproveitar imagens já aprovadas como referência 📊.
- **O mais barato:** empate a US$ 0,0336 em 1K entre Nano Banana 3, 2.1 e 3.1 Flash Lite. O Lite é fraco com referências, então o melhor custo-benefício é o **Nano Banana 3 em 1K ou em batch** 💭.
- **Marca d'água:** "All generated images include a SynthID watermark" 📊.
- **Pessoas reais e rostos:** não existe parâmetro `personGeneration` na API Gemini de imagem (não encontrado na fonte oficial). O guia exige ter os direitos sobre as imagens enviadas, e a busca do Google usada como base (grounding) não aceita fotos reais de pessoas tiradas da web 📊. Vale também a [Política de Uso Proibido](https://policies.google.com/terms/generative-ai/use-policy) 📊.
- **Desativação:** `gemini-2.5-flash-image` desliga em 15/03/2027. Os demais não têm data 📊.
- **Custo antes da chamada:**
  - Saída: preço fixo da tabela por imagem e resolução.
  - Entrada: tokens do texto × US$ 1,50/1M, mais as imagens de referência. Quantos tokens cada imagem de entrada conta não está na página de preço (não encontrado na fonte oficial). 💭 Na prática, as referências custam menos de US$ 0,01 por chamada.
  - Thinking: cobrado como saída de texto, US$ 7,50/1M no NB3. Não dá para prever exatamente: guarde o `usageMetadata` de cada resposta.

---

## 2. Gemini — voz (TTS) `gemini-3.8-flash-tts`

Fontes: [guia de fala](https://aistudio.google.com/docs/speech-generation?generate-content=true) · [ficha do modelo](https://aistudio.google.com/docs/models/gemini-3.8-flash-tts) · [preços](https://aistudio.google.com/docs/pricing)

**Chamada** 📊: `POST .../v1beta/models/gemini-3.8-flash-tts:generateContent`, com o mesmo cabeçalho `x-goog-api-key`.
```json
{
  "contents": [{"role": "user", "parts": [
    {"text": "Olha só o que eu descobri hoje <short pause> você não vai acreditar!",
     "speech_metadata": {"style": "animada, ritmo rápido, tom de conversa"}}
  ]}],
  "generationConfig": {
    "responseModalities": ["AUDIO"],
    "speechConfig": {"voiceConfig": {"voice": "Kore"}}
  }
}
```
- **Uma voz:** use `voiceConfig.voice`, e não `prebuiltVoiceConfig.voiceName`.
- **Duas vozes (máximo de 2):** cada fala é uma parte com `speech_metadata: {speaker, style}`. As vozes vão em `speechConfig.multiSpeakerVoiceConfig.speakerVoiceConfigs: [{"speaker":"Ana","voiceConfig":{"prebuiltVoiceConfig":{"voiceName":"Puck"}}}]` 📊.
- **30 vozes prontas:** Zephyr, Puck, Charon, Kore, Fenrir, Leda, Orus, Aoede, Callirrhoe, Autonoe, Enceladus, Iapetus, Umbriel, Algieba, Despina, Erinome, Algenib, Rasalgethi, Laomedeia, Achernar, Alnilam, Schedar, Gacrux, Pulcherrima, Achird, Zubenelgenubi, Vindemiatrix, Sadachbia, Sadaltager, Sulafat. Há uma biblioteca estendida em `GET /v1beta/voices` 📊.
- **Português:** suportado e detectado sozinho, sem campo de idioma. Um código pt-BR específico não foi encontrado na fonte oficial. O Flash fala mais de 130 idiomas e o Lite cerca de 101 📊.
- **Estilo:** texto livre em `speech_metadata.style` em cada fala, mais cerca de 40 marcas no texto (`<short pause>`, `<laugh>`, `<sigh>`), sempre escritas em inglês. Idade e sotaque são definidos pela escolha da voz, não pelo estilo 📊.
- **Saída** 📊:
  - Chamada normal: WAV com cabeçalho RIFF, 24 kHz, mono, PCM de 16 bits.
  - Com streaming: PCM puro (`AUDIO_L16`).
  - Para PCM puro sem streaming: `generationConfig.responseFormat.audio.mimeType: "AUDIO_L16"`, com `sampleRate` opcional de 24000, 16000 ou 8000.
  - O áudio vem em base64 em `candidates[0].content.parts[0].inlineData.data`.
  - SynthID no TTS: não encontrado na fonte oficial.
- **Limites:** 8.192 tokens de entrada e 16.384 de saída. A 25 tokens por segundo, isso dá cerca de 655 s por chamada 💭 (a duração máxima não aparece escrita).

**Preço por 1M tokens** 📊

| Modelo | Texto de entrada | Áudio de saída | 10 s de áudio |
|---|---|---|---|
| `gemini-3.8-flash-tts` | US$ 0,50 → **US$ 1,00 em 2027** | US$ 9,00 → **US$ 18,00 em 2027** | US$ 0,00225 → US$ 0,0045 |
| `gemini-3.8-flash-lite-tts` | US$ 0,50 → US$ 1,00 | US$ 6,00 → US$ 12,00 | US$ 0,0015 → US$ 0,003 |

- O preço novo vale a partir de 01/01/2027. Batch/Flex custa metade.
- A camada Standard aparece como "Free of charge" na coluna gratuita (com os limites de uso dessa camada).
- **Custo antes da chamada** 💭: segundos esperados × 25 × preço de saída + tokens do texto × preço de entrada. Em 2026, o Flash custa US$ 0,000225 por segundo.
- **Desativação:** as versões preview antigas de TTS (2.5 e 3.1) desligam em 18/12/2026 📊.

---

## 3. Gemini — música (Lyria)

Fontes: [guia de música](https://aistudio.google.com/docs/music-generation?generate-content=true) · [ficha lyria-3.5](https://aistudio.google.com/docs/models/lyria-3.5) · [termos](https://aistudio.google.com/docs/terms)

- **Chamada** 📊: `POST .../v1beta/models/lyria-3.5:generateContent`. É o `generateContent` comum, e não a Live API: a Live Music API e o `lyria-realtime-exp` desligam em 15/12/2026.
```json
{
  "contents": [{"parts": [{"text": "Trilha instrumental de 30 segundos, lo-fi animado para vídeo curto, 100 BPM, sem vocais. [0:00 - 0:05] intro suave [0:05 - 0:30] batida completa"}]}],
  "generationConfig": {
    "responseModalities": ["AUDIO", "TEXT"],
    "responseFormat": {"audio": {"mimeType": "AUDIO_WAV"}}
  }
}
```
- **Duração:** não existe parâmetro. Ela é pedida no texto ("crie uma música de 2 minutos") ou com marcas de tempo (`[0:00 - 0:10] Intro`) 📊.
  - `lyria-3-clip-preview`: sempre 30 s, em MP3.
  - `lyria-3.5`: "alguns minutos", sem máximo declarado.
  - `lyria-3-pro-preview`: 184 s segundo o Google Cloud e "cerca de 3 min" segundo o blog do Google (os dois lidos só em resumo de busca).
- **Instrumental:** também não há parâmetro. Escreva "Instrumental only, no vocals" no pedido 📊. 💭 Como a duração não é garantida, corte e faça o fade no ffmpeg.
- **Saída** 📊: a resposta traz várias partes, com o áudio em base64 em `inlineData.data` e partes de texto (letra ou estrutura em JSON). Percorra todas as partes, sem contar com a ordem.
  - Formato: `lyria-3.5` dá 44,1 kHz estéreo, em MP3 ou WAV (o WAV só via REST). `lyria-3-pro-preview` dá 48 kHz, em MP3.
  - O `mimeType` exato que volta não foi encontrado na fonte oficial.
- **Outros recursos:** até 10 imagens de inspiração como `inline_data`. Aceita vocais e letra própria com `[Verse]`/`[Chorus]`. Pedidos com voz de artista ou letra protegida são bloqueados 📊.
- **SynthID:** "All generated audio includes a SynthID audio watermark" 📊.
- **Licença:** não há cláusula específica para música (não encontrado na fonte oficial). Os termos gerais dizem que o Google "won't claim ownership" do conteúdo, mas pode gerar algo parecido para outros, e a responsabilidade pelo uso é do cliente. O serviço é para uso profissional. No uso pago o Google não usa os dados para treinar; no gratuito pode usar 📊.
- **Preço** 📊 (sem camada gratuita):

| Modelo | Preço |
|---|---|
| `lyria-3.5` | US$ 0,08 por música |
| `lyria-3-pro-preview` | US$ 0,08 por música |
| `lyria-3-clip-preview` | US$ 0,04 por música |

  O custo antes da chamada é fixo por pedido.

---

## 4. OpenAI — imagem e voz

Fontes: [preços](https://developers.openai.com/api/docs/pricing) · [guia de imagem](https://developers.openai.com/api/docs/guides/image-generation) · [referência de edição](https://developers.openai.com/api/reference/resources/images/methods/edit) · [desativações](https://developers.openai.com/api/docs/deprecations)

### 4.1 Imagem (`gpt-image-2.6-sunburst` / `-flare`)

- **Sunburst ou Flare** 📊: Sunburst é "for detailed visual work" e é o indicado quando a precisão da edição pesa mais. Flare é "for fast iteration". Os dois têm os mesmos recursos (`complexity`, edição guiada por marcação, saída SVG e GIF), os mesmos endpoints (só generations e edits; **sem Batch e sem Responses**) e **o mesmo preço**. Nenhuma diferença técnica além dessa foi encontrada na fonte oficial.
- **Gerar:** `POST https://api.openai.com/v1/images/generations`, com `Authorization: Bearer $OPENAI_API_KEY` e corpo JSON.
```json
{"model": "gpt-image-2.6-sunburst", "prompt": "...", "size": "1152x2048", "quality": "high", "output_format": "png", "n": 1}
```
- **Editar com várias imagens:** `POST /v1/images/edits` 📊.
  - Pela referência: corpo JSON com `images: [{"image_url": "data:image/png;base64,..."} | {"file_id": "..."}]`, de 1 a 16 itens. Os exemplos oficiais usam multipart com o campo `image[]` repetido.
  - `mask` precisa de canal alfa e vale só para a primeira imagem; menos de 50 MB.
  - `markup`: PNG transparente sobre a primeira imagem, até 16,7 MP; não combina com `mask`.
  - `input_fidelity` vale só para o `gpt-image-1.5`. No `gpt-image-2`, omita (já é alta fidelidade). Para 2.5/2.6: não encontrado na fonte oficial.
- **Tamanhos** 📊:
  - Recomendados: `1024x1024`, `1536x1024` e `1024x1536` (vertical).
  - Também aceita tamanho livre: lados múltiplos de 16, proporção entre 1:3 e 3:1, lado máximo de 3840 px, total entre 655.360 e 8.294.400 pixels.
  - 9:16 é possível, por exemplo `1152x2048` ou `2160x3840` (exemplos calculados por mim 💭).
- **Qualidade** (2.5/2.6) 📊: `low`, `medium`, `high`, `xhigh`, `max`, `auto`. O `gpt-image-2` só vai até `high`.
- **Outros parâmetros** 📊:
  - `output_format`: png, webp, jpeg, gif ou svg.
  - `background`: transparent, opaque ou auto.
  - `moderation`: auto ou low.
  - `n`: de 1 a 10.
  - `prompt`: até 32.000 caracteres.
- **Resposta:** `data[].b64_json`, sempre em base64 (URL não é suportada para os modelos GPT Image), mais `usage` com tokens de entrada (texto e imagem) e de saída 📊. Pedido bloqueado volta com `error.code = "moderation_blocked"`.
- **Preço por 1M tokens** (2.6, 2.5 e `gpt-image-2` iguais) 📊:
  - Texto de entrada: US$ 5.
  - Imagem de entrada: US$ 8.
  - Imagem de saída: US$ 30.
  - Batch pela metade, mas só no `gpt-image-2`.
- **Preço por imagem, só do `gpt-image-2`** 📊:

| Qualidade | 1024×1024 | 1024×1536 |
|---|---|---|
| low | US$ 0,006 | US$ 0,005 |
| medium | US$ 0,053 | US$ 0,041 |
| high | US$ 0,211 | US$ 0,165 |

  **Para 2.5/2.6 não há tabela por imagem** (não encontrado na fonte oficial). O guia remete a uma calculadora interativa cujos números não aparecem no texto da página.
- **Custo antes da chamada** 💭: faça uma imagem de teste por combinação de qualidade e tamanho, registre `usage.output_tokens` e multiplique por US$ 30/1M. Depois disso o custo fica previsível. Sem esse teste, a única base oficial é a tabela do `gpt-image-2`.
- **Pessoas reais:** é proibido usar a imagem ou a voz de alguém sem consentimento ([política](https://openai.com/policies/usage-policies/)) 📊. As imagens levam C2PA e SynthID; o C2PA some se a imagem for editada ou convertida (lido em resumo de busca da central de ajuda) 💭.
- **Verificação:** a organização pode precisar passar pela Organization Verification antes de usar os modelos GPT Image 📊.

### 4.2 Voz (`gpt-4o-mini-tts`) — **desliga em 06/01/2027** 📊

- `POST /v1/audio/speech`, corpo JSON, resposta em binário.
```json
{"model": "gpt-4o-mini-tts", "input": "Texto até 4096 caracteres", "voice": "marin", "instructions": "fale como locutora brasileira animada", "response_format": "wav"}
```
- **Vozes:** alloy, ash, ballad, coral, echo, fable, nova, onyx, sage, shimmer, verse, marin, cedar. O guia recomenda marin e cedar.
- **Idiomas:** português está na lista de idiomas, mas as vozes são "otimizadas para inglês".
- **Formatos:** mp3, opus, aac, flac, wav e pcm (24 kHz, 16 bits, sem cabeçalho). `speed` vai de 0,25 a 4.
- **Preço:** US$ 0,60 por 1M de tokens de texto e US$ 12 por 1M de tokens de áudio. O "custo por minuto" estimado não foi encontrado na fonte oficial 📊.
- **Aviso obrigatório:** é preciso dizer ao usuário que a voz é gerada por IA 📊.
- **Substituto:** `gpt-realtime-2.1-mini`, só pela Realtime API (US$ 20 por 1M de áudio de saída) 📊. 💭 **Conclusão: para voz, use Gemini TTS ou ElevenLabs. Não vale integrar esse modelo da OpenAI.**

### 4.3 Outros da mesma conta (uma linha cada) 📊

| Modelo | Preço | Observação |
|---|---|---|
| `gpt-4o-transcribe` | US$ 0,006/min | arquivo até 25 MB; desliga em 26/02/2027 |
| `gpt-4o-transcribe-diarize` | US$ 0,006/min | `response_format=diarized_json`; desliga em 26/02/2027 |
| `gpt-transcribe` (substituto) | US$ 0,0045/min | — |
| `gpt-5.5` | US$ 5 / US$ 30 por 1M (entrada/saída) | — |
| `gpt-5.6-terra` | US$ 2 / US$ 12 | — |
| `gpt-5.6-luna` | US$ 0,20 / US$ 1,20 | — |

---

## 5. Anthropic (Claude)

Fontes: [preços](https://platform.claude.com/docs/en/about-claude/pricing) · [modelos](https://platform.claude.com/docs/en/about-claude/models/overview) · [visão](https://platform.claude.com/docs/en/build-with-claude/vision) · [saída estruturada](https://platform.claude.com/docs/en/build-with-claude/structured-outputs) · [cache](https://platform.claude.com/docs/en/build-with-claude/prompt-caching) · [versões](https://platform.claude.com/docs/en/api/versioning)

- **Chamada** 📊: `POST https://api.anthropic.com/v1/messages`, com os cabeçalhos `x-api-key`, `anthropic-version: 2026-10-21` (a versão recomendada hoje) e `content-type: application/json`. **Nessa versão, `temperature`, `top_p` e `top_k` dão erro 400**: não envie.
- **Preço por 1M de tokens** 📊 (contexto de 1M e saída de até 128K nos quatro modelos):

| Modelo | Entrada | Saída | Leitura de cache | Gravação de cache (5 min) | Batch (entrada/saída) |
|---|---|---|---|---|---|
| `claude-fable-5-2` | US$ 8 | US$ 40 | US$ 0,20 | US$ 10 | US$ 4 / 20 |
| `claude-opus-5-5` | US$ 4 | US$ 20 | US$ 0,20 | US$ 5 | US$ 2 / 10 |
| `claude-sonnet-5-5` | US$ 2 | US$ 10 | US$ 0,10 | US$ 2,50 | US$ 1 / 5 |
| `claude-haiku-5-5` (pedido até 100 mil tokens) | US$ 0,10 | US$ 0,50 | US$ 0,01 | US$ 0,125 | US$ 0,05 / 0,25 |
| `claude-haiku-5-5` (pedido acima de 100 mil tokens) | US$ 0,50 | US$ 2,50 | US$ 0,05 | US$ 0,625 | US$ 0,25 / 1,25 |

- **Visão** 📊:
  - Bloco de imagem: `{"type":"image","source":{"type":"base64","media_type":"image/jpeg","data":"..."}}`. Também aceita `"source":{"type":"url","url":"..."}` ou `file_id` (Files API).
  - Formatos: JPEG, PNG, GIF (só o primeiro quadro) e WebP.
  - Até **600 imagens por pedido**, cada uma com até **10 MB** em base64 e até 8000×8000 px. O pedido inteiro tem limite de 128 MB.
  - **Acima de 20 imagens num pedido**, vale um limite menor por imagem: mantenha cada lado em até 3.000 px.
  - **Custo de cada imagem:** `⌈largura/28⌉ × ⌈altura/28⌉` tokens. Nos modelos 4.7 em diante, a imagem é reduzida até caber em 2.576 px no lado maior e 4.784 tokens. 💭 Uma imagem 9:16 grande custa no máximo cerca de 4.784 tokens, ou seja, US$ 0,0096 no Sonnet 5.5.
- **Saída estruturada (jeito oficial atual, estável e sem cabeçalho beta)** 📊: `"output_config": {"format": {"type": "json_schema", "schema": {...}}}`. O JSON volta no bloco de texto.
  - Regras do esquema: `additionalProperties: false`; nada de `oneOf` (use `anyOf`), `not` ou esquema recursivo.
  - `minItems` só aceita 0 ou 1.
  - Mudar o esquema invalida o cache.
- **Cache em uma linha** 📊: ponha `"cache_control": {"type": "ephemeral"}` no nível de cima do corpo (ou `"ttl": "1h"`, que custa 2× na gravação). O mínimo é 512 tokens nesses quatro modelos. Confira `cache_read_input_tokens` no `usage`.
- **Custo antes da chamada** 📊: `POST /v1/messages/count_tokens` conta os tokens de entrada no modelo exato (a página de preços recomenda). Os modelos novos geram cerca de 30% mais tokens que os antigos para o mesmo texto.

---

## 6. ElevenLabs

Fontes: [autenticação](https://elevenlabs.io/docs/api-reference/authentication) · [permissões (criação de chave)](https://elevenlabs.io/docs/api-reference/service-accounts/api-keys/create) · [erros](https://elevenlabs.io/docs/eleven-api/resources/errors) · [modelos](https://elevenlabs.io/docs/overview/models) · [planos](https://elevenlabs.io/pricing) · [preço da API](https://elevenlabs.io/pricing/api)

**Cabeçalho:** `xi-api-key: $ELEVENLABS_API_KEY`. Uma chave pode ser limitada por permissão, por cota mensal de caracteres (`character_limit`) e por lista de IPs. IP bloqueado recebe 403 📊.

**Permissões existentes** (grafia exata) 📊:
- Fala: `text_to_speech, speech_to_speech, speech_to_text, forced_alignment`.
- Áudio: `sound_generation, audio_isolation, music_generation, dubbing_read, dubbing_write`.
- Vozes: `voices_read, voices_write, voice_generation, create_instant_voice_clone, create_professional_voice_clone, add_voice_from_voice_library, voice_collections_read, voice_collections_write`.
- Leitura geral: `models_read, user_read, speech_history_read`.
- Marca d'água: `watermark, synthid_detector`.
- `image_video_generation`.
- Outras de gestão: `user_write, projects_*, workspace_*, convai_*, webhooks_write, audit_log_read`, …
- `all`.

**Qual permissão cada endpoint exige:** a documentação **não traz uma tabela** (não encontrado na fonte oficial). Os únicos vínculos escritos 📊:
- Design de voz (`/v1/text-to-voice/*`) exige `voice_generation`.
- Usar as próprias vozes "normalmente exige" Voices (read) + Text to Speech.
- Dublagem com `disable_voice_cloning` exige `add_voice_from_voice_library`.
- 💭 Pelos nomes, o resto é óbvio: `/v1/sound-generation` usa `sound_generation`, `/v1/music` usa `music_generation`, e assim por diante.

**Como descobrir as permissões da chave sem `user_read`** 📊 + 💭:
- **Formato dos erros:** sempre `{"detail": {"type", "code", "message", "request_id", "param"}}`. Leia `detail.code`; o campo `status` é legado.
  - Falta de permissão: a página de erros lista **403 `insufficient_permissions`**, mas o changelog de 17/11/2026 diz que os endpoints de design de voz devolvem **401 `missing_permissions`** ⚠️. Trate os dois como "sem permissão".
  - Outros códigos: 403 `feature_not_available` (o plano não tem o recurso), 402 `insufficient_credits`, 401 `invalid_api_key`.
- **Sondagem segura** 💭, sem gastar crédito:
  1. `GET /v1/models` e `GET /v2/voices?page_size=1`.
  2. Em cada endpoint pago, um corpo **propositalmente inválido** (texto vazio, sem arquivo). Se voltar 422, a permissão provavelmente existe. Se voltar 401/403 com o código de permissão, ela falta.
  3. Ressalva: a documentação não diz se a validação roda antes da checagem de permissão. Registre `detail.code` e `detail.message` de cada resposta.

### 6.1 Endpoints

**Texto-para-fala** 📊
- Endpoints: `POST /v1/text-to-speech/{voice_id}` (devolve áudio binário), `/stream` e `/with-timestamps` (devolve JSON).
- Corpo: `{"text":"...","model_id":"eleven_v4","voice_settings":{"stability":0.5,"similarity_boost":0.75},"language_code":"pt"}`. O `language_code` não é aceito no multilingual_v2.
- `output_format` vai na query. O padrão é `mp3_44100_128`. Outras opções: `mp3_22050_32` … `mp3_44100_192`, `pcm_8000` … `pcm_48000`, `wav_*`, `opus_48000_*`, `ulaw_8000`.
  - MP3 a 192 kbps exige Creator ou acima.
  - PCM/WAV a 44,1 kHz exige Pro ou acima.
- **Timestamps por caractere:** `{audio_base64, alignment:{characters[], character_start_times_seconds[], character_end_times_seconds[]}, normalized_alignment:{...}}`. Os dois objetos de alinhamento podem vir nulos.

**Modelos de TTS** 📊

| Modelo | Caracteres por pedido | Idiomas | Créditos por caractere (API) | US$ por 1.000 caracteres (API) |
|---|---|---|---|---|
| `eleven_v4` (melhor qualidade, narração) | 100.000 | 90+ | 1 | 0,08 |
| `eleven_v4_turbo` | não informado | — | 0,5 | 0,04 |
| `eleven_v3` | 5.000 | 70+ | 1 | 0,08 |
| `eleven_multilingual_v2` | 10.000 | 29, cita **"Portuguese (Brazil, Portugal)"** | 1 | 0,08 |
| `eleven_flash_v2_5` | 40.000 | 32 (inclui português) | 0,5 | 0,04 |

- 💭 Recomendação: `eleven_v4` como principal. `eleven_multilingual_v2` como alternativa, por ser o único que declara pt-BR por escrito e por ler números melhor que o Flash.

**Os demais serviços** 📊

| Serviço | Endpoint e corpo | Limites | Custo |
|---|---|---|---|
| Clone de voz instantâneo | `POST /v1/voices/add` (multipart: `name`, `files[]`, `remove_background_noise`) → devolve `voice_id`, `requires_verification` | mínimo de 5 s por arquivo e 10 s no total; recomendado 1–2 min; evitar mais de 3 min; MP3 de 128 kbps ou mais; máximo de arquivos não encontrado na fonte oficial | a partir do plano **Starter** (o Free não tem) |
| Efeitos sonoros | `POST /v1/sound-generation` `{"text","duration_seconds":0.5–30,"prompt_influence":0.3,"loop":false,"model_id":"eleven_text_to_sound_v3"}` | até **30 s**; o v2 sai em 01/03/2027 (use v3 explícito) | 200 créditos por geração, ou 40 créditos/s com duração fixa; **US$ 0,12/min** na API |
| Música | `POST /v1/music` `{"prompt" ou "composition_plan","music_length_ms":3000–600000,"model_id":"music_v2_5","force_instrumental":true}` | ⚠️ 5 min na página do recurso, 10 min na referência; só para assinantes pagos; `music_v1` sai em 31/01/2027 | ~900 créditos/min; **US$ 0,15/min**; "liberada para quase todos os usos comerciais"; uso comercial a partir do Starter |
| Dublagem | novo: `POST /v1/dubbing/project` (multipart, `file` até 3 GiB ou `source_url`, `source_language`, `target_language`, `model_id: dubbing_v2`). O `POST /v1/dubbing` está **obsoleto** | 90+ idiomas (v2 tem `pt-BR`); até 180 min; estados queued → preparing → ready; baixa por URL assinada que vale ~1 h; **sincronia labial não encontrada na fonte oficial** | v2: 13.500 créditos/min = **US$ 2,20/min**; v1: US$ 0,33/min (com marca) ou US$ 0,50/min; cada idioma extra é cobrado à parte |
| Troca de voz (fala-para-fala) | `POST /v1/voice-changer/{voice_id}` (o caminho antigo `/v1/speech-to-speech/` não foi confirmado); multipart `audio`, `model_id: eleven_multilingual_sts_v2` | até 5 min por trecho | 1.000 créditos/min; **US$ 0,12/min** |
| Isolamento de voz | `POST /v1/audio-isolation` (multipart `audio`) | até 500 MB e 1 h; aceita áudio e vídeo | 1.000 créditos/min; **US$ 0,12/min** |

**Planos** 📊 (licença comercial a partir do Starter):

| Plano | US$/mês | Créditos/mês | 💭 US$ por 1.000 créditos |
|---|---|---|---|
| Free | 0 | 10 mil | — |
| Starter | 6 | 30 mil | 0,20 |
| Creator | 22 | 121 mil | 0,18 |
| Pro | 99 | 600 mil | 0,165 |
| Scale | 299 | 1,8 milhão | 0,166 |
| Business | 990 | 6 milhões | 0,165 |

- ⚠️ A [página de preço da API](https://elevenlabs.io/pricing/api) mostra outra franquia, em "caracteres TTS v4": Starter 75 mil, Creator 275 mil, Pro 1,238 milhão. Isso bate com US$ 0,08 por 1.000 caracteres e indica que o uso via API é cobrado mais barato que o crédito do app.
- O preço do crédito avulso não foi encontrado na fonte oficial.
- **Custo antes da chamada** 💭: `len(texto) × tarifa do modelo`. `GET /v1/models` devolve `model_rates.character_cost_multiplier`. Para áudio e vídeo, cobre por minuto.

---

## 7. Código aberto de ponta (dezembro de 2026), em GPU alugada ou CPU

Só entrou o que foi confirmado em repositório, model card ou artigo. **NC = NÃO COMERCIAL.** As vantagens listadas são o que os próprios autores dizem.

**(a) Troca de personagem / transferência de movimento**

| Nome | Fonte | Licença | VRAM | Ponto forte | Última versão |
|---|---|---|---|---|---|
| Wan2.2-Animate-2-14B | [HF](https://huggingface.co/Wan-AI/Wan2.2-Animate-2-14B) | Apache 2.0 (comercial) | não informada (padrão 8×A800; 480p em 2×A800) | dispensa extrator de pose; versão destilada com 10 passos | 07/08/2026 |
| SCAIL-2 (14B) | [GitHub](https://github.com/zai-org/SCAIL-2) | Apache 2.0 / MIT (comercial) | não informada | dispensa esqueleto e máscara; várias pessoas; LoRA de reiluminação | 09/06/2026 |
| Wan2.2-Animate-14B | [HF](https://huggingface.co/Wan-AI/Wan2.2-Animate-14B) | Apache 2.0 | não informada (1 GPU com descarregamento) | modos Move e Mix | 19/09/2025 |

VACE: não encontrei uma versão Wan2.2 oficial.

**(b) Sincronia labial / cabeça falante**

| Nome | Fonte | Licença | VRAM | Ponto forte | Última versão |
|---|---|---|---|---|---|
| X-Dub | [GitHub](https://github.com/KlingAIResearch/X-Dub) | Apache 2.0 | ~21 GB | dublagem sem máscara sobre vídeo existente | 19/03/2026 |
| LongCat-Video-Avatar 1.5 | [GitHub](https://github.com/MeiGen-AI/LongCat-Video-Avatar) | MIT (confirmado só na 1.0) | não informada | gera avatar falante a partir de áudio, com uma ou várias pessoas | 21/05/2026 |
| InfiniteTalk | [GitHub](https://github.com/MeiGen-AI/InfiniteTalk) | Apache 2.0 | não informada (tem modo fp8 e modo de pouca memória) | dublagem de vídeos longos | 19/08/2025 |
| LatentSync 1.6 | [GitHub](https://github.com/bytedance/LatentSync) | Apache 2.0 | 18 GB | lip-sync 512 px, mais nítido | 11/06/2025 |
| MuseTalk 1.5 | [GitHub](https://github.com/TMElyralab/MuseTalk) | MIT (consultar a licença do dataset HDTF) | 4 GB | tempo real (30 fps em V100) | 28/03/2025 |

**(c) Clone de voz / TTS com português**

| Nome | Fonte | Licença | VRAM | Ponto forte | Última versão |
|---|---|---|---|---|---|
| Qwen3-TTS 0,6B/1,7B | [GitHub](https://github.com/QwenLM/Qwen3-TTS) | Apache 2.0 | não informada | clona com 3 s de áudio; português entre os 10 idiomas | 22/01/2026 |
| OmniVoice + ajuste pt-BR (comunidade) | [GitHub](https://github.com/k2-fsa/OmniVoice) · [pt-BR](https://huggingface.co/edwixx/omnivoice-brpt-v15) | Apache 2.0 | roda em 4 GB | 600+ idiomas; o ajuste baixa o erro de palavras (WER) de 4,6% para 4,0% | 2026 |
| Chatterbox Multilingual V3 | [GitHub](https://github.com/resemble-ai/chatterbox) | MIT | não informada | ajuste dedicado a pt-BR, **mas o projeto foi aposentado em ago/2026** | ago/2026 |
| XTTS-v2 | — | CPML, **NC** (não reconferido hoje) | — | — | — |

**(d) Efeitos sonoros / foley a partir do vídeo**

| Nome | Fonte | Licença | VRAM | Ponto forte | Última versão |
|---|---|---|---|---|---|
| HunyuanVideo-Foley | [GitHub](https://github.com/Tencent-Hunyuan/HunyuanVideo-Foley) | Tencent Community (comercial com condições; território **não verificado**) | 20 GB (12 GB com descarregamento) | 48 kHz, sincronia quadro a quadro | 29/09/2025 |
| MMAudio | [GitHub](https://github.com/hkchengrex/MMAudio) | pesos CC-BY-NC, **NC** | ~6 GB | leve | mar/2025 |
| PrismAudio (sucessor do ThinkSound) | [GitHub](https://github.com/FunAudioLLM/ThinkSound) | **NC** (o texto proíbe uso comercial) | não informada | autores dizem ser o melhor em vídeo-para-áudio | 24/03/2026 |

**(e) Aumento de resolução / restauração de vídeo**

| Nome | Fonte | Licença | VRAM | Ponto forte | Última versão |
|---|---|---|---|---|---|
| FlashVSR+ | [GitHub](https://github.com/OpenImagingLab/FlashVSR) | Apache 2.0 (licença dos pesos não informada) | não informada | um passo, ~17 fps em 768×1408 numa A100, 4× | out/2026 |
| SeedVR2 3B/7B | [GitHub](https://github.com/ByteDance-Seed/SeedVR) | Apache 2.0 | 1×H100 para 720p e 100 quadros | restauração geral em um passo (pode deixar nítido demais) | jun/2025 |
| Real-ESRGAN | [GitHub](https://github.com/xinntao/Real-ESRGAN) | BSD-3 | baixa, divide em blocos (até em CPU) | clássico leve | 2022 |

**(f) Edição de imagem por referência**

| Nome | Fonte | Licença | VRAM | Ponto forte | Última versão |
|---|---|---|---|---|---|
| FireRed-Image-Edit-1.0 (20B) | [HF](https://huggingface.co/FireRedTeam/FireRed-Image-Edit-1.0) | Apache 2.0 | ~40 GB só de pesos BF16 | nos testes dos autores, levemente acima do Qwen-Edit-2511 | 14/02/2026 |
| Qwen-Image-Edit-2511 (20B) | [HF](https://huggingface.co/Qwen/Qwen-Image-Edit-2511) | Apache 2.0 | não informada | várias referências; mantém personagem e grupo | 23/12/2025 |
| FLUX.2 klein 4B | [HF](https://huggingface.co/black-forest-labs/FLUX.2-klein-4B) | Apache 2.0 | ~13 GB | pequeno e aceita várias referências | não informada |
| FLUX.2 dev / klein 9B | [HF](https://huggingface.co/black-forest-labs/FLUX.2-dev) | **NC** (pesos) | 4 bits em RTX 4090 | — | — |

**(g) Tradução de fala preservando a voz**

| Nome | Fonte | Licença | Observação |
|---|---|---|---|
| Hibiki-Zero 3B | [HF](https://huggingface.co/kyutai/hibiki-zero-3b-pytorch-bf16) | CC BY-NC-SA, **NC** | traduz pt→en mantendo a voz, mas **só para inglês** (fev/2026) |
| SeamlessExpressive | [HF](https://huggingface.co/facebook/seamless-expressive) | licença própria, restrita | **sem português** (dez/2023) |
| 💭 Caminho prático | Whisper large-v3-turbo (MIT) → tradução do texto com Claude → clone de voz com Qwen3-TTS ou ElevenLabs | comercial | não existe hoje um modelo aberto, comercial e com pt-BR que faça tudo de uma vez |

---

## 8. O que isso muda no plano

1. **Já dá para fazer em qualidade máxima, só com as 4 chaves:**
   - personagem e cenas: Nano Banana 3;
   - narração: ElevenLabs v4, com Gemini TTS como opção barata;
   - trilha: Lyria 3.5;
   - efeitos: ElevenLabs SFX v3;
   - roteiro: Claude Opus 5.5;
   - juiz de qualidade: Claude Sonnet 5.5 com visão e JSON estruturado;
   - legendas: timestamps do ElevenLabs.
2. **Continua dependendo de outro serviço:** gerar ou transformar o **vídeo** em si (Veo e Sora saíram das APIs), sincronia labial e troca de personagem. Esses ficam no código aberto em GPU alugada (seção 7a/7b) ou num serviço de vídeo à parte.
3. **Não integrar:** `gpt-4o-mini-tts` e `gpt-image-2`, que desligam em semanas.

**Quanto custa 1 vídeo de 30 s (sem a parte de vídeo)** 💭

| Parte | Conta | US$ |
|---|---|---|
| 6 imagens-chave 9:16 2K (Nano Banana 3) + entrada de referências | 6 × 0,0504 + ~0,01 | 0,31 |
| Narração 30 s (ElevenLabs v4), ~15 caracteres/s 💭 | 450 × 0,08 / 1000 | 0,036 |
| (alternativa: Gemini 3.8 Flash TTS) | 30 × 25 × 9 / 1e6 | 0,007 |
| Trilha (Lyria 3.5) | 1 música | 0,08 |
| 3 efeitos de 3 s (ElevenLabs) | 9 s × 0,12 / 60 | 0,018 |
| Roteiro (Opus 5.5): 5 mil tokens de entrada, 2 mil de saída | 5k × 4/1e6 + 2k × 20/1e6 | 0,06 |
| Juiz (Sonnet 5.5): 6 imagens × 4.784 tokens + 2 mil de texto, 1 mil de saída | 30,7k × 2/1e6 + 1k × 10/1e6 | 0,07 |
| **Total por tentativa** | | **≈ US$ 0,57** |
| **Com 1 refação de tudo (× 2)** | | **≈ US$ 1,15** |

O vídeo em si fica fora da conta, porque depende do serviço escolhido (ver R3).

---

## 9. Não confirmado na fonte oficial (lista para não inventar)

- **Gemini:**
  - quantos tokens conta cada imagem de entrada;
  - campo para escolher o formato da imagem de saída;
  - código pt-BR no TTS e SynthID no TTS;
  - duração máxima do `lyria-3.5`;
  - `mimeType` do áudio do Lyria;
  - cláusula de licença específica para música.
- **OpenAI:**
  - preço por imagem e tokens por imagem do 2.5/2.6;
  - `input_fidelity` no 2.5/2.6;
  - diferença técnica entre Sunburst e Flare além de "detalhe × rapidez".
- **ElevenLabs:**
  - tabela de permissão por endpoint;
  - corpo exato do erro de permissão (401 ou 403 ⚠️);
  - se a validação 422 roda antes da checagem de permissão;
  - sincronia labial na dublagem;
  - número máximo de arquivos no clone de voz;
  - preço do crédito avulso;
  - formato dos pedaços do stream com timestamps.
- **Código aberto:** VRAM mínima da maioria dos modelos de 14B; licença do LongCat 1.5 e do OSDEnhancer; termos territoriais do HunyuanVideo-Foley.
