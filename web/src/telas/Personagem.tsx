// Tela "Personagem" (SPEC-004): bíblia → rostos → rosto-mestre → ficha → aprovar.
// Tudo o que antes só existia pela linha de comando. As imagens ficam num "palco" escuro
// (a mesa de luz da sala de montagem), cada uma com a régua de semelhança contra o mestre.

import { useEffect, useRef, useState, type FormEvent, type ReactNode } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import {
  api,
  ErroApi,
  type Biblia,
  type Estimativa,
  type ItemCatalogo,
  type Personagem,
  type Tarefa,
  type Tentativa,
  type Trabalho,
  type Veredito,
} from "../api";
import EscolhaModelo, { opcoesDe, utilizavel } from "../EscolhaModelo";
import { data, usd } from "../texto";
import { Aviso, Carregando, Erro, EstadoSelo, mensagem, useCarregar } from "../ui";
import { PainelCusto } from "./NovoTrabalho";

// ------------------------------------------------------------------ papéis e rótulos

const ORDEM_PAPEIS = ["mestre", "frente", "tres_quartos_esq", "tres_quartos_dir", "perfil", "meio_corpo", "corpo_inteiro", "maos"];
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

export function rotuloPapel(papel: string): string {
  if (papel.startsWith("expressao:")) return `Expressão: ${papel.slice(10)}`;
  if (papel.startsWith("roupa:")) return `Roupa: ${papel.slice(6)}`;
  return ROTULO_PAPEL[papel] ?? papel;
}

/** Papel a partir da chave da etapa ("perfil/gerar", "expressao-sorriso/gerar"). */
function papelDaChave(chave: string): string {
  const pedaco = chave.split("/")[0] ?? chave;
  for (const prefixo of ["expressao", "roupa"]) {
    if (pedaco.startsWith(`${prefixo}-`)) return `${prefixo}:${pedaco.slice(prefixo.length + 1)}`;
  }
  return pedaco;
}

function posicao(papel: string): number {
  const i = ORDEM_PAPEIS.indexOf(papel);
  return i === -1 ? ORDEM_PAPEIS.length : i;
}

const hoje = () => new Date().toISOString().slice(0, 10);

/** Selo honesto da origem de uma imagem: IA, Simulação ou Arquivo enviado. */
export function SeloOrigem({ evidencia }: { evidencia?: string | null }) {
  if (evidencia === "simulado")
    return (
      <span className="rounded bg-ev-simulado px-1.5 py-0.5 text-[0.72rem] font-bold text-white" title="Teste sem IA: não é um rosto de verdade">
        ⚠ Simulação
      </span>
    );
  if (evidencia === "externo")
    return (
      <span className="rounded bg-ev-externo px-1.5 py-0.5 text-[0.72rem] font-bold text-white" title="Feito fora da fábrica e enviado pronto">
        Arquivo enviado
      </span>
    );
  if (evidencia === "generativo")
    return (
      <span className="rounded bg-ev-generativo px-1.5 py-0.5 text-[0.72rem] font-bold text-white" title="Gerado por um modelo de IA de verdade">
        IA
      </span>
    );
  return null;
}

// ------------------------------------------------------------------ carga da tela

interface Dados {
  c: Personagem;
  rostos: Trabalho | null;
  ficha: Trabalho | null;
}

async function carregar(id: string): Promise<Dados> {
  const c = await api.personagem(id);
  const r = c.trabalhos?.find((t) => t.receita === "rostos");
  const f = c.trabalhos?.find((t) => t.receita === "ficha");
  const [rostos, ficha] = await Promise.all([r ? api.trabalho(r.id) : null, f ? api.trabalho(f.id) : null]);
  return { c, rostos, ficha };
}

function andando(t: Trabalho | null): boolean {
  return !!t && (t.estado === "rodando" || t.estado === "pendente" || t.na_fila);
}

export default function PersonagemTela() {
  const { slug = "", id = "" } = useParams();
  const carga = useCarregar(() => carregar(id), [id]);
  const catalogo = useCarregar(() => api.catalogo(), []);
  const { recarregar } = carga;

  // Acompanha o andamento enquanto algum trabalho está na fila ou rodando.
  const ativo = andando(carga.dados?.rostos ?? null) || andando(carga.dados?.ficha ?? null);
  useEffect(() => {
    if (!ativo) return;
    const t = window.setTimeout(() => void recarregar(), 2500);
    return () => window.clearTimeout(t);
  }, [ativo, carga.dados, recarregar]);

  if (carga.erro && !carga.dados) return <Erro>{carga.erro}</Erro>;
  if (!carga.dados) return <Carregando />;
  const { c, rostos, ficha } = carga.dados;
  const biblia = c.ficha ?? {};
  const mestre = c.imagens.find((i) => i.papel === "mestre");
  const legado = !mestre && c.imagens.some((i) => i.papel === "frente");
  const bibliaOk = !!biblia.aparencia && !!biblia.nunca_muda?.length && typeof biblia.idade_aparente === "number";
  const recarregarTudo = async () => {
    await recarregar();
  };

  return (
    <div className="space-y-5">
      <div>
        <Link to={`/projeto/${slug}/personagens`} className="text-sm text-muted hover:text-accent">
          ‹ Personagens
        </Link>
        <div className="flex flex-wrap items-center gap-3">
          <h1 className="text-2xl font-semibold">{c.nome}</h1>
          {mestre && <SeloOrigem evidencia={mestre.evidencia} />}
          {biblia.ficha_aprovada && (
            <span className="rounded-full bg-emerald-50 px-2.5 py-0.5 text-[0.8rem] font-semibold text-emerald-900 ring-1 ring-inset ring-emerald-300">
              Ficha aprovada em {data(biblia.ficha_aprovada.data)}
            </span>
          )}
        </div>
        <p className="text-sm text-muted">
          A mesma pessoa em todos os vídeos: você descreve, escolhe um rosto, e a fábrica faz a ficha com ela de lado, de
          3/4 e de corpo inteiro.
        </p>
      </div>

      {legado && (
        <Aviso>
          Personagem antiga, criada a partir de uma foto. A foto de frente vale como rosto-mestre; a ficha gerada só existe
          para personagens criadas pela fábrica.
        </Aviso>
      )}

      <Passo n={1} titulo="Bíblia" feito={bibliaOk}>
        <SecaoBiblia c={c} onSalvo={recarregarTudo} />
      </Passo>

      {!legado && (
        <Passo n={2} titulo="Rosto-mestre" feito={!!mestre} bloqueado={!bibliaOk ? "Complete a bíblia primeiro." : undefined}>
          {mestre ? (
            <MestreEscolhido url={mestre.url} nome={c.nome} meta={mestre.meta} evidencia={mestre.evidencia} />
          ) : (
            <SecaoRostos c={c} trabalho={rostos} catalogo={catalogo.dados ?? []} onMudou={recarregarTudo} />
          )}
        </Passo>
      )}

      {!legado && (
        <Passo
          n={3}
          titulo="Ficha"
          feito={!!biblia.ficha_aprovada && biblia.ficha_aprovada.trabalho === ficha?.id}
          bloqueado={!mestre ? "Escolha o rosto-mestre primeiro." : undefined}
        >
          {mestre && <SecaoFicha c={c} trabalho={ficha} catalogo={catalogo.dados ?? []} onMudou={recarregarTudo} />}
        </Passo>
      )}

      <Aviso>
        Avatar de IA em anúncio precisa ser identificado como tal (regra do CONAR; texto ainda não conferido na fonte). Isto
        não é parecer jurídico.
      </Aviso>
    </div>
  );
}

