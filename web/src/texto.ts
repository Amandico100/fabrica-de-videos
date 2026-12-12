// Rótulos em português simples e formatação de números. Nada de regra de negócio aqui:
// só tradução do que a API devolve para palavras que o fundador entende.

export const ROTULO_ESTADO: Record<string, string> = {
  pendente: "Na fila",
  rodando: "Fazendo agora",
  concluido: "Pronto",
  falhou: "Deu erro",
  desatualizado: "Vai refazer",
  aguardando: "Esperando sua aprovação",
  parado: "Parado no teto de gasto",
};

export function rotuloEstado(estado: string): string {
  return ROTULO_ESTADO[estado] ?? estado;
}

export const ROTULO_EVIDENCIA: Record<string, string> = {
  montagem: "Montagem",
  simulado: "Simulado",
  externo: "Externo",
  generativo: "Gerado por IA",
  nenhuma: "Sem resultado",
};

export const EXPLICA_EVIDENCIA: Record<string, string> = {
  montagem: "Só cortes e colagens, sem IA.",
  simulado: "Resultado de teste, sem IA. Não é um vídeo de verdade.",
  externo: "Contém arquivo feito fora da fábrica e enviado pronto.",
  generativo: "Um modelo de IA de verdade participou (imagem, vídeo, voz, texto ou transcrição).",
  nenhuma: "Esta tentativa não produziu resultado.",
};

export const ROTULO_CAPACIDADE: Record<string, string> = {
  "media.cut": "Recorte de tomada",
  "media.frame": "Captura de quadro",
  "image.keyframe": "Quadro-chave",
  "image.generate": "Gerar imagem",
  "video.replace_character": "Troca do personagem no vídeo",
  "compose.concat": "Montagem",
  "compose.compare": "Comparação lado a lado",
  "media.conform": "Ajuste de som e duração",
  "audio.transcribe": "Transcrição",
  "compose.captions": "Legendas",
  "compose.multicam": "Jogo de câmeras",
  "audio.master": "Acabamento de som",
  "collect.list": "Coleta: listar vídeos de um perfil",
  "collect.download": "Coleta: baixar o vídeo de exemplo",
  "image.edit": "Edição de imagem",
  "image.framing": "Medir enquadramento",
  "audio.speech": "Voz gerada",
  "audio.music": "Música gerada",
  "audio.sfx": "Sons de corte gerados",
  "compose.voice": "Pôr a voz no vídeo",
  "text.translate": "Tradução",
  "text.script": "Roteiro",
  "judge.vision": "Juiz automático",
  "compose.dub": "Encaixe da dublagem",
  "image.edit_identity": "Imagem da mesma pessoa",
  "image.face_similarity": "Conferir o rosto",
  "video.burned_text": "Achar legenda no vídeo",
  "image.face_crop": "Recorte do rosto",
  "compose.stills": "Vídeo com imagens paradas",
  "video.animate_base": "Animar a imagem-base",
  "media.mirror": "Espelhar",
  "text.mentions": "Nomes, @ e preços do original",
  "text.copy": "Copy (texto de venda)",
  "compose.product": "Montagem do produto",
  "image.set_identity": "Conferir a ficha inteira",
  "audio.voice_design": "Criar a voz pela descrição",
  "audio.voice_convert": "Troca de voz (timbre)",
  "video.redub": "Fala nova no vídeo",
  "video.talking_head": "Vídeo do apresentador falando",
};

export function rotuloCapacidade(cap: string): string {
  return ROTULO_CAPACIDADE[cap] ?? cap;
}

export const ROTULO_ESTADO_CATALOGO: Record<string, string> = {
  campeao: "Padrão",
  candidato: "Em teste",
  bancada: "Só teste",
  aposentado: "Aposentado",
};

export const EXPLICA_ESTADO_CATALOGO: Record<string, string> = {
  campeao: "usado por padrão",
  candidato: "em teste, só roda quando escolhido",
  bancada: "ferramenta de teste, nunca vai para produção",
  aposentado: "mantido só para refazer trabalhos antigos",
};

export const DIREITOS: { valor: string; rotulo: string; explica: string }[] = [
  { valor: "proprio", rotulo: "Próprio", explica: "Gravado ou criado por mim." },
  {
    valor: "licenciado",
    rotulo: "Licenciado",
    explica: "De banco de imagens ou com autorização por escrito.",
  },
  { valor: "sintetico", rotulo: "Sintético", explica: "Gerado por IA aqui na fábrica." },
  {
    valor: "referencia",
    rotulo: "Referência",
    explica: "Vídeo de outra pessoa, só para estudo. Não publicar o resultado direto.",
  },
];

export function rotuloDireitos(valor: string): string {
  return DIREITOS.find((d) => d.valor === valor)?.rotulo ?? valor;
}

