# Estado do projeto

Ponto de retomada. Atualizado ao fim de cada bloco de trabalho. Última atualização: **2026-12-09 (quarta), noite**.

## Onde estamos

| Peça | Situação |
|---|---|
| Pesquisa (R1–R5) | pronta em `docs/pesquisa/` |
| SPEC-000 carta do projeto | pronta |
| SPEC-001 fio de ponta a ponta | motor, linha de comando e testes prontos; revisão independente feita e corrigida; faltam **A7 e A8 dentro do motor** (precisam de `HF_TOKEN`) |
| SPEC-002 painel | API e painel construídos (`web/`, compilado em `web/dist`); falta conferir o fluxo num navegador |
| Revisão independente | juiz 55/100 + time vermelho 15 achados → correções aplicadas (tabela no fim da SPEC-001). Falta rejulgar depois de A7/A8 |
| Lista "Preciso de você" | `TAREFAS-DO-AMANDUS.md` + tela no painel |
| Modelos pagos (fal.ai) | provedores escritos e testados sem rede; **desligados** até existir `FAL_KEY` e teto em `FABRICA_SPEND_CAP_USD` |

## A prova real (o que já existe para ver)

- Quadro-chave gerado por IA de verdade (FLUX.2 klein 4B, custo R$ 0, 13 s): personagem de teste "Pablo" na pose e no cenário da atriz. Ver `dados/insumos/prova1/comparar_quadros.jpg`. Foi gerado fora do motor e entregue como arquivo, então no banco aparece como `externo`.
- Trabalho real `job_f702b8f48d41` (projeto `bancada`) parado no portão. Ele foi planejado **antes** da etapa "ajustar" (som e duração do original), então o vídeo dele sairia mudo.

## O que trava e o que não trava

- **Trava só a prova de vídeo:** a cota anônima do Hugging Face acabou. Quando houver `HF_TOKEN` no `.env`, criar um trabalho **novo** (para o quadro-chave e o vídeo saírem de dentro do motor, com som):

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

1. Abrir `fabrica servir`, passar pelo fluxo B3/B4/B6 da SPEC-002 num navegador e corrigir o que aparecer.
2. Com `HF_TOKEN`: rodar a prova acima, assistir, registrar defeito/custo/tempo em SPEC-001 (A7, A8, A9).
3. Com `FAL_KEY` e teto: o mesmo clipe em `fal-wan22-animate` (720p) e `fal-h3-max-recast` (régua), cerca de US$ 2.
4. Rejulgar a SPEC-001 (juiz novo). Meta 90+.
5. SPEC-003 bancada de modelos em GPU alugada (precisa de `RUNPOD_API_KEY`): medir R$/minuto de verdade.
6. SPEC-004 ficha de personagem · SPEC-005 voz e boca · SPEC-006 análise em camadas.

## Achados que mudam o plano

- O fal.ai vai tirar do ar o Wan 2.2 Animate em **2027-01-04** e indica o **MiniMax H3 Max Recast** como sucessor: troca as pessoas mantendo movimento, câmera, cortes e som; aceita 5–30 s e até 4 pessoas. Preço conferido em 2026-12-09: cerca de US$ 2,25 por 10 s em 768p (≈ R$ 77 por minuto). É régua de qualidade, não caminho de produção.
- O Wan no fal cobra por "segundo de 16 quadros": um vídeo a 30 quadros/s custa quase o dobro do preço anunciado por segundo.
- Nesta máquina cada processo demora segundos para abrir (antivírus). Teste completo leva de 8 a 20 minutos: rodar em segundo plano.

## Decisões já tomadas (não reabrir sem motivo novo)

- Sem projeto novo no Supabase por enquanto (custaria US$ 10/mês a mais): banco local SQLite, uma instalação = uma pasta.
- Não hospedar na VPS do AutoBrokers (já está no limite de memória).
- Método "quadro-chave aprovado antes do vídeo": errar custa centavos, não dólares.
- Wan-Animate-2 não troca personagem dentro da cena; o candidato aberto é Wan2.2-Animate-14B (ou SCAIL-2). Viggle/H3 fica como régua de qualidade.
- Publicação futura por agregador atrás de interface própria; selo de IA sempre.

## Ambiente

- Windows, máquina fraca; antivírus deixa cada processo lento (teste completo ~10 min). `uv` via `python -m uv`; ffmpeg em `C:\Users\amand\tools\ffmpeg\bin`.
- Chaves presentes no `.env`: nenhuma ainda (`HF_TOKEN`, `FAL_KEY`, `RUNPOD_API_KEY` vazias; `FABRICA_SPEND_CAP_USD=0`).
- Gasto acumulado do projeto: **R$ 0** (📊 medido).
