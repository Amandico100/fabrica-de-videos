# SPEC-002 · Painel: abrir o resultado, assistir, pedir alteração

**Estado:** construída; falta conferência humana dos cliques · **Aberta em:** 2026-12-09 · **Nível:** PADRÃO

## Resultado para o fundador

Abro `http://127.0.0.1:8600`, escolho o projeto, envio um vídeo, escolho o personagem e clico em "Modelar". Acompanho tomada por tomada, aprovo ou peço correção do quadro-chave, assisto original × novo lado a lado e vejo quanto custou. Não preciso saber o que é ComfyUI, GPU ou fila.

## Quem usa

Um fundador que não é desenvolvedor. Tudo em português do Brasil, sem jargão. Onde houver termo técnico inevitável, uma frase explica.

## Telas

1. **Início** — projetos em cartões (nome, nicho, nº de fontes/personagens/trabalhos), botão "Novo projeto", e uma faixa de números gerais (trabalhos por estado, custo total em R$, tempo de máquina).
2. **Projeto** — abas: *Fontes* (vídeos importados, com o selo de direitos), *Personagens* (imagens de referência), *Trabalhos* (lista com estado, evidência, custo), *Novo trabalho*.
3. **Enviar fonte** — arquivo + título + **direitos de uso obrigatório**, com a explicação de cada opção:
   - `proprio`: gravado ou criado por mim · `licenciado`: banco de imagens ou autorização por escrito · `sintetico`: gerado por IA aqui · `referencia`: vídeo de terceiros, só para estudo.
4. **Novo trabalho ("Modelar vídeo")** — escolher fonte (mostra as tomadas) → escolher personagem → opções simples (roupa, cenário novo, resolução, "quero aprovar cada quadro antes do vídeo") → *Avançado*: qual modelo usar em cada etapa, vindo do catálogo, com o estado (campeão/candidato/bancada) visível.
5. **Trabalho** (a tela principal):
   - Cabeçalho: estado, **selo de evidência** (MONTAGEM cinza · SIMULADO vermelho bem visível · EXTERNO âmbar · GENERATIVO verde), custo em R$, tempo de máquina, versão, R$/minuto.
   - Player grande: comparação lado a lado, com alternância *Comparar / Só o novo / Só o original*.
   - Linha de tomadas: um cartão por tomada com quadro original × quadro-chave, estado de cada etapa, e ações **Aprovar quadro** e **Pedir correção** (caixa de texto livre: "corrija a mão", com escolha opcional de outro modelo).
   - Histórico de tentativas por etapa (modelo, tempo, custo, erro legível) — recolhido por padrão.
   - Falha mostra o motivo em português e o botão **Tentar de novo**.
   - Atualiza sozinho enquanto o trabalho roda.
6. **Catálogo** — tabela capacidade × modelo × estado × licença × custo, somente leitura.
7. **Preciso de você** — as tarefas que só o fundador pode fazer (criar conta, pôr crédito, decidir uma regra), vindas de `TAREFAS-DO-AMANDUS.md` pela API. Cada tarefa mostra para quê serve, custo máximo, tempo dele, minha recomendação com nota, o passo a passo e um botão **Feito**. O menu mostra quantas estão abertas. Nada nesta tela bloqueia o resto do painel.
8. **O que falta** — o caminho inteiro até os 200 vídeos por dia, vindo de `ROTEIRO.md` pela API: cada etapa com selo (*pronto*, *em andamento*, *esperando você*, *a fazer*), o que ela entrega, do que depende e o tamanho estimado. Uma barra no topo resume quantas etapas estão em cada situação. Situação desconhecida nunca aparece como pronta.

## Regras

- O painel fala **só** com a API (`fabrica/api.py`); nenhuma regra de negócio no navegador.
- Um resultado simulado nunca pode parecer real: selo vermelho no cabeçalho e no cartão da lista.
- Nenhum segredo no navegador. A API só informa presença de token.
- Leve: roda num laptop de 8 GB. Sem bibliotecas pesadas de componentes.

## Critérios de aceite

| # | Critério |
|---|---|
| B1 | `npm run build` gera `web/dist` sem erros e `tsc --noEmit` passa |
| B2 | `fabrica servir` entrega o painel na raiz e a API em `/api` |
| B3 | Fluxo completo pelo navegador com provedores simulados: criar projeto → enviar vídeo → criar personagem → modelar → ver comparação → pedir correção numa tomada → ver a versão subir |
| B4 | Trabalho com portão: o botão "Aprovar quadro" libera o vídeo daquela tomada |
| B5 | Teste automático da API cobre o mesmo fluxo (`tests/test_api.py`) |
| B6 | A tela "Preciso de você" lista as tarefas do arquivo e o botão "Feito" marca `[x]` no próprio arquivo |
| B7 | A tela "O que falta" lista as etapas de `ROTEIRO.md` com a situação de cada uma e a contagem por situação |

## Conferência (2026-12-09)

| # | Situação | Como foi conferido |
|---|---|---|
| B1 | 📊 passa | `npm run build` (inclui `tsc --noEmit`) sem erros |
| B2 | 📊 passa | servidor real: `/` devolve o painel, `/api/saude` responde, chamada com outro `Host` é recusada |
| B3 | 📊 passa, clicando num navegador de verdade | `web/e2e/fluxo.mjs` (Edge, 11 passos, instalação separada só com simulados): criar projeto → enviar vídeo (botão travado sem direitos) → personagem → modelar → aprovar quadros → comparação com selo SIMULADO → correção na tomada 1 → versão 2. Sem erro de console nem resposta 500 |
| B4 | 📊 passa, clicando num navegador de verdade | mesmo passeio: "Aprovar quadro" numa tomada e "Aprovar todos" nas demais; o vídeo só sai depois |
| B5 | 📊 passa | `tests/test_api.py` (6 testes) |
| B6 | 📊 passa pela API; tela conferida por foto | `test_pendencias_do_fundador`; a tela mostra as 8 tarefas com campos e passos |
| B7 | 📊 passa | `test_roteiro_o_que_falta` + o passeio abre a tela e encontra as etapas "Esperando você" |

As telas Início, Trabalho, Preciso de você e Novo trabalho foram abertas num navegador sem janela e fotografadas: renderizam certo, o selo SIMULADO aparece em vermelho no cabeçalho e a comparação sai com o rótulo queimado na imagem. **O que falta:** o olhar do fundador (clareza dos textos e do caminho) e a mesma conferência com um trabalho de IA de verdade, quando houver token.

## Estado da arte que modelamos

- **Higgsfield** (projetos, personagens reutilizáveis, catálogo de apps): modelamos a organização por projeto e a ideia de "apps" sobre uma base comum; rejeitamos o sistema de créditos.
- **Google Flow** (cenas e "ingredientes"): modelamos a linha de tomadas com ingredientes por cena.
- **Frame.io / revisão de vídeo**: modelamos o comentário preso a um trecho ("corrija essa mão" na tomada 3).
