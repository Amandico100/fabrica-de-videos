# Parecer do juiz independente — 2026-12-10

Terceiro julgamento das SPECs 005, 006, 007, 014 e 015 e primeiro julgamento da SPEC-008.
Juiz que não escreveu nada disto. Trabalho só de leitura: li o código e os testes citados e rodei um único arquivo de teste (`tests/test_juiz.py`). Nenhuma chamada paga, nenhum servidor.

Régua: (1) o texto descreve o código de hoje · (2) 📊/🧮/💭 separados, com amostra · (3) rótulos de evidência · (4) dinheiro pela trava · (5) `referencia` não sai da máquina · (6) aceite testável e testado · (7) mensagens em português que dizem o que fazer · (8) lacunas declaradas. Aprova com ≥ 90 e sem bloqueador.

Legenda dos consertos: **[TEXTO]** = só a SPEC muda · **[CÓDIGO]** = código ou teste · **[PROVA]** = rodar e medir (diz se é grátis ou pago) · **[FUNDADOR]** = depende do Amandus.

O que conferi e está certo em todas (não repito abaixo): o motor barra provedor `externo` com fonte `referencia` e confere a procedência de cada arquivo antes de enviar (`engine._prepare`, linhas 341–357); todo provedor `metered` passa por `gastos.autorizar` com estimativa reservada antes da chamada (linhas 386–406); custo informado abaixo da reserva sem medição mantém a reserva; simulado contamina o resultado (`_upstream_evidence`, `worst_evidence`); `retry_failed` recoloca na fila só as etapas que falharam (linhas 993–1002).

---

## SPEC-005 · Voz e idiomas — **87/100 · reprovada (sem bloqueador)**

Conferido verdadeiro: encaixe (`fabrica/media/dublagem.py`: `ACELERACAO_MAX = 1.15`, regras cabe/acelerou/invadiu/empurrou/passou do fim); mapeamento "proporcional (aproximado)" em `providers/ffmpeg_local.py:327`; título "Dublar vídeo (sem sincronia de boca)" (`recipes.py:1193`); aviso antes de criar e selo fixo no painel (`web/src/texto.ts:315–325`, `NovoTrabalho.tsx:456`, `Trabalho.tsx:850`); ElevenLabs e tradutor são `metered` + `externo`; o teste `test_dublar_de_ponta_a_ponta_com_fala_que_cabe_nao_aumenta_o_video` existe. Custos do Resultado batem com a Conferência (0,0016+0,0136 = 0,0152; 0,0017+0,0148 = 0,0165).

Falta para 90+:
1. **[TEXTO]** Conferência, linha "V8 tempo nesta máquina", termina com "Critério com meta ainda não definido" e a linha seguinte diz que a meta existe e foi cumprida. Apagar a frase velha.
2. **[TEXTO]** "`tests/test_dublar.py` (14 testes)": o arquivo tem **15**. Corrigir e pôr a data da última rodada.
3. **[CÓDIGO]** V7 está "a fazer", mas o motor já faz isso (só `retry_failed` recoloca as etapas falhas; o que concluiu não roda de novo). Falta o teste: na `dublar` com tradutor e voz falsos *contando chamadas*, fazer `compose.dub` (ou `final/legendar`) falhar uma vez, `retry_failed` + `run_job`, e afirmar: 1 chamada de tradução, 1 de voz, custo total igual antes e depois. Depois marcar V7 cumprido com o nome do teste.
4. **[TEXTO]** Cabeçalho "Estado: implementada" com um aceite aberto e um parcial: escrever "implementada; V6 parcial (só voz sintética); V7 …".
5. **[FUNDADOR]** V6 com fala humana: precisa de um vídeo próprio, com fala real em português e autorização de quem fala. Não achei essa tarefa em `TAREFAS-DO-AMANDUS.md`; registrar (serve também para SPEC-006 E7/E8/E11). Com isso aberto e bem declarado, a SPEC pode aprovar.

---

## SPEC-006 · Transcrição e legendas — **85/100 · reprovada (sem bloqueador)**

