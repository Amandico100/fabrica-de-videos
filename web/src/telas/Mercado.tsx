// Mercado (inteligência): o que mais vende no TikTok Shop, vídeos curtos que estouraram para
// modelar (por nicho), ideias em vídeos longos, nichos sugeridos e perfis acompanhados.
// Lê fabrica/api_inteligencia.py. Todo número mostra a fonte e se é estimado.
import { useEffect, useState, type ReactNode } from "react";
import { Link } from "react-router-dom";
import { api, type ItemRanking, type NichoSugerido, type NumeroMercado, type Projeto } from "../api";
import { Cabecalho, GradeEsqueleto, VazioBonito } from "../componentes";
import { Erro, mensagem, useCarregar } from "../ui";

function numero(n: unknown): string {
  if (typeof n === "number") return n.toLocaleString("pt-BR", { maximumFractionDigits: 1 });
  return n == null ? "—" : String(n);
}

const PAISES = [
  { id: "", rotulo: "Todos" },
  { id: "BR", rotulo: "Brasil" },
  { id: "US", rotulo: "Estados Unidos" },
  { id: "GB", rotulo: "Reino Unido" },
];

const ehTikTokShop = (p: ItemRanking) => /tiktok shop/i.test(p.fonte);

export default function Mercado() {
  const [pais, setPais] = useState("");
  const [todosTT, setTodosTT] = useState(false);
  const ranking = useCarregar(() => api.ranking(pais).catch(() => null), [pais]);
  const projetos = useCarregar(() => api.projetos().catch(() => [] as Projeto[]), []);
  const r = ranking.dados;
  const lojaTT = (r?.produtos_em_alta ?? []).filter(ehTikTokShop);
  const outros = (r?.produtos_em_alta ?? []).filter((p) => !ehTikTokShop(p));
  const porNicho = r?.videos_por_nicho ?? {};
  const nichosComVideo = Object.keys(porNicho);

  return (
    <div className="space-y-10">
      <Cabecalho
        titulo="Mercado"
        acoes={
          <>
            <div role="radiogroup" aria-label="País" className="inline-flex overflow-hidden rounded-[9px] border border-line-strong">
              {PAISES.map((p) => (
                <button
                  key={p.id || "todos"}
                  type="button"
                  role="radio"
                  aria-checked={pais === p.id}
                  onClick={() => setPais(p.id)}
                  className={`border-l border-line-strong px-3 py-1.5 text-sm first:border-l-0 ${pais === p.id ? "bg-accent-fill text-white" : "bg-raised hover:bg-accent-soft"}`}
                >
                  {p.rotulo}
                </button>
              ))}
            </div>
            <BotaoVarrer onTerminou={ranking.recarregar} />
          </>
        }
      >
        O que mais vende, vídeos curtos de outras contas que foram muito acima do normal (bons para modelar) e nichos com
        procura. Cada número mostra de onde veio; “estimado” é estimativa da própria fonte, não venda conferida.
      </Cabecalho>

      {ranking.carregando && !r && <GradeEsqueleto quantos={6} proporcao="aspect-video" colunas="grid-cols-2 lg:grid-cols-3" />}
      {!ranking.carregando && !r && (
        <VazioBonito titulo="A busca de mercado não respondeu">Confira se a fábrica está atualizada e clique em “Varrer agora”.</VazioBonito>
      )}
      {r && (
        <>
          <p className="text-[0.82rem] text-muted">
            Dados até {r.ultimo_dia_com_dados ?? "—"}. {r.como_ler}
          </p>

          <Secao titulo="Mais vendidos no TikTok Shop" vazio="Nenhum produto do TikTok Shop nesta varredura.">
            {lojaTT.length > 0 && (
              <ul className="grid grid-cols-2 gap-4 lg:grid-cols-3 2xl:grid-cols-4">
                {(todosTT ? lojaTT : lojaTT.slice(0, 8)).map((p) => (
                  <CartaoProduto key={p.id} item={p} projetos={projetos.dados ?? []} />
                ))}
              </ul>
            )}
            {lojaTT.length > 8 && (
              <button type="button" className="btn btn-secondary" onClick={() => setTodosTT(!todosTT)}>
                {todosTT ? "Mostrar menos" : `Mostrar todos (${lojaTT.length})`}
              </button>
            )}
          </Secao>

          <Secao titulo="Vídeos para modelar, por nicho" vazio="Nenhum vídeo curto acima do normal ainda.">
            {nichosComVideo.length > 0 && (
              <div className="space-y-6">
                {nichosComVideo.map((n) => (
                  <div key={n} className="space-y-2">
                    <h3 className="text-lg font-semibold capitalize">
                      {n} <span className="font-normal text-muted tabular">{porNicho[n]!.length}</span>
                    </h3>
                    <ul className="grid grid-cols-2 gap-4 lg:grid-cols-3 2xl:grid-cols-5">
                      {porNicho[n]!.map((v) => (
                        <CartaoVideo key={v.id} item={v} projetos={projetos.dados ?? []} />
                      ))}
                    </ul>
                  </div>
                ))}
              </div>
            )}
          </Secao>

          <Secao titulo="Nichos sugeridos" vazio="Nenhum nicho sugerido ainda.">
            {r.nichos_sugeridos.length > 0 && (
              <ul className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">
                {r.nichos_sugeridos.map((n) => (
                  <CartaoNicho key={n.nicho} n={n} />
                ))}
              </ul>
            )}
          </Secao>

          <Secao titulo="Outros produtos em alta" vazio="Nenhum outro produto em alta.">
            {outros.length > 0 && (
              <ul className="grid grid-cols-2 gap-4 lg:grid-cols-3 2xl:grid-cols-4">
                {outros.slice(0, 16).map((p) => (
                  <CartaoProduto key={p.id} item={p} projetos={projetos.dados ?? []} />
                ))}
              </ul>
            )}
          </Secao>

          {(r.ideias_em_videos_longos ?? []).length > 0 && (
            <Secao titulo="Ideias em vídeos longos" vazio="">
              <p className="-mt-1 text-sm text-muted">Vídeos longos (resenhas, vlogs) não servem de molde; servem de ideia de assunto.</p>
              <ul className="divide-y divide-line rounded-[12px] border border-line">
                {r.ideias_em_videos_longos!.map((v) => (
                  <li key={v.id} className="flex flex-wrap items-center gap-3 px-3 py-2 text-sm">
                    <a href={v.link} target="_blank" rel="noreferrer" className="min-w-0 flex-1 truncate font-semibold hover:text-accent">
                      {v.titulo}
                    </a>
                    <span className="text-muted">{v.fonte}</span>
                    <span className="tabular">{numero(v.visualizacoes)} visualizações</span>
                    {v.duracao != null && <span className="text-muted tabular">{Math.round(v.duracao / 60)} min</span>}
                  </li>
                ))}
              </ul>
            </Secao>
          )}
        </>
      )}
      <Erro>{ranking.erro}</Erro>
      <PerfisAcompanhados />
    </div>
  );
}

