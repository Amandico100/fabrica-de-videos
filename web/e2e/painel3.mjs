// Passeio da terceira rodada do painel: máquina de vendas clicada de ponta a ponta.
//
//   node e2e/painel3.mjs <endereço> <pasta-das-imagens> <pasta-das-fotos>
//
// <pasta-das-imagens> precisa ter produto.png, produto2.png e produto3.png (imagens de teste).
// Rode contra uma fábrica SEPARADA (FABRICA_DATA_DIR temporário, chaves vazias,
// FABRICA_SPEND_CAP_USD=0): só provedor simulado, nada pago, nada publicado.
//
// Roteiro: projeto → oferta com foto → conta → campanha → lote com teto → acompanhar →
// variação → pasta pronta; formulário de loja (oferta, estilo, prévia da copy); trabalho com a
// copy no portão (editar e aprovar); registrar publicação colando o link; Redes; Mercado;
// Formatos (estratégia).

import { chromium } from "playwright-core";
import { mkdirSync } from "node:fs";
import { join } from "node:path";

const [base, imagens, fotos] = process.argv.slice(2);
if (!base || !imagens || !fotos) {
  console.error("uso: node e2e/painel3.mjs <endereço> <pasta-das-imagens> <pasta-das-fotos>");
  process.exit(2);
}
mkdirSync(fotos, { recursive: true });
const SO = process.env.SO ? new Set(process.env.SO.split(",")) : null; // rodar só alguns blocos
const PROJETO = `Loja ${String(Date.now()).slice(-6)}`;
const LENTO = 240_000;
const navegador = await chromium.launch({ channel: "msedge", headless: true });
const pagina = await navegador.newPage({ viewport: { width: 1440, height: 950 } });
pagina.setDefaultTimeout(40_000);
pagina.on("dialog", (d) => void d.accept());

const errosDeTela = [];
pagina.on("pageerror", (e) => errosDeTela.push(`erro na página: ${e.message}`));
pagina.on("response", (r) => {
  if (r.url().includes("/api/") && r.status() >= 500) errosDeTela.push(`${r.status()} em ${r.url()}`);
});

let passo = 0;
async function foto(nome) {
  passo += 1;
  const arquivo = join(fotos, `${String(passo).padStart(2, "0")}-${nome}.png`);
  await pagina.screenshot({ path: arquivo, fullPage: true });
  console.log(`ok  ${passo}. ${nome}`);
}

/** Espera até `cond()` dar verdadeiro, recarregando nada (a tela atualiza sozinha). */
async function esperar(cond, ms, oque) {
  const fim = Date.now() + ms;
  while (Date.now() < fim) {
    if (await cond()) return;
    await pagina.waitForTimeout(2000);
  }
  throw new Error(`não aconteceu a tempo: ${oque}`);
}

const falhas = [];
async function bloco(nome, fn) {
  if (SO && !SO.has(nome)) return;
  try {
    await fn();
  } catch (e) {
    falhas.push(`${nome}: ${e.message}`);
    console.log(`FALHOU ${nome}: ${e.message}`);
    await pagina.screenshot({ path: join(fotos, `FALHA-${nome}.png`), fullPage: true }).catch(() => {});
  }
}

let urlProjeto = process.env.PROJETO_URL ?? "";
let slug = urlProjeto.split("/projeto/")[1]?.split("/")[0] ?? "";
let jobDoLote = "";

await bloco("projeto", async () => {
  await pagina.goto(`${base}/#/projetos`);
  await pagina.getByRole("button", { name: "Novo projeto" }).click();
  await pagina.getByLabel("Nome").fill(PROJETO);
  await pagina.getByLabel(/Nicho/).fill("casa e cozinha");
  await pagina.getByRole("button", { name: "Criar projeto" }).click();
  await pagina.getByRole("heading", { name: PROJETO }).waitFor();
  urlProjeto = pagina.url().replace(/\/(trabalhos)?$/, "");
  slug = urlProjeto.split("/projeto/")[1].split("/")[0];
  await foto("projeto-criado");
});

