"""Motor de execução: planeja, roda, refaz e contabiliza trabalhos.

Regras que este arquivo garante:
1. Uma tarefa só roda quando tudo de que ela depende está concluído.
2. Toda execução vira uma Tentativa com tempo, custo e classe de evidência.
3. Refazer uma tarefa invalida só o que vem DEPOIS dela; o resto fica intocado.
4. Se uma tarefa falha, as independentes continuam; as dependentes esperam.
"""

from __future__ import annotations

import logging
import shutil
import time
import traceback
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from fabrica import artifacts, catalog, gastos, locks, procedencia
from fabrica.config import get_settings
from fabrica.db import (
    Artifact,
    Attempt,
    Evidence,
    Job,
    Rights,
    Source,
    Status,
    Task,
    new_id,
    now,
    session_scope,
)
from fabrica.media import ffmpeg
from fabrica.providers import get_provider, metered_ids
from fabrica.providers.base import Cap, NotCharged, ProviderError, RunContext
from fabrica.recipes import delivered_key, delivered_keys, get_recipe

EventFn = Callable[[str, dict[str, Any]], None]


class EngineError(RuntimeError):
    pass


# ---------------------------------------------------------------- planejar


def create_job(
    session: Session,
    *,
    project_id: str,
    source_id: str | None,
    recipe_id: str,
    params: dict[str, Any] | None = None,
    mode: str = "normal",
    provider_overrides: dict[str, str] | None = None,
) -> Job:
    """Cria o trabalho e seu plano de tarefas. `provider_overrides`: capacidade -> provedor.

    Receita que não precisa de vídeo de origem (`precisa_de_fonte = False`, ex.: `rostos`)
    aceita `source_id` vazio; as demais exigem fonte já dividida em tomadas.
    """
    recipe = get_recipe(recipe_id)
    source = session.get(Source, source_id) if source_id else None
    if source_id and source is None:
        raise EngineError(f"fonte {source_id} não existe")
    if recipe.precisa_de_fonte:
        if source is None:
            raise EngineError(f"a receita {recipe_id} precisa de um vídeo de origem (fonte)")
        if not source.shots:
            raise EngineError("a fonte ainda não foi analisada (sem tomadas)")
    job = Job(
        project_id=project_id,
        source_id=source_id,
        recipe=recipe_id,
        params=params or {},
        mode=mode,
    )
    session.add(job)
    session.flush()

    specs = recipe.plan(job, source, list(source.shots) if source else [])
    keys = [s.key for s in specs]
    if len(keys) != len(set(keys)):
        raise EngineError("a receita gerou chaves de tarefa repetidas")
    known = set(keys)
    overrides = provider_overrides or {}
    if recipe.provedores_padrao is not None:  # ex.: imagem-base da modelar na placa (laço máximo)
        overrides = {**recipe.provedores_padrao(job.params), **overrides}
    for order, spec in enumerate(specs):
        missing = [d for d in spec.depends_on if d not in known]
        if missing:
            raise EngineError(f"{spec.key} depende de tarefas inexistentes: {missing}")
        if spec.confere and spec.confere not in spec.depends_on:
            # Sem a dependência, a conferência poderia rodar antes de existir o que conferir.
            raise EngineError(f"{spec.key} confere {spec.confere} mas não depende dela")
        try:
            tentativas = int(spec.max_tentativas)
        except (TypeError, ValueError):
            tentativas = 0
        if not MIN_TENTATIVAS <= tentativas <= MAX_TENTATIVAS:
            # Cada refação automática é uma chamada (às vezes paga): sem teto, 50 tentativas
            # virariam 50 cobranças antes de alguém olhar.
            raise EngineError(
                f"max_tentativas de {spec.key} precisa ser de {MIN_TENTATIVAS} a "
                f"{MAX_TENTATIVAS} (veio {spec.max_tentativas!r})"
            )
        session.add(
            Task(
                job_id=job.id,
                key=spec.key,
                order=order,
                shot_id=spec.shot_id,
                capability=spec.capability,
                params=spec.params,
                inputs=spec.inputs,
                depends_on=spec.depends_on,
                gate=spec.gate,
                gate_tipo=spec.gate_tipo if spec.gate else "",
                provider_override=overrides.get(spec.capability),
                confere=spec.confere,
                max_tentativas=tentativas,
            )
        )
    session.flush()
    tasks = {t.key: t for t in session.scalars(select(Task).where(Task.job_id == job.id))}
    for task in tasks.values():
        motivo = motivo_para_nao_seguir_sozinho(tasks, task) or _encadeia_identidade(tasks, task)
        if motivo:
            raise EngineError(motivo)
    _conferir_terceiros_na_criacao(job, tasks)
    return job


def _fonte_inteira_para_fora(job: Job, task: Task) -> str | None:
    """K25b: com fonte de terceiros, etapa de fora nunca recebe o vídeo INTEIRO da fonte
    (só recorte de tomada, quadro e derivados). Quem chama já sabe que o provedor é de fora."""
    if job.source is None:
        return None
    fonte = job.source.artifact_id
    if fonte in _artifact_inputs(task):
        return (
            f"{task.key} mandaria o vídeo inteiro de terceiros para um serviço de fora, e só "
            "pode sair o trecho necessário (recorte da tomada ou quadro). Escolha um modelo que "
            "rode nesta máquina para esta etapa ou peça só as tomadas que precisa."
        )
    return None


def _conferir_terceiros_na_criacao(job: Job, tasks: dict[str, Task]) -> None:
    """Trava de terceiros na criação (K23-K25b), com a trava ABERTA (placa_alugada/servicos):
    toda etapa de fora precisa ser permitida pelo nível e nenhuma recebe a fonte inteira.
    Trava fechada: as receitas que só fazem sentido com IA de fora recusam no plano (ex.:
    `modelar` na placa) e o motor recusa na execução, como sempre."""
    source = job.source
    if source is None or source.rights != Rights.REFERENCE:
        return
    nivel = procedencia.nivel_terceiros(job.project)
    if nivel == procedencia.FECHADO:
        return
    for task in tasks.values():
        try:
            entry = catalog.choose(task.capability, task.provider_override)
            provider = get_provider(entry.provider)
        except Exception:  # noqa: BLE001 - sem modelo escolhido: a execução explica
            continue
        if not getattr(provider, "externo", False):
            continue
        if not procedencia.pode_sair(nivel, entry.provider, True, entrada=entry.raw):
            raise EngineError(f"{task.key}: " + procedencia.motivo_trava_terceiros(
                nivel, entry.provider, projeto_slug=job.project.slug,
                fonte_id=source.id))  # fmt: skip
        if motivo := _fonte_inteira_para_fora(job, task):
            raise EngineError(motivo)


MIN_TENTATIVAS, MAX_TENTATIVAS = 1, 5
# Entradas de identidade: nunca podem vir da saída de OUTRA tomada (SPEC-016, vídeo longo):
# encadear uma tomada na outra acumula deriva de rosto, roupa e cenário.
_ENTRADAS_DE_IDENTIDADE = ("personagem", "personagens", "roupa", "cenario")


def _encadeia_identidade(tasks: dict[str, Task], task: Task) -> str | None:
    for nome, valor in (task.inputs or {}).items():
        if nome not in _ENTRADAS_DE_IDENTIDADE and not nome.startswith(("roupa:", "cenario:")):
            continue
        for item in valor if isinstance(valor, list) else [valor]:
            origem = tasks.get(item.get("task", "")) if isinstance(item, dict) else None
            if origem and origem.shot_id and task.shot_id and origem.shot_id != task.shot_id:
                return (
                    f"{task.key} usaria como '{nome}' a imagem gerada por outra tomada "
                    f"({origem.key}). Cada tomada usa só a ficha e as referências congeladas "
                    "do trabalho: encadear uma tomada na outra acumula deriva."
                )
    return None


# ---------------------------------------------------------------- juiz que libera sozinho

# A SPEC-008 (juiz automático) ainda NÃO está aprovada: veja a seção "Conferência" de
# docs/specs/SPEC-008-juiz-automatico.md e o time vermelho 3 (V1). Enquanto isto for False,
# o juiz nunca libera sozinho uma etapa de vídeo PAGA: o fundador aprova o quadro antes.
JUIZ_LIBERADO_PARA_SEGUIR_SOZINHO = False
# Etapas de vídeo que o juiz do quadro-chave libera (a GPU cara vem aqui).
_ETAPAS_DE_VIDEO = frozenset({Cap.REPLACE_CHARACTER, Cap.ANIMATE_BASE})
_DESLIGUE_O_SOZINHO = (
    "Desmarque 'Seguir sem me esperar' (e deixe 'aprovar o quadro' ligado): você aprova o "
    "quadro já vendo a nota do juiz."
)


def _entrada_ou_nada(task: Task) -> catalog.Entry | None:
    try:
        return catalog.choose(task.capability, task.provider_override)
    except catalog.CatalogError:
        return None


