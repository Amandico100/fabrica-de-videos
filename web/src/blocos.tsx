// Peças da criação por blocos (fabrica/api_blocos.py): a tira de blocos, o custo do plano, a lista
// de problemas que a fábrica devolve e o corte de tomadas à mão.
import { useState, type FormEvent } from "react";
import { api, type BlocoPlano, type CortesFonte, type RespostaPlanoBlocos, type TipoBloco } from "./api";
import { brl, relogio, usd } from "./texto";
import { mensagem } from "./ui";

export const NIVEIS: { id: string; nome: string; texto: string }[] = [
  { id: "rascunho", nome: "Rascunho", texto: "Mais rápido e barato, para conferir a ideia." },
  { id: "padrao", nome: "Padrão", texto: "O nível de sempre para postar." },
  { id: "maximo", nome: "Máximo", texto: "Mais tempo de placa, mais acabamento." },
];

export function nomeDoNivel(id: string | null | undefined): string {
  return NIVEIS.find((n) => n.id === id)?.nome ?? "Padrão";
}

/** Nome do tipo de bloco para o dono (a API manda; isto é só o que mostrar se faltar). */
const NOME_TIPO: Record<string, string> = {
  fala_para_camera: "Fala para a câmera",
  produto_na_mao: "Produto na mão",
  close_do_produto: "Close do produto",
  tela_de_aplicativo: "Tela de aplicativo",
  cartela_de_texto: "Cartela de texto",
  antes_e_depois: "Antes e depois",
  b_roll: "Imagem de apoio",
  cena_gerada: "Cena gerada",
};

export function nomeDoTipo(id: string, tipos?: TipoBloco[] | null): string {
  return tipos?.find((t) => t.id === id)?.nome ?? NOME_TIPO[id] ?? id;
}

/** Tira das mensagens da fábrica os ids crus (exemplos ofr_…, o id interno da entrada, "t000"). */
export function semIds(texto: string): string {
  return texto
    .replace(/\s*\(ex\.: (?:ofr|of|art|src|ref|chr)_[^)]*\)/g, "")
    .replace(/'\s\([a-z][a-z0-9_]*\)/g, "'")
    .replace(/(bloco|tomada) 't(\d{3})'/g, (_m, _p, n: string) => `bloco da tomada ${Number(n) + 1}`)
    .replace(/O formato '[a-z0-9_]+'/g, "O formato");
}

/** Erro da fábrica em lista legível: "tem 3 problemas:\n- a\n- b" vira um título e itens. */
export function ListaDeErros({ texto, titulo = "Não dá para seguir assim." }: { texto: string | null; titulo?: string }) {
  if (!texto) return null;
  const linhas = semIds(texto)
    .split("\n")
    .map((l) => l.trim())
    .filter(Boolean);
  const itens = linhas.filter((l) => l.startsWith("- ")).map((l) => l.slice(2));
  const cabeca = linhas.filter((l) => !l.startsWith("- ")).join(" ");
  return (
    <div role="alert" className="rounded-md border border-red-400/40 bg-red-400/10 px-3 py-2 text-sm text-red-200">
      <p className="font-semibold">{titulo}</p>
      {cabeca && <p className="mt-0.5">{cabeca}</p>}
      {itens.length > 0 && (
        <ul className="mt-1.5 list-disc space-y-0.5 pl-5">
          {itens.map((i) => (
            <li key={i}>{i}</li>
          ))}
        </ul>
      )}
    </div>
  );
}

