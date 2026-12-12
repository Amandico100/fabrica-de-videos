// Peças visuais repetidas nas telas da casca nova (Início, Criar, Formatos, Produção, Biblioteca).
import { useEffect, useRef, useState, type ReactNode } from "react";
import { Link } from "react-router-dom";
import type { OrigemMiniatura, PreviaFormato, TrabalhoBreve } from "./api";
import { api } from "./api";
import type { FormatoComSituacao } from "./formatos";
import { brl, data, ROTULO_RECEITA } from "./texto";
import { EstadoSelo, EvidenciaSelo } from "./ui";

/** Título da tela, com frase de apoio e ações à direita. */
export function Cabecalho({
  titulo,
  children,
  acoes,
}: {
  titulo: string;
  children?: ReactNode;
  acoes?: ReactNode;
}) {
  return (
    <div className="flex flex-wrap items-end justify-between gap-4">
      <div className="min-w-0">
        <h1 className="text-[1.9rem] font-semibold leading-tight tracking-tight">{titulo}</h1>
        {children && <p className="mt-1 max-w-[70ch] text-[0.95rem] text-muted">{children}</p>}
      </div>
      {acoes && <div className="flex flex-wrap items-center gap-2">{acoes}</div>}
    </div>
  );
}

/** Título de seção dentro de uma tela, com link opcional ("ver tudo"). */
export function TituloSecao({ id, titulo, link }: { id?: string; titulo: string; link?: { para: string; texto: string } }) {
  return (
    <div className="flex items-baseline justify-between gap-3">
      <h2 id={id} className="text-[1.2rem] font-semibold">
        {titulo}
      </h2>
      {link && (
        <Link to={link.para} className="text-sm font-semibold text-accent hover:underline">
          {link.texto}
        </Link>
      )}
    </div>
  );
}

// ------------------------------------------------------------------ esqueletos

/** Bloco cinza que pulsa de leve enquanto o conteúdo carrega (sem tela em branco). */
export function Esqueleto({ className = "" }: { className?: string }) {
  return <div aria-hidden="true" className={`esqueleto rounded-[12px] ${className}`} />;
}

/** Grade de esqueletos no formato dos cartões (9:16 de vídeo, 4:5 de formato ou retrato). */
export function GradeEsqueleto({
  quantos = 6,
  proporcao = "aspect-[9/16]",
  colunas = "grid-cols-2 sm:grid-cols-3 lg:grid-cols-4 2xl:grid-cols-6",
}: {
  quantos?: number;
  proporcao?: string;
  colunas?: string;
}) {
  return (
    <div role="status" aria-label="Carregando" className={`grid gap-4 ${colunas}`}>
      {Array.from({ length: quantos }, (_, i) => (
        <div key={i} className="space-y-2">
          <Esqueleto className={proporcao} />
          <Esqueleto className="h-3.5 w-3/4" />
          <Esqueleto className="h-3 w-1/2" />
        </div>
      ))}
    </div>
  );
}

/** Estado vazio com desenho, frase e ação (em vez de um texto solto). */
export function VazioBonito({
  titulo,
  children,
  acao,
  desenho,
}: {
  titulo: string;
  children?: ReactNode;
  acao?: ReactNode;
  desenho?: ReactNode;
}) {
  return (
    <div className="panel flex flex-col items-center gap-3 px-6 py-12 text-center">
      <div aria-hidden="true" className="visor grid h-24 w-20 place-items-center rounded-[10px] bg-stage text-faint">
        {desenho ?? (
          <svg viewBox="0 0 24 24" width="28" height="28" fill="none" stroke="currentColor" strokeWidth="1.6">
            <path d="M8 5.5v13l10-6.5z" strokeLinejoin="round" />
          </svg>
        )}
      </div>
      <p className="font-display text-xl font-semibold">{titulo}</p>
      {children && <div className="max-w-[52ch] text-sm text-muted">{children}</div>}
      {acao && <div className="mt-1">{acao}</div>}
    </div>
  );
}