def _de_teste(entry: catalog.Entry) -> bool:
    """Provedor de bancada ou simulado: não olha nem faz nada de verdade."""
    return entry.state == "bancada" or entry.provider == "simulado"


def _limiar_abaixo_do_padrao(conferencia: Task, entry: catalog.Entry | None) -> str | None:
    from fabrica.media import rosto
    from fabrica.recipes import LIMIAR_IA_PADRAO

    params = conferencia.params or {}
    if params.get("limiar") is None:
        return None  # sem limiar pedido: vale o padrão da fábrica
    limiar = float(params["limiar"])
    if conferencia.capability == Cap.JUDGE and limiar < LIMIAR_IA_PADRAO:
        return f"juiz IA com nota mínima {limiar:g} (o padrão da fábrica é {LIMIAR_IA_PADRAO:g})"
    if conferencia.capability == Cap.FACE_SIMILARITY:
        padrao = float((entry.raw.get("limiar") if entry else None) or rosto.LIMIAR_PADRAO)
        if limiar < padrao:
            return f"juiz rosto com nota mínima {limiar:g} (o padrão da fábrica é {padrao:g})"
    return None


def motivo_para_nao_seguir_sozinho(tasks: dict[str, Task], video: Task) -> str | None:
    """Por que esta etapa de vídeo NÃO pode rodar liberada só pelo juiz (None = pode).

    Vale ao criar o trabalho e de novo antes de chamar o provedor (refazer pode trocar o
    modelo). Só entra em jogo quando nenhum humano aprova o quadro: conferência sem portão
    ("aprovar sozinho" ou "aprovar o quadro" desligado com juiz) e quadro-chave sem portão.
    """
    if video.capability not in _ETAPAS_DE_VIDEO:
        return None
    conferencias = [tasks[d] for d in video.depends_on if d in tasks and tasks[d].confere]
    if not conferencias:
        return None
    conferidas = [tasks[c.confere] for c in conferencias if c.confere in tasks]
    if any(t.gate or t.approved for t in conferencias + conferidas):
        return None  # um humano aprova (ou já aprovou) o quadro antes do vídeo
    entry_video = _entrada_ou_nada(video)
    if entry_video is None:
        return (
            "para seguir sem você olhar o quadro, escolha antes o modelo do vídeo (a fábrica "
            f"precisa saber se ele é pago). {_DESLIGUE_O_SOZINHO}"
        )
    video_pago = bool(getattr(get_provider(entry_video.provider), "metered", False))
    entradas = {c.key: _entrada_ou_nada(c) for c in conferencias}
    baixos = [m for c in conferencias if (m := _limiar_abaixo_do_padrao(c, entradas[c.key]))]
    if baixos:
        return (
            f"nota mínima abaixo do padrão para seguir sem você: {'; '.join(baixos)}. Volte a "
            f"nota mínima para o padrão ou mantenha o portão. {_DESLIGUE_O_SOZINHO}"
        )
    juizes_de_teste = [c.key for c in conferencias if entradas[c.key] is None
                       or _de_teste(entradas[c.key])]  # fmt: skip
    if juizes_de_teste and (video_pago or not _de_teste(entry_video)):
        return (
            "o juiz escolhido é de teste (simulado): ele não olha a imagem de verdade, então só "
            "pode liberar sozinho um vídeo também de teste. Escolha um juiz de verdade ou um "
            f"modelo de vídeo de teste. {_DESLIGUE_O_SOZINHO}"
        )
    if video_pago and not any(c.capability == Cap.JUDGE for c in conferencias):
        return (
            "o juiz 'rosto' só compara o rosto com o rosto-mestre e não olha a qualidade do "
            "quadro: sozinho, ele não libera um vídeo pago. Use 'rosto+ia' ou um modelo de "
            f"vídeo grátis. {_DESLIGUE_O_SOZINHO}"
        )
    if video_pago and not JUIZ_LIBERADO_PARA_SEGUIR_SOZINHO:
        return (
            f"o modelo de vídeo escolhido ({entry_video.id}) é pago, e o juiz automático ainda "
            "não foi liberado para gastar sozinho (falta calibrar a nota mínima com você). "
            f"{_DESLIGUE_O_SOZINHO} Ou escolha um modelo de vídeo grátis."
        )
    return None


# ---------------------------------------------------------------- executar


def _resolve_ref(
    session: Session, tasks: dict[str, Task], ref: dict[str, str]
) -> Artifact | None:
    """Artefato da referência. None só para saída `opcional` que a etapa não produziu."""
    if "artifact" in ref:
        artifact = session.get(Artifact, ref["artifact"])
        if artifact is None:
            raise EngineError(f"artefato {ref['artifact']} não existe")
        return artifact
    upstream = tasks[ref["task"]]
    attempt = upstream.last_good_attempt
    if attempt is None:
        raise EngineError(f"{upstream.key} ainda não tem resultado")
    artifact_id = attempt.outputs.get(ref.get("output", "video"))
    if not artifact_id and ref.get("opcional"):
        return None  # ex.: recorte do rosto sem rosto achado — a etapa segue sem essa imagem
    artifact = session.get(Artifact, artifact_id) if artifact_id else None
    if artifact is None:
        raise EngineError(f"{upstream.key} não produziu a saída '{ref.get('output')}'")
    return artifact


def _resolve_inputs(
    session: Session, tasks: dict[str, Task], inputs: dict[str, Any]
) -> tuple[dict[str, Path | list[Path]], set[str]]:
    """Devolve os caminhos das entradas e os ids dos artefatos usados."""
    resolved: dict[str, Path | list[Path]] = {}
    used: set[str] = set()
    for name, value in inputs.items():
        achados = [
            _resolve_ref(session, tasks, item)
            for item in (value if isinstance(value, list) else [value])
        ]
        found = [a for a in achados if a is not None]
        if not found and achados:
            continue  # entrada opcional que não veio: a etapa recebe sem ela
        used.update(a.id for a in found)
        paths = [artifacts.local_path(a) for a in found]
        missing = [p for p in paths if not p.is_file()]
        if missing:
            raise EngineError(f"o arquivo de entrada '{name}' sumiu do depósito: {missing[0].name}")
        resolved[name] = paths if isinstance(value, list) else paths[0]
    return resolved, used


def _runnable(task: Task, tasks: dict[str, Task]) -> bool:
    if task.status not in (Status.PENDING, Status.STALE):
        return False
    return all(_released(tasks[dep]) for dep in task.depends_on)


def _released(task: Task) -> bool:
    """Concluída e, se for portão, já aprovada por um humano."""
    return task.status == Status.DONE and (task.approved or not task.gate)


def waiting_approval(job: Job) -> list[Task]:
    return [t for t in job.tasks if t.gate and t.status == Status.DONE and not t.approved]


log = logging.getLogger("fabrica.engine")

INTERRUPTED = "interrompido: o programa parou no meio desta etapa"

# Do menos para o mais confiável. Um resultado vale o pior rótulo de tudo que o alimentou:
# arquivo externo fica abaixo de generativo porque a fábrica não sabe como ele foi feito.
_EVIDENCE_ORDER = (Evidence.SIMULATED, Evidence.EXTERNAL, Evidence.GENERATIVE)


_KNOWN_EVIDENCE = {*_EVIDENCE_ORDER, Evidence.DETERMINISTIC}


def _worst(found: set[str] | dict[str, int]) -> str:
    present = {e for e in found if not isinstance(found, dict) or found[e]}
    if present - _KNOWN_EVIDENCE:
        # Rótulo desconhecido (provedor novo com valor errado) nunca conta a favor.
        return Evidence.SIMULATED
    for evidence in _EVIDENCE_ORDER:
        if evidence in present:
            return evidence
    return Evidence.DETERMINISTIC


def _upstream_tasks(tasks: dict[str, Task], task: Task) -> list[Task]:
    """Todas as etapas que alimentam esta, direta ou indiretamente."""
    seen: set[str] = set()
    found: list[Task] = []
    stack = list(task.depends_on)
    while stack:
        key = stack.pop()
        if key in seen:
            continue
        seen.add(key)
        found.append(tasks[key])
        stack.extend(tasks[key].depends_on)
    return found


def _artifact_inputs(task: Task) -> set[str]:
    """Ids dos arquivos que entram direto na etapa ({"artifact": id}), fora as saídas de etapa."""
    ids: set[str] = set()
    for value in (task.inputs or {}).values():
        for item in value if isinstance(value, list) else [value]:
            if isinstance(item, dict) and item.get("artifact"):
                ids.add(str(item["artifact"]))
    return ids


def _insumos(session: Session, chain: list[Task]) -> dict[str, str]:
    """Rótulo de origem de cada arquivo que entra direto nas etapas `chain` (achado 6).

    Decisão (documentada): insumo "externo" (a fonte do usuário, a foto enviada do
    personagem) ou "generativo" NÃO rebaixa o resultado — o resultado continua com o rótulo
    das etapas que o fizeram, e o insumo aparece à parte (`insumos` no resumo). Insumo
    "simulado" (ex.: rosto-mestre de teste) ou de rótulo desconhecido SEMPRE contamina: o
    resultado fica "simulado".
    """
    ids: set[str] = set()
    for task in chain:
        ids |= _artifact_inputs(task)
    return {aid: procedencia.evidencia_de_origem(session, aid) for aid in sorted(ids)}


