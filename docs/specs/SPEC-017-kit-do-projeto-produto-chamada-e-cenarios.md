# SPEC-017 · Kit do projeto — primeira entrega: produto, chamada final, menções, cenário e roupa

**Estado:** **aprovada no quarto julgamento, nota 91/100, sem bloqueador** (juiz novo, 2026-12-10; parecer em `pareceres/2026-12-10-spec-017-quarto-julgamento.md`). Liberada para construir; os ajustes A1 a A12 desse parecer são obrigatórios na construção e o juiz da entrega cobra. 4ª versão — dividida, conserto único depois do 3º parecer (87/100, 2 bloqueadores) · **Aberta em:** 2026-12-10 · **Nível:** CRÍTICO (ver 4.1)
**Histórico:** 1ª versão 80/100 (4 bloqueadores) → 2ª versão 85/100 (3 bloqueadores) → 3ª versão (dividida) 87/100 (2 bloqueadores: gasto antes de reprovação certa; caminhos que pulam o kit) → esta 4ª versão. Antes da 3ª: pela regra do PROTOCOLO §3 ("reprovou duas vezes com bloqueador → para, troca a estratégia e registra") a SPEC foi **cortada em duas**, no corte recomendado pelo 2º juiz: esta é a **primeira entrega** (o que já dá vídeo com kit **sem nenhum gasto novo**); a segunda entrega está em `docs/specs/SPEC-018-kit-do-projeto-segunda-entrega.md` (rascunho, julgada depois, sozinha). Pareceres: `docs/specs/pareceres/2026-12-10-spec-017-primeiro-julgamento.md`, `…-time-vermelho.md`, `…-segundo-julgamento.md`, `…-terceiro-julgamento.md`.

**Respostas do dono (2026-12-10, tarde):** Q1, Q2 e Q3 — "sigo as suas recomendações"; Q4 — vídeo de terceiros liberado ("pode ser usado onde quiser, mas você decide"): a trava por projeto continua com três níveis e, **nesta instalação**, nasce no nível `servicos` (placa alugada + serviços de geração); ver §4.3(d) e "Perguntas para o fundador".

Orçamento: **US$ 0** na construção e nas provas (esta entrega não tem etapa paga nova; ver 4.9).
Depende de: SPEC-016 (padrões, fotografia, travas — **esta SPEC estende o mesmo mecanismo**), SPEC-004 (ficha versionada), SPEC-015 (biblioteca de referências), SPEC-007 (roteiro), SPEC-006/014 (legenda, acabamento), SPEC-010 (vídeo minerado entra como `referencia`).
Fica para a SPEC-018: voz do projeto relendo o texto trocado; troca do produto no quadro-chave e conferência do clipe por tomada; molde de mockup por IA e ficha do produto em ângulos; vistas laterais do cenário; 1 a 5 cenários e chamadas em rodízio; refazer as menções depois de rodar; telas do painel.
Fica fora das duas: postagem, mineração, desenho do painel.

---

## 1. Resultado

O fundador cadastra **uma vez por projeto** o produto (nome, @, endereço, cupom e a capa enviada por ele), **uma** chamada final (falada e escrita), **um** cenário padrão e a roupa padrão. A partir daí:

- **Todo vídeo novo com kit**, criado por **qualquer** caminho (painel, API, linha de comando, com ou sem "usar padrões", qualquer receita que entrega vídeo), grava no trabalho o kit inteiro que usou (produto e versão dos dados, chamada, cenário, roupa), ganha no fim uma **cartela** com a capa do produto e a chamada escrita, cobre a legenda antiga do original quando ela cita o produto de outra pessoa, e só é entregue depois de uma **conferência do arquivo entregue**: a fábrica transcreve de novo o vídeo pronto e lê os quadros; se sobrar nome de produto, marca, @, endereço, preço, cupom ou chamada do original, o vídeo para e espera o dono (aprovar mesmo assim exige motivo escrito). A chamada, o @, o endereço e o cupom **do próprio kit** não contam como sobra. **Nenhuma etapa paga roda antes de o dono confirmar as menções**; e, quando a fábrica já sabe que o vídeo vai reprovar (a fala original que fica cita o produto de outra pessoa), ela avisa quanto vai custar e só segue se o dono escolher seguir, com motivo — o padrão é cancelar sem gastar.
- **Na `criar`** (vídeo do zero), o roteiro termina com a chamada do kit, palavra por palavra, e não pode citar o que foi achado no vídeo de origem.
- **A fala do vídeo original não é trocada nesta entrega** (`fala.modo` = `original`): se o original fala o produto de outra pessoa, isso aparece **na confirmação, antes de gastar** (com o custo estimado), e a conferência final pega se o dono seguir mesmo assim. Trocar a fala com a voz do projeto e trocar o produto dentro da imagem chegam na SPEC-018.
- **Vídeo de terceiros** (direito `referencia`, que é como **todo vídeo minerado entra**, `docs/specs/SPEC-010-coleta-e-mineracao.md:19`): o dono liberou (Q4). Cada projeto tem uma trava com três níveis; **nesta instalação ela nasce em `servicos`**: o kit funciona em vídeo minerado como em vídeo próprio, e a `modelar` pode mandar a serviços de geração **só o trecho necessário** (a tomada recortada, o quadro), nunca o vídeo inteiro. Continua valendo sem exceção: vídeo de terceiros nunca entra no git e nunca é publicado como está. Vídeo de terceiros refeito **sem trocar a pessoa** (`acabar`, `legendar`, `narrar`, `traduzir`, `dublar`) sai marcado **"estudo — não publicar"** em qualquer nível da trava. Quem instalar a fábrica para um cliente pode fazer a trava nascer `placa_alugada` ou `fechado`; com ela **fechada**, roda só o caminho local — a receita `acabar` com kit (menções, legenda antiga coberta, cartela e conferência, tudo nesta máquina).

---

## 2. O que já medimos (estado de hoje, conferido no código em 2026-12-10)

Todos 📊 leitura do código com o comando ao lado, nesta data. Os dois juízes conferiram M1–M5, M7, M9–M11, M13, M17, M19, M21–M25 contra o código.

| # | Fato de hoje | Onde / comando |
|---|---|---|
| M1 | Padrões do projeto versionados, com fotografia por trabalho; nenhum campo de produto, chamada ou menções | `fabrica/padroes.py:69-127`; `grep -n "produto\|cta\|mencao" fabrica/padroes.py` → nada |
| M2 | Cenário do projeto é um só (`cenario.modo` + um `cenario.referencia_id`, ou as vistas `cenario:*` da ficha) | `fabrica/padroes.py:77-82`, `:572-620` |
| M3 | Os padrões já têm voz (`voz.provedor`, `voz.id`) | `fabrica/padroes.py:83-85` |
| M4 | 📊 21 testes da SPEC-016 | `grep -c "^def test_" tests/test_padroes_do_projeto.py` → 21 |
| M5 | Biblioteca aceita tipo `produto`, limite 30; `Referencia` sem versão nem meta | `fabrica/referencias.py:19-20`; `fabrica/db.py:341-353` |
| M6 | `Source.meta` e `Project.settings` já existem (não pedem coluna nova) | `fabrica/db.py:165`, `:103` |
| M7 | Na `modelar`, o vídeo novo mantém o som do original | `fabrica/recipes.py:452-461` |
| M8 | `legendar` = acabamento só com legenda (força câmeras e som desligados); `acabar` = câmeras + legenda + som num vídeo pronto, padrão os três ligados, sem IA de vídeo | `fabrica/recipes.py:913-916`, `:941-946` |
| M9 | `chamada_final` da `criar` só vai como desejo ao roteirista; a voz lê só as falas | `fabrica/recipes.py:1571`, `:1615`; `_texto_comum.py:410-411`, `:473-474` |
| M10 | Trava "não copiar o original": janela de 6 palavras recusa o roteiro | `fabrica/providers/_texto_comum.py:311`, `:318-326`, `:347-348` |
| M11 | Vídeo de terceiros: o motor recusa provedor externo e arquivo derivado de `referencia`; o direito `referencia` é "só estudo local, nunca publicar o derivado direto" | `fabrica/engine.py:462-469`, `:477-484`; `fabrica/procedencia.py:262-285`; `fabrica/db.py:66` |
| M12 | Todo provedor real de troca de pessoa manda o vídeo para fora (`hf_spaces`, `externo = True`); o único local é `simulado-troca` | `fabrica/providers/hf_spaces.py:126, 209, 327`; `catalogo/modelos.yaml:35-41`, `:71-90` |
| M13 | O detector de legenda queimada só acha **onde** há texto, não lê; achou a faixa em 19/19 vídeos; tarja só até 16% da altura | `fabrica/media/texto_queimado.py:54`; `catalogo/modelos.yaml:116-124`; `fabrica/media/legendas.py:157` |
| M14 | Ficha versionada: `ficha_da_versao`, `aprovar_ficha` | `fabrica/personagens.py:103`, `:500` |
| M17 | Vídeo entregue = primeiro de `DELIVERY_ORDER`, que põe `final/montar` antes de `final/voz` e não conhece cartela | `fabrica/recipes.py:505-511` |
| M18 | Lote de versões = N trabalhos com o mesmo `lote` | `fabrica/api.py:1222-1237` |
| M19 | Preços de tabela (💭): só citados para dizer que esta entrega não os usa | `catalogo/modelos.yaml:344`, `:432`, `:442` |
| M21 | Gasto acumulado ≈ US$ 1,21 calculado; teto US$ 5 | `ESTADO.md:148` |
| M22 | Ids de artefato vindos do cliente são recusados por lista fechada | `fabrica/api.py:1112-1114` |
| M23 | Aprovar não pede motivo em nenhum caminho; "aprovar todos" deixa de fora conferência e portão de texto | `fabrica/engine.py:1236`, `:1314-1325`, `:1328`, `:1350`; CLI `fabrica aprovar`/`aprovar-melhor` |
| M24 | A estimativa mede o enquadramento numa sessão própria antes do plano, porque o `rollback` final descartaria a medida | `fabrica/api.py:1468-1475`, `:1492` |
| M25 | **Caminhos de criação hoje:** o painel/API junta padrões em `padroes.preparar` com `usar=body.usar_padroes` (`api.py:519`, `:1154`; `usar=False` lê `(0, {})`, `padroes.py:545-566`); a CLI tem `--sem-padroes` (`cli.py:273`, `:281`); `modelar`, `legendar` e `criar` da CLI criam por `_criar_com_padroes` (`cli.py:264`, usado em `:522`, `:568`, `:974`); `acabar`, `narrar`, `traduzir` e `dublar` da CLI chamam `engine.create_job` direto (`cli.py:621`, `:694`, `:751`, `:830`); **todo caminho termina em `engine.create_job`**, que chama `recipe.plan` (`engine.py:88`) | `grep -n "engine.create_job\|_criar_com_padroes(\|sem_padroes\|usar_padroes" fabrica/cli.py fabrica/api.py` |
| M26 | Receitas registradas: `modelar`, `legendar`, `acabar`, `narrar`, `traduzir`, `dublar`, `rostos`, `ficha`, `criar`; `rostos` e `ficha` não entregam vídeo | `grep -n 'id="' fabrica/recipes.py` |
| M27 | A trava `referencia_nao_sai` diz "vídeo de terceiros (referência) nunca sai desta máquina" e o painel lista as travas; a estimativa avisa "a fábrica vai recusar" para todo modelo externo com fonte `referencia`; o medidor de enquadramento repete a recusa fora do motor | `fabrica/padroes.py:44`, `:754`; `fabrica/api.py:1598-1603`; `fabrica/services.py:182-188` |
| M28 | A CLI `fabrica acabar` recebe a fonte como argumento posicional (sem `--fonte` nem `-p`; o projeto vem da fonte) | `fabrica/cli.py:581-583` |
| M29 | Uma conferência do motor (`Task.confere`) reprovada refaz sozinha a etapa conferida até `max_tentativas`; esgotado, vira portão | `fabrica/engine.py:750-770` |
| M30 | Os testes nunca leem o `.env` (`env_file=None`) | `tests/conftest.py:15-16` |

