// Redes: as contas de cada projeto ligadas à fábrica, os números de cada vídeo postado e o que
// espera aprovação para sair (fabrica/api_integracoes.py). Nada é publicado sem aprovação.
import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { api, type NumerosConta, type Publicacao, type SituacaoRede } from "../api";
import { Cabecalho, VazioBonito } from "../componentes";
import { nomeRede } from "../estrategia";
import { SeloDesempenho } from "../trabalhoExtras";
import { brl, data } from "../texto";
import { Carregando, Erro, mensagem, useCarregar } from "../ui";

function autorizada(v: boolean | Record<string, boolean>): boolean {
  return typeof v === "boolean" ? v : Object.values(v ?? {}).some(Boolean);
}

function numero(n: number | null | undefined): string {
  return n == null ? "—" : Math.round(n).toLocaleString("pt-BR");
}

const ROTULO_PORTA: Record<string, string> = {
  uploadpost: "Serviço de postagem (posta pelo painel)",
  publica: "Leitura pública (só lê os números)",
  youtube: "YouTube oficial (posta e lê)",
  manual: "Manual (pasta pronta; você posta no app)",
};

const ROTULO_ESTADO: Record<string, { texto: string; cor: string }> = {
  ligada: { texto: "Ligada", cor: "bg-emerald-400/15 text-emerald-200 ring-emerald-400/40" },
  so_leitura: { texto: "Só lê números", cor: "bg-sky-400/15 text-sky-200 ring-sky-400/40" },
  precisa_autorizar: { texto: "Falta conectar", cor: "bg-amber-400/15 text-amber-200 ring-amber-400/40" },
  precisa_chave: { texto: "Falta a chave do serviço", cor: "bg-amber-400/15 text-amber-200 ring-amber-400/40" },
  desligada: { texto: "Desligada", cor: "bg-white/[0.07] text-slate-300 ring-white/15" },
  com_erro: { texto: "Com erro", cor: "bg-red-400/15 text-red-200 ring-red-400/40" },
};

const AGRUPAR: { id: string; rotulo: string }[] = [
  { id: "conta", rotulo: "Conta" },
  { id: "campanha", rotulo: "Campanha" },
  { id: "oferta", rotulo: "Oferta" },
  { id: "formato", rotulo: "Formato" },
  { id: "trabalho", rotulo: "Vídeo" },
];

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
        As contas do projeto, ligadas à fábrica: números de cada vídeo, o que espera a sua aprovação para sair e as vendas.
        Nada é publicado sem você aprovar.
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
        Cadastre as contas de rede social do projeto. A fábrica não guarda senha: a autorização é feita na própria rede.
      </VazioBonito>
    );
  }
  return (
    <div className="space-y-8">
      <Pendentes slug={slug} />
      <section className="space-y-3" aria-labelledby="tit-contas">
        <h2 id="tit-contas" className="text-[1.25rem] font-semibold">
          Contas
        </h2>
        <ul className="grid gap-4 xl:grid-cols-2">
          {contas.dados.map((c) => (
            <CartaoConta key={c.conta_id} c={c} onMudou={contas.recarregar} />
          ))}
        </ul>
      </section>
      <Numeros slug={slug} />
      <ImportarVendas slug={slug} />
    </div>
  );
}

// ------------------------------------------------------------------ conta

