// Fala como entrada: gravar pelo microfone do navegador (ou escolher um arquivo de áudio),
// ouvir antes de enviar e, como 2ª opção, digitar o texto para a voz criada (mais sintética).
// Usado no Apresentador de IA, na "Fala nova" do Refazer vídeo e na voz do personagem.
import { useEffect, useRef, useState, type ReactNode } from "react";
import { ErroApi, api, type AudioEnviado } from "./api";
import { mensagem } from "./ui";

/** Extensões que a fábrica aceita como áudio (fabrica/placa/voz.py, EXTENSOES). */
const ACEITAS = [".wav", ".mp3", ".m4a", ".flac", ".ogg", ".aac"];

function extensao(nome: string): string {
  const i = nome.lastIndexOf(".");
  return i >= 0 ? nome.slice(i).toLowerCase() : "";
}

function segundos(s: number): string {
  const m = Math.floor(s / 60);
  const r = Math.floor(s % 60);
  return `${m}:${String(r).padStart(2, "0")}`;
}

/** Áudio decodificado → WAV 16 bits mono (formato que a fábrica sempre aceita). */
function paraWav(buffer: AudioBuffer): Blob {
  const canais = buffer.numberOfChannels;
  const n = buffer.length;
  const mono = new Float32Array(n);
  for (let c = 0; c < canais; c++) {
    const dados = buffer.getChannelData(c);
    for (let i = 0; i < n; i++) mono[i]! += dados[i]! / canais;
  }
  const taxa = buffer.sampleRate;
  const bytes = new ArrayBuffer(44 + n * 2);
  const v = new DataView(bytes);
  const texto = (pos: number, s: string) => {
    for (let i = 0; i < s.length; i++) v.setUint8(pos + i, s.charCodeAt(i));
  };
  texto(0, "RIFF");
  v.setUint32(4, 36 + n * 2, true);
  texto(8, "WAVE");
  texto(12, "fmt ");
  v.setUint32(16, 16, true);
  v.setUint16(20, 1, true);
  v.setUint16(22, 1, true);
  v.setUint32(24, taxa, true);
  v.setUint32(28, taxa * 2, true);
  v.setUint16(32, 2, true);
  v.setUint16(34, 16, true);
  texto(36, "data");
  v.setUint32(40, n * 2, true);
  for (let i = 0; i < n; i++) {
    const x = Math.max(-1, Math.min(1, mono[i]!));
    v.setInt16(44 + i * 2, x < 0 ? x * 0x8000 : x * 0x7fff, true);
  }
  return new Blob([bytes], { type: "audio/wav" });
}

/** Converte qualquer áudio que o navegador toca (gravação webm, opus...) para WAV. */
async function converterParaWav(blob: Blob, nome: string): Promise<File> {
  const Ctx = window.AudioContext ?? (window as unknown as { webkitAudioContext?: typeof AudioContext }).webkitAudioContext;
  if (!Ctx) throw new Error("este navegador não converte áudio");
  const ctx = new Ctx();
  try {
    const buffer = await ctx.decodeAudioData(await blob.arrayBuffer());
    return new File([paraWav(buffer)], nome.replace(/\.[^.]+$/, "") + ".wav", { type: "audio/wav" });
  } finally {
    void ctx.close();
  }
}

/** Deixa o arquivo num formato que a fábrica aceita (converte para WAV quando precisa). */
async function prepararArquivo(f: File): Promise<File> {
  if (ACEITAS.includes(extensao(f.name))) return f;
  return converterParaWav(f, f.name || "gravacao");
}

/**
 * Gravar pelo microfone ou escolher um arquivo; ouvir; e só então usar. Se o navegador negar o
 * microfone, explica e deixa escolher o arquivo.
 */