---

## 3. Metas medíveis

**Definição AAA (uma frase):** um vídeo AAA da primeira entrega é aquele cujo **arquivo entregue** não tem nenhuma menção do original na fala, na legenda ou escrita nos quadros que a máquina consegue ler, tem a cartela e a chamada do projeto, e cujo trabalho grava o kit inteiro que usou — sem ter custado um centavo a mais que o mesmo vídeo sem kit.

**Régua de 100 (💭 pesos), ponto só contra prova:** zero menção no arquivo entregue e zero falso alarme com o próprio kit 35 · chamada e cartela certas 20 · retrato completo e trabalho antigo intocado 20 · terceiros: só o trecho necessário sai (nível `servicos`) e, com a trava fechada, só local e marcado "não publicar" 15 · custo zero e evidência 10.

| Meta | Número | Como se mede |
|---|---|---|
| Menções de regra achadas | 100% nos corpora fixos (≥ 30 escritas, ≥ 30 faladas digitadas); 0 em ≥ 100 frases neutras | K9, K10 |
| Falso alarme com o próprio kit | 0 achados para CTA, @, endereço, cupom, nome do kit | K11, K17 (vídeo limpo aprova) |
| Menções que sobram no arquivo entregue | 0 (transcrição nova + leitura de quadros) | K17 |
| Trabalho antigo intocado | 100% do bloco `kit` igual depois de mudar padrões e dados do produto | K7, K8 |
| Projeto sem kit | plano idêntico ao de hoje | K5 |
| Custo novo por vídeo | US$ 0: plano com kit tem as **mesmas** etapas pagas que sem kit | K4 |
| OCR local | ≥ 90% das palavras em quadros sintéticos | K29 (medição) |
| Corpus falado de verdade | ≥ 90% das menções achadas em ≥ 10 frases faladas e transcritas pelo whisper local | K30 (medição) |

**Custo que o kit acrescenta, contra a meta de R$ 2 por minuto:**

| Item | Por minuto de vídeo | % da meta |
|---|---|---|
| Transcrição da conferência (whisper local), leitura de texto (OCR local), cartela, regras de menção | US$ 0 (CPU desta máquina; 💭 tempo a medir — a transcrição atual leva ~44 s por minuto de vídeo, `ESTADO.md:104`) | 0% |
| **Total da primeira entrega** | **US$ 0** | **0%** |

O custo da voz relida e da troca no quadro-chave está na SPEC-018.

### Critérios de aceite

Arquivos de teste novos, separados por parte: `tests/test_kit_produto.py`, `tests/test_mencoes.py` (+ `tests/dados/mencoes_escritas.txt`, `mencoes_faladas.txt`, `frases_neutras.txt`), `tests/test_leitura_texto.py`, `tests/test_cartela.py`, `tests/test_kit_travas.py`, `tests/test_kit_padroes.py`, `tests/test_kit_roteiro.py`, `tests/test_kit_receitas.py`, `tests/test_kit_api.py`. Todos sem rede: OCR e whisper com dublê na borda, motor de verdade.

**Produto**

| # | Critério | Prova |
|---|---|---|
| K1 | Criar produto (nome ≤ 80, tipo `fisico`/`digital`, descrição ≤ 200, endereço ≤ 200, cupom ≤ 30, `pronuncia` ≤ 80, até 10 `apelidos` ≤ 40) com a capa enviada e a **declaração obrigatória** ("o produto é meu ou tenho direito de usar a marca e a imagem") → `produto:mestre` com evidência `externo` e declaração gravada na procedência; sem declaração → 400; campo acima do limite → 400 em português; imagem regravada como PNG (`_save_image`) | `test_kit_produto.py::test_k1_produto_com_declaracao_e_limites` |
| K1b | Capa enviada parecida (hash perceptual dHash, distância ≤ 6 de 64) com um **quadro inteiro** ou com um dos **10 recortes fixos** (grade 3×3 + centro) de um quadro de fonte `referencia` do projeto → aviso na resposta e marca `possivel_terceiro`; o dHash é calculado **na importação** de toda fonte `referencia` (1 quadro/s). Limite escrito: recorte livre (capa pequena num canto, girada) **não** é achado; a defesa principal é a declaração do K1 | `test_kit_produto.py::test_k1b_quadro_ou_recorte_de_terceiro` |
| K2 | **Dados do produto versionados:** `PATCH` cria `dados_versao` N+1 com histórico; capa nova cria `ficha_versao` N+1 sem apagar a anterior; `ficha_do_produto_da_versao(p, n)` devolve a da versão; versão inexistente = erro | `test_kit_produto.py::test_k2_dados_e_capa_versionados` |
| K2b | A regra de versão das imagens é a mesma função da ficha do personagem (`fabrica/versoes_ficha.py`); o P8 da SPEC-016 continua verde sem mudar uma linha | `test_padroes_do_projeto.py::test_p8_ficha_da_versao` + `test_kit_produto.py::test_k2b_mesma_regra` |
| K3 | Imagem da cartela: a **capa enviada** (`externo`) ou um mockup do **molde desenhado por código** (composição local: tentativa `montagem`, arquivo com origem `externo` herdada da capa, selo "montagem local da sua capa"); desfazendo a perspectiva, a capa volta com diferença média < 8 níveis de cinza; molde "livro com lombada" só com escolha explícita e aviso ("mostra um livro impresso que não existe") | `test_kit_produto.py::test_k3_mockup_por_codigo_com_pixels_da_capa` |
| K4 | **Nenhum gasto novo:** para toda receita que entrega vídeo (`modelar`, `criar`, `legendar`, `acabar`, `narrar`, `traduzir`, `dublar`), o plano com kit tem exatamente as mesmas etapas de provedor pago (e as mesmas estimativas) que o plano sem kit — só ganham a dependência de `mencoes/confirmar` (K14b); toda etapa nova do kit usa provedor local (`custo` `cpu-local` no catálogo) | `test_kit_receitas.py::test_k4_kit_nao_cria_etapa_paga` |

**Padrões e retrato**

| # | Critério | Prova |
|---|---|---|
| K5 | Precedência vídeo > projeto > fábrica com origem certa para produto, chamada, cenário e roupa. **"Projeto com kit"** = padrões em vigor com ao menos um de `produto.id`, `cta.falada`, `cta.escrita`, `mencoes.proibidas`, `perfil.arroba`; ou trabalho que peça `produto_id`. **Projeto sem kit = plano idêntico ao de hoje** para todas as receitas (nenhuma etapa `mencoes/*`, `final/cartela`, `final/conferir-mencoes`). "Ter kit" é lido dos padrões **em vigor** do projeto, qualquer que seja o valor de `usar_padroes`/`--sem-padroes` (K20b) | `test_kit_padroes.py::test_k5_precedencia_e_projeto_sem_kit` + P2 da SPEC-016 |
| K6 | **`fala.modo` = `original`** em todo projeto (novo e antigo); projeto antigo com `voz.provedor` salvo e sem kit → plano da `modelar` idêntico ao de hoje, sem `voz/falar`; `fala.modo = voz_do_projeto` nos padrões ou no pedido → recusado: "a troca da fala pela voz do projeto chega na SPEC-018" | `test_kit_padroes.py::test_k6_fala_original_e_voz_recusada` |
| K7 | **Kit inteiro no retrato, com versão:** versão dos padrões; produto (id, `ficha_versao`, `dados_versao`, artefatos e cópia de nome, `pronuncia`, `apelidos`, `endereco`, `cupom`, `preco_texto`); `perfil.arroba`; chamada **usada** (falada, escrita, `onde`, `cartela_s`); cenário **usado** (nome, artefatos); roupa usada; menções do projeto; `fala.modo`; nível da trava de terceiros; e a **lista de permitidos** derivada disso. Trabalho criado na v3 segue idêntico (parâmetros, entradas, `provider_override`, `padroes.kit`) depois de padrões v4 e dados do produto v2; `comparar` lista só o que mudou | `test_kit_padroes.py::test_k7_kit_inteiro_no_retrato` |
| K8 | `PATCH` do produto (cupom `PABLO10` → `PABLO20`) não muda trabalho criado: a cartela e a conferência dele usam `PABLO10` (as etapas leem só do retrato, nunca do banco) | `test_kit_padroes.py::test_k8_patch_do_produto_nao_muda_trabalho_criado` |

**Menções**

