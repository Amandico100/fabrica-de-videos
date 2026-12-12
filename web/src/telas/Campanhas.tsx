// Aba "Campanhas" do projeto (SPEC-020, seções 3.6 e 3.7): oferta × formato × contas, e os lotes
// de N vídeos de cada campanha, com a situação e o custo de cada trabalho.
import { useEffect, useState, type FormEvent } from "react";
import { Link } from "react-router-dom";
import {
  api,
  type Campanha,
  type FormatoApi,
  type ItemLote,
  type Lote,
  type ProjetoCompleto,
  type Qualidade,
  type ResultadoPasta,
} from "../api";
import { VazioBonito, useOrigensMiniatura } from "../componentes";
import { EstrategiaCampanha } from "../estrategia";
import { EscolhaEstilo, SeletorOferta } from "../loja";
import { bloqueioSimples } from "../formatos";
import { brl, data, usd } from "../texto";
import { Carregando, Erro, EvidenciaSelo, mensagem, useCarregar } from "../ui";

const ROTULO_ESTADO_ITEM: Record<string, string> = {
  rascunho: "Rascunho",
  na_fila: "Na fila",
  rodando: "Fazendo",
  esperando_voce: "Esperando você",
  parado: "Parado",
  pausado: "Pausado",
  falhou: "Deu erro",
  pronto: "Pronto",
};

