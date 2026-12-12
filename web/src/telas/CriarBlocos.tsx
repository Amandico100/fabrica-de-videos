// Criar vídeo por um formato de blocos (fabrica/api_blocos.py): formulário montado a partir das
// entradas do formato, a tira de blocos com o custo antes de criar, e as versões.
import { useEffect, useMemo, useState } from "react";
import { Link, useNavigate, useParams, useSearchParams } from "react-router-dom";
import {
  api,
  type EntradaBlocos,
  type FormatoBlocos,
  type ProjetoCompleto,
  type RespostaPlanoBlocos,
  type RespostaVariacoes,
} from "../api";
import { CustoDoPlano, ListaDeErros, NIVEIS, TiraDeBlocos } from "../blocos";
import { Cabecalho } from "../componentes";
import { caminhoBlocos, desenhoBlocos } from "../formatos";
import { SeletorOferta } from "../loja";
import { Carregando, Erro, mensagem, useCarregar } from "../ui";

type Valores = Record<string, unknown>;

export default function CriarBlocos() {
  const { formato: formatoId } = useParams();
  const [busca, setBusca] = useSearchParams();
  const slug = busca.get("projeto") ?? "";
  const formatos = useCarregar(() => api.formatosBlocos(), []);
  const projetos = useCarregar(() => api.projetos(), []);
  const projeto = useCarregar(() => (slug ? api.projeto(slug) : Promise.resolve(null)), [slug]);

  if (formatos.erro && !formatos.dados) return <Erro>{formatos.erro}</Erro>;
  if (!formatos.dados) return <Carregando />;
  const validos = formatos.dados.filter((f) => f.valido);
  const formato = validos.find((f) => f.id === formatoId);

  const escolhaProjeto = (
    <div className="panel flex flex-wrap items-center gap-3 p-4">
      <label htmlFor="cb-projeto" className="font-semibold">
        Em qual projeto?
      </label>
      <select
        id="cb-projeto"
        className="input max-w-sm"
        value={slug}
        onChange={(e) => setBusca(e.target.value ? { projeto: e.target.value } : {}, { replace: true })}
      >
        <option value="">Escolha o projeto</option>
        {(projetos.dados ?? []).map((p) => (
          <option key={p.id} value={p.slug}>
            {p.nome}
          </option>
        ))}
      </select>
      <span className="text-[0.85rem] text-muted">O produto, o personagem e as fotos vêm do projeto.</span>
      <Erro>{projetos.erro}</Erro>
    </div>
  );

  if (!formatoId || !formato) {
    const quebrados = formatos.dados.filter((f) => !f.valido);
    return (
      <div className="space-y-6">
        <Cabecalho titulo="Criar por blocos">
          Cada formato é uma receita de blocos (texto, close do produto, imagem de apoio, pessoa falando). Você preenche
          poucas coisas e a fábrica monta o vídeo, quantas versões quiser.
        </Cabecalho>
        {formatoId && !formato && <Erro>O formato pedido não existe ou está com erro. Escolha um da lista.</Erro>}
        <ul className="grid gap-3 sm:grid-cols-2 xl:grid-cols-3">
          {validos.map((f) => (
            <li key={f.id}>
              <Link to={caminhoBlocos(f.id, slug)} className="group panel cartao-link flex h-full gap-3 p-3">
                <span className="visor grid h-24 w-[4.5rem] shrink-0 place-items-center rounded-[10px] bg-stage">
                  <span className="h-[80%] w-[80%]">{desenhoBlocos()}</span>
                </span>
                <span className="min-w-0 space-y-1">
                  <span className="block font-display text-[1.05rem] font-semibold leading-tight">{f.nome}</span>
                  <span className="block text-[0.85rem] leading-snug text-muted">{f.descricao}</span>
                  <span className="block text-[0.8rem] font-semibold tabular text-ink/85">
                    {f.gratis ? "R$ 0,00 · feito nesta máquina" : "tem bloco animado (placa alugada)"}, cerca de{" "}
                    {f.duracao_aprox_s.toLocaleString("pt-BR")} s
                  </span>
                  {!f.pronto && <span className="block text-[0.8rem] text-amber-200">Usa um bloco ainda não construído.</span>}
                </span>
              </Link>
            </li>
          ))}
        </ul>
        {quebrados.length > 0 && (
          <div className="space-y-2">
            <h2 className="text-lg font-semibold">Formatos com erro no arquivo</h2>
            {quebrados.map((f) => (
              <ListaDeErros key={f.arquivo} titulo={`O arquivo ${f.arquivo} precisa de conserto:`} texto={f.erro} />
            ))}
          </div>
        )}
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center gap-4">
        <div className="visor grid h-24 w-[4.5rem] shrink-0 place-items-center rounded-[10px] bg-stage">
          <div className="h-[80%] w-[80%]">{desenhoBlocos()}</div>
        </div>
        <div className="min-w-0 flex-1">
          <Link to={caminhoBlocos(null, slug)} className="text-sm text-muted hover:text-accent">
            ‹ Formatos de blocos
          </Link>
          <h1 className="text-[1.9rem] font-semibold leading-tight">{formato.nome}</h1>
          {formato.descricao && <p className="max-w-[70ch] text-[0.92rem] text-muted">{formato.descricao}</p>}
        </div>
      </div>
      {escolhaProjeto}
      <Erro>{projeto.erro}</Erro>
      {slug && !projeto.dados && !projeto.erro ? (
        <Carregando />
      ) : (
        <Formulario key={`${formato.id}|${slug}`} formato={formato} projeto={projeto.dados} />
      )}
    </div>
  );
}

// ------------------------------------------------------------------ formulário

function valorInicial(e: EntradaBlocos): unknown {
  if (e.tipo === "sim_nao") return e.padrao === true || e.padrao === "sim";
  if (e.tipo === "materiais") return [];
  if (e.tipo === "opcao") return e.padrao ?? e.opcoes[0] ?? "";
  if (e.tipo === "lista" && Array.isArray(e.padrao)) return (e.padrao as unknown[]).join("\n");
  return e.padrao == null ? "" : String(e.padrao);
}

function vazio(v: unknown): boolean {
  return v == null || v === "" || (Array.isArray(v) && v.length === 0);
}

/** O que vai para a API: só o que foi preenchido. */
function paraEnviar(formato: FormatoBlocos, valores: Valores): Record<string, unknown> {
  const saida: Record<string, unknown> = {};
  for (const e of formato.entradas) {
    const v = valores[e.id];
    if (e.tipo === "sim_nao") {
      saida[e.id] = Boolean(v);
      continue;
    }
    if (vazio(v)) continue;
    saida[e.id] = typeof v === "string" ? v.trim() : v;
  }
  return saida;
}

const TIPOS_DE_TEXTO = new Set(["texto", "texto_longo", "lista", "numero", "cor", "trecho"]);

function Formulario({ formato, projeto }: { formato: FormatoBlocos; projeto: ProjetoCompleto | null }) {
  const navegar = useNavigate();
  const tipos = useCarregar(() => api.tiposBlocos(), []);
  const [valores, setValores] = useState<Valores>(() =>
    Object.fromEntries(formato.entradas.map((e) => [e.id, valorInicial(e)])),
  );
  const [plano, setPlano] = useState<RespostaPlanoBlocos | null>(null);
  const [estimativaNivel, setEstimativaNivel] = useState<RespostaPlanoBlocos["estimativa"] | null>(null);
  const [erroPlano, setErroPlano] = useState<string | null>(null);
  const [montando, setMontando] = useState(false);
  const [nivel, setNivel] = useState("padrao");
  const [versoes, setVersoes] = useState(1);
  const [mesmaCara, setMesmaCara] = useState(false);
  const [semente, setSemente] = useState("");
  const [variacoes, setVariacoes] = useState<RespostaVariacoes | null>(null);
  const [erroVariacoes, setErroVariacoes] = useState<string | null>(null);
  const [erroCriar, setErroCriar] = useState<string | null>(null);
  const [criando, setCriando] = useState(false);
  const maxVersoes = tipos.dados?.limites.variacoes_max ?? 20;

  const entradas = useMemo(() => paraEnviar(formato, valores), [formato, valores]);
  const chave = JSON.stringify(entradas);
  // Mudou alguma entrada: o plano mostrado não vale mais.
  useEffect(() => {
    setPlano(null);
    setVariacoes(null);
    setEstimativaNivel(null);
  }, [chave]);
  // A semente é gravada pelo próprio "Ver o que muda": só a mudança à mão (no campo) apaga a prévia.
  useEffect(() => setVariacoes(null), [versoes, mesmaCara]);

  const animado = !!plano && plano.plano.blocos.some((b) => !(tipos.dados?.tipos.find((t) => t.id === b.tipo)?.gratis ?? true));

  // Bloco animado: o custo muda com o nível; refaz a conta do motor com o nível escolhido.
  useEffect(() => {
    if (!plano || !animado || !projeto) return;
    let vivo = true;
    const comNivel = { ...plano.plano, global: { ...(plano.plano.global ?? {}), qualidade: nivel } };
    api
      .estimarPlanoBlocos({ plano: comNivel, projeto: projeto.slug, fonte_id: plano.fonte_id })
      .then((r) => vivo && setEstimativaNivel(r.estimativa))
      .catch(() => vivo && setEstimativaNivel(null));
    return () => {
      vivo = false;
    };
  }, [plano, animado, nivel, projeto]);

  const definir = (id: string, v: unknown) => setValores((atual) => ({ ...atual, [id]: v }));
  const faltam = formato.entradas.filter((e) => e.obrigatoria && e.tipo !== "sim_nao" && vazio(valores[e.id]) && e.padrao == null);

  async function verPlano() {
    setMontando(true);
    setErroPlano(null);
    try {
      const r = await api.planoBlocos({ formato: formato.id, entradas, projeto: projeto?.slug ?? null });
      setPlano(r);
      // O próprio formato diz se as versões mudam só o texto ("mesma cara").
      if (r.plano.eixos && typeof r.plano.eixos.mesma_cara === "boolean") setMesmaCara(r.plano.eixos.mesma_cara);
    } catch (err) {
      setPlano(null);
      setErroPlano(mensagem(err));
    } finally {
      setMontando(false);
    }
  }

  const sementeNumero = semente.trim() === "" ? null : Number(semente);
  const sementeOk = sementeNumero == null || Number.isInteger(sementeNumero);

  async function verVersoes() {
    if (!plano) return;
    setErroVariacoes(null);
    try {
      const r = await api.variacoesBlocos({ plano: plano.plano, n: versoes, semente: sementeNumero, mesma_cara: mesmaCara });
      setVariacoes(r);
      setSemente(String(r.semente)); // a mesma semente cria exatamente estas versões
    } catch (err) {
      setErroVariacoes(mensagem(err));
    }
  }

  async function criar() {
    if (!projeto) return;
    setCriando(true);
    setErroCriar(null);
    try {
      const r = await api.criarBlocos({
        projeto: projeto.slug,
        formato: formato.id,
        entradas,
        n: versoes,
        semente: versoes > 1 ? (variacoes?.semente ?? sementeNumero) : null,
        mesma_cara: versoes > 1 ? mesmaCara : null,
        qualidade: animado ? nivel : null,
        iniciar: true,
      });
      navegar(`/trabalho/${r.id}`);
    } catch (err) {
      setErroCriar(mensagem(err));
      setCriando(false);
    }
  }

  const estimativa = animado ? (estimativaNivel ?? plano?.estimativa ?? null) : (plano?.estimativa ?? null);
  const conferenciaRuim = !!estimativa?.conferencia && !estimativa.conferencia.ok;
  const pendencias = [
    ...(!projeto ? ["escolha o projeto"] : []),
    ...(!plano ? ["veja o plano antes de criar"] : []),
    ...(plano && plano.pendentes.length > 0 ? ["o plano usa um bloco ainda não construído"] : []),
    ...(conferenciaRuim ? ["acerte o que a conferência apontou"] : []),
    ...(!sementeOk ? ["a semente é um número inteiro"] : []),
  ];

  return (
    <div className="grid items-start gap-5 lg:grid-cols-[minmax(0,1fr)_22rem]">
      <div className="space-y-5">
        <section className="panel space-y-4 p-4" aria-labelledby="tit-entradas">
          <div className="flex flex-wrap items-baseline justify-between gap-2">
            <h2 id="tit-entradas" className="text-lg font-semibold">
              O que vai no vídeo
            </h2>
            {formato.entradas.some((e) => TIPOS_DE_TEXTO.has(e.tipo) && e.exemplo != null && e.exemplo !== "") && (
              <button
                type="button"
                className="text-[0.85rem] font-semibold text-accent hover:underline"
                onClick={() =>
                  setValores((atual) => {
                    const novo = { ...atual };
                    for (const e of formato.entradas) {
                      if (TIPOS_DE_TEXTO.has(e.tipo) && vazio(novo[e.id]) && e.exemplo != null && e.exemplo !== "") {
                        novo[e.id] = Array.isArray(e.exemplo) ? (e.exemplo as unknown[]).join("\n") : String(e.exemplo);
                      }
                    }
                    return novo;
                  })
                }
              >
                Preencher os textos com o exemplo
              </button>
            )}
          </div>
          {formato.entradas.length === 0 && <p className="text-sm text-muted">Este formato não pede nada: é só ver o plano.</p>}
          {formato.entradas.map((e) => (
            <CampoEntrada key={e.id} e={e} valor={valores[e.id]} onMudar={(v) => definir(e.id, v)} projeto={projeto} />
          ))}
        </section>

        <section className="panel space-y-3 p-4" aria-labelledby="tit-plano">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <h2 id="tit-plano" className="text-lg font-semibold">
              O plano
            </h2>
            <button type="button" className="btn btn-primary" onClick={() => void verPlano()} disabled={montando}>
              {montando ? "Montando…" : plano ? "Ver o plano de novo" : "Ver o plano"}
            </button>
          </div>
          {faltam.length > 0 && !plano && (
            <p className="text-[0.85rem] text-muted">Ainda falta: {faltam.map((e) => e.rotulo).join(", ")}.</p>
          )}
          <ListaDeErros texto={erroPlano} />
          {plano ? (
            <TiraDeBlocos blocos={plano.plano.blocos} tipos={tipos.dados?.tipos ?? null} pendentes={plano.pendentes} />
          ) : (
            !erroPlano && <p className="text-[0.85rem] text-muted">Preencha e clique em “Ver o plano” para ver os blocos, a duração e o custo antes de criar.</p>
          )}
        </section>

        {plano && (
          <section className="panel space-y-3 p-4" aria-labelledby="tit-versoes">
            <h2 id="tit-versoes" className="text-lg font-semibold">
              Quantas versões?
            </h2>
            <div className="flex flex-wrap items-end gap-4">
              <div>
                <label htmlFor="cb-versoes" className="field-label">
                  Versões (1 a {maxVersoes})
                </label>
                <input
                  id="cb-versoes"
                  type="number"
                  min={1}
                  max={maxVersoes}
                  className="input w-24 tabular"
                  value={versoes}
                  onChange={(e) => setVersoes(Math.min(maxVersoes, Math.max(1, Math.round(Number(e.target.value) || 1))))}
                />
              </div>
              {versoes > 1 && (
                <>
                  <label className="flex items-center gap-2 text-sm">
                    <input type="checkbox" checked={mesmaCara} onChange={(e) => setMesmaCara(e.target.checked)} className="accent-[var(--color-accent)]" />
                    <span>
                      <span className="font-semibold">Mesma cara em todas</span>
                      <span className="block text-[0.8rem] text-muted">só os textos mudam; estilo, câmera e ordem ficam iguais</span>
                    </span>
                  </label>
                  <div>
                    <label htmlFor="cb-semente" className="field-label">
                      Semente <span className="font-normal text-muted">(opcional)</span>
                    </label>
                    <input
                      id="cb-semente"
                      className="input w-32 tabular"
                      inputMode="numeric"
                      placeholder="sorteia sozinha"
                      value={semente}
                      onChange={(e) => {
                        setSemente(e.target.value.replace(/[^0-9]/g, ""));
                        setVariacoes(null);
                      }}
                    />
                  </div>
                  <button type="button" className="btn btn-secondary" onClick={() => void verVersoes()} disabled={!sementeOk}>
                    Ver o que muda
                  </button>
                </>
              )}
            </div>
            {versoes > 1 && (
              <p className="text-[0.8rem] text-muted">
                A mesma semente sempre gera as mesmas versões. {plano.combinacoes.toLocaleString("pt-BR")} combinações possíveis neste
                formato.
              </p>
            )}
            <ListaDeErros texto={erroVariacoes} />
            {variacoes && versoes > 1 && (
              <ol className="space-y-2">
                {variacoes.planos.map((p, i) => (
                  <li key={i} className="rounded-[10px] border border-line bg-paper p-2.5 text-[0.85rem]">
                    <span className="font-semibold">Versão {p.variacao?.indice ?? i + 1}</span>
                    {(p.variacao?.resumo ?? []).length > 0 ? (
                      <ul className="mt-1 list-disc space-y-0.5 pl-5 text-muted">
                        {(p.variacao?.resumo ?? []).map((r) => (
                          <li key={r}>{r}</li>
                        ))}
                      </ul>
                    ) : (
                      <span className="text-muted"> igual ao plano (o formato não tem o que variar)</span>
                    )}
                  </li>
                ))}
              </ol>
            )}
          </section>
        )}
      </div>

      <aside className="space-y-3 lg:sticky lg:top-6" aria-label="Custo e criação">
        {plano && animado && (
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
                    <input type="radio" name="cb-nivel" checked={nivel === n.id} onChange={() => setNivel(n.id)} />
                    {n.nome}
                  </span>
                  <span className="mt-0.5 block text-[0.78rem] text-muted">{n.texto}</span>
                </label>
              ))}
            </div>
          </fieldset>
        )}
        {plano ? (
          <CustoDoPlano estimativa={estimativa} nivel={nivel} animado={animado} versoes={versoes} />
        ) : (
          <div className="panel p-4 text-[0.88rem] text-muted">O custo aparece aqui quando você vê o plano.</div>
        )}
        <div className="panel space-y-2 p-4">
          <ListaDeErros texto={erroCriar} titulo="A fábrica não criou:" />
          {pendencias.length > 0 && <p className="text-sm text-muted">Para criar: {pendencias.join("; ")}.</p>}
          <button
            type="button"
            className="btn btn-primary w-full py-2.5 text-base"
            disabled={pendencias.length > 0 || criando}
            onClick={() => void criar()}
          >
            {criando ? "Criando…" : versoes > 1 ? `Criar ${versoes} versões` : "Criar o vídeo"}
          </button>
        </div>
      </aside>
    </div>
  );
}

