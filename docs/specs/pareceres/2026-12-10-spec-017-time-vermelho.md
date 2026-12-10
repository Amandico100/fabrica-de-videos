# Time vermelho · SPEC-017 (kit do projeto) · 2026-12-10

Quem escreve: time vermelho, só leitura, às cegas (sem ver autor nem juiz). Alvo: `docs/specs/SPEC-017-kit-do-projeto-produto-chamada-e-cenarios.md` (1ª versão), atacada contra o código que existe hoje (`engine.py`, `recipes.py`, `padroes.py`, `gastos.py`, `procedencia.py`, `api.py`, `artifacts.py`, `media/dublagem.py`, `media/cenas.py`, `media/legendas.py`, `providers/_imagem_por_referencia.py`, `providers/ffmpeg_local.py`). Nenhum teste rodado; só leitura.

## Resumo

| Classe | Quantos |
|---|---|
| CRÍTICO | 1 |
| ALTO | 6 |
| MÉDIO | 12 |
| BAIXO | 7 |

Bloqueadores (mudam vídeo entregue, custo ou honestidade): C1, A1 a A6.

---

## CRÍTICO

### C1. O vídeo entregue pode sair com a VOZ ORIGINAL, e a conferência final aprova assim mesmo

- **Cenário:** `modelar` com `fala.modo=voz_do_projeto`, legenda, câmeras e som desligados (na `modelar` o padrão é desligado: `_finishing_specs(params, "final/montar")` sem `default_on`, `recipes.py:488`). O plano novo tem `final/montar` (partes com o som do original, `recipes.py:452-461`) e depois `final/voz`. `delivered_key` escolhe o primeiro de `DELIVERY_ORDER = ("final/som", "final/legendar", "final/cameras", "final/montar", "final/voz", ...)` (`recipes.py:505-511`): **`final/montar` vem antes de `final/voz`**. O painel entrega o vídeo com a fala original ("Comenta EBOOK… @maiara.vitta"). `final/cartela` também não está na lista: com som desligado, o entregue é `final/legendar`, **sem cartela**.
- **Por que a trava não pega:** `final/conferir-mencoes` (SPEC §4.3c, K19) confere "a transcrição usada na legenda, o texto de tela, a chamada escrita e o OCR de quadros". Na fala trocada, a transcrição da legenda é a do encaixe (`voz/encaixar`), ou seja, **o texto que nós escrevemos**, não o que está no áudio entregue. Ela sai limpa por construção e a conferência aprova um vídeo cujo áudio tem o produto da outra pessoa. Mesmo efeito em mais três casos:
  1. `fala.modo=original` (opção da própria SPEC) com legenda desligada: não existe transcrição nenhuma; a fala original passa sem ser ouvida.
  2. `manter_som_original` repassado ao `voz/encaixar` (já é parâmetro aceito na cadeia da `dublar`, `recipes.py:1172`, e a ajuda diz "a voz original vaza junto", `:1203`): a voz original fica por baixo, a 15%.
  3. A voz paga pulou ou leu outra coisa (falha parcial do provedor, encaixe que cortou): a conferência só olha o texto planejado.
- **Por que é CRÍTICO:** a trava central da SPEC dá "conferido, sem menção" sobre um conteúdo que ela nunca examinou. É evidência falsa (resultado com cara de verificado sem ter sido verificado), e o efeito é exatamente o que a SPEC chama de crítico em §4.1(b): "publica o produto de outra pessoa".
- **Conserto mínimo:** (a) `DELIVERY_ORDER` com `final/cartela` e com `final/voz` **antes** de `final/montar`, mais um teste afirmando que `delivered_key == chave conferida` em todas as combinações de acabamento; (b) `final/conferir-mencoes` recebe como entrada **o vídeo entregue** e o **transcreve de novo** (whisper local, grátis), em vez de ler a transcrição da legenda; (c) na cadeia do kit, recusar `manter_som_original=true` enquanto não houver separação de voz e música; (d) K19 ganha os casos "legenda desligada", "fala original" e "entregue ≠ conferido".

