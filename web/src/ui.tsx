import { useCallback, useEffect, useRef, useState, type ReactNode } from "react";
import { marked } from "marked";
import {
  EXPLICA_ESTADO_CATALOGO,
  EXPLICA_EVIDENCIA,
  ROTULO_ESTADO_CATALOGO,
  ROTULO_EVIDENCIA,
  rotuloEstado,
} from "./texto";

// ------------------------------------------------------------------ dados

export interface Carga<T> {
  dados: T | null;
  erro: string | null;
  carregando: boolean;
  recarregar: () => Promise<void>;
  definir: (dados: T) => void;
}

/** Carrega dados da API e expõe recarregar. Ignora respostas de pedidos antigos. */
export function useCarregar<T>(carregar: () => Promise<T>, deps: unknown[]): Carga<T> {
  const [dados, setDados] = useState<T | null>(null);
  const [erro, setErro] = useState<string | null>(null);
  const [carregando, setCarregando] = useState(true);
  const geracao = useRef(0);
  // eslint-disable-next-line react-hooks/exhaustive-deps
  const fn = useCallback(carregar, deps);

  const recarregar = useCallback(async () => {
    const minha = ++geracao.current;
    setCarregando(true);
    try {
      const r = await fn();
      if (minha === geracao.current) {
        setDados(r);
        setErro(null);
      }
    } catch (e) {
      if (minha === geracao.current) setErro(e instanceof Error ? e.message : String(e));
    } finally {
      if (minha === geracao.current) setCarregando(false);
    }
  }, [fn]);

  useEffect(() => {
    void recarregar();
  }, [recarregar]);

  return { dados, erro, carregando, recarregar, definir: setDados };
}

export function mensagem(e: unknown): string {
  return e instanceof Error ? e.message : String(e);
}

// ------------------------------------------------------------------ selos

const COR_ESTADO: Record<string, string> = {
  pendente: "bg-slate-100 text-slate-700 ring-slate-300",
  rodando: "bg-accent-soft text-accent-strong ring-accent/40",
  concluido: "bg-white text-ink ring-line-strong",
  falhou: "bg-red-50 text-red-800 ring-red-300",
  desatualizado: "bg-amber-50 text-amber-900 ring-amber-300",
  aguardando: "bg-violet-50 text-violet-900 ring-violet-300",
  parado: "bg-orange-50 text-orange-900 ring-orange-300",
};

const PONTO_ESTADO: Record<string, string> = {
  pendente: "bg-slate-400",
  rodando: "bg-accent animate-pulse",
  concluido: "bg-emerald-600",
  falhou: "bg-red-600",
  desatualizado: "bg-amber-500",
  aguardando: "bg-violet-600",
  parado: "bg-orange-500",
};

export function PontoEstado({ estado }: { estado: string }) {
  return (
    <span
      aria-hidden="true"
      className={`inline-block h-2 w-2 shrink-0 rounded-full ${PONTO_ESTADO[estado] ?? "bg-slate-400"}`}
    />
  );
}

export function EstadoSelo({ estado, naFila }: { estado: string; naFila?: boolean }) {
  const texto = naFila && estado !== "rodando" ? "Na fila" : rotuloEstado(estado);
  const chave = naFila && estado !== "rodando" ? "pendente" : estado;
  return (
    <span
      className={`inline-flex items-center gap-1.5 rounded-full px-2.5 py-0.5 text-[0.8rem] font-semibold ring-1 ring-inset ${COR_ESTADO[chave] ?? COR_ESTADO.pendente}`}
    >
      <PontoEstado estado={chave} />
      {texto}
    </span>
  );
}

const COR_EVIDENCIA: Record<string, string> = {
  montagem: "bg-ev-montagem text-white",
  simulado: "bg-ev-simulado text-white",
  externo: "bg-ev-externo text-white",
  generativo: "bg-ev-generativo text-white",
};

/** Selo de evidência. "grande" é usado no cabeçalho do trabalho. */
export function EvidenciaSelo({ evidencia, grande }: { evidencia: string; grande?: boolean }) {
  const rotulo = ROTULO_EVIDENCIA[evidencia] ?? evidencia;
  const tamanho = grande ? "px-3 py-1 text-sm" : "px-2 py-0.5 text-[0.75rem]";
  return (
    <span
      title={EXPLICA_EVIDENCIA[evidencia]}
      className={`inline-flex items-center gap-1 rounded font-display font-bold uppercase tracking-wider ${tamanho} ${COR_EVIDENCIA[evidencia] ?? "bg-slate-500 text-white"} ${evidencia === "simulado" ? "ring-2 ring-red-300" : ""}`}
    >
      {evidencia === "simulado" && <span aria-hidden="true">⚠</span>}
      {rotulo}
    </span>
  );
}

const COR_CATALOGO: Record<string, string> = {
  campeao: "bg-emerald-50 text-emerald-900 ring-emerald-300",
  candidato: "bg-sky-50 text-sky-900 ring-sky-300",
  bancada: "bg-slate-100 text-slate-700 ring-slate-300",
  aposentado: "bg-stone-100 text-stone-600 ring-stone-300",
};

export function EstadoCatalogoSelo({ estado }: { estado: string }) {
  return (
    <span
      title={EXPLICA_ESTADO_CATALOGO[estado]}
      className={`inline-flex rounded-full px-2 py-0.5 text-[0.75rem] font-semibold ring-1 ring-inset ${COR_CATALOGO[estado] ?? COR_CATALOGO.bancada}`}
    >
      {ROTULO_ESTADO_CATALOGO[estado] ?? estado}
    </span>
  );
}

// ------------------------------------------------------------------ blocos

export function Erro({ children, onFechar }: { children: ReactNode; onFechar?: () => void }) {
  if (!children) return null;
  return (
    <div
      role="alert"
      className="flex items-start gap-3 rounded-md border border-red-300 bg-red-50 px-3 py-2 text-sm text-red-900"
    >
      <span className="flex-1">{children}</span>
      {onFechar && (
        <button type="button" onClick={onFechar} className="font-semibold underline">
          Fechar
        </button>
      )}
    </div>
  );
}

export function Aviso({ children }: { children: ReactNode }) {
  return (
    <div className="rounded-md border border-line bg-accent-soft/60 px-3 py-2 text-sm text-ink">
      {children}
    </div>
  );
}

export function Carregando({ texto = "Carregando…" }: { texto?: string }) {
  return (
    <p role="status" className="py-8 text-center text-muted">
      {texto}
    </p>
  );
}

export function Vazio({ titulo, children }: { titulo: string; children?: ReactNode }) {
  return (
    <div className="rounded-lg border border-dashed border-line-strong px-6 py-10 text-center">
      <p className="font-display text-lg">{titulo}</p>
      {children && <div className="mt-2 text-sm text-muted">{children}</div>}
    </div>
  );
}

marked.setOptions({ gfm: true, breaks: false });

/** Markdown de arquivo local nosso (TAREFAS-DO-AMANDUS.md). Links abrem em nova aba. */
export function Markdown({ texto, className = "" }: { texto: string; className?: string }) {
  if (!texto.trim()) return null;
  const html = (marked.parse(texto, { async: false }) as string).replace(
    /<a href=/g,
    '<a target="_blank" rel="noreferrer" href=',
  );
  return <div className={`prose-local ${className}`} dangerouslySetInnerHTML={{ __html: html }} />;
}
