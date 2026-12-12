"""Linha de comando da fábrica. Tudo o que o painel faz, dá para fazer por aqui."""

from __future__ import annotations

import json
import shutil
import sys
from pathlib import Path
from typing import Annotated

import typer
from sqlalchemy import select

from fabrica import artifacts, catalog, engine, locks, services
from fabrica.config import get_settings
from fabrica.db import Artifact, Job, Project, Rights, Shot, Source, session_scope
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


def _enviar_referencia(session, path: Path, project_id: str) -> str:
    """Imagem do personagem passada por caminho: entra no depósito como envio do usuário,
    com procedência (projeto, "externo") para o motor poder conferir antes de mandar para fora."""
    from fabrica import procedencia

    artifact = artifacts.put_file(session, path)
    procedencia.registrar_envio(session, artifact, project_id, de="linha de comando")
    return artifact.id


def _on_event(name: str, data: dict) -> None:
    if name == "tarefa_iniciou":
        _say(f"  > {data['tarefa']:<22} [{data['provedor']}]")
    elif name == "tarefa_concluiu":
        cost = f"  US$ {data['custo_usd']:.4f}" if data["custo_usd"] else ""
        _say(f"    ok em {data['segundos']}s{cost}")
    elif name == "tarefa_falhou":
        typer.secho(f"    FALHOU: {data['erro']}", fg=typer.colors.RED)
    elif name == "trabalho_parou":
        typer.secho(f"    PARADO ({data['tipo']}): {data['motivo']}", fg=typer.colors.YELLOW)
    elif name == "conferencia_reprovou":
        nota = "sem nota" if data.get("nota") is None else f"nota {data['nota']:.3f}"
        limiar = "" if data.get("limiar") is None else f" (limiar {data['limiar']:.3f})"
        typer.secho(
            f"    REPROVADA pelo conferente: {data['conferida']} tentativa "
            f"{data.get('tentativa_conferida')}, {nota}{limiar} → {data.get('acao')}",
            fg=typer.colors.YELLOW,
        )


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
    if job.parada:
        typer.secho(f"  PARADO ({job.parada.get('tipo')}): {job.parada.get('motivo')}",
                    fg=typer.colors.YELLOW)  # fmt: skip
        if job.parada.get("tipo") == "video":
            _say(f"    aumentar o teto: fabrica trabalho teto {job.id} <valor>")
    if summary.outputs:
        out_dir = _export(session, job)
        _say(f"  arquivos           : {out_dir}")
    waiting = engine.waiting_approval(job)
    # Juiz que APROVOU e espera o fundador (SPEC-008) é um quadro esperando aprovação comum.
    aprovadas = [t for t in waiting if t.confere and engine.approved_by_judge(t)]
    conferences = [t for t in waiting if t.confere and t not in aprovadas]
    waiting = [t for t in waiting if not t.confere]
    tasks = {t.key: t for t in job.tasks}
    for conference in aprovadas:
        v = conference.last_attempt.veredito or {}
        typer.secho(
            f"  APROVADO PELO JUIZ, esperando você: {conference.confere} "
            f"(nota {v.get('nota')}, mínimo {v.get('limiar')})",
            fg=typer.colors.GREEN,
        )
        _say(f"    aprovar: fabrica aprovar {job.id} {conference.key}")
    for conference in conferences:
        judged = tasks[conference.confere]
        typer.secho(f"  REPROVADA PELO CONFERENTE: {judged.key}", fg=typer.colors.YELLOW)
        for attempt in judged.attempts:
            v = attempt.veredito or {}
            nota = "sem nota" if v.get("nota") is None else f"nota {v['nota']:.3f}"
            imagem = attempt.outputs.get("imagem")
            path = artifacts.local_path(session.get(Artifact, imagem)) if imagem else "-"
            _say(f"    tentativa {attempt.number}: {nota}  {v.get('motivo', '')}  {path}")
        _say(f"    aprovar a melhor : fabrica aprovar-melhor {job.id} {conference.key} "
             "[--tentativa N]")  # fmt: skip
        _say(f'    pedir correção   : fabrica refazer {job.id} {judged.key} --nota "..."')
        _say(f"    desistir         : fabrica desistir {job.id} {conference.key}")
    if job.recipe in ("rostos", "ficha") and job.status == "concluido":
        for task in job.tasks:
            good = task.last_good_attempt
            if good and good.outputs.get("imagem"):
                path = artifacts.local_path(session.get(Artifact, good.outputs["imagem"]))
                _say(f"  {task.key:<28} {path}")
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


_TrilhaDescricao = Annotated[
    str | None,
    typer.Option(help="Música gerada por IA ao fundo, ex.: 'lo-fi calmo, sem vocal' (PAGO)"),
]
_MusicaPor = Annotated[
    str | None, typer.Option(help="Quem gera a música da --trilha-descricao (ex.: gemini-musica)")
]
_EfeitosIa = Annotated[
    bool,
    typer.Option(
        "--efeitos-ia/--sem-efeitos-ia",
        help="Sons de corte gerados por IA, uma vez por trabalho (PAGO; usa elevenlabs-efeito)",
    ),
]


def _opcoes(capacidade: str) -> str:
    return ", ".join(e.id for e in catalog.load() if e.capability == capacidade) or "nenhuma"


def _ai_audio(
    params: dict,
    overrides: dict,
    trilha_descricao: str | None,
    musica_por: str | None,
    efeitos_ia: bool,
) -> None:
    """Acrescenta trilha gerada e efeitos por IA. Pago só roda com provedor escolhido."""
    if trilha_descricao:
        if not musica_por:
            _fail(
                "a trilha gerada por IA é paga: escolha quem gera com --musica-por "
                f"(opções: {_opcoes(Cap.MUSIC)})"
            )
        params["trilha_descricao"] = trilha_descricao
        overrides[Cap.MUSIC] = musica_por
    if efeitos_ia:
        params["efeitos_ia"] = True
        overrides[Cap.SFX] = "elevenlabs-efeito"  # único candidato hoje


_SemPadroes = Annotated[
    bool, typer.Option("--sem-padroes", help="Ignora os padrões do projeto (usa os da fábrica)")
]


def _criar_com_padroes(
    session,
    *,
    project: Project,
    source: Source | None,
    recipe_id: str,
    params: dict,
    overrides: dict,
    personagem: str | None = None,
    sem_padroes: bool = False,
    mode: str = "normal",
) -> Job:
    """Cria o trabalho juntando o que foi dado na linha de comando > padrões do projeto >
    fábrica (SPEC-016) e grava a fotografia. Opção não dada = padrão do projeto."""
    from fabrica import padroes, personagens

    juncao = padroes.preparar(session, project, recipe_id, params, overrides, personagem,
                              usar=not sem_padroes)  # fmt: skip
    params = juncao.params
    params.pop("versoes", None)  # várias versões só pelo painel
    if juncao.personagem_id:
        character = personagens.get_character(session, juncao.personagem_id)
        if character.project_id != project.id:
            raise services.ServiceError("o personagem é de outro projeto")
        if source is not None and recipe_id == "modelar":
            params |= personagens.params_para_modelar(session, character, source,
                                                      juncao.ficha_versao)  # fmt: skip
        else:
            params |= personagens.params_do_personagem(character, juncao.ficha_versao)
    padroes.aplicar_imagens(session, juncao, params, set())
    for capability, chosen in juncao.provedores.items():
        catalog.choose(capability, chosen)
    job = engine.create_job(
        session,
        project_id=project.id,
        source_id=source.id if source else None,
        recipe_id=recipe_id,
        params=params,
        mode=mode,
        provider_overrides=juncao.provedores,
    )
    padroes.gravar(session, job, juncao, source, por="cli")
    mudados = juncao.mudados()
    if juncao.versao:
        _say(f"Padrões do projeto v{juncao.versao}; mudados neste vídeo: "
             f"{', '.join(mudados) or 'nada'}")  # fmt: skip
    elif sem_padroes:
        _say("Padrões do projeto ignorados (--sem-padroes): valem os da fábrica.")
    for aviso in (job.padroes or {}).get("avisos", []):
        typer.secho(f"  Aviso: {aviso}", fg=typer.colors.YELLOW)
    return job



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


@app.command("terceiros")
def terceiros(
    projeto: Annotated[str, typer.Option("--projeto", "-p", help="Identificador do projeto")],
    nivel: Annotated[
        str | None,
        typer.Option(help="fechado, placa_alugada ou servicos (sem isto, só mostra o nível)"),
    ] = None,
    confirmo: Annotated[
        str, typer.Option("--confirmo", help="Frase escrita de confirmação (obrigatória)")
    ] = "",
) -> None:
    """Trava de vídeo de terceiros do projeto: mostra ou muda o nível (com confirmação)."""
    from fabrica import procedencia

    with session_scope() as session:
        try:
            project = services.get_project(session, projeto)
        except services.ServiceError as exc:
            _fail(str(exc))
        if nivel is None:
            info = procedencia.info_terceiros(project)
        else:
            try:
                info = procedencia.mudar_nivel_terceiros(session, project, nivel, confirmo,
                                                         por="cli")  # fmt: skip
            except ValueError as exc:
                _fail(str(exc))
        _say(f"Vídeo de terceiros em {project.slug}: nível {info['nivel']} "
             f"(origem: {info['origem']}). {info['texto']}.")  # fmt: skip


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


def _estimar_placa(source: Source, params: dict) -> None:
    """Custo previsto da placa nos três níveis, em reais por minuto, antes de criar nada."""
    from fabrica.placa import custo
    from fabrica.recipes import select_shots

    tomadas = select_shots(list(source.shots), params)
    duracoes = [s.end - s.start for s in tomadas]
    teto = params.get("teto_placa_usd")
    _say(f"Placa alugada: {len(tomadas)} tomada(s), {sum(duracoes):.1f} s de vídeo. "
         "Só a placa; a imagem-base de cada tomada é cobrada à parte, uma vez.")  # fmt: skip
    for nome in custo.NIVEIS:
        est = custo.estimar(duracoes, nome, usd_brl=get_settings().usd_brl, teto_usd=teto,
                            camadas=bool(params.get("camadas")) and nome == "maximo")
        _say(f"  {est.texto()}")
        for item in est.itens:
            _say(f"      {item['marca']}  {item['o_que']}: {item['minutos']:.1f} min "
                 f"({item['fonte']})")  # fmt: skip
        img = custo.imagem_base(len(duracoes), nome, usd_brl=get_settings().usd_brl,
                                qualidade_imagem=params.get("qualidade_imagem"))
        _say(f"      {img['marca']}  + imagens-base ({len(duracoes)}, laço {img['nivel_imagem']}): "
             f"R$ {img['minimo_brl']:.2f} a R$ {img['pior_caso_brl']:.2f} "
             "(uma vez por tomada)")  # fmt: skip


