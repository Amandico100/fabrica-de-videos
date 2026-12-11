// Mercado (inteligência): produtos em alta, vídeos que estouraram para modelar e nichos sugeridos.
// Lê GET /api/inteligencia/ranking (fabrica/api_inteligencia.py). Sem a rota, a tela diz o que
// vai aparecer e não mostra nenhum número inventado.
import { useState, type ReactNode } from "react";
import { Link } from "react-router-dom";
import { api, type ItemRanking, type NichoSugerido } from "../api";
import { Cabecalho, GradeEsqueleto, VazioBonito } from "../componentes";
import { Erro, useCarregar } from "../ui";

function numero(n: number | null | undefined): string {
  return n == null ? "—" : n.toLocaleString("pt-BR");
}

export default function Mercado() {
  const ranking = useCarregar(() => api.ranking().catch(() => null), []);
  const r = ranking.dados;

  return (
    <div className="space-y-9">
      <Cabecalho titulo="Mercado">
        O que está em alta agora, vídeos de outras contas que foram muito acima do normal (bons para modelar) e
        nichos com procura. Os números vêm das fontes públicas; os pontos só servem para comparar um item com outro.
      </Cabecalho>

      {ranking.carregando && !r && <GradeEsqueleto quantos={6} proporcao="aspect-video" colunas="grid-cols-2 lg:grid-cols-3" />}
      {!ranking.carregando && !r && <EmConstrucao />}
      {r && (
        <>
          <p className="text-[0.82rem] text-muted">
            Dados até {r.ultimo_dia_com_dados ?? "—"}. {r.como_ler}
          </p>
          <Secao titulo="Vídeos para modelar" vazio="Nenhum vídeo acima do normal ainda.">
            {r.videos_para_modelar.length > 0 && (
              <ul className="grid grid-cols-2 gap-4 lg:grid-cols-3 2xl:grid-cols-4">
                {r.videos_para_modelar.map((v) => (
                  <CartaoItem key={v.id} item={v} video />
                ))}
              </ul>
            )}
          </Secao>
          <Secao titulo="Produtos em alta" vazio="Nenhum produto em alta ainda.">
            {r.produtos_em_alta.length > 0 && (
              <ul className="grid grid-cols-2 gap-4 lg:grid-cols-3 2xl:grid-cols-4">
                {r.produtos_em_alta.map((p) => (
                  <CartaoItem key={p.id} item={p} />
                ))}
              </ul>
            )}
          </Secao>
          <Secao titulo="Nichos sugeridos" vazio="Nenhum nicho sugerido ainda.">
            {r.nichos_sugeridos.length > 0 && (
              <ul className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">
                {r.nichos_sugeridos.map((n) => (
                  <CartaoNicho key={n.nicho} n={n} />
                ))}
              </ul>
            )}
          </Secao>
        </>
      )}
      <Erro>{ranking.erro}</Erro>
    </div>
  );
}

function Secao({ titulo, vazio, children }: { titulo: string; vazio: string; children: ReactNode }) {
  return (
    <section className="space-y-3">
      <h2 className="text-[1.25rem] font-semibold">{titulo}</h2>
      {children || <p className="text-sm text-muted">{vazio}</p>}
    </section>
  );
}

function CartaoItem({ item, video }: { item: ItemRanking; video?: boolean }) {
  // Primeiro a cópia guardada pela fábrica (funciona sem internet); depois o endereço da fonte.
  const opcoes = [`/api/inteligencia/miniaturas/${encodeURIComponent(item.id)}`, item.miniatura].filter(
    (x): x is string => !!x,
  );
  const [tentativa, setTentativa] = useState(0);
  const src = opcoes[tentativa];
  return (
    <li className="panel overflow-hidden">
      <a href={item.link} target="_blank" rel="noreferrer" className="group block">
        <div className={`relative overflow-hidden bg-stage ${video ? "aspect-video" : "aspect-square"}`}>
          {src ? (
            <img
              src={src}
              alt=""
              loading="lazy"
              referrerPolicy="no-referrer"
              onError={() => setTentativa((t) => t + 1)}
              className="h-full w-full object-cover transition-transform duration-500 group-hover:scale-[1.03]"
            />
          ) : (
            <div className="grid h-full place-items-center px-3 text-center text-sm text-faint">{item.titulo}</div>
          )}
          <span className="absolute left-2 top-2 rounded-full bg-amber-400 px-2 py-0.5 text-[0.7rem] font-bold text-amber-950">
            De outra conta
          </span>
          {item.selo === "estourou" && (
            <span className="absolute right-2 top-2 rounded-full bg-black/75 px-2 py-0.5 text-[0.72rem] font-bold text-white">
              Estourou
            </span>
          )}
        </div>
        <div className="space-y-1 p-3">
          <div className="line-clamp-2 font-semibold leading-snug group-hover:text-accent-strong">{item.titulo}</div>
          <div className="text-[0.8rem] text-muted">
            {item.fonte}
            {item.pais ? `, ${item.pais}` : ""}
            {item.nicho && item.nicho !== "outro" ? `, ${item.nicho}` : ""}
          </div>
          {video && item.visualizacoes != null && (
            <div className="text-[0.82rem] tabular">
              {numero(item.visualizacoes)} visualizações
              {item.vezes_a_mediana != null && (
                <span className="text-muted">, {item.vezes_a_mediana.toLocaleString("pt-BR")}× o normal</span>
              )}
            </div>
          )}
          <p className="text-[0.8rem] leading-snug text-muted">{item.motivo}</p>
        </div>
      </a>
    </li>
  );
}

function CartaoNicho({ n }: { n: NichoSugerido }) {
  return (
    <li className="panel space-y-2 p-4">
      <div className="flex items-baseline justify-between gap-2">
        <h3 className="font-display text-lg font-semibold capitalize">{n.nicho}</h3>
        <span className="text-[0.78rem] text-muted tabular" title="Soma dos sinais: só para comparar nichos entre si">
          {n.pontos.toLocaleString("pt-BR")} pontos
        </span>
      </div>
      <p className="text-sm text-muted">{n.motivo}</p>
      {n.formato && (
        <p className="text-sm">
          <span className="text-muted">Formato que combina: </span>
          {n.formato}
        </p>
      )}
      {n.exemplos_produtos && n.exemplos_produtos.length > 0 && (
        <p className="text-[0.82rem] text-muted">Exemplos: {n.exemplos_produtos.join(", ")}</p>
      )}
      <Link to="/projetos" className="inline-block text-sm font-semibold text-accent hover:underline">
        Abrir um projeto neste nicho
      </Link>
    </li>
  );
}

function EmConstrucao() {
  const itens = [
    ["Produtos em alta", "O que está vendendo agora nas lojas e no TikTok Shop."],
    ["Vídeos que estouraram", "Vídeos de outras contas muito acima do normal, prontos para modelar."],
    ["Nichos sugeridos", "Nichos com procura, para abrir um projeto novo."],
  ];
  return (
    <div className="space-y-4">
      <VazioBonito titulo="Esta área ainda está em construção">
        Quando a busca de mercado estiver ligada nesta fábrica, aparece aqui.
      </VazioBonito>
      <ul className="grid gap-4 md:grid-cols-3">
        {itens.map(([t, x]) => (
          <li key={t} className="panel space-y-2 p-4">
            <h2 className="font-semibold">{t}</h2>
            <p className="text-sm text-muted">{x}</p>
          </li>
        ))}
      </ul>
    </div>
  );
}
