// Estratégia de venda de um formato (SPEC-020 3.4.1): leitura bonita e, na campanha, troca
// campo a campo (PATCH /api/campanhas/{id} com `estrategia`). Nada aqui é inventado: o que a
// API não mandou não aparece.
import { useState, type ReactNode } from "react";
import { api, type Campanha, type Estrategia } from "./api";
import { Erro, mensagem } from "./ui";

const ROTULO_REDE: Record<string, string> = {
  tiktok: "TikTok",
  instagram: "Instagram",
  youtube: "YouTube",
  shopee: "Shopee",
  kwai: "Kwai",
  facebook: "Facebook",
  pinterest: "Pinterest",
  mercadolivre: "Mercado Livre",
  x: "X",
  threads: "Threads",
  padrao: "Qualquer rede",
};

export function nomeRede(r: string): string {
  return ROTULO_REDE[r] ?? r;
}

const ROTULO_CADENCIA: Record<string, string> = {
  conta_nova: "Conta nova",
  depois: "Depois do começo",
  horario_inicial: "Horário para começar",
  variacoes: "Variações",
};

const ROTULO_MEDICAO: Record<string, string> = {
  regua: "A régua",
  "24h": "Em 24 horas",
  "72h_promissor": "Em 72 horas: promissor",
  "7d_vencedor": "Em 7 dias: vencedor",
  vencedor_dispara: "Quando acha um vencedor",
  arquivar: "Quando desistir",
  aviso_nao_original: "Atenção",
};

function Bloco({ titulo, children }: { titulo: string; children: ReactNode }) {
  return (
    <section className="space-y-2">
      <h3 className="text-[1.05rem] font-semibold">{titulo}</h3>
      {children}
    </section>
  );
}

/** Faixa do vídeo, do primeiro ao último segundo: cada parte com o que entra nela. */
function Estrutura({ partes }: { partes: NonNullable<Estrategia["estrutura"]> }) {
  return (
    <ol className="grid gap-2 sm:grid-cols-[repeat(auto-fit,minmax(11rem,1fr))]">
      {partes.map((p, i) => (
        <li key={i} className="relative overflow-hidden rounded-[10px] border border-line bg-stage p-3">
          <span aria-hidden="true" className="absolute inset-x-0 top-0 h-1 bg-accent-fill" style={{ opacity: 0.45 + (0.55 * (i + 1)) / partes.length }} />
          <div className="flex items-baseline justify-between gap-2">
            <span className="font-display text-base font-semibold capitalize">{p.parte}</span>
            {p.segundos && <span className="font-display text-sm text-accent-strong tabular">{p.segundos} s</span>}
          </div>
          <p className="mt-1 text-[0.86rem] leading-snug text-muted">{p.o_que}</p>
        </li>
      ))}
    </ol>
  );
}

