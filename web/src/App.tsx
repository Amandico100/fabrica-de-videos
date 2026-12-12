import { useCallback, useEffect, useState, type ReactNode } from "react";
import { Link, NavLink, Route, Routes, useLocation } from "react-router-dom";
import { api } from "./api";
import { PendenciasCtx } from "./pendencias";
import {
  IconeBiblioteca,
  IconeCatalogo,
  IconeCriar,
  IconeFalta,
  IconeFechar,
  IconeFormatos,
  IconeInicio,
  IconeMenu,
  IconeMercado,
  IconeRedes,
  IconePreciso,
  IconeProducao,
  IconeProjetos,
} from "./icones";
import Inicio from "./telas/Inicio";
import Projetos from "./telas/Projetos";
import Criar from "./telas/Criar";
import Formatos from "./telas/Formatos";
import FormatoDetalhe from "./telas/FormatoDetalhe";
import Biblioteca from "./telas/Biblioteca";
import Producao from "./telas/Producao";
import Mercado from "./telas/Mercado";
import Redes from "./telas/Redes";
import ProjetoTela from "./telas/Projeto";
import EnviarFonte from "./telas/EnviarFonte";
import TrabalhoTela from "./telas/Trabalho";
import Catalogo from "./telas/Catalogo";
import PrecisoDeVoce from "./telas/PrecisoDeVoce";
import OQueFalta from "./telas/OQueFalta";
import PersonagemTela, { NovaPersonagemTela } from "./telas/Personagem";
import Custos, { IconeCustos } from "./telas/Custos";
import CriarBlocos from "./telas/CriarBlocos";
import BlocosDaFonte from "./telas/BlocosDaFonte";

interface ItemNav {
  para: string;
  rotulo: string;
  icone: ReactNode;
  /** Outras rotas que acendem este item (ex.: telas de projeto acendem "Projetos"). */
  tambem?: RegExp;
  fim?: boolean;
  /** Área ainda em construção: aparece com a etiqueta "em breve". */
  emBreve?: boolean;
}

