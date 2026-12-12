// Partes novas da tela do trabalho: o portão da copy (3 variações, editar e aprovar), as
// finalistas do laço de qualidade de imagem e as publicações do vídeo nas redes.
import { useEffect, useState, type FormEvent } from "react";
import { api, type Conta, type CopyLoja, type Publicacao, type Tarefa, type Trabalho, type VariacaoCopy } from "./api";
import { nomeRede } from "./estrategia";
import { CartaoVariacao } from "./loja";
import { data } from "./texto";
import { Erro, EvidenciaSelo, mensagem, useCarregar } from "./ui";

// ------------------------------------------------------------------ copy

export function ehTarefaCopy(x: Tarefa): boolean {
  return x.capacidade === "text.copy";
}

/** Quais variações entram no vídeo deste trabalho (1 vídeo = a escolhida; N vídeos = as N primeiras). */
function variacoesEmUso(t: Trabalho): Set<number> {
  const n = Number(t.params.variacoes ?? 1) || 1;
  if (n > 1) return new Set(Array.from({ length: n }, (_, i) => i + 1));
  return new Set([Number(t.params.variacao ?? 1) || 1]);
}

export function PortaoCopy({
  t,
  tarefa,
  ocupado,
  onAprovar,
  onCorrigir,
  onTrabalho,
}: {
  t: Trabalho;
  tarefa: Tarefa;
  ocupado: boolean;
  onAprovar: () => void;
  onCorrigir: (nota: string) => void;
  onTrabalho: (novo: Trabalho) => void;
}) {
  const pronta = !!tarefa.resultado.copy || tarefa.estado === "concluido" || tarefa.aguardando_aprovacao;
  const versao = tarefa.tentativas.length;
  const copy = useCarregar(() => (pronta ? api.verCopy(t.id) : Promise.resolve(null as CopyLoja | null)), [t.id, pronta, versao]);
  const [editando, setEditando] = useState(false);
  const [rascunho, setRascunho] = useState<VariacaoCopy[]>([]);
  const [erro, setErro] = useState<string | null>(null);
  const [salvando, setSalvando] = useState(false);
  const [nota, setNota] = useState("");
  const emUso = variacoesEmUso(t);
  const esperando = tarefa.aguardando_aprovacao;

  if (!pronta) {
    return tarefa.estado === "rodando" ? <p className="panel px-4 py-3 text-sm text-muted">Escrevendo a copy…</p> : null;
  }

  async function salvar() {
    setSalvando(true);
    setErro(null);
    try {
      onTrabalho(await api.editarCopy(t.id, rascunho));
      setEditando(false);
    } catch (e) {
      setErro(mensagem(e));
    } finally {
      setSalvando(false);
    }
  }

  const variacoes = editando ? rascunho : (copy.dados?.variacoes ?? []);
  const grade = (
    <div className="grid gap-3 xl:grid-cols-3">
      {variacoes.map((v, i) => (
        <CartaoVariacao
          key={i}
          v={v}
          n={i + 1}
          editando={editando}
          emUso={emUso.has(i + 1)}
          onMudar={(nova) => setRascunho((r) => r.map((x, j) => (j === i ? nova : x)))}
        />
      ))}
    </div>
  );

  if (!esperando) {
    return (
      <details className="panel">
        <summary className="cursor-pointer px-4 py-3">
          <span className="font-display text-lg font-semibold">Copy</span>{" "}
          <span className="text-sm text-muted">({tarefa.aprovada ? "aprovada" : "pronta"}, {variacoes.length} variações)</span>
        </summary>
        <div className="border-t border-line p-4">{grade}</div>
      </details>
    );
  }

  return (
    <section aria-labelledby="tit-copy" className="space-y-3 rounded-[14px] border-2 border-violet-400/40 bg-violet-400/[0.07] p-4">
      <div className="flex flex-wrap items-baseline justify-between gap-2">
        <h2 id="tit-copy" className="text-xl font-semibold text-violet-100">
          Copy: leia antes de aprovar
        </h2>
        <span className="text-[0.82rem] text-violet-200">
          {emUso.size > 1 ? `as ${emUso.size} variações viram ${emUso.size} vídeos` : `a variação ${[...emUso][0]} vai no vídeo`}
        </span>
      </div>
      <p className="text-sm text-violet-100">
        Nada é montado até você aprovar. Pode trocar qualquer palavra: a fábrica confere as regras (sem promessa enganosa, sem
        número que a oferta não tem) e refaz só o que depende da copy.
      </p>
      <Erro onFechar={() => setErro(null)}>{erro ?? copy.erro}</Erro>
      {grade}
      <div className="flex flex-wrap items-end gap-2 border-t border-violet-400/25 pt-3">
        {!editando ? (
          <>
            <button type="button" className="btn btn-approve" disabled={ocupado} onClick={onAprovar}>
              Aprovar a copy
            </button>
            <button
              type="button"
              className="btn btn-secondary"
              disabled={ocupado || !copy.dados}
              onClick={() => {
                setRascunho(structuredClone(copy.dados?.variacoes ?? []));
                setEditando(true);
              }}
            >
              Editar o texto
            </button>
            <label className="flex min-w-[14rem] flex-1 flex-col text-sm">
              <span className="field-label">Ou peça para reescrever</span>
              <input className="input" value={nota} onChange={(e) => setNota(e.target.value)} placeholder="ex.: gancho mais curto, falar do preço antes" />
            </label>
            <button
              type="button"
              className="btn btn-secondary"
              disabled={ocupado || !nota.trim()}
              onClick={() => {
                onCorrigir(nota.trim());
                setNota("");
              }}
            >
              Reescrever
            </button>
          </>
        ) : (
          <>
            <button type="button" className="btn btn-primary" disabled={salvando} onClick={() => void salvar()}>
              {salvando ? "Conferindo…" : "Salvar minha versão"}
            </button>
            <button type="button" className="btn btn-secondary" disabled={salvando} onClick={() => setEditando(false)}>
              Cancelar
            </button>
            <span className="text-[0.8rem] text-muted">Depois de salvar, a copy volta para você aprovar.</span>
          </>
        )}
      </div>
    </section>
  );
}