/** A estratégia inteira, para ler. `compacta` = dentro de um cartão de campanha. */
export function VisaoEstrategia({ e, compacta = false }: { e: Estrategia; compacta?: boolean }) {
  const redes = e.redes ?? [];
  return (
    <div className={compacta ? "space-y-5" : "space-y-8"}>
      {e.serve_para && (
        <p className={`${compacta ? "text-[0.95rem]" : "text-[1.15rem]"} max-w-[68ch] leading-relaxed`}>{e.serve_para}</p>
      )}
      {(e.nichos?.length || e.tipos_oferta?.length || e.duracao?.texto) && (
        <div className="flex flex-wrap gap-1.5 text-[0.8rem]">
          {e.duracao?.texto && (
            <span className="rounded-full bg-accent-soft px-2.5 py-0.5 font-semibold text-accent-strong">{e.duracao.texto}</span>
          )}
          {(e.nichos ?? []).map((n) => (
            <span key={n} className="rounded-full bg-raised px-2.5 py-0.5 text-ink ring-1 ring-line-strong">
              {n}
            </span>
          ))}
        </div>
      )}
      {e.estrutura && e.estrutura.length > 0 && (
        <Bloco titulo="Como o vídeo é montado">
          <Estrutura partes={e.estrutura} />
        </Bloco>
      )}
      <div className={`grid gap-6 ${compacta ? "" : "lg:grid-cols-2"}`}>
        {e.ganchos && e.ganchos.length > 0 && (
          <Bloco titulo="Ganchos (primeiros 3 segundos)">
            <ul className="space-y-1.5">
              {e.ganchos.map((g) => (
                <li key={g} className="rounded-[9px] border-l-2 border-accent bg-raised px-3 py-2 font-display text-[1.02rem]">
                  {g}
                </li>
              ))}
            </ul>
            {e.ganchos_regra && <p className="text-[0.84rem] text-muted">{e.ganchos_regra}</p>}
          </Bloco>
        )}
        {e.chamadas && e.chamadas.length > 0 && (
          <Bloco titulo="Chamadas para comprar">
            <ul className="space-y-1.5">
              {e.chamadas.map((c) => (
                <li key={c} className="rounded-[9px] border-l-2 border-emerald-400/70 bg-raised px-3 py-2 text-[0.95rem]">
                  {c}
                </li>
              ))}
            </ul>
          </Bloco>
        )}
      </div>
      {e.link_por_rede && Object.keys(e.link_por_rede).length > 0 && (
        <Bloco titulo="Onde vai o link, em cada rede">
          <dl className="divide-y divide-line overflow-hidden rounded-[10px] border border-line">
            {Object.entries(e.link_por_rede).map(([rede, texto]) => (
              <div key={rede} className="grid gap-1 px-3 py-2 sm:grid-cols-[9rem_1fr]">
                <dt className="font-semibold">{nomeRede(rede)}</dt>
                <dd className="text-[0.9rem] text-muted">{texto}</dd>
              </div>
            ))}
          </dl>
        </Bloco>
      )}
      {(redes.length > 0 || (e.cadencia && Object.keys(e.cadencia).length > 0)) && (
        <Bloco titulo="Redes e ritmo de postagem">
          {redes.length > 0 && (
            <p className="text-sm">
              <span className="text-muted">Redes: </span>
              {redes.map(nomeRede).join(", ")}
            </p>
          )}
          {e.cadencia && (
            <dl className="grid gap-2 sm:grid-cols-2">
              {Object.entries(e.cadencia).map(([k, v]) => (
                <div key={k} className="rounded-[9px] bg-raised px-3 py-2">
                  <dt className="text-[0.78rem] text-muted">{ROTULO_CADENCIA[k] ?? k}</dt>
                  <dd className="text-[0.9rem]">{v}</dd>
                </div>
              ))}
            </dl>
          )}
        </Bloco>
      )}
      {e.medicao && Object.keys(e.medicao).length > 0 && (
        <Bloco titulo="Como saber se deu certo">
          <ol className="space-y-2 border-l border-line-strong pl-4">
            {Object.entries(e.medicao)
              .filter(([k]) => !["marca", "fonte"].includes(k))
              .map(([k, v]) => (
                <li key={k} className="relative">
                  <span aria-hidden="true" className="absolute -left-[1.32rem] top-1.5 h-2 w-2 rounded-full bg-accent-fill" />
                  <span className="block text-[0.8rem] font-semibold text-accent-strong">{ROTULO_MEDICAO[k] ?? k}</span>
                  <span className="text-[0.9rem]">{v}</span>
                </li>
              ))}
          </ol>
          {(e.medicao.marca || e.medicao.fonte) && (
            <p className="text-[0.78rem] text-muted">
              {e.medicao.marca === "💭" ? "Números estimados (💭), a recalibrar com vídeos reais." : ""}
              {e.medicao.fonte ? ` Fonte: ${e.medicao.fonte}.` : ""}
            </p>
          )}
        </Bloco>
      )}
      {e.regras && e.regras.length > 0 && (
        <Bloco titulo="Regras que não se quebram">
          <ul className="list-disc space-y-1 pl-5 text-[0.9rem]">
            {e.regras.map((r) => (
              <li key={r}>{r}</li>
            ))}
          </ul>
        </Bloco>
      )}
    </div>
  );
}

// ------------------------------------------------------------------ troca na campanha

/** Campos que dá para trocar no painel com uma caixa de texto (lista = uma por linha). */
const EDITAVEIS: { campo: keyof Estrategia; rotulo: string; lista: boolean }[] = [
  { campo: "serve_para", rotulo: "Para que serve", lista: false },
  { campo: "ganchos", rotulo: "Ganchos (um por linha)", lista: true },
  { campo: "ganchos_regra", rotulo: "Regra dos ganchos", lista: false },
  { campo: "chamadas", rotulo: "Chamadas (uma por linha)", lista: true },
  { campo: "redes", rotulo: "Redes (uma por linha: tiktok, shopee, instagram…)", lista: true },
  { campo: "regras", rotulo: "Regras (uma por linha)", lista: true },
];

