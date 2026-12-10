# SPEC-008 · Juiz automático do quadro-chave

**Estado:** implementada, **NÃO aprovada**: falta o time vermelho exigido pelo nível CRÍTICO (agendado para depois da ficha completa; ver "Time vermelho") · limiares não calibrados com o fundador · **Aberta em:** 2026-12-10 · **Nível:** CRÍTICO (decide o que segue sem o fundador olhar; gasta dinheiro a cada tentativa)

Orçamento da prova real: **até US$ 0,40**, pelo motor (trava de gasto valendo).

## Resultado para o fundador

Hoje eu olho cada quadro-chave antes do vídeo. Com o juiz ligado, a fábrica olha primeiro: se o quadro não presta, ela refaz sozinha, dizendo ao modelo o que estava errado ("boca fechada; no original está aberta"), até o limite de tentativas. Quando o quadro chega até mim, já vem com **nota, mínimo exigido, motivo e tentativa**. Se eu ligar "seguir sem me esperar quando o juiz aprovar", o quadro aprovado segue direto para o vídeo — é isso que permite fazer muitos vídeos de uma vez. Quadro reprovado sempre para e espera por mim. **Hoje isso é só para teste:** a nota mínima (7 da IA, 0,363 do rosto) ainda não foi calibrada comigo, e a ajuda do campo (painel e linha de comando) avisa isso desde 2026-12-10.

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
6. **Juiz por IA no modo quadro-chave** (`providers/_texto_comum.py`, `JuizComum`, `tarefa = "quadro_chave"`): imagens na ordem ORIGINAL, PERSONAGEM n, REFERÊNCIA n, QUADRO NOVO; **6 critérios** (`CRITERIOS_QUADRO_CHAVE`): mesma pessoa do personagem (rosto, cabelo, traços); pose e enquadramento do original; boca, expressão e olhar do original; **dentes naturais e bonitos, que não copiam os da pessoa do original** (`CRITERIO_QC_DENTES`; boca fechada = nota 10); o pedido foi feito (roupa/cenário/objeto/instrução); defeitos (mãos, dentes, texto, borrões, membros a mais). Critério sem o que conferir sai da lista: sem personagem saem "mesma pessoa" e "dentes"; sem referência nem instrução sai "pedido feito". O aviso ao juiz (`AVISO_QUADRO_CHAVE`) diz que o que já é assim no original não é defeito, que **cabelo, traços do rosto e corpo são do PERSONAGEM** (cabelo diferente do original não é defeito e não se pede para imitar o do original) e que **os dentes são a exceção**: a abertura da boca copia o original, mas os dentes em si são os do personagem, bonitos e naturais. O critério dos dentes e as duas regras nasceram do retorno do fundador em 2026-12-10 (tarefa marcada [x] em `TAREFAS-DO-AMANDUS.md`). Motivo e defeitos em português, como correção. Quem aprova é o código (`decidir_parecer`, time vermelho 3, V2): a nota que decide é a **menor** entre a média das notas por critério e as notas dos critérios críticos ("mesma pessoa" e "dentes"); aprova se ela for ≥ limiar. Critério crítico abaixo do limiar reprova mesmo com média alta, e o motivo diz qual. A nota geral livre do modelo fica gravada como `nota_modelo`, só para consulta. O juiz passou a devolver `veredito` ao motor.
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
- **`aprovar_sozinho` com limiar não calibrado:** com ele ligado, um quadro aprovado pelo juiz segue para o vídeo (pago) sem ninguém olhar, e a nota mínima (7 da IA, 0,363 do rosto) é 💭. A ajuda do campo avisa. Desde o time vermelho 3 (V1), a fábrica **recusa** seguir sem portão (`engine.motivo_para_nao_seguir_sozinho`, ao criar e antes de chamar o vídeo) quando: o vídeo é pago e a SPEC ainda não foi aprovada (`JUIZ_LIBERADO_PARA_SEGUIR_SOZINHO = False`); o juiz é de teste e o vídeo não é; o juiz é só `rosto` e o vídeo é pago; ou a nota mínima está abaixo do padrão.
- **Nota do rosto em perfil** é menos confiável (risco da SPEC-004); rosto pequeno sai "não medido" e vai para o fundador.

## Conferência (2026-12-10)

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

Mesma fonte, tomada 0 e personagem (Lia, rosto-mestre); `juiz=ia`, `max_tentativas` 2, portão do quadro ligado. **Primeira vez que o laço reprovar-e-refazer rodou com gerador pago e terminou aprovado.** 1 tomada (amostra mínima).

| Etapa | Tentativa | Tempo 📊 | Custo 🧮 | Resultado |
|---|---|---|---|---|
| quadro-chave (openai-quadro) | 1 | 20,0 s | US$ 0,0564 | — |
| conferir-ia (gpt-5.6-sol) | 1 | 9,7 s | US$ 0,0342 | nota **6,6**, mínimo 7 → reprovado (pessoa 8,8; pose 7,2; boca/expressão 4,2; **dentes 7,4**; defeitos 8,2) → refeito sozinho |
| quadro-chave | 2 | 20,6 s | US$ 0,0571 | — |
| conferir-ia | 2 | 9,4 s | US$ 0,0353 | nota **7,4** → **aprovado** (pessoa 8,5; pose 7,5; boca/expressão 6,5; **dentes 7,0**: "linha escura marcada entre os incisivos centrais"; defeitos 7,5); parou no portão humano |

