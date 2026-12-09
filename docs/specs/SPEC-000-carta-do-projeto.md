# SPEC-000 · Carta do projeto

**Estado:** vigente · **Escrita em:** 2026-12-09 · **Dono:** Fable (líder técnico) · **Fundador:** Amandus

Esta é a visão de arquitetura e o roteiro. Ela substitui o dossiê do Astra onde houver conflito.
As pesquisas que a sustentam estão em [docs/pesquisa/](../pesquisa/). Legenda: 📊 = medido/verificado em fonte primária; 💭 = estimativa ainda não medida por nós.

## 1. O produto, em uma frase

Uma fábrica onde eu escolho um projeto, entrego um vídeo e recebo outro vídeo — com o meu personagem, minha voz, meu cenário e minha oferta — pagando só o custo de máquina, e podendo corrigir um trecho sem refazer o resto.

## 2. O que eu mudei em relação ao dossiê (e por quê)

| # | Dossiê dizia | Decisão | Evidência |
|---|---|---|---|
| 1 | Trocar a pessoa no vídeo é a tarefa central | **O vídeo é tratado como camadas**: pessoa falando, recortes/B-roll, cartões de texto, legenda, áudio. Cada camada é recriada pelo meio mais barato e fiel e depois recomposta. | 📊 Quadros do Dr. Renan e do Thiago Nigro (`dados/regua/01.jpg`, `09.jpg`): tela dividida com notícia, print do app Notas, legenda palavra a palavra. Um modelo de troca de personagem sozinho deixaria tudo isso do dono original. |
| 2 | Wan-Animate-2 é a primeira escolha para "substituir" | Wan-Animate-2 **não tem modo de substituição**: só anima e recria o fundo pelo texto. Serve para "cenário novo". Para trocar a pessoa **mantendo a cena**: Wan2.2-Animate-14B (Apache) e SCAIL-2 (MIT). | 📊 R1 |
| 3 | JoyAI edita em tempo real na RTX 5090 | Só em 840×480, com build especial. Em 720p precisa de ~46 GB. Entra na bancada como editor, não como base de custo. | 📊 R1 |
| 4 | Orçamento de R$ 2/min | Estimativa nossa, ainda não medida: **R$ 1,09 / 3,85 / 19,15 por minuto** (otimista/esperado/pessimista) em 720p. O número real sai da bancada. | 💭 R3 |
| 5 | Personagem = imagens de referência genéricas | **Quadro-chave aprovado antes do vídeo**: edita-se o 1º quadro de cada tomada colocando nosso personagem, roupa e cenário (centavos, segundos) e só então se gasta GPU de vídeo. Roupa e cenário viram problema de imagem — barato e revisável. | 📊 R5 (template oficial do Comfy e guia oficial do Wan usam esse método) |
| 6 | Voz = TTS | Mesmo idioma: **conversão de voz** (mantém o ritmo e a emoção de quem atuou, troca o timbre) concorre com TTS em teste cego. Outro idioma: TTS + refazer a boca. | 💭 R2 (inferência a validar) |
| 7 | Supabase + VPS Hostinger existentes | **Não usar a VPS do AutoBrokers** (2 CPU/8 GB, já no limite) nem criar projeto Supabase agora (+US$ 10/mês 📊). Começo local, custo zero, com banco portável. | 📊 leitura do repo + docs Supabase |
| 8 | Postar pela API oficial de cada rede | TikTok recusa apps "utilitários de upload"; usar **agregador já auditado atrás de uma interface nossa**. Rótulo de conteúdo de IA é campo obrigatório. | 📊 R4 |
| 9 | Criar contas sociais automaticamente | **Não será feito.** Não existe rota dentro dos termos; o banimento se propaga entre contas ligadas. Uma conta por marca, criada à mão. | 📊 R4 |
| 10 | MiniMax H3 / Viggle Remake como motor | Melhor qualidade aparente e API a US$ 0,01/s, mas a licença do H3 exclui EUA, UE, Reino Unido e Coreia. Fica como **régua de qualidade**, não como base de quem quer vender em inglês. | 📊 R1 |

