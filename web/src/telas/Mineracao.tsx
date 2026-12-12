// Aba "Mineração" do projeto (SPEC-010): acompanhar perfis de outras pessoas, ver quais
// vídeos estouraram e baixar os melhores como REFERÊNCIA (só estudo local).
import { useEffect, useState, type FormEvent } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { api, type PerfilMonitorado, type VideoMinerado } from "../api";
import {
  ROTULO_PLATAFORMA,
  ROTULO_SELO,
  ROTULO_SITUACAO_PERFIL,
  data,
  dia,
  duracao,
  metrica,
} from "../texto";
import { Carregando, Erro, Vazio, mensagem, useCarregar } from "../ui";

const AVISO_TERCEIROS =
  "Vídeos de terceiros entram só como referência de estudo: a fábrica não os envia para serviços de fora e o que você publica é sempre o vídeo novo.";

export default function Mineracao({ slug, onMudou }: { slug: string; onMudou: () => void }) {
  const [soEstourados, setSoEstourados] = useState(false);
  const perfis = useCarregar(() => api.perfis(slug), [slug]);
  const videos = useCarregar(() => api.minerados(slug, soEstourados), [slug, soEstourados]);
  const coletando = (perfis.dados ?? []).some((p) => p.situacao === "coletando" || p.na_fila);

  // Enquanto algum perfil está sendo recolhido, a tela confere a cada 3 s.
  useEffect(() => {
    if (!coletando) return;
    const id = window.setInterval(() => {
      void perfis.recarregar();
      void videos.recarregar();
    }, 3000);
    return () => window.clearInterval(id);
  }, [coletando, perfis.recarregar, videos.recarregar]);

  async function recarregarTudo() {
    await Promise.all([perfis.recarregar(), videos.recarregar()]);
  }

  return (
    <div className="space-y-5">
      <div
        role="note"
        className="rounded-md border border-amber-400/40 bg-amber-400/10 px-3 py-2 text-sm text-amber-100"
      >
        {AVISO_TERCEIROS}
      </div>

      <div className="grid gap-5 lg:grid-cols-[1fr_22rem]">
        <section aria-labelledby="perfis-titulo" className="space-y-3">
          <h2 id="perfis-titulo" className="text-lg font-semibold">
            Perfis acompanhados
          </h2>
          <Erro>{perfis.erro}</Erro>
          {!perfis.dados ? (
            <Carregando />
          ) : perfis.dados.length === 0 ? (
            <Vazio titulo="Nenhum perfil acompanhado">
              Cole ao lado o endereço de um perfil ou canal que faz sucesso no seu nicho.
            </Vazio>
          ) : (
            <ul className="panel divide-y divide-line">
              {perfis.dados.map((p) => (
                <LinhaPerfil key={p.id} p={p} onMudou={recarregarTudo} />
              ))}
            </ul>
          )}
        </section>

        <div className="space-y-4">
          <Acompanhar slug={slug} onFeito={recarregarTudo} />
          <BaixarAvulso
            slug={slug}
            onFeito={async () => {
              await videos.recarregar();
              onMudou();
            }}
          />
        </div>
      </div>

      <section aria-labelledby="videos-titulo" className="space-y-3">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <h2 id="videos-titulo" className="text-lg font-semibold">
            Vídeos, do mais fora da curva para o menos
          </h2>
          <label className="flex items-center gap-2 text-sm">
            <input
              type="checkbox"
              checked={soEstourados}
              onChange={(e) => setSoEstourados(e.target.checked)}
            />
            Só os que estouraram
          </label>
        </div>
        <p className="text-[0.85rem] text-muted">
          "Vezes acima do normal" compara cada vídeo com a mediana dos vídeos recolhidos do mesmo
          perfil (precisa de pelo menos 5). É uma regra simples, não um estudo: estourou = 5 vezes
          ou mais; acima do normal = 2 vezes ou mais.
        </p>
        <Erro>{videos.erro}</Erro>
        {!videos.dados ? (
          <Carregando />
        ) : videos.dados.length === 0 ? (
          <Vazio titulo={soEstourados ? "Nenhum vídeo estourou ainda" : "Nenhum vídeo recolhido"}>
            Acompanhe um perfil para ver os vídeos dele aqui.
          </Vazio>
        ) : (
          <TabelaVideos
            slug={slug}
            videos={videos.dados}
            onBaixou={async () => {
              await videos.recarregar();
              onMudou();
            }}
          />
        )}
      </section>
    </div>
  );
}

// ------------------------------------------------------------------ perfis

