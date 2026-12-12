# ruff: noqa: E501  (contas de imagem ficam numa linha só)
"""Composição em camadas na CPU local (R17; adaptado de bancada/compor_camadas.py, provas 19 a 21).

Personagem recortado (SAM 3.1 + BiRefNet) por cima de uma placa de fundo com movimento próprio:
1. alfa final = recorte fino (BiRefNet) só dentro da região do SAM dilatada, com o miolo do SAM
   garantido e mediana de 3 quadros no tempo (tira o tremido da borda);
2. registro placa → quadro 0 do personagem por SIFT só no fundo (reserva: a placa cobre o quadro,
   cortada no centro);
3. balanço da câmera medido no FUNDO do vídeo do personagem (fluxo LK + semelhança RANSAC
   acumulada e suavizada), aplicado na placa com a ampliação mínima para não aparecer borda;
4. cor da placa puxada 60% para a do fundo original (Lab), desfoque da placa até a nitidez do
   fundo original, "light wrap" e grão igual por cima de tudo;
5. saída muda, na cadência da geração (sem repetir quadro), no tamanho pedido. O som entra depois.

A placa de fundo (16 qps) é interpolada para a cadência da geração na CPU (`minterpolate`) e, se
for mais curta que a tomada, vai e volta (💭 laço ainda não conferido no olho).
"""

from __future__ import annotations

import subprocess
from pathlib import Path
from typing import Any

from fabrica.config import get_settings
from fabrica.media import ffmpeg


def interpolar_placa(placa: Path, destino: Path, qps: int) -> Path:
    """16 → qps quadros por segundo, inventando quadros por movimento (grátis, CPU)."""
    ffmpeg._ffmpeg("-i", str(placa), "-vf", f"minterpolate=fps={qps}:mi_mode=mci:mc_mode=aobmc:vsbmc=1",
                   "-an", *ffmpeg._VIDEO_ARGS, str(destino))  # fmt: skip
    return destino


def _ler_video(caminho: Path, w: int, h: int):
    import av
    import cv2
    import numpy as np

    qs = []
    with av.open(str(caminho)) as c:
        for q in c.decode(video=0):
            a = q.to_ndarray(format="rgb24")
            if a.shape[1] != w or a.shape[0] != h:
                a = cv2.resize(a, (w, h), interpolation=cv2.INTER_LANCZOS4 if a.shape[1] < w else cv2.INTER_AREA)
            qs.append(a)
    return np.stack(qs)


def _ajustar(m, n: int, w: int, h: int):
    import cv2
    import numpy as np

    if m.shape[1:] != (h, w):
        m = np.stack([cv2.resize(x, (w, h), interpolation=cv2.INTER_LINEAR) for x in m])
    if len(m) < n:  # menos quadros que o vídeo: segura o último
        m = np.concatenate([m, np.repeat(m[-1:], n - len(m), axis=0)])
    return m[:n]


