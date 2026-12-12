// Peças dos formatos de loja (produto narrado, achadinhos): escolher a oferta com foto e preço,
// escolher o estilo dos textos vendo uma amostra, e ler/editar as 3 variações de copy.
import { useEffect, useMemo, useState } from "react";
import { Link } from "react-router-dom";
import { api, type CopyLoja, type EstiloLoja, type Oferta, type VariacaoCopy } from "./api";
import { brl } from "./texto";
import { Erro, mensagem, useCarregar } from "./ui";

// ------------------------------------------------------------------ oferta

function fotoDaOferta(o: Oferta): string | null {
  return o.materiais.find((m) => m.tipo === "foto")?.url ?? null;
}

function videoDaOferta(o: Oferta): string | null {
  return o.materiais.find((m) => m.tipo === "video")?.url ?? null;
}

/**
 * Seletor de oferta com foto, nome e preço. `multiplo` = achadinhos: a ordem dos cliques é a
 * ordem do vídeo (o número no canto mostra a posição).
 */
export function SeletorOferta({
  slug,
  multiplo,
  valor,
  onMudar,
  rotulo,
  ajuda,
}: {
  slug: string;
  multiplo: boolean;
  valor: string | string[];
  onMudar: (v: string | string[]) => void;
  rotulo: string;
  ajuda?: string;
}) {
  const ofertas = useCarregar(() => api.ofertas(slug), [slug]);
  const lista = ofertas.dados ?? [];
  const escolhidas = multiplo ? (Array.isArray(valor) ? valor : []) : typeof valor === "string" && valor ? [valor] : [];

  function clicar(id: string) {
    if (!multiplo) return onMudar(escolhidas[0] === id ? "" : id);
    onMudar(escolhidas.includes(id) ? escolhidas.filter((x) => x !== id) : [...escolhidas, id]);
  }

  return (
    <fieldset>
      <legend className="field-label">
        {rotulo}
        {multiplo && (
          <span className="font-normal text-muted">
            {" "}
            ({escolhidas.length} {escolhidas.length === 1 ? "escolhida" : "escolhidas"}; a ordem dos cliques é a ordem do vídeo)
          </span>
        )}
      </legend>
      {ajuda && <p className="-mt-0.5 mb-2 text-[0.82rem] text-muted">{ajuda}</p>}
      <Erro>{ofertas.erro}</Erro>
      {ofertas.dados && lista.length === 0 && (
        <p className="rounded-md border border-dashed border-line-strong px-3 py-3 text-sm text-muted">
          Este projeto ainda não tem oferta.{" "}
          <Link className="text-accent underline" to={`/projeto/${slug}/ofertas`}>
            Cadastrar uma oferta
          </Link>{" "}
          (nome, preço, link e fotos do produto).
        </p>
      )}
      <ul className="grid gap-2.5 [grid-template-columns:repeat(auto-fill,minmax(8.5rem,1fr))]">
        {lista.map((o) => {
          const pos = escolhidas.indexOf(o.id);
          const marcada = pos >= 0;
          const foto = fotoDaOferta(o);
          const video = !foto ? videoDaOferta(o) : null;
          return (
            <li key={o.id}>
              <button
                type="button"
                aria-pressed={marcada}
                onClick={() => clicar(o.id)}
                className={`group relative flex w-full flex-col overflow-hidden rounded-[12px] border-2 bg-stage text-left transition-colors ${
                  marcada ? "border-accent" : "border-line hover:border-line-strong"
                }`}
              >
                <span className="relative block aspect-square w-full">
                  {foto ? (
                    <img src={foto} alt="" loading="lazy" className="h-full w-full object-cover" />
                  ) : video ? (
                    <video src={video} muted playsInline preload="metadata" className="h-full w-full object-cover" />
                  ) : (
                    <span className="grid h-full place-items-center px-2 text-center text-[0.75rem] text-faint">sem foto</span>
                  )}
                  {marcada && (
                    <span
                      aria-hidden="true"
                      className="absolute right-1.5 top-1.5 grid h-7 w-7 place-items-center rounded-full bg-accent-fill font-display text-sm font-bold text-white shadow"
                    >
                      {multiplo ? pos + 1 : "✓"}
                    </span>
                  )}
                  {o.preco_brl != null && (
                    <span className="absolute bottom-1.5 left-1.5 rounded-md bg-black/75 px-1.5 py-0.5 font-display text-[0.85rem] font-semibold tabular text-white">
                      {brl(o.preco_brl)}
                    </span>
                  )}
                </span>
                <span className={`block truncate px-2 py-1.5 text-[0.82rem] font-semibold ${marcada ? "bg-accent-soft" : "bg-panel"}`} title={o.nome}>
                  {o.nome}
                </span>
              </button>
            </li>
          );
        })}
      </ul>
    </fieldset>
  );
}