def _avisar_voz(session, voz_alvo: Path | None, personagem: str | None) -> None:
    """Aviso grátis da voz-alvo (gravação abafada ou curta) antes de gastar. Não bloqueia."""
    from fabrica.placa import voz

    if voz_alvo:
        aviso = voz.conferir_arquivo(voz_alvo).get("aviso")
    else:
        aviso = voz.aviso_da_amostra(session, personagem)
    if aviso:
        _say(f"Voz do personagem: {aviso}")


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
    personagem: Annotated[
        str | None,
        typer.Option(help="Personagem (chr_...): usa a ficha e escolhe a imagem por tomada"),
    ] = None,
    provedor_quadro: Annotated[
        str | None, typer.Option(help="Provedor do quadro-chave (id do catálogo)")
    ] = None,
    roupa: Annotated[str | None, typer.Option(help="Roupa do personagem")] = None,
    cenario: Annotated[str | None, typer.Option(help="Cenário novo (vazio = mantém)")] = None,
    resolucao: Annotated[str | None, typer.Option(help="baixa, media ou alta")] = None,
    aprovar_quadro: Annotated[
        bool | None,
        typer.Option(
            "--aprovar-quadro/--sem-aprovar",
            help="Parar em cada quadro-chave até eu aprovar (padrão: o do projeto; senão parar)",
        ),
    ] = None,
    modo: Annotated[str, typer.Option(help="normal ou aaa")] = "normal",
    legendas: Annotated[
        bool | None,
        typer.Option("--legendas/--sem-legendas", help="Queimar legendas no vídeo novo"),
    ] = None,
    estilo_legenda: Annotated[str | None, typer.Option(help="bloco ou destaque")] = None,
    cameras: Annotated[
        bool | None,
        typer.Option("--cameras/--sem-cameras", help="Jogo de câmeras no vídeo novo"),
    ] = None,
    som: Annotated[
        bool | None, typer.Option("--som/--sem-som", help="Acabamento de som no vídeo novo")
    ] = None,
    zoom: Annotated[float | None, typer.Option(help="Aproximação do plano fechado, 1.0 a 1.6")]
    = None,
    movimento: Annotated[str | None, typer.Option(help="corte (seco) ou suave")] = None,
    efeitos: Annotated[str | None, typer.Option(help="Efeitos nos cortes: nenhum, sutil, marcado")]
    = None,
    trilha: _Trilha = None,
    trilha_descricao: _TrilhaDescricao = None,
    musica_por: _MusicaPor = None,
    efeitos_ia: _EfeitosIa = False,
    juiz: Annotated[
        str | None,
        typer.Option(
            help="Quem confere o quadro-chave: nenhum, rosto (grátis), ia (pago), rosto+ia "
            "(padrão: o do projeto)",
        ),
    ] = None,
    provedor_juiz: Annotated[
        str | None, typer.Option(help="Modelo do juiz por IA (id do catálogo, judge.vision)")
    ] = None,
    limiar_ia: Annotated[float | None, typer.Option(help="Nota mínima do juiz ia (0 a 10)")] = None,
    limiar_rosto: Annotated[
        float | None, typer.Option(help="Nota mínima do juiz rosto (0 a 1)")
    ] = None,
    max_tentativas: Annotated[
        int | None, typer.Option(help="Tentativas por quadro com juiz (1 a 5; padrão 3)")
    ] = None,
    aprovar_sozinho: Annotated[
        bool,
        typer.Option(
            "--aprovar-sozinho/--esperar-por-mim",
            help="Com juiz: quadro aprovado pelo juiz segue sem esperar (padrão: esperar). "
            "A nota mínima ainda não foi calibrada com você: use só para teste até lá. "
            "Recusado com modelo de vídeo pago até o juiz ser aprovado",
        ),
    ] = False,
    sem_padroes: _SemPadroes = False,
    modo_referencia: Annotated[
        str | None,
        typer.Option(
            "--modo-referencia",
            help="trocar (troca só o que você pedir) ou movimento (mantém só o movimento e "
            "refaz a cena pelas referências)",
        ),
    ] = None,
    instrucao: Annotated[
        str | None,
        typer.Option(help="O que muda, numa frase (ex.: 'trocar o moletom pela jaqueta')"),
    ] = None,
    motor_video: Annotated[
        str | None,
        typer.Option(help="placa (anima a imagem-base numa placa alugada: a receita aprovada) "
                     "ou servico (cobrado por segundo, só régua). --qualidade já liga a placa"),
    ] = None,
    qualidade: Annotated[
        str | None, typer.Option(help="Na placa: rascunho, padrao ou maximo (liga a placa)")
    ] = None,
    espelhar: Annotated[
        bool, typer.Option("--espelhar", help="Na placa: espelha a atuação antes de gerar")
    ] = False,
    voz_alvo: Annotated[
        Path | None,
        typer.Option(exists=True, dir_okay=False,
                     help="Na placa: amostra da voz do personagem (10 a 30 s)"),
    ] = None,
    teto_placa: Annotated[
        float | None, typer.Option(help="Na placa: teto da sessão em US$ (apaga antes)")
    ] = None,
    descricao_personagem: Annotated[
        str | None, typer.Option(help="Na placa: quem é o personagem, em inglês")
    ] = None,
    provedor_placa: Annotated[
        str | None,
        typer.Option(help="Na placa: quem anima (padrão: o campeão; simulado-placa = teste)"),
    ] = None,
    so_estimar: Annotated[
        bool,
        typer.Option("--so-estimar", help="Na placa: mostra o custo dos 3 níveis e sai, sem criar"),
    ] = False,
    camadas: Annotated[
        bool,
        typer.Option("--camadas", help="Na placa, nível máximo: fundo com vida (precisa de "
                     "referência de cenário sem pessoa)"),
    ] = False,
    revisar_mencoes: Annotated[
        bool,
        typer.Option("--revisar-mencoes", help="Na placa: marca nome, @, preço e cupom do "
                     "original e para para você revisar antes de gerar"),
    ] = False,
    audio_novo: Annotated[
        Path | None,
        typer.Option(exists=True, dir_okay=False,
                     help="Na placa, fala nova (1ª opção, mais natural): SUA gravação lendo o "
                     "roteiro adaptado; vira a voz do personagem e a boca é dublada no vídeo"),
    ] = None,
    fala_nova: Annotated[
        str | None,
        typer.Option(help="Na placa, fala nova (2ª opção, mais sintética): o texto do roteiro "
                     "adaptado, falado por voz criada (precisa de --voz-por)"),
    ] = None,
    voz_por: Annotated[
        str | None, typer.Option(help="Com --fala-nova: quem cria a voz do texto (PAGO)")
    ] = None,
) -> None:
    """Cria e executa um trabalho de modelagem sobre uma fonte.

    Opção não dada = padrão do projeto (SPEC-016); --sem-padroes usa os da fábrica."""
    from fabrica.recipes import MODOS_REFERENCIA

    params: dict = {}
    # Mesma regra da API e da receita: só os dois modos; frase vazia não entra.
    if modo_referencia is not None:
        if modo_referencia not in MODOS_REFERENCIA:
            _fail(
                f"modo '{modo_referencia}' não existe: use 'trocar' (troca só o que você "
                "pedir) ou 'movimento' (mantém só o movimento e refaz a cena)"
            )
        params["modo"] = modo_referencia
    if instrucao and instrucao.strip():
        params["instrucao"] = instrucao.strip()
    # Só entra o que foi dado aqui: o resto vem dos padrões do projeto (ou da fábrica).
    for name, value in (("legendas", legendas), ("cameras", cameras), ("som", som),
                        ("estilo_legenda", estilo_legenda), ("zoom", zoom),
                        ("movimento", movimento), ("efeitos", efeitos), ("juiz", juiz),
                        ("limiar_ia", limiar_ia), ("limiar_rosto", limiar_rosto),
                        ("max_tentativas", max_tentativas), ("aprovar_quadro", aprovar_quadro),
                        ("roupa", roupa), ("cenario", cenario),
                        ("resolucao", resolucao), ("motor_video", motor_video),
                        ("qualidade", qualidade), ("teto_placa_usd", teto_placa),
                        ("descricao_personagem", descricao_personagem)):  # fmt: skip
        if value not in (None, ""):
            params[name] = value
    if qualidade and not motor_video:
        params["motor_video"] = "placa"  # níveis de qualidade só existem na placa
    if espelhar:
        params["espelhar"] = True
    if camadas:
        params["camadas"] = True
    if revisar_mencoes:
        params["revisar_mencoes"] = True
    if audio_novo and fala_nova:
        _fail("use --audio-novo (sua gravação, mais natural) OU --fala-nova (voz criada do texto)")
    if fala_nova and fala_nova.strip():
        if not voz_por:
            _fail("--fala-nova usa voz criada do texto (PAGA): escolha quem fala com --voz-por "
                  f"(opções: {_opcoes(Cap.SPEECH)}). Mais natural: grave você e use --audio-novo")
        params["fala_nova"] = fala_nova.strip()
    if (audio_novo or fala_nova) and not qualidade and not motor_video:
        params["motor_video"] = "placa"  # a fala nova só existe na placa
    if trilha:
        params["trilha"] = str(trilha.resolve())
    if aprovar_sozinho:
        params["aprovar_sozinho"] = True
    if tomadas:
        params["tomadas"] = [int(x) for x in tomadas.split(",") if x.strip()]
    if ate is not None:
        params["ate_segundo"] = ate
    overrides = {
        cap: chosen
        for cap, chosen in ((Cap.REPLACE_CHARACTER, provedor), (Cap.KEYFRAME, provedor_quadro),
                            (Cap.JUDGE, provedor_juiz),
                            (Cap.ANIMATE_BASE, provedor_placa), (Cap.SPEECH, voz_por))  # fmt: skip
        if chosen
    }
    _ai_audio(params, overrides, trilha_descricao, musica_por, efeitos_ia)
    with session_scope() as session:
        try:
            source = services.get_source(session, fonte)
            if referencia:
                params["referencia_artifact"] = _enviar_referencia(
                    session, referencia, source.project_id
                )
            _avisar_voz(session, voz_alvo, personagem)  # conferência grátis: abafada? curta?
            if so_estimar:
                _estimar_placa(source, params)
                if audio_novo or params.get("fala_nova"):
                    _estimar_fala_nova(source, params, audio_novo)
                return
            if voz_alvo:
                params["voz_alvo_artifact"] = _enviar_referencia(session, voz_alvo,
                                                                 source.project_id)  # fmt: skip
            if audio_novo:
                params["audio_novo_artifact"] = _enviar_referencia(session, audio_novo,
                                                                   source.project_id)  # fmt: skip
            job = _criar_com_padroes(
                session, project=source.project, source=source, recipe_id="modelar",
                params=params, overrides=overrides, personagem=personagem,
                sem_padroes=sem_padroes, mode=modo,
            )  # fmt: skip
            juiz_final = str(job.params.get("juiz") or "nenhum")
            if "ia" in juiz_final.split("+") and not any(
                t.capability == Cap.JUDGE and t.provider_override for t in job.tasks
            ):
                raise services.ServiceError(
                    "o juiz 'ia' precisa de um modelo: use --provedor-juiz (ex.: "
                    "openai-juiz-quadro) ou defina o modelo do juiz nos padrões do projeto"
                )
        except (services.ServiceError, engine.EngineError, catalog.CatalogError,
                ValueError) as exc:  # fmt: skip
            _fail(str(exc))
        job_id = job.id
        _say(f"Trabalho {job_id} criado com {len(job.tasks)} tarefas.")
    _run(job_id, _on_event)
    with session_scope() as session:
        _print_summary(session, session.get(Job, job_id))


def _estimar_fala_nova(source: Source, params: dict, audio: Path | None) -> None:
    """Modelar com fala nova: a mesma sessão numa placa de 48 GB (A40) + o InfiniteTalk."""
    from fabrica.media import audio as m_audio
    from fabrica.placa import custo
    from fabrica.recipes import select_shots

    duracoes = [s.end - s.start for s in select_shots(list(source.shots), params)]
    fala_s = m_audio.duracao(audio) if audio else sum(duracoes)
    _say(f"Com fala nova ({fala_s:.1f} s, dublada na mesma placa: A40 de 48 GB):")
    for nome in custo.NIVEIS:
        est = custo.estimar(duracoes, nome, placa=custo.PLACA_FALA, voz=False,
                            usd_por_hora=custo.PRECO_FALA_H.valor, usd_brl=get_settings().usd_brl)
        est = custo.acrescentar_fala(est, fala_s, teto_usd=params.get("teto_placa_usd"))
        _say(f"  {est.texto()}")


