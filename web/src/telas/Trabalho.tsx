import { useEffect, useMemo, useRef, useState, type FormEvent } from "react";
import { Link, useParams } from "react-router-dom";
import { api, type ItemCatalogo, type Tarefa, type TomadaFonte, type Trabalho } from "../api";
import { ComparadorImagens, ComparadorVideos } from "../Comparar";
import { opcoesDe } from "../EscolhaModelo";
import { SeloTerceiros } from "../componentes";
import { Finalistas, PortaoCopy, PublicacoesDoVideo, ehTarefaCopy, tarefasComFinalistas } from "../trabalhoExtras";
import {
  AVISO_SELO_IA,
  EXPLICA_EVIDENCIA,
  EXPLICA_QUADRO_CHAVE,
  ROTULO_BASE_CUSTO,
  ROTULO_RECEITA,
  baseDoCusto,
  brl,
  data,
  duracao,
  ehSimulado,
  nomeEtapa,
  relogio,
  rotuloEstado,
  rotuloEtapa,
  usd,
} from "../texto";
import {
  Carregando,
  Erro,
  EstadoSelo,
  EvidenciaSelo,
  PontoEstado,
  mensagem,
  useCarregar,
} from "../ui";

type Modo = "arrastar" | "comparar" | "novo" | "original";

const ORDEM_ETAPAS = ["recortar", "quadro0", "quadro-chave", "conferir-rosto", "conferir-ia", "transformar", "ajustar"];
const JUIZES_DO_QUADRO = ["conferir-rosto", "conferir-ia"];

function estaAtivo(t: Trabalho | null): boolean {
  return !!t && (t.na_fila || t.estado === "pendente" || t.estado === "rodando");
}

