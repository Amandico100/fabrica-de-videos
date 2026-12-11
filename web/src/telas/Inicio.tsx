import { Link } from "react-router-dom";
import { api } from "../api";
import { CartaoFormato, CartaoVideo, TituloSecao } from "../componentes";
import { carregarFormatos } from "../formatos";
import { brl, duracao, rotuloEstado, usd } from "../texto";
import { Carregando, Erro, PontoEstado, Vazio, useCarregar } from "../ui";

const ORDEM_ESTADOS = ["rodando", "pendente", "aguardando", "parado", "falhou", "desatualizado", "concluido"];

export default function Inicio() {
  const receitas = useCarregar(() => carregarFormatos(api), []);
  const trabalhos = useCarregar(() => api.trabalhos(), []);
  const resumo = useCarregar(() => api.resumo(), []);
  const pendencias = useCarregar(() => api.pendencias(), []);

  const formatos = (receitas.dados ?? [])
    .filter((f) => f.tipo === "formato")
    .sort((a, b) => Number(b.pronto) - Number(a.pronto));
  // A galeria mostra só o que é vídeo (rostos e ficha de personagem ficam na Biblioteca).
  const videos = (trabalhos.dados ?? []).filter((t) => t.receita !== "rostos" && t.receita !== "ficha").slice(0, 12);
  const abertas = pendencias.dados?.tarefas.filter((t) => !t.feito) ?? [];
  const r = resumo.dados;

  return (
    <div className="space-y-10">
      <section aria-labelledby="tit-criar" className="space-y-5">
        <div className="flex flex-wrap items-end justify-between gap-3">
          <div>
            <h1 id="tit-criar" className="font-display text-[2.3rem] font-semibold leading-none tracking-tight">
              O que vamos criar hoje?
            </h1>
            <p className="mt-2 text-[0.98rem] text-muted">Escolha um formato. Você vê o custo antes de gerar.</p>
          </div>
          <Link to="/formatos" className="text-sm font-semibold text-accent hover:underline">
            Ver todos os formatos e ferramentas
          </Link>
        </div>
        <Erro>{receitas.erro}</Erro>
        <ul className="grid grid-cols-2 gap-3 sm:grid-cols-3 md:grid-cols-4 xl:grid-cols-6">
          {formatos.map((f) => (
            <li key={f.id}>
              <CartaoFormato f={f} para={`/criar?formato=${f.id}`} compacto />
            </li>
          ))}
        </ul>
      </section>

      <div className="grid gap-8 xl:grid-cols-[1fr_20rem]">
        <section aria-labelledby="tit-recentes" className="min-w-0 space-y-4">
          <TituloSecao id="tit-recentes" titulo="Vídeos recentes" link={{ para: "/producao", texto: "Abrir a produção" }} />
          <Erro>{trabalhos.erro}</Erro>
          {trabalhos.carregando && !trabalhos.dados && <Carregando />}
          {trabalhos.dados && videos.length === 0 && (
            <Vazio titulo="Nenhum vídeo ainda">Escolha um formato acima para fazer o primeiro.</Vazio>
          )}
          {videos.length > 0 && (
            <ul className="grid grid-cols-2 gap-4 sm:grid-cols-3 lg:grid-cols-4 2xl:grid-cols-6">
              {videos.map((t) => (
                <li key={t.id}>
                  <CartaoVideo t={t} />
                </li>
              ))}
            </ul>
          )}
        </section>

        <aside className="space-y-4" aria-label="Resumo">
          <section aria-labelledby="tit-preciso" className="panel p-4">
            <div className="flex items-baseline justify-between gap-2">
              <h2 id="tit-preciso" className="text-base font-semibold">
                Preciso de você
              </h2>
              {abertas.length > 0 && (
                <span className="rounded-full bg-amber-400 px-2 text-[0.78rem] font-bold leading-5 text-stage tabular">
                  {abertas.length}
                </span>
              )}
            </div>
            <Erro>{pendencias.erro}</Erro>
            {pendencias.dados && abertas.length === 0 && <p className="mt-2 text-sm text-muted">Nada em aberto agora.</p>}
            {abertas.length > 0 && (
              <ol className="mt-3 space-y-2">
                {abertas.slice(0, 4).map((t) => (
                  <li key={t.numero} className="flex gap-2 text-[0.9rem] leading-snug">
                    <span aria-hidden="true" className="mt-1.5 h-1.5 w-1.5 shrink-0 rounded-full bg-amber-400" />
                    <span>{t.titulo}</span>
                  </li>
                ))}
              </ol>
            )}
            <Link to="/preciso-de-voce" className="btn btn-secondary btn-small mt-4 w-full">
              Abrir a lista
            </Link>
          </section>

          {r && (
            <section aria-labelledby="tit-gasto" className="panel p-4">
              <h2 id="tit-gasto" className="text-base font-semibold">
                Gasto
              </h2>
              <p className="mt-2 font-display text-[1.9rem] leading-none tabular">{usd(r.gasto_pago_usd)}</p>
              <p className="mt-1 text-[0.82rem] text-muted">
                em modelos pagos,{" "}
                {r.teto_gasto_usd > 0 ? `de um teto de ${usd(r.teto_gasto_usd)}` : "gasto pago desligado"}
              </p>
              {r.teto_gasto_usd > 0 && (
                <div
                  className="mt-3 h-1.5 overflow-hidden rounded-full bg-raised"
                  role="img"
                  aria-label={`${Math.round((r.gasto_pago_usd / r.teto_gasto_usd) * 100)}% do teto usado`}
                >
                  <div
                    className={`h-full rounded-full ${r.gasto_pago_usd / r.teto_gasto_usd > 0.8 ? "bg-amber-400" : "bg-accent-fill"}`}
                    style={{ width: `${Math.min(100, (r.gasto_pago_usd / r.teto_gasto_usd) * 100)}%` }}
                  />
                </div>
              )}
              <dl className="mt-4 grid grid-cols-2 gap-3 border-t border-line pt-3 text-sm">
                <div>
                  <dt className="text-[0.8rem] text-muted">Custo total</dt>
                  <dd className="tabular">{brl(r.custo_brl)}</dd>
                </div>
                <div>
                  <dt className="text-[0.8rem] text-muted">Tempo de máquina</dt>
                  <dd className="tabular">{duracao(r.segundos_de_maquina)}</dd>
                </div>
              </dl>
            </section>
          )}
          <Erro>{resumo.erro}</Erro>

          {r && (
            <section aria-labelledby="tit-trabalhos" className="panel p-4">
              <h2 id="tit-trabalhos" className="text-base font-semibold">
                Trabalhos
              </h2>
              <ul className="mt-3 space-y-1.5">
                {ORDEM_ESTADOS.filter((e) => r.trabalhos_por_estado[e]).map((e) => (
                  <li key={e} className="flex items-center gap-2 text-sm">
                    <PontoEstado estado={e} />
                    <span className="flex-1 text-muted">{rotuloEstado(e)}</span>
                    <span className="font-display text-base tabular">{r.trabalhos_por_estado[e]}</span>
                  </li>
                ))}
                {r.trabalhos === 0 && <li className="text-sm text-muted">Nenhum trabalho ainda.</li>}
              </ul>
              <p className="mt-3 border-t border-line pt-3 text-[0.82rem] text-muted">
                {r.projetos} {r.projetos === 1 ? "projeto" : "projetos"}, {r.fontes}{" "}
                {r.fontes === 1 ? "vídeo de origem" : "vídeos de origem"}
              </p>
            </section>
          )}
        </aside>
      </div>
    </div>
  );
}
