// Cliente mínimo da API da fábrica (fabrica/api.py).
// Os tipos espelham os serializadores do servidor; os nomes dos campos são os da API.

export type Estado =
  | "pendente"
  | "rodando"
  | "concluido"
  | "falhou"
  | "desatualizado"
  | "aguardando";

// "nenhuma": tentativa que ainda não produziu nada (rodando ou com erro).
export type Evidencia = "montagem" | "simulado" | "externo" | "generativo" | "nenhuma";

export type Direitos = "proprio" | "licenciado" | "sintetico" | "referencia";

export interface Tentativa {
  numero: number;
  versao_trabalho: number;
  provedor: string;
  modelo: string;
  modelo_versao: string;
  evidencia: Evidencia | string;
  estado: Estado | string;
  segundos: number;
  custo_usd: number;
  custo_brl: number;
  base_custo: Record<string, unknown>;
  erro: string;
  /** Provedor pago por uso: o custo é dinheiro de verdade. */
  pago: boolean;
  /** Custo de mentira de uma etapa simulada: não é gasto. */
  ficticio: boolean;
  saidas: Record<string, string | null>;
  iniciou_em: string;
}

export interface Tarefa {
  chave: string;
  tomada: number | null;
  capacidade: string;
  estado: Estado;
  portao: boolean;
  aprovada: boolean;
  aguardando_aprovacao: boolean;
  nota: string;
  provedor_escolhido: string | null;
  depende_de: string[];
  resultado: Record<string, string | null>;
  tentativas: Tentativa[];
}

export interface ResumoTrabalho {
  job_id: string;
  status: string;
  version: number;
  tasks_total: number;
  tasks_done: number;
  attempts: number;
  attempts_discarded: number;
  compute_seconds: number;
  cost_usd: number;
  cost_brl: number;
  simulated_cost_usd: number;
  evidence: Record<string, number>;
  outputs: Record<string, string>;
  /** Tarefa cujo vídeo é o entregue (último elo de acabamento pronto), ex.: "final/som". */
  delivered: string | null;
  output_seconds: number;
  cost_brl_per_output_minute: number | null;
  evidencia: Evidencia;
}

export interface TrabalhoBreve {
  id: string;
  projeto_id: string;
  projeto_slug: string;
  fonte_id: string;
  fonte_titulo: string;
  /** "referencia" = vídeo de terceiros, só para estudo: não publicar. */
  fonte_direitos: string;
  /** Motivo, em português, quando o trabalho inteiro caiu. */
  erro: string;
  receita: string;
  modo: string;
  estado: Estado;
  na_fila: boolean;
  versao: number;
  criado_em: string;
  resumo: ResumoTrabalho;
  videos: Partial<
    Record<"original" | "montar" | "cameras" | "legendar" | "som" | "comparar", string | null>
  >;
}

export interface Trabalho extends TrabalhoBreve {
  params: Record<string, unknown>;
  tarefas: Tarefa[];
  aguardando: string[];
}

export interface TomadaFonte {
  indice: number;
  inicio: number;
  fim: number;
  duracao: number;
  tipo: string;
}

export interface Fonte {
  id: string;
  projeto_id: string;
  titulo: string;
  origem: string;
  direitos: Direitos | string;
  video: string | null;
  medidas: Record<string, unknown>;
  tomadas_total: number;
  criado_em: string;
  tomadas?: TomadaFonte[];
}

export interface ImagemPersonagem {
  id: string;
  papel: string;
  artefato_id: string;
  url: string | null;
}

export interface Personagem {
  id: string;
  projeto_id: string;
  nome: string;
  ficha: unknown;
  imagens: ImagemPersonagem[];
}

export interface Projeto {
  id: string;
  slug: string;
  nome: string;
  nicho: string;
  idioma: string;
  config: Record<string, unknown>;
  fontes_total: number;
  personagens_total: number;
  trabalhos_total: number;
  criado_em: string;
}

export interface ProjetoCompleto extends Projeto {
  fontes: Fonte[];
  personagens: Personagem[];
  trabalhos: TrabalhoBreve[];
}

export interface ItemCatalogo {
  id: string;
  capacidade: string;
  provedor: string;
  estado: string;
  modelo?: string;
  licenca?: string;
  fonte?: string;
  observacao?: string;
  custo?: Record<string, unknown>;
  limites?: { min_s?: number; max_s?: number };
  /** Entra por um botão próprio ("Entregar quadro pronto"), não pela escolha de modelo. */
  manual?: boolean;
  /** Cobra por uso: só roda com teto de gasto definido. */
  pago: boolean;
}

export interface ResumoGeral {
  projetos: number;
  fontes: number;
  trabalhos: number;
  trabalhos_por_estado: Record<string, number>;
  tentativas: number;
  custo_usd: number;
  custo_brl: number;
  /** Dinheiro de verdade gasto em provedores pagos, e o teto definido pelo dono. */
  gasto_pago_usd: number;
  teto_gasto_usd: number;
  segundos_de_maquina: number;
}

export interface Saude {
  versao: string;
  dados: string;
  cambio_usd_brl: number;
  hf_token: boolean;
  fal_key: boolean;
  chaves: Record<string, boolean>;
  teto_gasto_usd: number;
  provedores: unknown;
}

export interface Pendencia {
  numero: number;
  titulo: string;
  feito: boolean;
  campos: { rotulo: string; valor: string }[];
  corpo: string;
}

export interface Pendencias {
  introducao: string;
  abertas: number;
  tarefas: Pendencia[];
}

export interface EtapaRoteiro {
  numero: number;
  titulo: string;
  situacao: "pronto" | "em andamento" | "esperando você" | "a fazer";
  campos: { rotulo: string; valor: string }[];
  corpo: string;
}

