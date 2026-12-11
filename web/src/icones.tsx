// Ícones de traço do painel (24×24, traço 1.75, cor do texto). Sem biblioteca externa.
import type { ReactNode } from "react";

function Base({ children, tamanho = 20 }: { children: ReactNode; tamanho?: number }) {
  return (
    <svg
      width={tamanho}
      height={tamanho}
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth={1.75}
      strokeLinecap="round"
      strokeLinejoin="round"
      aria-hidden="true"
    >
      {children}
    </svg>
  );
}

type P = { tamanho?: number };

export const IconeInicio = (p: P) => (
  <Base {...p}>
    <path d="M4 10.5 12 4l8 6.5V20a1 1 0 0 1-1 1h-4.5v-6h-5v6H5a1 1 0 0 1-1-1z" />
  </Base>
);
export const IconeCriar = (p: P) => (
  <Base {...p}>
    <path d="M12 3v3M12 18v3M3 12h3M18 12h3M5.6 5.6l2.1 2.1M16.3 16.3l2.1 2.1M5.6 18.4l2.1-2.1M16.3 7.7l2.1-2.1" />
    <circle cx="12" cy="12" r="2.5" />
  </Base>
);
export const IconeProjetos = (p: P) => (
  <Base {...p}>
    <path d="M3 7a2 2 0 0 1 2-2h4l2 2h8a2 2 0 0 1 2 2v9a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z" />
  </Base>
);
export const IconeBiblioteca = (p: P) => (
  <Base {...p}>
    <circle cx="9" cy="8" r="3.2" />
    <path d="M3.5 19c.6-3.2 2.8-5 5.5-5s4.9 1.8 5.5 5" />
    <circle cx="17" cy="9" r="2.4" />
    <path d="M16 14.2c2.3.2 3.9 1.8 4.5 4.3" />
  </Base>
);
export const IconeFormatos = (p: P) => (
  <Base {...p}>
    <rect x="3" y="3" width="7.5" height="11" rx="1.5" />
    <rect x="13.5" y="3" width="7.5" height="7" rx="1.5" />
    <rect x="3" y="17" width="7.5" height="4" rx="1.5" />
    <rect x="13.5" y="13" width="7.5" height="8" rx="1.5" />
  </Base>
);
export const IconeProducao = (p: P) => (
  <Base {...p}>
    <rect x="3" y="5" width="18" height="14" rx="2" />
    <path d="M3 9h18M7 5l2 4M12 5l2 4M17 5l2 4" />
  </Base>
);
export const IconeCatalogo = (p: P) => (
  <Base {...p}>
    <rect x="4" y="4" width="16" height="16" rx="2" />
    <path d="M9 4v16M4 9.5h16M4 15h16" />
  </Base>
);
export const IconePreciso = (p: P) => (
  <Base {...p}>
    <path d="M6 9a6 6 0 1 1 12 0c0 6 2.5 7.5 2.5 7.5h-17S6 15 6 9" />
    <path d="M10 20a2 2 0 0 0 4 0" />
  </Base>
);
export const IconeFalta = (p: P) => (
  <Base {...p}>
    <path d="M4 20V5M4 5h11l-2 3.5L15 12H4" />
  </Base>
);
export const IconeMenu = (p: P) => (
  <Base {...p}>
    <path d="M4 7h16M4 12h16M4 17h16" />
  </Base>
);
export const IconeFechar = (p: P) => (
  <Base {...p}>
    <path d="M6 6l12 12M18 6 6 18" />
  </Base>
);
export const IconeMais = (p: P) => (
  <Base {...p}>
    <path d="M12 5v14M5 12h14" />
  </Base>
);
export const IconeSeta = (p: P) => (
  <Base {...p}>
    <path d="M9 6l6 6-6 6" />
  </Base>
);
export const IconeMercado = (p: P) => (
  <Base {...p}>
    <path d="M4 19h16M6 15l4-5 3 3 5-7" />
    <path d="M15 6h3v3" />
  </Base>
);
export const IconeRedes = (p: P) => (
  <Base {...p}>
    <circle cx="6" cy="12" r="2.4" />
    <circle cx="18" cy="6" r="2.4" />
    <circle cx="18" cy="18" r="2.4" />
    <path d="M8.2 10.9l7.6-3.8M8.2 13.1l7.6 3.8" />
  </Base>
);