🧮 **Total: US$ 0,183** (uso informado × tabela; não é o extrato). Somando as três provas pagas desta SPEC: 0,2851 + 0,183 = **US$ 0,4681**, acima dos US$ 0,40 do orçamento escrito no topo (que era para o J11); tudo passou pela trava do teto geral. O critério "pedido feito" saiu da lista (não havia referência nem instrução), então foram 5 notas, não 6.

**O que esta prova mostra e o que não mostra:** o laço funciona com gerador pago (reprova, repassa o motivo, refaz, aprova). Os dentes **pioraram** na refação (7,4 → 7,0) e voltou a linha escura entre os incisivos. Na 2ª olhada o juiz ainda pediu para "ampliar os cachos laterais para manter a silhueta do ORIGINAL", que é justamente o que a regra "cabelo é do PERSONAGEM" proíbe (não ficou registrado se essa regra já estava no aviso nesta rodada). **Depois desta prova** a frase de correção deixou de mandar copiar os dentes do original — **não provado com chamada paga**.

## Time vermelho (bloqueador do nível CRÍTICO)

O PROTOCOLO §2 exige, para CRÍTICO, testes + juiz + **time vermelho** + aviso ao fundador antes de ligar. **Nenhum time vermelho foi feito para esta entrega** (o que existe é o do núcleo do motor, anterior ao juiz). O time vermelho desta SPEC está **agendado para depois da ficha completa** (SPEC-004), focado em `aprovar_sozinho`, reserva e pior caso, juiz simulado e o laço de refação. **Até lá a SPEC-008 NÃO está aprovada**, e `aprovar_sozinho` não deve ser ligado em trabalho de verdade.

## Resposta ao terceiro parecer (2026-12-10)

Nota recebida: **78/100**, com 1 bloqueador.

| Item do parecer | O que foi feito |
|---|---|
| B1. Nível CRÍTICO sem time vermelho | **Aberto.** Seção nova "Time vermelho": nenhum foi feito para esta entrega; está agendado para depois da ficha completa; **até lá a SPEC não está aprovada**. Nada foi inventado |
| 1. SPEC descrevia 5 critérios; código tem 6 (dentes) | Item 6 de "O que entra" descreve os 6 critérios, a exceção dos dentes e a regra "cabelo é do PERSONAGEM", com a origem (retorno do fundador, tarefa [x]). O 6º critério **já rodou com chamada real** depois do parecer (`job_ced28a89fc61`, nota dos dentes 7,4 e 7,0). O commit fica com o coordenador |
| 2. Limiar 💭 "até o fundador comparar": a tarefa já foi respondida | Atualizado: o fundador aprovou a direção ("boas, no caminho"; dentes bonitos por padrão), **não** calibrou a nota mínima nem autorizou `aprovar_sozinho` |
| 3. J11 sem amostra declarada; "olho do Claude" | Amostra escrita (3 olhadas IA, 1 do rosto, 1 tomada, 1 personagem); o olho é do construtor, o "≈ 7" é 💭; gasto das duas provas somado (US$ 0,2851) |
| 4. J12 citava `e2e-fotos5`, que não existe no repositório | A pasta existia só na pasta temporária da sessão (`C:\Users\amand\AppData\Local\Temp\claude\s\012498168256\scratchpad\e2e-fotos5`, 22 capturas de 2026-12-10). Copiada para `dados/insumos/e2e-fotos5/` (fora do git) e citada pelo nome de cada captura do juiz |
| 5. Ajuda de `aprovar_sozinho` não avisava do limiar não calibrado | Código: a ajuda do campo no painel (`fabrica/recipes.py`), a ajuda da API (`params_help`) e a da linha de comando (`--aprovar-sozinho`, `fabrica/cli.py`) dizem que a nota mínima ainda não foi calibrada e que é só para teste. Teste `tests/test_parecer3.py::test_ajuda_de_aprovar_sozinho_avisa_que_a_nota_nao_foi_calibrada`. A recusa opcional de `aprovar_sozinho` com `juiz=rosto` **não** foi feita |
| 6. J7 conferia `_upstream_evidence`, não o resumo | Teste novo confere `worst_evidence(summarize(...))`: juiz generativo → resumo generativo; juiz simulado → resumo simulado. J7 cita os dois testes como são |
| 7. Reserva ~13× o custo real | Escrito em Riscos (~11 a 14× nas 5 olhadas medidas): pode recusar trabalho sem precisar. Não corrigido |
| (novo) Prova paga `job_ced28a89fc61` | Registrada com amostra (1 tomada), custos 🧮 e o que não prova; a frase de correção sem copiar dentes **não foi provada** com chamada paga |
