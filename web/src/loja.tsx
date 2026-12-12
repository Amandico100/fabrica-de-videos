// Peças dos formatos de loja (produto narrado, achadinhos): escolher a oferta com foto e preço,
// escolher o estilo dos textos vendo uma amostra, e ler/editar as 3 variações de copy.
import { useEffect, useRef, useState } from "react";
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

/** Fonte parecida, só para o desenho de reserva (quando a amostra real não carrega). */
const FONTE_CSS: Record<string, string> = {
  classico: '"Arial Black", Arial, sans-serif',
  impacto: 'Anton, Impact, "Arial Narrow", sans-serif',
  neon: '"Poppins Black", "Segoe UI Black", sans-serif',
  suave: '"Poppins ExtraBold", "Segoe UI Black", sans-serif',
  revista: '"DM Serif Display", Georgia, serif',
  achado: '"Bebas Neue", Impact, "Arial Narrow", sans-serif',
};

/**
 * Amostra do estilo: a imagem desenhada pelo PRÓPRIO motor (mesmo código que põe os textos no
 * vídeo). Se a imagem não carregar, um desenho aproximado com as cores que o motor mandou.
 */
function AmostraEstilo({ e }: { e: EstiloLoja }) {
  const [falhou, setFalhou] = useState(false);
  const [carregou, setCarregou] = useState(false);
  if (e.amostra_url && !falhou) {
    return (
      <span className="relative block h-full w-full">
        {!carregou && <span aria-hidden="true" className="esqueleto absolute inset-0" />}
        <img
          src={e.amostra_url}
          alt={`Amostra real do estilo ${e.nome}`}
          loading="lazy"
          onLoad={() => setCarregou(true)}
          onError={() => setFalhou(true)}
          className="h-full w-full object-cover"
        />
      </span>
    );
  }
  const cor = {
    texto: e.cores?.texto ?? "#FFFFFF",
    fundo: e.cores?.fundo ?? "#000000",
    chamada: e.cores?.chamada ?? e.cores?.destaque ?? "#FFE600",
    caixa: e.cores?.caixa ?? false,
  };
  const gancho = e.maiusculas ? "SIM, CUSTOU SÓ R$ 19,90" : "Sim, custou só R$ 19,90";
  const estiloTexto = cor.caixa
    ? { background: cor.fundo, color: cor.texto, padding: "0.12em 0.4em", borderRadius: "0.18em", boxDecorationBreak: "clone" as const }
    : { color: cor.texto, WebkitTextStroke: `0.05em ${cor.fundo}`, textShadow: "0.06em 0.08em 0 rgba(0,0,0,.65)" };
  const fonte = FONTE_CSS[e.id] ?? FONTE_CSS.classico;
  return (
    <div className="relative h-full w-full bg-[#55606E]" title="Desenho aproximado: a amostra real não carregou">
      <div className="absolute inset-x-[7%] top-[15%] text-center leading-[1.15]" style={{ fontFamily: fonte, fontSize: "0.98rem" }}>
        <span style={estiloTexto}>
          {gancho}
          {e.emojis?.[0] ? ` ${e.emojis[0]}` : ""}
        </span>
      </div>
      <div className="absolute inset-x-[7%] bottom-[12%] text-center" style={{ fontFamily: fonte, fontSize: "0.78rem" }}>
        <span style={{ ...estiloTexto, ...(cor.caixa ? { background: cor.chamada, color: "#000" } : { color: cor.chamada }) }}>
          {e.maiusculas ? "TOQUE NO CARRINHO" : "Toque no carrinho"}
          {e.emojis?.[1] ? ` ${e.emojis[1]}` : ""}
        </span>
      </div>
      <span className="absolute inset-x-0 bottom-1 text-center text-[0.6rem] text-white/80">desenho aproximado</span>
    </div>
  );
}

