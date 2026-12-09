import { useState, type FormEvent } from "react";
import { Link, useNavigate } from "react-router-dom";
import { api } from "../api";
import { brl, duracao, rotuloEstado, usd } from "../texto";
import { Carregando, Erro, PontoEstado, Vazio, mensagem, useCarregar } from "../ui";

const ORDEM_ESTADOS = ["rodando", "pendente", "aguardando", "falhou", "desatualizado", "concluido"];

export default function Inicio() {
  const projetos = useCarregar(() => api.projetos(), []);
  const resumo = useCarregar(() => api.resumo(), []);
  const [criando, setCriando] = useState(false);

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <h1 className="text-2xl font-semibold">Projetos</h1>
          <p className="text-sm text-muted">
            Cada projeto guarda os vídeos de origem, os personagens e os trabalhos feitos com eles.
          </p>
        </div>
        {!criando && (
          <button type="button" className="btn btn-primary" onClick={() => setCriando(true)}>
            Novo projeto
          </button>
        )}
      </div>

      {resumo.dados && (
        <section aria-label="Números gerais" className="panel flex flex-wrap items-stretch">
          <Numero rotulo="Custo total" valor={brl(resumo.dados.custo_brl)} extra={usd(resumo.dados.custo_usd)} />
          <Numero
            rotulo="Gasto em modelos pagos"
            valor={usd(resumo.dados.gasto_pago_usd)}
            extra={
              resumo.dados.teto_gasto_usd > 0
                ? `teto: ${usd(resumo.dados.teto_gasto_usd)}`
                : "gasto pago desligado"
            }
          />
          <Numero
            rotulo="Tempo de máquina"
            valor={duracao(resumo.dados.segundos_de_maquina)}
            extra={`${resumo.dados.tentativas} tentativas`}
          />
          <Numero rotulo="Trabalhos" valor={String(resumo.dados.trabalhos)} extra={`${resumo.dados.fontes} vídeos de origem`} />
          <div className="flex flex-1 flex-wrap items-center gap-x-5 gap-y-2 px-5 py-3">
            {ORDEM_ESTADOS.filter((e) => resumo.dados?.trabalhos_por_estado[e]).map((e) => (
              <span key={e} className="flex items-center gap-2 text-sm">
                <PontoEstado estado={e} />
                <span className="font-display text-lg tabular">
                  {resumo.dados?.trabalhos_por_estado[e]}
                </span>
                <span className="text-muted">{rotuloEstado(e).toLowerCase()}</span>
              </span>
            ))}
            {resumo.dados.trabalhos === 0 && (
              <span className="text-sm text-muted">Nenhum trabalho ainda.</span>
            )}
          </div>
        </section>
      )}
      <Erro>{resumo.erro}</Erro>

      {criando && <NovoProjeto onCancelar={() => setCriando(false)} />}

      <Erro>{projetos.erro}</Erro>
      {projetos.carregando && !projetos.dados && <Carregando />}
      {projetos.dados && projetos.dados.length === 0 && !criando && (
        <Vazio titulo="Nenhum projeto ainda">
          Crie o primeiro projeto para enviar um vídeo e modelar com o seu personagem.
        </Vazio>
      )}
      {projetos.dados && projetos.dados.length > 0 && (
        <ul className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {projetos.dados.map((p) => (
            <li key={p.id}>
              <Link
                to={`/projeto/${p.slug}`}
                className="panel block h-full p-4 hover:border-accent"
              >
                <h2 className="text-lg font-semibold">{p.nome}</h2>
                <p className="text-sm text-muted">{p.nicho || "Sem nicho definido"}</p>
                <dl className="mt-4 grid grid-cols-3 gap-2 border-t border-line pt-3 text-sm">
                  <Contagem rotulo="vídeos" valor={p.fontes_total} />
                  <Contagem rotulo="personagens" valor={p.personagens_total} />
                  <Contagem rotulo="trabalhos" valor={p.trabalhos_total} />
                </dl>
              </Link>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}

function Numero({ rotulo, valor, extra }: { rotulo: string; valor: string; extra?: string }) {
  return (
    <div className="border-r border-line px-5 py-3">
      <div className="text-[0.8rem] text-muted">{rotulo}</div>
      <div className="font-display text-xl tabular">{valor}</div>
      {extra && <div className="text-[0.78rem] text-muted tabular">{extra}</div>}
    </div>
  );
}

function Contagem({ rotulo, valor }: { rotulo: string; valor: number }) {
  return (
    <div>
      <dt className="sr-only">{rotulo}</dt>
      <dd>
        <span className="font-display text-lg tabular">{valor}</span>{" "}
        <span className="text-muted">{rotulo}</span>
      </dd>
    </div>
  );
}

function NovoProjeto({ onCancelar }: { onCancelar: () => void }) {
  const navegar = useNavigate();
  const [nome, setNome] = useState("");
  const [nicho, setNicho] = useState("");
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
    <form onSubmit={enviar} className="panel space-y-4 p-4" aria-label="Novo projeto">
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
            placeholder="Ex.: Receitas do Pablo"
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
            placeholder="Ex.: culinária, finanças, imóveis"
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