export default function TrabalhoTela() {
  const { id = "" } = useParams();
  const trabalho = useCarregar(() => api.trabalho(id), [id]);
  const t = trabalho.dados;
  const ativo = estaAtivo(t);

  const [erroAcao, setErroAcao] = useState<string | null>(null);
  const [ocupado, setOcupado] = useState(false);
  const [avisoAprovar, setAvisoAprovar] = useState<string | null>(null);

  // Atualiza sozinho a cada ~2 s enquanto o trabalho está na fila ou rodando.
  const definir = trabalho.definir;
  const emVoo = useRef(false);
  useEffect(() => {
    if (!ativo) return;
    const h = window.setInterval(() => {
      if (emVoo.current) return;
      emVoo.current = true;
      api
        .trabalho(id)
        .then(definir)
        .catch(() => {})
        .finally(() => {
          emVoo.current = false;
        });
    }, 2000);
    return () => window.clearInterval(h);
  }, [ativo, id, definir]);

  // Dados de apoio: tomadas da fonte e catálogo.
  const fonteId = t?.fonte_id ?? "";
  const fonte = useCarregar(() => (fonteId ? api.fonte(fonteId) : Promise.resolve(null)), [fonteId]);
  const catalogo = useCarregar(() => api.catalogo(), []);

  async function agir(fn: () => Promise<Trabalho>) {
    setOcupado(true);
    setErroAcao(null);
    setAvisoAprovar(null);
    try {
      definir(await fn());
    } catch (e) {
      setErroAcao(mensagem(e));
    } finally {
      setOcupado(false);
    }
  }

  if (trabalho.erro && !t) {
    return (
      <div className="space-y-3">
        <Erro>{trabalho.erro}</Erro>
        <Link to="/producao" className="text-accent underline">
          Voltar à produção
        </Link>
      </div>
    );
  }
  if (!t) return <Carregando />;

  const tomadasFonte = new Map<number, TomadaFonte>((fonte.dados?.tomadas ?? []).map((s) => [s.indice, s]));
  const porTomada = agruparPorTomada(t.tarefas);
  const finais = t.tarefas.filter((x) => x.chave.startsWith("final/"));
  const falhas = t.tarefas.filter((x) => x.estado === "falhou");
  const simulado = t.resumo.evidencia === "simulado";
  const r = t.resumo;
  const conferencias = t.tarefas.filter((x) => x.reprovada_pelo_conferente);
  // Trabalho sem vídeo de origem (rostos, ficha, criar): as imagens geradas, etapa por etapa.
  const imagensSemTomada = t.tarefas.filter(
    (x) => x.tomada == null && !x.chave.startsWith("final/") && x.resultado.imagem,
  );
  // Portões de texto (roteiro da `criar`): lidos e aprovados um a um, nunca no "aprovar todas".
  const portoesTexto = t.tarefas.filter(ehPortaoTexto);
  // Imagens/quadros esperando aprovação (sem roteiro e sem conferência reprovada).
  const imagensAguardando = t.tarefas.filter(ehImagemAguardando);
  // Selo de IA: alguma etapa gerou conteúdo por IA (transcrição sozinha não conta: só vira legenda).
  const temIA = t.tarefas.some(
    (x) =>
      x.capacidade !== "audio.transcribe" &&
      x.tentativas.some((a) => a.evidencia === "generativo" && a.estado === "concluido"),
  );
  const custoBase = resumoBaseCusto(t.tarefas);

  async function aprovarTodasImagens() {
    if (!t) return;
    const antes = imagensAguardando.length;
    setOcupado(true);
    setErroAcao(null);
    setAvisoAprovar(null);
    try {
      const novo = await api.aprovar(t.id);
      definir(novo);
      setAvisoAprovar(resumoAprovacao(novo, antes));
    } catch (e) {
      setErroAcao(mensagem(e));
    } finally {
      setOcupado(false);
    }
  }

  return (
    <div className="space-y-4">
      {/* -------- cabeçalho */}
      <header className="space-y-3">
        <div className="flex flex-wrap items-start justify-between gap-3">
          <div className="min-w-0">
            <Link to={`/projeto/${t.projeto_slug}/trabalhos`} className="text-sm text-muted hover:text-accent">
              ‹ Voltar ao projeto
            </Link>
            <h1 className="truncate text-[1.9rem] font-semibold leading-tight tracking-tight">
              {t.fonte_titulo ||
                (t.receita === "criar" && typeof t.params.tema === "string" && t.params.tema) ||
                TITULO_SEM_FONTE[t.receita] ||
                "Vídeo sem título"}
            </h1>
            <p className="text-[0.85rem] text-muted">
              {ROTULO_RECEITA[t.receita] ?? t.receita}
              {t.lote.length > 1 && typeof t.params.versao_lote === "number"
                ? `, versão ${t.params.versao_lote} de ${t.lote.length}`
                : ""}
              , criado {data(t.criado_em)}
            </p>
          </div>
          <div className="flex flex-wrap items-center gap-2">
            <EvidenciaSelo evidencia={r.evidencia} grande />
            <SeloTerceiros t={t} />
            <EstadoSelo estado={t.estado} naFila={t.na_fila} filaPlaca={t.fila_placa} />
          </div>
        </div>

        {simulado && (
          <div role="note" className="flex items-center gap-3 rounded-md bg-ev-simulado px-4 py-2 text-white">
            <span aria-hidden="true" className="text-lg">⚠</span>
            <span>
              <strong className="font-display uppercase tracking-wider">Resultado simulado.</strong>{" "}
              {EXPLICA_EVIDENCIA.simulado} Serve só para testar o caminho.
            </span>
          </div>
        )}

        {t.fila_placa && (
          <div role="status" className="flex items-center gap-3 rounded-md border border-sky-400/50 bg-sky-400/10 px-4 py-2 text-sky-100">
            <span aria-hidden="true" className="text-lg">⏳</span>
            <span>
              <strong>Na fila da placa alugada.</strong> Outro vídeo está usando a placa; este começa sozinho quando ele
              terminar. Nada ligado e nada cobrado enquanto espera.
            </span>
          </div>
        )}

        {t.material_terceiros && t.fonte_direitos !== "referencia" && (
          <div role="note" className="flex items-center gap-3 rounded-md border border-amber-400 bg-amber-400/10 px-4 py-2 text-amber-100">
            <span aria-hidden="true" className="text-lg">⚠</span>
            <span>
              <strong>Só teste — não publicar.</strong> Este vídeo usa foto ou vídeo de outra pessoa (por exemplo, de
              outra loja). Ele nunca vai para a pasta de postar. Para publicar, use material seu ou do fornecedor.
            </span>
          </div>
        )}

        {t.fonte_direitos === "referencia" && (
          <div role="note" className="flex items-center gap-3 rounded-md border border-amber-400 bg-amber-400/10 px-4 py-2 text-amber-100">
            <span aria-hidden="true" className="text-lg">⚠</span>
            <span>
              <strong>Só para estudo — não publicar.</strong> O vídeo de origem é de outra pessoa (vídeo de
              exemplo). Para publicar, refaça a partir de material próprio, licenciado ou sintético.
            </span>
          </div>
        )}

        <dl className="panel flex flex-wrap divide-x divide-line">
          <Metrica
            rotulo="Custo"
            valor={brl(r.cost_brl)}
            extra={custoBase ? `${usd(r.cost_usd)}, ${custoBase}` : usd(r.cost_usd)}
          />
          <Metrica rotulo="Tempo de máquina" valor={duracao(r.compute_seconds)} extra={`${r.attempts} tentativas`} />
          <Metrica rotulo="Versão" valor={String(t.versao + 1)} extra={t.versao > 0 ? `${t.versao} correção(ões)` : "primeira"} />
          <Metrica
            rotulo="Custo por minuto de vídeo"
            valor={r.cost_brl_per_output_minute != null ? brl(r.cost_brl_per_output_minute) : "—"}
            extra={r.output_seconds ? `vídeo de ${duracao(r.output_seconds)}` : "quando o vídeo ficar pronto"}
          />
          <Metrica rotulo="Etapas prontas" valor={`${r.tasks_done} de ${r.tasks_total}`} extra={ativo ? "atualizando sozinho" : undefined} />
          <div className="px-4 py-2 text-[0.82rem] text-muted sm:max-w-[18rem]">{EXPLICA_EVIDENCIA[r.evidencia]}</div>
        </dl>
      </header>

      <Erro onFechar={erroAcao ? () => setErroAcao(null) : undefined}>{erroAcao}</Erro>

      {/* -------- parado num teto de gasto (SPEC-016): não é erro; diz o que fazer */}
      {t.parada && (
        <FaixaParada
          t={t}
          ocupado={ocupado}
          onAumentar={(teto, motivo) => agir(() => api.aumentarTeto(t.id, teto, motivo))}
          onTentar={() => agir(() => api.continuar(t.id))}
          onDesistir={() => agir(() => api.desistir(t.id))}
        />
      )}

      {/* -------- conferências reprovadas (SPEC-004): o fundador decide */}
      {conferencias.map((c) => (
        <ConferenciaReprovada
          key={c.chave}
          conferencia={c}
          conferida={t.tarefas.find((x) => x.chave === c.confere)}
          ocupado={ocupado || ativo}
          onAprovar={(n) => agir(() => api.aprovarMelhor(t.id, c.chave, n))}
          onCorrigir={(nota) => agir(() => api.refazer(t.id, c.confere ?? "", nota))}
          onDesistir={() => agir(() => api.desistir(t.id, c.chave))}
        />
      ))}

      {/* -------- roteiro (portão de texto): ler antes de aprovar */}
      {t.tarefas.filter(ehTarefaCopy).map((p) => (
        <PortaoCopy
          key={p.chave}
          t={t}
          tarefa={p}
          ocupado={ocupado || ativo}
          onAprovar={() => agir(() => api.aprovar(t.id, p.chave))}
          onCorrigir={(nota) => agir(() => api.refazer(t.id, p.chave, nota))}
          onTrabalho={definir}
        />
      ))}
      {portoesTexto.filter((p) => !ehTarefaCopy(p)).map((p) => (
        <PortaoRoteiro
          key={p.chave}
          tarefa={p}
          ocupado={ocupado || ativo}
          onAprovar={() => agir(() => api.aprovar(t.id, p.chave))}
          onCorrigir={(nota) => agir(() => api.refazer(t.id, p.chave, nota))}
        />
      ))}

      {/* -------- avisos de ação */}
      {imagensAguardando.length > 0 && (
        <div className="flex flex-wrap items-center gap-3 rounded-md border border-violet-400/40 bg-violet-400/10 px-4 py-3">
          <div className="flex-1 text-sm text-violet-100">
            <strong>
              {imagensAguardando.length === 1
                ? "1 imagem espera sua aprovação."
                : `${imagensAguardando.length} imagens esperam sua aprovação.`}
            </strong>{" "}
            {porTomada.length > 0 ? `${EXPLICA_QUADRO_CHAVE} ` : ""}Aprove uma a uma abaixo ou todas de uma vez.
          </div>
          <button type="button" className="btn btn-approve" disabled={ocupado} onClick={aprovarTodasImagens}>
            Aprovar todas as imagens ({imagensAguardando.length})
          </button>
        </div>
      )}
      {avisoAprovar && (
        <p role="status" className="rounded-md border border-line bg-paper px-4 py-2 text-sm">
          {avisoAprovar}
        </p>
      )}
      {(falhas.length > 0 || t.estado === "falhou") && !ativo && (
        <div className="flex flex-wrap items-center gap-3 rounded-md border border-red-400/40 bg-red-400/10 px-4 py-3">
          <div className="flex-1 text-sm text-red-100">
            <strong>
              {falhas.length > 0
                ? `${falhas.length} ${falhas.length === 1 ? "etapa deu erro" : "etapas deram erro"}.`
                : "O trabalho parou com erro."}
            </strong>{" "}
            {falhas[0] && ultimoErro(falhas[0]) ? <>Motivo: {ultimoErro(falhas[0])}</> : t.erro && <>Motivo: {t.erro}</>}
          </div>
          <button type="button" className="btn btn-primary" disabled={ocupado} onClick={() => agir(() => api.continuar(t.id))}>
            Tentar de novo
          </button>
        </div>
      )}

      {imagensSemTomada.length > 0 && (
        <section aria-labelledby="tit-imagens" className="space-y-3">
          <h2 id="tit-imagens" className="text-xl font-semibold">
            Imagens
          </h2>
          <ul className="grid gap-3 [grid-template-columns:repeat(auto-fill,minmax(10rem,1fr))]">
            {imagensSemTomada.map((x) => {
              const valendo =
                x.tentativas.find((a) => a.numero === x.escolhida) ?? x.tentativas[x.tentativas.length - 1];
              const v = valendo?.veredito;
              return (
                <li
                  key={x.chave}
                  className={`panel overflow-hidden text-sm ${x.aguardando_aprovacao ? "border-violet-400 ring-2 ring-violet-400/30" : ""}`}
                >
                  <a href={x.resultado.imagem ?? ""} target="_blank" rel="noreferrer" title="Abrir em tamanho real">
                    <img src={x.resultado.imagem ?? ""} alt={rotuloEtapa(x.chave)} className="aspect-[3/4] w-full object-cover" />
                  </a>
                  <div className="space-y-1 p-2">
                    <div className="font-medium">{rotuloEtapa(x.chave)}</div>
                    <div className="text-[0.8rem] text-muted">
                      {x.aguardando_aprovacao
                        ? "Esperando sua aprovação"
                        : v
                          ? v.nota != null
                            ? `nota ${v.nota.toFixed(2)}`
                            : "sem nota"
                          : rotuloEstado(x.estado)}
                      {x.tentativas.length > 1 && ` · ${x.tentativas.length} tentativas`}
                    </div>
                    {ehImagemAguardando(x) && (
                      <button
                        type="button"
                        className="btn btn-approve btn-small"
                        disabled={ocupado}
                        onClick={() => agir(() => api.aprovar(t.id, x.chave))}
                      >
                        Aprovar imagem
                      </button>
                    )}
                  </div>
                </li>
              );
            })}
          </ul>
          {temIA && <AvisoSeloIA />}
        </section>
      )}

      {/* -------- versões irmãs (mesmo pedido) */}
      {t.lote.length > 1 && <Versoes atual={t.id} lote={t.lote} />}

      {/* -------- quadro-chave: antes e depois */}
      <QuadrosAntesDepois porTomada={porTomada} temIA={temIA} simulado={simulado} />

      {/* -------- palco: com vídeo de origem, ou sempre que houver vídeo final (ex.: `criar`) */}
      {(t.fonte_id || videoEntregue(t.videos, t.resumo.delivered) || t.receita === "criar") && (
        <Palco
          videos={t.videos}
          entregue={t.resumo.delivered}
          ativo={ativo}
          estado={t.estado}
          temIA={temIA}
          simulado={simulado}
        />
      )}

      {/* -------- finalistas do laço de qualidade de imagem */}
      {tarefasComFinalistas(t.tarefas).map((x) => (
        <Finalistas
          key={x.chave}
          t={t}
          tarefa={x}
          rotulo={rotuloEtapa(x.chave).toLowerCase()}
          ocupado={ocupado}
          onTrabalho={definir}
        />
      ))}

      {/* -------- onde o vídeo foi postado e os números de cada postagem */}
      <PublicacoesDoVideo t={t} temIA={temIA} />

      {/* -------- tomadas */}
      <section aria-labelledby="tit-tomadas" className={porTomada.length > 0 ? "space-y-3" : "hidden"}>
        <div className="flex items-baseline justify-between gap-3">
          <h2 id="tit-tomadas" className="text-xl font-semibold">
            Tomadas
          </h2>
          <p className="text-[0.82rem] text-muted">Cada tomada é um trecho entre dois cortes. Corrigir uma não refaz as outras.</p>
        </div>
        <ul className="grid gap-3 [grid-template-columns:repeat(auto-fill,minmax(19rem,1fr))]">
          {porTomada.map(([indice, tarefas]) => (
            <CartaoTomada
              key={indice}
              indice={indice}
              tarefas={tarefas}
              tomada={tomadasFonte.get(indice)}
              catalogo={catalogo.dados ?? []}
              ativo={ativo}
              ocupado={ocupado}
              onAprovar={(chave) => agir(() => api.aprovar(t.id, chave))}
              onEntregar={(chave, imagem) => agir(() => api.entregarQuadro(t.id, chave, imagem))}
              onRefazer={(chave, nota, provedor) => agir(() => api.refazer(t.id, chave, nota, provedor))}
              onTentar={() => agir(() => api.continuar(t.id))}
            />
          ))}
        </ul>
      </section>

      {/* -------- etapas finais */}
      {finais.length > 0 && (
        <section aria-labelledby="tit-final" className="panel flex flex-wrap items-center gap-x-6 gap-y-2 px-4 py-3">
          <h2 id="tit-final" className="text-base font-semibold">
            Montagem final
          </h2>
          {finais.map((f) => (
            <span key={f.chave} className="flex items-center gap-2 text-sm">
              <PontoEstado estado={f.estado} />
              {rotuloEtapa(f.chave)}
              <span className="text-muted">({rotuloEstado(f.estado).toLowerCase()})</span>
            </span>
          ))}
        </section>
      )}

      {/* -------- configurações usadas (SPEC-016) */}
      <details className="panel">
        <summary className="cursor-pointer px-4 py-3 font-display text-lg font-semibold">Configurações usadas</summary>
        <div className="border-t border-line p-4">
          <ConfiguracoesUsadas t={t} />
        </div>
      </details>

      {/* -------- histórico */}
      <Historico tarefas={t.tarefas} />
    </div>
  );
}

