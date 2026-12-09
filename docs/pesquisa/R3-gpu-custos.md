# R3 — GPU sob demanda: preços, opções gratuitas, serverless vs pods e custo por minuto de vídeo

**Data da pesquisa:** 2026-12-09 · **Câmbio usado:** US$ 1 = R$ 5,70 · **IOF cartão internacional:** 3,5% (não incluído nos valores em R$, salvo quando indicado)

**Como ler este documento**

- **[V]** = verificado hoje em página oficial (preço/doc do próprio fornecedor) ou em dado ao vivo.
- **[V2]** = verificado apenas em fonte secundária datada (blog, agregador). Usar com cautela.
- **[NV]** = NÃO VERIFICADO (não consegui confirmar hoje; vem de inferência, de fonte desatualizada ou a página não expõe o dado).
- Os preços do Vast.ai vêm de uma consulta feita hoje à API pública de ofertas do próprio Vast (1 GPU, hosts verificados). São uma fotografia do mercado: mudam de hora em hora.
- Limitação da pesquisa: a cota de buscas web da sessão acabou antes do fim. Reddit e Civitai bloquearam o acesso. Por isso os benchmarks específicos de Wan Animate em RTX 5090 são poucos e a seção 6 mostra explicitamente o que é medição e o que é extrapolação.

---

## 0. Resumo executivo

1. **Primeiro teste real, custo zero:** Modal (plano Starter, US$ 30/mês de crédito grátis, GPU L40S de 48 GB). Exige cartão cadastrado, mas com limite de gasto configurado o desembolso é US$ 0. Não precisa de Docker no notebook: a imagem é construída na nuvem.
2. **Primeiro teste real em RTX 5090 (o hardware de produção):** Vast.ai com depósito mínimo de US$ 5 (R$ 28,50; cerca de R$ 29,50 com IOF). Dá de 7 a 10 horas de 5090.
3. **Produção recomendada:** RunPod, pré-pago, sem auto-recarga. Endpoint Serverless com `worker-comfyui` + network volume para rajadas pequenas (escala a zero) e pods sob demanda (RunPod ou Vast.ai) para lotes grandes, onde a hora de GPU custa de 2 a 3 vezes menos.
4. **Custo por minuto finalizado (720p vertical, pipeline classe Wan Animate, com LoRA de destilação, em 5090):** otimista R$ 1,09 · esperado R$ 3,85 · pessimista R$ 19,15. A API da fal.ai cobra US$ 0,08/s = R$ 27,36 por minuto em 720p.
5. **PIX:** nenhum fornecedor de GPU por hora confirmou PIX. Todos os verificados cobram em dólar no cartão (Stripe) ou cripto.

---

## 1. Preços por hora de GPU (on-demand e spot/interruptível)

### 1.1 RTX 5090 (32 GB)

| Fornecedor | Modo | US$/h | R$/h | Status | Observação |
|---|---|---|---|---|---|
| Salad | Prioridade "Batch" (interruptível) | 0,25 | 1,43 | [V] | Low 0,367 · Medium 0,483 · High 0,60. vCPU e RAM incluídos |
| Vast.ai | Interruptível (lance mínimo) | 0,25 mín · 0,51 mediana | 1,43 · 2,91 | [V] | 44 ofertas hoje |
| Packet.ai | "Dynamic" | 0,29 | 1,65 | [V] preço · [NV] estoque | Cobra por minuto; GPU parada continua cobrando a tarifa cheia |
| Vast.ai | On-demand | 0,46 mín · 0,63 p25 · **0,71 mediana** · 1,04 p75 | 2,62 · 3,59 · 4,05 · 5,93 | [V] | 47 ofertas hoje; banda cobrada à parte |
| Novita | On-demand / Spot | 0,50 / 0,25 | 2,85 / 1,43 | [NV] | Único dado é um post de 08/2025; página de preços atual não expõe os valores |
| Hostinger Brasil | Por hora | R$ 3,75 (≈ 0,66) | 3,75 | [V] preço · [NV] PIX | Cobra em reais; uso "arredondado para a próxima hora inteira" |
| RunPod Pod | Community Cloud | 0,69 | 3,93 | [V] | Valor vem dos dados estruturados da página de preços |
| Beam | On-demand / Serverless | 0,72 / 1,09 | 4,10 / 6,21 | [V] | No serverless, CPU e RAM são cobrados à parte (encarece bastante) |
| RunPod Pod | Secure Cloud | 1,39 | 7,92 | [V] | Único modo de pod que aceita network volume |
| RunPod Serverless | Por segundo | 1,89 (US$ 0,000525/s) | 10,77 | [V] | Tarifa única; a página não mostra mais "flex" e "active" |

Lambda, Hyperstack, Modal, Lightning AI e Thunder Compute **não oferecem RTX 5090** nas páginas de preço consultadas hoje.

### 1.2 RTX 4090 (24 GB)

| Fornecedor | Modo | US$/h | Status |
|---|---|---|---|
| Packet.ai | Dynamic / Dedicated | 0,15 / 0,39 | [V] |
| Salad | Batch / Low / Medium / High | 0,16 / 0,253 / 0,347 / 0,44 | [V] |
| Vast.ai | Interruptível | 0,22 mín · 0,40 mediana | [V] |
| RunPod Pod | Community / Secure | 0,34 / 0,89 | [V] |
| Vast.ai | On-demand | 0,36 mín · 0,54 mediana | [V] |
| Hostinger Brasil | Por hora | R$ 2,44 (≈ 0,43) | [V] |
| Beam | Serverless | 0,69 (+ CPU/RAM) | [V] |
| RunPod Serverless | Por segundo | 1,34 | [V] |

### 1.3 Classe 48 GB (L40S, L40, RTX A6000, A40)

| Fornecedor | GPU | Modo | US$/h | Status |
|---|---|---|---|---|
| Vast.ai | RTX A6000 | Interruptível / On-demand (mediana) | 0,30 / 0,48 | [V] (poucas ofertas: 6 e 9) |
| RunPod Pod | RTX A6000 | Community / Secure | 0,33 / 0,69 | [V] |
| RunPod Pod | A40 | Community / Secure | 0,35 / 0,59 | [V] |
| Thunder Compute | RTX A6000 | On-demand | 0,35 | [V] |
| Hyperstack | RTX A6000 | Spot / On-demand | 0,40 / 0,50 | [V] |
| Vast.ai | L40S | Interruptível / On-demand (mediana) | 0,44 / 0,74 | [V] (4 e 7 ofertas) |
| RunPod Pod | L40S | Community / Secure | 0,79 / 1,09 | [V] |
| Thunder Compute | L40 | On-demand | 0,79 | [V] |
| Hyperstack | L40 | Spot / On-demand | 0,80 / 1,00 | [V] |
| Hostinger Brasil | L40S | Por hora | R$ 5,68 (≈ 1,00) | [V] |
| Lambda | A6000 | On-demand | 1,09 | [V] |
| RunPod Serverless | A6000 / A40 | Por segundo | 1,22 | [V] |
| Hugging Face Spaces | L40S | Por hora | 1,80 | [V] |
| RunPod Serverless | L40 / L40S / 6000 Ada | Por segundo | 1,89 | [V] |
| Cerebrium | L40S | Por segundo | 1,95 (+ CPU/RAM) | [V] |
| Modal | L40S | Por segundo | 1,99 (US$ 0,000553/s) + CPU/RAM ≈ 2,4 a 2,6 total | [V] |
| Lightning AI | L40S | Por hora | 2,97 a 4,21 (a página mostra vários valores) | [V] parcial |
| Replicate | L40S | Por segundo | 3,51 | [V] |

