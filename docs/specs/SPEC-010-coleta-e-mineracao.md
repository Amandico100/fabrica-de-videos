# SPEC-010 · Coleta e mineração de vídeos de referência

**Estado:** implementada · **Aberta em:** 2026-12-09 · **Nível:** NORMAL (não gasta dinheiro; só lê dados públicos)

Orçamento: **US$ 0** — o coletor (`yt-dlp`, licença Unlicense) roda nesta máquina.

## Resultado para o fundador

Dentro do projeto, na aba **Mineração**, colo o endereço de um perfil ou canal que faz sucesso no meu nicho e clico em **Acompanhar**. Alguns minutos depois vejo os vídeos dele numa tabela, do mais "fora da curva" para o menos, com um selo (**Estourou** / **Acima do normal** / **Normal**), visualizações, curtidas, comentários, data e duração. Clico em **Baixar como referência** nos melhores e eles viram vídeos de origem do projeto, marcados como "referência" (de terceiros, só estudo). Também posso colar o endereço de um vídeo solto e baixá-lo.

**O que NÃO funciona hoje (ou não foi provado):** só o YouTube foi testado de verdade. **TikTok e Instagram ainda não foram testados de verdade; podem pedir login.** **O painel de ponta a ponta ainda não foi percorrido no navegador** (a prova real foi pela linha de comando). Para apagar um vídeo já baixado existe comando e rota na API desde 2026-12-10, mas ainda não há botão no painel.

## O que entra

1. **Capacidades novas no catálogo**: `collect.list` (lista vídeos e métricas públicas, sem baixar) e `collect.download` (baixa um vídeo). Campeãs: `ytdlp-listar` e `ytdlp-baixar`, provedor `yt-dlp` (`externo = False`: traz dados para cá, não envia mídia nossa para fora). O resto do código chega ao coletor pelo catálogo: trocar de coletor = trocar o campeão.
2. **Serviço `fabrica/coleta.py`** (não é trabalho do motor: não transforma vídeo). Registra em cada coleta o provedor, o modelo do catálogo, a versão, o tempo e a data.
3. **Dados**: tabelas `perfis` e `videos_minerados` (únicas por projeto + plataforma + id externo: recolher de novo atualiza, não duplica). Métrica desconhecida fica **nula** ("não informado"), nunca zero. Coluna nova `sources.meta` guarda a origem do vídeo baixado (endereço, autor, perfil, métricas, data da coleta).
4. **Pontuação "fora da curva"**: `vezes_a_mediana = visualizações ÷ mediana do perfil` (mínimo de 5 vídeos com visualização conhecida; senão, nulo com motivo) e `visualizações por dia` desde a publicação. Estourou ≥ 5×, acima do normal ≥ 2×, normal abaixo disso (constantes com nome em `coleta.py`). **É uma regra simples, não um estudo estatístico**: a mediana dos últimos vídeos recolhidos faz o papel de "normal" daquele perfil, sem corrigir por idade do vídeo nem por tendência.
5. **Baixar**: até 1080p (sem um motor de JavaScript instalado, o YouTube esconde formatos e o download cai para 480p, como no 2º download da prova), mp4, para `dados/coleta/` (fora do git), com limites de 180 s e 200 MB (parâmetros). Registra a fonte pelo mesmo `services.import_source` da importação comum, com direitos **sempre** `referencia`. Baixar de novo o mesmo vídeo devolve a fonte existente.
6. **Erros em português**: rede pediu login/idade/"não sou robô", privado, removido, endereço não reconhecido, sem internet. Cookies opcionais por `FABRICA_COOKIES_FILE` (segredo: caminho e conteúdo nunca aparecem em mensagem; entram no `scrub()`).
7. **Linha de comando**: `fabrica coletar perfil <endereço> -p <projeto> [--limite 30]`, `fabrica coletar lista -p <projeto> [--so-estourados]`, `fabrica coletar baixar <endereço|vmn_...> -p <projeto>`.
8. **API**: perfis (listar, cadastrar, remover, recolher em segundo plano com situação `coletando`/`pronto`/`erro`), vídeos minerados (filtro "só estourados"), baixar minerado e baixar avulso.
9. **Painel**: aba **Mineração** no projeto, com aviso fixo sobre vídeos de terceiros.

## O que fica de fora

