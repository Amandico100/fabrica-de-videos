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


def teto_do_video(job: Any) -> float | None:
    """Teto por vídeo gravado na fotografia do trabalho (None = só o da instalação)."""
    valor = ((getattr(job, "padroes", None) or {}).get("tetos") or {}).get("por_video_usd")
    return float(valor) if isinstance(valor, int | float) and valor > 0 else None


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
    return guard