// ------------------------------------------------------------------ peças

const TITULO_SEM_FONTE: Record<string, string> = {
  rostos: "Rostos da personagem",
  ficha: "Ficha da personagem",
  criar: "Vídeo do zero",
  produto_narrado: "Vídeo de produto",
  achadinhos: "Achadinhos",
  copy_loja: "Copy de produto",
};

/** Portão de texto (roteiro): pelo campo novo da API, ou pela chave da etapa enquanto ele não vem. */
// ------------------------------------------------------------------ parada por teto (SPEC-016)

function FaixaParada({
  t,
  ocupado,
  onAumentar,
  onTentar,
  onDesistir,
}: {
  t: Trabalho;
  ocupado: boolean;
  onAumentar: (teto: number, motivo: string) => void;
  onTentar: () => void;
  onDesistir: () => void;
}) {
  const p = t.parada!;
  const [abrir, setAbrir] = useState(false);
  const sugestao = Math.max((p.teto_usd ?? 0) * 2, (p.gasto_usd ?? 0) + (p.proxima_usd ?? 0));
  const [valor, setValor] = useState(sugestao ? sugestao.toFixed(2) : "");
  const [motivo, setMotivo] = useState("");
  const numero = Number(valor.replace(",", "."));
  return (
    <section
      role="alert"
      aria-labelledby="tit-parado"
      className="space-y-2 rounded-md border-2 border-orange-400 bg-orange-400/10 px-4 py-3 text-orange-100"
    >
      <h2 id="tit-parado" className="font-semibold">
        {p.tipo === "video"
          ? `Parado: este vídeo chegou ao teto de ${usd(p.teto_usd ?? 0)}.`
          : p.tipo === "gasto_desligado"
            ? "Parado: o gasto pago está desligado."
            : "Parado: a fábrica chegou ao teto de gasto da instalação."}
      </h2>
      {p.tipo === "video" ? (
        <p className="text-sm">
          Já gastou {usd(p.gasto_usd ?? 0)}; a próxima etapa custa cerca de {usd(p.proxima_usd ?? 0)}. Nada foi
          cobrado a mais. Aumente o teto deste vídeo para seguir, ou desista dele.
        </p>
      ) : (
        <p className="text-sm">
          {p.motivo} Depois de mudar o arquivo .env, clique em “Tentar de novo”.
        </p>
      )}
      <div className="flex flex-wrap gap-2">
        {p.tipo === "video" ? (
          <button type="button" className="btn btn-primary" disabled={ocupado} onClick={() => setAbrir(true)}>
            Aumentar o teto deste vídeo
          </button>
        ) : (
          <button type="button" className="btn btn-primary" disabled={ocupado} onClick={onTentar}>
            Tentar de novo
          </button>
        )}
        <button type="button" className="btn btn-secondary" disabled={ocupado} onClick={onDesistir}>
          Desistir
        </button>
      </div>
      {abrir && (
        <form
          className="flex flex-wrap items-end gap-2 border-t border-orange-400/25 pt-2"
          onSubmit={(e) => {
            e.preventDefault();
            if (Number.isFinite(numero) && numero > 0) onAumentar(numero, motivo);
          }}
        >
          <div>
            <label htmlFor="novo-teto" className="field-label">
              Novo teto deste vídeo (US$)
            </label>
            <input id="novo-teto" className="input w-32" inputMode="decimal" value={valor} onChange={(e) => setValor(e.target.value)} />
          </div>
          <div className="min-w-[14rem] flex-1">
            <label htmlFor="motivo-teto" className="field-label">
              Por quê? (fica registrado)
            </label>
            <input id="motivo-teto" className="input" value={motivo} onChange={(e) => setMotivo(e.target.value)} />
          </div>
          <button type="submit" className="btn btn-primary" disabled={ocupado || !(numero > 0)}>
            Salvar novo teto
          </button>
        </form>
      )}
    </section>
  );
}

const ROTULO_ORIGEM: Record<string, string> = {
  trabalho: "só neste vídeo",
  projeto: "do projeto",
  fabrica: "padrão da fábrica",
};

function ConfiguracoesUsadas({ t }: { t: Trabalho }) {
  const f = t.padroes ?? {};
  if (!f.campos) {
    return <p className="text-sm text-muted">Criado antes dos padrões do projeto.</p>;
  }
  const mudados = f.mudados_neste_video ?? [];
  const doProjeto = Object.entries(f.campos).filter(([, c]) => c.origem === "projeto");
  return (
    <div className="space-y-2 text-sm">
      <p>
        Padrões do projeto: <strong>{f.versao_projeto ? `versão ${f.versao_projeto}` : "nenhum (padrões da fábrica)"}</strong>
        {f.ficha ? `; ficha v${f.ficha.versao ?? "?"}` : ""}
        {f.tetos?.por_video_usd ? `; teto por vídeo ${usd(f.tetos.por_video_usd)}` : ""}
      </p>
      {mudados.length > 0 && (
        <p>
          Só neste vídeo: <strong>{mudados.join(", ")}</strong>
        </p>
      )}
      {doProjeto.length > 0 && (
        <ul className="flex flex-wrap gap-1.5">
          {doProjeto.map(([nome, c]) => (
            <li key={nome} className="rounded bg-paper px-1.5 py-0.5 ring-1 ring-line">
              {nome}: {String(c.valor)} <span className="text-muted">({ROTULO_ORIGEM[c.origem ?? "fabrica"]})</span>
            </li>
          ))}
        </ul>
      )}
      {(f.alteracoes ?? []).map((a, i) => (
        <p key={i} className="text-muted">
          {data(a.quando)}: teto mudou de {a.de == null ? "nenhum" : usd(Number(a.de))} para {usd(Number(a.para))} ({a.por}
          {a.motivo ? `: ${a.motivo}` : ""})
        </p>
      ))}
    </div>
  );
}

function ehPortaoTexto(x: Tarefa): boolean {
  return (
    x.portao &&
    (x.leitura_obrigatoria === true ||
      x.portao_tipo === "texto" ||
      x.gate_tipo === "texto" ||
      x.chave === "roteiro/escrever")
  );
}