function LinhaPerfil({ p, onMudou }: { p: PerfilMonitorado; onMudou: () => Promise<void> }) {
  const [erro, setErro] = useState<string | null>(null);
  const [ocupado, setOcupado] = useState(false);
  const rodando = p.situacao === "coletando" || p.na_fila;

  async function agir(fn: () => Promise<unknown>) {
    setOcupado(true);
    setErro(null);
    try {
      await fn();
      await onMudou();
    } catch (e) {
      setErro(mensagem(e));
    } finally {
      setOcupado(false);
    }
  }

  return (
    <li className="space-y-1.5 px-4 py-3">
      <div className="flex flex-wrap items-center gap-x-4 gap-y-1">
        <div className="min-w-[12rem] flex-1">
          <div className="font-semibold">{p.nome || p.endereco}</div>
          <div className="text-[0.8rem] text-muted">
            {ROTULO_PLATAFORMA[p.plataforma] ?? p.plataforma} · seguidores: {metrica(p.seguidores)}{" "}
            · {p.videos_total} vídeos
          </div>
        </div>
        <div className="text-[0.82rem]">
          <span className={p.situacao === "erro" ? "font-semibold text-red-200" : ""}>
            {rodando ? "Recolhendo agora…" : (ROTULO_SITUACAO_PERFIL[p.situacao] ?? p.situacao)}
          </span>
          {p.ultima_coleta_em && (
            <div className="text-muted">Última coleta: {data(p.ultima_coleta_em)}</div>
          )}
        </div>
        <button
          type="button"
          className="btn btn-secondary btn-small"
          disabled={rodando || ocupado}
          onClick={() => agir(() => api.recolher(p.id))}
        >
          Atualizar
        </button>
        <button
          type="button"
          className="btn btn-secondary btn-small"
          disabled={rodando || ocupado}
          onClick={() => {
            if (window.confirm("Parar de acompanhar este perfil? Vídeos já baixados continuam.")) {
              void agir(() => api.removerPerfil(p.id));
            }
          }}
        >
          Remover
        </button>
      </div>
      {p.situacao === "erro" && p.ultimo_erro && <Erro>{p.ultimo_erro}</Erro>}
      <Erro>{erro}</Erro>
    </li>
  );
}

function Acompanhar({ slug, onFeito }: { slug: string; onFeito: () => Promise<void> }) {
  const [endereco, setEndereco] = useState("");
  const [erro, setErro] = useState<string | null>(null);
  const [enviando, setEnviando] = useState(false);

  async function enviar(e: FormEvent) {
    e.preventDefault();
    setEnviando(true);
    setErro(null);
    try {
      await api.acompanhar(slug, endereco.trim());
      setEndereco("");
      await onFeito();
    } catch (err) {
      setErro(mensagem(err));
    } finally {
      setEnviando(false);
    }
  }

  return (
    <form onSubmit={enviar} className="panel space-y-2 p-4" aria-label="Acompanhar perfil">
      <label htmlFor="perfil-endereco" className="field-label">
        Endereço do perfil ou canal
      </label>
      <input
        id="perfil-endereco"
        className="input"
        value={endereco}
        onChange={(e) => setEndereco(e.target.value)}
        placeholder="https://www.youtube.com/@canal"
        required
      />
      <p className="field-help">
        A fábrica olha os 30 vídeos mais recentes, um por vez. Pode levar alguns minutos.
      </p>
      <Erro>{erro}</Erro>
      <button type="submit" className="btn btn-primary" disabled={!endereco.trim() || enviando}>
        {enviando ? "Cadastrando…" : "Acompanhar"}
      </button>
    </form>
  );
}

function BaixarAvulso({ slug, onFeito }: { slug: string; onFeito: () => Promise<void> }) {
  // Vindo do Mercado ("Modelar este vídeo"): ?endereco=... já preenche o campo.
  const [busca] = useSearchParams();
  const doMercado = busca.get("endereco") ?? "";
  const [endereco, setEndereco] = useState(doMercado);
  const [erro, setErro] = useState<string | null>(null);
  const [ok, setOk] = useState<string | null>(null);
  const [enviando, setEnviando] = useState(false);

  async function enviar(e: FormEvent) {
    e.preventDefault();
    setEnviando(true);
    setErro(null);
    setOk(null);
    try {
      const r = await api.baixarAvulso(slug, endereco.trim());
      setOk(r.ja_existia ? "Este vídeo já estava na fábrica." : "Vídeo baixado como referência.");
      setEndereco("");
      await onFeito();
    } catch (err) {
      setErro(mensagem(err));
    } finally {
      setEnviando(false);
    }
  }

  return (
    <form
      onSubmit={enviar}
      className={`panel space-y-2 p-4 ${doMercado ? "border-accent ring-1 ring-accent/40" : ""}`}
      aria-label="Baixar um vídeo avulso"
    >
      {doMercado && (
        <p className="rounded-md bg-accent-soft/60 px-2.5 py-1.5 text-[0.82rem]">
          Veio do Mercado. Baixe como referência; depois abra “Novo trabalho” e escolha “Refazer vídeo” com ele.
        </p>
      )}
      <label htmlFor="avulso-endereco" className="field-label">
        Baixar um vídeo avulso
      </label>
      <input
        id="avulso-endereco"
        className="input"
        value={endereco}
        onChange={(e) => setEndereco(e.target.value)}
        placeholder="https://… endereço de um vídeo"
        required
      />
      <p className="field-help">Até 3 minutos e 200 MB. Entra como referência.</p>
      <Erro>{erro}</Erro>
      {ok && (
        <p role="status" className="text-sm text-emerald-200">
          {ok}
        </p>
      )}
      <button type="submit" className="btn btn-secondary" disabled={!endereco.trim() || enviando}>
        {enviando ? "Baixando…" : "Baixar como referência"}
      </button>
    </form>
  );
}

