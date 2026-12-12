// Blocos da central de comando (Início): o que o mercado está dizendo, a placa alugada (saldo e
// máquina esquecida ligada) e o aviso de receita que não carregou.
import { useState } from "react";
import { Link } from "react-router-dom";
import { BotaoAcaoMercado } from "./acaoMercado";
import { api, type ResumoMercado } from "./api";
import { Esqueleto } from "./componentes";
import { data, limparMotivo, nomeDaRede, primeiraMaiuscula, usd } from "./texto";
import { Erro, mensagem, useCarregar } from "./ui";

function numero(n: number | null | undefined): string {
  return n == null ? "—" : Math.round(n).toLocaleString("pt-BR");
}

/** Miniatura do item do mercado: a guardada pela fábrica, depois a da fonte, depois o título. */
function MiniaturaMercado({ id, miniatura, titulo, proporcao, rede }: { id: string; miniatura?: string | null; titulo: string; proporcao: string; rede?: string }) {
  // A fábrica só tem a miniatura guardada quando a fonte não mandou um endereço de fora
  // (sem miniatura ou com endereço de fora, pedir a guardada só dava erro 404).
  const guardada = !miniatura || miniatura.startsWith("http") ? null : `/api/inteligencia/miniaturas/${encodeURIComponent(id)}`;
  const opcoes = [guardada, miniatura].filter(
    (x): x is string => !!x && (x.startsWith("/api/") || x.startsWith("http")),
  );
  const [tentativa, setTentativa] = useState(0);
  const src = opcoes[tentativa];
  return (
    <div className={`relative shrink-0 overflow-hidden rounded-[8px] bg-stage ${proporcao}`}>
      {src ? (
        <img
          src={src}
          alt=""
          loading="lazy"
          referrerPolicy="no-referrer"
          onError={() => setTentativa((t) => t + 1)}
          className="h-full w-full object-cover"
        />
      ) : rede ? (
        <div className="grid h-full place-items-center bg-[radial-gradient(120%_80%_at_30%_15%,rgba(139,92,246,0.3),transparent_60%)] px-1 text-center text-[0.62rem] font-semibold leading-tight text-white/85">
          {rede}
        </div>
      ) : (
        <div className="grid h-full place-items-center px-1 text-center text-[0.6rem] leading-tight text-faint">{titulo.slice(0, 40)}</div>
      )}
    </div>
  );
}

const ROTULO_SITUACAO_FONTE: Record<string, string> = {
  funcionando: "funcionando",
  barrada: "barrada pelo site",
  esperando_chave: "esperando chave",
  com_erro: "com erro",
  nao_varrida: "ainda não varrida",
  paga: "paga (desligada)",
  instavel: "instável",
};