// ------------------------------------------------------------------ finalistas da imagem

interface Candidata {
  candidata: string;
  arquivo?: string;
  juiz?: { nota?: number | null; aprovado?: boolean | null; motivo?: string | null; defeitos?: string[] | null } | null;
  reprovada_na_medida_local?: string[];
}

interface RelatorioLaco {
  nivel?: string;
  situacao?: string;
  atingiu?: boolean;
  finalistas?: string[];
  gasto_usd?: number;
  teto_usd?: number;
  rodadas_feitas?: number;
  candidatas?: Candidata[];
}

/** Tarefas cuja tentativa valendo trouxe finalistas (laço de qualidade máxima). */
export function tarefasComFinalistas(tarefas: Tarefa[]): Tarefa[] {
  return tarefas.filter((x) => {
    const a = x.tentativas.find((y) => y.numero === x.escolhida) ?? [...x.tentativas].reverse().find((y) => y.estado === "concluido");
    return !!a?.saidas.finalista_2;
  });
}

export function Finalistas({ tarefa, rotulo }: { tarefa: Tarefa; rotulo: string }) {
  const a =
    tarefa.tentativas.find((y) => y.numero === tarefa.escolhida) ??
    [...tarefa.tentativas].reverse().find((y) => y.estado === "concluido");
  const [rel, setRel] = useState<RelatorioLaco | null>(null);
  const url = a?.saidas.relatorio ?? null;
  useEffect(() => {
    if (!url) return;
    let vivo = true;
    fetch(url)
      .then((r) => (r.ok ? (r.json() as Promise<RelatorioLaco>) : null))
      .then((j) => vivo && setRel(j))
      .catch(() => {});
    return () => {
      vivo = false;
    };
  }, [url]);
  if (!a) return null;
  const imagens = [a.saidas.imagem, a.saidas.finalista_2, a.saidas.finalista_3];
  const nomes = rel?.finalistas ?? [];
  const cand = (i: number) => rel?.candidatas?.find((c) => c.candidata === nomes[i]);

  return (
    <section className="panel space-y-3 p-4" aria-label={`Finalistas: ${rotulo}`}>
      <div className="flex flex-wrap items-baseline justify-between gap-2">
        <h3 className="text-lg font-semibold">Finalistas de {rotulo}</h3>
        <EvidenciaSelo evidencia={a.evidencia} />
      </div>
      {rel?.situacao && (
        <p className={`text-sm ${rel.atingiu ? "text-emerald-200" : "text-amber-200"}`}>
          {rel.atingiu ? "Passou na régua do juiz." : "Não passou na régua."} {rel.situacao}
          {rel.rodadas_feitas != null && ` ${rel.rodadas_feitas} ${rel.rodadas_feitas === 1 ? "rodada" : "rodadas"}.`}
        </p>
      )}
      <ul className="grid gap-3 sm:grid-cols-3">
        {imagens.map((src, i) =>
          src ? (
            <li key={i} className={`overflow-hidden rounded-[12px] border ${i === 0 ? "border-accent ring-1 ring-accent/40" : "border-line"} bg-paper`}>
              <a href={src} target="_blank" rel="noreferrer" title="Abrir em tamanho real">
                <img src={src} alt={`Finalista ${i + 1}`} className="aspect-[3/4] w-full object-cover" />
              </a>
              <div className="space-y-1 p-2.5 text-[0.84rem]">
                <div className="flex items-baseline justify-between">
                  <span className="font-semibold">{i === 0 ? "Escolhida" : `Finalista ${i + 1}`}</span>
                  {cand(i)?.juiz?.nota != null && (
                    <span className="font-display text-base tabular">nota {Number(cand(i)!.juiz!.nota).toLocaleString("pt-BR")}</span>
                  )}
                </div>
                {cand(i)?.juiz?.motivo && <p className="text-muted">{cand(i)!.juiz!.motivo}</p>}
                {(cand(i)?.juiz?.defeitos ?? []).length > 0 && (
                  <p className="text-[0.78rem] text-amber-200">Defeitos: {cand(i)!.juiz!.defeitos!.join("; ")}</p>
                )}
                {!cand(i)?.juiz && rel && <p className="text-[0.78rem] text-muted">Sem nota do juiz.</p>}
              </div>
            </li>
          ) : null,
        )}
      </ul>
      {a.saidas.finalistas && (
        <a href={a.saidas.finalistas} target="_blank" rel="noreferrer" className="inline-block text-[0.82rem] text-accent underline">
          Ver as finalistas lado a lado
        </a>
      )}
      <p className="text-[0.8rem] text-muted">
        A fábrica segue com a escolhida. Trocar por outra finalista ainda não dá pelo painel; se preferir outra, peça correção
        dizendo qual e por quê.
      </p>
    </section>
  );
}

