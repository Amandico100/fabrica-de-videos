// Aba "Contas" do projeto (SPEC-020, seção 3.3): onde se posta. Só cadastro: a fábrica não guarda senha.
import { useState, type FormEvent } from "react";
import { api, type Conta, type OpcoesMaquina } from "../api";
import { Carregando, Erro, Vazio, mensagem, useCarregar } from "../ui";

const ROTULO_REDE: Record<string, string> = {
  tiktok: "TikTok",
  instagram: "Instagram",
  youtube: "YouTube",
  shopee: "Shopee",
  kwai: "Kwai",
  facebook: "Facebook",
  pinterest: "Pinterest",
  x: "X",
  threads: "Threads",
  outra: "Outra",
};

const ROTULO_SAUDE: Record<string, string> = { ok: "Tudo certo", atencao: "Atenção", parada: "Parada" };
const COR_SAUDE: Record<string, string> = {
  ok: "bg-emerald-400/15 text-emerald-200 ring-emerald-400/40",
  atencao: "bg-amber-400/15 text-amber-200 ring-amber-400/40",
  parada: "bg-red-400/15 text-red-200 ring-red-400/40",
};

export default function Contas({ slug }: { slug: string }) {
  const lista = useCarregar(() => api.contas(slug), [slug]);
  const opcoes = useCarregar(() => api.opcoesMaquina(), []);

  return (
    <div className="grid gap-6 xl:grid-cols-[1fr_22rem]">
      <div className="min-w-0 space-y-4">
        <p className="max-w-[70ch] text-sm text-muted">
          As contas de rede social deste projeto, com o limite de postagens por dia. É só um cadastro para organizar: a
          fábrica não guarda senha e não entra em nenhuma conta.
        </p>
        <Erro>{lista.erro}</Erro>
        {lista.carregando && !lista.dados && <Carregando />}
        {lista.dados && lista.dados.length === 0 && <Vazio titulo="Nenhuma conta ainda">Cadastre a primeira ao lado.</Vazio>}
        {lista.dados && lista.dados.length > 0 && (
          <ul className="panel divide-y divide-line overflow-hidden">
            {lista.dados.map((c) => (
              <LinhaConta key={c.id} c={c} opcoes={opcoes.dados} onMudou={lista.recarregar} />
            ))}
          </ul>
        )}
      </div>
      <NovaConta slug={slug} opcoes={opcoes.dados} onCriada={lista.recarregar} />
    </div>
  );
}

function LinhaConta({ c, opcoes, onMudou }: { c: Conta; opcoes: OpcoesMaquina | null; onMudou: () => Promise<void> }) {
  const [erro, setErro] = useState<string | null>(null);
  const [ocupado, setOcupado] = useState(false);
  const saudes = opcoes?.saude_conta ?? ["ok", "atencao", "parada"];

  async function mudar(acao: () => Promise<unknown>) {
    setOcupado(true);
    setErro(null);
    try {
      await acao();
      await onMudou();
    } catch (e) {
      setErro(mensagem(e));
    } finally {
      setOcupado(false);
    }
  }

  return (
    <li className="space-y-2 px-4 py-3">
      <div className="flex flex-wrap items-center gap-x-5 gap-y-2">
        <div className="min-w-[12rem] flex-1">
          <div className="font-semibold">{c.arroba}</div>
          <div className="text-[0.82rem] text-muted">
            {ROTULO_REDE[c.rede] ?? c.rede}
            {c.titular && `, de ${c.titular}`}, {c.idioma}, {c.pais}
          </div>
        </div>
        <div className="text-sm tabular">
          até <span className="font-display text-base">{c.limite_dia}</span> por dia
        </div>
        <label className="sr-only" htmlFor={`saude-${c.id}`}>
          Situação de {c.arroba}
        </label>
        <select
          id={`saude-${c.id}`}
          className={`rounded-full px-2.5 py-1 text-[0.82rem] font-semibold ring-1 ring-inset ${COR_SAUDE[c.saude] ?? ""} bg-transparent`}
          value={c.saude}
          disabled={ocupado}
          onChange={(e) => void mudar(() => api.atualizarConta(c.id, { saude: e.target.value }))}
        >
          {saudes.map((s) => (
            <option key={s} value={s} className="bg-raised text-ink">
              {ROTULO_SAUDE[s] ?? s}
            </option>
          ))}
        </select>
        <button
          type="button"
          className="btn btn-ghost btn-small"
          disabled={ocupado}
          onClick={() => void mudar(() => api.apagarConta(c.id))}
        >
          Tirar
        </button>
      </div>
      {c.avisos.length > 0 && (
        <ul className="space-y-1">
          {c.avisos.map((a) => (
            <li key={a} className="text-[0.85rem] text-amber-200">
              {a}
            </li>
          ))}
        </ul>
      )}
      <Erro onFechar={erro ? () => setErro(null) : undefined}>{erro}</Erro>
    </li>
  );
}

