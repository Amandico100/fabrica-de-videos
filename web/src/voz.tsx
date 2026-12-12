// Voz do personagem (Biblioteca → personagem): a amostra guardada, as finalistas, enviar uma
// amostra, criar a voz pela descrição e converter uma gravação para esta voz. Tudo que liga a
// placa alugada mostra a estimativa e o teto ANTES, e só cria depois da confirmação.
import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { api, type EstadoVoz, type EstimativaVoz, type RespostaConverterVoz } from "./api";
import { GravadorAudio } from "./fala";
import { brl, usd } from "./texto";
import { Erro, EvidenciaSelo, mensagem, useCarregar } from "./ui";

export const TEXTO_VOZ_NATURAL =
  "O jeito mais natural: você grava a fala e a fábrica troca só o timbre. Voz criada do texto soa sintética.";

function urlAudio(id: string | null | undefined): string | null {
  return id ? `/api/artefatos/${encodeURIComponent(id)}` : null;
}

function numeroUsd(texto: string): number | null {
  const n = Number(texto.trim().replace(/\s|US\$/g, "").replace(",", "."));
  return texto.trim() && Number.isFinite(n) && n > 0 ? n : null;
}

/** A estimativa da placa, em palavras: previsto, teto e o que é. */
function CaixaEstimativa({ e, titulo }: { e: EstimativaVoz; titulo: string }) {
  return (
    <div className="space-y-1 rounded-[10px] border border-amber-400/40 bg-amber-400/10 p-3 text-sm text-amber-50">
      <p className="font-semibold">
        {titulo}: cerca de {brl(e.previsto_brl)} ({usd(e.previsto_usd)}). Teto: {usd(e.teto_usd)}.
      </p>
      {e.simulado && <p className="font-semibold text-red-200">Simulação: nada de IA roda e nada é cobrado.</p>}
      {e.o_que_e && <p className="text-[0.82rem]">{e.o_que_e}</p>}
      {e.texto && <p className="text-[0.8rem] text-amber-100/90">{e.texto}</p>}
      <p className="text-[0.78rem] text-amber-100/80">
        Quase tudo é o custo de ligar a placa. A placa é apagada antes de passar do teto.
      </p>
    </div>
  );
}