### 1.4 RTX PRO 6000 Blackwell (96 GB)

| Fornecedor | Modo | US$/h | Status |
|---|---|---|---|
| Hostinger Brasil | Por hora | R$ 4,15 (≈ 0,73) | [V] preço |
| Packet.ai | Dynamic | 0,76 | [V] preço · [NV] estoque |
| Vast.ai | Interruptível (mediana) | 0,95 a 1,07 | [V] |
| Hyperstack | Spot / On-demand | 1,48 / 2,10 | [V] |
| Vast.ai | On-demand | 1,08 mín · 1,60 mediana | [V] (37 ofertas) |
| RunPod Pod | Community / Secure | 1,69 / 2,69 | [V] |
| RunPod Pod (fatia MIG 48 GB) | Community / Secure | 1,00 / 1,39 | [V] |
| Modal | Por segundo | 3,39 (US$ 0,000942/s) + CPU/RAM | [V] |
| RunPod Serverless | Por segundo | 3,69 | [V] |
| fal Serverless | Lista | 4,00 | [V] (acesso sob aprovação) |
| Lightning AI | Por hora | 4,64 | [V] |

### 1.5 A100 e H100

| Fornecedor | A100 80 GB (US$/h) | H100 80 GB (US$/h) | Status |
|---|---|---|---|
| Vast.ai on-demand (mediana) | 0,87 (PCIe) · 1,00 (SXM4) | 4,52 (só 3 ofertas) | [V] |
| Packet.ai | 0,79 dynamic · 1,29 dedicated | "em breve" | [V] |
| Thunder Compute | 1,09 | 3,20 | [V] |
| RunPod Pod Community / Secure | 1,19 / 2,09 (PCIe) | 1,99 / 2,89 (PCIe) · 2,69 / 4,39 (SXM) | [V] |
| Hyperstack on-demand (spot) | 1,40 (1,08) | 2,70 (2,00 PCIe) | [V] |
| DeepInfra (GPU dedicada p/ LLM) | 1,49 | 2,90 | [V] |
| Cerebrium | 2,10 | 3,40 | [V] |
| Modal | 2,69 (40 GB: 2,19) | 4,29 | [V] |
| RunPod Serverless | 2,99 | 5,89 | [V] |
| Lambda | 3,19 (40 GB: 1,99) | 3,79 a 4,89 | [V] |
| Baseten | 4,00 | 6,50 (MIG 40 GB: 3,75) | [V] |
| Replicate | 5,04 | 5,49 | [V] |
| fal Serverless | — | 4,50 | [V] |
| Lightning AI | 2,19 (40 GB) | 5,45 | [V] |

**Observações importantes**

- **TensorDock não existe mais como marca separada:** o site diz "TensorDock is now Lightning AI". [V]
- **RunPod não vende spot:** a própria página responde "No. Runpod sells on-demand pods, billed per second". [V]
- **Lambda ficou cara** para este uso (A6000 a US$ 1,09/h) e não tem 5090.

### 1.6 Cobrança, depósito mínimo e pagamento

| Fornecedor | Granularidade | Depósito / mínimo | Formas de pagamento | PIX | Status |
|---|---|---|---|---|---|
| Vast.ai | Por segundo | US$ 5 | Cartão (Stripe), cripto (BitPay, Crypto.com) | Não mencionado | [V] |
| RunPod | Por segundo (network volume por hora) | "a partir de US$ 10"; cartão pré-pago exige US$ 100 por transação; precisa ter saldo de 1 hora da configuração para subir pod | Cartão via Stripe, cripto (exige KYC) | Não mencionado | [V] |
| Salad | Por segundo, só em estado "running" | US$ 5 a 10.000 por compra | Cartão, USDC/USDT/RENDER na Solana | Não mencionado | [V] |
| Modal | Por segundo, sem incremento mínimo; fatura mensal | Sem depósito; cartão cadastrado obrigatório | Cartão (Stripe) | Não mencionado | [V] |
| Hyperstack | Por minuto | Não informado | — | — | [V] parcial |
| Thunder Compute | Por minuto | Não informado | Cartão salvo ou crédito pré-carregado | — | [V] |
| Packet.ai | Por minuto | "Sem mínimo" | Cartão | — | [V] |
| Lightning AI | Créditos | Sem cartão no plano Free | — | — | [V] parcial |
| Hostinger Brasil | Hora cheia (página contraditória) | Créditos em reais | PIX não aparece na página de GPU | [NV] | [V] parcial |
| Lambda | Não informado na página | — | — | — | [NV] |

**Sobre PIX e cartão brasileiro [V para a ausência, NV para alternativas]**

- Nenhuma documentação oficial de Vast.ai, RunPod, Salad, Modal ou Thunder menciona PIX.
- Todos os principais usam Stripe, que normalmente aceita cartão de crédito internacional emitido no Brasil. Não testei um cartão real, então a aceitação concreta é [NV].
- O IOF sobre compra internacional no cartão está em 3,5% (Decreto 12.499/2025, segundo imprensa de 12/2026). [V2]
- Caminhos para pagar "via PIX" indiretamente (comprar USDC por PIX numa corretora e pagar o Vast ou o Salad em cripto; conta global em dólar com cartão) existem, mas não verifiquei taxas nem viabilidade. [NV]
- A Hostinger Brasil lista GPU em reais (5090 a R$ 3,75/h), o que evita IOF. Não confirmei se a compra de créditos de GPU aceita PIX. [NV]

### 1.7 Armazenamento persistente, egress e cold start

