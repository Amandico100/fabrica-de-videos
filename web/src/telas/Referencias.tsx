import { useState, type FormEvent } from "react";
import { useSearchParams } from "react-router-dom";
import { api, type Referencia, type TipoReferencia } from "../api";
import { Carregando, Erro, Vazio, mensagem, useCarregar } from "../ui";

const ROTULO_TIPO: Record<TipoReferencia, string> = {
  roupa: "Roupas",
  cenario: "Cenários",
  objeto: "Objetos",
  produto: "Produtos",
  outro: "Outros",
};

const SINGULAR_TIPO: Record<TipoReferencia, string> = {
  roupa: "Roupa",
  cenario: "Cenário",
  objeto: "Objeto",
  produto: "Produto",
  outro: "Outro",
};

export default function Referencias({ slug }: { slug: string }) {
  const carga = useCarregar(() => api.referencias(slug), [slug]);
  // Atalho "Fotos do produto" (tela do projeto) chega com ?tipo=produto: já escolhido no envio.
  const [busca] = useSearchParams();
  const pedido = busca.get("tipo") as TipoReferencia | null;

  if (carga.erro && !carga.dados) return <Erro>{carga.erro}</Erro>;
  if (!carga.dados) return <Carregando />;
  const { tipos, limite, referencias } = carga.dados;
  const cheia = referencias.length >= limite;

  return (
    <div className="grid gap-5 lg:grid-cols-[1fr_20rem]">
      <div className="space-y-5">
        {pedido === "produto" && (
          <p role="note" className="rounded-md border border-accent/50 bg-accent-soft/60 px-3 py-2 text-sm text-ink">
            <strong>Fotos do produto:</strong> envie ao lado, com “Produto” já escolhido, uma foto de frente, uma do verso e uma
            do rótulo de perto. A fábrica usa essas fotos para o produto sair igual no vídeo.
          </p>
        )}
        <p className="text-sm text-muted">
          Roupas, cenários e objetos que você quer ver no vídeo novo. Ao refazer um quadro, a fábrica
          pode trocar a roupa, o fundo ou pôr um objeto na cena usando estas imagens.{" "}
          <span className="tabular">
            {referencias.length} de {limite}
          </span>{" "}
          por projeto.
        </p>
        {referencias.length === 0 ? (
          <Vazio titulo="Nenhuma referência ainda">
            Envie a foto de uma roupa, de um lugar ou de um objeto.
          </Vazio>
        ) : (
          tipos
            .filter((t) => referencias.some((r) => r.tipo === t))
            .map((t) => (
              <section key={t} aria-label={ROTULO_TIPO[t]} className="space-y-2">
                <h2 className="text-lg font-semibold">{ROTULO_TIPO[t]}</h2>
                <ul className="grid gap-3 sm:grid-cols-3 xl:grid-cols-4">
                  {referencias
                    .filter((r) => r.tipo === t)
                    .map((r) => (
                      <CartaoReferencia key={r.id} r={r} onMudou={carga.recarregar} />
                    ))}
                </ul>
              </section>
            ))
        )}
      </div>
      <NovaReferencia
        key={pedido ?? ""}
        slug={slug}
        tipos={tipos}
        inicial={pedido && tipos.includes(pedido) ? pedido : null}
        cheia={cheia}
        limite={limite}
        onCriada={carga.recarregar}
      />
    </div>
  );
}