export function EstrategiaCampanha({ c }: { c: Campanha }) {
  const [atual, setAtual] = useState(c);
  const [editando, setEditando] = useState(false);
  const [valores, setValores] = useState<Record<string, string>>({});
  const [cadencia, setCadencia] = useState<Record<string, string>>({});
  const [erro, setErro] = useState<string | null>(null);
  const [ocupado, setOcupado] = useState(false);
  const e = atual.estrategia_efetiva;
  if (!e) return null;
  const trocados = Object.keys(atual.estrategia ?? {});

  function abrir() {
    const ef = atual.estrategia_efetiva ?? {};
    setValores(
      Object.fromEntries(
        EDITAVEIS.map(({ campo, lista }) => {
          const v = ef[campo];
          return [campo, lista ? (Array.isArray(v) ? v.join("\n") : "") : typeof v === "string" ? v : ""];
        }),
      ),
    );
    setCadencia({ ...(ef.cadencia ?? {}) });
    setEditando(true);
  }

  async function salvar(nova: Record<string, unknown> | null) {
    setOcupado(true);
    setErro(null);
    try {
      setAtual(await api.atualizarCampanha(atual.id, { estrategia: nova as Partial<Estrategia> | null }));
      setEditando(false);
    } catch (err) {
      setErro(mensagem(err));
    } finally {
      setOcupado(false);
    }
  }

  function montar(): Record<string, unknown> {
    const ef = atual.estrategia_efetiva ?? {};
    const nova: Record<string, unknown> = { ...(atual.estrategia ?? {}) };
    for (const { campo, lista } of EDITAVEIS) {
      const texto = (valores[campo] ?? "").trim();
      const valor = lista ? texto.split("\n").map((s) => s.trim()).filter(Boolean) : texto;
      const antes = ef[campo];
      if (JSON.stringify(valor) !== JSON.stringify(lista ? (antes ?? []) : (antes ?? ""))) nova[campo] = valor;
    }
    const mudouCadencia = Object.entries(cadencia).filter(([k, v]) => (ef.cadencia ?? {})[k] !== v);
    if (mudouCadencia.length) nova.cadencia = { ...((nova.cadencia as object) ?? {}), ...Object.fromEntries(mudouCadencia) };
    return nova;
  }

  return (
    <details className="rounded-[12px] border border-line bg-paper">
      <summary className="cursor-pointer px-4 py-3">
        <span className="font-display text-lg font-semibold">Estratégia de venda</span>{" "}
        <span className="text-sm text-muted">
          {trocados.length ? `(a do formato, com ${trocados.length} ${trocados.length === 1 ? "troca" : "trocas"} nesta campanha)` : "(a do formato)"}
        </span>
      </summary>
      <div className="space-y-4 border-t border-line p-4">
        <Erro>{erro}</Erro>
        {!editando ? (
          <>
            <div className="flex flex-wrap gap-2">
              <button type="button" className="btn btn-secondary btn-small" onClick={abrir}>
                Trocar nesta campanha
              </button>
              {trocados.length > 0 && (
                <button type="button" className="btn btn-ghost btn-small" disabled={ocupado} onClick={() => void salvar(null)}>
                  Voltar à do formato
                </button>
              )}
            </div>
            <VisaoEstrategia e={e} compacta />
          </>
        ) : (
          <form
            className="space-y-3"
            onSubmit={(ev) => {
              ev.preventDefault();
              void salvar(montar());
            }}
          >
            <p className="text-sm text-muted">Só o que você mudar fica nesta campanha; o resto continua igual ao formato.</p>
            {EDITAVEIS.map(({ campo, rotulo, lista }) => (
              <label key={campo} className="block">
                <span className="field-label">{rotulo}</span>
                <textarea
                  className="input min-h-[3rem]"
                  rows={lista ? 4 : 2}
                  value={valores[campo] ?? ""}
                  onChange={(ev) => setValores((v) => ({ ...v, [campo]: ev.target.value }))}
                />
              </label>
            ))}
            {Object.keys(cadencia).length > 0 && (
              <fieldset className="grid gap-2 sm:grid-cols-2">
                <legend className="field-label">Ritmo de postagem</legend>
                {Object.entries(cadencia).map(([k, v]) => (
                  <label key={k} className="block text-sm">
                    <span className="text-[0.8rem] text-muted">{ROTULO_CADENCIA[k] ?? k}</span>
                    <input className="input" value={v} onChange={(ev) => setCadencia((x) => ({ ...x, [k]: ev.target.value }))} />
                  </label>
                ))}
              </fieldset>
            )}
            <div className="flex gap-2">
              <button type="submit" className="btn btn-primary" disabled={ocupado}>
                {ocupado ? "Salvando…" : "Salvar a estratégia desta campanha"}
              </button>
              <button type="button" className="btn btn-secondary" onClick={() => setEditando(false)}>
                Cancelar
              </button>
            </div>
          </form>
        )}
      </div>
    </details>
  );
}
