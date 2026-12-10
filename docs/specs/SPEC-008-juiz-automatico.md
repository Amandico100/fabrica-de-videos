# SPEC-008 · Juiz automático do quadro-chave

**Estado:** implementada; time vermelho 3 feito em 2026-12-10 (8 achados, consertados com teste; ver "Time vermelho") · limiares não calibrados com o fundador · "seguir sem me esperar" recusado para vídeo pago (`JUIZ_LIBERADO_PARA_SEGUIR_SOZINHO = False`, `fabrica/engine.py`) · **aprovada no sexto julgamento (2026-12-10), nota 91, por juiz novo** (4º: 87; 5º: 89; pareceres em `docs/specs/pareceres/`); aprovar a SPEC não liga o "seguir sem me esperar" com vídeo pago · **Aberta em:** 2026-12-10 · **Nível:** CRÍTICO (decide o que segue sem o fundador olhar; gasta dinheiro a cada tentativa)

Orçamento das provas reais: escrito **até US$ 0,40** (era para o J11); o gasto real das três provas pagas foi 🧮 **US$ 0,4681**, e o orçamento passa a ser esse valor (ver "Orçamento: desvio registrado", na Conferência). Tudo pelo motor, com a trava de gasto valendo. Próxima prova paga desta SPEC: só com teto novo combinado com o fundador antes.

**Aprovar esta SPEC NÃO libera trocar `JUIZ_LIBERADO_PARA_SEGUIR_SOZINHO` para verdadeiro.** Essa troca é ligar o nível CRÍTICO e exige, antes: calibrar a nota mínima com o fundador (gabarito dele) e avisá-lo, com a decisão dele registrada em `TAREFAS-DO-AMANDUS.md`. O comentário da constante no código aponta esta SPEC, mas a SPEC aprovada sozinha não basta.

## Resultado para o fundador

Hoje eu olho cada quadro-chave antes do vídeo. Com o juiz ligado, a fábrica olha primeiro: se o quadro não presta, ela refaz sozinha, dizendo ao modelo o que estava errado ("boca fechada; no original está aberta"), até o limite de tentativas. Quando o quadro chega até mim, já vem com **nota, mínimo exigido, motivo e tentativa**. Se eu ligar "seguir sem me esperar quando o juiz aprovar", o quadro aprovado só segue sozinho para o vídeo quando a etapa de vídeo é **grátis ou de teste**. Com vídeo **pago**, a fábrica **recusa** o trabalho já ao criar (e de novo antes de chamar o vídeo), com mensagem dizendo o que fazer, enquanto `JUIZ_LIBERADO_PARA_SEGUIR_SOZINHO = False` (`fabrica/engine.py`). É isso que um dia vai permitir fazer muitos vídeos de uma vez, mas ainda não está ligado. Quadro reprovado sempre para e espera por mim. **Hoje é só para teste:** a nota mínima (7 da IA, 0,363 do rosto) ainda não foi calibrada comigo, e a ajuda do campo (painel e linha de comando) avisa isso desde 2026-12-10.

Três juízes, escolhidos no campo **"Quem confere o quadro-chave antes de você"**:

| Valor | O que faz | Custo |
|---|---|---|
| `nenhum` (padrão) | nada muda: eu olho cada quadro | — |
| `rosto` | mede, nesta máquina, se o rosto do quadro é o do rosto-mestre do personagem (YuNet + SFace, `image.face_similarity`) | grátis |
| `ia` | um modelo com visão (`judge.vision`, escolhido no catálogo) olha o quadro ORIGINAL da tomada, as imagens do personagem e das referências e o quadro NOVO, e dá nota de 0 a 10 por critério | pago (centavos por olhada) |
| `rosto+ia` | primeiro o grátis; o pago só é chamado se o rosto passou | grátis + pago |

## O que entra

