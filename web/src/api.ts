// Cliente mínimo da API da fábrica (fabrica/api.py).
// Os tipos espelham os serializadores do servidor; os nomes dos campos são os da API.

export type Estado =
  | "pendente"
  | "rodando"
  | "concluido"
  | "falhou"
  | "desatualizado"
  | "aguardando"
  /** Parado por um teto de gasto (SPEC-016): não é erro; ver `parada`. */
  | "parado";

// "nenhuma": tentativa que ainda não produziu nada (rodando ou com erro).
export type Evidencia = "montagem" | "simulado" | "externo" | "generativo" | "nenhuma";

export type Direitos = "proprio" | "licenciado" | "sintetico" | "referencia";

/** Nota do conferente (SPEC-004). `medido: false` = não deu para medir (não é nota baixa). */
export interface Veredito {
  aprovado: boolean;
  nota: number | null;
  limiar: number | null;
  motivo: string;
  medido?: boolean;
  tentativa_conferida?: number | null;
  /** Juiz automático (SPEC-008): defeitos apontados e quem julgou ("ia", "rosto", "simulado"). */
  defeitos?: string[];
  juiz?: string;
}

export interface Tentativa {
  id: string;
  numero: number;
  veredito: Veredito | null;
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
  /** Conferência: chave da etapa que esta confere (null nas demais). */
  confere: string | null;
  max_tentativas: number;
  /** Número da tentativa escolhida pelo fundador ("aprovar a melhor"). */
  escolhida: number | null;
  reprovada_pelo_conferente: boolean;
  /** SPEC-008: a última conferência aprovou (pode ainda esperar o fundador no portão). */
  aprovada_pelo_conferente?: boolean;
  /** SPEC-008: portão humano planejado pela receita nesta conferência. */
  portao_humano?: boolean;
  chave: string;
  tomada: number | null;
  capacidade: string;
  estado: Estado;
  portao: boolean;
  /** Tipo do portão ("texto" = roteiro, lido antes de aprovar). Campo novo; pode não vir. */
  gate_tipo?: string | null;
  /** Tipo do portão: "" (imagem/quadro) ou "texto" (roteiro: leitura obrigatória). */
  portao_tipo?: string;
  leitura_obrigatoria?: boolean;
  aprovada: boolean;
  aguardando_aprovacao: boolean;
  nota: string;
  provedor_escolhido: string | null;
  depende_de: string[];
  resultado: Record<string, string | null>;
  tentativas: Tentativa[];
  /** Candidatas guardadas pelo laço de qualidade da imagem (vazio = etapa sem finalistas). */
  finalistas?: FinalistaEtapa[];
}

export interface FinalistaEtapa {
  numero: number;
  artefato_id: string;
  url: string;
  candidata: string | null;
  nota_do_juiz: number | null;
  aprovada_pelo_juiz: boolean | null;
  motivo_do_juiz: string | null;
  medidas: Record<string, unknown> | null;
  situacao: string | null;
  em_uso: boolean;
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
  /** Parado por teto (SPEC-016): tipo, motivo e números para a faixa. Nulo = não parado. */
  parada?: Parada | null;
  receita: string;
  modo: string;
  estado: Estado;
  na_fila: boolean;
  /** Esperando a vez da placa alugada (outro vídeo está usando): o aviso do motor, ou nulo. */
  fila_placa?: string | null;
  versao: number;
  criado_em: string;
  resumo: ResumoTrabalho;
  videos: Partial<
    Record<"original" | "montar" | "cameras" | "legendar" | "som" | "comparar" | "loja" | string, string | null>
  >;
  /** Vídeo pronto feito com material de terceiros: só teste. Nulo = ainda sem vídeo pronto. */
  material_terceiros?: boolean | null;
}

export interface Parada {
  tipo: "gasto_desligado" | "instalacao" | "video" | string;
  motivo: string;
  desde: string;
  libera_em?: string | null;
  teto_usd?: number;
  gasto_usd?: number;
  proxima_usd?: number;
}

export interface CampoUsado {
  origem?: "trabalho" | "projeto" | "fabrica";
  valor?: unknown;
  aplica?: boolean;
  repetido_pelo_pedido?: boolean;
}

/** Fotografia dos padrões gravada no trabalho (SPEC-016). Vazia = criado antes dos padrões. */
export interface FotografiaPadroes {
  versao_projeto?: number;
  campos?: Record<string, CampoUsado>;
  mudados_neste_video?: string[];
  ficha?: { personagem_id: string; versao: number | null; artefatos: Record<string, string> } | null;
  modelos?: Record<string, { id: string | null; origem?: string; motivo?: string }>;
  semente_base?: number | null;
  tetos?: { por_video_usd?: number | null; por_dia_usd?: number | null; instalacao_usd?: number };
  alteracoes?: { campo: string; de: unknown; para: unknown; por: string; quando: string; motivo: string }[];
  avisos?: string[];
}

export interface Trabalho extends TrabalhoBreve {
  params: Record<string, unknown>;
  padroes?: FotografiaPadroes;
  tarefas: Tarefa[];
  aguardando: string[];
  /** Versões irmãs criadas no mesmo pedido (vazio se o trabalho é único). */
  lote: VersaoLote[];
}

export interface VersaoLote {
  id: string;
  versao: number;
  estado: Estado;
  na_fila: boolean;
  /** Quadros-chave já prontos desta versão. */
  quadros: string[];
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
  /** Origem de um vídeo baixado pela coleta (endereço, autor, métricas, data da coleta). */
  coleta?: OrigemColeta | null;
}

export interface OrigemColeta {
  endereco: string;
  plataforma: string;
  autor: string;
  perfil: string;
  titulo: string;
  publicado_em: string | null;
  metricas: { visualizacoes: number | null; curtidas: number | null; comentarios: number | null };
  coletado_em: string | null;
}

export type SituacaoPerfil = "novo" | "coletando" | "pronto" | "erro";

export interface PerfilMonitorado {
  id: string;
  projeto_id: string;
  endereco: string;
  plataforma: string;
  nome: string;
  /** null = a rede não informou. */
  seguidores: number | null;
  situacao: SituacaoPerfil | string;
  criado_em: string | null;
  ultima_coleta_em: string | null;
  ultimo_erro: string;
  videos_total: number;
  ultima_coleta: { segundos?: number; videos?: number; avisos?: string[]; modelo?: string };
  na_fila: boolean;
}

export type SeloMinerado = "estourou" | "acima_do_normal" | "normal";

export interface VideoMinerado {
  id: string;
  projeto_id: string;
  perfil_id: string | null;
  plataforma: string;
  id_externo: string;
  endereco: string;
  titulo: string;
  autor: string;
  duracao: number | null;
  publicado_em: string | null;
  /** null = "não informado" pela rede (nunca zero no lugar de desconhecido). */
  visualizacoes: number | null;
  curtidas: number | null;
  comentarios: number | null;
  coletado_em: string | null;
  vezes_a_mediana: number | null;
  visualizacoes_por_dia: number | null;
  selo: SeloMinerado | null;
  /** Por que não deu para comparar, quando selo é null. */
  motivo: string;
  fonte_id: string | null;
}

export interface ResultadoBaixar {
  fonte: Fonte;
  video_id: string;
  ja_existia: boolean;
}

export interface ImagemPersonagem {
  id: string;
  papel: string;
  artefato_id: string;
  url: string | null;
  /** Nota de semelhança contra o mestre (null no mestre e em imagem sem nota). */
  nota_semelhanca?: number | null;
  estado?: string | null;
  evidencia?: string | null;
  /** Como foi conferida: "medidor" (nota local), "juiz_ia" ou "olho" (sem medidor). */
  conferido_por?: string | null;
  /** Versão da ficha em que a imagem entrou. */
  ficha_versao?: number | null;
  meta?: Record<string, unknown>;
}

export interface PoseFicha {
  papel: string;
  rotulo: string;
  feita: boolean;
  /** "rosto" e "angulo" têm medidor local; "olho" só o fundador confere. */
  conferencia: "rosto" | "angulo" | "olho";
}

