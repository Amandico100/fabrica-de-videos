import { Link } from "react-router-dom";
import { api } from "../api";
import { Cabecalho, CartaoFormato } from "../componentes";
import { carregarFormatos, type FormatoComSituacao } from "../formatos";
import { Carregando, Erro, useCarregar } from "../ui";

/** Galeria de formatos: os prontos (com receita no motor) e os que ainda estão em construção. */
export default function Formatos() {
  const receitas = useCarregar(() => carregarFormatos(api), []);
  const todos = receitas.dados ?? [];
  const prontos = todos.filter((f) => f.tipo === "formato" && f.pronto);
  const construcao = todos.filter((f) => f.tipo === "formato" && !f.pronto);
  const ferramentas = todos.filter((f) => f.tipo === "ferramenta");

  return (
    <div className="space-y-9">
      <Cabecalho titulo="Formatos">
        Cada formato é um jeito de fazer vídeo. Os prontos já rodam no motor; os em construção aparecem para você saber o
        que vem, mas ainda não podem ser iniciados.
      </Cabecalho>
      {todos.some((f) => f.custo) && (
        <p className="text-[0.85rem] text-muted">
          O custo de cada cartão é uma faixa por vídeo: 📊 medido em teste, 🧮 calculado pela tabela de preço, 💭
          estimado.
        </p>
      )}
      <Erro>{receitas.erro}</Erro>
      {receitas.carregando && !receitas.dados && <Carregando />}
      {receitas.dados && (
        <>
          <Grupo titulo="Prontos para usar" lista={prontos} />
          <Grupo titulo="Em construção" lista={construcao} />
          <Grupo titulo="Para um vídeo que já existe" lista={ferramentas} compacto />
        </>
      )}
    </div>
  );
}

function Grupo({ titulo, lista, compacto }: { titulo: string; lista: FormatoComSituacao[]; compacto?: boolean }) {
  if (lista.length === 0) return null;
  const id = `grupo-${titulo.replace(/\W+/g, "-")}`;
  return (
    <section aria-labelledby={id} className="space-y-3">
      <h2 id={id} className="text-[1.2rem] font-semibold">
        {titulo} <span className="font-normal text-muted tabular">{lista.length}</span>
      </h2>
      <ul
        className={`grid gap-4 ${compacto ? "grid-cols-2 sm:grid-cols-4 xl:grid-cols-6" : "grid-cols-2 sm:grid-cols-3 lg:grid-cols-4 xl:grid-cols-5"}`}
      >
        {lista.map((f) => (
          <li key={f.id}>
            <CartaoFormato f={f} para={`/criar?formato=${f.id}`} compacto={compacto} />
            {f.doMotor && (
              <Link
                to={`/formatos/${f.id}`}
                className="mt-1.5 inline-block px-1 text-[0.85rem] font-semibold text-accent hover:underline"
              >
                Ver a estratégia de venda
              </Link>
            )}
          </li>
        ))}
      </ul>
    </section>
  );
}
