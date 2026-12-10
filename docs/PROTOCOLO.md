# Protocolo de trabalho

Versão enxuta do protocolo AAA do AutoBrokers, adaptada a um projeto que começa pequeno. A régua é a mesma: nada é "pronto" porque quem construiu disse que está.

> **A regra de uma linha:** cada arquivo tem um dono. Quem julga não viu escrever. Nada trava o projeto por um defeito que não muda o resultado.

## 1. Toda entrega nasce de uma SPEC

Arquivo em `docs/specs/SPEC-NNN-nome.md`. SPEC sem critério verificável não começa. Seções obrigatórias, nesta ordem:

1. **Resultado** — uma frase que o fundador entenda: o que muda para quem usa a fábrica.
2. **O que já medimos** — o estado de hoje, com 📊 e o comando ao lado. Número da proposta ≠ número de hoje; o de hoje vence.
3. **Metas medíveis** — tabela `meta · número · como se mede`. Cada critério de aceite numerado aponta para um teste ou uma medição.
4. **Ficha de execução** — nível de risco (§2), o caminho real do dado de ponta a ponta (arquivo:função em cada elo), as partes do trabalho com os **arquivos de cada uma** (partes com arquivos separados podem andar em paralelo; se cruzam, uma depois da outra), quem constrói e quem julga, a referência que o juiz vai abrir (§6), portões, faixa de tempo (💭, nunca promessa) e **custo máximo em dólar**.
5. **Decisões** — cada escolha com a alternativa descartada e nota de 0 a 100.
6. **Portões** — os testes que precisam ficar verdes; cada um nasce vermelho (§4).
7. **O que o estado da arte faz e o que copiamos** — 3 a 7 referências externas (repositório, documentação oficial, vídeo, artigo), cada uma com: endereço · o que ela faz · o que trazemos dela (um ponto) · o que rejeitamos e por quê · como o juiz confere. "O padrão do mercado" não é referência.
8. **O que fica de fora** — e por quê; vai para o `ROTEIRO.md` com o que destrava.

## 2. Nível de risco decide o rigor

| Nível | Quando | O que exige |
|---|---|---|
| LEVE | texto, ajuste visual, documentação | teste ou conferência manual; sem juiz |
| PADRÃO | funcionalidade nova, mudança no motor | testes + um juiz independente |
| CRÍTICO | dinheiro, segredos, publicação em conta real, apagar dados, mudar banco | testes + juiz + time vermelho, e aviso ao fundador antes de ligar |

O nível se decide pelo **efeito**, não pelo tipo de arquivo: uma linha que pode gastar, publicar ou apagar é CRÍTICO mesmo sendo pequena. Rótulo e efeito discordam? O efeito vence. Na dúvida, sobe um nível.

## 3. Quem constrói não julga

- O **juiz** é um agente novo, que só lê, sem ver a conversa de quem construiu. Ele confere a entrega contra a SPEC e dá nota de 0 a 100.
- O **time vermelho** é outro agente novo, também só leitura, que tenta quebrar: gastar sem aviso, fazer simulação passar por real, vazar segredo, perder trabalho.
- Os dois rodam em paralelo e às cegas (um não vê o outro).
- Meta: **90 ou mais**. Abaixo disso, corrige e julga de novo. Achado "crítico" ou "bloqueador" trava a entrega mesmo com nota alta.

**O que o juiz recebe:** a SPEC (ou a parte dela), a lista de arquivos mudados, os comandos dos portões e a lista de ataques. **Nunca recebe:** o relato de quem construiu, o esforço, "está funcionando".

**Lista de ataques (mínima):** entrada vazia ou estranha · a mesma entrada duas vezes · dois trabalhos ao mesmo tempo · provedor fora do ar ou lento · simulado aparecendo como real · gasto sem teto ou sem registro · segredo em log, erro ou tela · o painel/a API chama mesmo este caminho, ou só o teste chama?

**Como julga:** presume reprovado até ver prova. Cada conclusão cita arquivo, linha, comando ou saída. Refaz por conta própria 3 números da entrega. Se está bom, diz que está bom — juiz que inventa defeito para se justificar é o defeito.

