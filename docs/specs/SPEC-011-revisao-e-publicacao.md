# SPEC-011 · Revisão em lote e publicação agendada

**Estado:** proposta, 2ª versão (aguarda segundo julgamento) · **Aberta em:** 2026-12-10 · **Nível:** CRÍTICO (publicação em conta real; uma falha aqui pode derrubar contas do fundador)

Orçamento: **US$ 0**. Tudo se prova com o **modo ensaio** (simula a agenda inteira, sem rede) e com a **pasta pronta** (exporta para postar à mão). Assinar um agregador é decisão do fundador (Q1) e não entra neste orçamento.
Depende de: SPEC-009 (escalonador, que também dispara as publicações), SPEC-016 (padrões, fotografia com `ficha_versao`), SPEC-002 (painel), SPEC-006 (legendas).

## Objetivo (3 linhas)

1. O fundador revisa **muitos vídeos rápido**: aprova, reprova ou pede correção com o teclado, comparando antes e depois, e corrige a legenda antes de aprovar.
2. Cada conta do projeto tem uma **fila de postagem** ("1 vídeo a cada X", horários fixos por dia da semana ou "próximo horário livre"), com janela do dia, variação de minutos, limites por dia e pausa.
3. **Nada é publicado sem aprovação humana registrada** (e o registro diz se o vídeo foi assistido ou aprovado em lote por amostra), o **selo de IA vai sempre ligado**, testes **só usam o modo ensaio**, e o primeiro caminho real é **pasta pronta + agenda** para postar à mão.

## O que já existe (conferido no código em 2026-12-10)

| Peça | Onde | Como esta SPEC usa |
|---|---|---|
| Portões, "aprovar todos", "aprovar a melhor", "desistir", correção que refaz só a etapa | `engine.approve_all`, `approve_task`, `approve_best`, `give_up`, `redo_task` | ações da revisão |
| Comparador com barra de arrastar (imagem e vídeo, teclado) | `web/src/Comparar.tsx` | antes/depois |
| Versões irmãs de um vídeo | `params.lote`, `Versoes` em `Trabalho.tsx` | escolher a versão |
| Rótulo honesto do resultado | `engine.worst_evidence` | simulado não é publicado |
| Direitos da fonte | `Rights`, `procedencia.py` | derivado de `referencia` não é publicado (carta §7) |
| Versão da ficha congelada no trabalho | `params.ficha_versao` (gravado por `params_do_personagem`) | a trava lê esta, não a atual |
| Exportação do vídeo | `cli._export` → `dados/saidas/<trabalho>/v<n>/video.mp4` | base da pasta pronta |
| Transcrição com tempo por palavra | `whisper_local.py` grava `inicio`, `fim`, `palavra` por palavra | **não grava a confiança da palavra** (`w.probability` existe no faster-whisper e é descartada) |
| Garantias dos testes | `tests/conftest.py`: banco e pasta temporários, `.env` real nunca lido; **só a coleta** tem resolvedor de nomes falso (`coleta._resolver`). **Não existe bloqueio geral de rede nos testes**: ele é novo, construído nesta SPEC (decisão 15, camada 2; passo 7) | base da garantia "testes nunca publicam" |
| Passeio pelo navegador | `web/e2e/fluxo.mjs <endereço> …`: roda contra **qualquer endereço**; a instrução pede uma instalação separada só com simulados | precisa de trava própria |
| **Não existe hoje:** aprovação final, contas, agenda, publicação, selo de IA no arquivo | — | tudo nesta SPEC |

## Decisões (com o porquê)

### Revisão

1. **Aprovação final é um registro próprio, preso ao arquivo exato.** Tabela `aprovacoes`: trabalho, versão do trabalho, **id do artefato do vídeo** (sha256), `decisao` (`aprovado`, `reprovado`, `ensaio`), **`modo`** (`assistido` ou `em_lote_amostrado`), grupo de amostra, motivo, por onde (painel/CLI), quando. Refez o vídeo: o artefato muda e a aprovação antiga não vale.
2. **Só gente aprova.** "Seguir sem me esperar" do juiz (SPEC-008) nunca cria aprovação final. Não há rota, opção de CLI nem padrão que crie aprovação sem ação humana.
3. **Dois modos de aprovar, sempre gravados e mostrados:**
   - **`assistido`**: o fundador abriu o vídeo e apertou Aprovar. A tela só libera o botão depois de o vídeo tocar até o fim pelo menos uma vez (ou de ele arrastar a barra até o fim). **A API não tem como saber se alguém viu o vídeo**: "assistido" é declarado por quem chama. Por isso a aprovação grava `assistido_declarado_por` (`painel`: o painel conferiu que tocou até o fim; `cli`: a pessoa passou `--assisti`), e o histórico mostra "assistido (painel)" ou "assistido (declarado pela linha de comando)".
   - **`em_lote_amostrado`**: "aprovar os limpos" (juiz aprovou, quando houver juiz; sem rótulo `simulado`; fonte não `referencia`; legenda sem pendência). **Isto significa, com todas as letras, que 9 de cada 10 vão ao ar sem você ver.** O grupo aprovado junto ganha um `grupo_amostra`; o número de amostras é o tamanho do grupo ÷ N arredondado **para cima, no mínimo 1** (N padrão 10: grupo de 3 → 1 amostra; de 10 → 1; de 11 → 2), sorteadas e mostradas como **amostra cega**, mostrada **sem a nota do juiz**. Os outros do grupo ficam com aprovação **pendente da amostra** e **não podem ser agendados nem exportados** até **todas** as amostras do grupo serem avaliadas. Todas aprovadas: o grupo fica agendável. Uma reprovada: as aprovações do grupo são **revogadas** e todos voltam para a revisão.
   - Opção do projeto **`publicacao.so_assistidos`** (padrão **sim** até o fundador responder Q4): com ela, a trava de publicação só aceita aprovações `assistido`.
   - O histórico de publicação mostra o modo de cada aprovação ("aprovado assistindo" / "aprovado em lote, amostra de 1 em 10").