export function GravadorAudio({
  rotuloUsar = "Usar esta gravação",
  ocupado = false,
  onUsar,
  dica,
}: {
  rotuloUsar?: string;
  ocupado?: boolean;
  onUsar: (arquivo: File) => void | Promise<void>;
  dica?: string;
}) {
  const [arquivo, setArquivo] = useState<File | null>(null);
  const [url, setUrl] = useState<string | null>(null);
  const [gravando, setGravando] = useState(false);
  const [tempo, setTempo] = useState(0);
  const [erro, setErro] = useState<string | null>(null);
  const [preparando, setPreparando] = useState(false);
  const gravador = useRef<MediaRecorder | null>(null);
  const pedacos = useRef<Blob[]>([]);
  const relogio = useRef<number | null>(null);
  const entrada = useRef<HTMLInputElement>(null);
  const temMicrofone = typeof navigator !== "undefined" && !!navigator.mediaDevices?.getUserMedia && typeof MediaRecorder !== "undefined";

  useEffect(() => {
    return () => {
      if (url) URL.revokeObjectURL(url);
    };
  }, [url]);
  useEffect(() => {
    return () => {
      if (relogio.current) window.clearInterval(relogio.current);
      gravador.current?.stream.getTracks().forEach((t) => t.stop());
    };
  }, []);

  function mostrar(f: File | null) {
    setArquivo(f);
    setUrl(f ? URL.createObjectURL(f) : null);
  }

  async function comecar() {
    setErro(null);
    try {
      const fluxo = await navigator.mediaDevices.getUserMedia({ audio: { echoCancellation: true, noiseSuppression: false } });
      const r = new MediaRecorder(fluxo);
      pedacos.current = [];
      r.ondataavailable = (e) => {
        if (e.data.size) pedacos.current.push(e.data);
      };
      r.onstop = async () => {
        fluxo.getTracks().forEach((t) => t.stop());
        const bruto = new Blob(pedacos.current, { type: r.mimeType || "audio/webm" });
        setPreparando(true);
        try {
          mostrar(await converterParaWav(bruto, "gravacao"));
        } catch {
          const ext = /ogg/.test(bruto.type) ? ".ogg" : /mp4|aac/.test(bruto.type) ? ".m4a" : ".webm";
          mostrar(new File([bruto], `gravacao${ext}`, { type: bruto.type }));
          if (ext === ".webm") setErro("Não consegui converter a gravação para um formato que a fábrica aceita. Grave no celular e escolha o arquivo.");
        } finally {
          setPreparando(false);
        }
      };
      gravador.current = r;
      r.start();
      setGravando(true);
      setTempo(0);
      relogio.current = window.setInterval(() => setTempo((s) => s + 1), 1000);
    } catch (e) {
      const negado = e instanceof DOMException && (e.name === "NotAllowedError" || e.name === "SecurityError");
      setErro(
        negado
          ? "O navegador não deixou usar o microfone. Libere o microfone no cadeado ao lado do endereço, ou grave no celular e escolha o arquivo abaixo."
          : `Não achei um microfone para gravar (${e instanceof Error ? e.message : String(e)}). Grave no celular e escolha o arquivo abaixo.`,
      );
    }
  }

  function parar() {
    if (relogio.current) window.clearInterval(relogio.current);
    relogio.current = null;
    setGravando(false);
    gravador.current?.stop();
  }

  async function escolher(f: File | undefined) {
    if (!f) return;
    setErro(null);
    setPreparando(true);
    try {
      mostrar(await prepararArquivo(f));
    } catch {
      setErro(`Não consegui ler "${f.name}" como áudio. Use WAV, MP3, M4A, OGG, FLAC ou AAC.`);
    } finally {
      setPreparando(false);
      if (entrada.current) entrada.current.value = "";
    }
  }

  return (
    <div className="space-y-2">
      {dica && <p className="text-[0.8rem] text-muted">{dica}</p>}
      {!arquivo && (
        <div className="flex flex-wrap items-center gap-2">
          {temMicrofone &&
            (gravando ? (
              <button type="button" className="btn btn-small bg-red-600 font-semibold text-white hover:bg-red-500" onClick={parar}>
                <span aria-hidden="true" className="mr-1 inline-block h-2.5 w-2.5 animate-pulse rounded-full bg-white" />
                Parar ({segundos(tempo)})
              </button>
            ) : (
              <button type="button" className="btn btn-primary btn-small" disabled={preparando || ocupado} onClick={() => void comecar()}>
                Gravar pelo microfone
              </button>
            ))}
          {!gravando && (
            <label className="btn btn-secondary btn-small cursor-pointer">
              Escolher arquivo de áudio
              <input
                ref={entrada}
                type="file"
                accept="audio/*,.wav,.mp3,.m4a,.ogg,.flac,.aac,.opus,.webm"
                className="sr-only"
                aria-label="Arquivo de áudio"
                disabled={preparando || ocupado}
                onChange={(e) => void escolher(e.target.files?.[0])}
              />
            </label>
          )}
          {!temMicrofone && (
            <span className="text-[0.78rem] text-muted">Este navegador não grava áudio: escolha um arquivo gravado no celular.</span>
          )}
        </div>
      )}
      {preparando && <p className="text-[0.82rem] text-muted">Preparando o áudio…</p>}
      {arquivo && url && (
        <div className="space-y-2 rounded-[10px] border border-line bg-paper p-2.5">
          <p className="text-[0.8rem] text-muted">Ouça antes de enviar ({arquivo.name}):</p>
          <audio controls src={url} className="w-full" aria-label="Ouvir a gravação" />
          <div className="flex flex-wrap gap-2">
            <button type="button" className="btn btn-primary btn-small" disabled={ocupado} onClick={() => void onUsar(arquivo)}>
              {ocupado ? "Enviando…" : rotuloUsar}
            </button>
            <button type="button" className="btn btn-ghost btn-small" disabled={ocupado} onClick={() => mostrar(null)}>
              Descartar e gravar de novo
            </button>
          </div>
        </div>
      )}
      {erro && <p role="alert" className="text-[0.82rem] text-amber-200">{erro}</p>}
    </div>
  );
}