def _objeto_principal(trilha: Path, n: int, w: int, h: int, regiao: str):
    """Na trilha do SAM: 'pessoa' = maior e mais central; 'extra' = maior na parte de baixo."""
    import numpy as np

    d = np.load(trilha)
    melhor, nota = None, -1.0
    for k in d.files:
        m = d[k]
        area = (m > 127).mean(axis=(1, 2))
        ys, xs = np.nonzero(m[len(m) // 2] > 127)
        if len(xs) == 0:
            continue
        cx, cy = xs.mean() / m.shape[2], ys.mean() / m.shape[1]
        s = area.mean() * (1.0 - abs(cx - 0.5)) * (area > 0.01).mean() if regiao == "pessoa" else area.mean() * (cy > 0.6) * (area > 0.005).mean()
        if s > nota:
            melhor, nota = m, s
    return None if melhor is None else _ajustar(melhor, n, w, h)


def montar_alfa(n: int, w: int, h: int, sam: Path | None, biref: Path | None, extra: Path | None = None):
    import cv2
    import numpy as np

    k = max(w, h) / 1920  # os núcleos da bancada eram para 1080×1920
    def elipse(px: int):
        t = max(3, int(px * k) | 1)
        return cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (t, t))

    man = _objeto_principal(sam, n, w, h, "pessoa") if sam else None
    mesa = _objeto_principal(extra, n, w, h, "extra") if extra else None
    fino = _ajustar(np.load(biref)["alpha"], n, w, h) if biref else None
    if man is None and fino is None:
        raise ValueError("o recorte veio vazio (nenhuma pessoa achada pelo SAM nem pelo BiRefNet)")
    k_reg, k_miolo, k_mesa = elipse(41), elipse(19), elipse(5)
    saida = np.zeros((n, h, w), np.uint8)
    for t in range(n):
        core = np.zeros((h, w), np.uint8)
        if man is not None:
            core = np.maximum(core, (man[t] > 127).astype(np.uint8) * 255)
        if mesa is not None:
            core = np.maximum(core, (mesa[t] > 127).astype(np.uint8) * 255)
        if fino is None:
            saida[t] = cv2.GaussianBlur(core, (0, 0), 2.0)
            continue
        f = fino[t]
        if man is not None or mesa is not None:
            f = (f.astype(np.uint16) * (cv2.dilate(core, k_reg) > 0)).astype(np.uint8)
            miolo = np.zeros_like(core)
            if man is not None:
                miolo = cv2.erode((man[t] > 127).astype(np.uint8) * 255, k_miolo)
            if mesa is not None:
                miolo = np.maximum(miolo, cv2.GaussianBlur(cv2.erode((mesa[t] > 127).astype(np.uint8) * 255, k_mesa), (0, 0), 1.5))
            f = np.maximum(f, miolo)
        saida[t] = f
    if n >= 3 and fino is not None:
        med = saida.copy()
        med[1:-1] = np.median(np.stack([saida[:-2], saida[1:-1], saida[2:]]), axis=0).astype(np.uint8)
        saida = med
    return saida


def _mascara_fundo(alfa, escala: float):
    import cv2

    k = max(5, int(61 * max(alfa.shape) / 1920) | 1)
    m = cv2.dilate((alfa > 20).astype("uint8"), cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (k, k)))
    m = cv2.resize(m, None, fx=escala, fy=escala, interpolation=cv2.INTER_NEAREST)
    return (m == 0).astype("uint8")


def _medir_camera(pers, alfa, sigma: float = 1.0):
    import cv2
    import numpy as np

    esc = 0.5
    cinza = [cv2.cvtColor(cv2.resize(q, None, fx=esc, fy=esc, interpolation=cv2.INTER_AREA), cv2.COLOR_RGB2GRAY) for q in pers]
    acc = np.eye(3)
    params = [(0.0, 0.0, 0.0, 0.0)]
    for t in range(1, len(cinza)):
        mf = _mascara_fundo(alfa[t - 1], esc) * 255
        p0 = cv2.goodFeaturesToTrack(cinza[t - 1], maxCorners=600, qualityLevel=0.01, minDistance=8, mask=mf)
        m = np.eye(2, 3)
        if p0 is not None and len(p0) >= 12:
            p1, st, _ = cv2.calcOpticalFlowPyrLK(cinza[t - 1], cinza[t], p0, None, winSize=(21, 21), maxLevel=3)
            ok = st.ravel() == 1
            if ok.sum() >= 10:
                est, _mk = cv2.estimateAffinePartial2D(p0[ok], p1[ok], method=cv2.RANSAC, ransacReprojThreshold=1.5)
                if est is not None:
                    m = est
        m = m.copy()
        m[:, 2] /= esc
        acc = np.vstack([m, [0, 0, 1]]) @ acc
        s = float(np.sqrt(acc[0, 0] ** 2 + acc[1, 0] ** 2))
        params.append((acc[0, 2], acc[1, 2], float(np.arctan2(acc[1, 0], acc[0, 0])), float(np.log(max(s, 1e-6)))))
    p = np.array(params)
    if sigma > 0 and len(p) > 1:
        r = int(3 * sigma)
        k = np.exp(-0.5 * (np.arange(-r, r + 1) / sigma) ** 2)
        k /= k.sum()
        pp = np.pad(p, ((r, r), (0, 0)), mode="edge")
        p = np.stack([np.convolve(pp[:, i], k, mode="valid") for i in range(4)], axis=1)
    mats = [np.array([[np.exp(ls) * np.cos(a), -np.exp(ls) * np.sin(a), tx], [np.exp(ls) * np.sin(a), np.exp(ls) * np.cos(a), ty], [0, 0, 1]])
            for tx, ty, a, ls in p]
    return mats, {"desloc_max_px": round(float(np.abs(p[:, :2]).max()), 1),
                  "giro_max_graus": round(float(np.degrees(np.abs(p[:, 2]).max())), 2)}