// ------------------------------------------------------------------ mídia que toca

const semMovimento = () =>
  typeof window !== "undefined" && window.matchMedia?.("(prefers-reduced-motion: reduce)").matches;

/**
 * Imagem parada que vira vídeo em laço ao passar o mouse, focar ou tocar. Com `sempre`, toca
 * sozinho quando aparece na tela (vitrine), a não ser que a pessoa peça menos movimento.
 */
export function MidiaQueToca({
  imagem,
  video,
  alt,
  ativo,
  sempre = false,
  className = "",
}: {
  imagem: string | null;
  video: string | null;
  alt: string;
  /** Controlado pelo cartão (mouse/foco em cima). */
  ativo: boolean;
  sempre?: boolean;
  className?: string;
}) {
  const ref = useRef<HTMLVideoElement>(null);
  const caixa = useRef<HTMLDivElement>(null);
  const [visivel, setVisivel] = useState(false);
  const [carregou, setCarregou] = useState(false);
  useEffect(() => {
    if (!sempre || !caixa.current || semMovimento()) return;
    const obs = new IntersectionObserver((es) => setVisivel(!!es[0]?.isIntersecting), { threshold: 0.4 });
    obs.observe(caixa.current);
    return () => obs.disconnect();
  }, [sempre]);
  const tocar = !!video && (ativo || visivel);
  // Trabalho antigo (ou sem nada pronto) não tem miniatura: quadro neutro no lugar do buraco.
  const [falhou, setFalhou] = useState(false);
  // O vídeo só entra na página na primeira vez que é pedido (nada de 30 vídeos baixando juntos).
  const [montado, setMontado] = useState(false);
  useEffect(() => {
    if (tocar) setMontado(true);
  }, [tocar]);
  useEffect(() => {
    const v = ref.current;
    if (!v) return;
    if (tocar) void v.play().catch(() => {});
    else v.pause();
  }, [tocar, montado]);
  return (
    <div ref={caixa} className={`relative h-full w-full ${className}`}>
      {(!imagem || falhou) && <QuadroNeutro texto={video ? "Passe o mouse para ver" : "Sem prévia"} />}
      {imagem && !falhou && (
        <img
          src={imagem}
          alt={alt}
          loading="lazy"
          decoding="async"
          onLoad={() => setCarregou(true)}
          onError={() => setFalhou(true)}
          className={`absolute inset-0 h-full w-full object-cover transition-opacity duration-300 ${carregou ? "opacity-100" : "opacity-0"}`}
        />
      )}
      {!carregou && !falhou && imagem && <div aria-hidden="true" className="esqueleto absolute inset-0" />}
      {video && montado && (
        <video
          ref={ref}
          src={video}
          muted
          loop
          playsInline
          preload="none"
          aria-hidden="true"
          className={`absolute inset-0 h-full w-full object-cover transition-opacity duration-200 ${tocar ? "opacity-100" : "opacity-0"}`}
        />
      )}
    </div>
  );
}

/**
 * Quadro neutro para quando não há imagem (trabalho antigo sem miniatura, vídeo de outra conta
 * cuja rede não manda a capa). `titulo` grande no meio (ex.: o nome da rede), `texto` pequeno.
 */
export function QuadroNeutro({ titulo, texto, className = "" }: { titulo?: string; texto?: string; className?: string }) {
  return (
    <div
      aria-hidden={!titulo}
      className={`absolute inset-0 flex flex-col items-center justify-center gap-2 overflow-hidden bg-[radial-gradient(120%_80%_at_30%_15%,rgba(139,92,246,0.22),transparent_60%),radial-gradient(90%_70%_at_80%_90%,rgba(56,189,248,0.14),transparent_60%)] bg-stage px-3 text-center ${className}`}
    >
      <span className="grid h-11 w-11 place-items-center rounded-full bg-white/10 ring-1 ring-white/15">
        <svg viewBox="0 0 24 24" className="ml-0.5 h-5 w-5 fill-white/80" aria-hidden="true">
          <path d="M8 5.5v13l11-6.5z" />
        </svg>
      </span>
      {titulo && <span className="font-display text-lg font-semibold tracking-tight text-white/90">{titulo}</span>}
      {texto && <span className="line-clamp-3 text-[0.75rem] leading-snug text-slate-300/80">{texto}</span>}
    </div>
  );
}

