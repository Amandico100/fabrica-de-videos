# R9 — JoyAI-Video-Edit 1.1 numa RTX 5090 alugada (RunPod), prova com dinheiro

Data: 2026-12-10. Placa: RTX 5090 32 GB, nuvem segura do RunPod (EUR-NO-1), US$ 1,39/h.
Marcas: 📊 medido · 🧮 calculado a partir do medido · 💭 estimativa/opinião.

## 0. Resumo em 8 linhas

1. **Roda, sim.** O 1.1 instalou e rodou na 5090 no modo oficial "RTX 5090" (FP8 + SageAttention + LOW_VRAM, sem PE): 📊 pico de VRAM 26,6 GB em 480p e 32,1 GB (a placa inteira) em 720p.
2. **Gasto real: 📊 US$ 1,65** (saldo de US$ 15,00 para US$ 13,35). A máquina ficou ligada 📊 70,3 min. No fim: 📊 zero máquinas e zero volumes, confirmado pela API.
3. **Geração barata:** 📊 de 1,2 a 1,9 s de placa por segundo de vídeo em 480p (2 passos) e 2,5 s/s em 720p. Isso dá 🧮 US$ 0,028/min (R$ 0,16) em 480p nesta placa e metade disso na 5090 comunitária.
4. **O caro é o tempo fixo de cada sessão:** 📊 cerca de 41 min antes do primeiro quadro (subir a máquina, instalar, baixar 51 GB e compilar/carregar, que sozinho leva 25 min). Cada troca de resolução custa mais 25 min.
5. **Qualidade (💭 minha nota: 4/10):** trocou a pessoa pela Lia, com movimento e mãos preservados, e trocou o cenário quando pedido. Mas ignorou "manter o moletom" (vestiu a camiseta branca da referência), apagou a expressão (piscadela e sorriso largo viraram sorriso leve), deixou a pele lisa "de IA" e embaralhou o texto do fundo. O 720p não ficou visivelmente melhor.
6. **Wan 2.2 Animate (WaveSpeed) no mesmo clipe foi melhor** em expressão, roupa e fundo (💭 cerca de 6/10). Ele continua sendo o campeão aberto.
7. **Recomendação:** não virar caminho de produção agora. O JoyAI fica como ferramenta de troca de cenário/roupa por instrução e como candidato a reteste quando sair versão nova (a JD diz que trabalha nela).
8. Repetir a prova: `python bancada/placa/joyai11_prova.py --espera-min 15` (seção 7).

## 1. O que foi feito

| Etapa | Tempo | Observação |
|---|---|---|
| Criar a máquina → RUNNING | 📊 < 1 s | RunPod v2 `POST /v2/pods`, nome `fabrica-joyai11-prova`, `disk`=130 GB, sem `mounts` |
| Contêiner pronto (exec responde) | 📊 156 s | imagem `runpod/pytorch:3.0.0-cu1281-torch291-ubuntu2404` (CUDA 12.8.1 devel, Python 3.12, torch 2.9.1 já instalado) |
| Envio de arquivos | 📊 ~30 s | pelo endpoint `exec` da API (base64 em pedaços), sem SSH |
| Instalação (pip + downloads + compilações) | 📊 10,7 min (13,2 min contando as falhas) | ver seção 5 (dois erros nossos custaram cerca de 5 min) |
| — pip do projeto | 📊 25 s | sem a pilha do Qwen PE |
| — download MiMo-VL 7B (16,6 GB) | 📊 77 s | |
| — download DiT 1101 face++ (32,5 GB) + VAE (1,5 GB) | 📊 334 s | sem `HF_TOKEN` (pesos públicos) |
| — compilar `joyomni_ops` (FP8, sm_120a) | 📊 5,4 min | em paralelo com o download |
| — compilar SageAttention 2.2 (patch do repo) | 📊 3,2 min | em paralelo |
| Subir servidor 480p (carregar + compilar + aquecer) | 📊 1515 s = 25,3 min | detalhe abaixo |
| 4 rodadas em 480p | 📊 ~2 min | |
| Subir servidor 720p (de novo, outra resolução) | 📊 1514 s = 25,2 min | |
| 1 rodada em 720p + baixar resultados | 📊 ~2 min | |
| **Ligada no total** | **📊 70,3 min** | 🧮 70,3/60 × 1,39 = US$ 1,63; medido pelo saldo: US$ 1,65 |

