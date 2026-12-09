# SPEC-004 · Ficha de personagem: a mesma pessoa em todos os vídeos

**Estado:** escrita, não implementada · **Aberta em:** 2026-12-09 · **Nível:** CRÍTICO (define a qualidade de tudo que vem depois)

Base de pesquisa: [R5](../pesquisa/R5-ficha-personagem-imagem.md).

## Resultado para o fundador

Crio uma personagem uma vez — descrevo em uma frase ou escolho entre rostos que a fábrica me propõe — e recebo uma **ficha**: a mesma pessoa de frente, de lado, sorrindo, falando, de corpo inteiro, com as roupas e nos cenários dela. Aprovo a ficha olhando. Daí em diante, todo vídeo novo usa essa ficha, e a personagem não "vira outra pessoa" de um vídeo para o outro.

Hoje a fábrica guarda **uma imagem só** por personagem. Funciona para uma tomada de frente; quebra quando o original vira o rosto, muda de roupa ou mostra o corpo inteiro.

## O que entra

1. **Rosto-mestre** — a fábrica gera de 4 a 8 rostos a partir da descrição; o fundador escolhe um. É a "fonte da verdade" e nunca mais muda. Só a partir de texto: sem nome nem foto de pessoa real.

2. **Ficha em três tamanhos**, para não gastar antes de saber se a personagem agrada:

   | Tamanho | Imagens | Serve para | Custo estimado 💭 |
   |---|---|---|---|
   | Mínima | 6 (frente, dois 3/4, perfil, meio corpo, corpo inteiro) | primeiro vídeo | grátis no caminho aberto · ~R$ 1,70 no pago |
   | Padrão | ~20 (+ expressões, mãos, roupa assinatura) | uso diário | ~R$ 6 |
   | Completa | 45–60 (+ roupas, cenários, produto) | personagem de cliente | ~R$ 12–17 |

   A lista completa de poses está no R5, item 3.2.

3. **Bíblia escrita** — um parágrafo fixo de aparência (reaproveitado em todo pedido de imagem e vídeo), o que nunca muda (traços, pinta, cor dos olhos), o que pode mudar (roupa, cabelo preso ou solto), tom de voz e bordões. Já existe o campo `bible` no banco; esta SPEC dá formato a ele.

4. **Conferência de identidade** — cada imagem da ficha recebe uma nota de semelhança com o rosto-mestre. Abaixo do limiar, é refeita sozinha (até 2 vezes) e, se continuar ruim, aparece marcada para o fundador decidir. O limiar é medido no teste, não chutado.

5. **Escolha automática da referência por tomada** — na hora de gerar o quadro-chave, a receita pega a imagem da ficha mais parecida com o enquadramento da tomada original (close de frente, meio corpo de lado, corpo inteiro). Hoje pega sempre a única que existe.

6. **Produto com rótulo de verdade** — foto real do produto + rótulo colado com os pixels reais, nunca "desenhado" pela IA. Rótulo inventado é o erro que mais derruba anúncio.

7. **Proveniência** — cada imagem guarda modelo, versão, pedido, semente e data. Vale para auditoria e para refazer igual.

8. **Tela "Personagem" no painel** — grade da ficha com a nota de cada imagem, botões "refazer esta" e "aprovar ficha", e a bíblia editável.

## O que fica de fora

Treinar modelo próprio da personagem (LoRA): só se o teste mostrar deriva que referência não resolve. Voz (SPEC-005). Checagem de semelhança com gente famosa por serviço pago: fica como tarefa manual do fundador (busca reversa de imagem) antes de publicar.

## Modelos (entram pelo catálogo, como candidatos)

| Etapa | Capacidade nova | Candidatos | Custo |
|---|---|---|---|
| Rosto-mestre | `imagem.gerar` (já existe) | Z-Image-Turbo (aberto) · FLUX.2 klein 4B (aberto) | grátis com token HF / centavos em placa alugada |
| Variações mantendo o rosto | `imagem.editar_identidade` | Qwen-Image-Edit-2511 (Apache-2.0) · FLUX.2 klein 4B · régua paga: Nano Banana 3 (~US$ 0,05 por imagem) | aberto: centavos · pago: ~US$ 2 por ficha completa |
| Nota de semelhança | `imagem.semelhanca_rosto` | InsightFace/ArcFace local (CPU) | grátis |
| Aumento de nitidez | `imagem.ampliar` | SeedVR2 | centavos em placa alugada |

A régua paga só roda com chave e teto liberados pelo fundador (tarefa em [TAREFAS-DO-AMANDUS.md](../../TAREFAS-DO-AMANDUS.md)). Sem isso, o caminho aberto é o padrão.

## Dinheiro

| Item | Teto |
|---|---|
| Teste do caminho aberto (token HF grátis) | US$ 0 |
| Régua paga: 1 ficha padrão para comparar | US$ 1,50 |
| **Total** | **US$ 1,50** (≈ R$ 9) |

Passa pela mesma trava de gasto do motor (`FABRICA_SPEND_CAP_USD`).

## Aceite

| # | Prova | Como se mede |
|---|---|---|
| D1 | Rosto-mestre escolhido entre pelo menos 4 opções | registro no banco + tela |
| D2 | Ficha mínima gerada pelo motor (não por fora), com proveniência em cada imagem | tentativas com provedor, modelo, tempo, custo e classe `generativo` |
| D3 | Limiar de semelhança definido com números: mesma personagem × personagens diferentes | tabela na SPEC, 📊 |
| D4 | Imagem ruim é refeita sozinha e, se persistir, aparece marcada | teste automático com provedor simulado |
| D5 | A receita escolhe a referência certa para 3 enquadramentos diferentes | teste automático + conferência visual |
| D6 | Vídeo com virada de rosto fica melhor com a ficha do que com a imagem única | mesmo clipe, lado a lado, nota do fundador |
| D7 | Custo medido por ficha em cada tamanho | soma das tentativas |
| D8 | Nenhuma imagem de pessoa real entra como referência de rosto | regra no envio + aviso na tela |

## Riscos

- **Modelo aberto deriva o rosto em perfil e de baixo.** É o ponto fraco conhecido; por isso a régua paga existe e D6 compara de verdade.
- **Nota de semelhança engana em perfil.** ArcFace cai muito em perfil; limiar separado por ângulo.
- **Rosto parecido com alguém real por acaso.** A fábrica não promete detectar; a tarefa de busca reversa fica com o fundador e aparece antes do primeiro "publicar".
- **Regra de publicidade.** Avatar de IA em anúncio pede identificação clara (CONAR, 2026). Entra como aviso na exportação; não é parecer jurídico.

## Ordem de construção

1. Formato da bíblia + papéis da ficha no banco (sem modelo nenhum; testável hoje).
2. Receita `ficha` com provedor simulado e portão de aprovação do rosto-mestre.
3. Escolha de referência por enquadramento.
4. Provedores reais (quando houver token HF) e medição de D3.
5. Tela no painel.
6. Régua paga e D6.