def _contaminates(evidence: str) -> bool:
    return evidence == Evidence.SIMULATED or evidence not in _KNOWN_EVIDENCE


def _upstream_evidence(session: Session, tasks: dict[str, Task], task: Task) -> str:
    """Pior rótulo entre todas as etapas que alimentam esta (direta ou indiretamente).

    Arquivo de entrada simulado (direto nesta etapa ou nas anteriores) também conta.
    """
    chain = _upstream_tasks(tasks, task)
    found = {t.last_good_attempt.evidence for t in chain if t.last_good_attempt is not None}
    if any(_contaminates(e) for e in _insumos(session, [task, *chain]).values()):
        found.add(Evidence.SIMULATED)
    return _worst(found)


@dataclass
class _Prepared:
    attempt_id: str
    task_key: str
    provider: Any
    provider_id: str
    ctx: RunContext
    input_ids: set[str]
    metered: bool
    judged_attempt_id: str | None = None  # conferência: a tentativa da etapa conferida
    project_id: str = ""
    source_reference: bool = False  # a fonte do trabalho é "referência" (vídeo de terceiros)
    retorno: str = ""  # motivo da reprovação anterior, repassado a esta refação (SPEC-008)


RETORNO_MAX = 500  # caracteres do motivo repassado à refação: nunca cresce sem limite


def _retorno_do_conferente(job: Job, task: Task) -> str:
    """SPEC-008: na refação AUTOMÁTICA, o motivo e os defeitos da última reprovação.

    Só para conferência que pede (`devolver_motivo` nos parâmetros dela, ex.: juiz da
    `modelar`). Sai sempre da ÚLTIMA tentativa reprovada (substitui, não acumula) e tem teto
    de tamanho. Pedido de correção humano zera `rodadas_auto` e, com isso, o repasse.
    """
    if not (task.rodadas_auto or 0):
        return ""
    pede = [
        t for t in job.tasks
        if t.confere == task.key and (t.params or {}).get("devolver_motivo")
    ]  # fmt: skip
    if not pede:
        return ""
    feitas = [a for a in task.attempts if a.status == Status.DONE and a.veredito]
    if not feitas or feitas[-1].veredito.get("aprovado"):
        return ""
    v = feitas[-1].veredito
    partes = ["Na tentativa anterior o conferente reprovou"]
    if v.get("nota") is not None:
        limiar = f", mínimo {v['limiar']}" if v.get("limiar") is not None else ""
        partes[0] += f" (nota {v['nota']}{limiar})"
    texto = partes[0] + f": {str(v.get('motivo') or '').strip()}"
    defeitos = [str(d).strip() for d in (v.get("defeitos") or []) if str(d).strip()]
    if defeitos:
        texto += " Defeitos: " + "; ".join(defeitos[:5]) + "."
    texto += " Corrija isso e mantenha o resto."
    return texto[:RETORNO_MAX]


def _prepare(job_id: str, task_id: str) -> _Prepared:
    """Escolhe o provedor, resolve as entradas e abre a tentativa. Qualquer erro sobe.

    A trava de gasto cobre da conferência do teto até a reserva estar gravada no banco:
    dois processos nunca leem a mesma soma e passam os dois.
    """
    settings = get_settings()
    with locks.spend_lock(), session_scope() as session:
        task = session.get(Task, task_id)
        job = session.get(Job, job_id)
        assert task is not None and job is not None
        tasks = {t.key: t for t in job.tasks}
        entry = catalog.choose(task.capability, task.provider_override)
        provider = get_provider(entry.provider)
        # De novo na hora de chamar: refazer pode ter trocado o modelo do vídeo ou do juiz.
        if motivo := motivo_para_nao_seguir_sozinho(tasks, task):
            raise EngineError(motivo)
        externo = bool(getattr(provider, "externo", False))
        third_party = job.source is not None and job.source.rights == Rights.REFERENCE
        # Trava de terceiros por projeto (SPEC-017, K25): sempre o nível ATUAL do projeto.
        nivel = procedencia.nivel_terceiros(job.project)
        if third_party and externo:
            if not procedencia.pode_sair(nivel, entry.provider, True, entrada=entry.raw):
                raise EngineError(procedencia.motivo_trava_terceiros(
                    nivel, entry.provider, projeto_slug=job.project.slug,
                    fonte_id=job.source_id))  # fmt: skip
            if motivo := _fonte_inteira_para_fora(job, task):
                raise EngineError(motivo)
        inputs, input_ids = _resolve_inputs(session, tasks, task.inputs)
        # Arquivo direto de OUTRO projeto não entra nem em etapa local: o resultado nasceria
        # "deste projeto" e poderia sair depois para fora (time vermelho 3, V3: lavagem).
        for artifact_id in sorted(_artifact_inputs(task)):
            motivo = procedencia.motivo_de_outro_projeto(session, artifact_id, job.project_id)
            if motivo:
                raise EngineError(f"{task.key}: {motivo}")
        if externo:
            # Vale para QUALQUER chamador (API, linha de comando, MCP): cada arquivo que vai
            # sair desta máquina precisa ser deste projeto e, se descende de terceiros, a
            # trava do projeto precisa deixar. Procedência desconhecida também não sai.
            for artifact_id in sorted(input_ids):
                motivo = procedencia.motivo_para_nao_enviar(
                    session, artifact_id, job.project_id, nivel=nivel, provedor=entry.provider
                )
                if motivo:
                    raise EngineError(f"{entry.provider} manda arquivos para fora, mas {motivo}")
        number = len(task.attempts) + 1
        attempt = Attempt(
            id=new_id("att"),
            task_id=task.id,
            number=number,
            job_version=job.version,
            provider=entry.provider,
            model=entry.id,
        )
        # Pasta própria da tentativa: duas execuções nunca pisam na pasta uma da outra.
        workdir = settings.work_dir / job.id / task.key.replace("/", "_") / attempt.id
        retorno = _retorno_do_conferente(job, task)
        ctx = RunContext(
            capability=task.capability,
            params=dict(task.params),
            inputs=inputs,
            workdir=workdir,
            note=f"{task.note} {retorno}".strip() if retorno else task.note,
            entry=dict(entry.raw),
            upstream_evidence=_upstream_evidence(session, tasks, task),
            attempt=number,
        )
        judged_id = None
        if task.confere:
            judged = tasks[task.confere].last_good_attempt
            if judged is None:
                raise EngineError(f"{task.confere} ainda não tem resultado para conferir")
            judged_id = judged.id
        paid_in_catalog = (entry.raw.get("custo") or {}).get("tipo") == "pago"
        metered = bool(getattr(provider, "metered", False))
        if paid_in_catalog and not metered:
            # A soma do teto só enxerga provedores que se declaram pagos: catálogo e código
            # não podem discordar, senão a reserva ficaria fora da conta.
            raise EngineError(
                f"{entry.provider} está como pago no catálogo, mas o provedor não se declara "
                "pago (metered); não vou chamar"
            )
        if metered:
            # Teto de gasto: vale para QUALQUER provedor pago, e a estimativa fica reservada
            # na tentativa antes de a chamada sair.
            estimator = getattr(provider, "estimate_cost", None)
            if estimator is None:
                raise EngineError(
                    f"{entry.provider} é pago mas não sabe estimar o custo; não vou chamar"
                )
            estimate, basis = estimator(ctx)
            guard = gastos.autorizar(session, entry.provider, estimate, metered_ids(), job=job)
            attempt.cost_usd = round(float(estimate), 4)
            attempt.cost_basis = {"reservado": True, "estimativa": basis, **guard}
        workdir.mkdir(parents=True, exist_ok=True)
        session.add(attempt)
        task.status = Status.RUNNING
        session.flush()
        return _Prepared(
            attempt_id=attempt.id,
            task_key=task.key,
            provider=provider,
            provider_id=entry.provider,
            ctx=ctx,
            input_ids=input_ids,
            metered=metered,
            judged_attempt_id=judged_id,
            project_id=job.project_id,
            source_reference=third_party,
            retorno=retorno,
        )


def _record_cannot_start(job_id: str, task_id: str, error: str) -> str:
    """Não deu nem para começar: fica registrado como tentativa falha, com o motivo."""
    with session_scope() as session:
        task = session.get(Task, task_id)
        job = session.get(Job, job_id)
        assert task is not None and job is not None
        session.add(
            Attempt(
                task_id=task.id,
                number=len(task.attempts) + 1,
                job_version=job.version,
                provider=task.provider_override or "-",
                status=Status.FAILED,
                error=error,
                finished_at=now(),
            )
        )
        task.status = Status.FAILED
        return task.key


MAYBE_CHARGED = "falhou depois de enviado ao provedor; pode ter sido cobrado — conferir na fatura"