4. **Amostra cega calibra o juiz:** na amostra o fundador dá nota de 0 a 10 e responde "publicaria? sim/não". Com juiz IA (escala 0–10), as duas notas são comparadas direto; com juiz de rosto (0–1), só o aprovado/reprovado é comparado. A tela "Juiz × você" mostra a concordância; é o insumo do limiar ainda 💭 da SPEC-008.
5. **Simulado não recebe aprovação para publicar.** Pode receber `decisao=ensaio` (para testar o fluxo); a trava **nunca** aceita `ensaio`.
6. **Atalhos de teclado** na revisão: `J`/`K` próximo/anterior · `Espaço` tocar/pausar · `←`/`→` 5 s · `B` antes/depois · `A` aprovar · `R` reprovar (motivos rápidos: rosto, boca, mãos, legenda, som, cenário) · `C` pedir correção (abre a tomada no momento atual) · `1`–`4` versão · `L` legenda · `?` ajuda. Tudo também por botão.
7. **Legenda sem erro antes de aprovar** — **pré-requisito novo**: a transcrição passa a gravar a confiança de cada palavra (`prob`, de `w.probability`) e o número do formato (`formato: 2`). Na revisão, as palavras com `prob` abaixo de `LIMIAR_PALAVRA_DUVIDOSA` (💭 0,5, a calibrar) e as parecidas com o `legenda.vocabulario` do projeto (SPEC-016) aparecem destacadas. Transcrição antiga (sem `formato: 2`) destaca só pelo vocabulário e mostra "transcrição antiga, sem confiança por palavra: confira a legenda inteira". A correção gera uma transcrição nova (artefato novo, "corrigida pelo fundador") e refaz **só** a etapa de legenda e o que depende dela. Correção repetida pode ir para o vocabulário com um clique. Com texto conhecido (roteiro/narração), a conferência compara legenda × texto e acusa diferença. Aprovar fica bloqueado enquanto houver palavra destacada não conferida (o fundador pode marcar "está certa").

### Publicação

8. **Interface própria, `Publicador`**, como o catálogo para os modelos: `nome`, `real` (sim/não), `redes`, `repassa_selo_ia` por rede (sim/não/desconhecido), `publicar(pedido)`, `consultar(id_externo)`, `limites(conta)`. Nesta SPEC: **`ensaio`** (sem rede; resultado `simulada`), **`pasta`** (exporta; sem rede) e o **esqueleto** do agregador escolhido (Q1), desligado. A carta (§2, item 8) já decidiu agregador por trás.
9. **Selo de IA sempre ligado.** `publicacoes.rotulo_ia` sempre verdadeiro (o banco recusa falso). O pedido sempre leva `is_aigc=true` (TikTok), `is_ai_generated=true` (Instagram e Facebook Reels) e `status.containsSyntheticMedia=true` (YouTube) — campos 📊 das páginas oficiais (R4, R8). Publicador com `repassa_selo_ia` desconhecido numa rede **não publica nela**. O mp4 exportado leva nos metadados `comment` = "Conteúdo feito com IA"; a descrição ganha, por padrão do projeto, "Conteúdo feito com IA." (o fundador pode tirar a frase; o selo da API, não).
10. **Trava de publicação**, conferida **três vezes**: ao agendar, ao exportar para a pasta e imediatamente antes de enviar. Exige: aprovação `aprovado` para **o mesmo artefato**, não revogada, não pendente de amostra, e `assistido` se `so_assistidos`; rótulo do resultado não `simulado`; fonte não `referencia`; se há personagem, as declarações da bíblia (não é pessoa real; busca reversa) e a versão **congelada no trabalho** (`params.ficha_versao`) presente em `ficha_versoes` — **ou**, para ficha aprovada antes das versões (bíblia com `ficha_aprovada` e sem entrada em `ficha_versoes`), `params.ficha_versao = 1`, que é o que `versao_da_ficha` devolve nesse caso; conta não pausada; limites respeitados. Falhou: não envia/não exporta, registra o motivo.
11. **Quem dispara na hora marcada: o escalonador da SPEC-009**, e só ele (trava `escalonador.lock`), pelo gancho `disparar_publicacoes(agora)` que a SPEC-009 chama a cada volta (decisão 2 e passo 5 dela). Esta SPEC preenche esse gancho. A cada volta (💭 a cada 30 s, para o disparo) ele olha as publicações vencidas e envia **no máximo uma por conta por volta**, sempre conferindo o intervalo mínimo contra o **último envio real** daquela conta. Sem escalonador ligado (máquina desligada, painel fechado), nada é enviado. A CLI e o painel só agendam; nunca enviam direto.
12. **Horário vencido nunca vira rajada.** Publicação cujo horário passou há mais de `atraso_max_min` (padrão 10 min) — porque a máquina dormiu, caiu, ficou sem internet ou a conta estava pausada — **é remanejada** para o próximo horário livre da conta (respeitando janela, intervalo mínimo e limite do dia), com o registro "remanejada: a fábrica estava desligada das 10:02 às 16:40". Nunca são enviadas uma atrás da outra.
13. **Agenda por conta, motor nosso** (o R8 conclui que é simples e cabe no nosso Python; o agregador só recebe "publique agora"). Três jeitos de montar a grade:
    - (a) **intervalo fixo**: "1 vídeo a cada X minutos/horas" a partir de um horário;
    - (b) **horários fixos por dia da semana** (grade semanal, como no Buffer);
    - (c) **próximo horário livre**: o vídeo entra no primeiro livre da grade (a) ou (b); sem grade, no primeiro momento que respeite janela, intervalo mínimo e limite.
    E **data exata** para um vídeo. Mudar a grade remaneja os "livres", não os de data exata (como o Buffer, R8).