def _registro_cobrir(pw: int, ph: int, w: int, h: int):
    """Reserva: a placa cobre o quadro inteiro, cortada no centro."""
    import numpy as np

    s = max(w / pw, h / ph)
    return np.array([[s, 0, (w - pw * s) / 2], [0, s, (h - ph * s) / 2], [0, 0, 1]])


def _registro_sift(placa0, pers0, alfa0):
    import cv2
    import numpy as np

    g1, g2 = cv2.cvtColor(placa0, cv2.COLOR_RGB2GRAY), cv2.cvtColor(pers0, cv2.COLOR_RGB2GRAY)
    sift = cv2.SIFT_create(4000)
    k1, d1 = sift.detectAndCompute(g1, None)
    k2, d2 = sift.detectAndCompute(g2, _mascara_fundo(alfa0, 1.0) * 255)
    if d1 is None or d2 is None:
        return None, 0
    pares = cv2.BFMatcher().knnMatch(d1, d2, k=2)
    bons = [m for m, n in (p for p in pares if len(p) == 2) if m.distance < 0.75 * n.distance]
    if len(bons) < 12:
        return None, len(bons)
    a = np.float32([k1[m.queryIdx].pt for m in bons])
    b = np.float32([k2[m.trainIdx].pt for m in bons])
    est, mk = cv2.estimateAffinePartial2D(a, b, method=cv2.RANSAC, ransacReprojThreshold=4.0)
    return (None if est is None else np.vstack([est, [0, 0, 1]])), int(mk.sum()) if mk is not None else 0


def _zoom_minimo(mats, reg, pw: int, ph: int, w: int, h: int) -> float:
    import numpy as np

    cantos = np.array([[0, 0, 1], [w, 0, 1], [0, h, 1], [w, h, 1]], float).T
    c = np.array([[1, 0, w / 2], [0, 1, h / 2], [0, 0, 1]])
    ci = np.linalg.inv(c)
    for z in np.arange(1.0, 1.151, 0.005):
        zm = c @ np.diag([z, z, 1]) @ ci
        ok = True
        for m in mats:
            p = np.linalg.inv(m @ zm @ reg) @ cantos
            p = p[:2] / p[2]
            if p[0].min() < 0 or p[1].min() < 0 or p[0].max() > pw or p[1].max() > ph:
                ok = False
                break
        if ok:
            return float(z)
    return 1.15