/** Imagem ou quadro-chave esperando aprovação (fora roteiro e conferência reprovada). Juiz que
 * APROVOU e espera o fundador conta como quadro esperando aprovação (SPEC-008). */
function ehImagemAguardando(x: Tarefa): boolean {
  return (
    x.aguardando_aprovacao &&
    !ehPortaoTexto(x) &&
    !x.reprovada_pelo_conferente &&
    (!x.confere || x.aprovada_pelo_conferente === true)
  );
}

const CURTO_BASE: Record<string, string> = {
  calculado: "calculado pelo uso",
  tabela: "pela tabela de preço",
  estimado: "estimado",
};

/** De onde vem o custo do trabalho: uso informado pelo serviço, tabela de preço ou estimativa. */
function resumoBaseCusto(tarefas: Tarefa[]): string {
  const tipos = new Set<string>();
  for (const x of tarefas)
    for (const a of x.tentativas) {
      if (a.custo_usd <= 0 || a.ficticio) continue;
      const b = baseDoCusto(a.base_custo);
      if (b in CURTO_BASE) tipos.add(b);
    }
  if (tipos.size === 0) return "";
  const ordem = ["calculado", "tabela", "estimado"].filter((b) => tipos.has(b));
  const texto = ordem.map((b) => CURTO_BASE[b]).join(" + ");
  return tipos.has("calculado") || tipos.has("tabela") ? `${texto} (conferir no extrato)` : texto;
}

/** O que o "Aprovar todas as imagens" fez: usa o que a API devolver; senão, conta aqui. */
function resumoAprovacao(novo: Trabalho, antes: number): string {
  const corpo = novo as unknown as Record<string, unknown>;
  const fonte =
    corpo.aprovacao && typeof corpo.aprovacao === "object" ? (corpo.aprovacao as Record<string, unknown>) : corpo;
  const contar = (v: unknown): number | null =>
    typeof v === "number" ? v : Array.isArray(v) ? v.length : null;
  const aprovadas =
    contar(fonte.aprovadas ?? fonte.aprovados) ??
    Math.max(0, antes - novo.tarefas.filter(ehImagemAguardando).length);
  const fora =
    contar(fonte.ficaram_de_fora ?? fonte.nao_aprovadas ?? fonte.de_fora) ??
    novo.tarefas.filter((x) => x.aguardando_aprovacao && !ehImagemAguardando(x)).length;
  return (
    `Aprovei ${aprovadas} ${aprovadas === 1 ? "imagem" : "imagens"}.` +
    (fora > 0
      ? ` Ficaram de fora ${fora} (roteiro ou conferência reprovada não entram no "aprovar todas"): decida cada um acima.`
      : "")
  );
}

interface CenaRoteiro {
  numero?: number | string;
  /** Copy de loja: a que variação a linha pertence ("1.2" = variação 1, fala 2). */
  variacao?: number;
  fala?: string;
  duracao_s?: number;
  descricao_visual?: string;
  texto_de_tela?: string;
}

interface RoteiroLido {
  cenas?: CenaRoteiro[];
  chamada_final?: string;
  duracao_total_s?: number;
  base?: string;
}

/** Portão do roteiro: o texto legível, com aprovar e pedir correção só dele. */
function PortaoRoteiro({
  tarefa,
  ocupado,
  onAprovar,
  onCorrigir,
}: {
  tarefa: Tarefa;
  ocupado: boolean;
  onAprovar: () => void;
  onCorrigir: (nota: string) => void;
}) {
  const url = tarefa.resultado.roteiro ?? Object.values(tarefa.resultado).find((v) => !!v) ?? null;
  const [roteiro, setRoteiro] = useState<RoteiroLido | null>(null);
  const [erro, setErro] = useState<string | null>(null);
  const [corrigindo, setCorrigindo] = useState(false);
  const [nota, setNota] = useState("");

  useEffect(() => {
    if (!url) {
      setRoteiro(null);
      return;
    }
    let vivo = true;
    fetch(url)
      .then((r) => {
        if (!r.ok) throw new Error(`a fábrica respondeu ${r.status}`);
        return r.json() as Promise<RoteiroLido>;
      })
      .then((j) => {
        if (!vivo) return;
        setRoteiro(j);
        setErro(null);
      })
      .catch((e: unknown) => {
        if (vivo) setErro(`Não consegui ler o roteiro (${e instanceof Error ? e.message : String(e)}).`);
      });
    return () => {
      vivo = false;
    };
  }, [url]);

  const esperando = tarefa.aguardando_aprovacao;
  if (!url) {
    return tarefa.estado === "rodando" ? (
      <p className="panel px-4 py-3 text-sm text-muted">Escrevendo o roteiro…</p>
    ) : null;
  }

  const cenas = roteiro?.cenas ?? [];
  const corpo = (
    <div className="space-y-3">
      <Erro>{erro}</Erro>
      {!roteiro && !erro && <p className="text-sm text-muted">Abrindo o roteiro…</p>}
      {cenas.length > 0 && (
        <ol className="space-y-2">
          {cenas.map((c, i) => (
            <li key={i} className="space-y-2">
              {c.variacao != null && cenas[i - 1]?.variacao !== c.variacao && (
                <h3 className={`text-lg font-semibold ${i > 0 ? "pt-3" : ""}`}>Variação {c.variacao}</h3>
              )}
              <div className="flex gap-3 rounded-md border border-line bg-raised px-3 py-2.5">
              <span
                aria-hidden="true"
                className="grid h-7 w-7 shrink-0 place-items-center rounded-full bg-accent-fill font-display text-sm font-semibold text-white"
              >
                {String(c.numero ?? i + 1).split(".").pop()}
              </span>
              <div className="min-w-0 flex-1 space-y-1">
                <div className="flex flex-wrap items-baseline justify-between gap-x-3">
                  <span className="sr-only">Cena {c.numero ?? i + 1}. </span>
                  <p className="text-[0.98rem] leading-snug">“{c.fala}”</p>
                  {typeof c.duracao_s === "number" && (
                    <span className="text-[0.78rem] text-muted tabular">~{duracao(c.duracao_s)}</span>
                  )}
                </div>
                {c.descricao_visual && (
                  <p className="text-[0.84rem] text-muted">
                    <span className="font-semibold text-ink">Imagem:</span> {c.descricao_visual}
                  </p>
                )}
                {c.texto_de_tela && (
                  <p className="text-[0.84rem] text-muted">
                    <span className="font-semibold text-ink">Texto na tela:</span> {c.texto_de_tela}
                  </p>
                )}
              </div>
              </div>
            </li>
          ))}
        </ol>
      )}
      {roteiro?.chamada_final && (
        <p className="text-sm">
          <span className="font-semibold">Chamada final:</span> {roteiro.chamada_final}
        </p>
      )}
      <a href={url} target="_blank" rel="noreferrer" className="inline-block text-[0.8rem] text-muted underline">
        Abrir o arquivo do roteiro
      </a>
    </div>
  );

  const infos = [
    cenas.length ? `${cenas.length} cenas` : "",
    typeof roteiro?.duracao_total_s === "number" ? `cerca de ${duracao(roteiro.duracao_total_s)} de fala` : "",
    roteiro?.base ? (roteiro.base === "do zero" ? "escrito do zero" : "a partir da estrutura do vídeo original") : "",
  ].filter(Boolean);

  if (!esperando) {
    return (
      <details className="panel">
        <summary className="cursor-pointer px-4 py-3 text-sm">
          <span className="font-display text-lg font-semibold">Roteiro</span>{" "}
          <span className="text-muted">
            ({tarefa.aprovada ? "aprovado" : rotuloEstado(tarefa.estado).toLowerCase()}
            {infos.length ? `, ${infos.join(", ")}` : ""})
          </span>
        </summary>
        <div className="border-t border-line p-4">{corpo}</div>
      </details>
    );
  }

  return (
    <section
      aria-labelledby="tit-roteiro"
      className="space-y-3 rounded-md border-2 border-violet-400/40 bg-violet-400/10 px-4 py-3"
    >
      <div className="flex flex-wrap items-baseline justify-between gap-2">
        <h2 id="tit-roteiro" className="text-xl font-semibold text-violet-100">
          Roteiro: leia antes de aprovar
        </h2>
        {infos.length > 0 && <span className="text-[0.82rem] text-violet-200">{infos.join(" · ")}</span>}
      </div>
      <p className="text-sm text-violet-100">
        Aprovar o roteiro libera as imagens de cada cena, que são pagas. Se algo estiver errado, peça a correção agora:
        refazer o roteiro custa centavos.
      </p>
      {corpo}
      <div className="flex flex-wrap items-end gap-2 border-t border-violet-400/25 pt-3">
        <button type="button" className="btn btn-approve" disabled={ocupado} onClick={onAprovar}>
          Aprovar roteiro
        </button>
        {!corrigindo ? (
          <button type="button" className="btn btn-secondary" disabled={ocupado} onClick={() => setCorrigindo(true)}>
            Pedir correção
          </button>
        ) : (
          <>
            <label className="flex min-w-[16rem] flex-1 flex-col text-sm">
              <span className="field-label">O que mudar no roteiro</span>
              <input
                className="input"
                value={nota}
                onChange={(e) => setNota(e.target.value)}
                placeholder="ex.: gancho mais forte, tirar a cena 3, chamada para o link da bio"
              />
            </label>
            <button
              type="button"
              className="btn btn-primary"
              disabled={ocupado || !nota.trim()}
              onClick={() => {
                onCorrigir(nota.trim());
                setCorrigindo(false);
                setNota("");
              }}
            >
              Enviar correção
            </button>
            <button type="button" className="btn btn-secondary" onClick={() => setCorrigindo(false)}>
              Cancelar
            </button>
          </>
        )}
      </div>
    </section>
  );
}