14. **Regras da agenda, por conta:** fuso (padrão `America/Sao_Paulo`); **janela** (padrão 08:00–22:00, 08:00 dentro, 22:00 fora); **variação** de ±N min (padrão ±7; não sai da janela nem fura o intervalo mínimo; o R8 lista ±4 a ±30 no mercado e **não há prova de que evite punição**); **intervalo mínimo** (padrão 30 min); **limite por dia** (abaixo do oficial; tabela); **pausa por conta e geral**. Se o fundador escolhe um intervalo que gera mais horários do que o limite do dia (ex.: "a cada 30 min" com limite 3), a tela avisa **na hora da escolha**: "isso dá 28 horários por dia, mas o limite desta conta é 3: só os 3 primeiros serão usados".
15. **Testes e passeio nunca publicam**, em camadas:
    - (1) Publicador real só existe com `FABRICA_PUBLICACAO_REAL=sim` no `.env` **e** a conta marcada "real" pelo fundador (frase "PUBLICAR DE VERDADE").
    - (2) `tests/conftest.py` já impede a leitura do `.env` real; **é novo** (não existe hoje; só a coleta tem resolvedor falso): fixar `FABRICA_PUBLICACAO_REAL=nao` e trocar o acesso à rede por um que falha em qualquer chamada; um teste tenta criar o publicador real e espera recusa.
    - (3) **Passeio pelo navegador** (`fluxo.mjs`): antes de começar, lê `GET /api/saude` e **aborta** se `publicacao_real` for verdadeiro; manda em todo pedido o cabeçalho `X-Fabrica-Passeio: 1`, e o servidor **recusa** com esse cabeçalho: ligar `real` numa conta, agendar em conta real e qualquer envio; o passeio só cria contas de publicador `ensaio`.
16. **Sem publicação em dobro:** cada publicação manda ao agregador uma chave única (o id da publicação) quando ele aceitar; antes de nova tentativa, **consulta** se o post já existe; sem como consultar, falha depois do envio vira `talvez_publicada`, sem nova tentativa automática.
17. **TikTok: privacidade e consentimento por post.** A diretriz oficial (R4/R8) pede que a pessoa escolha a privacidade **sem valor padrão** e declare consentimento antes de publicar. Por isso cada publicação no TikTok exige, no agendamento, `privacidade` escolhida (nada vem marcado) e a caixa "concordo em publicar este vídeo no TikTok" marcada; no agendamento de vários de uma vez, a escolha e a caixa aparecem uma vez e ficam gravadas **em cada** publicação. Como cada agregador cumpre essa diretriz do lado dele é **desconhecido** (risco; conferir antes de assinar).
18. **Postagem manual pede a confirmação do selo.** O "postei" exige a caixa "liguei a opção de conteúdo gerado por IA no app", gravada em `selo_ia_confirmado_pelo_fundador`.
19. **Contas criadas à mão pelo fundador**, uma por marca (carta §2 item 9; R4 B6). A fábrica não cria nem "aquece" contas.

## Limites por rede (base dos limites da agenda)

| Rede | Limite | Situação | Padrão da fábrica por conta (nunca acima do oficial) |
|---|---|---|---|
| TikTok | "cerca de 15 posts por dia" por conta de criador, **somando todos os apps**; 6 chamadas/min por token; app não auditado só posta privado | 📊 página oficial (R8 B2), número aproximado | 3/dia, intervalo mínimo 60 min |
| Instagram | 100 posts por API em 24 h — **a mesma página diz 50** em outra seção | 📊 página oficial, contraditória → a fábrica usa **50** até o publicador informar o limite da conta | 3/dia, intervalo mínimo 60 min |
| Facebook Reels | 30 por Página em 24 h | 📊 página oficial (R4 B4) | 3/dia |
| YouTube | 100 envios/dia por projeto do Google Cloud (página atual; versões antigas dizem outra coisa) | 💭 **incerto** até conferir a cota em unidades, e ainda mais pelo agregador (o projeto é dele) | 2/dia |

Os padrões por conta são 💭 escolha de risco (R4, risco 1), não número oficial. Para 200 vídeos/dia: 🧮 200 ÷ 3 ≈ 67 contas-rede com os padrões, ou 200 ÷ 15 ≈ 14 contas TikTok no limite oficial — decisão de negócio (Q2).

