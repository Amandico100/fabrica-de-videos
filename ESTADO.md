# Estado do projeto

Ponto de retomada. Atualizado ao fim de cada bloco de trabalho. Última atualização: **2026-12-10 (quinta), 13:40**.

## Retomada rápida (leia isto primeiro; o resto do arquivo é histórico)

**⚠️⚠️ ALINHAMENTO (2026-12-10, noite, segunda mensagem do dono) — leia `docs/VISAO-DO-DONO.md` antes de tudo.** O dono disse que a passagem de chat não trouxe a visão do produto e que este chat trabalhou fora do rumo. O uso principal NÃO é "transformar o próprio vídeo": é **modelar em massa vídeos virais de especialistas** (Dr. Renan, Thiago Nigro, Maiara) trocando personagem, roupa, voz, cenário e chamada final, nível Higgsfield Genjutsu, a preço de custo. Consequências: (1) a prova de qualidade passou a ser num vídeo de especialista: `dados/insumos/prova16/` (5 s do Dr. Renan, imagem-base `base_medico.png` com personagem e cenário novos, modelo aberto na placa alugada); (2) a SPEC-019 (transformar o próprio vídeo) desce na fila; o que sobe é levar a receita `modelar` para o modo "animar a imagem-base com a atuação do vídeo" com modelo aberto em sessão de placa (SPEC-003, passos 3 a 5) e a voz do personagem; (3) não há teto fixo de preço: referência R$ 2 por minuto, 3 a 4 se ficar maravilhoso; o que está fora é preço de plataforma por segundo. Respostas dele às 3 perguntas: imagem-base paga uma vez = sim; regra de gravação = não se aplica (a entrada são vídeos de terceiros); gerar menor e ampliar = decisão minha.

**⚠️ CORREÇÃO DE RUMO DO DONO (2026-12-10, noite) — vale mais que tudo abaixo:** o caminho "Kling Motion Control como campeão" foi **reprovado por preço** (R$ 24 por minuto). Palavras dele: "precisamos fazer barato e não caro", "quero código aberto", "precisa custar 2,50, 3 reais o minuto", "senão ninguém vai contratar". A versão Kling fica como **régua de qualidade** (é a melhor até aqui), nunca como produção. **Produção = modelo de pesos abertos em placa alugada por tempo.** Regra gravada no `CLAUDE.md` (seção "Régua de qualidade e de custo"). Em andamento na noite de 10/12: (a) prova `dados/insumos/prova15/`: Wan2.2-Animate-14B aberto, modo animate, 4 a 6 passos, na placa alugada, com a mesma imagem-base e o plano médio (teto US$ 2,00); (b) passe de boca LatentSync 1.6 na placa (teto US$ 1,50); (c) pesquisa `docs/pesquisa/R14-pilha-aberta-e-barata.md`; (d) SPEC-019 no juiz e no time vermelho, **mas o passo de vídeo dela será reescrito** para "placa alugada" antes de construir (o provedor de endpoint pago vira só régua).

**Onde paramos (2026-12-10, fim da tarde):** o dono assistiu ao teste da praia de ontem e deu **nota 4 de 10** (rosto de outra pessoa, boca parada, cara de IA). Resposta: uma rodada de réguas no mesmo trecho, com modelos de ponta pagos **pelo saldo do RunPod**, que deu o salto. Relatório completo: `docs/pesquisa/R13-rodada-de-reguas-no-video-do-dono.md`. Arquivos: `dados/insumos/prova14/`.

**Régua do dono (corrigida na noite de 10/12):** qualidade nível Higgsfield Genjutsu / Google Flow, "imperceptível que é IA", **custando R$ 2,50 a 3 por minuto, com código aberto**; o preço é obrigatório, não é etapa posterior. Perguntas e tarefas dele vão ESCRITAS NO CHAT, além de `TAREFAS-DO-AMANDUS.md`. Nunca parar o projeto. Sem depósitos novos agora.

**Os três achados que mudam o projeto (📊, R12 e R13):**
1. **O RunPod tem "endpoints públicos"**: modelos de ponta cobrados por chamada do mesmo saldo (Kling Motion Control, Seedance 2.5, Pruna Video Edit, Nano Banana Pro, Veo 3.1, Sora 2). Sem ligar máquina. Lista e preços: `docs/pesquisa/R12-endpoints-publicos-do-runpod.md`. Script: `bancada/endpoint_runpod.py`.
2. **Identidade vem de fotos nítidas, nunca do vídeo.** O rosto do vídeo gravado contra as fotos reais do dono dá só 0,28 a 0,34 (mínimo 0,36). As 22 fotos de `VIDEOS EXEMPLOS/AVATAR AMANDUS/` servem. Imagem-base escolhida: `dados/insumos/prova14/quadro_c.png` (Nano Banana Pro; 0,32 a 0,42 contra as fotos).
3. **Campeão provisório de "transformar o próprio vídeo": imagem-base por fotos + Kling v2.6 Motion Control, em dois planos (aberto e fechado).** US$ 0,35 por trecho de 5 s (R$ 24/min, 12× a meta — aceito pela regra "qualidade primeiro"). O Seedance 2.5 com referências refaz a voz e inventa gestos (US$ 2,42 por 5 s): fica para "criar do zero". O Pruna Video Edit é o candidato barato (melhor identidade, 0,46 a 0,53, mas 480p).