def _fail_attempt(
    attempt_id: str,
    task_id: str,
    error: str,
    elapsed: float,
    *,
    charged: bool = True,
    partial: tuple[float, dict[str, Any]] | None = None,
    exact: bool = False,
) -> None:
    """Fecha a tentativa como falha. Em provedor pago, a reserva de custo só é zerada quando
    a falha aconteceu com certeza antes da cobrança (`charged=False`).

    `exact`: o provedor garante que `partial` é tudo o que foi cobrado (placa alugada já
    apagada e conferida): fica o medido no lugar da reserva, mesmo sendo menor.

    `partial`: custo que o provedor JÁ mediu antes de falhar (ex.: duas chamadas cobradas).
    Fica o MAIOR entre ele e a reserva: a conta do teto nunca registra menos que o cobrado.
    """
    with session_scope() as session:
        attempt = session.get(Attempt, attempt_id)
        task = session.get(Task, task_id)
        assert attempt is not None and task is not None
        attempt.status = Status.FAILED
        attempt.error = get_settings().scrub(error)
        attempt.finished_at = now()
        attempt.duration_s = round(elapsed, 3)
        if charged and exact and partial is not None and partial[0] > 0:
            usd, basis = partial
            attempt.cost_basis = {
                **attempt.cost_basis, "reservado": False, "reservado_usd": attempt.cost_usd,
                "custo_parcial_usd": round(usd, 6), "base_custo_parcial": basis,
                "aviso": "falhou depois de gastar: ficou o gasto medido (sessão conferida)",
            }  # fmt: skip
            attempt.cost_usd = round(usd, 6)
        elif charged and partial is not None and partial[0] > 0:
            usd, basis = partial
            extra = {"custo_parcial_usd": round(usd, 6), "base_custo_parcial": basis,
                     "aviso": MAYBE_CHARGED}  # fmt: skip
            if usd > (attempt.cost_usd or 0.0):
                extra["reservado_usd"] = attempt.cost_usd
                extra["aviso"] += "; o já medido passou da reserva e foi o que ficou"
                attempt.cost_usd = round(usd, 6)
            attempt.cost_basis = {**attempt.cost_basis, **extra}
        elif attempt.cost_usd:
            if charged:
                attempt.cost_basis = {**attempt.cost_basis, "aviso": MAYBE_CHARGED}
            else:
                attempt.cost_usd = 0.0
                attempt.cost_basis = {**attempt.cost_basis, "reservado": False}
        if task.status == Status.RUNNING:
            task.status = Status.FAILED


def _store_result(job_id: str, task_id: str, prepared: _Prepared, result: Any, elapsed: float):
    with session_scope() as session:
        attempt = session.get(Attempt, prepared.attempt_id)
        task = session.get(Task, task_id)
        assert attempt is not None and task is not None
        outputs: dict[str, str] = {}
        # Procedência gravada no nascimento (achados 1 e 6): projeto, se descende de vídeo de
        # terceiros (fonte do trabalho ou qualquer arquivo de entrada) e o rótulo de origem
        # (simulado se algo simulado alimentou esta etapa).
        reference = prepared.source_reference or any(
            procedencia.descende_de_referencia(procedencia.origens(session, aid))
            for aid in prepared.input_ids
        )
        origin_evidence = (
            Evidence.SIMULATED
            if _contaminates(prepared.ctx.upstream_evidence)
            else result.evidence
        )
        for name, path in result.outputs.items():
            meta: dict[str, Any] = {"job": job_id, "tarefa": prepared.task_key, "saida": name}
            if artifacts.kind_of(path) == "video":
                info = ffmpeg.probe(path)
                meta |= {"duration": info.duration, "width": info.width, "height": info.height}
            stored = artifacts.put_file(session, path, meta=meta, move=True)
            procedencia.registrar(
                session, stored, projeto=prepared.project_id, de="tarefa",
                referencia=reference, evidencia=origin_evidence, trabalho=job_id,
            )  # fmt: skip
            outputs[name] = stored.id
        main = {outputs[k] for k in ("video", "imagem") if k in outputs}
        if result.evidence == Evidence.GENERATIVE and main & prepared.input_ids:
            raise EngineError(
                "o modelo devolveu um arquivo idêntico à entrada: nada foi transformado"
            )
        attempt.finished_at = now()
        attempt.duration_s = round(elapsed, 3)
        attempt.outputs = outputs
        attempt.evidence = result.evidence
        attempt.model = result.model or attempt.model
        attempt.model_version = result.model_version
        # Custo MEDIDO: o provedor calculou pelo uso que o próprio serviço devolveu na resposta
        # (tokens, caracteres cobrados) × preço de tabela. Só vale se vier maior que zero; aí
        # troca a reserva. Nunca abaixo do piso que o provedor declarar (preço publicado por
        # imagem, por exemplo); acima da reserva, fica como veio e com aviso.
        medido = bool(result.cost_basis.get("custo_medido")) and (result.cost_usd or 0.0) > 0
        piso = result.cost_basis.get("piso_usd")
        if medido and isinstance(piso, int | float) and result.cost_usd < float(piso):
            result.cost_basis = {
                **result.cost_basis,
                "custo_informado_usd": result.cost_usd,
                "aviso": "o uso informado deu menos que o preço publicado (piso); vale o piso",
            }
            result.cost_usd = round(float(piso), 6)
        if prepared.metered and (result.cost_usd or 0.0) > (attempt.cost_usd or 0.0) > 0:
            aviso = (
                f"passou da estimativa: reservado US$ {attempt.cost_usd:.4f}, "
                f"registrado US$ {result.cost_usd:.4f}"
            )
            antigo = result.cost_basis.get("aviso")
            result.cost_basis = {
                **result.cost_basis, "aviso": f"{antigo}; {aviso}" if antigo else aviso
            }  # fmt: skip
        if prepared.metered and not medido and (result.cost_usd or 0.0) < attempt.cost_usd:
            # Provedor pago que informou menos que a reserva (ou nada), sem medição do serviço:
            # fica a reserva. A conta do teto erra para cima, nunca para baixo.
            attempt.cost_basis = {
                **attempt.cost_basis,
                **result.cost_basis,
                "custo_informado_usd": result.cost_usd,
                "aviso": "o provedor informou menos que a estimativa; mantida a estimativa",
            }
        else:
            if prepared.metered and medido:
                result.cost_basis = {**result.cost_basis, "reservado_usd": attempt.cost_usd}
            attempt.cost_usd = result.cost_usd
            attempt.cost_basis = result.cost_basis
        if prepared.retorno:
            # O que foi repassado da reprovação anterior fica registrado nesta tentativa.
            attempt.cost_basis = {**attempt.cost_basis, "retorno_do_conferente": prepared.retorno}
        attempt.status = Status.DONE
        # Se alguém pediu correção enquanto esta etapa rodava, ela continua "desatualizada".
        finished_now = task.status == Status.RUNNING
        if finished_now:
            task.status = Status.DONE
        if task.confere:
            return _apply_verdict(session, task, attempt, prepared, result, react=finished_now)
        return None


def _check_verdict(raw: Any) -> dict[str, Any]:
    if not isinstance(raw, dict) or not isinstance(raw.get("aprovado"), bool):
        raise EngineError(
            "o conferente terminou sem dar veredito (aprovado sim/não, nota, limiar, motivo); "
            "esta etapa precisa de um provedor que confira"
        )
    nota = raw.get("nota")
    limiar = raw.get("limiar")
    return {
        "aprovado": raw["aprovado"],
        "nota": None if nota is None else round(float(nota), 4),
        "limiar": None if limiar is None else round(float(limiar), 4),
        "motivo": str(raw.get("motivo") or ""),
        **{k: v for k, v in raw.items() if k not in ("aprovado", "nota", "limiar", "motivo")},
    }


def _apply_verdict(
    session: Session,
    task: Task,
    attempt: Attempt,
    prepared: _Prepared,
    result: Any,
    *,
    react: bool,
) -> dict[str, Any]:
    """Laço "conferir e refazer" (SPEC-004).

    Aprovado: segue normal. Reprovado com tentativa sobrando: refaz a etapa conferida pelo
    mesmo caminho de `redo_task` (o que vem depois, inclusive esta conferência, volta a
    "desatualizado"). Reprovado na última tentativa: liga o portão NESTA etapa e o
    trabalho para em "aguardando". Reprovado nunca fica "concluído" sem portão.
    """
    verdict = _check_verdict(result.veredito)
    job = task.job
    tasks = {t.key: t for t in job.tasks}
    judged_task = tasks[task.confere]
    judged_id = prepared.judged_attempt_id
    judged = session.get(Attempt, judged_id) if judged_id else None
    verdict["tentativa_conferida"] = judged.number if judged else None
    attempt.veredito = verdict
    if judged is not None:
        judged.veredito = verdict
    outcome = {"tarefa": task.key, "conferida": judged_task.key, **verdict}
    if not react:
        return outcome | {"acao": "nenhuma (etapa já desatualizada)"}
    if verdict["aprovado"]:
        # Aprovação não gasta rodada: com duas conferências na mesma etapa (rosto + ia), só
        # as reprovações contam para o limite de tentativas.
        return outcome | {"acao": "aprovada"}
    judged_task.rodadas_auto = (judged_task.rodadas_auto or 0) + 1
    if verdict.get("medido") is False:
        # Rosto pequeno ou não achado: refazer sozinho não resolve medir. O fundador olha.
        task.gate = True
        task.approved = False
        return outcome | {"acao": "revisão manual (não medido)"}
    if judged_task.rodadas_auto < task.max_tentativas:
        # Refação automática: preserva o pedido do fundador (task.note) e a semente muda
        # pelo número da tentativa.
        _invalidate(session, job, judged_task, note=judged_task.note, keep_job_status=True)
        return outcome | {"acao": "refazendo", "rodada": judged_task.rodadas_auto}
    task.gate = True
    task.approved = False
    return outcome | {"acao": "aguardando o fundador", "rodada": judged_task.rodadas_auto}