await bloco("oferta", async () => {
  const produtos = [
    ["Mini processador elétrico", "29,90", "produto.png"],
    ["Escorredor dobrável", "39,90", "produto2.png"],
    ["Organizador de gaveta", "24,90", "produto3.png"],
  ];
  for (const [i, [nome, preco, img]] of produtos.entries()) {
    await pagina.goto(`${base}/#/projeto/${slug}/ofertas`);
    if (i > 0) await pagina.getByRole("button", { name: "Nova oferta" }).click();
    await pagina.locator("#of-nome").fill(nome);
    await pagina.locator("#of-preco").fill(preco);
    await pagina.locator("#of-pode").fill("Pica legumes em segundos\nCabe na gaveta");
    await pagina.locator('form[aria-label="Nova oferta"] button[type="submit"]').click();
    const cartao = pagina.locator("li", { has: pagina.getByRole("heading", { name: nome }) });
    await cartao.waitFor();
    await cartao.getByRole("button", { name: "Adicionar foto ou vídeo do produto" }).click();
    await cartao.getByLabel("Foto ou vídeo do produto").setInputFiles(join(imagens, img));
    await cartao.locator('input[type="radio"][value="proprio"]').check();
    await cartao.locator('form[aria-label="Adicionar material"] button[type="submit"]').click();
    await cartao.getByRole("list", { name: "Material real" }).waitFor();
  }
  await foto("ofertas-com-foto");
});

await bloco("conta", async () => {
  await pagina.goto(`${base}/#/projeto/${slug}/contas`);
  const novo = pagina.getByRole("button", { name: /Nova conta|Cadastrar conta/ });
  if (await novo.isVisible().catch(() => false)) await novo.click();
  await pagina.locator("#ct-rede").selectOption("tiktok");
  await pagina.locator("#ct-arroba").fill("@achadosteste");
  await pagina.locator("#ct-arroba").press("Enter");
  await pagina.getByText("@achadosteste").first().waitFor();
  await foto("conta-cadastrada");
});

await bloco("campanha", async () => {
  await pagina.goto(`${base}/#/projeto/${slug}/campanhas`);
  await pagina.getByRole("button", { name: /Nova campanha|Criar a primeira campanha/ }).first().click();
  await pagina.locator("#cp-oferta").selectOption({ label: "Mini processador elétrico" });
  await pagina.locator("#cp-formato").selectOption("produto_narrado");
  await pagina.getByRole("checkbox", { name: /@achadosteste/ }).check();
  await pagina.getByRole("button", { name: "Criar campanha" }).click();
  await pagina.getByRole("heading", { name: "Pedir vídeos" }).waitFor();
  await foto("campanha-criada");
  // estratégia de venda da campanha
  await pagina.getByText("Estratégia de venda").first().click();
  await foto("campanha-estrategia");
});

