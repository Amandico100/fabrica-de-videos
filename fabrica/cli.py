"""Linha de comando da fábrica. Tudo o que o painel faz, dá para fazer por aqui."""

from __future__ import annotations

import json
import shutil
import sys
from pathlib import Path
from typing import Annotated

import typer

from fabrica import artifacts, catalog, engine, locks, services
from fabrica.config import get_settings
from fabrica.db import Artifact, Job, Project, Rights, Source, session_scope
from fabrica.providers.base import Cap
from fabrica.recipes import all_recipes

app = typer.Typer(no_args_is_help=True, help="Fábrica de vídeos — motor de produção.")

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")


def _say(text: str = "") -> None:
    typer.echo(text)


def _fail(message: str) -> None:
    typer.secho(f"ERRO: {message}", fg=typer.colors.RED, err=True)
    raise typer.Exit(1)


def _on_event(name: str, data: dict) -> None:
    if name == "tarefa_iniciou":
        _say(f"  > {data['tarefa']:<22} [{data['provedor']}]")
    elif name == "tarefa_concluiu":
        cost = f"  US$ {data['custo_usd']:.4f}" if data["custo_usd"] else ""
        _say(f"    ok em {data['segundos']}s{cost}")
    elif name == "tarefa_falhou":
        typer.secho(f"    FALHOU: {data['erro']}", fg=typer.colors.RED)


def _run(job_id: str, on_event) -> str:
    """Roda o trabalho; se ele já está rodando em outro lugar (painel), avisa e sai."""
    try:
        return engine.run_job(job_id, on_event)
    except locks.Busy as exc:
        typer.secho(f"{exc}. Acompanhe pelo painel ou espere terminar.", fg=typer.colors.RED)
        raise typer.Exit(1) from exc


