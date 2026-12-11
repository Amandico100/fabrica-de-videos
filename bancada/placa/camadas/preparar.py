# ruff: noqa: E501
"""Roda DENTRO da placa: prepara o vídeo do personagem para recorte e ampliação, na MESMA geometria do quadro final.

480×832 (16 qps, 81 quadros) -> corta 6 px de cada lado (468×832 = 9:16 exato) ->
  in/personagem_1080.mp4  (1080×1920, Lanczos)  : base dos recortes (SAM 3.1, BiRefNet, RVM) e reserva sem ampliador
  in/personagem_576.mp4   (576×1024, Lanczos)   : entrada do FlashVSR (×2 -> 1152×2048, múltiplos de 128, sem corte)
"""

import sys
from pathlib import Path

import av
import numpy as np
from PIL import Image

W = Path("/root/prova")


def gravar(quadros, caminho, crf):
    with av.open(str(caminho), mode="w") as c:
        s = c.add_stream("h264", rate=16)
        s.width, s.height, s.pix_fmt = quadros[0].shape[1], quadros[0].shape[0], "yuv420p"
        s.options = {"crf": str(crf), "preset": "medium"}
        for q in quadros:
            for p in s.encode(av.VideoFrame.from_ndarray(q, format="rgb24")):
                c.mux(p)
        for p in s.encode():
            c.mux(p)


def main():
    src = W / (sys.argv[1] if len(sys.argv) > 1 else "in/personagem_bruto.mp4")
    q1080, q576 = [], []
    with av.open(str(src)) as c:
        for q in c.decode(video=0):
            img = q.to_image()
            w, h = img.size
            corte = (w - round(h * 9 / 16)) // 2
            img = img.crop((corte, 0, w - corte, h))
            q1080.append(np.asarray(img.resize((1080, 1920), Image.LANCZOS)))
            q576.append(np.asarray(img.resize((576, 1024), Image.LANCZOS)))
    gravar(q1080, W / "in" / "personagem_1080.mp4", 12)
    gravar(q576, W / "in" / "personagem_576.mp4", 8)
    print(f"quadros={len(q1080)} corte_lateral={corte}px")




def reduzir(src: str, dst: str, w: int, h: int) -> None:
    """Reduz um vídeo (ex.: placa 720×1280 -> 576×1024) com Lanczos, para a entrada do FlashVSR."""
    qs = []
    with av.open(str(W / src)) as c:
        for q in c.decode(video=0):
            qs.append(np.asarray(q.to_image().resize((w, h), Image.LANCZOS)))
    gravar(qs, W / dst, 8)


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "reduzir":
        reduzir(sys.argv[2], sys.argv[3], int(sys.argv[4]), int(sys.argv[5]))
    else:
        main()