// ------------------------------------------------------------------ campos

function Rotulo({ e, htmlFor }: { e: EntradaBlocos; htmlFor?: string }) {
  return (
    <label htmlFor={htmlFor} className="field-label">
      {e.rotulo}
      {e.obrigatoria ? <span className="font-normal text-muted"> (obrigatório)</span> : <span className="font-normal text-muted"> (opcional)</span>}
    </label>
  );
}

function Ajuda({ e }: { e: EntradaBlocos }) {
  const exemplo =
    TIPOS_DE_TEXTO.has(e.tipo) && e.exemplo != null && e.exemplo !== ""
      ? Array.isArray(e.exemplo)
        ? (e.exemplo as unknown[]).join(", ")
        : String(e.exemplo)
      : "";
  // A ajuda padrão de alguns tipos cita ids (art_..., ofr_...): no painel isso não aparece.
  const ajuda = /\b(art|ofr|src|of)_/.test(e.ajuda) ? "" : e.ajuda;
  if (!ajuda && !exemplo) return null;
  return (
    <p className="field-help">
      {ajuda}
      {ajuda && exemplo ? " · " : ""}
      {exemplo && <>Ex.: {exemplo}</>}
    </p>
  );
}

function SemProjeto({ e, texto }: { e: EntradaBlocos; texto: string }) {
  return (
    <div>
      <Rotulo e={e} />
      <p className="rounded-md border border-dashed border-line-strong px-3 py-2 text-sm text-muted">{texto}</p>
    </div>
  );
}