---

## ALTO

### A1. O que "fica para você" nunca chega a você
- **Cenário:** o produto original se chama "Desafio Seca Barriga" (palavras comuns, o whisper escreve em minúsculas e só fala uma vez). Nenhuma regra de §4.3(c) pega: não é `@`, nem domínio, nem preço, nem cupom; `nome_candidato` exige maiúscula fora do começo da frase, repetição ou o autor da coleta. `mencoes.json` sai vazio, e "Lista vazia = segue sem portão" (§4.3c). A voz do projeto relê "entra no Desafio Seca Barriga" com a voz do NOSSO personagem. A conferência final só procura "termo confirmado ou proibido" (K19) e não acha nada. Nenhum humano olha. O mesmo vale para logo sem letras, embalagem característica e produto na mão sem texto legível: a tabela da SPEC diz "fica para você", mas a conferência humana **só existe quando a máquina reprova**.
- **Contradição:** a seção "Perguntas" diz que, até a resposta, Q1 vale no modo "sempre confirmar"; §4.3(c) pula o portão quando a lista está vazia. §1 promete "o que a máquina não consegue garantir para em uma conferência dele, antes da entrega", e o desenho não cumpre.
- **Prova:** SPEC §1, §4.3(c) ("Lista vazia = segue sem portão"; coluna "Fica para você"), K19, Q1.
- **Conserto:** no modo "sempre confirmar", `mencoes/levantar` **sempre** para (lista vazia incluída), mostrando a transcrição inteira e as tomadas com texto/objeto, não só os achados. E a conferência final vira portão humano **sempre** enquanto Q1 não for liberado (ou, no mínimo, sempre que a fonte tiver tomada com objeto na mão ou texto que o OCR não conseguiu ler).

### A2. As menções na forma FALADA escapam das regras (o corpus de teste só tem a forma escrita)
- **Cenário:** o whisper transcreve a fala, não a legenda. Ele escreve "me segue no arroba maiara ponto vitta", "maiara ponto com ponto br", "de quarenta e sete por dezenove e noventa", "cupom mai dez" e "M, A, I, dez". As regras pedem o caractere `@`, domínio com `.com`, dígitos (`R$ 47`, `47 reais`) e cupom de 4 a 15 letras logo depois de "cupom" ("mai" tem 3). Nada disso é achado. A troca não acontece, e a conferência (que usa as mesmas regras sobre o texto novo) também não acha.
- **Prova:** tabela de regras em §4.3(c); K12 e K13 usam só formas escritas ("@maiara.vitta", "R$ 47", "MAI10"); §4.7 lista "M a i a r a", mas nenhum critério o testa.
- **Conserto:** normalizar a transcrição antes das regras ("arroba X" vira `@X`, "ponto com/br/net" vira `.com`…, números por extenso viram dígitos, letras soletradas são juntadas). K12 ganha um corpus falado: frases sintetizadas pela voz local ou transcritas do whisper, não digitadas.

### A3. "Aprovar mesmo assim exige motivo" só numa rota: o motor, a CLI e o "aprovar a melhor" passam por fora
- **Cenário:** a conferência final reprova e o fundador (ou um script/MCP) roda `fabrica aprovar <job> final/conferir-mencoes` (`cli.py:1014` → `engine.approve_task`), ou `fabrica aprovar-melhor` (`cli.py:1036` → `approve_best`), ou chama a rota de "aprovar a melhor" (`api.py:1807`). Nenhum desses pede motivo (`engine.py:1236-1373`). E se a etapa for implementada como portão comum, sem `confere` nem `gate_tipo="texto"`, ela entra no "aprovar todos" (`_left_out_reason`, `engine.py:1314-1325`).
- **Prova:** SPEC §4.4: "rota de aprovar existente; sem `motivo` → 400". O PROTOCOLO §3 pergunta: "o painel/a API chama mesmo este caminho, ou só o teste?"
- **Conserto:** exigir o motivo **no motor** (`approve_task`/`approve_best`/`approve_all` recusam essa etapa sem `motivo`, gravando quem e quando); `final/conferir-mencoes` com `gate_tipo="texto"`, fora do "aprovar todos"; um teste por caminho (API, CLI e as duas funções do motor).