/** A sequência de blocos como uma tira (largura pela duração), com o que cada um é. */
export function TiraDeBlocos({
  blocos,
  tipos,
  pendentes = [],
}: {
  blocos: BlocoPlano[];
  tipos: TipoBloco[] | null;
  pendentes?: string[];
}) {
  const total = blocos.reduce((s, b) => s + (Number(b.duracao_s) || 0), 0);
  return (
    <div className="space-y-2">
      <ol className="flex gap-1 overflow-x-auto pb-1" aria-label="Sequência de blocos">
        {blocos.map((b, i) => {
          const tipo = tipos?.find((t) => t.id === b.tipo);
          const gratis = tipo ? tipo.gratis : true;
          const pendente = pendentes.includes(b.tipo);
          const dur = Number(b.duracao_s) || 0;
          return (
            <li
              key={`${b.id ?? i}-${i}`}
              style={{ flexGrow: Math.max(dur, 0.5), flexBasis: 0 }}
              className={`min-w-[7.5rem] rounded-[10px] border p-2 text-[0.8rem] ${
                pendente
                  ? "border-red-400/50 bg-red-400/10"
                  : gratis
                    ? "border-line bg-paper"
                    : "border-violet-400/50 bg-violet-400/10"
              }`}
            >
              <span className="flex items-baseline justify-between gap-1">
                <span className="font-semibold leading-tight">{nomeDoTipo(b.tipo, tipos)}</span>
                <span className="shrink-0 tabular text-muted">{dur.toLocaleString("pt-BR")} s</span>
              </span>
              {b.texto?.tela && <span className="mt-1 block leading-snug">“{b.texto.tela}”</span>}
              <span
                className={`mt-1.5 inline-block rounded-full px-1.5 text-[0.7rem] font-semibold ring-1 ring-inset ${
                  pendente
                    ? "text-red-200 ring-red-400/50"
                    : gratis
                      ? "text-emerald-200 ring-emerald-400/40"
                      : "text-violet-200 ring-violet-400/50"
                }`}
              >
                {pendente ? "ainda não construído" : gratis ? "grátis" : "animado (placa)"}
              </span>
            </li>
          );
        })}
      </ol>
      <p className="text-[0.85rem] text-muted tabular">
        {blocos.length} {blocos.length === 1 ? "bloco" : "blocos"}, {total.toLocaleString("pt-BR", { maximumFractionDigits: 1 })} s
        no total
      </p>
    </div>
  );
}

/** Custo previsto do plano (antes de criar). Grátis = "R$ 0,00 · feito nesta máquina". */
export function CustoDoPlano({
  estimativa,
  nivel,
  animado,
  versoes = 1,
}: {
  estimativa: RespostaPlanoBlocos["estimativa"] | null;
  nivel: string;
  animado: boolean;
  versoes?: number;
}) {
  if (!estimativa) return null;
  const motor = estimativa.motor;
  const erroConferencia = estimativa.conferencia && !estimativa.conferencia.ok ? estimativa.conferencia.erro : null;
  let numero: string;
  let detalhe: string;
  if (estimativa.calculada && (estimativa.usd ?? 0) === 0 && !animado) {
    numero = "R$ 0,00";
    detalhe = "feito nesta máquina, sem placa nem serviço pago";
  } else if (motor) {
    numero = motor.total_usd > 0 ? usd(motor.total_usd) : "R$ 0,00";
    detalhe =
      motor.total_usd > 0
        ? `cerca de ${brl(motor.total_brl)} por vídeo, nível ${nomeDoNivel(nivel)}`
        : `nível ${nomeDoNivel(nivel)}`;
  } else {
    numero = "a calcular";
    detalhe = estimativa.texto || "o custo sai quando o plano for conferido num projeto";
  }
  const porVideo = motor && motor.total_usd > 0 ? motor.total_usd : 0;
  return (
    <section className="panel space-y-2 p-4" aria-labelledby="tit-custo-blocos">
      <h2 id="tit-custo-blocos" className="text-lg font-semibold">
        Custo antes de criar
      </h2>
      <p className="font-display text-[2rem] leading-none tabular" data-testid="custo-blocos">
        {numero}
      </p>
      <p className="text-[0.85rem] text-muted">{detalhe}</p>
      {versoes > 1 && porVideo > 0 && (
        <p className="text-[0.85rem] tabular">
          {versoes} versões: cerca de {usd(porVideo * versoes)} no total
        </p>
      )}
      {motor && motor.avisos.length > 0 && (
        <ul className="space-y-1 text-[0.82rem]">
          {motor.avisos.map((a) => (
            <li key={a} className="rounded border border-amber-400/40 bg-amber-400/10 px-2 py-1 text-amber-100">
              {a}
            </li>
          ))}
        </ul>
      )}
      {erroConferencia && (
        <ListaDeErros titulo="Falta acertar antes de criar:" texto={erroConferencia} />
      )}
    </section>
  );
}

