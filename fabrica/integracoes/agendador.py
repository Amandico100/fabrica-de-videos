"""Sincronização periódica dentro do painel. DESLIGADA por padrão.

Dois jeitos de ter números atualizados sem clicar:
1. Agendar fora, no sistema: o comando único ``fabrica redes sincronizar`` (a fábrica não
   instala tarefa agendada no Windows; o dono ou o coordenador decide).
2. Este agendador interno: liga pelo painel (``POST /api/integracoes/agendador``) ou com
   ``FABRICA_REDES_SINCRONIZAR_HORAS=6`` no .env (0 = desligado). Só roda enquanto a
   fábrica estiver aberta. A leitura pública é educada: uma conta por vez, com pausa.
"""

from __future__ import annotations

import logging
import os
import threading
from datetime import UTC, datetime
from typing import Any

log = logging.getLogger("fabrica.integracoes")
MINIMO_HORAS = 1.0
ESPERA_AO_DESLIGAR_S = 2.0
PRIMEIRA_RODADA_S = 1.0

_estado: dict[str, Any] = {"horas": 0.0, "ultima": None, "proxima": None, "rodadas": 0,
                           "ultimo_resultado": None}  # fmt: skip
# Cada laço tem o SEU sinal de parar: religar cria um sinal novo e o laço antigo (mesmo que
# ainda esteja no meio de uma sincronização) sai assim que terminar a rodada.
_parar = threading.Event()
_fio: threading.Thread | None = None
_trava = threading.Lock()


def _laco(horas: float, parar: threading.Event) -> None:
    from fabrica.integracoes import servico

    primeira = True
    while not parar.wait(timeout=PRIMEIRA_RODADA_S if primeira else horas * 3600):
        primeira = False
        try:
            resultado = servico.sincronizar_tudo()
            _estado["ultimo_resultado"] = {"contas": len(resultado),
                                           "ok": sum(1 for r in resultado if r.get("ok"))}
        except Exception as exc:  # noqa: BLE001 - o agendador nunca derruba o painel
            log.warning("sincronização agendada falhou: %s", exc)
            _estado["ultimo_resultado"] = {"erro": str(exc)[:300]}
        _estado["rodadas"] += 1
        _estado["ultima"] = datetime.now(UTC).isoformat()


def ligar(horas: float) -> dict[str, Any]:
    global _fio, _parar
    if horas and horas < MINIMO_HORAS:
        raise ValueError(f"intervalo mínimo: {MINIMO_HORAS:g} hora (educação com as redes)")
    with _trava:
        desligar_sem_trava()
        _estado["horas"] = float(horas or 0)
        if horas:
            _parar = threading.Event()  # sinal novo: o do laço antigo continua ligado
            _estado["rodadas"] = 0
            _fio = threading.Thread(target=_laco, args=(float(horas), _parar), daemon=True,
                                    name="redes-sincronizar")  # fmt: skip
            _fio.start()
    return situacao()


def desligar_sem_trava() -> None:
    global _fio
    _parar.set()
    if _fio is not None and _fio.is_alive():
        _fio.join(timeout=ESPERA_AO_DESLIGAR_S)
    _fio = None


def desligar() -> dict[str, Any]:
    with _trava:
        desligar_sem_trava()
        _estado["horas"] = 0.0
    return situacao()


def situacao() -> dict[str, Any]:
    return {"ligado": bool(_fio and _fio.is_alive()), "a_cada_horas": _estado["horas"],
            "ultima": _estado["ultima"], "rodadas": _estado["rodadas"],
            "ultimo_resultado": _estado["ultimo_resultado"]}  # fmt: skip


def iniciar_se_configurado() -> None:
    """Chamado quando o painel sobe. Sem a variável (padrão), não faz nada."""
    if "PYTEST_CURRENT_TEST" in os.environ:
        return
    from fabrica.integracoes.segredos import _ler_env_arquivo

    bruto = os.environ.get("FABRICA_REDES_SINCRONIZAR_HORAS") or \
        _ler_env_arquivo().get("FABRICA_REDES_SINCRONIZAR_HORAS") or "0"  # fmt: skip
    try:
        horas = float(bruto)
    except ValueError:
        return
    if horas >= MINIMO_HORAS:
        ligar(horas)
