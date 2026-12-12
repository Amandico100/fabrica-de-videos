import { api, type BaseCusto, type ItemCusto, type TabelaCustos } from "../api";
import { Cabecalho } from "../componentes";
import { Carregando, Erro, useCarregar } from "../ui";

/** Ícone da barra lateral (moeda). */
export const IconeCustos = ({ tamanho = 20 }: { tamanho?: number }) => (
  <svg
    width={tamanho}
    height={tamanho}
    viewBox="0 0 24 24"
    fill="none"
    stroke="currentColor"
    strokeWidth={1.75}
    strokeLinecap="round"
    strokeLinejoin="round"
    aria-hidden="true"
  >
    <circle cx="12" cy="12" r="8.5" />
    <path d="M14.8 9.2c-.5-.9-1.6-1.4-2.8-1.4-1.6 0-2.8.8-2.8 2s1.2 1.7 2.8 2.1 2.8.9 2.8 2.1-1.2 2.1-2.8 2.1c-1.3 0-2.4-.6-2.9-1.5M12 6.2v1.6M12 16.2v1.6" />
  </svg>
);

const NIVEIS = [
  { id: "rascunho", nome: "Rascunho" },
  { id: "padrao", nome: "Padrão" },
  { id: "maximo", nome: "Máximo" },
] as const;

const SELO: Record<BaseCusto, { rotulo: string; cor: string; explica: string }> = {
  medido: {
    rotulo: "medido",
    cor: "bg-emerald-400/10 text-emerald-200 ring-emerald-400/40",
    explica: "Mediana do que a fábrica já cobrou de verdade.",
  },
  calculado: {
    rotulo: "calculado",
    cor: "bg-sky-400/10 text-sky-200 ring-sky-400/40",
    explica: "Conta feita antes de gerar: tabela de preço ou tempo de placa medido × preço da hora.",
  },
  estimado: {
    rotulo: "estimado",
    cor: "bg-amber-400/10 text-amber-200 ring-amber-400/40",
    explica: "A parte principal do tempo ainda é palpite.",
  },
  nao_medido: {
    rotulo: "ainda não medido",
    cor: "bg-white/[0.06] text-slate-300 ring-white/15",
    explica: "Sem dado e sem tabela: nenhum número inventado.",
  },
};

function reais(v: number): string {
  return v.toLocaleString("pt-BR", { style: "currency", currency: "BRL" });
}

function dolares(v: number): string {
  const casas = v > 0 && v < 0.1 ? 3 : 2;
  return `US$ ${v.toLocaleString("pt-BR", { minimumFractionDigits: casas, maximumFractionDigits: casas })}`;
}

function Selo({ base }: { base: BaseCusto }) {
  const s = SELO[base];
  return (
    <span
      title={s.explica}
      className={`inline-flex rounded-full px-2 py-0.5 text-[0.72rem] font-semibold ring-1 ring-inset ${s.cor}`}
    >
      {s.rotulo}
    </span>
  );
}

function Celula({ item }: { item: ItemCusto | undefined }) {
  if (!item) return <span className="text-faint">—</span>;
  if (item.tipico_brl == null || item.tipico_usd == null) {
    return (
      <div className="space-y-1">
        <div className="text-[0.95rem] text-muted">ainda não medido</div>
        <Selo base="nao_medido" />
      </div>
    );
  }
  const reserva = item.pior_caso_brl != null && item.pior_caso_brl > item.tipico_brl + 0.004;
  return (
    <div className="space-y-1" title={item.observacao}>
      <div className="flex items-baseline gap-2">
        <span className="font-display text-[1.25rem] font-semibold leading-none tabular">{reais(item.tipico_brl)}</span>
        <span className="text-[0.78rem] text-faint tabular">{dolares(item.tipico_usd)}</span>
      </div>
      <div className="flex flex-wrap items-center gap-1.5">
        <Selo base={item.base} />
        {item.amostras > 0 && (
          <span className="text-[0.75rem] text-muted tabular">
            {item.amostras} {item.amostras === 1 ? "medição" : "medições"}
          </span>
        )}
      </div>
      {reserva && item.pior_caso_brl != null && (
        <div className="text-[0.75rem] text-faint tabular">reserva de segurança: até {reais(item.pior_caso_brl)}</div>
      )}
    </div>
  );
}

interface Linha {
  id: string;
  o_que: string;
  porNivel: Partial<Record<string, ItemCusto>>;
  unico?: ItemCusto;
}

