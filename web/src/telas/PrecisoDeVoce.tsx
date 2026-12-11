import { useState } from "react";
import { api, type Pendencia } from "../api";
import { usePendencias } from "../pendencias";
import { Carregando, Erro, Markdown, Vazio, mensagem, useCarregar } from "../ui";

export default function PrecisoDeVoce() {
  const lista = useCarregar(() => api.pendencias(), []);
  const { atualizar } = usePendencias();
  const [erro, setErro] = useState<string | null>(null);
  const [marcando, setMarcando] = useState<number | null>(null);

  async function marcar(item: Pendencia, feito: boolean) {
    setMarcando(item.numero);
    setErro(null);
    try {
      await api.marcarPendencia(item.numero, feito);
      await lista.recarregar();
      atualizar();
    } catch (e) {
      setErro(mensagem(e));
    } finally {
      setMarcando(null);
    }
  }

  const dados = lista.dados;
  const abertas = dados?.tarefas.filter((t) => !t.feito) ?? [];
  const feitas = dados?.tarefas.filter((t) => t.feito) ?? [];

  return (
    <div className="max-w-4xl space-y-5">
      <div>
        <h1 className="text-[1.9rem] font-semibold leading-tight tracking-tight">Preciso de você</h1>
        {dados && (
          <p className="text-sm text-muted">
            {dados.abertas === 0
              ? "Nada em aberto agora."
              : `${dados.abertas} ${dados.abertas === 1 ? "tarefa em aberto" : "tarefas em aberto"}, em ordem de importância.`}
          </p>
        )}
      </div>

      <Erro>{lista.erro}</Erro>
      <Erro onFechar={erro ? () => setErro(null) : undefined}>{erro}</Erro>
      {lista.carregando && !dados && <Carregando />}

      {dados && dados.introducao && (
        <details className="panel px-4 py-3">
          <summary className="cursor-pointer font-semibold">Como funciona esta lista</summary>
          <Markdown texto={dados.introducao} className="mt-2 text-sm" />
        </details>
      )}

      {dados && dados.tarefas.length === 0 && <Vazio titulo="Nenhuma tarefa para você">Tudo certo por aqui.</Vazio>}

      <ul className="space-y-4">
        {abertas.map((t) => (
          <CartaoPendencia key={t.numero} t={t} ocupado={marcando === t.numero} onMarcar={marcar} />
        ))}
      </ul>

      {feitas.length > 0 && (
        <section aria-labelledby="tit-feitas" className="space-y-2">
          <h2 id="tit-feitas" className="text-lg font-semibold text-muted">
            Já feitas ({feitas.length})
          </h2>
          <ul className="space-y-2">
            {feitas.map((t) => (
              <CartaoPendencia key={t.numero} t={t} ocupado={marcando === t.numero} onMarcar={marcar} />
            ))}
          </ul>
        </section>
      )}
    </div>
  );
}

function CartaoPendencia({
  t,
  ocupado,
  onMarcar,
}: {
  t: Pendencia;
  ocupado: boolean;
  onMarcar: (t: Pendencia, feito: boolean) => void;
}) {
  if (t.feito) {
    return (
      <li className="panel flex items-center gap-3 px-4 py-2 opacity-80">
        <span aria-hidden="true" className="text-emerald-300">✓</span>
        <span className="flex-1 line-through decoration-slate-400">{t.titulo}</span>
        <button type="button" className="btn btn-secondary btn-small" disabled={ocupado} onClick={() => onMarcar(t, false)}>
          Desfazer
        </button>
      </li>
    );
  }
  return (
    <li className="panel overflow-hidden">
      <div className="flex flex-wrap items-start justify-between gap-3 border-b border-line px-4 py-3">
        <h2 className="text-lg font-semibold">{t.titulo}</h2>
        <button type="button" className="btn btn-approve" disabled={ocupado} onClick={() => onMarcar(t, true)}>
          {ocupado ? "Marcando…" : "Feito"}
        </button>
      </div>
      <div className="space-y-3 px-4 py-3">
        {t.campos.length > 0 && (
          <dl className="grid gap-x-4 gap-y-1.5 text-sm sm:grid-cols-[10rem_1fr]">
            {t.campos.map((c) => (
              <div key={c.rotulo} className="contents">
                <dt className="font-semibold text-muted">{c.rotulo}</dt>
                <dd>{c.valor}</dd>
              </div>
            ))}
          </dl>
        )}
        <Markdown texto={t.corpo} className="text-[0.95rem]" />
      </div>
    </li>
  );
}
