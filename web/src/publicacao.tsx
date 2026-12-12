// Ações de uma publicação, iguais em Redes e na tela do vídeo: aprovar, enviar (um clique só),
// acompanhar o envio e resolver a publicação "incerta" (a conexão caiu no meio do envio).
import { useState } from "react";
import { ErroApi, api, type Publicacao } from "./api";
import { mensagem } from "./ui";

export const ROTULO_ESTADO_PUB: Record<string, string> = {
  aguardando_aprovacao: "Esperando sua aprovação",
  aprovada: "Aprovada, falta enviar",
  enviando: "Enviando agora",
  incerta: "Não sei se saiu: confira na rede",
  manual: "Na pasta pronta: poste no app e cole o link",
  enviada: "Enviada",
  agendada: "Agendada",
  publicada: "Publicada",
  falhou: "Deu erro",
  cancelada: "Cancelada",
};

export const COR_ESTADO_PUB: Record<string, string> = {
  aguardando_aprovacao: "bg-violet-400/15 text-violet-100 ring-violet-400/40",
  aprovada: "bg-sky-400/15 text-sky-100 ring-sky-400/40",
  enviando: "bg-sky-400/15 text-sky-100 ring-sky-400/40",
  incerta: "bg-red-500 text-white ring-red-300",
  publicada: "bg-emerald-400/15 text-emerald-100 ring-emerald-400/40",
  falhou: "bg-red-400/15 text-red-200 ring-red-400/40",
};

export function EstadoPublicacao({ p }: { p: Publicacao }) {
  return (
    <span className={`rounded-full px-2 py-0.5 text-[0.75rem] font-semibold ring-1 ring-inset ${COR_ESTADO_PUB[p.estado] ?? "bg-raised ring-line-strong"}`}>
      {ROTULO_ESTADO_PUB[p.estado] ?? p.estado}
    </span>
  );
}

/**
 * Botões da publicação conforme o estado. `onMudou` recarrega a lista. O "Enviar" trava no
 * primeiro clique; a resposta 409 (já enviando, já enviada, incerta) aparece como veio.
 */