/** Nome amigável da etapa a partir da chave da tarefa (ex.: "t003/quadro-chave"). */
export function rotuloEtapa(chave: string): string {
  const nome = chave.split("/")[1] ?? chave;
  if (chave.startsWith("final/")) {
    return (
      {
        original: "Original montado",
        montar: "Vídeo novo montado",
        comparar: "Comparação lado a lado",
        transcrever: "Transcrição",
        legendar: "Legendas",
        cameras: "Jogo de câmeras",
        som: "Acabamento de som",
        "montar-cenas": "Montagem das cenas",
        voz: "Voz no vídeo",
        loja: "Vídeo do produto",
      }[nome] ?? nome
    );
  }
  return (
    {
      recortar: "Recorte",
      quadro0: "Quadro original",
      "quadro-chave": "Quadro-chave",
      transformar: "Vídeo novo",
      ajustar: "Som e duração do original",
      "conferir-rosto": "Juiz do rosto",
      "conferir-ia": "Juiz por IA",
      escrever: "Roteiro",
      imagem: /^cena\d+$/.test(chave.split("/")[0] ?? "")
        ? `Imagem da ${(chave.split("/")[0] ?? "").replace("cena", "cena ")}`
        : "Imagem",
      falar: "Voz",
      traduzir: "Tradução",
      encaixar: "Encaixe da voz",
    }[nome] ?? nome
  );
}

export function nomeEtapa(chave: string): string {
  return chave.split("/")[1] ?? chave;
}

export const EXPLICA_QUADRO_CHAVE =
  "Quadro-chave é a primeira imagem da tomada já com o nosso personagem. É barato de fazer e serve para conferir antes de gastar com o vídeo.";

// ------------------------------------------------------------------ números

const fmtBrl = new Intl.NumberFormat("pt-BR", { style: "currency", currency: "BRL" });
const fmtUsd = new Intl.NumberFormat("pt-BR", {
  style: "currency",
  currency: "USD",
  currencyDisplay: "code",
});

export function brl(valor: number | null | undefined): string {
  if (valor == null) return "—";
  // Centavos de fração aparecem quando o custo é bem pequeno.
  if (valor > 0 && valor < 0.01) return "menos de R$ 0,01";
  return fmtBrl.format(valor);
}

export function usd(valor: number | null | undefined): string {
  if (valor == null) return "—";
  return fmtUsd.format(valor).replace("USD", "US$");
}

export function duracao(segundos: number | null | undefined): string {
  if (segundos == null) return "—";
  if (segundos < 1) return segundos === 0 ? "0 s" : "menos de 1 s";
  if (segundos < 60) return `${Math.round(segundos)} s`;
  const min = Math.floor(segundos / 60);
  const s = Math.round(segundos % 60);
  if (min < 60) return s ? `${min} min ${s} s` : `${min} min`;
  const h = Math.floor(min / 60);
  return `${h} h ${min % 60} min`;
}

/** Tempo no formato de relógio de vídeo: 0:07.5 */
export function relogio(segundos: number): string {
  const min = Math.floor(segundos / 60);
  const s = segundos - min * 60;
  const sTxt = s.toFixed(1).replace(".", ",");
  return `${min}:${s < 10 ? "0" : ""}${sTxt}`;
}

const fmtData = new Intl.DateTimeFormat("pt-BR", {
  day: "2-digit",
  month: "short",
  hour: "2-digit",
  minute: "2-digit",
});

export function data(iso: string): string {
  const d = new Date(iso);
  return Number.isNaN(d.getTime()) ? iso : fmtData.format(d);
}

export function descreverCusto(custo: Record<string, unknown> | undefined): string {
  if (!custo) return "—";
  const tipo = String(custo.tipo ?? "");
  const tipos: Record<string, string> = {
    "cpu-local": "Grátis (nesta máquina)",
    ficticio: "Fictício (teste)",
    "cota-gratuita": "Cota gratuita",
    externo: "Fora da fábrica",
    pago: "Pago por uso",
  };
  const partes = [tipos[tipo] ?? tipo];
  const porSeg = custo.usd_por_segundo;
  const porImg = custo.usd_por_imagem;
  if (typeof porSeg === "number" && porSeg > 0) partes.push(`${usd(porSeg)} por segundo`);
  if (typeof porImg === "number" && porImg > 0) partes.push(`${usd(porImg)} por imagem`);
  // Tabelas de preço mais detalhadas (provedores pagos): mostra o que houver de "usd_por_...".
  for (const [chave, valor] of Object.entries(custo)) {
    if (chave === "usd_por_segundo" || chave === "usd_por_imagem") continue;
    if (chave.startsWith("usd_por_") && typeof valor === "number" && valor > 0) {
      partes.push(`${usd(valor)} ${chave.slice(4).replace(/_/g, " ")}`);
    }
  }
  return partes.filter(Boolean).join(", ");
}

