// Fotos das telas principais do painel, só olhando (não clica em nada que crie, gaste ou apague).
//
//   node e2e/capturas.mjs <endereço> <pasta-das-fotos>
//
// Usa o Edge do Windows (nada é baixado). Tira cada tela em largura de computador e o Início
// também em largura de celular. Sai com código 1 se alguma tela teve erro de página.
import { chromium } from "playwright-core";
import { mkdirSync } from "node:fs";
import { join } from "node:path";

const [base, fotos] = process.argv.slice(2);
if (!base || !fotos) {
  console.error("uso: node e2e/capturas.mjs <endereço> <pasta-das-fotos>");
  process.exit(2);
}
mkdirSync(fotos, { recursive: true });

const navegador = await chromium.launch({ channel: "msedge", headless: true });
const pagina = await navegador.newPage({ viewport: { width: 1440, height: 900 } });
pagina.setDefaultTimeout(180_000);
const erros = [];
pagina.on("pageerror", (e) => erros.push(`erro na página: ${e.message}`));
pagina.on("response", (r) => {
  if (r.url().includes("/api/") && r.status() >= 500) erros.push(`${r.status()} em ${r.url()}`);
});

async function lerApi(caminho) {
  for (let i = 0; i < 4; i++) {
    try {
      return await (await fetch(`${base}${caminho}`)).json();
    } catch {
      await new Promise((r) => setTimeout(r, 5000));
    }
  }
  return [];
}

async function foto(nome, caminho, opcoes = {}) {
  // uma tela que falha não derruba as outras: o erro fica na lista e a próxima segue
  try {
    await fotoUma(nome, caminho, opcoes);
  } catch (e) {
    erros.push(`${nome}: ${String(e).split("\n")[0]}`);
    console.log(`ERRO ${nome}`);
  }
}

async function fotoUma(nome, caminho, { inteira = true, espera = 1500 } = {}) {
  await pagina.goto(`${base}/#${caminho}`);
  // vídeos continuam baixando: "rede parada" pode nunca chegar, então espera no máximo 8 s
  await pagina.waitForLoadState("networkidle", { timeout: 8000 }).catch(() => {});
  // a máquina é lenta: espera sumir o "Carregando…" (role=status) antes da foto
  await pagina
    .waitForFunction(() => !document.querySelector('[role="status"]'), null, { timeout: 120_000 })
    .catch(() => {});
  await pagina.waitForTimeout(espera);
  await pagina.screenshot({ path: join(fotos, `${nome}.png`), fullPage: inteira });
  console.log(`ok  ${nome}  (${caminho})`);
}

try {
  await foto("01-inicio", "/");
  await foto("02-criar", "/criar");
  await foto("03-criar-modelar-escolher-projeto", "/criar?formato=especialista");
  await foto("04-formatos", "/formatos");
  await foto("05-projetos", "/projetos");
  await foto("06-biblioteca", "/biblioteca", { espera: 20000 });
  await foto("07-producao", "/producao", { inteira: false });
  await foto("08-catalogo", "/catalogo");
  await foto("09-preciso-de-voce", "/preciso-de-voce");
  await foto("10-o-que-falta", "/o-que-falta");
  await foto("10b-mercado", "/mercado", { inteira: false, espera: 4000 });
  await foto("10c-redes", "/redes", { espera: 4000 });

  // um projeto e um trabalho de verdade, se existirem
  const projetos = await lerApi("/api/projetos");
  if (projetos.length > 0) {
    const slug = projetos[0].slug;
    await foto("11-projeto-trabalhos", `/projeto/${slug}/trabalhos`, { espera: 5000 });
    await foto("11b-projeto-ofertas", `/projeto/${slug}/ofertas`, { espera: 5000 });
    await foto("11c-projeto-contas", `/projeto/${slug}/contas`, { espera: 5000 });
    await foto("11d-projeto-campanhas", `/projeto/${slug}/campanhas`, { espera: 5000 });
    await foto("12-projeto-personagens", `/projeto/${slug}/personagens`);
    await foto("13-projeto-novo-trabalho", `/projeto/${slug}/novo`);
    await foto("14-projeto-novo-modelar", `/projeto/${slug}/novo?receita=modelar`);
    await foto("15-projeto-padroes", `/projeto/${slug}/padroes`);
  }
  const trabalhos = await lerApi("/api/trabalhos?limite=5");
  const comVideo = trabalhos.find((t) => t.videos && (t.videos.som || t.videos.montar)) ?? trabalhos[0];
  if (comVideo) await foto("16-trabalho", `/trabalho/${comVideo.id}`, { inteira: false, espera: 5000 });

  await pagina.setViewportSize({ width: 390, height: 844 });
  await foto("17-inicio-celular", "/", { inteira: false });
  await pagina.getByRole("button", { name: "Abrir o menu" }).click();
  await pagina.waitForTimeout(400);
  await pagina.screenshot({ path: join(fotos, "18-menu-celular.png") });
  console.log("ok  18-menu-celular");
} catch (e) {
  erros.push(String(e));
} finally {
  await navegador.close();
}
if (erros.length) {
  console.error(erros.join("\n"));
  process.exit(1);
}
