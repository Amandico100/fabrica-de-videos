import { useEffect, useMemo, useRef, useState, type FormEvent, type ReactNode } from "react";
import { Link, Navigate, useNavigate, useSearchParams } from "react-router-dom";
import { CortarTomadas } from "../blocos";
import { caminhoBlocos } from "../formatos";
import {
  api,
  type Campo,
  type Estimativa,
  type ItemCatalogo,
  type NovoTrabalho,
  type Personagem,
  type ProjetoCompleto,
  type Receita,
  type Referencia,
  type AudioEnviado,
  type VariacaoCopy,
} from "../api";
import EscolhaModelo, { opcoesDe, preSelecao, utilizavel } from "../EscolhaModelo";
import {
  AVISO_ANTES_DE_CRIAR,
  AVISO_SEM_VIDEO_IA,
  IDIOMAS,
  ROTULO_TIPO_REFERENCIA,
  brl,
  ehSimulado,
  relogio,
  rotuloCapacidade,
  usd,
} from "../texto";
import { Carregando, Erro, Vazio, mensagem, useCarregar } from "../ui";
import { EscolhaEstilo, PreviaCopy, SeletorOferta } from "../loja";
import { AvisoProcedencia, CustoPlaca, VozDoPersonagem } from "../modelar";
import { CampoFala, CampoGravacao, type ValorFala } from "../fala";
import { EscolhaVoz } from "../escolhaVoz";

const RECEITAS_LOJA = new Set(["produto_narrado", "achadinhos"]);

// Grupos que começam fechados (opções que quase ninguém mexe).
const GRUPOS_FECHADOS = new Set(["Detalhes", "Transcrição"]);
// Campos que a tela da "modelar" desenha do seu jeito (cartões e contador).
const CAMPOS_ESPECIAIS = new Set(["modo", "versoes"]);

/** Campos do juiz automático (SPEC-008) que só fazem sentido com certo valor de `juiz`. */
function campoVisivel(c: Campo, valores: Valores): boolean {
  // Apresentador: com a gravação, os campos da voz criada somem (e vice-versa).
  if ("fonte_fala" in valores) {
    const fonte = String(valores.fonte_fala ?? "gravacao");
    if ((c.nome === "provedor_voz" || c.nome === "voz") && fonte === "gravacao") return false;
    if (c.tipo === "audio" && fonte !== "gravacao") return false;
  }
  // Formatos de loja: sem narração, não há voz para escolher.
  if ((c.nome === "provedor_voz" || c.nome === "voz" || c.nome === "estilo_voz" || c.nome === "vozes") && valores.narracao === "sem") return false;
  const juiz = String(valores.juiz ?? "nenhum");
  if (c.nome === "provedor_juiz" || c.nome === "limiar_ia") return juiz.split("+").includes("ia");
  if (c.nome === "max_tentativas" || c.nome === "aprovar_sozinho") return juiz !== "nenhum" && "juiz" in valores;
  return true;
}

type Valores = Record<string, unknown>;

export default function NovoTrabalhoForm({ projeto }: { projeto: ProjetoCompleto }) {
  const receitas = useCarregar(() => api.receitas(), []);
  // A tela "Criar" chega aqui com ?receita=<id>: o formato já vem escolhido.
  const [busca, setBusca] = useSearchParams();
  const [receitaId, setReceitaIdLocal] = useState<string | null>(busca.get("receita"));
  const pedida = busca.get("receita");
  useEffect(() => {
    if (pedida) setReceitaIdLocal(pedida);
  }, [pedida]);
  function setReceitaId(id: string | null) {
    setReceitaIdLocal(id);
    if (!id && busca.has("receita")) setBusca({}, { replace: true });
  }

  if (receitas.erro && !receitas.dados) return <Erro>{receitas.erro}</Erro>;
  if (!receitas.dados) return <Carregando />;
  const comFormulario = receitas.dados.filter((r) => r.campos.length > 0);
  const receita = comFormulario.find((r) => r.id === receitaId);

  // A receita "blocos" tem tela própria (formulário pelo formato, sem plano em JSON).
  if (receitaId === "blocos") return <Navigate to={caminhoBlocos(null, projeto.slug)} replace />;
  if (!receita) {
    return <EscolhaReceita receitas={comFormulario} projeto={projeto} onEscolher={setReceitaId} />;
  }
  return <Formulario key={receita.id} projeto={projeto} receita={receita} onVoltar={() => setReceitaId(null)} />;
}

// ------------------------------------------------------------------ passo 1