// ------------------------------------------------------------------ estilo visual

/**
 * Cores de cada estilo, copiadas de fabrica/media/estilos_loja.py só para desenhar a amostra.
 * Se a rota passar a mandar as cores, valem as dela.
 */
const CORES_LOCAIS: Record<string, { texto: string; fundo: string; chamada: string; caixa: boolean; brilho?: string; css: string }> = {
  classico: { texto: "#000000", fundo: "#FFFFFF", chamada: "#FFE600", caixa: true, css: '"Arial Black", Arial, sans-serif' },
  impacto: { texto: "#FFFFFF", fundo: "#000000", chamada: "#FFE600", caixa: false, css: 'Anton, Impact, "Arial Narrow", sans-serif' },
  neon: { texto: "#FFFFFF", fundo: "#00E5FF", chamada: "#FF3EA5", caixa: false, brilho: "#00E5FF", css: '"Poppins Black", "Segoe UI Black", sans-serif' },
  suave: { texto: "#3A1F2B", fundo: "#FFD6E7", chamada: "#FFD6E7", caixa: true, css: '"Poppins ExtraBold", "Segoe UI Black", sans-serif' },
  revista: { texto: "#FFFFFF", fundo: "#1A1A1A", chamada: "#F5D06F", caixa: false, css: '"DM Serif Display", Georgia, serif' },
  achado: { texto: "#000000", fundo: "#FFE600", chamada: "#FF8A00", caixa: true, css: '"Bebas Neue", Impact, "Arial Narrow", sans-serif' },
};

function AmostraEstilo({ e }: { e: EstiloLoja }) {
  const local = CORES_LOCAIS[e.id] ?? CORES_LOCAIS.classico!;
  const cor = {
    texto: e.cor_texto ?? local.texto,
    fundo: e.cor_fundo ?? local.fundo,
    chamada: e.cor_chamada ?? local.chamada,
    caixa: e.caixa ?? local.caixa,
  };
  const gancho = e.maiusculas ? "SIM, CUSTOU SÓ R$ 29" : "Sim, custou só R$ 29";
  const estiloTexto = cor.caixa
    ? { background: cor.fundo, color: cor.texto, padding: "0.12em 0.4em", borderRadius: "0.18em", boxDecorationBreak: "clone" as const }
    : {
        color: cor.texto,
        WebkitTextStroke: `0.05em ${cor.fundo}`,
        textShadow: local.brilho ? `0 0 0.35em ${local.brilho}, 0 0 0.7em ${local.brilho}` : `0.06em 0.08em 0 rgba(0,0,0,.65)`,
      };
  if (e.amostra) {
    return <img src={e.amostra} alt={`Amostra do estilo ${e.nome}`} className="h-full w-full object-cover" />;
  }
  return (
    <div className="relative h-full w-full bg-[radial-gradient(120%_80%_at_50%_30%,#3b3f4c_0%,#1b1e26_55%,#0d0f14_100%)]">
      {/* o produto, desenhado: só para dar contexto ao texto */}
      <div aria-hidden="true" className="absolute left-1/2 top-[48%] h-[26%] w-[42%] -translate-x-1/2 rounded-[30%_30%_18%_18%] bg-gradient-to-b from-slate-300/80 to-slate-500/70 shadow-[0_18px_30px_-10px_rgba(0,0,0,.8)]" />
      <div className="absolute inset-x-[7%] top-[15%] text-center leading-[1.15]" style={{ fontFamily: local.css, fontSize: "0.98rem" }}>
        <span style={estiloTexto}>
          {gancho}
          {e.emoji ? " 🔥" : ""}
        </span>
      </div>
      <div className="absolute inset-x-[7%] bottom-[12%] text-center" style={{ fontFamily: local.css, fontSize: "0.78rem" }}>
        <span style={{ ...estiloTexto, ...(cor.caixa ? { background: cor.chamada, color: "#000" } : { color: cor.chamada }) }}>
          {e.maiusculas ? "TOQUE NO CARRINHO" : "Toque no carrinho"}
          {e.emoji ? " 🛒" : ""}
        </span>
      </div>
    </div>
  );
}

