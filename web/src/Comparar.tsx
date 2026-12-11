// Comparar antes e depois arrastando uma barra: o original à esquerda, o novo à direita.
// A barra anda com o mouse, com o dedo e com o teclado (setas; Home e End nas pontas).

import { useCallback, useEffect, useRef, useState, type KeyboardEvent, type PointerEvent, type ReactNode } from "react";
import { relogio } from "./texto";

function useBarra(inicial = 50) {
  const [pos, setPos] = useState(inicial);
  const caixa = useRef<HTMLDivElement | null>(null);
  const arrastando = useRef(false);

  const deClientX = useCallback((x: number) => {
    const r = caixa.current?.getBoundingClientRect();
    if (!r || r.width === 0) return;
    setPos(Math.min(100, Math.max(0, ((x - r.left) / r.width) * 100)));
  }, []);

  const eventos = {
    onPointerDown: (e: PointerEvent<HTMLDivElement>) => {
      arrastando.current = true;
      e.currentTarget.setPointerCapture(e.pointerId);
      deClientX(e.clientX);
    },
    onPointerMove: (e: PointerEvent<HTMLDivElement>) => {
      if (arrastando.current) deClientX(e.clientX);
    },
    onPointerUp: () => {
      arrastando.current = false;
    },
  };

  function teclado(e: KeyboardEvent<HTMLDivElement>) {
    const passo = e.shiftKey ? 10 : 2;
    const mapa: Record<string, number> = {
      ArrowLeft: pos - passo,
      ArrowDown: pos - passo,
      ArrowRight: pos + passo,
      ArrowUp: pos + passo,
      PageDown: pos - 10,
      PageUp: pos + 10,
      Home: 0,
      End: 100,
    };
    if (e.key in mapa) {
      e.preventDefault();
      setPos(Math.min(100, Math.max(0, mapa[e.key] ?? pos)));
    }
  }

  return { pos, caixa, eventos, teclado };
}

/** A caixa com as duas camadas, a barra e os rótulos. `depois` fica recortado à direita. */
function Moldura({
  antes,
  depois,
  proporcao,
  rotuloAntes,
  rotuloDepois,
  descricao,
}: {
  antes: ReactNode;
  depois: ReactNode;
  proporcao: number;
  rotuloAntes: string;
  rotuloDepois: string;
  descricao: string;
}) {
  const { pos, caixa, eventos, teclado } = useBarra();
  return (
    <div
      ref={caixa}
      {...eventos}
      className="relative mx-auto touch-none select-none overflow-hidden rounded-md bg-black"
      style={{ aspectRatio: String(proporcao), width: `min(100%, calc(62vh * ${proporcao.toFixed(4)}))` }}
    >
      <div className="absolute inset-0">{antes}</div>
      <div className="absolute inset-0" style={{ clipPath: `inset(0 0 0 ${pos}%)` }}>
        {depois}
      </div>
      <span className="pointer-events-none absolute left-2 top-2 rounded bg-black/65 px-1.5 py-0.5 text-[0.75rem] font-semibold text-white">
        {rotuloAntes}
      </span>
      <span className="pointer-events-none absolute right-2 top-2 rounded bg-accent-fill px-1.5 py-0.5 text-[0.75rem] font-semibold text-white">
        {rotuloDepois}
      </span>
      <div
        role="slider"
        tabIndex={0}
        aria-label={descricao}
        aria-valuemin={0}
        aria-valuemax={100}
        aria-valuenow={Math.round(pos)}
        aria-valuetext={`${Math.round(pos)}% ${rotuloAntes.toLowerCase()}, ${100 - Math.round(pos)}% ${rotuloDepois.toLowerCase()}`}
        onKeyDown={teclado}
        className="absolute inset-y-0 -ml-5 flex w-10 cursor-ew-resize justify-center focus-visible:outline-none [&:focus-visible>span:last-child]:ring-4 [&:focus-visible>span:last-child]:ring-amber-300"
        style={{ left: `${pos}%` }}
      >
        <span aria-hidden="true" className="h-full w-0.5 bg-white shadow-[0_0_0_1px_rgba(0,0,0,0.35)]" />
        <span
          aria-hidden="true"
          className="absolute top-1/2 grid h-9 w-9 -translate-y-1/2 place-items-center rounded-full bg-white text-[0.8rem] font-bold text-stage shadow"
        >
          ‹›
        </span>
      </div>
    </div>
  );
}