## 3. Arquitetura

```
 PAINEL (web)   LINHA DE COMANDO   MCP (Claude e outros)
        \              |              /
         ───────── SERVIÇOS ─────────          um só conjunto de casos de uso
                       |
   ┌───────────────────┼─────────────────────┐
   │  RECEITAS = APPS   │  MOTOR              │  CATÁLOGO
   │  (o plano de       │  roda, refaz,       │  capacidade → provedor/modelo
   │   tarefas)         │  contabiliza        │  (campeão, candidato, bancada)
   └───────────────────┼─────────────────────┘
                       |
                  PROVEDORES  ── ffmpeg local · GPU alugada (ComfyUI) · APIs · demos
                       |
              DEPÓSITO DE ARTEFATOS (por conteúdo) + BANCO (projetos, trabalhos, custos)
```

**Três ideias que seguram tudo:**

1. **Capacidade, não modelo.** As receitas pedem "trocar personagem", "gerar voz", "sincronizar boca". Quem atende é uma linha do catálogo. Sair um modelo melhor = registrar um provedor e mudar o estado no catálogo. Nenhum app muda. Só existe **um campeão** por capacidade; sem campeão o sistema falha com o motivo — nunca simula em silêncio.
2. **Tomada como unidade.** O vídeo é dividido nos cortes. Cada tomada tem suas tarefas e tentativas. "Corrija essa mão" refaz uma tarefa e só o que depende dela. O custo do retrabalho fica na conta.
3. **Três tipos de prova que não se misturam.** `montagem` (corte/colagem em CPU), `simulado` (provedor de mentira, vídeo marcado) e `generativo` (IA de verdade). Um vídeo com uma etapa simulada é rotulado simulado.

**Modelo de dados:** Projeto → Personagens (ficha + imagens + voz), Fontes (vídeo importado, com *direitos de uso*) → Tomadas → Trabalho (receita + parâmetros) → Tarefas → Tentativas (provedor, tempo, custo, evidência) → Artefatos.

**Onde roda:**
- Painel + motor: um serviço só (Python/FastAPI + interface web), banco SQLite e pasta de artefatos. "Uma instalação = uma pasta" — é isso que torna simples instalar para um cliente depois.
- Inferência: sempre fora (GPU alugada por segundo ou API). O laptop do fundador não roda modelo 📊.
- Produção futura: VPS própria pequena (ou a do cliente) + RunPod pré-pago (saldo = teto) + Cloudflare R2. Só contrata quando a bancada aprovar.

## 4. A linha de produção alvo (receita "modelar")

1. **Analisar** — medir, detectar cortes, transcrever com tempo por palavra, classificar cada tomada (pessoa falando / recorte / cartão / tela) e detectar o layout (tela dividida, legenda queimada).
2. **Roteiro** — reescrever a fala para o projeto: oferta/CTA, nomes, idioma, tamanho compatível com o tempo.
3. **Quadro-chave** — por tomada, 1º quadro com nosso personagem, roupa e cenário. *Portão barato: aprova a imagem antes do vídeo.*
4. **Voz** — conversão de voz (mesmo idioma) ou TTS (outro idioma), por tomada.
5. **Vídeo** — troca de personagem guiada pela atuação original + quadro-chave.
6. **Boca** — sincronismo labial só onde a fala mudou.
7. **Camadas** — recortes/B-roll próprios ou gerados; cartões refeitos como gráfico (texto exato, sem IA); legenda nova no estilo do projeto.
8. **Montar** — colar, mixar, exportar com metadados (incluindo rótulo de IA).
9. **Juiz** — cascata: checagens ffmpeg → identidade do rosto → sincronismo → áudio → rubrica visual por modelo → amostra humana. Reprovou: refaz só a tomada.

Modo **normal** = uma tentativa por tomada + juiz automático. Modo **AAA** = mais candidatos por tomada, juiz mais rigoroso, escalada opcional de um trecho difícil para API premium com teto de gasto definido pelo dono.