const ROTULO_ANIMACAO: Record<string, string> = { pop: "entra pulando", deslize: "entra deslizando", subir: "sobe devagar" };

export function EscolhaEstilo({ valor, onMudar }: { valor: string; onMudar: (v: string) => void }) {
  const estilos = useCarregar(() => api.estilosLoja(), []);
  if (estilos.erro && !estilos.dados) return <Erro>{estilos.erro}</Erro>;
  const lista = estilos.dados?.estilos ?? [];
  const atual = valor || estilos.dados?.padrao || "classico";
  return (
    <fieldset>
      <legend className="field-label">Estilo dos textos</legend>
      <p className="-mt-0.5 mb-2 text-[0.82rem] text-muted">
        Fonte, cores e jeito de entrar na tela. Amostra desenhada aqui, aproximada; no vídeo, tudo fica na área segura do
        TikTok, Reels e Shorts.
      </p>
      <ul className="grid gap-3 [grid-template-columns:repeat(auto-fill,minmax(8.5rem,1fr))]">
        {lista.map((e) => {
          const marcado = atual === e.id;
          return (
            <li key={e.id}>
              <button
                type="button"
                aria-pressed={marcado}
                onClick={() => onMudar(e.id)}
                title={e.descricao}
                className={`flex w-full flex-col overflow-hidden rounded-[14px] border-2 text-left transition-colors ${
                  marcado ? "border-accent" : "border-line hover:border-line-strong"
                }`}
              >
                <span className="block aspect-[9/14] w-full overflow-hidden">
                  <AmostraEstilo e={e} />
                </span>
                <span className={`block px-2 py-1.5 ${marcado ? "bg-accent-soft" : "bg-panel"}`}>
                  <span className="block text-[0.86rem] font-semibold">
                    {e.nome}
                    {e.padrao && <span className="font-normal text-muted"> (padrão)</span>}
                  </span>
                  <span className="block text-[0.72rem] text-muted">{ROTULO_ANIMACAO[e.animacao] ?? e.animacao}</span>
                </span>
              </button>
            </li>
          );
        })}
      </ul>
      {lista.find((e) => e.id === atual) && (
        <p className="field-help">{lista.find((e) => e.id === atual)!.descricao}</p>
      )}
    </fieldset>
  );
}

// ------------------------------------------------------------------ copy