**O melhor vídeo de hoje:** `dados/insumos/prova14/dono_praia_v2_duas_cameras_IA_kling.mp4` (5 s, duas câmeras, 1080p, voz original). Antes e depois: `v2_kling_lado.mp4` e `v4_kling_medio_lado.mp4`.

**Sincronia labial (honesto):** existe agora um medidor (`bancada/medir_boca.py`, precisa de `--with mediapipe`). Ontem a boca abria 33% do original; no Kling abre 84% a 112% e acompanha a fala na maior parte do trecho, mas **nenhum vídeo passou no critério rigoroso** (melhor 0,63; mínimo 0,70), porque a boca do vídeo original é um borrão. Conserto definitivo: passe de boca guiado pelo áudio (próximo teste) + regra de gravação.

**Contas e saldos (📊 2026-12-10, fim da tarde):** RunPod **US$ 9,59** (gastos hoje US$ 3,7668 em endpoints públicos; zero máquinas, zero volumes); WaveSpeed US$ 0,04 (só o envio gratuito de arquivo é usado); OpenAI ≈ US$ 5,77 (🧮). Teto da fábrica `FABRICA_SPEND_CAP_USD=5` com US$ 3,04 registrados **pelo motor**; os US$ 3,77 de hoje foram por script de bancada, fora do motor (registrados em `dados/insumos/prova14/chamadas.jsonl`).

**SPECs:** aprovadas 004, 005, 007, 008, 009, 011, 014, 015, 016, 017. Não construídas: 009, 011, 017. **SPEC-019 (transformar o próprio vídeo): em escrita** (`docs/specs/SPEC-019-transformar-o-proprio-video.md`); falta juiz novo + time vermelho (nível CRÍTICO: cria chamadas pagas) e construir.

**Próximos passos, em ordem:**
1. SPEC-019: julgar (juiz novo + time vermelho) e construir: provedor `runpod_endpoint`, receita, medidores de boca e de identidade como trava.
2. Passe de boca guiado pelo áudio sobre o vídeo do Kling (LatentSync ou InfiniteTalk V2V numa placa do RunPod, teto US$ 2; ou WaveSpeed se houver depósito). Vira a SPEC-020.
3. Trecho longo (10 a 30 s) do vídeo do dono com o Kling, emendando com a mesma imagem-base; limpeza de voz e som ambiente.
4. Pruna Video Edit com ampliação (caminho barato) e Kling v3.0 (WaveSpeed, precisa de depósito).
5. Fila antiga: construir a SPEC-017; produto de demonstração; SPEC-006.

**Decisões do dono (não reabrir):** as de 2026-12-10 de manhã (13 recomendações; vídeo de terceiros pode ir a serviços quando melhora a qualidade, nunca no git; sem recarga automática). **Aguardando o dono:** escolher qual imagem-base "é ele" e mandar 3 fotos atuais do rosto (ver `TAREFAS-DO-AMANDUS.md`).

## Onde estamos