## 5. Modelos — ponto de partida da bancada

Nada aqui foi executado por nós ainda. Ordem = prioridade de teste.

| Capacidade | Candidatos | Régua paga |
|---|---|---|
| Trocar personagem mantendo a cena | Wan2.2-Animate-14B (Apache) · SCAIL-2 (MIT) | Viggle Remake · Genjutsu |
| Atuação com cenário novo | Wan-Animate-2 (Apache) | HappyWan API |
| Editar roupa/objeto/fundo | JoyAI-Video-Edit 1.1 · Bernini-R (Apache) | Google Flow |
| Quadro-chave / ficha | Qwen-Image-Edit-2511 (Apache) · Z-Image-Turbo (Apache) · FLUX 3 Klein (teto de receita) | Nano Banana 3 (~US$ 2 por ficha de 40 imagens 📊) |
| Voz PT-BR | Chatterbox pt-br (MIT, descontinuado) · VoxCPM2 (Apache) · Qwen3-TTS | ElevenLabs |
| Conversão de voz | Chatterbox VC (MIT) · Seed-VC (GPL, arquivado) | ElevenLabs Voice Changer (R$ 0,69/min 📊) |
| Boca | LatentSync 1.6 · InfiniteTalk V2V · X-Dub | — |
| Transcrição | Qwen3-ASR + ForcedAligner · faster-whisper | — |
| Tradução | LLM de ponta em laço fechado (mede duração e reescreve) | — |
| Geração do zero | Kandinsky 6.0 Pro Distill (MIT) · LTX-2.5 | Veo/Flow |

HappyWan e Wan 3.0: **nenhuma promessa oficial de abrir os pesos** 📊. Não esperamos por eles; entram como API opcional.

## 6. Roteiro de SPECs

| SPEC | Entrega | Depende de |
|---|---|---|
| **001** | Fio de ponta a ponta + 1º clipe transformado de verdade + refação de trecho | — |
| 002 | Painel: projetos, fontes, trabalhos, revisão lado a lado, pedir correção | 001 |
| 003 | Bancada: os candidatos de vídeo no mesmo clipe, com custo/tempo/nota | 001 |
| 004 | Ficha de personagem + quadro-chave aprovado antes do vídeo | 003 |
| 005 | Voz: A/B cego PT-BR, conversão × TTS, sincronismo labial | 003 |
| 006 | Análise em camadas: transcrição, layout, legenda nova, cartões | 002 |
| 007 | Roteiro e oferta: reescrita, CTA do projeto, idiomas | 006 |
| 008 | Juiz automático e modo AAA | 003–005 |
| 009 | Fila em lote com GPU sob demanda, teto de gasto, degraus 10/30/200 | 003, 008 |
| 010 | Coleta: perfis, métricas, vídeos fora da curva | 002 |
| 011 | Revisão em lote e publicação com rótulo de IA | 002, 009 |
| 012 | MCP: a fábrica como conector | 002 |
| 013 | Empacotar a instalação para clientes | 009 |
| depois | Multicâmera, VSL longo, podcast, animação | — |

## 7. Limites que eu assumo como dono do código

- **Direitos de uso são um campo, não uma nota de rodapé.** Toda fonte entra marcada como `proprio`, `licenciado`, `sintetico` ou `referencia`. Material de `referencia` (vídeo de terceiros) serve para estudo e para extrair formato/estrutura; a publicação de um derivado direto dele é bloqueada por padrão.
- **A fábrica não fabrica credenciais.** Personagem sintético não recebe CRM, título de "Dr." ou promessa terapêutica. É decisão de produto e de risco jurídico (CFM, CDC, CONAR).
- **Rótulo de IA sempre preenchido na publicação.** A Meta anunciou em 2026-12-02 que conteúdo realista de IA sem rótulo perde recomendação e gera restrição de conta 📊(fonte secundária). Esconder é o caminho mais curto para perder as contas.
- **Testes nunca publicam em conta real.**
