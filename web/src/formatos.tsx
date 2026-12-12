// Formatos de vídeo (os "aplicativos" do dono: PLANO-MAQUINA-DE-VENDAS, seção 6.1).
//
// Cada formato aponta para uma receita do motor (GET /api/receitas). Formato sem receita no
// motor, ou cuja receita a API não devolveu, aparece "em construção" e não pode ser iniciado:
// a tela nunca promete o que o motor não faz.
import type { ReactNode } from "react";
import type { FormatoApi, PreviaFormato, Receita } from "./api";

export interface Formato {
  id: string;
  titulo: string;
  /** O que sai, em uma frase, do ponto de vista de quem vende. */
  frase: string;
  /** Receita do motor; null = ainda não existe. */
  receita: string | null;
  /** "formato" = vídeo novo; "ferramenta" = trabalho em cima de um vídeo pronto. */
  tipo: "formato" | "ferramenta";
  desenho: () => ReactNode;
}

const traco = {
  fill: "none",
  stroke: "currentColor",
  strokeWidth: 3,
  strokeLinecap: "round" as const,
  strokeLinejoin: "round" as const,
};

function Quadro({ children }: { children: ReactNode }) {
  return (
    <svg viewBox="0 0 120 160" aria-hidden="true" className="h-full w-full">
      {children}
    </svg>
  );
}