1. **Receita `modelar`** (`fabrica/recipes.py`): parâmetros `juiz`, `limiar_rosto` (0–1; padrão o do catálogo, 0,363), `limiar_ia` (0–10; padrão 7), `max_tentativas` (1–5; padrão 3) e `aprovar_sozinho` (padrão não). Com juiz, cada tomada ganha `tNNN/conferir-rosto` e/ou `tNNN/conferir-ia`, que conferem `tNNN/quadro-chave` pelo laço "conferir e refazer" da SPEC-004. O vídeo da tomada depende das conferências.
2. **Portão humano muda de lugar:** com juiz, o portão sai do quadro-chave e vai para a **última** conferência (`portao_humano` nos parâmetros dela). Assim o juiz olha antes e eu aprovo já vendo a nota. `aprovar_sozinho` desliga esse portão. Esgotadas as tentativas, vale o que o laço já faz: para na conferência com "aprovar a melhor / pedir correção / desistir". Pedido de correção humano zera o contador e **mantém** o portão planejado (antes desligava; agora só desliga o portão ligado por esgotamento).
3. **Motivo vai para a tentativa seguinte** (`engine._retorno_do_conferente`): na refação automática, o motivo, a nota e até 5 defeitos da ÚLTIMA reprovação entram no pedido do quadro (pelo mesmo caminho do pedido de correção, `ctx.note`). Com recorte de expressão, o pedido ganha a frase `EXPRESSAO_CORRECAO` (`_imagem_por_referencia.py`): boca, olhos e sobrancelhas copiados do recorte do original; **os dentes nunca** (mudança feita depois da prova `job_ced28a89fc61`, ainda não provada com chamada paga). Substitui a cada rodada, nunca acumula, teto de 500 caracteres; só para conferência que pede (`devolver_motivo`), então a `ficha` não muda. O texto repassado fica gravado na tentativa (`base_custo.retorno_do_conferente`).
4. **Contador:** só reprovação gasta rodada (antes, aprovação também contava; com duas conferências na mesma etapa isso dobrava a conta). Para uma conferência só, o comportamento é o mesmo.
5. **"Aprovar todos"** passa a aprovar a conferência que o juiz aprovou (é o portão do quadro); conferência reprovada e portão de texto continuam fora.
6. **Juiz por IA no modo quadro-chave** (`providers/_texto_comum.py`, `JuizComum`, `tarefa = "quadro_chave"`): imagens na ordem ORIGINAL, PERSONAGEM n, REFERÊNCIA n, QUADRO NOVO; **6 critérios** (`CRITERIOS_QUADRO_CHAVE`): mesma pessoa do personagem (rosto, cabelo, traços); pose e enquadramento do original; boca, expressão e olhar do original; **dentes naturais e bonitos, que não copiam os da pessoa do original** (`CRITERIO_QC_DENTES`; boca fechada = nota 10); o pedido foi feito (roupa/cenário/objeto/instrução); defeitos (mãos, dentes, texto, borrões, membros a mais). Critério sem o que conferir sai da lista: sem personagem saem "mesma pessoa" e "dentes"; sem referência nem instrução sai "pedido feito". O aviso ao juiz (`AVISO_QUADRO_CHAVE`) diz que o que já é assim no original não é defeito, que **cabelo, traços do rosto e corpo são do PERSONAGEM** (cabelo diferente do original não é defeito e não se pede para imitar o do original) e que **os dentes são a exceção**: a abertura da boca copia o original, mas os dentes em si são os do personagem, bonitos e naturais. O critério dos dentes e as duas regras nasceram do retorno do fundador em 2026-12-10 (tarefa marcada [x] em `TAREFAS-DO-AMANDUS.md`). Motivo e defeitos em português, como correção. Quem aprova é o código (`decidir_parecer`, time vermelho 3, V2): a nota que decide é a **menor** entre a média das notas por critério, as notas dos critérios críticos ("mesma pessoa" e "dentes") e a nota geral do modelo (a geral só pode baixar a decisão, nunca subir); além disso, **nenhum critério pode ficar abaixo do piso** = nota mínima menos 2 (`FOLGA_DO_PISO`; com mínimo 7, piso 5): critério abaixo do piso reprova o quadro e o motivo diz qual; aprova se ela for ≥ limiar. Critério crítico abaixo do limiar reprova mesmo com média alta, e o motivo diz qual. A nota geral livre do modelo fica gravada como `nota_modelo` e **entra na decisão**: quando ela é a menor das três, é ela que vale. O juiz passou a devolver `veredito` ao motor.
7. **Catálogo:** `openai-juiz-quadro` (provedor `openai-juiz`, gpt-5.6-sol, esforço baixo, saída até 4.000 tokens — `esforco` e `saida_maxima` lidos da linha do catálogo) e `simulado-juiz` (bancada, nota de mentira determinística).
8. **Dinheiro:** o juiz `ia` é `metered` e `externo` como qualquer provedor: reserva e teto de gasto no motor; fonte `referencia` recusada antes de chamar. `POST /api/trabalhos/estimar` devolve `total_usd` = **pior caso** (cada quadro e cada olhada do juiz × `max_tentativas`), `minimo_usd` (tudo de primeira) e `pior_caso` em palavras. Imagem que ainda não existe é contada no maior tamanho enviado (1024×1024). Juiz por IA sem modelo escolhido: erro claro ao criar e ao estimar.
9. **Painel:** em "Novo trabalho", seção "Juiz automático" (campos da receita; o modelo do juiz e a nota mínima só aparecem com juiz IA; tentativas e "seguir sem me esperar" só com juiz). No custo, "Pior caso." com o texto da API e o mínimo. No cartão de cada tomada: "Aprovado pelo juiz" / "Reprovado pelo juiz", nota, mínimo, tentativa, motivo, defeitos e, se o juiz for simulado, "Juiz simulado: ninguém olhou a imagem de verdade". O botão "Aprovar quadro" aprova a conferência.
10. **Linha de comando:** `fabrica modelar ... --juiz rosto|ia|rosto+ia --provedor-juiz <id> --limiar-ia --limiar-rosto --max-tentativas --aprovar-sozinho`.

## O que fica de fora