export interface FichaInfo {
  /** Versão da ficha aprovada em uso (0 = nenhuma). */
  versao: number;
  historico: { versao: number; data: string; trabalho: string; papeis: string[] }[];
  progresso: {
    feitas: number;
    total: number;
    grupos: { grupo: string; rotulo: string; feitas: number; total: number; poses: PoseFicha[] }[];
  };
  // medidor/juiz_ia: só nota de verdade e aprovada; simulada: nota de teste; reprovada_aceita:
  // reprovada pelo conferente e aceita pelo fundador mesmo assim.
  conferencia: {
    medidor: number;
    juiz_ia: number;
    olho: number;
    simulada?: number;
    reprovada_aceita?: number;
  };
}

export interface Personagem {
  id: string;
  projeto_id: string;
  nome: string;
  /** Bíblia escrita (SPEC-004); null em personagem antigo sem bíblia. */
  ficha: Biblia | null;
  /** Só as imagens em uso (da versão aprovada). */
  imagens: ImagemPersonagem[];
  /** Imagens substituídas por uma versão mais nova da ficha (guardadas, fora de uso). */
  imagens_anteriores?: ImagemPersonagem[];
  ficha_info?: FichaInfo;
  /** Só em GET /api/personagens/{id}: trabalhos de rostos e de ficha, o mais novo primeiro. */
  trabalhos?: TrabalhoBreve[];
}

export interface VozPersonagem {
  provedor?: string;
  modelo?: string;
  voz_id?: string;
  ajustes?: Record<string, number | string | boolean>;
  amostra?: string;
}

/** Bíblia da personagem (fabrica/ficha.py). */
export interface Biblia {
  aparencia?: string;
  idade_aparente?: number;
  profissao_declarada?: string;
  nunca_muda?: string[];
  pode_mudar?: string[];
  guarda_roupa?: { nome: string; descricao: string }[];
  nao_e_pessoa_real?: { declarado: boolean; data: string };
  busca_reversa?: { feita: boolean; data: string };
  ficha_aprovada?: { data: string; trabalho: string; versao?: number };
  /** Ficha completa (versão 2): todos opcionais. */
  dentes?: string;
  tracos_a_ignorar?: string[];
  roupa_assinatura?: string;
  cenario_padrao?: string;
  voz?: VozPersonagem;
  ficha_versao?: number;
  [campo: string]: unknown;
}

export type TipoReferencia = "roupa" | "cenario" | "objeto" | "produto" | "outro";

export interface Referencia {
  id: string;
  projeto_id: string;
  tipo: TipoReferencia;
  nome: string;
  artefato_id: string;
  url: string | null;
  criado_em: string;
}

export interface BibliotecaReferencias {
  tipos: TipoReferencia[];
  limite: number;
  referencias: Referencia[];
}

export interface CampoPadrao {
  nome: string;
  rotulo: string;
  grupo: string;
  tipo: "opcao" | "sim_nao" | "numero" | "inteiro" | "texto" | "lista" | "mapa" | "id";
  opcoes: string[];
  rotulos: string[];
  ajuda: string;
  valor: unknown;
  origem: "projeto" | "fabrica";
  minimo: number | null;
  maximo: number | null;
}

export interface PadroesProjeto {
  versao: number;
  valores: Record<string, unknown>;
  /** Valor do projeto já com o nome do parâmetro da receita (para o formulário). */
  parametros: Record<string, unknown>;
  parametros_com_padrao: string[];
  provedores: Record<string, string>;
  personagem_id: string | null;
  campos: CampoPadrao[];
  travas: { nome: string; texto: string }[];
  avisos: string[];
  ficha_atual: number | null;
  teto_instalacao_usd: number;
  trabalhos_em_versao_antiga: string[];
  mensagem?: string;
}

export interface Projeto {
  id: string;
  slug: string;
  nome: string;
  nicho: string;
  idioma: string;
  config: Record<string, unknown>;
  /** Versão dos padrões em vigor (0 = sem padrões). */
  padroes_versao?: number;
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
  /** Nome da variável do .env que este modelo exige (null = não precisa de chave). */
  chave: string | null;
  /** A chave está preenchida no .env (nunca o valor). */
  chave_presente: boolean;
}

/** Um campo do formulário de uma receita (fabrica/recipes.py, Campo). */
export interface Campo {
  nome: string;
  rotulo: string;
  tipo:
    | "texto"
    | "texto_longo"
    | "numero"
    | "sim_nao"
    | "opcao"
    | "idioma"
    | "personagem"
    | "referencias"
    | "provedor"
    | string;
  ajuda: string;
  padrao: unknown;
  opcoes: string[];
  rotulos: string[];
  obrigatorio: boolean;
  capacidade: string | null;
  grupo: string;
}

export interface Receita {
  id: string;
  titulo: string;
  descricao: string;
  params: Record<string, string>;
  precisa_de_fonte: boolean;
  campos: Campo[];
}

export interface EtapaEstimada {
  capacidade: string;
  modelo_id: string | null;
  modelo?: string;
  provedor?: string;
  tipo_custo?: string;
  pago: boolean;
  estimado: boolean;
  motivo?: string;
  quantidade: number;
  usd_cada: number;
  usd_total: number;
  chave?: string | null;
  chave_presente?: boolean;
}

export interface Estimativa {
  receita: string;
  versoes: number;
  etapas: EtapaEstimada[];
  por_versao_usd: number;
  total_usd: number;
  total_brl: number;
  gratis: string[];
  /** Etapas simuladas (custo zero porque não são de verdade). */
  simulado: string[];
  nao_estimado: {
    capacidade: string;
    modelo?: string | null;
    motivo: string;
    /** Faixa aproximada (pela duração do vídeo), quando dá para ter uma ideia. */
    aproximado?: { usd_min: number; usd_max: number; rotulo?: string; base?: string };
  }[];
  avisos: string[];
  teto_usd: number;
  gasto_usd: number;
  restante_usd: number;
  tem_portao: boolean;
  /** Rostos, ficha e juiz: custo se nada for refeito (total_usd = pior caso, tudo refeito). */
  minimo_usd?: number;
  /** Juiz automático (SPEC-008): o pior caso dito em palavras. */
  pior_caso?: string;
  max_tentativas?: number;
  /** Há etapa paga sem estimativa: o total é um piso ("a partir de"). Campo novo; pode não vir. */
  a_partir_de?: boolean;
  /** "ate": tudo que pode cobrar está na conta; "a_partir_de": há etapa paga fora dela. */
  total_tipo?: "ate" | "a_partir_de";
  /** Faixa aproximada do que ficou fora da conta, já multiplicada pelas versões. */
  aproximado_fora_da_conta_usd?: { usd_min: number; usd_max: number; rotulo?: string } | null;
  /** Ficha completa: custo de cada grupo (mínimo e pior caso, com refações). */
  por_grupo?: CustoGrupo[];
  /** Rostos e ficha: custo típico (cada imagem passa de primeira; mediana do já cobrado ou conta). */
  tipico_usd?: number;
  tipico_brl?: number;
  /** Rostos e ficha: reserva de segurança (pior caso, tudo refeito até o limite). */
  reserva_usd?: number;
  /** "Custo típico: US$ … (… imagens × …, medido em …) · reserva de segurança: até US$ …". */
  tipico_texto?: string;
}

export interface CustoGrupo {
  grupo: string;
  rotulo: string;
  imagens: number;
  minimo_usd: number;
  ate_usd: number;
  /** Típico do grupo (cada imagem passa de primeira). */
  tipico_usd?: number;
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
  /** Módulo de receita que não carregou → erro (vazio = tudo carregou). */
  receitas_com_erro?: Record<string, string>;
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
  fonte_id?: string | null;
  /** Slug do projeto (receitas que não precisam de vídeo de origem). */
  projeto?: string;
  receita?: string;
  modo?: string;
  personagem_id?: string | null;
  params?: Record<string, unknown>;
  provedores?: Record<string, string>;
  iniciar?: boolean;
  /** SPEC-016: false = ignora os padrões do projeto. */
  usar_padroes?: boolean;
}

export interface PedidoRostos {
  quantidade: number;
  provedor?: string;
}

export interface PedidoFicha {
  tamanho?: "minima" | "padrao" | "completa";
  provedor?: string;
  papeis?: string[];
  /** Só na completa: giro, expressoes, dentes, corpo, maos, roupa, cenario. */
  grupos?: string[];
}

// ------------------------------------------------------------------ máquina de vendas (SPEC-020)