function CartaoConta({ c, onMudou }: { c: SituacaoRede; onMudou: () => Promise<void> }) {
  const [erro, setErro] = useState<string | null>(null);
  const [aviso, setAviso] = useState<string | null>(null);
  const [ocupado, setOcupado] = useState(false);
  const [aberta, setAberta] = useState(false);
  const est = ROTULO_ESTADO[c.estado ?? ""] ?? { texto: c.ligada ? "Ligada" : "Desligada", cor: ROTULO_ESTADO.desligada!.cor };

  async function agir(fn: () => Promise<unknown>, ok?: (r: unknown) => string | null) {
    setOcupado(true);
    setErro(null);
    setAviso(null);
    try {
      const r = await fn();
      setAviso(ok ? ok(r) : null);
      await onMudou();
    } catch (e) {
      setErro(mensagem(e));
    } finally {
      setOcupado(false);
    }
  }

  return (
    <li className="panel space-y-3 p-4">
      <div className="flex items-start justify-between gap-3">
        <div className="min-w-0">
          <div className="truncate font-display text-xl font-semibold">{c.arroba}</div>
          <div className="text-sm text-muted">{nomeRede(c.rede)}</div>
        </div>
        <div className="flex items-center gap-2">
          <span className={`rounded-full px-2 py-0.5 text-[0.75rem] font-semibold ring-1 ring-inset ${est.cor}`}>{est.texto}</span>
          <label className="flex cursor-pointer items-center gap-1.5 text-sm" title="Desligada: nada é lido nem publicado nesta conta">
            <input
              type="checkbox"
              role="switch"
              checked={c.ligada}
              disabled={ocupado}
              onChange={(e) => void agir(() => api.configurarIntegracao(c.conta_id, { ligada: e.target.checked }))}
            />
            Ligada
          </label>
        </div>
      </div>
      {c.mensagem && <p className="text-[0.84rem] text-muted">{c.mensagem}</p>}
      <div className="flex flex-wrap items-end gap-2">
        <label className="text-sm">
          <span className="field-label">Porta</span>
          <select
            className="input w-72"
            value={c.porta ?? ""}
            disabled={ocupado}
            onChange={(e) => void agir(() => api.configurarIntegracao(c.conta_id, { porta: e.target.value }))}
          >
            {c.portas_possiveis.map((p) => (
              <option key={p} value={p}>
                {ROTULO_PORTA[p] ?? p}
              </option>
            ))}
          </select>
        </label>
        {(c.porta === "uploadpost" || c.porta === "youtube") && (
          <button
            type="button"
            className="btn btn-secondary"
            disabled={ocupado}
            onClick={() =>
              void agir(
                async () => {
                  const r = await api.conectarConta(c.conta_id);
                  window.open(r.link, "_blank", "noopener");
                  return r;
                },
                (r) => (r as { explicacao: string }).explicacao,
              )
            }
          >
            Conectar
          </button>
        )}
        <button
          type="button"
          className="btn btn-secondary"
          disabled={ocupado || !c.ligada}
          onClick={() =>
            void agir(
              () => api.sincronizarConta(c.conta_id),
              (r) => {
                const x = r as { ok: boolean; lidos: number; erro?: string; mensagem?: string };
                return x.ok ? `Li ${x.lidos} ${x.lidos === 1 ? "vídeo" : "vídeos"}.` : (x.erro || x.mensagem || "Não consegui ler agora.");
              },
            )
          }
        >
          {ocupado ? "Lendo…" : "Ler números agora"}
        </button>
      </div>
      <Erro onFechar={() => setErro(null)}>{erro}</Erro>
      {aviso && <p role="status" className="text-sm text-emerald-200">{aviso}</p>}
      <dl className="grid grid-cols-3 gap-2 border-t border-line pt-3 text-sm">
        <div>
          <dt className="text-[0.75rem] text-muted">Postagens hoje</dt>
          <dd className="font-display text-lg tabular">
            {c.postagens_hoje} de {c.limite_dia}
          </dd>
        </div>
        <div>
          <dt className="text-[0.75rem] text-muted">Autorização</dt>
          <dd>{autorizada(c.autorizacao_guardada) ? "guardada" : "nenhuma"}</dd>
        </div>
        <div>
          <dt className="text-[0.75rem] text-muted">Números lidos</dt>
          <dd>{c.ultima_sincronizacao ? data(c.ultima_sincronizacao) : "ainda não"}</dd>
        </div>
      </dl>
      {c.ultimo_erro && <p className="text-[0.82rem] text-red-200">{c.ultimo_erro}</p>}
      <button type="button" className="text-sm font-semibold text-accent hover:underline" aria-expanded={aberta} onClick={() => setAberta(!aberta)}>
        {aberta ? "Esconder os vídeos desta conta" : "Ver os vídeos desta conta e os números"}
      </button>
      {aberta && <VideosDaConta contaId={c.conta_id} />}
    </li>
  );
}

/** Marcos de 24 h, 72 h e 7 dias de um vídeo, contra a mediana da conta. */
function Marcos({ p }: { p: Publicacao }) {
  const m = p.leitura?.marcos ?? {};
  return (
    <div className="flex gap-1.5">
      {(["24h", "72h", "7d"] as const).map((k) => {
        const x = m[k];
        const rotulo = k === "7d" ? "7 dias" : k.replace("h", " h");
        const texto = !x
          ? "—"
          : x.visualizacoes != null
            ? numero(x.visualizacoes)
            : x.como === "ainda_nao"
              ? "ainda não"
              : "sem leitura";
        return (
          <span key={k} className="rounded-[7px] bg-raised px-2 py-1 text-center text-[0.75rem] leading-tight" title={x?.como === "interpolado" ? "calculado entre duas leituras" : undefined}>
            <span className="block text-faint">{rotulo}</span>
            <span className="font-display text-[0.9rem] tabular">{texto}</span>
          </span>
        );
      })}
    </div>
  );
}

