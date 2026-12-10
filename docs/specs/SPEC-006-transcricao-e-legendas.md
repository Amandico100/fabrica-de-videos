# SPEC-006 · Acabamento local, parte 1: transcrição e legendas

**Estado:** implementada (parte 1) · **Aberta em:** 2026-12-09 · **Nível:** NORMAL (não gasta dinheiro, não sai da máquina)

Orçamento: **US$ 0** — tudo roda nesta máquina, em CPU.

## Resultado para o fundador

Marco "Colocar legendas no vídeo novo" (ou rodo `fabrica legendar <fonte>` em qualquer vídeo meu) e recebo o vídeo com legenda curta, 1 a 3 palavras por vez, na parte de baixo da tela, fora da área dos botões do Reels/TikTok. No estilo "destaque" a palavra falada fica amarela. Não custa nada e o áudio não sai do computador.

## O que entra

1. **Transcrição** (`audio.transcribe`) — provedor `whisper-local`: Whisper via faster-whisper em CPU, int8, modelo `small` por padrão (`tiny`/`base` aceitos em `modelo_whisper`). Devolve `transcricao.json` com idioma, duração, texto e segmentos com tempo por palavra. Rótulo `generativo` (é IA), custo 0, base do custo `cpu-local`. Vídeo sem áudio ou sem fala: transcrição vazia, sem erro.
2. **Legendas** (`compose.captions`) — provedor `ffmpeg`: blocos de até 3 palavras / 20 caracteres seguindo o tempo das palavras; arquivo ASS nosso; fonte Arial Black (ou Segoe UI Black / Arial), contorno preto, tamanho 8,5% do menor lado, base do texto a 73% da altura. Estilos `bloco` e `destaque` (`cor_destaque`, padrão amarelo). Transcrição vazia: copia o vídeo e registra o motivo. Rótulo `montagem`.
3. **Receitas** — `modelar` ganha `legendas` (padrão não): depois de `final/montar` entram `final/transcrever` e `final/legendar`, e a comparação usa o legendado. Receita nova `legendar`: fonte → transcrever → legendar.
4. **Saída** — com legenda, `video.mp4` é o legendado e o montado vira `video-sem-legenda.mp4`; o painel mostra o legendado em "Vídeo novo".
5. **Painel** — caixa "Colocar legendas no vídeo novo" e escolha do estilo; rótulos "Transcrição" e "Legendas".

## O que fica de fora

- Corrigir a transcrição à mão antes de legendar (parte 2).
- Emojis, animação de entrada, caixa atrás do texto, legendas em duas linhas.
- Tradução e dublagem (SPEC-005 cuida de voz).
- Modelos Whisper maiores (`medium`, `large-v3`): lentos demais nesta máquina.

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
| E4 | Sem fala / sem áudio não quebra | teste automático |
| E5 | Receita `legendar` termina pelo motor e o resumo diz `generativo` | teste automático |
| E6 | `modelar` com legendas e simulado continua `simulado`; sem legendas, plano igual ao de antes (12 etapas no clipe de teste) | teste automático |
| E7 | Prova real: fala em português, transcrita e legendada nesta máquina | tempo medido, quadro conferido a olho |

## Riscos

- **Tempo de CPU.** Máquina fraca; o `small` pode ficar lento em vídeo longo. Saída: `modelo_whisper=base`.
- **Erro de transcrição em gíria e nome próprio.** Sem revisão manual nesta parte; vira legenda errada.
- **Fonte.** Depende das fontes do Windows; em outra máquina cai para Arial/DejaVu.
- **Primeiro uso baixa o modelo** do Hugging Face (~480 MB no `small`); sem internet na primeira vez, a etapa falha com o erro da biblioteca.

## Conferência

| Item | Medido? | Resultado |
|---|---|---|
| E1–E6 | 📊 testes automáticos (`tests/test_acabamento.py`, 15 testes) | verdes em 2026-12-09 |
| E7 tempo de transcrição | 📊 | `small` int8: **12,7 s para 19,7 s de fala** (voz sintética "Maria" do Windows, pt-BR), modelo já baixado. A primeira tentativa (download anônimo do modelo incluído) levou 429 s e falhou no achado abaixo; o tempo só do download não foi separado |
| E7 texto | 📊 | 32 palavras, idioma `pt`, sem erro de palavra; "quarenta" virou "40" |
| E7 legenda legível e no lugar | 📊 olhado em 3 quadros (720×1280) | Arial Black, contorno preto, base a ~72% da altura; destaque amarelo na palavra certa; "Olá" com acento correto; 12 blocos |
| E7 legendagem (ffmpeg) | 📊 | 4,8 s para 19,7 s de vídeo 720×1280 |
| Qualidade em fala real de pessoa (não sintética) | não medido | — |
| Faixa segura em cada app (Reels, TikTok, Shorts) | não medido; 73% é regra de mercado (💭) | — |

**Achado:** o decodificador de áudio embutido do faster-whisper 1.2.1 quebra com o PyAV 19 (`metadata_errors`). O áudio passou a ser decodificado pelo nosso ffmpeg (16 kHz mono) e entregue pronto ao Whisper.