function CampoEntrada({
  e,
  valor,
  onMudar,
  projeto,
}: {
  e: EntradaBlocos;
  valor: unknown;
  onMudar: (v: unknown) => void;
  projeto: ProjetoCompleto | null;
}) {
  const id = `cb-${e.id}`;
  const texto = String(valor ?? "");
  const exemplo = typeof e.exemplo === "string" || typeof e.exemplo === "number" ? String(e.exemplo) : "";
  switch (e.tipo) {
    case "texto_longo":
    case "lista":
      return (
        <div>
          <Rotulo e={e} htmlFor={id} />
          <textarea
            id={id}
            className="input min-h-[4.5rem]"
            value={texto}
            placeholder={e.tipo === "lista" ? "Um por linha" : exemplo}
            onChange={(ev) => onMudar(ev.target.value)}
          />
          <Ajuda e={e} />
        </div>
      );
    case "numero":
      return (
        <div>
          <Rotulo e={e} htmlFor={id} />
          <input id={id} className="input max-w-[12rem] tabular" inputMode="decimal" value={texto} placeholder={exemplo} onChange={(ev) => onMudar(ev.target.value)} />
          <Ajuda e={e} />
        </div>
      );
    case "sim_nao":
      return (
        <label className="flex items-start gap-2 text-sm">
          <input type="checkbox" checked={Boolean(valor)} onChange={(ev) => onMudar(ev.target.checked)} className="mt-0.5 accent-[var(--color-accent)]" />
          <span>
            <span className="font-semibold">{e.rotulo}</span>
            {e.ajuda && <span className="block text-muted">{e.ajuda}</span>}
          </span>
        </label>
      );
    case "opcao":
      return (
        <div>
          <Rotulo e={e} htmlFor={id} />
          <select id={id} className="input max-w-md" value={texto} onChange={(ev) => onMudar(ev.target.value)}>
            {!e.obrigatoria && <option value="">Nenhuma</option>}
            {e.opcoes.map((o) => (
              <option key={o} value={o}>
                {o}
              </option>
            ))}
          </select>
          <Ajuda e={e} />
        </div>
      );
    case "cor":
      return <CampoCor e={e} valor={texto} onMudar={onMudar} />;
    case "trecho":
      return <CampoTrecho e={e} valor={texto} onMudar={onMudar} />;
    case "oferta":
      if (!projeto) return <SemProjeto e={e} texto="Escolha o projeto acima para escolher o produto." />;
      return (
        <SeletorOferta
          slug={projeto.slug}
          multiplo={false}
          valor={texto}
          onMudar={(v) => onMudar(typeof v === "string" ? v : (v[0] ?? ""))}
          rotulo={`${e.rotulo}${e.obrigatoria ? " (obrigatório)" : " (opcional)"}`}
          ajuda="O produto sai com as fotos e os vídeos reais guardados na oferta."
        />
      );
    case "personagem":
      if (!projeto) return <SemProjeto e={e} texto="Escolha o projeto acima para escolher o personagem." />;
      return (
        <div>
          <Rotulo e={e} htmlFor={id} />
          <select id={id} className="input max-w-md" value={texto} onChange={(ev) => onMudar(ev.target.value)}>
            <option value="">{e.obrigatoria ? "Escolha o personagem" : "Nenhum"}</option>
            {projeto.personagens.map((p) => (
              <option key={p.id} value={p.id}>
                {p.nome}
              </option>
            ))}
          </select>
          {projeto.personagens.length === 0 && (
            <p className="field-help">
              Nenhum personagem neste projeto.{" "}
              <Link className="text-accent underline" to={`/projeto/${projeto.slug}/personagens`}>
                Criar um personagem
              </Link>
              .
            </p>
          )}
          <Ajuda e={e} />
        </div>
      );
    case "video_de_origem":
      if (!projeto) return <SemProjeto e={e} texto="Escolha o projeto acima para escolher o vídeo de origem." />;
      return (
        <div>
          <Rotulo e={e} htmlFor={id} />
          <select id={id} className="input max-w-md" value={texto} onChange={(ev) => onMudar(ev.target.value)}>
            <option value="">{e.obrigatoria ? "Escolha o vídeo" : "Nenhum"}</option>
            {projeto.fontes.map((f) => (
              <option key={f.id} value={f.id}>
                {f.titulo} ({f.tomadas_total} tomadas)
              </option>
            ))}
          </select>
          {projeto.fontes.length === 0 && (
            <p className="field-help">
              Nenhum vídeo de origem neste projeto.{" "}
              <Link className="text-accent underline" to={`/projeto/${projeto.slug}/fontes/enviar`}>
                Enviar um vídeo
              </Link>
              .
            </p>
          )}
          <Ajuda e={e} />
        </div>
      );
    case "material":
    case "imagem":
    case "materiais":
      if (!projeto) return <SemProjeto e={e} texto="Escolha o projeto acima para escolher as fotos e os vídeos." />;
      return <EscolhaMaterial e={e} valor={valor} onMudar={onMudar} slug={projeto.slug} />;
    default:
      return (
        <div>
          <Rotulo e={e} htmlFor={id} />
          <input id={id} className="input" value={texto} placeholder={exemplo} onChange={(ev) => onMudar(ev.target.value)} />
          <Ajuda e={e} />
        </div>
      );
  }
}

