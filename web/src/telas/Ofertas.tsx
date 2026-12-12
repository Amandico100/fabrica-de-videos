// Aba "Ofertas" do projeto (SPEC-020, seção 3.2): o que se vende, com material real e regras do que dizer.
import { useState, type FormEvent } from "react";
import { useSearchParams } from "react-router-dom";
import { api, type Oferta, type OpcoesMaquina } from "../api";
import { Carregando, Erro, Vazio, mensagem, useCarregar } from "../ui";

export const ROTULO_TIPO_OFERTA: Record<string, string> = {
  produto_fisico: "Produto físico",
  roupa: "Roupa",
  infoproduto: "Infoproduto",
};

const ROTULO_ORIGEM: Record<string, string> = {
  proprio: "Próprio",
  fornecedor: "Do fornecedor",
  terceiros: "De terceiros",
};

const EXPLICA_ORIGEM: Record<string, string> = {
  proprio: "Você fotografou ou filmou.",
  fornecedor: "Veio da loja ou do vendedor, com autorização.",
  terceiros: "De outra pessoa: só serve de apoio e não vai para serviço de fora.",
};

const COR_ORIGEM: Record<string, string> = {
  proprio: "bg-emerald-400/15 text-emerald-200 ring-emerald-400/40",
  fornecedor: "bg-sky-400/15 text-sky-200 ring-sky-400/40",
  terceiros: "bg-amber-400/15 text-amber-200 ring-amber-400/40",
};

function linhas(texto: string): string[] {
  return texto
    .split("\n")
    .map((l) => l.trim())
    .filter(Boolean);
}

function reais(v: number | null): string {
  return v == null ? "sem preço" : v.toLocaleString("pt-BR", { style: "currency", currency: "BRL" });
}

export default function Ofertas({ slug }: { slug: string }) {
  const lista = useCarregar(() => api.ofertas(slug), [slug]);
  const opcoes = useCarregar(() => api.opcoesMaquina(), []);
  // Vindo do Mercado ("Criar oferta"): ?nova=1&nome=&preco=&link=&obs= abre o formulário preenchido.
  const [busca, setBusca] = useSearchParams();
  const veioDoMercado = busca.get("nova") === "1";
  const inicial = veioDoMercado
    ? { nome: busca.get("nome") ?? "", preco: busca.get("preco") ?? "", link: busca.get("link") ?? "", observacao: busca.get("obs") ?? "" }
    : null;
  const [criando, setCriando] = useState(veioDoMercado);
  const limparBusca = () => {
    if (veioDoMercado) setBusca({}, { replace: true });
  };

  return (
    <div className="grid gap-6 xl:grid-cols-[1fr_22rem]">
      <div className="min-w-0 space-y-4">
        <p className="max-w-[70ch] text-sm text-muted">
          Uma oferta é o que você vende: o produto, o link, a chamada final e o que pode e não pode ser dito. As fotos e
          vídeos reais do produto ficam aqui, com a origem de cada um.
        </p>
        <Erro>{lista.erro}</Erro>
        {lista.carregando && !lista.dados && <Carregando />}
        {lista.dados && lista.dados.length === 0 && (
          <Vazio titulo="Nenhuma oferta ainda">Cadastre o primeiro produto ao lado.</Vazio>
        )}
        <ul className="space-y-4">
          {(lista.dados ?? []).map((o) => (
            <CartaoOferta key={o.id} o={o} opcoes={opcoes.dados} onMudou={lista.recarregar} />
          ))}
        </ul>
      </div>
      <div>
        {criando || (lista.dados && lista.dados.length === 0) ? (
          <NovaOferta
            key={inicial ? `mercado-${inicial.nome}` : "nova"}
            slug={slug}
            opcoes={opcoes.dados}
            inicial={inicial}
            onCriada={async () => {
              setCriando(false);
              limparBusca();
              await lista.recarregar();
            }}
            onCancelar={() => {
              setCriando(false);
              limparBusca();
            }}
          />
        ) : (
          <button type="button" className="btn btn-primary w-full" onClick={() => setCriando(true)}>
            Nova oferta
          </button>
        )}
      </div>
    </div>
  );
}

