import { useState, type FormEvent } from "react";
import { Link, NavLink, useParams } from "react-router-dom";
import { api, type ImagemPersonagem, type Personagem, type ProjetoCompleto } from "../api";
import { ROTULO_RECEITA, brl, data, duracao, rotuloDireitos, usd } from "../texto";
import { Carregando, Erro, EstadoSelo, EvidenciaSelo, Vazio, mensagem, useCarregar } from "../ui";
import NovoTrabalhoForm from "./NovoTrabalho";
import { MiniaturaLinha, SeloTerceiros } from "../componentes";
import Mineracao from "./Mineracao";
import Referencias from "./Referencias";
import Padroes from "./Padroes";
import Ofertas from "./Ofertas";
import Contas from "./Contas";
import Campanhas from "./Campanhas";

// "maquina": abas da SPEC-020; só aparecem quando a rota responde (fábrica com a estrutura nova).
const ABAS: { id: string; rotulo: string; maquina?: boolean }[] = [
  { id: "trabalhos", rotulo: "Trabalhos" },
  { id: "campanhas", rotulo: "Campanhas", maquina: true },
  { id: "ofertas", rotulo: "Ofertas", maquina: true },
  { id: "contas", rotulo: "Contas", maquina: true },
  { id: "fontes", rotulo: "Vídeos de origem" },
  { id: "personagens", rotulo: "Personagens" },
  { id: "referencias", rotulo: "Referências" },
  { id: "mineracao", rotulo: "Mineração" },
  { id: "padroes", rotulo: "Padrões" },
  { id: "novo", rotulo: "Novo trabalho" },
];

export default function ProjetoTela() {
  const { slug = "", aba = "trabalhos" } = useParams();
  const projeto = useCarregar(() => api.projeto(slug), [slug]);
  // A fábrica tem as rotas de ofertas e contas? Sem elas, as abas não aparecem (nada inventado).
  const temMaquina = useCarregar(
    () =>
      api
        .contas(slug)
        .then(() => true)
        .catch(() => false),
    [slug],
  );

  if (projeto.erro && !projeto.dados) {
    return (
      <div className="space-y-3">
        <Erro>{projeto.erro}</Erro>
        <Link to="/projetos" className="text-accent underline">
          Voltar aos projetos
        </Link>
      </div>
    );
  }
  if (!projeto.dados) return <Carregando />;
  const p = projeto.dados;

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div className="flex min-w-0 items-center gap-4">
          <span
            aria-hidden="true"
            className="grid h-14 w-14 shrink-0 place-items-center rounded-[12px] bg-accent-soft font-display text-2xl font-semibold text-accent-strong"
          >
            {p.nome.trim().charAt(0).toUpperCase()}
          </span>
          <div className="min-w-0">
            <Link to="/projetos" className="text-sm text-muted hover:text-accent">
              ‹ Projetos
            </Link>
            <h1 className="truncate text-[1.9rem] font-semibold leading-tight">{p.nome}</h1>
            {p.nicho && <p className="text-sm text-muted">{p.nicho}</p>}
          </div>
        </div>
        {aba !== "novo" && (
          <Link to={`/projeto/${slug}/novo`} className="btn btn-primary" aria-label="Criar vídeo neste projeto">
            Criar vídeo aqui
          </Link>
        )}
      </div>

      <nav aria-label="Seções do projeto" className="-mx-1 flex gap-1 overflow-x-auto border-b border-line px-1">
        {ABAS.filter((a) => !a.maquina || temMaquina.dados).map((a) => (
          <NavLink
            key={a.id}
            to={`/projeto/${slug}/${a.id}`}
            className={() =>
              `-mb-px shrink-0 whitespace-nowrap border-b-2 px-3 py-2.5 text-[0.95rem] font-semibold transition-colors ${
                aba === a.id
                  ? "border-accent text-ink"
                  : "border-transparent text-muted hover:text-ink"
              }`
            }
            aria-current={aba === a.id ? "page" : undefined}
          >
            {a.rotulo}
            {a.id === "fontes" && <Conta n={p.fontes_total} />}
            {a.id === "personagens" && <Conta n={p.personagens_total} />}
            {a.id === "trabalhos" && <Conta n={p.trabalhos_total} />}
          </NavLink>
        ))}
      </nav>

      {aba === "trabalhos" && <FotosDoProduto slug={slug} />}
      {aba === "trabalhos" && <AbaTrabalhos p={p} />}
      {aba === "campanhas" && temMaquina.dados && <Campanhas p={p} />}
      {aba === "ofertas" && temMaquina.dados && <Ofertas slug={slug} />}
      {aba === "contas" && temMaquina.dados && <Contas slug={slug} />}
      {(aba === "ofertas" || aba === "contas" || aba === "campanhas") && temMaquina.dados === false && (
        <Vazio titulo="Esta parte ainda não está ligada nesta fábrica">
          Atualize a fábrica (a estrutura de ofertas e contas é nova) e abra de novo.
        </Vazio>
      )}
      {aba === "fontes" && <AbaFontes p={p} />}
      {aba === "personagens" && <AbaPersonagens p={p} onMudou={projeto.recarregar} />}
      {aba === "referencias" && <Referencias slug={slug} />}
      {aba === "novo" && <NovoTrabalhoForm projeto={p} />}
      {aba === "padroes" && <Padroes projeto={p} onMudou={() => void projeto.recarregar()} />}
      {aba === "mineracao" && <Mineracao slug={slug} onMudou={() => void projeto.recarregar()} />}
    </div>
  );
}

