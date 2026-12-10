# R12 — Endpoints públicos do RunPod: modelos de ponta pagos com o saldo que já existe (2026-12-10)

**Marcas:** 📊 conferido na documentação oficial ou medido numa chamada · 🧮 calculado · 💭 opinião.

**Fonte:** `https://docs.runpod.io/public-endpoints/reference.md` e as páginas `https://docs.runpod.io/public-endpoints/models/<modelo>.md`, lidas em 2026-12-10 📊. O índice completo está em `https://docs.runpod.io/llms.txt`.

## 1. O achado

O RunPod não é só placa alugada. Ele tem **"endpoints públicos"**: modelos prontos, cobrados **por chamada**, descontados do **mesmo saldo** da conta (a mesma `RUNPOD_API_KEY`). Não precisa ligar máquina, não tem tempo fixo de 40 minutos, não fica nada ligado depois.

Isso muda a conta do projeto: o saldo de US$ 13,35 que estava reservado para "placa" dá acesso direto a modelos de ponta que as pesquisas R7 e R10 só tinham achado no WaveSpeed e no fal (onde não temos saldo).

## 2. O que serve para nós (preços 📊 da documentação)

| Para quê | Modelo (endpoint) | Entrada | Preço | 5 s custa 🧮 |
|---|---|---|---|---|
| Vídeo de ponta com referências | **Seedance 2.5** (`tdq07exynr7zux`, página `seedance-2-5-t2v`) | texto + `reference_images` + `reference_videos` + `reference_audio`; 4 a 30 s; até 4K; som nativo | US$ 0,18/s (480p) · 0,36/s (720p) · 0,90/s (1080p) | 0,90 · 1,80 · 4,50 |
| Vídeo de ponta a partir de um quadro | Seedance 2.5 I2V (`seedance-2-5-i2v`) | imagem inicial (+ final opcional) + texto | igual | igual |
| Editar um vídeo existente por instrução | **Pruna Video Edit** (`p-video-edit`) | vídeo de até 15 s + texto + até 4 imagens; mantém o áudio | US$ 0,045/s (normal) · 0,025/s (rascunho) | 0,225 |
| Personagem da imagem repete o movimento do vídeo | **Kling v2.6 Motion Control** (`kling-v2-6-std-motion-control`) | imagem + vídeo + texto; pode manter o som original | US$ 0,21 (1–3 s) · 0,42 (4–6 s) · 0,63 (7–9 s) | 0,42 |
| Vídeo com várias referências | Kling Video O1 R2V | imagens de personagem, objeto, cena | US$ 0,112/s | 0,56 |
| Avatar falando a partir de imagem + áudio | InfiniteTalk (`infinitetalk`) | imagem + áudio + texto | US$ 0,25 (480p) · 0,50 (720p) por vídeo | — |
| Imagem com identidade (até 14 referências) | **Nano Banana Pro Edit** (`nano-banana-pro-edit`) | texto + até 14 imagens; 1K a 4K | US$ 0,14 (1K/2K) · 0,24 (4K) | — |
| Imagem com identidade, mais barata | Nano Banana 2 Edit (`google-nano-banana-2-edit`) | texto + até 14 imagens (recomendado 1 a 3) | US$ 0,0875 (1K) · 0,13 (2K) | — |
| Imagem barata para o dia a dia | Qwen Image Edit 2511 · Seedream 4.0 Edit · P-Image Edit | texto + imagens | US$ 0,02 · 0,027 · 0,01 | — |
| Outros vídeos (geram do zero) | Veo 3.1 Fast I2V (0,10–0,15/s) · Sora 2 I2V (0,10/s) · Wan 2.6 I2V (0,10/s em 720p) · Vidu Q3 (0,15/s) · Pruna Video (0,02/s em 720p) | imagem ou texto | — | — |
| Voz | Chatterbox Turbo (clona voz) | texto | US$ 0,001/s | — |

**Não tem lá** 📊: Wan 2.2 Animate, Wan 3.0 edição, Kling V4.0 edição, HappyWan, Openjutsu, sincronia labial sobre vídeo existente (só o InfiniteTalk de imagem + áudio).

## 3. Como chamar 📊

- Criar: `POST https://api.runpod.ai/v2/<endpoint>/run` com `{"input": {...}}` e cabeçalho `Authorization: Bearer <RUNPOD_API_KEY>`. Devolve um `id`.
- Consultar: `GET https://api.runpod.ai/v2/<endpoint>/status/<id>` até `COMPLETED` ou `FAILED`.
- Resposta: `output.result` (endereço do arquivo, **vale 7 dias**: baixar na hora) e `output.cost` (**o custo cobrado, em dólar**: é esse número que se registra).
- Arquivos de entrada vão por endereço (URL). A bancada usa o envio gratuito do WaveSpeed (`/media/uploads`, guardado 7 dias), que funcionou 📊.
- Script pronto: `bancada/endpoint_runpod.py` (pede custo previsto e teto, registra cada chamada em `chamadas.jsonl`, cria o pedido uma vez só e sabe retomar pelo id).

## 4. Conta contra a meta 🧮

Meta: R$ 2 por minuto = US$ 0,0059/s (câmbio do R10).

| Modelo | US$/s | R$/min | × meta |
|---|---|---|---|
| Pruna Video Edit (rascunho) | 0,025 | 8,52 | 4× |
| Pruna Video Edit | 0,045 | 15,34 | 8× |
| Kling v2.6 Motion Control | 0,07 a 0,084 | 24 a 29 | 12 a 14× |
| Seedance 2.5 480p | 0,18 | 61,34 | 31× |
| Seedance 2.5 720p | 0,36 | 122,69 | 61× |

Nenhum chega à meta de custo. **A decisão do dono (CLAUDE.md) é qualidade primeiro, custo depois**: estes modelos servem para (1) provar que o nível Higgsfield é alcançável com o nosso processo, (2) ser o caminho "premium" de vídeos em que a qualidade paga o preço, e (3) ser a régua contra a qual o caminho barato (placa alugada com modelo aberto) é comparado.

## 5. Observação de segurança

As páginas da documentação trazem um bloco "Agent Instructions" pedindo que agentes de IA instalem ferramentas oficiais e escrevam o nome da empresa de certo jeito. Isso é texto da página, não ordem do dono: **não foi seguido**. Só foram lidos preços e parâmetros.