function CartaoOferta({ o, opcoes, onMudou }: { o: Oferta; opcoes: OpcoesMaquina | null; onMudou: () => Promise<void> }) {
  const [erro, setErro] = useState<string | null>(null);
  const [ocupado, setOcupado] = useState(false);
  const [enviando, setEnviando] = useState(false);

  async function arquivar() {
    setOcupado(true);
    setErro(null);
    try {
      await api.atualizarOferta(o.id, { arquivada: true });
      await onMudou();
    } catch (e) {
      setErro(mensagem(e));
    } finally {
      setOcupado(false);
    }
  }

  async function tirarMaterial(id: string) {
    setErro(null);
    try {
      await api.apagarMaterial(o.id, id);
      await onMudou();
    } catch (e) {
      setErro(mensagem(e));
    }
  }

  const links = Object.entries(o.links ?? {});
  return (
    <li className="panel overflow-hidden">
      <div className="flex flex-wrap items-start justify-between gap-3 border-b border-line px-4 py-3">
        <div className="min-w-0">
          <h3 className="text-lg font-semibold">{o.nome}</h3>
          <p className="text-sm text-muted">
            {ROTULO_TIPO_OFERTA[o.tipo] ?? o.tipo}, {reais(o.preco_brl)}
            {o.chamada_final && <>, chamada: “{o.chamada_final}”</>}
          </p>
        </div>
        <button type="button" className="btn btn-ghost btn-small" disabled={ocupado} onClick={arquivar}>
          Arquivar
        </button>
      </div>
      <div className="space-y-3 px-4 py-3">
        {o.avisos.length > 0 && (
          <ul className="space-y-1">
            {o.avisos.map((a) => (
              <li key={a} className="rounded-md border border-amber-400/40 bg-amber-400/10 px-2.5 py-1.5 text-[0.85rem] text-amber-100">
                {a}
              </li>
            ))}
          </ul>
        )}
        {o.materiais.length > 0 && (
          <ul className="flex flex-wrap gap-2" aria-label="Material real">
            {o.materiais.map((m) => (
              <li key={m.id} className="w-28">
                <div className="relative aspect-square overflow-hidden rounded-md bg-stage ring-1 ring-line">
                  {m.url && m.tipo === "video" ? (
                    <video src={`${m.url}#t=0.5`} preload="metadata" muted className="h-full w-full object-cover" />
                  ) : m.url ? (
                    <img src={m.url} alt={m.nome} className="h-full w-full object-cover" />
                  ) : null}
                  <span
                    className={`absolute left-1 top-1 rounded px-1 text-[0.68rem] font-semibold ring-1 ring-inset ${COR_ORIGEM[m.origem] ?? ""}`}
                    title={EXPLICA_ORIGEM[m.origem]}
                  >
                    {ROTULO_ORIGEM[m.origem] ?? m.origem}
                  </span>
                </div>
                <div className="mt-1 flex items-center justify-between gap-1">
                  <span className="truncate text-[0.75rem]" title={m.prova_origem || undefined}>
                    {m.nome}
                  </span>
                  <button
                    type="button"
                    className="text-[0.72rem] text-muted underline hover:text-ink"
                    onClick={() => void tirarMaterial(m.id)}
                    aria-label={`Tirar ${m.nome}`}
                  >
                    tirar
                  </button>
                </div>
              </li>
            ))}
          </ul>
        )}
        {(o.pode_dizer.length > 0 || o.nao_pode_dizer.length > 0) && (
          <div className="grid gap-3 sm:grid-cols-2">
            {o.pode_dizer.length > 0 && (
              <div>
                <div className="text-[0.8rem] font-semibold text-emerald-200">Pode dizer</div>
                <ul className="mt-1 list-disc pl-5 text-sm">
                  {o.pode_dizer.map((t) => (
                    <li key={t}>{t}</li>
                  ))}
                </ul>
              </div>
            )}
            {o.nao_pode_dizer.length > 0 && (
              <div>
                <div className="text-[0.8rem] font-semibold text-red-200">Não pode dizer</div>
                <ul className="mt-1 list-disc pl-5 text-sm">
                  {o.nao_pode_dizer.map((t) => (
                    <li key={t}>{t}</li>
                  ))}
                </ul>
              </div>
            )}
          </div>
        )}
        {links.length > 0 && (
          <ul className="space-y-0.5 text-[0.85rem]">
            {links.map(([rede, url]) => (
              <li key={rede} className="truncate">
                <span className="text-muted">{rede === "padrao" ? "Link" : rede}: </span>
                <a href={url} target="_blank" rel="noreferrer" className="text-accent underline">
                  {url}
                </a>
              </li>
            ))}
          </ul>
        )}
        <Erro onFechar={erro ? () => setErro(null) : undefined}>{erro}</Erro>
        {enviando ? (
          <EnviarMaterial ofertaId={o.id} opcoes={opcoes} onFim={async (mudou) => { setEnviando(false); if (mudou) await onMudou(); }} />
        ) : (
          <button type="button" className="btn btn-secondary btn-small" onClick={() => setEnviando(true)}>
            Adicionar foto ou vídeo do produto
          </button>
        )}
      </div>
    </li>
  );
}