function Passo({
  n,
  titulo,
  feito,
  bloqueado,
  children,
}: {
  n: number;
  titulo: string;
  feito: boolean;
  bloqueado?: string;
  children: ReactNode;
}) {
  const id = `passo-${n}`;
  return (
    <section aria-labelledby={id} className={`panel p-4 ${bloqueado ? "opacity-70" : ""}`}>
      <div className="mb-3 flex items-center gap-3">
        <span
          aria-hidden="true"
          className={`grid h-7 w-7 shrink-0 place-items-center rounded-full font-display text-[0.95rem] font-semibold ${
            feito ? "bg-ev-generativo text-white" : "bg-accent-soft text-accent-strong"
          }`}
        >
          {feito ? "✓" : n}
        </span>
        <h2 id={id} className="text-lg font-semibold">
          {titulo}
          {feito && <span className="sr-only"> (feito)</span>}
        </h2>
      </div>
      {bloqueado ? <p className="text-sm text-muted">{bloqueado}</p> : children}
    </section>
  );
}

// ------------------------------------------------------------------ bíblia

function linhas(texto: string): string[] {
  return texto
    .split("\n")
    .map((l) => l.trim())
    .filter(Boolean);
}

/** Formulário da bíblia. Os erros da API aparecem embaixo do campo certo. */
export function FormBiblia({
  inicial,
  nome,
  rotuloBotao,
  onEnviar,
  onCancelar,
}: {
  inicial: Biblia;
  /** Se informado, mostra o campo Nome (criação). */
  nome?: { valor: string; onMudar: (v: string) => void };
  rotuloBotao: string;
  onEnviar: (b: Biblia) => Promise<void>;
  onCancelar?: () => void;
}) {
  const [aparencia, setAparencia] = useState(inicial.aparencia ?? "");
  const [idade, setIdade] = useState(inicial.idade_aparente != null ? String(inicial.idade_aparente) : "");
  const [profissao, setProfissao] = useState(inicial.profissao_declarada ?? "");
  const [nunca, setNunca] = useState((inicial.nunca_muda ?? []).join("\n"));
  const [pode, setPode] = useState((inicial.pode_mudar ?? []).join("\n"));
  const [naoReal, setNaoReal] = useState(!!inicial.nao_e_pessoa_real?.declarado);
  const [erros, setErros] = useState<Record<string, string>>({});
  const [erro, setErro] = useState<string | null>(null);
  const [enviando, setEnviando] = useState(false);

  async function enviar(e: FormEvent) {
    e.preventDefault();
    setEnviando(true);
    setErro(null);
    setErros({});
    const b: Biblia = { ...inicial, aparencia: aparencia.trim(), nunca_muda: linhas(nunca), pode_mudar: linhas(pode) };
    const n = Number(idade.replace(",", "."));
    if (idade.trim() && Number.isFinite(n)) b.idade_aparente = n;
    else delete b.idade_aparente;
    if (profissao.trim()) b.profissao_declarada = profissao.trim();
    else delete b.profissao_declarada;
    if (naoReal) b.nao_e_pessoa_real = inicial.nao_e_pessoa_real?.declarado ? inicial.nao_e_pessoa_real : { declarado: true, data: hoje() };
    else delete b.nao_e_pessoa_real;
    try {
      await onEnviar(b);
    } catch (err) {
      if (err instanceof ErroApi && Object.keys(err.campos).length) {
        setErros(err.campos);
        setErro("Confira os campos marcados.");
      } else setErro(mensagem(err));
    } finally {
      setEnviando(false);
    }
  }

  const campoErro = (campo: string) =>
    erros[campo] ? (
      <p id={`erro-${campo}`} className="mt-1 text-[0.82rem] font-semibold text-red-800">
        {erros[campo]}
      </p>
    ) : null;
  const descr = (campo: string, ajuda: string) => (erros[campo] ? `erro-${campo} ${ajuda}` : ajuda);
  const borda = (campo: string) => (erros[campo] ? "input border-red-500" : "input");

  return (
    <form onSubmit={enviar} className="space-y-4" aria-label="Bíblia da personagem" noValidate>
      {nome && (
        <div>
          <label htmlFor="bib-nome" className="field-label">
            Nome
          </label>
          <input id="bib-nome" className={borda("nome")} value={nome.valor} onChange={(e) => nome.onMudar(e.target.value)} placeholder="Ex.: Lia" />
          {campoErro("nome")}
        </div>
      )}
      <div>
        <label htmlFor="bib-aparencia" className="field-label">
          Aparência
        </label>
        <textarea
          id="bib-aparencia"
          rows={3}
          className={borda("aparencia")}
          value={aparencia}
          onChange={(e) => setAparencia(e.target.value)}
          aria-invalid={!!erros.aparencia}
          aria-describedby={descr("aparencia", "ajuda-aparencia")}
          placeholder="Ex.: mulher brasileira de 28 anos, pele morena clara, cabelo castanho ondulado na altura dos ombros, olhos castanhos"
        />
        <p id="ajuda-aparencia" className="field-help">
          Um parágrafo sobre rosto, cabelo e corpo. Sem cenário e sem ação: este texto vai em todo pedido de imagem.
        </p>
        {campoErro("aparencia")}
      </div>
      <div className="grid gap-4 sm:grid-cols-[9rem_1fr]">
        <div>
          <label htmlFor="bib-idade" className="field-label">
            Idade aparente
          </label>
          <input
            id="bib-idade"
            inputMode="numeric"
            className={borda("idade_aparente")}
            value={idade}
            onChange={(e) => setIdade(e.target.value)}
            aria-invalid={!!erros.idade_aparente}
            aria-describedby={descr("idade_aparente", "ajuda-idade")}
          />
          <p id="ajuda-idade" className="field-help">
            21 ou mais.
          </p>
          {campoErro("idade_aparente")}
        </div>
        <div>
          <label htmlFor="bib-profissao" className="field-label">
            Profissão <span className="font-normal text-muted">(opcional)</span>
          </label>
          <input
            id="bib-profissao"
            className={borda("profissao_declarada")}
            value={profissao}
            onChange={(e) => setProfissao(e.target.value)}
            aria-invalid={!!erros.profissao_declarada}
            aria-describedby={descr("profissao_declarada", "ajuda-profissao")}
            placeholder="Ex.: criadora de conteúdo"
          />
          <p id="ajuda-profissao" className="field-help">
            Sem título de profissão regulamentada (Dr., Dra., CRM, OAB…): personagem de IA não pode se passar por médico ou
            advogado.
          </p>
          {campoErro("profissao_declarada")}
        </div>
      </div>
      <div className="grid gap-4 sm:grid-cols-2">
        <div>
          <label htmlFor="bib-nunca" className="field-label">
            O que nunca muda
          </label>
          <textarea
            id="bib-nunca"
            rows={3}
            className={borda("nunca_muda")}
            value={nunca}
            onChange={(e) => setNunca(e.target.value)}
            aria-invalid={!!erros.nunca_muda}
            aria-describedby={descr("nunca_muda", "ajuda-nunca")}
            placeholder={"olhos castanhos\npinta acima do lábio"}
          />
          <p id="ajuda-nunca" className="field-help">
            Um traço por linha: cor dos olhos, pintas, formato do rosto.
          </p>
          {campoErro("nunca_muda")}
        </div>
        <div>
          <label htmlFor="bib-pode" className="field-label">
            O que pode mudar <span className="font-normal text-muted">(opcional)</span>
          </label>
          <textarea
            id="bib-pode"
            rows={3}
            className={borda("pode_mudar")}
            value={pode}
            onChange={(e) => setPode(e.target.value)}
            aria-describedby="ajuda-pode"
            placeholder={"roupa\ncabelo preso ou solto"}
          />
          <p id="ajuda-pode" className="field-help">
            Um por linha.
          </p>
          {campoErro("pode_mudar")}
        </div>
      </div>
      <label className="flex items-start gap-2.5 rounded-md border border-line p-3 text-sm">
        <input type="checkbox" checked={naoReal} onChange={(e) => setNaoReal(e.target.checked)} className="mt-0.5 accent-[var(--color-accent)]" />
        <span>
          <span className="font-semibold">Declaro que esta personagem não é uma pessoa real</span> nem foi feita para
          parecer alguém de verdade (famoso ou não). Fica gravado com a data de hoje. Obrigatório para aprovar a ficha.
          {campoErro("nao_e_pessoa_real")}
        </span>
      </label>
      <Erro>{erro}</Erro>
      <div className="flex gap-2">
        <button type="submit" className="btn btn-primary" disabled={enviando || (nome ? !nome.valor.trim() : false)}>
          {enviando ? "Salvando…" : rotuloBotao}
        </button>
        {onCancelar && (
          <button type="button" className="btn btn-secondary" onClick={onCancelar}>
            Cancelar
          </button>
        )}
      </div>
    </form>
  );
}

