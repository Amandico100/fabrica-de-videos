# SPEC-015 · Criar por referência (estilo Genjutsu)

**Estado:** implementada · **Aberta em:** 2026-12-10 · **Nível:** NORMAL (gasta centavos só nos quadros-chave pagos, com teto)

Orçamento da prova: **até US$ 0,30**. Gasto: **US$ 0,1026** (📊 medido pelo uso que a OpenAI devolveu).

Referência de produto: Higgsfield Genjutsu. A pessoa manda um vídeo e imagens de referência, escolhe "trocar um elemento" ou "manter só o movimento", escreve o que muda, vê o custo antes, gera várias versões e compara antes e depois arrastando uma barra.

## Resultado para o fundador

No painel, em **Novo trabalho**, aparece "O que você quer fazer?" com um cartão por receita. O principal é **"Refazer um vídeo com o meu personagem"**. Nele escolho o vídeo, o jeito de refazer (dois cartões), o personagem (com foto), as referências da biblioteca (roupa, cenário, objeto, com foto), escrevo a frase do que muda e digo quantas versões quero (1 a 4). À direita vejo **o custo antes de criar** ("até US$ X, cerca de R$ Y"), o que é de graça, o que é simulação e os avisos (modelo sem chave, teto curto). Depois de criar, a tela do trabalho mostra as versões lado a lado e uma **barra de arrastar** entre o original e o novo, no quadro-chave e no vídeo final (os dois vídeos tocam juntos).

## O que entra

1. **`modelar` com referências** (`fabrica/recipes.py`, `_plan_modelar`). Parâmetros novos: `referencias` (ids da biblioteca do projeto; a API confere o projeto e grava `referencias_por_papel`), `instrucao` (frase do que muda) e `modo`: `trocar` (padrão) ou `movimento`. As referências entram como entradas extras do quadro-chave (`roupa`, `cenario`, `objeto`, `produto`, `outro`). `instrucao` e `modo` vão nos parâmetros do quadro-chave; `modo` também vai para a etapa de vídeo (o `hf-wan22-animate` usa "Pose Retarget" no `movimento`; os outros ignoram). Nomes antigos `substituir`/`recriar` continuam valendo. Personagem continua opcional: sem ele, referência ou frase sozinhas também geram quadro-chave e a pessoa do vídeo fica. **Sem os parâmetros novos, o plano é o mesmo de antes** (teste).
2. **Pedido ao modelo de imagem** (`providers/_imagem_por_referencia.py`, classe `Quadro`): personagem opcional quando há referência ou frase; textos novos para `trocar` (muda só o que foi pedido) e `movimento` (fica só o movimento, a pose e a câmera; roupa e cenário saem das referências). Sem `modo`, o texto é o de antes.
3. **Várias versões**: `params.versoes` de 1 a 4. A API cria um trabalho por versão com o mesmo `lote`, `versao_lote` e sementes diferentes (base + 1000 por versão). O motor não mudou. `GET /api/trabalhos/{id}` devolve `lote` com as irmãs e seus quadros prontos.
4. **Custo antes de gerar**: `POST /api/trabalhos/estimar`, mesmo corpo da criação. Monta o plano dentro de uma transação, chama `estimate_cost` do provedor escolhido em cada etapa paga e desfaz tudo (nada gravado). Etapa de vídeo de tomada que ainda não existe é estimada pela duração da tomada. Devolve etapas agrupadas, total por versão e total "até US$ X (R$ Y)", o que é grátis, o que é simulação (nunca conta como grátis), o que não deu para estimar (com o motivo) e avisos: modelo sem chave, vídeo de terceiros com modelo externo, teto desligado ou menor que a estimativa.
5. **Imagens demais** no pedido de quadro-chave viram erro claro antes de gastar, pelo limite do provedor escolhido (Gemini: 14 no total e 10 sem ser personagem; OpenAI: 16; sem limite declarado: 14).
6. **Formulário desenhado pelas receitas**: `/api/receitas` devolve `campos` e `precisa_de_fonte`; `/api/catalogo` devolve `chave` (nome da variável do .env) e `chave_presente`. `Campo` ganhou `rotulos` (rótulo de cada opção). `campos` preenchidos em `modelar`, `acabar`, `legendar`, `narrar` e `traduzir`. O painel desenha qualquer receita com `campos` (inclusive as novas `criar` e `dublar`, que já aparecem). Modelo pago sem chave aparece desligado com o motivo. Pré-seleção: campeão se der para usar, senão o primeiro candidato utilizável.
7. **Corpo da criação** aceita `projeto` (slug) no lugar de `fonte_id` para receitas sem vídeo; personagem de outro projeto é recusado.
8. **Comparar antes e depois** (`web/src/Comparar.tsx`): barra de arrastar com mouse, dedo e teclado (setas, Shift+setas, Home/End), para o quadro-chave (duas imagens) e para o vídeo final (dois vídeos no mesmo tempo, tocar/pausar e posição juntos; som do vídeo novo).