export function MercadoNoInicio() {
  const resumo = useCarregar(() => api.resumoMercado(), []);
  const r: ResumoMercado | null = resumo.dados;
  const vazio = !!r && r.nichos.length + r.produtos.length + r.videos.length === 0;

  return (
    <section aria-labelledby="tit-mercado" className="space-y-4">
      <div className="flex flex-wrap items-baseline justify-between gap-3">
        <h2 id="tit-mercado" className="text-[1.2rem] font-semibold">
          O que o mercado está dizendo
        </h2>
        <Link to="/mercado" className="text-sm font-semibold text-accent hover:underline">
          Abrir o Mercado
        </Link>
      </div>

      {resumo.erro && !r && (
        <Erro>
          Não consegui ler o resumo do mercado: {resumo.erro} Abra o Mercado e clique em “Varrer agora”; se o erro continuar,
          atualize a fábrica.
        </Erro>
      )}
      {resumo.carregando && !r && (
        <div role="status" aria-label="Carregando o mercado" className="grid gap-4 lg:grid-cols-3">
          {[0, 1, 2].map((i) => (
            <Esqueleto key={i} className="h-48" />
          ))}
        </div>
      )}
      {vazio && (
        <div className="panel flex flex-wrap items-center justify-between gap-3 p-4">
          <p className="text-sm text-muted">
            {r.ultima_varredura
              ? "A última varredura não trouxe nada que ainda valha. Rode outra para ver nichos, produtos e vídeos em alta."
              : "Ainda não há varredura do mercado. Ela olha o que vende e o que viraliza no Brasil e lá fora, de graça."}
          </p>
          <Link to="/mercado" className="btn btn-primary btn-small">
            Varrer agora
          </Link>
        </div>
      )}

      {r && !vazio && (
        <div className="grid gap-4 lg:grid-cols-3">
          <div className="panel space-y-3 p-4">
            <h3 className="font-display text-base font-semibold">Nichos com procura</h3>
            {r.nichos.length === 0 && <p className="text-sm text-muted">Nenhum nicho sugerido nesta leitura.</p>}
            <ul className="space-y-3">
              {r.nichos.map((n) => (
                <li key={n.nicho} className="space-y-1.5 border-b border-line pb-3 last:border-0 last:pb-0">
                  <div className="flex items-baseline justify-between gap-2">
                    <span className="font-semibold">{primeiraMaiuscula(n.nicho)}</span>
                    <span className="text-[0.75rem] text-muted tabular" title="Soma dos sinais: só para comparar entre si; não é venda">
                      {n.pontos.toLocaleString("pt-BR")} pontos
                    </span>
                  </div>
                  <p className="text-[0.84rem] leading-snug text-muted">{limparMotivo(n.motivo)}</p>
                  {n.formato && <p className="text-[0.78rem] text-muted">Formato que combina: {n.formato}</p>}
                  <BotaoAcaoMercado acao={n.acao} />
                </li>
              ))}
            </ul>
          </div>

          <div className="panel space-y-3 p-4">
            <h3 className="font-display text-base font-semibold">Produtos em alta</h3>
            {r.produtos.length === 0 && <p className="text-sm text-muted">Nenhum produto em alta nesta leitura.</p>}
            <ul className="space-y-3">
              {r.produtos.map((p) => {
                const a = p.acao && p.acao.tipo === "criar_oferta" ? p.acao : null;
                return (
                  <li key={p.id} className="flex gap-3 border-b border-line pb-3 last:border-0 last:pb-0">
                    <MiniaturaMercado id={p.id} miniatura={p.miniatura} titulo={p.titulo} proporcao="h-16 w-16" />
                    <div className="min-w-0 flex-1 space-y-1">
                      <p className="line-clamp-2 text-[0.88rem] font-semibold leading-snug">{p.titulo}</p>
                      <p className="text-[0.75rem] text-muted">
                        {p.fonte}
                        {a?.vendas_30_dias != null && (
                          <>
                            {" "}
                            · {numero(a.vendas_30_dias)} vendas em 30 dias{" "}
                            <span className="rounded bg-amber-400/20 px-1 text-[0.68rem] font-semibold text-amber-200">
                              {a.vendas_rotulo ?? "estimado pela fonte"}
                            </span>
                          </>
                        )}
                      </p>
                      <p className="text-[0.8rem] leading-snug text-muted">{limparMotivo(p.motivo)}</p>
                      <BotaoAcaoMercado acao={p.acao} />
                    </div>
                  </li>
                );
              })}
            </ul>
          </div>

          <div className="panel space-y-3 p-4">
            <h3 className="font-display text-base font-semibold">Vídeos para modelar</h3>
            {r.videos.length === 0 && <p className="text-sm text-muted">Nenhum vídeo curto acima do normal nesta leitura.</p>}
            <ul className="space-y-3">
              {r.videos.map((v) => (
                <li key={v.id} className="flex gap-3 border-b border-line pb-3 last:border-0 last:pb-0">
                  <MiniaturaMercado
                    id={v.id}
                    miniatura={v.miniatura}
                    titulo={v.titulo}
                    proporcao="h-20 w-[3.4rem]"
                    rede={nomeDaRede(v.acao && "url" in v.acao ? v.acao.url : "", v.acao && "plataforma" in v.acao ? (v.acao.plataforma as string | null) : null)}
                  />
                  <div className="min-w-0 flex-1 space-y-1">
                    <p className="line-clamp-2 text-[0.88rem] font-semibold leading-snug">{v.titulo || "Vídeo sem título"}</p>
                    <p className="text-[0.75rem] text-muted">
                      {[v.autor, v.fonte].filter(Boolean).join(", ")}
                      {v.visualizacoes != null && ` · ${numero(v.visualizacoes)} visualizações`}
                      {v.duracao != null && ` · ${Math.round(v.duracao)} s`}
                    </p>
                    <p className="text-[0.8rem] leading-snug text-muted">{limparMotivo(v.motivo)}</p>
                    <BotaoAcaoMercado acao={v.acao} />
                  </div>
                </li>
              ))}
            </ul>
          </div>
        </div>
      )}

      {r && (
        <div className="text-[0.8rem] text-muted">
          {r.ultima_varredura ? `Última varredura: ${data(r.ultima_varredura.terminada_em)}` : "Nenhuma varredura ainda"}
          {r.ultimo_dia_com_dados ? `; dados até ${r.ultimo_dia_com_dados}` : ""}. Fontes: {r.fontes.funcionando} funcionando,{" "}
          {r.fontes.barradas} barradas pelo site, {r.fontes.esperando_chave} esperando chave
          {r.fontes.com_erro > 0 ? `, ${r.fontes.com_erro} com erro` : ""}
          {r.fontes.nao_varridas > 0 ? `, ${r.fontes.nao_varridas} ainda não varridas` : ""}.{" "}
          {r.sairam_do_ranking > 0 && `${r.sairam_do_ranking} ${r.sairam_do_ranking === 1 ? "item saiu" : "itens saíram"} do ranking (não vieram na última leitura). `}
          Números de venda são “estimado pela fonte”, não venda conferida.
          {r.fontes.detalhe.length > 0 && (
            <details className="mt-1">
              <summary className="cursor-pointer text-accent">Ver fonte por fonte</summary>
              <ul className="mt-1 grid gap-x-4 sm:grid-cols-2">
                {r.fontes.detalhe.map((f) => (
                  <li key={f.id}>
                    {f.nome}: <span className={f.situacao === "funcionando" ? "text-emerald-200" : ""}>{ROTULO_SITUACAO_FONTE[f.situacao] ?? f.situacao}</span>
                  </li>
                ))}
              </ul>
            </details>
          )}
        </div>
      )}
    </section>
  );
}