function SecaoBiblia({ c, onSalvo }: { c: Personagem; onSalvo: () => Promise<void> }) {
  const b = c.ficha ?? {};
  const vazia = !b.aparencia;
  const [editando, setEditando] = useState(vazia);
  if (editando)
    return (
      <FormBiblia
        inicial={b}
        rotuloBotao="Salvar bíblia"
        onEnviar={async (nova) => {
          await api.salvarBiblia(c.id, nova);
          setEditando(false);
          await onSalvo();
        }}
        onCancelar={vazia ? undefined : () => setEditando(false)}
      />
    );
  return (
    <div className="space-y-2 text-sm">
      <p className="max-w-[72ch] leading-relaxed">{b.aparencia}</p>
      <dl className="grid gap-x-6 gap-y-1 sm:grid-cols-[auto_1fr]">
        <dt className="text-muted">Idade aparente</dt>
        <dd className="tabular">{b.idade_aparente}</dd>
        {b.profissao_declarada && (
          <>
            <dt className="text-muted">Profissão</dt>
            <dd>{b.profissao_declarada}</dd>
          </>
        )}
        <dt className="text-muted">Nunca muda</dt>
        <dd>{(b.nunca_muda ?? []).join(", ")}</dd>
        {!!b.pode_mudar?.length && (
          <>
            <dt className="text-muted">Pode mudar</dt>
            <dd>{b.pode_mudar.join(", ")}</dd>
          </>
        )}
        <dt className="text-muted">Não é pessoa real</dt>
        <dd>{b.nao_e_pessoa_real?.declarado ? `declarado em ${b.nao_e_pessoa_real.data}` : "ainda não declarado"}</dd>
        <dt className="text-muted">Busca reversa</dt>
        <dd>{b.busca_reversa?.feita ? `feita em ${b.busca_reversa.data}` : "ainda não feita"}</dd>
      </dl>
      <button type="button" className="btn btn-secondary btn-small" onClick={() => setEditando(true)}>
        Editar bíblia
      </button>
    </div>
  );
}