/** Atalho: onde pôr as fotos do produto para ele sair igual no vídeo (biblioteca, tipo Produto). */
function FotosDoProduto({ slug }: { slug: string }) {
  return (
    <section
      aria-labelledby="tit-fotos-produto"
      className="panel flex flex-wrap items-center gap-4 border-accent/40 p-4"
    >
      <span aria-hidden="true" className="grid h-12 w-12 shrink-0 place-items-center rounded-[10px] bg-accent-soft text-accent-strong">
        <svg viewBox="0 0 24 24" width="24" height="24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round">
          <rect x="7" y="7" width="10" height="14" rx="2" />
          <path d="M9.5 7V4.5h5V7M9.5 12h5" />
        </svg>
      </span>
      <div className="min-w-[14rem] flex-1">
        <h2 id="tit-fotos-produto" className="font-semibold">
          Fotos do produto
        </h2>
        <p className="text-[0.88rem] text-muted">
          Ponha aqui as fotos do produto (frente, verso e o rótulo de perto) para ele sair igualzinho no vídeo.
        </p>
      </div>
      <Link to={`/projeto/${slug}/referencias?tipo=produto`} className="btn btn-secondary">
        Pôr fotos do produto
      </Link>
    </section>
  );
}

function Conta({ n }: { n: number }) {
  return <span className="ml-1.5 font-normal text-muted tabular">{n}</span>;
}

// ------------------------------------------------------------------ trabalhos

function AbaTrabalhos({ p }: { p: ProjetoCompleto }) {
  if (p.trabalhos.length === 0) {
    return (
      <Vazio titulo="Nenhum trabalho neste projeto">
        {p.fontes.length === 0 ? (
          <>
            Primeiro{" "}
            <Link className="text-accent underline" to={`/projeto/${p.slug}/fontes/enviar`}>
              envie um vídeo de origem
            </Link>
            .
          </>
        ) : (
          <Link className="text-accent underline" to={`/projeto/${p.slug}/novo`}>
            Começar um novo trabalho
          </Link>
        )}
      </Vazio>
    );
  }
  return (
    <ul className="panel divide-y divide-line">
      {p.trabalhos.map((t) => (
        <li key={t.id}>
          <Link
            to={`/trabalho/${t.id}`}
            className={`flex flex-wrap items-center gap-x-5 gap-y-2 px-4 py-3 hover:bg-raised ${
              t.resumo.evidencia === "simulado" ? "border-l-4 border-ev-simulado" : "border-l-4 border-transparent"
            }`}
          >
            <MiniaturaLinha jobId={t.id} />
            <div className="min-w-[14rem] flex-1">
              <div className="font-semibold">{t.fonte_titulo || "Vídeo sem título"}</div>
              <div className="text-[0.82rem] text-muted">
                {ROTULO_RECEITA[t.receita] ?? t.receita}, criado {data(t.criado_em)}
                {t.versao > 0 && `, versão ${t.versao + 1}`}
              </div>
            </div>
            <EvidenciaSelo evidencia={t.resumo.evidencia} />
            <SeloTerceiros t={t} />
            <EstadoSelo estado={t.estado} naFila={t.na_fila} filaPlaca={t.fila_placa} />
            <div className="w-28 text-right text-sm tabular">
              <div>{brl(t.resumo.cost_brl)}</div>
              <div className="text-[0.78rem] text-muted">{usd(t.resumo.cost_usd)}</div>
            </div>
            <div className="w-20 text-right text-[0.82rem] text-muted tabular">
              {t.resumo.tasks_done}/{t.resumo.tasks_total} etapas
            </div>
          </Link>
        </li>
      ))}
    </ul>
  );
}