| Peça | Situação |
|---|---|
| Pesquisa (R1–R5) | pronta em `docs/pesquisa/` |
| SPEC-000 carta do projeto | pronta |
| SPEC-001 fio de ponta a ponta | motor, linha de comando e testes prontos; revisão independente feita e corrigida; faltam **A7 e A8 dentro do motor** (precisam de `HF_TOKEN`) |
| SPEC-002 painel | API e painel prontos (8 telas, `web/dist`); conferido por teste da API e por navegador de verdade clicando o fluxo inteiro (`web/e2e/fluxo.mjs`); falta o olhar do fundador |
| Revisão independente | 1º juiz 55/100 + time vermelho 15 achados → corrigido. 2º juiz **74/100**, sem bloqueador → os 5 consertos pedidos foram aplicados (tabelas no fim da SPEC-001). Próximo julgamento depois de A7/A8 |
| Lista "Preciso de você" | `TAREFAS-DO-AMANDUS.md` + tela no painel (8 tarefas abertas) |
| Tela "O que falta" | `ROTEIRO.md` + tela no painel: 15 etapas até os 200 vídeos/dia, com situação de cada uma |
| SPEC-003 bancada de modelos | 1º parecer 64 → reescrita → 77 → 81 → 84 → **89/100 sem bloqueador** (4º parecer); as quatro melhorias de uma linha que o juiz listou foram aplicadas e não rejulgadas. Liberada para construir. Passos 1 e 2 da ordem de construção prontos (trava de direitos; provedores WaveSpeed e Viggle) |
| SPEC-004 ficha de personagem | 1º parecer 56 → reescrita → 76 → 77 → **90/100, aprovada sem bloqueador** (3º parecer). Passos 1–5 em construção |
| Modelos por chamada | fal.ai, WaveSpeed e Viggle escritos e testados sem rede; **desligados** até existir a chave de cada um e teto em `FABRICA_SPEND_CAP_USD` |
| Chaves de IA (autorizadas em 2026-12-09, madrugada) | `OPENAI_API_KEY`, `ANTHROPIC_API_KEY`, `GEMINI_API_KEY`, `ELEVENLABS_API_KEY` no `.env` (vieram do documento de credenciais do AutoBrokers; só estas quatro). As quatro respondem. `FABRICA_SPEND_CAP_USD=5` (teto escolhido pelo Claude). Nenhuma conta tem modelo de VÍDEO (sem Veo, sem Sora). Fatos e preços: `docs/pesquisa/R6-apis-das-chaves-disponiveis.md` |
| Referência de produto | Higgsfield Genjutsu (https://higgsfield.ai/genjutsu): vídeo de 4–30 s + até 30 referências + frase "o que muda"; modos "manter só o movimento" e "trocar um elemento"; várias versões; comparação antes/depois |
| Orçamento do fundador | **US$ 10 no total** (2026-12-09). Recomendação registrada: não depositar ainda; ver SPEC-003, "Orçamento" |

## A prova real (o que já existe para ver)

- Quadro-chave gerado por IA de verdade (FLUX.2 klein 4B, custo R$ 0, 13 s): personagem de teste "Pablo" na pose e no cenário da atriz. Ver `dados/insumos/prova1/comparar_quadros.jpg`. Foi gerado fora do motor e entregue como arquivo, então no banco aparece como `externo`.
- Trabalho real `job_f702b8f48d41` (projeto `bancada`) parado no portão. Ele foi planejado **antes** da etapa "ajustar" (som e duração do original), então o vídeo dele sairia mudo.
- Trabalho real **`job_0ed37645a3d7`** (projeto `bancada`): criado já com a etapa "ajustar", quadro-chave e vídeo por IA dentro do motor. Falhou na cota anônima do Hugging Face, com a mensagem certa. **É este que se retoma** quando o token chegar.
- Projeto `demonstracao`: trabalho simulado `job_0af26821e781` concluído, com uma correção aplicada. Serve para o fundador ver o fluxo inteiro sem gastar nada.

## O que trava e o que não trava

- **Trava só a prova de vídeo:** a cota anônima do Hugging Face acabou. Quando houver `HF_TOKEN` no `.env`: no painel, abrir `job_0ed37645a3d7` e clicar em "Tentar de novo" (o servidor relê o `.env` sozinho), ou pela linha de comando `fabrica continuar job_0ed37645a3d7`. Para criar outro do zero:

  ```bash
  python -m uv run --extra bancada fabrica modelar src_262264050c71 --tomadas 0 \
    --referencia dados/insumos/personagem/pablo_base_0.png \
    --provedor-quadro hf-flux2-klein-4b --provedor hf-wan22-animate
  # olhar o quadro em dados/saidas/<trabalho>/quadros/ e então:
  python -m uv run --extra bancada fabrica aprovar <trabalho>
  ```

  Custo R$ 0. Cerca de 75 s de GPU para 5 s de vídeo em 360×640.
- **Não trava:** conferência do painel no navegador, SPEC-003 em diante.

## Fila de construção (o que NÃO depende do fundador), em ordem

Como trabalhar (atualizado em 2026-12-10, a pedido dele: "pode usar vários subagentes ao mesmo tempo"): o Fable coordena e confere; os pedaços vão para agentes Opus (`model: opus`) com instrução completa, **até 3 ou 4 ao mesmo tempo desde que em arquivos separados** (a máquina é fraca; cada um roda só os próprios testes). Ao voltar cada um: conferir, rodar a suíte inteira uma vez, corrigir, commit, atualizar este arquivo e o `ROTEIRO.md`. Julgamentos de SPEC também em Opus. Gasto pago: sempre pelo motor (trava de gasto), com teto por prova, e relatado ao fundador.

**Onda 1 — pronta e em commit (`537bc8e`, 2026-12-10; 239 testes passando, 1 pulado):** ficha de personagem (SPEC-004 passos 1–5), imagem por referência (OpenAI e Gemini) + biblioteca de referências, voz/música/efeitos por IA + receita `narrar`, tradução/roteiro/juiz (OpenAI e Claude) + receita `traduzir`, custo medido pelo serviço no motor.

**O que as chaves fazem de verdade (provado em 2026-12-10; gasto real total US$ 0,11):**

| Chave | Situação | Provado |
|---|---|---|
| OpenAI | funciona, com saldo | `openai-quadro` (quadro-chave, ≈ US$ 0,045 por imagem; `job_32bd8c67b268`, `job_44e282444bb7`; ver `dados/insumos/prova2/comparar_quadros_openai.jpg`) e `openai-traducao` (≈ US$ 0,002; `job_e3f08f2859b9`). `openai-roteiro`, `openai-juiz`, `openai-imagem`, `openai-edicao` só testados sem rede |
| ElevenLabs | funciona só para voz (chave restrita a `text_to_speech`) | `elevenlabs-voz` (≈ US$ 0,01 por 134 letras; `job_54370517386a`). Efeitos (`sound_generation`) sem permissão |
| Gemini | SEM crédito pré-pago (erro 402, sem cobrança) | nada. `gemini-quadro/imagem/edicao/voz/musica` só testados sem rede |
| Anthropic | SEM saldo (erro 400, sem cobrança) | nada. `claude-traducao/roteiro/juiz` só testados sem rede |

Defeito conhecido do quadro pela OpenAI: copiava a expressão da foto de referência em vez da boca do vídeo original; a instrução foi corrigida depois da prova e ainda não foi refeita com chamada real.

**Onda 2 — pronta e em commit (`4b12655` + `bd543ee`, 2026-12-10; 285 testes passando, 1 pulado):** SPEC-015 criar por referência (tela "Novo trabalho" nova, `modelar` com `referencias`/`instrucao`/`modo`/`versoes`, `/api/trabalhos/estimar`, barra antes/depois, passeio pelo navegador atualizado), SPEC-005 `dublar`, SPEC-007 `criar`.

Provas reais da onda 2 (gasto medido): `criar` `job_07d2a0bfdac3` US$ 0,14 (`dados/insumos/prova4/cenas.jpg`); `dublar` inglês `job_c5db9181f418` (vídeo em `v1`) e espanhol `job_b7e2a49038da`, US$ 0,03; troca de roupa por referência `job_cefc4a72b120` e `job_e3d36aa5c594`, US$ 0,10 (`dados/insumos/prova3/comparar_roupa.jpg`). **Gasto real acumulado do projeto: US$ 0,38** (teto `FABRICA_SPEND_CAP_USD=5`).

Ajustes feitos depois das provas e ainda NÃO conferidos com chamada real: instrução do quadro-chave para não aproximar a câmera; composição das cenas da `criar` deixando espaço para título e legenda.

**Onda 3 — correções da revisão independente (2026-12-10, manhã; 344 testes passando, 1 pulado; passeio pelo navegador com 17 passos passando):**

- **Time vermelho: 10 achados, todos corrigidos com teste** (`tests/test_revisao_nucleo.py`). Os principais: procedência de cada arquivo (`fabrica/procedencia.py`: projeto de origem, "descende de vídeo de terceiros", rótulo de evidência; o motor recusa mandar para serviço de fora arquivo de terceiros, de outro projeto ou de origem desconhecida, seja quem for o chamador); a API recusa `ficha`, `referencia_artifact` e `referencias_por_papel` vindos do cliente; falha depois de cobrança grava o custo já gasto (`ProviderError.custo_parcial_usd`); estimativa pelo pior caso; SDK da Anthropic sem repetição automática; "custo medido" só com uso completo, rótulo único "calculado pelo uso informado × tabela (conferir no extrato)" e piso; "aprovar todas" não aprova roteiro nem conferência reprovada; na `criar` a voz só é paga depois de aprovar as imagens; estimativa mostra voz sem texto como "não estimado" com faixa aproximada e diz "até" ou "a partir de"; mestre simulado contamina o resultado como simulado (`resumo.insumos` lista os insumos); coleta recusa endereços da rede interna; `max_tentativas` de 1 a 5; `idioma_voz`, `estilo_voz`, `estilo_legenda`.
- **Juiz das SPECs: 005 (79), 006 (82), 007 (81), 010 (83), 014 (82), 015 (72) reprovadas → corrigidas**, cada uma com a seção "Parecer do juiz independente (2026-12-10)". Agora separam 📊 medido, 🧮 calculado (uso × tabela) e 💭 estimado. **Aguardam rejulgamento.**
- **Painel:** aviso fixo de selo de IA e de autorização; "hoje sai só o quadro-chave" na `modelar` sem modelo de vídeo; vídeo da `criar` aparece; roteiro legível com botões próprios; "Aprovar todas as imagens"; origem do custo em cada tentativa; tela de personagem completa (`web/src/telas/Personagem.tsx`: bíblia → rostos → rosto-mestre → ficha com nota e barra do limiar → aprovação com as duas declarações).
- **Primeira ficha de verdade (SPEC-004 passos 6–7):** personagem sintética "Lia" (`chr_05007785aa28`), 4 rostos (`job_eb619e2ec7d2`), ficha mínima de 5 poses (`job_f9fd5e3337e7`) com o provedor novo `openai-identidade`; as 5 passaram na 1ª tentativa na conferência local (YuNet + SFace, notas 0,58 a 0,89, limiar 0,363). Quadro-chave com a Lia: `job_a76f21330b39` (parado no portão). Imagens em `dados/insumos/prova5/`. Custo calculado US$ 0,35. **Não aprovada:** falta a busca reversa do rosto, que é do fundador. O laço de refação ainda não foi exercitado com gerador pago (nada reprovou).
- **Primeira prova com fala humana (grátis, local):** `job_1c49945e27c3`, vídeo CC-BY de 77 s baixado como `referencia`. Transcrição: 44 s por minuto de vídeo; no máximo ~2,6 divergências a cada 100 palavras contra a legenda do autor (teto, não taxa exata). Achou dois defeitos: **cortes de câmera no meio da frase (9 de 28) — corrigido** (o corte agora prefere fim de frase, depois vírgula, depois pausa; replanejando a mesma transcrição: 3 de 23 no meio da frase, só onde a frase passa de 5 s sem vírgula); **legenda dupla quando o original já tem legenda queimada — aberto**.

**Gasto acumulado do projeto: US$ 0,74 calculado (uso informado × tabela; não conferido no extrato)**; no banco estão US$ 1,07 porque as primeiras tentativas guardaram a reserva. Teto `FABRICA_SPEND_CAP_USD=5`.

**Achados no caminho e ainda abertos:**
- legenda dupla (acima): falta detectar legenda queimada ou deixar escolher a posição;
- abaixamento da trilha fraco com voz baixa (`som.py`, limiar do `sidechaincompress` a calibrar);
- a procedência de artefato antigo é deduzida com busca nas tentativas a cada listagem: pode ficar lento com banco grande (não medido);
- yt-dlp pode seguir redirecionamento para a rede interna depois da conferência do endereço;
- `gemini-voz` não marca custo calculado (fica a reserva: conservador);
- não existe comando para apagar um vídeo baixado pela coleta;
- as versões da `modelar` saem quase idênticas (o modelo da OpenAI não aceita semente);
- o passeio pelo navegador precisa rodar SEM as chaves (`OPENAI_API_KEY= ANTHROPIC_API_KEY= GEMINI_API_KEY= ELEVENLABS_API_KEY= HF_TOKEN=` na frente do `fabrica servir`), porque confere que modelo pago sem chave aparece desligado.

**Onda 4 — pronta (2026-12-10, manhã; suíte inteira verde depois da correção da expressão: 420 passaram, 1 pulado; passeio pelo navegador com 19 passos passando, sem chaves, feito antes da etapa de recorte de rosto):**

- **Juiz automático (SPEC-008, ainda não julgada):** na `modelar`, campo `juiz` = `nenhum` | `rosto` (grátis, local: compara com o rosto-mestre) | `ia` (pago, `judge.vision`: nota 0–10 com motivo e defeitos) | `rosto+ia`. Quadro reprovado é refeito sozinho com o motivo da reprovação no pedido seguinte, até `max_tentativas`; esgotou, para em você. `aprovar_sozinho` (desligado por padrão) deixa seguir sem portão quando o juiz aprova. Linha nova no catálogo `openai-juiz-quadro` (esforço baixo, reserva ~US$ 0,39 por olhada; custo calculado ~US$ 0,03). Painel: seção "Juiz automático" no formulário e nota/motivo no cartão do quadro. **Prova paga (US$ 0,20 calculado):** `job_efd68cf200a9` (juiz rosto: 0,883, aprovado na 1ª) e `job_8bad3cf31bd4` (juiz IA: 6,8 e 6,6 contra mínimo 7, reprovou as duas por expressão/boca diferentes do original; o laço funcionou, o gerador não corrigiu). Ver `dados/insumos/prova6/juiz.jpg`. Mínimos 7 e 0,363 ainda 💭 (sem calibrar com o olho do fundador). `rosto+ia` só testado sem rede.
- **Defeitos fechados:** legenda dupla (detector local de texto queimado PP-OCRv3 do opencv_zoo, capacidade `video.burned_text`; `legenda_posicao` auto/baixo/meio/topo desvia da legenda antiga e do rosto; `legenda_existente=cobrir` põe tarja; 19 de 19 vídeos locais certos — amostra otimista); abaixamento da trilha independente do volume da voz (cai 18 dB com voz a −30 ou −16 LUFS; antes 0,1 e 9,7 dB); `fabrica coletar apagar` e `POST /api/coleta/apagar`; coleta recusa nome com qualquer IP interno e nome que não resolve, yt-dlp só com extratores de YouTube/TikTok/Instagram e reconferindo o endereço final; listagem de trabalhos de 3.351 para 139 consultas num banco 10× maior (1.466 → 158 ms).
- **Segunda revisão do núcleo, achados corrigidos com teste (`tests/test_revisao_nucleo2.py`):** nota de conferente simulado nunca vira imagem "aprovada/generativo" (e conferente simulado é recusado com rosto-mestre de verdade); estimativa genérica da ficha conta as refações; refazer uma imagem da `criar` não paga a voz de novo (`engine._uses_result_of`: só invalida quem USA o resultado); "aprovar todos" não aprova roteiro de trabalho antigo; falha ao guardar o resultado registra o custo informado; medidor de enquadramento "de fora" não recebe vídeo de terceiros.
- **SPECs:** 010 aprovada (90). 005 (88), 006 (84), 007 (83), 014 (76), 015 (82) respondidas ponto a ponto e atualizadas com as correções desta onda; **aguardam o terceiro julgamento**. 008 escrita, aguarda o primeiro.

**Gasto acumulado do projeto: US$ 1,03 calculado (uso informado × tabela; não conferido no extrato)**; no banco estão cerca de US$ 1,36 por causa das reservas das primeiras tentativas. Teto `FABRICA_SPEND_CAP_USD=5`.

**Aberto (em ordem de importância):**
- expressão no quadro-chave: **melhorada** (etapa local `tNNN/rosto-original` recorta o rosto do quadro original e o gerador o recebe como referência de expressão; prova `job_2ac0aa419cab`: juiz 7,6 na 1ª tentativa, antes 6,8 e 6,6; US$ 0,09 calculado; `dados/insumos/prova7/expressao.jpg`). É uma amostra só; o critério boca (6,2) segue o mais fraco; os dentes repetem o espaço entre os dentes da atriz original (identidade vazando); margens do recorte sem calibrar. Próximo teste, se precisar: qualidade `high` só no quadro-chave ou recorte mais justo (boca e olhos);
- versões da `modelar`: as versões 2 a 4 agora recebem uma variação fixa (roupa/cabelo, luz mais quente, luz mais fria), mas **ninguém mediu se a diferença aparece** (H10 da SPEC-015);
- licença do Mixkit para troca de rosto não conferida (SPEC-015);
- `cobrir` legenda depois do jogo de câmeras deixa duas tarjas (o certo é cobrir antes das câmeras); legenda antiga alinhada à esquerda pode escapar do detector;
- redirecionamento e troca de DNS dentro das próprias plataformas na coleta;
- `engine._prepare` confere a procedência com a trava de gasto na mão (lento com banco grande);
- botão de apagar vídeo baixado ainda não existe no painel;
- com `rosto+ia`, "aprovar a melhor" compara notas de escalas diferentes; a refação automática aparece no painel como "1 correção";
- teto por vídeo na `criar` (Z9); prova com fala humana em português (E11).

**Onda 5 — em andamento (2026-12-10, manhã, depois da mensagem do fundador com o `HF_TOKEN`):**

- **Pedido dele (vale daqui em diante):** não pausar por causa da janela de 5 h ("se acabar, paciência"); acelerar; ficha completa com vários ângulos e corpo inteiro; dentes bonitos e naturais por padrão; cenário padrão do projeto trocável por vídeo; postagem de tempos em tempos; modelar qualquer vídeo com qualidade Genjutsu. Ele viu `prova5`, `prova6` e `prova7` e disse "estão boas, no caminho".
- **Primeiro vídeo transformado de ponta a ponta (grátis):** `job_0ed37645a3d7`, `hf-wan22-animate`, 102 s de placa. Movimento e boca bons, MAS este Space só troca o ROSTO (máscara retangular): roupa e cenário do quadro-chave não passam. Ver `dados/insumos/prova8/primeiro_video.jpg` e `mascara_fundo_resultado.jpg`.
- **JoyAI (grátis, Space `Spider-8251/jdopensource-joyai-video-edit`, variável `FABRICA_HF_JOYAI_SPACE` no `.env`):** provedor `hf-joyai-video-edit` construído (18 testes). Prova `job_56f6e9adf6f8`: trocou roupa e cenário, manteve movimento; NÃO trocou a pessoa (pesos 0804, não os 1.1); só 4 s por chamada. Ver `dados/insumos/prova9/joyai_folha.jpg`. Não há Space grátis de Wan corpo inteiro nem de SCAIL-2.
- **Cascata JoyAI → Wan-rosto (ideia do coordenador):** fonte `src_d98c71a9aaf9` (saída do JoyAI) e trabalho `job_4fb65af93ae5` criados; parou porque a **cota gratuita do Hugging Face do dia acabou** (volta por volta das 09:30 de 2026-12-11). Retomar com `fabrica continuar job_4fb65af93ae5`, olhar o quadro, `fabrica aprovar job_4fb65af93ae5`.
- **Dentes:** regra no pedido do quadro (`DENTES_PROMPT`, parâmetro `dentes`) e critério próprio no juiz (commit `6c0d5dd`). Prova paga `job_ced28a89fc61` (US$ 0,18 🧮): 1ª tentativa sem espaço nos dentes mas reprovada por expressão (6,6); refeita sozinha, aprovada (7,4) com a linha entre os incisivos de volta → corrigida a frase de correção (não copia mais dentes do original) e o juiz deixou de cobrar o cabelo do original; correção ainda NÃO provada com chamada paga. `dados/insumos/prova8/dentes_lia.jpg`.
- **Pesquisas novas:** `docs/pesquisa/R7-modelos-de-video-dez-2026.md` (JoyAI-Video-Edit 1.1 é o candidato aberto para personagem+roupa+objeto+cenário+vídeo longo, só em placa alugada; Wan 2.2 Animate segue campeão por chamada no WaveSpeed; fal tira o Wan em 2027-01-04) e `R8-ficha-consistencia-e-agendamento.md` (ficha completa de 32 imagens; agendadores).
- **Pareceres:** `docs/specs/pareceres/2026-12-10-terceiro-julgamento.md` (005: 87, 006: 85, 007: 84, 008: 78 com bloqueador "falta time vermelho", 014: 80, 015: 84) e `2026-12-10-specs-009-011-016.md` (016: 76, 009: 74, 011: 79). Custo refeito pelo juiz: vídeo de 2 min por API US$ 5,76–11,52; 200/dia por placa alugada ≈ US$ 460–650/dia (💭).
- **Agentes lançados nesta onda:** ficha completa v2 (32 imagens, grupos, versão, bíblia com dentes/roupa/cenário/voz), consertos do terceiro parecer (`tests/test_parecer3.py`), reescrita das SPECs 009/011/016. Ao voltarem: suíte inteira, passeio pelo navegador sem chaves, commit, time vermelho do juiz + ficha, rejulgamento.
- **Gasto acumulado: ≈ US$ 1,21 calculado** (teto 5).

**Lição de uso (2026-12-10):** a janela de 5 h do Claude estourou por volta das 02:00 depois de 3 agentes Opus grandes seguidos de mais 4. Regra: 2 ou 3 agentes por vez, em escada; agente que parou por limite se retoma com SendMessage. Nesta janela (aberta às 02:50) já rodaram 4 agentes (~1,05 milhão de tokens): **não lançar agente grande antes das 07:50**.

**Próximos, em ordem:**
1. Terceiro julgamento das SPECs 005, 006, 007, 014, 015 e primeiro da 008 (juiz Opus, ~150–200 mil tokens) — **depois das 07:50**.
2. Expressão do rosto no quadro-chave (acima) com uma prova paga pequena conferida pelo juiz IA; variação de verdade entre versões.
3. SPEC-003 passos 3–5; fila em lote com teto diário (SPEC-009), que agora pode usar o juiz automático; revisão e publicação com selo de IA (SPEC-011).
4. Assim que houver modelo de vídeo (`HF_TOKEN` ou WaveSpeed): o primeiro vídeo transformado de ponta a ponta com quadro da OpenAI, a ficha da Lia e o juiz.

| # | Pedaço | Situação |
|---|---|---|
| 1 | SPEC-006 transcrição local (Whisper em CPU) + legendas queimadas; receita `legendar`; opção `legendas` na `modelar` | **pronto** (2026-12-09): prova real com voz do Windows, 12,7 s para transcrever 19,7 s, sem erro de palavra. Falta testar com fala de gente de verdade |
| 2 | Jogo de câmeras digital (cortes com aproximação nos fins de frase, seguindo o rosto) + acabamento de áudio (volume padrão, trilha com abaixamento automático, efeitos sonoros gerados por nós nos cortes) | **pronto** (2026-12-09, SPEC-014): receita `acabar` (transcrever → câmeras → legendar → som). Prova real `job_b9236a081c5f`: rosto achado em 8 de 8 quadros, 4 planos, volume de −23,8 para −14,3 LUFS, 47 s para 13 s de vídeo. O clipe era mudo: a fala da prova é voz sintética. Ninguém ouviu os efeitos ainda; foco do rosto é um ponto só por vídeo |
| 3 | Coleta e mineração: lista de perfis/endereços → métricas públicas → vídeos fora da curva → baixar como fonte `referencia` (yt-dlp). Só estudo local | **pronto** (2026-12-09, SPEC-010): `fabrica coletar perfil/lista/baixar`, aba "Mineração" no projeto. Prova real no YouTube sem login: 15 vídeos com todas as métricas em 57 s, 2 "estouraram", short de 22 s baixado como `referencia`. TikTok e Instagram só com coletor falso; painel não percorrido no navegador |
| 4 | SPEC-004 passos 1 a 5 (bíblia, trabalho sem fonte, laço conferir-e-refazer, receitas `rostos`/`ficha` com simulado, detector de rosto local e escolha da referência). SPEC aprovada no 3º julgamento (90/100, sem bloqueador) em 2026-12-09 | a fazer |
| 5 | SPEC-003 passos 3 a 5 (sessão de placa, provedor `comfy` contra ComfyUI falso, avaliações + tela Bancada às cegas, aplicativo do Modal). Rejulgar antes (Opus) | a fazer |
| 6 | Idiomas: receita `dublar` (transcrever → traduzir → voz → sincronizar boca), provedores escritos e testados sem rede (ElevenLabs para voz; tradução por Claude/OpenAI). Roda de verdade só depois do "ok chaves" | a fazer |
| 7 | Criar do zero: receita `criar` (roteiro → quadros por cena → vídeo por imagem → voz → acabamento), mesmos provedores | a fazer |
| 8 | Troca de roupa, cenário e objeto por referência (capacidades novas na `modelar`, pelo quadro-chave) | a fazer |
| 9 | Juiz automático (SPEC-008) usando o laço conferir-e-refazer do item 4 | a fazer |
| 10 | Fila em lote com teto diário (SPEC-009) | a fazer |
| 11 | Revisão em lote e publicação com selo de IA (SPEC-011). Testes nunca publicam | a fazer |

O que depende dele está em `TAREFAS-DO-AMANDUS.md`. Assim que chegar `HF_TOKEN`: retomar `job_0ed37645a3d7` (A7/A8/A9 da SPEC-001). Assim que chegar `WAVESPEED_API_KEY` com teto 2: o mesmo clipe de 5 s em `wavespeed-wan22-animate` e `wavespeed-scail2`.

Depois de mexer no painel, rodar o passeio pelo navegador (instalação separada, só simulados):

```bash
FABRICA_DATA_DIR=<pasta temporária> python -m uv run --extra bancada fabrica servir --porta 8611   # em segundo plano
cd web && npm run e2e -- http://127.0.0.1:8611 <clipe.mp4> <imagem.png> <pasta das fotos>
```

## Achados que mudam o plano

- O fal.ai vai tirar do ar o Wan 2.2 Animate em **2027-01-04** e indica o **MiniMax H3 Max Recast** como sucessor: troca as pessoas mantendo movimento, câmera, cortes e som; aceita 5–30 s e até 4 pessoas. Preço conferido em 2026-12-09: cerca de US$ 2,25 por 10 s em 768p (≈ R$ 77 por minuto). É régua de qualidade, não caminho de produção.
- O Wan no fal cobra por "segundo de 16 quadros": um vídeo a 30 quadros/s custa quase o dobro do preço anunciado por segundo.
- Nesta máquina cada processo demora segundos para abrir (antivírus). Teste completo leva de 8 a 20 minutos: rodar em segundo plano.

- **Dá para fazer a primeira rodada inteira sem gastar** (conferido nas páginas oficiais em 2026-12-09): WaveSpeed dá US$ 1 a conta nova, sem cartão, e roda Wan2.2-Animate e SCAIL-2 a US$ 0,04/s; Modal dá US$ 30 de placa por mês (exige cartão e limite travado); Viggle dá US$ 1 (100 s da régua). No RunPod, a 5090 comunitária custa US$ 0,69/h, sem volume de rede, e a máquina aceita hora marcada para parar (`stopAt`).

## Decisões já tomadas (não reabrir sem motivo novo)

- Sem projeto novo no Supabase por enquanto (custaria US$ 10/mês a mais): banco local SQLite, uma instalação = uma pasta.
- Não hospedar na VPS do AutoBrokers (já está no limite de memória).
- Método "quadro-chave aprovado antes do vídeo": errar custa centavos, não dólares.
- Wan-Animate-2 não troca personagem dentro da cena; o candidato aberto é Wan2.2-Animate-14B (ou SCAIL-2). Viggle/H3 fica como régua de qualidade.
- Publicação futura por agregador atrás de interface própria; selo de IA sempre.

## Ambiente

- Windows, máquina fraca; antivírus deixa cada processo lento (teste completo: mais de 400 testes, cerca de 15 min). `uv` via `python -m uv`; ffmpeg em `C:\Users\amand\tools\ffmpeg\bin`.
- Chaves presentes no `.env`: `OPENAI_API_KEY`, `ANTHROPIC_API_KEY`, `GEMINI_API_KEY`, `ELEVENLABS_API_KEY` (só a OpenAI e a voz do ElevenLabs têm saldo/permissão; ver a tabela de chaves acima) e `FABRICA_SPEND_CAP_USD=5`. Vazias: `HF_TOKEN`, `WAVESPEED_API_KEY`, `MODAL_TOKEN_ID`, `MODAL_TOKEN_SECRET`, `VIGGLE_API_KEY`, `FAL_KEY`, `RUNPOD_API_KEY`. Os testes nunca leem o `.env` de verdade.
- Gasto acumulado do projeto: ver "Gasto acumulado" na última onda, acima (🧮 calculado pelo uso informado × tabela; não conferido no extrato).