function Secao({ titulo, vazio, children }: { titulo: string; vazio: string; children: ReactNode }) {
  return (
    <section className="space-y-3">
      <h2 className="text-[1.3rem] font-semibold">{titulo}</h2>
      {children || (vazio && <p className="text-sm text-muted">{vazio}</p>)}
    </section>
  );
}

function BotaoVarrer({ onTerminou }: { onTerminou: () => Promise<void> }) {
  const [rodando, setRodando] = useState(false);
  const [msg, setMsg] = useState<string | null>(null);
  useEffect(() => {
    api
      .varreduras()
      .then((v) => setRodando(v.rodando))
      .catch(() => {});
  }, []);
  useEffect(() => {
    if (!rodando) return;
    const h = window.setInterval(async () => {
      try {
        const v = await api.varreduras();
        if (!v.rodando) {
          setRodando(false);
          setMsg("Varredura terminou.");
          await onTerminou();
        }
      } catch {
        /* tenta de novo */
      }
    }, 10_000);
    return () => window.clearInterval(h);
  }, [rodando, onTerminou]);
  return (
    <span className="flex items-center gap-2">
      <button
        type="button"
        className="btn btn-primary"
        disabled={rodando}
        onClick={async () => {
          setMsg(null);
          try {
            await api.varrer();
            setRodando(true);
          } catch (e) {
            setMsg(mensagem(e));
          }
        }}
      >
        {rodando ? "Varrendo… (alguns minutos)" : "Varrer agora"}
      </button>
      {msg && <span className="text-[0.8rem] text-muted">{msg}</span>}
    </span>
  );
}