export interface FormatoApi {
  id: string;
  ordem: number;
  nome: string;
  descricao: string;
  /** Receita do motor que executa o formato (pode ainda não estar registrada). */
  receita: string | null;
  receita_registrada: boolean;
  situacao: "pronto" | "em_construcao" | string;
  /** Por que ainda não existe (quando não há receita). */
  bloqueio: string | null;
  pede_do_dono: string[];
  custo: { min_brl: number; max_brl: number; por: string; marca: string; simbolo: string; texto: string };
  tem_rosto: boolean;
  selo_ia: string;
  precisa_de_fonte: boolean;
  /** Estratégia de venda do formato (SPEC-020 3.4.1). Pode não vir em fábrica antiga. */
  estrategia?: Estrategia | null;
  /** "motor" (receita própria) ou "blocos" (formato de blocos, criado pela tela própria). */
  familia?: "motor" | "blocos" | string;
  /** false = não aparece na escolha de formato das campanhas. */
  aceita_campanha?: boolean;
  /** Formato de blocos: id do arquivo (null no cartão do formato livre). */
  formato_blocos?: string | null;
  entradas?: EntradaBlocos[];
  criar_por?: string;
}

// ------------------------------------------------------------------ formatos de blocos (F6)

export type TipoEntradaBlocos =
  | "texto"
  | "texto_longo"
  | "lista"
  | "numero"
  | "sim_nao"
  | "cor"
  | "opcao"
  | "oferta"
  | "personagem"
  | "material"
  | "imagem"
  | "materiais"
  | "trecho"
  | "video_de_origem";

export interface EntradaBlocos {
  id: string;
  rotulo: string;
  tipo: TipoEntradaBlocos | string;
  obrigatoria: boolean;
  exemplo: unknown;
  ajuda: string;
  opcoes: string[];
  padrao: unknown;
}

export interface BlocoDoFormato {
  id: string;
  tipo: string;
  nome_do_tipo: string;
  duracao_s: number | string | null;
  construido: boolean;
  gratis: boolean;
  animado: boolean;
  se: string[];
  opcional: boolean;
  movel: boolean;
}

export interface FormatoBlocos {
  id: string;
  nome: string;
  descricao: string;
  arquivo: string;
  origem: "fabrica" | "instalado" | string;
  valido: boolean;
  erro: string | null;
  entradas: EntradaBlocos[];
  exemplo: Record<string, unknown>;
  blocos: BlocoDoFormato[];
  pronto: boolean;
  gratis: boolean;
  tem_animado_opcional: boolean;
  duracao_aprox_s: number;
}

export interface TipoBloco {
  id: string;
  nome: string;
  descricao?: string;
  construido: boolean;
  gratis: boolean;
  [campo: string]: unknown;
}

export interface TiposBlocos {
  tipos: TipoBloco[];
  opcoes: Record<string, string[]>;
  limites: { blocos_max: number; duracao_min_s: number; duracao_max_s: number; total_max_s: number; variacoes_max: number };
}

/** Um bloco do plano (fabrica/blocos/plano.py); só o que a tela lê. */
export interface BlocoPlano {
  id?: string;
  tipo: string;
  duracao_s: number;
  texto?: { tela?: string; fala?: string; [k: string]: unknown };
  fonte?: Record<string, unknown>;
  elementos?: Record<string, unknown>;
  revisar?: { confianca?: "alta" | "media" | "baixa" | string; aviso?: string };
  [campo: string]: unknown;
}

export interface PlanoBlocos {
  formato?: string;
  global?: Record<string, unknown>;
  blocos: BlocoPlano[];
  eixos?: Record<string, unknown>;
  variacao?: { indice: number; semente: number; resumo: string[]; combinacoes: number; mesma_cara: boolean };
  [campo: string]: unknown;
}

export interface RespostaPlanoBlocos {
  formato: string;
  plano: PlanoBlocos;
  fonte_id: string | null;
  pendentes: string[];
  pronto_para_criar: boolean;
  duracao_s: number;
  blocos: string[];
  combinacoes: number;
  estimativa: {
    calculada: boolean;
    usd?: number;
    brl?: number;
    marca?: string;
    fonte?: string;
    texto?: string;
    conferencia?: { ok: boolean; erro?: string };
    motor?: Estimativa;
  };
}

export interface RespostaVariacoes {
  semente: number;
  n: number;
  combinacoes: number;
  mesma_cara: boolean;
  planos: PlanoBlocos[];
}

export interface PedidoTrabalhosBlocos {
  projeto?: string | null;
  fonte_id?: string | null;
  formato?: string;
  entradas?: Record<string, unknown>;
  plano?: PlanoBlocos;
  n?: number;
  semente?: number | null;
  mesma_cara?: boolean | null;
  qualidade?: string | null;
  iniciar?: boolean;
}

export interface CortesFonte {
  cortes_novos: number[];
  ignorados: number[];
  tomadas: number;
  fonte_id: string;
  lista: { indice: number; inicio: number; fim: number; duracao: number; corte_manual: boolean }[];
}

export interface PlanoDecomposto {
  fonte_id: string;
  projeto_id: string;
  plano: PlanoBlocos;
  duracao_s: number;
  pendentes: string[];
  pronto_para_criar: boolean;
  tipos_permitidos: { id: string; nome: string; construido: boolean; gratis: boolean }[];
  tem_transcricao: boolean;
  estimativa: RespostaPlanoBlocos["estimativa"];
}

/** Estratégia de venda (SPEC-020 3.4.1). Todos os campos são opcionais na tela. */
export interface Estrategia {
  serve_para?: string;
  tipos_oferta?: string[];
  nichos?: string[];
  estrutura?: { parte: string; segundos?: string; o_que: string }[];
  ganchos?: string[];
  ganchos_regra?: string;
  chamadas?: string[];
  link_por_rede?: Record<string, string>;
  redes?: string[];
  cadencia?: Record<string, string>;
  duracao?: { min_s?: number; max_s?: number; marca?: string; texto?: string };
  medicao?: Record<string, string>;
  regras?: string[];
  [campo: string]: unknown;
}

export interface Qualidade {
  id: string;
  nome: string;
  descricao: string;
}

export interface OpcoesMaquina {
  redes: string[];
  saude_conta: string[];
  tipos_oferta: string[];
  origens_material: string[];
  qualidades: Qualidade[];
  limite_postagens_padrao: number;
}

export interface MaterialOferta {
  id: string;
  tipo: "foto" | "video" | string;
  origem: "proprio" | "fornecedor" | "terceiros" | string;
  nome: string;
  prova_origem: string;
  artefato_id: string;
  url: string | null;
  criado_em: string;
}

export interface Oferta {
  id: string;
  projeto_id: string;
  nome: string;
  tipo: string;
  preco_brl: number | null;
  links: Record<string, string>;
  chamada_final: string;
  pode_dizer: string[];
  nao_pode_dizer: string[];
  musica: Record<string, string>;
  observacao: string;
  arquivada: boolean;
  materiais: MaterialOferta[];
  materiais_por_origem: Record<string, number>;
  avisos: string[];
  criado_em: string;
  atualizado_em: string;
}

export interface NovaOferta {
  nome: string;
  tipo: string;
  preco_brl?: number | null;
  links?: Record<string, string>;
  chamada_final?: string;
  pode_dizer?: string[];
  nao_pode_dizer?: string[];
  musica?: Record<string, string>;
  observacao?: string;
}

export interface Conta {
  id: string;
  projeto_id: string;
  rede: string;
  arroba: string;
  titular: string;
  idioma: string;
  pais: string;
  limite_dia: number;
  saude: "ok" | "atencao" | "parada" | string;
  observacao: string;
  avisos: string[];
  criado_em: string;
  atualizado_em: string;
}

export interface NovaConta {
  rede: string;
  arroba: string;
  titular?: string;
  idioma?: string;
  pais?: string;
  limite_dia?: number;
  saude?: string;
  observacao?: string;
}

// ------------------------------------------------------------------ mídia (fabrica/api_midia.py)

/** De onde vem a miniatura: vídeo pronto, imagem gerada, vídeo de origem ou só o nome. */
export type OrigemMiniatura = "video" | "imagem" | "origem" | "nome";