### A4. Cupom, endereço, preço e pronúncia do produto mudam sem versão e sem retrato: o trabalho antigo muda, e um mesmo vídeo pode falar um cupom e mostrar outro
- **Cenário:** o trabalho é criado com o cupom `PABLO10`. O fundador espera dias para confirmar as menções. Nesse meio-tempo, `PATCH /api/produtos/{id}` troca para `PABLO20` ("muda dados, não imagens", §4.4). O `substituto_sugerido` foi calculado em `mencoes/levantar` com `PABLO10`, e a fala sai com `PABLO10`. A `final/cartela` roda no fim, lê o produto do banco e mostra `PABLO20`. Ou então o preço vencido continua num vídeo antigo.
- **Prova:** `produtos.dados` não tem versão (§4.3a: só a **ficha** tem `ficha_versao`). O bloco `kit.produto` do retrato guarda só `{id, nome, versao, artefatos}` (§4.3, JSON do `kit`). K9 só testa troca de padrões e aprovação da ficha, não `PATCH` dos dados.
- **Conserto:** copiar para o retrato, na criação, `endereco`, `cupom`, `preco_texto`, `pronuncia` e `apelidos`; as etapas leem só do retrato, nunca do banco; K9 ganha "PATCH do produto não muda trabalho criado". Mudar os dados de um trabalho já criado só por alteração registrada (como `aumentar_teto`).

### A5. Um gasto novo passa a valer por padrão em projetos que já existem
- **Cenário:** um projeto da SPEC-016 já tem `voz.provedor` definido (para a `criar`). Pela SPEC-017, `fala.modo` passa a ser "`voz_do_projeto` (padrão quando há voz no projeto)" (§4.3c). A partir do dia em que a SPEC entra, toda `modelar` desse projeto ganha `voz/falar` paga mais o portão de menções, sem o dono ter ligado nada. A estimativa mostra a voz como "não estimado" (o texto ainda não existe: `api.py:1428-1446`), então o total exibido não inclui a voz.
- **Prova:** §4.3(c); K11 diz que "projeto sem kit gera o mesmo plano de hoje", mas "sem kit" não está definido (ter voz conta como kit?). CLAUDE.md manda avisar antes de qualquer cobrança.
- **Conserto:** `fala.modo` sem padrão dinâmico. O padrão da fábrica é `original`; `voz_do_projeto` só quando o dono o escolher nos padrões. Definir "projeto com kit" como "tem `produto.id` ou `cta.variacoes` salvos", com teste de plano idêntico para um projeto que só tem voz. Na estimativa, a faixa aproximada da voz entra no "pior caso por vídeo" comparado ao teto do vídeo.

### A6. A leitura de texto (OCR) roda dentro da transação de criação e prende o banco: o resultado pago de outro trabalho pode se perder e ser pago de novo
- **Cenário:** pelo caminho de §4.2, `kit.resolver` grava a linha do rodízio (abre a escrita no SQLite) e **depois** chama `leitura_texto.medida_da_fonte` ("mede se faltar": até 120 quadros de OCR nesta máquina lenta). Enquanto isso, a escrita fica presa. O executor que acabou de receber uma imagem/voz paga tenta gravar (`_store_result`) e, passados 30 s, recebe "database is locked" (`db.py:381-383`). A tentativa fica falha com a reserva e o aviso "pode ter sido cobrado"; "Tentar de novo" paga outra vez. Além disso, na `/estimar` (o painel estima a cada mudança) o `rollback` final descarta a medida (`api.py:1492`), e cada estimativa refaz o OCR inteiro. É o mesmo defeito que o código já corrigiu para o enquadramento (`api.py:1468-1475`).
- **Conserto:** medir o texto na importação (Parte F já prevê isso) ou numa sessão própria, gravada **antes** do plano, como `ensure_framing`; o rodízio é a **última** escrita da criação; teste afirmando que a estimativa não refaz a medida e que nenhuma medição lenta roda depois da primeira escrita.

