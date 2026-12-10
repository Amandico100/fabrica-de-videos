"""Jogo de câmeras (SPEC-014): plano aberto × plano fechado num vídeo de câmera única.

Tudo determinístico: mesma entrada e mesma semente → mesmos cortes. O rosto é achado com o
classificador Haar que já vem dentro do opencv-python-headless (nada é baixado).
"""

from __future__ import annotations

import math
import random
import statistics
import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from fabrica.config import get_settings
from fabrica.media import ffmpeg

ABERTO, FECHADO = "aberto", "fechado"
PLANO_MIN, PLANO_MAX = 1.5, 5.0
PAUSA_MIN = 0.25  # pausa entre palavras que já vale como ponto de corte (s)
INTERVALO_SEM_FALA = 3.0  # sem transcrição: um corte a cada ~3 s
ZOOM_MIN, ZOOM_MAX, ZOOM_PADRAO = 1.0, 1.6, 1.25
FOCO_PADRAO = (0.5, 0.38)  # rosto de quem fala num vídeo vertical (fração da largura/altura)
ROSTO_NO_RECORTE = 0.40  # o rosto fica a 40% da altura do recorte: sobra espaço acima da cabeça
MOVIMENTOS = ("corte", "suave")


@dataclass(frozen=True)
class Plano:
    inicio: float
    fim: float
    tipo: str
    zoom: float

    def as_dict(self) -> dict[str, Any]:
        return {"inicio": self.inicio, "fim": self.fim, "tipo": self.tipo, "zoom": self.zoom}


def validar_zoom(zoom: Any) -> float:
    try:
        valor = float(zoom)
    except (TypeError, ValueError):
        raise ValueError(f"zoom '{zoom}' não é um número; use algo entre 1.0 e 1.6") from None
    if not ZOOM_MIN <= valor <= ZOOM_MAX:
        raise ValueError(f"zoom {valor:g} fora do limite; use algo entre 1.0 e 1.6")
    return valor


# Força de um ponto de corte: quanto maior, melhor lugar para trocar de plano.
FIM_DE_FRASE, VIRGULA, PAUSA, EMENDA = 3, 2, 1, 0
_FECHA_FRASE = (".", "!", "?", "…")
_MEIA_PAUSA = (",", ";", ":", "—", "–")
_FECHOS = "\"'”’»)]"


def _forca_do_fim(texto: str) -> int:
    """Força do ponto logo depois deste texto, pela pontuação com que ele termina."""
    limpo = (texto or "").strip().rstrip(_FECHOS).strip()
    if limpo.endswith(_FECHA_FRASE):
        return FIM_DE_FRASE
    if limpo.endswith(_MEIA_PAUSA):
        return VIRGULA
    return EMENDA


def pontos_com_forca(transcricao: dict[str, Any] | None) -> list[tuple[float, int]]:
    """Instantes bons para cortar, cada um com a sua força.

    Fim de frase (. ! ? …) > vírgula e afins > pausa ≥ 0,25 s > emenda de dois pedaços da
    transcrição sem pontuação nem pausa (o Whisper às vezes quebra o pedaço no meio da frase:
    essa emenda sozinha NÃO é um bom lugar para cortar e só serve de último recurso).
    """
    if not transcricao:
        return []
    segmentos = transcricao.get("segmentos") or []
    candidatos: list[tuple[float, int]] = []
    for i, segmento in enumerate(segmentos):
        palavras = segmento.get("palavras") or []
        for a, b in zip(palavras, palavras[1:], strict=False):
            pausa = float(b["inicio"]) - float(a["fim"])
            pontuacao = _forca_do_fim(str(a.get("palavra", "")))
            forca = max(pontuacao, PAUSA if pausa >= PAUSA_MIN else EMENDA)
            if forca > EMENDA:
                candidatos.append(((float(a["fim"]) + float(b["inicio"])) / 2, forca))
        if i + 1 < len(segmentos):
            seguinte = segmentos[i + 1]
            pausa = float(seguinte["inicio"]) - float(segmento["fim"])
            ultimo = str(palavras[-1].get("palavra", "")) if palavras else ""
            forca = max(
                _forca_do_fim(ultimo or str(segmento.get("texto", ""))),
                PAUSA if pausa >= PAUSA_MIN else EMENDA,
            )
            candidatos.append(((float(segmento["fim"]) + float(seguinte["inicio"])) / 2, forca))
    unicos: list[tuple[float, int]] = []
    for t, forca in sorted(candidatos):
        if unicos and t - unicos[-1][0] <= 0.1:
            if forca > unicos[-1][1]:  # dois pontos colados: fica o instante do mais forte
                unicos[-1] = (round(t, 3), forca)
            continue
        unicos.append((round(t, 3), forca))
    return unicos