/** Conferência reprovada em todas as tentativas: o fundador aprova uma, pede correção ou desiste. */
function ConferenciaReprovada({
  conferencia,
  conferida,
  ocupado,
  onAprovar,
  onCorrigir,
  onDesistir,
}: {
  conferencia: Tarefa;
  conferida: Tarefa | undefined;
  ocupado: boolean;
  onAprovar: (tentativa?: number) => void;
  onCorrigir: (nota: string) => void;
  onDesistir: () => void;
}) {
  const [nota, setNota] = useState("");
  const tentativas = (conferida?.tentativas ?? []).filter((a) => a.estado === "concluido");
  const ultimo = conferencia.tentativas[conferencia.tentativas.length - 1]?.veredito;
  const naoMedido = ultimo?.medido === false;
  return (
    <section
      aria-label={`Reprovada pelo conferente: ${conferencia.confere}`}
      className="space-y-3 rounded-md border border-amber-400 bg-amber-400/10 px-4 py-3 text-amber-100"
    >
      <div className="text-sm">
        <strong>{naoMedido ? "O conferente não conseguiu medir" : "Reprovada pelo conferente"}:</strong>{" "}
        {conferencia.confere}.{" "}
        {naoMedido
          ? "O rosto ficou pequeno ou não foi achado; olhe a imagem e decida."
          : `Refiz ${tentativas.length} ${tentativas.length === 1 ? "vez" : "vezes"} e a nota de semelhança ficou abaixo do limiar em todas.`}
      </div>
      <ul className="grid gap-2 [grid-template-columns:repeat(auto-fill,minmax(9rem,1fr))]">
        {tentativas.map((a) => (
          <li key={a.id} className="rounded border border-amber-400/40 bg-raised p-1.5 text-[0.8rem]">
            {a.saidas.imagem && (
              <img src={a.saidas.imagem} alt={`Tentativa ${a.numero}`} className="aspect-[3/4] w-full rounded object-cover" />
            )}
            <div className="mt-1 font-medium">Tentativa {a.numero}</div>
            <div>
              {a.veredito?.nota != null ? `nota ${a.veredito.nota.toFixed(2)}` : "sem nota"}
              {a.veredito?.limiar != null && ` (mínimo ${a.veredito.limiar.toFixed(2)})`}
            </div>
            <div className="text-muted">{a.veredito?.motivo || "reprovada pelo conferente"}</div>
            <button type="button" className="btn btn-secondary btn-small mt-1" disabled={ocupado} onClick={() => onAprovar(a.numero)}>
              Usar esta
            </button>
          </li>
        ))}
      </ul>
      <div className="flex flex-wrap items-end gap-2">
        <button type="button" className="btn btn-approve" disabled={ocupado} onClick={() => onAprovar(undefined)}>
          Aprovar a melhor
        </button>
        <label className="flex min-w-[14rem] flex-1 flex-col text-sm">
          <span className="field-label">O que corrigir</span>
          <input className="input" value={nota} onChange={(e) => setNota(e.target.value)} placeholder="ex.: olhos mais verdes, rosto mais fino" />
        </label>
        <button type="button" className="btn btn-primary" disabled={ocupado || !nota.trim()} onClick={() => onCorrigir(nota.trim())}>
          Pedir correção
        </button>
        <button type="button" className="btn btn-secondary" disabled={ocupado} onClick={onDesistir}>
          Desistir
        </button>
      </div>
    </section>
  );
}

function Metrica({ rotulo, valor, extra }: { rotulo: string; valor: string; extra?: string }) {
  return (
    <div className="px-4 py-2">
      <dt className="text-[0.78rem] text-muted">{rotulo}</dt>
      <dd className="font-display text-lg leading-tight tabular">{valor}</dd>
      {extra && <dd className="text-[0.75rem] text-muted tabular">{extra}</dd>}
    </div>
  );
}

/** Vídeo entregue: o último elo de acabamento pronto (som, legenda, câmeras); senão, o montado. */
function videoEntregue(videos: Trabalho["videos"], entregue: string | null | undefined): string | null {
  const todos = videos as Record<string, string | null | undefined>;
  const nome = entregue?.split("/")[1] ?? "montar";
  return todos[nome] ?? todos.montar ?? todos["montar-cenas"] ?? null;
}

function Palco({
  videos,
  entregue,
  ativo,
  estado,
  temIA,
  simulado,
}: {
  videos: Trabalho["videos"];
  entregue: string | null | undefined;
  ativo: boolean;
  estado: string;
  temIA: boolean;
  simulado: boolean;
}) {
  const novo = videoEntregue(videos, entregue);
  // Sem vídeo original (ex.: `criar`): só o vídeo novo, sem barra de comparação.
  const semOriginal = !videos.original && !videos.comparar;
  const fontes: Record<Modo, string | null | undefined> = {
    arrastar: videos.original && novo ? novo : null,
    comparar: videos.comparar,
    novo,
    original: videos.original,
  };
  const [modo, setModo] = useState<Modo>("arrastar");
  // Se o modo escolhido ainda não tem vídeo, mostra o melhor disponível.
  const efetivo: Modo =
    fontes[modo] ? modo : (["arrastar", "comparar", "novo", "original"] as Modo[]).find((m) => fontes[m]) ?? modo;
  const src = fontes[efetivo];
  const botoes: { id: Modo; rotulo: string }[] = (
    [
      { id: "arrastar", rotulo: "Antes e depois" },
      { id: "comparar", rotulo: "Lado a lado" },
      { id: "novo", rotulo: "Só o novo" },
      { id: "original", rotulo: "Só o original" },
    ] as { id: Modo; rotulo: string }[]
  ).filter((b) => !semOriginal || b.id === "novo");

  return (
    <section aria-label="Vídeo" className="overflow-hidden rounded-lg bg-stage">
      <div className="flex flex-wrap items-center justify-between gap-2 border-b border-stage-line px-3 py-2">
        <div role="radiogroup" aria-label="O que mostrar" className="flex rounded-md bg-black/30 p-0.5">
          {botoes.map((b) => (
            <button
              key={b.id}
              type="button"
              role="radio"
              aria-checked={efetivo === b.id}
              disabled={!fontes[b.id]}
              onClick={() => setModo(b.id)}
              className={`rounded px-3 py-1 text-sm font-semibold disabled:cursor-not-allowed disabled:opacity-40 ${
                efetivo === b.id ? "bg-white text-stage" : "text-slate-200 hover:text-white"
              }`}
            >
              {b.rotulo}
            </button>
          ))}
        </div>
        {efetivo === "comparar" && src && (
          <span className="text-[0.8rem] text-slate-300">À esquerda o original, à direita o novo.</span>
        )}
      </div>
      <div className="grid min-h-[16rem] place-items-center p-2">
        {efetivo === "arrastar" && src && videos.original ? (
          <div className="w-full">
            <ComparadorVideos antes={videos.original} depois={src} />
          </div>
        ) : src ? (
          <video
            key={src}
            src={src}
            controls
            preload="metadata"
            className="max-h-[62vh] w-auto max-w-full"
            aria-label={botoes.find((b) => b.id === efetivo)?.rotulo}
          />
        ) : (
          <p className="max-w-md px-4 py-10 text-center text-slate-300">
            {ativo
              ? "O vídeo aparece aqui quando todas as etapas estiverem prontas."
              : estado === "aguardando"
                ? "O vídeo será feito depois que você aprovar o que está esperando acima."
                : estado === "falhou"
                  ? "O vídeo não ficou pronto porque uma etapa deu erro."
                  : "Ainda não há vídeo para mostrar."}
          </p>
        )}
      </div>
      {novo && (
        <div className="flex flex-wrap items-start gap-x-4 gap-y-2 border-t border-stage-line px-3 py-2.5">
          <a
            href={novo}
            download
            className="btn btn-secondary btn-small shrink-0"
            title={simulado ? "Vídeo de teste: tem partes simuladas, não é de verdade" : undefined}
          >
            Baixar vídeo novo{simulado ? " (simulado)" : ""}
          </a>
          {temIA && <AvisoSeloIA escuro />}
        </div>
      )}
    </section>
  );
}

