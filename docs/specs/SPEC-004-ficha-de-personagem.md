# SPEC-004 · Ficha de personagem: a mesma pessoa em todos os vídeos

**Estado:** reescrita depois do primeiro parecer (56/100); não implementada · **Aberta em:** 2026-12-09 · **Nível:** CRÍTICO (define a qualidade de tudo que vem depois; pede time vermelho antes de gerar a primeira ficha real)

Base de pesquisa: [R5](../pesquisa/R5-ficha-personagem-imagem.md). Orçamento desta SPEC: **US$ 0** — o orçamento de agora (US$ 10) vai inteiro para a SPEC-003.

## Resultado para o fundador

Crio uma personagem uma vez: descrevo em uma frase, a fábrica me mostra 8 rostos, escolho um. Recebo uma **ficha** com a mesma pessoa de frente, de lado e de corpo inteiro, cada imagem com uma nota de semelhança. Aprovo a ficha olhando. Daí em diante, cada tomada usa a imagem da ficha que mais combina com o enquadramento do original.

Hoje a receita usa **uma imagem só** por personagem (o banco já aceita várias; quem usa só a primeira é a receita). Basta para uma tomada de frente; não basta para virada de rosto e corpo inteiro.

## O que entra

1. **Rosto-mestre** — 8 candidatos gerados só de texto; o fundador escolhe um. Vira a imagem de papel `mestre`, que nunca mais muda.
2. **Ficha em dois tamanhos:** *mínima* (6 imagens: frente, 3/4 esquerda, 3/4 direita, perfil, meio corpo, corpo inteiro) e *padrão* (20: + expressões, mãos, roupa assinatura). A *completa* (45–60, lista no R5 item 3.2) fica 💭 para uma personagem de cliente.
3. **Bíblia escrita** com formato fixo (tabela abaixo).
4. **Conferência de identidade** — toda imagem **com rosto visível** recebe nota de semelhança contra o mestre. Abaixo do limiar, é refeita sozinha até 2 vezes, cada vez com semente diferente; se continuar ruim, aparece marcada "reprovada" para o fundador decidir. Imagens sem rosto (mãos, nuca) vão direto para revisão manual.
5. **Escolha da referência por tomada** — a receita `modelar` passa a escolher as imagens da ficha pelo enquadramento do primeiro quadro da tomada (tabela abaixo).
6. **Proveniência** — cada imagem guarda tentativa, modelo, versão, pedido, semente, data, nota e estado.
7. **Tela "Personagem" no painel** — grade da ficha com nota por imagem, "refazer esta", "aprovar ficha", bíblia editável.

## O que fica de fora

- **Produto com rótulo real** → SPEC própria (composição com pixels reais; R5 itens 277–280).
- **Aumento de nitidez** (SeedVR2) → depende de placa alugada; entra depois da SPEC-003.
- **Régua paga** (Nano Banana 3, ~US$ 0,05 por imagem) → só com verba nova e chave **própria da fábrica**, nunca a do AutoBrokers.
- **Treinar modelo próprio da personagem (LoRA)** → só se o D6 mostrar deriva que referência não resolve.
- Voz (SPEC-005). Checagem de semelhança com gente famosa por serviço pago.

## Formato da bíblia (`Character.bible`)

| Campo | Tipo | Obrigatório | Regra |
|---|---|---|---|
| `aparencia` | texto, 1 parágrafo | sim | reaproveitado em todo pedido de imagem e vídeo; sem ações, sem cenário |
| `idade_aparente` | número | sim | 21 ou mais; teste recusa menos |
| `profissao_declarada` | texto | não | teste recusa título regulamentado ("Dr.", "Dra.", CRM, CRO, OAB, CREA e semelhantes) |
| `nunca_muda` | lista de texto | sim | traços fixos: pinta, cor dos olhos, formato do rosto |
| `pode_mudar` | lista de texto | não | roupa, cabelo preso ou solto |
| `guarda_roupa` | lista de {nome, descricao} | não | o primeiro é o conjunto "assinatura" |
| `voz` | {tom, bordoes, velocidade} | não | preenchido na SPEC-005 |
| `nao_e_pessoa_real` | {declarado: sim, data} | sim para aprovar a ficha | ver D8 |
| `busca_reversa` | {feita: sim, data} | sim para aprovar a ficha | caixa marcada pelo fundador |