export function BlocoVoz({ personagemId }: { personagemId: string }) {
  const voz = useCarregar(() => api.vozPersonagem(personagemId), [personagemId]);
  const v: EstadoVoz | null = voz.dados;
  const criando = v?.criacao?.estado === "rodando" || (!!v?.criacao?.trabalho && !v.criacao.colhida && !v.criacao.estado);
  const { recarregar } = voz;
  useEffect(() => {
    if (!criando) return;
    const h = window.setInterval(() => void recarregar(), 5000);
    return () => window.clearInterval(h);
  }, [criando, recarregar]);
  const [aba, setAba] = useState<"" | "enviar" | "criar" | "converter">("");
  const [erro, setErro] = useState<string | null>(null);
  const [aviso, setAviso] = useState<string | null>(null);
  const [escolhendo, setEscolhendo] = useState<string | null>(null);

  return (
    <section aria-labelledby="tit-voz" className="panel space-y-4 p-4">
      <div className="flex flex-wrap items-baseline justify-between gap-2">
        <h2 id="tit-voz" className="text-lg font-semibold">
          Voz
        </h2>
        <span className="text-[0.8rem] text-muted">vale para todo vídeo deste personagem</span>
      </div>
      <p className="rounded-md border border-accent/40 bg-accent-soft/50 px-3 py-2 text-sm">{TEXTO_VOZ_NATURAL}</p>

      {voz.erro && !v && <Erro>Não consegui ler a voz: {voz.erro}</Erro>}
      {voz.carregando && !v && <p className="text-sm text-muted">Carregando a voz…</p>}

      {v && (
        <div className="space-y-2">
          {v.tem_amostra ? (
            <div className="space-y-2 rounded-[10px] border border-line bg-paper p-3">
              <div className="flex flex-wrap items-center gap-2 text-sm">
                <span className="font-semibold">Voz guardada</span>
                {v.origem && <span className="text-muted">({v.origem})</span>}
                {v.evidencia && <EvidenciaSelo evidencia={v.evidencia} />}
              </div>
              {urlAudio(v.amostra) && <audio controls src={urlAudio(v.amostra)!} className="w-full" aria-label="Ouvir a voz do personagem" />}
              {v.descricao && <p className="text-[0.8rem] text-muted">Descrição: {v.descricao}</p>}
              {v.aviso ? (
                <p className="text-[0.84rem] text-amber-200">Atenção à qualidade: {v.aviso}</p>
              ) : (
                <p className="text-[0.82rem] text-emerald-200">A conferência grátis não achou problema (nem abafada, nem curta).</p>
              )}
            </div>
          ) : (
            <p className="text-sm text-amber-200">
              Este personagem ainda não tem voz. Envie de 10 a 30 segundos de fala limpa, ou crie a voz pela descrição.
            </p>
          )}

          {criando && (
            <p role="status" className="rounded-md border border-sky-400/40 bg-sky-400/10 px-3 py-2 text-sm text-sky-100">
              Criando a voz pela descrição na placa alugada… a tela atualiza sozinha.
              {v.criacao?.trabalho && (
                <>
                  {" "}
                  <Link className="text-accent underline" to={`/trabalho/${v.criacao.trabalho}`}>
                    Acompanhar
                  </Link>
                </>
              )}
            </p>
          )}
          {v.criacao?.estado === "falhou" || v.criacao?.estado === "parado" ? (
            <p className="text-sm text-red-200">A criação da voz não terminou: {v.criacao.erro}</p>
          ) : null}
          {v.criacao?.aviso && <p className="text-sm font-semibold text-red-200">{v.criacao.aviso}</p>}

          {v.finalistas.length > 0 && (
            <div className="space-y-2">
              <p className="text-sm font-semibold">Finalistas: ouça e escolha</p>
              <ul className="grid gap-2 md:grid-cols-2 xl:grid-cols-3">
                {v.finalistas.map((f) => (
                  <li key={f.amostra} className={`space-y-1.5 rounded-[10px] border p-2.5 text-sm ${f.atual ? "border-accent ring-1 ring-accent/40" : "border-line"}`}>
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <span className="font-semibold">{f.nome.replace("tomada_", "Tomada ")}</span>
                      {f.atual ? (
                        <span className="rounded-full bg-accent-fill px-2 py-0.5 text-[0.72rem] font-bold text-white">em uso</span>
                      ) : (
                        f.escolhida_pela_fabrica && <span className="text-[0.72rem] text-muted">a mais limpa pela medida</span>
                      )}
                    </div>
                    <audio controls src={urlAudio(f.amostra)!} className="w-full" aria-label={`Ouvir ${f.nome}`} />
                    <p className="text-[0.75rem] text-muted">{f.origem}</p>
                    {f.qualidade?.aviso && <p className="text-[0.75rem] text-amber-200">{f.qualidade.aviso}</p>}
                    {!f.atual && (
                      <button
                        type="button"
                        className="btn btn-secondary btn-small w-full"
                        disabled={!!escolhendo}
                        onClick={async () => {
                          setEscolhendo(f.amostra);
                          setErro(null);
                          try {
                            voz.definir(await api.escolherVoz(personagemId, f.amostra));
                            setAviso("Pronto: esta é a voz do personagem agora.");
                          } catch (e) {
                            setErro(mensagem(e));
                          } finally {
                            setEscolhendo(null);
                          }
                        }}
                      >
                        {escolhendo === f.amostra ? "Trocando…" : "Usar esta"}
                      </button>
                    )}
                  </li>
                ))}
              </ul>
            </div>
          )}
        </div>
      )}

      <Erro onFechar={() => setErro(null)}>{erro}</Erro>
      {aviso && <p role="status" className="text-sm text-emerald-200">{aviso}</p>}

      <div role="tablist" aria-label="O que fazer com a voz" className="flex flex-wrap gap-2 border-t border-line pt-3">
        {(
          [
            ["enviar", "Enviar uma amostra de voz"],
            ["criar", "Criar a voz por descrição"],
            ["converter", "Converter uma gravação para esta voz"],
          ] as const
        ).map(([id, rotulo]) => (
          <button
            key={id}
            type="button"
            role="tab"
            aria-selected={aba === id}
            className={`btn btn-small ${aba === id ? "btn-primary" : "btn-secondary"}`}
            onClick={() => {
              setAba(aba === id ? "" : id);
              setErro(null);
              setAviso(null);
            }}
          >
            {rotulo}
          </button>
        ))}
      </div>

      {aba === "enviar" && (
        <EnviarAmostra
          personagemId={personagemId}
          onFeito={async (msg) => {
            setAviso(msg);
            setAba("");
            await voz.recarregar();
          }}
        />
      )}
      {aba === "criar" && (
        <CriarPorDescricao
          personagemId={personagemId}
          onCriado={async () => {
            setAviso("A criação começou. As finalistas aparecem aqui quando terminar.");
            setAba("");
            await voz.recarregar();
          }}
        />
      )}
      {aba === "converter" &&
        (v?.tem_amostra ? (
          <ConverterGravacao personagemId={personagemId} />
        ) : (
          <p className="text-sm text-amber-200">Primeiro o personagem precisa de uma voz (envie uma amostra ou crie pela descrição).</p>
        ))}
    </section>
  );
}

