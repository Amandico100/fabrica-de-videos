// Escolha amigável da voz (no lugar do campo de texto "id da voz"): vozes com nome e jeito,
// conforme quem fala, e o aviso de qual caminho soa mais natural.
import type { Campo, ItemCatalogo } from "./api";

interface OpcaoVoz {
  valor: string;
  nome: string;
  jeito: string;
}

/** Vozes prontas do Gemini (as que a fábrica usa; Kore é a padrão do catálogo). */
const VOZES_GEMINI: OpcaoVoz[] = [
  { valor: "Kore", nome: "Kore", jeito: "feminina, firme (a padrão)" },
  { valor: "Aoede", nome: "Aoede", jeito: "feminina, leve" },
  { valor: "Leda", nome: "Leda", jeito: "feminina, jovem" },
  { valor: "Zephyr", nome: "Zephyr", jeito: "feminina, clara" },
  { valor: "Puck", nome: "Puck", jeito: "masculina, animada" },
  { valor: "Charon", nome: "Charon", jeito: "masculina, de quem explica" },
  { valor: "Fenrir", nome: "Fenrir", jeito: "masculina, empolgada" },
];

/** ElevenLabs: a voz padrão do catálogo (George); outras entram colando o código. */
const VOZES_ELEVENLABS: OpcaoVoz[] = [{ valor: "JBFqnCBsd6RMkjVDRZzb", nome: "George", jeito: "masculina, calma (a padrão)" }];

function familia(provedor: string): "gemini" | "elevenlabs" | "outra" {
  if (/gemini/i.test(provedor)) return "gemini";
  if (/elevenlabs/i.test(provedor)) return "elevenlabs";
  return "outra";
}

export function EscolhaVoz({
  campo,
  valor,
  onMudar,
  provedor,
  catalogo,
}: {
  campo: Campo;
  valor: string;
  onMudar: (v: string) => void;
  /** Id do catálogo escolhido em "Quem fala". */
  provedor: string;
  catalogo: ItemCatalogo[];
}) {
  const fam = familia(provedor);
  const opcoes = fam === "gemini" ? VOZES_GEMINI : fam === "elevenlabs" ? VOZES_ELEVENLABS : [];
  const conhecida = valor === "" || opcoes.some((o) => o.valor === valor);
  const nomeQuemFala = catalogo.find((c) => c.id === provedor)?.modelo ?? "";
  const nome = `voz-${campo.nome}`;

  return (
    <fieldset className="space-y-2">
      <legend className="field-label">{campo.rotulo}</legend>
      <p className="rounded-md border border-line bg-paper px-3 py-2 text-[0.82rem] text-muted">
        <span className="font-semibold text-ink">Qual soa mais natural?</span> Entre as vozes criadas do texto, a do ElevenLabs
        (escolha em “Quem fala”); a do Gemini é a mais barata. Toda voz criada do texto soa um pouco sintética: o jeito mais
        natural é você gravar a fala e a fábrica trocar só o timbre (no Apresentador de IA e na “Fala nova” do Refazer vídeo).
      </p>
      {!provedor && <p className="text-[0.82rem] text-amber-200">Escolha primeiro “Quem fala” para ver as vozes.</p>}
      {provedor && (
        <div className="grid gap-1.5 sm:grid-cols-2">
          <label className={`flex cursor-pointer items-start gap-2 rounded-md border p-2 text-sm ${valor === "" ? "border-accent bg-accent-soft/60" : "border-line hover:border-line-strong"}`}>
            <input type="radio" name={nome} checked={valor === ""} onChange={() => onMudar("")} className="mt-1" />
            <span>
              <span className="block font-semibold">Voz padrão</span>
              <span className="block text-[0.78rem] text-muted">a que vem com {nomeQuemFala || "o serviço"}</span>
            </span>
          </label>
          {opcoes.map((o) => (
            <label
              key={o.valor}
              className={`flex cursor-pointer items-start gap-2 rounded-md border p-2 text-sm ${valor === o.valor ? "border-accent bg-accent-soft/60" : "border-line hover:border-line-strong"}`}
            >
              <input type="radio" name={nome} checked={valor === o.valor} onChange={() => onMudar(o.valor)} className="mt-1" />
              <span>
                <span className="block font-semibold">{o.nome}</span>
                <span className="block text-[0.78rem] text-muted">{o.jeito}</span>
              </span>
            </label>
          ))}
          <label className={`flex cursor-pointer items-start gap-2 rounded-md border p-2 text-sm ${!conhecida ? "border-accent bg-accent-soft/60" : "border-line hover:border-line-strong"}`}>
            <input type="radio" name={nome} checked={!conhecida} onChange={() => onMudar(" ")} className="mt-1" />
            <span className="min-w-0 flex-1">
              <span className="block font-semibold">Outra voz</span>
              <span className="block text-[0.78rem] text-muted">
                {fam === "elevenlabs" ? "cole o código da voz (Voice ID) da sua conta ElevenLabs" : "escreva o nome da voz"}
              </span>
              {!conhecida && (
                <input
                  className="input mt-1 py-1 text-sm"
                  aria-label="Nome ou código da outra voz"
                  value={valor.trim()}
                  onChange={(e) => onMudar(e.target.value || " ")}
                  placeholder={fam === "elevenlabs" ? "Ex.: 21m00Tcm4TlvDq8ikWAM" : "Ex.: Puck"}
                />
              )}
            </span>
          </label>
        </div>
      )}
    </fieldset>
  );
}