await bloco("lote", async () => {
  if (!(await pagina.getByRole("heading", { name: "Pedir vídeos" }).isVisible().catch(() => false))) {
    await pagina.goto(`${base}/#/projeto/${slug}/campanhas`);
    await pagina.locator("li.panel button[aria-expanded]").first().click();
  }
  const form = pagina.locator('form[aria-label="Pedir lote"]');
  await form.locator('input[type="number"]').fill("1");
  await form.getByRole("button", { name: "Ver o custo antes de começar" }).click();
  const teto = form.getByLabel(/Teto do lote/);
  await teto.waitFor();
  await foto("lote-rascunho-com-teto");
  // sem teto o botão fica travado
  await teto.fill("");
  if (await form.getByRole("button", { name: /^Começar/ }).isEnabled()) throw new Error("deixou confirmar sem teto");
  await teto.fill("0,50");
  await form.getByRole("button", { name: /^Começar/ }).click();
  await pagina.getByText(/Gasto pago do lote/).waitFor();
  await foto("lote-confirmado");
  // pausar e retomar
  const pausar = pagina.getByRole("button", { name: "Pausar" });
  if (await pausar.isVisible().catch(() => false)) {
    await pausar.click();
    await pagina.getByRole("button", { name: "Retomar" }).waitFor();
    await foto("lote-pausado");
    await pagina.getByRole("button", { name: "Retomar" }).click();
    await pagina.getByRole("button", { name: "Pausar" }).waitFor();
  }
  // mudar o teto
  await pagina.getByRole("button", { name: "Mudar o teto" }).click();
  await pagina.getByLabel("Novo teto do lote (US$)").fill("0,80");
  await pagina.getByRole("button", { name: "Salvar teto" }).click();
  await pagina.getByText(/Teto mudado/).first().waitFor();
  // acompanhar: o vídeo para na copy (portão) ou fica pronto
  await esperar(
    async () =>
      (await pagina.getByText("Esperando você", { exact: true }).first().isVisible().catch(() => false)) ||
      (await pagina.getByText("Pronto", { exact: true }).first().isVisible().catch(() => false)) ||
      (await pagina.getByText("Deu erro", { exact: true }).first().isVisible().catch(() => false)),
    LENTO,
    "o vídeo do lote andar",
  );
  await foto("lote-acompanhando");
  const link = pagina.getByRole("link", { name: "Abrir o vídeo 1" });
  jobDoLote = (await link.getAttribute("href")).split("/trabalho/")[1];
});

await bloco("copy", async () => {
  if (!jobDoLote) throw new Error("sem vídeo do lote");
  await pagina.goto(`${base}/#/trabalho/${jobDoLote}`);
  await pagina.getByRole("heading", { name: "Copy: leia antes de aprovar" }).waitFor({ timeout: LENTO });
  await foto("copy-no-portao");
  await pagina.getByRole("button", { name: "Editar o texto" }).click();
  const gancho = pagina.locator("article").first().locator("input").first();
  await gancho.fill("Esse mini processador custa só R$ 29,90");
  await foto("copy-editando");
  await pagina.getByRole("button", { name: "Salvar minha versão" }).click();
  await esperar(
    async () => (await pagina.getByRole("button", { name: "Aprovar a copy" }).isVisible().catch(() => false)) &&
      (await pagina.getByText("Esse mini processador custa só R$ 29,90").first().isVisible().catch(() => false)),
    LENTO,
    "a copy editada voltar para aprovar",
  );
  await foto("copy-editada");
  await pagina.getByRole("button", { name: "Aprovar a copy" }).click();
  await esperar(
    async () => (await pagina.locator("main header").first().getByText("Pronto", { exact: true }).isVisible().catch(() => false)) ||
      (await pagina.getByText("Deu erro").first().isVisible().catch(() => false)),
    LENTO * 2,
    "o vídeo ficar pronto",
  );
  await foto("video-do-lote");
  if (await pagina.getByText("Deu erro").first().isVisible()) throw new Error("o vídeo do lote deu erro");
});

await bloco("variacao", async () => {
  await pagina.goto(`${base}/#/projeto/${slug}/campanhas`);
  await pagina.locator("li.panel > button[aria-expanded]").first().click();
  await pagina.locator("li >> button[aria-expanded]", { hasText: /vídeo/ }).first().click();
  const pedir = pagina.getByRole("button", { name: /Pedir variação/ });
  await pedir.waitFor({ timeout: LENTO });
  await pedir.click();
  await pagina.getByText(/variação do 1/).first().waitFor();
  await foto("variacao-pedida");
  await pagina.getByRole("button", { name: "Montar pasta pronta" }).click();
  await pagina.getByText(/Pasta pronta:/).waitFor();
  await foto("pasta-pronta");
});

