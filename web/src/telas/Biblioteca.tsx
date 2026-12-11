import { Link } from "react-router-dom";
import { api, type Personagem, type Projeto } from "../api";
import { Cabecalho, GradeEsqueleto, VazioBonito } from "../componentes";
import { Erro, useCarregar } from "../ui";

interface PersonagemDoProjeto {
  p: Personagem;
  projeto: Projeto;
}

/**
 * Todos os personagens (influencers) da instalação. Hoje cada personagem mora num projeto;
 * esta tela junta os de todos os projetos lendo a API que já existe (um pedido por projeto).
 */
async function carregarTodos(): Promise<{ lista: PersonagemDoProjeto[]; projetos: Projeto[] }> {
  const projetos = await api.projetos();
  // Rota nova (fabrica/api_midia.py): todos numa chamada só.
  const todos = await api.todosPersonagens().catch(() => null);
  if (todos) {
    const porSlug = new Map(projetos.map((p) => [p.slug, p]));
    return {
      lista: todos.flatMap((p) => {
        const projeto = porSlug.get(p.projeto_slug);
        return projeto ? [{ p, projeto }] : [];
      }),
      projetos,
    };
  }
  const comPersonagem = projetos.filter((p) => p.personagens_total > 0);
  const completos = await Promise.all(comPersonagem.map((p) => api.projeto(p.slug)));
  const lista = completos.flatMap((c) => c.personagens.map((p) => ({ p, projeto: c as Projeto })));
  return { lista, projetos };
}

export default function Biblioteca() {
  const dados = useCarregar(carregarTodos, []);
  const lista = dados.dados?.lista ?? [];

  return (
    <div className="space-y-7">
      <Cabecalho titulo="Biblioteca">
        Os seus influencers: personagens com ficha (rosto, ângulos, roupas) que aparecem nos vídeos. Cada um é feito uma
        vez e reaproveitado.
      </Cabecalho>
      <Erro>{dados.erro}</Erro>
      {dados.carregando && !dados.dados && (
        <GradeEsqueleto quantos={4} proporcao="aspect-[3/4]" colunas="grid-cols-2 sm:grid-cols-3 lg:grid-cols-4" />
      )}
      {dados.dados && lista.length === 0 && (
        <VazioBonito
          titulo="Nenhum influencer ainda"
          acao={
            dados.dados.projetos[0] ? (
              <Link className="btn btn-primary" to={`/projeto/${dados.dados.projetos[0].slug}/personagens/nova`}>
                Criar o primeiro em {dados.dados.projetos[0].nome}
              </Link>
            ) : (
              <Link className="btn btn-primary" to="/projetos">
                Criar um projeto primeiro
              </Link>
            )
          }
        >
          Um influencer é feito uma vez (rosto, ângulos, roupas) e aparece em todos os vídeos do projeto.
        </VazioBonito>
      )}
      {lista.length > 0 && (
        <ul className="grid grid-cols-2 gap-5 sm:grid-cols-3 lg:grid-cols-4">
          {lista.map(({ p, projeto }) => (
            <li key={p.id}>
              <CartaoPersonagem p={p} projeto={projeto} />
            </li>
          ))}
        </ul>
      )}
      {dados.dados && dados.dados.projetos.length > 0 && (
        <section aria-labelledby="tit-novo-pers" className="panel flex flex-wrap items-center justify-between gap-3 p-4">
          <div>
            <h2 id="tit-novo-pers" className="text-base font-semibold">
              Novo personagem
            </h2>
            <p className="text-sm text-muted">Escolha o projeto onde ele nasce. Depois ele pode ser usado nos vídeos desse projeto.</p>
          </div>
          <div className="flex flex-wrap gap-2">
            {dados.dados.projetos.map((pr) => (
              <Link key={pr.id} to={`/projeto/${pr.slug}/personagens/nova`} className="btn btn-secondary btn-small">
                Em {pr.nome}
              </Link>
            ))}
          </div>
        </section>
      )}
    </div>
  );
}

function CartaoPersonagem({ p, projeto }: { p: Personagem; projeto: Projeto }) {
  const principal =
    p.imagens.find((i) => i.papel === "mestre") ?? p.imagens.find((i) => i.papel === "frente") ?? p.imagens[0];
  const ficha = p.ficha_info?.versao ?? 0;
  const simulada = p.imagens.some((i) => i.evidencia === "simulado");
  const externa = p.imagens.some((i) => i.evidencia === "externo");
  return (
    <Link to={`/projeto/${projeto.slug}/personagens/${p.id}`} className="group block">
      <div className="relative aspect-[3/4] overflow-hidden rounded-[14px] bg-stage ring-1 ring-line transition-shadow group-hover:ring-accent">
        {principal?.url ? (
          <img src={principal.url} alt="" loading="lazy" className="h-full w-full object-cover transition-transform duration-500 group-hover:scale-[1.03]" />
        ) : (
          <div className="grid h-full place-items-center px-4 text-center text-[0.82rem] text-faint">Ainda sem rosto escolhido</div>
        )}
        <div className="absolute inset-x-0 top-0 flex flex-wrap gap-1.5 p-2">
          {simulada && (
            <span className="rounded bg-ev-simulado px-1.5 py-0.5 text-[0.72rem] font-bold text-white" title="Há imagens de simulação, sem IA">
              ⚠ Simulação
            </span>
          )}
          {externa && (
            <span className="rounded bg-ev-externo px-1.5 py-0.5 text-[0.72rem] font-bold text-white" title="Há imagens enviadas de fora da fábrica">
              Arquivo externo
            </span>
          )}
        </div>
      </div>
      <div className="px-0.5 pt-2.5">
        <div className="truncate font-display text-lg font-semibold group-hover:text-accent-strong">{p.nome}</div>
        <div className="truncate text-[0.8rem] text-muted">
          {projeto.nome}, {ficha > 0 ? `ficha versão ${ficha}` : "sem ficha aprovada"}
        </div>
      </div>
    </Link>
  );
}