// ------------------------------------------------------------------ fontes

function AbaFontes({ p }: { p: ProjetoCompleto }) {
  return (
    <div className="space-y-4">
      <div className="flex items-center justify-between gap-3">
        <p className="text-sm text-muted">
          Vídeos que servem de base. A fábrica divide cada um em tomadas (trechos entre cortes).
        </p>
        <Link to={`/projeto/${p.slug}/fontes/enviar`} className="btn btn-primary">
          Enviar vídeo
        </Link>
      </div>
      {p.fontes.length === 0 ? (
        <Vazio titulo="Nenhum vídeo de origem">Envie um vídeo para começar.</Vazio>
      ) : (
        <ul className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
          {p.fontes.map((f) => {
            const dur = typeof f.medidas.duration === "number" ? f.medidas.duration : null;
            return (
              <li key={f.id} className="panel overflow-hidden">
                <div className="aspect-video bg-stage">
                  {f.video && (
                    <video
                      src={f.video}
                      preload="metadata"
                      controls
                      className="h-full w-full object-contain"
                      aria-label={`Vídeo ${f.titulo}`}
                    />
                  )}
                </div>
                <div className="space-y-1.5 p-3">
                  <div className="font-semibold">{f.titulo}</div>
                  <div className="flex flex-wrap items-center gap-2 text-[0.82rem] text-muted">
                    <SeloDireitos direitos={f.direitos} />
                    <span>{f.tomadas_total} tomadas</span>
                    {dur != null && <span>{duracao(dur)}</span>}
                  </div>
                  <div className="text-[0.78rem] text-muted">Enviado {data(f.criado_em)}</div>
                  <Link
                    to={`/projeto/${p.slug}/fontes/${f.id}/blocos`}
                    className="btn btn-secondary btn-small mt-1"
                    title="Sugere um bloco para cada tomada; também dá para cortar as tomadas à mão"
                  >
                    Dividir em blocos
                  </Link>
                </div>
              </li>
            );
          })}
        </ul>
      )}
    </div>
  );
}

function SeloDireitos({ direitos }: { direitos: string }) {
  const cor =
    direitos === "referencia"
      ? "bg-amber-400/10 text-amber-200 ring-amber-400/40"
      : "bg-white/[0.04] text-slate-300 ring-white/15";
  return (
    <span
      className={`rounded px-1.5 py-0.5 text-[0.75rem] font-semibold ring-1 ring-inset ${cor}`}
      title="Direitos de uso"
    >
      Direitos: {rotuloDireitos(direitos)}
    </span>
  );
}

// ------------------------------------------------------------------ personagens

// Papéis da ficha (lista fechada em fabrica/ficha.py). "frente" é o papel antigo.
const ORDEM_PAPEIS = ["mestre", "frente", "tres_quartos_esq", "tres_quartos_dir", "perfil", "meio_corpo", "corpo_inteiro", "maos"];
const PAPEIS_ENVIO = ["perfil", "tres_quartos_esq", "tres_quartos_dir", "meio_corpo", "corpo_inteiro", "maos"];
const ROTULO_PAPEL: Record<string, string> = {
  mestre: "Rosto-mestre",
  frente: "Frente",
  tres_quartos_esq: "3/4 esquerda",
  tres_quartos_dir: "3/4 direita",
  perfil: "Perfil",
  meio_corpo: "Meio corpo",
  corpo_inteiro: "Corpo inteiro",
  maos: "Mãos",
};

function rotuloPapel(papel: string): string {
  if (papel.startsWith("expressao:")) return `Expressão: ${papel.slice(10)}`;
  if (papel.startsWith("roupa:")) return `Roupa: ${papel.slice(6)}`;
  return ROTULO_PAPEL[papel] ?? papel;
}

function notaDaImagem(i: ImagemPersonagem): string {
  if (i.papel === "mestre" || i.papel === "frente") return "régua";
  if (typeof i.nota_semelhanca === "number") return `nota ${i.nota_semelhanca.toFixed(2)}`;
  return "sem nota";
}

