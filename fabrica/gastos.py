"""Trava de gasto. Nenhum provedor pago roda sem um teto definido pelo dono.

O teto vem de FABRICA_SPEND_CAP_USD no .env e vale para a instalação inteira. O padrão é 0:
gasto pago desligado. Quem aplica a trava é o MOTOR, para qualquer provedor pago — um
provedor novo não consegue "esquecer" dela.

Como a conta fecha: antes de chamar, o motor grava a estimativa na tentativa ("reservado").
Deu certo: troca pelo custo calculado. Falhou depois de enviar: a reserva fica, porque o
provedor pode ter cobrado. Assim a soma erra para cima, nunca para baixo. A trava dura
continua sendo o crédito pré-pago no provedor.
"""

from __future__ import annotations

from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from fabrica.config import get_settings
from fabrica.db import Attempt, Task
from fabrica.providers.base import NotCharged


def gasto_pago_usd(session: Session, provedores_pagos: list[str]) -> float:
    """Soma do custo (cobrado ou reservado) das tentativas dos provedores pagos."""
    if not provedores_pagos:
        return 0.0
    total = session.scalar(
        select(func.coalesce(func.sum(Attempt.cost_usd), 0.0)).where(
            Attempt.provider.in_(provedores_pagos)
        )
    )
    return float(total or 0.0)


class TetoAtingido(NotCharged):
    """Um teto barrou a chamada ANTES de qualquer cobrança (SPEC-016, decisão 10).

    Não é falha de etapa: o motor não abre tentativa, a etapa continua pendente e o trabalho
    fica "parado" com o motivo. `tipo`: gasto_desligado, instalacao ou video (a SPEC-009
    acrescenta os de dia e de lote). `dados`: números para o painel (teto, gasto, próxima).
    """

    def __init__(
        self,
        mensagem: str,
        *,
        tipo: str,
        libera_em: str | None = None,
        dados: dict[str, float] | None = None,
    ) -> None:
        super().__init__(mensagem)
        self.tipo = tipo
        self.libera_em = libera_em
        self.dados = dados or {}


PARA_LIBERAR = (
    "para liberar, defina o teto em dólares no arquivo .env, por exemplo FABRICA_SPEND_CAP_USD=5"
)
GASTO_DESLIGADO = f"gasto pago desligado: {PARA_LIBERAR}"


def _teto_gravado(valor: Any) -> float | None:
    """None = não há teto. Número (inclusive 0 ou negativo) é teto: zero NUNCA vira "sem teto"
    (com teto 0 nada pago passa)."""
    if isinstance(valor, bool) or not isinstance(valor, int | float):
        return None
    return float(valor)


TETO_ZERO = (
    "está em US$ {valor:.2f}, e com teto zero nada pago roda. Use um valor maior que zero{onde}."
)


def teto_do_video(job: Any) -> float | None:
    """Teto por vídeo gravado na fotografia do trabalho (None = só o da instalação)."""
    valor = ((getattr(job, "padroes", None) or {}).get("tetos") or {}).get("por_video_usd")
    return _teto_gravado(valor)


def gasto_do_trabalho_usd(session: Session, job_id: str, provedores_pagos: list[str]) -> float:
    """Custo cobrado ou reservado das tentativas pagas deste trabalho."""
    if not provedores_pagos:
        return 0.0
    total = session.scalar(
        select(func.coalesce(func.sum(Attempt.cost_usd), 0.0))
        .join(Task, Task.id == Attempt.task_id)
        .where(Task.job_id == job_id, Attempt.provider.in_(provedores_pagos))
    )
    return float(total or 0.0)