/** Aviso fixo junto de vídeo/quadro feito com IA: o selo da rede é com o fundador. */
function AvisoSeloIA({ escuro = false }: { escuro?: boolean }) {
  return (
    <p
      role="note"
      className={`min-w-[16rem] flex-1 rounded px-2.5 py-1.5 text-[0.8rem] leading-snug ${
        escuro ? "bg-amber-400/15 text-amber-100" : "border border-amber-400/40 bg-amber-400/10 text-amber-100"
      }`}
    >
      <strong className="font-semibold">Selo de IA.</strong> {AVISO_SELO_IA}
    </p>
  );
}

function Versoes({ atual, lote }: { atual: string; lote: Trabalho["lote"] }) {
  return (
    <section aria-labelledby="tit-versoes" className="space-y-2">
      <div className="flex flex-wrap items-baseline justify-between gap-2">
        <h2 id="tit-versoes" className="text-xl font-semibold">
          Versões deste pedido
        </h2>
        <p className="text-[0.82rem] text-muted">Mesmo pedido, resultados diferentes. Abra cada uma e aprove a que ficou melhor.</p>
      </div>
      <ul className="grid gap-3 [grid-template-columns:repeat(auto-fill,minmax(11rem,1fr))]">
        {lote.map((v) => {
          const esta = v.id === atual;
          const conteudo = (
            <>
              <div className="aspect-[4/5] bg-stage">
                {v.quadros[0] ? (
                  <img src={v.quadros[0]} alt={`Quadro-chave da versão ${v.versao}`} className="h-full w-full object-contain" />
                ) : (
                  <div className="grid h-full place-items-center text-[0.8rem] text-slate-400">Ainda sem quadro</div>
                )}
              </div>
              <div className="flex flex-col items-start gap-1 px-2.5 py-2">
                <span className="whitespace-nowrap font-display text-base font-semibold">Versão {v.versao}</span>
                <EstadoSelo estado={v.estado} naFila={v.na_fila} />
              </div>
            </>
          );
          return (
            <li key={v.id} className={`panel overflow-hidden ${esta ? "border-accent ring-2 ring-accent/30" : ""}`}>
              {esta ? (
                <div aria-current="page">{conteudo}</div>
              ) : (
                <Link to={`/trabalho/${v.id}`} className="block hover:bg-accent-soft/40" aria-label={`Abrir a versão ${v.versao}`}>
                  {conteudo}
                </Link>
              )}
            </li>
          );
        })}
      </ul>
    </section>
  );
}

/** Quadro original × quadro-chave de cada tomada, com a barra de arrastar. */
function QuadrosAntesDepois({
  porTomada,
  temIA,
  simulado,
}: {
  porTomada: [number, Map<string, Tarefa>][];
  temIA: boolean;
  simulado: boolean;
}) {
  const pares = porTomada
    .map(([indice, tarefas]) => ({
      indice,
      antes: tarefas.get("quadro0")?.resultado.imagem,
      depois: tarefas.get("quadro-chave")?.resultado.imagem,
    }))
    .filter((p): p is { indice: number; antes: string; depois: string } => !!p.antes && !!p.depois);
  const [escolhida, setEscolhida] = useState<number | null>(null);
  const par = pares.find((p) => p.indice === escolhida) ?? pares[0];
  if (!par) return null;
  return (
    <section aria-labelledby="tit-quadros" className="overflow-hidden rounded-lg bg-stage">
      <div className="flex flex-wrap items-center justify-between gap-2 border-b border-stage-line px-3 py-2">
        <h2 id="tit-quadros" className="text-base font-semibold text-white">
          Quadro-chave: antes e depois
        </h2>
        {pares.length > 1 && (
          <div role="radiogroup" aria-label="Qual tomada" className="flex flex-wrap rounded-md bg-black/30 p-0.5">
            {pares.map((p) => (
              <button
                key={p.indice}
                type="button"
                role="radio"
                aria-checked={p.indice === par.indice}
                onClick={() => setEscolhida(p.indice)}
                className={`rounded px-2.5 py-1 text-sm font-semibold tabular ${
                  p.indice === par.indice ? "bg-white text-stage" : "text-slate-200 hover:text-white"
                }`}
              >
                Tomada {p.indice + 1}
              </button>
            ))}
          </div>
        )}
      </div>
      <div className="p-3">
        <ComparadorImagens key={par.indice} antes={par.antes} depois={par.depois} titulo={`Tomada ${par.indice + 1}`} />
      </div>
      <div className="flex flex-wrap items-start gap-x-4 gap-y-2 border-t border-stage-line px-3 py-2.5">
        <a href={par.depois} download className="btn btn-secondary btn-small shrink-0">
          Baixar quadro novo{simulado ? " (simulado)" : ""}
        </a>
        {temIA && <AvisoSeloIA escuro />}
      </div>
    </section>
  );
}

function agruparPorTomada(tarefas: Tarefa[]): [number, Map<string, Tarefa>][] {
  const mapa = new Map<number, Map<string, Tarefa>>();
  for (const t of tarefas) {
    if (t.tomada == null) continue;
    if (!mapa.has(t.tomada)) mapa.set(t.tomada, new Map());
    mapa.get(t.tomada)?.set(nomeEtapa(t.chave), t);
  }
  return [...mapa.entries()].sort((a, b) => a[0] - b[0]);
}

function ultimoErro(t: Tarefa): string {
  for (let i = t.tentativas.length - 1; i >= 0; i--) {
    const e = t.tentativas[i]?.erro;
    if (e) return e;
  }
  return "";
}

function estadoDaTomada(tarefas: Tarefa[]): string {
  const est = tarefas.map((t) => t.estado);
  if (est.includes("falhou")) return "falhou";
  if (tarefas.some((t) => t.aguardando_aprovacao)) return "aguardando";
  if (est.includes("rodando")) return "rodando";
  if (est.includes("desatualizado")) return "desatualizado";
  if (est.includes("pendente")) return "pendente";
  return "concluido";
}