- Juiz no vídeo pronto (quadros do vídeo gerado): espera haver modelo de vídeo.
- Juiz por IA como campeão (sem escolha explícita): nenhum juiz pago vira padrão sem prova maior.
- Calibrar o limiar 7 do juiz IA e o 0,363 do rosto com gabarito do fundador (o D3 da SPEC-004 vale para o rosto).
- "Aprovar a melhor" com `rosto+ia` compara notas de escalas diferentes (0–1 do rosto e 0–10 da IA) gravadas na mesma etapa; na prática escolhe uma que passou no rosto. Fica registrado, não resolvido.

## Critérios de aceitação

| # | Prova | Como se confere |
|---|---|---|
| J1 | Plano certo para cada valor de `juiz`; sem juiz, plano igual ao de antes | `tests/test_juiz.py::test_plano_com_cada_valor_de_juiz` |
| J2 | Erro claro: `rosto` sem rosto-mestre; `aprovar_sozinho` sem juiz; juiz IA sem modelo; valor inválido | `test_erros_claros_ao_criar` |
| J3 | Reprova → refaz com o motivo da última reprovação (sem acumular, ≤ 500 caracteres) → aprova → para no portão humano; "aprovar todos" aprova esse portão | `test_reprova_refaz_com_o_motivo_e_aprova` |
| J4 | Esgota → para na conferência, vídeo não roda, fica fora do "aprovar todos"; correção humana zera o contador | `test_esgota_e_para_na_conferencia` |
| J5 | `aprovar_sozinho` segue sem portão só quando aprovado; correção humana mantém o portão planejado | `test_aprovar_sozinho_segue_sem_portao_quando_aprovado`, `test_correcao_humana_mantem_o_portao_planejado`, J4 |
| J6 | `rosto+ia`: o pago não é chamado se o rosto reprovou | `test_rosto_mais_ia_so_chama_o_pago_se_o_rosto_passou` |
| J7 | Juiz simulado deixa o resultado "simulado"; juiz real não muda o rótulo — na etapa de vídeo e no **resumo do trabalho** | `test_juiz_simulado_contamina_como_simulado` (rótulo herdado pela etapa de vídeo, `_upstream_evidence`) + `tests/test_parecer3.py::test_j7_juiz_simulado_deixa_o_resumo_do_trabalho_simulado` (`worst_evidence(summarize(...))`, com quadro e vídeo falsos de rótulo generativo) |
| J8 | Juiz pago recusado com fonte `referencia`, sem chamada; estimativa avisa | `test_juiz_pago_recusado_com_fonte_referencia` |
| J9 | Estimativa pelo pior caso (tentativas × (quadro + juiz)), mínimo e frase | `test_estimativa_pelo_pior_caso` |
| J10 | Pedido do `openai-juiz`: imagens na ordem certa, cada rótulo seguido da imagem, critérios no texto, esforço e saída do catálogo, veredito devolvido | `test_corpo_do_pedido_do_openai_juiz` |
| J11 | Prova real paga, pelo motor, ≤ US$ 0,40: uma tomada com `juiz=rosto` e outra com `juiz=ia`; nota, motivo, tentativas, tempo e custo de cada etapa; o olho do Claude concorda ou não com o juiz | Conferência abaixo + `dados/insumos/prova6/juiz.jpg` |
| J12 | Painel: campos legíveis, custo com pior caso, nota no cartão; `npm run build`; passo novo no passeio | capturas `15-formulario-juiz.png`, `16-juiz-no-quadro.png`, `20-cartao-juiz.png` e `21-secao-juiz.png` em `dados/insumos/e2e-fotos5/` (copiadas em 2026-12-10 da pasta temporária da sessão onde o passeio as gravou); passo "juiz-no-quadro" em `web/e2e/fluxo.mjs` |

## Riscos

- **Juiz que erra para cima** deixa passar quadro ruim com `aprovar_sozinho`. Por isso o padrão é parar no portão, e a prova J11 compara o juiz com o olho.
- **Custo cresce com as tentativas**: até `max_tentativas` × (quadro + juiz). A estimativa mostra o pior caso; a trava de gasto para no teto.
- **A reserva do juiz é alta** (pior caso de duas tentativas de formato com a saída dobrada): numa falha sem uso informado, fica a reserva no banco (erra para cima).
- **Reserva ~11 a 14× o custo real pode recusar trabalho sem precisar:** cada olhada reserva US$ 0,385 antes de chamar, e o custo calculado nas provas foi de US$ 0,028 a 0,035 (🧮, 5 olhadas). Com `max_tentativas` alto e várias tomadas ou versões rodando juntas, a soma das reservas pode bater no teto geral e o motor recusar uma chamada que caberia. Não corrigido.
- **`aprovar_sozinho` com limiar não calibrado:** se um dia ele puder liberar vídeo pago, um quadro aprovado pelo juiz seguirá para o vídeo sem ninguém olhar, e a nota mínima (7 da IA, 0,363 do rosto) é 💭. A ajuda do campo avisa. Desde o time vermelho 3 (V1), a fábrica **recusa** seguir sem portão (`engine.motivo_para_nao_seguir_sozinho`, ao criar e antes de chamar o vídeo) quando: o vídeo é pago e `JUIZ_LIBERADO_PARA_SEGUIR_SOZINHO = False` (só pode virar verdadeiro depois da calibração com o fundador e da decisão dele registrada; aprovar a SPEC não basta); o juiz é de teste e o vídeo não é; o juiz é só `rosto` e o vídeo é pago; ou a nota mínima está abaixo do padrão.
- **Nota do rosto em perfil** é menos confiável (risco da SPEC-004); rosto pequeno sai "não medido" e vai para o fundador.

