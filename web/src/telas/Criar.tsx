import { useState, type ReactNode } from "react";
import { Link, Navigate, useSearchParams } from "react-router-dom";
import { api } from "../api";
import { Cabecalho, CartaoFormato } from "../componentes";
import { caminhoCriar, carregarFormatos } from "../formatos";
import { IconeMais } from "../icones";
import { Carregando, Erro, Vazio, useCarregar } from "../ui";
import { NovoProjeto } from "./Projetos";

/**
 * Criar vídeo em dois passos: 1) formato, 2) projeto. Depois disso o formulário da receita
 * (aba "Novo trabalho" do projeto) já abre com o formato escolhido.
 */
export default function Criar() {
  const [busca, setBusca] = useSearchParams();
  const receitas = useCarregar(() => carregarFormatos(api), []);
  const formatos = receitas.dados ?? [];
  const escolhido = formatos.find((f) => f.id === busca.get("formato"));

  if (receitas.erro && !receitas.dados) return <Erro>{receitas.erro}</Erro>;
  if (!receitas.dados) return <Carregando />;
  // Formato de blocos tem tela própria (o projeto se escolhe lá).
  if (escolhido?.blocos && escolhido.para) return <Navigate to={escolhido.para} replace />;

  if (!escolhido || !escolhido.pronto || !escolhido.receita) {
    const novos = formatos.filter((f) => f.tipo === "formato" && f.pronto);
    const emConstrucao = formatos.filter((f) => f.tipo === "formato" && !f.pronto);
    const ferramentas = formatos.filter((f) => f.tipo === "ferramenta");
    return (
      <div className="space-y-8">
        <Cabecalho titulo="Criar vídeo">Primeiro o formato. Depois você escolhe o projeto e vê o custo antes de gerar.</Cabecalho>
        {escolhido && !escolhido.pronto && (
          <Erro>
            "{escolhido.titulo}" ainda está em construção no motor e não pode ser iniciado. Escolha um dos formatos prontos.
          </Erro>
        )}
        <ul className="grid grid-cols-2 gap-4 sm:grid-cols-3 lg:grid-cols-4 xl:grid-cols-5">
          {novos.map((f) => (
            <li key={f.id}>
              <CartaoFormato f={f} para={`/criar?formato=${f.id}`} />
            </li>
          ))}
        </ul>
        {emConstrucao.length > 0 && (
          <section aria-labelledby="tit-construcao" className="space-y-3">
            <h2 id="tit-construcao" className="text-[1.2rem] font-semibold">
              Em construção <span className="font-normal text-muted">(ainda não podem ser iniciados)</span>
            </h2>
            <ul className="grid grid-cols-2 gap-3 sm:grid-cols-4 xl:grid-cols-6">
              {emConstrucao.map((f) => (
                <li key={f.id}>
                  <CartaoFormato f={f} para="/formatos" compacto />
                </li>
              ))}
            </ul>
          </section>
        )}
        <section aria-labelledby="tit-ferramentas" className="space-y-3">
          <h2 id="tit-ferramentas" className="text-[1.2rem] font-semibold">
            Para um vídeo que já existe
          </h2>
          <ul className="grid grid-cols-2 gap-3 sm:grid-cols-4 xl:grid-cols-6">
            {ferramentas.map((f) => (
              <li key={f.id}>
                <CartaoFormato f={f} para={`/criar?formato=${f.id}`} compacto />
              </li>
            ))}
          </ul>
        </section>
      </div>
    );
  }

  return <EscolherProjeto titulo={escolhido.titulo} receita={escolhido.receita} precisaDeVideo={!!escolhido.receitaApi?.precisa_de_fonte} desenho={escolhido.desenho()} onTrocar={() => setBusca({})} />;
}

function EscolherProjeto({
  titulo,
  receita,
  precisaDeVideo,
  desenho,
  onTrocar,
}: {
  titulo: string;
  receita: string;
  precisaDeVideo: boolean;
  desenho: ReactNode;
  onTrocar: () => void;
}) {
  const projetos = useCarregar(() => api.projetos(), []);
  const [criando, setCriando] = useState(false);

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center gap-4">
        <div className="visor grid h-24 w-[4.5rem] shrink-0 place-items-center rounded-[10px] bg-stage">
          <div className="h-[80%] w-[80%]">{desenho}</div>
        </div>
        <div className="min-w-0 flex-1">
          <p className="text-sm text-muted">Criar vídeo</p>
          <h1 className="text-[1.9rem] font-semibold leading-tight">{titulo}</h1>
        </div>
        <button type="button" className="btn btn-secondary" onClick={onTrocar}>
          Trocar de formato
        </button>
      </div>

      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <h2 className="text-[1.25rem] font-semibold">Em qual projeto?</h2>
          <p className="text-sm text-muted">
            O vídeo usa os padrões, personagens e vídeos de origem do projeto.
            {precisaDeVideo && " Este formato parte de um vídeo de origem do projeto."}
          </p>
        </div>
        {!criando && (
          <button type="button" className="btn btn-secondary" onClick={() => setCriando(true)}>
            <IconeMais tamanho={17} /> Novo projeto
          </button>
        )}
      </div>
      {criando && <NovoProjeto onCancelar={() => setCriando(false)} />}

      <Erro>{projetos.erro}</Erro>
      {projetos.carregando && !projetos.dados && <Carregando />}
      {projetos.dados && projetos.dados.length === 0 && !criando && (
        <Vazio titulo="Nenhum projeto ainda">Crie um projeto (um negócio ou nicho) para fazer o primeiro vídeo.</Vazio>
      )}
      {projetos.dados && projetos.dados.length > 0 && (
        <ul className="grid gap-3 sm:grid-cols-2 xl:grid-cols-3">
          {projetos.dados.map((p) => {
            const semVideo = precisaDeVideo && p.fontes_total === 0;
            return (
              <li key={p.id} className="panel flex h-full flex-col gap-3 p-4">
                <div className="min-w-0">
                  <div className="truncate text-lg font-semibold">{p.nome}</div>
                  <div className="truncate text-sm text-muted">
                    {p.nicho || "Sem nicho definido"}, {p.fontes_total} {p.fontes_total === 1 ? "vídeo" : "vídeos"} de origem,{" "}
                    {p.personagens_total} {p.personagens_total === 1 ? "personagem" : "personagens"}
                  </div>
                </div>
                <div className="mt-auto">
                  {semVideo ? (
                    <div className="space-y-2">
                      <p className="text-[0.85rem] text-amber-200">Este projeto ainda não tem vídeo de origem.</p>
                      <Link to={`/projeto/${p.slug}/fontes/enviar`} className="btn btn-secondary btn-small">
                        Enviar um vídeo primeiro
                      </Link>
                    </div>
                  ) : (
                    <Link to={caminhoCriar(p.slug, receita)} className="btn btn-primary btn-small">
                      Usar este projeto
                    </Link>
                  )}
                </div>
              </li>
            );
          })}
        </ul>
      )}
    </div>
  );
}