// ------------------------------------------------------------------ custo antes de gerar

function useEstimativa(chave: string, estimar: () => Promise<Estimativa>, ligado: boolean) {
  const [e, setE] = useState<Estimativa | null>(null);
  const [erro, setErro] = useState<string | null>(null);
  const [estimando, setEstimando] = useState(false);
  const geracao = useRef(0);
  const fn = useRef(estimar);
  fn.current = estimar;
  useEffect(() => {
    if (!ligado) return;
    const minha = ++geracao.current;
    setEstimando(true);
    const t = window.setTimeout(() => {
      fn.current()
        .then((r) => minha === geracao.current && (setE(r), setErro(null)))
        .catch((err) => minha === geracao.current && (setE(null), setErro(mensagem(err))))
        .finally(() => minha === geracao.current && setEstimando(false));
    }, 350);
    return () => window.clearTimeout(t);
  }, [chave, ligado]);
  return { e, erro, estimando };
}

/** Pré-seleção sem gastar sozinho: só um modelo grátis já pronto; pago tem de ser escolhido. */
function preSelecaoGratis(opcoes: ItemCatalogo[]): string {
  return opcoes.find((o) => utilizavel(o) && !o.pago && o.estado !== "bancada")?.id ?? "";
}

// ------------------------------------------------------------------ rostos e mestre

function SecaoRostos({
  c,
  trabalho,
  catalogo,
  onMudou,
}: {
  c: Personagem;
  trabalho: Trabalho | null;
  catalogo: ItemCatalogo[];
  onMudou: () => Promise<void>;
}) {
  const opcoes = opcoesDe(catalogo, "image.generate");
  const [quantidade, setQuantidade] = useState(4);
  const [provedor, setProvedor] = useState<string | null>(null);
  const escolhido = provedor ?? preSelecaoGratis(opcoes);
  const [erro, setErro] = useState<string | null>(null);
  const [enviando, setEnviando] = useState(false);
  const custo = useEstimativa(
    `${quantidade}|${escolhido}`,
    () => api.estimarRostos(c.id, { quantidade, provedor: escolhido }),
    !!escolhido,
  );
  const ocupado = andando(trabalho);

  async function gerar() {
    setEnviando(true);
    setErro(null);
    try {
      await api.gerarRostos(c.id, { quantidade, provedor: escolhido });
      await onMudou();
    } catch (err) {
      setErro(mensagem(err));
    } finally {
      setEnviando(false);
    }
  }

  return (
    <div className="space-y-4">
      {trabalho && <Candidatos c={c} trabalho={trabalho} onMudou={onMudou} />}
      <details open={!trabalho} className="rounded-md border border-line">
        <summary className="cursor-pointer px-3 py-2 font-semibold">{trabalho ? "Gerar outros rostos" : "Gerar rostos"}</summary>
        <div className="grid gap-4 border-t border-line p-3 lg:grid-cols-[1fr_19rem]">
          <div className="space-y-4">
            <fieldset>
              <legend className="field-label">Quantos rostos</legend>
              <div className="flex gap-1.5">
                {[2, 3, 4, 5, 6].map((n) => (
                  <label
                    key={n}
                    className={`grid h-9 w-11 cursor-pointer place-items-center rounded-md border font-display text-base tabular ${
                      quantidade === n ? "border-accent bg-accent text-white" : "border-line-strong hover:border-accent"
                    }`}
                  >
                    <input type="radio" name="qtd-rostos" value={n} checked={quantidade === n} onChange={() => setQuantidade(n)} className="sr-only" />
                    {n}
                  </label>
                ))}
              </div>
              <p className="field-help">Cada rosto nasce só da bíblia escrita, sem nenhuma foto de entrada.</p>
            </fieldset>
            <fieldset>
              <legend className="field-label">Modelo que desenha os rostos</legend>
              <EscolhaModelo nome="prov-rostos" opcoes={opcoes} valor={escolhido} onMudar={setProvedor} compacto />
            </fieldset>
          </div>
          <div className="space-y-3">
            {escolhido ? (
              <PainelCusto estimativa={custo.e} erro={custo.erro} estimando={custo.estimando} />
            ) : (
              <p className="rounded-md border border-dashed border-line-strong p-3 text-sm text-muted">
                Escolha o modelo para ver o custo antes de gerar.
              </p>
            )}
            <Erro>{erro}</Erro>
            <button
              type="button"
              className="btn btn-primary w-full py-2.5"
              disabled={!escolhido || enviando || ocupado || !!custo.erro || custo.estimando}
              onClick={() => void gerar()}
            >
              {enviando ? "Pedindo…" : ocupado ? "Gerando…" : `Gerar ${quantidade} rostos`}
            </button>
          </div>
        </div>
      </details>
    </div>
  );
}

function ultima(t: Tarefa): Tentativa | undefined {
  return t.tentativas[t.tentativas.length - 1];
}

