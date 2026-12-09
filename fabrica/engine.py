"""Motor de execução: planeja, roda, refaz e contabiliza trabalhos.

Regras que este arquivo garante:
1. Uma tarefa só roda quando tudo de que ela depende está concluído.
2. Toda execução vira uma Tentativa com tempo, custo e classe de evidência.
3. Refazer uma tarefa invalida só o que vem DEPOIS dela; o resto fica intocado.
4. Se uma tarefa falha, as independentes continuam; as dependentes esperam.
"""

from __future__ import annotations

import shutil
import time
import traceback
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from fabrica import artifacts, catalog
from fabrica.config import get_settings
from fabrica.db import (
    Artifact,
    Attempt,
    Evidence,
    Job,
    Source,
    Status,
    Task,
    now,
    session_scope,
)
from fabrica.media import ffmpeg
from fabrica.providers import get_provider
from fabrica.providers.base import ProviderError, RunContext
from fabrica.recipes import get_recipe

EventFn = Callable[[str, dict[str, Any]], None]


class EngineError(RuntimeError):
    pass


# ---------------------------------------------------------------- planejar


def create_job(
    session: Session,
    *,
    project_id: str,
    source_id: str,
    recipe_id: str,
    params: dict[str, Any] | None = None,
    mode: str = "normal",
    provider_overrides: dict[str, str] | None = None,
) -> Job:
    """Cria o trabalho e seu plano de tarefas. `provider_overrides`: capacidade -> provedor."""
    source = session.get(Source, source_id)
    if source is None:
        raise EngineError(f"fonte {source_id} não existe")
    if not source.shots:
        raise EngineError("a fonte ainda não foi analisada (sem tomadas)")
    recipe = get_recipe(recipe_id)
    job = Job(
        project_id=project_id,
        source_id=source_id,
        recipe=recipe_id,
        params=params or {},
        mode=mode,
    )
    session.add(job)
    session.flush()

    specs = recipe.plan(job, source, list(source.shots))
    keys = [s.key for s in specs]
    if len(keys) != len(set(keys)):
        raise EngineError("a receita gerou chaves de tarefa repetidas")
    known = set(keys)
    overrides = provider_overrides or {}
    for order, spec in enumerate(specs):
        missing = [d for d in spec.depends_on if d not in known]
        if missing:
            raise EngineError(f"{spec.key} depende de tarefas inexistentes: {missing}")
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
                provider_override=overrides.get(spec.capability),
            )
        )
    session.flush()
    return job


# ---------------------------------------------------------------- executar


def _resolve_ref(session: Session, tasks: dict[str, Task], ref: dict[str, str]) -> Path:
    if "artifact" in ref:
        artifact = session.get(Artifact, ref["artifact"])
        if artifact is None:
            raise EngineError(f"artefato {ref['artifact']} não existe")
        return artifacts.local_path(artifact)
    upstream = tasks[ref["task"]]
    attempt = upstream.last_good_attempt
    if attempt is None:
        raise EngineError(f"{upstream.key} ainda não tem resultado")
    artifact_id = attempt.outputs.get(ref.get("output", "video"))
    artifact = session.get(Artifact, artifact_id) if artifact_id else None
    if artifact is None:
        raise EngineError(f"{upstream.key} não produziu a saída '{ref.get('output')}'")
    return artifacts.local_path(artifact)


def _resolve_inputs(
    session: Session, tasks: dict[str, Task], inputs: dict[str, Any]
) -> dict[str, Path | list[Path]]:
    resolved: dict[str, Path | list[Path]] = {}
    for name, value in inputs.items():
        if isinstance(value, list):
            resolved[name] = [_resolve_ref(session, tasks, item) for item in value]
        else:
            resolved[name] = _resolve_ref(session, tasks, value)
    return resolved


def _runnable(task: Task, tasks: dict[str, Task]) -> bool:
    if task.status not in (Status.PENDING, Status.STALE):
        return False
    return all(_released(tasks[dep]) for dep in task.depends_on)


def _released(task: Task) -> bool:
    """Concluída e, se for portão, já aprovada por um humano."""
    return task.status == Status.DONE and (task.approved or not task.gate)