export function ComparadorImagens({ antes, depois, titulo }: { antes: string; depois: string; titulo: string }) {
  const [proporcao, setProporcao] = useState(9 / 16);
  return (
    <figure className="space-y-2">
      <Moldura
        proporcao={proporcao}
        rotuloAntes="Original"
        rotuloDepois="Novo"
        descricao={`${titulo}: mover a barra entre o original e o novo`}
        antes={
          <img
            src={antes}
            alt={`${titulo}, original`}
            draggable={false}
            onLoad={(e) => {
              const i = e.currentTarget;
              if (i.naturalWidth && i.naturalHeight) setProporcao(i.naturalWidth / i.naturalHeight);
            }}
            className="h-full w-full object-contain"
          />
        }
        depois={<img src={depois} alt={`${titulo}, novo`} draggable={false} className="h-full w-full object-contain" />}
      />
      <figcaption className="text-center text-[0.8rem] text-slate-300">
        Arraste a barra ou use as setas do teclado.
      </figcaption>
    </figure>
  );
}

/** Dois vídeos no mesmo tempo: tocar, pausar e pular valem para os dois. */
export function ComparadorVideos({ antes, depois }: { antes: string; depois: string }) {
  const va = useRef<HTMLVideoElement | null>(null);
  const vb = useRef<HTMLVideoElement | null>(null);
  const [proporcao, setProporcao] = useState(9 / 16);
  const [tocando, setTocando] = useState(false);
  const [tempo, setTempo] = useState(0);
  const [total, setTotal] = useState(0);

  // O original manda no relógio; o novo segue (corrige se escorregar mais de 1/12 s).
  const sincronizar = useCallback(() => {
    const a = va.current;
    const b = vb.current;
    if (!a || !b) return;
    setTempo(a.currentTime);
    if (Math.abs(b.currentTime - a.currentTime) > 0.08) b.currentTime = a.currentTime;
  }, []);

  useEffect(() => {
    const a = va.current;
    if (!a) return;
    const fim = () => {
      setTocando(false);
      vb.current?.pause();
    };
    a.addEventListener("ended", fim);
    return () => a.removeEventListener("ended", fim);
  }, []);

  async function alternar() {
    const a = va.current;
    const b = vb.current;
    if (!a || !b) return;
    if (tocando) {
      a.pause();
      b.pause();
      setTocando(false);
      return;
    }
    b.currentTime = a.currentTime;
    try {
      await Promise.all([a.play(), b.play()]);
      setTocando(true);
    } catch {
      a.pause();
      b.pause();
    }
  }

  function pular(t: number) {
    if (va.current) va.current.currentTime = t;
    if (vb.current) vb.current.currentTime = t;
    setTempo(t);
  }

  return (
    <figure className="space-y-2">
      <Moldura
        proporcao={proporcao}
        rotuloAntes="Original"
        rotuloDepois="Novo"
        descricao="Vídeo: mover a barra entre o original e o novo"
        antes={
          <video
            ref={va}
            src={antes}
            muted
            playsInline
            preload="auto"
            onTimeUpdate={sincronizar}
            onLoadedMetadata={(e) => {
              const v = e.currentTarget;
              if (v.videoWidth && v.videoHeight) setProporcao(v.videoWidth / v.videoHeight);
              setTotal(v.duration || 0);
            }}
            className="h-full w-full object-contain"
            aria-label="Vídeo original"
          />
        }
        depois={
          <video ref={vb} src={depois} playsInline preload="auto" className="h-full w-full object-contain" aria-label="Vídeo novo (com som)" />
        }
      />
      <div className="mx-auto flex max-w-xl items-center gap-3 px-1 text-slate-200">
        <button type="button" onClick={alternar} className="btn btn-small min-w-24 bg-white text-stage hover:bg-slate-200">
          {tocando ? "Pausar" : "Tocar"}
        </button>
        <label className="flex flex-1 items-center gap-2 text-[0.8rem]">
          <span className="sr-only">Posição no vídeo</span>
          <input
            type="range"
            min={0}
            max={total || 0}
            step={0.05}
            value={Math.min(tempo, total || 0)}
            onChange={(e) => pular(Number(e.target.value))}
            className="flex-1 accent-white"
          />
          <span className="tabular">
            {relogio(tempo)} / {relogio(total)}
          </span>
        </label>
      </div>
      <figcaption className="text-center text-[0.8rem] text-slate-300">
        Os dois tocam juntos; o som é o do vídeo novo. Arraste a barra ou use as setas.
      </figcaption>
    </figure>
  );
}