export type ValorFala =
  | { modo: "gravacao"; audio: AudioEnviado | null }
  | { modo: "texto"; texto: string };

/** A fábrica ainda não recebe gravação solta pelo painel (rota de envio de áudio). */
export const SEM_ROTA_DE_AUDIO =
  "Esta fábrica ainda não recebe a gravação pelo painel (falta a rota de envio de áudio no motor; já pedi). Por enquanto, use a linha de comando ou deixe sem gravação.";

/**
 * Campo "Fala" dos formulários: 1ª opção a gravação (mais natural), 2ª opção o texto para a voz
 * criada (rotulada "mais sintética"). A gravação vira um artefato de áudio do projeto.
 */
export function CampoFala({
  slug,
  valor,
  onMudar,
  permitirTexto = true,
  rotuloTexto = "Texto para a voz criada",
  avisoTexto,
  semGravacao,
}: {
  slug: string;
  valor: ValorFala;
  onMudar: (v: ValorFala) => void;
  permitirTexto?: boolean;
  rotuloTexto?: string;
  /** Aviso extra na opção de texto. */
  avisoTexto?: string;
  /** O que acontece se não mandar gravação (ex.: o roteiro para no portão). */
  semGravacao?: ReactNode;
}) {
  return (
    <div className="space-y-3">
      <div role="radiogroup" aria-label="De onde vem a fala" className="grid gap-2 sm:grid-cols-2">
        <button
          type="button"
          role="radio"
          aria-checked={valor.modo === "gravacao"}
          onClick={() => onMudar({ modo: "gravacao", audio: valor.modo === "gravacao" ? valor.audio : null })}
          className={`rounded-[10px] border-2 p-2.5 text-left ${valor.modo === "gravacao" ? "border-accent bg-accent-soft/50" : "border-line hover:border-line-strong"}`}
        >
          <span className="block font-semibold">Gravação sua</span>
          <span className="block text-[0.8rem] text-emerald-200">mais natural (recomendado)</span>
          <span className="block text-[0.76rem] text-muted">Você fala; a fábrica troca só o timbre pela voz do personagem.</span>
        </button>
        {permitirTexto && (
          <button
            type="button"
            role="radio"
            aria-checked={valor.modo === "texto"}
            onClick={() => onMudar({ modo: "texto", texto: valor.modo === "texto" ? valor.texto : "" })}
            className={`rounded-[10px] border-2 p-2.5 text-left ${valor.modo === "texto" ? "border-accent bg-accent-soft/50" : "border-line hover:border-line-strong"}`}
          >
            <span className="block font-semibold">Digitar o texto</span>
            <span className="block text-[0.8rem] text-amber-200">mais sintética</span>
            <span className="block text-[0.76rem] text-muted">Uma voz criada lê o texto. Soa menos natural.</span>
          </button>
        )}
      </div>

      {valor.modo === "gravacao" && (
        <CampoGravacao slug={slug} audio={valor.audio} onMudar={(audio) => onMudar({ modo: "gravacao", audio })} semGravacao={semGravacao} />
      )}

      {valor.modo === "texto" && (
        <div className="space-y-1">
          <label className="field-label" htmlFor="fala-texto">
            {rotuloTexto}
          </label>
          <textarea
            id="fala-texto"
            className="input min-h-[4.5rem]"
            value={valor.texto}
            onChange={(e) => onMudar({ modo: "texto", texto: e.target.value })}
          />
          <p className="text-[0.8rem] text-amber-200">
            Voz criada do texto soa sintética.{avisoTexto ? ` ${avisoTexto}` : ""}
          </p>
        </div>
      )}
    </div>
  );
}

