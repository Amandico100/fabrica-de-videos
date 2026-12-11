import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { api, type TrabalhoBreve } from "../api";
import { Cabecalho, CartaoVideo, GradeEsqueleto, VazioBonito, useOrigensMiniatura } from "../componentes";
import { brl, data, ROTULO_RECEITA, usd } from "../texto";
import { Erro, EstadoSelo, EvidenciaSelo, useCarregar } from "../ui";

type Filtro = "todos" | "andamento" | "voce" | "prontos" | "problema";

const FILTROS: { id: Filtro; rotulo: string; vale: (t: TrabalhoBreve) => boolean }[] = [
  { id: "todos", rotulo: "Todos", vale: () => true },
  { id: "andamento", rotulo: "Em andamento", vale: (t) => t.estado === "rodando" || t.estado === "pendente" || t.na_fila },
  { id: "voce", rotulo: "Esperando você", vale: (t) => t.estado === "aguardando" },
  { id: "prontos", rotulo: "Prontos", vale: (t) => t.estado === "concluido" },
  {
    id: "problema",
    rotulo: "Com problema",
    vale: (t) => t.estado === "falhou" || t.estado === "parado" || t.estado === "desatualizado",
  },
];

/** Linha de produção: os trabalhos de todos os projetos (os 50 mais novos que a API devolve). */
export default function Producao() {
  const trabalhos = useCarregar(() => api.trabalhos(), []);
  const [filtro, setFiltro] = useState<Filtro>("todos");
  const [modo, setModo] = useState<"galeria" | "lista">("galeria");

  // Enquanto houver algo rodando, atualiza a cada 10 s (sem laço apertado).
  const rodando = trabalhos.dados?.some((t) => t.estado === "rodando" || t.na_fila) ?? false;
  const { recarregar } = trabalhos;
  useEffect(() => {
    if (!rodando) return;
    const id = window.setInterval(() => void recarregar(), 10_000);
    return () => window.clearInterval(id);
  }, [rodando, recarregar]);

  const todos = trabalhos.dados ?? [];
  const lista = todos.filter(FILTROS.find((f) => f.id === filtro)!.vale);
  const origens = useOrigensMiniatura(modo === "galeria" ? lista.map((t) => t.id) : []);

  return (
    <div className="space-y-6">
      <Cabecalho
        titulo="Produção"
        acoes={
          <Link to="/criar" className="btn btn-primary">
            Criar vídeo
          </Link>
        }
      >
        Tudo o que a fábrica está fazendo e já fez, de todos os projetos. Clique num vídeo para ver as etapas, aprovar e
        baixar.
      </Cabecalho>

      <div className="flex flex-wrap items-center justify-between gap-3">
        <div role="radiogroup" aria-label="Filtrar" className="flex flex-wrap gap-1 rounded-[11px] bg-panel p-1 ring-1 ring-line">
          {FILTROS.map((f) => {
            const n = todos.filter(f.vale).length;
            return (
              <button
                key={f.id}
                type="button"
                role="radio"
                aria-checked={filtro === f.id}
                onClick={() => setFiltro(f.id)}
                className={`rounded-[8px] px-3 py-1.5 text-sm font-semibold ${
                  filtro === f.id ? "bg-raised text-ink ring-1 ring-line-strong" : "text-muted hover:text-ink"
                }`}
              >
                {f.rotulo} {trabalhos.dados && <span className="font-normal text-faint tabular">{n}</span>}
              </button>
            );
          })}
        </div>
        <div role="radiogroup" aria-label="Como mostrar" className="flex gap-1 rounded-[11px] bg-panel p-1 ring-1 ring-line">
          {(["galeria", "lista"] as const).map((m) => (
            <button
              key={m}
              type="button"
              role="radio"
              aria-checked={modo === m}
              onClick={() => setModo(m)}
              className={`rounded-[8px] px-3 py-1.5 text-sm font-semibold ${
                modo === m ? "bg-raised text-ink ring-1 ring-line-strong" : "text-muted hover:text-ink"
              }`}
            >
              {m === "galeria" ? "Galeria" : "Lista"}
            </button>
          ))}
        </div>
      </div>

      <Erro>{trabalhos.erro}</Erro>
      {trabalhos.carregando && !trabalhos.dados && <GradeEsqueleto quantos={10} />}
      {trabalhos.dados && lista.length === 0 && (
        <VazioBonito
          titulo={todos.length === 0 ? "Nada na produção ainda" : "Nada neste filtro"}
          acao={
            todos.length === 0 ? (
              <Link to="/criar" className="btn btn-primary">
                Criar o primeiro vídeo
              </Link>
            ) : (
              <button type="button" className="btn btn-secondary" onClick={() => setFiltro("todos")}>
                Ver todos
              </button>
            )
          }
        >
          {todos.length === 0 ? "Tudo o que a fábrica fizer aparece aqui." : "Nenhum trabalho está nesta situação agora."}
        </VazioBonito>
      )}
      {lista.length > 0 && modo === "galeria" && (
        <ul className="grid grid-cols-2 gap-4 sm:grid-cols-3 lg:grid-cols-4 xl:grid-cols-5 2xl:grid-cols-6">
          {lista.map((t) => (
            <li key={t.id}>
              <CartaoVideo t={t} origem={origens[t.id]} />
            </li>
          ))}
        </ul>
      )}
      {lista.length > 0 && modo === "lista" && (
        <ul className="panel divide-y divide-line overflow-hidden">
          {lista.map((t) => (
            <li key={t.id}>
              <Link
                to={`/trabalho/${t.id}`}
                className={`flex flex-wrap items-center gap-x-5 gap-y-2 px-4 py-3 hover:bg-raised ${
                  t.resumo.evidencia === "simulado" ? "border-l-4 border-ev-simulado" : "border-l-4 border-transparent"
                }`}
              >
                <img
                  src={api.miniaturaUrl(t.id)}
                  alt=""
                  loading="lazy"
                  className="h-16 w-9 shrink-0 rounded-[6px] bg-stage object-cover ring-1 ring-line"
                />
                <div className="min-w-[14rem] flex-1">
                  <div className="font-semibold">{t.fonte_titulo || ROTULO_RECEITA[t.receita] || "Trabalho"}</div>
                  <div className="text-[0.82rem] text-muted">
                    {ROTULO_RECEITA[t.receita] ?? t.receita}, {t.projeto_slug}, criado {data(t.criado_em)}
                  </div>
                </div>
                <EvidenciaSelo evidencia={t.resumo.evidencia} />
                <EstadoSelo estado={t.estado} naFila={t.na_fila} />
                <div className="w-28 text-right text-sm tabular">
                  <div>{brl(t.resumo.cost_brl)}</div>
                  <div className="text-[0.78rem] text-muted">{usd(t.resumo.cost_usd)}</div>
                </div>
                <div className="w-20 text-right text-[0.82rem] text-muted tabular">
                  {t.resumo.tasks_done}/{t.resumo.tasks_total} etapas
                </div>
              </Link>
            </li>
          ))}
        </ul>
      )}
      {todos.length >= 50 && (
        <p className="text-[0.82rem] text-muted">Mostrando os 50 trabalhos mais novos.</p>
      )}
    </div>
  );
}
