// Aba "Campanhas" do projeto (SPEC-020, seções 3.6 e 3.7): oferta × formato × contas, e os lotes
// de N vídeos de cada campanha, com a situação e o custo de cada trabalho.
import { useEffect, useState, type FormEvent } from "react";
import { Link } from "react-router-dom";
import { api, type Campanha, type FormatoApi, type Lote, type ProjetoCompleto, type Qualidade } from "../api";
import { VazioBonito } from "../componentes";
import { bloqueioSimples } from "../formatos";
import { brl, data, usd } from "../texto";
import { Carregando, Erro, EvidenciaSelo, mensagem, useCarregar } from "../ui";

const ROTULO_ESTADO_ITEM: Record<string, string> = {
  rascunho: "Rascunho",
  na_fila: "Na fila",
  rodando: "Fazendo",
  esperando_voce: "Esperando você",
  parado: "Parado",
  falhou: "Deu erro",
  pronto: "Pronto",
};

const COR_ESTADO_ITEM: Record<string, string> = {
  rascunho: "bg-white/[0.07] text-slate-300 ring-white/15",
  na_fila: "bg-white/[0.07] text-slate-300 ring-white/15",
  rodando: "bg-accent-soft text-accent-strong ring-accent/40",
  esperando_voce: "bg-violet-400/15 text-violet-200 ring-violet-400/40",
  parado: "bg-orange-400/15 text-orange-200 ring-orange-400/40",
  falhou: "bg-red-400/15 text-red-200 ring-red-400/40",
  pronto: "bg-emerald-400/15 text-emerald-200 ring-emerald-400/40",
};

const ROTULO_SITUACAO_LOTE: Record<string, string> = {
  rascunho: "Rascunho (nada criado ainda)",
  cancelado: "Cancelado",
  rodando: "Em produção",
  esperando_voce: "Esperando você",
  concluido: "Pronto",
  com_falha: "Com falha",
};

function SeloItem({ estado }: { estado: string }) {
  return (
    <span
      className={`inline-flex rounded-full px-2 py-0.5 text-[0.75rem] font-semibold ring-1 ring-inset ${COR_ESTADO_ITEM[estado] ?? COR_ESTADO_ITEM.rascunho}`}
    >
      {ROTULO_ESTADO_ITEM[estado] ?? estado}
    </span>
  );
}

export default function Campanhas({ p }: { p: ProjetoCompleto }) {
  const lista = useCarregar(() => api.campanhas(p.slug), [p.slug]);
  const formatos = useCarregar(() => api.formatos().catch(() => [] as FormatoApi[]), []);
  const qualidades = useCarregar(() => api.qualidades().catch(() => [] as Qualidade[]), []);
  const [criando, setCriando] = useState(false);
  const [aberta, setAberta] = useState<string | null>(null);

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <p className="max-w-[70ch] text-sm text-muted">
          Uma campanha junta o que você vende (oferta), o jeito do vídeo (formato) e onde vai postar (contas). Dentro
          dela você pede lotes: vários vídeos de uma vez, com o custo antes de começar.
        </p>
        {!criando && (
          <button type="button" className="btn btn-primary" onClick={() => setCriando(true)}>
            Nova campanha
          </button>
        )}
      </div>

      {criando && (
        <NovaCampanha
          p={p}
          formatos={formatos.dados ?? []}
          qualidades={qualidades.dados ?? []}
          onCriada={async (c) => {
            setCriando(false);
            await lista.recarregar();
            setAberta(c.id);
          }}
          onCancelar={() => setCriando(false)}
        />
      )}

      <Erro>{lista.erro}</Erro>
      {lista.carregando && !lista.dados && <Carregando />}
      {lista.dados && lista.dados.length === 0 && !criando && (
        <VazioBonito
          titulo="Nenhuma campanha ainda"
          acao={
            <button type="button" className="btn btn-primary" onClick={() => setCriando(true)}>
              Criar a primeira campanha
            </button>
          }
        >
          Antes, cadastre pelo menos uma oferta na aba Ofertas. As contas são opcionais.
        </VazioBonito>
      )}
      <ul className="space-y-3">
        {(lista.dados ?? []).map((c) => (
          <CartaoCampanha
            key={c.id}
            c={c}
            p={p}
            formato={formatos.dados?.find((f) => f.id === c.formato) ?? null}
            qualidades={qualidades.dados ?? []}
            aberta={aberta === c.id}
            onAbrir={() => setAberta(aberta === c.id ? null : c.id)}
          />
        ))}
      </ul>
    </div>
  );
}