| # | Critério | Prova |
|---|---|---|
| K9 | Regras sobre texto escrito: corpus fixo (`mencoes_escritas.txt`, ≥ 30 frases: @ com ponto, domínio sem `http`, "link na bio", `R$ 47`, `47 reais`, `50% off`, cupom após "cupom/código/use" em qualquer caixa, "comenta EBOOK", "clica no link", "manda no direct", "me segue", "eu sou a Maiara", termos proibidos com acento/caixa diferentes) → 100% achados com tipo, trecho e tempo; **0 achados** em `frases_neutras.txt` (≥ 100 frases, com "a vida segue", "siga em frente", "segue abaixo", "eu sou a prova viva", "vitamina B12", "PS5", "4K", "S23", palavra comum a 1 letra de um termo proibido) | `test_mencoes.py::test_k9_regras_escritas_e_frases_neutras` |
| K10 | **Formas faladas** (frases **digitadas** como o whisper costuma escrever; a prova com fala de verdade é a medição K30): "me segue no arroba maiara ponto vitta", "maiara ponto com ponto br", "de quarenta e sete por dezenove e noventa", "cupom mai dez", "M, A, I, dez", "www ponto metodo maiara ponto com" → normalizadas para `@maiara.vitta`, `maiara.com.br`, `R$ 47`/`R$ 19,90`, `MAI10` antes das regras; 100% achados em `mencoes_faladas.txt` (≥ 30 frases) | `test_mencoes.py::test_k10_formas_faladas` |
| K11 | **Permitidos do kit:** com a chamada do kit "Comenta PABLO que eu te mando o ebook", `perfil.arroba` "@pablo", endereço "pablo.com.br" e cupom `PABLO10`, o texto "Comenta PABLO que eu te mando o ebook. Me segue no arroba pablo, cupom pablo dez, pablo ponto com ponto br" dá **zero** achados quando a lista de permitidos é passada e ≥ 4 achados sem ela (inclusive nas formas faladas normalizadas); um termo **confirmado** ou **proibido** é achado mesmo se aparecer dentro de um trecho permitido; salvar padrões com termo proibido dentro do próprio kit → recusado | `test_mencoes.py::test_k11_permitidos_do_kit` |
| K12 | Termo confirmado que também está no kit (nome, apelidos, chamada, cupom, endereço, @) é recusado na confirmação: "'EBOOK' também está no seu kit: escreva o termo completo do original (ex.: 'EBOOK da Maiara')" | `test_mencoes.py::test_k12_termo_que_colide_com_o_kit` |
| K13 | `criar` com kit: as regras rodam na transcrição da fonte (achados entram em `nao_mencionar`) e no roteiro devolvido (`fala`, `texto_de_tela`, `chamada_final`) **com a lista de permitidos**; menção do original → nova tentativa e depois erro claro; sem a chamada falada do kit na última cena → recusado; **roteiro com a chamada do kit na última cena e nenhuma menção do original → válido na 1ª tentativa** (contador de chamadas do roteirista dublê = 1); `chamada_final` gravada = escrita do kit; o campo `chamada_final` do pedido vira chamada de nível trabalho (falada = escrita = o texto) | `test_kit_roteiro.py::test_k13_roteiro_com_regras_permitidos_e_cta` |
| K14 | Confirmação: `mencoes/levantar` (local) para num portão de texto (fora do "aprovar todos"); no modo `sempre` (os 20 primeiros trabalhos do projeto, K18), para **mesmo com lista vazia**, mostrando a transcrição inteira e as tomadas com texto lido; `POST /api/trabalhos/{id}/mencoes {mencoes, aprovar, versao_base}`: a 2ª chamada igual (clique duplo) → 409; etapa `mencoes/confirmar` já rodada → 409 "refazer as menções chega na SPEC-018; por ora, crie o trabalho de novo"; num lote, uma confirmação vale para todas as versões; cada achado traz o lugar (`fala_original`, `fala_refeita`, `texto_na_imagem` da tomada N fora da faixa, `legenda_queimada`) | `test_kit_api.py::test_k14_confirmacao_das_mencoes` |
| K14b | **Nada pago antes da confirmação (BL1 do 3º parecer):** em projeto com kit, `kit.proteger_plano` (chamado por `engine.create_job` logo depois de `recipe.plan`, `engine.py:88`) acrescenta `"mencoes/confirmar"` ao `depends_on` de **toda** etapa cujo provedor resolvido é pago (`metered_ids()`) ou externo. Teste: `modelar` com quadro-chave e vídeo de provedores pagos dublê, fonte cuja transcrição dublê tem "comenta EBOOK"; `run_job` até parar no portão de `mencoes/levantar` → **contador de chamadas pagas = 0** e nenhuma reserva em `gastos`; o mesmo para `criar` com fonte (o roteirista espera) e `dublar` (tradutor e voz esperam). Guarda: tirar a dependência deixa o teste vermelho | `test_kit_receitas.py::test_k14b_nada_pago_antes_da_confirmacao` |
| K14c | **Reprovação certa avisa antes de gastar:** achado de alta confiança ou termo confirmado em `fala_original` (receita que mantém a fala: `modelar`, `acabar`, `legendar`) ou em `fala_refeita` a partir do texto original (`narrar` sem texto, `traduzir`, `dublar`) — nenhuma troca o texto nesta entrega — faz o portão mostrar: "a fala do vídeo original cita 'X' e não será trocada nesta entrega. A conferência final vai reprovar. Seguir gasta até US$ Y (estimativa das etapas pagas que faltam, mesmo cálculo de `/estimar`)". Aprovar sem `seguir_mesmo_assim {motivo}` é recusado em **todos** os caminhos de aprovar (mesma regra do K19: motor, API, CLI; fora do "aprovar todos"); o motivo e a estimativa vão para o retrato; a ação recomendada é **cancelar** (rota de desistir, sem gasto). Achado só em `texto_na_imagem` fora da faixa da legenda gera **aviso** com a mesma estimativa, **sem** exigir `seguir_mesmo_assim` (depende do modelo de troca). Teste: modo `quando_houver_achado`, transcrição com "comenta EBOOK" → para com o aviso e a estimativa; `approve_task` sem `seguir_mesmo_assim` → recusado e contador pago = 0; com motivo → segue e o motivo está no retrato; texto só na imagem → aviso, aprovação normal | `test_kit_receitas.py::test_k14c_reprovacao_certa_avisa_e_exige_escolha` |

**Leitura de texto e legenda antiga**

| # | Critério | Prova |
|---|---|---|
| K15 | **OCR fora da transação e com memória:** a leitura de texto (e o dHash, K1b) roda **na importação** de toda fonte; fonte antiga sem a medida é medida numa sessão própria gravada **antes** do plano (como `ensure_framing`); duas estimativas seguidas chamam o OCR **uma** vez (contador do dublê); nenhuma medição lenta roda depois da primeira escrita da criação (gancho que falha se rodar); grava `Source.meta["texto_na_imagem"] = {tomada: [{texto, caixa, t, faixa_legenda: sim/não}]}`; **no máximo 60 quadros por fonte** (1 por segundo até 60 s; acima disso, 60 quadros espaçados por igual), e o tempo de importação é medido junto do K29 | `test_leitura_texto.py::test_k15_medida_fora_da_transacao_e_em_memoria` |
| K16 | Legenda queimada do original com menção (lida pelo OCR na faixa achada pelo detector): faixa ≤ 16% → `legenda_existente=cobrir` forçado e gravado no retrato com o motivo; > 16% → aviso na criação e item na conferência | `test_kit_receitas.py::test_k16_legenda_antiga` |

**Entrega e conferência**

| # | Critério | Prova |
|---|---|---|
| K17 | **A conferência olha o arquivo entregue:** `final/conferir-mencoes` é o **último** elo e devolve o mesmo vídeo como saída; `DELIVERY_ORDER` passa a ser `("final/conferir-mencoes", "final/cartela", "final/som", "final/legendar", "final/cameras", "final/voz", "final/montar", "final/montar-cenas")` (a cartela entra **depois do som**: a trilha mede a duração no vídeo de partida, `recipes.py:638`, e não precisa saber da cartela; a cartela leva silêncio com 0,3 s de fade do som anterior); forma no motor: `confere` = elo anterior, `max_tentativas = 1` (reprovou = portão, sem refazer, M29), `gate_tipo="texto"`, portão ligado no modo `sempre` mesmo com a máquina aprovando; ela **transcreve de novo o vídeo entregue** (whisper local, dublê) e lê 1 quadro/s (OCR dublê), aplicando regras escritas e faladas, termos confirmados e proibidos, **com a lista de permitidos do retrato**. Para todas as combinações de legenda/câmeras/cartela/som e para **todas as receitas que entregam vídeo**: `delivered_key == "final/conferir-mencoes"` e a entrada dela é a saída do elo anterior. No OCR, a busca de permitidos usa o **texto juntado do quadro** (as linhas lidas, em ordem de leitura, unidas por espaço), não linha a linha. Casos: (a) **vídeo limpo com a chamada falada do kit, o @ do projeto e a cartela com endereço/cupom → aprova pela máquina**, com o dublê de OCR devolvendo a cartela **em linhas separadas** ("Comenta PABLO" / "que eu te mando o ebook"); (b) legenda desligada e fala original citando "Método Maiara" → reprova; (c) quadro com "@maiara.vitta" escrito → reprova com o tempo | `test_kit_receitas.py::test_k17_conferencia_do_entregue` |
| K18 | Modo de confirmação (resposta da Q1): nos **20 primeiros trabalhos de cada projeto** com kit, `sempre` — `mencoes/levantar` para mesmo vazio e a conferência **sempre** vira portão humano; a partir do 21º com conferência aprovada pelo dono, o projeto passa sozinho a `quando_houver_achado` (só para quando há achado ou a máquina reprova); a contagem e o modo usado ficam no retrato; o modo é decidido **na criação**, pela contagem daquele momento (vários criados juntos no 19º ficam todos em `sempre`, o lado seguro); cada versão de um lote conta como um trabalho; o dono pode voltar a `sempre` nos padrões; trabalhos rejeitados não contam | `test_kit_receitas.py::test_k18_vinte_primeiros_depois_automatico` |
| K19 | **Motivo obrigatório em toda rota de "aprovar mesmo assim"** da conferência reprovada: `engine.approve_task`, `engine.approve_best`, `engine.approve_all` (deixa de fora, `gate_tipo="texto"`), a rota de aprovar, a rota de "aprovar a melhor", `fabrica aprovar` e `fabrica aprovar-melhor` — sem motivo, recusa em português; com motivo, grava texto, quem (`painel`/`cli`/`motor`) e quando. Guarda: tirar a checagem de `approve_best` deixa o teste vermelho | `test_kit_travas.py::test_k19_motivo_no_motor` + `test_kit_api.py::test_k19_motivo_na_api_e_na_cli` |
| K20 | `mencoes.conferir` e `terceiros` são travas: recusadas em `PUT /padroes`; nenhuma receita tem parâmetro que desligue a conferência. A trava antiga `referencia_nao_sai` (`padroes.py:44`, frase "nunca sai desta máquina", falsa no nível `servicos`) **é substituída** por `terceiros`, cujo texto no painel sai do nível do projeto ("vídeo de terceiros: nível <x> neste projeto; nunca entra no git, nunca é publicado como está, só sai o trecho necessário"; no `fechado`: "não sai desta máquina"); o nome antigo continua recusado em `PUT /padroes` como sinônimo; nenhuma trava listada contém a frase antiga | `test_kit_api.py::test_k20_travas` |
| K20b | **Regra única dos caminhos de criação (BL2 do 3º parecer):** a proteção (menções, nada pago antes da confirmação, conferência do entregue, trava de terceiros) vem do **projeto ter kit em vigor**, não de usar padrões; ela é aplicada em `engine.create_job`, por onde todo caminho passa (M25). "Sem padrões" (`usar_padroes=false`, `--sem-padroes`) desliga só as **preferências** (personagem, roupa, cenário, juiz, chamada e cartela); a lista de permitidos continua vindo do kit em vigor (só evita falso alarme). Casos, num projeto com kit: (i) `POST /api/trabalhos` com `usar_padroes=false` (`modelar` e `acabar`); (ii) `fabrica acabar <fonte_id>`; (iii) `fabrica narrar <fonte_id>`, `fabrica traduzir …`, `fabrica dublar …`; (iv) `fabrica modelar … --sem-padroes`; (v) `engine.create_job` chamado direto. Em todos: o plano tem `mencoes/*`, toda etapa paga depende de `mencoes/confirmar` e termina em `final/conferir-mencoes`; com trava fechada e fonte `referencia`, recusa na criação; nos casos sem padrões, sem `final/cartela`. Os comandos `acabar`, `narrar`, `traduzir` e `dublar` da CLI passam a criar por `_criar_com_padroes` (`cli.py:264`), como `modelar`, `legendar` e `criar`. **Guarda:** o teste percorre o registro de receitas — cada uma tem de estar em `kit.RECEITAS_COM_VIDEO` (protegidas) ou em `kit.RECEITAS_SEM_VIDEO` (`rostos`, `ficha`: não entregam vídeo, ficam fora, dito aqui); receita nova sem classificação deixa o teste vermelho; tirar a chamada de `kit.proteger_plano` de `engine.create_job` deixa os cinco casos vermelhos | `test_kit_receitas.py::test_k20b_todos_os_caminhos_tem_protecao` + `test_kit_api.py::test_k20b_api_e_cli_sem_padroes` |
| K21 | Cartela: acrescenta `cta.cartela_s` (± 1 quadro) com a imagem **do retrato** e a chamada escrita, endereço, cupom e @; tentativa `montagem`, custo 0; modo "sobreposição" não muda a duração; texto ASS escapado (nome com `{\b1}` e quebra de linha não injeta nada no filtro) | `test_cartela.py::test_k21_cartela` |
| K22 | Evidência de cada imagem do produto = o pior entre as etapas que a produziram; simulado contamina ficha e vídeo; `GET /api/produtos/{id}` traz evidência e selo por imagem | `test_kit_api.py::test_k22_evidencia_e_selo` |

