# Protocolo de trabalho

Versão enxuta do protocolo AAA do AutoBrokers, adaptada a um projeto que começa pequeno. A régua é a mesma: nada é "pronto" porque quem construiu disse que está.

## 1. Toda entrega nasce de uma SPEC

Arquivo em `docs/specs/SPEC-NNN-nome.md` com: resultado para o fundador (em uma frase que ele entenda), o que entra e o que fica de fora, critérios de aceite numerados e verificáveis, riscos e custo máximo. SPEC sem critério verificável não começa.

## 2. Nível de risco decide o rigor

| Nível | Quando | O que exige |
|---|---|---|
| LEVE | texto, ajuste visual, documentação | teste ou conferência manual; sem juiz |
| PADRÃO | funcionalidade nova, mudança no motor | testes + um juiz independente |
| CRÍTICO | dinheiro, segredos, publicação em conta real, apagar dados, mudar banco | testes + juiz + time vermelho, e aviso ao fundador antes de ligar |

## 3. Quem constrói não julga

- O **juiz** é um agente novo, que só lê, sem ver a conversa de quem construiu. Ele confere a entrega contra a SPEC e dá nota de 0 a 100.
- O **time vermelho** é outro agente novo, também só leitura, que tenta quebrar: gastar sem aviso, fazer simulação passar por real, vazar segredo, perder trabalho.
- Os dois rodam em paralelo e às cegas (um não vê o outro).
- Meta: **90 ou mais**. Abaixo disso, corrige e julga de novo. Achado "crítico" ou "bloqueador" trava a entrega mesmo com nota alta.

## 4. Teste nasce vermelho

Para comportamento novo ou correção de defeito, o teste é escrito primeiro e precisa falhar pelo motivo certo antes de o código existir. Teste que nunca falhou não prova nada.

## 5. Medido não é estimado

- 📊 **medido**: saiu de uma execução real, com o comando e a data.
- 💭 **estimado**: veio de pesquisa, tabela de preço ou conta de cabeça.

Custo por minuto, tempo de geração e qualidade só viram "medidos" depois de rodar. Relatório nunca mistura os dois sem marcar.

## 6. Três tipos de prova de vídeo

| Tipo | O que é | Serve para |
|---|---|---|
| Montagem | corte, junção, legenda — sem IA | provar o encanamento |
| Simulado | efeito falso com tarja vermelha | provar o fluxo sem gastar |
| Generativo | saiu de um modelo de IA | a única prova de qualidade |

Uma prova generativa ruim ainda vale, desde que diga o defeito, o custo e a próxima tentativa.

## 7. Dinheiro

Antes de qualquer gasto: menor teste útil, teto em dólar, o que acontece se der errado. Depois: custo real registrado na tentativa. Crédito pré-pago em vez de cartão aberto sempre que existir a opção.

## 8. Decisões do fundador

Só sobe para ele o que é de negócio, risco ou dinheiro. Cada pergunta leva: minha recomendação, nota de 0 a 100 e o efeito de cada opção. Vai para `TAREFAS-DO-AMANDUS.md` e o trabalho continua no que não depende da resposta.

## 9. Retomada

`ESTADO.md` na raiz é atualizado ao fim de cada bloco de trabalho: o que foi feito, o que está aberto, o próximo comando. Uma sessão nova começa por ele.