Conferido verdadeiro: `whisper_local.py` grava `segundos_de_processamento`, rótulo `generativo`, custo 0, áudio pelo nosso ffmpeg; `cli._export` usa `video-sem-acabamento.mp4` (linha 83); `test_acabamento.py` tem 15 testes; a prova com vídeo de terceiros rodou só com etapas locais (nenhum provedor `externo` na `acabar` sem IA paga).

Falta para 90+:
1. **[CÓDIGO]** E10 (sem internet no primeiro uso). Hoje `_carregar` chama `WhisperModel(...)` sem tratar erro de download (`whisper_local.py:37`), então sai a mensagem crua da biblioteca, em inglês. Conserto mínimo: envolver em `try/except` e levantar `ProviderError("a primeira transcrição baixa o modelo (~480 MB) do Hugging Face e precisa de internet; conecte e tente de novo, ou use modelo_whisper=tiny")`, com teste que troca `WhisperModel` por um que levanta erro de rede. É o único critério automático aberto e é barato.
2. **[TEXTO]** Conferência "E1–E3, E5, E6 … verdes em 2026-12-09": de lá para cá entraram o detector de legenda e os campos novos (2026-12-10). Atualizar a data da rodada.
3. **[TEXTO]** E4 está "parcial" porque falta passar áudio real sem fala pelo Whisper. Ou fazer **[CÓDIGO]** um teste com tom ou ruído no clipe sintético usando o Whisper `tiny` de verdade (grátis, local), ou mudar o critério para "sem áudio" (já testado em `test_video_sem_audio_da_transcricao_vazia_sem_chamar_o_modelo`) e passar "sem fala real" para as lacunas.
4. **[FUNDADOR]** E7, E8 e E11 dependem de fala humana em português. Mesma tarefa do item 5 da SPEC-005; hoje ela não está em `TAREFAS-DO-AMANDUS.md`.
5. **[TEXTO]** E8: escrever no próprio critério que a régua usada (legenda do autor, lida por IA) não atende "referência escrita por pessoa", para ninguém ler o número 2,6/100 como cumprido. Hoje isso só aparece na Conferência.

---

## SPEC-007 · Roteiro e criar do zero — **84/100 · reprovada (sem bloqueador)**

Conferido verdadeiro: com `aprovar_imagens` ligada, a voz depende das imagens (`recipes.py:1446–1450`); a cópia é conferida em janelas de 6 palavras (`JANELA_COPIA = 6`, `_texto_comum.py:311`); número de cenas errado é recusado (`validar_roteiro`); todos os testes citados existem (`test_criar.py`: 10; `test_cena_da_criar_com_gemini_imagem_monta_o_pedido_certo`, `test_criar_voz_paga_so_depois_de_aprovar_as_imagens`, `test_aprovar_todos_nao_aprova_o_roteiro_da_criar` em `test_revisao_nucleo.py`; `test_refazer_uma_imagem_da_criar_nao_paga_a_voz_de_novo` e `test_refazer_o_roteiro_…` em `test_revisao_nucleo2.py`); só existe o teto geral (`gastos.autorizar`, sem teto por trabalho).

Falta para 90+:
1. **[CÓDIGO ou TEXTO]** Z9 (teto por vídeo) é um aceite desta SPEC e não existe. Escolher um: (a) **[CÓDIGO]** parâmetro `teto_video_usd` (padrão 0,50) conferido em `_prepare` somando as tentativas pagas do trabalho + a estimativa, com erro em português, e teste; ou (b) **[TEXTO]** tirar Z9 do aceite e mandar para a SPEC-009 (fila em lote com teto), dizendo isso em "O que fica de fora". Do jeito que está, "Estado: implementada" com um aceite de dinheiro aberto não passa.
2. **[CÓDIGO]** Z10: falta o teste específico (`criar` com falsos contando chamadas; `final/montar-cenas` falha uma vez; `retry_failed`; roteiro, imagens e voz com 1 chamada cada e custo igual). O motor já faz isso.
3. **[PROVA, paga, teto ≤ US$ 0,20]** A única prova paga é anterior à regra "voz só depois das imagens" e rodou sem portões e sem fonte. Uma rodada curta (2 cenas) com portões ligados, e outra com **fonte própria** pelo caminho "transcrever → roteiro", mostra a ordem nova e o caminho com fonte funcionando de verdade. Avisar o fundador antes (regra de dinheiro).
4. **[TEXTO]** Riscos: a estimativa do roteiro errou 28× para cima (0,3622 × 0,0127). Isso pode fazer a fábrica recusar por "teto curto" sem precisar. Escrever como risco conhecido.
5. **[TEXTO]** Cabeçalho "Estado: implementada": listar Z3 parcial, Z9 e Z10.