function VideosDaConta({ contaId }: { contaId: string }) {
  const nums = useCarregar(() => api.numerosDaConta(contaId), [contaId]);
  const d: NumerosConta | null = nums.dados;
  if (nums.erro && !d) return <Erro>{nums.erro}</Erro>;
  if (!d) return <Carregando />;
  if (d.publicacoes.length === 0) return <p className="text-sm text-muted">Nenhum vídeo publicado lido ainda nesta conta.</p>;
  return (
    <div className="space-y-2">
      <p className="text-[0.8rem] text-muted">
        Régua: a mediana da própria conta{" "}
        {d.mediana_visualizacoes != null ? (
          <span className="font-semibold text-ink">{numero(d.mediana_visualizacoes)} visualizações</span>
        ) : (
          "(precisa de pelo menos 5 vídeos com número)"
        )}
        . Promissor = 3 vezes a mediana em 72 h; vencedor = vende acima da mediana em 7 dias. Réguas estimadas, a calibrar.
      </p>
      <ul className="divide-y divide-line">
        {d.publicacoes.map((p) => (
          <li key={p.id} className="flex flex-wrap items-center gap-3 py-2">
            <div className="min-w-[10rem] flex-1">
              <a href={p.endereco} target="_blank" rel="noreferrer" className="line-clamp-1 text-sm font-semibold hover:text-accent">
                {p.titulo || p.endereco || "vídeo"}
              </a>
              <div className="text-[0.75rem] text-muted">
                {p.publicado_em ? data(p.publicado_em) : "sem data"}
                {p.origem === "descoberta" && ", achado na conta (não veio da fábrica)"}
                {p.job_id && (
                  <>
                    ,{" "}
                    <Link className="text-accent underline" to={`/trabalho/${p.job_id}`}>
                      vídeo da fábrica
                    </Link>
                  </>
                )}
              </div>
            </div>
            <span className="font-display text-lg tabular">{numero(p.visualizacoes)}</span>
            {p.leitura?.vezes_a_mediana != null && (
              <span className="text-sm tabular text-accent-strong">{p.leitura.vezes_a_mediana.toLocaleString("pt-BR")}× a mediana</span>
            )}
            <Marcos p={p} />
            <SeloDesempenho p={p} />
            {(p.vendas ?? 0) > 0 && (
              <span className="text-sm tabular text-emerald-200">
                {p.vendas} vendas, {brl(p.comissao_brl ?? 0)} de comissão
              </span>
            )}
          </li>
        ))}
      </ul>
    </div>
  );
}

// ------------------------------------------------------------------ aprovação