function CartaoTomada({
  indice,
  tarefas,
  tomada,
  catalogo,
  ativo,
  ocupado,
  onAprovar,
  onEntregar,
  onRefazer,
  onTentar,
}: {
  indice: number;
  tarefas: Map<string, Tarefa>;
  tomada: TomadaFonte | undefined;
  catalogo: ItemCatalogo[];
  ativo: boolean;
  ocupado: boolean;
  onAprovar: (chave: string) => void;
  onEntregar: (chave: string, imagem: File) => void;
  onRefazer: (chave: string, nota: string, provedor?: string) => void;
  onTentar: () => void;
}) {
  const quadro0 = tarefas.get("quadro0");
  const chave = tarefas.get("quadro-chave");
  const transformar = tarefas.get("transformar");
  const recorte = tarefas.get("recortar");
  const lista = ORDEM_ETAPAS.map((n) => tarefas.get(n)).filter((x): x is Tarefa => !!x);
  const estado = estadoDaTomada(lista);
  // Juiz automático (SPEC-008): o portão do quadro fica na conferência que aprovou.
  const juizes = JUIZES_DO_QUADRO.map((n) => tarefas.get(n)).filter((x): x is Tarefa => !!x);
  const portaoJuiz = juizes.find((j) => j.aguardando_aprovacao && j.aprovada_pelo_conferente);
  const aguardando = !!chave?.aguardando_aprovacao || !!portaoJuiz;
  const falhas = lista.filter((x) => x.estado === "falhou");
  const [corrigindo, setCorrigindo] = useState(false);

  const imgOriginal = quadro0?.resultado.imagem;
  const imgChave = chave?.resultado.imagem;
  // O clipe "ajustado" é o gerado já com o som e a duração do original; é o melhor para assistir.
  const videoNovo = tarefas.get("ajustar")?.resultado.video ?? transformar?.resultado.video;

  return (
    <li
      className={`panel flex flex-col overflow-hidden ${
        aguardando ? "border-violet-400 ring-2 ring-violet-400/30" : estado === "falhou" ? "border-red-400/40" : ""
      }`}
    >
      <div className="flex items-center justify-between gap-2 border-b border-line px-3 py-2">
        <h3 className="font-semibold">
          Tomada {indice + 1}
          {tomada && (
            <span className="ml-2 text-[0.8rem] font-normal text-muted tabular">
              {relogio(tomada.inicio)} a {relogio(tomada.fim)}
            </span>
          )}
        </h3>
        <EstadoSelo estado={estado} />
      </div>

      {/* Quadro original × quadro-chave (ou recorte × vídeo novo, sem personagem) */}
      <div className="grid grid-cols-2 gap-px bg-line">
        {chave ? (
          <>
            <Miniatura titulo="Original" img={imgOriginal} />
            <Miniatura titulo="Quadro-chave" img={imgChave} destaque={aguardando} />
          </>
        ) : (
          <>
            <Miniatura titulo="Original" video={recorte?.resultado.video} />
            <Miniatura titulo="Novo" video={videoNovo} />
          </>
        )}
      </div>

      <div className="flex flex-1 flex-col gap-2 p-3">
        <ul className="space-y-1 text-[0.85rem]">
          {lista.map((x) => (
            <li key={x.chave} className="flex items-center gap-2">
              <PontoEstado estado={x.aguardando_aprovacao ? "aguardando" : x.estado} />
              <span className="flex-1">{rotuloEtapa(x.chave)}</span>
              <span className="text-muted">
                {x.aguardando_aprovacao ? "Esperando sua aprovação" : rotuloEstado(x.estado)}
                {x.portao && x.aprovada && x.estado === "concluido" ? ", aprovado" : ""}
              </span>
            </li>
          ))}
        </ul>

        {juizes.map((j) => (
          <JuizDoQuadro key={j.chave} juiz={j} />
        ))}

        {lista
          .filter((x) => x.nota)
          .map((x) => (
            <p key={x.chave} className="rounded bg-paper px-2 py-1 text-[0.8rem]">
              <span className="text-muted">Correção pedida ({rotuloEtapa(x.chave).toLowerCase()}):</span> {x.nota}
            </p>
          ))}

        {falhas.map((x) => (
          <div key={x.chave} className="rounded border border-red-400/25 bg-red-400/10 px-2 py-1.5 text-[0.82rem] text-red-200">
            <strong>{rotuloEtapa(x.chave)} deu erro.</strong> {ultimoErro(x) || "Sem detalhe do motivo."}
          </div>
        ))}

        {chave && videoNovo && (
          <details className="text-[0.85rem]">
            <summary className="cursor-pointer text-muted">Ver o vídeo novo desta tomada</summary>
            <video src={videoNovo} controls preload="none" className="mt-1 w-full rounded bg-stage" />
          </details>
        )}

        <div className="mt-auto flex flex-wrap gap-2 pt-1">
          {aguardando && chave && (
            <button
              type="button"
              className="btn btn-approve btn-small"
              disabled={ocupado}
              onClick={() => onAprovar(portaoJuiz?.chave ?? chave.chave)}
            >
              Aprovar quadro
            </button>
          )}
          {falhas.length > 0 && !ativo && (
            <button type="button" className="btn btn-primary btn-small" disabled={ocupado} onClick={onTentar}>
              Tentar de novo
            </button>
          )}
          {!corrigindo && (
            <button
              type="button"
              className="btn btn-secondary btn-small"
              onClick={() => setCorrigindo(true)}
              disabled={!transformar && !chave}
            >
              Pedir correção
            </button>
          )}
          {chave && !ativo && (
            <label
              className="btn btn-secondary btn-small cursor-pointer"
              title="Envie um quadro-chave feito em outra ferramenta. O resultado fica marcado como Externo."
            >
              Entregar quadro pronto
              <input
                type="file"
                accept="image/png,image/jpeg,image/webp"
                className="sr-only"
                disabled={ocupado}
                onChange={(e) => {
                  const arquivo = e.target.files?.[0];
                  if (arquivo) onEntregar(chave.chave, arquivo);
                  e.target.value = "";
                }}
              />
            </label>
          )}
        </div>

        {corrigindo && (
          <FormCorrecao
            indice={indice}
            chave={chave}
            transformar={transformar}
            catalogo={catalogo}
            ativo={ativo}
            ocupado={ocupado}
            onCancelar={() => setCorrigindo(false)}
            onEnviar={(tarefa, nota, provedor) => {
              onRefazer(tarefa, nota, provedor);
              setCorrigindo(false);
            }}
          />
        )}
      </div>
    </li>
  );
}

/** Nota do juiz automático no cartão da tomada: aprovado/reprovado, motivo e tentativa. */
function JuizDoQuadro({ juiz }: { juiz: Tarefa }) {
  const ultima = [...juiz.tentativas].reverse().find((a) => a.estado === "concluido" && a.veredito);
  const v = ultima?.veredito;
  const ehRosto = nomeEtapa(juiz.chave) === "conferir-rosto";
  const simuladoNome = ultima?.evidencia === "simulado";
  const nome = simuladoNome
    ? "juiz simulado, sem custo"
    : ehRosto
      ? "juiz do rosto, grátis"
      : "juiz por IA, pago";
  if (!v) {
    return (
      <p className="rounded bg-paper px-2 py-1 text-[0.8rem] text-muted">
        {nome}: {juiz.estado === "rodando" ? "olhando o quadro…" : "ainda não olhou o quadro."}
      </p>
    );
  }
  const casas = ehRosto ? 2 : 1;
  const simulado = v.juiz === "simulado" || simuladoNome;
  const refazendo = !v.aprovado && !juiz.aguardando_aprovacao && juiz.estado !== "concluido";
  const naoMedido = v.medido === false;
  const tentativa = v.tentativa_conferida ?? null;
  return (
    <div
      className={`rounded border px-2 py-1.5 text-[0.82rem] ${
        v.aprovado ? "border-emerald-400/40 bg-emerald-400/10 text-emerald-100" : "border-red-400/25 bg-red-400/10 text-red-200"
      }`}
      data-testid="juiz-do-quadro"
    >
      <p>
        <strong>
          {v.aprovado ? "Aprovado pelo juiz" : naoMedido ? "O juiz não conseguiu medir" : "Reprovado pelo juiz"}
        </strong>{" "}
        <span className="text-[0.78rem] opacity-80">({nome})</span>
      </p>
      <p className="tabular">
        {v.nota != null ? `Nota ${v.nota.toFixed(casas)}` : "Sem nota"}
        {v.limiar != null && ` · mínimo ${v.limiar.toFixed(casas)}`}
        {tentativa != null && ` · tentativa ${tentativa} de até ${juiz.max_tentativas}`}
      </p>
      {v.motivo && <p className="mt-0.5">{v.motivo}</p>}
      {v.defeitos && v.defeitos.length > 0 && (
        <ul className="mt-0.5 list-inside list-disc">
          {v.defeitos.slice(0, 4).map((d) => (
            <li key={d}>{d}</li>
          ))}
        </ul>
      )}
      {refazendo && (
        <p className="mt-0.5 font-semibold">Refazendo o quadro sozinho, com este motivo.</p>
      )}
      {simulado && (
        <p className="mt-0.5 font-semibold">Juiz simulado: ninguém olhou a imagem de verdade.</p>
      )}
      {v.aprovado && juiz.aguardando_aprovacao && (
        <p className="mt-0.5 text-[0.78rem]">Agora falta você olhar e aprovar.</p>
      )}
    </div>
  );
}

function Miniatura({
  titulo,
  img,
  video,
  destaque,
}: {
  titulo: string;
  img?: string | null;
  video?: string | null;
  destaque?: boolean;
}) {
  return (
    <figure className="relative bg-stage">
      <div className="aspect-[4/5] w-full">
        {img ? (
          <a href={img} target="_blank" rel="noreferrer" title="Abrir em tamanho real">
            <img src={img} alt={titulo} className="h-full w-full object-contain" loading="lazy" />
          </a>
        ) : video ? (
          <video src={video} controls preload="metadata" className="h-full w-full object-contain" aria-label={titulo} />
        ) : (
          <div className="grid h-full place-items-center text-[0.8rem] text-slate-400">Ainda não</div>
        )}
      </div>
      <figcaption
        className={`absolute left-1.5 top-1.5 rounded px-1.5 py-0.5 text-[0.72rem] font-semibold ${
          destaque ? "bg-violet-600 text-white" : "bg-black/60 text-white"
        }`}
      >
        {titulo}
      </figcaption>
    </figure>
  );
}