const COR_ESTADO_ITEM: Record<string, string> = {
  pausado: "bg-sky-400/15 text-sky-200 ring-sky-400/40",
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
  pausado: "Pausado por você",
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
            {c.formato === "achadinhos" && Array.isArray(c.params?.ofertas_ids) && c.params.ofertas_ids.length > 1
              ? `${c.params.ofertas_ids.length} produtos (${c.oferta_nome} e outros)`
              : c.oferta_nome}
            , {c.formato_nome}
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
          <EstrategiaCampanha c={c} />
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
                <span className="text-muted">
                  qualidade {(qualidades.find((q) => q.id === l.qualidade)?.nome ?? l.qualidade).toLowerCase()}
                </span>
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
  // Achadinhos é uma lista de produtos: o lote leva as ofertas do vídeo (as da campanha, se ela
  // já tem; senão a oferta da campanha entra primeiro e você completa).
  const ehAchadinhos = c.formato === "achadinhos";
  const daCampanha = Array.isArray(c.params?.ofertas_ids) ? (c.params.ofertas_ids as string[]) : [];
  const [ofertasIds, setOfertasIds] = useState<string[]>(daCampanha.length ? daCampanha : c.oferta_id ? [c.oferta_id] : []);
  const ofertasOk = !ehAchadinhos || (ofertasIds.length >= 3 && ofertasIds.length <= 7);
  const [quantidade, setQuantidade] = useState(ehAchadinhos ? 1 : 3);
  const [qualidade, setQualidade] = useState(c.qualidade_efetiva || "padrao");
  const [fontes, setFontes] = useState<Set<string>>(new Set());
  const [teto, setTeto] = useState("");
  const [tetoLote, setTetoLote] = useState("");
  const [rascunho, setRascunho] = useState<Lote | null>(null);
  const [erro, setErro] = useState<string | null>(null);
  const [ocupado, setOcupado] = useState(false);
  const tetoLoteNum = numeroUsd(tetoLote);
  // Loja: um estilo dos textos para todos (o da campanha) ou variar entre alguns, vídeo a vídeo.
  const ehLoja = c.formato === "produto_narrado" || c.formato === "achadinhos";
  const [variarEstilos, setVariarEstilos] = useState<string[]>([]);
  const variando = ehLoja && !precisaFonte && variarEstilos.length >= 2;

  // Mudou o pedido: o rascunho antigo não vale mais (é cancelado no servidor).
  function mudou() {
    if (rascunho) void api.cancelarLote(rascunho.id).catch(() => {});
    setRascunho(null);
    setTetoLote("");
  }

  async function calcular(e: FormEvent) {
    e.preventDefault();
    setOcupado(true);
    setErro(null);
    const tetoNum = teto.trim() ? Number(teto.replace(",", ".")) : null;
    try {
      const l = await api.pedirLote(c.id, {
        qualidade,
        ...(precisaFonte
          ? { itens: [...fontes].map((fonte_id) => ({ fonte_id })) }
          : variando
            ? { itens: Array.from({ length: quantidade }, (_, i) => ({ params: { estilo_visual: variarEstilos[i % variarEstilos.length] } })) }
            : { quantidade }),
        ...(ehAchadinhos ? { params: { ofertas_ids: ofertasIds } } : {}),
        teto_por_video_usd: tetoNum != null && Number.isFinite(tetoNum) ? tetoNum : null,
        confirmar: false,
      });
      setRascunho(l);
      const sugerido = l.estimativa?.teto_sugerido_usd;
      setTetoLote(sugerido != null ? String(sugerido).replace(".", ",") : "");
    } catch (err) {
      setErro(mensagem(err));
    } finally {
      setOcupado(false);
    }
  }

  async function confirmar() {
    if (!rascunho) return;
    if (tetoLoteNum == null) {
      setErro("Escreva o teto do lote em dólares (o máximo que estes vídeos podem gastar juntos).");
      return;
    }
    setOcupado(true);
    setErro(null);
    try {
      const l = await api.confirmarLote(rascunho.id, tetoLoteNum, true);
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
      {ehAchadinhos && (
        <div>
          <SeletorOferta
            slug={p.slug}
            multiplo
            valor={ofertasIds}
            onMudar={(v) => {
              mudou();
              setOfertasIds(Array.isArray(v) ? v : []);
            }}
            rotulo="Produtos do vídeo"
            ajuda="De 3 a 7 ofertas, uma por produto. A ordem dos cliques é a ordem em que aparecem no vídeo."
          />
          {!ofertasOk && (
            <p className="mt-1 text-[0.8rem] text-amber-200">
              Escolha de 3 a 7 ofertas (agora {ofertasIds.length}).
            </p>
          )}
        </div>
      )}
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
      {ehLoja && !precisaFonte && (
        <EstiloDoLote
          estiloCampanha={typeof c.params?.estilo_visual === "string" ? c.params.estilo_visual : ""}
          escolhidos={variarEstilos}
          quantidade={quantidade}
          onMudar={(v) => {
            mudou();
            setVariarEstilos(v);
          }}
        />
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
          disabled={ocupado || (precisaFonte && fontes.size === 0) || !ofertasOk}
        >
          {ocupado ? "Calculando…" : "Ver o custo antes de começar"}
        </button>
      ) : (
        <div className="space-y-2 rounded-[10px] border border-accent/50 bg-accent-soft/40 p-3">
          <p className="text-[0.8rem] text-muted">Custo estimado (pela tabela do formato; o real aparece por vídeo):</p>
          <p className="font-display text-xl tabular">{rascunho.estimativa?.texto ?? "sem estimativa"}</p>
          {rascunho.avisos
            .filter((a) => !/defina o teto do lote/i.test(a))
            .map((a) => (
              <p key={a} className="text-[0.82rem] text-amber-200">
                {a}
              </p>
            ))}
          <div className="rounded-[9px] border border-line-strong bg-canvas/60 p-2.5">
            <label htmlFor={`teto-lote-${c.id}`} className="field-label">
              Teto do lote (US$) <span className="font-normal text-amber-200">obrigatório</span>
            </label>
            <div className="flex items-center gap-2">
              <span className="font-display text-lg text-muted">US$</span>
              <input
                id={`teto-lote-${c.id}`}
                className="input w-32 font-display text-lg tabular"
                inputMode="decimal"
                value={tetoLote}
                onChange={(e) => setTetoLote(e.target.value)}
                aria-describedby={`teto-lote-ajuda-${c.id}`}
              />
            </div>
            <p id={`teto-lote-ajuda-${c.id}`} className="field-help">
              O máximo que os {rascunho.quantidade} vídeos podem gastar juntos. Chegou nele, o lote para e espera você.
              {rascunho.estimativa?.teto_sugerido_usd != null &&
                ` Sugestão pela estimativa: ${usd(rascunho.estimativa.teto_sugerido_usd)}.`}
            </p>
          </div>
          <div className="flex gap-2">
            <button
              type="button"
              className="btn btn-primary flex-1"
              disabled={ocupado || tetoLoteNum == null}
              onClick={() => void confirmar()}
            >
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

/** "Um estilo para todos" (o da campanha) ou "variar entre" alguns estilos, um por vídeo, em rodízio. */
function EstiloDoLote({
  estiloCampanha,
  escolhidos,
  quantidade,
  onMudar,
}: {
  estiloCampanha: string;
  escolhidos: string[];
  quantidade: number;
  onMudar: (v: string[]) => void;
}) {
  const estilos = useCarregar(() => api.estilosLoja(), []);
  const lista = estilos.dados?.estilos ?? [];
  const padrao = estiloCampanha || estilos.dados?.padrao || "";
  const nome = (id: string) => lista.find((e) => e.id === id)?.nome ?? id;
  const [variar, setVariar] = useState(escolhidos.length >= 2);
  return (
    <fieldset className="space-y-1.5">
      <legend className="field-label">Estilo dos textos</legend>
      <div className="grid gap-1.5">
        <label className={`cursor-pointer rounded-[9px] border p-2 text-sm ${!variar ? "border-accent bg-accent-soft/70" : "border-line hover:border-line-strong"}`}>
          <input
            type="radio"
            className="mr-1.5"
            checked={!variar}
            onChange={() => {
              setVariar(false);
              onMudar([]);
            }}
          />
          <span className="font-semibold">Um estilo para todos</span>
          {padrao && <span className="text-muted"> ({nome(padrao)}, o da campanha)</span>}
        </label>
        <label className={`cursor-pointer rounded-[9px] border p-2 text-sm ${variar ? "border-accent bg-accent-soft/70" : "border-line hover:border-line-strong"}`}>
          <input
            type="radio"
            className="mr-1.5"
            checked={variar}
            onChange={() => {
              setVariar(true);
              if (escolhidos.length < 2 && lista.length >= 2) {
                const primeiros = [padrao, ...lista.map((e) => e.id).filter((id) => id !== padrao)].filter(Boolean).slice(0, 3);
                onMudar(primeiros);
              }
            }}
          />
          <span className="font-semibold">Variar entre estilos</span>
          <span className="mt-0.5 block text-[0.78rem] text-muted">Cada vídeo sai com um estilo, em rodízio. Bom para testar qual chama mais atenção.</span>
        </label>
      </div>
      {variar && (
        <div className="flex flex-wrap gap-1.5" role="group" aria-label="Estilos para variar">
          {lista.map((e) => {
            const marcado = escolhidos.includes(e.id);
            return (
              <button
                key={e.id}
                type="button"
                aria-pressed={marcado}
                title={e.descricao}
                onClick={() => onMudar(marcado ? escolhidos.filter((x) => x !== e.id) : [...escolhidos, e.id])}
                className={`rounded-full px-2.5 py-1 text-[0.8rem] font-semibold ring-1 ring-inset ${
                  marcado ? "bg-accent-soft text-accent-strong ring-accent/50" : "bg-white/[0.04] text-muted ring-line hover:text-ink"
                }`}
              >
                {e.nome}
              </button>
            );
          })}
        </div>
      )}
      {variar && escolhidos.length < 2 && <p className="text-[0.78rem] text-amber-200">Marque pelo menos 2 estilos para variar.</p>}
      {variar && escolhidos.length >= 2 && (
        <p className="field-help">
          {Array.from({ length: Math.min(quantidade, 6) }, (_, i) => `vídeo ${i + 1}: ${nome(escolhidos[i % escolhidos.length]!)}`).join(" · ")}
          {quantidade > 6 ? " · …" : ""}
        </p>
      )}
    </fieldset>
  );
}

function numeroUsd(texto: string): number | null {
  const n = Number(texto.trim().replace(/\s|US\$/g, "").replace(",", "."));
  return texto.trim() && Number.isFinite(n) && n > 0 ? n : null;
}

/** Por que um vídeo parou, em palavras simples, a partir de `parada.tipo`. */
function motivoParada(it: ItemLote): string | null {
  const p = it.parada;
  if (!p) return null;
  if (p.tipo === "lote") return "Parou no teto do lote. Aumente o teto do lote para continuar.";
  if (p.tipo === "dia_projeto")
    return `Parou no teto do dia do projeto${p.libera_em ? `; libera em ${data(p.libera_em)}` : ""}.`;
  if (p.tipo === "video") return "Chegou no teto por vídeo: abra o vídeo e decida.";
  if (p.tipo === "pausa") return "Lote pausado por você.";
  return p.motivo || null;
}

function DetalheLote({ id, onMudou }: { id: string; onMudou: () => Promise<void> }) {
  const lote = useCarregar(() => api.lote(id), [id]);
  const l = lote.dados;
  const origensMiniaturas = useOrigensMiniatura((l?.itens ?? []).filter((i) => i.job_id && i.estado !== "pronto").map((i) => i.job_id!));
  const andando = l?.situacao === "rodando";
  const { recarregar, definir } = lote;
  useEffect(() => {
    if (!andando) return;
    const h = window.setInterval(() => void recarregar(), 5_000);
    return () => window.clearInterval(h);
  }, [andando, recarregar]);
  const [erro, setErro] = useState<string | null>(null);
  const [aviso, setAviso] = useState<string | null>(null);
  const [ocupado, setOcupado] = useState(false);
  const [mudandoTeto, setMudandoTeto] = useState(false);
  const [novoTeto, setNovoTeto] = useState("");
  const [pasta, setPasta] = useState<ResultadoPasta | null>(null);

  async function agir(fn: () => Promise<Lote>, depois?: string) {
    setOcupado(true);
    setErro(null);
    setAviso(null);
    try {
      definir(await fn());
      if (depois) setAviso(depois);
      await onMudou();
    } catch (e) {
      setErro(mensagem(e));
    } finally {
      setOcupado(false);
    }
  }

  if (lote.erro && !l) return <div className="p-3"><Erro>{lote.erro}</Erro></div>;
  if (!l) return <div className="p-3"><Carregando /></div>;

  const itens = l.itens ?? [];
  const origens = origensMiniaturas;
  const confirmado = l.estado === "confirmado";
  const pausado = l.estado === "pausado";
  const gasto = l.gasto_pago_usd ?? 0;
  const teto = l.teto_usd ?? null;
  const fracao = teto ? Math.min(1, gasto / teto) : 0;
  const paradosLote = itens.filter((i) => i.parada?.tipo === "lote").length;
  const paradosDia = itens.filter((i) => i.parada?.tipo === "dia_projeto");
  // Vídeo-base pronto que ainda aceita variação (até 3 versões contando o base).
  const versoesDe = (jobId: string) => 1 + itens.filter((i) => i.entrada?.variacao_de === jobId).length;

  return (
    <div className="space-y-3 border-t border-line p-3">
      {/* teto do lote: a barra é o que mais importa aqui */}
      {l.estado !== "rascunho" && l.estado !== "cancelado" && (
        <div className="rounded-[10px] border border-line bg-canvas/50 p-3">
          <div className="flex flex-wrap items-baseline justify-between gap-2">
            <span className="text-sm text-muted">
              Gasto pago do lote{" "}
              <span className="font-display text-lg text-ink tabular">{usd(gasto)}</span>
              {teto != null && (
                <>
                  {" "}de <span className="font-display text-lg text-ink tabular">{usd(teto)}</span> (teto)
                </>
              )}
            </span>
            <div className="flex flex-wrap gap-1.5">
              {confirmado && l.situacao !== "concluido" && (
                <button type="button" className="btn btn-secondary btn-small" disabled={ocupado} onClick={() => void agir(() => api.pausarLote(l.id), "Lote pausado. O que está rodando termina a etapa atual e para.")}>
                  Pausar
                </button>
              )}
              {pausado && (
                <button type="button" className="btn btn-primary btn-small" disabled={ocupado} onClick={() => void agir(() => api.retomarLote(l.id), "Lote retomado: os vídeos voltaram para a fila.")}>
                  Retomar
                </button>
              )}
              <button
                type="button"
                className="btn btn-ghost btn-small"
                onClick={() => {
                  setMudandoTeto((v) => !v);
                  setNovoTeto(teto != null ? String(teto).replace(".", ",") : "");
                }}
              >
                Mudar o teto
              </button>
            </div>
          </div>
          {teto != null && (
            <div className="mt-2 h-2 overflow-hidden rounded-full bg-raised" role="meter" aria-valuemin={0} aria-valuemax={teto} aria-valuenow={gasto} aria-label="Quanto do teto do lote já foi gasto">
              <div className={`h-full rounded-full ${fracao >= 1 ? "bg-orange-400" : "bg-accent-fill"}`} style={{ width: `${Math.max(2, fracao * 100)}%` }} />
            </div>
          )}
          {mudandoTeto && (
            <form
              className="mt-3 flex flex-wrap items-end gap-2"
              onSubmit={(e) => {
                e.preventDefault();
                const n = numeroUsd(novoTeto);
                if (n == null) return setErro("Escreva o novo teto em dólares, maior que zero.");
                setMudandoTeto(false);
                void agir(() => api.mudarTetoLote(l.id, n, "pelo painel"), "Teto mudado. Os vídeos que agora cabem voltaram para a fila.");
              }}
            >
              <label className="text-sm">
                <span className="field-label">Novo teto do lote (US$)</span>
                <input className="input w-32 tabular" inputMode="decimal" value={novoTeto} onChange={(e) => setNovoTeto(e.target.value)} />
              </label>
              <button type="submit" className="btn btn-primary btn-small" disabled={ocupado}>
                Salvar teto
              </button>
            </form>
          )}
          {(l.alteracoes_teto ?? []).length > 0 && (
            <p className="mt-2 text-[0.78rem] text-muted">
              Teto mudado {l.alteracoes_teto!.length} {l.alteracoes_teto!.length === 1 ? "vez" : "vezes"}; a última:{" "}
              {usd(l.alteracoes_teto!.at(-1)!.para)} em {data(l.alteracoes_teto!.at(-1)!.quando)}.
            </p>
          )}
        </div>
      )}

      {paradosLote > 0 && (
        <p role="alert" className="rounded-md border border-orange-400/50 bg-orange-400/10 px-3 py-2 text-sm text-orange-100">
          <strong>O lote parou no teto.</strong> {paradosLote} {paradosLote === 1 ? "vídeo espera" : "vídeos esperam"}: aumente o teto do
          lote (botão “Mudar o teto”) para continuar, ou deixe como está.
        </p>
      )}
      {paradosDia.length > 0 && (
        <p role="alert" className="rounded-md border border-orange-400/50 bg-orange-400/10 px-3 py-2 text-sm text-orange-100">
          <strong>Parou no teto do dia do projeto.</strong> Volta a rodar amanhã
          {paradosDia[0]?.parada?.libera_em ? ` (a partir de ${data(paradosDia[0].parada.libera_em)})` : ""}, ou aumente o teto por dia
          nos Padrões do projeto.
        </p>
      )}
      {pausado && (
        <p className="rounded-md border border-sky-400/40 bg-sky-400/10 px-3 py-2 text-sm text-sky-100">
          Lote pausado. Nada novo começa até você clicar em “Retomar”.
        </p>
      )}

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
          <button type="button" className="btn btn-ghost btn-small ml-auto" disabled={ocupado} onClick={() => void agir(() => api.cancelarLote(l.id))}>
            Cancelar rascunho
          </button>
        )}
        {(confirmado || pausado) && (l.contagem?.pronto ?? 0) > 0 && (
          <button
            type="button"
            className="btn btn-secondary btn-small ml-auto"
            disabled={ocupado}
            onClick={async () => {
              setOcupado(true);
              setErro(null);
              try {
                setPasta(await api.pastaLote(l.id));
              } catch (e) {
                setErro(mensagem(e));
              } finally {
                setOcupado(false);
              }
            }}
          >
            Montar pasta pronta
          </button>
        )}
      </div>
      <Erro onFechar={() => setErro(null)}>{erro}</Erro>
      {aviso && <p role="status" className="text-sm text-emerald-200">{aviso}</p>}
      {l.avisos
        .filter((a) => !/parados por teto/i.test(a) || paradosLote === 0)
        .map((a) => (
          <p key={a} className="text-[0.82rem] text-amber-200">
            {a}
          </p>
        ))}
      {pasta && (
        <div
          className={`rounded-[10px] border p-3 text-sm ${pasta.videos.length ? "border-emerald-400/40 bg-emerald-400/10" : "border-amber-400/50 bg-amber-400/10"}`}
          role={pasta.videos.length ? undefined : "status"}
        >
          {pasta.videos.length ? (
            <>
              <p className="font-semibold text-emerald-100">
                Pasta pronta: {pasta.videos.length} {pasta.videos.length === 1 ? "vídeo" : "vídeos"}
              </p>
              <p className="break-all text-[0.8rem] text-muted">{pasta.pasta}</p>
            </>
          ) : (
            <p className="font-semibold text-amber-100">
              Nenhum vídeo deste lote pode ir para a pasta de postar. O motivo de cada um está abaixo.
            </p>
          )}
          {pasta.pulados.length > 0 && (
            <ul className="mt-1 text-[0.8rem] text-amber-200">
              {pasta.pulados.map((p) => (
                <li key={`${p.ordem}-${p.job_id}-${p.tarefa ?? ""}`}>
                  Vídeo {p.ordem}
                  {p.tarefa && /-v\d|v\d$/.test(p.tarefa) ? ` (${p.tarefa.replace("final/", "")})` : ""} ficou de fora: {p.motivo}
                </li>
              ))}
            </ul>
          )}
          <p className="mt-1 text-[0.78rem] text-muted">
            Nada saiu da máquina. Vídeo simulado e vídeo feito com material de terceiros nunca entram na pasta. Cada variação
            entra como um arquivo; a coluna “selo_ia” da agenda diz quais levam o selo “feito com IA”.
          </p>
        </div>
      )}
      <ul className="grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-4">
        {itens.map((it) => {
          const motivo = motivoParada(it);
          const ehVariacao = !!it.entrada?.variacao_de;
          const cabem = it.job_id && !ehVariacao && it.estado === "pronto" ? 3 - versoesDe(it.job_id) : 0;
          const ordemBase = ehVariacao ? itens.find((x) => x.job_id === it.entrada?.variacao_de)?.ordem : undefined;
          const conteudo = (
            <>
              <div
                className={`relative aspect-[9/16] overflow-hidden rounded-[10px] bg-stage ring-1 ${it.evidencia === "simulado" ? "ring-2 ring-ev-simulado" : "ring-line"}`}
              >
                {(it.miniatura || it.job_id) && (
                  <img
                    src={it.miniatura ?? api.miniaturaUrl(it.job_id!)}
                    alt=""
                    loading="lazy"
                    onError={(e) => {
                      e.currentTarget.style.visibility = "hidden";
                    }}
                    className="h-full w-full object-cover"
                  />
                )}
                <div className="absolute left-1.5 top-1.5 flex flex-wrap gap-1">
                  <EvidenciaSelo evidencia={it.evidencia || "nenhuma"} />
                  {it.selo_ia != null && (
                    <span
                      className={`rounded px-1.5 py-0.5 text-[0.68rem] font-bold ${it.selo_ia ? "bg-black/75 text-emerald-200" : "bg-black/60 text-slate-300"}`}
                      title={it.selo_ia ? "Leva o selo “feito com IA” ao postar" : "Sem etapa de IA: vai sem o selo"}
                    >
                      {it.selo_ia ? "selo IA" : "sem selo IA"}
                    </span>
                  )}
                  {it.material_terceiros && (
                    <span
                      className="rounded bg-amber-400/90 px-1.5 py-0.5 text-[0.68rem] font-bold text-black"
                      title="Feito com vídeo ou foto de outra pessoa: serve só para teste e nunca vai para a pasta de postar."
                    >
                      terceiros: só teste
                    </span>
                  )}
                </div>
                {it.job_id && it.estado !== "pronto" && origens[it.job_id] && origens[it.job_id] !== "video" && (
                  <span
                    className="absolute inset-x-1.5 bottom-9 rounded bg-black/70 px-1.5 py-0.5 text-center text-[0.68rem] font-semibold text-slate-200"
                    title="Ainda não há vídeo pronto: esta imagem não é o resultado final."
                  >
                    {origens[it.job_id] === "imagem" ? "imagem já gerada" : "origem (material do produto)"}
                  </span>
                )}
                <div className="absolute bottom-1.5 left-1.5">
                  <SeloItem estado={it.estado} />
                </div>
              </div>
              <div className="mt-1 flex justify-between text-[0.8rem]">
                <span className="text-muted">
                  Vídeo {it.ordem}
                  {ehVariacao && ` (variação${ordemBase ? ` do ${ordemBase}` : ""})`}
                  {typeof (it.entrada?.params as Record<string, unknown> | undefined)?.estilo_visual === "string" &&
                    `, estilo ${(it.entrada.params as Record<string, string>).estilo_visual}`}
                </span>
                <span className="tabular">{brl(it.custo_brl)}</span>
              </div>
            </>
          );
          return (
            <li key={it.id}>
              {it.job_id ? (
                <Link to={`/trabalho/${it.job_id}`} className="block hover:opacity-90" aria-label={`Abrir o vídeo ${it.ordem}`}>
                  {conteudo}
                </Link>
              ) : (
                conteudo
              )}
              {(it.videos ?? []).length > 1 && (
                <p className="mt-0.5 flex flex-wrap gap-x-2 text-[0.75rem]">
                  <span className="text-muted">{it.videos!.length} variações:</span>
                  {it.videos!.map((v, k) => (
                    <a key={v.tarefa} href={v.url} target="_blank" rel="noreferrer" className="text-accent underline" title={`Abrir a variação ${k + 1}`}>
                      v{k + 1}
                    </a>
                  ))}
                </p>
              )}
              {motivo && <p className="mt-0.5 text-[0.75rem] text-orange-200">{motivo}</p>}
              {it.erro && <p className="text-[0.75rem] text-red-200">{it.erro}</p>}
              {cabem > 0 && (
                <button
                  type="button"
                  className="btn btn-secondary btn-small mt-1 w-full"
                  disabled={ocupado}
                  title="Mesmo produto com outro gancho, outra abertura e outra ordem de cortes. Usa o mesmo teto do lote."
                  onClick={() => void agir(() => api.variacoesLote(l.id, it.job_id!, 1), `Pedi uma variação do vídeo ${it.ordem}.`)}
                >
                  Pedir variação ({cabem} {cabem === 1 ? "cabe" : "cabem"})
                </button>
              )}
            </li>
          );
        })}
      </ul>
      {itens.some((i) => i.estado === "pronto" && !i.entrada?.variacao_de) && (
        <p className="text-[0.78rem] text-muted">
          Variações: até 3 versões do mesmo vídeo (contando o original). Poste no máximo 3 por conta, com 48 h entre elas.
        </p>
      )}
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
  const [narracao, setNarracao] = useState("sem");
  const [estilo, setEstilo] = useState("");
  const ehLoja = formato === "produto_narrado" || formato === "achadinhos";
  const ehAchadinhos = formato === "achadinhos";
  const [ofertasIds, setOfertasIds] = useState<string[]>([]);
  const ofertaEscolhida = ehAchadinhos ? (ofertasIds[0] ?? "") : ofertaId;
  const ofertasOk = !ehAchadinhos || (ofertasIds.length >= 3 && ofertasIds.length <= 7);
  const [erro, setErro] = useState<string | null>(null);
  const [ocupado, setOcupado] = useState(false);
  // Formatos de blocos (aceita_campanha: false) são criados pela tela própria, não por campanha.
  const ordenados = formatos.filter((f) => f.aceita_campanha !== false).sort(
    (a, b) => Number(b.situacao === "pronto") - Number(a.situacao === "pronto") || a.ordem - b.ordem,
  );

  async function enviar(e: FormEvent) {
    e.preventDefault();
    setOcupado(true);
    setErro(null);
    try {
      const c = await api.criarCampanha(p.slug, {
        oferta_id: ofertaEscolhida,
        formato,
        contas: [...escolhidas],
        nome: nome.trim(),
        qualidade: qualidade || null,
        ...(ehLoja
          ? {
              params: {
                narracao,
                ...(estilo ? { estilo_visual: estilo } : {}),
                ...(ehAchadinhos ? { ofertas_ids: ofertasIds } : {}),
              },
            }
          : {}),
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
          {ehAchadinhos ? (
            <p className="rounded-md border border-line bg-paper px-3 py-2 text-sm text-muted">
              Achadinhos mostra vários produtos: escolha as ofertas logo abaixo.
            </p>
          ) : (
            <select id="cp-oferta" className="input" value={ofertaId} onChange={(e) => setOfertaId(e.target.value)} required>
              <option value="">Escolha…</option>
              {(ofertas.dados ?? []).map((o) => (
                <option key={o.id} value={o.id}>
                  {o.nome}
                </option>
              ))}
            </select>
          )}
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
      {ehAchadinhos && (
        <div>
          <SeletorOferta
            slug={p.slug}
            multiplo
            valor={ofertasIds}
            onMudar={(v) => setOfertasIds(Array.isArray(v) ? v : [])}
            rotulo="Produtos do vídeo"
            ajuda="De 3 a 7 ofertas, uma por produto. A ordem dos cliques é a ordem em que aparecem no vídeo; dá para trocar ao pedir cada lote."
          />
          {!ofertasOk && (
            <p className="mt-1 text-[0.8rem] text-amber-200">Escolha de 3 a 7 ofertas (agora {ofertasIds.length}).</p>
          )}
        </div>
      )}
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
      {ehLoja && (
        <div className="space-y-4 rounded-[12px] border border-line bg-paper p-3">
          <fieldset>
            <legend className="field-label">Narração dos vídeos</legend>
            <div className="grid gap-2 sm:grid-cols-2">
              {[
                ["sem", "Sem voz: textos na tela e música", "Grátis. Sem selo de IA quando o vídeo é só filmagem real e texto."],
                ["voz", "Voz gerada lê a copy", "Centavos por vídeo (serviço de voz pago). Leva selo “feito com IA”."],
              ].map(([v, t, d]) => (
                <label key={v} className={`cursor-pointer rounded-[9px] border p-2.5 text-sm ${narracao === v ? "border-accent bg-accent-soft/70" : "border-line hover:border-line-strong"}`}>
                  <input type="radio" name="cp-narracao" className="mr-1.5" checked={narracao === v} onChange={() => setNarracao(v!)} />
                  <span className="font-semibold">{t}</span>
                  <span className="mt-0.5 block text-[0.78rem] text-muted">{d}</span>
                </label>
              ))}
            </div>
          </fieldset>
          <EscolhaEstilo valor={estilo} onMudar={setEstilo} />
        </div>
      )}
      <Erro>{erro}</Erro>
      <div className="flex gap-2">
        <button type="submit" className="btn btn-primary" disabled={ocupado || !ofertaEscolhida || !formato || !ofertasOk}>
          {ocupado ? "Criando…" : "Criar campanha"}
        </button>
        <button type="button" className="btn btn-secondary" onClick={onCancelar}>
          Cancelar
        </button>
      </div>
    </form>
  );
}