function ordenarFicha(imagens: ImagemPersonagem[]): ImagemPersonagem[] {
  const posicao = (p: string) => {
    const i = ORDEM_PAPEIS.indexOf(p);
    return i === -1 ? ORDEM_PAPEIS.length : i;
  };
  return [...imagens].sort((a, b) => posicao(a.papel) - posicao(b.papel) || a.papel.localeCompare(b.papel));
}

function AbaPersonagens({ p, onMudou }: { p: ProjetoCompleto; onMudou: () => Promise<void> }) {
  return (
    <div className="grid gap-5 lg:grid-cols-[1fr_20rem]">
      <div>
        {p.personagens.length === 0 ? (
          <Vazio titulo="Nenhum personagem">
            Um personagem é uma pessoa que vai aparecer nos vídeos novos. Crie uma do zero ou envie uma
            foto de frente.
          </Vazio>
        ) : (
          <ul className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3">
            {p.personagens.map((c) => (
              <CartaoPersonagem key={c.id} c={c} slug={p.slug} onMudou={onMudou} />
            ))}
          </ul>
        )}
      </div>
      <div className="space-y-4">
        <section className="panel space-y-2 p-4" aria-labelledby="tit-do-zero">
          <h2 id="tit-do-zero" className="text-lg font-semibold">
            Personagem criada pela fábrica
          </h2>
          <p className="text-sm text-muted">
            Sem foto de ninguém: você descreve a pessoa, a fábrica desenha rostos, você escolhe um e ela monta a ficha.
          </p>
          <Link to={`/projeto/${p.slug}/personagens/nova`} className="btn btn-primary">
            Criar do zero
          </Link>
        </section>
        <NovoPersonagem slug={p.slug} onCriado={onMudou} />
      </div>
    </div>
  );
}

function CartaoPersonagem({ c, slug, onMudou }: { c: Personagem; slug: string; onMudou: () => Promise<void> }) {
  const [abrir, setAbrir] = useState(false);
  const [papel, setPapel] = useState("perfil");
  const [arquivo, setArquivo] = useState<File | null>(null);
  const [erro, setErro] = useState<string | null>(null);
  const [enviando, setEnviando] = useState(false);

  async function enviar(e: FormEvent) {
    e.preventDefault();
    if (!arquivo) return;
    setEnviando(true);
    setErro(null);
    try {
      await api.adicionarImagem(c.id, arquivo, papel);
      setAbrir(false);
      setArquivo(null);
      await onMudou();
    } catch (err) {
      setErro(mensagem(err));
    } finally {
      setEnviando(false);
    }
  }

  const principal =
    c.imagens.find((i) => i.papel === "mestre") ?? c.imagens.find((i) => i.papel === "frente") ?? c.imagens[0];
  return (
    <li className="panel overflow-hidden">
      <div className="aspect-[4/5] bg-paper">
        {principal?.url && (
          <img src={principal.url} alt={`${c.nome}, imagem ${principal.papel}`} className="h-full w-full object-cover" />
        )}
      </div>
      <div className="space-y-2 p-3">
        <Link to={`/projeto/${slug}/personagens/${c.id}`} className="font-semibold text-accent hover:underline">
          {c.nome}
        </Link>
        {c.imagens.length > 1 && (
          // Ficha por papel, cada imagem com a nota de semelhança contra o mestre (SPEC-004).
          <ul className="grid grid-cols-3 gap-1.5" aria-label={`Ficha de ${c.nome}`}>
            {ordenarFicha(c.imagens).map((i) => (
              <li key={i.id} className="text-center" title={`${rotuloPapel(i.papel)} · ${notaDaImagem(i)}`}>
                {i.url && (
                  <img src={i.url} alt={`${c.nome}, ${rotuloPapel(i.papel)}`} className="aspect-square w-full rounded object-cover ring-1 ring-line" />
                )}
                <div className="truncate text-[0.7rem] font-medium">{rotuloPapel(i.papel)}</div>
                <div className="text-[0.7rem] text-muted">{notaDaImagem(i)}</div>
                {(i.evidencia === "simulado" || i.evidencia === "externo") && (
                  <div className={`text-[0.65rem] font-semibold uppercase ${i.evidencia === "simulado" ? "text-red-300" : "text-amber-300"}`}>
                    {i.evidencia}
                  </div>
                )}
              </li>
            ))}
          </ul>
        )}
        <div className="text-[0.8rem] text-muted">
          {c.imagens.length} {c.imagens.length === 1 ? "imagem" : "imagens"} de referência
        </div>
        <Link to={`/projeto/${slug}/personagens/${c.id}`} className="btn btn-secondary btn-small mr-2">
          {c.imagens.length === 0 ? "Continuar a criação" : "Abrir ficha"}
        </Link>
        {!abrir ? (
          <button type="button" className="btn btn-secondary btn-small" onClick={() => setAbrir(true)}>
            Adicionar imagem
          </button>
        ) : (
          <form onSubmit={enviar} className="space-y-2 border-t border-line pt-2">
            <div>
              <label className="field-label" htmlFor={`papel-${c.id}`}>
                Que imagem é esta?
              </label>
              <select id={`papel-${c.id}`} className="input" value={papel} onChange={(e) => setPapel(e.target.value)}>
                {PAPEIS_ENVIO.map((p) => (
                  <option key={p} value={p}>
                    {rotuloPapel(p)}
                  </option>
                ))}
              </select>
              <p className="field-help">
                Imagem enviada fica marcada como “externo” e exige, na bíblia, a declaração de que a personagem não é uma
                pessoa real. O rosto-mestre só vem dos rostos gerados pela fábrica.
              </p>
            </div>
            <input
              type="file"
              accept="image/*"
              aria-label="Arquivo de imagem"
              onChange={(e) => setArquivo(e.target.files?.[0] ?? null)}
              className="block w-full text-sm"
            />
            <Erro>{erro}</Erro>
            <div className="flex gap-2">
              <button type="submit" className="btn btn-primary btn-small" disabled={!arquivo || enviando}>
                {enviando ? "Enviando…" : "Enviar"}
              </button>
              <button type="button" className="btn btn-secondary btn-small" onClick={() => setAbrir(false)}>
                Cancelar
              </button>
            </div>
          </form>
        )}
      </div>
    </li>
  );
}