def pontos_de_corte(transcricao: dict[str, Any] | None) -> list[float]:
    """Só os instantes (sem a força) dos pontos bons para cortar."""
    return [t for t, _ in pontos_com_forca(transcricao)]


def _cortes_regulares(duracao: float) -> list[float]:
    """Partes iguais de ~3 s, respeitando o mínimo e o máximo de cada plano."""
    menor = max(1, math.ceil(duracao / PLANO_MAX))
    maior = max(1, math.floor(duracao / PLANO_MIN))
    partes = min(max(round(duracao / INTERVALO_SEM_FALA), menor), maior)
    passo = duracao / partes
    return [round(passo * i, 3) for i in range(1, partes)]


def _cortes_pela_fala(
    duracao: float, pontos: list[tuple[float, int]] | list[float], semente: int
) -> list[float]:
    """Escolhe, entre os pontos de fala, cortes com planos de 1,5 a 5 s (alvo sorteado).

    Dentro da janela de cada plano vale o ponto mais FORTE (fim de frase antes de vírgula,
    vírgula antes de pausa); entre pontos da mesma força, o mais perto do alvo sorteado.
    """
    forcas = {
        float(p[0] if isinstance(p, tuple) else p): int(p[1] if isinstance(p, tuple) else PAUSA)
        for p in pontos
    }
    pontos = sorted(forcas)
    sorteio = random.Random(semente)
    cortes: list[float] = []
    atual = 0.0
    while True:
        resta = duracao - atual
        alvo = atual + sorteio.uniform(2.0, 3.5)
        if resta <= PLANO_MAX and resta < (alvo - atual) + PLANO_MIN:
            break
        menor, maior = atual + PLANO_MIN, min(atual + PLANO_MAX, duracao - PLANO_MIN)
        if maior < menor:
            break
        validos = [p for p in pontos if menor <= p <= maior]
        if validos:
            corte = min(validos, key=lambda p: (-forcas[p], abs(p - alvo)))
        elif resta <= PLANO_MAX:
            break  # nenhuma pausa boa e o resto cabe num plano: melhor não cortar no meio da fala
        else:
            corte = min(max(alvo, menor), maior)
        cortes.append(round(corte, 3))
        atual = corte
    return cortes


def planejar_planos(
    duracao: float,
    transcricao: dict[str, Any] | None = None,
    *,
    zoom: float = ZOOM_PADRAO,
    semente: int = 0,
) -> list[Plano]:
    """Plano de cortes: começa no aberto, alterna aberto/fechado, cada plano entre 1,5 e 5 s.

    Com transcrição os cortes caem nos fins de frase e pausas; sem ela, em intervalos iguais.
    Vídeo curto demais para dois planos vira um plano aberto só.
    """
    if duracao <= 0:
        return []
    pontos = pontos_com_forca(transcricao)
    if duracao < 2 * PLANO_MIN:
        cortes: list[float] = []
    elif pontos:
        cortes = _cortes_pela_fala(duracao, pontos, semente)
    else:
        cortes = _cortes_regulares(duracao)
    bordas = [0.0, *cortes, round(duracao, 3)]
    planos = []
    for i, (inicio, fim) in enumerate(zip(bordas, bordas[1:], strict=False)):
        fechado = i % 2 == 1
        planos.append(Plano(inicio, fim, FECHADO if fechado else ABERTO, zoom if fechado else 1.0))
    return planos