function linhas(itens: ItemCusto[]): Linha[] {
  const mapa = new Map<string, Linha>();
  for (const i of itens) {
    const l = mapa.get(i.id) ?? { id: i.id, o_que: i.o_que, porNivel: {} };
    if (i.nivel) l.porNivel[i.nivel] = i;
    else l.unico = i;
    mapa.set(i.id, l);
  }
  return [...mapa.values()];
}

function Grupo({ id, nome, itens }: { id: string; nome: string; itens: ItemCusto[] }) {
  const titulo = `custos-${id}`;
  return (
    <section aria-labelledby={titulo} className="space-y-3">
      <h2 id={titulo} className="text-[1.2rem] font-semibold">
        {nome}
      </h2>
      <div className="panel overflow-x-auto">
        <table className="w-full text-left text-sm">
          <caption className="sr-only">Custos: {nome}</caption>
          <thead className="border-b border-line bg-paper text-[0.82rem] text-muted">
            <tr>
              <th scope="col" className="px-3 py-2 font-semibold">
                O quê
              </th>
              {NIVEIS.map((n) => (
                <th key={n.id} scope="col" className="w-[13rem] px-3 py-2 font-semibold">
                  {n.nome}
                </th>
              ))}
            </tr>
          </thead>
          <tbody className="divide-y divide-line">
            {linhas(itens).map((l) => {
              const obs = l.unico
                ? [{ nome: "", texto: l.unico.observacao }]
                : NIVEIS.filter((n) => l.porNivel[n.id]).map((n) => ({ nome: n.nome, texto: l.porNivel[n.id]!.observacao }));
              return (
                <tr key={l.id} className="align-top">
                  <th scope="row" className="max-w-[26rem] px-3 py-3 font-normal">
                    <div className="font-semibold">{l.o_que}</div>
                    {obs.some((o) => o.texto) && (
                      <details className="mt-1 text-[0.8rem] text-muted">
                        <summary className="cursor-pointer select-none text-accent">Como foi a conta</summary>
                        <ul className="mt-1 space-y-1">
                          {obs.map((o) => (
                            <li key={o.nome || "unico"}>
                              {o.nome && <span className="font-semibold text-ink">{o.nome}: </span>}
                              {o.texto}
                            </li>
                          ))}
                        </ul>
                      </details>
                    )}
                  </th>
                  {l.unico ? (
                    <td colSpan={3} className="px-3 py-3">
                      <Celula item={l.unico} />
                      <div className="mt-1 text-[0.75rem] text-faint">igual em todos os níveis</div>
                    </td>
                  ) : (
                    NIVEIS.map((n) => (
                      <td key={n.id} className="px-3 py-3">
                        <Celula item={l.porNivel[n.id]} />
                      </td>
                    ))
                  )}
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
    </section>
  );
}

/** Quanto custa cada coisa, em cada nível, com a base honesta de cada número. */
export default function Custos() {
  const carga = useCarregar<TabelaCustos>(() => api.custos(), []);
  const t = carga.dados;
  return (
    <div className="space-y-8">
      <Cabecalho titulo="Custos">
        {t?.referencia ?? "Referência do dono: cerca de R$ 2 por minuto de vídeo; R$ 3 a 4 se ficar maravilhoso."}
      </Cabecalho>
      <div className="flex flex-wrap items-center gap-x-4 gap-y-2 text-[0.85rem] text-muted">
        {(Object.keys(SELO) as BaseCusto[]).map((b) => (
          <span key={b} className="inline-flex items-center gap-1.5">
            <Selo base={b} /> {SELO[b].explica}
          </span>
        ))}
      </div>
      <p className="max-w-[80ch] text-[0.85rem] text-muted">
        O valor grande é o custo típico (em reais; o dólar vem menor ao lado). A reserva de segurança é o máximo que a
        fábrica deixa gastar se tudo precisar ser refeito; ela é guardada antes de gerar e quase nunca é gasta.
        {t && <> Câmbio usado: R$ {t.cambio_usd_brl.toLocaleString("pt-BR", { minimumFractionDigits: 2 })} por dólar.</>}
      </p>
      <Erro>{carga.erro}</Erro>
      {carga.carregando && !t && <Carregando texto="Fazendo as contas…" />}
      {t?.grupos.map((g) => <Grupo key={g.id} id={g.id} nome={g.nome} itens={g.itens} />)}
    </div>
  );
}