/** Preço em uma linha curta, para a escolha de modelo. */
export function precoResumido(custo: Record<string, unknown> | undefined): string {
  if (!custo) return "—";
  const tipo = String(custo.tipo ?? "");
  if (tipo === "cpu-local") return "grátis, nesta máquina";
  if (tipo === "ficticio") return "fictício (teste)";
  if (tipo === "cota-gratuita") return "cota gratuita";
  if (tipo === "externo") return "feito fora da fábrica";
  if (custo.usd_por_m_tokens_imagem_saida != null) return "pago, pela quantidade de imagem (veja a estimativa)";
  const precos = Object.entries(custo).filter(
    ([k, v]) => k.startsWith("usd_por_") && typeof v === "number" && v > 0 && !k.includes("tokens"),
  ) as [string, number][];
  if (precos.length === 0) return tipo === "pago" ? "pago por uso" : tipo;
  const [chave, valor] = precos.sort((a, b) => a[1] - b[1])[0] ?? ["", 0];
  const unidade = chave
    .slice("usd_por_".length)
    .replace(/_(\d+k|\d+p)$/i, "")
    .replace(/_/g, " ")
    .replace("segundo cobrado", "segundo")
    .replace(/^m /, "milhão de ")
    .replace(/^mil /, "mil ");
  return `${precos.length > 1 ? "a partir de " : ""}${usd(valor)} por ${unidade}`;
}

export const ROTULO_RECEITA: Record<string, string> = {
  modelar: "Refazer vídeo",
  acabar: "Acabamento",
  legendar: "Legendas",
  narrar: "Narração",
  traduzir: "Legenda traduzida",
  rostos: "Rostos da personagem",
  ficha: "Ficha da personagem",
  criar: "Vídeo do zero",
  dublar: "Dublagem",
  produto_narrado: "Produto narrado",
  achadinhos: "Achadinhos",
  copy_loja: "Copy de venda",
  apresentador_ia: "Apresentador de IA",
  "voz-personagem": "Voz do personagem",
  "voz-da-gravacao": "Gravação na voz do personagem",
};

export const IDIOMAS: { valor: string; rotulo: string }[] = [
  { valor: "pt", rotulo: "Português" },
  { valor: "en", rotulo: "Inglês" },
  { valor: "es", rotulo: "Espanhol" },
  { valor: "fr", rotulo: "Francês" },
  { valor: "it", rotulo: "Italiano" },
  { valor: "de", rotulo: "Alemão" },
];

export const ROTULO_TIPO_REFERENCIA: Record<string, string> = {
  roupa: "Roupas",
  cenario: "Cenários",
  objeto: "Objetos",
  produto: "Produtos",
  outro: "Outros",
};

export function ehSimulado(id: string, provedor?: string): boolean {
  return id.startsWith("simulado") || provedor === "simulado";
}

// ------------------------------------------------------------------ coleta (SPEC-010)

export const ROTULO_SELO: Record<string, string> = {
  estourou: "Estourou",
  acima_do_normal: "Acima do normal",
  normal: "Normal",
};

export const ROTULO_SITUACAO_PERFIL: Record<string, string> = {
  novo: "Ainda não recolhido",
  coletando: "Recolhendo agora…",
  pronto: "Pronto",
  erro: "Deu erro",
};

export const ROTULO_PLATAFORMA: Record<string, string> = {
  youtube: "YouTube",
  tiktok: "TikTok",
  instagram: "Instagram",
  outro: "Outro site",
};

/** Nome da rede a partir da plataforma informada ou do endereço do vídeo. */
export function nomeDaRede(link?: string | null, plataforma?: string | null): string {
  if (plataforma && ROTULO_PLATAFORMA[plataforma]) return ROTULO_PLATAFORMA[plataforma]!;
  const l = (link ?? "").toLowerCase();
  if (l.includes("tiktok.")) return "TikTok";
  if (l.includes("youtube.") || l.includes("youtu.be")) return "YouTube";
  if (l.includes("instagram.")) return "Instagram";
  if (l.includes("kwai")) return "Kwai";
  if (l.includes("facebook.")) return "Facebook";
  return "Vídeo";
}

/** "@perfil" a partir de um endereço de perfil (tiktok.com/@perfil, youtube.com/@canal). */
function arrobaDoEndereco(url: string): string {
  const m = url.match(/\/@([\w.-]+)/);
  if (m) return `@${m[1]}`;
  try {
    return new URL(url).hostname.replace(/^www\./, "");
  } catch {
    return "o perfil";
  }
}

/**
 * Motivo do mercado sem endereço cru: "58× a mediana de https://www.tiktok.com/@x" vira
 * "58× a mediana de @x"; números longos ficam com até 1 casa ("58,1×").
 */