function NovaConta({ slug, opcoes, onCriada }: { slug: string; opcoes: OpcoesMaquina | null; onCriada: () => Promise<void> }) {
  const redes = opcoes?.redes ?? Object.keys(ROTULO_REDE);
  const [rede, setRede] = useState("tiktok");
  const [arroba, setArroba] = useState("");
  const [titular, setTitular] = useState("");
  const [limite, setLimite] = useState(String(opcoes?.limite_postagens_padrao ?? 2));
  const [erro, setErro] = useState<string | null>(null);
  const [ocupado, setOcupado] = useState(false);

  async function enviar(e: FormEvent) {
    e.preventDefault();
    setOcupado(true);
    setErro(null);
    try {
      await api.criarConta(slug, {
        rede,
        arroba: arroba.trim(),
        titular: titular.trim(),
        limite_dia: Number(limite) || 2,
      });
      setArroba("");
      setTitular("");
      await onCriada();
    } catch (err) {
      setErro(mensagem(err));
    } finally {
      setOcupado(false);
    }
  }

  return (
    <form onSubmit={enviar} className="panel h-fit space-y-3 p-4" aria-label="Nova conta">
      <h2 className="text-lg font-semibold">Nova conta</h2>
      <div className="grid grid-cols-2 gap-3">
        <div>
          <label htmlFor="ct-rede" className="field-label">
            Rede
          </label>
          <select id="ct-rede" className="input" value={rede} onChange={(e) => setRede(e.target.value)}>
            {redes.map((r) => (
              <option key={r} value={r}>
                {ROTULO_REDE[r] ?? r}
              </option>
            ))}
          </select>
        </div>
        <div>
          <label htmlFor="ct-limite" className="field-label">
            Posts por dia
          </label>
          <input id="ct-limite" className="input" type="number" min={1} max={15} value={limite} onChange={(e) => setLimite(e.target.value)} />
        </div>
      </div>
      <div>
        <label htmlFor="ct-arroba" className="field-label">
          Nome da conta
        </label>
        <input id="ct-arroba" className="input" value={arroba} onChange={(e) => setArroba(e.target.value)} required placeholder="@achadosdacasa" />
      </div>
      <div>
        <label htmlFor="ct-titular" className="field-label">
          De quem é <span className="font-normal text-muted">(opcional)</span>
        </label>
        <input id="ct-titular" className="input" value={titular} onChange={(e) => setTitular(e.target.value)} placeholder="Ex.: minha parceira" />
      </div>
      <p className="field-help">Mais de 3 posts por dia na mesma conta aumenta o risco de a rede limitar o alcance.</p>
      <Erro>{erro}</Erro>
      <button type="submit" className="btn btn-primary" disabled={ocupado || !arroba.trim()}>
        {ocupado ? "Guardando…" : "Guardar conta"}
      </button>
    </form>
  );
}