function Miniatura({ item, proporcao }: { item: ItemRanking; proporcao: string }) {
  const opcoes = [`/api/inteligencia/miniaturas/${encodeURIComponent(item.id)}`, item.miniatura].filter(
    (x): x is string => !!x && (x.startsWith("/api/") || x.startsWith("http")),
  );
  const [tentativa, setTentativa] = useState(0);
  const src = opcoes[tentativa];
  return (
    <div className={`relative overflow-hidden bg-stage ${proporcao}`}>
      {src ? (
        <img
          src={src}
          alt=""
          loading="lazy"
          referrerPolicy="no-referrer"
          onError={() => setTentativa((t) => t + 1)}
          className="h-full w-full object-cover"
        />
      ) : (
        <div className="grid h-full place-items-center px-3 text-center text-sm text-faint">{item.titulo}</div>
      )}
    </div>
  );
}

/** Os números do item, cada um com a fonte; estimativa vem marcada. */
function Numeros({ numeros }: { numeros: NumeroMercado[] }) {
  const mostrar = numeros.filter((x) => !/posições que subiu|dias diferentes|outras fontes/.test(x.nome)).slice(0, 4);
  if (!mostrar.length) return null;
  return (
    <dl className="space-y-0.5 text-[0.8rem]">
      {mostrar.map((x) => {
        const estimado = /estimad/i.test(x.evidencia);
        return (
          <div key={x.nome} className="flex justify-between gap-2" title={`${x.evidencia}; fonte: ${x.fonte}`}>
            <dt className="truncate text-muted">{x.nome}</dt>
            <dd className="shrink-0 tabular">
              {numero(x.valor)}
              {estimado && <span className="ml-1 rounded bg-amber-400/20 px-1 text-[0.7rem] font-semibold text-amber-200">estimado</span>}
            </dd>
          </div>
        );
      })}
    </dl>
  );
}

/** "Quero modelar este" (escolhe o projeto) e "Não interessa". */
function Acoes({ item, projetos, tipo }: { item: ItemRanking; projetos: Projeto[]; tipo: "video" | "produto" }) {
  const [escolhendo, setEscolhendo] = useState(false);
  const [slug, setSlug] = useState(projetos[0]?.slug ?? "");
  const [feito, setFeito] = useState<string | null>(item.estado === "quero_modelar" ? "Já está num projeto." : null);
  const [fora, setFora] = useState(false);
  const [erro, setErro] = useState<string | null>(null);
  const [ocupado, setOcupado] = useState(false);
  useEffect(() => {
    if (!slug && projetos[0]) setSlug(projetos[0].slug);
  }, [projetos, slug]);

  if (fora) {
    return (
      <p className="text-[0.8rem] text-muted">
        Marcado como “não interessa”.{" "}
        <button type="button" className="text-accent underline" onClick={() => void api.descartar(item.id, true).then(() => setFora(false))}>
          Desfazer
        </button>
      </p>
    );
  }
  if (feito) {
    return (
      <p className="text-[0.8rem] text-emerald-200">
        {feito}{" "}
        {slug && (
          <Link className="text-accent underline" to={`/projeto/${slug}/${tipo === "video" ? "mineracao" : "ofertas"}`}>
            Abrir
          </Link>
        )}
      </p>
    );
  }
  return (
    <div className="space-y-1.5">
      {!escolhendo ? (
        <div className="flex gap-1.5">
          <button type="button" className="btn btn-primary btn-small flex-1" onClick={() => setEscolhendo(true)}>
            Quero modelar este
          </button>
          <button
            type="button"
            className="btn btn-ghost btn-small"
            disabled={ocupado}
            onClick={async () => {
              setOcupado(true);
              try {
                await api.descartar(item.id);
                setFora(true);
              } catch (e) {
                setErro(mensagem(e));
              } finally {
                setOcupado(false);
              }
            }}
          >
            Não interessa
          </button>
        </div>
      ) : (
        <div className="flex gap-1.5">
          <select className="input min-w-0 flex-1 py-1 text-sm" aria-label="Em qual projeto" value={slug} onChange={(e) => setSlug(e.target.value)}>
            {projetos.map((p) => (
              <option key={p.id} value={p.slug}>
                {p.nome}
              </option>
            ))}
          </select>
          <button
            type="button"
            className="btn btn-primary btn-small"
            disabled={ocupado || !slug}
            onClick={async () => {
              setOcupado(true);
              setErro(null);
              try {
                await api.queroModelar(item.id, slug);
                setFeito(
                  tipo === "video"
                    ? "Entrou na Mineração do projeto, pronto para baixar e modelar."
                    : "Virou uma oferta rascunho no projeto: confira o link de afiliado e o preço.",
                );
              } catch (e) {
                setErro(mensagem(e));
              } finally {
                setOcupado(false);
              }
            }}
          >
            Levar
          </button>
        </div>
      )}
      {projetos.length === 0 && escolhendo && <p className="text-[0.78rem] text-amber-200">Crie um projeto primeiro.</p>}
      {erro && <p className="text-[0.78rem] text-red-200">{erro}</p>}
    </div>
  );
}

