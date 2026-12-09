# SPEC-001 · Do vídeo importado ao vídeo transformado, com refação de um trecho

**Estado:** em execução · **Aberta em:** 2026-12-09 · **Nível:** PADRÃO (risco 2: nada é publicado nem cobrado; reversível)

## Resultado para o fundador

Eu entrego um vídeo e um personagem; a fábrica divide em tomadas, cria o quadro-chave de cada uma, me deixa aprovar, transforma, remonta e me mostra original × novo lado a lado, com o custo. Se um trecho ficou ruim, peço a correção só dele.

## Critérios de aceite

| # | Critério | Como se prova | Estado em 2026-12-09 |
|---|---|---|---|
| A1 | Importar um vídeo mede e divide em tomadas pelos cortes | `test_importar_divide_em_tres_tomadas` | 📊 passa |
| A2 | Um comando leva da fonte ao vídeo final + comparação lado a lado | `test_fio_completo_entrega_video_e_comparacao` | 📊 passa |
| A3 | Sem modelo aprovado, a troca **falha com motivo claro** e nunca simula em silêncio | `test_sem_campeao_...` | 📊 passa |
| A4 | Resultado com etapa simulada é rotulado SIMULADO (no vídeo e no resumo) | `test_resultado_simulado_...` | 📊 passa |
| A5 | Refazer uma tomada reexecuta só ela e o que depende dela; o custo do descarte fica na conta | `test_refazer_uma_tomada_preserva_as_outras` | 📊 passa |
| A6 | Com personagem, cada tomada ganha quadro-chave; com portão ligado o vídeo só roda após aprovação | `test_portao_segura_o_video_...` | 📊 passa |
| A7 | Quadro-chave **generativo real** (personagem na pose e cena da tomada) | arquivo em `dados/insumos/prova1/comparar_quadros.jpg` | ⚠️ parcial: a imagem existe (FLUX.2 klein 4B, 13 s, US$ 0), mas foi gerada **fora do motor** e entregue como arquivo — no banco está como `externo`. Falta uma tentativa `generativo` registrada pelo motor (depende de `HF_TOKEN`) |
| A8 | **Clipe de vídeo transformado de verdade** ao lado do original | `fabrica aprovar job_f702b8f48d41` | ⏳ bloqueado: cota anônima do Hugging Face esgotada; falta `HF_TOKEN` |
| A9 | Custo e tempo medidos por tentativa, com R$/minuto de vídeo | resumo do trabalho | 📊 medido para CPU; ⏳ GPU depende de A8 |
| A10 | Painel web: abrir o resultado, assistir, pedir alteração | SPEC-002 | construído; falta conferência em navegador |
| A11 | Nenhuma falha deixa etapa presa em "rodando": erro antes, durante ou depois do modelo vira tentativa falha com motivo; queda do programa é recuperada | `test_falha_ao_guardar_...`, `test_etapa_presa_em_rodando_...` | ver "Revisão independente" |
| A12 | O mesmo trabalho nunca roda em dois lugares (painel e linha de comando) | `test_o_mesmo_trabalho_nao_roda_em_dois_lugares` | idem |
| A13 | Modelo pago só roda com teto definido, nunca passa dele, e custo de tentativa perdida não some | `tests/test_gastos.py` | idem |
| A14 | O rótulo do resultado é o pior entre as etapas: externo nunca vira generativo; rótulo desconhecido vale simulado | `test_rotulo_do_resultado_e_sempre_o_pior` | idem |
| A15 | O clipe gerado volta com a duração, a taxa de quadros e o **som** do original | `test_conformar_devolve_som_e_duracao_do_original` | idem |

## O fio (do primeiro byte ao último)

`cli.importar` → `services.import_source` (ffprobe + cortes + depósito) → `cli.modelar` → `engine.create_job` (receita `recipes._plan_modelar` gera o plano) → `engine.run_job` → por tarefa: `catalog.choose` → `providers.<x>.run` → `artifacts.put_file` → `Attempt` → … → `final/montar` + `final/comparar` → `cli._export` copia para `dados/saidas/<trabalho>/vN/`.

## Prova real desta SPEC (material e permissões)

- Atuação: clipe Mixkit nº 42323 (licença gratuita Mixkit, permite modificação), primeiros 5 s — mulher falando para a câmera, mãos cruzando o corpo, aproximação até close. Escolhido por ser difícil.
- Personagem: "Pablo", **sintético e original**, gerado por Z-Image-Turbo (Apache-2.0).
- Nenhum vídeo de terceiros da pasta `VIDEOS EXEMPLOS` foi enviado a serviço externo; eles serviram só de régua visual local.

## Fora do escopo (vira pendência)

Voz, boca, legenda, camadas, juiz automático, lote, publicação — SPECs 004 a 011.

## Decisões

| # | Decisão | Nota | Alternativa (nota) |
|---|---|---|---|
| 1 | Unidade de trabalho = tomada entre cortes | 92 | vídeo inteiro de uma vez (55): impossível refazer só um trecho |
| 2 | Quadro-chave como etapa própria com portão humano | 94 | mandar só a foto do personagem ao modelo de vídeo (70): pior identidade e sem controle de roupa/cenário |
| 3 | Banco local SQLite + pasta de artefatos | 88 | novo projeto Supabase (72): +US$ 10/mês e instalação de cliente mais complexa |
| 4 | Primeira prova em demonstrações gratuitas do Hugging Face | 85 | alugar GPU já (70): exige cartão e gasto antes de saber se o método funciona |
| 5 | Provedor "arquivo": aceitar resultado feito fora | 86 | só aceitar o que a fábrica gera (60): desperdiça fichas feitas em ferramentas melhores |

## Revisão independente (2026-12-09)