---

## MÉDIO

### M1. Rótulo de evidência do `produto:na_mao` digital esconde a parte gerada por IA
- **Cenário:** a imagem paga (mão com celular de tela verde, `generativo`) passa pela composição local da capa (`montagem`). Pela regra atual, o arquivo leva o rótulo da última etapa: `_store_result` só rebaixa para `simulado` (`engine.py:632-636`), e o padrão da ficha do personagem usa o pior entre a tentativa e o mestre (`personagens.py:534, 569`), o que aqui dá `externo`. O selo no painel vira "montagem local" ou "enviada por você" numa imagem com mão feita por IA.
- **Prova:** SPEC §4.3(a) (`na_mao` digital) e K21 (só exige que o mockup não apareça como IA; não exige o contrário).
- **Conserto:** a evidência de `produto_imagens` é o pior entre **todas** as etapas da cadeia (generativo vence montagem para o selo), com o selo "parte gerada por IA (a mão); rótulo com pixels reais"; teste no K21.

### M2. Refazer ou editar as menções depois que elas rodaram não está definido (pode pagar a voz de novo, ou todos os quadros e vídeos)
- **Cenário:** a conferência final reprova; o fundador corrige a lista. `POST /mencoes` só vale "ainda não rodada". Sobra o "refazer" genérico de `mencoes/confirmar`. `_downstream` invalida quem **usa a saída** (`engine.py:1137-1159`). Se `tNNN/conferir-texto` ou o quadro-chave receberem `mencoes_confirmadas.json` como entrada (K17 precisa disso para saber o "termo confirmado"), cada tomada é reconferida, e uma reprovação refaz o quadro-chave pago **e o vídeo da tomada** (GPU), sem estimativa nova. Clique duplo em `POST /mencoes`: duas gravações concorrentes.
- **Conserto:** dizer na SPEC o que a mudança de menções invalida (só `fala/trocar` → voz → acabamento; os quadros só se o termo novo foi achado no OCR daquela tomada); a rota responde 409 se a etapa já rodou e oferece "refazer a fala" com estimativa; teste do raio de invalidação.

### M3. Lote de versões paga a voz e pede a confirmação N vezes para o mesmo texto
- **Cenário:** 4 versões = 4 trabalhos (`api.py:1221-1237`), cada um com a sua cadeia de menções e a sua `voz/falar`. O texto é idêntico, mas a ElevenLabs cobra 4 vezes e o fundador confirma 4 listas (e pode confirmar diferente em cada uma). A SPEC só unifica cenário e CTA no lote.
- **Conserto:** no lote, confirmação e voz feitas uma vez (no trabalho 1) e reaproveitadas pelas outras versões como entrada, ou então avisar na estimativa o "×N" da voz.

### M4. Falsos positivos de "alta confiança" que destroem a fala
- **Cenário:** "a vida segue", "siga em frente" e "segue abaixo" caem na regra `chamada` ("segue/siga"), e "o trecho inteiro vira chamada": a frase é trocada pela CTA do kit. "Eu sou a prova viva" cai em `apresentador` e vira "eu sou a Pablo viva". Cupom por "maiúsculas + números" pega "vitamina B12", "PS5", "4K", "S23". `proibido` com 1 letra de tolerância pega a palavra comum vizinha (termo "Natura" contra "natural"? depende de como se conta a diferença; a SPEC não diz se é só troca ou também inserção). Com Q1 liberado ("segue sozinha" para alta confiança com substituto), isso vai ao ar.
- **Prova:** tabela de regras §4.3(c); K12 com 20 frases neutras escolhidas por quem constrói.
- **Conserto:** `segue/siga` só com objeto de rede ("me segue", "segue o perfil", "siga @"); `apresentador` só com X que não é palavra comum; cupom por maiúsculas só perto de "cupom/código/use"; a tolerância de 1 letra nunca para palavra do dicionário comum. As 20 frases neutras viram um corpus fixo de ≥ 100 frases, incluindo essas armadilhas.