| Fornecedor | Armazenamento (US$/GB-mês) | Cobra parado? | Egress | Status |
|---|---|---|---|---|
| RunPod | Disco do contêiner 0,10 · volume do pod 0,10 rodando e **0,20 parado** · network volume 0,07 (até 1 TB) e 0,05 acima | Sim | Grátis (entrada e saída) | [V] |
| Vast.ai | Definido por host; mediana hoje 0,20 a 0,33 (hosts de 5090: 0,27) | Sim: "Stopping an instance does not avoid storage costs" | Cobrado por byte, por host; mediana ≈ US$ 0,012/GB em cada sentido nos hosts de 5090 | [V] |
| Modal | Volumes 0,09/GiB-mês, com 1 TiB/mês incluído | — | 0,04/GiB, com 1 TiB/mês grátis no Starter | [V] |
| Thunder Compute | Disco 0,219 (100 GB por GPU incluídos, só cobra rodando) · snapshot 0,05 | Snapshot sim | Grátis | [V] |
| Hyperstack | ≈ 0,07 (US$ 0,000096774/GB-h) | Sim | Grátis | [V] |
| Lightning AI | 0,10 (50 GB de limite persistente no Free) | — | Grátis | [V] |
| Cerebrium | 0,05, primeiros 100 GB grátis | — | — | [V] |
| Beam | "Ainda não cobrado"; previsto ≈ 0,072 | — | — | [V] |
| Salad | Sem volume persistente documentado | — | — | [NV] |
| Packet.ai | Volumes cobrados à parte até serem apagados; tarifa não publicada | Sim | — | [V] parcial |

**Consequência prática no Vast.ai:** baixar 100 GB de pesos numa instância nova custa cerca de US$ 1,20 só de banda (100 × 0,012), além do tempo. Manter 150 GB parados custa cerca de US$ 30 a 40 por mês. No RunPod, o mesmo volume de 150 GB em network volume custa US$ 10,50/mês (R$ 59,85) e o tráfego é grátis.

**Cold start (o que os documentos dizem)**

- RunPod Serverless: puxar a imagem e pré-cachear modelos não é cobrado; carregar o modelo na GPU dentro do handler é cobrado. Network volume lê a 200–400 MB/s, então 30 GB levam cerca de 75 a 150 s e 60 GB cerca de 150 a 300 s (minha conta a partir da vazão documentada). FlashBoot vem ligado por padrão. [V]
- Salad: alocação, download da imagem e boot são gratuitos. [V]
- Beam: só cobra o tempo de carregar o código da aplicação. [V]
- Modal: exemplo oficial de ComfyUI relata cerca de 1 minuto na primeira inferência (Flux em L40S) e poucos segundos nas seguintes. [V2]

---

## 2. Computação GPU gratuita utilizável hoje

| Opção | O que dá | VRAM | Limites | Cartão? | Roda um modelo de vídeo 14B? | Status |
|---|---|---|---|---|---|---|
| **Modal Starter** | US$ 30/mês de crédito, renovável | L40S 48 GB (também A100 80 GB, RTX PRO 6000 96 GB, H100) | 10 GPUs simultâneas; função de até 24 h | **Sim**: "you must have a payment method on file in order to use Modal" | **Sim**, fp8 inteiro em L40S. US$ 30 ≈ 12 h de L40S com CPU/RAM | [V] |
| **Hugging Face ZeroGPU** | Conta grátis: 5 min/dia · PRO (US$ 9/mês): 40 min/dia, extra a US$ 1 por 10 min | 48 GB (metade de uma RTX PRO 6000 Blackwell); 96 GB consome cota em dobro | Só Gradio; função padrão de 60 s; conta grátis com mais de 30 dias pode hospedar 2 Spaces | Não | VRAM sobra, mas 5 min/dia = um clipe curto. Serve para teste de fumaça, não para workers ComfyUI | [V] |
| **Kaggle** | ≈ 30 h/semana de GPU (número não publicado na doc; aparece na conta) | 2× T4 de 16 GB (P100 teria sido aposentada em 15/09/2026) | Sessão de 12 h; 20 GB de saída | Não | Só quantizado (GGUF Q4 ≈ 9,7 GB) e muito lento. Estimo 15 a 30 min por clipe de 5 s em 480p com LoRA de 4 passos [NV] | [V2] |
| **Google Colab grátis** | GPU "muito restrita", em geral T4 16 GB | 16 GB | Até 12 h; a FAQ proíbe no plano grátis usar "web UI" para geração de conteúdo e shells remotos | Não | ComfyUI viola as regras do plano grátis. Tecnicamente igual ao Kaggle | [V] regras · [V2] GPU |
| **Colab Pay As You Go** | US$ 9,99 por 100 unidades; A100 40 GB ≈ 5,4 unidades/h (≈ US$ 0,54/h); L4 ≈ 1,71; T4 ≈ 1,19 | até 40 GB | Disponibilidade de A100 não garantida | Sim | Sim em A100. É pago, mas muito barato | [V2] |
| **Lightning AI Free** | 1 Studio de CPU grátis 24/7 (reinício a cada 4 h); créditos de GPU: fontes citam "até 30 créditos iniciais, uma vez" | T4, L4, L40S sem limite de sessão | 50 GB persistentes; pede telefone | Não ("No credit card") | Sim em L40S, se os créditos existirem para a conta | [V] plano · [NV] créditos |
| Paperspace / DigitalOcean Gradient | GPU grátis M4000 | 8 GB | 6 h; capacidade escassa | Divergente | Não | [V2] |
| RunPod | Sem crédito de cadastro. Bônus de indicação aleatório de US$ 5 a 500 depois de carregar US$ 10 (cerca de 96% recebem US$ 10 ou menos) | — | — | Sim | — | [V] |
| Vast.ai, Salad, Thunder | Sem crédito grátis documentado (Salad declara "no free trial") | — | — | — | — | [V] Salad · [NV] demais |
| Google Cloud (US$ 300) | GPUs não entram na oferta gratuita | — | — | Sim | Não | [V2] |
| AMD Developer Cloud | US$ 100 (MI300X 192 GB), sob aprovação, expira em 30 dias | 192 GB | ROCm, não CUDA | — | Arriscado: pilha ComfyUI/Wan é CUDA | [V2] |

**Programas de crédito para startups**

| Programa | Oferta | Exigência | Status |
|---|---|---|---|
| RunPod Startup — Starter | US$ 1.000 em créditos | Startup que captou menos de US$ 1 milhão | [V] |
| RunPod Startup — Venture | US$ 5.000 | Portfólio de VC verificado | [V] |
| Modal for Startups | "Milhares" de créditos, valor não publicado | Ter captado de VC parceiro, ou mais de US$ 1 milhão | [V] |
| Google for Startups | US$ 2.000 para MVP | — | [V2] |
| AWS Activate | US$ 1.000 para fundadores | — | [V2] |
| NVIDIA Inception | Créditos de parceiros, sem valor publicado | Sem taxa nem participação | [V2] |

O único que parece ao alcance de um fundador solo sem investimento é o **RunPod Starter (US$ 1.000)**. Vale a candidatura; não verifiquei taxa de aprovação. [NV]

---

## 3. Serverless vs pods alugados para o padrão em rajadas

### 3.1 Comparação

