# ruff: noqa: E501
"""Movimento do fundo: média da diferença absoluta entre quadros seguidos (0-255) nas faixas laterais
(25% da esquerda e 25% da direita) da metade de cima do quadro, onde ficam as pessoas do fundo."""
import sys

import av
import numpy as np

for cam in sys.argv[1:]:
    qs = []
    with av.open(cam) as c:
        for q in c.decode(video=0):
            qs.append(q.to_ndarray(format="gray").astype(np.float32))
    a = np.stack(qs)
    h, w = a.shape[1:]
    reg = np.concatenate([a[:, : h // 2, : w // 4], a[:, : h // 2, -w // 4 :]], axis=2)
    d = np.abs(np.diff(reg, axis=0)).mean(axis=(1, 2))
    print(f"{cam.split('/')[-1]}: movimento médio {d.mean():.2f}  (p90 {np.percentile(d, 90):.2f})  quadros {len(qs)}")