/** Só a gravação (enviar arquivo ou gravar), que vira um artefato de áudio do projeto. */
export function CampoGravacao({
  slug,
  audio,
  onMudar,
  semGravacao,
}: {
  slug: string;
  audio: AudioEnviado | null;
  onMudar: (a: AudioEnviado | null) => void;
  semGravacao?: ReactNode;
}) {
  const [enviando, setEnviando] = useState(false);
  const [erro, setErro] = useState<string | null>(null);

  async function enviar(f: File) {
    setEnviando(true);
    setErro(null);
    try {
      onMudar(await api.enviarAudio(slug, f));
    } catch (e) {
      setErro(e instanceof ErroApi && (e.status === 404 || e.status === 405) ? SEM_ROTA_DE_AUDIO : mensagem(e));
    } finally {
      setEnviando(false);
    }
  }

  if (audio) {
    return (
      <div className="flex flex-wrap items-center gap-3 rounded-[10px] border border-emerald-400/40 bg-emerald-400/10 p-2.5 text-sm">
        <span className="font-semibold text-emerald-100">Gravação enviada{audio.duracao_s ? ` (${Math.round(audio.duracao_s)} s)` : ""}.</span>
        {audio.url && <audio controls src={audio.url} className="h-8 max-w-[16rem]" aria-label="Ouvir a gravação enviada" />}
        {audio.aviso && <span className="text-[0.8rem] text-amber-200">Atenção: {audio.aviso}</span>}
        <button type="button" className="text-[0.8rem] text-accent underline" onClick={() => onMudar(null)}>
          Trocar a gravação
        </button>
      </div>
    );
  }
  return (
    <div className="space-y-2">
      <GravadorAudio
        ocupado={enviando}
        rotuloUsar="Enviar esta gravação"
        onUsar={enviar}
        dica="Celular perto da boca, lugar quieto, sem música. Fale com calma, do jeito que você falaria no vídeo."
      />
      {erro && <p role="alert" className="text-[0.82rem] text-red-200">{erro}</p>}
      {semGravacao}
    </div>
  );
}