function Candidatos({ c, trabalho, onMudou }: { c: Personagem; trabalho: Trabalho; onMudou: () => Promise<void> }) {
  const [erro, setErro] = useState<string | null>(null);
  const [escolhendo, setEscolhendo] = useState<string | null>(null);
  const tarefas = trabalho.tarefas.filter((t) => t.capacidade === "image.generate");

  async function escolher(t: Tarefa, simulado: boolean) {
    setEscolhendo(t.chave);
    setErro(null);
    try {
      await api.escolherMestre(c.id, trabalho.id, t.chave, simulado);
      await onMudou();
    } catch (err) {
      setErro(mensagem(err));
    } finally {
      setEscolhendo(null);
    }
  }

  return (
    <div className="space-y-2">
      <div className="flex flex-wrap items-center gap-3 text-sm">
        <span className="font-semibold">Candidatos</span>
        <EstadoSelo estado={trabalho.estado} naFila={trabalho.na_fila} />
        <span className="text-muted tabular">{usd(trabalho.resumo.cost_usd)} gastos</span>
        <Link to={`/trabalho/${trabalho.id}`} className="text-accent underline">
          ver o trabalho
        </Link>
      </div>
      {trabalho.erro && <Erro>{trabalho.erro}</Erro>}
      <p className="text-sm text-muted">
        Escolha com calma: o rosto-mestre <strong className="text-ink">nunca mais muda</strong>. Para outro rosto, crie
        outra personagem.
      </p>
      <ul className="grid grid-cols-2 gap-3 rounded-lg bg-stage p-3 sm:grid-cols-3 lg:grid-cols-6" aria-label="Rostos candidatos">
        {tarefas.map((t, i) => {
          const tent = ultima(t);
          const url = t.resultado.imagem ?? null;
          const simulado = tent?.evidencia === "simulado";
          return (
            <li key={t.chave} className="flex flex-col gap-2">
              <div className="relative aspect-[3/4] overflow-hidden rounded-md bg-stage-line">
                {url ? (
                  <img src={url} alt={`Rosto candidato ${i + 1}`} className="h-full w-full object-contain" />
                ) : (
                  <span className="grid h-full place-items-center text-[0.8rem] text-slate-300">
                    {t.estado === "falhou" ? "deu erro" : "desenhando…"}
                  </span>
                )}
                <span className="absolute left-1.5 top-1.5">
                  <SeloOrigem evidencia={url ? tent?.evidencia : null} />
                </span>
              </div>
              {url && (
                <button
                  type="button"
                  className="btn btn-secondary btn-small whitespace-normal"
                  disabled={!!escolhendo}
                  onClick={() => void escolher(t, simulado)}
                >
                  {escolhendo === t.chave ? "Gravando…" : simulado ? "Usar como rosto-mestre de teste" : "Usar este como rosto-mestre"}
                </button>
              )}
              {t.estado === "falhou" && tent?.erro && <p className="text-[0.75rem] text-red-200">{tent.erro}</p>}
            </li>
          );
        })}
      </ul>
      {tarefas.some((t) => ultima(t)?.evidencia === "simulado") && (
        <p className="text-[0.82rem] text-red-800">
          Estes rostos são simulação (retângulos de teste, sem IA). Um rosto-mestre de teste deixa a ficha inteira marcada
          como simulação.
        </p>
      )}
      <Erro>{erro}</Erro>
    </div>
  );
}

function MestreEscolhido({
  url,
  nome,
  meta,
  evidencia,
}: {
  url: string | null;
  nome: string;
  meta?: Record<string, unknown>;
  evidencia?: string | null;
}) {
  return (
    <div className="flex flex-wrap items-start gap-4">
      {url && <img src={url} alt={`Rosto-mestre de ${nome}`} className="h-44 w-32 rounded-md object-cover ring-2 ring-accent" />}
      <div className="space-y-1 text-sm">
        <SeloOrigem evidencia={evidencia} />
        <p>
          Escolhido{typeof meta?.data === "string" ? ` em ${data(meta.data)}` : ""}. É a régua de todas as notas de
          semelhança e não muda mais.
        </p>
        {typeof meta?.provedor === "string" && <p className="text-muted">Feito por {meta.provedor}.</p>}
      </div>
    </div>
  );
}

// ------------------------------------------------------------------ ficha

/** Régua de semelhança: a barra é a nota; o risco branco, o limiar do conferente. */
function Medidor({ v }: { v: Veredito | null | undefined }) {
  if (!v || v.nota == null) {
    return <p className="text-[0.78rem] text-amber-200">sem nota: revisar a olho</p>;
  }
  const nota = Math.max(0, Math.min(1, v.nota));
  const limiar = v.limiar ?? null;
  return (
    <div>
      <div className="flex items-baseline justify-between gap-2">
        <span className="font-display text-lg leading-none text-white tabular">{v.nota.toFixed(2)}</span>
        <span className={`text-[0.72rem] font-semibold ${v.aprovado ? "text-emerald-300" : "text-amber-300"}`}>
          {v.aprovado ? "parece a mesma pessoa" : "reprovada"}
        </span>
      </div>
      <div
        className="relative mt-1 h-1.5 rounded-full bg-stage-line"
        role="meter"
        aria-label="Semelhança com o rosto-mestre"
        aria-valuemin={0}
        aria-valuemax={1}
        aria-valuenow={v.nota}
      >
        <div className={`h-full rounded-full ${v.aprovado ? "bg-emerald-400" : "bg-amber-400"}`} style={{ width: `${nota * 100}%` }} />
        {limiar != null && (
          <span className="absolute -top-1 h-3.5 w-0.5 bg-white" style={{ left: `${limiar * 100}%` }} title={`limiar ${limiar.toFixed(2)}`} />
        )}
      </div>
    </div>
  );
}

const PAPEIS_PADRAO_EXTRA = "12 expressões, mãos e roupa assinatura";

