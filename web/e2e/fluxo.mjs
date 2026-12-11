// Passeio pelo painel num navegador de verdade, clicando como o fundador clicaria.
//
// Usa o Edge já instalado no Windows (nada é baixado) e uma instalação da fábrica separada,
// só com modelos simulados: não gasta nada e não mexe nos dados reais.
//
//   node e2e/fluxo.mjs <endereço> <vídeo.mp4> <imagem.png> <pasta-das-fotos>
//
// Sai com código 0 se o fluxo inteiro passou. Cada passo deixa uma foto na pasta.

import { chromium } from "playwright-core";
import { mkdirSync } from "node:fs";
import { join } from "node:path";

const [base, video, imagem, fotos] = process.argv.slice(2);
if (!base || !video || !imagem || !fotos) {
  console.error("uso: node e2e/fluxo.mjs <endereço> <vídeo.mp4> <imagem.png> <pasta-das-fotos>");
  process.exit(2);
}
mkdirSync(fotos, { recursive: true });

const PROJETO = `Passeio ${String(Date.now()).slice(-6)}`; // nome novo a cada rodada
const LENTO = 180_000; // a máquina é lenta: cada etapa do motor abre um processo
const navegador = await chromium.launch({ channel: "msedge", headless: true });
const pagina = await navegador.newPage({ viewport: { width: 1366, height: 900 } });
pagina.setDefaultTimeout(30_000);

const errosDeTela = [];
pagina.on("pageerror", (e) => errosDeTela.push(`erro na página: ${e.message}`));
pagina.on("console", (m) => {
  if (m.type() === "error") errosDeTela.push(`console: ${m.text()}`);
});
pagina.on("response", (r) => {
  if (r.url().includes("/api/") && r.status() >= 500) errosDeTela.push(`${r.status()} em ${r.url()}`);
});

// O selo de estado do trabalho fica no cabeçalho da tela ("Pronto", "Deu erro"...).
const seloPronto = () => pagina.locator("main header").first().getByText("Pronto", { exact: true });

/** Aprova os quadros-chave conforme aparecem, até o trabalho ficar pronto. */
async function aprovarAteFicarPronto() {
  const fim = Date.now() + LENTO * 3;
  while (Date.now() < fim) {
    if (await seloPronto().isVisible()) return;
    if (await pagina.getByText("Deu erro").first().isVisible()) throw new Error("o trabalho deu erro");
    const todos = pagina.getByRole("button", { name: /Aprovar tod(os|as)/ });
    if ((await todos.isVisible()) && (await todos.isEnabled())) await todos.click().catch(() => {});
    await pagina.waitForTimeout(1500);
  }
  throw new Error("o trabalho não ficou pronto a tempo");
}

let passo = 0;
async function foto(nome) {
  passo += 1;
  const arquivo = join(fotos, `${String(passo).padStart(2, "0")}-${nome}.png`);
  await pagina.screenshot({ path: arquivo, fullPage: true });
  console.log(`ok  ${passo}. ${nome}`);
}