PARAR = "parar"  # _run_task: um teto barrou; o laço de run_job encerra na hora


def _parar(job_id: str, exc: gastos.TetoAtingido) -> dict[str, Any]:
    """Grava a parada no trabalho (SPEC-016): sem tentativa, a etapa segue pendente."""
    with session_scope() as session:
        job = session.get(Job, job_id)
        assert job is not None
        parada = {
            "tipo": exc.tipo,
            "motivo": get_settings().scrub(str(exc)),
            "desde": now().isoformat(),
            "libera_em": exc.libera_em,
            **{k: v for k, v in exc.dados.items()},
        }
        job.parada = parada
        job.status = Status.PARADO
        return parada


def _run_task(job_id: str, task_id: str, emit: EventFn) -> bool | str:
    """Executa uma tentativa da tarefa. Devolve True se concluiu, False se falhou e
    `PARAR` se um teto barrou antes de abrir a tentativa (o trabalho fica "parado").

    Nenhum caminho deixa a tarefa presa em "rodando": toda falha, antes, durante ou depois
    do provedor, vira tentativa falha com o motivo escrito. Teto atingido NÃO é falha: é
    tratado antes do tratamento genérico e não abre tentativa (SPEC-016, decisão 10).
    """
    try:
        prepared = _prepare(job_id, task_id)
    except gastos.TetoAtingido as exc:
        parada = _parar(job_id, exc)
        emit("trabalho_parou", {"tipo": parada["tipo"], "motivo": parada["motivo"]})
        return PARAR
    except Exception as exc:  # noqa: BLE001 - sem campeão, entrada faltando, banco ocupado...
        expected = isinstance(exc, catalog.CatalogError | ProviderError | EngineError)
        error = str(exc) if expected else f"não consegui preparar a etapa: {exc!r}"
        key = _record_cannot_start(job_id, task_id, get_settings().scrub(error))
        emit("tarefa_falhou", {"tarefa": key, "erro": error})
        return False
    emit("tarefa_iniciou", {"tarefa": prepared.task_key, "provedor": prepared.provider_id})

    started = time.monotonic()
    try:
        result = prepared.provider.run(prepared.ctx)
    except Exception as exc:  # noqa: BLE001 - qualquer falha de provedor vira tentativa falha
        error = f"{type(exc).__name__}: {exc}\n{traceback.format_exc(limit=4)}"
        partial = None
        if isinstance(exc, ProviderError) and exc.custo_parcial_usd:
            partial = (float(exc.custo_parcial_usd), dict(exc.base_custo_parcial))
        _fail_attempt(
            prepared.attempt_id,
            task_id,
            error,
            time.monotonic() - started,
            charged=not isinstance(exc, NotCharged),
            partial=partial,
            exact=bool(getattr(exc, "custo_exato", False)),
        )
        emit("tarefa_falhou", {"tarefa": prepared.task_key, "erro": error.splitlines()[0]})
        return False
    except BaseException:  # Ctrl+C ou encerramento: registra e deixa o programa parar
        _fail_attempt(prepared.attempt_id, task_id, INTERRUPTED, time.monotonic() - started)
        raise
    elapsed = time.monotonic() - started

    try:
        verdict = _store_result(job_id, task_id, prepared, result, elapsed)
    except Exception as exc:  # noqa: BLE001 - arquivo corrompido, disco cheio, banco ocupado
        error = f"o provedor terminou, mas não consegui guardar o resultado: {exc!r}"
        # O serviço já pode ter cobrado: o custo que ele informou entra na conta do teto
        # (vale o maior entre ele e a reserva).
        informed = float(getattr(result, "cost_usd", 0.0) or 0.0)
        partial = (informed, dict(getattr(result, "cost_basis", None) or {})) if informed else None
        _fail_attempt(prepared.attempt_id, task_id, error, elapsed, partial=partial)
        emit("tarefa_falhou", {"tarefa": prepared.task_key, "erro": error})
        return False
    shutil.rmtree(prepared.ctx.workdir, ignore_errors=True)
    emit(
        "tarefa_concluiu",
        {
            "tarefa": prepared.task_key,
            "segundos": round(elapsed, 2),
            "custo_usd": result.cost_usd,
        },
    )
    if verdict is not None and not verdict["aprovado"]:
        emit("conferencia_reprovou", verdict)
    return True


def recover_interrupted(session: Session, job_id: str) -> list[str]:
    """Etapas que ficaram "rodando" quando o programa caiu viram "falhou" (dá para tentar de novo).

    Também fecha tentativas "rodando" de etapas que já mudaram de estado (por exemplo, uma
    correção pedida no meio da execução). Só chame com a trava do trabalho na mão: sem ela,
    pode ser outro processo rodando.
    """
    touched: list[str] = []
    for task in session.scalars(select(Task).where(Task.job_id == job_id)).all():
        orphans = [a for a in task.attempts if a.status == Status.RUNNING]
        if task.status != Status.RUNNING and not orphans:
            continue
        if task.status == Status.RUNNING:
            task.status = Status.FAILED
        for attempt in orphans:
            attempt.status = Status.FAILED
            attempt.error = INTERRUPTED
            attempt.finished_at = now()
            if attempt.cost_usd:  # reserva de provedor pago: pode ter sido cobrado
                attempt.cost_basis = {**attempt.cost_basis, "aviso": MAYBE_CHARGED}
        touched.append(task.key)
    return touched


def recover_stuck_jobs() -> list[str]:
    """Ao ligar o servidor: nada fica "rodando" sem ninguém rodando.

    Olha os trabalhos marcados como "rodando" e também os que têm etapa ou tentativa presa
    mesmo com o trabalho em outro estado.
    """
    with session_scope() as session:
        candidates = set(session.scalars(select(Job.id).where(Job.status == Status.RUNNING)))
        candidates |= set(
            session.scalars(select(Task.job_id).where(Task.status == Status.RUNNING))
        )
        candidates |= set(
            session.scalars(
                select(Task.job_id).join(Attempt).where(Attempt.status == Status.RUNNING)
            )
        )
    recovered: list[str] = []
    for job_id in sorted(candidates):
        try:
            with locks.job_lock(job_id), session_scope() as session:
                job = session.get(Job, job_id)
                if job is None:
                    continue
                was_running = job.status == Status.RUNNING
                touched = recover_interrupted(session, job_id)
                if not was_running and not touched:
                    continue
                job.status = Status.FAILED if was_running else _final_status(job)
                if job.status == Status.FAILED:
                    job.error = "o programa foi fechado no meio do trabalho; use Tentar de novo"
                recovered.append(job_id)
        except locks.Busy:
            continue  # outro processo está mesmo rodando este trabalho
    return recovered


def _final_status(job: Job) -> str:
    if job.parada:
        return Status.PARADO
    statuses = {t.status for t in job.tasks}
    if statuses == {Status.DONE} and not waiting_approval(job):
        return Status.DONE
    if Status.FAILED in statuses:
        return Status.FAILED
    if waiting_approval(job):
        return Status.WAITING
    return Status.PENDING


def run_job(job_id: str, on_event: EventFn | None = None) -> str:
    """Roda tudo o que está pendente/desatualizado no trabalho. Devolve o estado final.

    Levanta `locks.Busy` se o trabalho já está rodando em outro processo.
    """

    def emit(name: str, data: dict[str, Any]) -> None:
        # Aviso é cortesia: se quem escuta falhar (console sem acento, tela fechada),
        # a etapa segue e nada fica preso em "rodando".
        if on_event is None:
            return
        try:
            on_event(name, data)
        except Exception:  # noqa: BLE001
            log.warning("aviso %s não pôde ser entregue", name, exc_info=True)

    with locks.job_lock(job_id):
        with session_scope() as session:
            job = session.get(Job, job_id)
            if job is None:
                raise EngineError(f"trabalho {job_id} não existe")
            recover_interrupted(session, job_id)
            if job.parada and condicao_continua(session, job):
                # Parado por teto e nada mudou: não roda nada (nem abre tentativa).
                job.status = Status.PARADO
                final = job.status
                parado = True
            else:
                job.parada = None
                job.status = Status.RUNNING
                job.error = ""
                parado = False
        if parado:
            emit("trabalho_terminou", {"trabalho": job_id, "estado": final})
            return final

        try:
            while True:
                with session_scope() as session:
                    job = session.get(Job, job_id)
                    assert job is not None
                    tasks = {t.key: t for t in job.tasks}
                    ready = [t.id for t in job.tasks if _runnable(t, tasks)]
                if not ready:
                    break
                if _run_task(job_id, ready[0], emit) == PARAR:
                    break  # um teto barrou: nenhuma outra etapa roda nesta volta
        finally:
            # Mesmo se o laço cair, o trabalho não fica marcado como "rodando".
            with session_scope() as session:
                job = session.get(Job, job_id)
                assert job is not None
                job.status = _final_status(job)
                if job.status == Status.DONE:
                    job.finished_at = now()
                final = job.status
    emit("trabalho_terminou", {"trabalho": job_id, "estado": final})
    return final


