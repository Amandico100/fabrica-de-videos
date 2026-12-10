import { useEffect, useMemo, useState, type FormEvent, type ReactNode } from "react";
import { Link, useNavigate } from "react-router-dom";
import { api, type ProjetoCompleto } from "../api";
import EscolhaModelo, { opcoesDe } from "../EscolhaModelo";
import { EXPLICA_QUADRO_CHAVE, relogio, rotuloCapacidade } from "../texto";
import { Aviso, Carregando, Erro, Vazio, mensagem, useCarregar } from "../ui";

const CAP_QUADRO = "image.keyframe";
const CAP_VIDEO = "video.replace_character";

export default function NovoTrabalhoForm({ projeto }: { projeto: ProjetoCompleto }) {
  const navegar = useNavigate();
  const catalogo = useCarregar(() => api.catalogo(), []);

  const [fonteId, setFonteId] = useState(projeto.fontes.at(-1)?.id ?? "");
  const [personagemId, setPersonagemId] = useState(projeto.personagens[0]?.id ?? "");
  const [tomadas, setTomadas] = useState<Set<number>>(new Set());
  const [roupa, setRoupa] = useState("");
  const [trocarCenario, setTrocarCenario] = useState(false);
  const [cenario, setCenario] = useState("");
  const [resolucao, setResolucao] = useState("baixa");
  const [aprovarQuadro, setAprovarQuadro] = useState(true);
  const [semente, setSemente] = useState("");
  const [legendas, setLegendas] = useState(false);
  const [estiloLegenda, setEstiloLegenda] = useState("destaque");
  const [cameras, setCameras] = useState(false);
  const [som, setSom] = useState(false);
  const [modeloQuadro, setModeloQuadro] = useState("");
  const [modeloVideo, setModeloVideo] = useState("");
  const [erro, setErro] = useState<string | null>(null);
  const [enviando, setEnviando] = useState(false);

  const fonte = useCarregar(() => (fonteId ? api.fonte(fonteId) : Promise.resolve(null)), [fonteId]);
  const listaTomadas = fonte.dados?.tomadas ?? [];

  // Ao trocar de vídeo, todas as tomadas começam marcadas.
  useEffect(() => {
    setTomadas(new Set((fonte.dados?.tomadas ?? []).map((t) => t.indice)));
  }, [fonte.dados]);

  const opcoesQuadro = useMemo(() => opcoesDe(catalogo.dados ?? [], CAP_QUADRO), [catalogo.dados]);
  const opcoesVideo = useMemo(() => opcoesDe(catalogo.dados ?? [], CAP_VIDEO), [catalogo.dados]);
  const campeaoQuadro = opcoesQuadro.find((o) => o.estado === "campeao");
  const campeaoVideo = opcoesVideo.find((o) => o.estado === "campeao");

  // Se existir campeão, ele vem marcado; senão, nada vem marcado e a escolha é obrigatória.
  useEffect(() => {
    if (campeaoQuadro) setModeloQuadro((v) => v || campeaoQuadro.id);
    if (campeaoVideo) setModeloVideo((v) => v || campeaoVideo.id);
  }, [campeaoQuadro, campeaoVideo]);

  if (projeto.fontes.length === 0) {
    return (
      <Vazio titulo="Falta um vídeo de origem">
        <Link className="text-accent underline" to={`/projeto/${projeto.slug}/fontes/enviar`}>
          Envie um vídeo
        </Link>{" "}
        para poder modelar.
      </Vazio>
    );
  }

  const comPersonagem = personagemId !== "";
  const faltaModeloQuadro = comPersonagem && !modeloQuadro;
  const faltaModeloVideo = !modeloVideo;
  const faltaTomada = listaTomadas.length > 0 && tomadas.size === 0;
  const podeEnviar = !!fonteId && !faltaModeloQuadro && !faltaModeloVideo && !faltaTomada && !enviando;

  function alternarTomada(i: number) {
    setTomadas((atual) => {
      const novo = new Set(atual);
      if (novo.has(i)) novo.delete(i);
      else novo.add(i);
      return novo;
    });
  }

  async function enviar(e: FormEvent) {
    e.preventDefault();
    if (!podeEnviar) return;
    const params: Record<string, unknown> = { resolucao };
    if (listaTomadas.length > 0 && tomadas.size < listaTomadas.length) {
      params.tomadas = [...tomadas].sort((a, b) => a - b);
    }
    if (comPersonagem) {
      if (roupa.trim()) params.roupa = roupa.trim();
      params.aprovar_quadro = aprovarQuadro;
    }
    if (trocarCenario) {
      params.modo = "recriar";
      if (cenario.trim()) params.cenario = cenario.trim();
    }
    if (semente.trim() && Number.isFinite(Number(semente))) params.semente = Number(semente);
    if (legendas) {
      params.legendas = true;
      params.estilo_legenda = estiloLegenda;
    }
    if (cameras) params.cameras = true;
    if (som) params.som = true;

    const provedores: Record<string, string> = { [CAP_VIDEO]: modeloVideo };
    if (comPersonagem) provedores[CAP_QUADRO] = modeloQuadro;

    setEnviando(true);
    setErro(null);
    try {
      const t = await api.criarTrabalho({
        fonte_id: fonteId,
        receita: "modelar",
        personagem_id: comPersonagem ? personagemId : null,
        params,
        provedores,
      });
      navegar(`/trabalho/${t.id}`);
    } catch (err) {
      setErro(mensagem(err));
      setEnviando(false);
    }
  }

  return (
    <form onSubmit={enviar} className="grid gap-5 lg:grid-cols-[minmax(0,1fr)_minmax(0,1fr)]">
      <div className="space-y-5">
        <Secao numero={1} titulo="Vídeo de origem">
          <label htmlFor="nt-fonte" className="sr-only">
            Vídeo de origem
          </label>
          <select id="nt-fonte" className="input" value={fonteId} onChange={(e) => setFonteId(e.target.value)}>
            {projeto.fontes.map((f) => (
              <option key={f.id} value={f.id}>
                {f.titulo} ({f.tomadas_total} tomadas)
              </option>
            ))}
          </select>
          {fonte.carregando && !fonte.dados && <Carregando texto="Lendo as tomadas…" />}
          <Erro>{fonte.erro}</Erro>
          {listaTomadas.length > 0 && (
            <fieldset className="mt-3">
              <legend className="mb-1.5 text-sm font-semibold">
                Quais tomadas modelar{" "}
                <span className="font-normal text-muted">
                  ({tomadas.size} de {listaTomadas.length})
                </span>
              </legend>
              <div className="flex flex-wrap gap-1.5">
                {listaTomadas.map((t) => (
                  <label
                    key={t.indice}
                    className={`flex cursor-pointer items-center gap-1.5 rounded border px-2 py-1 text-[0.82rem] tabular ${
                      tomadas.has(t.indice) ? "border-accent bg-accent-soft/60" : "border-line"
                    }`}
                  >
                    <input
                      type="checkbox"
                      checked={tomadas.has(t.indice)}
                      onChange={() => alternarTomada(t.indice)}
                      className="accent-[var(--color-accent)]"
                    />
                    {t.indice + 1}
                    <span className="text-muted">
                      {relogio(t.inicio)}–{relogio(t.fim)}
                    </span>
                  </label>
                ))}
              </div>
              {faltaTomada && <p className="field-help text-red-800">Marque pelo menos uma tomada.</p>}
            </fieldset>
          )}
        </Secao>

        <Secao numero={2} titulo="Personagem">
          <label htmlFor="nt-personagem" className="sr-only">
            Personagem
          </label>
          <select
            id="nt-personagem"
            className="input"
            value={personagemId}
            onChange={(e) => setPersonagemId(e.target.value)}
          >
            {projeto.personagens.map((c) => (
              <option key={c.id} value={c.id}>
                {c.nome}
              </option>
            ))}
            <option value="">Sem personagem (sem quadro-chave)</option>
          </select>
          {projeto.personagens.length === 0 && (
            <p className="field-help">
              Nenhum personagem neste projeto.{" "}
              <Link className="text-accent underline" to={`/projeto/${projeto.slug}/personagens`}>
                Criar um personagem
              </Link>
              .
            </p>
          )}
          {!comPersonagem && (
            <p className="field-help">
              Sem personagem, a fábrica pula o quadro-chave e vai direto para o vídeo.
            </p>
          )}
        </Secao>

        <Secao numero={3} titulo="Opções">
          <div className="space-y-4">
            {comPersonagem && (
              <div>
                <label htmlFor="nt-roupa" className="field-label">
                  Roupa <span className="font-normal text-muted">(opcional)</span>
                </label>
                <input
                  id="nt-roupa"
                  className="input"
                  value={roupa}
                  onChange={(e) => setRoupa(e.target.value)}
                  placeholder="Ex.: white chef jacket"
                />
                <p className="field-help">Escrever em inglês costuma dar resultado melhor.</p>
              </div>
            )}
            <fieldset>
              <legend className="field-label">Cenário</legend>
              <div className="flex flex-wrap gap-4 text-sm">
                <label className="flex items-center gap-2">
                  <input type="radio" name="cenario" checked={!trocarCenario} onChange={() => setTrocarCenario(false)} className="accent-[var(--color-accent)]" />
                  Manter o cenário original
                </label>
                <label className="flex items-center gap-2">
                  <input type="radio" name="cenario" checked={trocarCenario} onChange={() => setTrocarCenario(true)} className="accent-[var(--color-accent)]" />
                  Trocar por um cenário novo
                </label>
              </div>
              {trocarCenario && (
                <input
                  aria-label="Descrição do cenário novo"
                  className="input mt-2"
                  value={cenario}
                  onChange={(e) => setCenario(e.target.value)}
                  placeholder="Ex.: modern bright kitchen"
                />
              )}
            </fieldset>
            <div>
              <label htmlFor="nt-res" className="field-label">
                Resolução
              </label>
              <select id="nt-res" className="input max-w-xs" value={resolucao} onChange={(e) => setResolucao(e.target.value)}>
                <option value="baixa">Baixa (mais rápido e mais barato)</option>
                <option value="media">Média</option>
                <option value="alta">Alta (só nos modelos pagos; custa mais)</option>
              </select>
            </div>
            {comPersonagem && (
              <label className="flex items-start gap-2 text-sm">
                <input
                  type="checkbox"
                  checked={aprovarQuadro}
                  onChange={(e) => setAprovarQuadro(e.target.checked)}
                  className="mt-0.5 accent-[var(--color-accent)]"
                />
                <span>
                  <span className="font-semibold">Quero aprovar cada quadro-chave antes do vídeo</span>
                  <span className="block text-muted">{EXPLICA_QUADRO_CHAVE}</span>
                </span>
              </label>
            )}
            <div>
              <label className="flex items-start gap-2 text-sm">
                <input
                  type="checkbox"
                  checked={legendas}
                  onChange={(e) => setLegendas(e.target.checked)}
                  className="mt-0.5 accent-[var(--color-accent)]"
                />
                <span>
                  <span className="font-semibold">Colocar legendas no vídeo novo</span>
                  <span className="block text-muted">
                    A fala é transcrita nesta máquina, de graça, e vira legenda curta na parte de baixo do vídeo.
                  </span>
                </span>
              </label>
              {legendas && (
                <div className="mt-2 pl-6">
                  <label htmlFor="nt-estilo-legenda" className="field-label">
                    Estilo da legenda
                  </label>
                  <select
                    id="nt-estilo-legenda"
                    className="input max-w-xs"
                    value={estiloLegenda}
                    onChange={(e) => setEstiloLegenda(e.target.value)}
                  >
                    <option value="destaque">Palavra falada em amarelo</option>
                    <option value="bloco">Tudo em branco</option>
                  </select>
                </div>
              )}
            </div>
            <label className="flex items-start gap-2 text-sm">
              <input
                type="checkbox"
                checked={cameras}
                onChange={(e) => setCameras(e.target.checked)}
                className="mt-0.5 accent-[var(--color-accent)]"
              />
              <span>
                <span className="font-semibold">Jogo de câmeras</span>
                <span className="block text-muted">
                  Alterna plano aberto e plano fechado no rosto nos fins de frase, como os editores de vídeo curto. Grátis, nesta máquina.
                </span>
              </span>
            </label>
            <label className="flex items-start gap-2 text-sm">
              <input
                type="checkbox"
                checked={som}
                onChange={(e) => setSom(e.target.checked)}
                className="mt-0.5 accent-[var(--color-accent)]"
              />
              <span>
                <span className="font-semibold">Acabamento de som</span>
                <span className="block text-muted">
                  Deixa o volume no padrão das redes sociais e põe um efeito sonoro discreto em cada corte de câmera.
                </span>
              </span>
            </label>
            <details>
              <summary className="cursor-pointer text-sm font-semibold text-muted">Avançado</summary>
              <div className="mt-2">
                <label htmlFor="nt-semente" className="field-label">
                  Semente <span className="font-normal text-muted">(opcional)</span>
                </label>
                <input
                  id="nt-semente"
                  className="input max-w-xs"
                  inputMode="numeric"
                  value={semente}
                  onChange={(e) => setSemente(e.target.value.replace(/[^0-9]/g, ""))}
                />
                <p className="field-help">O mesmo número repete o mesmo resultado. Vazio = sorteado.</p>
              </div>
            </details>
          </div>
        </Secao>
      </div>

      <div className="space-y-5">
        <Secao numero={4} titulo="Qual modelo usar em cada etapa">
          <Erro>{catalogo.erro}</Erro>
          {catalogo.carregando && !catalogo.dados && <Carregando />}
          {catalogo.dados && (
            <div className="space-y-5">
              {(!campeaoVideo || (comPersonagem && !campeaoQuadro)) && (
                <Aviso>
                  Ainda não existe um modelo padrão para estas etapas. Escolha um para cada uma.
                  As opções marcadas como simulação não usam IA: servem só para testar o caminho todo.
                </Aviso>
              )}
              {comPersonagem && (
                <div>
                  <h3 className="mb-1 font-semibold">{rotuloCapacidade(CAP_QUADRO)}</h3>
                  <p className="mb-2 text-[0.82rem] text-muted">{EXPLICA_QUADRO_CHAVE}</p>
                  <EscolhaModelo nome="modelo-quadro" opcoes={opcoesQuadro} valor={modeloQuadro} onMudar={setModeloQuadro} />
                </div>
              )}
              <div>
                <h3 className="mb-1 font-semibold">{rotuloCapacidade(CAP_VIDEO)}</h3>
                <p className="mb-2 text-[0.82rem] text-muted">Gera o vídeo novo de cada tomada, mantendo a atuação do original.</p>
                <EscolhaModelo nome="modelo-video" opcoes={opcoesVideo} valor={modeloVideo} onMudar={setModeloVideo} />
              </div>
            </div>
          )}
        </Secao>

        <div className="panel sticky bottom-3 space-y-2 p-4">
          <Erro>{erro}</Erro>
          {(faltaModeloQuadro || faltaModeloVideo) && (
            <p className="text-sm text-muted">
              Falta escolher o modelo de{" "}
              {[faltaModeloQuadro && "quadro-chave", faltaModeloVideo && "vídeo"].filter(Boolean).join(" e de ")}.
            </p>
          )}
          <button type="submit" className="btn btn-primary w-full py-2.5 text-base" disabled={!podeEnviar}>
            {enviando ? "Criando…" : "Modelar"}
          </button>
        </div>
      </div>
    </form>
  );
}

function Secao({ numero, titulo, children }: { numero: number; titulo: string; children: ReactNode }) {
  return (
    <section className="panel p-4" aria-labelledby={`sec-${numero}`}>
      <h2 id={`sec-${numero}`} className="mb-3 flex items-center gap-2 text-lg font-semibold">
        <span className="grid h-6 w-6 place-items-center rounded-full bg-accent text-[0.8rem] text-white tabular">{numero}</span>
        {titulo}
      </h2>
      {children}
    </section>
  );
}