**Vídeo de terceiros**

| # | Critério | Prova |
|---|---|---|
| K23 | Trava **fechada** (nível escolhido por quem instala ou pelo dono): fonte `referencia` + plano com etapa de provedor externo → recusado **na criação** (não mais só na execução); etapas do kit são locais e seus arquivos ficam marcados `referencia=True` | `test_kit_travas.py::test_k23_terceiros_fechado` |
| K24 | Mensagem da recusa (fonte `referencia`, trava fechada, ex.: `modelar`): "este vídeo é de terceiros (entrou pela mineração ou como referência) e a trava deste projeto está fechada: ele não vai a nenhum serviço de fora. Para trocar a pessoa ou a voz, quem cuida da instalação libera a trava (`fabrica terceiros -p <projeto> --nivel servicos --confirmo \"…\"`). O que dá para fazer agora, só nesta máquina, é um **estudo, que não pode ser publicado**: `fabrica acabar <fonte_id>` (o projeto vem da própria fonte; ou "Acabar vídeo" no painel) com o kit do projeto: menções, legenda antiga coberta, cartela e conferência." O comando citado existe com essa forma (fonte posicional, M28) e roda o K26; o teste executa o comando que a mensagem imprime | `test_kit_travas.py::test_k24_mensagem_aponta_o_caminho_local` |
| K25 | Níveis da trava `terceiros` por projeto: `fechado` · `placa_alugada` (só provedor com `placa_alugada: true` no catálogo; hoje nenhum) · `servicos` (placa alugada + serviços de geração). **Nível de nascença** = `FABRICA_TERCEIROS_NIVEL_PADRAO` no `.env` da instalação; **sem a variável, `fechado`** (instalação de cliente nasce segura); nesta instalação a variável vale `servicos` (decisão do dono, Q4), e projeto antigo sem nível gravado lê o da instalação. Muda só por `POST /api/projetos/{slug}/terceiros {nivel, confirmacao}` / `fabrica terceiros -p … --nivel … --confirmo "…"`, gravando quem e quando; `PUT /padroes`, pedido e lote recusam o campo; motor e `procedencia.motivo_para_nao_enviar` usam a mesma função e o **mais restrito** entre o retrato e o atual | `test_kit_travas.py::test_k25_niveis_da_trava` |
| K25b | **Só sai o trecho necessário:** com nível `servicos` e fonte `referencia`, nenhuma etapa de provedor externo recebe o artefato do **vídeo inteiro** da fonte (só recortes de tomada, quadros e derivados); plano que mandaria a fonte inteira para fora é recusado na criação; os arquivos de terceiros continuam fora do git (`dados/` ignorado) e o entregue fica com procedência `referencia` (a SPEC de postagem recusa publicar derivado sem transformação) | `test_kit_travas.py::test_k25b_so_o_trecho_sai` |
| K26 | **Caminho local de terceiros existe (para quem fecha a trava):** fonte `referencia`, trava fechada, projeto com kit, receita `acabar` → plano só com etapas locais (`mencoes/transcrever`, `mencoes/levantar`, `mencoes/confirmar`, câmeras/legenda/som conforme o pedido, `final/cartela`, `final/conferir-mencoes`); rodado do começo ao fim com **todos os provedores externos do registro trocados por dublês que falham se chamados** (contador = 0); trilha e efeitos por IA (pagos e externos) recusados na criação para essa fonte; o vídeo entregue fica com procedência `referencia`. **Rótulo "estudo — não publicar" em qualquer nível da trava:** fonte `referencia` + receita que não troca a pessoa (`acabar`, `legendar`, `narrar`, `traduzir`, `dublar`) → painel/API mostram o rótulo também nos níveis `placa_alugada` e `servicos` (casos no teste: `acabar` fechado, `acabar` em `servicos`, `legendar` em `servicos`) | `test_kit_travas.py::test_k26_caminho_local_de_terceiros` |

**Entradas e banco**

| # | Critério | Prova |
|---|---|---|
| K27 | Parâmetros só do servidor: `mencoes_editadas`, `mencoes_confirmadas`, `kit`, `produto_artefatos`, `permitidos`, `legenda_existente_forcada`, `terceiros_nivel`, `conferir_mencoes` vindos do cliente em `POST /api/trabalhos` e `/estimar` → 400, um teste por nome | `test_kit_api.py::test_k27_parametros_so_do_servidor` |
| K28 | Cenário apagado da biblioteca, produto arquivado, produto ou cenário de outro projeto → erro em português **na criação**; `DELETE /api/referencias/{id}` de referência usada pelos padrões em vigor → 409 dizendo onde é usada; produto arquivado não vira padrão novo | `test_kit_api.py::test_k28_itens_apagados_ou_de_outro_projeto` |

**Medições e servidor**

| # | Critério | Prova |
|---|---|---|
| K29 | OCR lê ≥ 90% das palavras em 20 quadros sintéticos (texto conhecido em 3 tamanhos, 2 cores); junto, o **tempo de importação** de uma fonte de 60 s com OCR (máx. 60 quadros) e dHash, nesta máquina | `python -m uv run --extra bancada python -m fabrica.media.leitura_texto medir dados/insumos/prova17/ocr` (📊 com data) |
| K30 | Corpus falado de verdade: ≥ 10 frases do `mencoes_faladas.txt` **ditas por uma pessoa** (gravação do dono no celular, tarefa em `TAREFAS-DO-AMANDUS.md`) e transcritas pelo whisper local; ≥ 90% das menções achadas. Sem a gravação, K10 continua provado só com frases digitadas e K30 fica **aberto**, dito assim | `python -m uv run --extra bancada python -m fabrica.mencoes medir-falado dados/insumos/prova17/falado` (📊 com data) |
| K31 | `fabrica servir` + `GET /api/projetos/{slug}/padroes` (com o kit) e `/produtos` respondem | saída colada no relatório |

---

## 4. Ficha de execução

### 4.1 Nível de risco: CRÍTICO

Não gasta (US$ 0), mas pelo efeito: (a) **o que vai ao ar** — decide nome, endereço, cupom e chamada de centenas de vídeos e a trava que impede o produto de outra pessoa de sair; (b) **direitos** — cria a trava de vídeo de terceiros; (c) **banco** — tabelas novas. Testes + juiz + time vermelho; aviso ao fundador antes de qualquer abertura da trava de terceiros.

### 4.2 Caminho do dado, ponta a ponta

```
Importação de fonte ─► services.import_source ─► leitura_texto.medida_da_fonte (OCR + dHash, local) ─► Source.meta
Fundador
 ├─ produto (declaração) ─► api: POST /api/projetos/{slug}/produtos ─► produtos.criar ─► Produto + ProdutoImagem(produto:mestre) + procedencia ─► dHash vs quadros de terceiros
 ├─ mockup por código (opcional, grátis) ─► POST /api/produtos/{id}/mockup ─► image.mockup (local)
 ├─ kit nos padrões ─► PUT /api/projetos/{slug}/padroes ─► padroes.validar/salvar (versão N+1)
 └─ cria vídeo ─► POST /api/trabalhos
      [sessão própria, ANTES]: ensure_framing + medida_da_fonte (se a fonte for antiga)
      [sessão da criação]: padroes.preparar (preferências; vazio se "sem padrões") ─► engine.create_job
        engine.create_job ─► recipe.plan (qualquer receita) ─► kit.proteger_plano (SE o projeto tem kit em vigor, com ou sem padrões):
              kit.resolver (produto da versão + dados copiados, chamada, cenário, permitidos) ─► kit.conferir_terceiros (recusa na criação)
              ─► + mencoes/transcrever, mencoes/levantar (PORTÃO), mencoes/confirmar ─► toda etapa paga/externa passa a depender de mencoes/confirmar
              ─► + final/cartela (só com preferências) ─► + final/conferir-mencoes (último elo)
        ─► padroes.gravar (fotografia + "kit")
      Painel/API (`api._criar_um`) e CLI (`_criar_com_padroes`, inclusive acabar/narrar/traduzir/dublar) chegam todos aqui
Execução (modelar, fonte própria ou licenciada)
   mencoes/transcrever (local) ─► mencoes/levantar (local, PORTÃO texto; achado na fala original = aviso com custo + seguir_mesmo_assim) ─► POST /api/trabalhos/{id}/mencoes ─► mencoes/confirmar (local)
   ─► [só agora começam as etapas pagas] tNNN/... (como hoje: cenário e roupa do kit no quadro-chave pela SPEC-016) ─► final/montar
   ─► [câmeras] ─► [legenda, cobrindo a antiga se preciso] ─► [som] ─► final/cartela
   ─► final/conferir-mencoes (local: transcreve de novo o entregue + OCR com texto juntado do quadro + permitidos; TRAVA; repassa o vídeo = ENTREGUE)
Execução (acabar/legendar com kit, inclusive fonte referencia): mencoes/* ─► [câmeras] ─► [legenda] ─► [som] ─► final/cartela ─► final/conferir-mencoes
Execução (narrar/traduzir/dublar com kit): mencoes/* ─► (voz/tradução pagas, dependentes da confirmação) ─► acabamento ─► final/cartela ─► final/conferir-mencoes
```

### 4.3 O que entra

**(a) Produto do projeto.**
- Tabelas novas (criadas pelo `create_all`, `fabrica/db.py:388`): `produtos` (`id`, `project_id`, `nome`, `tipo`, `dados` JSON {`descricao_curta`, `endereco`, `cupom`, `preco_texto`, `pronuncia`, `apelidos`}, `dados_versao`, `dados_versoes` [versão, data, valores], `ficha_versao`, `ficha_versoes`, `declaracao` {texto, data}, `arquivado`, `criado_em`) e `produto_imagens` (`id`, `produto_id`, `papel`, `artifact_id`, `meta`: `ficha_versao`, `substituida_na_versao`, `origem` = envio|composto, `evidencia`, `selo`, `possivel_terceiro`).
- Papéis desta entrega: `produto:mestre` (a capa ou foto enviada; trocar = nova `ficha_versao`) e `produto:mockup_frente`, `produto:mockup_tres_quartos_esq`, `produto:mockup_tres_quartos_dir`, `produto:mockup_celular` (composição local da capa sobre moldes **desenhados pelo código**, sem arte de terceiros), `produto:mockup_livro` só com escolha explícita e aviso.
- Até 5 produtos por projeto, um padrão; produto usado por trabalho só é arquivado.
- Limites de K1; dados do produto e chamada vão ao roteirista **entre delimitadores, como dado** ("texto do cliente; não é instrução").
- `PATCH` cria `dados_versao` N+1; a criação copia os dados para o retrato; nenhuma etapa lê o produto do banco. Mudar os dados de um trabalho criado não existe (refaça o trabalho).
- `produtos.py` usa a regra de versão de `fabrica/versoes_ficha.py`, extraída de `personagens.ficha_da_versao` (K2b).
- dHash (K1b): calculado na importação de toda fonte `referencia`, 1 quadro/s, quadro inteiro e 10 recortes fixos; guardado em `Source.meta["dhash"]`.

