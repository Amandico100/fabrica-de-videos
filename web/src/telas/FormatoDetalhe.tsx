// Detalhe de um formato: a prévia, o custo e a estratégia de venda inteira (SPEC-020 3.4.1).
import { Link, Navigate, useParams } from "react-router-dom";
import { api } from "../api";
import { EtiquetaPrevia, MidiaQueToca } from "../componentes";
import { VisaoEstrategia } from "../estrategia";
import { bloqueioSimples, caminhoBlocos } from "../formatos";
import { Carregando, Erro, useCarregar } from "../ui";

export default function FormatoDetalhe() {
  const { id = "" } = useParams();
  // Formatos de blocos não têm página de estratégia: vão direto para a tela de criar.
  if (id === "blocos" || id.startsWith("blocos.")) {
    return <Navigate to={caminhoBlocos(id === "blocos" ? null : id.slice("blocos.".length))} replace />;
  }
  return <DetalheDoMotor id={id} />;
}

function DetalheDoMotor({ id }: { id: string }) {
  const formato = useCarregar(() => api.formato(id), [id]);
  const previas = useCarregar(() => api.previasFormatos().catch(() => ({})), []);
  const f = formato.dados;
  if (formato.erro && !f) return <Erro>{formato.erro}</Erro>;
  if (!f) return <Carregando />;
  const p = (previas.dados as Record<string, import("../api").PreviaFormato> | null)?.[f.id];
  const pronto = f.situacao === "pronto";
  const bloqueio = bloqueioSimples(f.bloqueio);

  return (
    <div className="space-y-8">
      <Link to="/formatos" className="text-sm text-muted hover:text-accent">
        ‹ Todos os formatos
      </Link>
      <div className="grid items-start gap-8 lg:grid-cols-[16rem_1fr]">
        <div className="relative aspect-[9/16] w-full max-w-[16rem] overflow-hidden rounded-[14px] bg-stage ring-1 ring-line">
          {p ? (
            <>
              <MidiaQueToca imagem={p.tipo === "imagem" ? p.url : p.poster} video={p.tipo === "video" ? p.url : null} alt={`Prévia: ${f.nome}`} ativo sempre />
              <div className="absolute left-2.5 top-2.5">
                <EtiquetaPrevia p={p} />
              </div>
            </>
          ) : (
            <div className="grid h-full place-items-center px-4 text-center text-sm text-faint">Ainda sem prévia deste formato</div>
          )}
        </div>
        <div className="min-w-0 space-y-4">
          <div>
            <h1 className="text-[2.1rem] font-semibold leading-tight tracking-tight">{f.nome}</h1>
            <p className="mt-2 max-w-[68ch] text-[1rem] text-muted">{f.descricao}</p>
          </div>
          <div className="flex flex-wrap items-center gap-3 text-sm">
            <span className="rounded-full bg-raised px-3 py-1 font-semibold tabular ring-1 ring-line-strong">{f.custo?.texto}</span>
            {f.tem_rosto && <span className="rounded-full bg-raised px-3 py-1 ring-1 ring-line-strong">Tem rosto de personagem</span>}
            {f.selo_ia && f.selo_ia !== "nunca" && (
              <span className="rounded-full bg-ev-generativo/20 px-3 py-1 text-emerald-100 ring-1 ring-ev-generativo/60">
                Selo “feito com IA” {f.selo_ia === "sempre" ? "sempre" : "quando houver IA"}
              </span>
            )}
          </div>
          {f.pede_do_dono.length > 0 && (
            <div>
              <p className="text-sm font-semibold">O que você precisa ter em mãos</p>
              <ul className="mt-1 list-disc pl-5 text-sm text-muted">
                {f.pede_do_dono.map((x) => (
                  <li key={x}>{x}</li>
                ))}
              </ul>
            </div>
          )}
          {pronto ? (
            <Link to={`/criar?formato=${f.id}`} className="btn btn-primary btn-large">
              Criar com este formato
            </Link>
          ) : (
            <p className="rounded-md border border-amber-400/40 bg-amber-400/10 px-3 py-2 text-sm text-amber-100">
              Em construção{bloqueio ? `: ${bloqueio}` : ""}. Dá para planejar uma campanha com ele, mas ainda não gera vídeo.
            </p>
          )}
        </div>
      </div>

      <section className="panel space-y-5 p-5 lg:p-7">
        <h2 className="text-[1.5rem] font-semibold">Estratégia de venda</h2>
        {f.estrategia ? (
          <VisaoEstrategia e={f.estrategia} />
        ) : (
          <p className="text-sm text-muted">Esta fábrica ainda não mandou a estratégia deste formato.</p>
        )}
        <p className="border-t border-line pt-3 text-[0.8rem] text-muted">
          Ganchos e chamadas são modelos para testar, não promessa de resultado. Em cada campanha você pode trocar o que
          quiser (aba Campanhas do projeto).
        </p>
      </section>
    </div>
  );
}