function SecaoFicha({
  c,
  trabalho,
  catalogo,
  onMudou,
}: {
  c: Personagem;
  trabalho: Trabalho | null;
  catalogo: ItemCatalogo[];
  onMudou: () => Promise<void>;
}) {
  const opcoes = opcoesDe(catalogo, "image.edit_identity");
  const [tamanho, setTamanho] = useState<"minima" | "padrao">("minima");
  const [provedor, setProvedor] = useState<string | null>(null);
  const escolhido = provedor ?? preSelecaoGratis(opcoes);
  const [erro, setErro] = useState<string | null>(null);
  const [enviando, setEnviando] = useState(false);
  const custo = useEstimativa(`${tamanho}|${escolhido}`, () => api.estimarFicha(c.id, { tamanho, provedor: escolhido }), !!escolhido);
  const ocupado = andando(trabalho);
  const mestre = c.imagens.find((i) => i.papel === "mestre");
  const aprovadas = c.imagens.filter((i) => i.papel !== "mestre" && i.papel !== "frente");

  async function montar() {
    setEnviando(true);
    setErro(null);
    try {
      await api.gerarFicha(c.id, { tamanho, provedor: escolhido });
      await onMudou();
    } catch (err) {
      setErro(mensagem(err));
    } finally {
      setEnviando(false);
    }
  }

  return (
    <div className="space-y-4">
      {trabalho && <FichaDoTrabalho c={c} trabalho={trabalho} onMudou={onMudou} />}
      {!trabalho && aprovadas.length > 0 && mestre && (
        <MesaDeLuz rotulo="Ficha aprovada" mestreUrl={mestre.url} nome={c.nome}>
          {aprovadas
            .sort((a, b) => posicao(a.papel) - posicao(b.papel))
            .map((i) => (
              <ItemMesa
                key={i.id}
                papel={i.papel}
                url={i.url}
                nome={c.nome}
                evidencia={i.evidencia}
                veredito={
                  i.nota_semelhanca != null
                    ? { aprovado: i.estado !== "reprovada", nota: i.nota_semelhanca, limiar: (i.meta?.limiar as number) ?? null, motivo: "" }
                    : null
                }
              />
            ))}
        </MesaDeLuz>
      )}
      <details open={!trabalho} className="rounded-md border border-line">
        <summary className="cursor-pointer px-3 py-2 font-semibold">{trabalho ? "Montar outra ficha" : "Montar a ficha"}</summary>
        <div className="grid gap-4 border-t border-line p-3 lg:grid-cols-[1fr_19rem]">
          <div className="space-y-4">
            <fieldset>
              <legend className="field-label">Tamanho</legend>
              <div className="grid gap-2 sm:grid-cols-2">
                {(
                  [
                    ["minima", "Mínima", "5 imagens: 3/4 dos dois lados, perfil, meio corpo e corpo inteiro."],
                    ["padrao", "Padrão", `20 imagens: a mínima + ${PAPEIS_PADRAO_EXTRA}.`],
                  ] as const
                ).map(([valor, titulo, texto]) => (
                  <label
                    key={valor}
                    className={`cursor-pointer rounded-md border p-2.5 text-sm ${tamanho === valor ? "border-accent bg-accent-soft/60" : "border-line hover:border-line-strong"}`}
                  >
                    <input type="radio" name="tamanho-ficha" value={valor} checked={tamanho === valor} onChange={() => setTamanho(valor)} className="sr-only" />
                    <span className="block font-semibold">{titulo}</span>
                    <span className="text-muted">{texto}</span>
                  </label>
                ))}
              </div>
              <p className="field-help">
                Cada imagem com rosto recebe uma nota de semelhança contra o rosto-mestre (medida nesta máquina, de graça) e é
                refeita sozinha até 3 vezes se não parecer a mesma pessoa.
              </p>
            </fieldset>
            <fieldset>
              <legend className="field-label">Modelo que faz as variações</legend>
              <EscolhaModelo nome="prov-ficha" opcoes={opcoes} valor={escolhido} onMudar={setProvedor} compacto />
            </fieldset>
          </div>
          <div className="space-y-3">
            {escolhido ? (
              <>
                <PainelCusto estimativa={custo.e} erro={custo.erro} estimando={custo.estimando} />
                {custo.e && custo.e.total_usd > 0 && custo.e.minimo_usd != null && (
                  <p className="text-[0.82rem] text-muted tabular">
                    “Até” conta todas as imagens refeitas 3 vezes. Se nenhuma for refeita: {usd(custo.e.minimo_usd)}.
                  </p>
                )}
              </>
            ) : (
              <p className="rounded-md border border-dashed border-line-strong p-3 text-sm text-muted">
                Escolha o modelo para ver o custo antes de montar.
              </p>
            )}
            <Erro>{erro}</Erro>
            <button
              type="button"
              className="btn btn-primary w-full py-2.5"
              disabled={!escolhido || enviando || ocupado || !!custo.erro || custo.estimando}
              onClick={() => void montar()}
            >
              {enviando ? "Pedindo…" : ocupado ? "Montando…" : "Montar a ficha"}
            </button>
          </div>
        </div>
      </details>
    </div>
  );
}

function MesaDeLuz({
  rotulo,
  mestreUrl,
  nome,
  topo,
  children,
}: {
  rotulo: string;
  mestreUrl: string | null;
  nome: string;
  topo?: ReactNode;
  children: ReactNode;
}) {
  return (
    <div className="overflow-hidden rounded-lg bg-stage text-slate-200">
      <div className="flex flex-wrap items-center gap-3 border-b border-stage-line px-3 py-2 text-sm">
        <span className="font-display text-base font-semibold text-white">{rotulo}</span>
        {topo}
      </div>
      <ul className="grid grid-cols-2 gap-3 p-3 sm:grid-cols-3 lg:grid-cols-6" aria-label={rotulo}>
        <li className="flex flex-col gap-2">
          <div className="aspect-[9/16] overflow-hidden rounded-md ring-2 ring-accent">
            {mestreUrl && <img src={mestreUrl} alt={`${nome}, rosto-mestre`} className="h-full w-full object-contain" />}
          </div>
          <div>
            <p className="text-[0.85rem] font-semibold text-white">Rosto-mestre</p>
            <p className="text-[0.75rem] text-slate-400">a régua: as notas são contra ele</p>
          </div>
        </li>
        {children}
      </ul>
    </div>
  );
}

function ItemMesa({
  papel,
  url,
  nome,
  evidencia,
  veredito,
  detalhe,
  acoes,
  estado,
}: {
  papel: string;
  url: string | null;
  nome: string;
  evidencia?: string | null;
  veredito: Veredito | null | undefined;
  detalhe?: ReactNode;
  acoes?: ReactNode;
  estado?: string;
}) {
  return (
    <li className="flex flex-col gap-2">
      <div className="relative aspect-[9/16] overflow-hidden rounded-md bg-stage-line">
        {url ? (
          <img src={url} alt={`${nome}, ${rotuloPapel(papel)}`} className="h-full w-full object-contain" />
        ) : (
          <span className="grid h-full place-items-center px-2 text-center text-[0.8rem] text-slate-400">
            {estado === "falhou" ? "deu erro" : estado === "rodando" ? "desenhando…" : "na fila"}
          </span>
        )}
        <span className="absolute left-1.5 top-1.5">
          <SeloOrigem evidencia={url ? evidencia : null} />
        </span>
      </div>
      <div className="space-y-1">
        <p className="text-[0.85rem] font-semibold text-white">{rotuloPapel(papel)}</p>
        {url && <Medidor v={veredito} />}
        {detalhe}
      </div>
      {acoes}
    </li>
  );
}