**Papéis de imagem** (lista fechada): `mestre`, `frente`, `tres_quartos_esq`, `tres_quartos_dir`, `perfil`, `meio_corpo`, `corpo_inteiro`, `expressao:<nome>`, `maos`, `roupa:<nome>`.

`CharacterAsset.meta` passa a guardar: `tentativa`, `modelo`, `versao`, `pedido`, `semente`, `data`, `nota_semelhanca`, `estado` (`aprovada`, `reprovada`, `manual`). O `mestre` é imutável: trocar o rosto é criar outra personagem.

## Escolha da referência por enquadramento

Detecção no primeiro quadro da tomada, com o detector de rosto (mesma peça da nota de semelhança): altura do rosto ÷ altura do quadro, e ângulo pela posição de olhos e nariz.

| Enquadramento detectado | Regra | Imagens enviadas (na ordem) |
|---|---|---|
| Close de frente | rosto ≥ 35% da altura, de frente | `mestre`, `tres_quartos_esq` |
| Close de lado | rosto ≥ 35%, virado | `tres_quartos_*` do lado certo, `perfil`, `mestre` |
| Meio corpo | rosto entre 12% e 35% | `meio_corpo`, `mestre` |
| Corpo inteiro | rosto < 12% | `corpo_inteiro`, `mestre` |
| Sem rosto detectado | — | `mestre` (comportamento de hoje) |

Se o papel não existe na ficha, cai para `mestre` e registra o motivo na tentativa. Provedor que aceita uma imagem só recebe a primeira da lista.

## Mudanças no motor (cada uma com teste)

A primeira versão desta SPEC dizia que nada mudava. Muda, e é isto:

1. **Trabalho sem vídeo de origem.** Receita declara `precisa_de_fonte = não`; `create_job` deixa de exigir fonte e tomadas para ela.
2. **Duas receitas.** `rostos` gera N candidatos e termina. Escolher um é uma ação à parte (`escolher_mestre`), que grava a imagem como `mestre` — sem mexer no portão do motor. `ficha` só roda para personagem com `mestre`.
3. **Laço "conferir e refazer", genérico.** Uma etapa de conferência pode **reprovar** a etapa que confere. O motor reabre a etapa reprovada como tentativa nova, até o limite declarado na receita (2); passado o limite, a conferência fica "reprovada", à espera do fundador. É a mesma peça que o juiz automático (SPEC-008) vai usar para vídeo: construída uma vez.
4. **Semente por tentativa.** `RunContext` ganha o número da tentativa; a semente efetiva é base + número. Hoje a semente só muda quando há pedido de correção, então refazer sozinho repetiria a mesma imagem.
5. **Simulado para as capacidades novas**, com nota de semelhança determinística (derivada da semente), para testar o laço sem IA. Continua com rótulo `simulado`.

## Modelos (entram pelo catálogo, como candidatos)

| Etapa | Capacidade | Candidatos | Custo |
|---|---|---|---|
| Rosto-mestre | `image.generate` (já existe) | Z-Image-Turbo · FLUX.2 klein 4B | grátis com token do Hugging Face |
| Variações mantendo o rosto | `image.edit_identity` (nova) | FLUX.2 klein 4B (já usado no quadro-chave) · Qwen-Image-Edit-2511 (memória não verificada: só depois de testado) | grátis na cota |
| Nota de semelhança e enquadramento | `image.face_similarity` (nova) | detector YuNet + reconhecedor SFace do OpenCV Zoo, em CPU | grátis, local |

**Licença do modelo de semelhança:** o InsightFace (`buffalo_l`) é só para pesquisa não comercial (R1, itens 105 e 331) e **não entra**. YuNet e SFace são distribuídos com licença permissiva, mas a licença de cada arquivo de pesos é conferida e registrada no catálogo antes de instalar (critério D9). Sem licença comercial clara, a peça não entra.

**Prazo do caminho gratuito:** a conta gratuita do Hugging Face dá cerca de 5 minutos de placa por dia (R5, itens 291 e 313) — algo como 20 imagens. Rostos + ficha mínima cabem em um dia; a padrão, com refações, leva de 2 a 3 dias.

**Divergência assumida em relação ao R5:** a pesquisa recomenda 20–30 candidatos de rosto em três geradores, com voto cego. Aqui são 8, em um gerador gratuito, porque o orçamento é zero. O risco "cara de IA" fica coberto pelo D1 (voto do fundador) e reabre com verba.