// ------------------------------------------------------------------ formato

/** Etiqueta da prévia: o que é nosso e o que é de outra conta nunca se confundem. */
export function EtiquetaPrevia({ p }: { p: PreviaFormato }) {
  const nosso = p.etiqueta === "nosso resultado";
  const teste = p.etiqueta === "teste interno";
  return (
    <span
      title={p.legenda || undefined}
      className={`rounded-full px-2 py-0.5 text-[0.72rem] font-bold shadow ${
        nosso
          ? "bg-emerald-500 text-emerald-950"
          : teste
            ? "bg-sky-400 text-sky-950"
            : "bg-amber-400 text-amber-950"
      }`}
    >
      {nosso ? "Nosso resultado" : teste ? "Teste interno" : "De outra conta"}
    </span>
  );
}

/**
 * Cartão vertical com a prévia do formato (vídeo em laço ou imagem). Sem prévia, o desenho do
 * formato dentro do visor. Formato sem receita no motor: etiqueta e nenhum clique.
 */
export function CartaoFormato({
  f,
  para,
  compacto,
  vitrine = false,
}: {
  f: FormatoComSituacao;
  /** Para onde o cartão leva quando o formato está pronto. */
  para: string;
  compacto?: boolean;
  /** Na vitrine do Início a prévia toca sozinha. */
  vitrine?: boolean;
}) {
  const [ativo, setAtivo] = useState(false);
  const p = f.previa;
  const eventos = {
    onMouseEnter: () => setAtivo(true),
    onMouseLeave: () => setAtivo(false),
    onFocus: () => setAtivo(true),
    onBlur: () => setAtivo(false),
    onTouchStart: () => setAtivo(true),
  };
  const corpo = (
    <>
      <div
        className={`relative grid place-items-center overflow-hidden rounded-[10px] bg-stage ${
          p ? "aspect-[9/14]" : `visor ${compacto ? "aspect-[4/5]" : "aspect-[5/6]"}`
        }`}
      >
        {p ? (
          <MidiaQueToca
            imagem={p.tipo === "imagem" ? p.url : p.poster}
            video={p.tipo === "video" ? p.url : null}
            alt={`Prévia: ${f.titulo}`}
            ativo={ativo}
            sempre={vitrine && f.pronto}
            className={f.pronto ? "" : "opacity-70 saturate-50"}
          />
        ) : (
          <div className={`${compacto ? "h-[70%] w-[70%]" : "h-[72%] w-[72%]"} ${f.pronto ? "" : "opacity-50"}`}>
            {f.desenho()}
          </div>
        )}
        {p && (
          <div className="pointer-events-none absolute inset-x-0 bottom-0 h-1/3 bg-gradient-to-t from-black/70 to-transparent" />
        )}
        <div className="absolute left-2.5 top-2.5 flex flex-wrap gap-1.5">
          {p && <EtiquetaPrevia p={p} />}
          {!f.pronto && (
            <span className="whitespace-nowrap rounded-full bg-raised/95 px-2 py-0.5 text-[0.72rem] font-semibold text-ink ring-1 ring-line-strong">
              {f.etiqueta}
            </span>
          )}
        </div>
      </div>
      <div className="space-y-1 px-1 pb-1 pt-3">
        <span className="block font-display text-[1.05rem] font-semibold leading-tight">{f.titulo}</span>
        {!compacto && <p className="text-[0.86rem] leading-snug text-muted">{f.frase}</p>}
        {!compacto && f.custo && <p className="text-[0.8rem] font-semibold text-ink/85 tabular">{f.custo}</p>}
        {!compacto && !f.pronto && f.bloqueio && (
          <p className="text-[0.8rem] leading-snug text-amber-200">Em construção: {f.bloqueio}.</p>
        )}
        {!compacto && p?.legenda && <p className="text-[0.75rem] leading-snug text-faint">Prévia: {p.legenda}.</p>}
      </div>
    </>
  );

  if (!f.pronto) {
    return (
      <div
        {...eventos}
        tabIndex={p ? 0 : undefined}
        className="panel h-full p-2.5"
        aria-label={`${f.titulo}: ${f.etiqueta.toLowerCase()}, ainda não pode ser iniciado`}
        title={f.bloqueio ? `Em construção: ${f.bloqueio}` : "Em construção. Ainda não pode ser iniciado."}
      >
        {corpo}
      </div>
    );
  }
  return (
    // Formato de blocos tem tela própria (f.para); os outros vão para onde a tela pedir.
    <Link to={f.para ?? para} {...eventos} className="group panel cartao-link block h-full p-2.5" aria-label={`Criar: ${f.titulo}`}>
      {corpo}
    </Link>
  );
}