def waiting_approval(job: Job) -> list[Task]:
    return [t for t in job.tasks if t.gate and t.status == Status.DONE and not t.approved]


def _run_task(job_id: str, task_id: str, emit: EventFn) -> bool:
    """Executa uma tentativa da tarefa. Devolve True se concluiu."""
    settings = get_settings()
    with session_scope() as session:
        task = session.get(Task, task_id)
        job = session.get(Job, job_id)
        assert task is not None and job is not None
        tasks = {t.key: t for t in job.tasks}
        task_key = task.key
        number = len(task.attempts) + 1
        try:
            entry = catalog.choose(task.capability, task.provider_override)
            provider = get_provider(entry.provider)
            inputs = _resolve_inputs(session, tasks, task.inputs)
        except (catalog.CatalogError, ProviderError, EngineError) as exc:
            # Não dá nem para começar (sem campeão, provedor ausente, entrada faltando):
            # fica registrado como tentativa falha, com o motivo legível.
            session.add(
                Attempt(
                    task_id=task.id,
                    number=number,
                    job_version=job.version,
                    provider=task.provider_override or "-",
                    status=Status.FAILED,
                    error=str(exc),
                    finished_at=now(),
                )
            )
            task.status = Status.FAILED
            emit("tarefa_falhou", {"tarefa": task_key, "erro": str(exc)})
            return False
        attempt = Attempt(
            task_id=task.id,
            number=number,
            job_version=job.version,
            provider=entry.provider,
            model=entry.id,
        )
        session.add(attempt)
        task.status = Status.RUNNING
        session.flush()
        attempt_id = attempt.id
        workdir = settings.work_dir / job.id / task.key.replace("/", "_") / f"{number:02d}"
        if workdir.exists():
            shutil.rmtree(workdir)
        workdir.mkdir(parents=True)
        ctx = RunContext(
            capability=task.capability,
            params=dict(task.params),
            inputs=inputs,
            workdir=workdir,
            note=task.note,
            entry=dict(entry.raw),
        )
    emit("tarefa_iniciou", {"tarefa": task_key, "provedor": entry.provider})

    started = time.monotonic()
    error = ""
    result = None
    try:
        result = provider.run(ctx)
    except Exception as exc:  # noqa: BLE001 - qualquer falha de provedor vira tentativa falha
        error = f"{type(exc).__name__}: {exc}\n{traceback.format_exc(limit=4)}"
    elapsed = time.monotonic() - started

    with session_scope() as session:
        attempt = session.get(Attempt, attempt_id)
        task = session.get(Task, task_id)
        assert attempt is not None and task is not None
        attempt.finished_at = now()
        attempt.duration_s = round(elapsed, 3)
        if result is None:
            attempt.status = Status.FAILED
            attempt.error = error
            task.status = Status.FAILED
            emit("tarefa_falhou", {"tarefa": task_key, "erro": error.splitlines()[0]})
            return False
        outputs: dict[str, str] = {}
        for name, path in result.outputs.items():
            meta: dict[str, Any] = {"job": job_id, "tarefa": task_key, "saida": name}
            if artifacts.kind_of(path) == "video":
                info = ffmpeg.probe(path)
                meta |= {"duration": info.duration, "width": info.width, "height": info.height}
            stored = artifacts.put_file(session, path, meta=meta, move=True)
            outputs[name] = stored.id
        attempt.outputs = outputs
        attempt.evidence = result.evidence
        attempt.model = result.model or attempt.model
        attempt.model_version = result.model_version
        attempt.cost_usd = result.cost_usd
        attempt.cost_basis = result.cost_basis
        attempt.status = Status.DONE
        task.status = Status.DONE
    shutil.rmtree(workdir, ignore_errors=True)
    emit(
        "tarefa_concluiu",
        {"tarefa": task_key, "segundos": round(elapsed, 2), "custo_usd": result.cost_usd},
    )
    return True