# ---------------------------------------------------------------- tetos (SPEC-016)


def proxima_etapa(job: Job) -> Task | None:
    """A etapa que `run_job` pegaria agora (a primeira executável, na ordem do plano)."""
    tasks = {t.key: t for t in job.tasks}
    return next((t for t in job.tasks if _runnable(t, tasks)), None)


def estimativa_da_proxima(session: Session, job: Job) -> float:
    """Quanto a próxima etapa paga executável reservaria, SEM abrir tentativa nem chamar o
    provedor: o mesmo `estimate_cost` que `_prepare` usa para a reserva. Etapa grátis, sem
    modelo ou que não dá para estimar conta 0 (ao rodar, `_prepare` confere de novo)."""
    task = proxima_etapa(job)
    if task is None:
        return 0.0
    try:
        entry = catalog.choose(task.capability, task.provider_override)
        provider = get_provider(entry.provider)
        if not getattr(provider, "metered", False):
            return 0.0
        tasks = {t.key: t for t in job.tasks}
        inputs, _ = _resolve_inputs(session, tasks, task.inputs)
        ctx = RunContext(
            capability=task.capability,
            params=dict(task.params),
            inputs=inputs,
            workdir=get_settings().work_dir / "estimativa",
            note=task.note,
            entry=dict(entry.raw),
            attempt=len(task.attempts) + 1,
        )
        usd, _ = provider.estimate_cost(ctx)  # type: ignore[attr-defined]
        return float(usd)
    except Exception:  # noqa: BLE001 - sem estimativa: deixa rodar e _prepare explica
        return 0.0


def condicao_continua(session: Session, job: Job) -> bool:
    """A parada do trabalho ainda vale? Conferido sem abrir tentativa nem chamar provedor.

    gasto_desligado: o teto da instalação ainda é 0. instalacao: gasto pago total +
    estimativa da próxima etapa > teto. video: custo do trabalho + estimativa da próxima >
    teto por vídeo da fotografia. Tipo desconhecido continua parado (conservador).
    """
    parada = job.parada or {}
    tipo = parada.get("tipo")
    teto = get_settings().spend_cap_usd
    if tipo == "gasto_desligado":
        return teto <= 0
    pagos = metered_ids()
    if tipo == "instalacao":
        if teto <= 0:
            return True
        proxima = estimativa_da_proxima(session, job)
        return gastos.gasto_pago_usd(session, pagos) + proxima > teto + 1e-9
    if tipo == "video":
        teto_video = gastos.teto_do_video(job)
        if teto_video is None:
            return False
        proxima = estimativa_da_proxima(session, job)
        return gastos.gasto_do_trabalho_usd(session, job.id, pagos) + proxima > teto_video + 1e-9
    if tipo in ("pausa", "lote", "dia_projeto"):  # SPEC-020: lote pausado, teto do lote/dia
        proxima = 0.0 if tipo == "pausa" else estimativa_da_proxima(session, job)
        return gastos.ainda_barrado(session, job, tipo, proxima, pagos)
    return True


def aumentar_teto(
    session: Session, job_id: str, valor: float, *, motivo: str = "", por: str = "painel"
) -> dict[str, Any]:
    """Novo teto por vídeo para UM trabalho já criado (SPEC-016, decisão 11).

    Grava o valor na fotografia, registra a alteração (campo, de, para, por, quando, motivo)
    e limpa a parada de teto do vídeo se o novo teto cobrir a próxima etapa. Nunca passa do
    teto da instalação.
    """
    job = session.get(Job, job_id)
    if job is None:
        raise EngineError(f"trabalho {job_id} não existe")
    try:
        novo = round(float(valor), 4)
    except (TypeError, ValueError):
        raise EngineError("teto por vídeo: use um valor em dólares, ex.: 1.50") from None
    if novo <= 0:
        raise EngineError("teto por vídeo: use um valor maior que zero, ex.: 1.50")
    instalacao = get_settings().spend_cap_usd
    if novo > instalacao + 1e-9:
        raise EngineError(
            f"o teto deste vídeo (US$ {novo:.2f}) não pode passar do teto da instalação "
            f"(US$ {instalacao:.2f}, FABRICA_SPEND_CAP_USD no .env). Aumente primeiro o da "
            "instalação."
        )
    padroes = dict(job.padroes or {})
    tetos = dict(padroes.get("tetos") or {})
    antigo = tetos.get("por_video_usd")
    tetos["por_video_usd"] = novo
    padroes["tetos"] = tetos
    padroes["alteracoes"] = [
        *(padroes.get("alteracoes") or []),
        {"campo": "teto_por_video_usd", "de": antigo, "para": novo, "por": por,
         "quando": now().isoformat(), "motivo": str(motivo or "")},
    ]  # fmt: skip
    job.padroes = padroes
    liberou = False
    if (job.parada or {}).get("tipo") == "video" and not condicao_continua(session, job):
        job.parada = None
        job.status = _final_status(job)
        liberou = True
    session.flush()
    return {"teto_por_video_usd": novo, "anterior": antigo, "liberou": liberou,
            "parada": job.parada}  # fmt: skip


def desistir_do_parado(session: Session, job_id: str) -> None:
    """"Desistir" de um trabalho parado por teto: ele vai para "falhou", sem gastar mais."""
    job = session.get(Job, job_id)
    if job is None:
        raise EngineError(f"trabalho {job_id} não existe")
    if not job.parada:
        raise EngineError("este trabalho não está parado por teto")
    tipo = job.parada.get("tipo")
    job.parada = None
    job.status = Status.FAILED
    job.error = f"você desistiu deste vídeo quando ele parou no teto ({tipo})"
    session.flush()


# ---------------------------------------------------------------- refazer


def _task_refs(value: Any) -> set[str]:
    """Chaves das etapas cujo RESULTADO aparece nestas entradas (`{"task": ..., "output": ...}`)."""
    if isinstance(value, dict):
        found = {str(value["task"])} if "task" in value and "output" in value else set()
        for item in value.values():
            found |= _task_refs(item)
        return found
    if isinstance(value, list | tuple):
        return set().union(*(_task_refs(item) for item in value)) if value else set()
    return set()


def _uses_result_of(task: Task) -> set[str]:
    """Etapas de que esta USA o resultado (entrada ou conferência).

    `depends_on` pode ter mais: uma etapa também pode só ESPERAR outra (ex.: a voz paga da
    `criar` espera a aprovação das imagens, mas lê só o roteiro). Quem só espera não é
    invalidado quando a outra é refeita: refazer uma imagem não paga a voz de novo.
    """
    used = _task_refs(task.inputs or {})
    if task.confere:
        used.add(task.confere)
    return used & set(task.depends_on)


def _downstream(tasks: list[Task], root_key: str) -> list[Task]:
    affected: set[str] = {root_key}
    changed = True
    while changed:
        changed = False
        for task in tasks:
            if task.key not in affected and affected.intersection(_uses_result_of(task)):
                affected.add(task.key)
                changed = True
    return [t for t in tasks if t.key in affected and t.key != root_key]


def redo_task(
    session: Session,
    job_id: str,
    task_key: str,
    *,
    note: str = "",
    provider: str | None = None,
    params: dict[str, Any] | None = None,
) -> list[str]:
    """Marca a tarefa para rodar de novo e invalida só as que dependem dela.

    Devolve as chaves que serão reexecutadas. As demais mantêm suas tentativas.
    """
    job = session.get(Job, job_id)
    if job is None:
        raise EngineError(f"trabalho {job_id} não existe")
    target = next((t for t in job.tasks if t.key == task_key), None)
    if target is None:
        raise EngineError(f"tarefa '{task_key}' não existe no trabalho {job_id}")
    if provider:
        catalog.choose(target.capability, provider)  # valida ANTES de mexer em qualquer coisa
        target.provider_override = provider
    if target.capability == Cap.COPY and "copy_editada" not in (params or {}):
        # Achado E4: refazer a copy com uma nota (sem texto novo do dono) volta a chamar quem
        # escreve (IA ou modelos); a edição anterior do dono não fica valendo para sempre.
        params = {**(params or {}), "copy_editada": None}
    if params:
        target.params = {**target.params, **params}
    affected = _invalidate(session, job, target, note=note)
    # Pedido de correção humano: o contador de refações automáticas volta a zero e a
    # conferência que tinha parado no portão segue sozinha na próxima aprovação.
    touched = {task_key, *affected}
    by_key = {t.key: t for t in job.tasks}
    for task in job.tasks:
        if task.confere and task.confere in touched:
            by_key[task.confere].rodadas_auto = 0
            # Portão humano planejado pela receita (juiz da `modelar`) continua; o portão
            # ligado só porque as tentativas acabaram é desligado.
            task.gate = _human_gate(task)
            task.approved = False
    session.flush()
    return [task_key, *affected]


