// Peças do "Modelar um especialista" no modo novo (placa alugada): custo dos três níveis pela
// rota da placa, amostra de voz do personagem e o aviso de procedência do vídeo de origem.
import { useEffect, useRef, useState } from "react";
import { api, type EstimativaPlaca, type Fonte } from "./api";
import { brl } from "./texto";
import { Erro, mensagem, useCarregar } from "./ui";

const NOMES_NIVEL: Record<string, string> = { rascunho: "Rascunho", padrao: "Padrão", maximo: "Máximo" };

/** Custo da placa nos três níveis, pedido à fábrica (POST /api/placa/estimar), lado a lado. */
export function CustoPlaca({
  fonteId,
  tomadas,
  camadas,
  nivel,
  onNivel,
}: {
  fonteId: string;
  tomadas: number[] | null;
  camadas: boolean;
  nivel: string;
  onNivel: (n: string) => void;
}) {
  const [est, setEst] = useState<EstimativaPlaca | null>(null);
  const [erro, setErro] = useState<string | null>(null);
  const geracao = useRef(0);
  const chave = JSON.stringify({ fonteId, tomadas, camadas });
  useEffect(() => {
    if (!fonteId) return;
    const minha = ++geracao.current;
    const h = window.setTimeout(() => {
      api
        .estimarPlaca({ fonte_id: fonteId, ...(tomadas ? { tomadas } : {}), camadas })
        .then((e) => {
          if (minha === geracao.current) {
            setEst(e);
            setErro(null);
          }
        })
        .catch((e) => {
          if (minha === geracao.current) setErro(mensagem(e));
        });
    }, 500);
    return () => window.clearTimeout(h);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [chave]);

  return (
    <section className="panel p-3" aria-labelledby="tit-placa">
      <div className="flex items-baseline justify-between px-1 pb-2">
        <h2 id="tit-placa" className="font-display text-lg font-semibold">
          Custo na placa alugada
        </h2>
        {est && (
          <span className="text-[0.78rem] text-muted tabular">
            {est.tomadas} {est.tomadas === 1 ? "tomada" : "tomadas"}, {Math.round(est.segundos_video)} s
          </span>
        )}
      </div>
      <Erro>{erro}</Erro>
      {!est && !erro && <p className="px-1 text-sm text-muted">Calculando os três níveis…</p>}
      {est && (
        <div className="space-y-2">
          {["rascunho", "padrao", "maximo"]
            .filter((n) => est.niveis[n])
            .map((n) => {
              const x = est.niveis[n]!;
              const marcado = nivel === n;
              return (
                <button
                  key={n}
                  type="button"
                  aria-pressed={marcado}
                  onClick={() => onNivel(n)}
                  className={`block w-full rounded-[10px] border p-2.5 text-left ${marcado ? "border-accent bg-accent-soft/70" : "border-line hover:border-line-strong"}`}
                >
                  <span className="flex items-baseline justify-between gap-2">
                    <span className="font-semibold">{NOMES_NIVEL[n] ?? n}</span>
                    <span className="font-display text-base tabular">
                      {x.total_minimo_brl != null && x.total_pior_caso_brl != null
                        ? `${brl(x.total_minimo_brl)} a ${brl(x.total_pior_caso_brl)}`
                        : x.texto}
                    </span>
                  </span>
                  {x.texto && <span className="mt-0.5 block text-[0.76rem] leading-snug text-muted">{x.texto}</span>}
                </button>
              );
            })}
          <p className="px-1 text-[0.76rem] leading-snug text-muted">{est.aviso}</p>
        </div>
      )}
    </section>
  );
}

/** Amostra de voz do personagem (vale para todo vídeo modelado dele). */
export function VozDoPersonagem({ personagemId }: { personagemId: string }) {
  const voz = useCarregar(() => api.vozPersonagem(personagemId), [personagemId]);
  const [enviando, setEnviando] = useState(false);
  const [erro, setErro] = useState<string | null>(null);
  if (voz.erro && !voz.dados) return null; // fábrica sem a rota: nada aparece
  return (
    <div className="rounded-[10px] border border-line bg-paper p-3 text-sm">
      <p className="font-semibold">Voz do personagem</p>
      {voz.dados?.tem_amostra ? (
        <p className="text-muted">
          Tem amostra guardada{voz.dados.arquivo ? ` (${voz.dados.arquivo})` : ""}. A fala do vídeo sai nesta voz. Para trocar, envie
          outra.
        </p>
      ) : (
        <p className="text-amber-200">Sem amostra de voz. Envie de 10 a 30 segundos de fala limpa (sem música), em áudio.</p>
      )}
      {voz.dados?.aviso && <p className="text-[0.82rem] text-amber-200">Atenção à qualidade: {voz.dados.aviso}</p>}
      <p className="text-[0.78rem] text-muted">
        Ouvir, criar pela descrição ou converter uma gravação: na Biblioteca, na página do personagem.
      </p>
      <label className="mt-2 block">
        <span className="sr-only">Enviar amostra de voz</span>
        <input
          type="file"
          accept="audio/*,.wav,.mp3,.m4a,.ogg,.flac"
          disabled={enviando}
          onChange={async (e) => {
            const arq = e.target.files?.[0];
            if (!arq) return;
            setEnviando(true);
            setErro(null);
            try {
              await api.enviarVoz(personagemId, arq);
              await voz.recarregar();
            } catch (err) {
              setErro(mensagem(err));
            } finally {
              setEnviando(false);
              e.target.value = "";
            }
          }}
        />
      </label>
      {enviando && <p className="text-muted">Enviando…</p>}
      <Erro>{erro}</Erro>
    </div>
  );
}

/** De onde vem o vídeo de origem e o que isso muda (rótulo honesto, sem travar nada). */
export function AvisoProcedencia({ fonte }: { fonte: Fonte | null }) {
  if (!fonte) return null;
  if (fonte.direitos === "referencia") {
    return (
      <p role="note" className="rounded-md border border-amber-400/60 bg-amber-400/10 px-3 py-2 text-[0.85rem] text-amber-100">
        <strong>Vídeo de outra conta.</strong> Vale como molde: no vídeo novo não entra nenhuma imagem nem som do original,
        e os nomes, @ e preços citados são trocados pelos do projeto (marque “Revisar nomes, @ e preços do original”).
        Espelhar é opcional e grátis.
      </p>
    );
  }
  return (
    <p className="rounded-md border border-line bg-paper px-3 py-2 text-[0.82rem] text-muted">
      Vídeo de origem: {fonte.direitos === "proprio" ? "seu" : fonte.direitos}. Ele serve de molde para a atuação.
    </p>
  );
}