**Forma do laudo:** VEREDITO · BLOQUEADORES (cada um com a prova) · PENDÊNCIAS · EVIDÊNCIA (comandos e saídas) · MAIOR LACUNA · PRÓXIMA AÇÃO · CONFIANÇA (e o que ficou sem medir) · NOTA. O laudo inteiro vai para um arquivo temporário; volta ao coordenador só um resumo de até 40 linhas.

**Bloqueador ou pendência?** Pergunta única: consertar isto muda algo no vídeo entregue, no custo, nos dados ou na segurança? Sim → bloqueador, conserta. Não → pendência anotada, e segue ("é pequeno" não é argumento).

**O laço:** juiz e time vermelho rodam **uma vez**; um conserto único trata todos os achados; se houve bloqueador, um juiz **novo** (nunca o mesmo, retomado) confere só o conserto. Reprovou duas vezes com bloqueador → para, troca a estratégia e registra.

## 4. Teste nasce vermelho

Para comportamento novo ou correção de defeito, o teste é escrito primeiro e precisa falhar pelo motivo certo antes de o código existir. Teste que nunca falhou não prova nada.

- O teste chama **o motor de verdade** (`engine`, receita, provedor com dublê só na borda), nunca uma cópia do pedaço que quer provar.
- Um guarda que não consegue falhar não guarda nada: estrague de propósito a linha que ele protege e veja ficar vermelho.
- Quando um fato muda, o teste muda junto. Teste que guarda verdade vencida é pior que teste nenhum.

## 5. Medido não é estimado

- 📊 **medido**: saiu de uma execução real, com o comando e a data.
- 🧮 **calculado**: conta feita a partir de números medidos (diga quais).
- 💭 **estimado**: veio de pesquisa, tabela de preço ou conta de cabeça.

Custo por minuto, tempo de geração e qualidade só viram "medidos" depois de rodar. Relatório nunca mistura os três sem marcar.

- **A regra do comando:** todo número sobre código, arquivo ou custo vem com o comando que o produziu ao lado. Afirmar por leitura o que só um comando decide é defeito. Mudou um número? Procure o valor antigo no arquivo inteiro; sobrevivente é defeito.
- **O elo:** "A acontece porque B" exige três medições — A, B e que B chega mesmo em A. Duas medições certas não fazem uma causa certa.
- **Uma coisa por vez:** ao investigar, mude um fator por rodada e mantenha uma rodada de controle igual à anterior. Sem o controle, o acerto vai para a causa errada.

## 6. O padrão AAA — o que substitui "faça excelente"

AAA é o patamar que um juiz crítico cobra sem negociar; não existe "quase pronto". Para cada tipo de entrega, a SPEC escreve:

1. **A definição em uma frase.** Ex.: *um vídeo AAA é aquele que uma pessoa assiste até o fim sem perceber que foi feito por IA, e que custou o que a ficha previu.*
2. **Uma régua de 100 pontos em poucos eixos**, com o peso no comportamento real. Ex. para vídeo (💭 pesos iniciais): humano e sem cara de IA 35 · fiel às referências do projeto 20 · som, legenda e ritmo 15 · prova honesta (evidência e custo registrados) 15 · custo dentro da meta 15.
3. **Ponto só se ganha contra a prova real.** Campo preenchido, comentário ou declaração não vale ponto; vale o vídeo gerado, o teste que roda, o número medido.
4. **Referência que o juiz consegue abrir.** "Nível Higgsfield" é adjetivo; "lado a lado com o vídeo X da régua visual, nos itens mãos, olhos, texto na tela e transição" é referência. Sem referência que se abre ou se mede, a dimensão sai como **"não avaliada"** — nunca "aprovada".

## 7. Três tipos de prova de vídeo

| Tipo | O que é | Serve para |
|---|---|---|
| Montagem | corte, junção, legenda — sem IA | provar o encanamento |
| Simulado | efeito falso com tarja vermelha | provar o fluxo sem gastar |
| Generativo | saiu de um modelo de IA | a única prova de qualidade |

Uma prova generativa ruim ainda vale, desde que diga o defeito, o custo e a próxima tentativa.

## 8. Dinheiro