def _invalidate(
    session: Session, job: Job, target: Task, *, note: str, keep_job_status: bool = False
) -> list[str]:
    """Marca `target` para rodar de novo e tudo o que depende dele como desatualizado."""
    target.status = Status.STALE
    target.note = note
    target.approved = False
    target.escolhida = None
    affected = _downstream(list(job.tasks), target.key)
    for task in affected:
        task.status = Status.STALE
        task.approved = False
        task.escolhida = None
    job.version += 1
    if not keep_job_status:
        job.status = Status.PENDING
    session.flush()
    return [t.key for t in affected]


def _waiting_conference(job: Job, task_key: str) -> tuple[Task, Task]:
    """A conferência parada no portão e a etapa que ela confere."""
    tasks = {t.key: t for t in job.tasks}
    conference = tasks.get(task_key)
    if conference is not None and not conference.confere:
        # Aceita também a chave da etapa conferida.
        conference = next((t for t in job.tasks if t.confere == task_key), None)
    if conference is None or conference not in waiting_approval(job):
        raise EngineError(
            f"'{task_key}' não é uma conferência parada esperando você no trabalho {job.id}"
        )
    return conference, tasks[conference.confere]


def approve_best(
    session: Session, job_id: str, task_key: str, attempt_number: int | None = None
) -> dict[str, Any]:
    """"Aprovar a melhor mesmo assim": grava a tentativa escolhida na etapa conferida e
    aprova o portão da conferência. Sem número, escolhe a de maior nota."""
    job = session.get(Job, job_id)
    if job is None:
        raise EngineError(f"trabalho {job_id} não existe")
    conference, judged = _waiting_conference(job, task_key)
    done = [a for a in judged.attempts if a.status == Status.DONE]
    if attempt_number is None:
        scored = [a for a in done if (a.veredito or {}).get("nota") is not None]
        if not scored:
            raise EngineError("nenhuma tentativa tem nota; diga qual aprovar (número)")
        chosen = max(scored, key=lambda a: (a.veredito["nota"], a.number))
    else:
        chosen = next((a for a in done if a.number == attempt_number), None)
        if chosen is None:
            numbers = ", ".join(str(a.number) for a in done) or "nenhuma"
            raise EngineError(
                f"a tentativa {attempt_number} de {judged.key} não existe ou não terminou "
                f"(prontas: {numbers})"
            )
    judged.escolhida = chosen.id
    conference.approved = True
    session.flush()
    return {"conferencia": conference.key, "etapa": judged.key, "tentativa": chosen.number}


class SemFinalistas(EngineError):
    """A etapa não guardou candidatas para escolher (409 na API)."""


_FINALISTA = "finalista_"


def finalistas(task: Task) -> list[dict[str, Any]]:
    """Candidatas que a etapa guardou (laço de qualidade da imagem: vencedora + finalistas),
    na ordem do laço: 1 = a que o juiz escolheu, 2 e 3 = as seguintes. Cada uma com o
    artefato, a nota do juiz, as medidas e se é a que vale agora. Vazio = etapa sem finalistas.
    """
    boa = task.last_good_attempt
    if boa is None:
        return []
    saidas = boa.outputs or {}
    numeros = sorted(int(k[len(_FINALISTA):]) for k in saidas
                     if k.startswith(_FINALISTA) and k[len(_FINALISTA):].isdigit())  # fmt: skip
    if not numeros or "imagem" not in saidas:
        return []
    ids = {1: saidas.get(f"{_FINALISTA}1") or saidas["imagem"]}
    ids |= {n: saidas[f"{_FINALISTA}{n}"] for n in numeros if n != 1}
    base = boa.cost_basis or {}
    nomes = list(((base.get("laco") or {}).get("finalistas")) or [])
    rodadas = {str(r.get("candidata")): r for r in base.get("rodadas") or [] if isinstance(r, dict)}
    lista = []
    for n in sorted(ids):
        info = rodadas.get(nomes[n - 1]) if n - 1 < len(nomes) else None
        juiz = (info or {}).get("juiz") or {}
        lista.append({
            "numero": n,
            "artefato_id": ids[n],
            "url": f"/api/artefatos/{ids[n]}",
            "candidata": nomes[n - 1] if n - 1 < len(nomes) else None,
            "nota_do_juiz": juiz.get("nota"),
            "aprovada_pelo_juiz": juiz.get("aprovado"),
            "motivo_do_juiz": juiz.get("motivo"),
            "medidas": (info or {}).get("medida_local"),
            "situacao": (info or {}).get("situacao"),
            "em_uso": ids[n] == saidas["imagem"],
        })  # fmt: skip
    return lista


def escolher_finalista(session: Session, job_id: str, task_key: str, numero: Any) -> dict[str, Any]:
    """O dono troca a imagem da etapa por outra finalista que o laço guardou.

    Nada é gerado de novo nem cobrado: abre uma tentativa nova (custo 0) com a finalista
    escolhida como `imagem` e registra que a troca foi do dono. As etapas que USAM o
    resultado desta (e a conferência dela) voltam a "desatualizado" e rodam de novo pelo
    caminho normal; esta etapa não roda de novo.
    """
    job = session.get(Job, job_id)
    if job is None:
        raise EngineError(f"trabalho {job_id} não existe")
    task = next((t for t in job.tasks if t.key == task_key), None)
    if task is None:
        raise EngineError(f"a etapa '{task_key}' não existe no trabalho {job_id}")
    lista = finalistas(task)
    if not lista or task.status != Status.DONE:
        raise SemFinalistas(
            f"a etapa '{task_key}' não tem finalistas para escolher: só a imagem feita com o "
            "laço de qualidade (nível Padrão ou Máximo) guarda candidatas. Para mudar o "
            "resultado, use \"pedir correção\" nesta etapa."
        )
    if isinstance(numero, bool) or not isinstance(numero, int):
        raise EngineError("diga o número da finalista (1, 2 ou 3)")
    escolhida = next((f for f in lista if f["numero"] == numero), None)
    if escolhida is None:
        opcoes = ", ".join(str(f["numero"]) for f in lista)
        raise EngineError(f"a finalista {numero} não existe nesta etapa (tem: {opcoes})")
    atual = task.last_good_attempt
    assert atual is not None
    if escolhida["em_uso"]:
        return {"etapa": task.key, "finalista": numero, "refazer": [], "mudou": False}
    saidas = dict(atual.outputs)
    saidas[f"{_FINALISTA}1"] = lista[0]["artefato_id"]
    saidas["imagem"] = escolhida["artefato_id"]
    quando = now()
    origem = atual.cost_basis or {}
    nova = Attempt(
        id=new_id("att"),
        task_id=task.id,
        number=len(task.attempts) + 1,
        job_version=job.version + 1,
        provider=atual.provider,
        model=atual.model,
        model_version=atual.model_version,
        status=Status.DONE,
        evidence=atual.evidence,
        outputs=saidas,
        cost_usd=0.0,
        cost_basis={
            "tipo": "escolha do dono",
            "o_que_e": f"o dono trocou a imagem pela finalista {numero}; nada foi gerado nem "
            f"cobrado de novo (o custo está na tentativa {atual.number})",
            "por": "dono",
            "quando": quando.isoformat(),
            "finalista_escolhida": numero,
            "tentativa_de_origem": atual.number,
            **{k: origem[k] for k in ("laco", "rodadas") if k in origem},
        },
        started_at=quando,
        finished_at=quando,
        duration_s=0.0,
    )
    task.attempts.append(nova)
    session.flush()
    task.escolhida = nova.id  # vale mais que a última (mesmo mecanismo de "aprovar a melhor")
    afetadas = _downstream(list(job.tasks), task.key)
    for outra in afetadas:
        outra.status = Status.STALE
        outra.approved = False
        outra.escolhida = None
    tocadas = {task.key, *(t.key for t in afetadas)}
    by_key = {t.key: t for t in job.tasks}
    for outra in job.tasks:
        if outra.confere and outra.confere in tocadas:
            by_key[outra.confere].rodadas_auto = 0
            outra.gate = _human_gate(outra)
            outra.approved = False
    job.version += 1
    job.status = _final_status(job)
    session.flush()
    return {"etapa": task.key, "finalista": numero, "refazer": [t.key for t in afetadas],
            "mudou": True}  # fmt: skip


