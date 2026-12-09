"""Trava por trabalho: dois processos (painel e linha de comando) nunca rodam o mesmo trabalho.

É uma trava de arquivo do sistema operacional: some sozinha se o programa cair, então não
existe "trava velha" para limpar.
"""

from __future__ import annotations

import os
from collections.abc import Iterator
from contextlib import contextmanager

from fabrica.config import get_settings


class Busy(RuntimeError):
    """O trabalho já está rodando em outro lugar."""


@contextmanager
def job_lock(job_id: str) -> Iterator[None]:
    folder = get_settings().work_dir
    folder.mkdir(parents=True, exist_ok=True)
    handle = (folder / f"{job_id}.lock").open("a+b")
    try:
        handle.seek(0)
        if os.name == "nt":
            import msvcrt

            msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
        else:  # pragma: no cover - a máquina de desenvolvimento é Windows
            import fcntl

            fcntl.flock(handle.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError as exc:
        handle.close()
        raise Busy(f"o trabalho {job_id} já está rodando em outro lugar") from exc
    try:
        yield
    finally:
        try:
            handle.seek(0)
            if os.name == "nt":
                import msvcrt

                msvcrt.locking(handle.fileno(), msvcrt.LK_UNLCK, 1)
        except OSError:
            pass
        handle.close()