function Pendentes({ slug }: { slug: string }) {
  const pend = useCarregar(() => api.publicacoesPendentes(slug), [slug]);
  const [erro, setErro] = useState<string | null>(null);
  const [ocupado, setOcupado] = useState(false);
  const lista = pend.dados ?? [];
  if (lista.length === 0) return null;
  async function agir(fn: () => Promise<unknown>) {
    setOcupado(true);
    setErro(null);
    try {
      await fn();
      await pend.recarregar();
    } catch (e) {
      setErro(mensagem(e));
    } finally {
      setOcupado(false);
    }
  }
  return (
    <section className="space-y-3 rounded-[14px] border-2 border-violet-400/40 bg-violet-400/[0.07] p-4" aria-labelledby="tit-pend">
      <h2 id="tit-pend" className="text-[1.25rem] font-semibold text-violet-100">
        Esperando você ({lista.length})
      </h2>
      <p className="text-sm text-violet-100">Nada sai sem a sua aprovação. Selo “feito com IA” e aviso de publicidade vão ligados.</p>
      <Erro onFechar={() => setErro(null)}>{erro}</Erro>
      <ul className="grid gap-3 md:grid-cols-2 xl:grid-cols-3">
        {lista.map((p) => (
          <li key={p.id} className="flex gap-3 rounded-[12px] border border-line bg-panel p-3">
            {p.job_id && (
              <Link to={`/trabalho/${p.job_id}`} className="w-20 shrink-0">
                <img src={api.miniaturaUrl(p.job_id)} alt="" className="aspect-[9/16] w-full rounded-[8px] object-cover" />
              </Link>
            )}
            <div className="min-w-0 flex-1 space-y-1.5 text-sm">
              <div className="font-semibold">{nomeRede(p.rede)}</div>
              <div className="text-[0.8rem] text-muted">
                {p.estado === "aguardando_aprovacao"
                  ? "Esperando aprovação"
                  : p.estado === "aprovada"
                    ? "Aprovada, falta enviar"
                    : p.estado === "manual"
                      ? "Na pasta pronta: poste no app e cole o link no vídeo"
                      : `Deu erro: ${p.erro}`}
              </div>
              {p.legenda && <p className="line-clamp-2 text-[0.8rem]">{p.legenda}</p>}
              <div className="flex flex-wrap gap-1.5">
                {p.estado === "aguardando_aprovacao" && (
                  <button type="button" className="btn btn-approve btn-small" disabled={ocupado} onClick={() => void agir(() => api.aprovarPublicacao(p.id))}>
                    Aprovar
                  </button>
                )}
                {p.estado === "aprovada" && (
                  <button
                    type="button"
                    className="btn btn-primary btn-small"
                    disabled={ocupado}
                    onClick={() => {
                      if (window.confirm("Enviar este vídeo para a conta agora?")) void agir(() => api.enviarPublicacao(p.id));
                    }}
                  >
                    Enviar
                  </button>
                )}
                <button type="button" className="btn btn-ghost btn-small" disabled={ocupado} onClick={() => void agir(() => api.cancelarPublicacao(p.id))}>
                  Cancelar
                </button>
              </div>
            </div>
          </li>
        ))}
      </ul>
    </section>
  );
}

// ------------------------------------------------------------------ números agrupados