def _export(session, job: Job) -> Path:
    """Copia os vídeos finais para uma pasta legível: dados/saidas/<trabalho>/vN/."""
    summary = engine.summarize(session, job.id)
    out_dir = get_settings().data_dir / "saidas" / job.id / f"v{job.version}"
    out_dir.mkdir(parents=True, exist_ok=True)
    names = {
        "final/comparar": "comparacao.mp4",
        "final/original": "original.mp4",
    }
    if summary.delivered:
        # O entregue é o último elo de acabamento; o montado cru fica ao lado, com nome claro.
        if summary.delivered != "final/montar":
            names["final/montar"] = "video-sem-acabamento.mp4"
        names[summary.delivered] = "video.mp4"
    for key, artifact_id in summary.outputs.items():
        artifact = session.get(Artifact, artifact_id)
        if artifact is not None and key in names:
            shutil.copy2(artifacts.local_path(artifact), out_dir / names[key])
    rights = job.source.rights if job.source else ""
    resumo = summary.as_dict() | {
        "evidencia": engine.worst_evidence(summary),
        "direitos_da_fonte": rights,
    }
    (out_dir / "resumo.json").write_text(
        json.dumps(resumo, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    if rights == "referencia":
        (out_dir / "NAO-PUBLICAR.txt").write_text(
            "Este vídeo saiu de uma fonte marcada como REFERÊNCIA (vídeo de terceiros, só para "
            "estudo).\nNão publique. Para publicar, refaça a partir de material próprio, "
            "licenciado ou sintético.\n",
            encoding="utf-8",
        )
    return out_dir


def _export_keyframes(session, job: Job) -> Path:
    """Copia os quadros-chave atuais para dados/saidas/<trabalho>/quadros/ (original × novo)."""
    folder = get_settings().data_dir / "saidas" / job.id / "quadros"
    folder.mkdir(parents=True, exist_ok=True)
    for task in job.tasks:
        attempt = task.last_good_attempt
        if attempt is None or not task.key.endswith(("/quadro0", "/quadro-chave")):
            continue
        artifact = session.get(Artifact, attempt.outputs.get("imagem", ""))
        if artifact is not None:
            name = task.key.replace("/quadro0", "_original").replace("/quadro-chave", "_novo")
            shutil.copy2(artifacts.local_path(artifact), folder / f"{name}.png")
    return folder


def _print_summary(session, job: Job) -> None:
    summary = engine.summarize(session, job.id)
    _say()
    _say(f"Trabalho {job.id}  versão {summary.version}  estado: {summary.status}")
    _say(f"  tarefas concluídas : {summary.tasks_done}/{summary.tasks_total}")
    _say(f"  tentativas         : {summary.attempts} ({summary.attempts_discarded} descartadas)")
    _say(f"  tempo de máquina   : {summary.compute_seconds}s")
    _say(f"  custo              : US$ {summary.cost_usd:.4f}  (R$ {summary.cost_brl:.2f})")
    if summary.cost_brl_per_output_minute is not None:
        _say(f"  custo por minuto   : R$ {summary.cost_brl_per_output_minute:.2f}")
    _say(f"  tipo de evidência  : {engine.worst_evidence(summary).upper()}")
    if summary.outputs:
        out_dir = _export(session, job)
        _say(f"  arquivos           : {out_dir}")
    waiting = engine.waiting_approval(job)
    if waiting:
        folder = _export_keyframes(session, job)
        _say(f"  AGUARDANDO VOCÊ    : {len(waiting)} quadro(s)-chave para aprovar em {folder}")
        _say(f"    aprovar tudo     : fabrica aprovar {job.id}")
        _say(f'    refazer um       : fabrica refazer {job.id} {waiting[0].key} --nota "..."')


# ---------------------------------------------------------------- comandos

_Zoom = Annotated[float, typer.Option(help="Aproximação do plano fechado, de 1.0 a 1.6")]
_Movimento = Annotated[str, typer.Option(help="corte (seco) ou suave (aproxima devagar)")]
_Efeitos = Annotated[str, typer.Option(help="Efeitos sonoros nos cortes: nenhum, sutil, marcado")]
_Trilha = Annotated[
    Path | None,
    typer.Option(exists=True, dir_okay=False, help="Música sua para tocar baixinho ao fundo"),
]


def _finishing_params(
    legendas: bool,
    cameras: bool,
    som: bool,
    estilo_legenda: str,
    zoom: float,
    movimento: str,
    efeitos: str,
    trilha: Path | None,
) -> dict:
    """Parâmetros da cadeia de acabamento; só entram os dos elos ligados."""
    params: dict = {}
    if legendas:
        params |= {"legendas": True, "estilo_legenda": estilo_legenda}
    if cameras:
        params |= {"cameras": True, "zoom": zoom, "movimento": movimento}
    if som:
        params |= {"som": True, "efeitos": efeitos}
        if trilha:
            params["trilha"] = str(trilha.resolve())
    return params



@app.command("projeto")
def projeto(
    nome: Annotated[str, typer.Argument(help="Nome do projeto, ex.: 'Receitas do Pablo'")],
    nicho: Annotated[str, typer.Option(help="Nicho do projeto")] = "",
    idioma: Annotated[str, typer.Option(help="Idioma principal")] = "pt-BR",
) -> None:
    """Cria um projeto (um personagem/marca com tudo o que é dele)."""
    with session_scope() as session:
        try:
            project = services.create_project(session, nome, niche=nicho, language=idioma)
        except services.ServiceError as exc:
            _fail(str(exc))
        _say(f"Projeto criado: {project.slug}  ({project.id})")


@app.command("projetos")
def projetos() -> None:
    """Lista os projetos."""
    with session_scope() as session:
        for project in session.query(Project).order_by(Project.created_at):
            _say(f"{project.slug:<24} {project.name}  fontes={len(project.sources)}")


@app.command("importar")
def importar(
    arquivo: Annotated[Path, typer.Argument(exists=True, dir_okay=False, help="Vídeo a importar")],
    projeto: Annotated[str, typer.Option("--projeto", "-p", help="Identificador do projeto")],
    direitos: Annotated[
        str, typer.Option(help=f"Origem do material: {', '.join(Rights.ALL)}")
    ] = Rights.REFERENCE,
    titulo: Annotated[str | None, typer.Option(help="Título da fonte")] = None,
    sensibilidade: Annotated[float, typer.Option(help="Detecção de cortes, 0–1")] = 0.30,
) -> None:
    """Importa um vídeo para o projeto e o divide em tomadas."""
    with session_scope() as session:
        try:
            project = services.get_project(session, projeto)
            source = services.import_source(
                session, project, arquivo, rights=direitos, title=titulo,
                cut_threshold=sensibilidade,
            )  # fmt: skip
        except (services.ServiceError, Exception) as exc:  # noqa: BLE001
            _fail(str(exc))
        probe = source.probe
        _say(f"Fonte {source.id}: {source.title}")
        _say(f"  {probe['width']}x{probe['height']} {probe['fps']}fps  {probe['duration']:.1f}s"
             f"  direitos={source.rights}")  # fmt: skip
        _say(f"  {len(source.shots)} tomadas:")
        for shot in source.shots:
            _say(
                f"    t{shot.index:03d}  {shot.start:7.2f} → {shot.end:7.2f}  ({shot.duration:.2f}s)"  # noqa: E501
            )


@app.command("fontes")
def fontes(projeto: Annotated[str, typer.Option("--projeto", "-p")]) -> None:
    """Lista as fontes de um projeto."""
    with session_scope() as session:
        project = services.get_project(session, projeto)
        for source in project.sources:
            _say(f"{source.id}  {source.probe['duration']:6.1f}s  tomadas={len(source.shots):<3} "
                 f"{source.rights:<10} {source.title}")  # fmt: skip


@app.command("modelar")
def modelar(
    fonte: Annotated[str, typer.Argument(help="Id da fonte (src_...)")],
    tomadas: Annotated[str | None, typer.Option(help="Índices separados por vírgula")] = None,
    ate: Annotated[
        float | None, typer.Option(help="Só tomadas que terminam até este segundo")
    ] = None,
    provedor: Annotated[
        str | None, typer.Option(help="Provedor da troca de personagem (id do catálogo)")
    ] = None,
    referencia: Annotated[
        Path | None, typer.Option(exists=True, help="Imagem de referência do personagem")
    ] = None,
    provedor_quadro: Annotated[
        str | None, typer.Option(help="Provedor do quadro-chave (id do catálogo)")
    ] = None,
    roupa: Annotated[str | None, typer.Option(help="Roupa do personagem")] = None,
    cenario: Annotated[str | None, typer.Option(help="Cenário novo (vazio = mantém)")] = None,
    resolucao: Annotated[str | None, typer.Option(help="baixa, media ou alta")] = None,
    aprovar_quadro: Annotated[
        bool,
        typer.Option(
            "--aprovar-quadro/--sem-aprovar",
            help="Parar em cada quadro-chave até eu aprovar (padrão: parar)",
        ),
    ] = True,
    modo: Annotated[str, typer.Option(help="normal ou aaa")] = "normal",
    legendas: Annotated[
        bool, typer.Option("--legendas/--sem-legendas", help="Queimar legendas no vídeo novo")
    ] = False,
    estilo_legenda: Annotated[str, typer.Option(help="bloco ou destaque")] = "destaque",
    cameras: Annotated[
        bool, typer.Option("--cameras/--sem-cameras", help="Jogo de câmeras no vídeo novo")
    ] = False,
    som: Annotated[
        bool, typer.Option("--som/--sem-som", help="Acabamento de som no vídeo novo")
    ] = False,
    zoom: _Zoom = 1.25,
    movimento: _Movimento = "corte",
    efeitos: _Efeitos = "sutil",
    trilha: _Trilha = None,
) -> None:
    """Cria e executa um trabalho de modelagem sobre uma fonte."""
    params: dict = _finishing_params(
        legendas, cameras, som, estilo_legenda, zoom, movimento, efeitos, trilha
    )
    if tomadas:
        params["tomadas"] = [int(x) for x in tomadas.split(",") if x.strip()]
    if ate is not None:
        params["ate_segundo"] = ate
    for name, value in (("roupa", roupa), ("cenario", cenario), ("resolucao", resolucao)):
        if value:
            params[name] = value
    params["aprovar_quadro"] = aprovar_quadro
    overrides = {
        cap: chosen
        for cap, chosen in ((Cap.REPLACE_CHARACTER, provedor), (Cap.KEYFRAME, provedor_quadro))
        if chosen
    }
    with session_scope() as session:
        try:
            source = services.get_source(session, fonte)
            if referencia:
                params["referencia_artifact"] = artifacts.put_file(session, referencia).id
            job = engine.create_job(
                session,
                project_id=source.project_id,
                source_id=source.id,
                recipe_id="modelar",
                params=params,
                mode=modo,
                provider_overrides=overrides,
            )
        except (services.ServiceError, engine.EngineError, ValueError) as exc:
            _fail(str(exc))
        job_id = job.id
        _say(f"Trabalho {job_id} criado com {len(job.tasks)} tarefas.")
    _run(job_id, _on_event)
    with session_scope() as session:
        _print_summary(session, session.get(Job, job_id))


@app.command("legendar")
def legendar(
    fonte: Annotated[str, typer.Argument(help="Id da fonte (src_...)")],
    estilo: Annotated[str, typer.Option(help="bloco ou destaque")] = "destaque",
    cor: Annotated[str, typer.Option(help="Cor da palavra falada (destaque)")] = "amarelo",
    modelo: Annotated[str, typer.Option(help="Modelo de transcrição: tiny, base ou small")] = (
        "small"
    ),
    idioma: Annotated[
        str | None, typer.Option(help="Idioma da fala (ex.: pt); vazio = detecta")
    ] = None,
) -> None:
    """Transcreve a fala de um vídeo e queima legendas nele (tudo nesta máquina, grátis)."""
    params: dict = {"estilo_legenda": estilo, "cor_destaque": cor, "modelo_whisper": modelo}
    if idioma:
        params["idioma"] = idioma
    with session_scope() as session:
        try:
            source = services.get_source(session, fonte)
            job = engine.create_job(
                session,
                project_id=source.project_id,
                source_id=source.id,
                recipe_id="legendar",
                params=params,
            )
        except (services.ServiceError, engine.EngineError, ValueError) as exc:
            _fail(str(exc))
        job_id = job.id
        _say(f"Trabalho {job_id} criado com {len(job.tasks)} tarefas.")
    _run(job_id, _on_event)
    with session_scope() as session:
        _print_summary(session, session.get(Job, job_id))


@app.command("acabar")
def acabar(
    fonte: Annotated[str, typer.Argument(help="Id da fonte (src_...)")],
    cameras: Annotated[
        bool, typer.Option("--cameras/--sem-cameras", help="Jogo de câmeras (aberto/fechado)")
    ] = True,
    legendas: Annotated[
        bool, typer.Option("--legendas/--sem-legendas", help="Queimar legendas")
    ] = True,
    som: Annotated[
        bool, typer.Option("--som/--sem-som", help="Volume de rede social e efeitos nos cortes")
    ] = True,
    estilo_legenda: Annotated[str, typer.Option(help="bloco ou destaque")] = "destaque",
    zoom: _Zoom = 1.25,
    movimento: _Movimento = "corte",
    efeitos: _Efeitos = "sutil",
    trilha: _Trilha = None,
    modelo: Annotated[str, typer.Option(help="Modelo de transcrição: tiny, base ou small")] = (
        "small"
    ),
    idioma: Annotated[
        str | None, typer.Option(help="Idioma da fala (ex.: pt); vazio = detecta")
    ] = None,
) -> None:
    """Dá o acabamento num vídeo pronto: câmeras, legendas e som (nesta máquina, grátis)."""
    if not (cameras or legendas or som):
        _fail("nada para fazer: ligue pelo menos câmeras, legendas ou som")
    params = _finishing_params(
        legendas, cameras, som, estilo_legenda, zoom, movimento, efeitos, trilha
    ) | {"legendas": legendas, "cameras": cameras, "som": som, "modelo_whisper": modelo}
    if idioma:
        params["idioma"] = idioma
    with session_scope() as session:
        try:
            source = services.get_source(session, fonte)
            job = engine.create_job(
                session,
                project_id=source.project_id,
                source_id=source.id,
                recipe_id="acabar",
                params=params,
            )
        except (services.ServiceError, engine.EngineError, ValueError) as exc:
            _fail(str(exc))
        job_id = job.id
        _say(f"Trabalho {job_id} criado com {len(job.tasks)} tarefas.")
    _run(job_id, _on_event)
    with session_scope() as session:
        _print_summary(session, session.get(Job, job_id))


@app.command("refazer")
def refazer(
    trabalho: Annotated[str, typer.Argument(help="Id do trabalho (job_...)")],
    tarefa: Annotated[str, typer.Argument(help="Chave da tarefa, ex.: t001/transformar")],
    nota: Annotated[str, typer.Option(help="O que corrigir, em linguagem natural")] = "",
    provedor: Annotated[str | None, typer.Option(help="Trocar o provedor nesta tarefa")] = None,
    arquivo: Annotated[
        Path | None, typer.Option(exists=True, help="Entregar um resultado pronto (feito fora)")
    ] = None,
) -> None:
    """Refaz uma tarefa e só o que depende dela; o resto do vídeo é preservado."""
    extra = None
    if arquivo:
        provedor = provedor or "arquivo"
        extra = {"arquivo": str(arquivo.resolve()), "origem_declarada": nota}
    with session_scope() as session:
        try:
            affected = engine.redo_task(
                session, trabalho, tarefa, note=nota, provider=provedor, params=extra
            )
        except (engine.EngineError, catalog.CatalogError) as exc:
            _fail(str(exc))
        total = len(session.get(Job, trabalho).tasks)
    _say(f"Refazendo {len(affected)} de {total} tarefas: {', '.join(affected)}")
    _run(trabalho, _on_event)
    with session_scope() as session:
        _print_summary(session, session.get(Job, trabalho))


@app.command("aprovar")
def aprovar(
    trabalho: Annotated[str, typer.Argument(help="Id do trabalho (job_...)")],
    tarefa: Annotated[
        str | None, typer.Argument(help="Chave do portão; vazio = todos os que aguardam")
    ] = None,
) -> None:
    """Aprova quadro(s)-chave e segue para a etapa de vídeo."""
    with session_scope() as session:
        try:
            approved = engine.approve_task(session, trabalho, tarefa)
        except engine.EngineError as exc:
            _fail(str(exc))
    _say(f"Aprovado: {', '.join(approved) or 'nada aguardando'}")
    _run(trabalho, _on_event)
    with session_scope() as session:
        _print_summary(session, session.get(Job, trabalho))


@app.command("continuar")
def continuar(trabalho: Annotated[str, typer.Argument(help="Id do trabalho (job_...)")]) -> None:
    """Retoma um trabalho: tenta de novo o que falhou e roda o que ficou pendente."""
    with session_scope() as session:
        retried = engine.retry_failed(session, trabalho)
    if retried:
        _say(f"Tentando de novo: {', '.join(retried)}")
    _run(trabalho, _on_event)
    with session_scope() as session:
        _print_summary(session, session.get(Job, trabalho))


@app.command("trabalho")
def trabalho(job_id: Annotated[str, typer.Argument(help="Id do trabalho (job_...)")]) -> None:
    """Mostra tarefas, tentativas e custo de um trabalho."""
    with session_scope() as session:
        try:
            job = engine.find_job(session, job_id)
        except engine.EngineError as exc:
            _fail(str(exc))
        for task in job.tasks:
            last = task.last_attempt
            detail = (
                f"{last.provider:<10} tentativa {last.number}  {last.duration_s:6.1f}s  "
                f"US$ {last.cost_usd:.4f}  {last.evidence}"
                if last
                else ""
            )
            _say(f"  {task.key:<22} {task.status:<13} {detail}")
            if last and last.error:
                _say(f"      erro: {last.error.splitlines()[0]}")
        _print_summary(session, job)


@app.command("trabalhos")
def trabalhos() -> None:
    """Lista os trabalhos mais recentes."""
    with session_scope() as session:
        for job in session.query(Job).order_by(Job.created_at.desc()).limit(20):
            source = session.get(Source, job.source_id) if job.source_id else None
            _say(f"{job.id}  {job.recipe:<10} v{job.version}  {job.status:<10} "
                 f"{source.title if source else ''}")  # fmt: skip


@app.command("catalogo")
def catalogo() -> None:
    """Mostra os modelos/provedores por capacidade e o estado de cada um."""
    for entry in catalog.load():
        _say(f"{entry.capability:<26} {entry.id:<22} {entry.provider:<10} {entry.state}")


@app.command("receitas")
def receitas() -> None:
    """Lista os apps (receitas) disponíveis."""
    for recipe in all_recipes():
        _say(f"{recipe.id:<12} {recipe.title} — {recipe.description}")


@app.command("servir")
def servir(
    porta: Annotated[int, typer.Option(help="Porta do painel")] = 8600,
    host: Annotated[str, typer.Option(help="Endereço de escuta")] = "127.0.0.1",
    abrir: Annotated[bool, typer.Option(help="Abrir o navegador sozinho")] = False,
) -> None:
    """Liga o painel da fábrica (http://127.0.0.1:8600)."""
    import threading
    import webbrowser

    import uvicorn

    if host not in ("127.0.0.1", "localhost"):
        typer.secho(
            "O painel ainda não tem login, então só abre nesta máquina (127.0.0.1). "
            "Expor na rede fica para a etapa de empacotamento, com senha.",
            fg=typer.colors.RED,
        )
        raise typer.Exit(2)
    if abrir:
        threading.Timer(4.0, webbrowser.open, [f"http://127.0.0.1:{porta}"]).start()
    _say(f"Painel em http://127.0.0.1:{porta}  (para desligar: Ctrl+C nesta janela)")
    uvicorn.run("fabrica.api:app", host=host, port=porta, log_level="info")


# ---------------------------------------------------------------- coleta (SPEC-010)

coletar_app = typer.Typer(
    no_args_is_help=True,
    help="Coleta de vídeos de referência: acompanhar perfis, achar os que estouraram, baixar.",
)
app.add_typer(coletar_app, name="coletar")

_SELO = {"estourou": "ESTOUROU", "acima_do_normal": "acima", "normal": "normal"}


def _num(valor: float | int | None) -> str:
    return "não informado" if valor is None else f"{valor:,}".replace(",", ".")


def _linhas_videos(videos: list[dict]) -> None:
    for v in videos:
        vezes = f"{v['vezes_a_mediana']:.1f}x" if v["vezes_a_mediana"] is not None else "—"
        selo = _SELO.get(v["selo"] or "", "sem base")
        dur = f"{v['duracao']:.0f}s" if v["duracao"] is not None else "?s"
        baixado = f"  fonte={v['fonte_id']}" if v["fonte_id"] else ""
        _say(f"{v['id']}  {vezes:>7} {selo:<9} views={_num(v['visualizacoes'])}  "
             f"curtidas={_num(v['curtidas'])}  coment.={_num(v['comentarios'])}  {dur:>5}  "
             f"{(v['publicado_em'] or 'data não informada')[:10]}  "
             f"{v['titulo'][:50]}{baixado}")  # fmt: skip
    if videos:
        _say(f"(métricas recolhidas em {(videos[0]['coletado_em'] or '')[:16]} UTC)")


@coletar_app.command("perfil")
def coletar_perfil(
    endereco: Annotated[str, typer.Argument(help="Endereço do perfil/canal (https://...)")],
    projeto: Annotated[str, typer.Option("--projeto", "-p", help="Identificador do projeto")],
    limite: Annotated[int, typer.Option(help="Quantos vídeos recentes olhar")] = 30,
) -> None:
    """Acompanha um perfil e recolhe os vídeos com métricas públicas (não baixa nada)."""
    from fabrica import coleta

    try:
        perfil_id = coleta.acompanhar(projeto, endereco)
        _say(f"Perfil {perfil_id}: recolhendo até {limite} vídeos (um por vez, com pausa)…")
        perfil = coleta.recolher(perfil_id, limite=limite)
    except services.ServiceError as exc:
        _fail(str(exc))
    info = perfil["ultima_coleta"]
    _say(f"{perfil['nome'] or perfil['endereco']} ({perfil['plataforma']})  "
         f"seguidores={_num(perfil['seguidores'])}  vídeos={info.get('videos')}  "
         f"em {info.get('segundos')}s  coletor={info.get('modelo')}")  # fmt: skip
    for aviso in info.get("avisos") or []:
        typer.secho(f"  aviso: {aviso}", fg=typer.colors.YELLOW)
    _linhas_videos(coleta.listar_videos(projeto, perfil_id=perfil_id))


@coletar_app.command("lista")
def coletar_lista(
    projeto: Annotated[str, typer.Option("--projeto", "-p", help="Identificador do projeto")],
    so_estourados: Annotated[bool, typer.Option(help="Só os que estouraram (≥ 5x)")] = False,
) -> None:
    """Lista os vídeos minerados do projeto, do mais fora da curva para o menos."""
    from fabrica import coleta

    try:
        videos = coleta.listar_videos(projeto, so_estourados=so_estourados)
    except services.ServiceError as exc:
        _fail(str(exc))
    if not videos:
        _say("Nenhum vídeo minerado ainda. Use: fabrica coletar perfil <endereço> -p <projeto>")
    _linhas_videos(videos)


@coletar_app.command("baixar")
def coletar_baixar(
    alvo: Annotated[str, typer.Argument(help="Endereço do vídeo ou id do vídeo minerado (vmn_)")],
    projeto: Annotated[str, typer.Option("--projeto", "-p", help="Identificador do projeto")],
    max_segundos: Annotated[float, typer.Option(help="Duração máxima aceita")] = 180.0,
    max_mb: Annotated[float, typer.Option(help="Tamanho máximo aceito, em MB")] = 200.0,
) -> None:
    """Baixa um vídeo como REFERÊNCIA (vídeo de terceiros, só estudo local)."""
    import time as _time

    from fabrica import coleta

    inicio = _time.monotonic()
    try:
        baixado = coleta.baixar(projeto, alvo, max_segundos=max_segundos, max_mb=max_mb)
    except services.ServiceError as exc:
        _fail(str(exc))
    with session_scope() as session:
        source = session.get(Source, baixado.fonte_id)
        origem = source.meta.get("coleta") or {}
        estado = "já estava baixado" if baixado.ja_existia else "baixado agora"
        _say(f"Fonte {source.id} ({estado}): {source.title}")
        _say(f"  direitos={source.rights}  {source.probe['width']}x{source.probe['height']}  "
             f"{source.probe['duration']:.1f}s  tomadas={len(source.shots)}  "
             f"bytes={_num(origem.get('bytes'))}  "
             f"em {_time.monotonic() - inicio:.1f}s")  # fmt: skip
        _say(f"  origem: {source.origin}")


if __name__ == "__main__":
    app()
