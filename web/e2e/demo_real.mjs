// Passeio de demonstração NOS DADOS REAIS (só lê e navega: não cria, não apaga, não aprova,
// não gasta, não publica). Percorre o que o dono mostra na reunião: Início, Mercado, o projeto
// de demonstração (ofertas, campanhas, lotes, vídeos prontos, tocar um vídeo), Biblioteca,
// Redes, Produção, "Preciso de você" e "O que falta". Tira uma captura de cada tela e procura
// sinais de defeito no texto (erro, jargão, "undefined", "NaN"...).
//
//   node e2e/demo_real.mjs <endereço> <pasta-das-capturas> [<slug-do-projeto>]
//
// Ex.: node e2e/demo_real.mjs http://127.0.0.1:8600 ../capturas casa-e-cozinha

import { chromium } from "playwright-core";
import { mkdirSync } from "node:fs";
import { join } from "node:path";

const [base, fotos, slug = "casa-e-cozinha"] = process.argv.slice(2);
if (!base || !fotos) {
  console.error("uso: node e2e/demo_real.mjs <endereço> <pasta-das-capturas> [<slug-do-projeto>]");
  process.exit(2);
}
mkdirSync(fotos, { recursive: true });

async function api(caminho) {
  const r = await fetch(`${base}${caminho}`);
  if (!r.ok) throw new Error(`GET ${caminho}: ${r.status}`);
  return r.json();
}

const navegador = await chromium.launch({ channel: "msedge", headless: true });
const contexto = await navegador.newContext({ viewport: { width: 1440, height: 1000 } });
const pagina = await contexto.newPage();
pagina.setDefaultTimeout(60_000);
const problemas = [];
// Só leitura: qualquer pedido que mude algo é barrado aqui (o passeio não pode mexer nos dados).
await pagina.route("**/api/**", (rota) => {
  const metodo = rota.request().method();
  if (metodo === "GET" || metodo === "HEAD") return rota.continue();
  problemas.push(`o passeio tentou ${metodo} ${rota.request().url()} (barrado: passeio só lê)`);
  return rota.abort();
});
pagina.on("pageerror", (e) => problemas.push(`erro na página: ${e.message}`));
pagina.on("response", (r) => {
  if (r.url().includes("/api/") && r.status() >= 400) problemas.push(`${r.status()} em ${r.url()}`);
});

const SUSPEITOS = [/\bundefined\b/, /\bNaN\b/, /\[object Object\]/, /Traceback/, /\bnull\b/, /campe[aã]o/i,
  /capability/i, /Internal Server Error/i, /Not Found/];
let passo = 0;
async function foto(nome) {
  passo += 1;
  await pagina.waitForTimeout(1500);
  const arq = join(fotos, `${String(passo).padStart(2, "0")}-${nome}.png`);
  await pagina.screenshot({ path: arq, fullPage: true });
  const texto = await pagina.locator("main").innerText().catch(() => "");
  const achados = SUSPEITOS.filter((r) => r.test(texto)).map((r) => String(r));
  const alertas = await pagina.locator('[role="alert"]').allInnerTexts().catch(() => []);
  console.log(`ok  ${passo}. ${nome}${achados.length ? `  SUSPEITO: ${achados.join(", ")}` : ""}`);
  for (const a of alertas) console.log(`      alerta na tela: ${a.replace(/\s+/g, " ").slice(0, 200)}`);
}
async function ir(rota, nome) {
  await pagina.goto(`${base}/#${rota}`);
  await pagina.waitForLoadState("networkidle").catch(() => {});
  // Telas que montam dados devagar (o ranking do Mercado leva alguns segundos).
  await pagina
    .waitForFunction(() => !/Montando o ranking|Carregando/.test(document.body.innerText), null, { timeout: 45_000 })
    .catch(() => {});
  await foto(nome);
}

await ir("/", "inicio");
await ir("/mercado", "mercado");
await ir("/projetos", "projetos");
await ir(`/projeto/${slug}`, "projeto-trabalhos");
await ir(`/projeto/${slug}/ofertas`, "projeto-ofertas");
await ir(`/projeto/${slug}/campanhas`, "projeto-campanhas");

// Abre cada campanha e o lote mais novo dela (só abrir: nada é pedido).
const campanhas = await api(`/api/projetos/${slug}/campanhas`);
for (const [i, c] of campanhas.entries()) {
  await pagina.goto(`${base}/#/projeto/${slug}/campanhas`);
  await pagina.getByText(c.nome, { exact: true }).first().click();
  const lotes = await api(`/api/campanhas/${c.id}/lotes`);
  const confirmado = lotes.find((l) => l.estado !== "cancelado");
  if (confirmado) {
    // A linha do lote (não o cabeçalho da campanha, que tem "Qualidade:").
    const linha = pagina
      .locator('button[aria-expanded="false"]', { hasText: `${confirmado.quantidade} vídeo` })
      .filter({ hasNotText: /Qualidade:/ });
    await linha.first().click();
    await pagina.locator('img[src*="/miniatura"], img[src*="/api/artefatos"]').first().waitFor({ timeout: 30_000 }).catch(() => {});
  }
  await foto(`campanha-${i + 1}-lote`);
}

// Um vídeo pronto: a página do trabalho e o vídeo tocando.
const lotes = await api(`/api/projetos/${slug}/lotes`);
let jobPronto = null;
for (const l of lotes) {
  const lote = await api(`/api/lotes/${l.id}`);
  const item = (lote.itens ?? []).find((it) => it.estado === "pronto");
  if (item) {
    jobPronto = item.job_id;
    break;
  }
}
if (jobPronto) {
  await ir(`/trabalho/${jobPronto}`, "video-pronto");
  const video = pagina.locator("video").first();
  if (await video.count()) {
    await video.scrollIntoViewIfNeeded();
    const tocou = await video.evaluate(async (v) => {
      v.muted = true;
      try {
        await v.play();
      } catch {
        return false;
      }
      await new Promise((r) => setTimeout(r, 3000));
      return v.currentTime > 0.5 && !v.paused;
    });
    console.log(tocou ? "      o vídeo tocou" : "      O VÍDEO NÃO TOCOU");
    if (!tocou) problemas.push("o vídeo pronto não tocou no navegador");
    await video.screenshot({ path: join(fotos, `${String(passo).padStart(2, "0")}-video-tocando.png`) });
  } else problemas.push("a página do vídeo pronto não tem player de vídeo");
} else problemas.push("nenhum vídeo pronto no projeto");

await ir("/biblioteca", "biblioteca-personagens");
await ir("/redes", "redes");
await ir("/producao", "producao-gastos");
await ir("/formatos", "formatos");
await ir("/preciso-de-voce", "preciso-de-voce");
await ir("/o-que-falta", "o-que-falta");

await navegador.close();
if (problemas.length) {
  console.log(`\nPROBLEMAS (${problemas.length}):`);
  for (const p of problemas) console.log(`  - ${p}`);
  process.exit(1);
}
console.log("\nPasseio sem problemas técnicos (olhe as capturas mesmo assim).");