export interface Roteiro {
  introducao: string;
  contagem: Record<string, number>;
  etapas: EtapaRoteiro[];
}

export interface NovoTrabalho {
  fonte_id: string;
  receita?: string;
  modo?: string;
  personagem_id?: string | null;
  params?: Record<string, unknown>;
  provedores?: Record<string, string>;
  iniciar?: boolean;
}

// ------------------------------------------------------------------ transporte

export class ErroApi extends Error {
  status: number;
  constructor(status: number, message: string) {
    super(message);
    this.status = status;
  }
}

function mensagemDoErro(status: number, corpo: unknown): string {
  if (corpo && typeof corpo === "object" && "detail" in corpo) {
    const detail = (corpo as { detail: unknown }).detail;
    if (typeof detail === "string") return detail;
    // Erros de validação do FastAPI vêm como lista; mostramos de forma legível.
    if (Array.isArray(detail)) {
      return detail
        .map((d) => {
          if (d && typeof d === "object") {
            const item = d as { loc?: unknown[]; msg?: string };
            const campo = Array.isArray(item.loc) ? item.loc.slice(1).join(".") : "";
            return campo ? `${campo}: ${item.msg ?? ""}` : (item.msg ?? "");
          }
          return String(d);
        })
        .join("; ");
    }
  }
  if (status === 0) return "Não consegui falar com a fábrica. Ela está ligada (fabrica servir)?";
  return `A fábrica respondeu com erro ${status}.`;
}

async function pedir<T>(caminho: string, init?: RequestInit): Promise<T> {
  let resposta: Response;
  try {
    resposta = await fetch(caminho, init);
  } catch {
    throw new ErroApi(0, mensagemDoErro(0, null));
  }
  const texto = await resposta.text();
  let corpo: unknown = null;
  if (texto) {
    try {
      corpo = JSON.parse(texto);
    } catch {
      corpo = texto;
    }
  }
  if (!resposta.ok) throw new ErroApi(resposta.status, mensagemDoErro(resposta.status, corpo));
  return corpo as T;
}

function json<T>(caminho: string, metodo: string, body: unknown): Promise<T> {
  return pedir<T>(caminho, {
    method: metodo,
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
}

const enc = encodeURIComponent;

export const api = {
  saude: () => pedir<Saude>("/api/saude"),
  resumo: () => pedir<ResumoGeral>("/api/resumo"),
  catalogo: () => pedir<ItemCatalogo[]>("/api/catalogo"),

  projetos: () => pedir<Projeto[]>("/api/projetos"),
  projeto: (slug: string) => pedir<ProjetoCompleto>(`/api/projetos/${enc(slug)}`),
  criarProjeto: (nome: string, nicho: string) =>
    json<Projeto>("/api/projetos", "POST", { nome, nicho }),

  fonte: (id: string) => pedir<Fonte>(`/api/fontes/${enc(id)}`),
  enviarFonte: (slug: string, arquivo: File, direitos: string, titulo: string) => {
    const form = new FormData();
    form.append("arquivo", arquivo);
    form.append("direitos", direitos);
    if (titulo.trim()) form.append("titulo", titulo.trim());
    return pedir<Fonte>(`/api/projetos/${enc(slug)}/fontes`, { method: "POST", body: form });
  },

  criarPersonagem: (slug: string, nome: string, imagem: File, papel = "frente") => {
    const form = new FormData();
    form.append("nome", nome);
    form.append("imagem", imagem);
    form.append("papel", papel);
    return pedir<Personagem>(`/api/projetos/${enc(slug)}/personagens`, {
      method: "POST",
      body: form,
    });
  },
  adicionarImagem: (personagemId: string, imagem: File, papel: string) => {
    const form = new FormData();
    form.append("imagem", imagem);
    form.append("papel", papel);
    return pedir<Personagem>(`/api/personagens/${enc(personagemId)}/imagens`, {
      method: "POST",
      body: form,
    });
  },

  trabalhos: (projetoSlug?: string) =>
    pedir<TrabalhoBreve[]>(
      projetoSlug ? `/api/trabalhos?projeto=${enc(projetoSlug)}` : "/api/trabalhos",
    ),
  trabalho: (id: string) => pedir<Trabalho>(`/api/trabalhos/${enc(id)}`),
  criarTrabalho: (body: NovoTrabalho) => json<Trabalho>("/api/trabalhos", "POST", body),
  continuar: (id: string) => json<Trabalho>(`/api/trabalhos/${enc(id)}/continuar`, "POST", {}),
  // Aprovar tudo de uma vez exige pedido explícito (todas: true).
  aprovar: (id: string, tarefa?: string) =>
    json<Trabalho>(
      `/api/trabalhos/${enc(id)}/aprovar`,
      "POST",
      tarefa ? { tarefa } : { todas: true },
    ),
  /** Entrega um quadro-chave feito fora da fábrica (fica marcado como "externo"). */
  entregarQuadro: (id: string, tarefa: string, imagem: File) => {
    const form = new FormData();
    form.append("tarefa", tarefa);
    form.append("imagem", imagem);
    return pedir<Trabalho>(`/api/trabalhos/${enc(id)}/entregar`, { method: "POST", body: form });
  },
  refazer: (id: string, tarefa: string, nota: string, provedor?: string) =>
    json<Trabalho>(`/api/trabalhos/${enc(id)}/refazer`, "POST", {
      tarefa,
      nota,
      ...(provedor ? { provedor } : {}),
    }),

  pendencias: () => pedir<Pendencias>("/api/pendencias"),
  roteiro: () => pedir<Roteiro>("/api/roteiro"),
  marcarPendencia: (numero: number, feito: boolean) =>
    json<Pendencia>(`/api/pendencias/${numero}`, "POST", { feito }),
};
