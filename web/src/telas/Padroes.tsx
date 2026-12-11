// Aba "Padrões" do projeto (SPEC-016): o que vale para todo vídeo novo. Cada salvamento cria
// uma versão nova; vídeos já criados continuam na versão em que nasceram.

import { useEffect, useState, type FormEvent } from "react";
import { api, type CampoPadrao, type PadroesProjeto, type ProjetoCompleto } from "../api";
import { rotuloCapacidade, usd } from "../texto";
import { Carregando, Erro, mensagem, useCarregar } from "../ui";

type Valores = Record<string, unknown>;

// Etapas que aparecem em "Modelo preferido por etapa".
const ETAPAS_MODELO = ["image.keyframe", "video.replace_character", "image.generate", "text.script"];
const CAPACIDADE_DO_CAMPO: Record<string, string> = {
  "voz.provedor": "audio.speech",
  "juiz.provedor": "judge.vision",
};
// Roupa e cenário em cartões (três jeitos de cada).
const CARTOES = new Set(["roupa.modo", "cenario.modo"]);

export default function Padroes({ projeto, onMudou }: { projeto: ProjetoCompleto; onMudou: () => void }) {
  const slug = projeto.slug;
  const padroes = useCarregar(() => api.padroes(slug), [slug]);
  const catalogo = useCarregar(() => api.catalogo(), []);
  const biblioteca = useCarregar(() => api.referencias(slug), [slug]);
  const [valores, setValores] = useState<Valores>({});
  const [erro, setErro] = useState<string | null>(null);
  const [aviso, setAviso] = useState<string | null>(null);
  const [salvando, setSalvando] = useState(false);

  useEffect(() => {
    if (padroes.dados) setValores({ ...padroes.dados.valores });
  }, [padroes.dados]);

  if (padroes.erro && !padroes.dados) return <Erro>{padroes.erro}</Erro>;
  if (!padroes.dados) return <Carregando />;
  const d: PadroesProjeto = padroes.dados;

  const definir = (nome: string, valor: unknown) =>
    setValores((v) => {
      const novo = { ...v };
      if (valor === "" || valor === null || valor === undefined) delete novo[nome];
      else novo[nome] = valor;
      return novo;
    });

  async function salvar(e: FormEvent) {
    e.preventDefault();
    setSalvando(true);
    setErro(null);
    setAviso(null);
    try {
      const r = await api.salvarPadroes(slug, valores, d.versao);
      padroes.definir(r);
      setAviso(r.mensagem ?? `Padrões salvos (versão ${r.versao}).`);
      onMudou();
    } catch (err) {
      setErro(mensagem(err));
    } finally {
      setSalvando(false);
    }
  }

  const grupos: [string, CampoPadrao[]][] = [];
  for (const c of d.campos) {
    const g = grupos.find(([nome]) => nome === c.grupo);
    if (g) g[1].push(c);
    else grupos.push([c.grupo, [c]]);
  }

  return (
    <form onSubmit={salvar} className="grid items-start gap-5 lg:grid-cols-[minmax(0,1fr)_22rem]">
      <div className="space-y-4">
        <div>
          <h2 className="text-xl font-semibold">Padrões do projeto</h2>
          <p className="max-w-[70ch] text-sm text-muted">
            O que você definir aqui vale para todo vídeo novo deste projeto. Em cada vídeo dá para trocar qualquer item só
            para ele. Campo vazio usa o padrão da fábrica. Salvar cria uma versão nova: vídeos já criados não mudam.
          </p>
          <p className="mt-1 text-sm">
            Versão em vigor: <strong>{d.versao === 0 ? "nenhuma (padrões da fábrica)" : `versão ${d.versao}`}</strong>
          </p>
        </div>

        {d.avisos.length > 0 && (
          <ul role="alert" className="space-y-1 rounded-md border-2 border-red-400/40 bg-red-400/10 px-4 py-2 text-sm text-red-100">
            {d.avisos.map((a) => (
              <li key={a}>⚠ {a}</li>
            ))}
          </ul>
        )}

        {grupos.map(([grupo, campos]) => (
          <section key={grupo} className="panel space-y-3 p-4" aria-label={grupo}>
            <h3 className="font-display text-lg font-semibold">{grupo}</h3>
            {campos.map((c) => (
              <CampoDoPadrao
                key={c.nome}
                campo={c}
                valor={valores[c.nome]}
                onMudar={(v) => definir(c.nome, v)}
                projeto={projeto}
                padroes={d}
                catalogo={catalogo.dados ?? []}
                referencias={biblioteca.dados?.referencias ?? []}
                valores={valores}
              />
            ))}
          </section>
        ))}
      </div>

      <aside className="space-y-3 lg:sticky lg:top-16" aria-label="Travas e salvar">
        <section className="panel space-y-2 p-4" aria-labelledby="tit-travas">
          <h3 id="tit-travas" className="font-semibold">
            Travas (não são padrões)
          </h3>
          <p className="text-[0.82rem] text-muted">Valem sempre, em todo vídeo. Não dá para desligar aqui.</p>
          <ul className="space-y-1 text-sm">
            {d.travas.map((t) => (
              <li key={t.nome}>
                <span aria-hidden="true">🔒</span> {t.texto}
              </li>
            ))}
          </ul>
          <p className="text-[0.82rem] text-muted">Teto da instalação: {usd(d.teto_instalacao_usd)}</p>
        </section>
        <div className="panel space-y-2 p-4">
          <Erro>{erro}</Erro>
          {aviso && (
            <p role="status" className="rounded border border-emerald-400/40 bg-emerald-400/10 px-2.5 py-2 text-sm text-emerald-100">
              {aviso}
            </p>
          )}
          {d.trabalhos_em_versao_antiga.length > 0 && (
            <p className="text-[0.82rem] text-muted">
              {d.trabalhos_em_versao_antiga.length} vídeo(s) ainda não começados seguem numa versão anterior.
            </p>
          )}
          <button type="submit" className="btn btn-primary w-full py-2.5 text-base" disabled={salvando}>
            {salvando ? "Salvando…" : "Salvar padrões"}
          </button>
        </div>
      </aside>
    </form>
  );
}