function CartaoProduto({ item, projetos }: { item: ItemRanking; projetos: Projeto[] }) {
  return (
    <li className="panel flex flex-col overflow-hidden">
      <a href={item.link} target="_blank" rel="noreferrer" className="group block">
        <Miniatura item={item} proporcao="aspect-square" />
      </a>
      <div className="flex flex-1 flex-col gap-2 p-3">
        <a href={item.link} target="_blank" rel="noreferrer" className="line-clamp-2 font-semibold leading-snug hover:text-accent-strong">
          {item.titulo}
        </a>
        <div className="text-[0.78rem] text-muted">
          {item.fonte}
          {item.nicho && item.nicho !== "outro" ? `, ${item.nicho}` : ""}
        </div>
        <Numeros numeros={item.numeros ?? []} />
        {item.motivo && <p className="text-[0.78rem] leading-snug text-muted">{item.motivo}</p>}
        <div className="mt-auto pt-1">
          <Acoes item={item} projetos={projetos} tipo="produto" />
        </div>
      </div>
    </li>
  );
}

function CartaoVideo({ item, projetos }: { item: ItemRanking; projetos: Projeto[] }) {
  return (
    <li className="panel flex flex-col overflow-hidden">
      <a href={item.link} target="_blank" rel="noreferrer" className="group relative block">
        <Miniatura item={item} proporcao="aspect-[9/12]" />
        <span className="absolute left-2 top-2 rounded-full bg-amber-400 px-2 py-0.5 text-[0.7rem] font-bold text-amber-950">De outra conta</span>
        {item.vezes_a_mediana != null && (
          <span className="absolute bottom-2 left-2 rounded-md bg-black/80 px-2 py-0.5 font-display text-lg font-semibold tabular text-white">
            {item.vezes_a_mediana.toLocaleString("pt-BR", { maximumFractionDigits: 1 })}×
          </span>
        )}
        {item.duracao != null && (
          <span className="absolute bottom-2 right-2 rounded bg-black/75 px-1.5 py-0.5 text-[0.75rem] tabular text-white">{Math.round(item.duracao)} s</span>
        )}
      </a>
      <div className="flex flex-1 flex-col gap-1.5 p-3">
        <div className="line-clamp-2 text-[0.92rem] font-semibold leading-snug">{item.titulo}</div>
        <div className="text-[0.78rem] text-muted">
          {item.autor || item.grupo}, {item.fonte}
        </div>
        <div className="text-[0.82rem] tabular">
          {numero(item.visualizacoes)} visualizações
          {item.vezes_a_mediana != null && <span className="text-muted"> ({numero(item.vezes_a_mediana)}× a mediana do perfil)</span>}
        </div>
        <div className="mt-auto pt-1">
          <Acoes item={item} projetos={projetos} tipo="video" />
        </div>
      </div>
    </li>
  );
}