| Plataforma | GPU 32/48 GB e preço | Cache de pesos | Cold start com 20–60 GB | Duração máxima do job | Teto de gasto | ComfyUI | Status |
|---|---|---|---|---|---|---|---|
| **RunPod Serverless** | 5090 US$ 0,000525/s (1,89/h) · A6000/A40 48 GB 0,000339/s (1,22/h) · L40S 1,89/h | Network volume (0,07/GB-mês) montado em `/runpod-volume`; "cached models" | ≈ 1,5 a 5 min de leitura do volume, cobrado quando ocorre no handler | 5 s a 7 dias (padrão do console: 600 s) | Saldo pré-pago sem auto-pay = teto real; limite padrão de US$ 80/h; `max workers` | `runpod-workers/worker-comfyui` oficial | [V] |
| **Modal** | L40S US$ 0,000553/s + CPU/RAM (≈ 2,4 a 2,6/h); sem 5090 | Volumes (1 TiB/mês incluído) | ≈ 1 min no exemplo Flux; snapshot de memória de CPU reduz o boot do servidor ComfyUI | 24 h (padrão 300 s) | "Spend limit" do workspace: ao atingir, "Modal stops workloads that would incur additional out-of-pocket charges" | Exemplo oficial `comfyapp.py` | [V] |
| **Beam** | 5090 1,09/h e 4090 0,69/h, **mais** US$ 0,19/vCPU-h e 0,02/GiB-h | Volumes (ainda sem cobrança) | Não cobra carga da imagem | Não informado | Plano Developer US$ 20/mês com US$ 20 de crédito | Não verificado | [V] parcial |
| **Cerebrium** | L40S US$ 0,000542/s + CPU/RAM | 100 GB grátis, depois 0,05 | Não informado | Não informado | Plano Hobby grátis + uso | Não verificado | [V] parcial |
| **Replicate (Cog)** | L40S US$ 0,000975/s (3,51/h) | Dentro da imagem | Não informado; modelo privado paga setup + ocioso + ativo | Não informado | Limite de instâncias máximas | Via Cog | [V] |
| **fal Serverless** | RTX PRO 6000 4,00/h · H100 4,50/h | Não verificado | Não verificado | Não informado | Créditos pré-pagos | Há exemplo de ComfyUI | [V] parcial — **acesso sob aprovação por conta** |
| **Baseten** | Sem classe 32/48 GB barata; A100 4,00/h, H100 MIG 40 GB 3,75/h | — | — | — | — | — | [V] |
| **Comfy API (Comfy Cloud, oficial)** | Preço por hora só aparece no seletor de GPU | Biblioteca de modelos do workspace | "pode esperar alguns minutos" com 0 workers quentes | Não informado | Não informado | Nativo | [V] funcionamento · [NV] preço |

### 3.2 Estado dos workers ComfyUI de código aberto

| Projeto | Estado em 2026-12-09 | Status |
|---|---|---|
| `runpod-workers/worker-comfyui` | Versão 5.11.0 publicada em 2026-09-21; 750 estrelas; AGPL-3.0; não arquivado. Imagem `-base` sem modelos; nós customizados via Dockerfile próprio (`comfy-node-install`); modelos via network volume em `/runpod-volume/models/...`; upload de saída para S3. | [V] |
| `BennyKok/comfyui-deploy` (ComfyDeploy) | Reaberto como open source em 09/2025 (backend + frontend); último push em 2026-11-06; último release v2.0.0 (03/2025); 1.542 estrelas; AGPL-3.0. | [V] |
| `modal-labs/modal-examples` (ComfyUI) | Repositório com push hoje (2026-12-09); MIT. | [V] |
| `SaladTechnologies/comfyui-api` | Não consegui consultar (limite da API do GitHub). | [NV] |

**Limitações do `worker-comfyui` que afetam vídeo [V]**

- Payload de entrada limitado a cerca de 10 MB (`/run`) e 20 MB (`/runsync`). Vídeo de referência tem de entrar por URL (R2), não em base64.
- Network volume não serve para instalar nós customizados: é preciso imagem Docker própria.
- A partir da 5.0.0 a saída mudou de formato (`output.images`).

**Sem Docker no notebook:** a imagem customizada precisa ser construída fora da máquina local (por exemplo, GitHub Actions publicando num registry). No Modal isso não é necessário, porque a imagem é definida em Python e construída na nuvem. A integração "build a partir do GitHub" do RunPod não foi verificada hoje. [NV]

### 3.3 Qual escolher para "escala a zero, paga só enquanto renderiza, workers ComfyUI"

**RunPod Serverless + `worker-comfyui` + network volume.** Motivos:

1. É o único serverless verificado com **RTX 5090** e classe 48 GB a preço razoável, com worker ComfyUI oficial e mantido.
2. Timeout de execução de até 7 dias cobre vídeos longos; cobrança por segundo; ocioso padrão de 5 s.
3. Teto de gasto real: saldo pré-pago com auto-pay desligado. Quando zera, tudo para.
4. O mesmo network volume serve a pods Secure Cloud, então a troca serverless ↔ pod não exige mover pesos.

**Ressalva de custo:** serverless 5090 custa US$ 1,89/h contra US$ 0,69 (pod community) ou US$ 0,71 (mediana Vast). O prêmio é de cerca de US$ 1,18/h. Um pod tem 5 a 10 minutos de boot e cauda ociosa, o que custa cerca de US$ 0,10 a 0,20 por lote. **Regra prática: lote que precisa de mais de ~30 minutos de GPU vai para pod; menos que isso, serverless.**

**Modal** é a segunda opção: melhor experiência de desenvolvimento, crédito grátis mensal e limite de gasto nativo. Mas não tem 5090, e a L40S sai por cerca de US$ 2,5/h sendo mais lenta, o que leva o custo por minuto de vídeo para perto do preço da API da fal (ver seção 6).

---

## 4. APIs hospedadas por uso (modelos abertos de vídeo)

| Fornecedor | Modelo | Preço | US$ por minuto de saída | R$ por minuto | Status |
|---|---|---|---|---|---|
| fal.ai | Wan 2.2 14B Animate (move / replace) | 480p US$ 0,04/s · 580p 0,06/s · 720p 0,08/s (a 16 fps) | 2,40 · 3,60 · 4,80 | 13,68 · 20,52 · 27,36 | [V] |
| fal.ai | Wan VACE 14B | 580p US$ 0,06/s · 720p 0,08/s | 3,60 · 4,80 | 20,52 · 27,36 | [V] |
| WaveSpeedAI | Wan 2.2 Animate (e Animate 2) | US$ 0,20 por 5 s em 480p · 0,40 por 5 s em 720p; mínimo de 5 s; máximo cobrado 120 s | 2,40 · 4,80 | 13,68 · 27,36 | [V] |
| RunPod Public Endpoints | Wan 2.2 I2V 720p (não é Animate) | US$ 0,30 por 5 s | 3,60 | 20,52 | [V] |
| DeepInfra | Wan 2.2 T2V A14B (não é Animate) | US$ 0,033/s | 1,98 | 11,29 | [V] |
| Replicate | Wan 2.1 I2V | 480p US$ 0,09/s · 720p 0,25/s | 5,40 · 15,00 | 30,78 · 85,50 | [V] |
| Replicate | Wan 2.2 "fast" T2V/I2V | US$ 0,05 por vídeo em 480p · 0,10 em 720p | ≈ 0,60 · 1,20 (clipes de 5 s) | 3,42 · 6,84 | [V2] (post de lançamento) |
| Replicate | Wan 2.2 Animate | Página não mostra preço | — | — | [NV] |
| SiliconFlow | Wan 2.2 A14B | US$ 0,29 por vídeo | ≈ 3,48 | 19,84 | [V2] |
| Runware | Wan 2.x | Não listado na página de preços | — | — | [NV] |
| Novita, Segmind | Wan Animate / VACE | Não encontrei preço | — | — | [NV] |