// ------------------------------------------------------------------ publicações

const ROTULO_ESTADO_PUB: Record<string, string> = {
  aguardando_aprovacao: "Esperando sua aprovação",
  aprovada: "Aprovada, falta enviar",
  manual: "Na pasta pronta: poste no app e cole o link",
  enviada: "Enviada",
  agendada: "Agendada",
  publicada: "Publicada",
  falhou: "Deu erro",
  cancelada: "Cancelada",
};

export function SeloDesempenho({ p }: { p: Publicacao }) {
  const l = p.leitura;
  if (!l) return null;
  const selos: { texto: string; cor: string }[] = [];
  if (l.selo_7d === "vencedor") selos.push({ texto: "Vencedor", cor: "bg-emerald-500 text-emerald-950" });
  else if (l.selo_72h === "promissor") selos.push({ texto: "Promissor", cor: "bg-amber-400 text-amber-950" });
  if (l.selo_24h === "gancho_fraco") selos.push({ texto: "Gancho fraco", cor: "bg-red-400/80 text-red-950" });
  return (
    <>
      {selos.map((s) => (
        <span key={s.texto} title={l.explicacao} className={`rounded-full px-2 py-0.5 text-[0.72rem] font-bold ${s.cor}`}>
          {s.texto}
        </span>
      ))}
    </>
  );
}