Textos: legenda do TikTok até 2.200 caracteres (📊 R4). Limites de título/descrição do YouTube e de legenda/hashtags do Instagram **não estão na pesquisa**: serão conferidos na página oficial antes de construir; até lá a fábrica avisa, não corta.

## Agregadores (agregador por trás já decidido; qual é escolha do fundador)

| Opção | Preço (R4, 📊 páginas de preço de dez/2026; mudam) | TikTok público | Repassa os 3 selos? | Saída se o fornecedor sumir |
|---|---|---|---|---|
| **Upload-Post** | Basic US$ 24/mês (5 perfis = 5 marcas) · Professional US$ 50 (25) | sim, declara integração auditada | `is_aigc` 📊 visto; Instagram e YouTube **não verificados** | trocar de publicador |
| **Postiz Cloud** | Standard US$ 29/mês (5 canais) · Pro US$ 49 (30) | sim, apps pré-aprovados | **não verificado** | código aberto (AGPL), hospedável como serviço separado |
| **Zernio** | 2 contas grátis · US$ 6/conta (3ª–10ª) · US$ 3 (11ª–100ª) | **não declarado** | **não verificado** | trocar de publicador |
| Pasta pronta | US$ 0 | o fundador posta no app | o fundador liga o selo no app (caixa obrigatória no "postei") | — |

Para 20 contas, o R4 calcula 🧮 Upload-Post US$ 24 · Postiz Cloud US$ 49 · Zernio US$ 78 por mês. Antes de assinar: conferir os três selos (eliminatório por rede), como o agregador cumpre a privacidade/consentimento do TikTok, e testar com uma marca por 2 semanas.

## Caminho inicial sem API: pasta pronta + agenda

`fabrica publicar exportar -p <projeto> --dias 7` (ou botão) gera `dados/publicar/<projeto>/<data>/<conta>/`, **depois de reconferir a trava para cada vídeo** (decisão 10): `NNN_<data>_<hora>_<rede>.mp4` (com o aviso de IA nos metadados), `NNN_legenda.txt` (com "Conteúdo feito com IA.") e `agenda.csv` (horário, conta, arquivo, legenda, lembrete **"ligue a opção de conteúdo gerado por IA no app antes de postar"**). O fundador posta à mão e marca "postei" com a caixa do selo. Nada sai da máquina. É o caminho possível assim que houver vídeo aprovado.

## Modelo de dados

- **`aprovacoes`**: `id`, `job_id`, `job_versao`, `artifact_id`, `decisao` (`aprovado`/`reprovado`/`ensaio`), `modo` (`assistido`/`em_lote_amostrado`), `assistido_declarado_por` (`painel`/`cli`, só no modo assistido), `grupo_amostra`, `e_amostra` (sim/não), `situacao` (`valida`/`pendente_amostra`/`revogada`), `nota_fundador` (0–10, na amostra), `publicaria` (sim/não), `motivo`, `por`, `criado_em`.
- **`contas_sociais`**: `id`, `project_id`, `rede`, `nome`, `publicador`, `id_no_publicador`, `real`, `fuso`, `janela_inicio`, `janela_fim`, `modo_agenda` (`intervalo`/`semanal`/`livre`), `intervalo_min`, `inicio_intervalo`, `grade_semanal`, `variacao_min`, `intervalo_minimo_min`, `limite_dia`, `atraso_max_min`, `modelo_legenda`, `hashtags_padrao`, `pausada`, `criado_em`. Chave do agregador só no `.env` (ex.: `UPLOAD_POST_API_KEY`); a API diz só se existe.
- **`publicacoes`**: `id`, `conta_id`, `job_id`, `aprovacao_id`, `artifact_id`, `modo` (`ensaio`/`pasta`/`real`/`manual`), `estado` (`agendada`, `enviando`, `publicada`, `simulada`, `exportada`, `falhou`, `talvez_publicada`, `cancelada`), `colocacao` (`livre`/`data_exata`), `horario_planejado`, `horario_final`, `remanejamentos` [{de, para, motivo}], `legenda`, `titulo`, `descricao`, `hashtags`, `rotulo_ia` (sempre verdadeiro), `privacidade_tiktok`, `consentimento_tiktok`, `selo_ia_confirmado_pelo_fundador`, `tentativas`, `id_externo`, `endereco`, `erro` (passado pelo `scrub()`), `criado_em`, `enviado_em`.
- **Transcrição** (`transcricao.json`): `formato: 2` e `prob` em cada palavra.
- **`Project.settings`**: `revisao.amostra_cega_a_cada` (10), `publicacao.so_assistidos` (sim), `publicacao.frase_ia` (sim), `publicacao.pausada`. Pausa geral da instalação: `FABRICA_PUBLICACAO_PAUSADA` e botão.

## Contrato da API

