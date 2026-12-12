// Passeio da quarta rodada do painel: central de comando, redes sem armadilha, mercado,
// formatos de loja com amostra real e copy editada, lote, voz do personagem, fala gravada,
// apresentador de IA e finalistas lado a lado.
//
//   node e2e/painel4.mjs <endereço> <pasta-da-midia> <pasta-das-fotos> <pasta-de-dados-do-teste>
//
// Rode contra o servidor de teste (web/e2e/painel4_servidor.py): pasta de dados TEMPORÁRIA,
// chaves vazias, gasto pago desligado. Nada é pago, nada é publicado.
// <pasta-da-midia>: produto.png, produto2.png, produto3.png, rosto.png e fala.wav.

import { chromium } from "playwright-core";
import { mkdirSync, readFileSync, existsSync } from "node:fs";
import { join } from "node:path";

const [base, midia, fotos, dadosTeste] = process.argv.slice(2);
if (!base || !midia || !fotos) {
  console.error("uso: node e2e/painel4.mjs <endereço> <pasta-da-midia> <pasta-das-fotos> [<pasta-de-dados-do-teste>]");
  process.exit(2);
}
mkdirSync(fotos, { recursive: true });
const SO = process.env.SO ? new Set(process.env.SO.split(",")) : null;
const LENTO = 240_000;
const sufixo = String(Date.now()).slice(-6);
const PROJETO = `Achados ${sufixo}`;

// ------------------------------------------------------------------ API direta (só preparo)

async function api(caminho, opcoes = {}) {
  const r = await fetch(`${base}${caminho}`, opcoes);
  const texto = await r.text();
  let corpo = null;
  try {
    corpo = texto ? JSON.parse(texto) : null;
  } catch {
    corpo = texto;
  }
  if (!r.ok) throw new Error(`${opcoes.method ?? "GET"} ${caminho}: ${r.status} ${texto.slice(0, 300)}`);
  return corpo;
}
const postJson = (c, corpo) => api(c, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(corpo) });
function arquivo(nome, tipo) {
  return new Blob([readFileSync(join(midia, nome))], { type: tipo });
}

// ------------------------------------------------------------------ navegador

const navegador = await chromium.launch({
  channel: "msedge",
  headless: true,
  // Microfone de mentira (um tom): testa o "Gravar pelo microfone" sem microfone de verdade.
  args: ["--use-fake-ui-for-media-stream", "--use-fake-device-for-media-stream"],
});
const contexto = await navegador.newContext({ viewport: { width: 1440, height: 950 }, permissions: ["microphone"] });
const pagina = await contexto.newPage();
pagina.setDefaultTimeout(60_000);
pagina.on("dialog", (d) => void d.accept());
const errosDeTela = [];
pagina.on("pageerror", (e) => errosDeTela.push(`erro na página: ${e.message}`));
pagina.on("response", (r) => {
  if (r.url().includes("/api/") && r.status() >= 500) errosDeTela.push(`${r.status()} em ${r.url()}`);
});

let passo = 0;
async function foto(nome) {
  passo += 1;
  const arq = join(fotos, `${String(passo).padStart(2, "0")}-${nome}.png`);
  await pagina.screenshot({ path: arq, fullPage: true });
  console.log(`ok  ${passo}. ${nome}`);
}
async function esperar(cond, ms, oque) {
  const fim = Date.now() + ms;
  while (Date.now() < fim) {
    if (await cond()) return;
    await pagina.waitForTimeout(2000);
  }
  throw new Error(`não aconteceu a tempo: ${oque}`);
}
const visivel = (loc) => loc.first().isVisible().catch(() => false);

const falhas = [];
const blocos = [];
async function bloco(nome, fn) {
  if (SO && !SO.has(nome)) return;
  try {
    await fn();
    blocos.push(`${nome}: ok`);
  } catch (e) {
    falhas.push(`${nome}: ${e.message}`);
    blocos.push(`${nome}: FALHOU`);
    console.log(`FALHOU ${nome}: ${e.message}`);
    await pagina.screenshot({ path: join(fotos, `FALHA-${nome}.png`), fullPage: true }).catch(() => {});
  }
}

// ------------------------------------------------------------------ preparo pela API

