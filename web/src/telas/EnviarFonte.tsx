import { useState, type FormEvent } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { api, type Fonte } from "../api";
import { CortarTomadas } from "../blocos";
import { DIREITOS, relogio } from "../texto";
import { Erro } from "../ui";

export default function EnviarFonte() {
  const { slug = "" } = useParams();
  const navegar = useNavigate();
  const [arquivo, setArquivo] = useState<File | null>(null);
  const [titulo, setTitulo] = useState("");
  const [direitos, setDireitos] = useState("");
  const [erro, setErro] = useState<string | null>(null);
  const [enviando, setEnviando] = useState(false);
  const [pronto, setPronto] = useState<Fonte | null>(null);

  async function enviar(e: FormEvent) {
    e.preventDefault();
    if (!arquivo || !direitos) return;
    setEnviando(true);
    setErro(null);
    try {
      setPronto(await api.enviarFonte(slug, arquivo, direitos, titulo));
    } catch (err) {
      setErro(err instanceof Error ? err.message : String(err));
    } finally {
      setEnviando(false);
    }
  }

  if (pronto) {
    return (
      <div className="max-w-2xl space-y-4">
        <h1 className="text-[1.9rem] font-semibold leading-tight tracking-tight">Vídeo recebido</h1>
        <div className="panel space-y-3 p-4">
          <p>
            <strong>{pronto.titulo}</strong> foi dividido em {pronto.tomadas_total}{" "}
            {pronto.tomadas_total === 1 ? "tomada" : "tomadas"}.
          </p>
          {pronto.tomadas && pronto.tomadas.length > 0 && (
            <ol className="flex flex-wrap gap-2 text-sm">
              {pronto.tomadas.map((t) => (
                <li key={t.indice} className="rounded bg-paper px-2 py-1 tabular">
                  Tomada {t.indice + 1}: {relogio(t.inicio)} a {relogio(t.fim)}
                </li>
              ))}
            </ol>
          )}
          <CortarTomadas fonteId={pronto.id} onCortou={(r) => setPronto({ ...pronto, tomadas_total: r.tomadas, tomadas: r.lista.map((t) => ({ ...t, tipo: "" })) })} />
          <div className="flex flex-wrap gap-2 pt-2">
            <button type="button" className="btn btn-primary" onClick={() => navegar(`/projeto/${slug}/novo`)}>
              Modelar este vídeo
            </button>
            <button type="button" className="btn btn-secondary" onClick={() => navegar(`/projeto/${slug}/fontes/${pronto.id}/blocos`)}>
              Dividir em blocos
            </button>
            <button type="button" className="btn btn-secondary" onClick={() => navegar(`/projeto/${slug}/fontes`)}>
              Ver vídeos do projeto
            </button>
          </div>
        </div>
      </div>
    );
  }

  return (
    <form onSubmit={enviar} className="max-w-2xl space-y-5">
      <div>
        <Link to={`/projeto/${slug}/fontes`} className="text-sm text-muted hover:text-accent">
          ‹ Vídeos de origem
        </Link>
        <h1 className="text-[1.9rem] font-semibold leading-tight tracking-tight">Enviar vídeo de origem</h1>
      </div>

      <div className="panel space-y-5 p-5">
        <div>
          <label htmlFor="ef-arquivo" className="field-label">
            Arquivo de vídeo
          </label>
          <input
            id="ef-arquivo"
            type="file"
            accept="video/*"
            required
            onChange={(e) => setArquivo(e.target.files?.[0] ?? null)}
            className="block w-full text-sm"
          />
        </div>
        <div>
          <label htmlFor="ef-titulo" className="field-label">
            Título <span className="font-normal text-muted">(opcional)</span>
          </label>
          <input
            id="ef-titulo"
            className="input"
            value={titulo}
            onChange={(e) => setTitulo(e.target.value)}
            placeholder={arquivo ? arquivo.name.replace(/\.[^.]+$/, "") : "Se vazio, uso o nome do arquivo"}
          />
        </div>

        <fieldset>
          <legend className="field-label">Direitos de uso (obrigatório)</legend>
          <p className="field-help mb-2 mt-0">De onde vem este vídeo? Isso define o que podemos publicar depois.</p>
          <div className="grid gap-2 sm:grid-cols-2">
            {DIREITOS.map((d) => (
              <label
                key={d.valor}
                className={`flex cursor-pointer gap-3 rounded-md border p-3 ${
                  direitos === d.valor ? "border-accent bg-accent-soft/60" : "border-line hover:border-line-strong"
                }`}
              >
                <input
                  type="radio"
                  name="direitos"
                  value={d.valor}
                  checked={direitos === d.valor}
                  onChange={() => setDireitos(d.valor)}
                  required
                  className="mt-1 accent-[var(--color-accent)]"
                />
                <span>
                  <span className="block font-semibold">{d.rotulo}</span>
                  <span className="block text-[0.85rem] text-muted">{d.explica}</span>
                </span>
              </label>
            ))}
          </div>
        </fieldset>

        <Erro>{erro}</Erro>
        <div className="flex items-center gap-3">
          <button type="submit" className="btn btn-primary" disabled={!arquivo || !direitos || enviando}>
            {enviando ? "Enviando e dividindo em tomadas…" : "Enviar vídeo"}
          </button>
          {enviando && <span className="text-sm text-muted">Vídeos grandes podem levar alguns minutos.</span>}
        </div>
      </div>
    </form>
  );
}