function FichaDoTrabalho({ c, trabalho, onMudou }: { c: Personagem; trabalho: Trabalho; onMudou: () => Promise<void> }) {
  const [erro, setErro] = useState<string | null>(null);
  const [fazendo, setFazendo] = useState<string | null>(null);
  const ocupado = andando(trabalho) || !!fazendo;
  const mestre = c.imagens.find((i) => i.papel === "mestre");
  const geradas = trabalho.tarefas
    .filter((t) => t.capacidade === "image.edit_identity")
    .sort((a, b) => posicao(papelDaChave(a.chave)) - posicao(papelDaChave(b.chave)));
  const biblia = c.ficha ?? {};
  const aprovadaAqui = biblia.ficha_aprovada?.trabalho === trabalho.id;

  async function agir(chave: string, acao: () => Promise<unknown>) {
    setFazendo(chave);
    setErro(null);
    try {
      await acao();
      await onMudou();
    } catch (err) {
      setErro(mensagem(err));
    } finally {
      setFazendo(null);
    }
  }

  return (
    <div className="space-y-3">
      <MesaDeLuz
        rotulo={aprovadaAqui ? "Ficha aprovada" : "Ficha montada"}
        mestreUrl={mestre?.url ?? null}
        nome={c.nome}
        topo={
          <>
            <EstadoSelo estado={trabalho.estado} naFila={trabalho.na_fila} />
            <span className="text-slate-400 tabular">{usd(trabalho.resumo.cost_usd)} gastos</span>
            <Link to={`/trabalho/${trabalho.id}`} className="text-slate-200 underline">
              ver o trabalho
            </Link>
          </>
        }
      >
        {geradas.map((t) => {
          const conf = trabalho.tarefas.find((x) => x.confere === t.chave);
          return (
            <ItemFicha
              key={t.chave}
              t={t}
              conf={conf}
              nome={c.nome}
              ocupado={ocupado}
              fazendo={fazendo}
              onAgir={agir}
              jobId={trabalho.id}
            />
          );
        })}
      </MesaDeLuz>
      {trabalho.erro && <Erro>{trabalho.erro}</Erro>}
      <Erro>{erro}</Erro>
      {trabalho.estado === "concluido" && !aprovadaAqui && <AprovarFicha c={c} trabalho={trabalho} onMudou={onMudou} />}
    </div>
  );
}

function ItemFicha({
  t,
  conf,
  nome,
  ocupado,
  fazendo,
  onAgir,
  jobId,
}: {
  t: Tarefa;
  conf: Tarefa | undefined;
  nome: string;
  ocupado: boolean;
  fazendo: string | null;
  onAgir: (chave: string, acao: () => Promise<unknown>) => Promise<void>;
  jobId: string;
}) {
  const [nota, setNota] = useState("");
  const [pedindo, setPedindo] = useState(false);
  const papel = papelDaChave(t.chave);
  const escolhida = t.escolhida != null ? t.tentativas.find((a) => a.numero === t.escolhida) : undefined;
  const tent = escolhida ?? [...t.tentativas].reverse().find((a) => a.saidas.imagem) ?? ultima(t);
  const url = t.resultado.imagem ?? tent?.saidas.imagem ?? null;
  const veredito = tent?.veredito ?? (conf ? ultima(conf)?.veredito : null);
  const reprovada = !!conf?.reprovada_pelo_conferente;
  const revisarOlho = t.aguardando_aprovacao;
  const max = conf?.max_tentativas ?? 3;
  const comImagem = t.tentativas.filter((a) => a.saidas.imagem);

  const detalhe = (
    <p className="text-[0.75rem] text-slate-400">
      tentativa {tent?.numero ?? "–"} de {max}
      {t.escolhida != null && " · escolhida por você"}
    </p>
  );

  const acoes = (
    <div className="space-y-1.5">
      {reprovada && (
        <div className="space-y-1.5 rounded-md border border-amber-400/40 bg-amber-400/10 p-2 text-[0.78rem]">
          <p className="font-semibold text-amber-200">Reprovada {comImagem.length} vezes pelo conferente.</p>
          <ul className="space-y-1">
            {comImagem.map((a) => (
              <li key={a.id} className="flex items-center justify-between gap-2">
                <a href={a.saidas.imagem ?? "#"} target="_blank" rel="noreferrer" className="underline">
                  tentativa {a.numero}: {a.veredito?.nota != null ? a.veredito.nota.toFixed(2) : "sem nota"}
                </a>
                <button
                  type="button"
                  className="rounded bg-white/10 px-1.5 py-0.5 font-semibold hover:bg-white/20 disabled:opacity-50"
                  disabled={ocupado}
                  onClick={() => void onAgir(t.chave, () => api.aprovarMelhor(jobId, conf!.chave, a.numero))}
                >
                  Usar esta
                </button>
              </li>
            ))}
          </ul>
          <button
            type="button"
            className="btn btn-approve btn-small w-full whitespace-normal"
            disabled={ocupado}
            onClick={() => void onAgir(t.chave, () => api.aprovarMelhor(jobId, conf!.chave))}
          >
            Aprovar a melhor mesmo assim
          </button>
          <div className="flex gap-1.5">
            <button type="button" className="btn btn-secondary btn-small flex-1" disabled={ocupado} onClick={() => setPedindo(true)}>
              Pedir correção
            </button>
            <button
              type="button"
              className="btn btn-secondary btn-small flex-1"
              disabled={ocupado}
              onClick={() => void onAgir(t.chave, () => api.desistir(jobId, conf!.chave))}
            >
              Desistir
            </button>
          </div>
        </div>
      )}
      {revisarOlho && (
        <button
          type="button"
          className="btn btn-approve btn-small w-full"
          disabled={ocupado}
          onClick={() => void onAgir(t.chave, () => api.aprovar(jobId, t.chave))}
        >
          Aprovar esta imagem
        </button>
      )}
      {pedindo ? (
        <form
          className="space-y-1.5"
          onSubmit={(e) => {
            e.preventDefault();
            void onAgir(t.chave, () => api.refazer(jobId, t.chave, nota.trim())).then(() => {
              setPedindo(false);
              setNota("");
            });
          }}
        >
          <label htmlFor={`nota-${t.chave}`} className="text-[0.78rem] font-semibold text-white">
            O que corrigir <span className="font-normal text-slate-400">(opcional)</span>
          </label>
          <input
            id={`nota-${t.chave}`}
            className="input py-1 text-[0.85rem]"
            value={nota}
            onChange={(e) => setNota(e.target.value)}
            placeholder="Ex.: o nariz ficou mais fino"
          />
          <div className="flex gap-1.5">
            <button type="submit" className="btn btn-primary btn-small flex-1" disabled={ocupado}>
              {fazendo === t.chave ? "Pedindo…" : "Refazer"}
            </button>
            <button type="button" className="btn btn-secondary btn-small" onClick={() => setPedindo(false)}>
              Cancelar
            </button>
          </div>
        </form>
      ) : (
        !reprovada &&
        url && (
          <button type="button" className="btn btn-secondary btn-small w-full" disabled={ocupado} onClick={() => setPedindo(true)}>
            Refazer
          </button>
        )
      )}
    </div>
  );

  return (
    <ItemMesa
      papel={papel}
      url={url}
      nome={nome}
      evidencia={tent?.evidencia}
      veredito={revisarOlho ? null : veredito}
      detalhe={detalhe}
      acoes={acoes}
      estado={t.estado}
    />
  );
}