## Aceite

| # | Prova | Como se mede |
|---|---|---|
| D1 | Rosto-mestre escolhido entre 8 candidatos gerados **dentro do motor** | tentativas `generativo` de `image.generate`; escolha gravada com data |
| D2 | Ficha mínima gerada pelo motor, com proveniência completa em cada imagem | `CharacterAsset.meta` com os 8 campos; teste falha se faltar algum |
| D3 | Limiar de semelhança definido com números | ≥ 30 pares da mesma personagem e ≥ 30 de personagens diferentes, separados em frente, 3/4 e perfil; tabela 📊 nesta SPEC com o limiar de cada ângulo |
| D4 | Imagem ruim é refeita sozinha com semente nova e, se persistir, fica "reprovada" | teste automático com simulado: 3 tentativas, 3 sementes diferentes, estado final "reprovada" |
| D5 | A receita escolhe a referência certa | 9 quadros rotulados à mão (3 por enquadramento), de fonte que **não** seja `referencia`: 9 de 9 certos |
| D6 | A ficha melhora a consistência em vídeo | 3 clipes com direito de uso (frente, virada até perfil, corpo inteiro), cada um gerado com a ficha e com a imagem única, no modelo de vídeo gratuito (360×640). Semelhança média do rosto contra o mestre em 10 quadros por clipe: maior com a ficha nos três, e acima do limiar do D3. O fundador vota às cegas (A/B). Tabela 📊 |
| D7 | Custo e tempo medidos por ficha | mínima e padrão no caminho gratuito: tempo de placa e dias de cota. A completa fica 💭 |
| D8 | Nenhuma pessoa real vira rosto-mestre | o papel `mestre` só aceita imagem saída de tentativa `generativo` de `image.generate` nesta instalação; envio manual para `mestre` é recusado com mensagem em português (teste). Envio para outros papéis fica `externo` e exige `nao_e_pessoa_real` gravado com data |
| D9 | Licença de cada peça nova registrada | campo `licenca` no catálogo para o modelo de semelhança e para cada gerador |
| D10 | Bíblia validada | teste recusa idade < 21 e título regulamentado; ficha não é aprovada sem `nao_e_pessoa_real` e `busca_reversa` |

## Riscos

- **O modelo aberto deriva o rosto em perfil e de baixo.** Ponto fraco conhecido; o D6 mede. Se falhar, as saídas são a régua paga ou LoRA, ambas com verba.
- **A nota de semelhança é menos confiável em perfil** (💭 hipótese: não há fonte no repositório). Por isso o D3 pede limiar por ângulo.
- **Rosto parecido com alguém real por acaso.** A fábrica não promete detectar. A caixa "fiz a busca reversa", com data, é obrigatória para aprovar a ficha.
- **Regra de publicidade.** Avatar de IA em anúncio pede identificação clara (CONAR, 2026). Aviso fixo na tela da ficha. Não é parecer jurídico.
- **Resolução.** O R5 pede 2K; os serviços gratuitos entregam cerca de 1 megapixel. Suficiente para vídeo em 360–720p; registrado como limitação.
- **"Refazer igual" não é garantido** no serviço gratuito: o que fica gravado é o nome do serviço, não a versão exata dos pesos.

## Ordem de construção

Os passos 1 a 5 não dependem de chave nem de dinheiro. O 6 e o 7 pedem o token gratuito do Hugging Face.

1. Formato da bíblia, lista fechada de papéis, `meta` das imagens, validações (D10) e regra do `mestre` (D8).
2. Motor: trabalho sem fonte; semente por tentativa.
3. Motor: laço "conferir e refazer" com simulado (D4).
4. Receitas `rostos` e `ficha` com simulado; ação `escolher_mestre`.
5. Detector de rosto local: nota de semelhança e enquadramento; escolha da referência na receita `modelar` (D5). Licença conferida antes (D9).
6. Provedores reais gratuitos; D1, D2, D3, D7.
7. Tela "Personagem" no painel; D6.

## Histórico de julgamento

| Data | Nota | O que mudou depois |
|---|---|---|
| 2026-12-09 | 56/100 | Seção "Mudanças no motor"; InsightFace fora por licença; D6 e D8 com número e teste; produto e nitidez fora do escopo; nomes de capacidade iguais aos do código; formato da bíblia; tabela de enquadramento; orçamento US$ 0 |