## Conferência (2026-12-10)

**Aviso antes de ler as notas abaixo:** todas as provas pagas desta seção (6,8 / 6,6 / 7,6 / 6,6 → 7,4) foram decididas pela **nota geral do modelo**, porque rodaram **antes** de `decidir_parecer` (`fabrica/providers/_texto_comum.py`, conserto V2 do time vermelho 3). **Nenhuma regra calculada pelo código rodou ainda numa chamada paga** — nem a do primeiro conserto (só média e críticos, já substituída), nem a **regra em vigor** (mínimo entre média, críticos e nota geral do modelo, mais o piso por critério). Recalculando à mão (🧮) as provas que têm todas as notas por critério gravadas, pelas duas:

| Prova | Notas por critério | Média | Críticos | Nota pelo 1º conserto (substituído) | 1º conserto × a que valeu | Regra em vigor (🧮) |
|---|---|---|---|---|---|---|
| `job_8bad3cf31bd4`, tentativa 1 | pessoa 8,2; pose 7,4; boca 4,8; defeitos 7,3 (antes do critério dos dentes) | 6,9 | pessoa 8,2 | **6,9** | reprovada × reprovada (6,8): igual | **6,8** (a nota geral é a menor) e boca 4,8 abaixo do piso 5 → **reprovada** |
| `job_ced28a89fc61`, tentativa 1 | pessoa 8,8; pose 7,2; boca 4,2; dentes 7,4; defeitos 8,2 | 7,2 | pessoa 8,8; dentes 7,4 | **7,2** | **aprovada** × reprovada (6,6): **diferente**; pelo 1º conserto não haveria refação | **6,6** (a nota geral é a menor) e boca 4,2 abaixo do piso 5 → **reprovada**, com refação, como aconteceu |
| `job_ced28a89fc61`, tentativa 2 | pessoa 8,5; pose 7,5; boca 6,5; dentes 7,0; defeitos 7,5 | 7,4 | pessoa 8,5; dentes 7,0 | **7,0** | aprovada no limite × aprovada (7,4) | **7,0** (dentes é o menor) e nenhum critério abaixo do piso → **aprovada no limite** |

A tentativa 2 do `job_8bad3cf31bd4` e a prova `job_2ac0aa419cab` não têm todas as notas por critério anotadas nesta SPEC, então não foram recalculadas. Conclusão honesta: com a regra do conserto V2 como saiu primeiro (só média e críticos), a prova do laço (`job_ced28a89fc61`) teria aprovado de primeira um quadro com boca 4,2. Por isso ela foi substituída; pela regra em vigor as três decisões recalculadas coincidem com as que valeram.

**Correção no mesmo dia (2026-12-10, depois desta tabela):** esse resultado mostrou que a média sozinha era frouxa demais. `decidir_parecer` foi endurecida: a nota geral do modelo entra no mínimo (só pode baixar) e nenhum critério pode ficar abaixo do piso (mínimo − 2). Recalculando (🧮) com a regra em vigor: `job_8bad3cf31bd4` tentativa 1 → reprovada (6,8; boca 4,8 abaixo do piso 5); `job_ced28a89fc61` tentativa 1 → **reprovada** (6,6; boca 4,2 abaixo do piso); tentativa 2 → aprovada no limite (7,0). Ou seja, as decisões voltam a ser as que valeram nas provas. Testes: `tests/test_vermelho3.py::test_v2_a_nota_geral_do_modelo_so_pode_baixar` e `::test_criterio_muito_abaixo_do_minimo_reprova_mesmo_com_media_boa`. A folga de 2 pontos é 💭 (não calibrada), como a nota mínima. A regra em vigor **ainda não rodou numa chamada paga** (a conta da OpenAI ficou sem crédito em 2026-12-10).

**Prova real (J11), pelo motor e pela linha de comando** (`fabrica modelar src_262264050c71 --tomadas 0 --personagem chr_05007785aa28 --provedor-quadro openai-quadro --provedor simulado --juiz ... --max-tentativas 2`). Mesma fonte, tomada e personagem (Lia, só o rosto-mestre, porque a ficha não está aprovada) do `job_a76f21330b39`. Nenhum vídeo aprovado. Montagem: `dados/insumos/prova6/juiz.jpg` (original | rosto-mestre | quadro novo, uma linha por tentativa, com a nota).