function NovoPersonagem({ slug, onCriado }: { slug: string; onCriado: () => Promise<void> }) {
  const [nome, setNome] = useState("");
  const [arquivo, setArquivo] = useState<File | null>(null);
  const [previa, setPrevia] = useState<string | null>(null);
  const [erro, setErro] = useState<string | null>(null);
  const [enviando, setEnviando] = useState(false);
  const [chave, setChave] = useState(0);

  function escolher(f: File | null) {
    setArquivo(f);
    if (previa) URL.revokeObjectURL(previa);
    setPrevia(f ? URL.createObjectURL(f) : null);
  }

  async function enviar(e: FormEvent) {
    e.preventDefault();
    if (!arquivo) return;
    setEnviando(true);
    setErro(null);
    try {
      await api.criarPersonagem(slug, nome.trim(), arquivo);
      setNome("");
      escolher(null);
      setChave((k) => k + 1);
      await onCriado();
    } catch (err) {
      setErro(mensagem(err));
    } finally {
      setEnviando(false);
    }
  }

  return (
    <form onSubmit={enviar} className="panel h-fit space-y-3 p-4" aria-label="Novo personagem">
      <h2 className="text-lg font-semibold">Novo personagem</h2>
      <div>
        <label htmlFor="pers-nome" className="field-label">
          Nome
        </label>
        <input id="pers-nome" className="input" value={nome} onChange={(e) => setNome(e.target.value)} required placeholder="Ex.: Pablo" />
      </div>
      <div>
        <label htmlFor="pers-img" className="field-label">
          Foto de frente
        </label>
        <input
          key={chave}
          id="pers-img"
          type="file"
          accept="image/*"
          onChange={(e) => escolher(e.target.files?.[0] ?? null)}
          className="block w-full text-sm"
          required
        />
        <p className="field-help">Rosto bem visível, boa luz. Mais imagens podem ser adicionadas depois.</p>
      </div>
      {previa && <img src={previa} alt="Prévia da foto escolhida" className="max-h-48 rounded object-contain ring-1 ring-line" />}
      <Erro>{erro}</Erro>
      <button type="submit" className="btn btn-primary" disabled={!arquivo || !nome.trim() || enviando}>
        {enviando ? "Criando…" : "Criar personagem"}
      </button>
    </form>
  );
}
