"""Trava por trabalho: dois processos (painel e linha de comando) nunca rodam o mesmo trabalho.

É uma trava de arquivo do sistema operacional: some sozinha se o programa cair, então não
existe "trava velha" para limpar.
"""

from __future__ import annotations

import os
import time
from collections.abc import Iterator
from contextlib import contextmanager

from fabrica.config import get_settings


class Busy(RuntimeError):
    """O trabalho já está rodando em outro lugar."""


def _try_lock(handle) -> None:
    """Tenta pegar a trava sem esperar. Levanta OSError se outro já a tem."""
    handle.seek(0)
    if os.name == "nt":
        import msvcrt

        msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
    else:  # pragma: no cover - a máquina de desenvolvimento é Windows
        import fcntl

        fcntl.flock(handle.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)


def _unlock(handle) -> None:
    try:
        handle.seek(0)
        if os.name == "nt":
            import msvcrt

            msvcrt.locking(handle.fileno(), msvcrt.LK_UNLCK, 1)
    except OSError:
        pass
    handle.close()


@contextmanager
def job_lock(job_id: str) -> Iterator[None]:
    folder = get_settings().work_dir
    folder.mkdir(parents=True, exist_ok=True)
    handle = (folder / f"{job_id}.lock").open("a+b")
    try:
        _try_lock(handle)
    except OSError as exc:
        handle.close()
        raise Busy(f"o trabalho {job_id} já está rodando em outro lugar") from exc
    try:
        yield
    finally:
        _unlock(handle)


@contextmanager
def spend_lock(wait_s: float = 30.0) -> Iterator[None]:
    """Uma só conferência de teto por vez, na instalação inteira.

    Conferir o gasto e gravar a reserva precisam acontecer juntos: sem isto, dois processos
    leriam a mesma soma e passariam os dois, estourando o teto. Diferente da trava de
    trabalho, esta espera a vez (dura milissegundos).
    """
    folder = get_settings().work_dir
    folder.mkdir(parents=True, exist_ok=True)
    handle = (folder / "gasto.lock").open("a+b")
    deadline = time.monotonic() + wait_s
    while True:
        try:
            _try_lock(handle)
            break
        except OSError as exc:
            if time.monotonic() >= deadline:
                handle.close()
                raise Busy(
                    "outro processo está conferindo o teto de gasto há tempo demais; "
                    "tente de novo em instantes"
                ) from exc
            time.sleep(0.05)
    try:
        yield
    finally:
        _unlock(handle)