---

## SPEC-014 · Jogo de câmeras e som — **80/100 · reprovada (sem bloqueador)**

Conferido verdadeiro: regra nova de cortes por força (`cameras.py:52`, `FIM_DE_FRASE > VIRGULA > PAUSA > EMENDA`); `ROSTO_NO_RECORTE = 0.40` usado no recorte (linhas 195 e 286); 54 casos coletados em `tests/test_cameras_e_som.py`; `test_trilha_cai_10_db_…` e `test_cortes_caem_em_fim_de_frase_…` existem; efeito por IA sem permissão vira `NotCharged` com mensagem em português que diz o que fazer (`elevenlabs.py:72–102`, melhor do que a SPEC diz).

Falta para 90+:
1. **[TEXTO]** Contradição: "O que fica de fora", última linha, ainda diz "cortar só em fim de frase (hoje ~1/3 cai no meio)", e o Resultado diz que a regra nova dá 3 de 23 (13%). Reescrever com o número de hoje e a ressalva de que o vídeo não foi refeito.
2. **[TEXTO]** A legenda da Conferência diz "🧮 calculado (não se aplica: custo zero)", mas F11 usa 🧮 para o replanejamento. Trocar o rótulo de F11 para "📊 plano recalculado sobre a transcrição gravada (vídeo não refeito)" e dizer **qual semente** deu os 23 cortes e se é a mesma do `job_1c49945e27c3`. Hoje cita as sementes 0, 1 e 2 e um único resultado.
3. **[CÓDIGO]** F9: teste puro de recorte (dado foco y e zoom, o rosto cai a 40% ± 1 px da altura do recorte quando não bate na borda). Só a constante existe.
4. **[PROVA, grátis, local]** Refazer só a etapa `final/cameras` do `job_1c49945e27c3` com a regra nova e contar os cortes no `planos` JSON real: isso fecha F11 com 📊 em vez de cálculo. É régua local (vídeo de terceiros), nada sai da máquina.
5. **[PROVA, grátis, local]** F10 em 1080×1920 com 60 s (clipe licenciado do Mixkit ou sintético): tempo de relógio pelo banco. Hoje só há 480×854.
6. **[TEXTO]** "O que entra" item 1 ainda diz "Cortes nos fins de frase e pausas ≥ 0,25 s". Descrever a ordem de preferência (fim de frase > vírgula > pausa > emenda) e o teto de 5 s, que força corte no meio.
7. **[FUNDADOR]** Ouvir whoosh/pop e a trilha com música de verdade: registrar a tarefa (hoje só "não medido").

---

## SPEC-015 · Criar por referência — **84/100 · reprovada (sem bloqueador)**

Conferido verdadeiro: `test_openai_quadro_aceita_ate_16_imagens` e `test_estimativa_avisa_antes_que_video_de_terceiros_nao_vai_para_modelo_externo` existem (`test_revisao_nucleo.py:933/950`); `test_criar_por_referencia.py` tem 11 testes; H5 cobre teto curto, teto zero, sem chave, grátis e sem modelo (linhas 190–220); simulado nunca conta como grátis (linha 184); a barra tem teclado (setas, Shift, Home/End) e sincroniza os dois vídeos (`Comparar.tsx`); `variacao` chega ao quadro-chave (`recipes.py:318–321`, `api.py:1133`, `_imagem_por_referencia.py:352`).