try {
  // 1. Projetos → novo projeto (o Início agora é a vitrine de formatos; a lista mora em #/projetos)
  await pagina.goto(`${base}/#/projetos`);
  await pagina.getByRole("heading", { name: "Projetos" }).waitFor();
  await pagina.getByRole("button", { name: "Novo projeto" }).click();
  await pagina.getByLabel("Nome").fill(PROJETO);
  await pagina.getByLabel(/Nicho/).fill("teste automático");
  await pagina.getByRole("button", { name: "Criar projeto" }).click();
  await pagina.getByRole("heading", { name: PROJETO }).waitFor();
  const urlProjeto = pagina.url();
  await foto("projeto-criado");

  // 2. Enviar vídeo de origem (direitos obrigatórios)
  await pagina.getByRole("link", { name: "Vídeos de origem" }).click();
  await pagina.getByRole("link", { name: "Enviar vídeo" }).click();
  await pagina.getByRole("heading", { name: "Enviar vídeo de origem" }).waitFor();
  await pagina.getByLabel("Arquivo de vídeo").setInputFiles(video);
  const enviar = pagina.getByRole("button", { name: "Enviar vídeo" });
  if (!(await enviar.isDisabled())) throw new Error("deixou enviar sem escolher os direitos de uso");
  await pagina.locator('input[name="direitos"][value="sintetico"]').check();
  await enviar.click();
  await pagina.getByRole("heading", { name: "Vídeo recebido" }).waitFor({ timeout: LENTO });
  await foto("video-recebido");
  await pagina.getByRole("button", { name: "Ver vídeos do projeto" }).click();

  // 3. Personagem
  await pagina.getByRole("link", { name: "Personagens" }).click();
  await pagina.getByRole("heading", { name: "Novo personagem" }).waitFor();
  await pagina.getByLabel("Nome").fill("Pablo");
  await pagina.getByLabel("Foto de frente").setInputFiles(imagem);
  await pagina.getByRole("button", { name: "Criar personagem" }).click();
  await pagina.getByText("1 imagem de referência").waitFor({ timeout: LENTO });
  await foto("personagem-criado");

  // 3b. Personagem criada pela fábrica (SPEC-004), só com simulados: bíblia com erro no
  //     campo certo → rostos → rosto-mestre de teste → ficha → aprovar a ficha.
  await pagina.getByRole("link", { name: "Criar do zero" }).click();
  await pagina.getByRole("heading", { name: "Personagem nova" }).waitFor();
  await pagina.getByLabel("Nome").fill("Lia de teste");
  await pagina.getByLabel("Aparência").fill("mulher de 28 anos, cabelo castanho ondulado, olhos castanhos");
  await pagina.getByLabel("Idade aparente").fill("19");
  await pagina.getByLabel("O que nunca muda").fill("olhos castanhos\npinta no queixo");
  await pagina.getByRole("button", { name: "Criar personagem" }).click();
  await pagina.locator("#erro-idade_aparente").waitFor(); // erro embaixo do campo da idade
  await foto("biblia-com-erro");
  // a recusa da bíblia (erro 400) era esperada: não conta como erro de tela
  for (let i = errosDeTela.length - 1; i >= 0; i--) if (/status of 400/.test(errosDeTela[i])) errosDeTela.splice(i, 1);
  await pagina.getByLabel("Idade aparente").fill("28");
  await pagina.getByText("Declaro que esta personagem não é uma pessoa real").click();
  await pagina.getByRole("button", { name: "Criar personagem" }).click();
  await pagina.getByRole("heading", { name: "Lia de teste" }).waitFor({ timeout: LENTO });
  await pagina.locator('input[name="qtd-rostos"][value="3"]').check({ force: true });
  if (!(await pagina.locator('input[name="prov-rostos"][value="openai-imagem"]').isDisabled())) {
    throw new Error("gerador pago sem chave deveria aparecer desligado");
  }
  await pagina.locator('input[name="prov-rostos"][value="simulado-rosto"]').check();
  await pagina.getByText("recalculando…").waitFor({ state: "hidden", timeout: LENTO });
  const custoRostos = await pagina.getByTestId("custo-total").innerText();
  if (!/simulação/.test(custoRostos)) throw new Error(`rostos simulados deveriam custar zero: ${custoRostos}`);
  await pagina.getByRole("button", { name: "Gerar 3 rostos" }).click();
  const usarMestre = pagina.getByRole("button", { name: "Usar como rosto-mestre de teste" });
  await usarMestre.nth(2).waitFor({ timeout: LENTO * 2 });
  await foto("rostos-candidatos");
  await usarMestre.first().click();
  await pagina.locator('input[name="prov-ficha"][value="simulado-identidade"]').check({ timeout: LENTO });
  await pagina.getByText("recalculando…").waitFor({ state: "hidden", timeout: LENTO });
  await foto("ficha-antes-de-montar");
  await pagina.getByRole("button", { name: "Montar a ficha" }).last().click();
  {
    // o conferente simulado reprova algumas: aprova a melhor de cada uma até a ficha terminar
    const fim = Date.now() + LENTO * 3;
    let fotoReprovada = false;
    while (!(await pagina.getByRole("heading", { name: "Aprovar a ficha" }).isVisible())) {
      if (Date.now() > fim) throw new Error("a ficha não terminou a tempo");
      if (await pagina.getByText("Deu erro").first().isVisible()) throw new Error("a ficha deu erro");
      const melhor = pagina.getByRole("button", { name: "Aprovar a melhor mesmo assim" }).first();
      if ((await melhor.isVisible()) && (await melhor.isEnabled())) {
        if (!fotoReprovada) await foto("ficha-reprovada-pelo-conferente");
        fotoReprovada = true;
        await melhor.click().catch(() => {});
      }
      await pagina.waitForTimeout(1500);
    }
  }
  await pagina.getByText(/Simulação/).first().waitFor();
  await foto("ficha-montada");
  await pagina.getByText("Fiz a busca reversa").click();
  await pagina.getByRole("button", { name: "Aprovar ficha" }).click();
  await pagina.getByText(/Ficha aprovada em/).first().waitFor({ timeout: LENTO });
  await foto("ficha-aprovada");
  await pagina.getByRole("link", { name: "‹ Personagens" }).click();
  await pagina.getByRole("heading", { name: "Novo personagem" }).waitFor();

  // 4. Biblioteca de referências: uma roupa
  await pagina.getByRole("link", { name: "Referências" }).click();
  await pagina.getByRole("heading", { name: "Nova referência" }).waitFor();
  await pagina.locator("#ref-tipo").selectOption("roupa");
  await pagina.locator("#ref-nome").fill("Jaqueta de teste");
  await pagina.locator("#ref-img").setInputFiles(imagem);
  await pagina.getByRole("button", { name: "Guardar referência" }).click();
  await pagina.getByText("Jaqueta de teste").first().waitFor({ timeout: LENTO });

  // 5. Novo trabalho: passo 1 (o que fazer) e passo 2 (formulário desenhado pela receita)
  await pagina.getByRole("link", { name: "Novo trabalho" }).click();
  await pagina.getByRole("heading", { name: "O que você quer fazer?" }).waitFor();
  await foto("passo1-o-que-fazer");
  await pagina.getByRole("button", { name: /Refazer um vídeo com o meu personagem/ }).click();
  await pagina.getByRole("heading", { name: "Custo estimado" }).waitFor();
  await pagina.locator("label", { hasText: "Pablo" }).first().click();
  await pagina.getByRole("button", { name: /Jaqueta de teste/ }).click();
  await pagina.locator("#campo-instrucao").fill("trocar o moletom pela roupa da referência");
  await pagina.locator("label", { hasText: "Manter só o movimento" }).click();
  await pagina.locator("label", { hasText: "Trocar um elemento" }).click();
  await pagina.getByRole("radio", { name: "2", exact: true }).click();
  // modelos pagos aparecem desligados ("Sem chave") nesta instalação de teste
  if (!(await pagina.locator('input[name="prov-provedor_quadro"][value="openai-quadro"]').isDisabled())) {
    throw new Error("modelo pago sem chave deveria aparecer desligado");
  }
  await pagina.locator('input[name="prov-provedor_quadro"][value="simulado-quadro"]').check();
  await pagina.locator('input[name="prov-provedor_video"][value="simulado-troca"]').check();
  await pagina.getByRole("button", { name: "Criar 2 versões" }).waitFor();
  await pagina.getByText("recalculando…").waitFor({ state: "hidden", timeout: LENTO });
  await foto("formulario-modelar");
  await pagina.getByRole("region", { name: "Custo estimado" }).screenshot({ path: join(fotos, "custo-estimado.png") });
  const custo = await pagina.getByTestId("custo-total").innerText();
  if (!/simulação/.test(custo)) throw new Error(`simulados deveriam custar zero, veio: ${custo}`);
  await pagina.getByRole("button", { name: "Criar 2 versões" }).click();
  await pagina.waitForURL(/#\/trabalho\/job_/);

  // 6. Portão: o vídeo só sai depois de aprovar o quadro-chave; as duas versões aparecem
  await pagina.getByRole("heading", { name: "Versões deste pedido" }).waitFor({ timeout: LENTO });
  const aprovarTodos = pagina.getByRole("button", { name: /Aprovar tod(os|as)/ });
  await aprovarTodos.waitFor({ timeout: LENTO });
  // comparação antes/depois do quadro: a barra anda pelo teclado
  const barra = pagina.getByRole("slider", { name: /mover a barra/ }).first();
  await barra.waitFor({ timeout: LENTO });
  const antes = Number(await barra.getAttribute("aria-valuenow"));
  await barra.focus();
  for (let i = 0; i < 5; i++) await pagina.keyboard.press("ArrowLeft");
  const depois = Number(await barra.getAttribute("aria-valuenow"));
  if (!(depois < antes)) throw new Error(`a barra não andou com a seta (${antes} → ${depois})`);
  await foto("quadro-antes-depois");
  // um quadro pelo botão da tomada, o resto pelo "Aprovar todos" (os quadros chegam aos poucos)
  await pagina.getByRole("button", { name: "Aprovar quadro" }).first().click();
  await aprovarAteFicarPronto();

  // 7. Resultado: selo vermelho de simulado, e o vídeo com a barra de antes e depois
  await pagina.getByText(/Simula/i).first().waitFor();
  await pagina.getByRole("slider", { name: /Vídeo: mover a barra/ }).waitFor();
  await pagina.getByRole("button", { name: "Tocar" }).click();
  await pagina.waitForTimeout(1200);
  await pagina.getByRole("button", { name: "Pausar" }).click();
  await foto("video-antes-depois");
  const cabecalho = await pagina.locator("main header").first().innerText();
  if (!/simula/i.test(cabecalho)) throw new Error("resultado simulado sem selo de simulação no cabeçalho");
  if (!/primeira/.test(await pagina.locator("body").innerText())) throw new Error("não mostra que é a primeira versão");

  // 8. Pedir uma correção numa tomada: a versão sobe
  await pagina.getByRole("button", { name: "Pedir correção" }).first().click();
  await pagina.getByLabel("O que corrigir").fill("corrija a mão direita");
  await foto("pedindo-correcao");
  await pagina.getByRole("button", { name: "Enviar correção" }).click();
  await pagina.getByText("1 correção(ões)").waitFor({ timeout: LENTO });
  await aprovarAteFicarPronto();
  await foto("versao-2");

  // 8b. Juiz automático (SPEC-008) com juiz simulado: o cartão da tomada mostra a nota do juiz
  await pagina.goto(urlProjeto);
  await pagina.getByRole("link", { name: "Novo trabalho" }).click();
  await pagina.getByRole("button", { name: /Refazer um vídeo com o meu personagem/ }).click();
  await pagina.getByRole("heading", { name: "Custo estimado" }).waitFor();
  await pagina.locator("label", { hasText: "Pablo" }).first().click();
  if (await pagina.locator('input[name="prov-provedor_juiz"]').count()) {
    throw new Error("o modelo do juiz por IA não deveria aparecer com juiz 'nenhum'");
  }
  await pagina.locator("#campo-juiz").selectOption("ia");
  await pagina.locator('input[name="prov-provedor_juiz"][value="simulado-juiz"]').check();
  await pagina.locator("#campo-max_tentativas").fill("2");
  await pagina.locator('input[name="prov-provedor_quadro"][value="simulado-quadro"]').check();
  await pagina.locator('input[name="prov-provedor_video"][value="simulado-troca"]').check();
  await pagina.getByText("recalculando…").waitFor({ state: "hidden", timeout: LENTO });
  await foto("formulario-juiz");
  if (!/simulação/.test(await pagina.getByTestId("custo-total").innerText())) {
    throw new Error("juiz simulado deveria custar zero");
  }
  await pagina.getByRole("button", { name: "Criar", exact: true }).click();
  await pagina.waitForURL(/#\/trabalho\/job_/);
  await pagina.getByTestId("juiz-do-quadro").first().waitFor({ timeout: LENTO * 2 });
  await pagina.getByText("Juiz simulado: ninguém olhou a imagem de verdade.").first().waitFor();
  await foto("juiz-no-quadro");

  // 9. Telas de acompanhamento
  await pagina.getByRole("link", { name: /Preciso de você/ }).click();
  await pagina.getByRole("heading", { name: "Preciso de você" }).waitFor();
  await foto("preciso-de-voce");
  await pagina.getByRole("link", { name: "O que falta" }).click();
  await pagina.getByRole("heading", { name: "O que falta" }).waitFor();
  await pagina.getByText("Esperando você").first().waitFor();
  await foto("o-que-falta");
  await pagina.getByRole("link", { name: "Catálogo de modelos" }).click();
  await pagina.getByText("Wan2.2").first().waitFor();
  await foto("catalogo");

  if (errosDeTela.length) throw new Error(`a tela registrou erros:\n  ${errosDeTela.join("\n  ")}`);
  console.log("PASSOU: fluxo completo pelo navegador");
} catch (erro) {
  await foto("FALHOU").catch(() => {});
  console.error(`FALHOU no passo ${passo + 1}: ${erro.message}`);
  if (errosDeTela.length) console.error(`erros de tela:\n  ${errosDeTela.join("\n  ")}`);
  process.exitCode = 1;
} finally {
  await navegador.close();
}