def compor(personagem: Path, placa: Path, destino: Path, *, largura: int, altura: int, qps: int,
           sam: Path | None, biref: Path | None, extra: Path | None = None, cor: float = 0.6,
           wrap: float = 0.45, grao: float = 5.0) -> dict[str, Any]:  # fmt: skip
    """Compõe e grava `destino` (mudo, na cadência `qps`). Devolve as medidas."""
    import av
    import cv2
    import numpy as np

    w, h = largura - largura % 2, altura - altura % 2
    pers = _ler_video(personagem, w, h)
    n = len(pers)
    alfa = montar_alfa(n, w, h, sam, biref, extra)
    mats, info_cam = _medir_camera(pers, alfa)
    with av.open(str(placa)) as c:
        quadros = [q.to_ndarray(format="rgb24") for q in c.decode(video=0)]
    if len(quadros) < n:  # vai e volta até cobrir a tomada
        ida_volta = quadros + quadros[-2:0:-1]
        quadros = [ida_volta[i % len(ida_volta)] for i in range(n)]
    ph, pw = quadros[0].shape[:2]
    info: dict[str, Any] = {"quadros": n, "camera": info_cam, "placa": {"quadros": len(quadros), "tamanho": [pw, ph]}}
    reg_s, inl = _registro_sift(quadros[0], pers[0], alfa[0])
    reg = reg_s if reg_s is not None and inl >= 40 else _registro_cobrir(pw, ph, w, h)
    info["registro"] = "sift" if reg is reg_s else "cobrir (centro)"
    z = _zoom_minimo(mats, reg, pw, ph, w, h)
    c0 = np.array([[1, 0, w / 2], [0, 1, h / 2], [0, 0, 1]])
    zm = c0 @ np.diag([z, z, 1]) @ np.linalg.inv(c0)
    info["zoom_placa"] = round(z, 3)

    def placa_em(t: int):
        return cv2.warpAffine(quadros[t], (mats[t] @ zm @ reg)[:2], (w, h), flags=cv2.INTER_LANCZOS4, borderMode=cv2.BORDER_REFLECT)

    amostra = list(range(0, n, max(1, n // 8)))
    mks = [_mascara_fundo(alfa[t], 1.0) for t in amostra]

    def estat(imgs):
        px = [cv2.cvtColor(im, cv2.COLOR_RGB2LAB).reshape(-1, 3).astype(np.float32)[mk.reshape(-1) > 0][::7] for im, mk in zip(imgs, mks, strict=True)]
        x = np.concatenate(px) if px else np.zeros((1, 3), np.float32)
        if len(x) == 0:
            x = np.zeros((1, 3), np.float32)
        return x.mean(0), x.std(0) + 1e-3

    m_o, s_o = estat([pers[t] for t in amostra])
    m_p, s_p = estat([placa_em(t) for t in amostra])
    alvo_m, alvo_s = m_p + cor * (m_o - m_p), s_p + cor * (s_o - s_p)

    def corrigir(img):
        lab = (cv2.cvtColor(img, cv2.COLOR_RGB2LAB).astype(np.float32) - m_p) / s_p * alvo_s + alvo_m
        return cv2.cvtColor(np.clip(lab, 0, 255).astype(np.uint8), cv2.COLOR_LAB2RGB)

    def nitidez(img, mk):
        lap = cv2.Laplacian(cv2.cvtColor(img, cv2.COLOR_RGB2GRAY).astype(np.float32), cv2.CV_32F)
        return float(lap[mk > 0].var()) if (mk > 0).any() else 0.0

    n_o = float(np.mean([nitidez(pers[t], mk) for t, mk in zip(amostra, mks, strict=True)]))
    sig, melhor = 0.0, 1e9
    for s_ in np.arange(0.0, 4.01, 0.5):
        v = np.mean([nitidez(cv2.GaussianBlur(corrigir(placa_em(t)), (0, 0), s_) if s_ > 0 else corrigir(placa_em(t)), mk)
                     for t, mk in zip(amostra[:3], mks[:3], strict=True)])
        d = abs(np.log((v + 1) / (n_o + 1)))
        if d < melhor:
            sig, melhor = float(s_), d
    info["desfoque_placa_sigma"] = sig
    destino.parent.mkdir(parents=True, exist_ok=True)
    ruido = f"noise=c0s={grao:g}:c0f=t+u:c1s={grao / 3:g}:c1f=t+u:c2s={grao / 3:g}:c2f=t+u" if grao > 0 else "null"
    cmd = [get_settings().tool("ffmpeg"), "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{w}x{h}",
           "-r", str(qps), "-i", "-", "-vf", ruido, *ffmpeg._VIDEO_ARGS, str(destino)]
    pr = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    assert pr.stdin is not None
    for t in range(n):
        bg = corrigir(placa_em(t))
        if sig > 0:
            bg = cv2.GaussianBlur(bg, (0, 0), sig)
        al = alfa[t].astype(np.float32)[..., None] / 255.0
        fg, bgf = pers[t].astype(np.float32), bg.astype(np.float32)
        if wrap > 0:
            bg_borr = cv2.GaussianBlur(bgf, (0, 0), 12)
            dentro = cv2.GaussianBlur(alfa[t], (0, 0), 4).astype(np.float32)[..., None] / 255.0
            borda = np.clip(al * (1.0 - dentro) * 2.0, 0, 1) * wrap
            fg = fg * (1 - borda) + bg_borr * borda
        pr.stdin.write(np.clip(fg * al + bgf * (1 - al), 0, 255).astype(np.uint8).tobytes())
    pr.stdin.close()
    if pr.wait() != 0:
        raise ffmpeg.FfmpegError("a composição em camadas não conseguiu gravar o vídeo")
    info["area_personagem"] = round(float((alfa > 127).mean()), 4)
    return info