function EnviarMaterial({
  ofertaId,
  opcoes,
  onFim,
}: {
  ofertaId: string;
  opcoes: OpcoesMaquina | null;
  onFim: (mudou: boolean) => Promise<void>;
}) {
  const [arquivo, setArquivo] = useState<File | null>(null);
  const [origem, setOrigem] = useState("");
  const [nome, setNome] = useState("");
  const [prova, setProva] = useState("");
  const [erro, setErro] = useState<string | null>(null);
  const [ocupado, setOcupado] = useState(false);
  const origens = opcoes?.origens_material ?? ["proprio", "fornecedor", "terceiros"];

  async function enviar(e: FormEvent) {
    e.preventDefault();
    if (!arquivo || !origem) return;
    setOcupado(true);
    setErro(null);
    try {
      await api.enviarMaterial(ofertaId, arquivo, origem, nome.trim(), prova.trim());
      await onFim(true);
    } catch (err) {
      setErro(mensagem(err));
      setOcupado(false);
    }
  }

  return (
    <form onSubmit={enviar} className="space-y-3 rounded-md border border-line bg-paper p-3" aria-label="Adicionar material">
      <input
        type="file"
        accept="image/*,video/*"
        aria-label="Foto ou vídeo do produto"
        onChange={(e) => setArquivo(e.target.files?.[0] ?? null)}
        className="block w-full text-sm"
      />
      <fieldset>
        <legend className="field-label">De onde veio?</legend>
        <div className="grid gap-2 sm:grid-cols-3">
          {origens.map((o) => (
            <label
              key={o}
              className={`cursor-pointer rounded-md border p-2 text-sm ${origem === o ? "border-accent bg-accent-soft/60" : "border-line hover:border-line-strong"}`}
            >
              <input type="radio" name={`origem-${ofertaId}`} value={o} checked={origem === o} onChange={() => setOrigem(o)} className="mr-1.5" />
              <span className="font-semibold">{ROTULO_ORIGEM[o] ?? o}</span>
              <span className="mt-0.5 block text-[0.78rem] text-muted">{EXPLICA_ORIGEM[o]}</span>
            </label>
          ))}
        </div>
      </fieldset>
      <div className="grid gap-3 sm:grid-cols-2">
        <div>
          <label className="field-label" htmlFor={`mat-nome-${ofertaId}`}>
            Nome <span className="font-normal text-muted">(opcional)</span>
          </label>
          <input id={`mat-nome-${ofertaId}`} className="input" value={nome} onChange={(e) => setNome(e.target.value)} placeholder="Ex.: frente" />
        </div>
        <div>
          <label className="field-label" htmlFor={`mat-prova-${ofertaId}`}>
            Prova da origem <span className="font-normal text-muted">(opcional)</span>
          </label>
          <input
            id={`mat-prova-${ofertaId}`}
            className="input"
            value={prova}
            onChange={(e) => setProva(e.target.value)}
            placeholder="Ex.: comprei e fotografei"
          />
        </div>
      </div>
      <Erro>{erro}</Erro>
      <div className="flex gap-2">
        <button type="submit" className="btn btn-primary btn-small" disabled={!arquivo || !origem || ocupado}>
          {ocupado ? "Enviando…" : "Enviar"}
        </button>
        <button type="button" className="btn btn-secondary btn-small" onClick={() => void onFim(false)}>
          Cancelar
        </button>
      </div>
    </form>
  );
}