function FormCorrecao({
  indice,
  chave,
  transformar,
  catalogo,
  ativo,
  ocupado,
  onCancelar,
  onEnviar,
}: {
  indice: number;
  chave: Tarefa | undefined;
  transformar: Tarefa | undefined;
  catalogo: ItemCatalogo[];
  ativo: boolean;
  ocupado: boolean;
  onCancelar: () => void;
  onEnviar: (tarefa: string, nota: string, provedor?: string) => void;
}) {
  const alvos = [chave, transformar].filter((x): x is Tarefa => !!x);
  const [alvo, setAlvo] = useState(alvos[0]?.chave ?? "");
  const [nota, setNota] = useState("");
  const [modelo, setModelo] = useState("");
  const tarefa = alvos.find((a) => a.chave === alvo);
  const opcoes = useMemo(() => (tarefa ? opcoesDe(catalogo, tarefa.capacidade) : []), [catalogo, tarefa]);
  const atual = tarefa?.provedor_escolhido;

  function enviar(e: FormEvent) {
    e.preventDefault();
    if (!alvo) return;
    onEnviar(alvo, nota.trim(), modelo || undefined);
  }

  const idBase = `corr-${indice}`;
  return (
    <form onSubmit={enviar} className="space-y-2.5 rounded-md border border-line bg-paper p-2.5">
      {alvos.length > 1 && (
        <fieldset>
          <legend className="mb-1 text-[0.85rem] font-semibold">O que refazer</legend>
          <div className="space-y-1 text-[0.85rem]">
            {alvos.map((a) => (
              <label key={a.chave} className="flex items-start gap-2">
                <input
                  type="radio"
                  name={`${idBase}-alvo`}
                  checked={alvo === a.chave}
                  onChange={() => {
                    setAlvo(a.chave);
                    setModelo("");
                  }}
                  className="mt-0.5 accent-[var(--color-accent)]"
                />
                <span>
                  {nomeEtapa(a.chave) === "quadro-chave"
                    ? "O quadro-chave (e depois o vídeo desta tomada)"
                    : "Só o vídeo desta tomada"}
                </span>
              </label>
            ))}
          </div>
        </fieldset>
      )}
      <div>
        <label htmlFor={`${idBase}-nota`} className="mb-1 block text-[0.85rem] font-semibold">
          O que corrigir
        </label>
        <textarea
          id={`${idBase}-nota`}
          className="input min-h-[4.5rem] text-[0.9rem]"
          value={nota}
          onChange={(e) => setNota(e.target.value)}
          placeholder="Ex.: corrija a mão, deixe o sorriso mais natural"
        />
      </div>
      <div>
        <label htmlFor={`${idBase}-modelo`} className="mb-1 block text-[0.85rem] font-semibold">
          Modelo <span className="font-normal text-muted">(opcional)</span>
        </label>
        <select id={`${idBase}-modelo`} className="input text-[0.9rem]" value={modelo} onChange={(e) => setModelo(e.target.value)}>
          <option value="">Manter o mesmo{atual ? ` (${atual})` : ""}</option>
          {opcoes.map((o) => (
            <option key={o.id} value={o.id}>
              {o.modelo ?? o.id}
              {ehSimulado(o.id, o.provedor) ? " — simulação, sem IA" : ""}
              {` (${o.estado})`}
            </option>
          ))}
        </select>
      </div>
      {ativo && <p className="text-[0.8rem] text-amber-200">Espere o trabalho terminar para pedir a correção.</p>}
      <div className="flex gap-2">
        <button type="submit" className="btn btn-primary btn-small" disabled={ativo || ocupado || !alvo}>
          Enviar correção
        </button>
        <button type="button" className="btn btn-secondary btn-small" onClick={onCancelar}>
          Cancelar
        </button>
      </div>
    </form>
  );
}

function Historico({ tarefas }: { tarefas: Tarefa[] }) {
  const comTentativas = tarefas.filter((t) => t.tentativas.length > 0);
  return (
    <details className="panel">
      <summary className="cursor-pointer px-4 py-3 font-display text-lg font-semibold">
        Histórico de tentativas{" "}
        <span className="text-sm font-normal text-muted">
          ({comTentativas.reduce((s, t) => s + t.tentativas.length, 0)} no total)
        </span>
      </summary>
      <div className="space-y-1 border-t border-line p-3">
        {comTentativas.length === 0 && <p className="text-sm text-muted">Nenhuma tentativa ainda.</p>}
        {comTentativas.map((t) => (
          <details key={t.chave} className="rounded border border-line">
            <summary className="flex cursor-pointer flex-wrap items-center gap-2 px-3 py-1.5 text-sm">
              <PontoEstado estado={t.estado} />
              <span className="font-semibold">
                {t.tomada != null ? `Tomada ${t.tomada + 1}, ` : ""}
                {rotuloEtapa(t.chave).toLowerCase()}
              </span>
              <span className="text-muted">
                {t.tentativas.length} {t.tentativas.length === 1 ? "tentativa" : "tentativas"}
              </span>
            </summary>
            <div className="overflow-x-auto border-t border-line">
              <table className="w-full text-left text-[0.82rem]">
                <thead className="bg-paper text-muted">
                  <tr>
                    <th scope="col" className="px-3 py-1.5 font-semibold">Nº</th>
                    <th scope="col" className="px-3 py-1.5 font-semibold">Versão</th>
                    <th scope="col" className="px-3 py-1.5 font-semibold">Modelo</th>
                    <th scope="col" className="px-3 py-1.5 font-semibold">Evidência</th>
                    <th scope="col" className="px-3 py-1.5 font-semibold">Resultado</th>
                    <th scope="col" className="px-3 py-1.5 text-right font-semibold">Tempo</th>
                    <th scope="col" className="px-3 py-1.5 text-right font-semibold">Custo</th>
                    <th scope="col" className="px-3 py-1.5 font-semibold">Quando</th>
                    <th scope="col" className="px-3 py-1.5 font-semibold">Erro</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-line">
                  {t.tentativas.map((a) => (
                    <tr key={a.numero} className="align-top">
                      <td className="px-3 py-1.5 tabular">{a.numero}</td>
                      <td className="px-3 py-1.5 tabular">{a.versao_trabalho + 1}</td>
                      <td className="px-3 py-1.5">
                        {a.modelo || a.provedor}
                        {a.modelo_versao && <span className="text-muted"> ({a.modelo_versao})</span>}
                      </td>
                      <td className="px-3 py-1.5">{a.evidencia && <EvidenciaSelo evidencia={a.evidencia} />}</td>
                      <td className="px-3 py-1.5">{rotuloEstado(a.estado)}</td>
                      <td className="px-3 py-1.5 text-right tabular">{duracao(a.segundos)}</td>
                      <td
                        className="px-3 py-1.5 text-right tabular"
                        title={
                          typeof a.base_custo?.aviso === "string"
                            ? a.base_custo.aviso
                            : typeof a.base_custo?.tipo === "string" && a.pago
                              ? `Base do custo: ${a.base_custo.tipo}`
                              : undefined
                        }
                      >
                        {a.pago && <span className="mr-1 rounded bg-amber-600 px-1 text-[0.7rem] font-bold text-white">pago</span>}
                        {a.ficticio ? (
                          <span className="text-muted" title="Custo de mentira da simulação: não é gasto.">
                            fictício
                          </span>
                        ) : (
                          <>
                            {brl(a.custo_brl)}
                            <div className="text-muted">{usd(a.custo_usd)}</div>
                            {a.custo_usd > 0 && ROTULO_BASE_CUSTO[baseDoCusto(a.base_custo)] && (
                              <div className="whitespace-nowrap text-[0.72rem] text-muted">
                                {ROTULO_BASE_CUSTO[baseDoCusto(a.base_custo)]}
                              </div>
                            )}
                          </>
                        )}
                      </td>
                      <td className="whitespace-nowrap px-3 py-1.5 text-muted">{data(a.iniciou_em)}</td>
                      <td className="max-w-[24rem] px-3 py-1.5 text-red-200">{a.erro}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </details>
        ))}
      </div>
    </details>
  );
}