/** Lê "11.35, 20,1; 30" em segundos. Devolve null se algum pedaço não for número. */
export function lerInstantes(texto: string): number[] | null {
  // Separadores: espaço, ponto e vírgula, vírgula seguida de espaço. "20,1" sozinho é decimal;
  // "11.35,20.1" (ponto e vírgula juntos) é lista.
  const pedacos = texto
    .split(/[;\s]+/)
    .flatMap((p) => {
      const limpo = p.replace(/^,+|,+$/g, "");
      if (!limpo) return [];
      if (limpo.includes(".") || (limpo.match(/,/g) ?? []).length > 1) return limpo.split(",");
      return [limpo];
    })
    .map((p) => p.trim())
    .filter(Boolean);
  const numeros = pedacos.map((p) => Number(p.replace(",", ".")));
  return numeros.length > 0 && numeros.every((n) => Number.isFinite(n)) ? numeros : null;
}

/**
 * Cortar tomadas à mão: quando o detector junta dois cortes secos (o produto na mão muda no meio),
 * o dono diz os segundos e a fábrica divide ali. Só antes do primeiro vídeo com esta fonte.
 */
export function CortarTomadas({ fonteId, onCortou }: { fonteId: string; onCortou?: (r: CortesFonte) => void }) {
  const [texto, setTexto] = useState("");
  const [erro, setErro] = useState<string | null>(null);
  const [resultado, setResultado] = useState<CortesFonte | null>(null);
  const [ocupado, setOcupado] = useState(false);

  async function cortar(e: FormEvent) {
    e.preventDefault();
    const instantes = lerInstantes(texto);
    if (!instantes) {
      setErro("Escreva os segundos separados por vírgula ou espaço, por exemplo: 11.35, 20.1");
      return;
    }
    setOcupado(true);
    setErro(null);
    try {
      const r = await api.cortarFonte(fonteId, instantes);
      setResultado(r);
      setTexto("");
      onCortou?.(r);
    } catch (err) {
      setErro(mensagem(err));
      setResultado(null);
    } finally {
      setOcupado(false);
    }
  }

  return (
    <form onSubmit={cortar} className="rounded-[10px] border border-line bg-paper p-3" aria-label="Cortar tomadas">
      <label htmlFor={`cortar-${fonteId}`} className="field-label">
        Cortar em (segundos)
      </label>
      <p className="-mt-0.5 mb-2 text-[0.8rem] text-muted">
        Quando uma tomada esconde um corte (a pessoa troca o produto na mão no meio), diga o segundo exato e a fábrica divide
        ali. Só dá antes de criar o primeiro vídeo com este vídeo de origem.
      </p>
      <div className="flex flex-wrap gap-2">
        <input
          id={`cortar-${fonteId}`}
          className="input max-w-xs tabular"
          inputMode="decimal"
          placeholder="Ex.: 11.35, 20.1"
          value={texto}
          onChange={(e) => setTexto(e.target.value)}
        />
        <button type="submit" className="btn btn-secondary" disabled={!texto.trim() || ocupado}>
          {ocupado ? "Cortando…" : "Cortar"}
        </button>
      </div>
      {erro && (
        <p role="alert" className="mt-2 rounded-md border border-red-400/40 bg-red-400/10 px-3 py-2 text-sm text-red-200">
          {erro}
        </p>
      )}
      {resultado && (
        <div className="mt-2 space-y-1.5 text-[0.84rem]" role="status">
          <p>
            {resultado.cortes_novos.length > 0
              ? `Cortado em ${resultado.cortes_novos.map((t) => relogio(t)).join(", ")}. Agora são ${resultado.tomadas} tomadas.`
              : "Nenhum corte novo: esses segundos já eram cortes."}
            {resultado.ignorados.length > 0 &&
              ` Já eram cortes (ignorados): ${resultado.ignorados.map((t) => relogio(t)).join(", ")}.`}
          </p>
          <ol className="flex flex-wrap gap-1.5">
            {resultado.lista.map((t) => (
              <li
                key={t.indice}
                className={`rounded px-2 py-0.5 tabular ${t.corte_manual ? "bg-accent-soft text-ink ring-1 ring-accent/50" : "bg-raised text-muted"}`}
              >
                {t.indice + 1}: {relogio(t.inicio)}–{relogio(t.fim)}
                {t.corte_manual && <span className="sr-only"> (corte seu)</span>}
              </li>
            ))}
          </ol>
        </div>
      )}
    </form>
  );
}