// ------------------------------------------------------------------ vídeo pronto

/** Melhor vídeo para mostrar de um trabalho: o mais acabado que existir. */
export function videoDoTrabalho(t: TrabalhoBreve): string | null {
  const v = t.videos ?? {};
  // Receitas de loja, voz e cenas entregam com outro nome (loja, montar-cenas, voz).
  for (const k of ["som", "legendar", "cameras", "loja", "montar-cenas", "montar", "voz", "comparar"]) {
    if (v[k]) return v[k]!;
  }
  return null;
}

/** Miniatura pequena das listas de trabalhos; sem miniatura (trabalho antigo), quadro neutro. */
export function MiniaturaLinha({ jobId }: { jobId: string }) {
  const [falhou, setFalhou] = useState(false);
  return (
    <span className="relative block h-16 w-9 shrink-0 overflow-hidden rounded-[6px] bg-stage ring-1 ring-line">
      {falhou ? (
        <span aria-hidden="true" className="absolute inset-0 grid place-items-center bg-[radial-gradient(120%_80%_at_30%_15%,rgba(139,92,246,0.25),transparent_60%)]">
          <svg viewBox="0 0 24 24" className="ml-0.5 h-3.5 w-3.5 fill-white/60">
            <path d="M8 5.5v13l11-6.5z" />
          </svg>
        </span>
      ) : (
        <img src={api.miniaturaUrl(jobId)} alt="" loading="lazy" onError={() => setFalhou(true)} className="h-full w-full object-cover" />
      )}
    </span>
  );
}

/** Selos que valem para qualquer cartão de trabalho: material de terceiros. */
export function SeloTerceiros({ t, pequeno }: { t: Pick<TrabalhoBreve, "material_terceiros" | "fonte_direitos">; pequeno?: boolean }) {
  if (!t.material_terceiros || t.fonte_direitos === "referencia") return null;
  return (
    <span
      className={`rounded bg-amber-400/90 font-bold text-black ${pequeno ? "px-1.5 py-0.5 text-[0.68rem]" : "px-2 py-0.5 text-[0.75rem]"}`}
      title="Feito com vídeo ou foto de outra pessoa: serve só para teste e nunca vai para a pasta de postar."
    >
      terceiros: só teste
    </span>
  );
}

const ROTULO_ORIGEM_MINIATURA: Partial<Record<OrigemMiniatura, string>> = {
  imagem: "Quadro-chave",
  origem: "Quadro do vídeo de origem",
};

