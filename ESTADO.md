# Estado do projeto

Ponto de retomada. Atualizado ao fim de cada bloco de trabalho. Última atualização: **2026-12-11 (sexta), 23h: seis frentes da máquina de vendas construídas e testadas (772 testes), provas de voz e de fala nova aprovadas; falta provar o modelar em placa de verdade e ligar voz e fala nova ao motor**.

## Retomada rápida (leia isto primeiro; o resto do arquivo é histórico)

**00. RESPOSTAS DO DONO ÀS 13 DECISÕES (11/12, sexta, noite). VALE POR CIMA DE TUDO ABAIXO, inclusive do item 0 e do plano onde houver conflito.**
- **Decisão 1 mudou: construir a todo vapor**, não "só o mínimo". Palavras dele: "o projeto é promissor; mesmo que demore pra vender, quero construir e aproveitar o plano Max para ir executando; e vamos melhorando os vídeos". **Não existe mais lista de congelados.** Postar começa junto, assim que houver vídeo bom. Etapa 0 "à mão" deixou de ser condição.
- **Prazo: domingo 13/12** ele tem reunião com a amiga que entende de TikTok Shop. Quer "o máximo pronto para fazer vídeos e usar o painel".
- **Painel:** "UX e UI das ferramentas famosas, layout top, principalmente dark mode".
- **Formatos prontos:** os da pasta que ele mandou (`VIDEOS EXEMPLOS/APRESENTANDO PRODUTOS VARIADOS/` e `ESTILO MANEQUIM/`): manequim, produto sendo usado (mãos, narração), achadinhos da Shopee com várias coisinhas, UGC, com copy melhor. Casa e cozinha primeiro, **mas nicho é escolha dele por projeto, a qualquer hora** (moda fitness, biquíni, plus size).
- **Especialista:** qualquer funil, qualquer nicho; modelar vídeo que existe **e** criar do zero com roteiro. Modelar vídeos de terceiros é o padrão, sem advogado (item abaixo). Ele quer "ter os próprios influencers" postando todo dia.
- **Qualidade:** no mínimo a do vídeo do Dr. Renan e da Lia; nível Higgsfield / Google Flow. **Três níveis de qualidade (Rascunho, Padrão, Máximo, o "triplo A" dele)** por projeto e por vídeo, com preço na tela antes de gerar. Máximo = imagem-base caprichada + melhor de 2 ou 3 tentativas pelos medidores + ampliação. Mais passos não melhora (medido). O que se paga uma vez (ficha, imagem-base) sai sempre no Máximo.
- **Sem burocracia:** sem acordo escrito com a amiga, sem advogado, sem contador (só os motivos, uma vez). **Sem documento para ele ler:** tudo escrito no chat; texto para copiar vai em bloco de código no chat.
- **Dinheiro:** provas P3 (voz) e P4 (fala nova) **liberadas e feitas** (US$ 0,68; saldo US$ 3,68). O depósito de US$ 10 no RunPod ainda não foi feito (ele avisou em 11/12 às 22h30); qualquer novo gasto no RunPod espera o "liberado" dele. Vast.ai: ainda não tem conta; fica para a semana seguinte. OpenAI: não precisa agora.
- **Sósia de famosa:** "vou pensar; não será agora". Posição do líder técnico dita uma vez: personagem original do mesmo tipo, sim; rosto feito para ser confundido com pessoa real, não.
- **Parceira:** o que pedir dela está no chat de 11/12 (mostrar o que vende, postar 1 vídeo nosso a cada 2 dias, passar os números, pedir amostras); ela ganha vídeos, a ferramenta e parte da comissão (sugestão meio a meio).
- **Pendências dele:** depósito; os vídeos de casa e cozinha e achadinhos que ele disse que ia anexar (não chegaram até 11/12 à noite); três produtos (link e fotos) para a demonstração de domingo.
- **Bronca do dono (11/12, mais tarde): "você está focado demais na minha amiga" e "muito engessado, só escutando".** Ele quer: (1) **inteligência de mercado de verdade**, do Brasil e do mundo, com varredura automática 1 ou 2 vezes por dia (o que vende, o que viraliza, anúncios escalados, o que buscam), nichos e vídeos para modelar **sugeridos pelo sistema com motivo**; a conta da amiga é só mais uma fonte, fraca; (2) **redes ligadas ao painel**: contas cadastradas no projeto, números de cada vídeo aparecendo sozinhos (visualizações, vendas), postagem pelo painel por porta segura; "o dashboard é uma máquina de administração de contas, postagens e criação de vídeos"; quem já tem conta só insere; (3) **o líder técnico propõe** (nichos, tendências, o que construir), pensando como negócio e usando quem ganha dinheiro como exemplo; (4) **cada formato carrega uma estratégia de venda** replicável (gancho, chamada, link, redes, o que define vencedor); (5) **fichas e imagens-base sempre no nível máximo**, com laço gerar → juiz → melhorar até passar numa régua exigente, com limite de tentativas e de gasto ("superprodução", sem jogar dinheiro fora); (6) variedade: dentro dos formatos, aceitar qualquer nicho e qualquer produto, nível Google Flow / Genjutsu; (7) ele **não vai criar contas agora**: construir tudo e deixar o cadastro pronto; em todas as plataformas (inclui Kwai e Facebook); (8) o depósito de US$ 10 fica para mais tarde. Frentes novas abertas por causa disso: `fabrica/inteligencia/` e `fabrica/integracoes/`.
- **O QUE CADA FRENTE ENTREGOU ATÉ 11/12, 23h (tudo com teste; bateria completa: 733 passaram + 39 da loja).** Rótulo honesto de cada uma:
  - **Estrutura da máquina** (`SPEC-020`; `fabrica/ofertas.py`, `contas.py`, `formatos.py`, `campanhas.py`, `api_maquina.py`): ofertas, contas, formatos com estratégia de venda, três níveis de qualidade, campanha (oferta × formato × contas), lote com teto obrigatório, pausa e retomada, variações (até 3 por vídeo-base), pasta pronta, tetos por lote e por dia em `gastos.py`. **Real** (não gasta). Falta: lote parado pelo teto do dia não volta sozinho à meia-noite.
  - **Formatos de loja** (`fabrica/receitas_loja.py`, `copy_loja.py`, `media/montagem_produto.py`, `media/estilos_loja.py`, `api_loja.py`): receitas `produto_narrado`, `achadinhos`, `copy_loja`; capacidade `text.copy` (campeão grátis `copy-modelo`; `openai-copy`; `claude-copy`); 6 estilos visuais; corte na batida. **Real, provado** com 6 vídeos de demonstração em `dados/insumos/demo_loja/` (montagem sobre filmagem de terceiros = "teste interno", não publicar). Gasto: US$ 0,118.
  - **Modelar no motor com placa alugada** (`fabrica/placa/`, `providers/runpod_placa.py`, `api_placa.py`, `media/espelho.py`, `boca.py`, `camadas.py`, `mencoes.py`): sessão inteira dentro da etapa `placa/animar`, campeão `runpod-placa-wan-animate2`, níveis rascunho/padrão/máximo, espelho, camadas, medidor de boca, voz do personagem, estimativa antes de gerar (≈ R$ 4,87/min no padrão, calculado). **Só testado com placa de mentira (`simulado-placa`). Nunca rodou em placa de verdade**: é a validação paga pendente (pedido de US$ 1,00 ao dono, em `TAREFAS-DO-AMANDUS.md`). Comando da validação: ver "Validação paga do modelar" abaixo.
  - **Imagem no nível máximo** (`fabrica/qualidade_imagem.py`, `providers/runpod_endpoint_imagem.py`): laço candidatas → medidas grátis → juiz com régua escrita → correção → para ao passar, ao fim das rodadas ou no teto. **Real, provado uma vez** (Lia, 4 candidatas, US$ 0,2855, juiz 8,3 < 8,5 = "não atingiu", relatório honesto). Linhas `maximo-*` ainda como `candidato` no catálogo; limiares sem calibrar.
  - **Redes** (`fabrica/integracoes/`, `api_integracoes.py`): porta única (situação, listar vídeos, ler números, publicar); leitura pública por yt-dlp (TikTok e YouTube funcionam; Instagram e Facebook pedem login; Kwai sem leitor), Upload-Post, API oficial do YouTube, manual; métricas (mediana, marcas de 24 h/72 h/7 d, "promissor" = 3× a mediana); importação de vendas por CSV; publicar exige aprovação registrada, recusa simulado, respeita limite diário, selo de IA ligado. **Leitura pública: real. Publicação e portas pagas: só com dublês** (não há conta cadastrada; teste nunca publica).
  - **Inteligência de mercado** (`fabrica/inteligencia/`, `api_inteligencia.py`): fontes grátis que funcionam (Mercado Livre Tendências, Google Trends, YouTube, perfis públicos do TikTok, páginas públicas da Cruvalytics com o top 10 do TikTok Shop BR/US/UK); bloqueadas com rótulo (TikTok Creative Center, Meta, Shopee); esperando chave: EchoTik, Shopee afiliado, API do Mercado Livre; 44 perfis-semente; sugestões com motivo. **Real** (primeira varredura feita; US$ 0,018). Agendador interno desligado por padrão (`FABRICA_INTELIGENCIA_HORARIOS=07:00,19:00`). Sem dados ainda de moda praia, pet e bebê.
  - **Painel** (`web/`, três rodadas; `fabrica/api_midia.py`): tema escuro, barra lateral, Início, Criar, Projetos, Biblioteca, Formatos (com estratégia e prévias), Produção, Mercado, Redes, Ofertas, Contas, Campanhas e Lotes, nível de qualidade com preço. Passeio clicado de 21 passos passou **com provedor simulado numa cópia dos dados**. Pedidos do painel ao motor ainda abertos: rota de escolher finalista, remover perfil seguido, estilos com cores e amostra, copy com `ofertas_ids`, copy editada chegando ao vídeo.
  - **Provas pagas P3 e P4 (passaram; US$ 0,68; saldo RunPod US$ 3,68; zero placas):** voz aberta sem rouquidão = **VoxCPM2** (Apache-2.0, ≈ R$ 0,04/min; desenhar a voz pela descrição, fixar a tomada de maior CPPS e clonar sempre dela); troca de voz = **Seed-VC no modelo de 44 kHz**, ajuste automático de tom, 50 passos, alvo limpo (gravação abafada de celular estraga); fala nova = **InfiniteTalk vídeo→vídeo** (boca 6,91; meta 5,98; ≈ R$ 1,7/min na A40; refaz também mãos e cabeça); apresentador do zero = InfiniteTalk imagem→vídeo (boca 8,56; ≈ R$ 3,3/min). Arquivos em `dados/insumos/prova22/` e `prova23/`; scripts em `bancada/` (`voz22_*`, `fala23_*`, `medir_voz.py`). **Nada disso está no motor ainda**: é a próxima rodada. O remendo de compatibilidade do ComfyUI-WanVideoWrapper (transformers 5) precisa entrar no preparo da placa. Lição: 4 sessões curtas de transcrição queimaram US$ 0,175 por erro de preparo; transcrever na mesma sessão da prova.
  - **Revisão de código independente** das três áreas (dinheiro e placa; redes e inteligência; estrutura, loja e rotas) pedida em 11/12 às 22h40; os achados entram na rodada seguinte.