function AprovarFicha({ c, trabalho, onMudou }: { c: Personagem; trabalho: Trabalho; onMudou: () => Promise<void> }) {
  const b = c.ficha ?? {};
  const [naoReal, setNaoReal] = useState(!!b.nao_e_pessoa_real?.declarado);
  const [busca, setBusca] = useState(!!b.busca_reversa?.feita);
  const [erro, setErro] = useState<string | null>(null);
  const [enviando, setEnviando] = useState(false);
  const simulada = trabalho.resumo.evidencia === "simulado";

  async function aprovar() {
    setEnviando(true);
    setErro(null);
    try {
      const faltaGravar = !b.nao_e_pessoa_real?.declarado || !b.busca_reversa?.feita;
      if (faltaGravar) {
        await api.salvarBiblia(c.id, {
          ...b,
          nao_e_pessoa_real: b.nao_e_pessoa_real?.declarado ? b.nao_e_pessoa_real : { declarado: true, data: hoje() },
          busca_reversa: b.busca_reversa?.feita ? b.busca_reversa : { feita: true, data: hoje() },
        });
      }
      await api.aprovarFicha(c.id, trabalho.id);
      await onMudou();
    } catch (err) {
      setErro(mensagem(err));
    } finally {
      setEnviando(false);
    }
  }

  return (
    <div className="space-y-3 rounded-md border border-line p-3">
      <h3 className="text-base font-semibold">Aprovar a ficha</h3>
      <p className="max-w-[72ch] text-sm text-muted">
        Olhe cada imagem ao lado do rosto-mestre. Aprovando, elas entram na personagem e passam a ser usadas nos vídeos: a
        fábrica escolhe, em cada tomada, a imagem que combina com o enquadramento.
        {simulada && <strong className="text-red-800"> Esta ficha é simulação: serve só para testar o caminho.</strong>}
      </p>
      <label className="flex items-start gap-2.5 text-sm">
        <input type="checkbox" checked={naoReal} onChange={(e) => setNaoReal(e.target.checked)} className="mt-0.5 accent-[var(--color-accent)]" />
        <span>Declaro que a personagem não é uma pessoa real nem foi feita para parecer alguém de verdade.</span>
      </label>
      <label className="flex items-start gap-2.5 text-sm">
        <input type="checkbox" checked={busca} onChange={(e) => setBusca(e.target.checked)} className="mt-0.5 accent-[var(--color-accent)]" />
        <span>
          Fiz a busca reversa do rosto-mestre e não achei ninguém parecido. Para fazer: baixe a imagem do rosto-mestre e
          envie em{" "}
          <a className="text-accent underline" href="https://lens.google.com/" target="_blank" rel="noreferrer">
            Google Lens
          </a>{" "}
          e em{" "}
          <a className="text-accent underline" href="https://tineye.com/" target="_blank" rel="noreferrer">
            TinEye
          </a>
          .
        </span>
      </label>
      <Erro>{erro}</Erro>
      <button type="button" className="btn btn-approve" disabled={!naoReal || !busca || enviando} onClick={() => void aprovar()}>
        {enviando ? "Aprovando…" : "Aprovar ficha"}
      </button>
    </div>
  );
}

// ------------------------------------------------------------------ criar do zero

export function NovaPersonagemTela() {
  const { slug = "" } = useParams();
  const navegar = useNavigate();
  const [nome, setNome] = useState("");
  return (
    <div className="max-w-3xl space-y-4">
      <div>
        <Link to={`/projeto/${slug}/personagens`} className="text-sm text-muted hover:text-accent">
          ‹ Personagens
        </Link>
        <h1 className="text-2xl font-semibold">Personagem nova</h1>
        <p className="text-sm text-muted">
          Sem foto: ela nasce desta descrição. Depois a fábrica desenha alguns rostos e você escolhe um.
        </p>
      </div>
      <div className="panel p-4">
        <FormBiblia
          inicial={{}}
          nome={{ valor: nome, onMudar: setNome }}
          rotuloBotao="Criar personagem"
          onEnviar={async (b) => {
            const c = await api.criarPersonagemComBiblia(slug, nome.trim(), b);
            navegar(`/projeto/${slug}/personagens/${c.id}`);
          }}
        />
      </div>
    </div>
  );
}