| Rota | O que faz |
|---|---|
| `GET /api/projetos/{slug}/revisao?filtro=` | itens esperando revisão (portões, conferências esgotadas, paradas por teto do vídeo, vídeos prontos sem aprovação final, amostras pendentes) |
| `POST /api/trabalhos/{id}/aprovacao` | `{decisao, artifact_id, motivo?, assistido: true}`; recusa se o artefato não é o vídeo entregue atual, se é simulado e `decisao≠ensaio`, se há palavra duvidosa não conferida |
| `POST /api/projetos/{slug}/revisao/aprovar-limpos` | `{ids}`; aprova os limpos como `em_lote_amostrado`, sorteia a amostra, devolve os de fora com motivo |
| `POST /api/aprovacoes/{id}/amostra` | `{nota_fundador, publicaria, decisao}`; libera ou revoga o grupo |
| `POST /api/trabalhos/{id}/legenda` | `{correcoes}` ou `{conferidas}`; grava a transcrição corrigida e refaz a legenda |
| `GET/POST /api/projetos/{slug}/contas` · `PATCH/DELETE /api/contas/{id}` | contas; ligar `real` exige `{"confirmacao": "PUBLICAR DE VERDADE"}`, `FABRICA_PUBLICACAO_REAL=sim` e ausência do cabeçalho de passeio |
| `POST /api/contas/{id}/agendar` | `{job_id, colocacao, horario?, legenda?, privacidade_tiktok?, consentimento_tiktok?}`; trava (decisão 10) |
| `GET /api/contas/{id}/agenda?dias=7` | próximos horários e ocupação; avisos de intervalo × limite |
| `POST /api/projetos/{slug}/ensaio` | `{dias, contas?}`: simula a agenda sem rede; linha do tempo, conflitos, o que cada trava barraria, remanejamentos |
| `POST /api/contas/{id}/pausar` · `/retomar` · `POST /api/publicacao/pausar` · `/retomar` | pausas |
| `POST /api/projetos/{slug}/publicar/exportar` | pasta pronta + agenda (reconfere a trava) |
| `POST /api/publicacoes/{id}/postei` (`{selo_ia_confirmado: true, quando}`) · `/cancelar` · `/tentar-de-novo` | ações |
| `GET /api/projetos/{slug}/publicacoes` | histórico com estado, modo da publicação e **modo da aprovação** |
| `GET /api/saude` | passa a trazer `publicacao_real` (sim/não; sem valores de chave) |

## Contrato da CLI

- `fabrica revisar -p <projeto>` · `fabrica revisar aprovar <job> --arquivo <art_…> --assisti` · `fabrica revisar reprovar <job> --motivo "..."` · `fabrica revisar aprovar-limpos -p <projeto>` · `fabrica revisar amostra <aprovacao> --nota 8 --publicaria sim`.
- `fabrica conta criar -p <projeto> --rede tiktok --nome "..." --publicador pasta --modo intervalo --a-cada 60m --janela 08-22 --variacao 7 --limite-dia 3` · `fabrica conta ver|pausar|retomar <id>`.
- `fabrica publicar agendar <job> --conta <id> [--em "2026-12-12 19:00"] [--privacidade …] [--concordo-tiktok]` · `fabrica publicar ensaio -p <projeto> --dias 7` · `fabrica publicar exportar -p <projeto> --dias 7` · `fabrica publicar historico -p <projeto>` · `fabrica publicar pausar|retomar [--conta <id>]`. A CLI nunca envia: só agenda; quem envia é o escalonador.

## Telas

1. **"Revisão"** (aba no projeto): grade 9:16 com filtros (esperando você · juiz reprovou · prontos · amostras pendentes); player grande com antes/depois, versões, nota e motivo do juiz (escondidos na amostra cega), custo, rótulo (**tarja vermelha "SIMULADO — não pode ser publicado"**), legenda com palavras duvidosas destacadas, botões com os atalhos ao lado; o Aprovar só acende depois de assistir até o fim. Barra no topo: "Aprovar os limpos desta página (12) — 9 vão ao ar sem você ver; 1 amostra vai para você antes — 3 ficaram de fora: ver por quê".
2. **"Contas"**: uma linha por conta (rede, nome, publicador, real/ensaio, pausada), agenda em frase simples, **prévia dos próximos 10 horários**, aviso quando intervalo × limite não fecha. Aviso fixo: "Contas são criadas por você, à mão, uma por marca."
3. **"Agenda"** (semana por conta): agendados, exportados, publicados, remanejados e falhos em cores; arrastar = data exata; "Ensaiar a semana" com a faixa **"ENSAIO — nada foi publicado"**; "Pausar tudo"; "Exportar pasta".
4. **Histórico**: publicações com estado, link (quando real), motivo da falha, selos de origem (ensaio, pasta, manual, real) e do modo da aprovação.
5. **"Juiz × você"**: concordância entre a nota do juiz e a das amostras.

## Regras de dinheiro, evidência e direitos

- Nenhuma cobrança nesta SPEC; agregador = aviso e decisão do fundador (Q1), plano mensal cancelável.
- Evidência: ensaio, pasta (exportada), manual (o fundador disse que postou, com a caixa do selo) e real (o agregador confirmou, com id e endereço) são quatro estados com selos diferentes; ensaio nunca aparece como publicado.
- Aprovação mostra sempre se foi assistida ou em lote por amostra.
- Simulado não é aprovado para publicar; derivado de `referencia` não é agendado nem exportado.

## Critérios de aceite