export function AcoesPublicacao({
  p,
  onMudou,
  compacto = false,
}: {
  p: Publicacao;
  onMudou: () => Promise<void> | void;
  compacto?: boolean;
}) {
  const [ocupado, setOcupado] = useState(false);
  const [enviado, setEnviado] = useState(false);
  const [erro, setErro] = useState<string | null>(null);
  const [aviso, setAviso] = useState<string | null>(null);
  const [link, setLink] = useState("");
  const [confirmo, setConfirmo] = useState(false);
  const [resolvendo, setResolvendo] = useState<"" | "saiu" | "reenviar">("");

  async function agir(fn: () => Promise<unknown>, ok?: string) {
    setOcupado(true);
    setErro(null);
    setAviso(null);
    try {
      await fn();
      if (ok) setAviso(ok);
      await onMudou();
    } catch (e) {
      // 409 não é defeito: é a fábrica impedindo postar duas vezes. Mostra o texto como veio.
      if (e instanceof ErroApi && e.status === 409) setAviso(e.message);
      else {
        setErro(mensagem(e));
        setEnviado(false);
      }
      await onMudou();
    } finally {
      setOcupado(false);
    }
  }

  const tam = compacto ? "btn-small" : "";

  if (p.estado === "incerta") {
    return (
      <div role="alert" className="space-y-2 rounded-[12px] border-2 border-red-500 bg-red-500/10 p-3 text-sm">
        <p className="font-semibold text-red-100">A conexão caiu no meio do envio: não sei se o vídeo saiu.</p>
        <p className="text-[0.82rem] text-red-100">
          Abra a conta na rede e confira. A fábrica não envia de novo sozinha, para nunca postar duas vezes.
        </p>
        {p.erro && <p className="text-[0.78rem] text-red-200">Detalhe: {p.erro}</p>}
        <div className="flex flex-wrap gap-1.5">
          <button type="button" className={`btn btn-approve ${tam}`} disabled={ocupado} onClick={() => setResolvendo(resolvendo === "saiu" ? "" : "saiu")}>
            Saiu, tenho o link
          </button>
          <button
            type="button"
            className={`btn btn-secondary ${tam}`}
            disabled={ocupado}
            onClick={() => void agir(() => api.resolverPublicacao(p.id, { acao: "nao_saiu" }), "Anotado: não saiu. Ficou como “deu erro”; dá para pedir de novo.")}
          >
            Não saiu
          </button>
          <button type="button" className={`btn btn-ghost ${tam}`} disabled={ocupado} onClick={() => setResolvendo(resolvendo === "reenviar" ? "" : "reenviar")}>
            Enviar de novo
          </button>
        </div>
        {resolvendo === "saiu" && (
          <form
            className="flex flex-wrap items-end gap-2"
            onSubmit={(e) => {
              e.preventDefault();
              void agir(() => api.resolverPublicacao(p.id, { acao: "saiu", endereco: link.trim() }), "Anotado: publicada.");
            }}
          >
            <label className="min-w-[14rem] flex-1 text-sm">
              <span className="field-label">Link do vídeo na rede</span>
              <input className="input" value={link} onChange={(e) => setLink(e.target.value)} placeholder="https://…" required />
            </label>
            <button type="submit" className="btn btn-primary btn-small" disabled={ocupado || !link.trim()}>
              Salvar o link
            </button>
          </form>
        )}
        {resolvendo === "reenviar" && (
          <div className="space-y-2 rounded-[10px] border border-red-400/50 bg-canvas/60 p-2.5">
            <label className="flex items-start gap-2 text-sm">
              <input type="checkbox" className="mt-0.5" checked={confirmo} onChange={(e) => setConfirmo(e.target.checked)} />
              <span>Confirmo que conferi na rede e o vídeo NÃO saiu.</span>
            </label>
            <button
              type="button"
              className="btn btn-primary btn-small"
              disabled={ocupado || !confirmo}
              onClick={() =>
                void agir(() => api.resolverPublicacao(p.id, { acao: "reenviar", confirmo_que_nao_saiu: true }), "Enviado de novo.")
              }
            >
              {ocupado ? "Enviando…" : "Enviar de novo agora"}
            </button>
          </div>
        )}
        {erro && <p className="text-[0.82rem] text-red-200">{erro}</p>}
        {aviso && <p role="status" className="text-[0.82rem] text-amber-100">{aviso}</p>}
      </div>
    );
  }

  return (
    <div className="space-y-1.5">
      <div className="flex flex-wrap gap-1.5">
        {p.estado === "aguardando_aprovacao" && (
          <button type="button" className={`btn btn-approve ${tam}`} disabled={ocupado} onClick={() => void agir(() => api.aprovarPublicacao(p.id), "Aprovada. Agora é só enviar.")}>
            Aprovar
          </button>
        )}
        {p.estado === "aprovada" && (
          <button
            type="button"
            className={`btn btn-primary ${tam}`}
            disabled={ocupado || enviado}
            onClick={() => {
              if (!window.confirm("Enviar este vídeo para a conta agora? Conta com postagem manual vai para a pasta pronta.")) return;
              setEnviado(true); // trava no primeiro clique: nunca dois envios
              void agir(() => api.enviarPublicacao(p.id), "Enviado.");
            }}
          >
            {ocupado || enviado ? "Enviando…" : "Enviar"}
          </button>
        )}
        {p.estado === "enviando" && (
          <span className="text-[0.82rem] text-sky-100">
            Enviando{p.enviando_desde ? ` desde ${new Date(p.enviando_desde).toLocaleTimeString("pt-BR", { hour: "2-digit", minute: "2-digit" })}` : ""}. Não
            precisa clicar de novo.
          </span>
        )}
        {["aguardando_aprovacao", "aprovada", "manual", "falhou"].includes(p.estado) && (
          <button type="button" className={`btn btn-ghost ${tam}`} disabled={ocupado} onClick={() => void agir(() => api.cancelarPublicacao(p.id), "Cancelada.")}>
            Cancelar
          </button>
        )}
      </div>
      {erro && <p className="text-[0.8rem] text-red-200">{erro}</p>}
      {aviso && <p role="status" className="text-[0.8rem] text-amber-100">{aviso}</p>}
    </div>
  );
}