/** Uma variação para ler (ou editar). As falas e os textos de tela andam lado a lado. */
export function CartaoVariacao({
  v,
  n,
  editando,
  onMudar,
  emUso,
}: {
  v: VariacaoCopy;
  n: number;
  editando: boolean;
  onMudar?: (v: VariacaoCopy) => void;
  emUso?: boolean;
}) {
  const muda = (campo: Partial<VariacaoCopy>) => onMudar?.({ ...v, ...campo });
  return (
    <article className={`flex flex-col rounded-[14px] border bg-panel ${emUso ? "border-accent ring-1 ring-accent/40" : "border-line"}`}>
      <header className="flex flex-wrap items-baseline justify-between gap-x-2 gap-y-1 border-b border-line px-4 py-3">
        <h3 className="shrink-0 text-lg font-semibold">Variação {n}</h3>
        <span className="text-[0.78rem] text-muted">
          gancho de {v.tipo_gancho}
          {emUso && <span className="ml-1.5 rounded-full bg-accent-fill px-2 py-0.5 font-semibold text-white">vai no vídeo</span>}
        </span>
      </header>
      <div className="space-y-3 px-4 py-3">
        <div>
          <p className="text-[0.75rem] font-semibold text-muted">Gancho na tela</p>
          {editando ? (
            <input className="input font-display text-lg" value={v.gancho_tela} onChange={(e) => muda({ gancho_tela: e.target.value })} />
          ) : (
            <p className="font-display text-[1.3rem] leading-tight">{v.gancho_tela}</p>
          )}
        </div>
        <ol className="space-y-1.5">
          {v.falas.map((f, i) => (
            <li key={i} className="grid grid-cols-[1.4rem_1fr] gap-2 text-[0.9rem]">
              <span className="pt-0.5 font-display text-sm text-faint tabular">{i + 1}</span>
              {editando ? (
                <span className="space-y-1">
                  <textarea
                    className="input min-h-0 py-1 text-[0.88rem]"
                    rows={2}
                    aria-label={`Fala ${i + 1}`}
                    value={f}
                    onChange={(e) => muda({ falas: v.falas.map((x, j) => (j === i ? e.target.value : x)) })}
                  />
                  {i > 0 && (
                    <input
                      className="input py-1 text-[0.8rem]"
                      aria-label={`Texto na tela ${i + 1}`}
                      value={v.textos_de_tela[i] ?? ""}
                      onChange={(e) => muda({ textos_de_tela: v.textos_de_tela.map((x, j) => (j === i ? e.target.value : x)) })}
                    />
                  )}
                </span>
              ) : (
                <span>
                  “{f}”
                  {i > 0 && v.textos_de_tela[i] && (
                    <span className="mt-0.5 block text-[0.78rem] text-muted">Na tela: {v.textos_de_tela[i]}</span>
                  )}
                </span>
              )}
            </li>
          ))}
        </ol>
        <div>
          <p className="text-[0.75rem] font-semibold text-muted">Chamada final</p>
          {editando ? (
            <input className="input" value={v.chamada_final} onChange={(e) => muda({ chamada_final: e.target.value })} />
          ) : (
            <p className="text-[0.92rem] font-semibold text-emerald-200">{v.chamada_final}</p>
          )}
        </div>
        <div className="rounded-[10px] bg-paper px-3 py-2">
          <p className="text-[0.75rem] font-semibold text-muted">Legenda do post</p>
          {editando ? (
            <>
              <textarea className="input mt-1 min-h-0 text-[0.85rem]" rows={3} value={v.legenda_post} onChange={(e) => muda({ legenda_post: e.target.value })} />
              <input
                className="input mt-1 text-[0.82rem]"
                aria-label="Hashtags"
                value={v.hashtags.join(" ")}
                onChange={(e) => muda({ hashtags: e.target.value.split(/\s+/).filter(Boolean) })}
              />
            </>
          ) : (
            <>
              <p className="text-[0.86rem]">{v.legenda_post}</p>
              <p className="mt-1 text-[0.8rem] text-accent-strong">{v.hashtags.join(" ")}</p>
            </>
          )}
        </div>
      </div>
    </article>
  );
}

/**
 * Prévia da copy no formulário: escreve as 3 variações antes do vídeo (pelo mesmo caminho de
 * POST /api/loja/copy, que é um trabalho com custo registrado) e deixa escolher qual usar.
 */
