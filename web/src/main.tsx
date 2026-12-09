import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import { HashRouter } from "react-router-dom";
import App from "./App";
import "./index.css";

const raiz = document.getElementById("root");
if (!raiz) throw new Error("elemento #root não encontrado");

createRoot(raiz).render(
  <StrictMode>
    {/* Hash router: o servidor só entrega arquivos estáticos, sem rota de fallback. */}
    <HashRouter>
      <App />
    </HashRouter>
  </StrictMode>,
);