function CartaoNicho({ n }: { n: NichoSugerido }) {
  return (
    <li className="panel space-y-2 p-4">
      <div className="flex items-baseline justify-between gap-2">
        <h3 className="font-display text-xl font-semibold capitalize">{n.nicho}</h3>
        <span className="text-[0.78rem] text-muted tabular" title="Soma dos sinais: só para comparar nichos entre si">
          {n.pontos.toLocaleString("pt-BR")} pontos
        </span>
      </div>
      <p className="text-sm">{n.motivo}</p>
      {n.paises.length > 0 && <p className="text-[0.8rem] text-muted">Países: {n.paises.join(", ")}</p>}
      {n.formato && (
        <p className="text-sm">
          <span className="text-muted">Formato que combina: </span>
          {n.formato}
        </p>
      )}
      {n.exemplos_produtos && n.exemplos_produtos.length > 0 && (
        <p className="text-[0.82rem] text-muted">Exemplos: {n.exemplos_produtos.join("; ")}</p>
      )}
      <Link to="/projetos" className="inline-block text-sm font-semibold text-accent hover:underline">
        Abrir um projeto neste nicho
      </Link>
    </li>
  );
}

// ------------------------------------------------------------------ perfis

function PerfisAcompanhados() {
  const perfis = useCarregar(() => api.perfisVigiados(), []);
  const [endereco, setEndereco] = useState("");
  const [pais, setPais] = useState("BR");
  const [nicho, setNicho] = useState("");
  const [erro, setErro] = useState<string | null>(null);
  const [ocupado, setOcupado] = useState(false);
  if (perfis.erro && !perfis.dados) return null;
  return (
    <section className="space-y-3" aria-labelledby="tit-perfis">
      <h2 id="tit-perfis" className="text-[1.3rem] font-semibold">
        Perfis acompanhados
      </h2>
      <p className="text-sm text-muted">Contas que a varredura olha todo dia para achar vídeos acima do normal.</p>
      <form
        className="flex flex-wrap items-end gap-2"
        onSubmit={async (e) => {
          e.preventDefault();
          setOcupado(true);
          setErro(null);
          try {
            await api.vigiarPerfil(endereco.trim(), pais, nicho.trim());
            setEndereco("");
            setNicho("");
            await perfis.recarregar();
          } catch (err) {
            setErro(mensagem(err));
          } finally {
            setOcupado(false);
          }
        }}
      >
        <label className="min-w-[16rem] flex-1 text-sm">
          <span className="field-label">Endereço do perfil</span>
          <input className="input" value={endereco} onChange={(e) => setEndereco(e.target.value)} placeholder="https://www.tiktok.com/@perfil" required />
        </label>
        <label className="text-sm">
          <span className="field-label">País</span>
          <select className="input w-28" value={pais} onChange={(e) => setPais(e.target.value)}>
            <option value="BR">Brasil</option>
            <option value="US">EUA</option>
            <option value="GB">Reino Unido</option>
          </select>
        </label>
        <label className="text-sm">
          <span className="field-label">Nicho</span>
          <input className="input w-44" value={nicho} onChange={(e) => setNicho(e.target.value)} placeholder="casa e cozinha" />
        </label>
        <button type="submit" className="btn btn-primary" disabled={ocupado || !endereco.trim()}>
          Acompanhar
        </button>
      </form>
      <Erro>{erro}</Erro>
      <ul className="divide-y divide-line rounded-[12px] border border-line">
        {(perfis.dados ?? []).map((p) => (
          <li key={p.id} className="flex flex-wrap items-center gap-3 px-3 py-2 text-sm">
            <a href={p.endereco} target="_blank" rel="noreferrer" className="min-w-0 flex-1 truncate font-semibold hover:text-accent">
              {p.endereco}
            </a>
            <span className="text-muted">{p.pais}</span>
            {p.nicho && <span className="text-muted">{p.nicho}</span>}
            {!p.ativo && <span className="text-[0.75rem] text-amber-200">pausado</span>}
            <span className="text-[0.72rem] text-faint" title="A fábrica ainda não tem o botão de parar de acompanhar">
              remover: em breve
            </span>
          </li>
        ))}
      </ul>
    </section>
  );
}