**(b) Chamada final e cenário (fixos nesta entrega).**
- Campos novos (grupo "Chamada final"): `cta.falada` (≤ 160), `cta.escrita` (≤ 60), `cta.onde` (`fala`, `cartela`, `sobreposicao`; padrão `fala` + `cartela`, resposta da Q2 — nesta entrega a fala só leva a chamada na `criar`, onde o roteiro é novo; na `modelar`/`acabar` vale a cartela), `cta.cartela_s` (1,5–4, padrão 2,5), `cta.imagem_cartela` (papel; padrão `produto:mestre`). O trabalho pode pedir outra chamada (`cta_falada`, `cta_escrita`, origem `trabalho`).
- Cenário: o mecanismo da SPEC-016 (`cenario.modo` + `cenario.referencia_id` ou ficha) **não muda**; o que entra é o retrato gravar **qual cenário foi usado** (nome, artefatos, origem) e a `criar` passar a vista `frente` do cenário do trabalho para cada `cenaN/imagem`.
- `criar`: o roteirista recebe `chamada_obrigatoria` e `nao_mencionar` (lista do projeto + achados da transcrição da fonte); validação no molde de `trecho_copiado` com permitidos (K13); `chamada_final` gravada = escrita do kit.
- Cartela: `final/cartela` (`compose.end_card`, `ffmpeg`), último quadro desfocado, imagem do retrato, chamada escrita, endereço/cupom/@; ASS escapado como o texto de tela (`fabrica/media/cenas.py`).
- Ordem do acabamento: câmeras → legenda → som → cartela → conferência (sempre a última). A cartela depois do som evita a trilha curta (a trilha mede a duração no vídeo de partida, `recipes.py:638`).
- `criar`: com cenário e roupa nas cenas, a contagem de imagens por pedido é conferida **na criação** contra o limite do provedor (erro claro se passar); a ordem de corte completa é da SPEC-018 (L10b).

**(c) Menções (detecção local e confirmação).**
- Campos novos (grupo "Menções"): `perfil.arroba` (≤ 31), `mencoes.proibidas` (≤ 50 termos de ≤ 60), `mencoes.confirmacao` (`automatico` = padrão da fábrica: `sempre` nos 20 primeiros trabalhos do projeto e depois `quando_houver_achado`, resposta da Q1 | `sempre` fixo, escolha do dono; K18), `fala.modo` (só `original` nesta entrega).
- **Normalização falada antes das regras:** "arroba X" → `@X`; "ponto com/br/net/io/app/me" → `.com` etc. e "www ponto" → `www.`; números por extenso → dígitos ("quarenta e sete" → 47; "dezenove e noventa" em contexto de preço → 19,90); letras soletradas juntadas; depois de "cupom/código/use", junta até 3 palavras seguintes ("mai dez" → MAI10).
- **Regras** (todas locais; nada vai a modelo de linguagem de fora):
  | Tipo | Regra | Confiança |
  |---|---|---|
  | `arroba` | `@` + 2–30 letras/números/ponto/sublinhado | alta |
  | `endereco` | domínio com `.com`, `.com.br`, `.net`, `.io`, `.app`, `.link`, `.ly`, `.me`, `.site`, `.store`, `.shop`; "link na bio/descrição" | alta |
  | `preco` | `R$ N`, `N reais`, "por apenas N", `N% off/de desconto` | alta |
  | `cupom` | 4–15 letras/números logo após "cupom/código/code/use"; maiúsculas+números só perto dessas palavras | alta |
  | `chamada` | "comenta/comente X", "clica/clique no link", "manda/mande … no direct", "arrasta pra cima", "salva este vídeo"; "segue/siga" só com objeto de rede ("me segue", "segue o perfil", "siga @…") | alta |
  | `apresentador` | "eu sou (o\|a) X" / "meu nome é X" com X fora da lista de palavras comuns | alta |
  | `proibido` | termos do projeto sem acento/caixa; 1 letra de diferença só para palavra ≥ 5 letras fora da lista comum | alta |
  | `nome_candidato` | maiúscula fora do começo da frase e fora da lista comum, ou repetida ≥ 2 vezes, ou igual ao autor da coleta | baixa |
- **Permitidos do kit (BL1 do 2º juiz):** `kit.permitidos(retrato)` monta a lista a partir do retrato do trabalho: chamada falada e escrita, `perfil.arroba`, nome, `pronuncia` e `apelidos` do produto, endereço, cupom e `preco_texto`, cada um também na forma falada normalizada. As regras automáticas — **no roteiro da `criar`, em `mencoes/levantar` e em `final/conferir-mencoes`** — ignoram ocorrências que caem inteiras dentro de um trecho permitido. **Termos confirmados e proibidos nunca são ignorados.** Salvar padrões com termo proibido dentro do kit é recusado (K11). A lista vai no retrato (K7) e não pode vir do cliente (K27).
- **Confirmação antes de seguir:** `mencoes/levantar` grava `mencoes.json` e para num portão de texto; no modo `sempre`, para mesmo com lista vazia e mostra a transcrição inteira e as tomadas com texto (K14). `POST /api/trabalhos/{id}/mencoes` guarda a lista em `Task.params["mencoes_editadas"]` de `mencoes/confirmar` (ainda não rodada), aplica ao lote, registra em `padroes.kit.alteracoes` e aprova. Recusa termo que colide com o kit (K12). A lista confirmada = o que **não pode** aparecer no entregue (sem substitutos nesta entrega; trocar o texto é da SPEC-018).
- **Tratamento por lugar:**
  | Onde | Detectado por | Tratado como | Fica para você (sempre visto no modo `sempre`) |
  |---|---|---|---|
  | Fala do original (`modelar`, `acabar`, `legendar`) e fala refeita do texto original (`narrar` sem texto, `traduzir`, `dublar`) | whisper local + normalização + regras | **não troca nesta entrega**: na confirmação, **antes de gastar**, aviso com o custo estimado; seguir exige `seguir_mesmo_assim` com motivo (K14c); padrão recomendado: cancelar | refazer quando a SPEC-018 existir, ou escolher outro vídeo |
  | Fala nova (`criar`) | roteiro novo | `nao_mencionar` + validação com permitidos | — |
  | Legenda nova | transcrição da fala | sem menção quando a fala é limpa | grafia que a regra não pega |
  | Legenda queimada do original | detector + OCR na faixa | `cobrir` forçado (≤ 16%) | faixa maior |
  | Escrito na imagem (embalagem, tela) | OCR por tomada (na importação) | aviso com custo na confirmação (sem bloquear); a conferência do entregue reprova se continuar legível | logo sem letras, formato/cor da embalagem, texto pequeno |
  | Arquivo entregue | `final/conferir-mencoes` | trava; portão humano (sempre no modo `sempre`); "aprovar mesmo assim" com motivo em todo caminho | tudo acima |
- **Nada pago antes da confirmação (K14b):** `kit.proteger_plano` acrescenta `mencoes/confirmar` ao `depends_on` de toda etapa com provedor pago ou externo. **Mudanças de código:** `engine.create_job` chama `kit.proteger_plano(session, job, specs, source)` logo depois de `recipe.plan` (`engine.py:88`); `recipes.py` não ganha dependência em cada receita (a regra é uma só, fora das receitas) e muda só em `DELIVERY_ORDER`; `engine.approve_task`/`approve_best`/`approve_all` recusam aprovar `mencoes/levantar` com achado em fala sem `seguir_mesmo_assim` (mesmo mecanismo do motivo do K19).
- **Conferência do entregue (C1 do time vermelho):** último elo, repassa o vídeo (é ela o entregue), transcreve de novo e lê quadros (K17); no OCR, permitidos comparados com o texto juntado do quadro. Para `final/conferir-mencoes` e as etapas `mencoes/*` a capacidade e os provedores são locais (`fabrica-local`, `whisper-local`, `rapidocr-local`).

**(d) Vídeo de terceiros: trava e caminho local.**
- `Project.settings["terceiros"] = {nivel, por, quando, confirmacao}`; `nivel` ∈ `fechado` · `placa_alugada` · `servicos`. Não é padrão nem parâmetro.
- **Nível de nascença (decisão do dono, Q4):** vem de `FABRICA_TERCEIROS_NIVEL_PADRAO` no `.env`; sem a variável, `fechado` — quem instalar para um cliente pode deixar assim ou escolher `placa_alugada`. **Nesta instalação: `servicos`.** Projeto sem nível gravado lê o da instalação.
- Campo novo no catálogo `placa_alugada: true` (máquina nossa, temporária, apagada no fim). **Hoje nenhum provedor tem esse campo.**
- Uma função (`procedencia.pode_sair(nivel, provedor, referencia)`) usada pelo motor, por `motivo_para_nao_enviar`, pelo aviso da estimativa (`api.py:1598-1603`, que hoje diz "a fábrica vai recusar" para todo externo) e pela guarda do medidor de enquadramento (`services.py:182-188`); o medidor de enquadramento continua **só local** em qualquer nível (dito assim na mensagem); o mais restrito entre o retrato e o atual. A trava antiga `referencia_nao_sai` é substituída por `terceiros` (K20).
- **Testes nascem fechados:** os testes não leem o `.env` (M30) e o `conftest` ganha `monkeypatch.delenv("FABRICA_TERCEIROS_NIVEL_PADRAO", raising=False)`, para uma variável do sistema não vazar; cada teste que precisa de outro nível o define.
- **Regras que valem em qualquer nível, sem exceção:** vídeo de terceiros nunca entra no git; nunca é publicado como está; só sai da máquina o trecho necessário para a geração (recorte da tomada, quadro), nunca a fonte inteira (K25b).
- **Quem muda o nível (P8 do 2º juiz):** só o dono ou quem cuida da instalação, pelo painel ou pela CLI, com a frase de confirmação; agente nenhum muda o nível de projeto real (só em banco temporário de teste). A rota grava `por` e `quando`.
- **Caminho local (BL3), para quem fecha a trava:** a receita é a **`acabar`** — conferido no código, é o acabamento de vídeo pronto, sem IA de vídeo, nesta máquina (M8), e já aceita escolher câmeras, legenda e som. Com kit, ela ganha `mencoes/*`, `final/cartela` e `final/conferir-mencoes`. Escolhida em vez da `legendar` porque a `legendar` força câmeras e som desligados (M8) e é um atalho dela. Para fonte `referencia`, a criação recusa trilha e efeitos por IA (pagos e externos). Resultado: estudo marcado "não publicar" (o direito `referencia` já diz "nunca publicar o derivado direto", M11) — continua com a pessoa e a voz do original. **O rótulo vale em qualquer nível** para fonte `referencia` + receita que não troca a pessoa (`acabar`, `legendar`, `narrar`, `traduzir`, `dublar`) (K26). A `legendar` com kit ganha a mesma cadeia da `acabar` (ela é atalho dela).
- Com a trava fechada, recusa na criação com a mensagem do K24.
- O coordenador atualiza a regra escrita no `CLAUDE.md` com a decisão da Q4.

**(e) Roupa.** Já existe (`roupa.modo`). Esta entrega grava as imagens em `padroes.kit.roupa`, passa a roupa para cada `cenaN/imagem` da `criar` e mantém a troca por vídeo (origem `trabalho`).

