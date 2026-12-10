"""Enquadramento de cada tomada (SPEC-004): close, meio ou corpo; de frente ou de lado.

Medido uma vez, na importação da fonte, com os classificadores Haar que já vêm no
opencv-python-headless (frontal e de perfil; o perfil é procurado também no quadro
espelhado, para achar o outro lado). Nada é baixado e nada sai desta máquina.

Uma chamada do ffmpeg por vídeo: os quadros saem em tons de cinza, pequenos, e cada tomada
fica com alguns deles. A receita `modelar` lê o resultado em `Shot.meta["enquadramento"]`.
"""

from __future__ import annotations

import statistics
import subprocess
import time
from pathlib import Path
from typing import Any

from fabrica import ficha
from fabrica.config import get_settings
from fabrica.media import cameras, ffmpeg

LARGURA = 360
POR_TOMADA = 6
MAX_QUADROS = 600
# O classificador de perfil do OpenCV acha o rosto virado para um lado só; no quadro
# espelhado, acha o outro. 💭 Qual lado é qual fica para conferir no D5 (9 tomadas rotuladas).
LADO_NO_ORIGINAL = "esq"
LADO_NO_ESPELHADO = "dir"


def _quadros(video: Path, duracao: float, tomadas: list[tuple[float, float]]) -> list[Any]:
    """Quadros (tempo, matriz cinza) do vídeo inteiro numa chamada só do ffmpeg."""
    import numpy as np

    info = ffmpeg.probe(video)
    altura = cameras._par(info.height * LARGURA / max(info.width, 1))
    menor = min((fim - inicio for inicio, fim in tomadas), default=duracao) or duracao
    fps = min(6.0, max(POR_TOMADA / max(menor, 0.1), 0.5), MAX_QUADROS / max(duracao, 0.1))
    cru = subprocess.run(
        [get_settings().tool("ffmpeg"), "-v", "error", "-i", str(video),
         "-vf", f"fps={fps:.5f},scale={LARGURA}:{altura}",
         "-f", "rawvideo", "-pix_fmt", "gray", "-"],
        capture_output=True, check=False,
    ).stdout  # fmt: skip
    tamanho = LARGURA * altura
    total = len(cru) // tamanho
    return [
        (i / fps, np.frombuffer(cru[i * tamanho:(i + 1) * tamanho], dtype=np.uint8)
         .reshape(altura, LARGURA))
        for i in range(total)
    ]  # fmt: skip


def _maior(rostos: Any) -> tuple[int, int, int, int] | None:
    if len(rostos) == 0:
        return None
    x, y, w, h = max(rostos, key=lambda r: r[2] * r[3])
    return int(x), int(y), int(w), int(h)


def _medir_quadros(quadros: list[Any], frontal: Any, perfil: Any) -> dict[str, Any]:
    import cv2

    alturas: list[float] = []
    lados: list[str] = []
    minimo = (LARGURA // 20, LARGURA // 20)
    for quadro in quadros:
        h = quadro.shape[0]
        achado = _maior(frontal.detectMultiScale(quadro, 1.1, 5, minSize=minimo))
        lado = "frente"
        if achado is None:
            original = _maior(perfil.detectMultiScale(quadro, 1.1, 5, minSize=minimo))
            espelho = _maior(perfil.detectMultiScale(cv2.flip(quadro, 1), 1.1, 5, minSize=minimo))
            candidatos = [(r, lado) for r, lado in ((original, LADO_NO_ORIGINAL),
                                                    (espelho, LADO_NO_ESPELHADO)) if r]  # fmt: skip
            if candidatos:
                achado, lado = max(candidatos, key=lambda c: c[0][2] * c[0][3])
        if achado is None:
            continue
        alturas.append(achado[3] / h)
        lados.append(lado)
    n = len(quadros)
    de_perfil = [lado for lado in lados if lado != "frente"]
    perfil_fracao = len(de_perfil) / n if n else 0.0
    lado_perfil = max(set(de_perfil), key=de_perfil.count) if de_perfil else "frente"
    tamanho = round(float(statistics.median(alturas)), 3) if alturas else None
    tipo, lado = ficha.classificar(tamanho, perfil_fracao, lado_perfil)
    return {
        "tipo": tipo,
        "lado": lado,
        "tamanho_rosto": tamanho,
        "perfil_fracao": round(perfil_fracao, 3),
        "quadros": n,
        "quadros_com_rosto": len(alturas),
    }


def medir(
    video: Path, tomadas: list[tuple[float, float]], *, medido_por: str
) -> list[dict[str, Any]]:
    """Enquadramento de cada tomada (na mesma ordem). Falha vira `{"erro": ...}`, nunca exceção:
    a importação não pode cair por causa do medidor."""
    import cv2

    inicio = time.monotonic()
    try:
        frontal = cameras._detector()
        perfil = cameras._detector("haarcascade_profileface.xml")
        duracao = ffmpeg.probe(video).duration
        quadros = _quadros(video, duracao, tomadas)
    except Exception as exc:  # noqa: BLE001 - medidor indisponível não derruba a importação
        erro = {"erro": f"não consegui medir o enquadramento: {exc}", "medido_por": medido_por}
        return [dict(erro) for _ in tomadas]
    resultado = []
    for comeco, fim in tomadas:
        dentro = [q for t, q in quadros if comeco <= t < fim]
        if len(dentro) > POR_TOMADA:
            passo = len(dentro) / POR_TOMADA
            dentro = [dentro[int(i * passo)] for i in range(POR_TOMADA)]
        resultado.append(_medir_quadros(dentro, frontal, perfil))
    gasto = round(time.monotonic() - inicio, 3)
    versao = f"opencv {cv2.__version__} · Haar frontal + perfil"
    for item in resultado:
        item |= {"medido_por": medido_por, "versao": versao, "segundos_total": gasto}
    return resultado