- **Validação paga do modelar (NÃO rodar sem o "liberado" do dono):** trecho de 5 s de `VIDEOS EXEMPLOS/VIDEO TESTE/VIDEO GRAVADO.mp4` → `fabrica projeto "Validacao placa"` → `fabrica importar … -p <slug> --direitos proprio` → `fabrica modelar <src> --qualidade padrao --referencia dados/insumos/personagem/pablo_base_0.png --teto-placa 1.00 --so-estimar` → o mesmo com `--provedor-quadro maximo-quadro --voz-alvo dados/insumos/prova19/voz/voz_ia_george_referencia.mp3 --teto-placa 1.00 --descricao-personagem "a man with short dark hair, clean-shaven" --sem-padroes` → conferir `dados/saidas/<job>/quadros/` → `fabrica aprovar <job>` → `fabrica placa estado` (tem de mostrar zero máquinas). Previsão US$ 0,12 a 0,18 de placa + imagem-base; teto US$ 1,00.
- **Como estou trabalhando:** neste bloco o protocolo de SPEC + juiz antes de construir ficou reduzido por causa do prazo: cada frente tem um agente construtor com escopo de arquivos separado e uma revisão de código depois. Registrar aqui o que cada frente entregou.

**0. A virada de 11/12 (vale por cima dos itens abaixo).** O dono viu o vídeo integrado v2 ("ficou bom, estamos num nível muito melhor") e a voz de IA ("parece gente", um pouco rouca) e ampliou o produto: **máquina completa de vendas** (descobrir produto e vídeo vencedor → criar vídeos em massa em vários formatos e idiomas → postar em várias redes com conta por projeto → medir → fazer mais do que vende). Está tudo na **seção 0 de `docs/VISAO-DO-DONO.md`**. Ele pediu um plano profundo, com pesquisadores, juiz e time vermelho, **antes** de novos depósitos, e mandou **pausar a rodada 6**. O que está em andamento:
- Pesquisas prontas em `docs/pesquisa/`: **R19** monetização e nichos, **R20** mineração de produtos e vídeos, **R21** contas, postagem e regras das plataformas, **R22** formatos de vídeo e produção barata, **R23** viralização, variações, vozes e idiomas, **R24** quem já faz e o que copiar. A cota de buscas na web acabou no meio de todas: as pendências estão na seção 14 do plano.
- **Plano entregue:** `docs/PLANO-MAQUINA-DE-VENDAS.md` (versão 2). Histórico do julgamento: versão 1 reprovada pelo juiz (71) e pelo time vermelho (48); versão 2 conferida por juiz novo (**84**, reprovada por 4 bloqueadores de texto). **Segunda reprovação = regra do laço do PROTOCOLO:** parei o laço, apliquei os 4 textos ao pé da letra, um conferente novo verificou só esses pontos, e o plano foi ao dono com a nota 84 à vista. Pareceres em `docs/specs/pareceres/2026-12-11-plano-maquina-de-vendas-*.md`.
- **O que o plano decide:** rodar agora com os formatos baratos (filmagem própria do produto + texto + música ou narração; achadinhos; roupa dobrada), duas semanas à mão (etapa 0) + pacotes de vídeos a lojistas; construir só o mínimo em paralelo (oferta, pasta pronta, planilha); resto da fatia 1 depois do dia 15; fatias 3 a 6, idiomas, vozes em escala, agente e link rastreado congelados até o primeiro dinheiro. Estrutura: Projeto → Contas, Ofertas, Personagens (Biblioteca) → Campanha (oferta × formato × contas) → Lote → Vídeo-base → Variações → Publicações → Métricas; o "aplicativo" do dono vira Formato.
- **Decisão do dono em 11/12 à noite (respostas às decisões 7 e 11 do plano): modelar vídeos de terceiros continua sendo o padrão, sem consulta a advogado.** "Não quero burocracia. Quero criar as coisas e pronto. Depois vejo com calma. Se não puder, eu paro de usar." O risco de direitos (R20 seção 6.2; plano 5.6) foi dito uma vez e é dele: **não repetir o aviso, não condicionar trabalho a advogado, contador ou contrato.** Regras que seguem: nenhuma imagem nem som gravado do original no vídeo final; menções trocadas pelas do projeto; roteiro adaptado vira padrão quando a prova P4 passar; espelhar o vídeo é opção grátis do fim da fila. **A receita de modelar subiu para a fatia 2** (junto com a placa no motor) e a P4 sobe para logo depois da P3.
- **Provas pagas que substituem a rodada 6** (plano, seção 12.3; teto US$ 8; uma pergunta por sessão): P1 produto colado de volta, P2 manequim e carrossel, P3 vozes em português, P4 fala nova com a boca certa. Só rodam depois da decisão 6 do dono.
- **Esperando o dono:** as 13 decisões da seção 13 (resumo no topo de `TAREFAS-DO-AMANDUS.md`). **Sem a resposta, o que eu adianto sem gastar:** kit de conta, lista de 10 produtos de casa e cozinha com a loja de cada um, modelo de mensagem a lojistas, modelo de acordo com a parceira, modelo de contrato do pacote, critérios escritos das provas P1 a P4, e a parte mínima da fatia 1 (oferta, pasta pronta, planilha). Se ele aprovar a decisão 1: ajustar `CLAUDE.md` e a seção 7 do `VISAO-DO-DONO.md` (a ordem de prioridade muda).
- Material novo do dono (terceiros, fora do git): `VIDEOS EXEMPLOS/APRESENTANDO PRODUTOS VARIADOS/` e `VIDEOS EXEMPLOS/ESTILO MANEQUIM/` (prints de uma afiliada do TikTok Shop: R$ 74,5 mil vendidos por vídeos em nov/2026, um vídeo de 9 s com selo de IA fez R$ 51,8 mil).
- Limites que o líder técnico mantém e explica no plano: não automatizar criação de contas nem burlar detecção das redes; personagens originais (não sósias de famosos); personagem de IA não se apresenta como médico; vídeo de terceiros nunca republicado.
- Gasto deste bloco: US$ 0. Depois do plano aprovado pelo dono, a fila técnica abaixo (item 7) é reordenada pelo plano.