| Trabalho | Etapa | Tentativa | Tempo 📊 | Custo 🧮 | Resultado |
|---|---|---|---|---|---|
| `job_efd68cf200a9` (`juiz=rosto`) | quadro-chave (openai-quadro) | 1 | 15,3 s | US$ 0,0468 | — |
| | conferir-rosto (YuNet + SFace, local) | 1 | 2,4 s | US$ 0 | nota 0,883, mínimo 0,363 → **aprovado**; parou no portão humano |
| `job_8bad3cf31bd4` (`juiz=ia`) | quadro-chave | 1 | 18,6 s | US$ 0,0468 | — |
| | conferir-ia (openai-juiz-quadro: gpt-5.6-sol, esforço baixo) | 1 | 8,1 s | US$ 0,0292 | nota 6,8, mínimo 7 → reprovado → refeito |
| | quadro-chave (com o motivo repassado) | 2 | 16,4 s | US$ 0,0473 | — |
| | conferir-ia | 2 | 7,3 s | US$ 0,0275 | nota 6,6 → reprovado → **esgotou, parou na conferência** ("aprovar a melhor / corrigir / desistir") |

🧮 Custos calculados pelo uso que a OpenAI informou × tabela (não é o extrato; conferir no extrato). Juiz: 2.548 tokens de entrada (3 imagens + texto), 548 e 493 de saída. **Total da prova: US$ 0,1976** (teto US$ 0,40). A reserva por olhada do juiz foi US$ 0,385 (pior caso) e foi trocada pelo calculado.

O que o juiz IA escreveu (tentativa 1): "A identidade do personagem foi preservada, mas a atuação facial não acompanha o original: boca, olhos e expressão mudaram de forma evidente." Por critério: pessoa 8,2; pose e enquadramento 7,4; boca/expressão/olhar 4,8; defeitos 7,3 (o critério "pedido feito" saiu, porque não havia referência nem instrução). Defeitos: boca arredondada e aberta (no original, dentes quase cerrados); olhos menos arregalados; expressão relaxada; cabelo diferente; cabeça um pouco menor; dentes pouco definidos; dedos com contorno artificial; textos do fundo espelhados. Tentativa 2: nota 6,6, boca/expressão de novo 4,8 ("boca contraída; no original mais aberta e horizontal"). O motivo foi repassado ao gerador (gravado em `base_custo.retorno_do_conferente` da tentativa 2, cortado em 500 caracteres), mas **o gerador não corrigiu a expressão**: é o defeito conhecido do `openai-quadro` (copia a expressão do rosto-mestre).

Olho do Claude: **concordo com o juiz do rosto** (é a Lia: sardas, argolas, cabelo; mesma pose e camiseta; ele não vê que a câmera ficou um pouco mais perto). **Concordo em parte com o juiz IA:** identidade e pose certas; a expressão de fato não é a do original (olhos menos arregalados). Mas ele contou como defeito o texto espelhado do fundo, que já vem espelhado no vídeo original, e para mim os dois quadros são usáveis (≈ 7). Depois da prova, a instrução do juiz passou a dizer que o que já é assim no original não é defeito — **essa mudança não foi conferida com chamada real**. O limiar 7 segue 💭: em 2026-12-10 o fundador viu `prova6` e `prova7` e disse que "estão boas, no caminho" e que os dentes precisam ficar bonitos por padrão. Isso aprovou a **direção**; ele **não** calibrou a nota mínima nem autorizou ligar "seguir sem me esperar".

**Amostra do J11 (declarada):** 2 trabalhos, 1 tomada cada, 1 personagem (Lia, só o rosto-mestre): **3 olhadas do juiz IA** (6,8; 6,6; e 7,6 na prova do recorte, abaixo) e **1 do juiz do rosto** (0,883). "O olho do Claude" é o do **construtor** que fez a SPEC, não um olhar independente; o "≈ 7" dele é 💭. 🧮 Gasto das duas provas do J11: 0,1976 + 0,0875 = **US$ 0,2851** (teto 0,40).

Critérios:

| # | Situação |
|---|---|
| J1–J10 | **Cumpridos** por `tests/test_juiz.py` (11 testes, sem rede; o juiz independente rodou o arquivo em 2026-12-10: 11 de 11 depois da edição do 6º critério). J7 também por `tests/test_parecer3.py::test_j7_juiz_simulado_deixa_o_resumo_do_trabalho_simulado` (verde em 2026-12-10) |
| J11 | **Cumprido** com 2 trabalhos de 1 tomada (3 olhadas do juiz IA, 1 do rosto, 1 personagem); amostra pequena, não calibra limiar; o olho que comparou é o do construtor |
| J12 | **Cumprido:** `npm run build` ok; passeio pelo navegador passou com 19 passos (os 17 de antes + "formulario-juiz" e "juiz-no-quadro", com juiz simulado e chaves vazias); capturas olhadas e três textos corrigidos (opções cortadas na caixa, "pior caso" aparecendo com custo zero, juiz simulado rotulado como "pago"; agora também "Refazendo o quadro sozinho, com este motivo") |
| `rosto+ia` | **Feito** (teste J6); não provado com chamada real |

**Achado no caminho:** a refação automática sobe a versão do trabalho, e o painel mostra "versão 2 · 1 correção(ões)" mesmo sem pedido humano. Não corrigido (texto do painel a ajustar).

