import { useCallback, useEffect, useState } from "react";
import { NavLink, Route, Routes } from "react-router-dom";
import { api } from "./api";
import { PendenciasCtx } from "./pendencias";
import Inicio from "./telas/Inicio";
import ProjetoTela from "./telas/Projeto";
import EnviarFonte from "./telas/EnviarFonte";
import TrabalhoTela from "./telas/Trabalho";
import Catalogo from "./telas/Catalogo";
import PrecisoDeVoce from "./telas/PrecisoDeVoce";
import OQueFalta from "./telas/OQueFalta";
import PersonagemTela, { NovaPersonagemTela } from "./telas/Personagem";

function linkNav({ isActive }: { isActive: boolean }) {
  return `flex items-center gap-2 rounded-md px-3 py-1.5 text-[0.92rem] font-semibold ${
    isActive ? "bg-white/15 text-white" : "text-slate-300 hover:bg-white/10 hover:text-white"
  }`;
}

export default function App() {
  const [abertas, setAbertas] = useState<number | null>(null);
  const atualizar = useCallback(() => {
    api
      .pendencias()
      .then((p) => setAbertas(p.abertas))
      .catch(() => setAbertas(null));
  }, []);

  useEffect(() => {
    atualizar();
  }, [atualizar]);

  return (
    <PendenciasCtx.Provider value={{ abertas, atualizar }}>
      <div className="flex min-h-screen flex-col">
        <header className="sticky top-0 z-20 bg-stage text-white">
          <nav
            aria-label="Principal"
            className="mx-auto flex h-12 max-w-[1440px] items-center gap-2 px-4"
          >
            <NavLink to="/" className="mr-4 flex items-center gap-2" end>
              <span
                aria-hidden="true"
                className="grid h-6 w-6 place-items-center rounded bg-accent text-[0.7rem]"
              >
                ▶
              </span>
              <span className="font-display text-[1.05rem] font-semibold tracking-wide">
                Fábrica de vídeos
              </span>
            </NavLink>
            <NavLink to="/" end className={linkNav}>
              Projetos
            </NavLink>
            <NavLink to="/catalogo" className={linkNav}>
              Catálogo de modelos
            </NavLink>
            <NavLink to="/preciso-de-voce" className={linkNav}>
              Preciso de você
              {abertas != null && abertas > 0 && (
                <span
                  className="rounded-full bg-amber-400 px-1.5 text-[0.75rem] font-bold leading-5 text-stage tabular"
                  aria-label={`${abertas} em aberto`}
                >
                  {abertas}
                </span>
              )}
            </NavLink>
            <NavLink to="/o-que-falta" className={linkNav}>
              O que falta
            </NavLink>
          </nav>
        </header>

        <main className="mx-auto w-full max-w-[1440px] flex-1 px-4 py-5">
          <Routes>
            <Route path="/" element={<Inicio />} />
            <Route path="/projeto/:slug/fontes/enviar" element={<EnviarFonte />} />
            <Route path="/projeto/:slug/personagens/nova" element={<NovaPersonagemTela />} />
            <Route path="/projeto/:slug/personagens/:id" element={<PersonagemTela />} />
            <Route path="/projeto/:slug/:aba?" element={<ProjetoTela />} />
            <Route path="/trabalho/:id" element={<TrabalhoTela />} />
            <Route path="/catalogo" element={<Catalogo />} />
            <Route path="/preciso-de-voce" element={<PrecisoDeVoce />} />
            <Route path="/o-que-falta" element={<OQueFalta />} />
            <Route
              path="*"
              element={
                <p className="py-10 text-center text-muted">
                  Esta página não existe.{" "}
                  <NavLink to="/" className="text-accent underline">
                    Voltar aos projetos
                  </NavLink>
                </p>
              }
            />
          </Routes>
        </main>
      </div>
    </PendenciasCtx.Provider>
  );
}