let slug = process.env.SLUG ?? "";
let ofertas = [];
let conta = null;
let personagem = null;
await bloco("preparo", async () => {
  const p = await postJson("/api/projetos", { nome: PROJETO, nicho: "casa e cozinha" });
  slug = p.slug;
  const produtos = [
    ["Mini processador elétrico", 29.9, "produto.png"],
    ["Escorredor dobrável", 39.9, "produto2.png"],
    ["Organizador de gaveta", 24.9, "produto3.png"],
  ];
  for (const [nome, preco, img] of produtos) {
    const o = await postJson(`/api/projetos/${slug}/ofertas`, {
      nome,
      tipo: "produto_fisico",
      preco_brl: preco,
      pode_dizer: ["Cabe na gaveta", "Fácil de lavar"],
      links: { padrao: "https://exemplo.com/afiliado" },
    });
    const form = new FormData();
    form.append("arquivo", arquivo(img, "image/png"), img);
    form.append("origem", "proprio");
    await api(`/api/ofertas/${o.id}/materiais`, { method: "POST", body: form });
    ofertas.push(o);
  }
  conta = await postJson(`/api/projetos/${slug}/contas`, { rede: "tiktok", arroba: `@achados${sufixo}` });
  const fp = new FormData();
  fp.append("nome", "Lia teste");
  fp.append("imagem", arquivo("rosto.png", "image/png"), "rosto.png");
  personagem = await api(`/api/projetos/${slug}/personagens`, { method: "POST", body: fp });
  console.log(`ok  preparo: projeto ${slug}, ${ofertas.length} ofertas, conta ${conta.arroba}, personagem ${personagem.id}`);
});

// ------------------------------------------------------------------ 1. Início

await bloco("inicio", async () => {
  await pagina.goto(`${base}/#/`);
  await pagina.getByRole("heading", { name: "O que o mercado está dizendo" }).waitFor();
  await pagina.getByRole("heading", { name: "Placa alugada" }).waitFor();
  await esperar(
    async () =>
      (await visivel(pagina.getByText("Nichos com procura"))) ||
      (await visivel(pagina.getByText(/Ainda não há varredura|A última varredura não trouxe/))),
    LENTO,
    "o resumo do mercado carregar",
  );
  await esperar(async () => await visivel(pagina.getByText(/Sem a chave do RunPod|de saldo no RunPod/)), 60_000, "o estado da placa");
  await pagina.waitForTimeout(1500);
  await foto("inicio-central-de-comando");
  const criarOferta = pagina.getByRole("button", { name: "Criar oferta" });
  if (await visivel(criarOferta)) {
    await criarOferta.first().click();
    const escolha = pagina.getByLabel("Em qual projeto").first();
    await escolha.waitFor();
    await escolha.selectOption(slug);
    await foto("inicio-criar-oferta-escolher-projeto");
    await pagina.getByRole("button", { name: "Abrir o formulário" }).first().click();
    await pagina.locator("#of-nome").waitFor();
    const nome = await pagina.locator("#of-nome").inputValue();
    if (!nome) throw new Error("o formulário de oferta não veio preenchido");
    await foto("oferta-preenchida-pelo-mercado");
  } else {
    console.log("aviso: o resumo não trouxe produto com 'Criar oferta'");
  }
  await pagina.goto(`${base}/#/`);
  const criarProjeto = pagina.getByRole("link", { name: "Criar projeto neste nicho" });
  await esperar(async () => (await visivel(criarProjeto)) || (await visivel(pagina.getByText(/Ainda não há varredura/))), LENTO, "nichos");
  if (await visivel(criarProjeto)) {
    await criarProjeto.first().click();
    await pagina.locator("#np-nicho").waitFor();
    if (!(await pagina.locator("#np-nicho").inputValue())) throw new Error("o nicho não veio preenchido");
    await foto("novo-projeto-com-nicho");
  }
});

// ------------------------------------------------------------------ 2. Mercado

await bloco("mercado", async () => {
  await pagina.goto(`${base}/#/mercado`);
  await pagina.getByRole("heading", { name: "Mercado", exact: true }).waitFor();
  await esperar(
    async () =>
      (await visivel(pagina.getByRole("heading", { name: "Mais vendidos no TikTok Shop" }))) ||
      (await visivel(pagina.getByText(/Ainda não há varredura com resultado|Não consegui montar o ranking/))),
    LENTO,
    "o ranking sair dos esqueletos",
  );
  await pagina.waitForTimeout(2000);
  await foto("mercado");
  const perfis = pagina.locator('section[aria-labelledby="tit-perfis"] li');
  await perfis.first().waitFor();
  const antes = await perfis.count();
  await pagina.locator('section[aria-labelledby="tit-perfis"]').getByRole("button", { name: "Remover" }).first().click();
  await esperar(async () => (await perfis.count()) === antes - 1, 60_000, "o perfil sair da lista");
  await pagina.locator('section[aria-labelledby="tit-perfis"]').scrollIntoViewIfNeeded();
  await foto("mercado-perfil-removido");
});

