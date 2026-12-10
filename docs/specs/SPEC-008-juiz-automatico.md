# SPEC-008 · Juiz automático do quadro-chave

**Estado:** implementada (ver Conferência) · **Aberta em:** 2026-12-10 · **Nível:** CRÍTICO (decide o que segue sem o fundador olhar; gasta dinheiro a cada tentativa)

Orçamento da prova real: **até US$ 0,40**, pelo motor (trava de gasto valendo).

## Resultado para o fundador

Hoje eu olho cada quadro-chave antes do vídeo. Com o juiz ligado, a fábrica olha primeiro: se o quadro não presta, ela refaz sozinha, dizendo ao modelo o que estava errado ("boca fechada; no original está aberta"), até o limite de tentativas. Quando o quadro chega até mim, já vem com **nota, mínimo exigido, motivo e tentativa**. Se eu ligar "seguir sem me esperar quando o juiz aprovar", o quadro aprovado segue direto para o vídeo — é isso que permite fazer muitos vídeos de uma vez. Quadro reprovado sempre para e espera por mim.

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
3. **Motivo vai para a tentativa seguinte** (`engine._retorno_do_conferente`): na refação automática, o motivo, a nota e até 5 defeitos da ÚLTIMA reprovação entram no pedido do quadro (pelo mesmo caminho do pedido de correção, `ctx.note`). Substitui a cada rodada, nunca acumula, teto de 500 caracteres; só para conferência que pede (`devolver_motivo`), então a `ficha` não muda. O texto repassado fica gravado na tentativa (`base_custo.retorno_do_conferente`).
4. **Contador:** só reprovação gasta rodada (antes, aprovação também contava; com duas conferências na mesma etapa isso dobrava a conta). Para uma conferência só, o comportamento é o mesmo.
5. **"Aprovar todos"** passa a aprovar a conferência que o juiz aprovou (é o portão do quadro); conferência reprovada e portão de texto continuam fora.
6. **Juiz por IA no modo quadro-chave** (`providers/_texto_comum.py`, `JuizComum`, `tarefa = "quadro_chave"`): imagens na ordem ORIGINAL, PERSONAGEM n, REFERÊNCIA n, QUADRO NOVO; critérios: mesma pessoa do personagem; pose e enquadramento do original; boca, expressão e olhar do original; o pedido foi feito (roupa/cenário/objeto/instrução); defeitos (mãos, dentes, texto, borrões, membros a mais). Critério sem o que conferir (sem personagem; sem pedido) sai da lista. Motivo e defeitos em português, como correção. Quem aprova é o código (nota ≥ limiar). O juiz passou a devolver `veredito` ao motor.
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
| J7 | Juiz simulado deixa o resultado "simulado"; juiz real não muda o rótulo | `test_juiz_simulado_contamina_como_simulado` |
| J8 | Juiz pago recusado com fonte `referencia`, sem chamada; estimativa avisa | `test_juiz_pago_recusado_com_fonte_referencia` |
| J9 | Estimativa pelo pior caso (tentativas × (quadro + juiz)), mínimo e frase | `test_estimativa_pelo_pior_caso` |
| J10 | Pedido do `openai-juiz`: imagens na ordem certa, cada rótulo seguido da imagem, critérios no texto, esforço e saída do catálogo, veredito devolvido | `test_corpo_do_pedido_do_openai_juiz` |
| J11 | Prova real paga, pelo motor, ≤ US$ 0,40: uma tomada com `juiz=rosto` e outra com `juiz=ia`; nota, motivo, tentativas, tempo e custo de cada etapa; o olho do Claude concorda ou não com o juiz | Conferência abaixo + `dados/insumos/prova6/juiz.jpg` |
| J12 | Painel: campos legíveis, custo com pior caso, nota no cartão; `npm run build`; passo novo no passeio | capturas em `e2e-fotos5`, passo "juiz-no-quadro" em `web/e2e/fluxo.mjs` |

## Riscos

- **Juiz que erra para cima** deixa passar quadro ruim com `aprovar_sozinho`. Por isso o padrão é parar no portão, e a prova J11 compara o juiz com o olho.
- **Custo cresce com as tentativas**: até `max_tentativas` × (quadro + juiz). A estimativa mostra o pior caso; a trava de gasto para no teto.
- **A reserva do juiz é alta** (pior caso de duas tentativas de formato com a saída dobrada): numa falha sem uso informado, fica a reserva no banco (erra para cima).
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

Olho do Claude: **concordo com o juiz do rosto** (é a Lia: sardas, argolas, cabelo; mesma pose e camiseta; ele não vê que a câmera ficou um pouco mais perto). **Concordo em parte com o juiz IA:** identidade e pose certas; a expressão de fato não é a do original (olhos menos arregalados). Mas ele contou como defeito o texto espelhado do fundo, que já vem espelhado no vídeo original, e para mim os dois quadros são usáveis (≈ 7). Depois da prova, a instrução do juiz passou a dizer que o que já é assim no original não é defeito — **essa mudança não foi conferida com chamada real**. Com isso, o limiar 7 fica 💭 até o fundador comparar algumas rodadas (tarefa em "Preciso de você").

Critérios:

| # | Situação |
|---|---|
| J1–J10 | **Cumpridos** por `tests/test_juiz.py` (11 testes, sem rede) |
| J11 | **Cumprido** com 2 trabalhos de 1 tomada; uma prova só não calibra limiar |
| J12 | **Cumprido:** `npm run build` ok; passeio pelo navegador passou com 19 passos (os 17 de antes + "formulario-juiz" e "juiz-no-quadro", com juiz simulado e chaves vazias); capturas olhadas e três textos corrigidos (opções cortadas na caixa, "pior caso" aparecendo com custo zero, juiz simulado rotulado como "pago"; agora também "Refazendo o quadro sozinho, com este motivo") |
| `rosto+ia` | **Feito** (teste J6); não provado com chamada real |

**Achado no caminho:** a refação automática sobe a versão do trabalho, e o painel mostra "versão 2 · 1 correção(ões)" mesmo sem pedido humano. Não corrigido (texto do painel a ajustar).

### Atualização de 2026-12-10 (depois da primeira prova): recorte de expressão

- **O que mudou:** antes do quadro-chave, uma etapa local e gratuita recorta o rosto do quadro original (`image.face_crop`, detector YuNet) e o gerador recebe esse recorte como "referência de expressão"; as fotos do personagem passam a dar só a identidade. Na refação por reprovação, o pedido manda copiar boca e olhos do recorte.
- 📊 **Prova:** `job_2ac0aa419cab` (mesma fonte, tomada e personagem do `job_8bad3cf31bd4`) passou no juiz por IA na 1ª tentativa com **7,6** (antes: 6,8 e 6,6, mínimo 7). Por critério: mesma pessoa 8,5; pose e enquadramento 8,4; **boca, expressão e olhar 6,2** (segue o mais fraco: boca mais arredondada, dentes de cima à mostra onde o original mostra os de baixo). Parado no portão, sem aprovar. Ver `dados/insumos/prova7/expressao.jpg`.
- 🧮 **Custo da prova:** US$ 0,0875 (quadro 0,0559 + juiz 0,0316; uso informado × tabela, não é o extrato).
- **Limites:** é uma amostra só (a melhora pode ter parte de sorte do modelo); em plano médio o recorte ocupa quase a largura toda do quadro; os dentes do quadro novo repetem o espaço entre os dentes da atriz original (traço de identidade vazando do original — a conferir com o fundador).
