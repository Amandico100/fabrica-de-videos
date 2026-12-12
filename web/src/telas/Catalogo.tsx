import { api } from "../api";
import { descreverCusto, ehSimulado, rotuloCapacidade } from "../texto";
import { Carregando, Erro, EstadoCatalogoSelo, useCarregar } from "../ui";

const ORDEM: Record<string, number> = { campeao: 0, candidato: 1, bancada: 2, aposentado: 3 };

export default function Catalogo() {
  const catalogo = useCarregar(() => api.catalogo(), []);
  const linhas = [...(catalogo.dados ?? [])].sort(
    (a, b) =>
      rotuloCapacidade(a.capacidade).localeCompare(rotuloCapacidade(b.capacidade), "pt-BR") ||
      (ORDEM[a.estado] ?? 9) - (ORDEM[b.estado] ?? 9),
  );

  return (
    <div className="space-y-4">
      <div>
        <h1 className="text-[1.9rem] font-semibold leading-tight tracking-tight">Catálogo de modelos</h1>
        <p className="max-w-[72ch] text-sm text-muted">
          Para cada etapa da fábrica, os modelos disponíveis. O <strong>padrão</strong> é usado quando você não escolhe;
          um modelo <strong>em teste</strong> só roda quando você escolhe; o <strong>só teste</strong> serve
          só para testar o caminho, sem IA. Esta lista é só para consulta.
        </p>
      </div>
      <Erro>{catalogo.erro}</Erro>
      {catalogo.carregando && !catalogo.dados && <Carregando />}
      {catalogo.dados && (
        <div className="panel overflow-x-auto">
          <table className="w-full text-left text-sm">
            <caption className="sr-only">Modelos por etapa</caption>
            <thead className="border-b border-line bg-paper text-[0.82rem] text-muted">
              <tr>
                <th scope="col" className="px-3 py-2 font-semibold">Etapa</th>
                <th scope="col" className="px-3 py-2 font-semibold">Modelo</th>
                <th scope="col" className="px-3 py-2 font-semibold">Estado</th>
                <th scope="col" className="px-3 py-2 font-semibold">Licença</th>
                <th scope="col" className="px-3 py-2 font-semibold">Custo</th>
                <th scope="col" className="px-3 py-2 font-semibold">Observação</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-line">
              {linhas.map((c, i) => {
                const novaEtapa = i === 0 || linhas[i - 1]?.capacidade !== c.capacidade;
                return (
                  <tr key={c.id} className={`align-top ${novaEtapa && i > 0 ? "border-t-2 border-line-strong" : ""}`}>
                    <td className="px-3 py-2 font-semibold">{novaEtapa ? rotuloCapacidade(c.capacidade) : ""}</td>
                    <td className="px-3 py-2">
                      <div className="font-semibold">{c.modelo ?? c.id}</div>
                      <div className="text-[0.78rem] text-muted">
                        {c.id}
                        {c.fonte && (
                          <>
                            {", "}
                            <a href={c.fonte} target="_blank" rel="noreferrer" className="text-accent underline">
                              página do modelo
                            </a>
                          </>
                        )}
                      </div>
                      {ehSimulado(c.id, c.provedor) && (
                        <span className="mt-1 inline-block rounded bg-ev-simulado px-1.5 py-0.5 text-[0.72rem] font-bold text-white">
                          Simulação, sem IA
                        </span>
                      )}
                    </td>
                    <td className="px-3 py-2">
                      <EstadoCatalogoSelo estado={c.estado} />
                    </td>
                    <td className="px-3 py-2">{c.licenca ?? "—"}</td>
                    <td className="px-3 py-2">{descreverCusto(c.custo)}</td>
                    <td className="max-w-[28rem] px-3 py-2 text-muted">{c.observacao ?? ""}</td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}