@app.command("apresentador")
def apresentador(
    projeto: Annotated[str, typer.Option("--projeto", "-p", help="Identificador do projeto")],
    gravacao: Annotated[
        Path | None,
        typer.Option(exists=True, dir_okay=False,
                     help="1ª opção (mais natural): SUA gravação lendo o roteiro (vira a voz do "
                     "personagem se ele tem amostra de voz)"),
    ] = None,
    texto: Annotated[str | None, typer.Option(help="O roteiro (o que ele fala)")] = None,
    voz_criada: Annotated[
        bool, typer.Option("--voz-criada", help="2ª opção (mais sintética): voz criada do texto "
                           "(precisa de --voz-por)")
    ] = False,
    personagem: Annotated[str | None, typer.Option(help="Personagem (chr_...)")] = None,
    imagem: Annotated[
        Path | None, typer.Option(exists=True, dir_okay=False, help="Imagem pronta do apresentador")
    ] = None,
    descricao: Annotated[str | None, typer.Option(help="Quem é a pessoa (sem personagem)")] = None,
    roupa: Annotated[str | None, typer.Option(help="Roupa")] = None,
    cenario: Annotated[str | None, typer.Option(help="Cenário")] = None,
    produto: Annotated[str | None, typer.Option(help="Produto (a copy e a cena usam)")] = None,
    beneficios: Annotated[str | None, typer.Option(help="Benefícios, um por linha")] = None,
    qualidade: Annotated[str, typer.Option(help="rascunho, padrao ou maximo")] = "padrao",
    teto_placa: Annotated[float | None, typer.Option(help="Teto da placa em US$")] = None,
    provedor_placa: Annotated[
        str | None, typer.Option(help="Quem faz o vídeo (simulado-placa-fala-i2v = teste)")
    ] = None,
    imagem_por: Annotated[str | None, typer.Option(help="Quem faz a imagem (PAGO)")] = None,
    voz_por: Annotated[str | None, typer.Option(help="Com --voz-criada: quem fala (PAGO)")] = None,
    voz: Annotated[str | None, typer.Option(help="Com --voz-criada: id da voz")] = None,
    aprovar_imagens: Annotated[
        bool, typer.Option("--aprovar-imagens/--sem-aprovar-imagens",
                           help="Parar na imagem até eu aprovar (padrão: parar)")
    ] = True,
    so_estimar: Annotated[
        bool, typer.Option("--so-estimar", help="Mostra o custo da placa nos 3 níveis e sai")
    ] = False,
    duracao: Annotated[
        float | None, typer.Option(help="Com --so-estimar e sem gravação: segundos de fala")
    ] = None,
    sem_padroes: _SemPadroes = False,
) -> None:
    """Apresentador de IA criado do zero: a imagem do personagem fala a sua gravação (PAGO, placa).

    Sem gravação nem --voz-criada, o trabalho escreve o roteiro e para para você ler e gravar."""
    from fabrica.media import audio as m_audio
    from fabrica.placa import custo

    if so_estimar:
        seg = m_audio.duracao(gravacao) if gravacao else duracao
        if not seg:
            _fail("para estimar, mande --gravacao ou --duracao (segundos de fala)")
        _say(f"Placa alugada (A40, InfiniteTalk): {seg:.1f} s de fala. Só a placa; a imagem "
             "é à parte.")
        for nome in custo.NIVEIS_FALA:
            est = custo.estimar_fala(seg, "i2v", nome, usd_brl=get_settings().usd_brl,
                                     teto_usd=teto_placa)
            _say(f"  {est.texto()}")
            for item in est.itens:
                _say(f"      {item['marca']}  {item['o_que']}: {item['minutos']:.1f} min "
                     f"({item['fonte']})")
        return
    if not provedor_placa:
        _fail("escolha quem faz o vídeo com --provedor-placa (opções: "
              f"{_opcoes(Cap.TALKING_HEAD)}); o InfiniteTalk ainda está em teste")
    if voz_criada and not voz_por:
        _fail("--voz-criada é paga: escolha quem fala com --voz-por (opções: "
              f"{_opcoes(Cap.SPEECH)})")
    params: dict = {"qualidade": qualidade, "aprovar_imagens": aprovar_imagens,
                    "fonte_fala": "voz_criada" if voz_criada else "gravacao"}
    for name, value in (("texto", texto), ("descricao_personagem", descricao), ("roupa", roupa),
                        ("cenario", cenario), ("produto", produto), ("beneficios", beneficios),
                        ("teto_placa_usd", teto_placa), ("voz", voz)):
        if value not in (None, ""):
            params[name] = value
    overrides = {cap: escolhido for cap, escolhido in (
        (Cap.TALKING_HEAD, provedor_placa), (Cap.IMAGE_GENERATE, imagem_por), (Cap.SPEECH, voz_por))
        if escolhido}
    with session_scope() as session:
        try:
            project = services.get_project(session, projeto)
            if gravacao:
                params["gravacao_artifact"] = _enviar_referencia(session, gravacao, project.id)
            if imagem:
                params["imagem_artifact"] = _enviar_referencia(session, imagem, project.id)
            job = _criar_com_padroes(
                session, project=project, source=None, recipe_id="apresentador_ia", params=params,
                overrides=overrides, personagem=personagem, sem_padroes=sem_padroes,
            )
        except (services.ServiceError, engine.EngineError, catalog.CatalogError, ValueError) as exc:
            _fail(str(exc))
        job_id = job.id
        _say(f"Trabalho {job_id} criado com {len(job.tasks)} tarefas.")
        if not any(t.capability == Cap.TALKING_HEAD for t in job.tasks):
            _say("Sem gravação: o trabalho escreve o roteiro e para. Leia em voz alta, grave e "
                 "rode de novo com --gravacao arquivo.")
    _run(job_id, _on_event)
    with session_scope() as session:
        _print_summary(session, session.get(Job, job_id))


@app.command("legendar")
def legendar(
    fonte: Annotated[str, typer.Argument(help="Id da fonte (src_...)")],
    estilo: Annotated[
        str | None, typer.Option(help="bloco ou destaque (padrão: o do projeto)")
    ] = None,
    cor: Annotated[str | None, typer.Option(help="Cor da palavra falada (destaque)")] = None,
    modelo: Annotated[str, typer.Option(help="Modelo de transcrição: tiny, base ou small")] = (
        "small"
    ),
    idioma: Annotated[
        str | None, typer.Option(help="Idioma da fala (ex.: pt); vazio = detecta")
    ] = None,
    sem_padroes: _SemPadroes = False,
) -> None:
    """Transcreve a fala de um vídeo e queima legendas nele (tudo nesta máquina, grátis)."""
    params: dict = {"modelo_whisper": modelo}
    for name, value in (("estilo_legenda", estilo), ("cor_destaque", cor), ("idioma", idioma)):
        if value:
            params[name] = value
    with session_scope() as session:
        try:
            source = services.get_source(session, fonte)
            job = _criar_com_padroes(
                session, project=source.project, source=source, recipe_id="legendar",
                params=params, overrides={}, sem_padroes=sem_padroes,
            )  # fmt: skip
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
    trilha_descricao: _TrilhaDescricao = None,
    musica_por: _MusicaPor = None,
    efeitos_ia: _EfeitosIa = False,
) -> None:
    """Dá o acabamento num vídeo pronto: câmeras, legendas e som (nesta máquina, grátis)."""
    if not (cameras or legendas or som):
        _fail("nada para fazer: ligue pelo menos câmeras, legendas ou som")
    params = _finishing_params(
        legendas, cameras, som, estilo_legenda, zoom, movimento, efeitos, trilha
    ) | {"legendas": legendas, "cameras": cameras, "som": som, "modelo_whisper": modelo}
    if idioma:
        params["idioma"] = idioma
    overrides: dict = {}
    _ai_audio(params, overrides, trilha_descricao, musica_por, efeitos_ia)
    with session_scope() as session:
        try:
            source = services.get_source(session, fonte)
            job = engine.create_job(
                session,
                project_id=source.project_id,
                source_id=source.id,
                recipe_id="acabar",
                params=params,
                provider_overrides=overrides,
            )
        except (services.ServiceError, engine.EngineError, ValueError) as exc:
            _fail(str(exc))
        job_id = job.id
        _say(f"Trabalho {job_id} criado com {len(job.tasks)} tarefas.")
    _run(job_id, _on_event)
    with session_scope() as session:
        _print_summary(session, session.get(Job, job_id))


@app.command("narrar")
def narrar(
    fonte: Annotated[str, typer.Argument(help="Id da fonte (src_...)")],
    texto: Annotated[
        str, typer.Option(help="O que a voz vai dizer; vazio = repete a fala do vídeo")
    ] = "",
    voz_por: Annotated[
        str | None, typer.Option(help="Quem gera a voz (PAGO): elevenlabs-voz ou gemini-voz")
    ] = None,
    voz: Annotated[
        str | None, typer.Option(help="Id da voz no provedor (vazio = voz padrão do provedor)")
    ] = None,
    idioma: Annotated[str, typer.Option(help="Idioma da fala (ex.: pt)")] = "pt",
    estilo: Annotated[
        str | None, typer.Option(help="Gemini: jeito de falar em texto; ElevenLabs: 0 a 1")
    ] = None,
    cameras: Annotated[
        bool, typer.Option("--cameras/--sem-cameras", help="Jogo de câmeras (aberto/fechado)")
    ] = True,
    legendas: Annotated[
        bool, typer.Option("--legendas/--sem-legendas", help="Legendas com os tempos da voz")
    ] = True,
    som: Annotated[
        bool, typer.Option("--som/--sem-som", help="Volume de rede social e efeitos nos cortes")
    ] = True,
    estilo_legenda: Annotated[str, typer.Option(help="bloco ou destaque")] = "destaque",
    zoom: _Zoom = 1.25,
    movimento: _Movimento = "corte",
    efeitos: _Efeitos = "sutil",
    trilha: _Trilha = None,
    trilha_descricao: _TrilhaDescricao = None,
    musica_por: _MusicaPor = None,
    efeitos_ia: _EfeitosIa = False,
    modelo: Annotated[
        str, typer.Option(help="Transcrição (só sem --texto): tiny, base ou small")
    ] = "small",
) -> None:
    """Põe uma voz gerada por IA num vídeo e dá o acabamento (PAGO: escolha --voz-por)."""
    if not voz_por:
        _fail(
            "a voz por IA é paga: escolha quem gera com --voz-por "
            f"(opções: {_opcoes(Cap.SPEECH)})"
        )
    params = _finishing_params(
        legendas, cameras, som, estilo_legenda, zoom, movimento, efeitos, trilha
    ) | {"legendas": legendas, "cameras": cameras, "som": som, "modelo_whisper": modelo,
         "idioma": idioma}  # fmt: skip
    for name, value in (("texto", texto.strip()), ("voz", voz), ("estilo", estilo)):
        if value:
            params[name] = value
    overrides: dict = {Cap.SPEECH: voz_por}
    _ai_audio(params, overrides, trilha_descricao, musica_por, efeitos_ia)
    with session_scope() as session:
        try:
            catalog.choose(Cap.SPEECH, voz_por)
            source = services.get_source(session, fonte)
            job = engine.create_job(
                session,
                project_id=source.project_id,
                source_id=source.id,
                recipe_id="narrar",
                params=params,
                provider_overrides=overrides,
            )
        except (
            services.ServiceError, engine.EngineError, catalog.CatalogError, ValueError
        ) as exc:  # fmt: skip
            _fail(str(exc))
        job_id = job.id
        _say(f"Trabalho {job_id} criado com {len(job.tasks)} tarefas.")
    _run(job_id, _on_event)
    with session_scope() as session:
        _print_summary(session, session.get(Job, job_id))