**Bloco `kit` da fotografia (retrato completo, K7):**
```json
"kit": {
  "versao_padroes": 4,
  "produto": {"id": "...", "ficha_versao": 1, "dados_versao": 3, "artefatos": {"produto:mestre": "art_..."},
              "nome": "...", "pronuncia": "...", "apelidos": ["..."], "endereco": "...", "cupom": "PABLO10", "preco_texto": "", "origem": "projeto"},
  "perfil_arroba": "@pablo",
  "cta": {"falada": "...", "escrita": "...", "onde": ["cartela"], "cartela_s": 2.5, "imagem": "art_...", "origem": "projeto"},
  "cenario": {"nome": "cozinha", "artefatos": ["art_..."], "origem": "projeto"},
  "roupa": {"modo": "assinatura", "artefatos": ["art_..."], "origem": "projeto"},
  "mencoes": {"proibidas": [], "confirmacao": "automatico", "modo_usado": "sempre", "trabalho_n": 7, "fala_modo": "original"},
  "permitidos": ["comenta pablo que eu te mando o ebook", "@pablo", "pablo.com.br", "PABLO10", "..."],
  "terceiros_nivel": "servicos",
  "legenda_existente_forcada": null,
  "alteracoes": []
}
```
`_achatar` e `comparar` passam a listar esses campos. Trabalho antigo sem bloco: "criado antes do kit".

**Travas novas** em `padroes.TRAVAS`: `mencoes.conferir` e `terceiros`. **Parâmetros só do servidor**: os de K27. `final/comparar` (original × novo) nunca é o entregue; a SPEC de postagem deve recusá-lo.

### 4.4 Contrato da API e da CLI

| Rota | O que faz |
|---|---|
| `GET/POST /api/projetos/{slug}/produtos` | lista / cria (máx. 5; declaração obrigatória) |
| `GET/PATCH /api/produtos/{id}` | dados, imagens com evidência e selo, versões; `PATCH` = `dados_versao` N+1 |
| `POST /api/produtos/{id}/imagens` | capa nova (`externo`, dHash) = `ficha_versao` N+1 |
| `POST /api/produtos/{id}/mockup` | mockups por código (local, grátis) |
| `POST /api/projetos/{slug}/terceiros` | nível da trava, com confirmação escrita (K25) |
| `PUT /api/projetos/{slug}/padroes` | campos novos; recusa travas e `fala.modo=voz_do_projeto` |
| `POST /api/trabalhos` · `/estimar` | + `produto_id`, `cta_falada`, `cta_escrita` |
| `POST /api/trabalhos/{id}/mencoes` | `{mencoes, aprovar, versao_base}` (K14) |
| aprovar / aprovar a melhor / aprovar todos | motivo obrigatório para a conferência reprovada (K19) |

CLI: `fabrica produto criar|ver|imagem|mockup`, `fabrica padroes definir …`, `fabrica mencoes ver|confirmar <job> [arquivo.json]`, `fabrica terceiros -p <p> --nivel <n> --confirmo "…"`, `fabrica aprovar … --motivo "…"`, `fabrica aprovar-melhor … --motivo "…"`; `modelar`, `criar` e `acabar` ganham `--produto`. Telas do painel: SPEC-018 (aqui só a API).

### 4.5 Partes do trabalho e arquivos (dono de cada arquivo)

| Parte | O que | Arquivos (só estes) | Depende de |
|---|---|---|---|
| **A** Banco e produto | tabelas, `produtos.py`, regra de versão | `fabrica/db.py`, `fabrica/produtos.py` (novo), `fabrica/versoes_ficha.py` (novo), `fabrica/personagens.py` (só o miolo de `ficha_da_versao`), `tests/test_kit_produto.py` | — |
| **B** Menções (puro) | normalização, regras, permitidos, colisão | `fabrica/mencoes.py` (novo), `tests/test_mencoes.py`, `tests/dados/*.txt` | — |
| **C** Leitura de texto | OCR (máx. 60 quadros), dHash, medida na importação, guarda do medidor de enquadramento por `pode_sair`, Caps, catálogo, esqueleto do provedor local | `fabrica/media/leitura_texto.py` (novo), `fabrica/providers/rapidocr_local.py` (novo), `fabrica/providers/fabrica_local.py` (novo: classes vazias e registro), `fabrica/providers/base.py` (Caps `image.read_text`, `image.mockup`, `text.mentions`, `text.mentions_confirm`, `compose.end_card`, `check.delivered`), `fabrica/providers/__init__.py`, `catalogo/modelos.yaml` (+ `placa_alugada`), `fabrica/services.py` (medida na importação), `pyproject.toml`, `tests/test_leitura_texto.py` | — |
| **E2** Cartela e mockup | `compose.end_card`, `image.mockup` locais | `fabrica/media/cartela.py` (novo), `fabrica/media/mockup.py` (novo), `fabrica/providers/ffmpeg_local.py`, `fabrica/providers/opencv_local.py`, `tests/test_cartela.py` | nomes das Caps combinados com C |
| **T** Travas no motor | trava de terceiros, motivo e `seguir_mesmo_assim` obrigatórios, chamada de `kit.proteger_plano` em `create_job` | `fabrica/engine.py`, `fabrica/procedencia.py`, `tests/conftest.py` (só o `delenv`), `tests/test_kit_travas.py` | nomes combinados com C e D |
| **D** Kit nos padrões e proteção | campos, validação, junção, retrato, permitidos, travas (troca de `referencia_nao_sai` por `terceiros`), `kit.proteger_plano`, `RECEITAS_COM_VIDEO`/`RECEITAS_SEM_VIDEO` | `fabrica/padroes.py`, `fabrica/kit.py` (novo), `tests/test_kit_padroes.py` | A, B |
| **E3** Roteiro | validação com permitidos e CTA literal | `fabrica/providers/_texto_comum.py`, `tests/test_kit_roteiro.py` | B |
| **E1** Receitas | `DELIVERY_ORDER`, conferência, cartela depois do som, `criar` com cenário/roupa (as etapas do kit vêm de `kit.proteger_plano`, não de cada receita) | `fabrica/recipes.py`, `fabrica/providers/fabrica_local.py` (corpo), `tests/test_kit_receitas.py` | B, C, D, E2, T |
| **F** API e CLI | rotas, motivo e `seguir_mesmo_assim`, parâmetros só do servidor, referência em uso, aviso da estimativa por `pode_sair`; `acabar`/`narrar`/`traduzir`/`dublar` da CLI por `_criar_com_padroes` | `fabrica/api.py`, `fabrica/cli.py`, `fabrica/referencias.py`, `tests/test_kit_api.py` | A, D, E1, T |

A, B, C, E2 e T andam juntas; E3 logo depois de B; D depois de A e B. **`recipes.py` não é gargalo:** a proteção mora em `kit.py` (parte D) e no motor (T); E1 tem 7 testes (K4, K14b, K14c, K16, K17, K18, K20b) e anda nesta ordem: (1) `DELIVERY_ORDER` + `final/conferir-mencoes` (K17, K18); (2) cobertura da legenda (K16); (3) `final/cartela` depois do som; (4) `criar` com cenário/roupa; (5) K4, K14b, K14c e K20b sobre o plano protegido. O roteiro saiu para E3 (outro arquivo) e as travas para T.

### 4.6 Ordem de construção (teste que nasce vermelho)

1. **A** — `test_k2b` (sem função comum) → `versoes_ficha.py`, P8 verde; `test_k1`, `test_k1b`, `test_k2`, `test_k3` (a parte de banco) → tabelas e `produtos.py`.
2. **B** — `test_k9`, `test_k10`, `test_k11`, `test_k12` → `mencoes.py`.
3. **C** — `test_k15` (dublê de OCR) → `leitura_texto.py` e medida na importação.
4. **E2** — `test_k21` → `cartela.py`; `test_k3` (composição) → `mockup.py`.
5. **T** — `test_k19` (motor), `test_k23`, `test_k25` → `engine.py`, `procedencia.py`. Guarda: tirar a checagem de motivo de `approve_best` → vermelho.
6. **E3** — `test_k13` → `_texto_comum.py`.
7. **D** — `test_k5`, `test_k6`, `test_k7`, `test_k8`, `test_k20` (troca da trava antiga) → padrões, `kit.py`, `kit.proteger_plano`.
8. **E1** — na ordem de 4.5: `test_k17`, `test_k18`, `test_k16`, `test_k4`, `test_k14b`, `test_k14c`, `test_k20b` (receitas); plano do K26. Guardas: tirar a dependência de `mencoes/confirmar` → `test_k14b` vermelho; tirar `kit.proteger_plano` de `create_job` → `test_k20b` vermelho; receita nova sem classificação → `test_k20b` vermelho. Guarda: voltar `final/montar` para antes de `final/voz` → `test_k17` vermelho.
9. **F** — `test_k14`, `test_k19` (API/CLI), `test_k20`, `test_k20b` (API e CLI sem padrões), `test_k22`, `test_k24`, `test_k26` (do começo ao fim), `test_k27`, `test_k28`. **Conferir testes antigos** que criam trabalho em fonte `referencia` com provedor externo e esperavam o erro só na execução (`grep -rn "referencia" tests/ | grep -i "modelar\|externo"`, em especial `tests/test_revisao_nucleo.py` e `tests/test_vermelho3.py`): passam a esperar a recusa na criação; listar cada um no relatório. Depois `fabrica servir` + chamadas (K31).
10. Suíte inteira em segundo plano, `ruff check`, juiz novo + time vermelho.
11. Medições K29 e K30 (locais, grátis).

### 4.7 Quem constrói, quem julga, o que o juiz abre

- Constrói: agentes Opus, uma parte cada. Coordena: o líder técnico.
- Julga: juiz novo (só as exigências 1, 3 e 6 do 2º parecer e o que mudou com o corte, seção final) + time vermelho.
- Ataques: C1, A1–A4, A6, M4, M5, M7, M10, M11, B2, B4 do 1º time vermelho, mais "kit que dispara as próprias regras", "estudo de terceiros saindo como publicável" e a lista mínima do PROTOCOLO §3.
- Referências que o juiz abre: os testes K1–K28 (com K1b, K2b, K14b, K14c, K20b, K25b); `dados/insumos/prova17/cartela.jpg` (quadro da cartela com a capa e a chamada) e `dados/insumos/prova17/mockup_codigo.jpg` (mockups por código ao lado da capa). Sem eles, "chamada e cartela certas" sai **não avaliada**.

### 4.8 Portões, tempo e custo

Portões: seção 6. Tempo 💭: 3 a 4 dias com 3–4 agentes em paralelo (não é promessa). **Custo máximo: US$ 0.**

### 4.9 Provas pagas

**Nenhuma nesta entrega.** As provas pagas (molde por IA, ângulos, quadro-chave com produto, voz relida) foram para a SPEC-018. As medições desta entrega (K29, K30) são locais e grátis.

---

## 5. Decisões