Dois agentes novos, só leitura, sem ver a conversa de quem construiu, em paralelo e às cegas.

**Juiz — nota 55/100** para "a SPEC-001 está pronta como escrita". O que derrubou: A7 registrado como `externo` (não `generativo`), A8 não feito, e três falhas na máquina de estados.

**Time vermelho — 15 achados** (6 altos). Os graves coincidiram com os do juiz.

| Achado | Gravidade | O que foi feito |
|---|---|---|
| Etapa presa em "rodando" para sempre se algo falha depois do modelo, ou se o programa cai | alto | Corrigido: toda falha vira tentativa falha; recuperação ao iniciar o servidor e ao rodar o trabalho (A11) |
| Banco travado ao enviar vídeo enquanto outro trabalho roda | alto | Corrigido: análise do vídeo acontece antes da primeira escrita; espera de 30 s entre escritas |
| Mesmo trabalho rodando em dois processos (cobrança dupla) | alto | Corrigido: trava de arquivo por trabalho (A12) |
| Teto de gasto dependia de cada provedor e não via cobrança de tentativa que falhou | alto | Corrigido: o motor aplica o teto a qualquer provedor pago e deixa a estimativa reservada na tentativa (A13) |
| Envio de "imagem" podia guardar uma página e servi-la de volta | alto | Corrigido: lista de extensões, imagem relida e regravada como PNG, `nosniff`, limite de tamanho |
| Sem login: exposto na rede, qualquer aparelho comandaria a fábrica | alto fora do localhost | Mitigado: só responde como máquina local; `servir` recusa outro endereço. Login fica para a SPEC de empacotamento |
| `externo` + `generativo` aparecia como `generativo` | médio | Corrigido (A14); a comparação lado a lado leva o rótulo queimado na imagem |
| Tomada acima de 20 s cortada sem aviso; voz sumia do vídeo final | médio | Corrigido: tomadas longas divididas na importação (10 s); etapa "ajustar" devolve som e duração (A15) |
| Gasto em massa por padrão (portão desligado, aprovar tudo com corpo vazio, resolução mais cara) | médio | Corrigido: portão ligado por padrão, aprovar tudo só com `todas: true`, resolução padrão a mais barata |
| Arquivo de tarefas podia ser sobrescrito na linha errada | médio | Corrigido: mesma divisão de linhas na leitura e na gravação; gravação atômica |
| Segredo podia aparecer em erro ou em `repr` | baixo | Corrigido: `SecretStr`, limpeza do texto de erro antes de gravar |
| Chamada ao Hugging Face sem prazo travaria a fila | baixo | Corrigido: prazo de 20 min |
| Direitos da fonte não apareciam na exportação | médio | Corrigido: `direitos_da_fonte` no resumo, aviso `NAO-PUBLICAR.txt`, faixa no painel |

**Ficou aberto, de propósito:**

- Refazer um recorte que sai idêntico ainda refaz o que vem depois (otimização; sem risco de erro, só de custo, e o teto cobre).
- Tentativa paga que falha fica com o custo **estimado**, não o real: a soma erra para cima. O valor certo vem da fatura do provedor.
- Sem login no painel: só máquina local até a SPEC de empacotamento.
- Rejulgar depois de A7/A8 rodarem dentro do motor. Meta: 90 ou mais.

## Segundo parecer independente (2026-12-09, depois das correções)

Juiz novo, sem contexto, só leitura, sobre o commit `d182ffc`: **74/100** (antes 55). Sem bloqueador grave para uso na máquina local. A12, A14 e A15 confirmados como corrigidos; A11 e A13 ficaram parciais e foram fechados nesta rodada:

| Achado do segundo parecer | Gravidade | O que foi feito |
|---|---|---|
| Entrega de quadro gravava o arquivo antes de conferir trabalho e etapa, e usava texto do navegador no nome da pasta | médio | Corrigido: confere antes de gravar; pasta e nome vêm do banco. Teste cobre pedido errado e caminho com `..\` |
| Página de terceiros aberta no mesmo navegador conseguia mandar formulário para a fábrica | médio | Corrigido: pedido que altera algo é recusado quando o navegador informa outra origem (`Sec-Fetch-Site`, `Origin`) |
| Dois processos podiam ler a mesma soma de gasto e passar os dois do teto | médio | Corrigido: conferir o teto e gravar a reserva acontecem sob uma trava única da instalação |
| Custo gravado podia ficar abaixo da reserva depois do sucesso | médio | Corrigido no motor: em provedor pago fica o **maior** entre o informado e o reservado |
| Erro com texto parecido com "sem saldo" apagava cobrança mesmo depois de o pedido ser aceito | baixo-médio | Corrigido: só zera a reserva se o fal ainda não tinha aceitado o pedido |
| Catálogo dizia "pago" mas a soma do teto só via quem se declara pago no código | baixo | Corrigido: o motor recusa a divergência; teste de guarda percorre o catálogo |
| Aviso de progresso que falhava deixava etapa "rodando" | baixo | Corrigido: aviso é cortesia, nunca derruba a etapa |
| Recuperação não via etapa presa em trabalho "pendente" nem tentativa órfã de etapa desatualizada | baixo | Corrigido: a recuperação olha etapas e tentativas, não só o estado do trabalho |
| `[::1]` nunca casava com o filtro de endereço | baixo | Removido: o painel atende em `127.0.0.1` e `localhost` |

**Continua aberto (anotado, sem risco de dinheiro):** sobras no depósito quando a guarda do resultado falha no meio; criação do cliente do Hugging Face sem prazo; `refazer` pela linha de comando não confere a trava antes de mexer; testes de Ctrl+C e de dois processos reais disputando o teto. Próximo julgamento: depois de A7/A8 rodarem dentro do motor.
