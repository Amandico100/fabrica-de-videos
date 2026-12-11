// Redes: contas ligadas de cada projeto e os números dos vídeos postados (fabrica/api_integracoes.py).
// Só leitura nesta tela; ligar uma conta e publicar ficam para quando o fluxo estiver conferido.
import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { api } from "../api";
import { Cabecalho, VazioBonito } from "../componentes";
import { Carregando, Erro, useCarregar } from "../ui";

const ROTULO_REDE: Record<string, string> = {
  tiktok: "TikTok",
  instagram: "Instagram",
  youtube: "YouTube",
  shopee: "Shopee",
  kwai: "Kwai",
  facebook: "Facebook",
  pinterest: "Pinterest",
  x: "X",
  threads: "Threads",
  outra: "Outra",
};

function numero(n: number): string {
  return n.toLocaleString("pt-BR");
}

export default function Redes() {
  const projetos = useCarregar(() => api.projetos(), []);
  const [slug, setSlug] = useState("");
  useEffect(() => {
    if (!slug && projetos.dados?.[0]) setSlug(projetos.dados[0].slug);
  }, [projetos.dados, slug]);

  return (
    <div className="space-y-6">
      <Cabecalho
        titulo="Redes"
        acoes={
          projetos.dados && projetos.dados.length > 0 ? (
            <>
              <label htmlFor="redes-projeto" className="text-sm text-muted">
                Projeto
              </label>
              <select id="redes-projeto" className="input w-56" value={slug} onChange={(e) => setSlug(e.target.value)}>
                {projetos.dados.map((p) => (
                  <option key={p.id} value={p.slug}>
                    {p.nome}
                  </option>
                ))}
              </select>
            </>
          ) : undefined
        }
      >
        As contas de cada projeto, se estão ligadas à fábrica, e os números dos vídeos postados.
      </Cabecalho>
      <Erro>{projetos.erro}</Erro>
      {projetos.carregando && !projetos.dados && <Carregando />}
      {projetos.dados && projetos.dados.length === 0 && (
        <VazioBonito titulo="Nenhum projeto ainda" acao={<Link to="/projetos" className="btn btn-primary">Criar um projeto</Link>}>
          As contas ficam dentro de um projeto.
        </VazioBonito>
      )}
      {slug && <RedesDoProjeto key={slug} slug={slug} />}
    </div>
  );
}

function RedesDoProjeto({ slug }: { slug: string }) {
  const contas = useCarregar(() => api.integracoesDoProjeto(slug), [slug]);
  const numeros = useCarregar(() => api.numerosDoProjeto(slug, "conta"), [slug]);

  if (contas.erro && !contas.dados) {
    return (
      <VazioBonito titulo="Esta parte ainda não está ligada nesta fábrica">
        A ligação com as redes é nova. Atualize a fábrica e abra de novo. ({contas.erro})
      </VazioBonito>
    );
  }
  if (!contas.dados) return <Carregando />;
  if (contas.dados.length === 0) {
    return (
      <VazioBonito
        titulo="Nenhuma conta neste projeto"
        acao={
          <Link to={`/projeto/${slug}/contas`} className="btn btn-primary">
            Cadastrar uma conta
          </Link>
        }
      >
        Cadastre as contas de rede social do projeto. A fábrica não guarda senha.
      </VazioBonito>
    );
  }
  const porConta = new Map((numeros.dados?.grupos ?? []).map((g) => [g.chave, g]));
  return (
    <div className="space-y-4">
      <ul className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">
        {contas.dados.map((c) => {
          const g = porConta.get(c.conta_id) ?? porConta.get(c.arroba);
          return (
            <li key={c.conta_id} className="panel space-y-3 p-4">
              <div className="flex items-start justify-between gap-2">
                <div className="min-w-0">
                  <div className="truncate font-display text-lg font-semibold">{c.arroba}</div>
                  <div className="text-sm text-muted">{ROTULO_REDE[c.rede] ?? c.rede}</div>
                </div>
                <span
                  className={`rounded-full px-2 py-0.5 text-[0.75rem] font-semibold ring-1 ring-inset ${
                    c.ligada
                      ? "bg-emerald-400/15 text-emerald-200 ring-emerald-400/40"
                      : "bg-white/[0.07] text-slate-300 ring-white/15"
                  }`}
                >
                  {c.ligada ? "Ligada" : "Só cadastro"}
                </span>
              </div>
              <dl className="grid grid-cols-3 gap-2 border-t border-line pt-3 text-sm">
                <div>
                  <dt className="text-[0.75rem] text-muted">Hoje</dt>
                  <dd className="tabular">
                    {c.postagens_hoje} de {c.limite_dia}
                  </dd>
                </div>
                <div>
                  <dt className="text-[0.75rem] text-muted">Vídeos</dt>
                  <dd className="tabular">{g ? numero(g.publicacoes) : "—"}</dd>
                </div>
                <div>
                  <dt className="text-[0.75rem] text-muted">Visualizações</dt>
                  <dd className="tabular">{g ? numero(g.visualizacoes) : "—"}</dd>
                </div>
              </dl>
              {c.ultima_sincronizacao && (
                <p className="text-[0.78rem] text-muted">
                  Números lidos em {new Date(c.ultima_sincronizacao).toLocaleString("pt-BR")}
                </p>
              )}
              {c.ultimo_erro && <p className="text-[0.82rem] text-red-200">{c.ultimo_erro}</p>}
            </li>
          );
        })}
      </ul>
      <Erro>{numeros.erro}</Erro>
      {numeros.dados && numeros.dados.vendas_sem_video.quantidade > 0 && (
        <p className="text-sm text-muted">
          {numeros.dados.vendas_sem_video.quantidade} vendas ainda sem vídeo ligado.
        </p>
      )}
    </div>
  );
}