function n(v: number | null | undefined): string {
  return v == null ? "—" : v.toLocaleString("pt-BR");
}

export function PublicacoesDoVideo({ t, temIA }: { t: Trabalho; temIA: boolean }) {
  const pubs = useCarregar(() => api.publicacoesDoTrabalho(t.id), [t.id]);
  const contas = useCarregar(() => api.contas(t.projeto_slug).catch(() => [] as Conta[]), [t.projeto_slug]);
  const [modo, setModo] = useState<"" | "colar" | "pedir">("");
  const [contaId, setContaId] = useState("");
  const [endereco, setEndereco] = useState("");
  const [lerAgora, setLerAgora] = useState(true);
  const [legenda, setLegenda] = useState("");
  const [erro, setErro] = useState<string | null>(null);
  const [aviso, setAviso] = useState<string | null>(null);
  const [ocupado, setOcupado] = useState(false);
  const [digitando, setDigitando] = useState<string | null>(null);
  const [numeros, setNumeros] = useState({ visualizacoes: "", curtidas: "", comentarios: "" });
  const lista = pubs.dados ?? [];
  const simulado = t.resumo.evidencia === "simulado";
  const pronto = t.estado === "concluido";
  const contaDe = (id: string) => contas.dados?.find((c) => c.id === id);

  if (pubs.erro && !pubs.dados) return null; // fábrica sem a rota
  if (!pronto && lista.length === 0) return null;

  async function agir(fn: () => Promise<unknown>, ok?: string) {
    setOcupado(true);
    setErro(null);
    setAviso(null);
    try {
      const r = await fn();
      const leitura = (r as Publicacao | undefined)?.aviso_leitura;
      setAviso(leitura ? `${ok ?? ""} Leitura dos números: ${leitura}` : (ok ?? null));
      await pubs.recarregar();
      return true;
    } catch (e) {
      setErro(mensagem(e));
      return false;
    } finally {
      setOcupado(false);
    }
  }

  return (
    <section aria-labelledby="tit-pubs" className="panel space-y-4 p-4">
      <div className="flex flex-wrap items-baseline justify-between gap-2">
        <h2 id="tit-pubs" className="text-xl font-semibold">
          Onde este vídeo foi postado
        </h2>
        {pronto && (
          <div className="flex flex-wrap gap-2">
            <button type="button" className="btn btn-secondary btn-small" onClick={() => setModo(modo === "colar" ? "" : "colar")}>
              Colei o link
            </button>
            <button
              type="button"
              className="btn btn-primary btn-small"
              disabled={simulado}
              title={simulado ? "Vídeo simulado (teste) nunca é publicado." : undefined}
              onClick={() => setModo(modo === "pedir" ? "" : "pedir")}
            >
              Pedir publicação
            </button>
          </div>
        )}
      </div>
      {simulado && (
        <p className="text-[0.82rem] text-red-200">Este vídeo é SIMULADO (teste): não dá para pedir publicação. Dá para registrar um link à mão só para testar a tela.</p>
      )}
      <Erro onFechar={() => setErro(null)}>{erro}</Erro>
      {aviso && <p role="status" className="text-sm text-emerald-200">{aviso}</p>}

      {modo !== "" && (
        <form
          className="space-y-3 rounded-[12px] border border-line bg-paper p-3"
          onSubmit={async (e: FormEvent) => {
            e.preventDefault();
            if (!contaId) return setErro("Escolha a conta.");
            const ok =
              modo === "colar"
                ? await agir(
                    () => api.registrarPublicacao({ conta_id: contaId, endereco: endereco.trim(), job_id: t.id, ler_agora: lerAgora }),
                    "Link registrado.",
                  )
                : await agir(
                    () => api.pedirPublicacao({ job_id: t.id, conta_id: contaId, ...(legenda.trim() ? { legenda: legenda.trim() } : {}), selo_ia: true }),
                    "Pedido criado. Ele espera a sua aprovação abaixo.",
                  );
            if (ok) {
              setModo("");
              setEndereco("");
              setLegenda("");
            }
          }}
        >
          <label className="block text-sm">
            <span className="field-label">Conta</span>
            <select className="input max-w-sm" value={contaId} onChange={(e) => setContaId(e.target.value)}>
              <option value="">Escolha…</option>
              {(contas.dados ?? []).map((c) => (
                <option key={c.id} value={c.id}>
                  {c.arroba} ({nomeRede(c.rede)})
                </option>
              ))}
            </select>
          </label>
          {contas.dados && contas.dados.length === 0 && <p className="text-sm text-amber-200">Cadastre uma conta na aba Contas do projeto.</p>}
          {modo === "colar" ? (
            <>
              <label className="block text-sm">
                <span className="field-label">Link do vídeo postado</span>
                <input className="input" value={endereco} onChange={(e) => setEndereco(e.target.value)} placeholder="https://www.tiktok.com/@conta/video/…" required />
              </label>
              <label className="flex items-center gap-2 text-sm">
                <input type="checkbox" checked={lerAgora} onChange={(e) => setLerAgora(e.target.checked)} />
                Ler os números agora (leitura pública, não publica nada)
              </label>
              <button type="submit" className="btn btn-primary" disabled={ocupado || !endereco.trim()}>
                Registrar link
              </button>
            </>
          ) : (
            <>
              <label className="block text-sm">
                <span className="field-label">Legenda (vazio = a da campanha)</span>
                <textarea className="input" rows={3} value={legenda} onChange={(e) => setLegenda(e.target.value)} />
              </label>
              <p className="rounded-md border border-amber-400/40 bg-amber-400/10 px-3 py-2 text-[0.84rem] text-amber-100">
                Nada sai sem a sua aprovação: o pedido nasce esperando você. Selo “feito com IA” ligado
                {temIA ? " (este vídeo tem etapa feita por IA)" : ""}; aviso de publicidade (#publi) ligado.
              </p>
              <button type="submit" className="btn btn-primary" disabled={ocupado}>
                Criar pedido de publicação
              </button>
            </>
          )}
        </form>
      )}

      {lista.length === 0 ? (
        <p className="text-sm text-muted">Ainda não foi postado em nenhuma conta.</p>
      ) : (
        <ul className="divide-y divide-line">
          {lista.map((p) => {
            const c = contaDe(p.conta_id);
            return (
              <li key={p.id} className="space-y-2 py-3">
                <div className="flex flex-wrap items-center gap-x-3 gap-y-1">
                  <span className="font-semibold">{c?.arroba ?? p.conta_id}</span>
                  <span className="text-sm text-muted">{nomeRede(p.rede)}</span>
                  <span className="rounded-full bg-raised px-2 py-0.5 text-[0.75rem] font-semibold ring-1 ring-line-strong">
                    {ROTULO_ESTADO_PUB[p.estado] ?? p.estado}
                  </span>
                  {p.selo_ia && <span className="text-[0.75rem] text-emerald-200">selo IA ligado</span>}
                  {p.publicado_em && <span className="text-[0.78rem] text-muted">em {data(p.publicado_em)}</span>}
                  {p.endereco && (
                    <a href={p.endereco} target="_blank" rel="noreferrer" className="text-[0.82rem] text-accent underline">
                      abrir
                    </a>
                  )}
                </div>
                {p.erro && <p className="text-[0.82rem] text-red-200">{p.erro}</p>}
                <dl className="flex flex-wrap gap-x-6 gap-y-1 text-sm">
                  <div>
                    <dt className="text-[0.72rem] text-muted">Visualizações</dt>
                    <dd className="font-display text-lg tabular">{n(p.visualizacoes)}</dd>
                  </div>
                  <div>
                    <dt className="text-[0.72rem] text-muted">Curtidas</dt>
                    <dd className="font-display text-lg tabular">{n(p.curtidas)}</dd>
                  </div>
                  <div>
                    <dt className="text-[0.72rem] text-muted">Comentários</dt>
                    <dd className="font-display text-lg tabular">{n(p.comentarios)}</dd>
                  </div>
                  {p.medido_em && <div className="self-end text-[0.75rem] text-muted">lido em {data(p.medido_em)}</div>}
                </dl>
                <div className="flex flex-wrap gap-2">
                  {p.estado === "aguardando_aprovacao" && (
                    <button type="button" className="btn btn-approve btn-small" disabled={ocupado} onClick={() => void agir(() => api.aprovarPublicacao(p.id), "Aprovada. Agora é só enviar.")}>
                      Aprovar publicação
                    </button>
                  )}
                  {p.estado === "aprovada" && (
                    <button
                      type="button"
                      className="btn btn-primary btn-small"
                      disabled={ocupado}
                      onClick={() => {
                        if (window.confirm("Enviar este vídeo para a conta agora? Conta com postagem manual vai para a pasta pronta.")) {
                          void agir(() => api.enviarPublicacao(p.id), "Enviado.");
                        }
                      }}
                    >
                      Enviar
                    </button>
                  )}
                  {["aguardando_aprovacao", "aprovada", "manual", "falhou"].includes(p.estado) && (
                    <button type="button" className="btn btn-ghost btn-small" disabled={ocupado} onClick={() => void agir(() => api.cancelarPublicacao(p.id), "Cancelada.")}>
                      Cancelar
                    </button>
                  )}
                  {p.estado === "publicada" && (
                    <button type="button" className="btn btn-ghost btn-small" onClick={() => setDigitando(digitando === p.id ? null : p.id)}>
                      Digitar números
                    </button>
                  )}
                </div>
                {digitando === p.id && (
                  <form
                    className="flex flex-wrap items-end gap-2"
                    onSubmit={async (e) => {
                      e.preventDefault();
                      const corpo: Record<string, number> = {};
                      for (const [k, v] of Object.entries(numeros)) if (v.trim()) corpo[k] = Number(v.replace(/\D/g, ""));
                      if (await agir(() => api.digitarNumeros(p.id, corpo), "Números anotados.")) setDigitando(null);
                    }}
                  >
                    {(["visualizacoes", "curtidas", "comentarios"] as const).map((k) => (
                      <label key={k} className="text-sm">
                        <span className="field-label">{k === "visualizacoes" ? "Visualizações" : k === "curtidas" ? "Curtidas" : "Comentários"}</span>
                        <input className="input w-32 tabular" inputMode="numeric" value={numeros[k]} onChange={(e) => setNumeros((x) => ({ ...x, [k]: e.target.value }))} />
                      </label>
                    ))}
                    <button type="submit" className="btn btn-primary btn-small" disabled={ocupado}>
                      Salvar números
                    </button>
                    <span className="text-[0.78rem] text-muted">Para redes que a fábrica não lê sozinha (Kwai, Shopee Vídeo).</span>
                  </form>
                )}
              </li>
            );
          })}
        </ul>
      )}
    </section>
  );
}
