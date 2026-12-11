import { Link } from "react-router-dom";
import { api, type EtapaRoteiro } from "../api";
import { Carregando, Erro, Markdown, Vazio, useCarregar } from "../ui";

type Situacao = EtapaRoteiro["situacao"];

const ORDEM: Situacao[] = ["pronto", "em andamento", "esperando você", "a fazer"];

const ROTULO: Record<Situacao, string> = {
  pronto: "Pronto",
  "em andamento": "Em andamento",
  "esperando você": "Esperando você",
  "a fazer": "A fazer",
};

const COR_SELO: Record<Situacao, string> = {
  pronto: "bg-emerald-400/10 text-emerald-200 ring-emerald-400/40",
  "em andamento": "bg-sky-400/10 text-sky-200 ring-sky-400/40",
  "esperando você": "bg-amber-400/10 text-amber-200 ring-amber-400",
  "a fazer": "bg-white/[0.07] text-slate-300 ring-white/15",
};

const COR_BARRA: Record<Situacao, string> = {
  pronto: "bg-emerald-600",
  "em andamento": "bg-sky-600",
  "esperando você": "bg-amber-500",
  "a fazer": "bg-white/25",
};

const SINAL: Record<Situacao, string> = {
  pronto: "✓",
  "em andamento": "…",
  "esperando você": "!",
  "a fazer": "",
};

export default function OQueFalta() {
  const carga = useCarregar(() => api.roteiro(), []);
  const dados = carga.dados;
  const total = dados?.etapas.length ?? 0;

  return (
    <div className="max-w-4xl space-y-5">
      <div>
        <h1 className="text-[1.9rem] font-semibold leading-tight tracking-tight">O que falta</h1>
        <p className="text-sm text-muted">
          O caminho inteiro, do motor que já funciona até os 200 vídeos por dia.
        </p>
      </div>

      <Erro>{carga.erro}</Erro>
      {carga.carregando && !dados && <Carregando />}
      {dados && total === 0 && (
        <Vazio titulo="Roteiro ainda não escrito">O arquivo ROTEIRO.md não foi encontrado.</Vazio>
      )}

      {dados && total > 0 && (
        <section aria-label="Resumo" className="panel space-y-3 px-4 py-3">
          <div
            className="flex h-3 overflow-hidden rounded-full bg-white/10"
            role="img"
            aria-label={ORDEM.map((s) => `${dados.contagem[s] ?? 0} ${ROTULO[s].toLowerCase()}`).join(", ")}
          >
            {ORDEM.map((s) => {
              const n = dados.contagem[s] ?? 0;
              return n > 0 ? (
                <span
                  key={s}
                  className={`${COR_BARRA[s]} border-r-2 border-panel last:border-r-0`}
                  style={{ width: `${(n / total) * 100}%` }}
                />
              ) : null;
            })}
          </div>
          <ul className="flex flex-wrap gap-x-6 gap-y-1 text-sm">
            {ORDEM.map((s) => (
              <li key={s} className="flex items-center gap-2">
                <span aria-hidden="true" className={`h-2.5 w-2.5 rounded-full ${COR_BARRA[s]}`} />
                <span className="font-semibold tabular">{dados.contagem[s] ?? 0}</span>
                <span className="text-muted">{ROTULO[s].toLowerCase()}</span>
              </li>
            ))}
          </ul>
          {(dados.contagem["esperando você"] ?? 0) > 0 && (
            <p className="text-sm">
              O que está esperando você tem passo a passo em{" "}
              <Link to="/preciso-de-voce" className="font-semibold text-accent underline">
                Preciso de você
              </Link>
              .
            </p>
          )}
        </section>
      )}

      <ol className="space-y-3">
        {dados?.etapas.map((e) => (
          <li key={e.numero} className="panel flex gap-3 px-4 py-3">
            <span
              aria-hidden="true"
              className={`mt-0.5 grid h-7 w-7 shrink-0 place-items-center rounded-full text-[0.8rem] font-bold tabular ${
                e.situacao === "a fazer" ? "bg-white/10 text-slate-300" : `${COR_BARRA[e.situacao]} text-white`
              }`}
            >
              {SINAL[e.situacao] || e.numero}
            </span>
            <div className="min-w-0 flex-1 space-y-2">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <h2 className="text-lg font-semibold">{e.titulo}</h2>
                <span
                  className={`inline-flex rounded-full px-2.5 py-0.5 text-[0.8rem] font-semibold ring-1 ring-inset ${COR_SELO[e.situacao]}`}
                >
                  {ROTULO[e.situacao]}
                </span>
              </div>
              {e.campos.length > 0 && (
                <dl className="grid gap-x-4 gap-y-1 text-sm sm:grid-cols-[8rem_1fr]">
                  {e.campos.map((c) => (
                    <div key={c.rotulo} className="contents">
                      <dt className="font-semibold text-muted">{c.rotulo}</dt>
                      <dd>{c.valor}</dd>
                    </div>
                  ))}
                </dl>
              )}
              <Markdown texto={e.corpo} className="text-[0.95rem]" />
            </div>
          </li>
        ))}
      </ol>

      {dados && dados.introducao && (
        <details className="panel px-4 py-3">
          <summary className="cursor-pointer font-semibold">Como ler esta lista</summary>
          <Markdown texto={dados.introducao} className="mt-2 text-sm" />
        </details>
      )}
    </div>
  );
}