### M5. Termo confirmado que também aparece no próprio kit trava o vídeo e multiplica quadros pagos
- **Cenário:** o fundador confirma "EBOOK" (de "comenta EBOOK"). A capa do nosso produto diz "E-BOOK", e a CTA do kit diz "Comenta PABLO que eu te mando o ebook". `tNNN/conferir-texto` lê "EBOOK" no NOSSO produto e reprova: refaz o quadro-chave pago até `max_tentativas` em cada tomada com produto. Depois a conferência final lê "ebook" na cartela e na fala nova e reprova de novo.
- **Conserto:** na confirmação, recusar (ou marcar) termo que aparece em `nome`, `apelidos`, CTA, cupom, endereço ou no texto lido do mestre do kit; a conferência ignora ocorrências dentro da área do produto do kit; teste.

### M6. "Vistas laterais geradas uma vez" sem rota, sem receita e sem estimativa
- **Cenário:** D13 quer a vista `esquerda`/`direita` por tomada. §4.3(d) diz que as que faltam "podem ser geradas uma vez (image.edit pago…)", mas nenhuma rota de §4.4 nem receita a cria. Quem constrói pode improvisar a geração dentro de `kit.resolver`/receita, pagando por vídeo e fora da estimativa.
- **Conserto:** nomear a rota (`POST /api/projetos/{slug}/cenarios/{nome}/vistas[/estimar]`) e a receita, com portão, e dizer explicitamente que a criação de vídeo **nunca** gera vista (sem a vista, usa a frente, como K10 já diz).

### M7. Parâmetros novos que só o servidor pode preencher não estão na lista; a trava vale pelo nome do campo, não pelo parâmetro
- **Cenário:** `POST /api/trabalhos` com `params: {"mencoes_editadas": [], "legenda_existente_forcada": null, "produto_imagens": {...}, "conferir_mencoes": false}`. `_PARAMS_SO_DO_SERVIDOR` (`api.py:1112-1114`) não conhece nenhum desses. `TRAVAS` só barra o nome com ponto (`padroes.py:259`). Se a receita tiver qualquer parâmetro que desligue a conferência, o pedido o desliga. O motor ainda barra arquivo de outro projeto ou de terceiros saindo (`engine.py:471-484`), mas lista de menções pré-confirmada e conferência desligada passam.
- **Conserto:** acrescentar à lista todo parâmetro do kit com id ou decisão (`mencoes_editadas`, artefatos do produto e das vistas, `kit`, `legenda_existente_forcada`, `rodizio_*`); a conferência final **não ter** parâmetro de desligar (o plano sempre a inclui quando há kit); teste com cada um.

### M8. `criar` com fonte: a transcrição com o produto alheio vai para o roteirista, e só os termos proibidos são barrados
- **Cenário:** `criar` "modelando o roteiro" de uma fonte licenciada (`recipes.py:1544-1554`). A transcrição traz "@maiara.vitta, cupom MAI10, Método Maiara". `nao_mencionar` é só `proibidas` + chaves de `substituicoes` (§4.3b); as regras de `@`, cupom, preço e chamada não são aplicadas nem à transcrição (para alimentar `nao_mencionar`) nem ao roteiro devolvido. Atenua: o roteiro é sempre lido (trava `aprovar_roteiro`).
- **Conserto:** rodar `mencoes.detectar` na transcrição da fonte (os achados entram em `nao_mencionar`) e as regras de alta confiança no roteiro (`fala`, `texto_de_tela`, `chamada_final`), recusando como em K14.