@app.command("traduzir")
def traduzir(
    fonte: Annotated[str, typer.Argument(help="Id da fonte (src_...)")],
    para: Annotated[str, typer.Option("--para", help="Idioma da legenda, ex.: en, es")],
    traduzir_por: Annotated[
        str | None, typer.Option(help="Quem traduz (pago): openai-traducao ou claude-traducao")
    ] = None,
    tom: Annotated[str | None, typer.Option(help="Tom da tradução (opcional)")] = None,
    estilo: Annotated[str, typer.Option(help="Legenda: bloco ou destaque")] = "destaque",
    cor: Annotated[str, typer.Option(help="Cor da palavra falada (destaque)")] = "amarelo",
    modelo: Annotated[str, typer.Option(help="Transcrição: tiny, base ou small")] = "small",
    idioma: Annotated[
        str | None, typer.Option(help="Idioma da fala original (ex.: pt); vazio = detecta")
    ] = None,
    som: Annotated[
        bool, typer.Option("--som/--sem-som", help="Acabamento de som depois da legenda")
    ] = False,
) -> None:
    """Queima no vídeo a legenda traduzida para outro idioma (PAGO: escolha --traduzir-por)."""
    if not traduzir_por:
        _fail(
            "a tradução por IA é paga: escolha quem traduz com --traduzir-por "
            f"(opções: {_opcoes(Cap.TRANSLATE)})"
        )
    params: dict = {
        "idioma_destino": para,
        "estilo_legenda": estilo,
        "cor_destaque": cor,
        "modelo_whisper": modelo,
        "som": som,
    }
    for name, value in (("tom", tom), ("idioma", idioma)):
        if value:
            params[name] = value
    with session_scope() as session:
        try:
            catalog.choose(Cap.TRANSLATE, traduzir_por)
            source = services.get_source(session, fonte)
            job = engine.create_job(
                session,
                project_id=source.project_id,
                source_id=source.id,
                recipe_id="traduzir",
                params=params,
                provider_overrides={Cap.TRANSLATE: traduzir_por},
            )
        except (
            services.ServiceError, engine.EngineError, catalog.CatalogError, ValueError
        ) as exc:  # fmt: skip
            _fail(str(exc))
        job_id = job.id
        _say(f"Trabalho {job_id} criado com {len(job.tasks)} tarefas.")
    _run(job_id, _on_event)
    with session_scope() as session:
        _print_summary(session, session.get(Job, job_id))


@app.command("dublar")
def dublar(
    fonte: Annotated[str, typer.Argument(help="Id da fonte (src_...)")],
    para: Annotated[str, typer.Option("--para", help="Idioma da dublagem, ex.: en, es")],
    traduzir_por: Annotated[
        str | None, typer.Option(help="Quem traduz (pago): openai-traducao ou claude-traducao")
    ] = None,
    voz_por: Annotated[
        str | None, typer.Option(help="Quem fala (pago): elevenlabs-voz ou gemini-voz")
    ] = None,
    voz: Annotated[
        str | None, typer.Option(help="Id da voz no provedor (vazio = voz padrão do provedor)")
    ] = None,
    manter_som_original: Annotated[
        bool,
        typer.Option(
            "--manter-som-original/--sem-som-original",
            help="Mistura o som original bem baixo por baixo (a voz original vaza junto)",
        ),
    ] = False,
    tom: Annotated[str | None, typer.Option(help="Tom da tradução (opcional)")] = None,
    legendas: Annotated[
        bool, typer.Option("--legendas/--sem-legendas", help="Legenda no idioma novo")
    ] = True,
    estilo: Annotated[str, typer.Option(help="Legenda: bloco ou destaque")] = "destaque",
    som: Annotated[
        bool, typer.Option("--som/--sem-som", help="Volume de rede social no fim")
    ] = True,
    efeitos: _Efeitos = "nenhum",
    modelo: Annotated[str, typer.Option(help="Transcrição: tiny, base ou small")] = "small",
    idioma: Annotated[
        str | None, typer.Option(help="Idioma da fala original (ex.: pt); vazio = detecta")
    ] = None,
) -> None:
    """Dubla o vídeo em outro idioma, sem sincronia de boca (PAGO: --traduzir-por e --voz-por)."""
    faltam = []
    if not traduzir_por:
        faltam.append(f"quem traduz com --traduzir-por (opções: {_opcoes(Cap.TRANSLATE)})")
    if not voz_por:
        faltam.append(f"quem fala com --voz-por (opções: {_opcoes(Cap.SPEECH)})")
    if faltam:
        _fail("a dublagem usa IA paga: escolha " + " e ".join(faltam))
    params: dict = {
        "idioma_destino": para,
        "legendas": legendas,
        "estilo": estilo,
        "som": som,
        "efeitos": efeitos,
        "modelo_whisper": modelo,
        "manter_som_original": manter_som_original,
    }
    for name, value in (("tom", tom), ("idioma", idioma), ("voz", voz)):
        if value:
            params[name] = value
    overrides = {Cap.TRANSLATE: traduzir_por, Cap.SPEECH: voz_por}
    with session_scope() as session:
        try:
            catalog.choose(Cap.TRANSLATE, traduzir_por)
            catalog.choose(Cap.SPEECH, voz_por)
            source = services.get_source(session, fonte)
            job = engine.create_job(
                session,
                project_id=source.project_id,
                source_id=source.id,
                recipe_id="dublar",
                params=params,
                provider_overrides=overrides,
            )
        except (
            services.ServiceError, engine.EngineError, catalog.CatalogError, ValueError
        ) as exc:  # fmt: skip
            _fail(str(exc))
        job_id = job.id
        _say(f"Trabalho {job_id} criado com {len(job.tasks)} tarefas.")
        _say("  Atenção: dublagem SEM sincronia de boca (a boca segue o idioma original).")
    _run(job_id, _on_event)
    with session_scope() as session:
        _print_summary(session, session.get(Job, job_id))


def _mostrar_criar(session, job: Job) -> None:
    """Roteiro e imagens de um trabalho `criar` (para ler/aprovar pela linha de comando)."""
    tasks = {t.key: t for t in job.tasks}
    escrever = tasks.get("roteiro/escrever")
    good = escrever.last_good_attempt if escrever else None
    if good and good.outputs.get("roteiro"):
        path = artifacts.local_path(session.get(Artifact, good.outputs["roteiro"]))
        roteiro = json.loads(path.read_text(encoding="utf-8"))
        _say(f"  Roteiro ({roteiro.get('base')}, ~{roteiro.get('duracao_total_s')} s): {path}")
        for cena in roteiro.get("cenas") or []:
            tela = f"  [tela: {cena['texto_de_tela']}]" if cena.get("texto_de_tela") else ""
            _say(f"    {cena['numero']}. {cena['fala']}{tela}")
            _say(f"       imagem: {cena['descricao_visual']}")
    for key in sorted(k for k in tasks if k.endswith("/imagem")):
        good = tasks[key].last_good_attempt
        if good and good.outputs.get("imagem"):
            path = artifacts.local_path(session.get(Artifact, good.outputs["imagem"]))
            _say(f"  {key:<16} {path}")
    if engine.waiting_approval(job):
        _say(f"  AGUARDANDO VOCÊ: confira acima e aprove com  fabrica aprovar {job.id}")
        _say(f'    ou peça correção: fabrica refazer {job.id} <etapa> --nota "..."')
    _say("  Tipo de vídeo: imagens geradas por IA com movimento de câmera feito na montagem "
         "(não é vídeo com movimento gerado por IA).")  # fmt: skip


@app.command("criar")
def criar(
    projeto: Annotated[str, typer.Option("--projeto", "-p", help="Identificador do projeto")],
    tema: Annotated[str, typer.Option(help="O que o vídeo diz ou vende")],
    roteiro_por: Annotated[
        str | None, typer.Option(help="Quem escreve (PAGO): openai-roteiro ou claude-roteiro")
    ] = None,
    imagem_por: Annotated[
        str | None, typer.Option(help="Quem desenha (PAGO): openai-imagem, gemini-imagem...")
    ] = None,
    voz_por: Annotated[
        str | None, typer.Option(help="Quem fala (PAGO): elevenlabs-voz ou gemini-voz")
    ] = None,
    fonte: Annotated[
        str | None, typer.Option(help="Vídeo seu (src_...) cujo roteiro serve de modelo")
    ] = None,
    personagem: Annotated[
        str | None, typer.Option(help="Personagem (chr_...): usa o rosto-mestre da ficha")
    ] = None,
    referencia: Annotated[
        Path | None,
        typer.Option(exists=True, dir_okay=False, help="Imagem do personagem (sem ficha)"),
    ] = None,
    cenas: Annotated[
        int | None, typer.Option(help="Número de cenas, de 2 a 60 (padrão: 4; vídeo longo: pela "
                                 "duração)")
    ] = None,
    duracao: Annotated[int, typer.Option(help="Duração aproximada em segundos (até 300)")] = 20,
    publico: Annotated[str | None, typer.Option(help="Para quem é o vídeo")] = None,
    chamada_final: Annotated[str | None, typer.Option(help="Chamada final desejada")] = None,
    idioma: Annotated[
        str | None, typer.Option(help="Idioma do roteiro e da voz (padrão: o do projeto)")
    ] = None,
    estilo_visual: Annotated[str | None, typer.Option(help="Estilo das imagens")] = None,
    voz: Annotated[str | None, typer.Option(help="Id da voz no provedor")] = None,
    aprovar_imagens: Annotated[
        bool | None,
        typer.Option("--aprovar-imagens/--sem-aprovar-imagens",
                     help="Parar para eu ver as imagens antes da montagem (padrão: parar)"),
    ] = None,  # fmt: skip
    legendas: Annotated[
        bool | None,
        typer.Option("--legendas/--sem-legendas", help="Legendas com os tempos da voz"),
    ] = None,
    textos_de_tela: Annotated[
        bool, typer.Option("--textos-de-tela/--sem-textos-de-tela", help="Título de cada cena")
    ] = True,
    som: Annotated[
        bool | None, typer.Option("--som/--sem-som", help="Volume de rede social")
    ] = None,
    transicao: Annotated[str, typer.Option(help="fusao ou corte entre as cenas")] = "fusao",
    trilha: _Trilha = None,
    trilha_descricao: _TrilhaDescricao = None,
    musica_por: _MusicaPor = None,
    semente: Annotated[int | None, typer.Option(help="Semente (movimentos e imagens)")] = None,
    sem_padroes: _SemPadroes = False,
) -> None:
    """Cria um vídeo novo: roteiro, imagens com o mesmo personagem, voz e montagem (PAGO).

    O roteiro escrito por IA sempre para para você ler (trava, SPEC-016)."""
    escolhas = {Cap.SCRIPT: roteiro_por, Cap.IMAGE_GENERATE: imagem_por, Cap.SPEECH: voz_por}
    nomes = {Cap.SCRIPT: "--roteiro-por", Cap.IMAGE_GENERATE: "--imagem-por",
             Cap.SPEECH: "--voz-por"}  # fmt: skip
    faltando = [cap for cap, escolhido in escolhas.items() if not escolhido]
    if faltando:
        _fail(
            "esta receita usa serviços pagos; escolha quem faz cada parte: "
            + "; ".join(f"{nomes[c]} (opções: {_opcoes(c)})" for c in faltando)
        )
    if personagem and referencia:
        _fail("use --personagem OU --referencia, não os dois")
    params: dict = {
        "tema": tema, "duracao_alvo_s": duracao, "textos_de_tela": textos_de_tela,
        "transicao": transicao,
    }  # fmt: skip
    for name, value in (("publico", publico), ("chamada_final", chamada_final),
                        ("estilo_visual", estilo_visual), ("voz", voz),
                        ("semente", semente), ("cenas", cenas), ("idioma", idioma),
                        ("aprovar_imagens", aprovar_imagens), ("legendas", legendas),
                        ("som", som)):  # fmt: skip
        if value not in (None, ""):
            params[name] = value
    if som is not False and trilha:
        params["trilha"] = str(trilha.resolve())
    overrides: dict = dict(escolhas)
    _ai_audio(params, overrides, trilha_descricao, musica_por, False)
    with session_scope() as session:
        try:
            for cap, escolhido in escolhas.items():
                catalog.choose(cap, escolhido)
            project = services.get_project(session, projeto)
            source_id = None
            if fonte:
                source = services.get_source(session, fonte)
                if source.project_id != project.id:
                    raise services.ServiceError("a fonte é de outro projeto")
                source_id = source.id
            if referencia:
                params["referencia_artifact"] = _enviar_referencia(session, referencia, project.id)
            job = _criar_com_padroes(
                session, project=project,
                source=session.get(Source, source_id) if source_id else None,
                recipe_id="criar", params=params, overrides=overrides, personagem=personagem,
                sem_padroes=sem_padroes,
            )  # fmt: skip
        except (
            services.ServiceError, engine.EngineError, catalog.CatalogError, ValueError
        ) as exc:  # fmt: skip
            _fail(str(exc))
        job_id = job.id
        n_cenas = sum(1 for t in job.tasks if t.key.endswith("/imagem"))
        _say(f"Trabalho {job_id} criado com {len(job.tasks)} tarefas ({n_cenas} cenas).")
    _run(job_id, _on_event)
    with session_scope() as session:
        job = session.get(Job, job_id)
        _print_summary(session, job)
        _mostrar_criar(session, job)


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
    left_out: list[dict] = []
    with session_scope() as session:
        try:
            if tarefa is None:
                outcome = engine.approve_all(session, trabalho)
                approved, left_out = outcome["aprovadas"], outcome["de_fora"]
            else:
                approved = engine.approve_task(session, trabalho, tarefa)
        except engine.EngineError as exc:
            _fail(str(exc))
    _say(f"Aprovado: {', '.join(approved) or 'nada aprovado em lote'}")
    for item in left_out:
        _say(f"Ficou de fora: {item['tarefa']} — {item['motivo']}")
    _run(trabalho, _on_event)
    with session_scope() as session:
        _print_summary(session, session.get(Job, trabalho))