export function PreviaCopy({
  slug,
  formato,
  ofertaId,
  ofertasIds,
  params,
  variacao,
  onEscolher,
  provedor,
}: {
  slug: string;
  formato: string;
  ofertaId: string;
  ofertasIds: string[];
  params: Record<string, unknown>;
  variacao: string;
  onEscolher: (n: string) => void;
  provedor: string | null;
}) {
  const [jobId, setJobId] = useState<string | null>(null);
  const [copy, setCopy] = useState<CopyLoja | null>(null);
  const [erro, setErro] = useState<string | null>(null);
  const [esperando, setEsperando] = useState(false);
  const ofertas = useCarregar(() => (ofertasIds.length ? api.ofertas(slug) : Promise.resolve([] as Oferta[])), [slug, ofertasIds.join(",")]);

  // Achadinhos com ofertas: a receita da copy recebe a lista "Nome | benefício | preço".
  const produtos = useMemo(() => {
    if (!ofertasIds.length || !ofertas.dados) return "";
    return ofertasIds
      .map((id) => ofertas.dados!.find((o) => o.id === id))
      .filter((o): o is Oferta => !!o)
      .map((o) => [o.nome, o.pode_dizer[0] ?? "", o.preco_brl != null ? brl(o.preco_brl) : ""].join(" | "))
      .join("\n");
  }, [ofertasIds, ofertas.dados]);

  useEffect(() => {
    if (!jobId || !esperando) return;
    let vivo = true;
    const h = window.setInterval(async () => {
      try {
        const t = await api.trabalho(jobId);
        if (!vivo) return;
        if (t.estado === "falhou") {
          setErro(t.erro || "A copy não saiu. Confira os dados da oferta (nome, benefícios, preço) e tente de novo.");
          setEsperando(false);
        } else if (t.estado === "concluido" || t.estado === "aguardando") {
          setCopy(await api.verCopy(jobId));
          setEsperando(false);
        }
      } catch {
        /* tenta de novo no próximo ciclo */
      }
    }, 2000);
    return () => {
      vivo = false;
      window.clearInterval(h);
    };
  }, [jobId, esperando]);

  async function escrever() {
    setErro(null);
    setCopy(null);
    try {
      const corpo: Record<string, unknown> = { ...params };
      if (formato === "achadinhos" && produtos && !corpo.produtos) corpo.produtos = produtos;
      const t = await api.gerarCopy({
        projeto: slug,
        formato,
        oferta_id: formato === "produto_narrado" && ofertaId ? ofertaId : null,
        params: corpo,
        provedor,
      });
      setJobId(t.id);
      setEsperando(true);
    } catch (e) {
      setErro(mensagem(e));
    }
  }

  return (
    <div className="space-y-3">
      <div className="flex flex-wrap items-center gap-3">
        <button type="button" className="btn btn-secondary" disabled={esperando} onClick={() => void escrever()}>
          {esperando ? "Escrevendo as 3 variações…" : copy ? "Escrever de novo" : "Ver a copy antes do vídeo"}
        </button>
        <span className="text-[0.82rem] text-muted">
          Com o escritor padrão é grátis (modelos de frase, sem IA). Com IA, custa centavos e aparece no custo.
        </span>
      </div>
      <Erro>{erro}</Erro>
      {copy && (
        <>
          <div className="grid gap-3 xl:grid-cols-3">
            {copy.variacoes.map((v, i) => (
              <div key={i} className="space-y-1.5">
                <CartaoVariacao v={v} n={i + 1} editando={false} emUso={variacao === String(i + 1)} />
                <button
                  type="button"
                  className={`btn btn-small w-full ${variacao === String(i + 1) ? "btn-primary" : "btn-secondary"}`}
                  onClick={() => onEscolher(String(i + 1))}
                >
                  {variacao === String(i + 1) ? "Esta vai no vídeo" : `Usar a variação ${i + 1}`}
                </button>
              </div>
            ))}
          </div>
          <p className="text-[0.8rem] text-muted">
            Esta é uma prévia. Ao criar, a fábrica escreve a copy do vídeo e para nela: você lê, edita palavra por palavra e
            aprova antes de qualquer vídeo ser montado.
            {jobId && (
              <>
                {" "}
                <Link className="text-accent underline" to={`/trabalho/${jobId}`}>
                  Abrir a prévia
                </Link>
              </>
            )}
          </p>
        </>
      )}
    </div>
  );
}