### 4.1 Ponto de equilíbrio: API vs GPU própria

**Premissas declaradas**

- Produto: 1 minuto finalizado em 720p, pipeline classe Wan Animate.
- API: fal ou WaveSpeed a US$ 0,08/s = **US$ 4,80/min**. Sem custo fixo. Retentativas também são pagas (ignorado aqui, o que favorece a API).
- GPU própria, cenário esperado da seção 6: 57 minutos de GPU por minuto finalizado em 5090 a US$ 0,71/h = **US$ 0,675/min**.
- Custo fixo mensal da opção própria: network volume de 150 GB no RunPod = US$ 10,50. O R2 é necessário nos dois casos e fica fora da conta.
- Tempo de engenharia valorado em zero (o fundador faz).

**Conta**

- Volume de equilíbrio = custo fixo ÷ (preço API − custo próprio)
- Esperado: 10,50 ÷ (4,80 − 0,675) = **2,5 minutos finalizados por mês**
- Pessimista em pod Secure (US$ 3,36/min): 10,50 ÷ (4,80 − 3,36) = **7,3 min/mês**
- Pessimista em serverless (US$ 4,57/min): 10,50 ÷ (4,80 − 4,57) = **46 min/mês**
- Em 480p (API US$ 2,40/min; próprio ≈ US$ 0,30/min): 10,50 ÷ 2,10 = **5 min/mês**

**Leitura:** a API só compensa nos primeiros testes (até cerca de 3 a 10 minutos finalizados por mês) ou se o pipeline próprio ficar no cenário pessimista em serverless. Outra forma de ver: US$ 4,80 compram 6,8 horas de 5090 a US$ 0,71; o pipeline próprio só perde se gastar mais que isso por minuto de vídeo (mais de 400 s de GPU por segundo de vídeo). Rodar **sem** LoRA de destilação (20 passos) chega perto dessa faixa: estimo US$ 3,1 a 3,6 por minuto. [NV]

**Exemplo de lote de 100 vídeos de 1 minuto (cenário esperado, 95 horas de GPU)**

| Onde | US$ | R$ |
|---|---|---|
| Vast.ai on-demand (0,71/h) | 67 | 384 |
| RunPod pod Secure (1,39/h) | 132 | 753 |
| RunPod Serverless (1,89/h) | 180 | 1.023 |
| fal.ai 720p | 480 | 2.736 |

---

## 5. Armazenamento de objetos para os artefatos de vídeo

| Serviço | Preço de armazenamento | Egress | Camada grátis | 300 GB/mês | 500 GB/mês | Status |
|---|---|---|---|---|---|---|
| **Cloudflare R2** | US$ 0,015/GB-mês hoje; **sobe para 0,0185** (assinaturas novas a partir de 01/01/2027; existentes mantêm 0,015 até 15/03/2027) | Grátis | 10 GB, 1 milhão de operações classe A, 10 milhões classe B | US$ 4,35 → 5,37 | US$ 7,35 → 9,07 | [V] |
| **Backblaze B2** | US$ 6,95/TB-mês (≈ 0,00695/GB) | Grátis até 3× o armazenado; ilimitado via Cloudflare e outros parceiros; excedente 0,01/GB | 10 GB | ≈ US$ 2,02 | ≈ US$ 3,41 | [V] |
| Wasabi | US$ 7,99/TB-mês, **mínimo de 1 TB cobrado** e retenção mínima de 90 dias | Grátis | — | US$ 7,99 | US$ 7,99 | [V] |
| Hetzner Object Storage | € 6,49/mês com 1 TB de armazenamento e 1 TB de egress incluídos; egress extra € 1/TB | Incluso até 1 TB | — | € 6,49 | € 6,49 | [V] (só Europa) |
| Supabase Storage | Free: 1 GB e arquivo de até 50 MB. Pro US$ 25/mês com 100 GB; extra 0,0213/GB | 250 GB incluídos, depois US$ 0,09/GB | 1 GB | US$ 29,26 | US$ 33,52 | [V] |

**Recomendação para 200–500 GB: Cloudflare R2.**

- Egress grátis para qualquer destino, sem regra de proporção. Isso importa porque os workers vão baixar referências e, se os pesos forem espelhados lá, puxar dezenas de GB a cada boot.
- API S3, URLs pré-assinadas (resolve o limite de payload do `worker-comfyui`), camada grátis de 10 GB para começar.
- Custo previsível: R$ 25 a 52 por mês para 300–500 GB, já com o preço novo.
- **Alternativa mais barata:** Backblaze B2 (cerca de 40% do preço do R2). Bom para arquivo frio de masters. O limite de egress de 3× pode ser atingido se os workers baixarem pesos repetidamente.
- **Evitar:** Supabase Storage para vídeo (caro e com egress pago) e Wasabi (retenção mínima de 90 dias penaliza arquivos intermediários).
- Regra de ciclo de vida: apagar intermediários (frames, segmentos, máscaras) depois de 7 a 14 dias mantém o volume abaixo de 300 GB.

---

## 6. Modelo de custo realista: 1 minuto de vídeo 720p vertical em RTX 5090

### 6.1 Benchmarks encontrados