export const FORMATOS: Formato[] = [
  {
    id: "modelar",
    titulo: "Modelar um vídeo",
    frase: "Pega um vídeo que já vende e refaz com o seu influencer: outra pessoa, roupa e cenário, mesma atuação.",
    receita: "modelar",
    tipo: "formato",
    desenho: () => (
      <Quadro>
        <g {...traco} className="text-faint" strokeDasharray="5 6">
          <circle cx="40" cy="58" r="14" />
          <path d="M16 112c3-20 12-30 24-30s21 10 24 30" />
        </g>
        <g {...traco} className="text-accent-strong">
          <circle cx="80" cy="62" r="14" />
          <path d="M56 116c3-20 12-30 24-30s21 10 24 30" />
        </g>
        <path {...traco} className="text-accent" d="M52 30h18m-6-6 6 6-6 6" />
      </Quadro>
    ),
  },
  {
    id: "criar",
    titulo: "Criar do zero",
    frase: "Escreve o roteiro, faz as cenas com o mesmo personagem, narra e monta.",
    receita: "criar",
    tipo: "formato",
    desenho: () => (
      <Quadro>
        <g {...traco} className="text-faint">
          <rect x="26" y="34" width="56" height="78" rx="6" />
          <path d="M38 54h32M38 68h32M38 82h20" />
        </g>
        <g {...traco} className="text-accent-strong">
          <path d="M88 40v20M78 50h20" />
          <path d="M82 92v10M77 97h10" />
        </g>
      </Quadro>
    ),
  },
  {
    id: "narrar",
    titulo: "Produto com narração",
    frase: "Sua filmagem do produto ganha voz de IA, legenda e acabamento de vídeo curto.",
    receita: "narrar",
    tipo: "formato",
    desenho: () => (
      <Quadro>
        <g {...traco} className="text-faint">
          <path d="M30 70l26-12 26 12v34l-26 12-26-12z" />
          <path d="M30 70l26 12 26-12M56 82v34" />
        </g>
        <g {...traco} className="text-accent-strong">
          <path d="M88 52c5 5 5 13 0 18M95 45c9 9 9 23 0 32" />
        </g>
      </Quadro>
    ),
  },
  {
    id: "manequim",
    titulo: "Manequim",
    frase: "A roupa vestida num manequim, girando, com texto e música. Bom para moda.",
    receita: null,
    tipo: "formato",
    desenho: () => (
      <Quadro>
        <g {...traco} className="text-faint">
          <circle cx="60" cy="36" r="8" />
          <path d="M48 52h24l6 22-6 30H48l-6-30z" />
          <path d="M60 104v24M46 132h28" />
        </g>
      </Quadro>
    ),
  },
  {
    id: "produto-na-mao",
    titulo: "Produto na mão",
    frase: "Mãos mostrando e usando o produto de perto, com a chamada para comprar.",
    receita: null,
    tipo: "formato",
    desenho: () => (
      <Quadro>
        <g {...traco} className="text-faint">
          <rect x="48" y="36" width="24" height="48" rx="5" />
          <path d="M54 36v-8h12v8" />
          <path d="M34 120V96c0-6 6-10 12-8l8 4h22c6 0 8 8 2 10l-14 4" />
        </g>
      </Quadro>
    ),
  },
  {
    id: "achadinhos",
    titulo: "Achadinhos",
    frase: "Várias coisinhas úteis em sequência rápida, no estilo das lojas da Shopee.",
    receita: null,
    tipo: "formato",
    desenho: () => (
      <Quadro>
        <g {...traco} className="text-faint">
          <rect x="22" y="36" width="34" height="34" rx="6" />
          <circle cx="83" cy="53" r="16" />
          <path d="M24 110h32l-4 16H28zM40 110v-10" />
          <rect x="68" y="92" width="30" height="34" rx="4" />
        </g>
      </Quadro>
    ),
  },
  {
    id: "ugc",
    titulo: "Cliente falando (UGC)",
    frase: "Uma pessoa comum contando que usou e gostou, filmado como selfie.",
    receita: null,
    tipo: "formato",
    desenho: () => (
      <Quadro>
        <g {...traco} className="text-faint">
          <rect x="34" y="26" width="52" height="96" rx="9" />
          <circle cx="60" cy="62" r="11" />
          <path d="M44 106c3-12 9-18 16-18s13 6 16 18" />
        </g>
      </Quadro>
    ),
  },
  // ---- ferramentas: trabalham em cima de um vídeo que já existe
  {
    id: "legendar",
    titulo: "Legendar",
    frase: "Legendas curtas no estilo Reels e TikTok. Grátis.",
    receita: "legendar",
    tipo: "ferramenta",
    desenho: () => (
      <Quadro>
        <g {...traco} className="text-faint">
          <rect x="20" y="30" width="80" height="100" rx="8" />
        </g>
        <g {...traco} className="text-accent-strong">
          <path d="M34 100h52M42 112h36" />
        </g>
      </Quadro>
    ),
  },
  {
    id: "acabar",
    titulo: "Acabamento",
    frase: "Jogo de câmeras, legendas e som no volume das redes.",
    receita: "acabar",
    tipo: "ferramenta",
    desenho: () => (
      <Quadro>
        <g {...traco} className="text-faint">
          <rect x="20" y="30" width="80" height="100" rx="8" />
        </g>
        <g {...traco} className="text-accent-strong">
          <rect x="38" y="52" width="44" height="56" rx="4" />
        </g>
      </Quadro>
    ),
  },
  {
    id: "dublar",
    titulo: "Dublar",
    frase: "O mesmo vídeo em outro idioma, com voz de IA (a boca não acompanha).",
    receita: "dublar",
    tipo: "ferramenta",
    desenho: () => (
      <Quadro>
        <g {...traco} className="text-faint">
          <path d="M22 44h44v28H40l-10 9v-9h-8z" />
        </g>
        <g {...traco} className="text-accent-strong">
          <path d="M98 82H54v28h26l10 9v-9h8z" />
        </g>
      </Quadro>
    ),
  },
  {
    id: "traduzir",
    titulo: "Traduzir legenda",
    frase: "Legenda traduzida para outro idioma, queimada no vídeo.",
    receita: "traduzir",
    tipo: "ferramenta",
    desenho: () => (
      <Quadro>
        <g {...traco} className="text-faint">
          <path d="M26 90l14-40 14 40M31 76h18" />
        </g>
        <g {...traco} className="text-accent-strong">
          <path d="M70 56h28M84 50v6M92 56c-2 16-10 26-22 32M76 68c4 8 12 16 22 20" />
        </g>
      </Quadro>
    ),
  },
];