function EscolhaReceita({
  receitas,
  projeto,
  onEscolher,
}: {
  receitas: Receita[];
  projeto: ProjetoCompleto;
  onEscolher: (id: string) => void;
}) {
  const principal = receitas.find((r) => r.id === "modelar");
  const outras = receitas.filter((r) => r.id !== "modelar");
  const semVideo = projeto.fontes.length === 0;
  const catalogo = useCarregar(() => api.catalogo(), []);
  const semVideoIA = !!catalogo.dados && !temVideoIA(catalogo.dados);

  function Cartao({ r, grande }: { r: Receita; grande?: boolean }) {
    const bloqueado = r.precisa_de_fonte && semVideo;
    return (
      <button
        type="button"
        disabled={bloqueado}
        onClick={() => onEscolher(r.id)}
        className={`group panel flex h-full w-full flex-col items-start gap-2 p-4 text-left transition-colors hover:border-accent disabled:cursor-not-allowed disabled:opacity-60 disabled:hover:border-line ${
          grande ? "md:flex-row md:items-center md:gap-6 md:p-5" : ""
        }`}
      >
        {grande && <DesenhoAntesDepois />}
        <span className="flex min-w-0 flex-1 flex-col gap-1.5">
          <span className={`font-display font-semibold leading-tight ${grande ? "text-[1.6rem]" : "text-lg"}`}>
            {r.titulo}
          </span>
          <span className={`text-muted ${grande ? "max-w-[60ch] text-[0.95rem]" : "text-[0.88rem]"}`}>{r.descricao}</span>
          {r.id === "modelar" && semVideoIA && (
            <span className="max-w-[60ch] rounded border border-amber-400 bg-amber-400/10 px-2 py-1 text-[0.85rem] font-semibold text-amber-100">
              {AVISO_SEM_VIDEO_IA}
            </span>
          )}
          <span className="mt-1 text-[0.8rem] font-semibold text-accent group-disabled:text-muted">
            {bloqueado
              ? "Envie um vídeo de origem primeiro"
              : r.precisa_de_fonte
                ? "Parte de um vídeo do projeto"
                : "Não precisa de vídeo"}
          </span>
        </span>
      </button>
    );
  }

  return (
    <section aria-labelledby="tit-passo1" className="space-y-4">
      <div className="flex flex-wrap items-baseline justify-between gap-2">
        <h2 id="tit-passo1" className="text-2xl font-semibold">
          O que você quer fazer?
        </h2>
        {semVideo && (
          <Link className="text-sm text-accent underline" to={`/projeto/${projeto.slug}/fontes/enviar`}>
            Enviar um vídeo de origem
          </Link>
        )}
      </div>
      {principal && <Cartao r={principal} grande />}
      {outras.length > 0 && (
        <ul className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
          {outras.map((r) => (
            <li key={r.id}>
              <Cartao r={r} />
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}

/** Ilustração do cartão principal: o mesmo quadro antes e depois, com a barra no meio. */
function DesenhoAntesDepois() {
  return (
    <svg viewBox="0 0 132 116" aria-hidden="true" className="h-28 w-32 shrink-0">
      <rect x="1" y="1" width="130" height="114" rx="7" fill="var(--color-stage)" />
      <clipPath id="metade-direita">
        <rect x="66" y="1" width="65" height="114" />
      </clipPath>
      {/* antes: a pessoa do vídeo */}
      <circle cx="66" cy="40" r="14" fill="#8b95a7" />
      <path d="M38 112c2-28 14-44 28-44s26 16 28 44z" fill="#8b95a7" />
      {/* depois: nosso personagem, roupa nova */}
      <g clipPath="url(#metade-direita)">
        <rect x="66" y="1" width="65" height="114" fill="#22314f" />
        <circle cx="66" cy="40" r="14" fill="#e7c9a9" />
        <path d="M38 112c2-28 14-44 28-44s26 16 28 44z" fill="var(--color-accent)" />
      </g>
      <line x1="66" y1="6" x2="66" y2="110" stroke="#fff" strokeWidth="2" />
      <circle cx="66" cy="58" r="7" fill="#fff" />
      <path d="M63 58l-2-2v4zM69 58l2-2v4z" fill="var(--color-stage)" />
    </svg>
  );
}

// ------------------------------------------------------------------ passo 2

function valorInicial(c: Campo): unknown {
  if (c.tipo === "sim_nao") return Boolean(c.padrao);
  if (c.tipo === "audio") return null;
  if (c.tipo === "referencias" || c.tipo === "ofertas") return [];
  if (c.padrao == null) return "";
  return c.padrao;
}

function Formulario({
  projeto,
  receita,
  onVoltar,
}: {
  projeto: ProjetoCompleto;
  receita: Receita;
  onVoltar: () => void;
}) {
  const navegar = useNavigate();
  const catalogo = useCarregar(() => api.catalogo(), []);
  const ehModelar = receita.id === "modelar";
  const ehLoja = RECEITAS_LOJA.has(receita.id);

  const [fonteId, setFonteId] = useState(projeto.fontes.at(-1)?.id ?? "");
  const [tomadas, setTomadas] = useState<Set<number>>(new Set());
  const [valores, setValores] = useState<Valores>(() =>
    Object.fromEntries(receita.campos.map((c) => [c.nome, valorInicial(c)])),
  );
  const [erro, setErro] = useState<string | null>(null);
  const [enviando, setEnviando] = useState(false);
  // Copy editada na prévia (formatos de loja): vai no pedido como params.copy_editada.
  const [copyEditada, setCopyEditada] = useState<VariacaoCopy[] | null>(null);
  // Fala nova no Refazer vídeo (opção avançada): gravação ou texto para a voz criada.
  const [falaNovaLigada, setFalaNovaLigada] = useState(false);
  const [falaNova, setFalaNova] = useState<ValorFala>({ modo: "gravacao", audio: null });
  // SPEC-016: o formulário vem com os padrões do projeto; só o que você mexe vai no pedido.
  const padroes = useCarregar(() => api.padroes(projeto.slug), [projeto.slug]);
  const [mexidos, setMexidos] = useState<Set<string>>(new Set());
  const comPadrao = useMemo(
    () => new Set([...(padroes.dados?.parametros_com_padrao ?? []), "personagem_id"]),
    [padroes.dados],
  );
  useEffect(() => {
    const d = padroes.dados;
    if (!d) return;
    setValores((atual) => {
      const novo = { ...atual };
      for (const c of receita.campos) {
        if (c.tipo === "provedor" && c.capacidade && d.provedores[c.capacidade]) novo[c.nome] = d.provedores[c.capacidade];
        else if (c.tipo === "personagem" && d.personagem_id) novo[c.nome] = d.personagem_id;
        else if (c.nome in d.parametros) novo[c.nome] = d.parametros[c.nome];
      }
      return novo;
    });
  }, [padroes.dados, receita.campos]);

  const fonte = useCarregar(
    () => (receita.precisa_de_fonte && fonteId ? api.fonte(fonteId) : Promise.resolve(null)),
    [fonteId, receita.precisa_de_fonte],
  );
  const listaTomadas = fonte.dados?.tomadas ?? [];
  useEffect(() => {
    setTomadas(new Set((fonte.dados?.tomadas ?? []).map((t) => t.indice)));
  }, [fonte.dados]);

  // Pré-seleção dos modelos: o campeão se dá para usar; senão o primeiro candidato utilizável.
  useEffect(() => {
    if (!catalogo.dados) return;
    const lista = catalogo.dados;
    setValores((atual) => {
      const novo = { ...atual };
      for (const c of receita.campos) {
        if (c.tipo === "provedor" && c.capacidade && !novo[c.nome] && !SEM_PRE_SELECAO.has(c.capacidade)) {
          novo[c.nome] = preSelecao(opcoesDe(lista, c.capacidade));
        }
      }
      return novo;
    });
  }, [catalogo.dados, receita.campos]);

  const definir = (nome: string, valor: unknown) => {
    setValores((v) => ({ ...v, [nome]: valor }));
    setMexidos((m) => (m.has(nome) ? m : new Set(m).add(nome)));
  };
  /** Volta o campo ao padrão (do projeto, se houver; senão o da fábrica). */
  const voltarAoPadrao = (c: Campo) => {
    const d = padroes.dados;
    const doProjeto =
      c.tipo === "personagem" ? d?.personagem_id : d && c.nome in d.parametros ? d.parametros[c.nome] : undefined;
    setValores((v) => ({ ...v, [c.nome]: doProjeto ?? valorInicial(c) }));
    setMexidos((m) => {
      const novo = new Set(m);
      novo.delete(c.nome);
      return novo;
    });
  };
  const origemDe = (c: Campo): "trabalho" | "projeto" | "fabrica" | null => {
    if (!comPadrao.has(c.nome) || c.tipo === "provedor") return null;
    if (mexidos.has(c.nome)) return "trabalho";
    const d = padroes.dados;
    const doProjeto = c.tipo === "personagem" ? !!d?.personagem_id : !!d && c.nome in d.parametros;
    return doProjeto ? "projeto" : "fabrica";
  };

  const corpo = useMemo<NovoTrabalho>(() => {
    const params: Record<string, unknown> = {};
    const provedores: Record<string, string> = {};
    let personagem_id: string | null = null;
    for (const c of receita.campos) {
      const v = valores[c.nome];
      if (!campoVisivel(c, valores)) continue; // escondido: não vai no pedido
      // Campo com padrão (do projeto ou da fábrica) que você não mexeu: quem decide é o servidor.
      if (comPadrao.has(c.nome) && c.tipo !== "provedor" && !mexidos.has(c.nome)) continue;
      if (c.tipo === "provedor") {
        if (c.capacidade && typeof v === "string" && v) provedores[c.capacidade] = v;
      } else if (c.tipo === "personagem") {
        if (typeof v === "string" && v) personagem_id = v;
      } else if (c.tipo === "referencias" || c.tipo === "ofertas") {
        if (Array.isArray(v) && v.length) params[c.nome] = v;
      } else if (c.tipo === "audio") {
        const a = v as AudioEnviado | null;
        if (a?.artefato_id) params[c.nome] = a.artefato_id;
      } else if (c.tipo === "sim_nao") {
        params[c.nome] = Boolean(v);
      } else if (c.tipo === "numero") {
        const n = typeof v === "number" ? v : Number(String(v ?? "").replace(",", "."));
        if (String(v ?? "").trim() !== "" && Number.isFinite(n)) params[c.nome] = n;
      } else if (typeof v === "string" && v.trim()) {
        params[c.nome] = v.trim();
      }
    }
    if (ehModelar && listaTomadas.length > 0 && tomadas.size > 0 && tomadas.size < listaTomadas.length) {
      params.tomadas = [...tomadas].sort((a, b) => a - b);
    }
    if (ehLoja && copyEditada) params.copy_editada = { variacoes: copyEditada };
    if (ehModelar && falaNovaLigada) {
      if (falaNova.modo === "gravacao" && falaNova.audio?.artefato_id) params.audio_novo_artifact = falaNova.audio.artefato_id;
      if (falaNova.modo === "texto" && falaNova.texto.trim()) params.fala_nova = falaNova.texto.trim();
    }
    return {
      receita: receita.id,
      ...(receita.precisa_de_fonte ? { fonte_id: fonteId } : { projeto: projeto.slug }),
      personagem_id,
      params,
      provedores,
    };
  }, [receita, valores, tomadas, listaTomadas.length, ehModelar, ehLoja, copyEditada, falaNovaLigada, falaNova, fonteId, projeto.slug, comPadrao, mexidos]);

  // Custo estimado: refeito um instante depois de cada mudança (o plano é montado no servidor).
  const [estimativa, setEstimativa] = useState<Estimativa | null>(null);
  const [erroEstimativa, setErroEstimativa] = useState<string | null>(null);
  const [estimando, setEstimando] = useState(false);
  const geracao = useRef(0);
  const chaveCorpo = JSON.stringify(corpo);
  const faltaFonte = receita.precisa_de_fonte && !fonteId;
  const esperandoPadroes = padroes.carregando && !padroes.dados && !padroes.erro;
  useEffect(() => {
    if (faltaFonte || esperandoPadroes) return;
    const minha = ++geracao.current;
    setEstimando(true);
    const h = window.setTimeout(() => {
      api
        .estimar(JSON.parse(chaveCorpo) as NovoTrabalho)
        .then((e) => {
          if (minha !== geracao.current) return;
          setEstimativa(e);
          setErroEstimativa(null);
        })
        .catch((e) => {
          if (minha !== geracao.current) return;
          setEstimativa(null);
          setErroEstimativa(mensagem(e));
        })
        .finally(() => {
          if (minha === geracao.current) setEstimando(false);
        });
    }, 450);
    return () => window.clearTimeout(h);
  }, [chaveCorpo, faltaFonte, esperandoPadroes]);

  // O que falta para poder criar.
  const semModelo = (estimativa?.nao_estimado ?? []).filter((n) => !n.modelo);
  const faltaObrigatorio = receita.campos.filter((c) => {
    if (!c.obrigatorio || !campoVisivel(c, valores)) return false;
    const v = valores[c.nome];
    return Array.isArray(v) ? v.length === 0 : v === "" || v == null;
  });
  const faltaTomada = ehModelar && listaTomadas.length > 0 && tomadas.size === 0;
  const faltaFalaNova =
    ehModelar &&
    falaNovaLigada &&
    (falaNova.modo === "gravacao" ? !falaNova.audio : !falaNova.texto.trim());
  const pendencias = [
    ...(faltaFalaNova ? [falaNova.modo === "gravacao" ? "envie a gravação da fala nova (ou desligue a fala nova)" : "escreva o texto da fala nova"] : []),
    ...(faltaFonte ? ["escolha o vídeo de origem"] : []),
    ...(faltaTomada ? ["marque pelo menos uma tomada"] : []),
    ...faltaObrigatorio.map((c) => `preencha "${c.rotulo}"`),
    ...semModelo.map((n) => `escolha o modelo de ${rotuloCapacidade(n.capacidade).toLowerCase()}`),
  ];
  const versoes = Number(valores.versoes ?? 1) || 1;
  const podeCriar = pendencias.length === 0 && !erroEstimativa && !enviando && !esperandoPadroes;

  // `modelar` sem modelo de vídeo de verdade: hoje só sai o quadro-chave; o vídeo é simulado.
  const campoVideo = receita.campos.find((c) => c.tipo === "provedor" && c.capacidade === CAP_VIDEO);
  const escolhidoVideo = campoVideo ? (catalogo.dados ?? []).find((o) => o.id === valores[campoVideo.nome]) : undefined;
  // Na placa alugada o vídeo é feito pela placa, não pelo modelo de vídeo do catálogo.
  const semVideoIA =
    ehModelar &&
    String(valores.motor_video ?? "") !== "placa" &&
    !!catalogo.dados &&
    (!temVideoIA(catalogo.dados) || !escolhidoVideo || ehSimulado(escolhidoVideo.id, escolhidoVideo.provedor));
  const avisoCriar = AVISO_ANTES_DE_CRIAR[receita.id];
  // A fábrica recusou a copy editada (frase proibida, preço diferente): mostrado na prévia.
  const ehErroDeCopy = (m: string | null) => !!m && /copy|preço|frase/i.test(m);
  const erroDaCopy = copyEditada ? (ehErroDeCopy(erro) ? erro : ehErroDeCopy(erroEstimativa) ? erroEstimativa : null) : null;

  async function enviar(e: FormEvent) {
    e.preventDefault();
    if (!podeCriar) return;
    setEnviando(true);
    setErro(null);
    try {
      const t = await api.criarTrabalho(corpo);
      navegar(`/trabalho/${t.id}`);
    } catch (err) {
      setErro(mensagem(err));
      setEnviando(false);
    }
  }

  if (receita.precisa_de_fonte && projeto.fontes.length === 0) {
    return (
      <Vazio titulo="Falta um vídeo de origem">
        <Link className="text-accent underline" to={`/projeto/${projeto.slug}/fontes/enviar`}>
          Envie um vídeo
        </Link>{" "}
        para começar.
      </Vazio>
    );
  }

  // Nível de qualidade (SPEC-020): a receita que tem o campo "qualidade" com os três níveis ganha
  // os cartões com o custo de cada nível (estimado pela API) ao lado do botão de criar.
  const campoQualidade = receita.campos.find(
    (c) => c.nome === "qualidade" && ["rascunho", "padrao", "maximo"].every((n) => c.opcoes.includes(n)),
  );
  const visivelQualidade = !!campoQualidade && campoVisivel(campoQualidade, valores);

  // Campos agrupados na ordem em que aparecem na receita.
  const grupos: [string, Campo[]][] = [];
  for (const c of receita.campos) {
    if (ehModelar && CAMPOS_ESPECIAIS.has(c.nome)) continue;
    if (campoQualidade && c.nome === "qualidade") continue;
    if (!campoVisivel(c, valores)) continue;
    const g = grupos.find(([nome]) => nome === c.grupo);
    if (g) g[1].push(c);
    else grupos.push([c.grupo, [c]]);
  }
  const campoModo = ehModelar ? receita.campos.find((c) => c.nome === "modo") : undefined;
  const naPlaca = ehModelar && String(valores.motor_video ?? "") === "placa" && !!fonteId;
  // O que a prévia da copy recebe: os dados de oferta que você escreveu no formulário.
  const paramsCopy: Record<string, unknown> = {};
  for (const k of ["produto", "beneficios", "preco", "produtos", "tema", "chamada_final", "detalhes"]) {
    const v = valores[k];
    if (typeof v === "string" && v.trim()) paramsCopy[k] = v.trim();
  }
  const campoVersoes = ehModelar ? receita.campos.find((c) => c.nome === "versoes") : undefined;

  return (
    <form onSubmit={enviar} className="grid items-start gap-5 lg:grid-cols-[minmax(0,1fr)_22rem]">
      <div className="space-y-5">
        <div>
          <button type="button" onClick={onVoltar} className="text-sm text-muted hover:text-accent">
            ‹ Escolher outra coisa
          </button>
          <h2 className="text-2xl font-semibold">{receita.titulo}</h2>
          <p className="max-w-[70ch] text-[0.9rem] text-muted">{receita.descricao}</p>
          {semVideoIA && (
            <p role="note" className="mt-2 max-w-[70ch] rounded-md border-2 border-amber-400 bg-amber-400/10 px-3 py-2 text-[0.92rem] font-semibold text-amber-100">
              {AVISO_SEM_VIDEO_IA}
            </p>
          )}
        </div>

        {receita.precisa_de_fonte && (
          <Secao titulo="Vídeo de origem">
            <label htmlFor="nt-fonte" className="sr-only">
              Vídeo de origem
            </label>
            <select id="nt-fonte" className="input" value={fonteId} onChange={(e) => setFonteId(e.target.value)}>
              {projeto.fontes.map((f) => (
                <option key={f.id} value={f.id}>
                  {f.titulo} ({f.tomadas_total} tomadas)
                </option>
              ))}
            </select>
            {fonte.carregando && !fonte.dados && <p className="field-help">Lendo as tomadas…</p>}
            {ehModelar && fonte.dados && (
              <div className="mt-2">
                <AvisoProcedencia fonte={fonte.dados} />
              </div>
            )}
            <Erro>{fonte.erro}</Erro>
            {ehModelar && listaTomadas.length > 0 && (
              <fieldset className="mt-3">
                <legend className="mb-1.5 text-sm font-semibold">
                  Quais tomadas refazer{" "}
                  <span className="font-normal text-muted">
                    ({tomadas.size} de {listaTomadas.length})
                  </span>
                </legend>
                <div className="flex flex-wrap gap-1.5">
                  {listaTomadas.map((t) => (
                    <label
                      key={t.indice}
                      className={`flex cursor-pointer items-center gap-1.5 rounded border px-2 py-1 text-[0.82rem] tabular ${
                        tomadas.has(t.indice) ? "border-accent bg-accent-soft/60" : "border-line"
                      }`}
                    >
                      <input
                        type="checkbox"
                        checked={tomadas.has(t.indice)}
                        onChange={() =>
                          setTomadas((atual) => {
                            const novo = new Set(atual);
                            if (novo.has(t.indice)) novo.delete(t.indice);
                            else novo.add(t.indice);
                            return novo;
                          })
                        }
                        className="accent-[var(--color-accent)]"
                      />
                      {t.indice + 1}
                      <span className="text-muted">
                        {relogio(t.inicio)}–{relogio(t.fim)}
                      </span>
                    </label>
                  ))}
                </div>
              </fieldset>
            )}
            {ehModelar && fonteId && fonte.dados && (
              <div className="mt-3 space-y-2">
                <CortarTomadas fonteId={fonteId} onCortou={() => void fonte.recarregar()} />
                <p className="text-[0.84rem] text-muted">
                  Quer misturar tipos (pessoa falando, close do produto, texto)?{" "}
                  <Link className="font-semibold text-accent underline" to={`/projeto/${projeto.slug}/fontes/${fonteId}/blocos`}>
                    Dividir este vídeo em blocos
                  </Link>
                  .
                </p>
              </div>
            )}
          </Secao>
        )}

        {campoModo && (
          <ModoCartoes campo={campoModo} valor={String(valores.modo ?? "trocar")} onMudar={(v) => definir("modo", v)} />
        )}

        {grupos.map(([grupo, campos]) => {
          const conteudo = (
            <div className="space-y-4">
              {campos.map((c) => (
                <div key={c.nome}>
                  {c.nome === "voz" && c.tipo === "texto" ? (
                    <EscolhaVoz
                      campo={c}
                      valor={String(valores[c.nome] ?? "")}
                      onMudar={(v) => definir(c.nome, v)}
                      provedor={String(valores.provedor_voz ?? "")}
                      catalogo={catalogo.dados ?? []}
                    />
                  ) : c.tipo === "audio" ? (
                    <fieldset>
                      <legend className="field-label">{c.rotulo}</legend>
                      {c.ajuda && <p className="-mt-0.5 mb-2 text-[0.82rem] text-muted">{c.ajuda}</p>}
                      <CampoGravacao
                        slug={projeto.slug}
                        audio={(valores[c.nome] as AudioEnviado | null) ?? null}
                        onMudar={(a) => definir(c.nome, a)}
                        semGravacao={
                          receita.id === "apresentador_ia" ? (
                            <div className="rounded-[10px] border border-line bg-paper p-3 text-[0.84rem]">
                              <p className="font-semibold">Ainda não gravou? Pode criar sem a gravação:</p>
                              <ol className="mt-1 list-decimal space-y-0.5 pl-5 text-muted">
                                <li>a fábrica escreve o roteiro da oferta (sem custo de placa);</li>
                                <li>você lê e aprova o texto;</li>
                                <li>você grava lendo em voz alta, do seu jeito;</li>
                                <li>com a gravação, a fábrica faz o vídeo na voz do personagem.</li>
                              </ol>
                            </div>
                          ) : undefined
                        }
                      />
                    </fieldset>
                  ) : (
                    <CampoView
                      campo={c}
                      valor={valores[c.nome]}
                      onMudar={(v) => definir(c.nome, v)}
                      projeto={projeto}
                      catalogo={catalogo.dados ?? []}
                    />
                  )}
                  <EtiquetaOrigem origem={origemDe(c)} onVoltar={() => voltarAoPadrao(c)} />
                  {ehModelar && c.tipo === "personagem" && typeof valores[c.nome] === "string" && valores[c.nome] !== "" && (
                    <div className="mt-2">
                      <VozDoPersonagem personagemId={String(valores[c.nome])} />
                    </div>
                  )}
                </div>
              ))}
              {ehLoja && grupo === "Copy" && (
                <div className="border-t border-line pt-4">
                  <p className="mb-2 font-semibold">Copy antes do vídeo</p>
                  <PreviaCopy
                    slug={projeto.slug}
                    formato={receita.id}
                    ofertaId={typeof valores.oferta_id === "string" ? valores.oferta_id : ""}
                    ofertasIds={Array.isArray(valores.ofertas_ids) ? (valores.ofertas_ids as string[]) : []}
                    params={paramsCopy}
                    variacao={String(valores.variacao ?? "1")}
                    onEscolher={(n) => definir("variacao", n)}
                    provedor={typeof corpo.provedores?.["text.copy"] === "string" ? corpo.provedores["text.copy"] : null}
                    editada={copyEditada}
                    onEditada={setCopyEditada}
                    erroDaCopy={erroDaCopy}
                  />
                </div>
              )}
              {grupo === "O que entra no vídeo novo" && campoVersoes && (
                <Versoes campo={campoVersoes} valor={versoes} onMudar={(v) => definir("versoes", v)} />
              )}
            </div>
          );
          return GRUPOS_FECHADOS.has(grupo) ? (
            <details key={grupo} className="panel">
              <summary className="cursor-pointer px-4 py-3 font-display text-lg font-semibold">{grupo}</summary>
              <div className="border-t border-line p-4">{conteudo}</div>
            </details>
          ) : (
            <Secao key={grupo} titulo={grupo || "Opções"}>
              {conteudo}
            </Secao>
          );
        })}

        {ehModelar && (
          <details className="panel">
            <summary className="cursor-pointer px-4 py-3">
              <span className="font-display text-lg font-semibold">Fala nova</span>{" "}
              <span className="text-sm text-muted">(opção avançada: trocar o que a pessoa fala)</span>
            </summary>
            <div className="space-y-3 border-t border-line p-4">
              <p role="note" className="rounded-md border border-amber-400/40 bg-amber-400/10 px-3 py-2 text-[0.84rem] text-amber-100">
                A fala nova refaz também mãos e cabeça (a boca segue o áudio novo). Ainda não foi aprovada com voz criada do
                texto: prefira a sua gravação. Não combina com “Fundo com vida (camadas)”.
              </p>
              <label className="flex items-center gap-2 text-sm">
                <input type="checkbox" checked={falaNovaLigada} onChange={(e) => setFalaNovaLigada(e.target.checked)} />
                Usar uma fala nova neste vídeo
              </label>
              {falaNovaLigada && (
                <CampoFala
                  slug={projeto.slug}
                  valor={falaNova}
                  onMudar={setFalaNova}
                  rotuloTexto="O que a pessoa passa a falar"
                  avisoTexto="Não aprovado ainda com voz criada do texto."
                />
              )}
            </div>
          </details>
        )}
      </div>

      <aside className="space-y-3 lg:sticky lg:top-6" aria-label="Custo e criação">
        {naPlaca && (
          <CustoPlaca
            fonteId={fonteId}
            tomadas={listaTomadas.length > 0 && tomadas.size > 0 && tomadas.size < listaTomadas.length ? [...tomadas].sort((a, b) => a - b) : null}
            camadas={Boolean(valores.camadas)}
            nivel={String(valores.qualidade ?? campoQualidade?.padrao ?? "padrao")}
            onNivel={(n) => definir("qualidade", n)}
          />
        )}
        {campoQualidade && visivelQualidade && !naPlaca && (
          <NivelQualidade
            campo={campoQualidade}
            valor={String(valores.qualidade ?? campoQualidade.padrao ?? "padrao")}
            corpo={faltaFonte || esperandoPadroes ? null : corpo}
            onMudar={(v) => definir("qualidade", v)}
          />
        )}
        <PainelCusto estimativa={estimativa} erro={erroEstimativa} estimando={estimando} semVideoIA={semVideoIA} />
        <div className="panel space-y-2 p-4">
          <Erro>{erro}</Erro>
          {pendencias.length > 0 && (
            <p className="text-sm text-muted">Para criar: {pendencias.join("; ")}.</p>
          )}
          {avisoCriar && (
            <p role="note" className="rounded border border-amber-400/40 bg-amber-400/10 px-2.5 py-2 text-[0.82rem] leading-snug text-amber-100">
              {avisoCriar}
            </p>
          )}
          <button type="submit" className="btn btn-primary w-full py-2.5 text-base" disabled={!podeCriar}>
            {enviando ? "Criando…" : versoes > 1 ? `Criar ${versoes} versões` : "Criar"}
          </button>
        </div>
      </aside>
    </form>
  );
}

// ------------------------------------------------------------------ peças do formulário

/** Texto curto de um total estimado, com o mesmo critério do painel de custo. */
export function totalCurto(e: Estimativa): string {
  const pagas = e.etapas.filter((x) => x.pago);
  const aPartirDe = e.total_tipo
    ? e.total_tipo === "a_partir_de"
    : (e.a_partir_de ?? (e.nao_estimado.some((n) => !!n.modelo) || pagas.some((x) => !x.estimado)));
  if (e.total_usd > 0) return `${aPartirDe ? "a partir de" : "até"} ${usd(e.total_usd)} (${brl(e.total_brl)})`;
  if (pagas.length) return "não estimado";
  return e.simulado.length ? "US$ 0 (simulação)" : "Grátis";
}

/**
 * Rascunho, Padrão e Máximo lado a lado, cada um com o custo que a API estima para ESTE pedido
 * (o mesmo corpo, só trocando a qualidade). Nenhum número é inventado aqui.
 */
function NivelQualidade({
  campo,
  valor,
  corpo,
  onMudar,
}: {
  campo: Campo;
  valor: string;
  corpo: NovoTrabalho | null;
  onMudar: (v: string) => void;
}) {
  const niveis = useCarregar(() => api.qualidades().catch(() => null), []);
  const [custos, setCustos] = useState<Record<string, string>>({});
  const [calculando, setCalculando] = useState(false);
  const geracao = useRef(0);
  // A chave não inclui a qualidade: trocar de nível não refaz as três contas.
  const chave = corpo
    ? JSON.stringify({ ...corpo, params: { ...corpo.params, qualidade: undefined } })
    : "";
  useEffect(() => {
    if (!chave) return;
    const minha = ++geracao.current;
    setCalculando(true);
    const h = window.setTimeout(async () => {
      const base = JSON.parse(chave) as NovoTrabalho;
      const novo: Record<string, string> = {};
      for (const n of campo.opcoes) {
        try {
          const e = await api.estimar({ ...base, params: { ...base.params, qualidade: n } });
          novo[n] = totalCurto(e);
        } catch {
          novo[n] = "sem estimativa";
        }
        if (minha !== geracao.current) return;
      }
      setCustos(novo);
      setCalculando(false);
    }, 1200);
    return () => window.clearTimeout(h);
  }, [chave, campo.opcoes]);

  const descricao = (id: string) => niveis.dados?.find((q) => q.id === id)?.descricao ?? "";
  return (
    <fieldset className="panel p-3" aria-busy={calculando}>
      <legend className="sr-only">Qualidade</legend>
      <div className="flex items-baseline justify-between px-1 pb-2">
        <span className="font-display text-lg font-semibold">Qualidade</span>
        {calculando && <span className="text-[0.78rem] text-muted">calculando os três…</span>}
      </div>
      <div className="space-y-2">
        {campo.opcoes.map((op, i) => (
          <label
            key={op}
            className={`block cursor-pointer rounded-[10px] border p-2.5 ${
              valor === op ? "border-accent bg-accent-soft/70" : "border-line hover:border-line-strong"
            }`}
          >
            <span className="flex items-center justify-between gap-2">
              <span className="flex items-center gap-2 font-semibold">
                <input type="radio" name="qualidade" value={op} checked={valor === op} onChange={() => onMudar(op)} />
                {campo.rotulos[i] ?? op}
              </span>
              <span className="text-right text-[0.8rem] font-semibold tabular text-ink/90">
                {custos[op] ?? (corpo ? "…" : "")}
              </span>
            </span>
            {descricao(op) && <span className="mt-1 block text-[0.78rem] leading-snug text-muted">{descricao(op)}</span>}
          </label>
        ))}
      </div>
      {campo.ajuda && <p className="field-help px-1">{campo.ajuda}</p>}
    </fieldset>
  );
}

/** De onde vem o valor do campo (SPEC-016): deste vídeo, do projeto ou da fábrica. */
function EtiquetaOrigem({
  origem,
  onVoltar,
}: {
  origem: "trabalho" | "projeto" | "fabrica" | null;
  onVoltar: () => void;
}) {
  if (!origem) return null;
  if (origem === "trabalho") {
    return (
      <p className="mt-0.5 text-[0.76rem] font-semibold text-amber-200">
        só neste vídeo ·{" "}
        <button type="button" className="font-normal text-accent underline" onClick={onVoltar}>
          voltar ao padrão
        </button>
      </p>
    );
  }
  return (
    <p className={`mt-0.5 text-[0.76rem] ${origem === "projeto" ? "font-semibold text-accent" : "text-muted"}`}>
      {origem === "projeto" ? "do projeto" : "padrão da fábrica"}
    </p>
  );
}

function Secao({ titulo, children }: { titulo: string; children: ReactNode }) {
  const id = `sec-${titulo.replace(/\W+/g, "-").toLowerCase()}`;
  return (
    <section className="panel p-4" aria-labelledby={id}>
      <h2 id={id} className="mb-3 text-lg font-semibold">
        {titulo}
      </h2>
      {children}
    </section>
  );
}

const MODOS: Record<string, { titulo: string; texto: string }> = {
  trocar: {
    titulo: "Trocar um elemento",
    texto: "Troca a pessoa, a roupa ou um objeto. Todo o resto do vídeo fica como está.",
  },
  movimento: {
    titulo: "Manter só o movimento",
    texto: "Guarda o movimento, a pose e a câmera. Refaz o cenário e a roupa pelas referências.",
  },
};

function ModoCartoes({ campo, valor, onMudar }: { campo: Campo; valor: string; onMudar: (v: string) => void }) {
  return (
    <fieldset className="panel p-4">
      <legend className="sr-only">{campo.rotulo}</legend>
      <p aria-hidden="true" className="mb-3 font-display text-lg font-semibold">
        {campo.rotulo}
      </p>
      <div className="grid gap-3 sm:grid-cols-2">
        {campo.opcoes.map((op, i) => {
          const info = MODOS[op] ?? { titulo: campo.rotulos[i] ?? op, texto: "" };
          const marcado = valor === op;
          return (
            <label
              key={op}
              className={`flex cursor-pointer items-start gap-3 rounded-md border-2 p-3 ${
                marcado ? "border-accent bg-accent-soft/50" : "border-line hover:border-line-strong"
              }`}
            >
              <input
                type="radio"
                name="modo"
                value={op}
                checked={marcado}
                onChange={() => onMudar(op)}
                className="sr-only"
              />
              <DesenhoModo modo={op} />
              <span className="min-w-0">
                <span className="block font-semibold">{info.titulo}</span>
                <span className="block text-[0.85rem] text-muted">{info.texto}</span>
              </span>
            </label>
          );
        })}
      </div>
    </fieldset>
  );
}

/** Desenho de cada modo: o que fica (cinza) e o que muda (azul). */
function DesenhoModo({ modo }: { modo: string }) {
  const movimento = modo === "movimento";
  return (
    <svg viewBox="0 0 48 64" aria-hidden="true" className="h-16 w-12 shrink-0">
      <rect x="1" y="1" width="46" height="62" rx="4" fill={movimento ? "var(--color-accent)" : "#cfd6e1"} />
      <circle cx="24" cy="22" r="7" fill={movimento ? "#e7c9a9" : "#8b95a7"} />
      <path
        d="M10 62c1-15 7-24 14-24s13 9 14 24z"
        fill={movimento ? "#1f3876" : "var(--color-accent)"}
        stroke={movimento ? "#fff" : "none"}
        strokeDasharray={movimento ? "3 2" : undefined}
      />
    </svg>
  );
}

function Versoes({ campo, valor, onMudar }: { campo: Campo; valor: number; onMudar: (v: number) => void }) {
  return (
    <fieldset>
      <legend className="field-label">{campo.rotulo}</legend>
      <div role="radiogroup" aria-label={campo.rotulo} className="inline-flex overflow-hidden rounded-md border border-line-strong">
        {[1, 2, 3, 4].map((n) => (
          <button
            key={n}
            type="button"
            role="radio"
            aria-checked={valor === n}
            onClick={() => onMudar(n)}
            className={`min-w-11 border-l border-line-strong px-3 py-1.5 font-display text-base tabular first:border-l-0 ${
              valor === n ? "bg-accent-fill text-white" : "bg-raised hover:bg-accent-soft"
            }`}
          >
            {n}
          </button>
        ))}
      </div>
      {campo.ajuda && <p className="field-help">{campo.ajuda}</p>}
    </fieldset>
  );
}

function CampoView({
  campo,
  valor,
  onMudar,
  projeto,
  catalogo,
}: {
  campo: Campo;
  valor: unknown;
  onMudar: (v: unknown) => void;
  projeto: ProjetoCompleto;
  catalogo: ItemCatalogo[];
}) {
  const id = `campo-${campo.nome}`;
  const ajuda = campo.ajuda ? <p className="field-help">{campo.ajuda}</p> : null;
  const rotulo = (
    <label htmlFor={id} className="field-label">
      {campo.rotulo}
      {campo.obrigatorio && <span className="font-normal text-muted"> (obrigatório)</span>}
    </label>
  );

  if (campo.nome === "estilo_visual") {
    return <EscolhaEstilo valor={String(valor ?? "")} onMudar={onMudar} />;
  }
  switch (campo.tipo) {
    case "oferta":
    case "ofertas":
      return (
        <SeletorOferta
          slug={projeto.slug}
          multiplo={campo.tipo === "ofertas"}
          valor={campo.tipo === "ofertas" ? (Array.isArray(valor) ? (valor as string[]) : []) : String(valor ?? "")}
          onMudar={onMudar}
          rotulo={campo.rotulo}
          ajuda={campo.ajuda}
        />
      );
    case "sim_nao":
      return (
        <label className="flex items-start gap-2 text-sm">
          <input
            id={id}
            type="checkbox"
            checked={Boolean(valor)}
            onChange={(e) => onMudar(e.target.checked)}
            className="mt-0.5 accent-[var(--color-accent)]"
          />
          <span>
            <span className="font-semibold">{campo.rotulo}</span>
            {campo.ajuda && <span className="block text-muted">{campo.ajuda}</span>}
          </span>
        </label>
      );
    case "texto_longo":
      return (
        <div>
          {rotulo}
          <textarea id={id} className="input min-h-[4.5rem]" value={String(valor ?? "")} onChange={(e) => onMudar(e.target.value)} />
          {ajuda}
        </div>
      );
    case "numero":
      return (
        <div>
          {rotulo}
          <input
            id={id}
            className="input max-w-[12rem] tabular"
            inputMode="decimal"
            value={String(valor ?? "")}
            onChange={(e) => onMudar(e.target.value.replace(/[^0-9.,-]/g, ""))}
          />
          {ajuda}
        </div>
      );
    case "opcao":
      return (
        <div>
          {rotulo}
          <select id={id} className="input max-w-md" value={String(valor ?? "")} onChange={(e) => onMudar(e.target.value)}>
            {campo.opcoes.map((op, i) => (
              <option key={op} value={op}>
                {campo.rotulos[i] || op}
              </option>
            ))}
          </select>
          {ajuda}
        </div>
      );
    case "idioma":
      return (
        <div>
          {rotulo}
          <select id={id} className="input max-w-xs" value={String(valor ?? "")} onChange={(e) => onMudar(e.target.value)}>
            <option value="">{campo.obrigatorio ? "Escolha o idioma" : "Descobrir sozinho"}</option>
            {IDIOMAS.map((i) => (
              <option key={i.valor} value={i.valor}>
                {i.rotulo}
              </option>
            ))}
          </select>
          {ajuda}
        </div>
      );
    case "personagem":
      return <EscolhaPersonagem campo={campo} valor={String(valor ?? "")} onMudar={onMudar} projeto={projeto} />;
    case "referencias":
      return (
        <EscolhaReferencias
          campo={campo}
          valor={Array.isArray(valor) ? (valor as string[]) : []}
          onMudar={onMudar}
          slug={projeto.slug}
        />
      );
    case "provedor":
      return (
        <fieldset>
          <legend className="field-label">
            {campo.rotulo}
            {campo.capacidade && <span className="font-normal text-muted"> ({rotuloCapacidade(campo.capacidade).toLowerCase()})</span>}
          </legend>
          {ajuda && <div className="-mt-0.5 mb-2">{ajuda}</div>}
          {campo.capacidade && NOTA_DA_ETAPA[campo.capacidade] && (
            <p className="-mt-0.5 mb-2 rounded-md border border-amber-400/40 bg-amber-400/10 px-2.5 py-1.5 text-[0.8rem] text-amber-100">
              {NOTA_DA_ETAPA[campo.capacidade]}
            </p>
          )}
          <EscolhaModelo
            nome={`prov-${campo.nome}`}
            opcoes={campo.capacidade ? opcoesDe(catalogo, campo.capacidade) : []}
            valor={String(valor ?? "")}
            onMudar={onMudar}
            compacto
          />
        </fieldset>
      );
    default:
      return (
        <div>
          {rotulo}
          <input id={id} className="input" value={String(valor ?? "")} onChange={(e) => onMudar(e.target.value)} />
          {ajuda}
        </div>
      );
  }
}

function fotoDe(p: Personagem): string | null {
  const preferida = p.imagens.find((i) => i.papel === "mestre") ?? p.imagens.find((i) => i.papel === "frente");
  return (preferida ?? p.imagens[0])?.url ?? null;
}

function EscolhaPersonagem({
  campo,
  valor,
  onMudar,
  projeto,
}: {
  campo: Campo;
  valor: string;
  onMudar: (v: string) => void;
  projeto: ProjetoCompleto;
}) {
  const opcoes = [{ id: "", nome: "Sem personagem", foto: null as string | null }].concat(
    projeto.personagens.map((p) => ({ id: p.id, nome: p.nome, foto: fotoDe(p) })),
  );
  return (
    <fieldset>
      <legend className="field-label">{campo.rotulo}</legend>
      <div className="flex flex-wrap gap-2">
        {opcoes.map((o) => (
          <label
            key={o.id || "nenhum"}
            className={`flex w-28 cursor-pointer flex-col overflow-hidden rounded-md border-2 text-center text-[0.82rem] ${
              valor === o.id ? "border-accent" : "border-line hover:border-line-strong"
            }`}
          >
            <input type="radio" name={`campo-${campo.nome}`} value={o.id} checked={valor === o.id} onChange={() => onMudar(o.id)} className="sr-only" />
            <span className="grid aspect-square place-items-center bg-paper">
              {o.foto ? (
                <img src={o.foto} alt="" className="h-full w-full object-cover" />
              ) : (
                <span className="px-2 text-[0.75rem] text-muted">{o.id ? "sem foto" : "fica a pessoa do vídeo"}</span>
              )}
            </span>
            <span className={`px-1.5 py-1 font-semibold ${valor === o.id ? "bg-accent-fill text-white" : ""}`}>{o.nome}</span>
          </label>
        ))}
      </div>
      {campo.ajuda && <p className="field-help">{campo.ajuda}</p>}
      {projeto.personagens.length === 0 && (
        <p className="field-help">
          Nenhum personagem neste projeto.{" "}
          <Link className="text-accent underline" to={`/projeto/${projeto.slug}/personagens`}>
            Criar um personagem
          </Link>
          .
        </p>
      )}
    </fieldset>
  );
}

function EscolhaReferencias({
  campo,
  valor,
  onMudar,
  slug,
}: {
  campo: Campo;
  valor: string[];
  onMudar: (v: string[]) => void;
  slug: string;
}) {
  const carga = useCarregar(() => api.referencias(slug), [slug]);
  const lista: Referencia[] = carga.dados?.referencias ?? [];
  const tipos = (carga.dados?.tipos ?? []).filter((t) => lista.some((r) => r.tipo === t));
  const escolhidas = new Set(valor);

  function alternar(id: string) {
    onMudar(escolhidas.has(id) ? valor.filter((v) => v !== id) : [...valor, id]);
  }

  return (
    <fieldset>
      <legend className="field-label">
        {campo.rotulo}{" "}
        <span className="font-normal text-muted">
          ({escolhidas.size} {escolhidas.size === 1 ? "escolhida" : "escolhidas"})
        </span>
      </legend>
      {campo.ajuda && <p className="-mt-0.5 mb-2 text-[0.82rem] text-muted">{campo.ajuda}</p>}
      <Erro>{carga.erro}</Erro>
      {carga.dados && lista.length === 0 && (
        <p className="rounded-md border border-dashed border-line-strong px-3 py-3 text-sm text-muted">
          A biblioteca do projeto ainda está vazia.
        </p>
      )}
      <div className="space-y-3">
        {tipos.map((t) => (
          <div key={t}>
            <p className="mb-1 text-[0.8rem] font-semibold text-muted">{ROTULO_TIPO_REFERENCIA[t] ?? t}</p>
            <ul className="flex flex-wrap gap-2">
              {lista
                .filter((r) => r.tipo === t)
                .map((r) => {
                  const marcada = escolhidas.has(r.id);
                  return (
                    <li key={r.id}>
                      <button
                        type="button"
                        aria-pressed={marcada}
                        onClick={() => alternar(r.id)}
                        className={`relative flex w-24 flex-col overflow-hidden rounded-md border-2 text-left text-[0.78rem] ${
                          marcada ? "border-accent" : "border-line hover:border-line-strong"
                        }`}
                      >
                        <span className="aspect-square w-full bg-paper">
                          {r.url && <img src={r.url} alt="" className="h-full w-full object-cover" />}
                        </span>
                        <span className="truncate px-1.5 py-1 font-medium" title={r.nome}>
                          {r.nome}
                        </span>
                        {marcada && (
                          <span aria-hidden="true" className="absolute right-1 top-1 grid h-5 w-5 place-items-center rounded-full bg-accent-fill text-[0.7rem] font-bold text-white">
                            ✓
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
      <Link className="mt-2 inline-block text-[0.85rem] text-accent underline" to={`/projeto/${slug}/referencias`}>
        Enviar nova referência
      </Link>
    </fieldset>
  );
}

// ------------------------------------------------------------------ custo

const CAP_VIDEO = "video.replace_character";
/** Etapas sem escolha automática: o dono escolhe (ex.: vídeo do apresentador, ainda em teste). */
const SEM_PRE_SELECAO = new Set(["video.talking_head"]);
/** Aviso honesto ao lado da escolha de quem faz a etapa. */
const NOTA_DA_ETAPA: Record<string, string> = {
  "video.talking_head":
    "Escolha você. A opção de verdade (InfiniteTalk na placa alugada) ainda não foi provada na placa pelo motor: o dono reprovou em 11/12 com voz criada do texto; falta testar com gravação de gente. A simulação só testa o caminho.",
};

/** Existe modelo de vídeo de verdade (não simulado) que dá para usar agora? */
function temVideoIA(catalogo: ItemCatalogo[]): boolean {
  return opcoesDe(catalogo, CAP_VIDEO).some((o) => utilizavel(o) && !ehSimulado(o.id, o.provedor));
}

export function PainelCusto({
  estimativa: e,
  erro,
  estimando,
  semVideoIA = false,
  principal,
}: {
  estimativa: Estimativa | null;
  erro: string | null;
  estimando: boolean;
  /** `modelar` sem modelo de vídeo de verdade: avisa que só sai o quadro-chave. */
  semVideoIA?: boolean;
  /** Troca o número grande (ex.: rostos e ficha mostram o custo típico, com a reserva ao lado). */
  principal?: ReactNode;
}) {
  const pagas = (e?.etapas ?? []).filter((x) => x.pago);
  const gratis = e?.gratis ?? [];
  // Etapa paga sem estimativa: o total vira piso ("a partir de"). Campo novo da API, ou deduzido.
  const aPartirDe =
    !!e &&
    (e.total_tipo
      ? e.total_tipo === "a_partir_de"
      : (e.a_partir_de ?? (e.nao_estimado.some((n) => !!n.modelo) || pagas.some((x) => !x.estimado))));
  const fora = e?.aproximado_fora_da_conta_usd ?? null;
  return (
    <section className="panel overflow-hidden" aria-labelledby="tit-custo" aria-busy={estimando}>
      <div className="flex items-baseline justify-between gap-2 border-b border-line px-4 py-2.5">
        <h2 id="tit-custo" className="text-lg font-semibold">
          Custo estimado
        </h2>
        {estimando && <span className="text-[0.78rem] text-muted">recalculando…</span>}
      </div>
      <div className="space-y-3 px-4 py-3 text-[0.88rem]">
        {erro && (
          <div role="alert" className="rounded-md border border-red-400/40 bg-red-400/10 px-3 py-2 text-red-200">
            <strong>Não dá para criar assim.</strong> {erro}
          </div>
        )}
        {semVideoIA && (
          <p role="note" className="rounded-md border-2 border-amber-400 bg-amber-400/10 px-3 py-2 font-semibold text-amber-100">
            {AVISO_SEM_VIDEO_IA}
          </p>
        )}
        {!e && !erro && <p className="text-muted">Calculando…</p>}
        {e && (
          <>
            {principal ?? (
            <div>
              <p className="font-display text-[2rem] leading-none tabular" data-testid="custo-total">
                {e.total_usd > 0
                  ? `${aPartirDe ? "a partir de" : "até"} ${usd(e.total_usd)}`
                  : pagas.length
                    ? "não estimado"
                    : e.simulado.length
                      ? "US$ 0 (simulação)"
                      : "Grátis"}
              </p>
              {e.total_usd > 0 && <p className="mt-1 text-muted tabular">cerca de {brl(e.total_brl)}</p>}
              {e.pior_caso && e.total_usd > 0 && (
                <p className="mt-1 text-[0.82rem]" data-testid="custo-pior-caso">
                  <span className="font-semibold">Pior caso.</span> {e.pior_caso}
                  {e.minimo_usd != null && e.minimo_usd > 0 && ` Mínimo: ${usd(e.minimo_usd)}.`}
                </p>
              )}
              {aPartirDe && e.total_usd > 0 && (
                <p className="text-[0.82rem] text-muted">Há etapa paga sem estimativa: o total pode ser maior.</p>
              )}
              {fora && fora.usd_max > 0 && (
                <p className="text-[0.82rem] text-muted tabular" data-testid="custo-fora-da-conta">
                  Fora desta conta, aproximado: de {usd(fora.usd_min)} a {usd(fora.usd_max)} (pela duração do vídeo;
                  o valor certo só sai quando o texto existir).
                </p>
              )}
              {(e.total_usd > 0 || pagas.length > 0) && (
                <p className="mt-1 text-[0.78rem] text-muted">
                  Estimativa pela tabela de preço, antes de rodar. Depois, cada etapa mostra o custo calculado pelo uso
                  ou pela tabela; a cobrança de verdade é a do extrato do serviço.
                </p>
              )}
              {e.versoes > 1 && e.total_usd > 0 && (
                <p className="text-muted tabular">
                  {usd(e.por_versao_usd)} por versão × {e.versoes} versões
                </p>
              )}
            </div>
            )}
            {pagas.length > 0 && (
              <table className="w-full text-left text-[0.84rem]">
                <caption className="sr-only">Etapas pagas</caption>
                <tbody className="divide-y divide-line">
                  {pagas.map((x) => (
                    <tr key={`${x.capacidade}-${x.modelo_id}`} className="align-top">
                      <th scope="row" className="py-1.5 pr-2 font-normal">
                        <span className="font-semibold">{rotuloCapacidade(x.capacidade)}</span>
                        <span className="block text-[0.78rem] text-muted">
                          {x.modelo}, {x.quantidade} {x.quantidade === 1 ? "vez" : "vezes"}
                        </span>
                      </th>
                      <td className="py-1.5 text-right tabular">{x.estimado ? usd(x.usd_total) : "?"}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            )}
            {gratis.length > 0 && (
              <p className="text-muted">
                <span className="font-semibold text-ink">Sem custo:</span>{" "}
                {gratis.map((c) => rotuloCapacidade(c).toLowerCase()).join(", ")}.
              </p>
            )}
            {e.simulado.length > 0 && (
              <p className="rounded border border-red-400/25 bg-red-400/10 px-2 py-1.5 text-red-200">
                <span className="font-semibold">Simulação, sem IA:</span>{" "}
                {e.simulado.map((c) => rotuloCapacidade(c).toLowerCase()).join(", ")}. Não custa nada porque o
                resultado não é de verdade.
              </p>
            )}
            {e.nao_estimado.length > 0 && (
              <ul className="space-y-1">
                {e.nao_estimado.map((n) => (
                  <li key={n.capacidade} className="rounded bg-paper px-2 py-1.5">
                    <span className="font-semibold">{rotuloCapacidade(n.capacidade)}:</span>{" "}
                    {n.modelo ? `não dá para estimar (${n.motivo})` : "falta escolher o modelo."}
                    {n.aproximado && n.aproximado.usd_max > 0 && (
                      <span className="block text-[0.8rem] text-muted tabular">
                        Aproximado: de {usd(n.aproximado.usd_min)} a {usd(n.aproximado.usd_max)}.
                      </span>
                    )}
                  </li>
                ))}
              </ul>
            )}
            {e.avisos.length > 0 && (
              <ul className="space-y-1.5" aria-label="Avisos">
                {e.avisos.map((a) => (
                  <li key={a} className="rounded border border-amber-400/40 bg-amber-400/10 px-2 py-1.5 text-amber-100">
                    {a}
                  </li>
                ))}
              </ul>
            )}
            {e.tem_portao && pagas.length > 0 && (
              <p className="text-[0.82rem] text-muted">
                O vídeo só é feito depois que você aprovar o quadro-chave. Se não aprovar, paga só os quadros.
              </p>
            )}
            {pagas.length > 0 && e.teto_usd > 0 && (
              <p className="border-t border-line pt-2 text-[0.8rem] text-muted tabular">
                Teto de gasto: restam {usd(e.restante_usd)} de {usd(e.teto_usd)}.
              </p>
            )}
          </>
        )}
      </div>
    </section>
  );
}