| # | Critério | Como será testado |
|---|---|---|
| R1 | Aprovação presa ao artefato: refazer o vídeo invalida; agendar o novo exige nova aprovação | teste |
| R2 | Nenhum caminho cria aprovação sem ação humana; `aprovar_sozinho` não cria aprovação final | teste + leitura das rotas pelo juiz |
| R3 | "Aprovar os limpos" deixa de fora simulado, `referencia`, juiz reprovado e legenda pendente, com motivo; grava `modo=em_lote_amostrado` | teste com um de cada tipo |
| R4 | Amostra: em grupo de 10, a amostra aparece sem nota do juiz; os outros 9 **não podem ser agendados nem exportados** antes de a amostra ser avaliada; amostra reprovada revoga os 9, que voltam à revisão. **Grupo de 3 tem 1 amostra** e os outros 2 ficam pendentes; grupo de 11 tem 2 | teste |
| R4d | Aprovação "assistido" grava `assistido_declarado_por`; o histórico mostra "assistido (painel)" ou "assistido (declarado pela linha de comando)" | teste da API e da CLI |
| R4b | Com `so_assistidos=sim`, aprovação em lote não passa na trava; o histórico mostra o modo da aprovação | teste |
| R4c | Aprovar simulado só com `decisao=ensaio`; a trava recusa `ensaio` | teste |
| R5 | Transcrição nova grava `formato: 2` e `prob` por palavra; palavra abaixo do limiar aparece destacada; aprovar fica bloqueado até conferir ou corrigir; correção refaz só `final/legendar` (e dependentes) e o texto queimado muda; transcrição antiga destaca só pelo vocabulário, com o aviso | teste com transcrição falsa e provedores locais |
| R6 | Agenda (a): "a cada 30 min", janela 08–22, intervalo mínimo 30, limite 15 → 15 horários, todos na janela, ≥ 30 min; "a cada 1 h" e "a cada 5 h" geram 14 e 3 | teste da função pura |
| R6b | Escolher "a cada 30 min" com limite 3 gera o aviso "28 horários, limite 3" na hora da escolha | teste da API (`agenda`) + passo no passeio |
| R7 | Grade semanal: horários certos; mudar a grade remaneja os livres e não os de data exata | teste |
| R8 | "Próximo horário livre" ocupa o primeiro livre; cancelar libera | teste |
| R9 | Variação ±7 nunca sai da janela nem fura o intervalo (1.000 sorteios, semente fixa) | teste |
| R10 | Limite TikTok 20 recusado (acima de ~15); Instagram usa 50 até o publicador informar | teste |
| R11 | Pausa: nada é enviado; ao retomar, sem rajada | teste com relógio controlado |
| R11b | Escalonador desligado das 10:00 às 16:00 com 6 posts no período: ao religar, os vencidos são remanejados com o motivo e **nenhum par de envios da mesma conta tem menos que o intervalo mínimo** | teste com relógio controlado |
| R11c | Só o escalonador envia; agendar pela CLI ou pelo painel não envia | teste |
| R12 | Todo pedido ao publicador leva os três selos verdadeiros; `rotulo_ia=falso` falha no banco; publicador com selo desconhecido numa rede é recusado | teste |
| R13 | Trava reconferida antes de enviar: aprovação removida ou vídeo refeito entre agendar e enviar → não envia; versão da ficha lida de `params.ficha_versao` | teste com relógio controlado |
| R13b | Ficha aprovada antes das versões (`ficha_aprovada` sem `ficha_versoes`) com trabalho em `ficha_versao=1`: a trava aceita; versão que não existe no histórico (ex.: 3 com histórico até 2) é recusada | teste |
| R14 | Testes nunca publicam: dentro dos testes o publicador real não é criado e qualquer rede falha | teste específico + `conftest.py` |
| R14b | Com o cabeçalho de passeio, o servidor recusa ligar `real`, agendar em conta real e enviar; `fluxo.mjs` aborta se `/api/saude` disser `publicacao_real=sim` | teste da API + leitura do script pelo juiz |
| R15 | Ensaio de 7 dias com 3 contas e 60 vídeos: linha do tempo e conflitos, nenhuma rede, publicações só `simulada` | teste |
| R16 | Pasta: nomes, legenda com a frase de IA, `agenda.csv` com o lembrete, metadado de IA no mp4; nada de `referencia`; **aprovação removida entre agendar e exportar → vídeo fora da pasta, com o motivo** | teste com ffprobe |
| R17 | Sem envio em dobro: sem consulta → `talvez_publicada` sem nova tentativa; com consulta e post existente → `publicada` sem reenviar | teste com publicador de mentira |
| R18 | Publicação TikTok sem privacidade escolhida ou sem consentimento não é agendada; agendamento de vários grava os dois em cada publicação | teste |
| R18b | "Postei" sem a caixa do selo → 400 | teste |
| R19 | Painel: revisão com teclado, botão Aprovar só depois de assistir, aprovar os limpos com o aviso "9 vão ao ar sem você ver", amostra, conta nova, aviso de intervalo × limite, ensaio com a faixa "ENSAIO" | passos novos em `fluxo.mjs` com capturas, só contas `ensaio` |

## O que fica de fora

- Publicador real do agregador **ligado** (só esqueleto e travas; ligar depende de Q1, da conferência dos selos e da privacidade do TikTok, e de uma SPEC curta de homologação com uma marca).
- API oficial direta de YouTube e Meta.
- Melhor horário automático, reciclagem de vídeos antigos, categorias com grade própria.
- Legenda/descrição por IA (paga).
- Comentários e métricas dos posts (volta para a SPEC-010).
- Criar ou aquecer contas (não será feito).

## Riscos

