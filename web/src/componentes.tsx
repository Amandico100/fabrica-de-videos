// Peças visuais repetidas nas telas da casca nova (Início, Criar, Formatos, Produção, Biblioteca).
import { useRef, type ReactNode } from "react";
import { Link } from "react-router-dom";
import type { TrabalhoBreve } from "./api";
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

// ------------------------------------------------------------------ formato

/**
 * Cartão vertical (9:16, como o vídeo que sai) com o desenho do formato dentro do visor.
 * Formato sem receita no motor: etiqueta "em construção" e nenhum clique.
 */
export function CartaoFormato({
  f,
  para,
  compacto,
}: {
  f: FormatoComSituacao;
  /** Para onde o cartão leva quando o formato está pronto. */
  para: string;
  compacto?: boolean;
}) {
  const corpo = (
    <>
      <div
        className={`visor grid place-items-center overflow-hidden rounded-[10px] bg-stage ${
          compacto ? "aspect-[4/5]" : "aspect-[5/6]"
        }`}
      >
        <div className={`${compacto ? "h-[70%] w-[70%]" : "h-[72%] w-[72%]"} ${f.pronto ? "" : "opacity-50"}`}>
          {f.desenho()}
        </div>
        {!f.pronto && (
          <span className="absolute left-1/2 top-4 -translate-x-1/2 whitespace-nowrap rounded-full bg-raised px-2 py-0.5 text-[0.75rem] font-semibold text-muted ring-1 ring-line-strong">
            {f.etiqueta}
          </span>
        )}
      </div>
      <div className="space-y-1 px-1 pb-1 pt-3">
        <div className="flex items-center justify-between gap-2">
          <span className="font-display text-[1.08rem] font-semibold leading-tight">{f.titulo}</span>
        </div>
        {!compacto && <p className="text-[0.86rem] leading-snug text-muted">{f.frase}</p>}
        {!compacto && f.custo && <p className="text-[0.8rem] font-semibold text-ink/85 tabular">{f.custo}</p>}
        {!compacto && !f.pronto && f.bloqueio && (
          <p className="text-[0.8rem] leading-snug text-amber-200">Por que ainda não: {f.bloqueio}</p>
        )}
      </div>
    </>
  );

  if (!f.pronto) {
    return (
      <div
        className="panel h-full p-2.5"
        aria-label={`${f.titulo}: ${f.etiqueta.toLowerCase()}, ainda não pode ser iniciado`}
        title={f.bloqueio ? `Ainda não pode ser iniciado: ${f.bloqueio}` : "Ainda não pode ser iniciado."}
      >
        {corpo}
      </div>
    );
  }
  return (
    <Link to={para} className="group panel cartao-link block h-full p-2.5" aria-label={`Criar: ${f.titulo}`}>
      {corpo}
    </Link>
  );
}

// ------------------------------------------------------------------ vídeo pronto

/** Melhor vídeo para mostrar de um trabalho: o mais acabado que existir. */
export function videoDoTrabalho(t: TrabalhoBreve): string | null {
  const v = t.videos ?? {};
  return v.som ?? v.legendar ?? v.cameras ?? v.montar ?? v.comparar ?? null;
}

/**
 * Cartão da galeria: o vídeo em pé, com o selo de evidência SEMPRE por cima (um simulado
 * nunca pode parecer real). Passar o mouse toca sem som.
 */
export function CartaoVideo({ t }: { t: TrabalhoBreve }) {
  const ref = useRef<HTMLVideoElement>(null);
  const src = videoDoTrabalho(t);
  const simulado = t.resumo.evidencia === "simulado";
  return (
    <Link
      to={`/trabalho/${t.id}`}
      className="group block"
      aria-label={`Abrir ${t.fonte_titulo || ROTULO_RECEITA[t.receita] || "trabalho"}`}
      onMouseEnter={() => void ref.current?.play().catch(() => {})}
      onMouseLeave={() => ref.current?.pause()}
      onFocus={() => void ref.current?.play().catch(() => {})}
      onBlur={() => ref.current?.pause()}
    >
      <div
        className={`relative aspect-[9/16] overflow-hidden rounded-[12px] bg-stage ring-1 transition-shadow group-hover:ring-accent ${
          simulado ? "ring-2 ring-ev-simulado" : "ring-line"
        }`}
      >
        {src ? (
          <video
            ref={ref}
            src={`${src}#t=0.5`}
            preload="metadata"
            muted
            loop
            playsInline
            className="h-full w-full object-cover"
          />
        ) : (
          <div className="grid h-full place-items-center px-4 text-center text-[0.82rem] text-faint">
            Ainda sem vídeo pronto
          </div>
        )}
        <div className="absolute inset-x-0 top-0 flex flex-wrap items-start gap-1.5 p-2">
          <EvidenciaSelo evidencia={t.resumo.evidencia} />
          {t.fonte_direitos === "referencia" && (
            <span
              className="rounded bg-black/70 px-1.5 py-0.5 text-[0.72rem] font-semibold text-amber-200"
              title="Feito a partir de um vídeo de terceiros: só para estudo, não publicar."
            >
              Base de terceiros
            </span>
          )}
        </div>
        <div className="absolute inset-x-0 bottom-0 bg-gradient-to-t from-black/85 via-black/40 to-transparent p-2.5 pt-8">
          <EstadoSelo estado={t.estado} naFila={t.na_fila} />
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