def _par(valor: float) -> int:
    return max(2, int(valor) // 2 * 2)


def recorte(
    largura: int, altura: int, zoom: float, foco: tuple[float, float]
) -> tuple[int, int, int, int]:
    """Retângulo (largura, altura, x, y) do plano fechado. Nunca sai do quadro."""
    w, h = min(_par(largura / zoom), largura), min(_par(altura / zoom), altura)
    x = round(foco[0] * largura - w / 2)
    y = round(foco[1] * altura - ROSTO_NO_RECORTE * h)
    return w, h, min(max(x, 0), largura - w), min(max(y, 0), altura - h)


# ------------------------------------------------------------------ rosto


def _quadros_cinza(video: Path, amostras: int, largura: int) -> list[Any]:
    """Alguns quadros espalhados pelo vídeo, em tons de cinza, como matrizes numpy."""
    import numpy as np

    info = ffmpeg.probe(video)
    altura = _par(info.height * largura / info.width)
    quadros = []
    for i in range(amostras):
        t = info.duration * (i + 0.5) / amostras
        cru = subprocess.run(
            [get_settings().tool("ffmpeg"), "-v", "error", "-ss", f"{t:.3f}", "-i", str(video),
             "-frames:v", "1", "-vf", f"scale={largura}:{altura}",
             "-f", "rawvideo", "-pix_fmt", "gray", "-"],
            capture_output=True, check=False,
        ).stdout  # fmt: skip
        if len(cru) == largura * altura:
            quadros.append(np.frombuffer(cru, dtype=np.uint8).reshape(altura, largura))
    return quadros


def _detector(arquivo: str = "haarcascade_frontalface_default.xml") -> Any:
    """Classificador Haar do próprio pacote (frontal por padrão; `haarcascade_profileface.xml`
    para perfil). Lido da memória: o caminho do projeto tem acento e o OpenCV no Windows não
    abre arquivo em caminho com acento."""
    import cv2

    xml = (Path(cv2.data.haarcascades) / arquivo).read_text(encoding="utf-8")
    armazenamento = cv2.FileStorage(xml, cv2.FILE_STORAGE_READ | cv2.FILE_STORAGE_MEMORY)
    detector = cv2.CascadeClassifier()
    if not detector.read(armazenamento.getFirstTopLevelNode()) or detector.empty():
        raise RuntimeError("detector de rosto não carregou")
    return detector


def foco_do_rosto(
    video: Path, *, padrao: tuple[float, float] = FOCO_PADRAO, amostras: int = 8
) -> dict[str, Any]:
    """Onde está o rosto (fração da largura e da altura), pela mediana de alguns quadros.

    Sem o pacote opencv ou sem rosto achado, devolve `padrao` e diz o porquê em `origem`.
    """
    try:
        detector = _detector()
    except Exception:  # noqa: BLE001 — pacote ausente ou quebrado: cai no foco padrão
        return {"x": padrao[0], "y": padrao[1], "origem": "padrao (detector indisponível)"}
    largura = 360
    xs: list[float] = []
    ys: list[float] = []
    quadros = _quadros_cinza(video, amostras, largura)
    for quadro in quadros:
        altura = quadro.shape[0]
        rostos = detector.detectMultiScale(
            quadro, scaleFactor=1.1, minNeighbors=5, minSize=(largura // 10, largura // 10)
        )
        if len(rostos) == 0:
            continue
        x, y, w, h = max(rostos, key=lambda r: r[2] * r[3])  # o maior rosto é o de quem fala
        xs.append((x + w / 2) / largura)
        ys.append((y + h / 2) / altura)
    if not xs:
        return {"x": padrao[0], "y": padrao[1], "origem": "padrao (nenhum rosto achado)"}
    return {
        "x": round(float(statistics.median(xs)), 3),
        "y": round(float(statistics.median(ys)), 3),
        "origem": f"rosto achado em {len(xs)} de {len(quadros)} quadros",
    }


# ------------------------------------------------------------------ ffmpeg


def _trecho_fechado(
    plano: Plano,
    largura: int,
    altura: int,
    foco: tuple[float, float],
    movimento: str,
    quadros: int,
) -> str:
    if movimento == "suave" and plano.zoom > 1.0:
        # Aproxima devagar de 1,0× até o zoom ao longo do plano. O perspective interpola
        # abaixo do pixel (sem o tremido do zoompan); `in` conta os quadros do próprio trecho.
        z = f"(1+{plano.zoom - 1:.4f}*min(1,in/{max(quadros - 1, 1)}))"
        x0 = f"clip({foco[0]:.4f}*W-W/{z}/2,0,W-W/{z})"
        y0 = f"clip({foco[1]:.4f}*H-{ROSTO_NO_RECORTE}*H/{z},0,H-H/{z})"
        x1, y1 = f"({x0}+W/{z})", f"({y0}+H/{z})"
        return (
            f"perspective=x0='{x0}':y0='{y0}':x1='{x1}':y1='{y0}':"
            f"x2='{x0}':y2='{y1}':x3='{x1}':y3='{y1}':interpolation=cubic:eval=frame"
        )
    w, h, x, y = recorte(largura, altura, plano.zoom, foco)
    return f"crop={w}:{h}:{x}:{y},scale={largura}:{altura}:flags=lanczos,setsar=1"


def aplicar_planos(
    video: Path, dst: Path, planos: list[Plano], foco: tuple[float, float], movimento: str
) -> Path:
    """Corta o vídeo nos planos e aproxima os fechados. O áudio é copiado sem recodificar."""
    if movimento not in MOVIMENTOS:
        raise ValueError(f"movimento '{movimento}' não existe; use 'corte' ou 'suave'")
    info = ffmpeg.probe(video)
    fps = info.fps or 30
    total = max(1, round(info.duration * fps))
    bordas = [min(round(p.inicio * fps), total) for p in planos] + [total]
    filtros = [f"[0:v]split={len(planos)}" + "".join(f"[s{i}]" for i in range(len(planos)))]
    rotulos = ""
    for i, plano in enumerate(planos):
        cadeia = f"[s{i}]trim=start_frame={bordas[i]}:end_frame={bordas[i + 1]},setpts=PTS-STARTPTS"
        if plano.tipo == FECHADO:
            cadeia += "," + _trecho_fechado(
                plano, info.width, info.height, foco, movimento, bordas[i + 1] - bordas[i]
            )
        filtros.append(f"{cadeia},format=yuv420p[p{i}]")
        rotulos += f"[p{i}]"
    filtros.append(f"{rotulos}concat=n={len(planos)}:v=1:a=0[v]")
    dst.parent.mkdir(parents=True, exist_ok=True)
    base = ["-i", str(video), "-filter_complex", ";".join(filtros), "-map", "[v]",
            "-map", "0:a?", *ffmpeg._VIDEO_ARGS, "-r", f"{fps:g}"]  # fmt: skip
    try:
        ffmpeg._ffmpeg(*base, "-c:a", "copy", "-movflags", "+faststart", str(dst))
    except ffmpeg.FfmpegError:
        # Áudio num formato que não cabe no mp4 copiado: recodifica só o som.
        ffmpeg._ffmpeg(*base, *ffmpeg._AUDIO_ARGS, "-movflags", "+faststart", str(dst))
    return dst