- **Contas derrubadas por "conteúdo inautêntico"** (YouTube no nível do canal; Meta restringe conta sem selo; R4): selo sempre, revisão humana, limites baixos.
- **Aprovação em lote deixa passar vídeo ruim** (9 de 10 sem olhar): por isso o padrão é "só assistidos" até o fundador decidir, e a amostra trava o grupo.
- **Agregador que não repassa o selo, ou que não cumpre a privacidade/consentimento do TikTok do jeito da diretriz:** eliminatório; conferir antes.
- **Limites oficiais mudam ou são ambíguos** (Instagram 100 × 50; YouTube): a fábrica usa o menor.
- **Publicação em dobro** numa falha de rede: decisão 16, R17.
- **Fuso e horário de verão:** agenda no fuso da conta, com teste de virada de dia.
- **Limiar da palavra duvidosa sem calibração** (💭 0,5): pode destacar demais ou de menos; ajustar com as primeiras revisões.
- **Fundador posta à mão e esquece o selo do app:** lembrete em cada linha e caixa obrigatória no "postei"; a fábrica não tem como conferir.

## Perguntas para o fundador

| # | Pergunta | Recomendação | Nota | Efeito de cada opção |
|---|---|---|---|---|
| Q1 | Como publicar? **(a)** só pasta pronta · **(b)** Upload-Post Basic, US$ 24/mês · **(c)** Postiz Cloud, US$ 29/mês | **(a) agora**; **(b)** quando houver 1 semana de vídeos aprovados e o Upload-Post confirmar os três selos e a regra do TikTok | 72 | (a) US$ 0 e zero risco de postar errado, mas você posta cada vídeo à mão (inviável acima de ~10/dia). (b) mais barato por marca e TikTok auditado; selos de Instagram/YouTube a confirmar. (c) um pouco mais caro, mas código aberto (dá para hospedar o próprio) |
| Q2 | Quantas marcas e contas por rede no começo, e qual limite por conta? | 1 marca, TikTok + Instagram + YouTube, 3 posts/dia por conta nas 2 primeiras semanas | 75 | Pouco: menor risco de punição, menos alcance. Muitas contas logo: mais volume, mas um banimento pode derrubar todas (R4) |
| Q3 | Pôr "Conteúdo feito com IA." na descrição, além do selo obrigatório? | Sim | 70 | Sim: transparência extra, alinhado à regra nova da Meta; pode reduzir um pouco o apelo do texto. Não: só o selo da rede |
| Q4 | Aprovar em lote os "limpos" — **9 em cada 10 vão ao ar sem você ver**, com 1 amostra que trava o grupo se for reprovada — ou **só publicar o que você assistiu**? | **Só assistidos nas 2 primeiras semanas**; depois, em lote por amostra, se o juiz concordar com você em pelo menos 9 de 10 amostras | 75 | Só assistidos: nada vai ao ar sem seus olhos; o volume fica limitado ao seu tempo (💭 cerca de 1 min por vídeo curto; vídeo de 5 min leva cerca de 5 min para ver até o fim, ou seja, 200 por dia ≈ 16 h/dia só assistindo). Em lote: 200/dia fica possível; um vídeo ruim pode sair até a amostra pegar o problema |

Também vira tarefa (sem pergunta): **criar à mão as contas da 1ª marca**. Enquanto ele não responde, a fábrica segue com ensaio e pasta pronta, e `so_assistidos=sim`.

## Números usados

| Número | Tipo | Fonte |
|---|---|---|
| TikTok ~15/dia por conta e 6 chamadas/min; Instagram 100 ou 50 por 24 h; Facebook Reels 30 por 24 h | 📊 páginas oficiais (com as ressalvas da tabela) | R4 B4, R8 B2 |
| YouTube 100/dia por projeto | 💭 incerto até conferir a cota em unidades | R4, R8 |
| Campos de selo de IA | 📊 páginas oficiais | R4, R8 |
| Preços dos agregadores; 20 contas = US$ 24 / 49 / 78 por mês | 📊 páginas de preço / 🧮 conta do R4 | R4 B5 |
| Variação ±7, limites 3/dia, atraso máximo 10 min, limiar 0,5, volta de 30 s | 💭 escolhas, não prova | esta SPEC |
| 67 contas-rede ou 14 contas TikTok para 200/dia | 🧮 | esta SPEC |

## Ordem de construção (cada passo com teste escrito antes)

1. Transcrição com `prob` e `formato: 2` (pré-requisito da legenda) (parte de R5).
2. Tabela `aprovacoes` com `decisao`, `modo`, amostra e situação; rota de aprovação presa ao artefato (R1, R2, R4c).
3. Revisão: lista, aprovar os limpos, amostra que trava o grupo, `so_assistidos` (R3, R4, R4b).
4. Correção de legenda com destaque e refação só da legenda (R5).
5. Função pura de agenda (a)/(b)/(c), janela, variação, intervalo, limites, aviso intervalo × limite, pausa e remanejamento de vencidos, com relógio injetável (R6–R11b).
6. Tabelas `contas_sociais` e `publicacoes`, `Publicador`, publicadores `ensaio` e `pasta`; trava em três pontos; selo; TikTok por post; "postei" com caixa (R12, R13, R16, R18, R18b).
7. Disparo: preencher o gancho `disparar_publicacoes(agora)` que o passo 5 da SPEC-009 deixa no escalonador (R11c); bloqueio geral de rede **novo** no `conftest.py` e garantias do passeio (R14, R14b); ensaio (R15); sem envio em dobro (R17).
8. Painel: Revisão, Contas, Agenda, Histórico, Juiz × você; passeio só com contas `ensaio` (R19).
9. Só depois de Q1: esqueleto do agregador escolhido, desligado, e a SPEC curta de homologação.