export interface PreviaFormato {
  url: string;
  tipo: "video" | "imagem";
  poster: string | null;
  /** "referência" = material de terceiros, só exibido nesta máquina. */
  etiqueta: "nosso resultado" | "teste interno" | "referência";
  legenda: string;
}

export interface PersonagemComProjeto extends Personagem {
  projeto_slug: string;
  projeto_nome: string;
}

// ------------------------------------------------------------------ campanhas e lotes (SPEC-020)

export interface Campanha {
  id: string;
  projeto_id: string;
  nome: string;
  oferta_id: string;
  oferta_nome: string;
  formato: string;
  formato_nome: string;
  formato_situacao: string;
  contas: string[];
  contas_detalhe: { id: string; rede: string; arroba: string }[];
  qualidade: string | null;
  qualidade_efetiva: string;
  personagem_id: string | null;
  params: Record<string, unknown>;
  legenda: string;
  hashtags: string[];
  estado: "ativa" | "arquivada" | string;
  lotes_total: number;
  criado_em: string;
  /** Só o que a campanha trocou da estratégia do formato (null = a do formato). */
  estrategia?: Partial<Estrategia> | null;
  estrategia_efetiva?: Estrategia | null;
}

export interface NovaCampanha {
  oferta_id: string;
  formato: string;
  contas?: string[];
  nome?: string;
  qualidade?: string | null;
  personagem_id?: string | null;
  legenda?: string;
  hashtags?: string[];
  estrategia?: Partial<Estrategia> | null;
  params?: Record<string, unknown>;
}

export interface ItemLote {
  id: string;
  ordem: number;
  entrada: Record<string, unknown> & { variacao_de?: string };
  job_id: string | null;
  estado: string;
  estado_motor: string | null;
  parada: Parada | null;
  erro: string;
  custo_usd: number;
  custo_brl: number;
  custo_simulado_usd: number;
  evidencia: string;
  video: string | null;
  /** Miniatura real (vídeo pronto, imagem pronta ou o material do produto). */
  miniatura?: string | null;
  /** Todas as variações entregues pelo mesmo trabalho. */
  videos?: { tarefa: string; url: string }[];
  /** Selo "feito com IA" do vídeo pronto (null = ainda não há vídeo). */
  selo_ia?: boolean | null;
  /** Feito com material de terceiros: teste interno, nunca vai para a pasta de postar. */
  material_terceiros?: boolean | null;
}

export interface Lote {
  id: string;
  campanha_id: string;
  projeto_id: string;
  formato: string;
  receita: string | null;
  quantidade: number;
  qualidade: string;
  estado: "rascunho" | "confirmado" | "pausado" | "cancelado" | string;
  teto_por_video_usd: number | null;
  /** Teto do lote inteiro, em dólares (obrigatório para confirmar). */
  teto_usd?: number | null;
  alteracoes_teto?: { de: number | null; para: number; por: string; quando: string; motivo: string }[];
  /** Gasto pago (cobrado ou reservado) somado de todos os vídeos do lote. */
  gasto_pago_usd?: number;
  estimativa: {
    min_brl?: number;
    max_brl?: number;
    marca?: string;
    simbolo?: string;
    texto?: string;
    teto_sugerido_usd?: number;
  } | null;
  situacao: string;
  contagem: Record<string, number>;
  custo_usd: number;
  custo_brl: number;
  custo_simulado_usd: number;
  evidencia: string;
  itens?: ItemLote[];
  pasta: unknown;
  confirmado_em: string | null;
  criado_em: string;
  avisos: string[];
}

export interface NovoLote {
  quantidade?: number;
  qualidade?: string;
  /** Um item por vídeo: fonte (formatos que partem de um vídeo) e/ou parâmetros só dele (ex.: estilo). */
  itens?: { fonte_id?: string; params?: Record<string, unknown> }[];
  /** Parâmetros que valem para todos os vídeos do lote (ex.: achadinhos: `ofertas_ids`). */
  params?: Record<string, unknown>;
  teto_por_video_usd?: number | null;
  teto_usd?: number | null;
  confirmar?: boolean;
  iniciar?: boolean;
}

export interface ResultadoPasta {
  pasta: string;
  videos: { ordem: number; job_id: string; tarefa?: string; arquivo: string; redes: string[]; aviso_ia: boolean }[];
  pulados: { ordem: number; job_id: string | null; tarefa?: string; motivo: string }[];
}

// ------------------------------------------------------------------ loja: estilos e copy

export interface EstiloLoja {
  id: string;
  nome: string;
  descricao: string;
  fonte: string;
  fonte_legenda?: string;
  animacao: string;
  jeito_de_entrar?: string;
  emoji: boolean;
  emojis?: string[];
  maiusculas: boolean;
  padrao: boolean;
  /** Imagem 540×960 desenhada pelo próprio motor, com o mesmo código do vídeo. */
  amostra_url?: string | null;
  cores?: {
    texto?: string;
    fundo?: string;
    caixa?: boolean;
    destaque?: string;
    item?: string;
    texto_item?: string;
    chamada?: string;
    contorno_legenda?: string;
  };
}

export interface VariacaoCopy {
  tipo_gancho: string;
  gancho_tela: string;
  falas: string[];
  textos_de_tela: string[];
  chamada_final: string;
  legenda_post: string;
  hashtags: string[];
  narracao?: string;
}

export interface CopyLoja {
  formato: string;
  idioma?: string;
  origem?: string;
  oferta?: Record<string, unknown>;
  variacoes: VariacaoCopy[];
}

// ------------------------------------------------------------------ redes: publicações e números

export interface LeituraPublicacao {
  vezes_a_mediana: number | null;
  mediana_da_conta: number | null;
  marcos: Record<string, { marco?: string; visualizacoes: number | null; como: string }>;
  selo_24h: string | null;
  selo_72h: string | null;
  selo_7d: string | null;
  comissao_por_mil: number | null;
  explicacao: string;
}

export interface Publicacao {
  id: string;
  conta_id: string;
  rede: string;
  endereco: string;
  titulo: string;
  legenda: string;
  hashtags: string[];
  link: string;
  selo_ia: boolean;
  publicidade: boolean;
  job_id: string | null;
  lote_id: string | null;
  campanha_id: string | null;
  oferta_id: string | null;
  formato: string | null;
  origem: string;
  estado: string;
  publicado_em: string | null;
  aprovado_em: string | null;
  erro: string;
  criado_em: string | null;
  visualizacoes: number | null;
  curtidas: number | null;
  comentarios: number | null;
  compartilhamentos: number | null;
  salvos: number | null;
  medido_em: string | null;
  leitura?: LeituraPublicacao;
  vendas?: number;
  /** Só a comissão CONFIRMADA (pedido concluído ou pago). */
  comissao_brl?: number | null;
  /** Comissão estimada ou pendente (ainda pode cair). */
  comissao_estimada_brl?: number | null;
  vendas_canceladas?: number;
  valor_vendido_brl?: number | null;
  aviso_leitura?: string;
  selo_ia_motivo?: string;
  id_pedido?: string | null;
  enviando_desde?: string | null;
}

export interface ContaPublicavel {
  conta_id: string;
  rede: string;
  arroba: string;
  pode_publicar: boolean;
  pode_agendar: boolean;
  motivo: string;
  como: string;
  postagens_hoje: number;
  limite_dia: number;
}

export interface VideoPublicavel {
  job_id: string;
  receita: string;
  criado_em: string | null;
  evidencia: string | null;
  selo_ia: boolean | null;
  selo_ia_motivo: string;
  pode_publicar: boolean;
  motivo: string;
  contas: ContaPublicavel[];
}

export interface Publicaveis {
  projeto: string;
  contas: { conta_id: string; rede: string; arroba: string; saude: string; postagens_hoje: number; limite_dia: number }[];
  videos: VideoPublicavel[];
}

export interface NumerosConta {
  conta_id: string;
  rede: string;
  arroba: string;
  mediana_visualizacoes: number | null;
  medianas_marco: Record<string, number | null>;
  mediana_comissao_por_mil: number | null;
  publicacoes: Publicacao[];
}

export interface ResultadoSincronizar {
  conta_id: string;
  ok: boolean;
  lidos: number;
  erro?: string;
  avisos?: string[];
  mensagem?: string;
}

// ------------------------------------------------------------------ mercado: varredura e perfis

