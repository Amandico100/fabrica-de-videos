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

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from fabrica.config import get_settings
from fabrica.db import Attempt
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


def autorizar(
    session: Session, provedor: str, estimativa_usd: float, provedores_pagos: list[str]
) -> dict[str, float]:
    """Libera a chamada paga ou explica, em português, por que não liberou."""
    teto = get_settings().spend_cap_usd
    if teto <= 0:
        raise NotCharged(
            f"{provedor} é pago e o gasto pago está desligado. Para liberar, defina o teto em "
            "dólares no arquivo .env, por exemplo: FABRICA_SPEND_CAP_USD=5"
        )
    gasto = gasto_pago_usd(session, provedores_pagos)
    if gasto + estimativa_usd > teto + 1e-9:
        raise NotCharged(
            f"{provedor} custaria cerca de US$ {estimativa_usd:.2f}, mas o teto é "
            f"US$ {teto:.2f} e já foram gastos US$ {gasto:.2f}. Aumente FABRICA_SPEND_CAP_USD "
            "no .env se quiser continuar."
        )
    return {"teto_usd": teto, "gasto_antes_usd": round(gasto, 4)}
