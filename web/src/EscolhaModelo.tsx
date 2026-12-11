import type { ItemCatalogo } from "./api";
import { EXPLICA_ESTADO_CATALOGO, descreverCusto, ehSimulado, precoResumido } from "./texto";
import { EstadoCatalogoSelo } from "./ui";

const ORDEM: Record<string, number> = { campeao: 0, candidato: 1, bancada: 2, aposentado: 3 };

export function opcoesDe(catalogo: ItemCatalogo[], capacidade: string): ItemCatalogo[] {
  return catalogo
    .filter((c) => c.capacidade === capacidade && !c.manual)
    .sort((a, b) => (ORDEM[a.estado] ?? 9) - (ORDEM[b.estado] ?? 9));
}

/** Dá para rodar agora: não está aposentado e, se precisa de chave, ela está no .env. */
export function utilizavel(o: ItemCatalogo): boolean {
  return o.estado !== "aposentado" && o.chave_presente !== false;
}

/** Pré-seleção: o campeão se utilizável; senão o primeiro candidato utilizável; senão nada. */
export function preSelecao(opcoes: ItemCatalogo[]): string {
  const campeao = opcoes.find((o) => o.estado === "campeao" && utilizavel(o));
  if (campeao) return campeao.id;
  return opcoes.find((o) => o.estado === "candidato" && utilizavel(o))?.id ?? "";
}

/** Lista de modelos do catálogo para uma capacidade, como botões de rádio. */
export default function EscolhaModelo({
  nome,
  opcoes,
  valor,
  onMudar,
  rotuloNenhum,
  compacto,
}: {
  nome: string;
  opcoes: ItemCatalogo[];
  valor: string;
  onMudar: (id: string) => void;
  /** Se informado, mostra uma primeira opção "nenhum" com este texto. */
  rotuloNenhum?: string;
  /** Esconde a observação longa de cada modelo. */
  compacto?: boolean;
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
        const semChave = o.chave_presente === false;
        return (
          <label
            key={o.id}
            className={`flex items-start gap-3 rounded-md border p-2.5 ${
              semChave
                ? "cursor-not-allowed border-dashed border-line bg-paper/60 text-muted"
                : valor === o.id
                  ? "cursor-pointer border-accent bg-accent-soft/60"
                  : "cursor-pointer border-line hover:border-line-strong"
            }`}
          >
            <input
              type="radio"
              name={nome}
              value={o.id}
              checked={valor === o.id}
              disabled={semChave}
              onChange={() => onMudar(o.id)}
              className="mt-1 accent-[var(--color-accent)]"
            />
            <span className="min-w-0 flex-1">
              <span className="flex flex-wrap items-center gap-2">
                <span className={`font-semibold ${semChave ? "text-muted" : ""}`}>{o.modelo ?? o.id}</span>
                <EstadoCatalogoSelo estado={o.estado} />
                {semChave && (
                  <span className="rounded border border-line-strong bg-raised px-1.5 py-0.5 text-[0.72rem] font-bold text-ink">
                    Sem chave
                  </span>
                )}
                {o.pago && !semChave && (
                  <span className="rounded bg-amber-600 px-1.5 py-0.5 text-[0.72rem] font-bold text-white">
                    Pago por uso
                  </span>
                )}
                {simulado && (
                  <span className="rounded bg-ev-simulado px-1.5 py-0.5 text-[0.72rem] font-bold text-white">
                    Simulação, sem IA — só para testar o fluxo
                  </span>
                )}
              </span>
              {semChave ? (
                <span className="block text-[0.8rem]">
                  Não dá para usar agora: falta a chave <code className="font-semibold">{o.chave}</code> no
                  arquivo .env.
                </span>
              ) : (
                <span className="block text-[0.8rem] text-muted">
                  {EXPLICA_ESTADO_CATALOGO[o.estado] ?? o.estado}. Custo: {compacto ? precoResumido(o.custo) : descreverCusto(o.custo)}
                  {!compacto && o.licenca && o.licenca !== "n/a" ? `. Licença: ${o.licenca}` : ""}
                </span>
              )}
              {!compacto && o.observacao && <span className="block text-[0.8rem] text-muted">{o.observacao}</span>}
            </span>
          </label>
        );
      })}
      {opcoes.length === 0 && <p className="text-sm text-muted">Nenhum modelo cadastrado para esta etapa.</p>}
    </div>
  );
}