/** Pede de uma vez de onde vem a miniatura de cada trabalho (para rotular "vídeo de origem"). */
export function useOrigensMiniatura(ids: string[]): Record<string, OrigemMiniatura> {
  const [origens, setOrigens] = useState<Record<string, OrigemMiniatura>>({});
  const chave = ids.join(",");
  useEffect(() => {
    if (!chave) return;
    let vivo = true;
    api
      .miniaturas(chave.split(","))
      .then((r) => {
        if (vivo) setOrigens(Object.fromEntries(Object.entries(r).map(([k, v]) => [k, v.origem])));
      })
      .catch(() => {});
    return () => {
      vivo = false;
    };
  }, [chave]);
  return origens;
}

/**
 * Cartão da galeria: a miniatura (JPEG gerado pela fábrica) e o vídeo só ao passar o mouse ou
 * tocar. O selo de evidência fica SEMPRE por cima (um simulado nunca pode parecer real).
 */
export function CartaoVideo({ t, origem }: { t: TrabalhoBreve; origem?: OrigemMiniatura }) {
  const [ativo, setAtivo] = useState(false);
  const src = videoDoTrabalho(t);
  const simulado = t.resumo.evidencia === "simulado";
  const rotuloOrigem = origem ? ROTULO_ORIGEM_MINIATURA[origem] : undefined;
  return (
    <Link
      to={`/trabalho/${t.id}`}
      className="group block"
      aria-label={`Abrir ${t.fonte_titulo || ROTULO_RECEITA[t.receita] || "trabalho"}`}
      onMouseEnter={() => setAtivo(true)}
      onMouseLeave={() => setAtivo(false)}
      onFocus={() => setAtivo(true)}
      onBlur={() => setAtivo(false)}
      onTouchStart={() => setAtivo(true)}
    >
      <div
        className={`relative aspect-[9/16] overflow-hidden rounded-[12px] bg-stage ring-1 transition-shadow group-hover:ring-accent ${
          simulado ? "ring-2 ring-ev-simulado" : "ring-line"
        }`}
      >
        <MidiaQueToca imagem={api.miniaturaUrl(t.id)} video={src} alt="" ativo={ativo} />
        <div className="absolute inset-x-0 top-0 flex flex-wrap items-start gap-1.5 bg-gradient-to-b from-black/60 to-transparent p-2 pb-6">
          <EvidenciaSelo evidencia={t.resumo.evidencia} />
          {t.fonte_direitos === "referencia" && (
            <span
              className="rounded bg-black/75 px-1.5 py-0.5 text-[0.72rem] font-semibold text-amber-200"
              title="Feito a partir de um vídeo de terceiros: só para estudo, não publicar."
            >
              Base de terceiros
            </span>
          )}
          <SeloTerceiros t={t} pequeno />
        </div>
        <div className="absolute inset-x-0 bottom-0 space-y-1 bg-gradient-to-t from-black/85 via-black/45 to-transparent p-2.5 pt-10">
          {rotuloOrigem && (
            <span className="block text-[0.72rem] font-semibold text-slate-200" title="Ainda não há vídeo pronto: esta imagem não é o resultado final.">
              {rotuloOrigem}
            </span>
          )}
          <EstadoSelo estado={t.estado} naFila={t.na_fila} filaPlaca={t.fila_placa} />
        </div>
      </div>
      <div className="px-0.5 pt-2">
        <div className="truncate text-[0.92rem] font-semibold group-hover:text-accent-strong">
          {t.fonte_titulo || ROTULO_RECEITA[t.receita] || "Trabalho"}
        </div>
        <div className="flex items-center justify-between gap-2 text-[0.8rem] text-muted">
          <span className="truncate">
            {ROTULO_RECEITA[t.receita] ?? t.receita}, {data(t.criado_em)}
          </span>
          <span className="shrink-0 tabular" title="Custo deste trabalho">
            {brl(t.resumo.cost_brl)}
          </span>
        </div>
      </div>
    </Link>
  );
}