export function limparMotivo(texto: string | null | undefined): string {
  if (!texto) return "";
  return texto
    .replace(/https?:\/\/[^\s;,)]+/g, (url) => arrobaDoEndereco(url))
    .replace(/(\d+)\.(\d+)×/g, (_m, a: string, b: string) => `${a},${b.slice(0, 1)}×`)
    .replace(/(\d+),0×/g, "$1×");
}

/**
 * Texto do motor com a palavra técnica "referência" (material de terceiros) trocada por
 * linguagem simples, antes de mostrar ao dono.
 */
export function semJargao(texto: string | null | undefined): string {
  if (!texto) return "";
  return texto
    .replace(/\s*\((?:vídeo )?marcad[oa] como ['"“]?referência['"”]?\)/gi, "")
    .replace(/marcad([oa]) como ['"“]?referência['"”]?/gi, "marcad$1 como material de outra pessoa")
    .replace(/\(direitos: referência\)/gi, "")
    .replace(/vídeo de referência/gi, "vídeo de exemplo")
    .replace(/\breferência\b/gi, "material de outra pessoa");
}

/** Primeira letra maiúscula, o resto como veio ("beleza e cuidados com a pele"). */
export function primeiraMaiuscula(texto: string): string {
  return texto ? texto.charAt(0).toUpperCase() + texto.slice(1) : texto;
}

const fmtInteiro = new Intl.NumberFormat("pt-BR");

/** Métrica pública: número ou "não informado" (nunca zero no lugar de desconhecido). */
export function metrica(valor: number | null | undefined): string {
  return valor == null ? "não informado" : fmtInteiro.format(valor);
}

const fmtDia = new Intl.DateTimeFormat("pt-BR", { day: "2-digit", month: "short", year: "numeric" });

export function dia(iso: string | null | undefined): string {
  if (!iso) return "não informado";
  const d = new Date(iso);
  return Number.isNaN(d.getTime()) ? iso : fmtDia.format(d);
}

// ------------------------------------------------------------------ IA, selo e custo (parecer 2026-12-10)

/** Aviso fixo junto de vídeo/quadro feito com IA (SPECs 005, 007, 015). */
export const AVISO_SELO_IA =
  "Feito com IA. Ao publicar, marque o selo de IA da rede (YouTube: 'conteúdo alterado ou sintético'; TikTok: 'gerado por IA'; Instagram/Facebook: 'Info de IA'). Só use vídeo de quem autorizou. A marca de origem das imagens não sobrevive à montagem: o selo é com você.";

/** Linha de aviso antes de criar, por receita (texto, não trava). */
export const AVISO_ANTES_DE_CRIAR: Record<string, string> = {
  modelar:
    "Você confirma que tem autorização de quem aparece no vídeo de origem para trocar a pessoa, a roupa ou o cenário (ou que o vídeo é de banco com licença que permite isso), e que o personagem não é uma pessoa real sem autorização dela. Publique com o selo de IA.",
  dublar:
    "Você confirma que tem autorização por escrito de quem aparece no vídeo de origem para fazê-lo falar outro idioma com voz gerada por IA. Publique com o selo de IA.",
  narrar:
    "Você confirma que tem autorização de quem aparece no vídeo de origem para pôr uma voz gerada por IA sobre ele. Publique com o selo de IA.",
  criar:
    "Personagem gerado por IA: publique com o selo de IA da rede. O rosto-mestre não pode ser foto de pessoa real sem autorização dela.",
};

export const AVISO_SEM_VIDEO_IA =
  "Sem modelo de vídeo configurado: hoje sai só a primeira imagem de cada tomada (quadro-chave). O vídeo aparece como simulação.";

export type BaseCusto = "calculado" | "tabela" | "estimado" | "gratis" | "ficticio" | "";

/** De onde veio o custo de uma tentativa, a partir de `cost_basis.tipo` (texto livre do provedor). */
export function baseDoCusto(base: Record<string, unknown> | undefined, ficticio = false): BaseCusto {
  if (ficticio) return "ficticio";
  const tipo = String(base?.tipo ?? "").toLowerCase();
  if (!tipo) return "";
  if (tipo === "cpu-local" || tipo === "cota-gratuita" || tipo === "sem chamada") return "gratis";
  if (tipo.includes("tabela") || tipo.includes("preço fixo")) return "tabela";
  if (tipo.includes("calculado") || tipo.includes("usage") || tipo.includes("real")) return "calculado";
  if (tipo.includes("estimado")) return "estimado";
  return "";
}

export const ROTULO_BASE_CUSTO: Record<BaseCusto, string> = {
  calculado: "calculado pelo uso (conferir no extrato)",
  tabela: "pela tabela de preço (conferir no extrato)",
  estimado: "estimado",
  gratis: "grátis",
  ficticio: "fictício (teste)",
  "": "",
};