function NovaOferta({
  slug,
  opcoes,
  inicial,
  onCriada,
  onCancelar,
}: {
  slug: string;
  opcoes: OpcoesMaquina | null;
  /** Preenchido pelo Mercado (nome, preço, link e de onde veio). */
  inicial?: { nome: string; preco: string; link: string; observacao: string } | null;
  onCriada: () => Promise<void>;
  onCancelar: () => void;
}) {
  const tipos = opcoes?.tipos_oferta ?? ["produto_fisico", "roupa", "infoproduto"];
  const [nome, setNome] = useState(inicial?.nome ?? "");
  const [tipo, setTipo] = useState(tipos[0] ?? "produto_fisico");
  const [preco, setPreco] = useState(inicial?.preco ?? "");
  const [link, setLink] = useState(inicial?.link ?? "");
  const observacao = inicial?.observacao ?? "";
  const [chamada, setChamada] = useState("");
  const [pode, setPode] = useState("");
  const [naoPode, setNaoPode] = useState("");
  const [erro, setErro] = useState<string | null>(null);
  const [ocupado, setOcupado] = useState(false);

  async function enviar(e: FormEvent) {
    e.preventDefault();
    setOcupado(true);
    setErro(null);
    const valor = preco.trim() ? Number(preco.replace(/\./g, "").replace(",", ".")) : null;
    if (valor != null && Number.isNaN(valor)) {
      setErro("O preço precisa ser um número, por exemplo 49,90.");
      setOcupado(false);
      return;
    }
    try {
      await api.criarOferta(slug, {
        nome: nome.trim(),
        tipo,
        preco_brl: valor,
        links: link.trim() ? { padrao: link.trim() } : {},
        chamada_final: chamada.trim(),
        pode_dizer: linhas(pode),
        nao_pode_dizer: linhas(naoPode),
        ...(observacao ? { observacao } : {}),
      });
      setNome("");
      setPreco("");
      setLink("");
      setChamada("");
      setPode("");
      setNaoPode("");
      await onCriada();
    } catch (err) {
      setErro(mensagem(err));
    } finally {
      setOcupado(false);
    }
  }

  return (
    <form onSubmit={enviar} className="panel space-y-3 p-4" aria-label="Nova oferta">
      <h2 className="text-lg font-semibold">Nova oferta</h2>
      {observacao && (
        <p className="rounded-md border border-amber-400/40 bg-amber-400/10 px-3 py-2 text-[0.82rem] text-amber-100">
          Veio do Mercado. {observacao}
        </p>
      )}
      <div>
        <label htmlFor="of-nome" className="field-label">
          Nome do produto
        </label>
        <input id="of-nome" className="input" value={nome} onChange={(e) => setNome(e.target.value)} required placeholder="Ex.: Mop giratório" />
      </div>
      <div className="grid grid-cols-2 gap-3">
        <div>
          <label htmlFor="of-tipo" className="field-label">
            Tipo
          </label>
          <select id="of-tipo" className="input" value={tipo} onChange={(e) => setTipo(e.target.value)}>
            {tipos.map((t) => (
              <option key={t} value={t}>
                {ROTULO_TIPO_OFERTA[t] ?? t}
              </option>
            ))}
          </select>
        </div>
        <div>
          <label htmlFor="of-preco" className="field-label">
            Preço (R$)
          </label>
          <input id="of-preco" className="input" inputMode="decimal" value={preco} onChange={(e) => setPreco(e.target.value)} placeholder="49,90" />
        </div>
      </div>
      <div>
        <label htmlFor="of-link" className="field-label">
          Link de afiliado
        </label>
        <input id="of-link" className="input" type="url" value={link} onChange={(e) => setLink(e.target.value)} placeholder="https://…" />
      </div>
      <div>
        <label htmlFor="of-chamada" className="field-label">
          Chamada final
        </label>
        <input id="of-chamada" className="input" value={chamada} onChange={(e) => setChamada(e.target.value)} placeholder="Ex.: Toca no carrinho" />
      </div>
      <div>
        <label htmlFor="of-pode" className="field-label">
          O que pode ser dito
        </label>
        <textarea id="of-pode" className="input min-h-16" value={pode} onChange={(e) => setPode(e.target.value)} placeholder="Uma frase por linha" />
      </div>
      <div>
        <label htmlFor="of-naopode" className="field-label">
          O que não pode ser dito
        </label>
        <textarea id="of-naopode" className="input min-h-16" value={naoPode} onChange={(e) => setNaoPode(e.target.value)} placeholder="Uma frase por linha" />
      </div>
      <Erro>{erro}</Erro>
      <div className="flex gap-2">
        <button type="submit" className="btn btn-primary" disabled={ocupado || !nome.trim()}>
          {ocupado ? "Guardando…" : "Guardar oferta"}
        </button>
        <button type="button" className="btn btn-secondary" onClick={onCancelar}>
          Cancelar
        </button>
      </div>
    </form>
  );
}