function EnviarAmostra({ personagemId, onFeito }: { personagemId: string; onFeito: (msg: string) => Promise<void> }) {
  const [ocupado, setOcupado] = useState(false);
  const [erro, setErro] = useState<string | null>(null);
  return (
    <div className="space-y-2">
      <p className="text-[0.84rem] text-muted">
        De 10 a 30 segundos de fala limpa: lugar quieto, sem música, celular perto da boca. A fábrica confere de graça se ficou
        abafada ou curta antes de guardar. Esta gravação vira o timbre do personagem.
      </p>
      <GravadorAudio
        ocupado={ocupado}
        rotuloUsar="Guardar como voz do personagem"
        onUsar={async (f) => {
          setOcupado(true);
          setErro(null);
          try {
            const r = await api.enviarVoz(personagemId, f);
            await onFeito(r.aviso ? `Voz guardada, com um aviso: ${r.aviso}` : "Voz guardada. A conferência não achou problema.");
          } catch (e) {
            setErro(mensagem(e));
          } finally {
            setOcupado(false);
          }
        }}
      />
      <Erro>{erro}</Erro>
    </div>
  );
}

function CriarPorDescricao({ personagemId, onCriado }: { personagemId: string; onCriado: () => Promise<void> }) {
  const [descricao, setDescricao] = useState("");
  const [teto, setTeto] = useState("");
  const [est, setEst] = useState<{ e: EstimativaVoz; para: string } | null>(null);
  const [ocupado, setOcupado] = useState(false);
  const [erro, setErro] = useState<string | null>(null);

  async function estimar() {
    setOcupado(true);
    setErro(null);
    try {
      const r = await api.criarVoz(personagemId, { descricao: descricao.trim(), teto_placa_usd: numeroUsd(teto), so_estimar: true });
      setEst({ e: r.estimativa, para: r.para_que_serve ?? "" });
      if (!teto) setTeto(String(r.estimativa.teto_usd).replace(".", ","));
    } catch (e) {
      setErro(mensagem(e));
    } finally {
      setOcupado(false);
    }
  }

  async function criar() {
    const t = numeroUsd(teto);
    if (t == null) return setErro("Escreva o teto em dólares, maior que zero.");
    if (!window.confirm(`Criar a voz agora? Previsto cerca de ${brl(est!.e.previsto_brl)}; a fábrica não deixa passar de ${usd(t)}.`)) return;
    setOcupado(true);
    setErro(null);
    try {
      await api.criarVoz(personagemId, { descricao: descricao.trim(), teto_placa_usd: t });
      await onCriado();
    } catch (e) {
      setErro(mensagem(e));
    } finally {
      setOcupado(false);
    }
  }

  return (
    <div className="space-y-2">
      <p className="text-[0.84rem] text-muted">
        A fábrica desenha o timbre pela sua descrição numa placa alugada (3 tomadas; a mais limpa vira a voz, as outras ficam
        para você ouvir). Paga uma vez por personagem. Serve de timbre para a troca de voz: a naturalidade vem da gravação.
      </p>
      <label className="block text-sm">
        <span className="field-label">Como é a voz</span>
        <textarea
          className="input min-h-[4rem]"
          value={descricao}
          onChange={(e) => {
            setDescricao(e.target.value);
            setEst(null);
          }}
          placeholder="Ex.: mulher de 30 anos, voz quente e calma, sotaque paulista, gravação limpa de estúdio"
        />
      </label>
      <div className="flex flex-wrap items-end gap-2">
        <button type="button" className="btn btn-secondary btn-small" disabled={ocupado || descricao.trim().length < 5} onClick={() => void estimar()}>
          {ocupado && !est ? "Calculando…" : "Ver o custo antes"}
        </button>
        {est && (
          <>
            <label className="text-sm">
              <span className="field-label">Teto (US$)</span>
              <input className="input w-28 tabular" inputMode="decimal" value={teto} onChange={(e) => setTeto(e.target.value)} />
            </label>
            <button type="button" className="btn btn-primary btn-small" disabled={ocupado} onClick={() => void criar()}>
              {ocupado ? "Criando…" : `Criar a voz (cerca de ${brl(est.e.previsto_brl)})`}
            </button>
          </>
        )}
      </div>
      {est && <CaixaEstimativa e={est.e} titulo="Criar a voz" />}
      {est?.para && <p className="text-[0.8rem] text-muted">Para que serve: {est.para}.</p>}
      <Erro>{erro}</Erro>
    </div>
  );
}

