# ruff: noqa: E501
"""Roda DENTRO da placa: Robust Video Matting (ResNet50, GPL-3, uso interno no nosso servidor) quadro a quadro com
memória recorrente. Entrada mp4; saída .npz (alpha uint8 [N,H,W]) + prévia mp4. Tempo em out/<nome>.json.
Uso: python rvm_run.py --video in/personagem_1080.mp4 --nome rvm_personagem [--ratio 0.25]
"""

import argparse
import json
import sys
import time
from pathlib import Path

import av
import numpy as np
import torch

W = Path("/root/prova")
sys.path.insert(0, str(W / "rvm"))
from model import MattingNetwork  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--video", required=True)
    ap.add_argument("--nome", required=True)
    ap.add_argument("--ratio", type=float, default=0.25)
    a = ap.parse_args()
    t0 = time.time()
    m = MattingNetwork("resnet50").eval().cuda()
    m.load_state_dict(torch.load(W / "rvm_resnet50.pth", map_location="cuda"))
    quadros = []
    with av.open(str(W / a.video)) as c:
        for q in c.decode(video=0):
            quadros.append(q.to_ndarray(format="rgb24"))
    t1 = time.time()
    rec = [None] * 4
    alfas = []
    with torch.no_grad():
        for q in quadros:
            src = torch.from_numpy(q).cuda().permute(2, 0, 1)[None].float() / 255.0
            fgr, pha, *rec = m(src, *rec, downsample_ratio=a.ratio)
            alfas.append((pha[0, 0].clamp(0, 1).cpu().numpy() * 255).round().astype(np.uint8))
    torch.cuda.synchronize()
    t2 = time.time()
    u8 = np.stack(alfas)
    np.savez_compressed(W / "out" / f"{a.nome}.npz", alpha=u8)
    with av.open(str(W / "out" / f"{a.nome}_previa.mp4"), mode="w") as c:
        s = c.add_stream("h264", rate=16)
        s.width, s.height, s.pix_fmt = u8.shape[2], u8.shape[1], "yuv420p"
        s.options = {"crf": "18"}
        for x in u8:
            for p in s.encode(av.VideoFrame.from_ndarray(np.ascontiguousarray(np.repeat(x[..., None], 3, 2)), format="rgb24")):
                c.mux(p)
        for p in s.encode():
            c.mux(p)
    met = {"nome": a.nome, "modelo": "RVM resnet50", "quadros": len(quadros), "carregar_s": round(t1 - t0, 2),
           "inferencia_s": round(t2 - t1, 2), "qps": round(len(quadros) / (t2 - t1), 1), "tamanho": list(u8.shape)}
    (W / "out" / f"{a.nome}.json").write_text(json.dumps(met, indent=1))
    print(json.dumps(met))


if __name__ == "__main__":
    main()