function CartaoCampanha({
  c,
  p,
  formato,
  qualidades,
  aberta,
  onAbrir,
}: {
  c: Campanha;
  p: ProjetoCompleto;
  formato: FormatoApi | null;
  qualidades: Qualidade[];
  aberta: boolean;
  onAbrir: () => void;
}) {
  const nomeQualidade = qualidades.find((q) => q.id === c.qualidade_efetiva)?.nome ?? c.qualidade_efetiva;
  const pronto = c.formato_situacao === "pronto";
  return (
    <li className="panel overflow-hidden">
      <button
        type="button"
        onClick={onAbrir}
        aria-expanded={aberta}
        className="flex w-full flex-wrap items-center gap-x-5 gap-y-2 px-4 py-3 text-left hover:bg-raised"
      >
        <div className="min-w-[14rem] flex-1">
          <div className="font-display text-lg font-semibold">{c.nome || `${c.oferta_nome} × ${c.formato_nome}`}</div>
          <div className="text-[0.85rem] text-muted">
            {c.oferta_nome}, {c.formato_nome}
            {c.contas_detalhe.length > 0 && `, ${c.contas_detalhe.map((x) => x.arroba).join(", ")}`}
          </div>
        </div>
        {!pronto && (
          <span className="rounded-full bg-raised px-2 py-0.5 text-[0.75rem] font-semibold text-ink ring-1 ring-line-strong">
            Formato em construção
          </span>
        )}
        <span className="text-sm text-muted">
          Qualidade: <span className="font-semibold text-ink">{nomeQualidade}</span>
          {c.qualidade == null && " (do projeto)"}
        </span>
        <span className="text-sm text-muted tabular">
          {c.lotes_total} {c.lotes_total === 1 ? "lote" : "lotes"}
        </span>
        <span aria-hidden="true" className={`text-muted transition-transform ${aberta ? "rotate-90" : ""}`}>
          ›
        </span>
      </button>
      {aberta && (
        <div className="space-y-4 border-t border-line px-4 py-4">
          <Lotes c={c} p={p} formato={formato} qualidades={qualidades} />
        </div>
      )}
    </li>
  );
}

// ------------------------------------------------------------------ lotes

function Lotes({
  c,
  p,
  formato,
  qualidades,
}: {
  c: Campanha;
  p: ProjetoCompleto;
  formato: FormatoApi | null;
  qualidades: Qualidade[];
}) {
  const lotes = useCarregar(() => api.lotesDaCampanha(c.id), [c.id]);
  const [aberto, setAberto] = useState<string | null>(null);
  const pronto = c.formato_situacao === "pronto";
  const bloqueio = bloqueioSimples(formato?.bloqueio);

  return (
    <div className="grid gap-5 xl:grid-cols-[1fr_24rem]">
      <div className="min-w-0 space-y-3">
        <h3 className="text-base font-semibold">Lotes desta campanha</h3>
        <Erro>{lotes.erro}</Erro>
        {lotes.carregando && !lotes.dados && <Carregando />}
        {lotes.dados && lotes.dados.length === 0 && <p className="text-sm text-muted">Nenhum lote ainda.</p>}
        <ul className="space-y-2">
          {(lotes.dados ?? []).map((l) => (
            <li key={l.id} className="rounded-[10px] border border-line bg-paper">
              <button
                type="button"
                className="flex w-full flex-wrap items-center gap-x-4 gap-y-1 px-3 py-2 text-left text-sm hover:bg-raised"
                onClick={() => setAberto(aberto === l.id ? null : l.id)}
                aria-expanded={aberto === l.id}
              >
                <span className="font-semibold">
                  {l.quantidade} {l.quantidade === 1 ? "vídeo" : "vídeos"}
                </span>
                <span className="text-muted">{ROTULO_SITUACAO_LOTE[l.situacao] ?? l.situacao}</span>
                <span className="text-muted">{qualidades.find((q) => q.id === l.qualidade)?.nome ?? l.qualidade}</span>
                <span className="ml-auto tabular">{brl(l.custo_brl)}</span>
                <span className="text-[0.78rem] text-muted">{data(l.criado_em)}</span>
              </button>
              {aberto === l.id && <DetalheLote id={l.id} onMudou={lotes.recarregar} />}
            </li>
          ))}
        </ul>
      </div>
      <div>
        {pronto ? (
          <PedirLote c={c} p={p} formato={formato} qualidades={qualidades} onPedido={async (l) => { await lotes.recarregar(); setAberto(l.id); }} />
        ) : (
          <div className="rounded-[10px] border border-line bg-paper p-3 text-sm text-muted">
            O formato desta campanha ainda está em construção, então ainda não dá para pedir vídeos.
            {bloqueio && <> Falta: {bloqueio}.</>}
          </div>
        )}
      </div>
    </div>
  );
}