### Atualização de 2026-12-10 (depois da primeira prova): recorte de expressão

- **O que mudou:** antes do quadro-chave, uma etapa local e gratuita recorta o rosto do quadro original (`image.face_crop`, detector YuNet) e o gerador recebe esse recorte como "referência de expressão"; as fotos do personagem passam a dar só a identidade. Na refação por reprovação, o pedido manda copiar boca e olhos do recorte.
- 📊 **Prova:** `job_2ac0aa419cab` (mesma fonte, tomada e personagem do `job_8bad3cf31bd4`) passou no juiz por IA na 1ª tentativa com **7,6** (antes: 6,8 e 6,6, mínimo 7). Por critério: mesma pessoa 8,5; pose e enquadramento 8,4; **boca, expressão e olhar 6,2** (segue o mais fraco: boca mais arredondada, dentes de cima à mostra onde o original mostra os de baixo). Parado no portão, sem aprovar. Ver `dados/insumos/prova7/expressao.jpg`.
- 🧮 **Custo da prova:** US$ 0,0875 (quadro 0,0559 + juiz 0,0316; uso informado × tabela, não é o extrato).
- **Limites:** é uma amostra só (a melhora pode ter parte de sorte do modelo); em plano médio o recorte ocupa quase a largura toda do quadro; os dentes do quadro novo repetiram o espaço entre os dentes da atriz original (traço vazando do original). O fundador respondeu em 2026-12-10: os dentes precisam ficar bonitos e naturais por padrão — daí o 6º critério e a regra dos dentes (abaixo).

### Prova paga do laço com o 6º critério (2026-12-10): `job_ced28a89fc61`

Mesma fonte, tomada 0 e personagem (Lia, rosto-mestre); `juiz=ia`, `max_tentativas` 2, portão do quadro ligado. **Primeira vez que o laço reprovar-e-refazer rodou com gerador pago e terminou aprovado**, decidido pela nota do modelo (regra antiga; pela regra em vigor as duas decisões seriam as mesmas, ver o aviso e a correção no início da Conferência). 1 tomada (amostra mínima).

| Etapa | Tentativa | Tempo 📊 | Custo 🧮 | Resultado |
|---|---|---|---|---|
| quadro-chave (openai-quadro) | 1 | 20,0 s | US$ 0,0564 | — |
| conferir-ia (gpt-5.6-sol) | 1 | 9,7 s | US$ 0,0342 | nota **6,6**, mínimo 7 → reprovado (pessoa 8,8; pose 7,2; boca/expressão 4,2; **dentes 7,4**; defeitos 8,2) → refeito sozinho |
| quadro-chave | 2 | 20,6 s | US$ 0,0571 | — |
| conferir-ia | 2 | 9,4 s | US$ 0,0353 | nota **7,4** → **aprovado** (pessoa 8,5; pose 7,5; boca/expressão 6,5; **dentes 7,0**: "linha escura marcada entre os incisivos centrais"; defeitos 7,5); parou no portão humano |

🧮 **Total: US$ 0,183** (uso informado × tabela; não é o extrato). Somando as três provas pagas desta SPEC: 0,2851 + 0,183 = **US$ 0,4681**, acima dos US$ 0,40 do orçamento escrito no topo (que era para o J11); tudo passou pela trava do teto geral.

**Orçamento: desvio registrado.** Antes desta 3ª prova o coordenador avisou o fundador no chat ("prova paga pequena… teto de US$ 0,30"), e o fundador já tinha liberado o uso do crédito das chaves sob o teto geral de US$ 5 (`TAREFAS-DO-AMANDUS.md`, "Confirmar o uso das chaves que já existem no AutoBrokers"). O erro foi de registro: o orçamento escrito na SPEC (US$ 0,40) não foi atualizado antes da prova. Agora está atualizado no topo para o gasto real (US$ 0,4681), e a próxima prova paga desta SPEC só roda com teto novo combinado antes.

O critério "pedido feito" saiu da lista (não havia referência nem instrução), então foram 5 notas, não 6.

**O que esta prova mostra e o que não mostra:** o laço funciona com gerador pago (reprova, repassa o motivo, refaz, aprova), com a regra antiga de decisão (nota do modelo). Os dentes **pioraram** na refação (7,4 → 7,0) e voltou a linha escura entre os incisivos. Na 2ª olhada o juiz ainda pediu para "ampliar os cachos laterais para manter a silhueta do ORIGINAL", que é justamente o que a regra "cabelo é do PERSONAGEM" proíbe (não ficou registrado se essa regra já estava no aviso nesta rodada). **Depois desta prova** a frase de correção deixou de mandar copiar os dentes do original — **não provado com chamada paga**.

## Time vermelho

O PROTOCOLO §2 exige, para CRÍTICO, testes + juiz + **time vermelho** + aviso ao fundador antes de ligar.

