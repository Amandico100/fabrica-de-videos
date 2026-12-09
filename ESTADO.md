# Estado do projeto

Ponto de retomada. Atualizado ao fim de cada bloco de trabalho. Última atualização: **2026-12-09 (quarta), fim da noite**.

## Onde estamos

| Peça | Situação |
|---|---|
| Pesquisa (R1–R5) | pronta em `docs/pesquisa/` |
| SPEC-000 carta do projeto | pronta |
| SPEC-001 fio de ponta a ponta | motor, linha de comando e testes prontos; revisão independente feita e corrigida; faltam **A7 e A8 dentro do motor** (precisam de `HF_TOKEN`) |
| SPEC-002 painel | API e painel prontos (8 telas, `web/dist`); conferido por teste da API e por navegador de verdade clicando o fluxo inteiro (`web/e2e/fluxo.mjs`); falta o olhar do fundador |
| Revisão independente | 1º juiz 55/100 + time vermelho 15 achados → corrigido. 2º juiz **74/100**, sem bloqueador → os 5 consertos pedidos foram aplicados (tabelas no fim da SPEC-001). Próximo julgamento depois de A7/A8 |
| Lista "Preciso de você" | `TAREFAS-DO-AMANDUS.md` + tela no painel (8 tarefas abertas) |
| Tela "O que falta" | `ROTEIRO.md` + tela no painel: 15 etapas até os 200 vídeos/dia, com situação de cada uma |
| SPEC-003 bancada de modelos | 1º parecer 64/100 → **reescrita** para o orçamento de US$ 10 (gratuito primeiro). Falta rejulgar. Passos 1 e 2 da ordem de construção prontos (trava de direitos; provedores WaveSpeed e Viggle) |
| SPEC-004 ficha de personagem | 1º parecer 56/100 → **reescrita** (mudanças no motor explícitas, custo US$ 0). Falta rejulgar. Nada construído |
| Modelos por chamada | fal.ai, WaveSpeed e Viggle escritos e testados sem rede; **desligados** até existir a chave de cada um e teto em `FABRICA_SPEND_CAP_USD` |
| Orçamento do fundador | **US$ 10 no total** (2026-12-09). Recomendação registrada: não depositar ainda; ver SPEC-003, "Orçamento" |

## A prova real (o que já existe para ver)

- Quadro-chave gerado por IA de verdade (FLUX.2 klein 4B, custo R$ 0, 13 s): personagem de teste "Pablo" na pose e no cenário da atriz. Ver `dados/insumos/prova1/comparar_quadros.jpg`. Foi gerado fora do motor e entregue como arquivo, então no banco aparece como `externo`.
- Trabalho real `job_f702b8f48d41` (projeto `bancada`) parado no portão. Ele foi planejado **antes** da etapa "ajustar" (som e duração do original), então o vídeo dele sairia mudo.
- Trabalho real **`job_0ed37645a3d7`** (projeto `bancada`): criado já com a etapa "ajustar", quadro-chave e vídeo por IA dentro do motor. Falhou na cota anônima do Hugging Face, com a mensagem certa. **É este que se retoma** quando o token chegar.
- Projeto `demonstracao`: trabalho simulado `job_0af26821e781` concluído, com uma correção aplicada. Serve para o fundador ver o fluxo inteiro sem gastar nada.

## O que trava e o que não trava

- **Trava só a prova de vídeo:** a cota anônima do Hugging Face acabou. Quando houver `HF_TOKEN` no `.env`: no painel, abrir `job_0ed37645a3d7` e clicar em "Tentar de novo" (o servidor relê o `.env` sozinho), ou pela linha de comando `fabrica continuar job_0ed37645a3d7`. Para criar outro do zero:

  ```bash
  python -m uv run --extra bancada fabrica modelar src_262264050c71 --tomadas 0 \
    --referencia dados/insumos/personagem/pablo_base_0.png \
    --provedor-quadro hf-flux2-klein-4b --provedor hf-wan22-animate
  # olhar o quadro em dados/saidas/<trabalho>/quadros/ e então:
  python -m uv run --extra bancada fabrica aprovar <trabalho>
  ```

  Custo R$ 0. Cerca de 75 s de GPU para 5 s de vídeo em 360×640.
