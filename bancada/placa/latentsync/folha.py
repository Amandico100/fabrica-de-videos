# ruff: noqa: E501
"""Folha de comparação do rosto: Kling (esquerda) × Kling+LatentSync (direita), em 12 instantes.

O rosto é achado em cada instante no vídeo "antes" (detector Haar do OpenCV) e o MESMO recorte
é aplicado ao "depois", para comparar boca, barba, dentes e queixo lado a lado.
Uso (com o Python do .venv, que tem cv2):
  .venv/Scripts/python bancada/placa/latentsync/folha.py [antes.mp4] [depois.mp4] [saida.jpg]
"""

from __future__ import annotations

import sys
from pathlib import Path

import cv2
import numpy as np

RAIZ = Path(__file__).resolve().parents[3]
P = RAIZ / "dados" / "insumos" / "prova14"
N = 12
LADO = 300
FATOR = float(__import__("os").environ.get("FOLHA_FATOR", "1.5"))


def quadro(cap: cv2.VideoCapture, t: float) -> np.ndarray:
    cap.set(cv2.CAP_PROP_POS_MSEC, t * 1000)
    ok, f = cap.read()
    if not ok:
        raise RuntimeError(f"sem quadro em {t:.2f}s")
    return f


def _cascata() -> cv2.CascadeClassifier:
    # o OpenCV não abre caminho com acento (a pasta do projeto tem "Í"): copia o XML para o TEMP
    import shutil
    import tempfile
    origem = Path(cv2.data.haarcascades) / "haarcascade_frontalface_default.xml"
    destino = Path(tempfile.gettempdir()) / "haar_frontalface.xml"
    if not destino.exists():
        shutil.copyfile(origem, destino)
    return cv2.CascadeClassifier(str(destino))


def caixa(f: np.ndarray, anterior):
    cas = _cascata()
    g = cv2.cvtColor(f, cv2.COLOR_BGR2GRAY)
    rs = cas.detectMultiScale(g, 1.1, 5, minSize=(60, 60))
    if len(rs) == 0:
        return anterior
    x, y, w, h = max(rs, key=lambda r: r[2] * r[3])
    lado = int(max(w, h) * FATOR)
    cx, cy = x + w // 2, y + int(h * (0.6 if FATOR >= 1.2 else 0.75))  # um pouco abaixo do centro: boca e queixo
    novo = (cx - lado // 2, cy - lado // 2, lado)
    if anterior:  # detecção falsa: tamanho ou posição pulam demais em relação ao instante anterior
        ax, ay, al = anterior
        salto = abs((ax + al / 2) - cx) + abs((ay + al / 2) - cy)
        if abs(lado - al) / al > 0.35 or salto > 0.6 * al:
            return anterior
    return novo


def recorte(f: np.ndarray, cx) -> np.ndarray:
    x, y, lado = cx
    H, W = f.shape[:2]
    pad = cv2.copyMakeBorder(f, lado, lado, lado, lado, cv2.BORDER_CONSTANT)
    r = pad[y + lado:y + 2 * lado, x + lado:x + 2 * lado]
    return cv2.resize(r, (LADO, LADO), interpolation=cv2.INTER_AREA)


def main():
    a = sys.argv[1:]
    antes = Path(a[0]) if a else P / "v4_kling_medio.mp4"
    depois = Path(a[1]) if len(a) > 1 else P / "v5_kling_medio_latentsync.mp4"
    saida = Path(a[2]) if len(a) > 2 else P / "v5_latentsync_bocas.jpg"
    ca, cd = cv2.VideoCapture(str(antes)), cv2.VideoCapture(str(depois))
    dur = min(ca.get(cv2.CAP_PROP_FRAME_COUNT) / ca.get(cv2.CAP_PROP_FPS),
              cd.get(cv2.CAP_PROP_FRAME_COUNT) / cd.get(cv2.CAP_PROP_FPS))
    pares = []
    cx = None
    for i in range(N):
        t = 0.1 + i * (dur - 0.3) / (N - 1)
        fa, fd = quadro(ca, t), quadro(cd, t)
        if fd.shape != fa.shape:
            fd = cv2.resize(fd, (fa.shape[1], fa.shape[0]))
        cx = caixa(fa, cx) or (fa.shape[1] // 4, fa.shape[0] // 10, fa.shape[1] // 2)
        ra, rd = recorte(fa, cx), recorte(fd, cx)
        for img, rot in ((ra, f"Kling {t:.2f}s"), (rd, f"+LatentSync {t:.2f}s")):
            cv2.rectangle(img, (0, 0), (LADO, 22), (0, 0, 0), -1)
            cv2.putText(img, rot, (4, 16), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 255, 255), 1, cv2.LINE_AA)
        pares.append(np.hstack([ra, rd, np.full((LADO, 6, 3), 255, np.uint8)]))
    linhas = [np.hstack(pares[i:i + 4]) for i in range(0, N, 4)]
    ok, buf = cv2.imencode(".jpg", np.vstack(linhas), [cv2.IMWRITE_JPEG_QUALITY, 90])
    saida.write_bytes(buf.tobytes())  # imwrite não grava em caminho com acento
    print(saida)


if __name__ == "__main__":
    main()