| # | Fonte | Modelo e configuração | GPU | Tempo | Segundos de GPU por segundo de vídeo | Status |
|---|---|---|---|---|---|---|
| 1 | Guia RunPod (atualizado em 12/11/2026), citando o template do ComfyUI | Wan 2.2 14B fp8, 640×640, 81 quadros, **20 passos**, sem LoRA | GPU de 24 GB | ≈ 513 s (536 na primeira) | ≈ 101 | [V] |
| 2 | Idem | Mesma cena, **4 passos com LoRA Lightning** | GPU de 24 GB | ≈ 71 s (108 na primeira) | ≈ 14 | [V] |
| 3 | LightX2V (card oficial do LightWan2.2-A14B) | I2V 720p, 40 passos, sem destilação | 1× RTX 5090 | 2.685 s | ≈ 530 (assumindo 81 quadros) | [V] (dado do próprio projeto) |
| 4 | Idem | I2V 720p, **4 passos destilado**, framework otimizado | 1× RTX 5090 | 26,7 s | ≈ 5 | [V] (melhor caso, não é ComfyUI comum) |
| 5 | bestgpuforai via dev.to (07/2026) | Wan 2.2 14B 720p, 5 s, workflow padrão fp8 (passos não informados) | RTX 5090 / 4090 | ≈ 1:45 / ≈ 2:40 | ≈ 21 / 32 | [V2] |
| 6 | Idem | Wan 2.2 14B 720p, 10 s | RTX 5090 | ≈ 4:10 (4090: falta de memória) | ≈ 25 | [V2] |
| 7 | Card no Hugging Face (medido em 08/12/2026) | **Wan 2.2 Animate 2 14B destilado, 4 passos**, 480×832, 89 quadros, int8 | RTX 3090 | 248 s (bf16 com offload: 404 s) | ≈ 45 | [V] (um único teste auto-relatado) |
| 8 | Blog do ComfyUI (08/08/2026) | Wan Animate 2: nó `WanAnimate2Cache` corta o tempo "aproximadamente pela metade" | — | — | — | [V] (alegação do fornecedor) |
| 9 | Artigo no Civitai (visto só no resumo da busca) | Workflow não identificado: ≈ 56 vídeos/h em H100, 39 em 5090, 21 em L40S | — | — | — | [NV] |
| 10 | Blog Wink (25/08/2026) | Wan 2.2 Animate "tipicamente 3 a 8 minutos" por clipe | — | — | — | [V2], vago |

**Requisitos de memória e arquivos (guia RunPod) [V]**

- Wan Animate fp8: arquivo de 18,4 GB; conjunto fp8 completo ≈ 28,8 GB; versão bf16 34,6 GB.
- "Wan Animate fp8: 48 GB na prática", segundo o guia. Em 32 GB (5090), 720p deve exigir fp8 com offload parcial ou GGUF. [NV]
- Animate trabalha em segmentos de 77 quadros (≈ 4,8 s a 16 fps); a configuração de referência usa 6 passos, CFG 1 e LoRA LightX2V.
- Um minuto de vídeo = 960 quadros a 16 fps = cerca de 13 segmentos encadeados.

### 6.2 Como cheguei à estimativa para Wan Animate em 720p na 5090 (extrapolação, [NV])

1. I2V 720p com LoRA de 4 passos na 5090: 21 a 25 s por segundo de vídeo (linhas 5 e 6; coerente com a linha 2 escalada por área e pela diferença 4090 → 5090).
2. Animate é mais pesado que I2V: a linha 7 dá 45 s/s numa 3090 em 480p, contra cerca de 25 s/s que a mesma 3090 faria em I2V (linha 2 × 1,8). Fator ≈ 1,8.
3. Animate 720p na 5090 ≈ 23 × 1,8 ≈ **40 s por segundo de vídeo**, com LoRA, sem o nó de cache.
4. Com `WanAnimate2Cache` (metade) ≈ **20 s/s**. Com 6 a 8 passos, offload por falta de VRAM e pré-processamento pesado (pose, rosto, máscaras) ≈ **90 s/s**.
5. Sem LoRA (20 passos): cerca de 5× o item 3 ≈ 200 s/s.

**Nenhuma dessas quatro cifras é medição direta em 5090. O primeiro teste real existe justamente para substituí-las.**

### 6.3 Custo por minuto finalizado

| Cenário | s de GPU por s de vídeo | Render (min) | Retentativas | Cold start, ociosidade, TTS/lip-sync/ASR (min) | Total GPU-min | US$/h | **US$ por min** | **R$ por min** |
|---|---|---|---|---|---|---|---|---|
| Otimista | 20 | 20 | +10% | 1 | 23 | 0,50 (Vast abaixo da mediana) | **0,19** | **1,09** |
| Esperado | 40 | 40 | +30% | 5 | 57 | 0,71 (mediana Vast) | **0,67** | **3,85** |
| Pessimista | 90 | 90 | +50% | 10 | 145 | 1,39 (RunPod Secure) | **3,36** | **19,15** |

**Cenário esperado (57 GPU-min) em outros preços**

| Onde | US$/h | US$ por min finalizado | R$ por min finalizado |
|---|---|---|---|
| Salad, prioridade Batch | 0,25 | 0,24 | 1,35 |
| RunPod pod Community | 0,69 | 0,66 | 3,74 |
| Vast.ai on-demand (mediana) | 0,71 | 0,67 | 3,85 |
| RunPod pod Secure | 1,39 | 1,32 | 7,53 |
| RunPod Serverless | 1,89 | 1,80 | 10,23 |
| Modal L40S (≈ 2,5/h e ≈ 1,85× mais lenta [NV]) | 2,50 | ≈ 4,39 | ≈ 25,00 |
| fal.ai API 720p (referência) | — | 4,80 | 27,36 |

**Outras variações**

- 480p em vez de 720p: cerca de 2,25× menos computação. Esperado ≈ US$ 0,30 = R$ 1,70 por minuto. [NV]
- Sem LoRA de destilação: esperado ≈ US$ 3,1 a 3,6 = R$ 18 a 20 por minuto. [NV]
- Somar 3,5% de IOF sobre qualquer valor pago no cartão.
- Custos fixos mensais fora da tabela: network volume de 150 GB (US$ 10,50 = R$ 59,85), R2 de 300 GB (≈ US$ 5 = R$ 29), VPS.

---

## 7. Pegadinhas de confiabilidade em marketplaces (Vast.ai) e mitigação

| Risco | O que a documentação diz | Mitigação | Status |
|---|---|---|---|
| Perda de dados ao destruir | "All data is permanently lost when instance is destroyed" | Tratar todo worker como descartável; resultado vai para o R2 ao fim de cada job | [V] |
| Armazenamento cobrando com a instância parada | "Stopping an instance does not avoid storage costs"; tarifa parada pode ser maior | Destruir ao fim do lote, nunca só parar | [V] |
| Volume preso a uma máquina | "Tied to the physical machine where created"; não migra | Não depender de volume local; espelhar pesos no R2 | [V] |
| Fim do contrato do host | Ao chegar a data final, a instância é parada; a doc manda assumir que será perdida | Filtrar ofertas por data final distante; copiar dados antes | [V] |
| Interruptível derrubado por lance maior | O processo é morto e a instância "may wait long to resume" | Usar on-demand para jobs longos; se usar interruptível, checkpoint por segmento de 77 quadros | [V] |
| Banda cobrada por byte | Tarifa varia por host (hoje de US$ 0,003 a 0,038/GB) | Filtrar por custo de banda; baixar pesos uma vez por instância | [V] |
| Saldo zerado | Instâncias param; sem cartão cadastrado, instâncias e dados são destruídos; com cartão, o déficit é cobrado | Pré-pago sem auto-recarga e alerta de saldo; aceitar que os dados somem | [V] |
| Host cai no meio do job | Não coberto pela doc consultada | Fila com idempotência e retentativa por segmento; heartbeat do worker no orquestrador | [NV] |
| Instância parada não volta porque a GPU foi alugada por outro | Não coberto pela doc consultada | Não usar "stop" como estado de espera | [NV] |
| Download lento ou pull de imagem demorado | Não coberto; a mediana de download anunciada hoje é ≈ 2 Gbit/s, mas é auto-declarada | Filtrar por velocidade e confiabilidade (mediana hoje 0,99); abortar e trocar de host se o boot passar de N minutos | [V] dado ao vivo · [NV] comportamento |
| Segurança (host é um terceiro) | Não coberto | Não colocar segredos de longa duração no worker; usar URLs pré-assinadas com validade curta | [NV] |

