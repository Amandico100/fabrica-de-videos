"""Varredura automática enquanto o servidor (`fabrica servir`) estiver ligado.

DESLIGADA por padrão. Para ligar, escreva no .env (horários no relógio desta máquina):

    FABRICA_INTELIGENCIA_HORARIOS=07:00,19:00

Uma ou duas vezes por dia é o ritmo educado (no máximo 4 horários são aceitos). Se o
computador estava desligado no horário, a varredura roda quando o servidor ligar de novo
(se a última foi antes do horário e há mais de 5 horas). Nada é instalado no Windows:
para rodar com o servidor desligado, agende o comando `fabrica inteligencia varrer`
por conta própria.
"""

from __future__ import annotations

import logging
import os
import re
import threading
from datetime import UTC, datetime, timedelta

from fabrica.config import Settings

log = logging.getLogger("fabrica.inteligencia")

VARIAVEL = "FABRICA_INTELIGENCIA_HORARIOS"
MAX_HORARIOS = 4
INTERVALO_MINIMO = timedelta(hours=10)
CONFERE_A_CADA_S = 300

_parar = threading.Event()
_fio: threading.Thread | None = None


def horarios_configurados() -> list[tuple[int, int]]:
    bruto = os.environ.get(VARIAVEL)
    if bruto is None:
        arquivo = Settings.model_config.get("env_file")
        if arquivo:
            try:
                from dotenv import dotenv_values

                bruto = dotenv_values(arquivo).get(VARIAVEL)
            except Exception:  # noqa: BLE001 - .env ilegível = desligado
                bruto = None
    return ler_horarios(bruto or "")


def ler_horarios(texto: str) -> list[tuple[int, int]]:
    horarios = []
    for parte in re.split(r"[,; ]+", texto.strip()):
        m = re.fullmatch(r"(\d{1,2}):(\d{2})", parte)
        if m and int(m.group(1)) < 24 and int(m.group(2)) < 60:
            horarios.append((int(m.group(1)), int(m.group(2))))
    return sorted(set(horarios))[:MAX_HORARIOS]


def ultimo_horario_devido(horarios: list[tuple[int, int]], agora: datetime) -> datetime | None:
    """O horário marcado mais recente que já passou (hoje ou ontem), no relógio local."""
    if not horarios:
        return None
    candidatos = []
    for dias in (0, 1):
        base = (agora - timedelta(days=dias)).replace(second=0, microsecond=0)
        for h, m in horarios:
            quando = base.replace(hour=h, minute=m)
            if quando <= agora:
                candidatos.append(quando)
    return max(candidatos) if candidatos else None


def deve_rodar(horarios: list[tuple[int, int]], agora: datetime,
               ultima: datetime | None) -> bool:  # fmt: skip
    devido = ultimo_horario_devido(horarios, agora)
    if devido is None:
        return False
    if ultima is None:
        return True
    ultima_local = (
        ultima.astimezone(agora.tzinfo)
        if ultima.tzinfo
        else ultima.replace(tzinfo=UTC).astimezone(agora.tzinfo)
    )
    return ultima_local < devido and agora - ultima_local >= INTERVALO_MINIMO / 2


def _ultima_varredura() -> datetime | None:
    from sqlalchemy import select

    from fabrica.db import session_scope
    from fabrica.inteligencia.modelos import Varredura

    with session_scope() as session:
        v = session.scalar(select(Varredura.iniciada_em).order_by(Varredura.iniciada_em.desc())
                           .limit(1))  # fmt: skip
        return v


def _laco(horarios: list[tuple[int, int]]) -> None:
    from fabrica.inteligencia import varredura

    while not _parar.is_set():
        try:
            agora = datetime.now().astimezone()
            if not varredura.rodando() and deve_rodar(horarios, agora, _ultima_varredura()):
                log.info("varredura agendada começando")
                varredura.varrer(origem="agendada")
        except Exception:  # noqa: BLE001 - o agendador nunca derruba o servidor
            log.exception("varredura agendada falhou")
        _parar.wait(CONFERE_A_CADA_S)


def ligar() -> str:
    """Liga o agendador se houver horários no .env. Devolve uma frase de situação."""
    global _fio
    horarios = horarios_configurados()
    if not horarios:
        return f"varredura automática desligada (defina {VARIAVEL} no .env para ligar)"
    if _fio is not None and _fio.is_alive():
        return "varredura automática já ligada"
    _parar.clear()
    _fio = threading.Thread(target=_laco, args=(horarios,), daemon=True,
                            name="inteligencia-agendador")  # fmt: skip
    _fio.start()
    texto = ", ".join(f"{h:02d}:{m:02d}" for h, m in horarios)
    return f"varredura automática ligada: {texto}"


def desligar() -> None:
    _parar.set()


def situacao() -> dict[str, object]:
    horarios = horarios_configurados()
    return {
        "ligada": bool(_fio is not None and _fio.is_alive()),
        "horarios": [f"{h:02d}:{m:02d}" for h, m in horarios],
        "como_ligar": f"escreva {VARIAVEL}=07:00,19:00 no .env e reinicie `fabrica servir`",
    }