/** As cores do estilo, como bolinhas (as mesmas que o motor usa no vídeo). */
function CoresDoEstilo({ e }: { e: EstiloLoja }) {
  const lista = [
    ["texto", e.cores?.texto],
    ["fundo", e.cores?.fundo],
    ["chamada", e.cores?.chamada],
    ["destaque", e.cores?.destaque],
  ].filter((x): x is [string, string] => !!x[1]);
  const unicas = lista.filter(([, c], i) => lista.findIndex(([, d]) => d === c) === i);
  if (!unicas.length) return null;
  return (
    <span className="mt-1 flex gap-1" aria-label={`Cores: ${unicas.map(([n, c]) => `${n} ${c}`).join(", ")}`}>
      {unicas.map(([n, c]) => (
        <span key={n} title={`${n}: ${c}`} className="h-3 w-3 rounded-full ring-1 ring-white/30" style={{ background: c }} />
      ))}
    </span>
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
        Fonte, cores e jeito de entrar na tela. A amostra é desenhada pela própria fábrica, do mesmo jeito que sai no
        vídeo; no vídeo, tudo fica na área segura do TikTok, Reels e Shorts.
      </p>
      {estilos.carregando && !estilos.dados && <p className="text-sm text-muted">Carregando os estilos…</p>}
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
                  <span className="block text-[0.72rem] text-muted">{e.jeito_de_entrar ?? ROTULO_ANIMACAO[e.animacao] ?? e.animacao}</span>
                  <CoresDoEstilo e={e} />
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
 * O texto pode ser editado aqui: a versão editada vai no pedido do vídeo (`copy_editada`) e a
 * fábrica confere as regras (frase proibida, preço igual ao da oferta) ao criar.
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
  editada,
  onEditada,
  erroDaCopy,
}: {
  slug: string;
  formato: string;
  ofertaId: string;
  ofertasIds: string[];
  params: Record<string, unknown>;
  variacao: string;
  onEscolher: (n: string) => void;
  provedor: string | null;
  /** Versão editada pelo dono que vai no pedido (null = a fábrica escreve de novo ao criar). */
  editada: VariacaoCopy[] | null;
  onEditada: (v: VariacaoCopy[] | null) => void;
  /** Erro do motor sobre a copy editada (frase proibida, preço diferente), mostrado aqui. */
  erroDaCopy?: string | null;
}) {
  const [jobId, setJobId] = useState<string | null>(null);
  const [copy, setCopy] = useState<CopyLoja | null>(null);
  const [erro, setErro] = useState<string | null>(null);
  const [esperando, setEsperando] = useState(false);
  const [editando, setEditando] = useState(false);
  const [rascunho, setRascunho] = useState<VariacaoCopy[]>([]);
  // Mudou a oferta ou os produtos: a prévia antiga não vale mais (nem a versão editada).
  const assinatura = JSON.stringify([formato, ofertaId, ofertasIds, params]);
  const ultima = useRef(assinatura);
  useEffect(() => {
    if (ultima.current === assinatura) return;
    ultima.current = assinatura;
    if (copy || editada) {
      setCopy(null);
      setEditando(false);
      onEditada(null);
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [assinatura]);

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
    setEditando(false);
    onEditada(null);
    try {
      const achadinhosComOfertas = formato === "achadinhos" && ofertasIds.length > 0;
      const t = await api.gerarCopy({
        projeto: slug,
        formato,
        oferta_id: formato === "produto_narrado" && ofertaId ? ofertaId : null,
        // Achadinhos: as ofertas vão pela lista (o "não pode dizer" de todas vale).
        ofertas_ids: achadinhosComOfertas ? ofertasIds : null,
        params,
        provedor,
      });
      setJobId(t.id);
      setEsperando(true);
    } catch (e) {
      setErro(mensagem(e));
    }
  }

  const mostradas = editando ? rascunho : (editada ?? copy?.variacoes ?? []);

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
          {editada && !editando && (
            <p className="rounded-md border border-accent/50 bg-accent-soft/60 px-3 py-2 text-[0.84rem]">
              <strong>Sua versão editada vai no vídeo.</strong> A fábrica confere as regras ao criar (sem frase proibida, preço
              igual ao da oferta).{" "}
              <button type="button" className="text-accent underline" onClick={() => onEditada(null)}>
                Desfazer minha edição
              </button>
            </p>
          )}
          {erroDaCopy && (
            <div role="alert" className="rounded-md border border-red-400/50 bg-red-400/10 px-3 py-2 text-sm text-red-100">
              <strong>A fábrica recusou a copy editada:</strong> {erroDaCopy} Corrija o texto abaixo e tente criar de novo.
            </div>
          )}
          <div className="grid gap-3 xl:grid-cols-3">
            {mostradas.map((v, i) => (
              <div key={i} className="space-y-1.5">
                <CartaoVariacao
                  v={v}
                  n={i + 1}
                  editando={editando}
                  emUso={variacao === String(i + 1)}
                  onMudar={(nova) => setRascunho((r) => r.map((x, j) => (j === i ? nova : x)))}
                />
                {!editando && (
                  <button
                    type="button"
                    className={`btn btn-small w-full ${variacao === String(i + 1) ? "btn-primary" : "btn-secondary"}`}
                    onClick={() => onEscolher(String(i + 1))}
                  >
                    {variacao === String(i + 1) ? "Esta vai no vídeo" : `Usar a variação ${i + 1}`}
                  </button>
                )}
              </div>
            ))}
          </div>
          <div className="flex flex-wrap items-center gap-2">
            {!editando ? (
              <button
                type="button"
                className="btn btn-secondary btn-small"
                onClick={() => {
                  setRascunho(structuredClone(editada ?? copy.variacoes));
                  setEditando(true);
                }}
              >
                {editada ? "Editar de novo" : "Editar o texto"}
              </button>
            ) : (
              <>
                <button
                  type="button"
                  className="btn btn-primary btn-small"
                  onClick={() => {
                    onEditada(rascunho);
                    setEditando(false);
                  }}
                >
                  Usar minha versão no vídeo
                </button>
                <button type="button" className="btn btn-ghost btn-small" onClick={() => setEditando(false)}>
                  Cancelar a edição
                </button>
              </>
            )}
          </div>
          <p className="text-[0.8rem] text-muted">
            {editada
              ? "Ao criar, o vídeo usa o seu texto (sem chamar quem escreve). Você ainda vê a copy no trabalho antes de montar."
              : "Esta é uma prévia. Ao criar, a fábrica escreve a copy do vídeo e para nela: você lê, edita palavra por palavra e aprova antes de qualquer vídeo ser montado."}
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