function ConverterGravacao({ personagemId }: { personagemId: string }) {
  const [arquivo, setArquivo] = useState<File | null>(null);
  const [previa, setPrevia] = useState<RespostaConverterVoz | null>(null);
  const [teto, setTeto] = useState("");
  const [ocupado, setOcupado] = useState(false);
  const [erro, setErro] = useState<string | null>(null);
  const [trabalho, setTrabalho] = useState<string | null>(null);

  async function estimar(f: File) {
    setOcupado(true);
    setErro(null);
    setArquivo(f);
    try {
      const r = await api.converterVoz(personagemId, f, true);
      setPrevia(r);
      setTeto(String(r.estimativa.teto_usd).replace(".", ","));
    } catch (e) {
      setErro(mensagem(e));
    } finally {
      setOcupado(false);
    }
  }

  async function converter() {
    const t = numeroUsd(teto);
    if (!arquivo || !previa) return;
    if (t == null) return setErro("Escreva o teto em dólares, maior que zero.");
    if (!window.confirm(`Converter agora? Previsto cerca de ${brl(previa.estimativa.previsto_brl)}; a fábrica não deixa passar de ${usd(t)}.`)) return;
    setOcupado(true);
    setErro(null);
    try {
      const r = await api.converterVoz(personagemId, arquivo, false, t);
      setTrabalho(r.trabalho ?? null);
    } catch (e) {
      setErro(mensagem(e));
    } finally {
      setOcupado(false);
    }
  }

  if (trabalho) {
    return (
      <p role="status" className="rounded-md border border-emerald-400/40 bg-emerald-400/10 px-3 py-2 text-sm text-emerald-100">
        Conversão começou.{" "}
        <Link className="text-accent underline" to={`/trabalho/${trabalho}`}>
          Acompanhar e ouvir o resultado
        </Link>
      </p>
    );
  }

  return (
    <div className="space-y-2">
      <p className="text-[0.84rem] text-muted">
        Grave a fala do vídeo do seu jeito (ritmo e emoção ficam os seus). A fábrica confere a gravação de graça, mostra o custo
        e só converte depois que você confirmar.
      </p>
      {!previa && <GravadorAudio ocupado={ocupado} rotuloUsar="Conferir e ver o custo" onUsar={estimar} />}
      {previa && (
        <>
          <CaixaEstimativa e={previa.estimativa} titulo="Converter esta gravação" />
          {previa.avisos.length > 0 ? (
            <ul className="space-y-1 text-[0.84rem] text-amber-200">
              {previa.avisos.map((a) => (
                <li key={a}>Atenção: {a}</li>
              ))}
            </ul>
          ) : (
            <p className="text-[0.82rem] text-emerald-200">A gravação passou na conferência grátis (nem abafada, nem com ruído, nem curta).</p>
          )}
          <div className="flex flex-wrap items-end gap-2">
            <label className="text-sm">
              <span className="field-label">Teto (US$)</span>
              <input className="input w-28 tabular" inputMode="decimal" value={teto} onChange={(e) => setTeto(e.target.value)} />
            </label>
            <button type="button" className="btn btn-primary btn-small" disabled={ocupado} onClick={() => void converter()}>
              {ocupado ? "Começando…" : `Converter (cerca de ${brl(previa.estimativa.previsto_brl)})`}
            </button>
            <button
              type="button"
              className="btn btn-ghost btn-small"
              disabled={ocupado}
              onClick={() => {
                setPrevia(null);
                setArquivo(null);
              }}
            >
              Usar outra gravação
            </button>
          </div>
        </>
      )}
      <Erro>{erro}</Erro>
    </div>
  );
}