def autorizar(
    session: Session,
    provedor: str,
    estimativa_usd: float,
    provedores_pagos: list[str],
    *,
    job: Any = None,
) -> dict[str, float]:
    """Libera a chamada paga ou explica, em português, por que não liberou.

    Ordem: gasto pago desligado (teto da instalação 0) → teto da instalação → teto por
    vídeo (fotografia do trabalho). Qualquer um deles levanta `TetoAtingido`.
    """
    teto = get_settings().spend_cap_usd
    if teto <= 0:
        raise TetoAtingido(
            f"{provedor} é pago e o gasto pago está desligado: {PARA_LIBERAR}",
            tipo="gasto_desligado",
        )
    gasto = gasto_pago_usd(session, provedores_pagos)
    if gasto + estimativa_usd > teto + 1e-9:
        raise TetoAtingido(
            f"{provedor} custaria cerca de US$ {estimativa_usd:.2f}, mas o teto é "
            f"US$ {teto:.2f} e já foram gastos US$ {gasto:.2f}. Aumente FABRICA_SPEND_CAP_USD "
            "no .env se quiser continuar.",
            tipo="instalacao",
            dados={"teto_usd": teto, "gasto_usd": round(gasto, 4),
                   "proxima_usd": round(estimativa_usd, 4)},  # fmt: skip
        )
    guard = {"teto_usd": teto, "gasto_antes_usd": round(gasto, 4)}
    teto_video = teto_do_video(job) if job is not None else None
    if teto_video is not None:
        do_video = gasto_do_trabalho_usd(session, job.id, provedores_pagos)
        if teto_video <= 0:
            raise TetoAtingido(
                "o teto por vídeo deste trabalho "
                + TETO_ZERO.format(valor=teto_video, onde=" (botão de aumentar o teto do vídeo)"),
                tipo="video",
                dados={"teto_usd": teto_video, "gasto_usd": round(do_video, 4),
                       "proxima_usd": round(estimativa_usd, 4)},  # fmt: skip
            )
        if do_video + estimativa_usd > teto_video + 1e-9:
            raise TetoAtingido(
                f"este vídeo chegou ao teto de US$ {teto_video:.2f}. Já gastou "
                f"US$ {do_video:.2f}; a próxima etapa ({provedor}) custa cerca de "
                f"US$ {estimativa_usd:.2f}. Aumente o teto deste vídeo ou desista dele.",
                tipo="video",
                dados={"teto_usd": teto_video, "gasto_usd": round(do_video, 4),
                       "proxima_usd": round(estimativa_usd, 4)},  # fmt: skip
            )
        guard |= {"teto_video_usd": teto_video, "gasto_video_antes_usd": round(do_video, 4)}
    if job is not None:
        guard |= _autorizar_lote_e_dia(session, provedor, estimativa_usd, provedores_pagos, job)
    return guard


# ---------------------------------------------------------------- lote e dia (SPEC-020)
#
# Lote: o trabalho criado por um lote de produção leva `params.lote_producao`; o teto e o
# estado (pausado) vêm da tabela do lote, que é a única fonte da verdade (aumentar o teto vale
# na hora para todos os vídeos do lote). Dia: `tetos.por_dia_usd` da fotografia do trabalho
# (padrão do projeto, SPEC-016), contando o gasto pago do projeto desde 00:00 no fuso.

FUSO = "America/Sao_Paulo"


def agora():  # trocado nos testes para controlar o relógio
    from fabrica.db import now

    return now()


def _fuso():
    from datetime import timedelta, timezone

    try:
        from zoneinfo import ZoneInfo

        return ZoneInfo(FUSO)
    except Exception:  # noqa: BLE001 - sem base de fusos: Brasília não tem horário de verão
        return timezone(timedelta(hours=-3))


def _inicio_e_fim_do_dia():
    from datetime import UTC, timedelta

    local = agora().astimezone(_fuso())
    inicio = local.replace(hour=0, minute=0, second=0, microsecond=0)
    return inicio.astimezone(UTC), (inicio + timedelta(days=1)).astimezone(UTC)


def _lote_do_trabalho(job: Any) -> str | None:
    lote = (getattr(job, "params", None) or {}).get("lote_producao")
    return str(lote) if lote else None


def _estado_e_teto_do_lote(session: Session, lote_id: str) -> tuple[str | None, float | None]:
    from fabrica.campanhas import LoteProducao

    lote = session.get(LoteProducao, lote_id)
    if lote is None:
        return None, None
    return lote.estado, lote.teto_usd


def gasto_do_lote_usd(session: Session, lote_id: str, provedores_pagos: list[str]) -> float:
    """Custo cobrado ou reservado das tentativas pagas de todos os vídeos do lote."""
    from fabrica.db import Job

    if not provedores_pagos:
        return 0.0
    total = session.scalar(
        select(func.coalesce(func.sum(Attempt.cost_usd), 0.0))
        .join(Task, Task.id == Attempt.task_id)
        .join(Job, Job.id == Task.job_id)
        .where(func.json_extract(Job.params, "$.lote_producao") == lote_id,
               Attempt.provider.in_(provedores_pagos))
    )  # fmt: skip
    return float(total or 0.0)


def teto_do_dia(job: Any) -> float | None:
    valor = ((getattr(job, "padroes", None) or {}).get("tetos") or {}).get("por_dia_usd")
    return _teto_gravado(valor)