**1. Leia `docs/VISAO-DO-DONO.md` antes de tudo.** O produto é **modelar em massa vídeos virais de especialistas** (Dr. Renan, Thiago Nigro, Maiara): trocar personagem, roupa, voz, cenário, objeto e chamada final, nível Higgsfield Genjutsu / Google Flow, "sem dar para dizer que é IA", **a preço de custo**. "Transformar o próprio vídeo" e "criar do zero" são funções secundárias. Em 10/12 o dono ficou indignado porque a passagem de chat não trouxe essa visão: não repetir.

**2. Régua de custo (palavras do dono):** produção = **modelo de pesos abertos em placa alugada por tempo**. Kling, Seedance e Higgsfield são só régua de comparação (Kling deu R$ 24/min: reprovado por preço). Sem teto fixo: referência R$ 2/min; R$ 3 a 4 se ficar maravilhoso; vídeo ruim não vale R$ 1. Centavos pagos valem quando são uma vez por projeto ou personagem (imagem-base, ficha).

**3. A receita que funciona (📊 R15, `docs/pesquisa/R15-modelo-aberto-na-placa-alugada.md`):**
1. **Imagem-base**: primeiro quadro da tomada refeito por editor de imagem (Nano Banana Pro Edit, US$ 0,14, uma vez por tomada) com personagem, roupa e cenário novos, mesma pose, sem legenda.
2. **Wan-Animate-2 destilado** (Alibaba, Apache 2.0, ComfyUI nativo) na placa alugada anima a imagem-base com a atuação do vídeo original. 480×832, 4 passos: 199 a 236 s por 5 s na RTX A6000 de US$ 0,69/h = **R$ 2,6 a 3,1 por minuto**. 6 e 10 passos e cache na placa não melhoram.
3. Voz original recolocada (troca pela voz do personagem: ainda não feita).

**4. Onde paramos (2026-12-10, noite, depois da rodada 3):** o dono deu **nota 6 de 10** ao médico no escritório (rodada 1) e pediu boca o mais fiel possível, cenário com vida, outros personagens e custo menor. Ele ainda **não deu nota** às rodadas 2 e 3 (tarefas no topo de `TAREFAS-DO-AMANDUS.md`); colou duas análises do ChatGPT como inspiração ("você decide"). Tudo medido está no R15 (seções 6 a 8).