## Resposta ao primeiro parecer (2026-12-10)

Nota recebida: **79/100** (bloqueadores B11-1, B11-2, B11-3).

| Item do parecer | O que mudou e onde |
|---|---|
| B11-1 · "eu vi este arquivo" × "aprovar os limpos" | Decisão 3: `aprovacoes.modo` (`assistido`/`em_lote_amostrado`), Aprovar só depois de assistir, amostra avaliada antes de os outros 9 ficarem agendáveis, revogação do grupo, opção `so_assistidos` (padrão sim); histórico mostra o modo; Q4 diz "9 em 10 vão ao ar sem você ver"; R4, R4b |
| B11-2 · confiança por palavra não existe | "O que já existe" diz que `whisper_local.py` descarta `w.probability`; decisão 7 cria `prob` e `formato: 2`, limiar `LIMIAR_PALAVRA_DUVIDOSA` 💭 0,5, regra para transcrição antiga; passo 1 da construção; R5 estendido |
| B11-3 · quem dispara e horários perdidos | Decisão 11 (só o escalonador da SPEC-009, uma por conta por volta, intervalo contra o último envio real) e decisão 12 (vencido há mais de 10 min é remanejado, nunca em sequência); R11b, R11c |
| Outro 1 · passeio escapa da garantia | Decisão 15 camada 3: `fluxo.mjs` aborta se `publicacao_real`, cabeçalho `X-Fabrica-Passeio` faz o servidor recusar conta real e envio, só contas `ensaio`; R14b |
| Outro 2 · privacidade do TikTok por post | Decisão 17: privacidade sem padrão e consentimento em cada publicação; risco do agregador; R18 |
| Outro 3 · "postei" sem selo | Decisão 18: caixa obrigatória gravada; R18b |
| Outro 4 · aprovação de simulado | Decisão 5: `decisao=ensaio`, nunca aceita pela trava; R4c |
| Outro 5 · trava na exportação | Decisão 10 (três pontos) e seção da pasta; R16 cobre aprovação removida |
| Outro 6 · "a cada 30 min" com limite 3 | Decisão 14: aviso na hora da escolha; R6b |
| Outro 7 · limite do YouTube | Tabela de limites e "Números usados": 💭 incerto |
| Coerência · versão da ficha congelada | Decisão 10 lê `params.ficha_versao`; R13 |
| Coerência · escala da amostra × juiz | Decisão 4: nota 0–10 + "publicaria?"; comparação direta com o juiz IA e por aprovado/reprovado com o juiz de rosto; tela "Juiz × você" |

## Resposta ao segundo parecer (2026-12-10)

Nota recebida: **88/100**, sem bloqueador.

| Item do parecer | O que mudou e onde |
|---|---|
| Obrigatório 1 · grupo menor que N sem amostra | Decisão 3: amostras = tamanho ÷ N arredondado para cima, mínimo 1; o grupo só fica agendável com todas avaliadas; R4 com grupos de 3 e 11 |
| Obrigatório 2 · "DNS falso" no `conftest` | Tabela "O que já existe": só a coleta tem resolvedor falso e não há bloqueio geral de rede; decisão 15 (camada 2) e passo 7 marcam o bloqueio como novo |
| Obrigatório 3 · ficha aprovada antes das versões | Decisão 10: aceita `params.ficha_versao = 1` quando há `ficha_aprovada` sem `ficha_versoes`; R13b |
| Melhoria · "assistido" vem do cliente | Decisão 3: `assistido_declarado_por` (painel/cli) gravado e mostrado no histórico; modelo de dados; R4d |
| Melhoria · dependência da 009 | Decisão 11 e passo 7 citam o gancho `disparar_publicacoes(agora)` do passo 5 da SPEC-009 |
| Melhoria · revisão de vídeo de 5 min | Q4: 💭 ~5 min por vídeo, ~16 h/dia para 200 |
| Coerência | Releitura das três: só o escalonador da 009 envia (decisão 2 dela = decisão 11 desta); a regra da ficha v1 legada é a mesma de `versao_da_ficha` usada na 016 |

## Emenda por decisão do dono (2026-12-10, noite): selo de IA vira opção, ligada por padrão

Palavras do dono: "pode colocar a opção no dashboard de informar ou não informar. Talvez algumas pessoas no futuro não queiram. Mas deixe como padrão ligado pra informar."

Isto **substitui a decisão 9** ("selo de IA sempre ligado") e ajusta a decisão 18 e a pergunta Q3. Como a SPEC é CRÍTICA e ainda não foi construída, o texto das decisões será reescrito e julgado de novo antes da construção; até lá vale o seguinte:

1. `publicacoes.rotulo_ia` deixa de ser sempre verdadeiro: passa a ter **padrão verdadeiro**, herdado de uma opção do projeto ("Informar à rede que o vídeo é feito com IA"), com troca por conta e por publicação.
2. Desligar exige ação explícita no painel, com aviso em português do risco (regras da rede para pessoa realista gerada por IA; a conta é de quem publica) e fica gravado quem desligou e quando.
3. Com a opção ligada, tudo continua como na decisão 9 (campos da API, metadado do arquivo, frase na descrição, publicador que não repassa o selo não publica). Com a opção desligada, nada disso é enviado e a caixa da decisão 18 não é exigida.
4. Testes cobrem os dois estados e o padrão ligado em projeto novo.
