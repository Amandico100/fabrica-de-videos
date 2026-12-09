# Preciso de você

Esta é a lista do que só você pode fazer. Eu (Claude) mantenho este arquivo atualizado e ele também aparece no painel, na tela **Preciso de você**.

- **Nada aqui para o projeto.** Enquanto você não faz, eu sigo no que não depende de você.
- Está em ordem de importância: a de cima destrava mais coisa.
- Quando terminar uma, troque `[ ]` por `[x]` no título, clique em "Feito" no painel, ou só me avise no chat.
- Chaves e senhas vão **só** no arquivo `.env` (na raiz do projeto). Ele nunca entra no git.
- Custos em dólar são o **teto**. Eu aviso no chat cada vez que gastar.

## [ ] Criar o token gratuito do Hugging Face
- **Para quê:** destrava o primeiro vídeo realmente transformado (o trabalho já está criado, parado por falta de cota)
- **Custo:** R$ 0
- **Tempo seu:** 5 minutos
- **Quando:** assim que puder — é a única coisa que trava a prova hoje
- **Minha recomendação:** fazer (nota 98)

O Hugging Face empresta alguns minutos de placa de vídeo por dia para contas gratuitas. Sem conta, a cota acabou no meio do teste.

1. Abra https://huggingface.co/join e crie a conta (e-mail e senha). Confirme o e-mail.
2. Abra https://huggingface.co/settings/tokens e clique em **Create new token**.
3. Escolha o tipo **Read**, dê o nome `fabrica`, clique em **Create token** e depois em **Copy**.
4. No VS Code, abra o arquivo `.env` (raiz do projeto) e cole logo depois de `HF_TOKEN=`, sem espaço e sem aspas. Salve.
5. Me diga no chat: "token pronto". Eu rodo, confiro o quadro e gero o vídeo.

Se quiser ver acontecer você mesmo: dê dois cliques em `ABRIR-PAINEL.bat`, entre no projeto **Bancada**, abra o trabalho que está com "Deu erro" e clique em **Tentar de novo**. Em cerca de 20 segundos aparece o quadro-chave para você aprovar; depois de aprovar, o vídeo leva uns 2 minutos.

## [ ] Colocar US$ 10 no fal.ai (vídeo em 720p, sem fila)
- **Para quê:** comparar a qualidade em 720p em minutos, sem depender da cota gratuita
- **Custo:** US$ 10 de recarga (cerca de R$ 57). Eu gasto no máximo US$ 5 sem perguntar de novo
- **Tempo seu:** 5 minutos
- **Quando:** hoje ou amanhã — opcional, mas acelera muito a escolha do modelo
- **Minha recomendação:** fazer (nota 85)

A cota gratuita só entrega vídeo pequeno (360×640) e poucos minutos por dia. No fal.ai dá para testar dois modelos, com preço conferido na página deles em 09/12/2026:

- **Wan 2.2 Animate** (o mesmo modelo aberto que queremos rodar por conta própria): um clipe de 10 segundos sai por cerca de US$ 0,75 em 480p e US$ 1,50 em 720p.
- **H3 Max Recast** (modelo fechado, o melhor do mercado hoje): cerca de US$ 2,25 por 10 segundos. Caro demais para produção, mas serve de **régua**: mostra até onde a qualidade pode chegar.

O primeiro teste que eu faria: o mesmo clipe de 5 segundos nos dois, cerca de US$ 2 no total.

1. Abra https://fal.ai e entre com Google ou e-mail.
2. Em **Billing**, adicione US$ 10 de crédito (pré-pago: não cobra além disso).
3. Em **Keys**, crie uma chave e copie.
4. No `.env`, cole depois de `FAL_KEY=`.
5. No mesmo arquivo, troque `FABRICA_SPEND_CAP_USD=0` por `FABRICA_SPEND_CAP_USD=5`. Esse é o **teto**: a fábrica se recusa a passar dele, e com 0 nenhum modelo pago roda. Salve e me avise.

## [ ] Colocar US$ 25 no RunPod (nossa própria placa de vídeo alugada)
- **Para quê:** rodar os modelos abertos por conta própria — é o caminho do "preço de custo" e dos 200 vídeos por dia
- **Custo:** US$ 25 pré-pagos (cerca de R$ 143). Só gasta enquanto a máquina está ligada; eu desligo ao fim de cada teste
- **Tempo seu:** 10 minutos
- **Quando:** até amanhã — é o que mais adianta a próxima etapa (bancada de modelos)
- **Minha recomendação:** fazer (nota 90)

Sem isto eu consigo provar a ideia, mas não consigo medir o custo real por minuto nem montar a fábrica de verdade.

