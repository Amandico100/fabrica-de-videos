import { createContext, useContext } from "react";

export interface ContextoPendencias {
  abertas: number | null;
  atualizar: () => void;
}

/** Quantas tarefas do fundador estão abertas (selo no menu) e como atualizar o número. */
export const PendenciasCtx = createContext<ContextoPendencias>({ abertas: null, atualizar: () => {} });

export function usePendencias(): ContextoPendencias {
  return useContext(PendenciasCtx);
}
