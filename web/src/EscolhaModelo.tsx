import type { ItemCatalogo } from "./api";
import { EXPLICA_ESTADO_CATALOGO, descreverCusto, ehSimulado } from "./texto";
import { EstadoCatalogoSelo } from "./ui";

const ORDEM: Record<string, number> = { campeao: 0, candidato: 1, bancada: 2, aposentado: 3 };

export function opcoesDe(catalogo: ItemCatalogo[], capacidade: string): ItemCatalogo[] {
  return catalogo
    .filter((c) => c.capacidade === capacidade && !c.manual)
    .sort((a, b) => (ORDEM[a.estado] ?? 9) - (ORDEM[b.estado] ?? 9));
}

/** Lista de modelos do catálogo para uma capacidade, como botões de rádio. */
export default function EscolhaModelo({
  nome,
  opcoes,
  valor,
  onMudar,
  rotuloNenhum,
}: {
  nome: string;
  opcoes: ItemCatalogo[];
  valor: string;
  onMudar: (id: string) => void;
  /** Se informado, mostra uma primeira opção "nenhum" com este texto. */
  rotuloNenhum?: string;
}) {
  return (
    <div className="space-y-1.5">
      {rotuloNenhum && (
        <label className={`flex cursor-pointer items-start gap-3 rounded-md border p-2.5 ${valor === "" ? "border-accent bg-accent-soft/60" : "border-line"}`}>
          <input
            type="radio"
            name={nome}
            checked={valor === ""}
            onChange={() => onMudar("")}
            className="mt-1 accent-[var(--color-accent)]"
          />
          <span className="text-sm">{rotuloNenhum}</span>
        </label>
      )}
      {opcoes.map((o) => {
        const simulado = ehSimulado(o.id, o.provedor);
        return (
          <label
            key={o.id}
            className={`flex cursor-pointer items-start gap-3 rounded-md border p-2.5 ${
              valor === o.id ? "border-accent bg-accent-soft/60" : "border-line hover:border-line-strong"
            }`}
          >
            <input
              type="radio"
              name={nome}
              value={o.id}
              checked={valor === o.id}
              onChange={() => onMudar(o.id)}
              className="mt-1 accent-[var(--color-accent)]"
            />
            <span className="min-w-0 flex-1">
              <span className="flex flex-wrap items-center gap-2">
                <span className="font-semibold">{o.modelo ?? o.id}</span>
                <EstadoCatalogoSelo estado={o.estado} />
                {o.pago && (
                  <span className="rounded bg-amber-600 px-1.5 py-0.5 text-[0.72rem] font-bold text-white">
                    Pago por uso — só roda com teto de gasto definido
                  </span>
                )}
                {simulado && (
                  <span className="rounded bg-ev-simulado px-1.5 py-0.5 text-[0.72rem] font-bold text-white">
                    Simulação, sem IA — só para testar o fluxo
                  </span>
                )}
              </span>
              <span className="block text-[0.8rem] text-muted">
                {EXPLICA_ESTADO_CATALOGO[o.estado] ?? o.estado}. Custo: {descreverCusto(o.custo)}
                {o.licenca && o.licenca !== "n/a" ? `. Licença: ${o.licenca}` : ""}
              </span>
              {o.observacao && <span className="block text-[0.8rem] text-muted">{o.observacao}</span>}
            </span>
          </label>
        );
      })}
      {opcoes.length === 0 && <p className="text-sm text-muted">Nenhum modelo cadastrado para esta etapa.</p>}
    </div>
  );
}