def gasto_do_dia_do_projeto_usd(
    session: Session, project_id: str, provedores_pagos: list[str]
) -> float:
    """Gasto pago do projeto desde 00:00 de hoje (fuso de Brasília), pelo início da tentativa:
    uma reserva aberta às 23:59 conta no dia em que começou."""
    from datetime import UTC

    from fabrica.db import Job

    if not provedores_pagos:
        return 0.0
    inicio, fim = _inicio_e_fim_do_dia()
    linhas = session.execute(
        select(Attempt.started_at, Attempt.cost_usd)
        .join(Task, Task.id == Attempt.task_id)
        .join(Job, Job.id == Task.job_id)
        .where(Job.project_id == project_id, Attempt.provider.in_(provedores_pagos))
    ).all()
    total = 0.0
    for quando, custo in linhas:
        if quando is None:
            continue
        quando = quando if quando.tzinfo else quando.replace(tzinfo=UTC)
        if inicio <= quando < fim:
            total += float(custo or 0.0)
    return total


def _barrado(
    session: Session, job: Any, tipo: str, estimativa_usd: float, provedores_pagos: list[str]
) -> TetoAtingido | None:
    """O motivo de barrar `tipo` agora (None = não barra). Mesma conta na hora de chamar e
    na hora de conferir se a parada ainda vale (`ainda_barrado`)."""
    lote_id = _lote_do_trabalho(job)
    if tipo in ("pausa", "lote") and lote_id:
        estado, teto = _estado_e_teto_do_lote(session, lote_id)
        if tipo == "pausa" and estado == "pausado":
            return TetoAtingido("o lote está pausado: retome o lote para este vídeo continuar",
                                tipo="pausa", dados={"lote_id": lote_id})  # fmt: skip
        if tipo == "lote" and teto is not None:
            do_lote = gasto_do_lote_usd(session, lote_id, provedores_pagos)
            if do_lote + estimativa_usd > teto + 1e-9:
                return TetoAtingido(
                    f"o lote parou porque chegou ao teto de US$ {teto:.2f} (já gastou "
                    f"US$ {do_lote:.2f}; a próxima etapa custa cerca de US$ "
                    f"{estimativa_usd:.2f}). Aumente o teto do lote ou desista dos vídeos que "
                    "faltam.",
                    tipo="lote",
                    dados={"lote_id": lote_id, "teto_usd": teto, "gasto_usd": round(do_lote, 4),
                           "proxima_usd": round(estimativa_usd, 4)},
                )  # fmt: skip
    if tipo == "dia_projeto":
        teto_dia = teto_do_dia(job)
        if teto_dia is not None:
            hoje = gasto_do_dia_do_projeto_usd(session, job.project_id, provedores_pagos)
            if teto_dia <= 0:
                return TetoAtingido(
                    "o teto por dia do projeto "
                    + TETO_ZERO.format(valor=teto_dia, onde=" nos padrões do projeto"),
                    tipo="dia_projeto",
                    dados={"teto_usd": teto_dia, "gasto_usd": round(hoje, 4),
                           "proxima_usd": round(estimativa_usd, 4)},
                )  # fmt: skip
            if hoje + estimativa_usd > teto_dia + 1e-9:
                _, amanha = _inicio_e_fim_do_dia()
                return TetoAtingido(
                    f"o projeto chegou ao teto do dia de US$ {teto_dia:.2f} (hoje já gastou "
                    f"US$ {hoje:.2f}). O vídeo continua sozinho amanhã, ou aumente o teto por "
                    "dia nos padrões do projeto.",
                    tipo="dia_projeto",
                    libera_em=amanha.isoformat(),
                    dados={"teto_usd": teto_dia, "gasto_usd": round(hoje, 4),
                           "proxima_usd": round(estimativa_usd, 4)},
                )  # fmt: skip
    return None


def _autorizar_lote_e_dia(
    session: Session, provedor: str, estimativa_usd: float, provedores_pagos: list[str], job: Any
) -> dict[str, float]:
    for tipo in ("pausa", "lote", "dia_projeto"):
        motivo = _barrado(session, job, tipo, estimativa_usd, provedores_pagos)
        if motivo is not None:
            raise motivo
    return {}


def ainda_barrado(
    session: Session, job: Any, tipo: str, estimativa_usd: float, provedores_pagos: list[str]
) -> bool:
    """A parada `tipo` (pausa, lote, dia_projeto) ainda vale? Sem abrir tentativa."""
    return _barrado(session, job, tipo, estimativa_usd, provedores_pagos) is not None
