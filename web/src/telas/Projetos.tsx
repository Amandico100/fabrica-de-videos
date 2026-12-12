import { useState, type FormEvent } from "react";
import { Link, useNavigate, useSearchParams } from "react-router-dom";
import { api } from "../api";
import { Cabecalho } from "../componentes";
import { IconeMais } from "../icones";
import { Carregando, Erro, Vazio, mensagem, useCarregar } from "../ui";

export default function Projetos() {
  const projetos = useCarregar(() => api.projetos(), []);
  // Vindo do Mercado ("Criar projeto neste nicho"): ?novo=1&nicho=... já abre o formulário.
  const [busca] = useSearchParams();
  const [criando, setCriando] = useState(busca.get("novo") === "1");

  return (
    <div className="space-y-6">
      <Cabecalho
        titulo="Projetos"
        acoes={
          !criando && (
            <button type="button" className="btn btn-primary" onClick={() => setCriando(true)}>
              <IconeMais tamanho={17} /> Novo projeto
            </button>
          )
        }
      >
        Um projeto é um negócio ou nicho. Ele guarda os vídeos de origem, os personagens, os padrões e
        os vídeos feitos.
      </Cabecalho>

      {criando && <NovoProjeto nichoInicial={busca.get("nicho") ?? ""} onCancelar={() => setCriando(false)} />}

      <Erro>{projetos.erro}</Erro>
      {projetos.carregando && !projetos.dados && <Carregando />}
      {projetos.dados && projetos.dados.length === 0 && !criando && (
        <Vazio titulo="Nenhum projeto ainda">
          Crie o primeiro projeto (por exemplo, "Casa e cozinha") para começar a fazer vídeos.
        </Vazio>
      )}
      {projetos.dados && projetos.dados.length > 0 && (
        <ul className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3">
          {projetos.dados.map((p) => (
            <li key={p.id}>
              <Link to={`/projeto/${p.slug}`} className="panel cartao-link flex h-full flex-col p-5">
                <div className="flex items-start gap-3">
                  <span
                    aria-hidden="true"
                    className="grid h-11 w-11 shrink-0 place-items-center rounded-[10px] bg-accent-soft font-display text-lg font-semibold text-accent-strong"
                  >
                    {p.nome.trim().charAt(0).toUpperCase()}
                  </span>
                  <div className="min-w-0">
                    <h2 className="truncate text-lg font-semibold">{p.nome}</h2>
                    <p className="truncate text-sm text-muted">{p.nicho || "Sem nicho definido"}</p>
                  </div>
                </div>
                <dl className="mt-5 grid grid-cols-3 gap-2 border-t border-line pt-3 text-sm">
                  <Contagem rotulo="vídeos de origem" curto="vídeos" valor={p.fontes_total} />
                  <Contagem rotulo="personagens" curto="personagens" valor={p.personagens_total} />
                  <Contagem rotulo="trabalhos" curto="trabalhos" valor={p.trabalhos_total} />
                </dl>
              </Link>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}

function Contagem({ rotulo, curto, valor }: { rotulo: string; curto: string; valor: number }) {
  return (
    <div>
      <dt className="sr-only">{rotulo}</dt>
      <dd>
        <span className="block font-display text-xl tabular">{valor}</span>
        <span className="text-[0.8rem] text-muted">{curto}</span>
      </dd>
    </div>
  );
}

export function NovoProjeto({ onCancelar, nichoInicial = "" }: { onCancelar: () => void; nichoInicial?: string }) {
  const navegar = useNavigate();
  const [nome, setNome] = useState(nichoInicial ? nichoInicial.charAt(0).toUpperCase() + nichoInicial.slice(1) : "");
  const [nicho, setNicho] = useState(nichoInicial);
  const [erro, setErro] = useState<string | null>(null);
  const [enviando, setEnviando] = useState(false);

  async function enviar(e: FormEvent) {
    e.preventDefault();
    setEnviando(true);
    setErro(null);
    try {
      const p = await api.criarProjeto(nome.trim(), nicho.trim());
      navegar(`/projeto/${p.slug}`);
    } catch (err) {
      setErro(mensagem(err));
      setEnviando(false);
    }
  }

  return (
    <form onSubmit={enviar} className="panel space-y-4 p-5" aria-label="Novo projeto">
      <h2 className="text-lg font-semibold">Novo projeto</h2>
      <div className="grid gap-4 sm:grid-cols-2">
        <div>
          <label htmlFor="np-nome" className="field-label">
            Nome
          </label>
          <input
            id="np-nome"
            className="input"
            value={nome}
            onChange={(e) => setNome(e.target.value)}
            required
            minLength={2}
            placeholder="Ex.: Casa e cozinha"
            autoFocus
          />
        </div>
        <div>
          <label htmlFor="np-nicho" className="field-label">
            Nicho <span className="font-normal text-muted">(opcional)</span>
          </label>
          <input
            id="np-nicho"
            className="input"
            value={nicho}
            onChange={(e) => setNicho(e.target.value)}
            placeholder="Ex.: utilidades de cozinha, moda fitness, plus size"
          />
        </div>
      </div>
      <Erro>{erro}</Erro>
      <div className="flex gap-2">
        <button type="submit" className="btn btn-primary" disabled={enviando || nome.trim().length < 2}>
          {enviando ? "Criando…" : "Criar projeto"}
        </button>
        <button type="button" className="btn btn-secondary" onClick={onCancelar}>
          Cancelar
        </button>
      </div>
    </form>
  );
}