function CampoDoPadrao({
  campo: c,
  valor,
  onMudar,
  projeto,
  padroes,
  catalogo,
  referencias,
  valores,
}: {
  campo: CampoPadrao;
  valor: unknown;
  onMudar: (v: unknown) => void;
  projeto: ProjetoCompleto;
  padroes: PadroesProjeto;
  catalogo: { id: string; capacidade: string; estado: string; modelo?: string }[];
  referencias: { id: string; tipo: string; nome: string }[];
  valores: Valores;
}) {
  const id = `pdr-${c.nome.replace(/\W+/g, "-")}`;
  const vazio = valor === undefined || valor === null || valor === "";
  const etiqueta = vazio ? (
    <span className="ml-2 text-[0.78rem] font-normal text-muted">padrão da fábrica</span>
  ) : null;
  const ajuda = c.ajuda ? <p className="field-help">{c.ajuda}</p> : null;

  if (CARTOES.has(c.nome)) {
    return (
      <fieldset>
        <legend className="field-label">
          {c.rotulo}
          {etiqueta}
        </legend>
        <div className="grid gap-2 sm:grid-cols-3">
          {c.opcoes.map((op, i) => (
            <label
              key={op}
              className={`cursor-pointer rounded-md border p-3 text-sm ${valor === op ? "border-accent bg-accent-soft/60" : "border-line"}`}
            >
              <input
                type="radio"
                name={id}
                value={op}
                checked={valor === op}
                onChange={() => onMudar(op)}
                className="mr-1.5 accent-[var(--color-accent)]"
              />
              {c.rotulos[i] ?? op}
            </label>
          ))}
        </div>
        {!vazio && (
          <button type="button" className="mt-1 text-[0.8rem] text-accent underline" onClick={() => onMudar(null)}>
            voltar ao padrão da fábrica
          </button>
        )}
      </fieldset>
    );
  }

  let controle;
  if (c.nome === "personagem_id") {
    controle = (
      <select id={id} className="input" value={String(valor ?? "")} onChange={(e) => onMudar(e.target.value)}>
        <option value="">Nenhum</option>
        {projeto.personagens.map((p) => (
          <option key={p.id} value={p.id}>
            {p.nome}
          </option>
        ))}
      </select>
    );
  } else if (c.nome === "ficha_versao") {
    const atual = padroes.ficha_atual;
    controle = (
      <>
        <input
          id={id}
          className="input w-28"
          inputMode="numeric"
          value={String(valor ?? "")}
          disabled={!valores.personagem_id}
          onChange={(e) => onMudar(e.target.value.trim() === "" ? null : Number(e.target.value))}
        />
        {atual != null && typeof valor === "number" && atual > valor && (
          <p className="field-help">
            Ficha v{valor} (há v{atual} —{" "}
            <button type="button" className="text-accent underline" onClick={() => onMudar(atual)}>
              Usar a v{atual}
            </button>
            )
          </p>
        )}
      </>
    );
  } else if (c.nome.endsWith(".referencia_id")) {
    const tipo = c.nome.split(".")[0];
    controle = (
      <select id={id} className="input" value={String(valor ?? "")} onChange={(e) => onMudar(e.target.value)}>
        <option value="">Nenhuma</option>
        {referencias
          .filter((r) => r.tipo === tipo)
          .map((r) => (
            <option key={r.id} value={r.id}>
              {r.nome || r.id}
            </option>
          ))}
      </select>
    );
  } else if (c.nome in CAPACIDADE_DO_CAMPO) {
    const capacidade = CAPACIDADE_DO_CAMPO[c.nome] ?? "";
    controle = <SelectModelo id={id} capacidade={capacidade} valor={valor} onMudar={onMudar} catalogo={catalogo} />;
  } else if (c.tipo === "mapa") {
    const mapa = (valor && typeof valor === "object" ? valor : {}) as Record<string, string>;
    controle = (
      <div className="space-y-2">
        {ETAPAS_MODELO.map((cap) => (
          <div key={cap} className="flex flex-wrap items-center gap-2">
            <label htmlFor={`${id}-${cap}`} className="w-48 text-sm">
              {rotuloCapacidade(cap)}
            </label>
            <SelectModelo
              id={`${id}-${cap}`}
              capacidade={cap}
              valor={mapa[cap]}
              catalogo={catalogo}
              onMudar={(v) => {
                const novo = { ...mapa };
                if (v) novo[cap] = String(v);
                else delete novo[cap];
                onMudar(Object.keys(novo).length ? novo : null);
              }}
            />
          </div>
        ))}
      </div>
    );
  } else if (c.tipo === "sim_nao") {
    controle = (
      <select
        id={id}
        className="input w-56"
        value={valor === true ? "sim" : valor === false ? "nao" : ""}
        onChange={(e) => onMudar(e.target.value === "" ? null : e.target.value === "sim")}
      >
        <option value="">Padrão da fábrica</option>
        <option value="sim">Sim</option>
        <option value="nao">Não</option>
      </select>
    );
  } else if (c.tipo === "opcao") {
    controle = (
      <select id={id} className="input" value={String(valor ?? "")} onChange={(e) => onMudar(e.target.value)}>
        <option value="">Padrão da fábrica</option>
        {c.opcoes.map((op, i) => (
          <option key={op} value={op}>
            {c.rotulos[i] ?? op}
          </option>
        ))}
      </select>
    );
  } else if (c.tipo === "numero" || c.tipo === "inteiro") {
    controle = (
      <input
        id={id}
        className="input w-40"
        inputMode="decimal"
        value={String(valor ?? "")}
        onChange={(e) => {
          const t = e.target.value.replace(",", ".").trim();
          onMudar(t === "" ? null : Number.isFinite(Number(t)) ? Number(t) : t);
        }}
      />
    );
  } else if (c.tipo === "lista") {
    controle = (
      <textarea
        id={id}
        className="input"
        rows={2}
        value={Array.isArray(valor) ? valor.join(", ") : ""}
        onChange={(e) => {
          const lista = e.target.value
            .split(",")
            .map((x) => x.trim())
            .filter(Boolean);
          onMudar(lista.length ? lista : null);
        }}
      />
    );
  } else {
    controle = <input id={id} className="input" value={String(valor ?? "")} onChange={(e) => onMudar(e.target.value)} />;
  }
  return (
    <div>
      <label htmlFor={id} className="field-label">
        {c.rotulo}
        {etiqueta}
      </label>
      {controle}
      {ajuda}
    </div>
  );
}

function SelectModelo({
  id,
  capacidade,
  valor,
  onMudar,
  catalogo,
}: {
  id: string;
  capacidade: string;
  valor: unknown;
  onMudar: (v: unknown) => void;
  catalogo: { id: string; capacidade: string; estado: string; modelo?: string }[];
}) {
  const opcoes = catalogo.filter((e) => e.capacidade === capacidade && e.estado !== "aposentado");
  return (
    <select id={id} className="input" value={String(valor ?? "")} onChange={(e) => onMudar(e.target.value || null)}>
      <option value="">Padrão da fábrica (campeão)</option>
      {opcoes.map((e) => (
        <option key={e.id} value={e.id}>
          {e.modelo ?? e.id}
          {e.estado === "bancada" || e.id.includes("simulado") ? " — SIMULADO / teste" : ""}
        </option>
      ))}
    </select>
  );
}