- Coleta agendada (todo dia sozinha) e histórico de métricas ao longo do tempo (guardamos só a última foto).
- Estatística de verdade (corrigir pela idade do vídeo, sazonalidade, comparação entre perfis).
- Contornar qualquer proteção (login, captcha, bloqueio), proxy, várias coletas ao mesmo tempo.
- Baixar perfil inteiro de uma vez; vídeos acima de 3 min ou 200 MB sem mudar o limite.
- Transcrever/analisar os vídeos baixados automaticamente (fica para a etapa de modelagem).
- **Não funciona hoje, com todas as letras:** TikTok e Instagram ainda não foram testados de verdade (só com coletor falso); podem pedir login. O painel de ponta a ponta (Acompanhar → tabela → Baixar) ainda não foi percorrido no navegador. Apagar um vídeo baixado (fonte) pelo painel ou pela linha de comando.

## Aceite

| # | Prova | Como se mede |
|---|---|---|
| G1 | Pontuação: mediana, menos de 5 vídeos → nulo com motivo, nulo não vira zero, limites 2× e 5× | teste automático |
| G2 | Plataforma deduzida do endereço; canal do YouTube vai para a aba Vídeos | teste automático |
| G3 | Recolher duas vezes atualiza as métricas sem duplicar | teste automático (coletor falso) |
| G4 | Baixar cria fonte `referencia` com origem gravada; a segunda vez devolve a mesma fonte | teste automático |
| G5 | Recusa acima de 180 s / 200 MB, antes de baixar | teste automático |
| G6 | Erros traduzidos (login, privado, removido, sem internet, endereço) sem vazar o caminho dos cookies | teste automático |
| G7 | Fonte baixada é recusada por provedor `externo` (trava de terceiros) | teste automático |
| G8 | API: cadastrar, recolher em segundo plano, listar, baixar; pedido de outro site é recusado | teste automático |
| G9 | Prova real num canal público de licença aberta, sem login | uma vez, à mão |
| G10 | **(a fazer)** Perfil de 30 vídeos acompanhado e recolhido **pelo painel**, no navegador, até a tabela e um "Baixar como referência", com o tempo medido | 📊 passeio pelo navegador + relógio |

## Riscos

- **As redes mudam e bloqueiam.** YouTube, TikTok e Instagram mudam as páginas com frequência; o `yt-dlp` acompanha, mas pode quebrar de um dia para o outro. Remédio: atualizar o pacote. Se a rede bloquear ("não sou robô"), a fábrica para e diz isso; não tenta contornar.
- **Termos de uso.** Baixar do YouTube **contraria os termos de uso da plataforma mesmo quando o vídeo tem licença aberta** (a licença dá direito sobre a obra, não libera a ferramenta de download); TikTok e Instagram têm regra parecida. Por isso o vídeo entra só como referência de estudo, não sai da máquina (a trava do motor recusa provedor externo) e o que se publica é sempre o vídeo novo.
- **Bloqueio cai na casa do fundador.** A coleta sai do endereço de internet desta máquina; se a rede bloquear por excesso de pedidos, o bloqueio (captcha, "não sou robô", lentidão) atinge o endereço da casa do fundador, inclusive o uso pessoal dele naquela rede. Por isso há pausa entre pedidos e uma coleta por vez.
- **Dados de criadores (LGPD).** Guardamos nome do perfil, autor, título, métricas públicas e data de cada vídeo minerado, no banco local, sem prazo de validade automático. Para apagar: **remover o perfil** (painel ou API `DELETE /api/perfis/{id}`) apaga o perfil e os vídeos minerados **não baixados**; os **baixados** continuam como fontes do projeto (com a origem gravada em `sources.meta`) e o arquivo fica em `dados/` — desde 2026-12-10 dá para apagá-los pela linha de comando (`fabrica coletar apagar <id do vídeo ou do perfil> [--com-baixados] --sim`) ou pela API (`POST /api/coleta/apagar`, com a palavra de confirmação "APAGAR"): sai o registro minerado, a fonte de referência que nenhum trabalho usa e o arquivo do depósito, se mais nada aponta para ele; se algum trabalho usa a fonte, a fábrica recusa e diz quais. **Ainda não há botão no painel.**
- **Login.** Instagram costuma exigir; TikTok às vezes. Cookies de uma conta secundária resolvem, mas a conta pode ser bloqueada. Tarefa do fundador só quando for preciso.
- **Métricas públicas são aproximadas** (a rede arredonda ou esconde curtidas). Por isso aparecem com a data da coleta.

## Conferência