**Pegadinhas equivalentes no RunPod [V]**

- Saldo em US$ 0: pods sem network volume são **terminados e os dados não voltam**; com network volume, o pod para e os dados ficam, mas o volume pode ser apagado se a dívida de armazenamento continuar.
- Network volume só funciona em pods Secure Cloud e prende o endpoint a um datacenter.
- Créditos não são reembolsáveis.
- Disco de volume de pod parado custa o dobro (US$ 0,20/GB-mês).

**Salad [V parcial]:** preço mais baixo, mas os nós são máquinas de terceiros, sem volume persistente documentado, e "charges that exceed your available balance are invoiced". Bom candidato para lotes grandes tolerantes a falha numa fase posterior, não para começar.

---

## 8. Plano recomendado

### 8.1 Primeiro teste real — custo US$ 0 (Modal)

1. Criar conta no Modal e cadastrar o cartão (obrigatório). Em Settings → Usage & Billing, definir o **spend limit** do workspace no menor valor permitido.
2. No notebook: instalar Python, `pip install modal`, `modal setup`.
3. Criar um Volume e baixar os pesos **dentro do Modal** com uma função só de CPU: conjunto Wan Animate fp8 (≈ 29 GB: modelo de 18,4 GB, encoder umT5 fp8 de 6,7 GB, VAE, CLIP Vision, LoRA LightX2V).
4. Adaptar o exemplo oficial de ComfyUI do Modal para `gpu="L40S"` e os nós necessários; abrir a interface com `modal serve`.
5. Rodar o template de Animate em 480p (1 segmento de 77 quadros), depois 720p, depois 3 segmentos encadeados. Anotar: cold start, segundos por passo, pico de VRAM, segundos totais por segmento.
6. Encerrar com `modal app stop` e conferir o painel de uso.

- **Consumo estimado:** 3 a 4 horas de L40S ≈ US$ 8 a 10 dos US$ 30 de crédito.
- **Custo máximo:** US$ 0 (R$ 0) com o limite configurado. O crédito renova todo mês.
- **Limite do teste:** L40S não é 5090. Os tempos servem para validar o pipeline, não para fechar o custo.

### 8.2 Teste representativo em 5090 — até US$ 5 (Vast.ai)

1. Criar conta, depositar US$ 5 (mínimo), **sem** ativar autobilling.
2. Filtrar: 1× RTX 5090, host verificado, confiabilidade ≥ 0,99, download ≥ 1 Gbit/s, banda barata, disco de 100 GB, on-demand.
3. Usar o template de ComfyUI, baixar os mesmos pesos, repetir as medições do item 5 acima.
4. **Destruir** a instância (não apenas parar).

- **Custo máximo:** US$ 5 = R$ 28,50 (≈ R$ 29,50 com IOF). Rende de 7 a 10 horas a US$ 0,46–0,71/h, menos o disco e cerca de US$ 0,50 de banda.

Se o cartão for recusado no Modal: usar o plano Free do Lightning AI (sem cartão), sabendo que a existência de créditos de GPU para a conta é [NV].

### 8.3 Produção

- **Fornecedor principal: RunPod, pré-pago, auto-pay desligado** (carregar US$ 10 a 25 por vez; o saldo é o teto de gasto).
- **Pesos:** network volume de 150 GB (US$ 10,50/mês). É o único custo fixo. Espelho dos pesos no R2.
- **Rajadas pequenas (até ~30 min de GPU):** endpoint Serverless com `worker-comfyui` em imagem própria, 0 workers ativos, 2 a 3 workers máximos, timeout de execução explícito, 5090 ou 48 GB.
- **Lotes grandes:** o orquestrador na VPS sobe pods por API (RunPod Secure com o mesmo volume a US$ 1,39/h; ou Vast.ai/RunPod Community a ≈ US$ 0,70/h baixando pesos do R2), consome a fila e destrói o pod quando a fila esvazia.
- **Artefatos:** Cloudflare R2 com ciclo de vida para intermediários.
- **Tetos em camadas:** saldo pré-pago → `max workers` e timeout por job → orçamento diário aplicado pelo orquestrador → cartão virtual com limite baixo.
- **Candidatar-se ao RunPod Startup Starter (US$ 1.000).**

---

## 9. O que ficou NÃO VERIFICADO (resumo)

1. Tempos de Wan Animate em RTX 5090 a 720p: todas as cifras da seção 6.2 são extrapolação.
2. Aceitação real de cartão brasileiro em cada fornecedor e qualquer rota de PIX.
3. Créditos de GPU do plano Free do Lightning AI (quantidade e se são únicos ou mensais).
4. Preços atuais de GPU da Novita; preços de Wan Animate em Replicate, Runware, Novita, Segmind.
5. Cota semanal exata do Kaggle e aposentadoria da P100 (fontes secundárias); viabilidade e tempo de um 14B quantizado em T4.
6. Unidades de computação por hora do Colab (fonte secundária de 03/2026).
7. Comportamentos do Vast.ai não descritos na doc consultada (host offline, instância parada que não volta, pulls lentos).
8. Velocidade relativa L40S vs 5090 (vem de um artigo do Civitai que não consegui abrir).
9. Depósito mínimo do Hyperstack e do Thunder; granularidade de cobrança da Lambda.
10. Preços do Comfy API serverless oficial; build de imagem direto do GitHub no RunPod.

---

## 10. Fontes

**Preços e documentação de GPU**