function CartaoReferencia({ r, onMudou }: { r: Referencia; onMudou: () => Promise<void> }) {
  const [editando, setEditando] = useState(false);
  const [nome, setNome] = useState(r.nome);
  const [erro, setErro] = useState<string | null>(null);
  const [ocupado, setOcupado] = useState(false);

  async function salvar(e: FormEvent) {
    e.preventDefault();
    if (!nome.trim()) return;
    setOcupado(true);
    setErro(null);
    try {
      await api.renomearReferencia(r.id, nome.trim());
      setEditando(false);
      await onMudou();
    } catch (err) {
      setErro(mensagem(err));
    } finally {
      setOcupado(false);
    }
  }

  async function apagar() {
    if (!window.confirm(`Apagar a referência "${r.nome}"?`)) return;
    setOcupado(true);
    setErro(null);
    try {
      await api.apagarReferencia(r.id);
      await onMudou();
    } catch (err) {
      setErro(mensagem(err));
      setOcupado(false);
    }
  }

  return (
    <li className="panel overflow-hidden">
      <div className="aspect-square bg-paper">
        {r.url && <img src={r.url} alt={`${SINGULAR_TIPO[r.tipo]}: ${r.nome}`} className="h-full w-full object-cover" />}
      </div>
      <div className="space-y-2 p-2.5">
        {editando ? (
          <form onSubmit={salvar} className="space-y-2">
            <label className="field-label" htmlFor={`nome-${r.id}`}>
              Nome
            </label>
            <input id={`nome-${r.id}`} className="input" value={nome} onChange={(e) => setNome(e.target.value)} maxLength={120} />
            <div className="flex gap-2">
              <button type="submit" className="btn btn-primary btn-small" disabled={!nome.trim() || ocupado}>
                Salvar
              </button>
              <button
                type="button"
                className="btn btn-secondary btn-small"
                onClick={() => {
                  setNome(r.nome);
                  setEditando(false);
                }}
              >
                Cancelar
              </button>
            </div>
          </form>
        ) : (
          <>
            <div className="truncate font-semibold" title={r.nome}>
              {r.nome}
            </div>
            <div className="flex gap-2">
              <button type="button" className="btn btn-secondary btn-small" onClick={() => setEditando(true)} disabled={ocupado}>
                Renomear
              </button>
              <button type="button" className="btn btn-secondary btn-small" onClick={apagar} disabled={ocupado}>
                Apagar
              </button>
            </div>
          </>
        )}
        <Erro>{erro}</Erro>
      </div>
    </li>
  );
}

function NovaReferencia({
  slug,
  tipos,
  inicial,
  cheia,
  limite,
  onCriada,
}: {
  slug: string;
  tipos: TipoReferencia[];
  inicial: TipoReferencia | null;
  cheia: boolean;
  limite: number;
  onCriada: () => Promise<void>;
}) {
  const [tipo, setTipo] = useState<TipoReferencia>(inicial ?? "roupa");
  const [nome, setNome] = useState("");
  const [arquivo, setArquivo] = useState<File | null>(null);
  const [erro, setErro] = useState<string | null>(null);
  const [enviando, setEnviando] = useState(false);
  const [chave, setChave] = useState(0);

  async function enviar(e: FormEvent) {
    e.preventDefault();
    if (!arquivo) return;
    setEnviando(true);
    setErro(null);
    try {
      await api.enviarReferencia(slug, arquivo, tipo, nome.trim());
      setNome("");
      setArquivo(null);
      setChave((k) => k + 1);
      await onCriada();
    } catch (err) {
      setErro(mensagem(err));
    } finally {
      setEnviando(false);
    }
  }

  return (
    <form onSubmit={enviar} className="panel h-fit space-y-3 p-4" aria-label="Nova referência">
      <h2 className="text-lg font-semibold">Nova referência</h2>
      {cheia && (
        <p className="text-sm text-muted">
          O projeto já tem {limite} referências, o máximo. Apague as que não usa mais para enviar outra.
        </p>
      )}
      <div>
        <label htmlFor="ref-tipo" className="field-label">
          O que é
        </label>
        <select id="ref-tipo" className="input" value={tipo} onChange={(e) => setTipo(e.target.value as TipoReferencia)}>
          {tipos.map((t) => (
            <option key={t} value={t}>
              {SINGULAR_TIPO[t]}
            </option>
          ))}
        </select>
      </div>
      <div>
        <label htmlFor="ref-nome" className="field-label">
          Nome (opcional)
        </label>
        <input id="ref-nome" className="input" value={nome} onChange={(e) => setNome(e.target.value)} maxLength={120} placeholder="Ex.: jaqueta jeans" />
      </div>
      <div>
        <label htmlFor="ref-img" className="field-label">
          Imagem
        </label>
        <input
          key={chave}
          id="ref-img"
          type="file"
          accept="image/png,image/jpeg,image/webp"
          onChange={(e) => setArquivo(e.target.files?.[0] ?? null)}
          className="block w-full text-sm"
          required
        />
        <p className="field-help">
          {tipo === "produto"
            ? "Uma foto por lado: frente, verso e o rótulo de perto. Assim o produto sai igual no vídeo."
            : "Foto nítida, de preferência só da peça, do lugar ou do objeto."}
        </p>
      </div>
      <Erro>{erro}</Erro>
      <button type="submit" className="btn btn-primary" disabled={!arquivo || enviando || cheia}>
        {enviando ? "Enviando…" : "Guardar referência"}
      </button>
    </form>
  );
}