**Para onde vão os 25 min de "subir o servidor"** (📊 log `server_840x480.log`): 2,5 min para ler o DiT do disco; 1,6 min para converter em FP8 e montar o codificador de texto na CPU; cerca de 18 min de `torch.compile`/autotune do VAE (cada formato de quadro, deitado e em pé, leva cerca de 3 min); e 📊 157,6 s de aquecimento do pipeline inteiro. Quase tudo é compilação que pode ir para cache (seção 4).

Versões: repositório `jd-opensource/JoyAI-Video-Edit` commit `079ac87` (2026-12-04); pesos `dit/joyai_video_edit_dit_1101_face++.pth`; driver 595.112, CUDA do host 13.2, RAM da máquina 117 GB, 15 vCPU.

## 2. Rodadas (480p = 480×840 em pé, que é a resolução oficial da 5090; 720p = 720×1248)

O clipe é `atuacao_5s.mp4` (Mixkit, 120 quadros a 23,976 qps). A referência é o rosto-mestre da Lia (`art_ee470310fd2d9e1f`). O modelo aceita **uma** imagem de referência por sessão, então a folha de expressões não foi usada. Saída sem compressão no servidor (modo `source=file`, gravação em H.264 de 8 Mb/s).

| Rodada | Pedido | Resolução | Passos | Semente | Quadros | Geração | Placa s / s de vídeo | 🧮 US$/min de vídeo (só geração, 1,39/h) |
|---|---|---|---|---|---|---|---|---|
| r1 | trocar a pessoa | 480×840 | 2 | 42 | 120 | 📊 9,51 s | 📊 1,90 (1ª sessão, fria) | 0,044 |
| r2 | pessoa + "white chef jacket" + "bright professional kitchen" | 480×840 | 2 | 42 | 120 | 📊 7,53 s | 📊 1,50 | 0,035 |
| r3 | trocar a pessoa, 10 s (clipe repetido 2×) | 480×840 | 2 | 42 | 240 | 📊 12,02 s | 📊 **1,20** | 0,028 |
| r4 | trocar a pessoa | 480×840 | **4** | 7 | 120 | 📊 10,92 s | 📊 2,18 | 0,051 |
| r5 | trocar a pessoa | **720×1248** | 2 | 42 | 120 | 📊 12,73 s | 📊 2,54 | 0,059 |

- Cada sessão tem cerca de 3 s de atraso até o primeiro quadro, que pesa menos em vídeos longos. 🧮 Pela diferença r3 − r2, o custo marginal é de cerca de 0,9 s de placa por segundo de vídeo, perto do "tempo real" que a JD anuncia.
- Comando de cada rodada (dentro da máquina, com o servidor no ar): `python cliente_ws.py --video atuacao_5s.mp4 --prompt-file prompt_pessoa.txt --ref lia_rosto.png --seed 42 --steps 2 --repetir 1`. Servidor: `servidor.sh 840 480 24` (ou `1248 720 16` para r5). As variáveis são as do DEPLOYMENT.md para a 5090: `JOYOMNI_FA4_ATTN=0 JOYOMNI_SAGE_ATTN=1 JOYOMNI_FP8_FAST_ACCUM=1 JOYOMNI_LOW_VRAM=1 JOYOMNI_PE_BACKEND=none`.
- Prompts (em `dados/insumos/prova11/prompt_*.txt`): escritos no formato que o próprio PE do JoyAI gera ("Replace the woman with the woman from the reference image, featuring …"), porque o PE (Qwen 27B) fica desligado na 5090.
- **Vídeo longo:** não existe "modo longo" separado. O servidor é de fluxo contínuo, com memória limitada (KV) e reinício a cada 600 quadros (`kv_reset_frames`). Os 10 s saíram sem deriva visível em relação aos 5 s (💭).

## 3. Custo por minuto de vídeo (🧮, 480p, 2 passos)

Premissas: geração a 📊 1,2 s de placa por s de vídeo (r3). Tempo fixo **medido** = 📊 41 min por sessão (2,6 boot + 0,5 envio + 13,2 instalação + 25,3 servidor). Câmbio US$ 1 = R$ 5,60. Meta do dono: R$ 2/min.

| Cenário | Placa ligada | 5090 segura US$ 1,39/h | 5090 comunitária US$ 0,69/h |
|---|---|---|---|
| Sessão com 1 vídeo de 1 min | 41 + 1,2 = 42,2 min | US$ 0,98/min = **R$ 5,48/min** | US$ 0,49/min = **R$ 2,72/min** |
| Lote de 30 min de vídeo | 41 + 36 = 77 min | US$ 0,059/min = **R$ 0,33/min** | US$ 0,030/min = **R$ 0,17/min** |
| Lote de 200 min de vídeo | 41 + 240 = 281 min | US$ 0,033/min = **R$ 0,18/min** | US$ 0,016/min = **R$ 0,09/min** |
| Só geração (sem tempo fixo) | 1,2 min por min | US$ 0,028/min = R$ 0,16 | US$ 0,014/min = R$ 0,08 |