Feito em 2026-12-10 por agente independente, só leitura (`docs/specs/pareceres/2026-12-10-time-vermelho-3.md`): 8 achados (V1 a V8), todos consertados com teste em `tests/test_vermelho3.py` (seção "Consertos" no fim do relatório; 44 casos passando, contando os parametrizados). Depois dos consertos, a suíte inteira deu 512 passaram e 1 pulado, no commit `11ee85e`. **O endurecimento da regra do juiz veio depois desse commit** (nota geral do modelo dentro do mínimo; piso por critério de 2 pontos; dois testes novos, `test_v2_a_nota_geral_do_modelo_so_pode_baixar` e `test_criterio_muito_abaixo_do_minimo_reprova_mesmo_com_media_boa`): ele não faz parte do `11ee85e` nem daquela contagem de 512; entrou no commit `34c6fe2`. Nesse commit, `ruff` passou e a suíte inteira (536 coletados) deu 534 passaram, 1 pulado e **1 falhou** (`test_estimativa_generica_da_ficha_conta_as_refacoes`, defeito dos padrões do projeto, sem relação com o juiz); a falha foi consertada e só os dois arquivos afetados rodaram de novo (30 passaram) — a suíte inteira não foi repetida depois do conserto. Achados que tocam esta SPEC:

- **V1 (alto):** seguir sem humano com juiz simulado ou limiar 0 liberava vídeo pago. Conserto: `engine.motivo_para_nao_seguir_sozinho`, conferido ao criar o trabalho e antes de chamar o vídeo.
- **V2 (médio):** a nota geral livre do modelo decidia. Conserto: `decidir_parecer`, mínimo entre a média, os críticos "mesma pessoa" e "dentes" e a nota geral do modelo, mais o piso por critério (mínimo − 2), acrescentado no mesmo dia.
- **`limiar_rosto = 0` que sumia** (virava o padrão sem aviso). Conserto: `limiar_pedido` em `providers/base.py`.
- Testes: `tests/test_vermelho3.py::test_v1_*`, `test_v2_*`, `test_limiar_zero_explicito_nao_some`.
- **Não furou:** o laço além de `max_tentativas`, a cobrança dupla, a estimativa abaixo do pior caso e o motivo do juiz voltando para o juiz.

O que ainda falta para **ligar** o CRÍTICO (trocar `JUIZ_LIBERADO_PARA_SEGUIR_SOZINHO` para verdadeiro): calibrar a nota mínima com o fundador e a decisão dele registrada (ver o topo). Até lá, `aprovar_sozinho` só segue sozinho com vídeo grátis ou de teste.

## Resposta ao terceiro parecer (2026-12-10)

Nota recebida: **78/100**, com 1 bloqueador.

| Item do parecer | O que foi feito |
|---|---|
| B1. Nível CRÍTICO sem time vermelho | **Resolvido.** Time vermelho 3 feito em 2026-12-10 por agente independente (`docs/specs/pareceres/2026-12-10-time-vermelho-3.md`); 8 achados consertados com teste (`tests/test_vermelho3.py`). Ver a seção "Time vermelho". O quarto parecer confirmou que o bloqueador caiu |
| 1. SPEC descrevia 5 critérios; código tem 6 (dentes) | Item 6 de "O que entra" descreve os 6 critérios, a exceção dos dentes e a regra "cabelo é do PERSONAGEM", com a origem (retorno do fundador, tarefa [x]). O 6º critério **já rodou com chamada real** depois do parecer (`job_ced28a89fc61`, nota dos dentes 7,4 e 7,0). O commit fica com o coordenador |
| 2. Limiar 💭 "até o fundador comparar": a tarefa já foi respondida | Atualizado: o fundador aprovou a direção ("boas, no caminho"; dentes bonitos por padrão), **não** calibrou a nota mínima nem autorizou `aprovar_sozinho` |
| 3. J11 sem amostra declarada; "olho do Claude" | Amostra escrita (3 olhadas IA, 1 do rosto, 1 tomada, 1 personagem); o olho é do construtor, o "≈ 7" é 💭; gasto das duas provas somado (US$ 0,2851) |
| 4. J12 citava `e2e-fotos5`, que não existe no repositório | A pasta existia só na pasta temporária da sessão (`C:\Users\amand\AppData\Local\Temp\claude\s\012498168256\scratchpad\e2e-fotos5`, 22 capturas de 2026-12-10). Copiada para `dados/insumos/e2e-fotos5/` (fora do git) e citada pelo nome de cada captura do juiz |
| 5. Ajuda de `aprovar_sozinho` não avisava do limiar não calibrado | Código: a ajuda do campo no painel (`fabrica/recipes.py`), a ajuda da API (`params_help`) e a da linha de comando (`--aprovar-sozinho`, `fabrica/cli.py`) dizem que a nota mínima ainda não foi calibrada e que é só para teste. Teste `tests/test_parecer3.py::test_ajuda_de_aprovar_sozinho_avisa_que_a_nota_nao_foi_calibrada`. A recusa de `aprovar_sozinho` com `juiz=rosto` e vídeo pago **foi feita** depois, no conserto V1 do time vermelho 3 (`fabrica/engine.py`, ramo "o juiz 'rosto' só compara o rosto … não libera um vídeo pago") |
| 6. J7 conferia `_upstream_evidence`, não o resumo | Teste novo confere `worst_evidence(summarize(...))`: juiz generativo → resumo generativo; juiz simulado → resumo simulado. J7 cita os dois testes como são |
| 7. Reserva ~13× o custo real | Escrito em Riscos (~11 a 14× nas 5 olhadas medidas): pode recusar trabalho sem precisar. Não corrigido |
| (novo) Prova paga `job_ced28a89fc61` | Registrada com amostra (1 tomada), custos 🧮 e o que não prova; a frase de correção sem copiar dentes **não foi provada** com chamada paga |