**5. O que está provado (📊):**
- **Boca fiel = gerar a 24 quadros por segundo.** No medidor padrão (SyncNet, `bancada/medir_sincronia.py`, grátis na máquina local) o original dá 6,43; 16 qps dá 4,14; **24 qps dá 6,36**. Custa 1,9 vez os 16 qps: R$ 5,05/min na A6000 segura. Botão de força do guia e resolução maior não ajudam.
- **Corretores de boca (TBDub, TaoMate, LatentSync) acertam o som mas deixam marca no rosto.** Não são o caminho principal. Reserva barata: TBDub em 480p antes da ampliação.
- **Voz do personagem: Seed-VC v1** (voz→voz, duração idêntica, semelhança 0,81 a 0,85 com a voz-alvo, custo quase zero). Falta o ouvido do dono. A troca de voz baixa a nota do SyncNet por si só: comparar contra o controle "vídeo original + voz trocada".
- **Nenhum modelo sozinho dá fundo com vida** (Wan-Animate-2, SCAIL-2, modelo base). Caminho: **camadas** (R17): fundo com movimento gerado uma vez por cenário + personagem recortado + composição com o balanço da câmera.
- **SCAIL-2 não substitui o Wan-Animate-2** (rosto igual, 40% mais caro; boca melhor a 16 qps no escritório, pior no bar).
- **Ampliação:** SeedVR2 3B funciona mas custa R$ 3,7/min; trocar por ampliador rápido e ampliar só o personagem.
- **Custo:** a nuvem comunitária do RunPod não teve placa em 3 tentativas. O R18 aponta Vast.ai (5090 a ~US$ 0,71/h) e acelerações (SageAttention). Decisão do dono pendente: abrir conta no Vast.ai.
- **Os dois medidores de boca andam juntos** (caseiro = ritmo do queixo contra o original; SyncNet = som contra boca) e nenhum aprova sozinho: a Lia passa no caseiro e reprova no SyncNet; os corretores passam no SyncNet e reprovam no olho.

**6. Rodada 4 fechada (📊 `dados/insumos/prova19/`, US$ 1,01; R15 seção 9):**
- **Velocidade:** RTX 5090 + SageAttention 2.2 faz 5 s de vídeo a 24 qps em **138 s** (A6000: 386 s), sem perder boca (LSE-C 6,18 a 6,44; original 6,43). No RunPod SECURE (US$ 1,39/h) dá R$ 3,63/min; a US$ 0,71/h (Vast.ai, 🧮) dá **R$ 1,86/min**. O preço da hora da placa é o que falta resolver.
- **Cenário vivo em camadas funciona a olho** (barman, pessoas, ondas e palmeiras se mexem; borda invisível), mas a medida de movimento ficou em 2,80 (meta 4). Defeitos: fundo aos trancos (16 qps repetidos), cena de só 5 s, personagem mais macio que o fundo. Vídeo: `dados/insumos/prova19/medico_bar_camadas.mp4`.
- **Custos das camadas (🧮):** placa de fundo R$ 0,35 uma vez por cenário; recorte SAM + BiRefNet 2048 R$ 1,85/min (caro: reduzir); **FlashVSR não é barato** (R$ 4,36/min): ampliação segue em aberto.
- **Voz de IA do personagem:** amostra de texto para fala do ElevenLabs (voz "George") como alvo do Seed-VC: semelhança 0,95, duração idêntica; vídeo a 24 qps com a voz de IA dá LSE-C 6,35 contra 6,98 do controle. Vídeo: `dados/insumos/prova19/voz/medico_24qps_voz_ia.mp4`. Falta o ouvido do dono.
- **Rodadas 5A e 5B (📊 US$ 0,115 + 0,28 de imagens + 0,19; R15 seções 10 e 11):** o **vídeo integrado existe** (24 qps + fundo vivo + voz de IA, 1080×1920, sem borda): `dados/insumos/prova20/medico_bar_integrado.mp4` (v1) e `dados/insumos/prova21/medico_bar_integrado_v2.mp4` (v2, imagem-base com a boca corrigida). **Não passou no critério de boca** (5,46 ± 0,05; meta 5,98). Enviados ao dono; falta a nota dele.
- **O SyncNet oscila em trechos de 5 s (desvio 0,05 a 0,18).** Regra: toda nota é **média de cinco cópias** (`bancada/medir_sincronia_repetida.py`); diferença menor que 0,35 é ruído. Com isso: composição e voz de IA **não** derrubam a boca; corrigir só a boca da imagem-base **não** muda o SyncNet (muda o medidor caseiro); a **cena B** (`prova21/base_medico_bar_boca.png`, rosto com luz uniforme) dá 6,21, nível do escritório (6,38). Hipótese aberta: luz do rosto na imagem-base.
- **Recorte padrão:** SAM 3.1 (homem + mesa) + BiRefNet 1024 = R$ 1,39/min (🧮 a US$ 0,59/h). Fundo interpolado de 16 para 24 qps de graça na CPU (ffmpeg `minterpolate`).
- **RunPod comunitária:** quando há placa, pode ficar presa em "starting" (7 min perdidos na 5A). A trava de prazo apaga a máquina exatamente no prazo: baixar cada saída assim que fica pronta.

**7. Próximos passos, em ordem (fila de antes da virada; o plano da máquina de vendas reordena):**
1. ~~Esperar a nota do dono~~ **Respondido em 11/12:** vídeos bons, voz humana mas um pouco rouca. Rodada 6 pausada até o plano fechar.
2. Próximas perguntas pagas, uma por sessão, critério em média de cinco cópias: (a) integrado sobre a cena B (precisa de placa de fundo nova, ≈ US$ 0,30 no total); (b) luz do rosto na imagem-base, mudando só a luz; (c) geração no Vast.ai com SageAttention pré-compilado, quando o dono abrir a conta (11/12); (d) trecho longo de 15 a 30 s com várias tomadas (também dá medida de sincronia mais estável); (e) ampliação barata.
3. Levar a receita para o motor: sessão de placa da SPEC-003 (passos 3 a 5) + receita `modelar` no modo "animar a imagem-base"; medidores como alerta automático; Kling fica no catálogo só como régua.
4. Reescrever a SPEC-019 (reprovada: juiz 79, time vermelho 72; 11 bloqueadores em `docs/specs/pareceres/`) com o passo de vídeo pela sessão de placa; julgar de novo com juiz e time vermelho NOVOS.
5. Fila antiga: construir a SPEC-017; produto de demonstração; SPEC-006.

**Contas e saldos (📊 2026-12-10, noite):** RunPod **US$ 4,36 depois da rodada 5B** (zero máquinas e volumes, conferido pela API às 22:35); WaveSpeed US$ 0,04; OpenAI ≈ US$ 5,77 (🧮). O dono avisou que deposita US$ 10 no RunPod e abre a conta do Vast.ai em 11/12 (tarefas em `TAREFAS-DO-AMANDUS.md`). Os gastos de bancada ficam fora do teto do motor e estão nos `sessao.json` de cada pasta de prova.