// ------------------------------------------------------------------ 3. Achadinhos: amostra real e copy editada

let jobAchadinhos = "";
await bloco("achadinhos", async () => {
  await pagina.goto(`${base}/#/projeto/${slug}/novo?receita=achadinhos`);
  await pagina.getByRole("heading", { name: /Achadinhos/ }).first().waitFor();
  for (const o of ofertas) await pagina.getByRole("button", { name: o.nome }).click();
  const amostra = pagina.getByRole("img", { name: /Amostra real do estilo/ }).first();
  await amostra.waitFor();
  await amostra.scrollIntoViewIfNeeded(); // a amostra só carrega quando aparece na tela
  await esperar(async () => await amostra.evaluate((i) => i.complete && i.naturalWidth > 0), 90_000, "a amostra real do estilo carregar");
  await pagina.getByRole("button", { name: /Achado/ }).first().click().catch(() => {});
  await amostra.scrollIntoViewIfNeeded();
  await foto("achadinhos-estilos-com-amostra-real");
  const narracao = pagina.locator("#campo-narracao");
  if (await visivel(narracao)) await narracao.selectOption("sem");
  await pagina.getByRole("button", { name: "Ver a copy antes do vídeo" }).click();
  await pagina.getByRole("button", { name: /Usar a variação 2/ }).waitFor({ timeout: LENTO });
  // 1º: preço que não é o da oferta → a fábrica recusa e o erro aparece ao lado da prévia
  await pagina.getByRole("button", { name: "Editar o texto" }).click();
  const gancho = pagina.locator("article").first().locator("input").first();
  await gancho.fill("Achadinhos de cozinha por só R$ 99,90");
  await pagina.getByRole("button", { name: "Usar minha versão no vídeo" }).click();
  await pagina.getByText("Sua versão editada vai no vídeo.").waitFor();
  await esperar(
    async () =>
      (await visivel(pagina.getByText("A fábrica recusou a copy editada:"))) ||
      (await pagina.getByRole("button", { name: /^Criar/ }).isEnabled().catch(() => false)),
    90_000,
    "a estimativa conferir a copy",
  );
  if (!(await visivel(pagina.getByText("A fábrica recusou a copy editada:")))) {
    await pagina.getByRole("button", { name: /^Criar/ }).click();
    await esperar(async () => (await visivel(pagina.getByText("A fábrica recusou a copy editada:"))) || pagina.url().includes("/trabalho/"), 90_000, "a recusa da copy");
  }
  if (pagina.url().includes("/trabalho/")) throw new Error("a fábrica aceitou um preço diferente do da oferta");
  await pagina.getByText("A fábrica recusou a copy editada:").scrollIntoViewIfNeeded();
  await foto("achadinhos-copy-recusada-ao-lado-do-campo");
  // 2º: texto certo → chega ao trabalho
  await pagina.getByRole("button", { name: "Editar de novo" }).click();
  await gancho.fill("Três achadinhos que salvam a cozinha");
  await pagina.getByRole("button", { name: "Usar minha versão no vídeo" }).click();
  await esperar(async () => await pagina.getByRole("button", { name: /^Criar/ }).isEnabled().catch(() => false), 90_000, "o botão Criar liberar");
  await foto("achadinhos-copy-editada-pronta");
  await pagina.getByRole("button", { name: /^Criar/ }).click();
  await pagina.waitForURL(/\/trabalho\//, { timeout: LENTO });
  jobAchadinhos = pagina.url().split("/trabalho/")[1];
  await esperar(async () => await visivel(pagina.getByText("Três achadinhos que salvam a cozinha")), LENTO, "a copy editada aparecer no trabalho");
  await foto("trabalho-com-a-copy-editada");
  const aprovar = pagina.getByRole("button", { name: "Aprovar a copy" });
  if (await visivel(aprovar)) await aprovar.click();
  await esperar(
    async () =>
      (await visivel(pagina.locator("main header").getByText("Pronto", { exact: true }))) ||
      (await visivel(pagina.getByText("Deu erro"))),
    LENTO * 2,
    "o vídeo de achadinhos ficar pronto",
  );
  await foto("achadinhos-video-pronto");
});

// ------------------------------------------------------------------ 4. Redes: o que pode ser pedido

await bloco("redes", async () => {
  await pagina.goto(`${base}/#/redes`);
  await pagina.locator("#redes-projeto").selectOption(slug);
  await pagina.getByRole("heading", { name: "Vídeos prontos para pedir publicação" }).waitFor();
  await esperar(
    async () => (await visivel(pagina.getByRole("button", { name: /^Pedir em / }))) || (await visivel(pagina.getByText("Nenhum vídeo pronto"))),
    LENTO,
    "a lista de vídeos publicáveis",
  );
  // Vídeo simulado nunca fica liberado; o que não pode ser pedido mostra o motivo.
  const simulados = pagina.locator('section[aria-labelledby="tit-publicaveis"] li', { hasText: "Simulado" });
  for (let i = 0; i < (await simulados.count()); i++) {
    const b = simulados.nth(i).getByRole("button", { name: /^Pedir em / });
    if ((await b.count()) && (await b.first().isEnabled())) throw new Error("vídeo simulado ficou liberado para publicar");
  }
  await pagina.getByText(/Não dá:|não entregou vídeo|simulado/i).first().waitFor();
  // Vídeo de montagem com material próprio (não simulado) pode ser pedido: pedir e ver na fila.
  const liberado = pagina.getByRole("button", { name: /^Pedir em / }).and(pagina.locator(":enabled")).first();
  if (await visivel(liberado)) {
    await liberado.click();
    await pagina.getByRole("heading", { name: /Esperando você/ }).waitFor({ timeout: 60_000 });
  }
  await foto("redes-video-nao-publicavel-com-motivo");
});

// ------------------------------------------------------------------ 5. Lote com miniatura

await bloco("lote", async () => {
  const c = await postJson(`/api/projetos/${slug}/campanhas`, {
    oferta_id: ofertas[0].id,
    formato: "produto_narrado",
    contas: [conta.id],
    params: { narracao: "sem", aprovar_copy: false },
  });
  await postJson(`/api/campanhas/${c.id}/lotes`, { quantidade: 1, teto_usd: 0.5, confirmar: true, iniciar: true });
  await pagina.goto(`${base}/#/projeto/${slug}/campanhas`);
  await pagina.locator("li.panel > button[aria-expanded]").first().click();
  await pagina.locator("li >> button[aria-expanded]", { hasText: /vídeo/ }).first().click();
  const link = pagina.getByRole("link", { name: "Abrir o vídeo 1" });
  await link.waitFor({ timeout: LENTO });
  await esperar(async () => await link.locator("img").evaluate((i) => i.complete && i.naturalWidth > 0).catch(() => false), LENTO, "a miniatura do item carregar");
  await link.scrollIntoViewIfNeeded();
  await foto("lote-com-miniatura");
  await esperar(
    async () => (await visivel(pagina.getByText("Pronto", { exact: true }))) || (await visivel(pagina.getByText("Deu erro", { exact: true }))),
    LENTO * 2,
    "o vídeo do lote terminar",
  );
  await foto("lote-pronto-com-selo");
});

// ------------------------------------------------------------------ 6. Voz do personagem

await bloco("voz", async () => {
  if (!personagem) throw new Error("sem personagem");
  await pagina.goto(`${base}/#/projeto/${slug}/personagens/${personagem.id}`);
  await pagina.getByRole("heading", { name: "Voz", exact: true }).waitFor();
  await pagina.getByText("O jeito mais natural: você grava a fala").waitFor();
  await pagina.getByRole("tab", { name: "Enviar uma amostra de voz" }).click();
  await pagina.getByLabel("Arquivo de áudio").setInputFiles(join(midia, "fala.wav"));
  await pagina.getByText(/Ouça antes de enviar/).waitFor();
  await pagina.getByRole("button", { name: "Guardar como voz do personagem" }).click();
  await pagina.getByText("Voz guardada", { exact: true }).waitFor({ timeout: LENTO });
  await pagina.locator("#tit-voz").scrollIntoViewIfNeeded();
  await foto("voz-amostra-guardada");
  await pagina.getByRole("tab", { name: "Criar a voz por descrição" }).click();
  await pagina.getByPlaceholder(/mulher de 30 anos/).fill("mulher de 30 anos, voz quente e calma, sotaque paulista, gravação limpa");
  await pagina.getByRole("button", { name: "Ver o custo antes" }).click();
  await pagina.getByText(/^Criar a voz: cerca de/).waitFor({ timeout: LENTO });
  await foto("voz-estimativa-antes-de-criar");
  // Finalistas: criação pela placa de MENTIRA (provedor de teste), direto pela API.
  await postJson(`/api/personagens/${personagem.id}/voz/criar`, {
    descricao: "mulher de 30 anos, voz quente e calma",
    teto_placa_usd: 0.2,
    provedor: "simulado-placa-voz-desenho",
  });
  await esperar(async () => {
    const v = await api(`/api/personagens/${personagem.id}/voz`);
    return (v.finalistas ?? []).length > 1 || v.criacao?.estado === "falhou";
  }, LENTO * 2, "a voz de teste ficar pronta");
  await pagina.reload();
  await pagina.getByText("Finalistas: ouça e escolha").waitFor({ timeout: LENTO });
  await pagina.getByText("Finalistas: ouça e escolha").scrollIntoViewIfNeeded();
  await foto("voz-finalistas");
  await pagina.getByRole("button", { name: "Usar esta" }).first().click();
  await pagina.getByText("Pronto: esta é a voz do personagem agora.").waitFor();
  await pagina.getByRole("tab", { name: "Converter uma gravação para esta voz" }).click();
  await pagina.getByLabel("Arquivo de áudio").setInputFiles(join(midia, "fala.wav"));
  await pagina.getByRole("button", { name: "Conferir e ver o custo" }).click();
  await pagina.getByText(/^Converter esta gravação: cerca de/).waitFor({ timeout: LENTO });
  await foto("voz-converter-estimativa");
});

// ------------------------------------------------------------------ 7. Apresentador de IA com a gravação

await bloco("apresentador", async () => {
  await pagina.goto(`${base}/#/projeto/${slug}/novo?receita=apresentador_ia`);
  await pagina.getByRole("heading", { name: /Apresentador/ }).first().waitFor();
  await pagina.getByText(/ainda não foi provada na placa pelo motor/).waitFor();
  await pagina.getByText("Ainda não gravou? Pode criar sem a gravação:").waitFor();
  await foto("apresentador-formulario");
  // microfone de mentira do navegador
  await pagina.getByRole("button", { name: "Gravar pelo microfone" }).click();
  await pagina.getByRole("button", { name: /^Parar/ }).waitFor();
  await pagina.waitForTimeout(2500);
  await pagina.getByRole("button", { name: /^Parar/ }).click();
  await pagina.getByText(/Ouça antes de enviar \(gravacao\.wav\)/).waitFor({ timeout: 60_000 });
  await foto("apresentador-gravado-pelo-microfone");
  await pagina.getByRole("button", { name: "Descartar e gravar de novo" }).click();
  await pagina.getByLabel("Arquivo de áudio").setInputFiles(join(midia, "fala.wav"));
  await pagina.getByText(/Ouça antes de enviar/).waitFor();
  await pagina.getByRole("button", { name: "Enviar esta gravação" }).click();
  await esperar(
    async () => (await visivel(pagina.getByText("Gravação enviada"))) || (await visivel(pagina.getByText(/ainda não recebe a gravação pelo painel/))),
    90_000,
    "a resposta do envio da gravação",
  );
  await foto("apresentador-envio-da-gravacao");
});

// ------------------------------------------------------------------ 8. Refazer vídeo: fala nova

await bloco("fala-nova", async () => {
  const p = process.env.PROJETO_MODELAR ?? "bancada";
  await pagina.goto(`${base}/#/projeto/${p}/novo?receita=modelar`);
  await pagina.getByText("Fala nova", { exact: true }).waitFor({ timeout: LENTO });
  await pagina.getByText("Fala nova", { exact: true }).click();
  await pagina.getByLabel("Usar uma fala nova neste vídeo").check();
  await pagina.getByRole("radio", { name: /Digitar o texto/ }).click();
  await pagina.locator("#fala-texto").fill("Olha só esse achado da cozinha.");
  await pagina.getByText("Fala nova", { exact: true }).scrollIntoViewIfNeeded();
  await foto("modelar-fala-nova");
});

// ------------------------------------------------------------------ 9. Finalistas lado a lado

await bloco("finalistas", async () => {
  const marca = dadosTeste ? join(dadosTeste, "finalistas.txt") : "";
  if (!marca || !existsSync(marca)) throw new Error("sem trabalho de finalistas (rode com painel4_servidor.py)");
  const id = readFileSync(marca, "utf-8").trim();
  await pagina.goto(`${base}/#/trabalho/${id}`);
  await pagina.getByRole("heading", { name: /Finalistas de/ }).waitFor();
  await pagina.getByText("Em uso", { exact: true }).waitFor();
  await foto("finalistas-lado-a-lado");
  await pagina.getByRole("button", { name: "Usar esta" }).first().click();
  await pagina.getByText(/^Trocado\./).waitFor({ timeout: LENTO });
  await foto("finalista-trocada");
});

await navegador.close();
console.log("\nblocos:\n  " + blocos.join("\n  "));
if (errosDeTela.length) console.log("erros vistos na tela:\n  " + errosDeTela.join("\n  "));
if (falhas.length) {
  console.log("blocos que falharam:\n  " + falhas.join("\n  "));
  process.exit(1);
}
console.log(`passeio completo: ${slug}, ${passo} capturas`);