function PedirLote({
  c,
  p,
  formato,
  qualidades,
  onPedido,
}: {
  c: Campanha;
  p: ProjetoCompleto;
  formato: FormatoApi | null;
  qualidades: Qualidade[];
  onPedido: (l: Lote) => Promise<void>;
}) {
  const precisaFonte = !!formato?.precisa_de_fonte;
  const [quantidade, setQuantidade] = useState(3);
  const [qualidade, setQualidade] = useState(c.qualidade_efetiva || "padrao");
  const [fontes, setFontes] = useState<Set<string>>(new Set());
  const [teto, setTeto] = useState("");
  const [rascunho, setRascunho] = useState<Lote | null>(null);
  const [erro, setErro] = useState<string | null>(null);
  const [ocupado, setOcupado] = useState(false);

  // Mudou o pedido: o rascunho antigo não vale mais (é cancelado no servidor).
  function mudou() {
    if (rascunho) void api.cancelarLote(rascunho.id).catch(() => {});
    setRascunho(null);
  }

  async function calcular(e: FormEvent) {
    e.preventDefault();
    setOcupado(true);
    setErro(null);
    const tetoNum = teto.trim() ? Number(teto.replace(",", ".")) : null;
    try {
      const l = await api.pedirLote(c.id, {
        qualidade,
        ...(precisaFonte ? { itens: [...fontes].map((fonte_id) => ({ fonte_id })) } : { quantidade }),
        teto_por_video_usd: tetoNum != null && Number.isFinite(tetoNum) ? tetoNum : null,
        confirmar: false,
      });
      setRascunho(l);
    } catch (err) {
      setErro(mensagem(err));
    } finally {
      setOcupado(false);
    }
  }

  async function confirmar() {
    if (!rascunho) return;
    setOcupado(true);
    setErro(null);
    try {
      const l = await api.confirmarLote(rascunho.id, true);
      setRascunho(null);
      await onPedido(l);
    } catch (err) {
      setErro(mensagem(err));
    } finally {
      setOcupado(false);
    }
  }

  return (
    <form onSubmit={calcular} className="space-y-3 rounded-[12px] border border-line bg-paper p-3" aria-label="Pedir lote">
      <h3 className="font-display text-lg font-semibold">Pedir vídeos</h3>
      {precisaFonte ? (
        <fieldset>
          <legend className="field-label">Um vídeo para cada vídeo de origem marcado</legend>
          {p.fontes.length === 0 && (
            <p className="text-sm text-amber-200">
              Este formato parte de um vídeo de origem e o projeto não tem nenhum.{" "}
              <Link className="underline" to={`/projeto/${p.slug}/fontes/enviar`}>
                Enviar um vídeo
              </Link>
            </p>
          )}
          <div className="max-h-48 space-y-1 overflow-y-auto">
            {p.fontes.map((f) => (
              <label key={f.id} className="flex items-center gap-2 text-sm">
                <input
                  type="checkbox"
                  checked={fontes.has(f.id)}
                  onChange={() => {
                    mudou();
                    setFontes((a) => {
                      const n = new Set(a);
                      if (n.has(f.id)) n.delete(f.id);
                      else n.add(f.id);
                      return n;
                    });
                  }}
                />
                <span className="truncate">{f.titulo}</span>
              </label>
            ))}
          </div>
        </fieldset>
      ) : (
        <div>
          <label htmlFor={`qtd-${c.id}`} className="field-label">
            Quantos vídeos
          </label>
          <input
            id={`qtd-${c.id}`}
            type="number"
            min={1}
            max={50}
            className="input w-28"
            value={quantidade}
            onChange={(e) => {
              mudou();
              setQuantidade(Math.max(1, Math.min(50, Number(e.target.value) || 1)));
            }}
          />
        </div>
      )}
      {qualidades.length > 0 && (
        <fieldset>
          <legend className="field-label">Qualidade</legend>
          <div className="grid gap-1.5">
            {qualidades.map((q) => (
              <label
                key={q.id}
                className={`cursor-pointer rounded-[9px] border p-2 text-sm ${qualidade === q.id ? "border-accent bg-accent-soft/70" : "border-line hover:border-line-strong"}`}
              >
                <input
                  type="radio"
                  name={`qual-${c.id}`}
                  value={q.id}
                  checked={qualidade === q.id}
                  onChange={() => {
                    mudou();
                    setQualidade(q.id);
                  }}
                  className="mr-1.5"
                />
                <span className="font-semibold">{q.nome}</span>
                <span className="mt-0.5 block text-[0.78rem] text-muted">{q.descricao}</span>
              </label>
            ))}
          </div>
        </fieldset>
      )}
      <div>
        <label htmlFor={`teto-${c.id}`} className="field-label">
          Teto por vídeo (US$) <span className="font-normal text-muted">(opcional)</span>
        </label>
        <input
          id={`teto-${c.id}`}
          className="input w-32"
          inputMode="decimal"
          value={teto}
          onChange={(e) => {
            mudou();
            setTeto(e.target.value);
          }}
          placeholder="ex.: 0,50"
        />
        <p className="field-help">Se um vídeo for passar disso, ele para e espera você.</p>
      </div>
      <Erro>{erro}</Erro>
      {!rascunho ? (
        <button
          type="submit"
          className="btn btn-secondary w-full"
          disabled={ocupado || (precisaFonte && fontes.size === 0)}
        >
          {ocupado ? "Calculando…" : "Ver o custo antes de começar"}
        </button>
      ) : (
        <div className="space-y-2 rounded-[10px] border border-accent/50 bg-accent-soft/40 p-3">
          <p className="text-[0.8rem] text-muted">Custo estimado (pela tabela do formato; o real aparece por vídeo):</p>
          <p className="font-display text-xl tabular">{rascunho.estimativa?.texto ?? "sem estimativa"}</p>
          {rascunho.avisos.map((a) => (
            <p key={a} className="text-[0.82rem] text-amber-200">
              {a}
            </p>
          ))}
          <div className="flex gap-2">
            <button type="button" className="btn btn-primary flex-1" disabled={ocupado} onClick={() => void confirmar()}>
              {ocupado ? "Criando…" : `Começar ${rascunho.quantidade} ${rascunho.quantidade === 1 ? "vídeo" : "vídeos"}`}
            </button>
            <button type="button" className="btn btn-secondary" disabled={ocupado} onClick={mudou}>
              Desistir
            </button>
          </div>
        </div>
      )}
    </form>
  );
}