await bloco("publicacao", async () => {
  if (!jobDoLote) throw new Error("sem vídeo do lote");
  await pagina.goto(`${base}/#/trabalho/${jobDoLote}`);
  await pagina.getByRole("heading", { name: "Onde este vídeo foi postado" }).waitFor();
  await pagina.getByRole("button", { name: "Colei o link" }).click();
  await pagina.getByLabel("Conta").selectOption({ label: "@achadosteste (TikTok)" });
  await pagina.getByLabel("Link do vídeo postado").fill("https://www.tiktok.com/@achadosteste/video/7400000000000000001");
  await pagina.getByLabel(/Ler os números agora/).uncheck();
  await pagina.getByRole("button", { name: "Registrar link" }).click();
  await pagina.getByText("Link registrado.").waitFor();
  await pagina.getByRole("button", { name: "Digitar números" }).click();
  await pagina.getByLabel("Visualizações").fill("12500");
  await pagina.getByLabel("Curtidas").fill("830");
  await pagina.getByRole("button", { name: "Salvar números" }).click();
  await pagina.getByText("Números anotados.").waitFor();
  await foto("publicacao-registrada");
  // pedir publicação de vídeo simulado: o botão fica travado (nunca publica teste)
  if (await pagina.getByRole("button", { name: "Pedir publicação" }).isEnabled()) {
    console.log("aviso: vídeo não é simulado; não cliquei em pedir publicação");
  }
});

await bloco("formulario-loja", async () => {
  await pagina.goto(`${base}/#/projeto/${slug}/novo?receita=achadinhos`);
  await pagina.getByRole("heading", { name: /Achadinhos/ }).first().waitFor();
  for (const n of ["Mini processador elétrico", "Escorredor dobrável", "Organizador de gaveta"]) {
    await pagina.getByRole("button", { name: n }).click();
  }
  await pagina.getByRole("button", { name: /Achadinho/ }).first().click();
  await foto("form-achadinhos-ofertas-estilo");
  await pagina.getByRole("button", { name: "Ver a copy antes do vídeo" }).click();
  await pagina.getByRole("button", { name: /Usar a variação 2/ }).waitFor({ timeout: LENTO });
  await pagina.getByRole("button", { name: /Usar a variação 2/ }).click();
  await foto("form-achadinhos-previa-copy");
});

await bloco("redes", async () => {
  await pagina.goto(`${base}/#/redes`);
  await pagina.locator("#redes-projeto").selectOption(slug);
  await pagina.getByText("@achadosteste").first().waitFor();
  await pagina.getByRole("button", { name: /Ver os vídeos desta conta/ }).first().click();
  await pagina.waitForTimeout(1500);
  await foto("redes");
});

await bloco("mercado", async () => {
  await pagina.goto(`${base}/#/mercado`);
  await pagina.getByRole("heading", { name: "Mercado" }).waitFor();
  await pagina.waitForTimeout(4000);
  await foto("mercado");
});

await bloco("formato", async () => {
  await pagina.goto(`${base}/#/formatos`);
  await pagina.getByRole("link", { name: "Ver a estratégia de venda" }).first().click();
  await pagina.getByRole("heading", { name: "Estratégia de venda" }).waitFor();
  await foto("formato-estrategia");
});

await bloco("modelar", async () => {
  // Projeto que já tem vídeo de origem e personagem (PROJETO_MODELAR, padrão "bancada").
  const p = process.env.PROJETO_MODELAR ?? "bancada";
  await pagina.goto(`${base}/#/projeto/${p}/novo?receita=modelar`);
  await pagina.getByRole("heading", { name: "Custo na placa alugada" }).waitFor({ timeout: LENTO });
  await pagina.waitForTimeout(3000);
  await foto("modelar-placa-niveis");
});

await navegador.close();
if (errosDeTela.length) console.log("erros vistos na tela:\n  " + errosDeTela.join("\n  "));
if (falhas.length) {
  console.log("blocos que falharam:\n  " + falhas.join("\n  "));
  process.exit(1);
}
console.log(`passeio completo: ${slug}`);
