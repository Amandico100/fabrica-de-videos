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
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from fabrica import artifacts, catalog, gastos, locks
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
from fabrica.providers.base import NotCharged, ProviderError, RunContext
from fabrica.recipes import delivered_key, get_recipe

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


def _resolve_ref(session: Session, tasks: dict[str, Task], ref: dict[str, str]) -> Artifact:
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
        found = [
            _resolve_ref(session, tasks, item)
            for item in (value if isinstance(value, list) else [value])
        ]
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


def _upstream_evidence(tasks: dict[str, Task], task: Task) -> str:
    """Pior rótulo entre todas as etapas que alimentam esta (direta ou indiretamente)."""
    found: set[str] = set()
    seen: set[str] = set()
    stack = list(task.depends_on)
    while stack:
        key = stack.pop()
        if key in seen:
            continue
        seen.add(key)
        upstream = tasks[key]
        if upstream.last_good_attempt is not None:
            found.add(upstream.last_good_attempt.evidence)
        stack.extend(upstream.depends_on)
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
        third_party = job.source is not None and job.source.rights == Rights.REFERENCE
        if third_party and getattr(provider, "externo", False):
            # Vídeo de terceiros é régua local: não sai desta máquina para serviço nenhum.
            raise EngineError(
                f"{entry.provider} envia o vídeo para um serviço de fora, e esta fonte está "
                'marcada como "referência" (vídeo de terceiros, só para estudo). Use uma '
                "fonte própria, licenciada ou sintética, ou um modelo que rode nesta máquina."
            )
        inputs, input_ids = _resolve_inputs(session, tasks, task.inputs)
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
        ctx = RunContext(
            capability=task.capability,
            params=dict(task.params),
            inputs=inputs,
            workdir=workdir,
            note=task.note,
            entry=dict(entry.raw),
            upstream_evidence=_upstream_evidence(tasks, task),
        )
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
            guard = gastos.autorizar(session, entry.provider, estimate, metered_ids())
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
    attempt_id: str, task_id: str, error: str, elapsed: float, *, charged: bool = True
) -> None:
    """Fecha a tentativa como falha. Em provedor pago, a reserva de custo só é zerada quando
    a falha aconteceu com certeza antes da cobrança (`charged=False`)."""
    with session_scope() as session:
        attempt = session.get(Attempt, attempt_id)
        task = session.get(Task, task_id)
        assert attempt is not None and task is not None
        attempt.status = Status.FAILED
        attempt.error = get_settings().scrub(error)
        attempt.finished_at = now()
        attempt.duration_s = round(elapsed, 3)
        if attempt.cost_usd:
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
        for name, path in result.outputs.items():
            meta: dict[str, Any] = {"job": job_id, "tarefa": prepared.task_key, "saida": name}
            if artifacts.kind_of(path) == "video":
                info = ffmpeg.probe(path)
                meta |= {"duration": info.duration, "width": info.width, "height": info.height}
            outputs[name] = artifacts.put_file(session, path, meta=meta, move=True).id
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
        if prepared.metered and (result.cost_usd or 0.0) < attempt.cost_usd:
            # Provedor pago que informou menos que a reserva (ou nada): fica a reserva.
            # A conta do teto erra para cima, nunca para baixo; o valor exato é o da fatura.
            attempt.cost_basis = {
                **attempt.cost_basis,
                **result.cost_basis,
                "custo_informado_usd": result.cost_usd,
                "aviso": "o provedor informou menos que a estimativa; mantida a estimativa",
            }
        else:
            attempt.cost_usd = result.cost_usd
            attempt.cost_basis = result.cost_basis
        attempt.status = Status.DONE
        # Se alguém pediu correção enquanto esta etapa rodava, ela continua "desatualizada".
        if task.status == Status.RUNNING:
            task.status = Status.DONE


def _run_task(job_id: str, task_id: str, emit: EventFn) -> bool:
    """Executa uma tentativa da tarefa. Devolve True se concluiu.

    Nenhum caminho deixa a tarefa presa em "rodando": toda falha, antes, durante ou depois
    do provedor, vira tentativa falha com o motivo escrito.
    """
    try:
        prepared = _prepare(job_id, task_id)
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
        _fail_attempt(
            prepared.attempt_id,
            task_id,
            error,
            time.monotonic() - started,
            charged=not isinstance(exc, NotCharged),
        )
        emit("tarefa_falhou", {"tarefa": prepared.task_key, "erro": error.splitlines()[0]})
        return False
    except BaseException:  # Ctrl+C ou encerramento: registra e deixa o programa parar
        _fail_attempt(prepared.attempt_id, task_id, INTERRUPTED, time.monotonic() - started)
        raise
    elapsed = time.monotonic() - started

    try:
        _store_result(job_id, task_id, prepared, result, elapsed)
    except Exception as exc:  # noqa: BLE001 - arquivo corrompido, disco cheio, banco ocupado
        error = f"o provedor terminou, mas não consegui guardar o resultado: {exc!r}"
        _fail_attempt(prepared.attempt_id, task_id, error, elapsed)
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
            job.status = Status.RUNNING
            job.error = ""

        try:
            while True:
                with session_scope() as session:
                    job = session.get(Job, job_id)
                    assert job is not None
                    tasks = {t.key: t for t in job.tasks}
                    ready = [t.id for t in job.tasks if _runnable(t, tasks)]
                if not ready:
                    break
                _run_task(job_id, ready[0], emit)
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
    if provider:
        catalog.choose(target.capability, provider)  # valida ANTES de mexer em qualquer coisa
        target.provider_override = provider
    target.status = Status.STALE
    target.note = note
    target.approved = False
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
    cost_usd: float  # só custo real; simulação não entra
    cost_brl: float
    simulated_cost_usd: float  # custo de mentira das etapas simuladas (testa a conta)
    evidence: dict[str, int]
    outputs: dict[str, str]
    delivered: str | None  # tarefa cujo vídeo é o entregue (ex.: "final/som")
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
        outputs=outputs,
        delivered=delivered,
        output_seconds=output_seconds,
        cost_brl_per_output_minute=per_minute,
    )


def worst_evidence(summary: JobSummary) -> str:
    """Rótulo honesto do resultado: vale o pior rótulo entre as etapas que o compõem.

    Basta uma etapa simulada para o vídeo ser 'simulado'; basta um arquivo externo para ele
    ser 'externo', mesmo que o vídeo tenha saído de um modelo de verdade.
    """
    return _worst(summary.evidence)


def find_job(session: Session, job_id: str) -> Job:
    job = session.scalar(select(Job).where(Job.id == job_id))
    if job is None:
        raise EngineError(f"trabalho {job_id} não existe")
    return job