// Desenhos extras para os cartões que só existem na lista do motor (GET /api/formatos).
const DESENHO_EXTRA: Record<string, () => ReactNode> = {
  roupa_dobrada: () => (
    <Quadro>
      <g {...traco} className="text-faint">
        <path d="M26 96h68v22H26z" />
        <path d="M26 96l10-16h48l10 16M46 80l14 10 14-10" />
      </g>
    </Quadro>
  ),
  carrossel: () => (
    <Quadro>
      <g {...traco} className="text-faint">
        <rect x="36" y="38" width="48" height="66" rx="5" />
        <path d="M28 46v52M92 46v52" />
        <path d="M50 122h4M58 122h4M66 122h4" />
      </g>
    </Quadro>
  ),
  receita_curta: () => (
    <Quadro>
      <g {...traco} className="text-faint">
        <path d="M22 86h60c0 14-12 24-30 24S22 100 22 86z" />
        <path d="M82 90h22M40 72c0-6 6-6 6-12M54 72c0-6 6-6 6-12" />
      </g>
    </Quadro>
  ),
  mascote: () => (
    <Quadro>
      <g {...traco} className="text-faint">
        <circle cx="60" cy="84" r="24" />
        <path d="M40 66l-6-20 18 10M80 66l6-20-18 10" />
        <path d="M52 82h0M68 82h0M56 94q4 4 8 0" />
      </g>
    </Quadro>
  ),
};

// Formato do motor → desenho local (mesmo desenho quando o formato é o mesmo).
const MESMO_DESENHO: Record<string, string> = {
  especialista: "modelar",
  produto_narrado: "narrar",
  produto_na_mao: "produto-na-mao",
  apresentador_ia: "ugc",
};

function desenhoDe(id: string): () => ReactNode {
  const local = FORMATOS.find((f) => f.id === (MESMO_DESENHO[id] ?? id));
  return local?.desenho ?? DESENHO_EXTRA[id] ?? (() => <Quadro>{null}</Quadro>);
}

export interface FormatoComSituacao extends Formato {
  receitaApi: Receita | null;
  /** Pode ser iniciado agora pelo painel. */
  pronto: boolean;
  /** Etiqueta quando não pode ser iniciado ("Em construção"). */
  etiqueta: string;
  /** Por que ainda não existe, nas palavras do motor. */
  bloqueio?: string | null;
  /** Faixa de custo do motor (com o símbolo de medido/calculado/estimado). */
  custo?: string;
  /** O que o dono precisa ter em mãos. */
  pede?: string[];
  /** Prévia de verdade (dados/previas_formatos), com etiqueta honesta. */
  previa?: PreviaFormato;
  /** Cartão que veio do motor (GET /api/formatos): tem página de detalhe e estratégia. */
  doMotor?: boolean;
  /** Formato de blocos: o cartão leva direto para a tela própria (criar por blocos). */
  para?: string;
  blocos?: boolean;
}

/** Tela de criar por blocos (com o formato já escolhido, se houver). */
export function caminhoBlocos(formato: string | null | undefined, slug?: string | null): string {
  const base = formato ? `/blocos/${encodeURIComponent(formato)}` : "/blocos";
  return slug ? `${base}?projeto=${encodeURIComponent(slug)}` : base;
}

/** Desenho dos formatos de blocos: uma tira de blocos de tamanhos diferentes. */
export function desenhoBlocos(): ReactNode {
  return (
    <Quadro>
      <g {...traco} className="text-faint">
        <rect x="16" y="54" width="26" height="52" rx="4" />
        <rect x="78" y="54" width="26" height="52" rx="4" />
      </g>
      <g {...traco} className="text-accent-strong">
        <rect x="47" y="54" width="26" height="52" rx="4" />
        <path d="M52 70h16M52 80h10" />
      </g>
    </Quadro>
  );
}

/**
 * O motor às vezes diz "congelado até…" ou "depende da prova P2 (…)". Para o dono: só "em
 * construção" e, quando houver, do que depende em palavras simples.
 */
export function bloqueioSimples(texto: string | null | undefined): string | null {
  if (!texto) return null;
  if (/congelad/i.test(texto)) return null;
  const prova = texto.match(/prova\s+P\d+\s*\(([^)]+)\)/i);
  if (prova) return `falta passar no teste: ${prova[1]}`;
  return texto
    .replace(/\s*\(prova\s+P\d+\)/gi, "")
    .replace(/^depende d[aoe]s?\s+/i, "depende de ");
}

