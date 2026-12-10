# Fábrica de vídeos — instruções para o Claude

Comece sempre por [ESTADO.md](ESTADO.md): diz onde paramos e qual é o próximo comando.

## Quem manda e como falar

- O dono é o Amandus (fundador, não é desenvolvedor). Responda em português do Brasil simples, sem jargão.
- Você é o líder técnico e dono do código. Decida o que é técnico; pergunte só o que depende dele, sempre com recomendação, nota de 0 a 100 e o efeito de cada opção.
- Ele pode estar ausente. **Nunca pare o projeto esperando resposta**: registre a tarefa em [TAREFAS-DO-AMANDUS.md](TAREFAS-DO-AMANDUS.md) (aparece no painel em "Preciso de você") e siga no que não depende dele.
- Ao fim de cada bloco de trabalho, atualize [ROTEIRO.md](ROTEIRO.md) (aparece no painel em "O que falta"): é por ali que ele vê quanto caminho resta.
- Dê notícias curtas no chat enquanto trabalha.

## Limites que não se negociam

- **Dinheiro:** avisar antes de qualquer cobrança (GPU, API paga, assinatura, novo projeto Supabase). Menor teste útil, com teto. Sem reserva permanente de GPU. Sem cobrança extra do Claude.
- **AutoBrokers é só leitura:** repositório, Supabase, VPS e serviços — nunca editar nem apagar nada.
- **Segredos:** só no `.env` local (fora do git). Em arquivo versionado entra apenas o nome da variável. A API informa presença, nunca valor.
- **Testes nunca publicam** em conta real de rede social.
- **Evidência honesta:** montagem, simulação, arquivo externo e geração por IA são coisas diferentes e aparecem com rótulos diferentes. Um resultado simulado nunca pode parecer real.
- **Vídeos de terceiros** (`VIDEOS EXEMPLOS/`, tudo que é minerado): nunca entram no git e nunca são publicados como estão. Decisão do dono em 2026-12-10: podem ir para placa alugada e para serviços de geração quando isso melhora a qualidade (só o trecho necessário). No motor a trava continua fechada até a SPEC-017 trazer a chave por projeto; até lá, provas com vídeo de terceiros em serviço de fora não rodam pelo motor.
- **Vídeo do próprio dono** (`VIDEOS EXEMPLOS/VIDEO TESTE/`): é dele, entra como fonte `proprio` e pode ir a qualquer serviço que ele autorizou; também não entra no git.

## Régua de qualidade e de custo (pedido do dono em 2026-12-10, corrigido por ele na noite do mesmo dia)

- **As duas coisas juntas, e o preço é obrigatório:** o produto é qualidade nível Higgsfield Genjutsu / Google Flow / Seedance 2.5 ("não dá para dizer que é IA") **custando R$ 2,50 a R$ 3 por minuto de vídeo**. Se for para custar o preço de uma API de ponta, o cliente contrata o Higgsfield direto: aí não existe produto.
- **Produção é código aberto em placa alugada:** o vídeo de produção sai de modelo de pesos abertos rodando em placa paga por tempo, com otimização (menos passos, resolução menor + ampliação, lote). Serviço pago por segundo de vídeo (Kling, Seedance, Pruna, Wan por API) entra **só como régua de comparação**, em teste pequeno e rotulado; nunca vira campeão de produção no catálogo.
- **Toda recomendação de modelo mostra o custo por minuto ao lado da qualidade.** Acima de R$ 3 por minuto não é candidato a produção, por melhor que fique.
- **Onde centavos pagos ainda valem:** custo de uma vez por projeto ou por personagem (ficha, imagem-base reaproveitada em muitos vídeos, mockup do produto) e custo de teste. Custo que se repete em todo vídeo precisa caber na meta.
- **Vídeo meia-boca não engaja:** barato e ruim também não serve. O trabalho de engenharia é chegar na qualidade da régua pelo preço da meta.
- **Aproveitar o que existe:** preferir estruturas prontas e completas de código aberto e melhorar em cima, em vez de reinventar.
- **Perguntas e tarefas do dono vão escritas no chat** (com recomendação e nota), além de `TAREFAS-DO-AMANDUS.md`.
- **GitHub:** repositório privado `Amandico100/fabrica-de-videos`. Enviar (`git push`) depois de cada commit conferido.
- **Troca de chat:** quem decide a hora é o Claude; antes de trocar, deixar `docs/PASSAGEM-DE-CHAT.md` e `ESTADO.md` prontos e avisar o dono com o texto de abertura do próximo chat.

## Como o projeto funciona

- `fabrica/` — motor em Python 3.12: `engine.py` (trabalhos, etapas, tentativas, portões de aprovação), `recipes.py` (receitas), `catalog.py` + `catalogo/modelos.yaml` (capacidade → modelo, um campeão por capacidade, sem queda silenciosa para simulado), `providers/` (um arquivo por provedor), `api.py` (FastAPI, contrato único do painel e do futuro MCP), `cli.py` (linha de comando `fabrica`).
- `web/` — painel (Vite + React + TS + Tailwind), compilado em `web/dist` e servido pela API.
- `dados/` — banco SQLite, artefatos e saídas. Uma instalação = uma pasta. Fora do git.
- `docs/specs/` — SPECs (a 000 é a carta do projeto). `docs/pesquisa/` — relatórios R1–R5. `docs/PROTOCOLO.md` — como trabalhamos.

## Comandos

```bash
cd "/c/Users/amand/Projetos/VÍDEOS EM MASSA"
export PATH="/c/Users/amand/tools/ffmpeg/bin:$PATH"
python -m uv run --extra bancada pytest          # testes (lentos nesta máquina: ~10 min)
python -m uv run --extra bancada ruff check fabrica tests
python -m uv run --extra bancada fabrica --help  # linha de comando
python -m uv run --extra bancada fabrica servir  # painel + API em http://127.0.0.1:8600
cd web && npm run build                          # recompila o painel
cd web && npm run e2e -- <endereço> <vídeo> <imagem> <pasta>   # passeio pelo navegador (ver ESTADO.md)
```

A máquina local é fraca e o antivírus deixa cada processo lento: rode testes em segundo plano, um conjunto por vez, e não faça laços de espera.

## Regras de código

- Toda capacidade nova entra pelo catálogo; nada de modelo escolhido direto no código da receita.
- Toda tentativa registra provedor, modelo, tempo, custo, base do custo e classe de evidência.
- Mudança de comportamento nasce com teste. `ruff check` e `pytest` verdes antes de commit.
- Mensagens de erro que chegam ao fundador são em português e dizem o que fazer.