function DetalheLote({ id, onMudou }: { id: string; onMudou: () => Promise<void> }) {
  const lote = useCarregar(() => api.lote(id), [id]);
  const l = lote.dados;
  const andando = l?.situacao === "rodando";
  const { recarregar } = lote;
  useEffect(() => {
    if (!andando) return;
    const h = window.setInterval(() => void recarregar(), 10_000);
    return () => window.clearInterval(h);
  }, [andando, recarregar]);
  const [erro, setErro] = useState<string | null>(null);

  if (lote.erro && !l) return <div className="p-3"><Erro>{lote.erro}</Erro></div>;
  if (!l) return <div className="p-3"><Carregando /></div>;
  return (
    <div className="space-y-3 border-t border-line p-3">
      <div className="flex flex-wrap items-center gap-3 text-sm">
        <EvidenciaSelo evidencia={l.evidencia || "nenhuma"} />
        <span>
          Custo real: <span className="font-semibold tabular">{brl(l.custo_brl)}</span>{" "}
          <span className="text-muted tabular">({usd(l.custo_usd)})</span>
        </span>
        {l.custo_simulado_usd > 0 && (
          <span className="text-muted tabular">simulação: {usd(l.custo_simulado_usd)} (não é gasto)</span>
        )}
        {l.estimativa?.texto && <span className="text-muted">estimado: {l.estimativa.texto}</span>}
        {l.estado === "rascunho" && (
          <button
            type="button"
            className="btn btn-ghost btn-small ml-auto"
            onClick={async () => {
              try {
                await api.cancelarLote(l.id);
                await onMudou();
              } catch (e) {
                setErro(mensagem(e));
              }
            }}
          >
            Cancelar rascunho
          </button>
        )}
      </div>
      <Erro>{erro}</Erro>
      {l.avisos.map((a) => (
        <p key={a} className="text-[0.82rem] text-amber-200">
          {a}
        </p>
      ))}
      <ul className="grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-4">
        {(l.itens ?? []).map((it) => {
          const conteudo = (
            <>
              <div
                className={`relative aspect-[9/16] overflow-hidden rounded-[10px] bg-stage ring-1 ${it.evidencia === "simulado" ? "ring-2 ring-ev-simulado" : "ring-line"}`}
              >
                {it.job_id && (
                  <img src={api.miniaturaUrl(it.job_id)} alt="" loading="lazy" className="h-full w-full object-cover" />
                )}
                <div className="absolute left-1.5 top-1.5">
                  <EvidenciaSelo evidencia={it.evidencia || "nenhuma"} />
                </div>
                <div className="absolute bottom-1.5 left-1.5">
                  <SeloItem estado={it.estado} />
                </div>
              </div>
              <div className="mt-1 flex justify-between text-[0.8rem]">
                <span className="text-muted">Vídeo {it.ordem}</span>
                <span className="tabular">{brl(it.custo_brl)}</span>
              </div>
              {it.erro && <p className="text-[0.75rem] text-red-200">{it.erro}</p>}
            </>
          );
          return (
            <li key={it.id}>
              {it.job_id ? (
                <Link to={`/trabalho/${it.job_id}`} className="block hover:opacity-90">
                  {conteudo}
                </Link>
              ) : (
                conteudo
              )}
            </li>
          );
        })}
      </ul>
    </div>
  );
}