@app.command("aprovar-melhor")
def aprovar_melhor(
    trabalho: Annotated[str, typer.Argument(help="Id do trabalho (job_...)")],
    tarefa: Annotated[str, typer.Argument(help="Conferência parada (ex.: perfil/conferir)")],
    tentativa: Annotated[
        int | None, typer.Option(help="Número da tentativa a usar; vazio = a de maior nota")
    ] = None,
) -> None:
    """Conferência reprovada 3 vezes: aprova uma das tentativas mesmo assim e segue."""
    with session_scope() as session:
        try:
            chosen = engine.approve_best(session, trabalho, tarefa, tentativa)
        except engine.EngineError as exc:
            _fail(str(exc))
    _say(f"Aprovada a tentativa {chosen['tentativa']} de {chosen['etapa']}")
    _run(trabalho, _on_event)
    with session_scope() as session:
        _print_summary(session, session.get(Job, trabalho))


@app.command("desistir")
def desistir(
    trabalho: Annotated[str, typer.Argument(help="Id do trabalho (job_...)")],
    tarefa: Annotated[str, typer.Argument(help="Conferência parada (ex.: perfil/conferir)")],
) -> None:
    """Conferência reprovada: desiste da etapa (ela e o trabalho ficam "falhou")."""
    with session_scope() as session:
        try:
            key = engine.give_up(session, trabalho, tarefa)
        except engine.EngineError as exc:
            _fail(str(exc))
    _say(f"Desisti de {key}. Para tentar de novo do zero: fabrica continuar {trabalho}")


@app.command("continuar")
def continuar(trabalho: Annotated[str, typer.Argument(help="Id do trabalho (job_...)")]) -> None:
    """Retoma um trabalho: tenta de novo o que falhou e roda o que ficou pendente."""
    with session_scope() as session:
        job = engine.find_job(session, trabalho)
        if job.parada and engine.condicao_continua(session, job):
            _fail(f"o trabalho continua parado: {job.parada.get('motivo')}")
        retried = engine.retry_failed(session, trabalho)
    if retried:
        _say(f"Tentando de novo: {', '.join(retried)}")
    _run(trabalho, _on_event)
    with session_scope() as session:
        _print_summary(session, session.get(Job, trabalho))


@app.command("trabalho")
def trabalho(
    job_id: Annotated[str, typer.Argument(help="Id do trabalho (job_...), ou 'teto'")],
    extra: Annotated[
        list[str] | None,
        typer.Argument(help="Com 'teto': <job> <valor em US$>, ex.: teto job_x 1.50"),
    ] = None,
    motivo: Annotated[str, typer.Option(help="Por que o teto mudou (fica registrado)")] = "",
) -> None:
    """Mostra tarefas, tentativas e custo de um trabalho.

    `fabrica trabalho teto <job> <valor>`: aumenta o teto por vídeo de um trabalho criado
    (fica registrado na fotografia); se ele estava parado no teto e o novo cobre a próxima
    etapa, ele volta a rodar."""
    if job_id == "teto":
        if not extra or len(extra) != 2:
            _fail("use: fabrica trabalho teto <job> <valor em US$>, ex.: teto job_x 1.50")
        _teto_do_trabalho(extra[0], extra[1], motivo)
        return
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


def _teto_do_trabalho(job_id: str, valor: str, motivo: str) -> None:
    try:
        numero = float(valor.replace(",", "."))
    except ValueError:
        _fail(f"valor do teto inválido: {valor!r} (use dólares, ex.: 1.50)")
    with session_scope() as session:
        try:
            resultado = engine.aumentar_teto(session, job_id, numero, motivo=motivo, por="cli")
        except engine.EngineError as exc:
            _fail(str(exc))
    _say(f"Teto por vídeo de {job_id}: US$ {resultado['teto_por_video_usd']:.2f} "
         f"(antes: {resultado['anterior']})")  # fmt: skip
    if resultado["liberou"]:
        _say("O novo teto cobre a próxima etapa: seguindo.")
        _run(job_id, _on_event)
        with session_scope() as session:
            _print_summary(session, session.get(Job, job_id))
    elif resultado["parada"]:
        _say(f"Continua parado: {resultado['parada'].get('motivo')}")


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
    import os

    # Com o servidor no ar, vídeo parado pelo teto do dia volta sozinho quando o dia vira
    # (FABRICA_RETOMAR_PARADOS_PELO_DIA=0 no .env desliga).
    os.environ.setdefault("FABRICA_SERVIDOR", "1")
    uvicorn.run("fabrica.api:app", host=host, port=porta, log_level="info")


# ---------------------------------------------------------------- coleta (SPEC-010)

padroes_app = typer.Typer(
    no_args_is_help=True, help="Padrões do projeto: o que vale para todo vídeo novo (SPEC-016)."
)
app.add_typer(padroes_app, name="padroes")


def _valor_da_linha(texto: str):
    """Valor de `campo=valor`: sim/não, números e listas JSON viram o tipo certo."""
    baixo = texto.strip().lower()
    if baixo in ("sim", "true", "s"):
        return True
    if baixo in ("nao", "não", "false", "n"):
        return False
    if baixo in ("", "vazio", "padrao-da-fabrica"):
        return None
    try:
        return json.loads(texto)
    except ValueError:
        return texto


@padroes_app.command("ver")
def padroes_ver(projeto: Annotated[str, typer.Option("--projeto", "-p")]) -> None:
    """Mostra os padrões em vigor: valor de cada campo e de onde vem."""
    from fabrica import padroes

    with session_scope() as session:
        project = services.get_project(session, projeto)
        dados = padroes.efetivos(session, project)
    _say(f"Padrões do projeto {projeto}: versão {dados['versao']}")
    for campo in dados["campos"]:
        valor = campo["valor"] if campo["origem"] == "projeto" else "(padrão da fábrica)"
        _say(f"  {campo['nome']:<26} {valor}")
    _say("Travas (não são padrões): " + "; ".join(t["texto"] for t in dados["travas"]))
    for aviso in dados["avisos"]:
        typer.secho(f"  Aviso: {aviso}", fg=typer.colors.YELLOW)


@padroes_app.command("historico")
def padroes_historico(projeto: Annotated[str, typer.Option("--projeto", "-p")]) -> None:
    """Lista as versões dos padrões (nenhuma é alterada depois de salva)."""
    from fabrica import padroes

    with session_scope() as session:
        project = services.get_project(session, projeto)
        for linha in padroes.historico(session, project):
            _say(f"v{linha.versao}  {linha.criado_em:%Y-%m-%d %H:%M}  {linha.nota}  "
                 f"{json.dumps(linha.valores, ensure_ascii=False)}")  # fmt: skip


@padroes_app.command("definir")
def padroes_definir(
    projeto: Annotated[str, typer.Option("--projeto", "-p")],
    campos: Annotated[list[str], typer.Argument(help="campo=valor, ex.: juiz.tipo=rosto")],
    nota: Annotated[str, typer.Option(help="Por que mudou")] = "",
) -> None:
    """Salva uma versão nova dos padrões, mudando só os campos dados (o resto continua)."""
    from fabrica import padroes

    mudancas = {}
    for item in campos:
        if "=" not in item:
            _fail(f"use campo=valor (veio {item!r})")
        nome, valor = item.split("=", 1)
        mudancas[nome.strip()] = _valor_da_linha(valor)
    get_settings.cache_clear()
    with session_scope() as session:
        try:
            project = services.get_project(session, projeto)
            versao_atual, valores = padroes.vigentes(session, project)
            novos = {**valores, **mudancas}
            linha, antigos = padroes.salvar(session, project, novos, nota=nota,
                                            versao_base=versao_atual)  # fmt: skip
        except services.ServiceError as exc:
            _fail(str(exc))
        _say(f"Padrões salvos (versão {linha.versao}). Valem para os próximos vídeos."
             + (f" {antigos} já criado(s) continuam numa versão anterior." if antigos else ""))


@padroes_app.command("comparar")
def padroes_comparar(
    job_a: Annotated[str, typer.Argument(help="Primeiro trabalho")],
    job_b: Annotated[str, typer.Argument(help="Segundo trabalho")],
) -> None:
    """Mostra só o que mudou entre as configurações de dois trabalhos."""
    from fabrica import padroes

    with session_scope() as session:
        try:
            dados = padroes.comparar(session, job_a, job_b)
        except services.ServiceError as exc:
            _fail(str(exc))
    for job_id in dados["antigos"]:
        _say(f"{job_id}: criado antes dos padrões (sem fotografia)")
    if not dados["diferentes"]:
        _say("Nenhuma diferença nas configurações.")
    for item in dados["diferentes"]:
        _say(f"  {item['campo']:<34} {item['a']!s:<24} → {item['b']}")