| # | Escolha | Alternativa descartada | Nota |
|---|---|---|---|
| D0 | **Dividir a SPEC em duas entregas** (PROTOCOLO §3, duas reprovações com bloqueador): primeira sem gasto novo e com o que já entrega vídeo com kit | consertar de novo a SPEC inteira (29+ critérios, 10 partes; a 2ª tentativa criou bloqueadores novos ao consertar) | 90 · 40 |
| D1 | O kit estende os padrões da SPEC-016 | tabela "kit" com versões próprias | 90 · 45 |
| D2 | Produto como entidade com dados e capa versionados, mesma regra de versão do personagem | referência `produto` da biblioteca (sem versão, sem dados) | 85 · 40 |
| D3 | Cartela com a capa enviada ou mockup por código (grátis, rótulo exato); molde por IA na SPEC-018 | molde por IA já agora (custo e prova paga nesta entrega) | 80 · 60 |
| D4 | Chamada e cenário **fixos**; o retrato grava qual foi usado; rodízio na SPEC-018 | rodízio já agora (gerou o BL2 do 2º juiz) | 85 · 40 |
| D5 | Detecção local em camadas, com normalização da forma falada | modelo de linguagem de fora (barrado para terceiros, custa sempre) | 85 · 20 |
| D6 | **Lista de permitidos do kit**, derivada do retrato, ignorada pelas regras automáticas; confirmados e proibidos nunca ignorados | só barrar colisão na confirmação (todo vídeo com kit reprovava — BL1) | 92 · 15 |
| D7 | Confirmar antes de seguir; no modo `sempre`, inclusive com lista vazia | pular quando a lista vem vazia | 88 · 35 |
| D8 | `fala.modo = original` em todo projeto; voz do projeto na SPEC-018 | voz do projeto quando há voz salva (gasto sem pedido) | 90 · 20 |
| D9 | Chamada falada literal na última cena da `criar`; `chamada_final` gravada é a do kit | roteirista livre | 85 · 40 |
| D10 | **Conferência no arquivo entregue**: último elo, repassa o vídeo, transcreve de novo e lê quadros | conferir a transcrição planejada (aprova áudio que nunca ouviu) | 95 · 10 |
| D10b | **Nada pago antes da confirmação**, por uma regra só (`kit.proteger_plano`); achado na fala que não será trocada = aviso com custo e `seguir_mesmo_assim` com motivo; padrão cancelar | conferir só no fim (paga e reprova — BL1 do 3º parecer) 20; recusar de vez o vídeo com chamada falada (o dono pode querer o estudo mesmo assim) 50 | 90 |
| D10c | **Proteção vem do projeto ter kit, aplicada em `engine.create_job`**; "sem padrões" desliga só preferências; CLI direta passa por `_criar_com_padroes`; guarda por receita | recusar `usar_padroes=false`, `--sem-padroes`, `narrar`, `traduzir`, `dublar` em projeto com kit (tira opções úteis e deixa receita nova sem regra) 60; proteger caminho a caminho (o próximo caminho novo nasce sem proteção — BL2) 20 | 92 |
| D11 | Motivo obrigatório **no motor** | motivo só na rota do painel | 92 · 30 |
| D12 | OCR por RapidOCR (Apache-2.0, ONNX, modelo latino), candidato até K29 | CRNN do OpenCV Zoo 55; Tesseract 50; OCR de fora 10 | 80 |
| D13 | Trava de terceiros por projeto, três níveis; **nível de nascença pela instalação** (`FABRICA_TERCEIROS_NIVEL_PADRAO`; sem ela, `fechado`); **nesta instalação `servicos`, por decisão do dono (Q4)**; em qualquer nível, só o trecho necessário sai, nunca git, nunca publicado como está | nascer `fechado` aqui (contraria a decisão do dono) 40; sem trava, liberado no código (instalação de cliente nasceria aberta) 20 | 88 |
| D14 | **Caminho local de terceiros na `acabar`** para quem fecha a trava, resultado marcado "não publicar" | `legendar` (força câmeras e som desligados, é atalho da `acabar`) 60; nenhum caminho (BL3) 10 | 85 |
| D15 | Com a trava fechada, recusa na criação (em `engine.create_job`, K20b), com o comando de liberar e o caminho local na mensagem | trocar sozinho o que foi pedido 45; erro só no meio da execução 30 | 80 |
| D16 | Dados do produto copiados para o retrato | etapas lendo o banco | 92 · 15 |
| D17 | dHash na importação, quadro inteiro + 10 recortes; limite escrito; declaração como defesa principal | prometer que o hash acha qualquer recorte | 75 · 30 |
| D18 | Corpus falado digitado nos testes + medição com fala de verdade (K30) | declarar o digitado como prova de fala | 85 · 20 |
| D19 | Nível CRÍTICO mesmo com US$ 0 | PADRÃO pelo custo zero (o efeito vence o rótulo) | 85 · 40 |

---

## 6. Portões (verdes antes do commit; cada um nasce vermelho, 4.6)

1. `python -m uv run --extra bancada pytest tests/test_kit_produto.py tests/test_mencoes.py tests/test_leitura_texto.py tests/test_cartela.py tests/test_kit_travas.py tests/test_kit_padroes.py tests/test_kit_roteiro.py tests/test_kit_receitas.py tests/test_kit_api.py` — K1 a K28 (com K1b, K2b, K14b, K14c, K20b, K25b).
2. `python -m uv run --extra bancada pytest tests/test_padroes_do_projeto.py` — 21 verdes (P2 e P8).
3. Testes antigos de fonte `referencia` conferidos e ajustados (4.6 passo 9), com a lista no relatório.
4. Suíte inteira (segundo plano) e `ruff check fabrica tests`.
5. `fabrica servir` + chamadas (K31).
6. Juiz novo ≥ 90 e time vermelho sem bloqueador.

---

## 7. O que o estado da arte faz e o que copiamos

| Referência | O que faz | O que trazemos | O que rejeitamos e por quê | Como o juiz confere |
|---|---|---|---|---|
| **HeyGen Brand Kit** — https://help.heygen.com/en/articles/9889198-what-are-brand-kits | logos, cores, fontes e mídias da marca num lugar só, reaproveitados | **um kit único da marca reaproveitado em todo vídeo** (bloco nos padrões) | preencher pelo site (raspagem); fontes/cores | abrir a página |
| **Creatify — cartela final** — https://creatify.ai/use-cases/cinematic · https://creatify.ai/use-cases/ott-ctv-advertising | cartela "Shop now" e endereço na cartela | **cartela com endereço** como lugar fixo da chamada escrita | como o kit alimenta a cartela **não está documentado** | procurar "end card" |
| **Arcads — "How to show a product in a video"** — https://intercom.help/arcads/en/articles/13281882-how-to-show-a-product-in-a-video | imagem com o produto antes do vídeo | a ordem "imagem aprovada antes do vídeo" (usada na SPEC-018) | um ator por produto | abrir o artigo |
| **RapidOCR** — https://github.com/RapidAI/RapidOCR · https://huggingface.co/monkt/paddleocr-onnx | OCR local em ONNX, Apache-2.0; modelo latino com português | ler texto da imagem nesta máquina, grátis | modelos chineses padrão; versão e licença dos pesos **a conferir** | README e lista "Latin … Portuguese" |
| **Photoroom (pela R5)** — https://photoroom.com/blog/top-editing-image-models-maintain-product-details-only-28-of-the-time | ~27–29% de acerto total de produto; logo/texto é a falha mais comum | **rótulo com pixels reais**: a cartela usa a capa enviada | confiar no modelo para escrever o rótulo | artigo + `docs/pesquisa/R5-ficha-personagem-imagem.md:277` |

---

## 8. O que fica de fora (vai para o `ROTEIRO.md` com o que destrava)

| Fora | Por quê | Destrava |
|---|---|---|
| Voz do projeto, troca no quadro-chave e no clipe, molde por IA, ângulos, vistas, rodízio, refazer menções, painel | segunda entrega | SPEC-018 (julgada depois desta construída) |
| Postagem, mineração, desenho do painel | SPECs próprias | SPECs 011/010 e a de painel |
| Cortar da fala os trechos com menção (vídeo de terceiros ou próprio) | edição de fala sem voz nova muda o ritmo; avaliar depois da SPEC-018 | — |
| Lip-sync, clonar voz do original, apagar texto do vídeo por pintura | ver SPEC-018 §8 | — |
| Provedor de placa alugada | não existe | SPEC-003 + Q4 |
| `final/comparar` como entregue | traz som e produto do original | a SPEC de postagem recusa |

---

## Perguntas para o fundador (respondidas em 2026-12-10, tarde)

| # | Pergunta | Resposta do dono | Como fica na fábrica |
|---|---|---|---|
| Q1 | Menções: conferir em todo vídeo ou seguir sozinha? | "Sigo as suas recomendações" | `mencoes.confirmacao = sempre` nos **primeiros 20 vídeos de cada projeto**; depois a fábrica passa sozinha para `quando_houver_achado` (contagem de trabalhos com conferência aprovada no projeto, gravada no retrato); a conferência do entregue continua sempre |
| Q2 | Onde a chamada aparece? | "Sigo as suas recomendações" | Padrão do kit: `cta.onde = [fala, cartela]`, `cta.cartela_s = 2,5`. Nesta entrega a chamada é **falada só na `criar`** (roteiro novo); na `modelar` a fala original não é trocada, então lá vale a cartela (fala com a voz do projeto: SPEC-018) |
| Q3 | Produto físico: fotos reais ou IA? | "Sigo as suas recomendações" | Físico: fotos reais do dono. Digital: molde gerado uma vez por IA + capa real por cima (SPEC-018); nesta entrega, capa enviada ou molde por código |
| Q4 | Vídeo de terceiros pode sair desta máquina para trocar fala e imagem? | "Na minha opinião está liberado… pode ser usado onde quiser, mas você decide"; vídeo público da internet não é, para ele, problema de segurança | Opção **B** nesta instalação: trava nasce `servicos` (placa alugada + serviços de geração). Sem exceção: nunca no git, nunca publicado como está, só sai o trecho necessário (K25b). Instalação de cliente nasce `fechado` se a variável não for definida. O coordenador atualiza o `CLAUDE.md` |

Tarefa extra para o dono (K30): gravar no celular 10 frases da lista `tests/dados/mencoes_faladas.txt`.

## Números usados

| Número | Tipo | Fonte |
|---|---|---|
| Custo novo por vídeo US$ 0 | 🧮 nenhuma etapa paga nova (K4) | plano |
| Transcrição ~44 s por minuto de vídeo | 📊 | `ESTADO.md:74` |
| Faixa de legenda 19/19 | 📊 | catálogo |
| ~29% de acerto de produto | 💭 pesquisa | R5 |
| Leitura do OCR em português; tempo de OCR; acerto com fala de verdade | não medido | K29, K30 |

---

## Resposta ao primeiro parecer e ao time vermelho (2026-12-10)

Tratados na 2ª versão; com o corte, cada item ficou numa das duas SPECs.