/** Saldo da placa alugada e alerta de máquina da fábrica ligada cobrando. */
export function PlacaNoInicio() {
  const estado = useCarregar(() => api.estadoPlaca(), []);
  const [apagando, setApagando] = useState(false);
  const [erro, setErro] = useState<string | null>(null);
  const [resultado, setResultado] = useState<string | null>(null);
  const e = estado.dados;
  const sobras = e?.sobras_da_fabrica ?? [];

  async function apagar() {
    if (!window.confirm(`Apagar agora ${sobras.length === 1 ? "a máquina" : `as ${sobras.length} máquinas`} da fábrica no RunPod? Só apaga as que a fábrica criou (nome começando com "fabrica-").`)) return;
    setApagando(true);
    setErro(null);
    setResultado(null);
    try {
      const r = await api.limparPlaca();
      const partes = [
        r.apagadas.length ? `Apaguei ${r.apagadas.length}.` : "",
        r.falhas.length ? `Não consegui apagar ${r.falhas.length}: ${r.falhas.map((f) => f.erro).join("; ")}.` : "",
        r.erro ?? "",
        r.o_que_fazer ? `O que fazer: ${r.o_que_fazer}.` : "",
      ].filter(Boolean);
      setResultado(partes.join(" ") || "Nada para apagar.");
      await estado.recarregar();
    } catch (err) {
      setErro(mensagem(err));
    } finally {
      setApagando(false);
    }
  }

  return (
    <section aria-labelledby="tit-placa-inicio" className={`panel p-4 ${sobras.length ? "border-2 border-red-500 bg-red-500/10" : ""}`}>
      <div className="flex items-baseline justify-between gap-2">
        <h2 id="tit-placa-inicio" className="text-base font-semibold">
          Placa alugada
        </h2>
        <button type="button" className="text-[0.78rem] text-accent hover:underline" disabled={estado.carregando} onClick={() => void estado.recarregar()}>
          {estado.carregando ? "Conferindo…" : "Conferir de novo"}
        </button>
      </div>
      {estado.erro && !e && <p className="mt-2 text-sm text-red-200">Não consegui conferir a placa: {estado.erro}</p>}
      {estado.carregando && !e && <p className="mt-2 text-sm text-muted">Conferindo a conta…</p>}
      {e && !e.tem_chave && (
        <p className="mt-2 text-sm text-muted">
          Sem a chave do RunPod nesta fábrica: nada roda na placa e nada é cobrado. {e.o_que_fazer ? `Para ligar: ${e.o_que_fazer}.` : ""}
        </p>
      )}
      {e?.tem_chave && (
        <>
          <p className="mt-2 font-display text-[1.9rem] leading-none tabular">{e.saldo_usd != null ? usd(e.saldo_usd) : "—"}</p>
          <p className="mt-1 text-[0.82rem] text-muted">de saldo no RunPod (consulta grátis)</p>
          {sobras.length > 0 ? (
            <div role="alert" className="mt-3 space-y-2">
              <p className="text-sm font-semibold text-red-100">
                Há {sobras.length === 1 ? "uma máquina da fábrica ligada" : `${sobras.length} máquinas da fábrica ligadas`} cobrando
                por hora.
              </p>
              {e.aviso && <p className="text-[0.82rem] text-red-100">{e.aviso}</p>}
              <ul className="text-[0.78rem] text-red-100">
                {sobras.map((m) => (
                  <li key={m.id}>
                    {m.nome} ({m.estado})
                  </li>
                ))}
              </ul>
              <button type="button" className="btn btn-small w-full bg-red-600 font-semibold text-white hover:bg-red-500" disabled={apagando} onClick={() => void apagar()}>
                {apagando ? "Apagando…" : "Apagar agora"}
              </button>
            </div>
          ) : (
            <p className="mt-3 text-[0.82rem] text-emerald-200">
              {e.zero ? "Nenhuma máquina nem disco na conta: nada cobrando." : "Nenhuma máquina da fábrica ligada."}
            </p>
          )}
          {!sobras.length && e.aviso && <p className="mt-2 text-[0.8rem] text-amber-200">{e.aviso}</p>}
          {(e.erros ?? []).length > 0 && <p className="mt-1 text-[0.75rem] text-muted">Detalhe: {e.erros!.join("; ")}</p>}
        </>
      )}
      {erro && <p className="mt-2 text-sm text-red-200">{erro}</p>}
      {resultado && <p role="status" className="mt-2 text-sm text-emerald-200">{resultado}</p>}
    </section>
  );
}

/** Receita que não carregou: aparece no topo do Início. */
export function AvisoReceitasComErro() {
  const saude = useCarregar(() => api.saude(), []);
  const erros = Object.entries(saude.dados?.receitas_com_erro ?? {});
  if (!erros.length) return null;
  return (
    <div role="alert" className="rounded-[12px] border-2 border-red-400/60 bg-red-400/10 px-4 py-3 text-sm text-red-100">
      <p className="font-semibold">
        {erros.length === 1 ? "Um formato não carregou" : `${erros.length} formatos não carregaram`}: os vídeos dele não podem ser
        criados até isso ser corrigido.
      </p>
      <ul className="mt-1 space-y-0.5 text-[0.82rem]">
        {erros.map(([modulo, erro]) => (
          <li key={modulo}>
            <span className="font-semibold">{modulo}</span>: {erro}
          </li>
        ))}
      </ul>
      <p className="mt-1 text-[0.8rem]">O que fazer: avise o Claude (líder técnico) com esta mensagem; o resto da fábrica segue funcionando.</p>
    </div>
  );
}