Legenda: 📊 **medido** (um instrumento mediu) · 🧮 **calculado** (não se aplica: custo zero) · 💭 **estimado**. **Parcial** = cumprido só com coletor falso ou só em parte.

| Item | Situação | Resultado |
|---|---|---|
| G1–G8 | 📊 testes automáticos (`tests/test_coleta.py`, 25 testes, sem rede) | verdes em 2026-12-09 |
| G9 no geral | **parcial** | só YouTube, só pela linha de comando. **Licença do canal não conferida; a prova só leu dados públicos e baixou um vídeo curto como referência de estudo** |
| G10 | **a fazer** | — |
| G9 listar (aba Vídeos) | 📊 YouTube `@BlenderOfficial`, limite 15, sem login | 15 vídeos em 57 s (≈ 3,8 s por vídeo com a pausa de 1,5 s); sem bloqueio. Preenchidos em todos: visualizações, curtidas, comentários, duração, data, título, autor; seguidores do canal = 1.260.000. Nulos: nenhum. 2 estouraram (46× e 7,9×), 4 acima do normal |
| G9 listar (aba Shorts) | 📊 `@BlenderOfficial/shorts`, limite 5 | 5 vídeos em 30 s, mesmas métricas preenchidas; 1 estourou (5,1×) |
| G9 baixar | 📊 short de 22 s ("Stay in touch with your Blender") | 6,7 s; 1,09 MB; 608×1080 mp4; 3 tomadas; fonte `referencia` com origem gravada; pasta de download vazia depois; baixar de novo pelo endereço devolveu a mesma fonte em 0,1 s |
| 2º download (2026-12-10, para a régua de fala humana das SPECs 006/014) | 📊 `fabrica coletar baixar`, short "About the memes" do mesmo canal | 33,0 s; 8,6 MB; 77,2 s; **480×854** (o yt-dlp avisou que, sem um motor de JavaScript instalado, alguns formatos do YouTube somem — por isso não veio 1080p); 15 tomadas; fonte `src_8f4351f43546` `referencia`. O YouTube informou licença CC-BY para este vídeo (dado da página, não conferido por nós) |
| Apagar e endereços (correções de 2026-12-10) | 📊 testes automáticos em `tests/test_defeitos_abertos.py`, sem rede | apagar vídeo minerado, perfil e fonte baixada sem uso; recusa quando há trabalho usando. Endereço interno em 13 formas de escrever, nome que aponta para IP público e interno ao mesmo tempo e nome que não resolve: todos recusados. O yt-dlp só carrega os extratores de YouTube, TikTok e Instagram (sem o genérico) e reconfere o endereço final antes de baixar. **Segue aberto:** redirecionamento seguido dentro das próprias plataformas e das redes de entrega delas |
| TikTok e Instagram de verdade | **não testado** | só testado com coletor falso; podem pedir login |
| Coleta de 30 vídeos pelo painel, de ponta a ponta no navegador | **não testado** | ver G10 |

## Parecer do juiz independente (2026-12-10)

Nota recebida: **83/100** (meta ≥ 90).

| Ponto do parecer | Como foi resolvido |
|---|---|
| Resultado e "fora" não diziam o que não foi testado | "TikTok e Instagram ainda não foram testados de verdade; podem pedir login" e "o painel de ponta a ponta ainda não foi percorrido no navegador", nos dois lugares |
| G9: licença do canal não registrada | Conferência: "licença do canal não conferida; a prova só leu dados públicos e baixou um vídeo curto como referência de estudo"; G9 **parcial** |
| Riscos: termos do YouTube mesmo com licença aberta | Riscos, item "Termos de uso" |
| Riscos: bloqueio no endereço da casa do fundador | Riscos, item novo |
| Riscos: dados de criadores (LGPD), prazo e como apagar | Riscos, item novo: sem prazo automático; remover o perfil apaga os minerados não baixados; os baixados só saem apagando a instalação (comando "apagar fonte" a fazer) |
| Critério novo G10 | Perfil de 30 vídeos pelo painel, com tempo medido (a fazer) |

**Aguarda rejulgamento.**

## Segundo parecer do juiz independente (2026-12-10, rejulgamento)

Nota: **90/100**. Pontos levantados e o que foi feito:

| Ponto | Resposta |
|---|---|
| Aprovada (90), sem bloqueador | — |
| "Até 1080p" contradito pelo 2º download (480p) | Dito no item 5 de "O que entra" |
| G10 (30 vídeos pelo painel) segue a fazer | Segue a fazer |

**Aprovada.**