// ------------------------------------------------------------------ nova campanha

function NovaCampanha({
  p,
  formatos,
  qualidades,
  onCriada,
  onCancelar,
}: {
  p: ProjetoCompleto;
  formatos: FormatoApi[];
  qualidades: Qualidade[];
  onCriada: (c: Campanha) => Promise<void>;
  onCancelar: () => void;
}) {
  const ofertas = useCarregar(() => api.ofertas(p.slug), [p.slug]);
  const contas = useCarregar(() => api.contas(p.slug), [p.slug]);
  const [ofertaId, setOfertaId] = useState("");
  const [formato, setFormato] = useState("");
  const [escolhidas, setEscolhidas] = useState<Set<string>>(new Set());
  const [qualidade, setQualidade] = useState("");
  const [nome, setNome] = useState("");
  const [erro, setErro] = useState<string | null>(null);
  const [ocupado, setOcupado] = useState(false);
  const ordenados = [...formatos].sort(
    (a, b) => Number(b.situacao === "pronto") - Number(a.situacao === "pronto") || a.ordem - b.ordem,
  );

  async function enviar(e: FormEvent) {
    e.preventDefault();
    setOcupado(true);
    setErro(null);
    try {
      const c = await api.criarCampanha(p.slug, {
        oferta_id: ofertaId,
        formato,
        contas: [...escolhidas],
        nome: nome.trim(),
        qualidade: qualidade || null,
      });
      await onCriada(c);
    } catch (err) {
      setErro(mensagem(err));
      setOcupado(false);
    }
  }

  return (
    <form onSubmit={enviar} className="panel space-y-4 p-4" aria-label="Nova campanha">
      <h2 className="text-lg font-semibold">Nova campanha</h2>
      {ofertas.dados && ofertas.dados.length === 0 && (
        <p className="rounded-md border border-amber-400/40 bg-amber-400/10 px-3 py-2 text-sm text-amber-100">
          Este projeto ainda não tem oferta.{" "}
          <Link className="underline" to={`/projeto/${p.slug}/ofertas`}>
            Cadastre uma oferta
          </Link>{" "}
          primeiro.
        </p>
      )}
      <div className="grid gap-4 sm:grid-cols-2">
        <div>
          <label htmlFor="cp-oferta" className="field-label">
            O que vender (oferta)
          </label>
          <select id="cp-oferta" className="input" value={ofertaId} onChange={(e) => setOfertaId(e.target.value)} required>
            <option value="">Escolha…</option>
            {(ofertas.dados ?? []).map((o) => (
              <option key={o.id} value={o.id}>
                {o.nome}
              </option>
            ))}
          </select>
        </div>
        <div>
          <label htmlFor="cp-formato" className="field-label">
            Formato do vídeo
          </label>
          <select id="cp-formato" className="input" value={formato} onChange={(e) => setFormato(e.target.value)} required>
            <option value="">Escolha…</option>
            {ordenados.map((f) => (
              <option key={f.id} value={f.id}>
                {f.nome}
                {f.situacao === "pronto" ? "" : " (em construção)"}
              </option>
            ))}
          </select>
          <p className="field-help">Formato em construção pode ser planejado, mas ainda não gera vídeos.</p>
        </div>
      </div>
      {contas.dados && contas.dados.length > 0 && (
        <fieldset>
          <legend className="field-label">Onde vai postar (contas)</legend>
          <div className="flex flex-wrap gap-2">
            {contas.dados.map((ct) => (
              <label
                key={ct.id}
                className={`cursor-pointer rounded-full border px-3 py-1 text-sm ${escolhidas.has(ct.id) ? "border-accent bg-accent-soft/70" : "border-line"}`}
              >
                <input
                  type="checkbox"
                  className="mr-1.5"
                  checked={escolhidas.has(ct.id)}
                  onChange={() =>
                    setEscolhidas((a) => {
                      const n = new Set(a);
                      if (n.has(ct.id)) n.delete(ct.id);
                      else n.add(ct.id);
                      return n;
                    })
                  }
                />
                {ct.arroba} <span className="text-muted">({ct.rede})</span>
              </label>
            ))}
          </div>
        </fieldset>
      )}
      <div className="grid gap-4 sm:grid-cols-2">
        <div>
          <label htmlFor="cp-qual" className="field-label">
            Qualidade
          </label>
          <select id="cp-qual" className="input" value={qualidade} onChange={(e) => setQualidade(e.target.value)}>
            <option value="">A do projeto (padrões)</option>
            {qualidades.map((q) => (
              <option key={q.id} value={q.id}>
                {q.nome}
              </option>
            ))}
          </select>
        </div>
        <div>
          <label htmlFor="cp-nome" className="field-label">
            Nome <span className="font-normal text-muted">(opcional)</span>
          </label>
          <input id="cp-nome" className="input" value={nome} onChange={(e) => setNome(e.target.value)} placeholder="Ex.: Mop na Shopee" />
        </div>
      </div>
      <Erro>{erro}</Erro>
      <div className="flex gap-2">
        <button type="submit" className="btn btn-primary" disabled={ocupado || !ofertaId || !formato}>
          {ocupado ? "Criando…" : "Criar campanha"}
        </button>
        <button type="button" className="btn btn-secondary" onClick={onCancelar}>
          Cancelar
        </button>
      </div>
    </form>
  );
}