Falta para 90+:
1. **[TEXTO]** H10 no Aceite ainda diz "(a fazer)" e dá como exemplo "ângulo um pouco mais aberto, expressão mais séria". O código faz o contrário: a variação **nunca** muda enquadramento nem expressão (`recipes.py:319–320`; textos em `VARIACOES_DE_VERSAO`). Reescrever H10 com o que existe (dobras da roupa, cabelo, luz mais quente ou mais fria) e citar o teste `tests/test_expressao.py::test_versoes_ganham_variacao_que_chega_ao_quadro_chave`.
2. **[TEXTO]** A Conferência (H9 versões) cita a ajuda do campo como "cada versão é cobrada à parte; hoje saem quase iguais; peça mais de uma só para testar". O texto real (`recipes.py:731–734`) é outro ("… a diferença ainda não foi medida e pode sair sutil"). Citar o texto de hoje.
3. **[TEXTO]** "O que entra" não descreve duas peças que mudam o plano da `modelar`: a `variacao` por versão (item 3 diz só "sementes diferentes … O motor não mudou") e a etapa `tNNN/rosto-original` (`image.face_crop`, parâmetro `referencia_expressao`, padrão ligado; `recipes.py:374–389`). Hoje a segunda só aparece numa linha da Conferência.
4. **[TEXTO]** "Nível: NORMAL" numa SPEC que gasta dinheiro. Pelo PROTOCOLO §2, dinheiro é CRÍTICO; as irmãs usam "PAGO". Alinhar.
5. **[PROVA, paga, teto ≤ US$ 0,15]** H10 só fecha olhando: 2 versões de um quadro depois da mudança, lado a lado. Avisar o fundador antes.
6. **[CÓDIGO, opcional]** H7: um teste que compara o texto inteiro de cada modo (cópia gravada), para sair de "parcial".

---

## SPEC-008 · Juiz automático do quadro-chave — **78/100 · reprovada · 1 bloqueador**

Conferido verdadeiro: plano e portão na última conferência (`recipes._conferencias_do_quadro`); `aprovar_sozinho` sem juiz e `rosto` sem mestre dão erro em português (`_juiz_da_modelar`); o motivo é repassado só na refação automática, vem da última reprovação, tem teto de 500 e fica gravado (`engine._retorno_do_conferente`, `_store_result:568`); só reprovação conta rodada (`_apply_verdict:627–631`); "não medido" vai para o fundador mesmo com `aprovar_sozinho` (linha 632); "aprovar todos" deixa de fora a conferência reprovada e o portão de texto (`_left_out_reason`); quem aprova é o código, nota ≥ limiar (`_texto_comum.py:748`); `LADO_MAX = 1024`; juiz sem modelo dá erro ao criar (`api._conferir_juiz`). `tests/test_juiz.py`: 11 testes. **Rodei o arquivo duas vezes:** na 1ª, `test_corpo_do_pedido_do_openai_juiz` falhou ("vieram 5 critérios; eram 6") porque alguém editava `_texto_comum.py` e o teste naquela hora; na 2ª, depois da edição, os 11 passaram. Essas mudanças **não estão no commit** (`git status`: `_texto_comum.py`, `_imagem_por_referencia.py`, `test_juiz.py`, `test_expressao.py` modificados).

**Bloqueador**
- **B1 · Nível CRÍTICO sem time vermelho.** A SPEC se declara CRÍTICA ("decide o que segue sem o fundador olhar; gasta dinheiro a cada tentativa"), e o PROTOCOLO §2 exige testes + juiz + **time vermelho** + aviso ao fundador antes de ligar. Não há registro de time vermelho para esta entrega (a SPEC não cita, e o ESTADO só fala do time vermelho do núcleo). Conserto: rodar um time vermelho cego focado em `aprovar_sozinho`, reserva e pior caso, juiz simulado e o laço de refação, e registrar os achados na SPEC.