- RunPod preços: https://www.runpod.io/pricing
- RunPod preços de pods (doc): https://docs.runpod.io/pods/pricing
- RunPod preços serverless (doc): https://docs.runpod.io/serverless/pricing
- RunPod configuração de endpoint: https://docs.runpod.io/serverless/endpoints/endpoint-configurations
- RunPod cobrança: https://docs.runpod.io/accounts-billing/billing
- RunPod network volumes: https://docs.runpod.io/storage/network-volumes
- RunPod indicações: https://docs.runpod.io/references/referrals
- RunPod programa de startups: https://www.runpod.io/startup-program
- RunPod endpoint público Wan 2.2 I2V: https://docs.runpod.io/public-endpoints/models/wan-2-2-i2v
- Vast.ai preços: https://vast.ai/pricing
- Vast.ai API pública de ofertas (consulta ao vivo): https://console.vast.ai/api/v0/bundles/
- Vast.ai cobrança: https://docs.vast.ai/documentation/reference/billing
- Vast.ai preços de instância: https://docs.vast.ai/documentation/instances/pricing
- Vast.ai tipos de armazenamento: https://docs.vast.ai/documentation/instances/storage/types
- Vast.ai FAQ tipos de aluguel: https://docs.vast.ai/documentation/reference/faq/rental-types
- Vast.ai FAQ instâncias: https://docs.vast.ai/documentation/reference/faq/instances
- Vast.ai início rápido (depósito mínimo): https://docs.vast.ai/documentation/get-started/quickstart
- Modal preços: https://modal.com/pricing
- Modal cobrança: https://modal.com/docs/guide/billing
- Modal orçamentos: https://modal.com/docs/guide/budgets
- Modal timeouts: https://modal.com/docs/guide/timeouts
- Modal exemplo ComfyUI: https://modal.com/docs/examples/comfyapp
- Modal startups: https://modal.com/startups
- Modal, camadas grátis (09/2026): https://modal.com/resources/best-free-cloud-gpu-tiers
- Lambda preços: https://lambda.com/pricing
- Thunder Compute preços: https://www.thundercompute.com/pricing
- Thunder Compute cobrança: https://www.thundercompute.com/docs/billing
- Thunder Compute, preços de 5090 (01/12/2026): https://www.thundercompute.com/blog/nvidia-rtx-5090-pricing
- Hyperstack preços: https://www.hyperstack.cloud/gpu-pricing
- Salad preços: https://salad.com/pricing
- Salad cobrança do Container Engine: https://docs.salad.com/container-engine/explanation/billing/pricing
- Salad cobrança geral: https://docs.salad.com/general/explanation/billing
- Lightning AI preços: https://lightning.ai/pricing
- Lightning AI FAQ de cobrança: https://lightning.ai/docs/platform/overview/faq/billing.md
- Lightning AI, histórico do plano Free: https://www.usagepricing.com/blueprint/activity/lightning-ai-2026-11-16-free-plan-gpu-hours-storage-cut
- TensorDock (agora Lightning AI): https://www.tensordock.com/cloud-gpus
- Packet.ai preços: https://packet.ai/pricing
- Hostinger Brasil GPU: https://www.hostinger.com/br/gpu-hosting
- Novita preços: https://novita.ai/pricing
- Novita, 5090 spot (08/2025): https://blogs.novita.ai/pt/rtx-5090-spot-instance/
- Agregador de preços de 5090: https://gpuperhour.com/rent/rtx-5090
- Beam preços: https://www.beam.cloud/pricing
- Baseten preços: https://www.baseten.co/pricing/
- Cerebrium preços: https://www.cerebrium.ai/pricing
- DeepInfra preços: https://deepinfra.com/pricing

**Gratuitos**

- Hugging Face ZeroGPU: https://huggingface.co/docs/hub/spaces-zerogpu
- Hugging Face preços: https://huggingface.co/pricing
- Colab FAQ: https://research.google.com/colaboratory/faq.html
- Colab, unidades por GPU: https://mccormickml.com/2024/04/23/colab-gpus-features-and-pricing/
- GPUs grátis em 2026 (21/09/2026): https://gpuperhour.com/blog/free-cloud-gpus-and-credits
- Paperspace preços: https://docs.digitalocean.com/products/paperspace/pricing

**Serverless e ComfyUI**

- worker-comfyui: https://github.com/runpod-workers/worker-comfyui
- worker-comfyui, customização: https://github.com/runpod-workers/worker-comfyui/blob/main/docs/customization.md
- ComfyDeploy: https://github.com/BennyKok/comfyui-deploy
- ComfyDeploy reaberto: https://www.comfydeploy.com/blog/re-open-sourcing-comfydeploy
- Exemplos do Modal: https://github.com/modal-labs/modal-examples
- Comfy API serverless: https://docs.comfy.org/development/serverless/overview
- fal Serverless: https://fal.ai/docs/serverless
- fal preços: https://fal.ai/pricing
- Replicate preços: https://replicate.com/pricing
- Replicate deployments: https://replicate.com/docs/topics/deployments

**APIs de vídeo**

- fal Wan 2.2 Animate move: https://fal.ai/models/fal-ai/wan/v2.2-14b/animate/move
- fal Wan 2.2 Animate replace: https://fal.ai/models/fal-ai/wan/v2.2-14b/animate/replace
- fal Wan VACE 14B: https://fal.ai/models/fal-ai/wan-vace-14b
- WaveSpeedAI Wan 2.2 Animate: https://wavespeed.ai/models/wavespeed-ai/wan-2.2/animate
- WaveSpeedAI Wan 2.2 Animate 2: https://wavespeed.ai/models/wavespeed-ai/wan-2.2/animate-2
- Replicate Wan 2.2: https://replicate.com/blog/wan-22
- Replicate Wan 2.2 Animate replace: https://replicate.com/wan-video/wan-2.2-animate-replace
- DeepInfra Wan 2.2 T2V: https://deepinfra.com/Wan-AI/Wan2.2-T2V-A14B
- Runware preços: https://runware.ai/pricing
- Comparativo de APIs Wan 2.2 (11/10/2026): https://aiidelist.com/blog/cheapest-wan-2-2-api-pricing-2026

**Armazenamento**

- Cloudflare R2: https://developers.cloudflare.com/r2/pricing/
- Backblaze B2: https://www.backblaze.com/cloud-storage/pricing
- Supabase: https://supabase.com/pricing
- Wasabi: https://wasabi.com/pricing
- Hetzner Object Storage: https://www.hetzner.com/storage/object-storage/

**Benchmarks e modelo**

- Guia RunPod ComfyUI Wan 2.2 (12/11/2026): https://www.runpod.io/articles/guides/comfyui-wan-2-2
- LightWan2.2-A14B (benchmarks em 5090): https://huggingface.co/lightx2v/LightWan2.2-A14B
- Wan2.2 Animate 2 destilado int8 (3090, 08/12/2026): https://huggingface.co/yashikota/Wan2.2-Animate-2-14B-Distilled-4step-int8
- 5090 vs 4090 para vídeo: https://dev.to/thurmon_demich/rtx-5090-vs-4090-for-video-gen-in-2026-32gb-matters-k3i
- Doc ComfyUI Wan 2.2 Animate: https://docs.comfy.org/tutorials/video/wan/wan2-2-animate
- Wan Animate 2 no ComfyUI (08/08/2026): https://blog.comfy.org/p/wan-animate-2-is-now-available-in
- Wink, Wan 2.2 Animate: https://wink.ai/blog/wan-2-2-animate
- Base de conhecimento Banodoco (Wan): https://nathanshipley.github.io/banodoco-kb/kb/wan/index.html
- Artigo Civitai (não acessível, 403): https://civitai.com/articles/22888

**Brasil**

- IOF cartão internacional 2026: https://www.jb.com.br/editorias/2026/12/04/iof-cartao-de-credito-internacional-2026-3-5-por-cento-viagem.html