fonte_app = typer.Typer(no_args_is_help=True, help="Ações numa fonte (vídeo importado).")
app.add_typer(fonte_app, name="fonte")


@fonte_app.command("redividir")
def fonte_redividir(
    fonte: Annotated[str, typer.Argument(help="Id da fonte (src_...)")],
    maximo: Annotated[float, typer.Option("--max", help="Tamanho máximo da tomada (5 a 10 s)")],
) -> None:
    """Refaz a divisão em tomadas de uma fonte que nenhum trabalho usa."""
    with session_scope() as session:
        try:
            source = services.get_source(session, fonte)
            services.redividir(session, source, maximo)
            total = len(session.scalars(select(Shot).where(Shot.source_id == source.id)).all())
        except services.ServiceError as exc:
            _fail(str(exc))
    _say(f"Fonte {fonte} redividida: {total} tomadas de até {maximo:g} s.")


@fonte_app.command("cortar")
def fonte_cortar(
    fonte: Annotated[str, typer.Argument(help="Id da fonte (src_...)")],
    instantes: Annotated[list[str], typer.Argument(help="Segundos do vídeo, ex.: 11.35 20.1")],
) -> None:
    """Acrescenta cortes à mão nas tomadas (antes de criar o primeiro vídeo com a fonte)."""
    from fabrica import tomadas

    with session_scope() as session:
        try:
            source = services.get_source(session, fonte)
            resumo = tomadas.dividir(session, source, [i.replace(",", ".") for i in instantes])
            lista = sorted(source.shots, key=lambda s: s.index)
            linhas = [f"  tomada {s.index + 1}: {s.start:g} a {s.end:g} s"
                      + ("  (corte seu)" if (s.meta or {}).get("corte_manual") else "")
                      for s in lista]  # fmt: skip
        except services.ServiceError as exc:
            _fail(str(exc))
    if resumo["cortes_novos"]:
        _say(f"Cortes feitos em {', '.join(f'{t:g}' for t in resumo['cortes_novos'])} s; "
             f"agora são {resumo['tomadas']} tomadas:")  # fmt: skip
        for linha in linhas:
            _say(linha)
    else:
        _say("Nenhum corte novo: esses instantes já eram cortes.")
    if resumo["ignorados"]:
        _say(f"Já eram cortes (ignorados): {', '.join(f'{t:g}' for t in resumo['ignorados'])} s.")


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


@coletar_app.command("apagar")
def coletar_apagar(
    alvo: Annotated[str, typer.Argument(help="Id do vídeo minerado (vmn_) ou do perfil (pfl_)")],
    com_baixados: Annotated[
        bool, typer.Option(help="Perfil: apaga também os baixados que nenhum trabalho usa")
    ] = False,
    sim: Annotated[bool, typer.Option("--sim", help="Confirma sem perguntar (sem volta)")] = False,
) -> None:
    """Apaga um vídeo minerado (e a fonte baixada, se nenhum trabalho usa) ou um perfil."""
    from fabrica import coleta

    if not sim and not typer.confirm(f"Apagar {alvo}? Não tem volta.", default=False):
        _fail("Nada foi apagado.")
    try:
        feito = coleta.apagar(alvo, confirmar=coleta.CONFIRMACAO_APAGAR, com_baixados=com_baixados)
    except services.ServiceError as exc:
        _fail(str(exc))
    _say(f"Apagado: {feito['apagado']}")
    if feito.get("fonte"):
        _say(f"  fonte {feito['fonte']} apagada")
    if feito.get("arquivo_apagado"):
        _say(f"  arquivo {feito['arquivo']} saiu do depósito")
    if feito.get("arquivo_mantido"):
        _say(f"  arquivo {feito['arquivo']} ficou: {feito['arquivo_mantido']}")
    if "videos_apagados" in feito:
        _say(f"  vídeos minerados apagados: {feito['videos_apagados']}")
    for item in feito.get("mantidos") or []:
        typer.secho(f"  ficou {item['video']}: {item['motivo']}", fg=typer.colors.YELLOW)


# ---------------------------------------------------------------- referências do projeto

referencia_app = typer.Typer(
    no_args_is_help=True,
    help="Biblioteca de referências do projeto: roupas, cenários e objetos para o vídeo novo.",
)
app.add_typer(referencia_app, name="referencia")


@referencia_app.command("adicionar")
def referencia_adicionar(
    imagem: Annotated[Path, typer.Argument(exists=True, dir_okay=False, help="Arquivo")],
    projeto: Annotated[str, typer.Option("--projeto", "-p", help="Identificador do projeto")],
    tipo: Annotated[str, typer.Option(help="roupa, cenario, objeto, produto ou outro")],
    nome: Annotated[str, typer.Option(help="Nome curto (padrão: nome do arquivo)")] = "",
) -> None:
    """Guarda uma imagem de referência no projeto."""
    from fabrica import referencias

    with session_scope() as session:
        try:
            ref = referencias.adicionar(
                session, services.get_project(session, projeto), tipo, imagem, nome
            )
        except services.ServiceError as exc:
            _fail(str(exc))
        _say(f"Referência {ref.id} guardada: {ref.tipo}  {ref.nome}  (artefato {ref.artifact_id})")


@referencia_app.command("listar")
def referencia_listar(
    projeto: Annotated[str, typer.Option("--projeto", "-p", help="Identificador do projeto")],
) -> None:
    """Lista as referências do projeto, por tipo."""
    from fabrica import referencias

    with session_scope() as session:
        try:
            refs = referencias.listar(session, services.get_project(session, projeto))
        except services.ServiceError as exc:
            _fail(str(exc))
        if not refs:
            _say("Nenhuma referência. Use: fabrica referencia adicionar <imagem> -p <projeto> "
                 "--tipo roupa")  # fmt: skip
        for ref in refs:
            _say(f"{ref.id}  {ref.tipo:<8} {ref.nome}  (artefato {ref.artifact_id})")
        _say(f"{len(refs)} de {referencias.LIMITE_POR_PROJETO} referências.")


@referencia_app.command("remover")
def referencia_remover(
    ref_id: Annotated[str, typer.Argument(help="Id da referência (ref_...)")],
) -> None:
    """Apaga uma referência da biblioteca do projeto."""
    from fabrica import referencias

    with session_scope() as session:
        try:
            referencias.remover(session, ref_id)
        except services.ServiceError as exc:
            _fail(str(exc))
    _say(f"Referência {ref_id} removida.")


# ---------------------------------------------------------------- personagem (SPEC-004)

placa_app = typer.Typer(
    no_args_is_help=True,
    help="Placa alugada no RunPod: ver o que está ligado e apagar sobras (não liga nada).",
)
app.add_typer(placa_app, name="placa")


def _api_runpod():
    from fabrica.placa.sessao import ApiRunPodHttp

    api = ApiRunPodHttp(get_settings().secret("runpod_api_key"))
    if not api.tem_chave():
        _fail("falta a chave RUNPOD_API_KEY no arquivo .env")
    return api


@placa_app.command("estado")
def placa_estado() -> None:
    """Saldo, máquinas e volumes na conta do RunPod (consulta grátis)."""
    from fabrica.placa.sessao import estado_da_conta

    r = estado_da_conta(_api_runpod())
    if "saldo_usd" in r:
        _say(f"Saldo do RunPod: US$ {r['saldo_usd']:.2f}")
    for m in r["maquinas"]:
        dono = "da fábrica" if m["da_fabrica"] else "outra"
        _say(f"  máquina {m['id']}  {m['nome']}  {m['estado']}  ({dono})")
    for v in r["volumes"]:
        _say(f"  volume {v.get('id')}  {v.get('name')}  ({v.get('tipo')})")
    for erro in r["erros"]:
        _say(f"  não consegui consultar: {erro}")
    if r["aviso"]:
        _say(r["aviso"])
    if r["zero"]:
        _say("  nenhuma máquina e nenhum volume: nada sendo cobrado")


@placa_app.command("voz")
def placa_voz(
    personagem: Annotated[str, typer.Argument(help="Id do personagem (chr_...)")],
    arquivo: Annotated[Path, typer.Argument(exists=True, dir_okay=False,
                                            help="Amostra da voz: 10 a 30 s de fala limpa")],
) -> None:
    """Guarda a amostra da voz do personagem (vale para todo vídeo modelado dele)."""
    from fabrica.db import Character
    from fabrica.placa import voz

    with session_scope() as session:
        character = session.get(Character, personagem)
        if character is None:
            _fail(f"personagem {personagem} não existe")
        try:
            r = voz.guardar_amostra(session, character, arquivo, de="linha de comando")
        except services.ServiceError as exc:
            _fail(str(exc))
        _say(f"Amostra de voz guardada: {r['amostra']} ({r['duracao_s']:.1f} s)")
        if r.get("aviso"):
            _say(r["aviso"])


@placa_app.command("voz-criar")
def placa_voz_criar(
    personagem: Annotated[str, typer.Argument(help="Id do personagem (chr_...)")],
    descricao: Annotated[str, typer.Option(help="Como é a voz: idade, timbre, sotaque, gravação "
                                           "limpa (inglês rende melhor)")],
    tomadas: Annotated[
        int | None, typer.Option(help="Tomadas de referência, 1 a 5 (padrão 3)")
    ] = None,
    teto_placa: Annotated[
        float | None, typer.Option(help="Teto da sessão em US$ (apaga antes)")
    ] = None,
    so_estimar: Annotated[
        bool, typer.Option("--so-estimar", help="Só mostra o custo previsto e sai")
    ] = False,
    provedor: Annotated[str | None, typer.Option(help="Padrão: runpod-placa-voxcpm2-desenho; "
                                                 "simulado-placa-voz = teste sem gasto")] = None,
) -> None:
    """Cria a voz do personagem pela descrição (VoxCPM2 na placa alugada): a tomada mais limpa
    vira a voz fixa; as outras ficam como finalistas para você ouvir e trocar."""
    from fabrica.db import Character
    from fabrica.placa import voz

    with session_scope() as session:
        character = session.get(Character, personagem)
        if character is None:
            _fail(f"personagem {personagem} não existe")
        try:
            est = voz.estimar_criacao(descricao, tomadas=tomadas, teto_placa_usd=teto_placa,
                                      provedor=provedor)  # fmt: skip
            _say(est["texto"])
            for item in est["itens"]:
                _say(f"      {item['marca']}  {item['o_que']}: {item['minutos']:.1f} min "
                     f"({item['fonte']})")  # fmt: skip
            if so_estimar:
                return
            job = voz.criar_trabalho(session, character, descricao=descricao, tomadas=tomadas,
                                     teto_placa_usd=teto_placa, provedor=provedor)  # fmt: skip
            job_id = job.id
        except (services.ServiceError, engine.EngineError, catalog.CatalogError,
                ValueError) as exc:  # fmt: skip
            _fail(str(exc))
        _say(f"Trabalho {job_id} criado.")
    _run(job_id, _on_event)
    with session_scope() as session:
        r = voz.estado(session, session.get(Character, personagem))
    criacao = r.get("criacao") or {}
    if criacao.get("estado") != "pronta":
        _fail(f"a voz não foi criada: {criacao.get('erro') or criacao.get('estado')}")
    _say(f"Voz criada: {r['amostra']} ({r.get('origem')}). Custo: US$ "
         f"{float(criacao.get('custo_usd') or 0):.4f}.")  # fmt: skip
    if criacao.get("aviso"):
        _say(criacao["aviso"])
    for f in r["finalistas"]:
        q = f.get("qualidade") or {}
        _say(f"  {'*' if f['atual'] else ' '} {f['nome']}  {f['amostra']}  limpeza (CPPS) "
             f"{q.get('cpps_db')}  banda {q.get('banda_995_hz')} Hz")  # fmt: skip
    _say("Para trocar pela outra finalista: POST /api/personagens/<id>/voz/escolher {amostra}.")