Antes de qualquer gasto: menor teste útil, teto em dólar, o que acontece se der errado. Depois: custo real registrado na tentativa. Crédito pré-pago em vez de cartão aberto sempre que existir a opção.

## 9. Definição de pronto

Uma entrega só está pronta quando **tudo** abaixo é verdade:

1. Cada critério de aceite da SPEC tem prova (teste, saída de comando ou arquivo gerado) — não basta o código existir.
2. `ruff check` e `pytest` verdes, com a saída real colada no relatório.
3. Juiz (e time vermelho, se CRÍTICO) com nota ≥ 90 e nenhum bloqueador aberto.
4. Se mexeu na API ou no painel: o servidor **sobe** e responde a uma chamada real (`fabrica servir` + uma requisição). Compilar não prova que liga.
5. Commit arquivo por arquivo (nunca `git add -A`) e `git push` feito, com a saída conferida. Entregar não é commitar; é empurrar.
6. `ESTADO.md`, `ROTEIRO.md` e, se for o caso, `TAREFAS-DO-AMANDUS.md` atualizados.
7. O que não coube está anotado com o que destrava e de quem é. Pronto e desligado é aceitável; pronto e não anotado, não.

**Nunca:** afrouxar a régua, mudar teste para passar, declarar pronto por cansaço.

## 10. Autonomia: quando parar e quando seguir

Para de verdade só por: risco de perder dados · gasto não autorizado · publicação em conta real · segredo exposto · decisão de negócio · ação física do fundador (pagamento, login, chave). Fora disso:

- Dúvida entre caminhos: dê nota de 0 a 100 a cada um, o maior vence, registre e siga.
- Travou 30 minutos: escolha o caminho mais conservador, anote em `TAREFAS-DO-AMANDUS.md` e siga.
- **Atividade não é progresso.** Se o mesmo defeito volta duas rodadas sem prova nova, ou nenhum portão mudou de estado: pare o laço, registre o que foi provado e tentado, comece com contexto novo e outra estratégia.
- **Valor marginal:** segurança, dinheiro, dado perdido, simulado parecendo real e regressão continuam o trabalho. Estilo, nome, pequena refatoração e gosto do juiz viram pendência.

## 11. Delegar a um agente: entregue um pacote

Quem delega entrega um pacote, nunca "leia tudo": este protocolo (ou as seções pertinentes) · a parte da SPEC · os arquivos por caminho · os portões · o que não pode mudar. Não delegue o que se resolve em poucas chamadas nem a conferência do próprio trabalho. Todo agente relata o que viu fora do escopo.

## 12. Decisões do fundador

Só sobe para ele o que é de negócio, risco ou dinheiro. Cada pergunta leva: minha recomendação, nota de 0 a 100 e o efeito de cada opção. Diferença grande entre as notas = já vem decidida; ele só confirma se quiser. Vai para `TAREFAS-DO-AMANDUS.md` e o trabalho continua no que não depende da resposta.

## 13. Relatório final ao fundador

O fundador lê **só a última mensagem**. Ela é o relatório, não um resumo: frases inteiras, sem jargão (todo termo técnico inevitável explicado em meia linha na primeira vez). Clara vence curta. Nesta ordem:

```
1. O QUE FOI FEITO        o que mudou na fábrica, em frases inteiras, com o número medido (📊)
2. O QUE VOCÊ FAZ AGORA   passo a passo numerado, comando pronto para colar (sem campo a preencher)
                          e o que esperar na tela — ou "nada, segue sozinho"
3. SE DER ERRADO          o erro provável, em português, e o que fazer
4. AS DECISÕES            cada uma com as opções, minha recomendação e nota 0–100
5. O QUE FICOU FORA       e por quê, com o que custa esquecer
6. O PRÓXIMO PASSO        o que vem a seguir e quanto falta (aponta para o ROTEIRO.md)
```

Nunca "está tudo funcionando": cole o número, a contagem ou a saída do comando. Gasto do bloco sempre aparece, mesmo que seja zero.

## 14. Retomada

`ESTADO.md` na raiz é atualizado ao fim de cada bloco de trabalho: o que foi feito, o que está aberto, o próximo comando. Uma sessão nova começa por ele.