**Falta para 90+**
1. **[TEXTO + commit]** A SPEC descreve 5 critérios. O código (ainda sem commit) tem 6: o critério dos **dentes** (`CRITERIO_QC_DENTES`) e a exceção "Os DENTES são a exceção" no aviso (`_texto_comum.py:500–520`), e o critério dos dentes também sai quando não há personagem. Descrever no item 6, dizer que nasceu do retorno do fundador (tarefa marcada [x] em `TAREFAS-DO-AMANDUS.md`, linha 75) e que **nunca rodou com chamada real**. Fazer o commit com os testes verdes.
2. **[TEXTO]** Conferência, último parágrafo do "Olho do Claude": diz que o limiar 7 fica 💭 "até o fundador comparar (tarefa em Preciso de você)". A tarefa já foi respondida ("as provas estão boas e no caminho"; dentes). Atualizar: o fundador não calibrou o limiar nem autorizou `aprovar_sozinho`, só aprovou a direção.
3. **[TEXTO]** J11: declarar a amostra (3 olhadas do juiz IA, 1 do rosto, 1 tomada, 1 personagem) e que "o olho do Claude" é do construtor, não um olhar independente. O "≈ 7" é 💭. Somar o gasto total das duas provas (0,1976 + 0,0875 = US$ 0,2851, dentro do teto de 0,40).
4. **[TEXTO]** J12 aponta "capturas em `e2e-fotos5`", pasta que não existe no repositório nem em `dados/`. Dar o caminho absoluto ou dizer que as capturas não foram guardadas.
5. **[CÓDIGO, pequeno]** `aprovar_sozinho` deixa um quadro seguir para o vídeo pago com limiares não calibrados (0,363 💭 do rosto; 7 💭 da IA). A ajuda do campo (`recipes.py:756–758`) não avisa isso. Acrescentar: "a nota mínima ainda não foi calibrada com você; use só para teste até lá". Opcional: recusar `aprovar_sozinho` com `juiz=rosto` sozinho até o D3.
6. **[TEXTO]** J7: o teste confere o rótulo por `_upstream_evidence` da etapa de vídeo, não o `worst_evidence` do resumo. Ou citar assim, ou **[CÓDIGO]** acrescentar uma linha conferindo `worst_evidence(summarize(...))`.
7. **[TEXTO]** Riscos: a reserva por olhada (US$ 0,385) é cerca de 13× o custo real (0,028–0,032). Com `max_tentativas` alto e várias tomadas rodando juntas, a reserva pode bater no teto e recusar trabalho sem precisar. Declarar.

---

## Tabela-resumo

| SPEC | Nota anterior | Nota agora | Veredito | Bloqueador | Consertos que faltam (T = texto, C = código, P = prova, F = fundador) |
|---|---|---|---|---|---|
| 005 Voz e idiomas | 88 | **87** | reprovada | — | 3 T · 1 C (teste V7) · 1 F |
| 006 Transcrição e legendas | 84 | **85** | reprovada | — | 2–3 T · 1–2 C (E10; E4 opcional) · 1 F |
| 007 Roteiro e criar do zero | 83 | **84** | reprovada | — | 2 T · 1–2 C (Z9 ou texto; Z10) · 1 P paga ≤ US$ 0,20 |
| 008 Juiz automático (1º) | — | **78** | reprovada | B1: CRÍTICO sem time vermelho | 5 T · 1–2 C · commit |
| 014 Câmeras e som | 76 | **80** | reprovada | — | 3 T · 1 C (F9) · 2 P grátis · 1 F |
| 015 Criar por referência | 82 | **84** | reprovada | — | 4 T · 1 P paga ≤ US$ 0,15 · 1 C opcional |

Leitura geral: as respostas aos pareceres anteriores são, no geral, verdade no código (conferi cada teste e cada trecho citado). O que segura as notas são **texto que ficou para trás do código** (014, 015, 008), **aceites "a fazer" que o motor já cumpre mas sem teste** (005 V7, 007 Z10), uma **trava de dinheiro prometida que não existe** (007 Z9) e o **processo CRÍTICO incompleto** (008). Quase tudo é barato: só 007 e 015 pedem uma prova paga pequena.