function comReceita(receitas: Receita[] | null, id: string | null): Receita | null {
  if (!id) return null;
  return receitas?.find((x) => x.id === id && x.campos.length > 0) ?? null;
}

/**
 * Junta os formatos com o que o motor diz. Com GET /api/formatos (SPEC-020), os cartões vêm
 * do motor (situação, bloqueio e custo); sem ela, usa a lista local. Nos dois casos, só pode
 * ser iniciado o formato cuja receita a API devolve com formulário.
 */
export function situarFormatos(receitas: Receita[] | null, doMotor?: FormatoApi[] | null): FormatoComSituacao[] {
  const local = (f: Formato): FormatoComSituacao => {
    const r = comReceita(receitas, f.receita);
    return { ...f, receitaApi: r, pronto: r != null, etiqueta: "Em construção" };
  };
  if (!doMotor || doMotor.length === 0) return FORMATOS.map(local);

  const domotor: FormatoComSituacao[] = [...doMotor]
    .sort((a, b) => a.ordem - b.ordem)
    .map((m): FormatoComSituacao => {
      if (m.familia === "blocos") {
        // Formato de blocos: não usa o formulário genérico da receita; tem tela própria.
        const pronto = m.situacao === "pronto";
        return {
          id: m.id,
          titulo: m.nome,
          frase: m.descricao,
          receita: m.receita,
          tipo: "formato",
          desenho: desenhoBlocos,
          receitaApi: null,
          pronto,
          etiqueta: "Em construção",
          bloqueio: bloqueioSimples(m.bloqueio),
          custo: m.custo?.texto,
          pede: m.pede_do_dono,
          para: pronto ? caminhoBlocos(m.formato_blocos) : undefined,
          blocos: true,
        };
      }
      const r = m.situacao === "pronto" ? comReceita(receitas, m.receita) : null;
      return {
        id: m.id,
        titulo: m.id === "especialista" ? "Modelar um especialista" : m.nome,
        frase: m.descricao,
        receita: m.receita,
        tipo: "formato",
        desenho: desenhoDe(m.id),
        receitaApi: r,
        pronto: r != null,
        etiqueta: m.situacao === "pronto" ? "Pronto no motor, sem tela ainda" : "Em construção",
        bloqueio: bloqueioSimples(m.bloqueio),
        custo: m.custo?.texto,
        pede: m.pede_do_dono,
        doMotor: true,
      };
    });
  // "Criar do zero" e as ferramentas não são cartões do motor: vêm da lista local.
  const extras = FORMATOS.filter((f) => f.id === "criar" || f.tipo === "ferramenta").map(local);
  const narrar = FORMATOS.find((f) => f.id === "narrar");
  const narrarFerramenta = narrar
    ? [local({ ...narrar, titulo: "Narrar", frase: "Voz de IA num vídeo seu, com legenda e acabamento.", tipo: "ferramenta" })]
    : [];
  return [...domotor, ...extras, ...narrarFerramenta];
}

/** Caminho para começar um formato num projeto (aba "Novo trabalho" já com a receita escolhida). */
export function caminhoCriar(slug: string, receita: string): string {
  return `/projeto/${encodeURIComponent(slug)}/novo?receita=${encodeURIComponent(receita)}`;
}

/** Carrega as receitas e, se a rota existir, os formatos do motor (falha nela não é erro). */
export async function carregarFormatos(api: {
  receitas: () => Promise<Receita[]>;
  formatos: () => Promise<FormatoApi[]>;
  previasFormatos: () => Promise<Record<string, PreviaFormato>>;
}): Promise<FormatoComSituacao[]> {
  const [receitas, doMotor, previas] = await Promise.all([
    api.receitas(),
    api.formatos().catch(() => null),
    api.previasFormatos().catch(() => ({}) as Record<string, PreviaFormato>),
  ]);
  return situarFormatos(receitas, doMotor).map((f) => (previas[f.id] ? { ...f, previa: previas[f.id] } : f));
}