1. Abra https://www.runpod.io e crie a conta.
2. Em **Billing**, adicione US$ 25 (pré-pago: quando acaba, para).
3. Em **Settings → API Keys**, crie uma chave com permissão de leitura e escrita e copie.
4. No `.env`, cole depois de `RUNPOD_API_KEY=`. Salve e me avise.

## [ ] Me contar o primeiro projeto real
- **Para quê:** a qualidade da modelagem depende de eu saber quem é o personagem e o que ele vende
- **Custo:** R$ 0
- **Tempo seu:** 10 minutos (pode ser por áudio transcrito, do seu jeito)
- **Quando:** quando der — até lá eu uso o personagem de teste "Pablo"
- **Minha recomendação:** fazer (nota 92)

Responda no chat, sem formalidade:

1. Nome do projeto e nicho (ex.: emagrecimento, finanças, imóveis).
2. O que o vídeo vende: oferta, link e a chamada final (CTA).
3. Idioma dos vídeos (só português? inglês e espanhol depois?).
4. Como é o personagem: homem ou mulher, idade, estilo, roupa, cenário típico.
5. De 3 a 5 perfis que você quer modelar.
6. Os 2 ou 3 vídeos da pasta de exemplos que você mais quer ver refeitos primeiro.

## [ ] Confirmar o uso das chaves que já existem no AutoBrokers
- **Para quê:** usar o que você já paga, sem contratar nada novo
- **Custo:** teto de US$ 5 por chave, avisando cada uso
- **Tempo seu:** 1 minuto (responder "ok" ou ajustar o teto)
- **Quando:** quando der
- **Minha recomendação:** aprovar com esse teto (nota 88)

Você disse que há saldo nas chaves da Claude e da OpenAI. Entendi assim (me corrija se errei): posso usá-las em testes, com teto de **US$ 5 no total** até você dizer outro valor. Elas servem para roteiro, análise dos vídeos e o juiz automático — **não** fazem a troca de personagem em vídeo.

Vi que o arquivo de credenciais também tem chaves do **Gemini** (melhor gerador de imagens para a ficha do personagem, cerca de US$ 2 por ficha de 40 imagens) e do **ElevenLabs** (voz). Não usei nenhuma. Posso usar com o mesmo teto? Atenção: o consumo sai do mesmo saldo do AutoBrokers. Eu só leio a chave; não mexo em nada lá.

## [ ] Gravar 2 clipes seus de 10 a 15 segundos
- **Para quê:** material 100% seu para testar casos difíceis sem risco de direito autoral
- **Custo:** R$ 0
- **Tempo seu:** 10 minutos
- **Quando:** opcional
- **Minha recomendação:** fazer quando sobrar tempo (nota 70)

1. Celular em pé (vertical), boa luz, você falando para a câmera, da cintura para cima.
2. Clipe 1: fala normal, gesticulando.
3. Clipe 2: segurando um objeto (copo, caixa, celular) e mostrando para a câmera.
4. Salve os arquivos na pasta `dados/insumos/meus-clipes/` e me avise.

## [ ] Ler as 4 regras que eu assumi e dizer se concorda
- **Para quê:** são decisões de negócio e de risco — são suas, não minhas
- **Custo:** R$ 0
- **Tempo seu:** 3 minutos
- **Quando:** antes de publicarmos qualquer vídeo
- **Minha recomendação:** manter as quatro (nota 90)

1. **Direitos:** todo vídeo importado tem um campo "direitos de uso". Vídeo de terceiros entra como *referência*: modelamos o formato (ritmo, estrutura, enquadramento) e trocamos pessoa, voz, cenário e texto. Republicar o vídeo de outra pessoa quase igual dá derrubada e processo.
2. **Selo de IA:** todo vídeo publicado sai marcado como feito com IA. Instagram, TikTok e YouTube exigem, e a Meta anunciou punição para quem esconde.
3. **Sem título falso:** personagem sintético não se apresenta como "Dr." nem como profissional com registro que não existe.
4. **Contas:** não crio contas de rede social em massa por robô. As contas são suas, conectadas por você.

## [ ] Ligar o GitHub (cópia de segurança do código)
- **Para quê:** hoje o código só existe nesta máquina
- **Custo:** R$ 0
- **Tempo seu:** 3 minutos
- **Quando:** opcional, esta semana
- **Minha recomendação:** fazer (nota 75)

1. No terminal do VS Code, digite `gh auth login` e siga as perguntas (GitHub.com → HTTPS → entrar pelo navegador).
2. Me avise. Eu crio um repositório **privado** e envio o código.