@placa_app.command("narrar")
def placa_narrar(
    personagem: Annotated[str, typer.Argument(help="Id do personagem (chr_...) com voz na ficha")],
    texto: Annotated[list[str], typer.Option(help="O que falar; repita --texto para um lote "
                                             "(todos numa sessão de placa só)")],
    teto_placa: Annotated[
        float | None, typer.Option(help="Teto da sessão em US$ (apaga antes)")
    ] = None,
    so_estimar: Annotated[
        bool, typer.Option("--so-estimar", help="Só mostra o custo previsto e sai")
    ] = False,
    provedor: Annotated[str | None, typer.Option(help="Padrão: runpod-placa-voxcpm2; "
                                                 "simulado-placa-voz = teste sem gasto")] = None,
) -> None:
    """RASCUNHO: fala os textos com a voz aberta VoxCPM2 (reprovada pelo seu ouvido em 11/12 como
    narração final). Para narração de verdade use `fabrica placa converter` (gravação → voz)."""
    from fabrica.db import Character
    from fabrica.placa import voz

    with session_scope() as session:
        character = session.get(Character, personagem)
        if character is None:
            _fail(f"personagem {personagem} não existe")
        try:
            est = voz.estimar_narracao(texto, teto_placa_usd=teto_placa, provedor=provedor)
            _say(est["texto"])
            for item in est["itens"]:
                _say(f"      {item['marca']}  {item['o_que']}: {item['minutos']:.1f} min "
                     f"({item['fonte']})")  # fmt: skip
            if aviso := voz.aviso_da_amostra(session, personagem):
                _say(f"Voz do personagem: {aviso}")
            if so_estimar:
                return
            job = voz.criar_narracao(session, character, textos=texto, teto_placa_usd=teto_placa,
                                     provedor=provedor)  # fmt: skip
            job_id = job.id
        except (services.ServiceError, engine.EngineError, catalog.CatalogError,
                ValueError) as exc:  # fmt: skip
            _fail(str(exc))
        _say(f"Trabalho {job_id} criado.")
    _run(job_id, _on_event)
    with session_scope() as session:
        _print_summary(session, session.get(Job, job_id))


@placa_app.command("converter")
def placa_converter(
    personagem: Annotated[str, typer.Argument(help="Id do personagem (chr_...) com voz na ficha")],
    gravacao: Annotated[Path, typer.Argument(exists=True, dir_okay=False,
                                             help="A fala gravada (celular, lugar silencioso)")],
    teto_placa: Annotated[
        float | None, typer.Option(help="Teto da sessão em US$ (apaga antes)")
    ] = None,
    so_estimar: Annotated[
        bool, typer.Option("--so-estimar", help="Só confere a gravação e mostra o custo")
    ] = False,
    provedor: Annotated[str | None, typer.Option(
        help="Padrão: runpod-placa-seedvc-fala; simulado-placa-seedvc-fala = teste sem gasto"
    )] = None,
) -> None:
    """Narração a partir de uma gravação: troca só o timbre pela voz do personagem (Seed-VC
    44 kHz na placa), mantendo o seu ritmo e emoção. Confere a gravação de graça antes."""
    from fabrica.db import Character
    from fabrica.placa import voz

    with session_scope() as session:
        character = session.get(Character, personagem)
        if character is None:
            _fail(f"personagem {personagem} não existe")
        try:
            previa = voz.estimar_gravacao(session, character, gravacao, teto_placa_usd=teto_placa,
                                          provedor=provedor)  # fmt: skip
            for aviso in previa["avisos"]:
                _say(aviso)
            _say(previa["estimativa"]["texto"])
            for item in previa["estimativa"]["itens"]:
                _say(f"      {item['marca']}  {item['o_que']}: {item['minutos']:.1f} min "
                     f"({item['fonte']})")  # fmt: skip
            if so_estimar:
                return
            job = voz.criar_da_gravacao(session, character, gravacao, teto_placa_usd=teto_placa,
                                        provedor=provedor, de="linha de comando")  # fmt: skip
            job_id = job.id
        except (services.ServiceError, engine.EngineError, catalog.CatalogError,
                ValueError) as exc:  # fmt: skip
            _fail(str(exc))
        _say(f"Trabalho {job_id} criado.")
    _run(job_id, _on_event)
    with session_scope() as session:
        _print_summary(session, session.get(Job, job_id))


@placa_app.command("limpar")
def placa_limpar() -> None:
    """Apaga toda máquina com nome `fabrica-` que tenha sobrado (ligada ou parada)."""
    from fabrica.placa.sessao import limpar_sobras

    r = limpar_sobras(_api_runpod())
    if r.get("erro") and not (r["apagadas"] or r["restam"]):
        _fail(f"{r['erro']}; rode de novo em 1 minuto ou apague no site do RunPod")
    _say("Apagadas: " + (", ".join(f"{m['id']} ({m['nome']})" for m in r["apagadas"])
                         or "nenhuma"))  # fmt: skip
    if r["restam"]:
        _fail(f"ainda aparecem na conta: {', '.join(m['id'] for m in r['restam'])}; "
              "rode de novo em 1 minuto ou apague no site do RunPod")  # fmt: skip
    _say("Conferido: nenhuma máquina da fábrica na conta.")


personagem_app = typer.Typer(
    no_args_is_help=True,
    help="Ficha de personagem: bíblia, rostos, rosto-mestre, ficha e aprovação.",
)
app.add_typer(personagem_app, name="personagem")