### M9. CTA longa no lugar de uma chamada curta desmonta o tempo do vídeo
- **Cenário:** "Comenta EBOOK" (1 s) vira uma falada de até 160 letras (≈ 11 s a 14 letras/s, `gemini_audio.py:37`). O encaixe acelera no máximo 1,15× e depois "empurra os segmentos seguintes… o último passa do fim do vídeo: congela o último quadro" (`media/dublagem.py:7-11`). O resultado é o último quadro parado por vários segundos, antes ainda da cartela. K13 só confere "os tempos de cada trecho" no texto.
- **Conserto:** limite de duração da falada pelo tamanho do trecho trocado (aviso na criação), ou usar a cartela/sobreposição para o excedente; K15 mede a duração final contra a do original.

### M10. Imagem do produto do concorrente (ou print de vídeo de terceiros reenviado) entra como "mestre" e sai para serviço de fora
- **Cenário:** o fundador salva um print da capa do concorrente que aparece no vídeo de referência e o envia como `produto:mestre`. O arquivo recodificado tem hash diferente, então a deduplicação por hash não liga ao quadro de terceiros (`artifacts.py:53-62`, `procedencia.py:93-98`). Entra como `externo` do projeto e vai para `image.edit` e para o quadro-chave. Não é um caminho novo de vazamento automático (a biblioteca já aceita envio igual), mas a SPEC cria o lugar exato onde isso acontece com produto.
- **Conserto:** declaração obrigatória no cadastro ("este produto é meu ou tenho direito de usar a marca e a imagem"), gravada na procedência; comparação local barata (hash perceptual) do envio contra quadros das fontes `referencia` do projeto, com recusa ou aviso.

### M11. Cenário apagado, produto arquivado ou de outro projeto: comportamento na criação não definido
- **Cenário:** `referencias.remover` apaga a linha sem olhar os padrões (`referencias.py:83-85`); `cenario.lista` continua apontando para ela. Hoje, com um cenário só, a criação dá erro claro (`padroes.py:602-606`). Com a lista, quem constrói pode pular o item calado (o índice do rodízio muda sem aviso) ou quebrar no meio. `produto_id` de outro projeto ou arquivado no pedido também não tem regra; o motor só barraria na hora de rodar (`engine.py:473-476`).
- **Conserto:** escrever as três regras (erro em português na criação, nunca pular calado; `remover` recusa ou avisa se o item está nos padrões em vigor; produto arquivado não pode ser padrão novo) e testar cada uma.

### M12. "Refaz até 3 vezes" no conflito do rodízio não funciona como está escrito com SQLAlchemy/SQLite
- **Cenário:** o `IntegrityError` no `flush` invalida a sessão inteira (próximo uso = `PendingRollbackError`), e a criação já fez outras escritas na mesma sessão (medida de enquadramento, `personagens.params_para_modelar`). Repetir só o insert dá erro 500 ao fundador.
- **Conserto:** o insert do rodízio dentro de `session.begin_nested()` (SAVEPOINT), repetido só ali, ou a criação inteira refeita do começo; K8 com conflito forçado (duas sessões que leram o mesmo máximo).

---

## BAIXO