Em 720p (📊 2,54 s/s), a geração custa 🧮 US$ 0,059/min (R$ 0,33) na segura e US$ 0,029/min (R$ 0,16) na comunitária. Não inclui refação de tomadas reprovadas: 💭 com a qualidade atual, quase toda tomada seria reprovada, o que torna a conta acima irrelevante até a qualidade subir.

**Conclusão de custo:** o modelo é barato de rodar. O problema é só o tempo fixo, e ele se dilui em lote. Vídeo avulso de 1 min só fecha a meta (R$ 2/min) se o tempo fixo cair para menos de cerca de 10 min.

## 4. Como reduzir o tempo fixo, e quanto custa guardar

| Medida | Tira | Custo de guardar | Status |
|---|---|---|---|
| Corrigir os dois erros desta prova (CRLF, `--include` do hf CLI); já corrigidos em `bancada/placa/` | ~5 min | 0 | 📊 feito |
| Volume de rede com os 51 GB de pesos + o cache de compilação (`JOYOMNI_CACHE_ROOT`: inductor/triton/nv) | download (~6 min) + 💭 a maior parte dos 18 min de autotune | 🧮 ~60 GB × US$ 0,07/GB-mês = **US$ 4,20/mês (R$ 23,50)** | 💭 não exercitado. Volume de rede só existe na nuvem segura (5090 a 1,39), fica preso a um data center e cobra parado |
| Imagem Docker própria com `joyomni_ops` + SageAttention já compilados (feita no GitHub Actions) | ~6 min de compilação | registro: Docker Hub gratuito para imagem pública; privado ou GHCR ~US$ 0,25/GB-mês acima da cota (💭 ~US$ 2–5/mês) | não feito |
| Um servidor por resolução (sem trocar 480p↔720p na mesma sessão) | 25 min por troca | 0 | regra de uso |
| Tudo junto | 💭 de 41 min para cerca de 6–8 min (boot da imagem + 2,5 min para ler o DiT + ~2,6 min de aquecimento) | ~US$ 4–9/mês | 💭 |

🧮 Com tempo fixo de 8 min, o vídeo avulso de 1 min custaria 9,2 min de placa: US$ 0,21 (R$ 1,19) na segura e US$ 0,11 (R$ 0,59) na comunitária. Já caberia na meta. **Só vale guardar algo depois que a qualidade passar** (seção 6).

## 5. Erros encontrados (todos já corrigidos nos scripts)

1. **Quebra de linha do Windows (CRLF)** no `setup.sh`: o bash recusou (`set: -\r: invalid option`). Corrigido normalizando para LF; o orquestrador também roda `sed -i 's/\r$//'` na máquina antes de executar.
2. **`hf download --include "a" "b/*"`**: no hf CLI atual, os nomes depois do repositório viram lista de arquivos e o `--include` é ignorado. Resultado: "File not found … vae/%2A", e o DiT não foi baixado. Corrigido listando os 3 arquivos explicitamente.
3. **No modo arquivo (`source=file`), o servidor não manda os quadros pelo WebSocket**: ele só grava `rec/<id>/output_*.mp4`, entregue pelo `finalize_recording`. O cliente pega o mp4 gravado.
4. **5090 comunitária (US$ 0,69/h) indisponível** por 10 min; o coordenador autorizou a segura (US$ 1,39/h, prazo de 120 min).
5. Não confirmado: se o `terminateOnExit` e o vigia `runpodctl remove pod` apagam a máquina sozinhos ao fim do prazo. A máquina foi apagada antes, pelo `try/finally` local (DELETE). Na criação, a API aceitou e devolveu `stopAt`, `restarts.policy=NEVER` e `terminateOnExit=true`, e o `runpodctl` existe na imagem, com `RUNPOD_POD_ID` presente.

## 6. Qualidade (💭 opinião minha, não medida)

Arquivos: `dados/insumos/prova11/joyai11_folha.jpg` (original, r1–r5; 4 quadros por linha), `folha_fable.jpg` do coordenador (original, r1, r2, r5), vídeos `r*/saida.mp4`; régua: `dados/insumos/prova12/wan480_wavespeed.mp4` e `wan_wavespeed_folha.jpg`.