## O que fica de fora

- Comando de linha de comando para as referências da biblioteca (a CLI segue com `--referencia` do personagem; referências só pela API e pelo painel).
- Escolher a versão vencedora num botão (hoje: abrir a versão e aprovar o quadro dela).
- Vídeo com movimento por IA: não há modelo de vídeo com chave; os trabalhos param no portão do quadro.
- Mostrar/ocultar campo conforme outro (ex.: estilo da legenda só com legendas ligadas).

## Aceite

| # | Prova | Como se mede |
|---|---|---|
| H1 | Referências chegam por papel à etapa de quadro-chave; instrução e modo nos parâmetros; modo na etapa de vídeo | teste automático |
| H2 | Sem os parâmetros novos, o plano fica igual ao de antes (chaves, entradas e parâmetros) | teste automático |
| H3 | Só referência, sem personagem: quadro-chave sem `personagem`, com portão | teste automático |
| H4 | `versoes=3` cria 3 trabalhos com o mesmo lote e sementes diferentes; 5 é recusado | teste automático |
| H5 | Estimar: pago com chave, sem chave (aviso), teto curto e teto zero (aviso), receita grátis, sem modelo; nada gravado | teste automático |
| H6 | Referência de outro projeto recusada; imagens demais recusadas antes de gastar | teste automático |
| H7 | Texto enviado ao modelo segue o modo; sem modo, igual ao de antes | teste automático |
| H8 | Painel: passo 1, formulário da `modelar`, custo, versões, barra no quadro e no vídeo, pelo navegador | `web/e2e/fluxo.mjs` |
| H9 | Prova real paga: troca de roupa por referência em 2 versões, parada no portão | quadros olhados ao lado do original |

## Riscos

- **Estimativa da OpenAI erra para cima** (preço por imagem não publicado): estimado US$ 0,093, cobrado US$ 0,051 por quadro.
- **Modelos de vídeo ignoram `modo`** por enquanto; o "manter só o movimento" vale no quadro-chave.
- **Enquadramento**: o modelo de imagem tende a aproximar a câmera; o quadro novo não fica idêntico ao original (ver Conferência).
- **Sementes**: a OpenAI não aceita semente; as versões variam porque cada chamada é diferente, não pela semente.
- **Arquivos compartilhados**: `recipes.py` e `_imagem_por_referencia.py` também são editados por outros construtores; as mudanças aqui foram pontuais.

## Conferência

| Item | Medido? | Resultado |
|---|---|---|
| H1–H7 | 📊 `tests/test_criar_por_referencia.py` (11 testes) + `test_api`, `test_engine`, `test_openai_imagem`, `test_gemini_imagem`, `test_referencias` | verdes em 2026-12-10 |
| H8 | 📊 `npm run e2e` em instalação separada, só simulados, sem chaves e teto 0 | passou; capturas olhadas |
| H9 trabalhos | 📊 `job_cefc4a72b120` e `job_e3d36aa5c594` (lote de 2), fonte licenciada `src_262264050c71`, tomada 0, `openai-quadro` | os dois parados no portão, sem aprovar |
| H9 custo | 📊 | estimado US$ 0,0931 por quadro (US$ 0,1862 no total); registrado US$ 0,0513 + 0,0513 = **US$ 0,1026**; 18 s por quadro |
| H9 resultado | 📊 olhado em `dados/insumos/prova3/comparar_roupa.jpg` | roupa trocada nas duas versões (jaqueta rosa felpuda e blusa magenta, fiel à referência); rosto parecido com o Pablo; boca aberta no meio da fala como no original; mãos na mesma região; câmera mais próxima que no original (cabeça maior) e o fundo de caixas de cereal mantido, mas reenquadrado |
| Referência de roupa | 📊 | recorte do tronco (sem rosto) de um quadro do Mixkit 42308, licenciado |
| Vídeo final com IA | não medido | não há modelo de vídeo com chave |