- **B1. Rodízios de CTA e de cenário andam juntos.** Com 2 CTAs e 2 cenários, as sequências separadas avançam juntas: CTA 1 sai sempre no cenário A. Na comparação de desempenho (mineração), o efeito da CTA fica confundido com o do cenário. Conserto: deslocar uma das sequências (por exemplo, índice da CTA = `sequencia // n_cenarios mod n_cta`) ou avisar no painel.
- **B2. Não existe campo de @ do projeto.** §4.3(c) troca "@/endereço/cupom pelos do projeto", mas o kit tem `endereco` e `cupom` e não tem `@`. O @ é sempre removido e "me segue no @x" vira "me segue no". Conserto: campo `arroba` no produto ou nos padrões.
- **B3. Mockup de livro físico para produto digital.** "Livro com lombada" (§4.3a) mostra um objeto que não existe. Não é rótulo errado na fábrica, mas é propaganda de algo que não existe. Conserto: o molde de livro só com escolha explícita e aviso.
- **B4. Entrada hostil.** A cartela usa ASS com `escapar_ass` (`legendas.py:109-117`, `cenas.py:188`): sem injeção no filtro do ffmpeg, está bem defendido. Falta escrever na SPEC: envio do produto por `_save_image` (regrava como PNG, `api.py:485-496`); limite de tamanho para `nome`, `cupom`, `endereco`, `pronuncia`, cada `apelido`, `mencoes.proibidas` e `substituicoes` (hoje `texto`/`lista`/`mapa` não têm limite, `padroes.py:208-217`); CTA e dados do produto vão ao roteirista e ao quadro-chave entre delimitadores, como dado ("texto do cliente, não instrução").
- **B5. Contagem de imagens do quadro-chave.** `_conferir_imagens_do_quadro` só conta os papéis de `_PAPEIS_IMAGEM` (`api.py:1108`, `:1288-1292`). Se o produto ou as vistas do kit entrarem com outro nome de entrada, o limite não é conferido na criação. Além disso, referência `produto` da biblioteca e produto do kit podem ir juntos no mesmo quadro (dois produtos), sem regra de qual vale.
- **B6. Fonte `referencia` com o padrão `voz_do_projeto`.** Com a recusa na criação (K16), todo estudo local de vídeo de terceiros passa a ser recusado. Conserto: para fonte `referencia`, `fala.modo` cai em `original` com aviso, em vez de recusar.
- **B7. `final/comparar` traz o áudio e o produto do original** (`recipes.py:490-497`). Hoje não é "entregue", mas a futura postagem deve recusá-lo explicitamente. Uma linha na SPEC basta.

---

## Frentes bem defendidas (e por quê)

- **Vídeo de terceiros saindo da máquina:** mesmo que a recusa na criação (K16) falhe, `_prepare` recusa qualquer provedor `externo` quando a fonte é `referencia` (`engine.py:462-469`) e qualquer arquivo de entrada que descenda de referência ou não tenha procedência (`engine.py:477-484`, `procedencia.py:262-285`). OCR, menções, cartela e mockup são locais. Não achei caminho novo de quadro ou áudio de terceiros indo para fora. O caminho de *texto* derivado (transcrição em parâmetro) não é checado pela procedência, mas as etapas que o mandariam para fora estão barradas pela fonte do trabalho.
- **Gasto sem trava:** todo provedor pago passa por `gastos.autorizar` com reserva antes da chamada, inclusive dentro da `ficha_produto` (`engine.py:513-533`, `gastos.py:83-126`); teto por vídeo lido do retrato. O que falta são as estimativas e os padrões citados em A5, A6, M2, M3 e M6, não a trava.
- **Estimar não consome o rodízio:** `/estimar` cria e faz `rollback` (`api.py:1476-1492`); a linha do rodízio some junto. Cuidado só com a medida lenta (A6).
- **Simulado contaminando:** insumo simulado (mockup ou ângulo de provedor falso) contamina o resultado pela checagem de `_insumos` (`engine.py:365-393`), inclusive na cartela, que recebe o mockup como artefato direto.
- **Reenvio idêntico de um quadro de terceiros:** a deduplicação por hash devolve o mesmo artefato, e a origem `referencia` continua barrando (`artifacts.py:53-62`, `procedencia.py:93-98`).
- **Injeção no texto queimado:** ASS escapado, sem `drawtext`, sem caminho de arquivo no filtro (ver B4).
