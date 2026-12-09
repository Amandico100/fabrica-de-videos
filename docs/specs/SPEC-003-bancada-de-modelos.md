# SPEC-003 · Bancada de modelos: escolher o campeão medindo, não achando

**Estado:** escrita, aguardando `RUNPOD_API_KEY` · **Aberta em:** 2026-12-09 · **Nível:** CRÍTICO (gasta dinheiro)

## Resultado para o fundador

Abro o painel e vejo o **mesmo clipe** refeito por cada modelo candidato, lado a lado com o original, com três números embaixo de cada um: nota de qualidade, tempo para gerar e **R$ por minuto de vídeo medido de verdade**. Escolho o campeão olhando, e a fábrica passa a usá-lo por padrão.

Hoje esses números são estimativa de pesquisa (R$ 1,09 a R$ 19,15 por minuto, 💭). Esta SPEC troca a estimativa por medida (📊).

## O que entra

1. **Régua de teste** — 6 clipes de 5 a 10 s, com direito de uso (banco Mixkit, clipes próprios do fundador ou sintéticos), cada um cobrindo um caso difícil:

   | # | Caso | Por que quebra modelo |
   |---|---|---|
   | 1 | Rosto de frente falando | boca e identidade |
   | 2 | Mãos cruzando o corpo e o rosto | dedos, oclusão |
   | 3 | Objeto na mão, mostrado à câmera | objeto some ou derrete |
   | 4 | Meio corpo andando | pés, fundo, tremor |
   | 5 | Virada de cabeça até o perfil | identidade de lado |
   | 6 | Aproximação de câmera até close | escala, nitidez |

2. **Candidatos da primeira rodada** (todos fazem troca de personagem mantendo o cenário):

   | Modelo | Licença | Onde roda | Papel |
   |---|---|---|---|
   | Wan2.2-Animate-14B (modo replace) | Apache-2.0 | placa alugada, 24–32 GB | candidato a campeão |
   | SCAIL-2 (modo replace, 704p) | MIT | placa alugada, 24–32 GB | candidato a campeão |
   | MiniMax H3 Max Recast | fechado | fal.ai, pago por uso | **régua**: até onde a qualidade chega hoje |

   Segunda rodada, só se a primeira deixar dúvida: Viggle Remake (licença do H3, pesado: 21 GB quantizado e lento numa 5090) e JoyAI-Video-Edit 1.1 (troca de roupa, cenário e objeto por instrução).

3. **Provedor novo `comfy-pod`** — fala com um ComfyUI rodando numa placa alugada (RunPod), com um arquivo de fluxo por modelo. Mesmo contrato dos outros provedores: o motor, as receitas e o painel não mudam.

4. **Custo medido** — cada tentativa registra os segundos de placa usados e o preço por hora da máquina. O custo entra na trava de gasto da fábrica como qualquer provedor pago.

5. **Tela "Bancada" no painel** — grade clipe × modelo com player, nota do fundador (0 a 10 em cinco itens: rosto, mãos, boca, fundo, emenda entre trechos) e os números medidos.

6. **Promoção** — o melhor vira `campeao` em `catalogo/modelos.yaml`. A decisão e os números ficam registrados na SPEC.

## O que fica de fora

Voz e boca (SPEC-005), juiz automático (SPEC-008), fila em lote e serverless (SPEC-009). Aqui a placa é uma só, ligada à mão e desligada no fim.

## Dinheiro

| Item | Teto |
|---|---|
| Placa alugada (RunPod, pré-pago), incluindo baixar os pesos (~60 GB) | US$ 15 |
| Régua no fal.ai (6 clipes × ~US$ 1,10) | US$ 7 |
| **Total da rodada 1** | **US$ 22** (≈ R$ 125) |

Travas, todas obrigatórias antes de ligar a placa:

- `FABRICA_SPEND_CAP_USD` cobre o total; o motor recusa o que passar.
- A placa tem **tempo máximo de vida** (2 h) gravado na criação: desliga sozinha mesmo que a fábrica caia.
- Ao fim de cada rodada o provedor **encerra** a placa e confere na API do RunPod que ela não existe mais. O teste falha se sobrar máquina ligada.
- Crédito pré-pago: o pior caso é o saldo depositado, nunca um cartão aberto.

## Critérios de aceite

| # | Critério | Como prova |
|---|---|---|
| C1 | Os 6 clipes da régua estão importados com direito de uso registrado (nenhum `referencia`) | lista no painel |
| C2 | `comfy-pod` gera um clipe transformado por Wan2.2-Animate e por SCAIL-2, com tentativa `generativo` | trabalho no painel |
| C3 | Cada tentativa registra segundos de placa, preço por hora e custo; a soma bate com a fatura do RunPod com erro menor que 10% | 📊 comparação com a fatura |
| C4 | Nenhuma placa fica ligada depois da rodada | consulta à API do RunPod no fim do teste |
| C5 | Tabela final: 3 modelos × 6 clipes com nota, tempo e R$/minuto medidos | tela Bancada + tabela nesta SPEC |
| C6 | Um campeão promovido no catálogo, com a justificativa em uma frase | `catalogo/modelos.yaml` + decisão aqui |
| C7 | Teste automático cobre o provedor com um ComfyUI falso (sem rede, sem gasto) | `tests/test_comfy_pod.py` |

## Riscos

| Risco | O que faço |
|---|---|
| Baixar pesos demora e consome o teto | volume de rede para baixar uma vez só; medir o tempo de download separado do tempo de geração |
| Fluxo do ComfyUI muda entre versões | fixar a versão da imagem e dos nós; fluxo guardado no repositório |
| Modelo aberto fica muito abaixo da régua | registrar a distância com clareza; decidir com o fundador entre pagar o fechado por um tempo ou investir em melhorar o aberto (quadro-chave melhor, LoRA do personagem) |
| Placa 5090 indisponível | cair para A6000 48 GB (mais lenta e mais barata por hora); o custo por minuto é medido de qualquer jeito |

## Depende do fundador

- `RUNPOD_API_KEY` com US$ 25 de crédito (tarefa em `TAREFAS-DO-AMANDUS.md`).
- `FAL_KEY` com US$ 10 para a régua (opcional: sem ela a rodada sai sem o modelo fechado).
- Dois clipes próprios (casos 2 e 3) deixam a régua mais fiel ao uso real; sem eles uso só Mixkit.