def run_job(job_id: str, on_event: EventFn | None = None) -> str:
    """Roda tudo o que está pendente/desatualizado no trabalho. Devolve o estado final."""
    emit = on_event or (lambda _name, _data: None)
    with session_scope() as session:
        job = session.get(Job, job_id)
        if job is None:
            raise EngineError(f"trabalho {job_id} não existe")
        job.status = Status.RUNNING

    while True:
        with session_scope() as session:
            job = session.get(Job, job_id)
            assert job is not None
            tasks = {t.key: t for t in job.tasks}
            ready = [t.id for t in job.tasks if _runnable(t, tasks)]
        if not ready:
            break
        _run_task(job_id, ready[0], emit)

    with session_scope() as session:
        job = session.get(Job, job_id)
        assert job is not None
        statuses = {t.status for t in job.tasks}
        if statuses == {Status.DONE}:
            job.status = Status.DONE
            job.finished_at = now()
        elif Status.FAILED in statuses:
            job.status = Status.FAILED
        elif waiting_approval(job):
            job.status = Status.WAITING
        else:
            job.status = Status.PENDING
        final = job.status
    emit("trabalho_terminou", {"trabalho": job_id, "estado": final})
    return final


# ---------------------------------------------------------------- refazer


def _downstream(tasks: list[Task], root_key: str) -> list[Task]:
    affected: set[str] = {root_key}
    changed = True
    while changed:
        changed = False
        for task in tasks:
            if task.key not in affected and affected.intersection(task.depends_on):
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
    target.status = Status.STALE
    target.note = note
    target.approved = False
    if provider:
        catalog.choose(target.capability, provider)  # valida antes de gravar
        target.provider_override = provider
    if params:
        target.params = {**target.params, **params}
    affected = _downstream(list(job.tasks), task_key)
    for task in affected:
        task.status = Status.STALE
        task.approved = False
    job.version += 1
    job.status = Status.PENDING
    session.flush()
    return [task_key, *[t.key for t in affected]]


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


def approve_task(session: Session, job_id: str, task_key: str | None = None) -> list[str]:
    """Aprova um portão (ou todos os que estão aguardando). Devolve as chaves aprovadas."""
    job = session.get(Job, job_id)
    if job is None:
        raise EngineError(f"trabalho {job_id} não existe")
    pending = waiting_approval(job)
    if task_key is not None:
        pending = [t for t in pending if t.key == task_key]
        if not pending:
            raise EngineError(f"'{task_key}' não está aguardando aprovação no trabalho {job_id}")
    for task in pending:
        task.approved = True
    session.flush()
    return [t.key for t in pending]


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
    cost_usd: float
    cost_brl: float
    evidence: dict[str, int]
    outputs: dict[str, str]
    output_seconds: float
    cost_brl_per_output_minute: float | None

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
    outputs: dict[str, str] = {}
    output_seconds = 0.0
    for task in job.tasks:
        if task.key.startswith("final/") and task.status == Status.DONE and task.last_good_attempt:
            artifact_id = task.last_good_attempt.outputs.get("video")
            if artifact_id:
                outputs[task.key] = artifact_id
                if task.key == "final/montar":
                    artifact = session.get(Artifact, artifact_id)
                    assert artifact is not None
                    output_seconds = float(
                        artifact.meta.get("duration")
                        or ffmpeg.probe(artifacts.local_path(artifact)).duration
                    )
    cost = round(sum(a.cost_usd for a in attempts), 6)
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
        evidence=evidence,
        outputs=outputs,
        output_seconds=output_seconds,
        cost_brl_per_output_minute=per_minute,
    )


def worst_evidence(summary: JobSummary) -> str:
    """Rótulo honesto do resultado: basta uma etapa simulada para o vídeo ser 'simulado'."""
    if summary.evidence.get(Evidence.SIMULATED):
        return Evidence.SIMULATED
    if summary.evidence.get(Evidence.GENERATIVE):
        return Evidence.GENERATIVE
    if summary.evidence.get(Evidence.EXTERNAL):
        return Evidence.EXTERNAL
    return Evidence.DETERMINISTIC


def find_job(session: Session, job_id: str) -> Job:
    job = session.scalar(select(Job).where(Job.id == job_id))
    if job is None:
        raise EngineError(f"trabalho {job_id} não existe")
    return job