def give_up(session: Session, job_id: str, task_key: str) -> str:
    """"Desistir": a etapa conferida vai para "falhou" (e o trabalho também).

    "Continuar" depois disso tenta de novo do zero, com o contador zerado.
    """
    job = session.get(Job, job_id)
    if job is None:
        raise EngineError(f"trabalho {job_id} não existe")
    conference, judged = _waiting_conference(job, task_key)
    judged.status = Status.FAILED
    judged.rodadas_auto = 0
    conference.status = Status.STALE
    conference.gate = _human_gate(conference)
    conference.approved = False
    job.status = Status.FAILED
    job.error = f"você desistiu de {judged.key} depois de {conference.max_tentativas} reprovações"
    session.flush()
    return judged.key


def retry_failed(session: Session, job_id: str) -> list[str]:
    """Recoloca na fila as tarefas que falharam (ex.: cota esgotada, provedor fora do ar)."""
    job = session.get(Job, job_id)
    if job is None:
        raise EngineError(f"trabalho {job_id} não existe")
    failed = [t for t in job.tasks if t.status == Status.FAILED]
    for task in failed:
        task.status = Status.PENDING
    session.flush()
    return [t.key for t in failed]


GATE_TEXT = "texto"  # portão de leitura obrigatória (ex.: roteiro)


def _human_gate(task: Task) -> bool:
    """A receita planejou portão humano nesta conferência (`portao_humano` nos parâmetros)."""
    return bool((task.params or {}).get("portao_humano"))


def approved_by_judge(task: Task) -> bool:
    """Conferência cuja última tentativa foi APROVADA pelo conferente (SPEC-008)."""
    last = task.last_attempt
    return bool(
        task.confere and last is not None and last.status == Status.DONE
        and (last.veredito or {}).get("aprovado") is True
    )  # fmt: skip


def _left_out_reason(task: Task) -> str | None:
    """Por que este portão NÃO entra no "aprovar todos" (None = entra)."""
    if task.confere and not approved_by_judge(task):
        return (
            "conferência parada (reprovada ou sem medida): olhe as tentativas e use \"aprovar "
            "a melhor mesmo assim\" nesta etapa"
        )
    # Trabalho criado antes de existir `gate_tipo` tem o campo vazio: o portão de um roteiro
    # é de leitura obrigatória pela capacidade, com ou sem o campo.
    if task.gate_tipo == GATE_TEXT or task.capability == Cap.SCRIPT:
        return "precisa ser lido antes de aprovar (ex.: o roteiro): aprove esta etapa sozinha"
    return None


def approve_all(session: Session, job_id: str) -> dict[str, Any]:
    """"Aprovar todos": só portões comuns de quadro/imagem que estão aguardando.

    Nunca aprova em lote conferência reprovada (exige "aprovar a melhor", por etapa) nem
    portão de leitura obrigatória (roteiro). Diz quantos aprovou e quais ficaram de fora.
    """
    job = session.get(Job, job_id)
    if job is None:
        raise EngineError(f"trabalho {job_id} não existe")
    approved: list[str] = []
    left_out: list[dict[str, str]] = []
    for task in waiting_approval(job):
        reason = _left_out_reason(task)
        if reason:
            left_out.append({"tarefa": task.key, "motivo": reason})
            continue
        task.approved = True
        approved.append(task.key)
    session.flush()
    return {"aprovadas": approved, "quantidade_aprovadas": len(approved), "de_fora": left_out}


def approve_task(session: Session, job_id: str, task_key: str | None = None) -> list[str]:
    """Aprova UM portão (pela chave) ou, sem chave, faz o "aprovar todos" (`approve_all`).

    Devolve as chaves aprovadas. Uma conferência reprovada aprovada pela chave (ação explícita
    naquela etapa) vale a tentativa de maior nota, como "aprovar a melhor".
    """
    if task_key is None:
        return approve_all(session, job_id)["aprovadas"]
    job = session.get(Job, job_id)
    if job is None:
        raise EngineError(f"trabalho {job_id} não existe")
    pending = [t for t in waiting_approval(job) if t.key == task_key]
    if not pending:
        raise EngineError(f"'{task_key}' não está aguardando aprovação no trabalho {job_id}")
    task = pending[0]
    if task.confere and not approved_by_judge(task):
        try:
            approve_best(session, job_id, task.key)
            return [task.key]
        except EngineError:
            pass
    task.approved = True
    session.flush()
    return [task.key]


# ---------------------------------------------------------------- contabilizar


@dataclass
class JobSummary:
    job_id: str
    status: str
    version: int
    tasks_total: int
    tasks_done: int
    attempts: int
    attempts_discarded: int
    compute_seconds: float
    cost_usd: float  # só custo real; simulação não entra
    cost_brl: float
    simulated_cost_usd: float  # custo de mentira das etapas simuladas (testa a conta)
    evidence: dict[str, int]
    # Rótulo de origem dos arquivos que entraram direto no trabalho (fonte, fotos do personagem,
    # referências): {rótulo: quantos}. "simulado" aqui contamina o resultado (worst_evidence).
    insumos: dict[str, int]
    outputs: dict[str, str]
    delivered: str | None  # tarefa cujo vídeo é o entregue (ex.: "final/som")
    output_seconds: float
    cost_brl_per_output_minute: float | None
    # Todos os vídeos entregues: o principal e as variações (final/loja-v2...), na ordem.
    entregues: list[str] = field(default_factory=list)

    def as_dict(self) -> dict[str, Any]:
        return self.__dict__.copy()


def summarize(session: Session, job_id: str) -> JobSummary:
    job = session.get(Job, job_id)
    if job is None:
        raise EngineError(f"trabalho {job_id} não existe")
    settings = get_settings()
    attempts = [a for t in job.tasks for a in t.attempts]
    current = {t.last_good_attempt.id for t in job.tasks if t.last_good_attempt}
    evidence: dict[str, int] = {}
    for attempt in attempts:
        if attempt.id in current:
            evidence[attempt.evidence] = evidence.get(attempt.evidence, 0) + 1
    insumos: dict[str, int] = {}
    for label in _insumos(session, list(job.tasks)).values():
        insumos[label] = insumos.get(label, 0) + 1
    outputs: dict[str, str] = {}
    output_seconds = 0.0
    for task in job.tasks:
        if task.key.startswith("final/") and task.status == Status.DONE and task.last_good_attempt:
            artifact_id = task.last_good_attempt.outputs.get("video")
            if artifact_id:
                outputs[task.key] = artifact_id
    # O vídeo entregue: o último elo de acabamento pronto; sem acabamento, o montado.
    delivered = delivered_key(outputs)
    if delivered:
        artifact = session.get(Artifact, outputs[delivered])
        assert artifact is not None
        output_seconds = float(
            artifact.meta.get("duration") or ffmpeg.probe(artifacts.local_path(artifact)).duration
        )
    # Custo de etapa simulada é fictício: fica à parte e nunca aparece como gasto.
    fake = round(sum(a.cost_usd for a in attempts if a.evidence == Evidence.SIMULATED), 6)
    cost = round(sum(a.cost_usd for a in attempts if a.evidence != Evidence.SIMULATED), 6)
    cost_brl = round(cost * settings.usd_brl, 4)
    per_minute = round(cost_brl / (output_seconds / 60), 4) if output_seconds > 0 else None
    return JobSummary(
        job_id=job.id,
        status=job.status,
        version=job.version,
        tasks_total=len(job.tasks),
        tasks_done=sum(1 for t in job.tasks if t.status == Status.DONE),
        attempts=len(attempts),
        attempts_discarded=sum(1 for a in attempts if a.id not in current),
        compute_seconds=round(sum(a.duration_s for a in attempts), 2),
        cost_usd=cost,
        cost_brl=cost_brl,
        simulated_cost_usd=fake,
        evidence=evidence,
        insumos=insumos,
        outputs=outputs,
        delivered=delivered,
        output_seconds=output_seconds,
        cost_brl_per_output_minute=per_minute,
        entregues=delivered_keys(outputs),
    )


def worst_evidence(summary: JobSummary) -> str:
    """Rótulo honesto do resultado: vale o pior rótulo entre as etapas que o compõem.

    Basta uma etapa simulada para o vídeo ser 'simulado'; basta um arquivo externo para ele
    ser 'externo', mesmo que o vídeo tenha saído de um modelo de verdade. Insumo simulado
    (ex.: rosto-mestre de teste) também deixa o vídeo 'simulado'; insumo externo ou
    generativo fica só em `insumos` (ver `_insumos`).
    """
    found = dict(summary.evidence)
    if any(_contaminates(label) and n for label, n in (summary.insumos or {}).items()):
        found[Evidence.SIMULATED] = found.get(Evidence.SIMULATED, 0) + 1
    return _worst(found)


def find_job(session: Session, job_id: str) -> Job:
    job = session.scalar(select(Job).where(Job.id == job_id))
    if job is None:
        raise EngineError(f"trabalho {job_id} não existe")
    return job