export interface NumeroMercado {
  nome: string;
  valor: unknown;
  fonte: string;
  evidencia: string;
  dia?: string;
  link?: string;
}

export interface PerfilVigiado {
  id: string;
  endereco: string;
  plataforma: string;
  pais: string;
  nicho: string;
  motivo: string;
  ativo: boolean;
  /** De onde veio: "semente" (lista inicial da fábrica) ou "dono". */
  origem?: string;
  confirmado_em?: string | null;
  ultimo_erro?: string;
}

export interface Varreduras {
  rodando: boolean;
  agendador: Record<string, unknown>;
  varreduras: Record<string, unknown>[];
}

// ------------------------------------------------------------------ placa (fabrica/api_placa.py)

export interface NivelPlaca {
  texto?: string;
  brl?: number;
  usd?: number;
  total_minimo_brl?: number;
  total_pior_caso_brl?: number;
  imagem_base?: { minimo_brl?: number; pior_caso_brl?: number; [k: string]: unknown };
  [k: string]: unknown;
}

export interface EstimativaPlaca {
  tomadas: number;
  segundos_video: number;
  niveis: Record<string, NivelPlaca>;
  aviso: string;
}

// ------------------------------------------------------------------ redes (fabrica/api_integracoes.py)

export interface SituacaoRede {
  conta_id: string;
  rede: string;
  arroba: string;
  ligada: boolean;
  portas_possiveis: string[];
  /** O que está guardado para a conta (nome → sim/não); nunca o valor. */
  autorizacao_guardada: boolean | Record<string, boolean>;
  ultima_sincronizacao: string | null;
  ultimo_erro: string;
  postagens_hoje: number;
  limite_dia: number;
  estado?: string;
  porta?: string;
  mensagem?: string;
  pode_ler?: boolean;
  pode_publicar?: boolean;
  link_autorizar?: string | null;
  config?: Record<string, string>;
  [campo: string]: unknown;
}

export interface GrupoNumeros {
  chave: string;
  publicacoes: number;
  visualizacoes: number;
  curtidas: number;
  comentarios: number;
  vendas: number;
  comissao_brl: number;
  comissao_estimada_brl?: number;
  valor_vendido_brl: number;
  promissores: number;
  vencedores: number;
  sem_numero: number;
}

export interface NumerosProjeto {
  projeto: string;
  por: string;
  grupos: GrupoNumeros[];
  vendas_sem_video: { quantidade: number; comissao_brl: number; comissao_estimada_brl?: number };
}

// ------------------------------------------------------------------ mercado (fabrica/api_inteligencia.py)

export interface ItemRanking {
  id: string;
  titulo: string;
  tipo?: string;
  autor?: string;
  nicho: string;
  pais: string;
  fonte: string;
  categoria?: string;
  link: string;
  miniatura: string | null;
  pontos: number;
  motivo: string;
  visualizacoes?: number | null;
  vezes_a_mediana?: number | null;
  selo?: string | null;
  estado?: string;
  dia?: string;
  numeros?: NumeroMercado[];
  duracao?: number | null;
  curto?: boolean;
  longo?: boolean;
  grupo?: string;
  publicado_em?: string | null;
  acao?: AcaoMercado | null;
}

export interface NichoSugerido {
  nicho: string;
  pontos: number;
  paises: string[];
  motivo: string;
  formato?: string;
  exemplos_produtos?: string[];
  exemplos_videos?: { titulo: string; link: string; visualizacoes: number | null }[];
  acao?: AcaoMercado | null;
}

/** O botão de cada item do mercado (nada é criado sozinho: o painel abre o formulário). */
export type AcaoMercado =
  | { tipo: "criar_projeto"; nicho: string; formato?: string; paises?: string[] }
  | {
      tipo: "criar_oferta";
      nome: string;
      preco?: number | null;
      moeda?: string | null;
      link?: string;
      fonte?: string;
      nicho?: string;
      descoberta_id?: string;
      preco_rotulo?: string | null;
      vendas_30_dias?: number;
      vendas_rotulo?: string;
      observacao?: string;
    }
  | {
      tipo: "modelar_video";
      url: string;
      duracao_s?: number | null;
      titulo?: string;
      descoberta_id?: string;
      plataforma?: string | null;
      rota?: string;
    };

export interface ResumoMercado {
  ultima_varredura: { id: string; terminada_em: string; situacao: string } | null;
  ultimo_dia_com_dados: string | null;
  fontes: {
    funcionando: number;
    barradas: number;
    esperando_chave: number;
    com_erro: number;
    nao_varridas: number;
    pagas: number;
    instaveis: number;
    detalhe: { id: string; nome: string; situacao: string }[];
  };
  nichos: { nicho: string; motivo: string; formato?: string; paises?: string[]; pontos: number; acao?: AcaoMercado | null }[];
  produtos: {
    id: string;
    titulo: string;
    tipo?: string;
    nicho?: string;
    fonte: string;
    miniatura?: string | null;
    motivo: string;
    pontos: number;
    acao?: AcaoMercado | null;
  }[];
  videos: {
    id: string;
    titulo: string;
    autor?: string;
    nicho?: string;
    fonte: string;
    miniatura?: string | null;
    visualizacoes?: number | null;
    duracao?: number | null;
    motivo: string;
    pontos: number;
    acao?: AcaoMercado | null;
  }[];
  sairam_do_ranking: number;
}

export interface SugestoesMercado {
  id: string;
  criada_em: string | null;
  provedor: string;
  modelo?: string;
  evidencia: string;
  custo_usd: number;
  sugestoes: { projeto: string; porque: string; formato: string; fontes: string[]; acao?: AcaoMercado | null }[];
}

export interface EstadoPlaca {
  tem_chave: boolean;
  o_que_fazer?: string;
  saldo_usd?: number;
  maquinas?: { id: string; nome: string; estado: string; da_fabrica: boolean }[];
  sobras_da_fabrica?: { id: string; nome: string; estado: string; da_fabrica: boolean }[];
  volumes?: Record<string, unknown>[];
  erros?: string[];
  aviso?: string | null;
  zero?: boolean;
}

export interface ResultadoLimpeza {
  apagadas: { id: string; nome: string }[];
  falhas: { id: string; nome: string; erro: string }[];
  restam: unknown[];
  erro?: string;
  o_que_fazer?: string;
}

// ------------------------------------------------------------------ voz do personagem

export interface QualidadeVoz {
  abafada?: boolean;
  curta?: boolean;
  aviso?: string | null;
  motivo?: string;
  [k: string]: unknown;
}

export interface FinalistaVoz {
  amostra: string;
  nome: string;
  origem: string;
  referencia_texto?: string;
  qualidade?: QualidadeVoz;
  escolhida_pela_fabrica?: boolean;
  atual: boolean;
}

export interface EstadoVoz {
  tem_amostra: boolean;
  amostra?: string | null;
  arquivo?: string | null;
  origem?: string;
  descricao?: string | null;
  qualidade?: QualidadeVoz;
  aviso?: string | null;
  evidencia?: string | null;
  o_que_fazer?: string;
  finalistas: FinalistaVoz[];
  criacao?: { trabalho?: string; estado?: string; erro?: string; aviso?: string; custo_usd?: number; colhida?: boolean };
  como_funciona?: string;
}

/** Custo previsto de uma sessão de placa de voz (criar ou converter). */
export interface EstimativaVoz {
  previsto_usd: number;
  previsto_brl: number;
  teto_usd: number;
  minutos_placa?: number;
  segundos_audio?: number;
  texto?: string;
  o_que_e?: string;
  simulado?: boolean;
  [k: string]: unknown;
}

export interface RespostaCriarVoz {
  estimativa: EstimativaVoz;
  criado: boolean;
  trabalho?: string;
  para_que_serve?: string;
}

export interface RespostaConverterVoz {
  estimativa: EstimativaVoz;
  gravacao?: QualidadeVoz & { ruidosa?: boolean };
  avisos: string[];
  como_funciona?: string;
  simulado?: boolean;
  criado: boolean;
  trabalho?: string;
}

/** Gravação enviada como artefato de entrada (tipo "audio"). */
export interface AudioEnviado {
  artefato_id: string;
  url?: string | null;
  duracao_s?: number;
  aviso?: string | null;
}