- **Não trava:** conferência do painel no navegador, SPEC-003 em diante.

## Próximos passos, em ordem

1. Depois de mexer no painel, rodar o passeio pelo navegador (instalação separada, só simulados, não toca nos dados reais):

   ```bash
   FABRICA_DATA_DIR=<pasta temporária> python -m uv run --extra bancada fabrica servir --porta 8611   # em segundo plano
   cd web && npm run e2e -- http://127.0.0.1:8611 <clipe.mp4> <imagem.png> <pasta das fotos>
   ```
2. Com `HF_TOKEN`: rodar a prova acima, assistir, registrar defeito/custo/tempo em SPEC-001 (A7, A8, A9).
3. Com `WAVESPEED_API_KEY` e teto 2: o mesmo clipe de 5 s em `wavespeed-wan22-animate` e `wavespeed-scail2` (US$ 0,20 cada, do crédito grátis). fal.ai fica para verba nova.
4. Rejulgar a SPEC-001 (juiz novo). Meta 90+.
5. SPEC-003, na ordem de construção dela: passo 3 (sessão de placa + provedor `comfy` contra ComfyUI falso), passo 4 (avaliações e tela Bancada), passo 5 (aplicativo do Modal). Nada disso precisa de chave. Rejulgar a SPEC antes do passo 3.
6. SPEC-004: passos 1 a 5 da ordem de construção dela não precisam de chave. Rejulgar a SPEC antes de começar.
7. SPEC-005 voz e boca · SPEC-006 análise em camadas (a escrever).
8. Ao fim de cada bloco: atualizar `ROTEIRO.md` e este arquivo.

## Achados que mudam o plano

- O fal.ai vai tirar do ar o Wan 2.2 Animate em **2027-01-04** e indica o **MiniMax H3 Max Recast** como sucessor: troca as pessoas mantendo movimento, câmera, cortes e som; aceita 5–30 s e até 4 pessoas. Preço conferido em 2026-12-09: cerca de US$ 2,25 por 10 s em 768p (≈ R$ 77 por minuto). É régua de qualidade, não caminho de produção.
- O Wan no fal cobra por "segundo de 16 quadros": um vídeo a 30 quadros/s custa quase o dobro do preço anunciado por segundo.
- Nesta máquina cada processo demora segundos para abrir (antivírus). Teste completo leva de 8 a 20 minutos: rodar em segundo plano.

- **Dá para fazer a primeira rodada inteira sem gastar** (conferido nas páginas oficiais em 2026-12-09): WaveSpeed dá US$ 1 a conta nova, sem cartão, e roda Wan2.2-Animate e SCAIL-2 a US$ 0,04/s; Modal dá US$ 30 de placa por mês (exige cartão e limite travado); Viggle dá US$ 1 (100 s da régua). No RunPod, a 5090 comunitária custa US$ 0,69/h, sem volume de rede, e a máquina aceita hora marcada para parar (`stopAt`).

## Decisões já tomadas (não reabrir sem motivo novo)

- Sem projeto novo no Supabase por enquanto (custaria US$ 10/mês a mais): banco local SQLite, uma instalação = uma pasta.
- Não hospedar na VPS do AutoBrokers (já está no limite de memória).
- Método "quadro-chave aprovado antes do vídeo": errar custa centavos, não dólares.
- Wan-Animate-2 não troca personagem dentro da cena; o candidato aberto é Wan2.2-Animate-14B (ou SCAIL-2). Viggle/H3 fica como régua de qualidade.
- Publicação futura por agregador atrás de interface própria; selo de IA sempre.

## Ambiente

- Windows, máquina fraca; antivírus deixa cada processo lento (teste completo: 60 testes, 5 a 10 min). `uv` via `python -m uv`; ffmpeg em `C:\Users\amand\tools\ffmpeg\bin`.
- Chaves presentes no `.env`: nenhuma ainda (`HF_TOKEN`, `WAVESPEED_API_KEY`, `MODAL_TOKEN_ID`, `MODAL_TOKEN_SECRET`, `VIGGLE_API_KEY`, `FAL_KEY`, `RUNPOD_API_KEY` vazias; `FABRICA_SPEND_CAP_USD=0`). Os testes nunca leem o `.env` de verdade.
- Gasto acumulado do projeto: **R$ 0** (📊 medido).