// ------------------------------------------------------------------ vídeos

const COR_SELO: Record<string, string> = {
  estourou: "bg-red-400/10 text-red-200 ring-red-400/40",
  acima_do_normal: "bg-amber-400/10 text-amber-200 ring-amber-400/40",
  normal: "bg-white/[0.04] text-slate-300 ring-white/15",
};

function Selo({ v }: { v: VideoMinerado }) {
  if (!v.selo) {
    return (
      <span className="text-[0.8rem] text-muted" title={v.motivo}>
        sem base para comparar
      </span>
    );
  }
  return (
    <span
      className={`rounded px-1.5 py-0.5 text-[0.75rem] font-semibold ring-1 ring-inset ${COR_SELO[v.selo]}`}
    >
      {ROTULO_SELO[v.selo]}
    </span>
  );
}

function TabelaVideos({
  slug,
  videos,
  onBaixou,
}: {
  slug: string;
  videos: VideoMinerado[];
  onBaixou: () => Promise<void>;
}) {
  return (
    <div className="panel overflow-x-auto">
      <table className="w-full text-left text-sm">
        <thead className="border-b border-line text-[0.8rem] text-muted">
          <tr>
            <th className="px-3 py-2">Vídeo</th>
            <th className="px-3 py-2 text-right">Vezes acima do normal</th>
            <th className="px-3 py-2">Selo</th>
            <th className="px-3 py-2 text-right">Visualizações</th>
            <th className="px-3 py-2 text-right">Curtidas</th>
            <th className="px-3 py-2 text-right">Comentários</th>
            <th className="px-3 py-2">Publicado</th>
            <th className="px-3 py-2">Duração</th>
            <th className="px-3 py-2">
              <span className="sr-only">Ações</span>
            </th>
          </tr>
        </thead>
        <tbody className="divide-y divide-line">
          {videos.map((v) => (
            <LinhaVideo key={v.id} slug={slug} v={v} onBaixou={onBaixou} />
          ))}
        </tbody>
      </table>
    </div>
  );
}

function LinhaVideo({
  slug,
  v,
  onBaixou,
}: {
  slug: string;
  v: VideoMinerado;
  onBaixou: () => Promise<void>;
}) {
  const [erro, setErro] = useState<string | null>(null);
  const [baixando, setBaixando] = useState(false);

  async function baixar() {
    setBaixando(true);
    setErro(null);
    try {
      await api.baixarMinerado(v.id);
      await onBaixou();
    } catch (e) {
      setErro(mensagem(e));
    } finally {
      setBaixando(false);
    }
  }

  return (
    <tr className="align-top">
      <td className="max-w-[22rem] px-3 py-2">
        <div className="font-semibold">{v.titulo || v.id_externo}</div>
        <div className="text-[0.78rem] text-muted">
          {v.autor && `${v.autor} · `}
          {v.endereco && (
            <a
              href={v.endereco}
              target="_blank"
              rel="noopener noreferrer"
              className="text-accent underline"
            >
              ver original
            </a>
          )}
        </div>
        {v.coletado_em && (
          <div className="text-[0.75rem] text-muted">Métricas de {data(v.coletado_em)}</div>
        )}
        <Erro>{erro}</Erro>
      </td>
      <td className="px-3 py-2 text-right tabular" title={v.motivo || undefined}>
        {v.vezes_a_mediana == null ? "—" : `${v.vezes_a_mediana.toLocaleString("pt-BR")}×`}
      </td>
      <td className="px-3 py-2">
        <Selo v={v} />
      </td>
      <td className="px-3 py-2 text-right tabular">{metrica(v.visualizacoes)}</td>
      <td className="px-3 py-2 text-right tabular">{metrica(v.curtidas)}</td>
      <td className="px-3 py-2 text-right tabular">{metrica(v.comentarios)}</td>
      <td className="px-3 py-2 whitespace-nowrap">{dia(v.publicado_em)}</td>
      <td className="px-3 py-2 whitespace-nowrap">
        {v.duracao == null ? "não informado" : duracao(v.duracao)}
      </td>
      <td className="px-3 py-2 whitespace-nowrap">
        {v.fonte_id ? (
          <Link to={`/projeto/${slug}/fontes`} className="btn btn-secondary btn-small">
            Abrir fonte
          </Link>
        ) : (
          <button
            type="button"
            className="btn btn-primary btn-small"
            disabled={baixando}
            onClick={baixar}
          >
            {baixando ? "Baixando…" : "Baixar como referência"}
          </button>
        )}
      </td>
    </tr>
  );
}