## Resposta ao quarto parecer (2026-12-10)

Nota recebida: **87/100**, reprovada sem bloqueador (B1 caiu no fato), com 7 itens de texto.

| Item do parecer | O que mudou |
|---|---|
| 1. Cabeçalho dizia "NÃO aprovada: falta o time vermelho" | Cabeçalho reescrito: time vermelho 3 feito (8 achados, consertados com teste), limiares não calibrados, "seguir sem me esperar" recusado para vídeo pago pela constante |
| 2. Seção "Time vermelho" dizia que nenhum foi feito | Seção trocada pela redação do parecer (V1, V2, `limiar_rosto = 0`, testes, o que não furou), com a suíte de 512 passaram / 1 pulado no commit `11ee85e`. Na tabela do 3º parecer, B1 = **Resolvido** |
| 3. Resultado dizia que o quadro aprovado "segue direto para o vídeo" | Corrigido: só segue sozinho com vídeo grátis ou de teste; com vídeo pago a fábrica recusa ao criar e antes de chamar o vídeo, enquanto a constante for falsa |
| 4. Resposta ao item 5 dizia que a recusa com `juiz=rosto` não foi feita | Corrigido: foi feita no conserto V1 (`engine.py`, ramo do juiz 'rosto' com vídeo pago) |
| 5. Provas decididas pela nota do modelo | Aviso no início da Conferência: todas as provas pagas vieram antes de `decidir_parecer`; nenhuma regra calculada rodou paga. Tabela recalculada (🧮): `job_ced28a89fc61` tentativa 2 daria 7,0 (aprovada no limite), como o parecer diz. **Achado a mais:** pelo 1º conserto (só média e críticos) a tentativa 1 do mesmo trabalho daria 7,2 (aprovada, sem refação); por isso a regra foi endurecida, e pela **regra em vigor** ela é reprovada (6,6, boca abaixo do piso). A tabela da Conferência mostra as duas colunas (5º parecer, item 2) |
| 6. Orçamento passou do teto escrito | Escrito: o coordenador avisou o fundador no chat antes da 3ª prova (teto de US$ 0,30) e o fundador já tinha liberado o crédito das chaves sob o teto geral de US$ 5; o orçamento da SPEC não foi atualizado antes (desvio de registro). Topo atualizado para o gasto real (US$ 0,4681); próxima prova só com teto novo combinado |
| 7. Aprovar a SPEC não libera a constante | Escrito no topo, em Riscos e em "Time vermelho": trocar `JUIZ_LIBERADO_PARA_SEGUIR_SOZINHO` para verdadeiro exige calibrar a nota mínima com o fundador e a decisão dele registrada em `TAREFAS-DO-AMANDUS.md` |

## Resposta ao quinto e ao sexto parecer (2026-12-10)

| Pedido | O que foi feito |
|---|---|
| 5º, item 1: a nota geral do modelo não é "só para consulta" | Item 6 de "O que entra" e docstring de `JuizComum` corrigidos: a nota geral entra no mínimo e decide quando é a menor |
| 5º, item 2: "regra nova" era a do primeiro conserto | Tabela da Conferência com as duas colunas (1º conserto, substituído × regra em vigor), recalculadas 🧮: 6,8 reprovada; 6,6 reprovada; 7,0 aprovada no limite |
| 5º, item 3: suíte de 512 atribuída ao endurecimento | "Time vermelho" separa o `11ee85e` (512 passaram) do endurecimento, que está no `34c6fe2` |
| 6º, item 1: "suíte inteira verde de novo" dizia mais do que aconteceu | Frase trocada pelo que aconteceu: 534 passaram, 1 pulado, 1 falhou; conserto; só os dois arquivos afetados rodaram de novo |
| 6º, item 2: cabeçalho com estado velho | Cabeçalho atualizado: aprovada no sexto julgamento, nota 91 |
| 6º, item 3: faltava esta tabela | Esta tabela |
| 6º, item 4: dois textos velhos no código | Comentário do veredito em `_texto_comum.py` completado (mínimo entre média, críticos e nota geral; piso por critério) e mensagem do motor trocada de "SPEC-008 em revisão" para "falta calibrar a nota mínima com você" |

**O que continua valendo depois da aprovação:** `JUIZ_LIBERADO_PARA_SEGUIR_SOZINHO = False`. Ligar exige (1) calibrar a nota mínima com o fundador e (2) a regra em vigor rodar ao menos uma vez numa chamada paga, com o resultado anotado aqui.