const CRIACAO: ItemNav[] = [
  { para: "/", rotulo: "Início", icone: <IconeInicio />, fim: true },
  { para: "/criar", rotulo: "Criar", icone: <IconeCriar /> },
  { para: "/projetos", rotulo: "Projetos", icone: <IconeProjetos />, tambem: /^\/projeto\/[^/]+(\/(?!personagens\/).*)?$/ },
  { para: "/biblioteca", rotulo: "Biblioteca", icone: <IconeBiblioteca />, tambem: /^\/projeto\/[^/]+\/personagens\// },
  { para: "/formatos", rotulo: "Formatos", icone: <IconeFormatos />, tambem: /^\/(formatos\/|blocos(\/|$))/ },
  { para: "/producao", rotulo: "Produção", icone: <IconeProducao />, tambem: /^\/trabalho\// },
];

const VENDER: ItemNav[] = [
  { para: "/mercado", rotulo: "Mercado", icone: <IconeMercado /> },
  { para: "/redes", rotulo: "Redes", icone: <IconeRedes /> },
];

const FABRICA: ItemNav[] = [
  { para: "/catalogo", rotulo: "Catálogo de modelos", icone: <IconeCatalogo /> },
  { para: "/custos", rotulo: "Custos", icone: <IconeCustos /> },
  { para: "/preciso-de-voce", rotulo: "Preciso de você", icone: <IconePreciso /> },
  { para: "/o-que-falta", rotulo: "O que falta", icone: <IconeFalta /> },
];

export default function App() {
  const [abertas, setAbertas] = useState<number | null>(null);
  const [menuAberto, setMenuAberto] = useState(false);
  const local = useLocation();
  const atualizar = useCallback(() => {
    api
      .pendencias()
      .then((p) => setAbertas(p.abertas))
      .catch(() => setAbertas(null));
  }, []);

  useEffect(() => {
    atualizar();
  }, [atualizar]);

  // Em tela estreita o menu é uma gaveta: fecha sozinho ao trocar de página.
  useEffect(() => {
    setMenuAberto(false);
  }, [local.pathname]);

  function item(i: ItemNav) {
    const extra = i.tambem?.test(local.pathname) ?? false;
    return (
      <NavLink to={i.para} end={i.fim} className={({ isActive }) => `nav-item${isActive || extra ? " ativo" : ""}`}>
        {i.icone}
        <span className="flex-1">{i.rotulo}</span>
        {i.emBreve && (
          <span className="rounded-full px-1.5 text-[0.68rem] font-semibold text-faint ring-1 ring-line-strong">em breve</span>
        )}
        {i.para === "/preciso-de-voce" && abertas != null && abertas > 0 && (
          <span
            className="rounded-full bg-amber-400 px-1.5 text-[0.75rem] font-bold leading-5 text-stage tabular"
            aria-label={`${abertas} em aberto`}
          >
            {abertas}
          </span>
        )}
      </NavLink>
    );
  }

  const barra = (
    <nav aria-label="Principal" className="flex h-full flex-col gap-6 px-3 py-4">
      <Link to="/" className="flex items-center gap-2.5 px-2" aria-label="Fábrica de vídeos, início">
        <span aria-hidden="true" className="grid h-8 w-8 place-items-center rounded-[9px] bg-accent-fill">
          <svg viewBox="0 0 16 16" width="14" height="14">
            <path d="M5 3.2l8 4.8-8 4.8z" fill="#fff" />
          </svg>
        </span>
        <span className="font-display text-[1.12rem] font-semibold leading-none tracking-wide">
          Fábrica de vídeos
        </span>
      </Link>
      <Link to="/criar" className="btn btn-primary btn-large w-full">
        <IconeCriar tamanho={18} /> Criar vídeo
      </Link>
      <ul className="space-y-0.5">
        {CRIACAO.map((i) => (
          <li key={i.para}>
            {item(i)}
          </li>
        ))}
      </ul>
      <div className="space-y-0.5">
        <p className="px-3 pb-1 text-[0.78rem] font-semibold text-faint">Vender</p>
        <ul className="space-y-0.5">
          {VENDER.map((i) => (
            <li key={i.para}>{item(i)}</li>
          ))}
        </ul>
      </div>
      <div className="space-y-0.5">
        <p className="px-3 pb-1 text-[0.78rem] font-semibold text-faint">A fábrica</p>
        <ul className="space-y-0.5">
          {FABRICA.map((i) => (
            <li key={i.para}>
              {item(i)}
            </li>
          ))}
        </ul>
      </div>
    </nav>
  );

  return (
    <PendenciasCtx.Provider value={{ abertas, atualizar }}>
      <a
        href="#conteudo"
        className="sr-only focus:not-sr-only focus:fixed focus:left-3 focus:top-3 focus:z-50 focus:rounded focus:bg-raised focus:px-3 focus:py-2"
      >
        Pular para o conteúdo
      </a>
      <div className="min-h-screen lg:grid lg:grid-cols-[15.5rem_1fr]">
        {/* barra fixa (tela larga) */}
        <aside className="sticky top-0 hidden h-screen overflow-y-auto border-r border-line bg-panel/60 lg:block">
          {barra}
        </aside>

        {/* topo com botão de menu (tela estreita) */}
        <header className="sticky top-0 z-30 flex h-14 items-center gap-3 border-b border-line bg-canvas/95 px-3 backdrop-blur lg:hidden">
          <button
            type="button"
            className="btn btn-ghost px-2"
            aria-label="Abrir o menu"
            aria-expanded={menuAberto}
            aria-controls="gaveta"
            onClick={() => setMenuAberto(true)}
          >
            <IconeMenu />
          </button>
          <Link to="/" className="font-display text-[1.05rem] font-semibold">
            Fábrica de vídeos
          </Link>
          {abertas != null && abertas > 0 && (
            <Link
              to="/preciso-de-voce"
              className="ml-auto rounded-full bg-amber-400 px-2 text-[0.78rem] font-bold leading-6 text-stage tabular"
              aria-label={`Preciso de você: ${abertas} em aberto`}
            >
              {abertas}
            </Link>
          )}
        </header>
        {menuAberto && (
          <div className="fixed inset-0 z-40 lg:hidden" role="dialog" aria-modal="true" aria-label="Menu" id="gaveta">
            <button
              type="button"
              aria-label="Fechar o menu"
              className="absolute inset-0 bg-black/60"
              onClick={() => setMenuAberto(false)}
            />
            <div className="absolute inset-y-0 left-0 w-[17rem] overflow-y-auto border-r border-line bg-panel">
              <button
                type="button"
                className="btn btn-ghost absolute right-2 top-3 px-2"
                aria-label="Fechar o menu"
                onClick={() => setMenuAberto(false)}
              >
                <IconeFechar />
              </button>
              {barra}
            </div>
          </div>
        )}

        <main id="conteudo" className="min-w-0 px-4 py-6 sm:px-6 lg:px-9 lg:py-8">
          <div className="mx-auto w-full max-w-[1400px]">
            <Routes>
              <Route path="/" element={<Inicio />} />
              <Route path="/criar" element={<Criar />} />
              <Route path="/projetos" element={<Projetos />} />
              <Route path="/biblioteca" element={<Biblioteca />} />
              <Route path="/formatos" element={<Formatos />} />
              <Route path="/formatos/:id" element={<FormatoDetalhe />} />
              <Route path="/producao" element={<Producao />} />
              <Route path="/mercado" element={<Mercado />} />
              <Route path="/redes" element={<Redes />} />
              <Route path="/blocos" element={<CriarBlocos />} />
              <Route path="/blocos/:formato" element={<CriarBlocos />} />
              <Route path="/projeto/:slug/fontes/enviar" element={<EnviarFonte />} />
              <Route path="/projeto/:slug/fontes/:fonte/blocos" element={<BlocosDaFonte />} />
              <Route path="/projeto/:slug/personagens/nova" element={<NovaPersonagemTela />} />
              <Route path="/projeto/:slug/personagens/:id" element={<PersonagemTela />} />
              <Route path="/projeto/:slug/:aba?" element={<ProjetoTela />} />
              <Route path="/trabalho/:id" element={<TrabalhoTela />} />
              <Route path="/catalogo" element={<Catalogo />} />
              <Route path="/custos" element={<Custos />} />
              <Route path="/preciso-de-voce" element={<PrecisoDeVoce />} />
              <Route path="/o-que-falta" element={<OQueFalta />} />
              <Route
                path="*"
                element={
                  <p className="py-10 text-center text-muted">
                    Esta página não existe.{" "}
                    <Link to="/" className="text-accent underline">
                      Voltar ao início
                    </Link>
                  </p>
                }
              />
            </Routes>
          </div>
        </main>
      </div>
    </PendenciasCtx.Provider>
  );
}