function CampoCor({ e, valor, onMudar }: { e: EntradaBlocos; valor: string; onMudar: (v: unknown) => void }) {
  const [a = "", b = ""] = valor.split(",").map((c) => c.trim());
  const valida = (c: string) => /^#[0-9a-fA-F]{6}$/.test(c);
  const juntar = (x: string, y: string) => onMudar([x, y].filter(Boolean).join(","));
  return (
    <fieldset>
      <legend className="field-label">
        {e.rotulo}
        <span className="font-normal text-muted">{e.obrigatoria ? " (obrigatório)" : " (opcional)"}</span>
      </legend>
      <div className="flex flex-wrap items-center gap-3 text-sm">
        <label className="flex items-center gap-2">
          <input type="color" aria-label="Primeira cor" value={valida(a) ? a : "#1a1a2e"} onChange={(ev) => juntar(ev.target.value, b)} />
          {a ? <span className="tabular">{a}</span> : <span className="text-muted">escolha</span>}
        </label>
        <label className="flex items-center gap-2">
          <input type="checkbox" checked={!!b} onChange={(ev) => juntar(a || "#1a1a2e", ev.target.checked ? "#e94560" : "")} className="accent-[var(--color-accent)]" />
          degradê com uma segunda cor
        </label>
        {b && <input type="color" aria-label="Segunda cor" value={valida(b) ? b : "#e94560"} onChange={(ev) => juntar(a || "#1a1a2e", ev.target.value)} />}
        {valor && (
          <button type="button" className="text-[0.82rem] text-accent underline" onClick={() => onMudar("")}>
            limpar
          </button>
        )}
      </div>
      <Ajuda e={{ ...e, exemplo: null }} />
    </fieldset>
  );
}

