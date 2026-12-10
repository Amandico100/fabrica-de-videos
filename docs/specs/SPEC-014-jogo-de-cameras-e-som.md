# SPEC-014 · Acabamento local, parte 2: jogo de câmeras e som

**Estado:** implementada · **Aberta em:** 2026-12-09 · **Nível:** NORMAL (não gasta dinheiro, não sai da máquina)

Orçamento: **US$ 0** — tudo roda nesta máquina, com ffmpeg em CPU.

## Resultado para o fundador

Rodo `fabrica acabar <fonte>` (ou marco "Jogo de câmeras" e "Acabamento de som" no painel) e recebo o vídeo com cara de editado: a câmera alterna entre o plano aberto e um plano fechado no rosto nos fins de frase, a legenda fica por cima sem ser aproximada junto, o volume fica no padrão das redes (−14 LUFS) e cada corte tem um "whoosh" ou "pop" discreto. Grátis, e o vídeo não sai do computador.

## O que entra

1. **Jogo de câmeras** (`compose.multicam`, provedor `ffmpeg`, rótulo `montagem`). Cortes nos fins de frase e pausas ≥ 0,25 s da transcrição; sem transcrição, partes iguais de ~3 s. Plano de 1,5 s a 5 s, começa sempre no aberto, alterna aberto/fechado, mesma semente → mesmos cortes. `zoom` 1,0–1,6 (padrão 1,25); `movimento` `corte` (padrão) ou `suave` (aproxima de 1,0× ao zoom dentro do plano fechado). Rosto achado pelo detector Haar frontal que vem dentro do `opencv-python-headless` (mediana de 8 quadros); sem rosto ou sem o pacote, usa `foco` (padrão x=0,5, y=0,38). O rosto fica a 40% da altura do recorte; o recorte nunca sai do quadro. Mesma resolução, fps e duração; áudio copiado sem recodificar. Saídas: `video` e `planos` (JSON).
2. **Acabamento de som** (`audio.master`, provedor `ffmpeg`, rótulo `montagem`). `loudnorm` em duas passadas (mede a mistura pronta, normaliza em modo linear) para −14 LUFS, pico −1 dBTP. Efeitos nos cortes (`efeitos`: `nenhum`, `sutil` padrão, `marcado`): whoosh quando a câmera fecha, pop quando abre, gerados pelo próprio ffmpeg (ruído rosa com varredura de filtro; seno com queda de tom) numa pasta de cache em `dados/trabalho/_cache/efeitos-sonoros`. `trilha` opcional (arquivo do fundador) com `volume_trilha` (padrão 0,12), repetida/cortada na duração, fade no fim e abaixada pela voz (`sidechaincompress`). Imagem em cópia direta. Sem faixa de áudio: copia e registra o motivo.
3. **Cadeia de acabamento** única nas receitas: `final/transcrever` → `final/cameras` → `final/legendar` → `final/som`, cada elo ligado por `cameras`, `legendas`, `som`. Receita nova `acabar` (os três ligados por padrão). `legendar` virou atalho da cadeia só com legendas. `modelar` sem os parâmetros novos tem o mesmo plano de antes.
4. **Saída final** = último elo pronto (`engine.summarize().delivered`); a exportação chama esse vídeo de `video.mp4` e o montado cru de `video-sem-acabamento.mp4`. O painel mostra o entregue em "Só o novo".
5. **Linha de comando e painel**: `fabrica acabar` e as opções `--cameras/--sem-cameras`, `--som/--sem-som`, `--zoom`, `--movimento`, `--efeitos`, `--trilha` (também na `modelar`); caixas "Jogo de câmeras" e "Acabamento de som".

## O que fica de fora

- Acompanhar o rosto quando a pessoa anda (o foco é um só por vídeo).
- Mais de um rosto / escolher quem fala; vídeo horizontal com duas pessoas.
- Biblioteca de efeitos e músicas; escolha de efeito por cena.
- Ajuste fino da legenda ao plano fechado (ela fica igual nos dois planos).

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

## Riscos

- **Pessoa que se move muito:** o foco é a mediana; num plano fechado a pessoa pode ficar fora do centro.
- **Detector Haar** erra com rosto de perfil, escuro ou pequeno; aí cai no foco padrão (registrado em `cost_basis.foco.origem`).
- **OpenCV 5** tirou o detector Haar do pacote: a dependência está presa em `<5`.
- **Efeito sonoro** é sintético e simples; gosto é subjetivo (dá para desligar com `efeitos=nenhum`).

## Conferência

| Item | Medido? | Resultado |
|---|---|---|
| F1–F6 | 📊 testes automáticos (`tests/test_cameras_e_som.py`, 47 testes) | verdes em 2026-12-09 |
| F7 rosto | 📊 Mixkit 42323 (licenciado), 13 s, 720×1280 | achado em 8 de 8 quadros, x=0,505, y=0,287; 4,0 s para detectar |
| F7 planos | 📊 | 4 planos pela fala (1,75 / 4,08 / 4,17 / 3,01 s) |
| F7 enquadramento | 📊 olhado em quadros PNG | fechado 1,25× com rosto inteiro e topo do cabelo no quadro; legenda sem zoom; `suave` aproxima de 1,0× a 1,25× |
| F7 tempos (13 s de vídeo) | 📊 | transcrever 24,3 s · câmeras 9,2 s (5,1 s só o ffmpeg; 6,8 s no `suave`) · legendar 6,2 s · som 3,2 s |
| F7 volume | 📊 | −23,8 → −14,3 LUFS; 3 efeitos colocados |
| Fala real de pessoa | não medido | o clipe é mudo; a voz da prova é a sintética "Maria" do Windows, posta por cima |
| Gosto do whoosh/pop e da trilha ao ouvido | não medido | — |