**Ferramentas de bancada:** placa `bancada/placa/runpod_sessao.py` (liga com hora de desligar, apaga, confere zero); provas `bancada/placa/wananimate17_prova.py` e `bancada/placa/latentsync_prova.py`; imagem-base `bancada/endpoint_runpod.py`; medidores `bancada/medir_boca.py` (precisa de `--with mediapipe`) e `bancada/medir_identidade.py`.

**Histórico de 10/12 (resumo):** de manhã o dono deu nota 4 ao teste da praia; a rodada de réguas pagas (R13, `dados/insumos/prova14/`) deu salto com Kling v2.6 Motion Control, depois reprovado por preço. Identidade vem de fotos nítidas, nunca do vídeo. Os endpoints públicos do RunPod (R12) cobram por chamada do mesmo saldo. SPECs aprovadas: 004, 005, 007, 008, 009, 011, 014, 015, 016, 017 (não construídas: 009, 011, 017).

**Decisões do dono (não reabrir):** as de 2026-12-10 (13 recomendações; vídeo de terceiros pode ir a placa alugada e a serviços quando melhora a qualidade, nunca no git; sem recarga automática; imagem-base paga uma vez = sim; gerar menor e ampliar = decisão do Claude). Perguntas e tarefas dele vão ESCRITAS NO CHAT, além de `TAREFAS-DO-AMANDUS.md`. Nunca parar o projeto.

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
| SPEC-003 bancada de modelos | 1º parecer 64 → reescrita → 77 → 81 → 84 → **89/100 sem bloqueador** (4º parecer); as quatro melhorias de uma linha que o juiz listou foram aplicadas e não rejulgadas. Liberada para construir. Passos 1 e 2 da ordem de construção prontos (trava de direitos; provedores WaveSpeed e Viggle) |
| SPEC-004 ficha de personagem | 1º parecer 56 → reescrita → 76 → 77 → **90/100, aprovada sem bloqueador** (3º parecer). Passos 1–5 em construção |
| Modelos por chamada | fal.ai, WaveSpeed e Viggle escritos e testados sem rede; **desligados** até existir a chave de cada um e teto em `FABRICA_SPEND_CAP_USD` |
| Chaves de IA (autorizadas em 2026-12-09, madrugada) | `OPENAI_API_KEY`, `ANTHROPIC_API_KEY`, `GEMINI_API_KEY`, `ELEVENLABS_API_KEY` no `.env` (vieram do documento de credenciais do AutoBrokers; só estas quatro). As quatro respondem. `FABRICA_SPEND_CAP_USD=5` (teto escolhido pelo Claude). Nenhuma conta tem modelo de VÍDEO (sem Veo, sem Sora). Fatos e preços: `docs/pesquisa/R6-apis-das-chaves-disponiveis.md` |
| Referência de produto | Higgsfield Genjutsu (https://higgsfield.ai/genjutsu): vídeo de 4–30 s + até 30 referências + frase "o que muda"; modos "manter só o movimento" e "trocar um elemento"; várias versões; comparação antes/depois |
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

## Fila de construção (o que NÃO depende do fundador), em ordem

Como trabalhar (atualizado em 2026-12-10, a pedido dele: "pode usar vários subagentes ao mesmo tempo"): o Fable coordena e confere; os pedaços vão para agentes Opus (`model: opus`) com instrução completa, **até 3 ou 4 ao mesmo tempo desde que em arquivos separados** (a máquina é fraca; cada um roda só os próprios testes). Ao voltar cada um: conferir, rodar a suíte inteira uma vez, corrigir, commit, atualizar este arquivo e o `ROTEIRO.md`. Julgamentos de SPEC também em Opus. Gasto pago: sempre pelo motor (trava de gasto), com teto por prova, e relatado ao fundador.

**Onda 1 — pronta e em commit (`537bc8e`, 2026-12-10; 239 testes passando, 1 pulado):** ficha de personagem (SPEC-004 passos 1–5), imagem por referência (OpenAI e Gemini) + biblioteca de referências, voz/música/efeitos por IA + receita `narrar`, tradução/roteiro/juiz (OpenAI e Claude) + receita `traduzir`, custo medido pelo serviço no motor.

**O que as chaves fazem de verdade (provado em 2026-12-10; gasto real total US$ 0,11):**

| Chave | Situação | Provado |
|---|---|---|
| OpenAI | funciona, com saldo | `openai-quadro` (quadro-chave, ≈ US$ 0,045 por imagem; `job_32bd8c67b268`, `job_44e282444bb7`; ver `dados/insumos/prova2/comparar_quadros_openai.jpg`) e `openai-traducao` (≈ US$ 0,002; `job_e3f08f2859b9`). `openai-roteiro`, `openai-juiz`, `openai-imagem`, `openai-edicao` só testados sem rede |
| ElevenLabs | funciona só para voz (chave restrita a `text_to_speech`) | `elevenlabs-voz` (≈ US$ 0,01 por 134 letras; `job_54370517386a`). Efeitos (`sound_generation`) sem permissão |
| Gemini | SEM crédito pré-pago (erro 402, sem cobrança) | nada. `gemini-quadro/imagem/edicao/voz/musica` só testados sem rede |
| Anthropic | SEM saldo (erro 400, sem cobrança) | nada. `claude-traducao/roteiro/juiz` só testados sem rede |

Defeito conhecido do quadro pela OpenAI: copiava a expressão da foto de referência em vez da boca do vídeo original; a instrução foi corrigida depois da prova e ainda não foi refeita com chamada real.

**Onda 2 — pronta e em commit (`4b12655` + `bd543ee`, 2026-12-10; 285 testes passando, 1 pulado):** SPEC-015 criar por referência (tela "Novo trabalho" nova, `modelar` com `referencias`/`instrucao`/`modo`/`versoes`, `/api/trabalhos/estimar`, barra antes/depois, passeio pelo navegador atualizado), SPEC-005 `dublar`, SPEC-007 `criar`.

Provas reais da onda 2 (gasto medido): `criar` `job_07d2a0bfdac3` US$ 0,14 (`dados/insumos/prova4/cenas.jpg`); `dublar` inglês `job_c5db9181f418` (vídeo em `v1`) e espanhol `job_b7e2a49038da`, US$ 0,03; troca de roupa por referência `job_cefc4a72b120` e `job_e3d36aa5c594`, US$ 0,10 (`dados/insumos/prova3/comparar_roupa.jpg`). **Gasto real acumulado do projeto: US$ 0,38** (teto `FABRICA_SPEND_CAP_USD=5`).

Ajustes feitos depois das provas e ainda NÃO conferidos com chamada real: instrução do quadro-chave para não aproximar a câmera; composição das cenas da `criar` deixando espaço para título e legenda.

**Onda 3 — correções da revisão independente (2026-12-10, manhã; 344 testes passando, 1 pulado; passeio pelo navegador com 17 passos passando):**

- **Time vermelho: 10 achados, todos corrigidos com teste** (`tests/test_revisao_nucleo.py`). Os principais: procedência de cada arquivo (`fabrica/procedencia.py`: projeto de origem, "descende de vídeo de terceiros", rótulo de evidência; o motor recusa mandar para serviço de fora arquivo de terceiros, de outro projeto ou de origem desconhecida, seja quem for o chamador); a API recusa `ficha`, `referencia_artifact` e `referencias_por_papel` vindos do cliente; falha depois de cobrança grava o custo já gasto (`ProviderError.custo_parcial_usd`); estimativa pelo pior caso; SDK da Anthropic sem repetição automática; "custo medido" só com uso completo, rótulo único "calculado pelo uso informado × tabela (conferir no extrato)" e piso; "aprovar todas" não aprova roteiro nem conferência reprovada; na `criar` a voz só é paga depois de aprovar as imagens; estimativa mostra voz sem texto como "não estimado" com faixa aproximada e diz "até" ou "a partir de"; mestre simulado contamina o resultado como simulado (`resumo.insumos` lista os insumos); coleta recusa endereços da rede interna; `max_tentativas` de 1 a 5; `idioma_voz`, `estilo_voz`, `estilo_legenda`.
- **Juiz das SPECs: 005 (79), 006 (82), 007 (81), 010 (83), 014 (82), 015 (72) reprovadas → corrigidas**, cada uma com a seção "Parecer do juiz independente (2026-12-10)". Agora separam 📊 medido, 🧮 calculado (uso × tabela) e 💭 estimado. **Aguardam rejulgamento.**
- **Painel:** aviso fixo de selo de IA e de autorização; "hoje sai só o quadro-chave" na `modelar` sem modelo de vídeo; vídeo da `criar` aparece; roteiro legível com botões próprios; "Aprovar todas as imagens"; origem do custo em cada tentativa; tela de personagem completa (`web/src/telas/Personagem.tsx`: bíblia → rostos → rosto-mestre → ficha com nota e barra do limiar → aprovação com as duas declarações).
- **Primeira ficha de verdade (SPEC-004 passos 6–7):** personagem sintética "Lia" (`chr_05007785aa28`), 4 rostos (`job_eb619e2ec7d2`), ficha mínima de 5 poses (`job_f9fd5e3337e7`) com o provedor novo `openai-identidade`; as 5 passaram na 1ª tentativa na conferência local (YuNet + SFace, notas 0,58 a 0,89, limiar 0,363). Quadro-chave com a Lia: `job_a76f21330b39` (parado no portão). Imagens em `dados/insumos/prova5/`. Custo calculado US$ 0,35. **Não aprovada:** falta a busca reversa do rosto, que é do fundador. O laço de refação ainda não foi exercitado com gerador pago (nada reprovou).
- **Primeira prova com fala humana (grátis, local):** `job_1c49945e27c3`, vídeo CC-BY de 77 s baixado como `referencia`. Transcrição: 44 s por minuto de vídeo; no máximo ~2,6 divergências a cada 100 palavras contra a legenda do autor (teto, não taxa exata). Achou dois defeitos: **cortes de câmera no meio da frase (9 de 28) — corrigido** (o corte agora prefere fim de frase, depois vírgula, depois pausa; replanejando a mesma transcrição: 3 de 23 no meio da frase, só onde a frase passa de 5 s sem vírgula); **legenda dupla quando o original já tem legenda queimada — aberto**.

**Gasto acumulado do projeto: US$ 0,74 calculado (uso informado × tabela; não conferido no extrato)**; no banco estão US$ 1,07 porque as primeiras tentativas guardaram a reserva. Teto `FABRICA_SPEND_CAP_USD=5`.

**Achados no caminho e ainda abertos:**
- legenda dupla (acima): falta detectar legenda queimada ou deixar escolher a posição;
- abaixamento da trilha fraco com voz baixa (`som.py`, limiar do `sidechaincompress` a calibrar);
- a procedência de artefato antigo é deduzida com busca nas tentativas a cada listagem: pode ficar lento com banco grande (não medido);
- yt-dlp pode seguir redirecionamento para a rede interna depois da conferência do endereço;
- `gemini-voz` não marca custo calculado (fica a reserva: conservador);
- não existe comando para apagar um vídeo baixado pela coleta;
- as versões da `modelar` saem quase idênticas (o modelo da OpenAI não aceita semente);
- o passeio pelo navegador precisa rodar SEM as chaves (`OPENAI_API_KEY= ANTHROPIC_API_KEY= GEMINI_API_KEY= ELEVENLABS_API_KEY= HF_TOKEN=` na frente do `fabrica servir`), porque confere que modelo pago sem chave aparece desligado.

**Onda 4 — pronta (2026-12-10, manhã; suíte inteira verde depois da correção da expressão: 420 passaram, 1 pulado; passeio pelo navegador com 19 passos passando, sem chaves, feito antes da etapa de recorte de rosto):**

- **Juiz automático (SPEC-008, ainda não julgada):** na `modelar`, campo `juiz` = `nenhum` | `rosto` (grátis, local: compara com o rosto-mestre) | `ia` (pago, `judge.vision`: nota 0–10 com motivo e defeitos) | `rosto+ia`. Quadro reprovado é refeito sozinho com o motivo da reprovação no pedido seguinte, até `max_tentativas`; esgotou, para em você. `aprovar_sozinho` (desligado por padrão) deixa seguir sem portão quando o juiz aprova. Linha nova no catálogo `openai-juiz-quadro` (esforço baixo, reserva ~US$ 0,39 por olhada; custo calculado ~US$ 0,03). Painel: seção "Juiz automático" no formulário e nota/motivo no cartão do quadro. **Prova paga (US$ 0,20 calculado):** `job_efd68cf200a9` (juiz rosto: 0,883, aprovado na 1ª) e `job_8bad3cf31bd4` (juiz IA: 6,8 e 6,6 contra mínimo 7, reprovou as duas por expressão/boca diferentes do original; o laço funcionou, o gerador não corrigiu). Ver `dados/insumos/prova6/juiz.jpg`. Mínimos 7 e 0,363 ainda 💭 (sem calibrar com o olho do fundador). `rosto+ia` só testado sem rede.
- **Defeitos fechados:** legenda dupla (detector local de texto queimado PP-OCRv3 do opencv_zoo, capacidade `video.burned_text`; `legenda_posicao` auto/baixo/meio/topo desvia da legenda antiga e do rosto; `legenda_existente=cobrir` põe tarja; 19 de 19 vídeos locais certos — amostra otimista); abaixamento da trilha independente do volume da voz (cai 18 dB com voz a −30 ou −16 LUFS; antes 0,1 e 9,7 dB); `fabrica coletar apagar` e `POST /api/coleta/apagar`; coleta recusa nome com qualquer IP interno e nome que não resolve, yt-dlp só com extratores de YouTube/TikTok/Instagram e reconferindo o endereço final; listagem de trabalhos de 3.351 para 139 consultas num banco 10× maior (1.466 → 158 ms).
- **Segunda revisão do núcleo, achados corrigidos com teste (`tests/test_revisao_nucleo2.py`):** nota de conferente simulado nunca vira imagem "aprovada/generativo" (e conferente simulado é recusado com rosto-mestre de verdade); estimativa genérica da ficha conta as refações; refazer uma imagem da `criar` não paga a voz de novo (`engine._uses_result_of`: só invalida quem USA o resultado); "aprovar todos" não aprova roteiro de trabalho antigo; falha ao guardar o resultado registra o custo informado; medidor de enquadramento "de fora" não recebe vídeo de terceiros.
- **SPECs:** 010 aprovada (90). 005 (88), 006 (84), 007 (83), 014 (76), 015 (82) respondidas ponto a ponto e atualizadas com as correções desta onda; **aguardam o terceiro julgamento**. 008 escrita, aguarda o primeiro.

**Gasto acumulado do projeto: US$ 1,03 calculado (uso informado × tabela; não conferido no extrato)**; no banco estão cerca de US$ 1,36 por causa das reservas das primeiras tentativas. Teto `FABRICA_SPEND_CAP_USD=5`.

**Aberto (em ordem de importância):**
- expressão no quadro-chave: **melhorada** (etapa local `tNNN/rosto-original` recorta o rosto do quadro original e o gerador o recebe como referência de expressão; prova `job_2ac0aa419cab`: juiz 7,6 na 1ª tentativa, antes 6,8 e 6,6; US$ 0,09 calculado; `dados/insumos/prova7/expressao.jpg`). É uma amostra só; o critério boca (6,2) segue o mais fraco; os dentes repetem o espaço entre os dentes da atriz original (identidade vazando); margens do recorte sem calibrar. Próximo teste, se precisar: qualidade `high` só no quadro-chave ou recorte mais justo (boca e olhos);
- versões da `modelar`: as versões 2 a 4 agora recebem uma variação fixa (roupa/cabelo, luz mais quente, luz mais fria), mas **ninguém mediu se a diferença aparece** (H10 da SPEC-015);
- licença do Mixkit para troca de rosto não conferida (SPEC-015);
- `cobrir` legenda depois do jogo de câmeras deixa duas tarjas (o certo é cobrir antes das câmeras); legenda antiga alinhada à esquerda pode escapar do detector;
- redirecionamento e troca de DNS dentro das próprias plataformas na coleta;
- `engine._prepare` confere a procedência com a trava de gasto na mão (lento com banco grande);
- botão de apagar vídeo baixado ainda não existe no painel;
- com `rosto+ia`, "aprovar a melhor" compara notas de escalas diferentes; a refação automática aparece no painel como "1 correção";
- teto por vídeo na `criar` (Z9); prova com fala humana em português (E11).

**Onda 5 — em andamento (2026-12-10, manhã, depois da mensagem do fundador com o `HF_TOKEN`):**

- **Pedido dele (vale daqui em diante):** não pausar por causa da janela de 5 h ("se acabar, paciência"); acelerar; ficha completa com vários ângulos e corpo inteiro; dentes bonitos e naturais por padrão; cenário padrão do projeto trocável por vídeo; postagem de tempos em tempos; modelar qualquer vídeo com qualidade Genjutsu. Ele viu `prova5`, `prova6` e `prova7` e disse "estão boas, no caminho".
- **Primeiro vídeo transformado de ponta a ponta (grátis):** `job_0ed37645a3d7`, `hf-wan22-animate`, 102 s de placa. Movimento e boca bons, MAS este Space só troca o ROSTO (máscara retangular): roupa e cenário do quadro-chave não passam. Ver `dados/insumos/prova8/primeiro_video.jpg` e `mascara_fundo_resultado.jpg`.
- **JoyAI (grátis, Space `Spider-8251/jdopensource-joyai-video-edit`, variável `FABRICA_HF_JOYAI_SPACE` no `.env`):** provedor `hf-joyai-video-edit` construído (18 testes). Prova `job_56f6e9adf6f8`: trocou roupa e cenário, manteve movimento; NÃO trocou a pessoa (pesos 0804, não os 1.1); só 4 s por chamada. Ver `dados/insumos/prova9/joyai_folha.jpg`. Não há Space grátis de Wan corpo inteiro nem de SCAIL-2.
- **Cascata JoyAI → Wan-rosto (ideia do coordenador):** fonte `src_d98c71a9aaf9` (saída do JoyAI) e trabalho `job_4fb65af93ae5` criados; parou porque a **cota gratuita do Hugging Face do dia acabou** (volta por volta das 09:30 de 2026-12-11). Retomar com `fabrica continuar job_4fb65af93ae5`, olhar o quadro, `fabrica aprovar job_4fb65af93ae5`.
- **Dentes:** regra no pedido do quadro (`DENTES_PROMPT`, parâmetro `dentes`) e critério próprio no juiz (commit `6c0d5dd`). Prova paga `job_ced28a89fc61` (US$ 0,18 🧮): 1ª tentativa sem espaço nos dentes mas reprovada por expressão (6,6); refeita sozinha, aprovada (7,4) com a linha entre os incisivos de volta → corrigida a frase de correção (não copia mais dentes do original) e o juiz deixou de cobrar o cabelo do original; correção ainda NÃO provada com chamada paga. `dados/insumos/prova8/dentes_lia.jpg`.
- **Pesquisas novas:** `docs/pesquisa/R7-modelos-de-video-dez-2026.md` (JoyAI-Video-Edit 1.1 é o candidato aberto para personagem+roupa+objeto+cenário+vídeo longo, só em placa alugada; Wan 2.2 Animate segue campeão por chamada no WaveSpeed; fal tira o Wan em 2027-01-04) e `R8-ficha-consistencia-e-agendamento.md` (ficha completa de 32 imagens; agendadores).
- **Pareceres:** `docs/specs/pareceres/2026-12-10-terceiro-julgamento.md` (005: 87, 006: 85, 007: 84, 008: 78 com bloqueador "falta time vermelho", 014: 80, 015: 84) e `2026-12-10-specs-009-011-016.md` (016: 76, 009: 74, 011: 79). Custo refeito pelo juiz: vídeo de 2 min por API US$ 5,76–11,52; 200/dia por placa alugada ≈ US$ 460–650/dia (💭).
- **Agentes lançados nesta onda:** ficha completa v2 (32 imagens, grupos, versão, bíblia com dentes/roupa/cenário/voz), consertos do terceiro parecer (`tests/test_parecer3.py`), reescrita das SPECs 009/011/016. Ao voltarem: suíte inteira, passeio pelo navegador sem chaves, commit, time vermelho do juiz + ficha, rejulgamento.
- **Gasto acumulado: ≈ US$ 1,21 calculado** (teto 5).

**Lição de uso (2026-12-10):** a janela de 5 h do Claude estourou por volta das 02:00 depois de 3 agentes Opus grandes seguidos de mais 4. Regra: 2 ou 3 agentes por vez, em escada; agente que parou por limite se retoma com SendMessage. Nesta janela (aberta às 02:50) já rodaram 4 agentes (~1,05 milhão de tokens): **não lançar agente grande antes das 07:50**.

**Próximos, em ordem:**
1. Terceiro julgamento das SPECs 005, 006, 007, 014, 015 e primeiro da 008 (juiz Opus, ~150–200 mil tokens) — **depois das 07:50**.
2. Expressão do rosto no quadro-chave (acima) com uma prova paga pequena conferida pelo juiz IA; variação de verdade entre versões.
3. SPEC-003 passos 3–5; fila em lote com teto diário (SPEC-009), que agora pode usar o juiz automático; revisão e publicação com selo de IA (SPEC-011).
4. Assim que houver modelo de vídeo (`HF_TOKEN` ou WaveSpeed): o primeiro vídeo transformado de ponta a ponta com quadro da OpenAI, a ficha da Lia e o juiz.

| # | Pedaço | Situação |
|---|---|---|
| 1 | SPEC-006 transcrição local (Whisper em CPU) + legendas queimadas; receita `legendar`; opção `legendas` na `modelar` | **pronto** (2026-12-09): prova real com voz do Windows, 12,7 s para transcrever 19,7 s, sem erro de palavra. Falta testar com fala de gente de verdade |
| 2 | Jogo de câmeras digital (cortes com aproximação nos fins de frase, seguindo o rosto) + acabamento de áudio (volume padrão, trilha com abaixamento automático, efeitos sonoros gerados por nós nos cortes) | **pronto** (2026-12-09, SPEC-014): receita `acabar` (transcrever → câmeras → legendar → som). Prova real `job_b9236a081c5f`: rosto achado em 8 de 8 quadros, 4 planos, volume de −23,8 para −14,3 LUFS, 47 s para 13 s de vídeo. O clipe era mudo: a fala da prova é voz sintética. Ninguém ouviu os efeitos ainda; foco do rosto é um ponto só por vídeo |
| 3 | Coleta e mineração: lista de perfis/endereços → métricas públicas → vídeos fora da curva → baixar como fonte `referencia` (yt-dlp). Só estudo local | **pronto** (2026-12-09, SPEC-010): `fabrica coletar perfil/lista/baixar`, aba "Mineração" no projeto. Prova real no YouTube sem login: 15 vídeos com todas as métricas em 57 s, 2 "estouraram", short de 22 s baixado como `referencia`. TikTok e Instagram só com coletor falso; painel não percorrido no navegador |
| 4 | SPEC-004 passos 1 a 5 (bíblia, trabalho sem fonte, laço conferir-e-refazer, receitas `rostos`/`ficha` com simulado, detector de rosto local e escolha da referência). SPEC aprovada no 3º julgamento (90/100, sem bloqueador) em 2026-12-09 | a fazer |
| 5 | SPEC-003 passos 3 a 5 (sessão de placa, provedor `comfy` contra ComfyUI falso, avaliações + tela Bancada às cegas, aplicativo do Modal). Rejulgar antes (Opus) | a fazer |
| 6 | Idiomas: receita `dublar` (transcrever → traduzir → voz → sincronizar boca), provedores escritos e testados sem rede (ElevenLabs para voz; tradução por Claude/OpenAI). Roda de verdade só depois do "ok chaves" | a fazer |
| 7 | Criar do zero: receita `criar` (roteiro → quadros por cena → vídeo por imagem → voz → acabamento), mesmos provedores | a fazer |
| 8 | Troca de roupa, cenário e objeto por referência (capacidades novas na `modelar`, pelo quadro-chave) | a fazer |
| 9 | Juiz automático (SPEC-008) usando o laço conferir-e-refazer do item 4 | a fazer |
| 10 | Fila em lote com teto diário (SPEC-009) | a fazer |
| 11 | Revisão em lote e publicação com selo de IA (SPEC-011). Testes nunca publicam | a fazer |

O que depende dele está em `TAREFAS-DO-AMANDUS.md`. Assim que chegar `HF_TOKEN`: retomar `job_0ed37645a3d7` (A7/A8/A9 da SPEC-001). Assim que chegar `WAVESPEED_API_KEY` com teto 2: o mesmo clipe de 5 s em `wavespeed-wan22-animate` e `wavespeed-scail2`.

Depois de mexer no painel, rodar o passeio pelo navegador (instalação separada, só simulados):

```bash
FABRICA_DATA_DIR=<pasta temporária> python -m uv run --extra bancada fabrica servir --porta 8611   # em segundo plano
cd web && npm run e2e -- http://127.0.0.1:8611 <clipe.mp4> <imagem.png> <pasta das fotos>
```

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

- Windows, máquina fraca; antivírus deixa cada processo lento (teste completo: mais de 400 testes, cerca de 15 min). `uv` via `python -m uv`; ffmpeg em `C:\Users\amand\tools\ffmpeg\bin`.
- Chaves presentes no `.env`: `OPENAI_API_KEY`, `ANTHROPIC_API_KEY`, `GEMINI_API_KEY`, `ELEVENLABS_API_KEY` (só a OpenAI e a voz do ElevenLabs têm saldo/permissão; ver a tabela de chaves acima) e `FABRICA_SPEND_CAP_USD=5`. Vazias: `HF_TOKEN`, `WAVESPEED_API_KEY`, `MODAL_TOKEN_ID`, `MODAL_TOKEN_SECRET`, `VIGGLE_API_KEY`, `FAL_KEY`, `RUNPOD_API_KEY`. Os testes nunca leem o `.env` de verdade.
- Gasto acumulado do projeto: ver "Gasto acumulado" na última onda, acima (🧮 calculado pelo uso informado × tabela; não conferido no extrato).