function CampoTrecho({ e, valor, onMudar }: { e: EntradaBlocos; valor: string; onMudar: (v: unknown) => void }) {
  const [ini = "", fim = ""] = valor.split("-");
  const juntar = (x: string, y: string) => onMudar(x || y ? `${x}-${y}` : "");
  const limpar = (t: string) => t.replace(",", ".").replace(/[^0-9.]/g, "");
  return (
    <fieldset>
      <legend className="field-label">
        {e.rotulo}
        <span className="font-normal text-muted">{e.obrigatoria ? " (obrigatório)" : " (opcional)"}</span>
      </legend>
      <div className="flex items-center gap-2 text-sm">
        de
        <input aria-label="Início em segundos" className="input w-24 tabular" inputMode="decimal" value={ini} onChange={(ev) => juntar(limpar(ev.target.value), fim)} />
        a
        <input aria-label="Fim em segundos" className="input w-24 tabular" inputMode="decimal" value={fim} onChange={(ev) => juntar(ini, limpar(ev.target.value))} />
        segundos
      </div>
      <Ajuda e={e} />
    </fieldset>
  );
}

interface OpcaoMaterial {
  artefato: string;
  nome: string;
  url: string | null;
  video: boolean;
  grupo: string;
}

/** Fotos e vídeos do projeto: a biblioteca de referências e o material das ofertas. */
function EscolhaMaterial({
  e,
  valor,
  onMudar,
  slug,
}: {
  e: EntradaBlocos;
  valor: unknown;
  onMudar: (v: unknown) => void;
  slug: string;
}) {
  const carga = useCarregar(async () => {
    const [refs, ofertas] = await Promise.all([api.referencias(slug), api.ofertas(slug).catch(() => [])]);
    const lista: OpcaoMaterial[] = refs.referencias.map((r) => ({
      artefato: r.artefato_id,
      nome: r.nome,
      url: r.url,
      video: false,
      grupo: "Biblioteca do projeto",
    }));
    for (const o of ofertas) {
      for (const m of o.materiais) {
        lista.push({ artefato: m.artefato_id, nome: m.nome || o.nome, url: m.url, video: m.tipo === "video", grupo: `Produto: ${o.nome}` });
      }
    }
    return lista;
  }, [slug]);
  const multiplo = e.tipo === "materiais";
  const soFoto = e.tipo === "imagem";
  const escolhidos: string[] = multiplo ? (Array.isArray(valor) ? (valor as string[]) : []) : typeof valor === "string" && valor ? [valor] : [];
  const lista = (carga.dados ?? []).filter((m) => !soFoto || !m.video);
  const grupos = [...new Set(lista.map((m) => m.grupo))];

  function clicar(artefato: string) {
    if (!multiplo) return onMudar(escolhidos[0] === artefato ? "" : artefato);
    onMudar(escolhidos.includes(artefato) ? escolhidos.filter((x) => x !== artefato) : [...escolhidos, artefato]);
  }

  return (
    <fieldset>
      <legend className="field-label">
        {e.rotulo}
        <span className="font-normal text-muted">
          {e.obrigatoria ? " (obrigatório)" : " (opcional)"}
          {multiplo && ` · ${escolhidos.length} escolhidos; a ordem dos cliques é a ordem do vídeo`}
        </span>
      </legend>
      <Ajuda e={e} />
      <Erro>{carga.erro}</Erro>
      {carga.dados && lista.length === 0 && (
        <p className="rounded-md border border-dashed border-line-strong px-3 py-2 text-sm text-muted">
          O projeto ainda não tem {soFoto ? "fotos" : "fotos nem vídeos"} guardados.{" "}
          <Link className="text-accent underline" to={`/projeto/${slug}/referencias`}>
            Enviar para a biblioteca
          </Link>{" "}
          ou{" "}
          <Link className="text-accent underline" to={`/projeto/${slug}/ofertas`}>
            pôr material na oferta
          </Link>
          .
        </p>
      )}
      <div className="space-y-2">
        {grupos.map((g) => (
          <div key={g}>
            <p className="mb-1 text-[0.78rem] font-semibold text-muted">{g}</p>
            <ul className="flex flex-wrap gap-2">
              {lista
                .filter((m) => m.grupo === g)
                .map((m) => {
                  const pos = escolhidos.indexOf(m.artefato);
                  return (
                    <li key={`${g}-${m.artefato}`}>
                      <button
                        type="button"
                        aria-pressed={pos >= 0}
                        onClick={() => clicar(m.artefato)}
                        className={`relative flex w-24 flex-col overflow-hidden rounded-md border-2 text-left text-[0.75rem] ${pos >= 0 ? "border-accent" : "border-line hover:border-line-strong"}`}
                      >
                        <span className="aspect-square w-full bg-paper">
                          {m.url &&
                            (m.video ? (
                              <video src={m.url} muted preload="metadata" className="h-full w-full object-cover" />
                            ) : (
                              <img src={m.url} alt="" className="h-full w-full object-cover" />
                            ))}
                        </span>
                        <span className="truncate px-1.5 py-1 font-medium" title={m.nome}>
                          {m.video ? "▶ " : ""}
                          {m.nome}
                        </span>
                        {pos >= 0 && (
                          <span aria-hidden="true" className="absolute right-1 top-1 grid h-5 w-5 place-items-center rounded-full bg-accent-fill text-[0.7rem] font-bold text-white">
                            {multiplo ? pos + 1 : "✓"}
                          </span>
                        )}
                      </button>
                    </li>
                  );
                })}
            </ul>
          </div>
        ))}
      </div>
    </fieldset>
  );
}
