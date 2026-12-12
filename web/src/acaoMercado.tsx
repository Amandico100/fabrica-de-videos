// O botão de cada item do mercado (nicho, produto em alta, vídeo para modelar), conforme a
// `acao` que o motor manda. Nada é criado sozinho: o botão abre o formulário certo, já
// preenchido; quando falta saber o projeto, pergunta antes.
import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { api, type AcaoMercado, type Projeto } from "./api";
import { brl } from "./texto";
import { mensagem, useCarregar } from "./ui";

/** Endereço do formulário de oferta já preenchido (a aba Ofertas lê estes campos da URL). */
export function enderecoNovaOferta(slug: string, a: Extract<AcaoMercado, { tipo: "criar_oferta" }>): string {
  const q = new URLSearchParams({ nova: "1", nome: a.nome });
  // Só preço em real vai para o campo "Preço (R$)"; outra moeda vira observação.
  const emReal = a.preco != null && (!a.moeda || /R\$|BRL/i.test(a.moeda));
  if (emReal) q.set("preco", String(a.preco).replace(".", ","));
  if (a.link) q.set("link", a.link);
  const obs = [
    a.fonte ? `Descoberto pela inteligência de mercado (${a.fonte}).` : "Descoberto pela inteligência de mercado.",
    a.preco != null && !emReal ? `Preço na fonte: ${a.moeda ?? ""} ${a.preco}.` : "",
    a.vendas_30_dias != null ? `Vendas em 30 dias: ${a.vendas_30_dias.toLocaleString("pt-BR")} (${a.vendas_rotulo ?? "estimado pela fonte"}).` : "",
    "Confira o link de afiliado e o preço antes de usar.",
  ]
    .filter(Boolean)
    .join(" ");
  q.set("obs", obs);
  return `/projeto/${encodeURIComponent(slug)}/ofertas?${q.toString()}`;
}

const ROTULO_BOTAO: Record<AcaoMercado["tipo"], string> = {
  criar_projeto: "Criar projeto neste nicho",
  criar_oferta: "Criar oferta",
  modelar_video: "Modelar este vídeo",
};

export function BotaoAcaoMercado({
  acao,
  compacto = false,
}: {
  acao: AcaoMercado | null | undefined;
  /** Botão menor (listas do Início). */
  compacto?: boolean;
}) {
  const navegar = useNavigate();
  const [aberto, setAberto] = useState(false);
  const [slug, setSlug] = useState("");
  const [ocupado, setOcupado] = useState(false);
  const [erro, setErro] = useState<string | null>(null);
  const projetos = useCarregar(
    () => (aberto ? api.projetos() : Promise.resolve(null as Projeto[] | null)),
    [aberto],
  );
  const lista = projetos.dados ?? [];
  const escolhido = slug || lista[0]?.slug || "";
  const tamanho = compacto ? "btn-small w-full" : "btn-small";

  if (!acao) return null;

  if (acao.tipo === "criar_projeto") {
    const q = new URLSearchParams({ novo: "1", nicho: acao.nicho });
    return (
      <Link to={`/projetos?${q.toString()}`} className={`btn btn-primary ${tamanho}`}>
        {ROTULO_BOTAO.criar_projeto}
      </Link>
    );
  }

  async function seguir() {
    if (!acao || !escolhido) return;
    setErro(null);
    if (acao.tipo === "criar_oferta") {
      navegar(enderecoNovaOferta(escolhido, acao));
      return;
    }
    if (acao.tipo === "modelar_video") {
      setOcupado(true);
      try {
        // Marca a descoberta e põe o vídeo na Mineração do projeto (não baixa nada ainda).
        if (acao.descoberta_id) await api.queroModelar(acao.descoberta_id, escolhido);
        const q = new URLSearchParams({ endereco: acao.url });
        navegar(`/projeto/${encodeURIComponent(escolhido)}/mineracao?${q.toString()}`);
      } catch (e) {
        setErro(mensagem(e));
      } finally {
        setOcupado(false);
      }
    }
  }

  if (!aberto) {
    return (
      <div className="space-y-1">
        <button type="button" className={`btn btn-primary ${tamanho}`} onClick={() => setAberto(true)}>
          {ROTULO_BOTAO[acao.tipo]}
        </button>
        {acao.tipo === "criar_oferta" && acao.observacao && (
          <p className="text-[0.75rem] leading-snug text-amber-200">Atenção: {acao.observacao}.</p>
        )}
      </div>
    );
  }

  return (
    <div className="space-y-1.5 rounded-[10px] border border-line bg-paper p-2">
      <p className="text-[0.78rem] text-muted">
        {acao.tipo === "criar_oferta"
          ? `Em qual projeto entra a oferta${acao.preco != null ? ` (${acao.moeda && !/R\$|BRL/i.test(acao.moeda) ? `${acao.moeda} ${acao.preco}` : brl(acao.preco)}, ${acao.preco_rotulo ?? "preço da fonte"})` : ""}?`
          : "Em qual projeto você quer modelar este vídeo?"}
      </p>
      {projetos.carregando && !projetos.dados && <p className="text-[0.78rem] text-muted">Carregando os projetos…</p>}
      {projetos.dados && lista.length === 0 && (
        <p className="text-[0.78rem] text-amber-200">
          Ainda não há projeto.{" "}
          <Link className="text-accent underline" to="/projetos?novo=1">
            Criar um projeto
          </Link>
        </p>
      )}
      {lista.length > 0 && (
        <div className="flex gap-1.5">
          <select
            className="input min-w-0 flex-1 py-1 text-sm"
            aria-label="Em qual projeto"
            value={escolhido}
            onChange={(e) => setSlug(e.target.value)}
          >
            {lista.map((p) => (
              <option key={p.id} value={p.slug}>
                {p.nome}
              </option>
            ))}
          </select>
          <button type="button" className="btn btn-primary btn-small" disabled={ocupado || !escolhido} onClick={() => void seguir()}>
            {ocupado ? "Abrindo…" : acao.tipo === "criar_oferta" ? "Abrir o formulário" : "Levar ao projeto"}
          </button>
        </div>
      )}
      {acao.tipo === "modelar_video" && (
        <p className="text-[0.74rem] leading-snug text-muted">
          O vídeo entra na Mineração do projeto com o endereço preenchido: você baixa como referência e escolhe “Refazer
          vídeo”.
        </p>
      )}
      {erro && <p className="text-[0.78rem] text-red-200">{erro}</p>}
      <button type="button" className="text-[0.78rem] text-muted underline" onClick={() => setAberto(false)}>
        Cancelar
      </button>
    </div>
  );
}