function Numeros({ slug }: { slug: string }) {
  const [por, setPor] = useState("conta");
  const nums = useCarregar(() => api.numerosDoProjeto(slug, por), [slug, por]);
  const nomes = useCarregar(async () => {
    const [contas, campanhas, ofertas, formatos] = await Promise.all([
      api.contas(slug).catch(() => []),
      api.campanhas(slug).catch(() => []),
      api.ofertas(slug).catch(() => []),
      api.formatos().catch(() => []),
    ]);
    const m: Record<string, string> = {};
    for (const c of contas) m[c.id] = `${c.arroba} (${nomeRede(c.rede)})`;
    for (const c of campanhas) m[c.id] = c.nome || `${c.oferta_nome} × ${c.formato_nome}`;
    for (const o of ofertas) m[o.id] = o.nome;
    for (const f of formatos) m[f.id] = f.nome;
    return m;
  }, [slug]);
  const grupos = nums.dados?.grupos ?? [];
  const nome = (k: string) => (k === "(sem)" ? "Sem ligação (vídeo achado na conta)" : (nomes.dados?.[k] ?? k));

  return (
    <section className="space-y-3" aria-labelledby="tit-numeros">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <h2 id="tit-numeros" className="text-[1.25rem] font-semibold">
          Números
        </h2>
        <div role="tablist" aria-label="Agrupar por" className="inline-flex overflow-hidden rounded-[9px] border border-line-strong">
          {AGRUPAR.map((a) => (
            <button
              key={a.id}
              type="button"
              role="tab"
              aria-selected={por === a.id}
              onClick={() => setPor(a.id)}
              className={`border-l border-line-strong px-3 py-1.5 text-sm first:border-l-0 ${por === a.id ? "bg-accent-fill text-white" : "bg-raised hover:bg-accent-soft"}`}
            >
              {a.rotulo}
            </button>
          ))}
        </div>
      </div>
      <Erro>{nums.erro}</Erro>
      {nums.dados && grupos.length === 0 && <p className="text-sm text-muted">Ainda não há vídeo publicado com número neste projeto.</p>}
      {grupos.length > 0 && (
        <div className="overflow-x-auto rounded-[12px] border border-line">
          <table className="w-full min-w-[44rem] text-left text-sm">
            <thead className="bg-paper text-[0.78rem] text-muted">
              <tr>
                <th className="px-3 py-2 font-semibold">{AGRUPAR.find((a) => a.id === por)?.rotulo}</th>
                <th className="px-3 py-2 text-right font-semibold">Vídeos</th>
                <th className="px-3 py-2 text-right font-semibold">Visualizações</th>
                <th className="px-3 py-2 text-right font-semibold">Curtidas</th>
                <th className="px-3 py-2 text-right font-semibold">Vendas</th>
                <th className="px-3 py-2 text-right font-semibold">Comissão</th>
                <th className="px-3 py-2 text-right font-semibold">Promissores</th>
                <th className="px-3 py-2 text-right font-semibold">Vencedores</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-line">
              {grupos.map((g) => (
                <tr key={g.chave}>
                  <td className="px-3 py-2">
                    {por === "trabalho" && g.chave !== "(sem)" ? (
                      <Link to={`/trabalho/${g.chave}`} className="text-accent underline">
                        Abrir o vídeo
                      </Link>
                    ) : (
                      nome(g.chave)
                    )}
                    {g.sem_numero > 0 && <span className="ml-1 text-[0.75rem] text-muted">({g.sem_numero} sem número)</span>}
                  </td>
                  <td className="px-3 py-2 text-right tabular">{g.publicacoes}</td>
                  <td className="px-3 py-2 text-right font-display text-base tabular">{numero(g.visualizacoes)}</td>
                  <td className="px-3 py-2 text-right tabular">{numero(g.curtidas)}</td>
                  <td className="px-3 py-2 text-right tabular">{g.vendas}</td>
                  <td className="px-3 py-2 text-right tabular">{brl(g.comissao_brl)}</td>
                  <td className="px-3 py-2 text-right tabular text-amber-200">{g.promissores || ""}</td>
                  <td className="px-3 py-2 text-right tabular text-emerald-200">{g.vencedores || ""}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      {nums.dados && nums.dados.vendas_sem_video.quantidade > 0 && (
        <p className="text-sm text-muted">
          {nums.dados.vendas_sem_video.quantidade} vendas ainda sem vídeo ligado ({brl(nums.dados.vendas_sem_video.comissao_brl)} de
          comissão).
        </p>
      )}
    </section>
  );
}

// ------------------------------------------------------------------ vendas

function ImportarVendas({ slug }: { slug: string }) {
  const [plataforma, setPlataforma] = useState("shopee");
  const [arquivo, setArquivo] = useState<File | null>(null);
  const [erro, setErro] = useState<string | null>(null);
  const [resultado, setResultado] = useState<string | null>(null);
  const [ocupado, setOcupado] = useState(false);
  return (
    <section className="panel space-y-3 p-4" aria-labelledby="tit-vendas">
      <h2 id="tit-vendas" className="text-[1.15rem] font-semibold">
        Importar relatório de vendas
      </h2>
      <p className="text-sm text-muted">
        Baixe o relatório de pedidos ou comissões da plataforma (arquivo CSV) e envie aqui. A fábrica liga cada venda ao vídeo
        quando consegue.
      </p>
      <form
        className="flex flex-wrap items-end gap-3"
        onSubmit={async (e) => {
          e.preventDefault();
          if (!arquivo) return;
          setOcupado(true);
          setErro(null);
          setResultado(null);
          try {
            const r = await api.importarVendas(slug, arquivo, plataforma);
            const x = r as { novas?: number; atualizadas?: number; ignoradas?: number; ligadas_a_video?: number };
            setResultado(
              `Pronto: ${x.novas ?? 0} vendas novas, ${x.atualizadas ?? 0} atualizadas, ${x.ignoradas ?? 0} linhas sem valor ignoradas; ${x.ligadas_a_video ?? 0} ligadas a vídeo.`,
            );
          } catch (err) {
            setErro(mensagem(err));
          } finally {
            setOcupado(false);
          }
        }}
      >
        <label className="text-sm">
          <span className="field-label">Plataforma</span>
          <select className="input w-44" value={plataforma} onChange={(e) => setPlataforma(e.target.value)}>
            <option value="shopee">Shopee</option>
            <option value="tiktok_shop">TikTok Shop</option>
            <option value="mercado_livre">Mercado Livre</option>
            <option value="outra">Outra</option>
          </select>
        </label>
        <label className="text-sm">
          <span className="field-label">Arquivo CSV</span>
          <input type="file" accept=".csv,text/csv" onChange={(e) => setArquivo(e.target.files?.[0] ?? null)} />
        </label>
        <button type="submit" className="btn btn-primary" disabled={ocupado || !arquivo}>
          {ocupado ? "Importando…" : "Importar"}
        </button>
      </form>
      <Erro>{erro}</Erro>
      {resultado && <p className="text-sm text-emerald-200">{resultado}</p>}
    </section>
  );
}