def _ler_json(arquivo: Path) -> dict:
    try:
        data = json.loads(arquivo.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        _fail(f"não consegui ler {arquivo.name} como JSON: {exc}")
    if not isinstance(data, dict):
        _fail(f"{arquivo.name} precisa ser um objeto JSON (chaves e valores)")
    return data


def _mostrar_personagem(character) -> None:
    from fabrica import personagens

    resumo = personagens.resumo_da_ficha(character)
    progresso = resumo["progresso"]
    _say(f"Personagem {character.id}: {character.name} · ficha versão {resumo['versao']} · "
         f"completa: {progresso['feitas']} de {progresso['total']}")  # fmt: skip
    for asset in sorted(personagens.imagens_ativas(character), key=lambda a: a.role):
        meta = asset.meta or {}
        nota = meta.get("nota_semelhanca")
        nota_txt = "régua" if asset.role == "mestre" else (
            "conferir no olho" if meta.get("conferido_por") == "olho"
            else "sem nota" if nota is None else f"nota {nota:.3f}"
        )
        _say(f"  {asset.role:<22} {nota_txt:<11} {meta.get('estado', '-'):<9} "
             f"{meta.get('evidencia', '-'):<10} {asset.artifact_id}")  # fmt: skip


@personagem_app.command("criar")
def personagem_criar(
    nome: Annotated[str, typer.Argument(help="Nome da personagem")],
    projeto: Annotated[str, typer.Option("--projeto", "-p", help="Identificador do projeto")],
    biblia: Annotated[
        Path | None, typer.Option(exists=True, dir_okay=False, help="Bíblia em JSON")
    ] = None,
) -> None:
    """Cria uma personagem nova (sem foto): ela nasce da bíblia escrita e dos rostos gerados."""
    from fabrica import personagens

    with session_scope() as session:
        try:
            project = services.get_project(session, projeto)
            character = services.create_character(session, project, nome)
            if biblia:
                personagens.salvar_biblia(session, character, _ler_json(biblia))
        except services.ServiceError as exc:
            _fail(str(exc))
        _say(f"Personagem criada: {character.id}")


@personagem_app.command("biblia")
def personagem_biblia(
    personagem: Annotated[str, typer.Argument(help="Id da personagem (chr_...)")],
    arquivo: Annotated[Path, typer.Argument(exists=True, dir_okay=False, help="Bíblia em JSON")],
) -> None:
    """Grava a bíblia (aparência, idade ≥ 21, traços fixos...). Recusa título regulamentado."""
    from fabrica import personagens

    with session_scope() as session:
        try:
            character = personagens.get_character(session, personagem)
            personagens.salvar_biblia(session, character, _ler_json(arquivo))
        except services.ServiceError as exc:
            _fail(str(exc))
    _say("Bíblia gravada.")


@personagem_app.command("rostos")
def personagem_rostos(
    personagem: Annotated[str, typer.Argument(help="Id da personagem (chr_...)")],
    quantidade: Annotated[int, typer.Option(help="Quantos candidatos")] = 8,
    provedor: Annotated[
        str | None, typer.Option(help="Gerador de imagem (id do catálogo; ex.: simulado)")
    ] = None,
    semente: Annotated[int | None, typer.Option(help="Semente inicial")] = None,
) -> None:
    """Gera candidatos a rosto-mestre só a partir da bíblia (nenhuma imagem de entrada)."""
    from fabrica import personagens

    with session_scope() as session:
        try:
            character = personagens.get_character(session, personagem)
            job_id = personagens.criar_rostos(
                session, character, quantidade=quantidade, semente=semente, provedor=provedor
            ).id
        except services.ServiceError as exc:
            _fail(str(exc))
    _say(f"Trabalho {job_id}: {quantidade} rosto(s).")
    _run(job_id, _on_event)
    with session_scope() as session:
        _print_summary(session, session.get(Job, job_id))
    _say(f"Para escolher: fabrica personagem mestre {personagem} {job_id} rosto01")


@personagem_app.command("mestre")
def personagem_mestre(
    personagem: Annotated[str, typer.Argument(help="Id da personagem (chr_...)")],
    trabalho: Annotated[str, typer.Argument(help="Trabalho de rostos (job_...)")],
    tarefa: Annotated[str, typer.Argument(help="Candidato escolhido, ex.: rosto03")],
    aceitar_simulado: Annotated[
        bool, typer.Option(help="Aceitar candidato SIMULADO (só para teste; fica marcado)")
    ] = False,
) -> None:
    """Grava o candidato escolhido como rosto-mestre (nunca mais muda)."""
    from fabrica import personagens

    with session_scope() as session:
        try:
            character = personagens.get_character(session, personagem)
            personagens.escolher_mestre(
                session, character, trabalho, tarefa, aceitar_simulado=aceitar_simulado
            )
        except services.ServiceError as exc:
            _fail(str(exc))
        _mostrar_personagem(character)


def _lista_virgula(texto: str | None) -> list[str] | None:
    return [p.strip() for p in texto.split(",") if p.strip()] if texto else None


def _mostrar_custo_da_ficha(criar) -> None:
    """Custo ANTES de gerar (nada fica gravado): típico (mediana do já cobrado, ou a conta de uma
    rodada) e, ao lado, a reserva de segurança (pior caso: todas refeitas até o limite)."""
    from fabrica import api, custos_tabela

    with session_scope() as session:
        try:
            job = criar(session)
        except services.ServiceError as exc:
            _fail(str(exc))
        session.flush()
        itens = [api._estimar_tarefa(session, t) for t in job.tasks]
        repete = {t.confere: t.max_tentativas for t in job.tasks if t.confere}

        def vezes(t) -> int:
            return repete.get(t.key) or (t.max_tentativas if t.confere else 1)

        maximo = sum(i.get("usd", 0.0) * vezes(t) for t, i in zip(job.tasks, itens, strict=True)
                     if i["estimado"])  # fmt: skip
        grupos = api._custo_por_grupo(job.tasks, itens, vezes)
        tipico = custos_tabela.tipico_da_ficha(session, list(job.tasks), itens)
        simulado = any(i.get("tipo_custo") == "ficticio" for i in itens)
        session.rollback()
    br = custos_tabela.br
    for g in grupos:
        tip = tipico["por_grupo"].get(g["grupo"], 0.0)
        _say(f"  {g['rotulo']:<18} {g['imagens']:>2} imagem(ns)  típico US$ {br(tip)} "
             f"(reserva até US$ {br(g['ate_usd'])} se todas forem refeitas)")  # fmt: skip
    aviso = ""
    if simulado:
        aviso = (" Simulação: não custa nada de verdade." if maximo == 0
                 else " Atenção: parte das etapas é simulação (de teste).")  # fmt: skip
    _say(f"{custos_tabela.texto_da_ficha(tipico, maximo)}.{aviso}")


@personagem_app.command("ficha")
def personagem_ficha(
    personagem: Annotated[str, typer.Argument(help="Id da personagem (chr_...)")],
    tamanho: Annotated[
        str, typer.Option("--nivel", "--tamanho",
                          help="minima (6 imagens), padrao (20) ou completa (32, em grupos)")
    ] = "minima",  # fmt: skip
    grupos: Annotated[
        str | None,
        typer.Option(help="Só na completa: giro,expressoes,dentes,corpo,maos,roupa,cenario"),
    ] = None,
    provedor: Annotated[
        str | None, typer.Option(help="Gerador de variações (id do catálogo; ex.: simulado)")
    ] = None,
    conferente: Annotated[
        str | None, typer.Option(help="Conferente de semelhança (padrão: YuNet+SFace local)")
    ] = None,
    limiar: Annotated[float | None, typer.Option(help="Nota mínima de semelhança")] = None,
    limiar_angulo: Annotated[
        float | None,
        typer.Option(help="Nota mínima em perfil, de cima e de baixo (padrão 0,30, não calibrado)"),
    ] = None,
    juiz: Annotated[
        str | None,
        typer.Option(help="Juiz por IA (judge.vision, PAGO) nas imagens sem medidor local"),
    ] = None,
    papeis: Annotated[
        str | None, typer.Option(help="Só estes papéis, separados por vírgula")
    ] = None,
    semente: Annotated[int | None, typer.Option(help="Semente inicial")] = None,
    so_estimar: Annotated[
        bool, typer.Option("--so-estimar", help="Só mostra o custo por grupo; não gera nada")
    ] = False,
) -> None:
    """Gera a ficha a partir do mestre; cada imagem com rosto é conferida e refeita se preciso.

    Mostra o custo estimado (por grupo, na completa) ANTES de gerar. Depois de uma ficha
    aprovada, o trabalho é o rascunho da versão seguinte.
    """
    from fabrica import personagens

    def criar(session):
        character = personagens.get_character(session, personagem)
        return personagens.criar_ficha(
            session, character, tamanho=tamanho, provedor=provedor, conferente=conferente,
            limiar=limiar, semente=semente, papeis=_lista_virgula(papeis),
            grupos=_lista_virgula(grupos), limiar_angulo=limiar_angulo,
            juiz_olho="ia" if juiz else None, juiz=juiz,
        )  # fmt: skip

    _mostrar_custo_da_ficha(criar)
    if so_estimar:
        return
    with session_scope() as session:
        try:
            job_id = criar(session).id
        except services.ServiceError as exc:
            _fail(str(exc))
    _say(f"Trabalho {job_id}: ficha {tamanho}.")
    _run(job_id, _on_event)
    with session_scope() as session:
        _print_summary(session, session.get(Job, job_id))


@personagem_app.command("pedidos")
def personagem_pedidos(
    personagem: Annotated[str, typer.Argument(help="Id da personagem (chr_...)")],
    nivel: Annotated[str, typer.Option(help="Só completa (a ficha feita fora)")] = "completa",
    grupos: Annotated[
        str | None,
        typer.Option(help="Só estes grupos: giro,expressoes,dentes,corpo,maos,roupa,cenario"),
    ] = None,
    pasta: Annotated[
        Path | None,
        typer.Option(file_okay=False, help="Onde salvar (padrão: dados/fichas-externas/<nome>)"),
    ] = None,
    todos: Annotated[
        bool, typer.Option("--todos", help="Incluir também as poses já aprovadas na ficha")
    ] = False,
) -> None:
    """Pacote para fazer a ficha completa fora (ChatGPT): LEIA-ME, pedidos numerados e o
    rosto-mestre. Sem rede, sem custo. Depois: fabrica personagem importar."""
    from fabrica import personagens

    if nivel != "completa":
        _fail("o pacote para fazer fora existe só para a ficha completa (use --nivel completa)")
    with session_scope() as session:
        try:
            character = personagens.get_character(session, personagem)
            pacote = personagens.gerar_pacote_externo(
                session, character, grupos=_lista_virgula(grupos), pasta=pasta, todos=todos
            )
        except services.ServiceError as exc:
            _fail(str(exc))
    _say(f"Pacote pronto em {pacote['pasta']}: {len(pacote['pedidos'])} pedido(s).")
    _say("  Abra o LEIA-ME.md e siga os pedidos do PEDIDOS.md na ordem.")
    if pacote["pulados"]:
        _say(f"  Já aprovadas, fora do pacote (use --todos para refazer): "
             f"{', '.join(pacote['pulados'])}")  # fmt: skip
    for falta in pacote["faltam_na_biblia"]:
        _say(f"  Fora do pacote: {falta['rotulo']} — {falta['motivo']}")
    if pacote["mestre_simulado"]:
        _say("  ATENÇÃO: o rosto-mestre é SIMULADO (de teste); não use para a ficha de verdade.")


@personagem_app.command("importar")
def personagem_importar(
    personagem: Annotated[str, typer.Argument(help="Id da personagem (chr_...)")],
    pasta: Annotated[Path, typer.Argument(file_okay=False, help="Pasta com as imagens")],
    provedor_conferente: Annotated[
        str | None,
        typer.Option(help="Conferente de semelhança (padrão: YuNet+SFace local, grátis)"),
    ] = None,
    todos: Annotated[
        bool, typer.Option("--todos", help="Importar também as poses já aprovadas na ficha")
    ] = False,
) -> None:
    """Importa a ficha feita fora (ChatGPT): casa cada imagem pelo nome, confere contra o
    rosto-mestre e deixa pronta para aprovar. Custo zero; evidência "externo"."""
    from fabrica import ficha, personagens

    try:
        resultado = personagens.importar_ficha_externa(
            personagem, pasta, conferente=provedor_conferente, todos=todos
        )
    except (services.ServiceError, locks.Busy) as exc:
        _fail(str(exc))
    imagens = resultado["imagens"]
    _say(f"Trabalho {resultado['trabalho']}: {len(imagens)} imagem(ns) importada(s) "
         f"(feitas fora, evidência \"externo\", custo zero). Estado: {resultado['estado']}.")
    for item in imagens:
        nota = "" if item["nota"] is None else f"nota {item['nota']:.2f}"
        linha = f"  {item['arquivo']:<40} {item['situacao']:<22} {nota:<10}"
        _say(linha + (f" {item['orientacao']}" if item["orientacao"] else ""))
    if resultado["recusados"]:
        _say("Recusados (não entraram):")
        for r in resultado["recusados"]:
            _say(f"  {r['arquivo']} — {r['motivo']}")
    if resultado["pulados"]:
        _say("Já aprovadas na ficha, não importadas (use --todos para trocar): "
             + ", ".join(resultado["pulados"]))  # fmt: skip
    if resultado["faltam"]:
        total = len(ficha.POSES_COMPLETA)
        _say(f"Faltam {len(resultado['faltam'])} de {total} pose(s): "
             + ", ".join(ficha.nome_externo(p) for p in resultado["faltam"]))  # fmt: skip
    job_id = resultado["trabalho"]
    if any(i["situacao"] == "conferir no olho" for i in imagens):
        _say(f"Olhe as marcadas \"conferir no olho\" no painel e aprove (ou: fabrica aprovar "
             f"{job_id}).")  # fmt: skip
    _say(f"Para gravar na ficha: fabrica personagem aprovar-ficha {personagem} {job_id}")


@personagem_app.command("aprovar-ficha")
def personagem_aprovar_ficha(
    personagem: Annotated[str, typer.Argument(help="Id da personagem (chr_...)")],
    trabalho: Annotated[str, typer.Argument(help="Trabalho da ficha (job_...)")],
) -> None:
    """Grava as imagens da ficha no personagem (exige as declarações da bíblia)."""
    from fabrica import personagens

    with session_scope() as session:
        try:
            character = personagens.get_character(session, personagem)
            personagens.aprovar_ficha(session, character, trabalho)
        except services.ServiceError as exc:
            _fail(str(exc))
        _mostrar_personagem(character)


@personagem_app.command("ver")
def personagem_ver(
    personagem: Annotated[str, typer.Argument(help="Id da personagem (chr_...)")],
) -> None:
    """Mostra as imagens da ficha por papel, com a nota de semelhança."""
    from fabrica import personagens

    with session_scope() as session:
        try:
            _mostrar_personagem(personagens.get_character(session, personagem))
        except services.ServiceError as exc:
            _fail(str(exc))


@personagem_app.command("baixar-modelos")
def personagem_baixar_modelos() -> None:
    """Baixa (uma vez) os modelos locais: rosto (YuNet e SFace) e detector de legenda (~41 MB)."""
    from fabrica.media import rosto, texto_queimado

    try:
        caminhos = rosto.garantir_modelos()
        legenda = texto_queimado.garantir_modelo()
    except (rosto.RostoError, texto_queimado.TextoError) as exc:
        _fail(str(exc))
    for nome, caminho in caminhos.items():
        _say(f"  {nome:<6} {caminho}  ({rosto.MODELOS[nome].licenca})")
    _say(f"  legenda {legenda}  ({texto_queimado.MODELO.licenca})")


@app.command("enquadramento")
def enquadramento(fonte: Annotated[str, typer.Argument(help="Id da fonte (src_...)")]) -> None:
    """Mostra (e mede, se faltar) o enquadramento de cada tomada da fonte."""
    with session_scope() as session:
        try:
            source = services.get_source(session, fonte)
        except services.ServiceError as exc:
            _fail(str(exc))
        medidas = services.ensure_framing(session, source)
        if medidas:
            _say(f"{medidas} tomada(s) medidas agora.")
        for shot in source.shots:
            e = (shot.meta or {}).get("enquadramento") or {}
            if e.get("erro"):
                _say(f"  t{shot.index:03d}  erro: {e['erro']}")
                continue
            _say(f"  t{shot.index:03d}  {e.get('tipo', '?'):<9} lado={e.get('lado', '?'):<6} "
                 f"rosto={e.get('tamanho_rosto')}  perfil={e.get('perfil_fracao')}  "
                 f"quadros={e.get('quadros_com_rosto')}/{e.get('quadros')}")  # fmt: skip


from fabrica.integracoes.cli_redes import app as _redes_app  # noqa: E402 (redes no painel)

app.add_typer(_redes_app, name="redes")

from fabrica.inteligencia.cli import app as _inteligencia_app  # noqa: E402 (mercado)

app.add_typer(_inteligencia_app, name="inteligencia")

from fabrica.blocos.cli import app as _blocos_app  # noqa: E402 (formatos de blocos, F6)

app.add_typer(_blocos_app, name="blocos")


if __name__ == "__main__":
    app()
