// "Modelar em blocos": o vídeo de origem vira um rascunho de plano (uma tomada = um bloco), com o
// tipo de cada bloco editável e o aviso de cada um; daí vira trabalho (receita `blocos`).
import { useEffect, useRef, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { api, type BlocoPlano, type PlanoBlocos, type PlanoDecomposto, type RespostaPlanoBlocos } from "../api";
import { CortarTomadas, CustoDoPlano, ListaDeErros, NIVEIS, TiraDeBlocos, nomeDoTipo } from "../blocos";
import { SeletorOferta } from "../loja";
import { AvisoProcedencia } from "../modelar";
import { relogio } from "../texto";
import { Carregando, Erro, mensagem, useCarregar } from "../ui";

const COR_CONFIANCA: Record<string, string> = {
  alta: "text-emerald-200 ring-emerald-400/40",
  media: "text-amber-200 ring-amber-400/50",
  baixa: "text-red-200 ring-red-400/50",
};
const ROTULO_CONFIANCA: Record<string, string> = { alta: "confiança alta", media: "confiança média", baixa: "confiança baixa" };
const TIPOS_COM_ROSTO = new Set(["fala_para_camera", "produto_na_mao"]);

/** Índice da tomada de um bloco do decompositor (fonte.tomadas ou o id "t003"). */
function indiceDe(b: BlocoPlano): number | null {
  const t = (b.fonte as { tomadas?: number[] } | undefined)?.tomadas;
  if (Array.isArray(t) && typeof t[0] === "number") return t[0];
  const m = /^t(\d+)$/.exec(String(b.id ?? ""));
  return m ? Number(m[1]) : null;
}

/** O bloco com outro tipo: refaz fonte e elementos do jeito que o tipo novo pede. */
function trocarTipo(b: BlocoPlano, tipo: string, produto: string, personagem: string): BlocoPlano {
  const indice = indiceDe(b);
  const novo: BlocoPlano = { ...b, tipo, fonte: indice != null ? { tomadas: [indice] } : (b.fonte ?? {}) };
  const elementos: Record<string, unknown> = {};
  if ((tipo === "produto_na_mao" || tipo === "close_do_produto" || tipo === "fala_para_camera") && produto) elementos.produto = produto;
  if (TIPOS_COM_ROSTO.has(tipo) && personagem) elementos.personagem = personagem;
  if (tipo === "close_do_produto" && produto) novo.fonte = {}; // o material real do produto, não a tomada
  if (Object.keys(elementos).length > 0) novo.elementos = elementos;
  else delete novo.elementos;
  // A voz do personagem só vai nos blocos com rosto; nos outros, a fala sai do plano.
  if (!TIPOS_COM_ROSTO.has(tipo) && novo.texto?.fala) {
    const resto = { ...novo.texto };
    delete resto.fala;
    novo.texto = resto;
  }
  return novo;
}

export default function BlocosDaFonte() {
  const { slug = "", fonte: fonteId = "" } = useParams();
  const navegar = useNavigate();
  const projeto = useCarregar(() => api.projeto(slug), [slug]);
  const fonte = useCarregar(() => api.fonte(fonteId), [fonteId]);
  const [produto, setProduto] = useState("");
  const [personagem, setPersonagem] = useState("");
  const [nivel, setNivel] = useState("padrao");
  const [sugestao, setSugestao] = useState<PlanoDecomposto | null>(null);
  const [blocos, setBlocos] = useState<BlocoPlano[]>([]);
  const [usar, setUsar] = useState<boolean[]>([]);
  const [erro, setErro] = useState<string | null>(null);
  const [lendo, setLendo] = useState(false);
  const [estimativa, setEstimativa] = useState<RespostaPlanoBlocos["estimativa"] | null>(null);
  const [pendentes, setPendentes] = useState<string[]>([]);
  const [erroEstimativa, setErroEstimativa] = useState<string | null>(null);
  const [erroCriar, setErroCriar] = useState<string | null>(null);
  const [criando, setCriando] = useState(false);

  async function sugerir() {
    setLendo(true);
    setErro(null);
    try {
      const r = await api.decomporFonte(fonteId, { produto: produto || null, qualidade: nivel });
      setSugestao(r);
      setBlocos(r.plano.blocos.map((b) => (personagem && TIPOS_COM_ROSTO.has(b.tipo) ? trocarTipo(b, b.tipo, produto, personagem) : b)));
      setUsar(r.plano.blocos.map(() => true));
    } catch (err) {
      setErro(mensagem(err));
      setSugestao(null);
    } finally {
      setLendo(false);
    }
  }

  // Primeira sugestão assim que a tela abre; de novo quando o produto muda.
  useEffect(() => {
    void sugerir();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [fonteId, produto]);

  // Personagem escolhido: vai para todos os blocos com rosto.
  useEffect(() => {
    setBlocos((atual) => atual.map((b) => (TIPOS_COM_ROSTO.has(b.tipo) ? trocarTipo(b, b.tipo, produto, personagem) : b)));
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [personagem]);

  const escolhidos = blocos.filter((_, i) => usar[i]);
  const plano: PlanoBlocos | null = sugestao
    ? { ...sugestao.plano, global: { ...(sugestao.plano.global ?? {}), qualidade: nivel }, blocos: escolhidos }
    : null;
  const chave = plano ? JSON.stringify(plano) : "";

  // Custo refeito um instante depois de cada mudança (tipo, blocos usados, nível).
  const geracao = useRef(0);
  useEffect(() => {
    if (!plano || escolhidos.length === 0) {
      setEstimativa(null);
      return;
    }
    const minha = ++geracao.current;
    const h = window.setTimeout(() => {
      api
        .estimarPlanoBlocos({ plano: JSON.parse(chave) as PlanoBlocos, fonte_id: fonteId })
        .then((r) => {
          if (minha !== geracao.current) return;
          setEstimativa(r.estimativa);
          setPendentes(r.pendentes);
          setErroEstimativa(null);
        })
        .catch((err) => {
          if (minha !== geracao.current) return;
          setEstimativa(null);
          setErroEstimativa(mensagem(err));
        });
    }, 450);
    return () => window.clearTimeout(h);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [chave]);

  async function criar() {
    if (!plano) return;
    setCriando(true);
    setErroCriar(null);
    try {
      const r = await api.criarBlocos({ fonte_id: fonteId, plano, qualidade: nivel, iniciar: true });
      navegar(`/trabalho/${r.id}`);
    } catch (err) {
      setErroCriar(mensagem(err));
      setCriando(false);
    }
  }

  if (fonte.erro && !fonte.dados) return <Erro>{fonte.erro}</Erro>;
  if (!fonte.dados || !projeto.dados) return <Carregando />;
  const f = fonte.dados;
  const p = projeto.dados;
  const tomadas = new Map((f.tomadas ?? []).map((t) => [t.indice, t]));
  const tipos = sugestao?.tipos_permitidos ?? [];
  const animado = escolhidos.some((b) => !(tipos.find((t) => t.id === b.tipo)?.gratis ?? true));
  const semProduto = escolhidos.some((b) => b.tipo === "produto_na_mao") && !produto;
  const conferenciaRuim = !!estimativa?.conferencia && !estimativa.conferencia.ok;
  const pendencias = [
    ...(escolhidos.length === 0 ? ["deixe pelo menos um bloco marcado"] : []),
    ...(semProduto ? ["escolha o produto (há bloco de produto na mão)"] : []),
    ...(pendentes.length > 0 ? ["há bloco de um tipo ainda não construído"] : []),
    ...(conferenciaRuim ? ["acerte o que a conferência apontou"] : []),
  ];

  return (
    <div className="space-y-6">
      <div>
        <Link to={`/projeto/${slug}/fontes`} className="text-sm text-muted hover:text-accent">
          ‹ Vídeos de origem
        </Link>
        <h1 className="text-[1.9rem] font-semibold leading-tight">Dividir em blocos</h1>
        <p className="max-w-[75ch] text-[0.92rem] text-muted">
          A fábrica lê as tomadas de <strong className="text-ink">{f.titulo}</strong> e sugere um bloco para cada uma. Confira
          o tipo de cada bloco (principalmente os de confiança baixa) antes de criar. Nada é cobrado aqui.
        </p>
      </div>

      <div className="grid items-start gap-5 lg:grid-cols-[minmax(0,1fr)_22rem]">
        <div className="space-y-5">
          <section className="panel grid gap-4 p-4 md:grid-cols-[14rem_1fr]" aria-label="Vídeo de origem">
            <div className="aspect-[9/16] max-h-[22rem] overflow-hidden rounded-[10px] bg-stage">
              {f.video && <video src={f.video} controls preload="metadata" className="h-full w-full object-contain" aria-label={`Vídeo ${f.titulo}`} />}
            </div>
            <div className="space-y-3">
              <AvisoProcedencia fonte={f} />
              {sugestao && !sugestao.tem_transcricao && (
                <p className="rounded-md border border-line bg-paper px-3 py-2 text-[0.84rem] text-muted">
                  Este vídeo ainda não foi transcrito: a fábrica não sabe onde há fala e marca as tomadas com rosto como “fala
                  para a câmera”, com aviso. Confira cada uma.
                </p>
              )}
              <CortarTomadas
                fonteId={fonteId}
                onCortou={() => {
                  void fonte.recarregar();
                  void sugerir();
                }}
              />
            </div>
          </section>

          <section className="panel grid gap-4 p-4 md:grid-cols-2" aria-label="Produto e personagem">
            <SeletorOferta
              slug={p.slug}
              multiplo={false}
              valor={produto}
              onMudar={(v) => setProduto(typeof v === "string" ? v : (v[0] ?? ""))}
              rotulo="Produto (opcional)"
              ajuda="Com o produto, as tomadas sem rosto viram close do produto real, e as com rosto sem fala viram produto na mão."
            />
            <div>
              <label htmlFor="bf-personagem" className="field-label">
                Personagem que aparece nos blocos com rosto
              </label>
              <select id="bf-personagem" className="input" value={personagem} onChange={(e) => setPersonagem(e.target.value)}>
                <option value="">O do projeto (padrão)</option>
                {p.personagens.map((c) => (
                  <option key={c.id} value={c.id}>
                    {c.nome}
                  </option>
                ))}
              </select>
              <p className="field-help">Os blocos com rosto são refeitos na placa alugada com este personagem.</p>
            </div>
          </section>

          <section className="panel space-y-3 p-4" aria-labelledby="tit-blocos-fonte">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <h2 id="tit-blocos-fonte" className="text-lg font-semibold">
                Plano sugerido
              </h2>
              <button type="button" className="btn btn-secondary btn-small" onClick={() => void sugerir()} disabled={lendo}>
                {lendo ? "Lendo as tomadas…" : "Sugerir de novo"}
              </button>
            </div>
            <ListaDeErros texto={erro} titulo="Não deu para dividir:" />
            {lendo && !sugestao && <Carregando texto="Lendo as tomadas…" />}
            {sugestao && blocos.length > 0 && (
              <>
                <TiraDeBlocos blocos={escolhidos} tipos={tipos} pendentes={pendentes} />
                <ol className="space-y-2">
                  {blocos.map((b, i) => {
                    const indice = indiceDe(b);
                    const t = indice != null ? tomadas.get(indice) : undefined;
                    const confianca = String(b.revisar?.confianca ?? "");
                    return (
                      <li
                        key={`${b.id ?? i}`}
                        className={`rounded-[10px] border p-3 ${usar[i] ? "border-line bg-paper" : "border-dashed border-line opacity-60"}`}
                      >
                        <div className="flex flex-wrap items-center gap-3">
                          <label className="flex items-center gap-2 text-sm font-semibold">
                            <input
                              type="checkbox"
                              checked={!!usar[i]}
                              onChange={(e) => setUsar((u) => u.map((x, j) => (j === i ? e.target.checked : x)))}
                              className="accent-[var(--color-accent)]"
                            />
                            Bloco {i + 1}
                          </label>
                          <span className="text-[0.82rem] text-muted tabular">
                            {indice != null && `tomada ${indice + 1}`}
                            {t && ` · ${relogio(t.inicio)}–${relogio(t.fim)}`} · {Number(b.duracao_s).toLocaleString("pt-BR")} s
                          </span>
                          {confianca && (
                            <span className={`rounded-full px-2 py-0.5 text-[0.72rem] font-semibold ring-1 ring-inset ${COR_CONFIANCA[confianca] ?? ""}`}>
                              {ROTULO_CONFIANCA[confianca] ?? confianca}
                            </span>
                          )}
                          <label className="ml-auto flex items-center gap-2 text-sm">
                            <span className="sr-only">Tipo do bloco {i + 1}</span>
                            <select
                              className="input py-1"
                              value={b.tipo}
                              disabled={!usar[i]}
                              onChange={(e) => setBlocos((atual) => atual.map((x, j) => (j === i ? trocarTipo(x, e.target.value, produto, personagem) : x)))}
                            >
                              {tipos.map((tp) => (
                                <option key={tp.id} value={tp.id}>
                                  {tp.nome}
                                  {tp.gratis ? " (grátis)" : " (animado)"}
                                </option>
                              ))}
                              {!tipos.some((tp) => tp.id === b.tipo) && <option value={b.tipo}>{nomeDoTipo(b.tipo)}</option>}
                            </select>
                          </label>
                        </div>
                        {b.revisar?.aviso && <p className="mt-1.5 text-[0.84rem] text-amber-100">Confira: {b.revisar.aviso}</p>}
                        {b.texto?.fala && <p className="mt-1 text-[0.84rem] text-muted">Fala: “{b.texto.fala}”</p>}
                      </li>
                    );
                  })}
                </ol>
              </>
            )}
          </section>
        </div>

        <aside className="space-y-3 lg:sticky lg:top-6" aria-label="Custo e criação">
          {animado && (
            <fieldset className="panel p-3">
              <legend className="sr-only">Qualidade</legend>
              <p className="px-1 pb-2 font-display text-lg font-semibold">Qualidade dos blocos animados</p>
              <div className="space-y-2">
                {NIVEIS.map((n) => (
                  <label
                    key={n.id}
                    className={`block cursor-pointer rounded-[10px] border p-2.5 ${nivel === n.id ? "border-accent bg-accent-soft/70" : "border-line hover:border-line-strong"}`}
                  >
                    <span className="flex items-center gap-2 font-semibold">
                      <input type="radio" name="bf-nivel" checked={nivel === n.id} onChange={() => setNivel(n.id)} />
                      {n.nome}
                    </span>
                    <span className="mt-0.5 block text-[0.78rem] text-muted">{n.texto}</span>
                  </label>
                ))}
              </div>
            </fieldset>
          )}
          <ListaDeErros texto={erroEstimativa} />
          {estimativa ? (
            <CustoDoPlano estimativa={estimativa} nivel={nivel} animado={animado} />
          ) : (
            <div className="panel p-4 text-[0.88rem] text-muted">O custo aparece aqui quando o plano estiver pronto.</div>
          )}
          <div className="panel space-y-2 p-4">
            <ListaDeErros texto={erroCriar} titulo="A fábrica não criou:" />
            {pendencias.length > 0 && <p className="text-sm text-muted">Para criar: {pendencias.join("; ")}.</p>}
            <button
              type="button"
              className="btn btn-primary w-full py-2.5 text-base"
              disabled={!plano || pendencias.length > 0 || criando}
              onClick={() => void criar()}
            >
              {criando ? "Criando…" : "Criar o vídeo"}
            </button>
          </div>
        </aside>
      </div>
    </div>
  );
}