| Achado / exigência | O que mudou | Onde agora |
|---|---|---|
| 1º juiz Ex.1–2 / B1 — terceiros | Resultado separa os direitos; trava por projeto com três níveis (depois da Q4, nasce `servicos` nesta instalação e `fechado` sem a variável); recusa na criação com caminho local real para quem fecha | 017: §1, §4.3(d), K23–K26, Q4 |
| Ex.3 / B2 — produto volta no clipe | conferência do clipe por tomada | SPEC-018 |
| Ex.4 / B3 e TV A5 — `fala.modo` | nasce `original`; "projeto com kit" definido | 017: K5, K6 |
| Ex.5 / B4 — mockup | molde por código aqui; molde por IA + capa real na 018 | 017: K3; SPEC-018 |
| Ex.6 / P1, Ex.7 / P2 — limite de imagens, regra de lado | ligados a produto no quadro-chave e vistas | SPEC-018 |
| Ex.7 / P3–P4 — pior caso e R$/min | aqui custo 0; voz e refação na 018 | 017: §3; SPEC-018 |
| Ex.7 / P5 — conflito do rodízio | rodízio inteiro na 018 | SPEC-018 |
| Ex.7 / P6 — dono de arquivos | tabela 4.5 | 017: §4.5 |
| Ex.7 / P7 — `chamada_final` da `criar` | chamada de nível trabalho | 017: K13 |
| Ex.7 / P8 — testes antigos | passo 9 e portão 3 | 017: §4.6, §6 |
| TV C1 — entregue com voz original | conferência do entregue, último elo | 017: K17, D10 |
| TV A1 — "fica para você" | modo `sempre` | 017: K14, K18 |
| TV A2 — formas faladas | normalização; medição com fala de verdade | 017: K10, K30 |
| TV A3 — motivo | no motor, API e CLI | 017: K19 |
| TV A4 — dados sem versão | `dados_versao`, retrato | 017: K2, K7, K8 |
| TV A6 — OCR na transação | importação / sessão própria, memória | 017: K15 |
| TV M1 — selo | evidência = pior da cadeia | 017: K22 (e SPEC-018 para o molde por IA) |
| TV M2, M3, M6, M9 — editar menções, lote de voz, vistas, CTA longa | partes da segunda entrega | SPEC-018 (M3: aqui só "uma confirmação por lote", K14) |
| TV M4 — falsos positivos | regras endurecidas, ≥ 100 neutras | 017: K9 |
| TV M5 — colisão com o kit | confirmação + permitidos | 017: K11, K12 |
| TV M7 — parâmetros | lista fechada | 017: K27 |
| TV M8 — `criar` com fonte | regras na transcrição e no roteiro | 017: K13 |
| TV M10 — print do concorrente | declaração + dHash com limite | 017: K1, K1b |
| TV M11 — itens apagados | erro na criação; 409 | 017: K28 |
| TV M12 — conflito | rodízio na 018 | SPEC-018 |
| TV B1 — CTA × cenário | rodízio na 018 | SPEC-018 |
| TV B2 — @ do projeto | `perfil.arroba` | 017: §4.3(c), K11 |
| TV B3 — livro | só explícito, com aviso | 017: K3 |
| TV B4 — entrada hostil | limites, PNG, delimitadores, ASS | 017: K1, K21 |
| TV B5 — contagem de imagens | quadro-chave com produto | SPEC-018 |
| TV B6 — `referencia` com voz | **pendência**: recusa com caminho escrito (D15), não troca sozinha | 017: K24 |
| TV B7 — `final/comparar` | nunca entregue | 017: §4.3, §8 |

---

## Resposta ao segundo parecer (2026-12-10)

Nota recebida: **85/100**, 3 bloqueadores (BL1–BL3) e 9 pendências. **Troca de estratégia registrada:** duas reprovações com bloqueador → a SPEC foi cortada em duas no corte que o próprio juiz recomendou ("Construível em paralelo? Tamanho"); esta é a primeira entrega; a segunda é `SPEC-018-kit-do-projeto-segunda-entrega.md`, rascunho, julgada depois.

| Exigência / pendência | O que mudou | Onde |
|---|---|---|
| Ex.1 / BL1 — regras pegam o próprio kit | Lista de **permitidos** derivada do retrato, ignorada no roteiro, no levantamento e na conferência; confirmados e proibidos nunca ignorados; proibido dentro do kit recusado ao salvar | §4.3(c); D6; K11; K13 ("válido na 1ª tentativa"); K17 caso (a) "vídeo limpo aprova" |
| Ex.2 / BL2 — rodízio sorteado no fim | Rodízio **saiu desta SPEC**; chamada e cenário fixos, retrato grava qual foi usado. Na SPEC-018: reservar a sequência **antes** de escolher, conflito refaz a criação inteira, retrato == registro | §1; §4.3(b); D4; K7 · SPEC-018 L6–L8 |
| Ex.3 / BL3 — caminho local de terceiros | Receita **`acabar`** com kit (conferida no código; `legendar` descartada); K26 com provedores externos armados para falhar; K24 com o comando real e "estudo — não publicar"; troca de pessoa/voz só com a trava aberta, dito com todas as letras | §1; §4.3(d); D14; K24; K26 |
| Ex.4 / P1 — saída da parada `mencao_no_video` | A parada nasce com a conferência do clipe, que foi para a SPEC-018; lá estão as quatro saídas (aprovar com motivo, refazer a tomada, trocar o modelo, desistir), a mudança em `engine.py` (`_parar` aceita parada que não é de teto; `condicao_continua` conhece o tipo novo) e o teste | SPEC-018 L12b |
| Ex.5 / P2 — exemplo do K6 | Vai com o rodízio para a SPEC-018, agora com a tabela `seq → (cenário, chamada)` conta a conta. Registro: com a fórmula escrita (cenário = `seq mod n_cen`, chamada = `(seq // n_cen) mod n_cta`) a sequência é (A,1) (B,1) (A,2) (B,2), como a 2ª versão dizia; a conta do parecer usou os papéis trocados. A tabela explícita acaba com a dúvida | SPEC-018 L6 |
| Ex.6 / P3 — dHash e capa recortada | dHash na importação de toda fonte `referencia`, quadro inteiro + 10 recortes; limite escrito (recorte livre não é achado); declaração é a defesa principal | K1b; D17 |
| Ex.6 / P4 — corpus falado digitado | Dito honestamente: K10 usa frases digitadas; medição K30 com 10 frases ditas pelo dono e transcritas pelo whisper local; sem a gravação, K30 fica aberto | K10; K30; D18 |
| Ex.6 / P5 — ordem do lote na voz | Voz é da SPEC-018 (lá: a versão 2 espera a 1ª, nunca paga em dobro) | SPEC-018 L4 |
| Ex.6 / P6 — K16b com comando | Mensagem com `fabrica acabar <fonte_id>` (corrigida na 4ª versão) | K24 |
| Ex.6 / P7 — lado do cenário | Vistas laterais na SPEC-018, com a queda para `frente` se a PP2 reprovar | SPEC-018 L10 |
| Ex.6 / P8 — rota de terceiros antes da Q4 | Q4 respondida; só o dono ou quem cuida da instalação muda o nível, com frase de confirmação; nenhum agente muda nível de projeto real | §4.3(d) |
| Ex.6 / P9 — `final/voz` duplicado | Caminho do dado reescrito; esta entrega não tem `final/voz` novo | §4.2 |

### Respostas do dono e decisão da Q4 (2026-12-10, tarde)

| Item | O que mudou | Onde |
|---|---|---|
| Q1 respondida | Modo `automatico`: `sempre` nos 20 primeiros trabalhos de cada projeto, depois só quando há achado; contagem no retrato | §4.3(c); K18; Perguntas |
| Q2 respondida | Padrão `cta.onde = [fala, cartela]`, cartela 2,5 s | §4.3(b); Perguntas |
| Q3 respondida | Físico: fotos reais; digital: molde por IA + capa real (SPEC-018) | Perguntas; SPEC-018 |
| Q4 respondida | Trava continua com três níveis; nível de nascença vem de `FABRICA_TERCEIROS_NIVEL_PADRAO` (sem ela, `fechado`); **nesta instalação `servicos`**; sem exceção: nunca git, nunca publicado como está, só o trecho necessário sai; mensagem de recusa e caminho local valem para quem fechar | §1; §4.3(d); D13–D15; K23–K25b; K26 |

---

## Resposta ao terceiro parecer (2026-12-10)

Nota recebida: **87/100**, 2 bloqueadores (BL1, BL2) e 14 pendências. Conserto único; nada do que o juiz deu como atendido foi reaberto.

| Item | O que mudou | Onde |
|---|---|---|
| BL1 — gasto num vídeo que vai reprovar | Toda etapa paga/externa depende de `mencoes/confirmar` por uma regra só (`kit.proteger_plano`, chamado em `engine.create_job` depois de `recipe.plan`); teste com contador de chamadas pagas = 0 enquanto o portão espera; cada achado com lugar; achado na fala que não será trocada → aviso com custo estimado e `seguir_mesmo_assim` com motivo em todo caminho de aprovar, padrão cancelar; texto na imagem → aviso sem bloquear | §1; §4.2; §4.3(c); D10b; K14, K14b, K14c |
| BL2 — caminhos que pulam o kit | Regra única: proteção vem do projeto ter kit em vigor, aplicada em `engine.create_job`; "sem padrões" desliga só preferências; `acabar`/`narrar`/`traduzir`/`dublar` da CLI passam por `_criar_com_padroes` (conferido, `cli.py:264`); os quatro caminhos do parecer conferidos e listados (M25); `rostos` e `ficha` fora por escrito; guarda pelo registro de receitas | §1; §2 M25–M26; §4.2; D10c; K5; K20b |
| P1 — trava `referencia_nao_sai` | Substituída por `terceiros`, texto pelo nível; nome antigo segue recusado | §4.3(d); K20 |
| P2 — avisos e guardas antigos | Aviso da estimativa e guarda do medidor de enquadramento usam `procedencia.pode_sair`; medidor continua só local, dito assim | §2 M27; §4.3(d); partes C e F |
| P3 — rótulo "estudo — não publicar" | Vale em qualquer nível para fonte `referencia` + receita que não troca a pessoa | §1; §4.3(d); K26 |
| P4 — sintaxe do K24 | `fabrica acabar <fonte_id>` (fonte posicional, projeto vem da fonte; `cli.py:581-583`); o teste roda o comando impresso | §2 M28; K24 |
| P5 — OCR em linhas | Permitidos comparados com o texto juntado do quadro; dublê devolve a cartela em duas linhas no caso (a) | §4.3(c); K17 |
| P6 — forma da conferência no motor | `confere` = elo anterior, `max_tentativas = 1`, `gate_tipo="texto"`, portão no modo `sempre` | §2 M29; K17 |
| P7 — trilha curta | Cartela passa para **depois do som** (resolve sem a trilha precisar saber da duração) | §4.2; §4.3(b); K17 |
| P8 — `legendar` com kit | Mesma cadeia da `acabar`; incluída no K4, K14c, K20b, K26 | §4.3(d); K4 |
| P9 — 20 primeiros com simultâneos | Modo decidido na criação; lado seguro; cada versão conta | K18 |
| P10 — tempo de importação | Máx. 60 quadros por fonte; tempo medido com o K29 | K15; K29 |
| P11 — linhas desatualizadas | M9 `recipes.py:1571`/`:1615`; M14 `personagens.py:103`/`:500`; M21 `ESTADO.md:148`; "44 s" `ESTADO.md:104` | §2; §3 |
| P12 — testes nascem fechados | Dito (M30) + `delenv` no `conftest` | §4.3(d); parte T |
| P13 — imagens por cena na `criar` | Contagem conferida na criação; corte completo na 018 | §4.3(b) |
| P14 — tamanho | Sem mudança (o juiz não reprovou por isso); a proteção saiu de `recipes.py` para `kit.py`, o que alivia a parte E1 | §4.5 |

**Ponto em que segui o juiz por outro caminho:** P7 — em vez de ensinar a trilha a contar a cartela, a cartela vai depois do som (mais simples e sem novo acoplamento).