Confiro as observações do coordenador:
- **Trocou pessoa, roupa e cenário de verdade:** confirmo para a pessoa (cabelo ondulado castanho na altura do ombro, argolas douradas, tom de pele e rosto parecidos com os da Lia e estáveis nos 10 s) e para o cenário (cozinha com coifa inox e luz branca). **Contesto em parte a roupa:** "white chef jacket" virou uma blusa branca comum de manga longa com um logotipo pequeno, sem a frente transpassada nem os botões de dólmã.
- **(a) Ignorou "keep the original hoodie":** confirmo, em todas as rodadas com a pessoa (r1, r3, r4, r5). Ela vestiu a camiseta branca da referência. Isso bate com a regra do próprio PE do JoyAI: "Whole-person replacement: replace the entire visible subject, including reference identity, outfit". Para manter a roupa, seria preciso uma referência da Lia já com a roupa desejada (💭 não testado).
- **(b) Expressão perdeu força:** confirmo. A piscadela (quadro 1) e o sorriso largo com dentes (quadro 4) viraram um sorriso leve de boca quase fechada. A articulação da fala também ficou fraca, o que seria problema para dublagem/sincronia.
- **(c) Textura lisa e cara de IA; texto do fundo embaralhado:** confirmo. A pele parece retocada, e os letreiros das caixas de cereal viram rabiscos (o Wan manteve "Cocoa Puffs" legível).
- **(d) 720p não ficou visivelmente melhor:** confirmo. Ficou um pouco mais nítido, mas com os mesmos defeitos, a 2× o tempo e usando a placa inteira (32,1 GB).
- A mais: as mãos e o movimento ficaram bons (sem dedos extras nos quadros vistos) e não notei cintilação forte entre quadros. 4 passos (r4) não mudaram nada visível em relação a 2.

**Nota 💭 4/10** para o JoyAI 1.1 nesta tarefa (troca de pessoa mantendo atuação). Wan 2.2 Animate no WaveSpeed, mesmo clipe: 💭 cerca de 6/10 (expressão, piscadela, dentes, moletom e fundo preservados; perde em nitidez a 480p). Nenhum dos dois chega à régua Higgsfield/Flow.

## 7. Recomendação

1. **Não promover o JoyAI 1.1 a caminho de produção** de troca de pessoa. O Wan 2.2 Animate continua campeão aberto (atenção: o fal tira o endpoint dele do ar em 2027-01-04; o WaveSpeed segue).
2. **Uso possível do JoyAI:** troca de cenário e de figurino por instrução, numa segunda passada sobre o vídeo do Wan (💭 a testar; 1 sessão em lote custaria pouco). Também vale um reteste quando a JD publicar o próximo checkpoint.
3. **Se for retestar:** (i) referência da Lia já vestida com a roupa-alvo; (ii) prompt "face-only" para preservar a roupa; (iii) não guardar volume antes de a qualidade passar; (iv) 5090 comunitária quando houver (metade do preço).
4. **Infra que já serve para qualquer modelo aberto:** `bancada/placa/runpod_sessao.py` (criar com `stopAt` + `NEVER/terminateOnExit`, exec, apagar, limpar, conferir zero) funcionou de ponta a ponta na API v2 do RunPod. Serve de base para a "Sessão de placa" da SPEC-003.

**Comando único para repetir** (da raiz do projeto; escolhe a primeira placa disponível da lista 5090 → RTX 6000 Ada → L40S → L40, até US$ 2,00/h, com preço/h × prazo ≤ US$ 2,80):

```bash
cd "/c/Users/amand/Projetos/VÍDEOS EM MASSA"
PYTHONIOENCODING=utf-8 python bancada/placa/joyai11_prova.py --espera-min 15
```

Saídas em `dados/insumos/prova11/` (`resumo.json`, `r*/saida.mp4`, `logs/`); folha: `python bancada/placa/joyai11/folha.py`. Para não refazer o 720p (25 min a mais), remova a linha `r5` de `RODADAS`.

## 8. Arquivos

- Scripts: `bancada/placa/runpod_sessao.py`, `bancada/placa/joyai11_prova.py`, `bancada/placa/joyai11/{setup.sh,servidor.sh,cliente_ws.py,folha.py}`. Sem segredo nenhum: a chave é lida do `.env` (`RUNPOD_API_KEY`) e nunca impressa.
- Resultados (fora do git): `dados/insumos/prova11/` — `resumo.json`, `r1…r5/{saida.mp4,metricas.json,cliente.log}`, `logs/` (tempos, VRAM por segundo, logs do servidor e das compilações), `joyai11_folha.jpg`.
- Só subiram para a placa: o clipe Mixkit licenciado, o rosto-mestre da Lia e os prompts. Nada de `VIDEOS EXEMPLOS/` nem de `dados/coleta/`, e o `HF_TOKEN` não foi usado.