export interface RankingMercado {
  gerado_em: string;
  ultimo_dia_com_dados: string | null;
  produtos_em_alta: ItemRanking[];
  videos_para_modelar: ItemRanking[];
  nichos_sugeridos: NichoSugerido[];
  videos_por_nicho?: Record<string, ItemRanking[]>;
  ideias_em_videos_longos?: ItemRanking[];
  como_ler: string;
  /** Quantos itens saíram do ranking (não vieram na leitura mais recente). */
  sairam_do_ranking?: number;
}

// ------------------------------------------------------------------ transporte

export class ErroApi extends Error {
  status: number;
  /** Erros por campo (validação da API: `detail = [{loc: [..., campo], msg}]`). */
  campos: Record<string, string>;
  constructor(status: number, message: string, campos: Record<string, string> = {}) {
    super(message);
    this.status = status;
    this.campos = campos;
  }
}

function camposDoErro(corpo: unknown): Record<string, string> {
  const campos: Record<string, string> = {};
  const detail = corpo && typeof corpo === "object" ? (corpo as { detail?: unknown }).detail : null;
  if (!Array.isArray(detail)) return campos;
  for (const d of detail) {
    const item = d as { loc?: unknown[]; msg?: string };
    const campo = Array.isArray(item.loc) ? String(item.loc[item.loc.length - 1] ?? "") : "";
    if (campo && item.msg) campos[campo] = campos[campo] ? `${campos[campo]}; ${item.msg}` : item.msg;
  }
  return campos;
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
  if (!resposta.ok)
    throw new ErroApi(resposta.status, mensagemDoErro(resposta.status, corpo), camposDoErro(corpo));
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

/** Tabela de custos (GET /api/custos): típico, pior caso (reserva) e a base de cada número. */
export type BaseCusto = "medido" | "calculado" | "estimado" | "nao_medido";

export interface ItemCusto {
  id: string;
  o_que: string;
  nivel: "rascunho" | "padrao" | "maximo" | null;
  tipico_usd: number | null;
  tipico_brl: number | null;
  pior_caso_usd: number | null;
  pior_caso_brl: number | null;
  base: BaseCusto;
  amostras: number;
  observacao: string;
}

export interface TabelaCustos {
  cambio_usd_brl: number;
  referencia: string;
  niveis: { id: string; nome: string }[];
  como_ler: Record<string, string>;
  grupos: { id: string; nome: string; itens: ItemCusto[] }[];
}

export const api = {
  saude: () => pedir<Saude>("/api/saude"),
  resumo: () => pedir<ResumoGeral>("/api/resumo"),
  catalogo: () => pedir<ItemCatalogo[]>("/api/catalogo"),
  custos: () => pedir<TabelaCustos>("/api/custos"),
  receitas: () => pedir<Receita[]>("/api/receitas"),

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

  // ---- ficha de personagem (SPEC-004)
  personagem: (id: string) => pedir<Personagem>(`/api/personagens/${enc(id)}`),
  /** Personagem nova, sem foto: nasce da bíblia (conferida antes; com erro, nada é criado). */
  criarPersonagemComBiblia: (slug: string, nome: string, biblia: Biblia) => {
    const form = new FormData();
    form.append("nome", nome);
    form.append("biblia", JSON.stringify(biblia));
    return pedir<Personagem>(`/api/projetos/${enc(slug)}/personagens`, { method: "POST", body: form });
  },
  salvarBiblia: (id: string, biblia: Biblia) =>
    json<Personagem>(`/api/personagens/${enc(id)}/biblia`, "PUT", biblia),
  estimarRostos: (id: string, body: PedidoRostos) =>
    json<Estimativa>(`/api/personagens/${enc(id)}/rostos/estimar`, "POST", body),
  gerarRostos: (id: string, body: PedidoRostos) =>
    json<Trabalho>(`/api/personagens/${enc(id)}/rostos`, "POST", body),
  escolherMestre: (id: string, trabalhoId: string, tarefa: string, aceitarSimulado = false) =>
    json<Personagem>(`/api/personagens/${enc(id)}/mestre`, "POST", {
      trabalho_id: trabalhoId,
      tarefa,
      aceitar_simulado: aceitarSimulado,
    }),
  estimarFicha: (id: string, body: PedidoFicha) =>
    json<Estimativa>(`/api/personagens/${enc(id)}/ficha/estimar`, "POST", body),
  gerarFicha: (id: string, body: PedidoFicha) =>
    json<Trabalho>(`/api/personagens/${enc(id)}/ficha`, "POST", body),
  aprovarFicha: (id: string, trabalhoId: string) =>
    json<Personagem>(`/api/personagens/${enc(id)}/ficha/aprovar`, "POST", { trabalho_id: trabalhoId }),

  trabalhos: (projetoSlug?: string) =>
    pedir<TrabalhoBreve[]>(
      projetoSlug ? `/api/trabalhos?projeto=${enc(projetoSlug)}` : "/api/trabalhos",
    ),
  trabalho: (id: string) => pedir<Trabalho>(`/api/trabalhos/${enc(id)}`),
  criarTrabalho: (body: NovoTrabalho) => json<Trabalho>("/api/trabalhos", "POST", body),
  /** Custo antes de gerar: monta o plano sem gravar nada. */
  estimar: (body: NovoTrabalho) => json<Estimativa>("/api/trabalhos/estimar", "POST", body),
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
  /** Conferência reprovada: usa uma tentativa mesmo assim (sem número = a de maior nota). */
  aprovarMelhor: (id: string, tarefa: string, tentativa?: number) =>
    json<Trabalho>(`/api/trabalhos/${enc(id)}/aprovar-melhor`, "POST", {
      tarefa,
      ...(tentativa ? { tentativa } : {}),
    }),
  desistir: (id: string, tarefa?: string) =>
    json<Trabalho>(`/api/trabalhos/${enc(id)}/desistir`, "POST", tarefa ? { tarefa } : {}),
  /** Novo teto por vídeo deste trabalho (fica registrado). */
  aumentarTeto: (id: string, teto: number, motivo: string) =>
    json<Trabalho>(`/api/trabalhos/${enc(id)}/teto`, "POST", { teto_por_video_usd: teto, motivo }),

  // ---- padrões do projeto (SPEC-016)
  padroes: (slug: string) => pedir<PadroesProjeto>(`/api/projetos/${enc(slug)}/padroes`),
  salvarPadroes: (slug: string, valores: Record<string, unknown>, versaoBase: number, nota = "") =>
    json<PadroesProjeto>(`/api/projetos/${enc(slug)}/padroes`, "PUT", {
      valores,
      nota,
      versao_base: versaoBase,
    }),
  refazer: (id: string, tarefa: string, nota: string, provedor?: string) =>
    json<Trabalho>(`/api/trabalhos/${enc(id)}/refazer`, "POST", {
      tarefa,
      nota,
      ...(provedor ? { provedor } : {}),
    }),

  // ---- coleta de vídeos de referência (SPEC-010)
  perfis: (slug: string) => pedir<PerfilMonitorado[]>(`/api/projetos/${enc(slug)}/perfis`),
  acompanhar: (slug: string, endereco: string) =>
    json<PerfilMonitorado>(`/api/projetos/${enc(slug)}/perfis`, "POST", { endereco }),
  recolher: (perfilId: string) =>
    json<PerfilMonitorado>(`/api/perfis/${enc(perfilId)}/recolher`, "POST", {}),
  removerPerfil: (perfilId: string) =>
    pedir<{ removido: string }>(`/api/perfis/${enc(perfilId)}`, { method: "DELETE" }),
  referencias: (slug: string) =>
    pedir<BibliotecaReferencias>(`/api/projetos/${enc(slug)}/referencias`),
  enviarReferencia: (slug: string, imagem: File, tipo: TipoReferencia, nome = "") => {
    const form = new FormData();
    form.append("imagem", imagem);
    form.append("tipo", tipo);
    form.append("nome", nome);
    return pedir<Referencia>(`/api/projetos/${enc(slug)}/referencias`, {
      method: "POST",
      body: form,
    });
  },
  renomearReferencia: (refId: string, nome: string) =>
    json<Referencia>(`/api/referencias/${enc(refId)}`, "PATCH", { nome }),
  apagarReferencia: (refId: string) =>
    pedir<{ removido: string }>(`/api/referencias/${enc(refId)}`, { method: "DELETE" }),
  minerados: (slug: string, soEstourados = false) =>
    pedir<VideoMinerado[]>(
      `/api/projetos/${enc(slug)}/minerados${soEstourados ? "?so_estourados=true" : ""}`,
    ),
  baixarMinerado: (videoId: string) =>
    json<ResultadoBaixar>(`/api/minerados/${enc(videoId)}/baixar`, "POST", {}),
  baixarAvulso: (slug: string, endereco: string) =>
    json<ResultadoBaixar>(`/api/projetos/${enc(slug)}/baixar`, "POST", { endereco }),

  pendencias: () => pedir<Pendencias>("/api/pendencias"),
  roteiro: () => pedir<Roteiro>("/api/roteiro"),
  marcarPendencia: (numero: number, feito: boolean) =>
    json<Pendencia>(`/api/pendencias/${numero}`, "POST", { feito }),

  // ---- máquina de vendas (SPEC-020): formatos, ofertas e contas
  formatos: () => pedir<FormatoApi[]>("/api/formatos"),
  opcoesMaquina: () => pedir<OpcoesMaquina>("/api/maquina/opcoes"),
  ofertas: (slug: string, arquivadas = false) =>
    pedir<Oferta[]>(`/api/projetos/${enc(slug)}/ofertas${arquivadas ? "?arquivadas=true" : ""}`),
  criarOferta: (slug: string, body: NovaOferta) => json<Oferta>(`/api/projetos/${enc(slug)}/ofertas`, "POST", body),
  atualizarOferta: (id: string, body: Partial<NovaOferta> & { arquivada?: boolean }) =>
    json<Oferta>(`/api/ofertas/${enc(id)}`, "PATCH", body),
  apagarOferta: (id: string) =>
    pedir<{ removida: string; arquivada: boolean }>(`/api/ofertas/${enc(id)}`, { method: "DELETE" }),
  enviarMaterial: (ofertaId: string, arquivo: File, origem: string, nome = "", provaOrigem = "") => {
    const form = new FormData();
    form.append("arquivo", arquivo);
    form.append("origem", origem);
    form.append("nome", nome);
    form.append("prova_origem", provaOrigem);
    return pedir<MaterialOferta>(`/api/ofertas/${enc(ofertaId)}/materiais`, { method: "POST", body: form });
  },
  apagarMaterial: (ofertaId: string, materialId: string) =>
    pedir<{ removido: string }>(`/api/ofertas/${enc(ofertaId)}/materiais/${enc(materialId)}`, { method: "DELETE" }),
  contas: (slug: string) => pedir<Conta[]>(`/api/projetos/${enc(slug)}/contas`),
  criarConta: (slug: string, body: NovaConta) => json<Conta>(`/api/projetos/${enc(slug)}/contas`, "POST", body),
  atualizarConta: (id: string, body: Partial<NovaConta>) => json<Conta>(`/api/contas/${enc(id)}`, "PATCH", body),
  apagarConta: (id: string) => pedir<{ removida: string }>(`/api/contas/${enc(id)}`, { method: "DELETE" }),
  qualidades: () => pedir<Qualidade[]>("/api/qualidades"),
  campanhas: (slug: string) => pedir<Campanha[]>(`/api/projetos/${enc(slug)}/campanhas`),
  criarCampanha: (slug: string, body: NovaCampanha) =>
    json<Campanha>(`/api/projetos/${enc(slug)}/campanhas`, "POST", body),
  atualizarCampanha: (id: string, body: Partial<NovaCampanha> & { estado?: string }) =>
    json<Campanha>(`/api/campanhas/${enc(id)}`, "PATCH", body),
  lotesDaCampanha: (id: string) => pedir<Lote[]>(`/api/campanhas/${enc(id)}/lotes`),
  lote: (id: string) => pedir<Lote>(`/api/lotes/${enc(id)}`),
  pedirLote: (campanhaId: string, body: NovoLote) =>
    json<Lote>(`/api/campanhas/${enc(campanhaId)}/lotes`, "POST", body),
  confirmarLote: (id: string, tetoUsd: number, iniciar = true) =>
    json<Lote>(`/api/lotes/${enc(id)}/confirmar`, "POST", { iniciar, teto_usd: tetoUsd }),
  cancelarLote: (id: string) => json<Lote>(`/api/lotes/${enc(id)}/cancelar`, "POST", {}),
  mudarTetoLote: (id: string, tetoUsd: number, motivo = "") =>
    json<Lote>(`/api/lotes/${enc(id)}/teto`, "POST", { teto_usd: tetoUsd, motivo }),
  pausarLote: (id: string) => json<Lote>(`/api/lotes/${enc(id)}/pausar`, "POST", {}),
  retomarLote: (id: string) => json<Lote>(`/api/lotes/${enc(id)}/retomar`, "POST", {}),
  variacoesLote: (id: string, jobId: string, quantidade = 1) =>
    json<Lote>(`/api/lotes/${enc(id)}/variacoes`, "POST", { job_id: jobId, quantidade }),
  pastaLote: (id: string, incluirSimulados = false) =>
    json<ResultadoPasta>(`/api/lotes/${enc(id)}/pasta`, "POST", { incluir_simulados: incluirSimulados }),
  formato: (id: string) => pedir<FormatoApi>(`/api/formatos/${enc(id)}`),

  // ---- formatos de blocos (fabrica/api_blocos.py) e cortes à mão (fabrica/api_tomadas.py)
  formatosBlocos: () => pedir<FormatoBlocos[]>("/api/blocos/formatos"),
  tiposBlocos: () => pedir<TiposBlocos>("/api/blocos/tipos"),
  planoBlocos: (body: { formato: string; entradas: Record<string, unknown>; projeto?: string | null; fonte_id?: string | null }) =>
    json<RespostaPlanoBlocos>("/api/blocos/plano", "POST", body),
  estimarPlanoBlocos: (body: { plano: PlanoBlocos; projeto?: string | null; fonte_id?: string | null }) =>
    json<Omit<RespostaPlanoBlocos, "formato" | "plano" | "fonte_id" | "combinacoes">>("/api/blocos/estimar", "POST", body),
  variacoesBlocos: (body: { plano: PlanoBlocos; n: number; semente?: number | null; mesma_cara?: boolean | null }) =>
    json<RespostaVariacoes>("/api/blocos/variacoes", "POST", body),
  criarBlocos: (body: PedidoTrabalhosBlocos) =>
    json<Trabalho & { lote_id: string | null; trabalhos: string[]; avisos: string[] }>("/api/blocos/trabalhos", "POST", body),
  decomporFonte: (fonteId: string, body: { tomadas?: number[]; produto?: string | null; qualidade?: string | null }) =>
    json<PlanoDecomposto>(`/api/fontes/${enc(fonteId)}/plano-de-blocos`, "POST", body),
  cortarFonte: (fonteId: string, instantes: number[]) =>
    json<CortesFonte>(`/api/fontes/${enc(fonteId)}/cortar`, "POST", { instantes }),

  // ---- loja (fabrica/api_loja.py)
  estilosLoja: () => pedir<{ padrao: string; estilos: EstiloLoja[] }>("/api/loja/estilos"),
  gerarCopy: (body: {
    projeto: string;
    formato: string;
    oferta_id?: string | null;
    /** Achadinhos: uma oferta por produto, na ordem do vídeo. */
    ofertas_ids?: string[] | null;
    params?: Record<string, unknown>;
    provedor?: string | null;
  }) => json<Trabalho>("/api/loja/copy", "POST", body),
  verCopy: (jobId: string) => pedir<CopyLoja>(`/api/loja/trabalhos/${enc(jobId)}/copy`),
  editarCopy: (jobId: string, variacoes: VariacaoCopy[]) =>
    json<Trabalho>(`/api/loja/trabalhos/${enc(jobId)}/copy`, "PUT", { variacoes }),

  // ---- placa (fabrica/api_placa.py)
  estimarPlaca: (body: { fonte_id: string; tomadas?: number[]; camadas?: boolean; teto_placa_usd?: number | null }) =>
    json<EstimativaPlaca>("/api/placa/estimar", "POST", body),
  vozPersonagem: (id: string) => pedir<EstadoVoz>(`/api/personagens/${enc(id)}/voz`),
  enviarVoz: (id: string, audio: File) => {
    const form = new FormData();
    form.append("audio", audio);
    return pedir<{ amostra: string; duracao_s?: number; aviso?: string | null; qualidade?: QualidadeVoz }>(
      `/api/personagens/${enc(id)}/voz`,
      { method: "POST", body: form },
    );
  },
  /** Criar a voz pela descrição. Com so_estimar, só o custo previsto (nada é cobrado). */
  criarVoz: (id: string, body: { descricao: string; tomadas?: number; teto_placa_usd?: number | null; so_estimar?: boolean; provedor?: string }) =>
    json<RespostaCriarVoz>(`/api/personagens/${enc(id)}/voz/criar`, "POST", body),
  escolherVoz: (id: string, amostra: string) =>
    json<EstadoVoz>(`/api/personagens/${enc(id)}/voz/escolher`, "POST", { amostra }),
  /** Converter uma gravação para a voz do personagem. Com soEstimar, só confere e estima. */
  converterVoz: (id: string, audio: File, soEstimar: boolean, tetoUsd?: number | null) => {
    const form = new FormData();
    form.append("audio", audio);
    form.append("so_estimar", soEstimar ? "true" : "false");
    if (tetoUsd != null) form.append("teto_placa_usd", String(tetoUsd));
    return pedir<RespostaConverterVoz>(`/api/personagens/${enc(id)}/voz/converter`, { method: "POST", body: form });
  },
  /**
   * Envia uma gravação como artefato de entrada (tipo "audio") para usar num trabalho.
   * A fábrica ainda não tem esta rota (pedido ao motor): o painel trata o 404/405.
   */
  enviarAudio: (slug: string, audio: File) => {
    const form = new FormData();
    form.append("audio", audio);
    return pedir<AudioEnviado>(`/api/projetos/${enc(slug)}/audios`, { method: "POST", body: form });
  },
  estadoPlaca: () => pedir<EstadoPlaca>("/api/placa/estado"),
  limparPlaca: () => json<ResultadoLimpeza>("/api/placa/limpar", "POST", {}),
  escolherFinalista: (jobId: string, tarefa: string, finalista: number) =>
    json<Trabalho & { troca?: { etapa: string; finalista: number; refazer: string[]; mudou: boolean } }>(
      `/api/trabalhos/${enc(jobId)}/finalista`,
      "POST",
      { tarefa, finalista },
    ),

  // ---- mídia (fabrica/api_midia.py)
  miniaturaUrl: (jobId: string) => `/api/trabalhos/${enc(jobId)}/miniatura`,
  miniaturas: (ids: string[]) =>
    pedir<Record<string, { url: string; origem: OrigemMiniatura }>>(`/api/miniaturas?trabalhos=${ids.map(enc).join(",")}`),
  previasFormatos: () => pedir<Record<string, PreviaFormato>>("/api/previas-formatos"),
  todosPersonagens: () => pedir<PersonagemComProjeto[]>("/api/personagens"),

  // ---- redes (fabrica/api_integracoes.py)
  integracoesDoProjeto: (slug: string) => pedir<SituacaoRede[]>(`/api/projetos/${enc(slug)}/integracoes`),
  configurarIntegracao: (contaId: string, body: { porta?: string; ligada?: boolean; config?: Record<string, string> }) =>
    json<SituacaoRede>(`/api/contas/${enc(contaId)}/integracao`, "PUT", body),
  conectarConta: (contaId: string) =>
    json<{ link: string; explicacao: string }>(`/api/contas/${enc(contaId)}/integracao/conectar`, "POST", {
      retorno: window.location.href,
    }),
  sincronizarConta: (contaId: string) =>
    json<ResultadoSincronizar>(`/api/contas/${enc(contaId)}/sincronizar`, "POST", {}),
  numerosDaConta: (contaId: string) => pedir<NumerosConta>(`/api/contas/${enc(contaId)}/numeros`),
  publicacoesDoTrabalho: (jobId: string) => pedir<Publicacao[]>(`/api/trabalhos/${enc(jobId)}/publicacoes`),
  publicacoesPendentes: (slug: string) => pedir<Publicacao[]>(`/api/projetos/${enc(slug)}/publicacoes/pendentes`),
  registrarPublicacao: (body: { conta_id: string; endereco: string; job_id?: string | null; ler_agora?: boolean }) =>
    json<Publicacao>("/api/publicacoes", "POST", body),
  digitarNumeros: (pubId: string, body: Record<string, number>) =>
    json<{ serie: unknown[] }>(`/api/publicacoes/${enc(pubId)}/numeros`, "POST", body),
  pedirPublicacao: (body: { job_id: string; conta_id: string; legenda?: string; hashtags?: string[]; selo_ia?: boolean }) =>
    json<Publicacao>("/api/publicacoes/pedir", "POST", body),
  publicaveis: (slug: string, contaId = "") =>
    pedir<Publicaveis>(`/api/projetos/${enc(slug)}/publicaveis?limite=100${contaId ? `&conta_id=${enc(contaId)}` : ""}`),
  /** Publicação "incerta": o dono conferiu na rede e diz o que aconteceu. */
  resolverPublicacao: (
    pubId: string,
    body: { acao: "saiu"; endereco: string } | { acao: "nao_saiu" } | { acao: "reenviar"; confirmo_que_nao_saiu: true },
  ) => json<Publicacao>(`/api/publicacoes/${enc(pubId)}/resolver`, "POST", body),
  sincronizarProjeto: (slug: string) => json<ResultadoSincronizar[]>(`/api/projetos/${enc(slug)}/sincronizar`, "POST", {}),
  aprovarPublicacao: (pubId: string) => json<Publicacao>(`/api/publicacoes/${enc(pubId)}/aprovar`, "POST", {}),
  enviarPublicacao: (pubId: string) => json<Publicacao>(`/api/publicacoes/${enc(pubId)}/enviar`, "POST", {}),
  cancelarPublicacao: (pubId: string) => json<Publicacao>(`/api/publicacoes/${enc(pubId)}/cancelar`, "POST", {}),
  importarVendas: (slug: string, arquivo: File, plataforma: string) => {
    const form = new FormData();
    form.append("arquivo", arquivo);
    form.append("plataforma", plataforma);
    return pedir<Record<string, unknown>>(`/api/projetos/${enc(slug)}/vendas/importar`, { method: "POST", body: form });
  },

  ranking: (pais = "", nicho = "") =>
    pedir<RankingMercado>(
      `/api/inteligencia/ranking?limite=60${pais ? `&pais=${enc(pais)}` : ""}${nicho ? `&nicho=${enc(nicho)}` : ""}`,
    ),
  varrer: () => json<{ ok: boolean; mensagem: string }>("/api/inteligencia/varrer", "POST", {}),
  varreduras: () => pedir<Varreduras>("/api/inteligencia/varreduras?limite=3"),
  queroModelar: (id: string, projeto: string) =>
    json<Record<string, unknown>>(`/api/inteligencia/descobertas/${enc(id)}/modelar`, "POST", { projeto }),
  descartar: (id: string, desfazer = false) =>
    json<Record<string, unknown>>(`/api/inteligencia/descobertas/${enc(id)}/descartar`, "POST", { desfazer }),
  perfisVigiados: () => pedir<PerfilVigiado[]>("/api/inteligencia/perfis"),
  deixarDeSeguir: (id: string) =>
    pedir<{ id: string; endereco: string; removido: boolean }>(`/api/inteligencia/perfis/${enc(id)}`, { method: "DELETE" }),
  resumoMercado: () => pedir<ResumoMercado>("/api/inteligencia/resumo"),
  sugestoes: () => pedir<SugestoesMercado[]>("/api/inteligencia/sugestoes?limite=1"),
  gerarSugestoes: () => json<SugestoesMercado>("/api/inteligencia/sugestoes", "POST", {}),
  vigiarPerfil: (endereco: string, pais: string, nicho: string) =>
    json<{ id: string }>("/api/inteligencia/perfis", "POST", { endereco, pais, nicho }),
  numerosDoProjeto: (slug: string, por = "conta") =>
    pedir<NumerosProjeto>(`/api/projetos/${enc(slug)}/numeros?por=${enc(por)}`),
};
