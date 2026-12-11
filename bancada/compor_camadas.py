# ruff: noqa: E501
"""Composição em camadas (R17, V1/V2): personagem recortado por cima de uma placa de fundo com movimento próprio.

Entradas (todas na geometria do quadro final 9:16):
  --personagem  vídeo do personagem (16 qps; ampliado pelo FlashVSR ou Lanczos; é redimensionado para 1080×1920)
  --alfa        recorte: um .npz com 'alpha' [N,H,W] uint8 (BiRefNet/RVM) e/ou as trilhas do SAM 3.1 (--sam-man / --sam-mesa)
  --placa       vídeo da placa de fundo (câmera parada), qualquer tamanho
  --imagem-placa  o quadro de onde a placa nasceu (para o registro com o fundo do personagem; opcional)
  --audio       vídeo/áudio com a voz (o original do especialista)
Passos:
  1. alfa final = recorte fino (BiRefNet ou RVM) só dentro da região do SAM ("man" + "table") dilatada, com o miolo do SAM
     garantido e mediana de 3 quadros no tempo (tira o tremido da borda);
  2. registro placa -> quadro 0 do personagem (SIFT só no fundo + semelhança RANSAC; reserva: geometria conhecida dos cortes);
  3. balanço da câmera: pontos só no FUNDO do vídeo do personagem (fora da máscara dilatada), fluxo LK quadro a quadro,
     semelhança RANSAC acumulada e suavizada; aplicada na placa (com a ampliação mínima para não aparecer borda, até 15%);
  4. cor da placa puxada para a do fundo original (média/desvio em Lab, 60%), desfoque da placa até a nitidez do fundo original,
     "light wrap" (a luz do fundo borrado entra 2-6 px na borda), composição;
  5. saída 1080×1920 a 30 qps (repetição de quadro, como a versão de um modelo só) ou, com --qps N, na cadência nativa N
     sem repetir quadro (a placa é lida 1:1; se tiver menos quadros, o último é segurado); grão igual por cima de tudo; voz.
Uso: python -m uv run --extra bancada python bancada/compor_camadas.py --personagem P.mp4 --placa F.mp4 --biref B.npz \
        --sam-man S1.npz --sam-mesa S2.npz --audio O.mp4 --saida X.mp4 [--metodo sam_biref|sam_rvm|sam] [--rvm R.npz]
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

import av
import cv2
import numpy as np

FF = Path(r"C:\Users\amand\tools\ffmpeg\bin")
LW, LH = 1080, 1920


def ler_video(caminho: Path, w: int = LW, h: int = LH) -> np.ndarray:
    qs = []
    with av.open(str(caminho)) as c:
        for q in c.decode(video=0):
            a = q.to_ndarray(format="rgb24")
            if a.shape[1] != w or a.shape[0] != h:
                a = cv2.resize(a, (w, h), interpolation=cv2.INTER_LANCZOS4 if a.shape[1] < w else cv2.INTER_AREA)
            qs.append(a)
    return np.stack(qs)


def ajustar(m: np.ndarray, n: int) -> np.ndarray:
    """Máscara [N,H,W] uint8 -> 1080×1920 e n quadros."""
    if m.shape[1:] != (LH, LW):
        m = np.stack([cv2.resize(x, (LW, LH), interpolation=cv2.INTER_LINEAR) for x in m])
    return m[:n]


def objeto_principal(trilha: Path, n: int, regiao: str) -> np.ndarray | None:
    """Escolhe na trilha do SAM o objeto certo: 'man' = maior e mais central; 'table' = maior na parte de baixo."""
    d = np.load(trilha)
    melhor, nota = None, -1.0
    for k in d.files:
        m = d[k]
        area = (m > 127).mean(axis=(1, 2))
        ys, xs = np.nonzero(m[len(m) // 2] > 127)
        if len(xs) == 0:
            continue
        cx, cy = xs.mean() / m.shape[2], ys.mean() / m.shape[1]
        if regiao == "man":
            s = area.mean() * (1.0 - abs(cx - 0.5)) * (area > 0.01).mean()
        else:
            s = area.mean() * (cy > 0.6) * (area > 0.005).mean()
        if s > nota:
            melhor, nota = m, s
    return None if melhor is None else ajustar(melhor, n)


def montar_alfa(a, n: int) -> tuple[np.ndarray, dict]:
    info: dict = {"metodo": a.metodo}
    man = objeto_principal(Path(a.sam_man), n, "man") if a.sam_man else None
    mesa = objeto_principal(Path(a.sam_mesa), n, "table") if a.sam_mesa else None
    info["sam_man"] = man is not None
    info["sam_mesa"] = mesa is not None
    fino = None
    if a.metodo in ("sam_biref", "biref") and a.biref:
        fino = ajustar(np.load(a.biref)["alpha"], n)
    elif a.metodo in ("sam_rvm", "rvm") and a.rvm:
        fino = ajustar(np.load(a.rvm)["alpha"], n)
    k_reg = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (41, 41))
    k_miolo = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (19, 19))
    k_mesa = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5))
    saida = np.zeros((n, LH, LW), np.uint8)
    for t in range(n):
        core = np.zeros((LH, LW), np.uint8)
        if man is not None:
            core = np.maximum(core, (man[t] > 127).astype(np.uint8) * 255)
        if mesa is not None:
            core = np.maximum(core, (mesa[t] > 127).astype(np.uint8) * 255)
        if fino is None:  # só SAM: borda dura suavizada
            al = cv2.GaussianBlur(core, (0, 0), 2.0)
        else:
            f = fino[t]
            if man is not None or mesa is not None:
                regiao = cv2.dilate(core, k_reg)
                f = (f.astype(np.uint16) * (regiao > 0)).astype(np.uint8)
                miolo = np.zeros_like(core)
                if man is not None:
                    miolo = cv2.erode((man[t] > 127).astype(np.uint8) * 255, k_miolo)
                if mesa is not None:  # a mesa tem borda reta: o SAM basta, com 1,5 px de suavização
                    miolo = np.maximum(miolo, cv2.GaussianBlur(cv2.erode((mesa[t] > 127).astype(np.uint8) * 255, k_mesa), (0, 0), 1.5))
                f = np.maximum(f, miolo)
            al = f
        saida[t] = al
    # mediana de 3 quadros no tempo (tremido de borda de quem recorta quadro a quadro)
    if n >= 3 and fino is not None and a.metodo != "sam_rvm":
        med = saida.copy()
        med[1:-1] = np.median(np.stack([saida[:-2], saida[1:-1], saida[2:]]), axis=0).astype(np.uint8)
        saida = med
    info["area_media"] = round(float((saida > 127).mean()), 4)
    return saida, info


def mascara_fundo(alfa: np.ndarray, escala: float) -> np.ndarray:
    """Onde é fundo com folga (fora da máscara dilatada), na resolução reduzida."""
    k = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (61, 61))
    m = cv2.dilate((alfa > 20).astype(np.uint8), k)
    m = cv2.resize(m, None, fx=escala, fy=escala, interpolation=cv2.INTER_NEAREST)
    return (m == 0).astype(np.uint8)


def para_3x3(m: np.ndarray) -> np.ndarray:
    return np.vstack([m, [0, 0, 1]])


def medir_camera(pers: np.ndarray, alfa: np.ndarray, sigma: float) -> tuple[list[np.ndarray], dict]:
    """Semelhança acumulada (quadro 0 -> quadro t) a partir de pontos do fundo; suavizada no tempo."""
    esc = 0.5
    cinza = [cv2.cvtColor(cv2.resize(q, None, fx=esc, fy=esc, interpolation=cv2.INTER_AREA), cv2.COLOR_RGB2GRAY) for q in pers]
    acc = np.eye(3)
    params = [(0.0, 0.0, 0.0, 0.0)]  # tx, ty, ângulo, log(escala) do acumulado
    inl = []
    for t in range(1, len(cinza)):
        mf = mascara_fundo(alfa[t - 1], esc) * 255
        p0 = cv2.goodFeaturesToTrack(cinza[t - 1], maxCorners=600, qualityLevel=0.01, minDistance=8, mask=mf)
        m = np.eye(2, 3)
        if p0 is not None and len(p0) >= 12:
            p1, st, _ = cv2.calcOpticalFlowPyrLK(cinza[t - 1], cinza[t], p0, None, winSize=(21, 21), maxLevel=3)
            ok = st.ravel() == 1
            if ok.sum() >= 10:
                est, mk = cv2.estimateAffinePartial2D(p0[ok], p1[ok], method=cv2.RANSAC, ransacReprojThreshold=1.5)
                if est is not None:
                    m = est
                    inl.append(int(mk.sum()))
        m = m.copy()
        m[:, 2] /= esc  # volta para pixels de 1080×1920
        acc = para_3x3(m) @ acc
        s = float(np.sqrt(acc[0, 0] ** 2 + acc[1, 0] ** 2))
        params.append((acc[0, 2], acc[1, 2], float(np.arctan2(acc[1, 0], acc[0, 0])), float(np.log(s))))
    p = np.array(params)
    if sigma > 0:
        from numpy import convolve
        r = int(3 * sigma)
        k = np.exp(-0.5 * (np.arange(-r, r + 1) / sigma) ** 2)
        k /= k.sum()
        pp = np.pad(p, ((r, r), (0, 0)), mode="edge")
        p = np.stack([convolve(pp[:, i], k, mode="valid") for i in range(4)], axis=1)
    mats = []
    for tx, ty, ang, ls in p:
        s = np.exp(ls)
        mats.append(np.array([[s * np.cos(ang), -s * np.sin(ang), tx], [s * np.sin(ang), s * np.cos(ang), ty], [0, 0, 1]]))
    info = {"pontos_inliers_medios": round(float(np.mean(inl)) if inl else 0, 1),
            "desloc_max_px": round(float(np.abs(p[:, :2]).max()), 1), "giro_max_graus": round(float(np.degrees(np.abs(p[:, 2]).max())), 2),
            "escala_min_max": [round(float(np.exp(p[:, 3].min())), 4), round(float(np.exp(p[:, 3].max())), 4)]}
    return mats, info


def registro_geometrico(pw: int, ph: int) -> np.ndarray:
    """Reserva: placa (pw×ph, nascida de fundo_bar_limpo 1536×2752 cortado 1536×2731 a partir de y=10) -> quadro 1080×1920
    (personagem nascido de base_medico_bar 1536×2752: escala 0,3125, corte de 14 px em cima, 6 px de cada lado, ×1080/468)."""
    placa_para_base = np.array([[1536 / pw, 0, 0], [0, 2731 / ph, 10], [0, 0, 1]])
    base_para_480 = np.array([[0.3125, 0, -6], [0, 0.3125, -14], [0, 0, 1]])
    k = LW / 468
    para_1080 = np.array([[k, 0, 0], [0, k, 0], [0, 0, 1]])
    return para_1080 @ base_para_480 @ placa_para_base


def registro_sift(placa0: np.ndarray, pers0: np.ndarray, alfa0: np.ndarray) -> tuple[np.ndarray | None, int]:
    g1 = cv2.cvtColor(placa0, cv2.COLOR_RGB2GRAY)
    g2 = cv2.cvtColor(pers0, cv2.COLOR_RGB2GRAY)
    m2 = mascara_fundo(alfa0, 1.0) * 255
    sift = cv2.SIFT_create(4000)
    k1, d1 = sift.detectAndCompute(g1, None)
    k2, d2 = sift.detectAndCompute(g2, m2)
    if d1 is None or d2 is None:
        return None, 0
    pares = cv2.BFMatcher().knnMatch(d1, d2, k=2)
    bons = [m for m, n in (p for p in pares if len(p) == 2) if m.distance < 0.75 * n.distance]
    if len(bons) < 12:
        return None, len(bons)
    a = np.float32([k1[m.queryIdx].pt for m in bons])
    b = np.float32([k2[m.trainIdx].pt for m in bons])
    est, mk = cv2.estimateAffinePartial2D(a, b, method=cv2.RANSAC, ransacReprojThreshold=4.0)
    return (None if est is None else para_3x3(est)), int(mk.sum()) if mk is not None else 0


def zoom_minimo(mats: list[np.ndarray], reg: np.ndarray, pw: int, ph: int) -> float:
    """Menor ampliação (em torno do centro do quadro, até 1,15) que deixa a placa cobrindo o quadro em todos os tempos."""
    cantos = np.array([[0, 0, 1], [LW, 0, 1], [0, LH, 1], [LW, LH, 1]], float).T
    c = np.array([[1, 0, LW / 2], [0, 1, LH / 2], [0, 0, 1]])
    ci = np.linalg.inv(c)
    for z in np.arange(1.0, 1.151, 0.005):
        zm = c @ np.diag([z, z, 1]) @ ci
        ok = True
        for m in mats:
            tot = m @ zm @ reg  # placa -> quadro t
            p = np.linalg.inv(tot) @ cantos
            p = p[:2] / p[2]
            if p[0].min() < 0 or p[1].min() < 0 or p[0].max() > pw or p[1].max() > ph:
                ok = False
                break
        if ok:
            return float(z)
    return 1.15


def estat_lab(imgs: list[np.ndarray], masks: list[np.ndarray]) -> tuple[np.ndarray, np.ndarray]:
    px = []
    for im, mk in zip(imgs, masks, strict=True):
        lab = cv2.cvtColor(im, cv2.COLOR_RGB2LAB).reshape(-1, 3).astype(np.float32)
        px.append(lab[mk.reshape(-1) > 0][::7])
    x = np.concatenate(px)
    return x.mean(0), x.std(0) + 1e-3


def nitidez(img: np.ndarray, mk: np.ndarray) -> float:
    g = cv2.cvtColor(img, cv2.COLOR_RGB2GRAY).astype(np.float32)
    lap = cv2.Laplacian(g, cv2.CV_32F)
    return float(lap[mk > 0].var())


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--personagem", required=True)
    ap.add_argument("--placa", required=True)
    ap.add_argument("--sam-man")
    ap.add_argument("--sam-mesa")
    ap.add_argument("--biref")
    ap.add_argument("--rvm")
    ap.add_argument("--metodo", default="sam_biref", choices=["sam_biref", "sam_rvm", "sam", "biref", "rvm"])
    ap.add_argument("--audio", required=True)
    ap.add_argument("--saida", required=True)
    ap.add_argument("--registro", default="auto", choices=["auto", "sift", "geometrico"])
    ap.add_argument("--cor", type=float, default=0.6, help="quanto puxar a cor da placa para a do fundo original (0-1)")
    ap.add_argument("--wrap", type=float, default=0.45, help="força do light wrap")
    ap.add_argument("--grao", type=float, default=5.0, help="força do grão (filtro noise do FFmpeg, luma)")
    ap.add_argument("--suavizar", type=float, default=1.0, help="sigma (quadros) da suavização do balanço medido")
    ap.add_argument("--desfoque", type=float, default=-1, help="sigma do desfoque da placa; -1 = automático (iguala a nitidez)")
    ap.add_argument("--qps", type=int, default=0, help="cadência nativa (ex.: 24): grava nela, sem repetir quadro; 0 = como antes (16 qps -> 30 por repetição)")
    ap.add_argument("--salvar-alfa", default="", help="grava o alfa final como .npz (para folhas)")
    a = ap.parse_args()
    info: dict = {"args": vars(a)}

    pers = ler_video(Path(a.personagem))
    n = len(pers)
    alfa, info["alfa"] = montar_alfa(a, n)
    if a.salvar_alfa:
        np.savez_compressed(a.salvar_alfa, alpha=alfa)
    mats, info["camera"] = medir_camera(pers, alfa, a.suavizar)

    with av.open(a.placa) as c:
        placa = [q.to_ndarray(format="rgb24") for q in c.decode(video=0)]
    ph, pw = placa[0].shape[:2]
    info["placa"] = {"quadros": len(placa), "tamanho": [pw, ph]}
    reg_g = registro_geometrico(pw, ph)
    reg_s, inl = registro_sift(placa[0], pers[0], alfa[0])
    info["registro_sift_inliers"] = inl
    reg = reg_g
    if a.registro == "sift" or (a.registro == "auto" and reg_s is not None and inl >= 40):
        reg = reg_s
        info["registro"] = "sift"
    else:
        info["registro"] = "geometrico"
    info["registro_matriz"] = np.round(reg, 4).tolist()
    z = zoom_minimo(mats, reg, pw, ph)
    info["zoom_placa"] = round(z, 3)
    c0 = np.array([[1, 0, LW / 2], [0, 1, LH / 2], [0, 0, 1]])
    zm = c0 @ np.diag([z, z, 1]) @ np.linalg.inv(c0)

    def placa_em(t: int) -> np.ndarray:
        tot = mats[t] @ zm @ reg
        return cv2.warpAffine(placa[min(t, len(placa) - 1)], tot[:2], (LW, LH), flags=cv2.INTER_LANCZOS4, borderMode=cv2.BORDER_REFLECT)

    # cor e nitidez: fundo original (fora da máscara) x placa no mesmo lugar
    amostra = list(range(0, n, max(1, n // 8)))
    mks = [mascara_fundo(alfa[t], 1.0) for t in amostra]
    m_o, s_o = estat_lab([pers[t] for t in amostra], mks)
    pl_am = [placa_em(t) for t in amostra]
    m_p, s_p = estat_lab(pl_am, mks)
    info["lab_fundo_original"] = [np.round(m_o, 1).tolist(), np.round(s_o, 1).tolist()]
    info["lab_placa"] = [np.round(m_p, 1).tolist(), np.round(s_p, 1).tolist()]
    alvo_m = m_p + a.cor * (m_o - m_p)
    alvo_s = s_p + a.cor * (s_o - s_p)

    def corrigir(img: np.ndarray) -> np.ndarray:
        lab = cv2.cvtColor(img, cv2.COLOR_RGB2LAB).astype(np.float32)
        lab = (lab - m_p) / s_p * alvo_s + alvo_m
        return cv2.cvtColor(np.clip(lab, 0, 255).astype(np.uint8), cv2.COLOR_LAB2RGB)

    n_o = float(np.mean([nitidez(pers[t], mk) for t, mk in zip(amostra, mks, strict=True)]))
    if a.desfoque >= 0:
        sig = a.desfoque
    else:
        sig, melhor = 0.0, 1e9
        for s_ in np.arange(0.0, 4.01, 0.25):
            v = np.mean([nitidez(cv2.GaussianBlur(corrigir(p), (0, 0), s_) if s_ > 0 else corrigir(p), mk) for p, mk in zip(pl_am[:4], mks[:4], strict=True)])
            d = abs(np.log((v + 1) / (n_o + 1)))
            if d < melhor:
                sig, melhor = float(s_), d
    info["nitidez_fundo_original"] = round(n_o, 1)
    info["desfoque_placa_sigma"] = sig

    saida = Path(a.saida)
    qps_in = a.qps or 16
    tmp = saida.with_name(saida.stem + f"_{qps_in}qps.mp4")
    cmd = [str(FF / "ffmpeg.exe"), "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{LW}x{LH}", "-r", str(qps_in),
           "-i", "-", "-c:v", "libx264", "-crf", "10", "-preset", "medium", "-pix_fmt", "yuv420p", str(tmp)]
    pr = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    for t in range(n):
        bg = corrigir(placa_em(t))
        if sig > 0:
            bg = cv2.GaussianBlur(bg, (0, 0), sig)
        al = alfa[t].astype(np.float32)[..., None] / 255.0
        fg = pers[t].astype(np.float32)
        bgf = bg.astype(np.float32)
        if a.wrap > 0:  # light wrap: fundo bem borrado entra na borda interna do recorte
            bg_borr = cv2.GaussianBlur(bgf, (0, 0), 12)
            dentro = cv2.GaussianBlur(alfa[t], (0, 0), 4).astype(np.float32)[..., None] / 255.0
            borda = np.clip(al * (1.0 - dentro) * 2.0, 0, 1) * a.wrap
            fg = fg * (1 - borda) + bg_borr * borda
        comp = fg * al + bgf * (1 - al)
        pr.stdin.write(np.clip(comp, 0, 255).astype(np.uint8).tobytes())
    pr.stdin.close()
    pr.wait()
    # (sem --qps) 16 -> 30 qps por repetição (sem inventar quadro), grão temporal igual nas duas camadas, voz original
    ruido = f"noise=c0s={a.grao:g}:c0f=t+u:c1s={a.grao / 3:g}:c1f=t+u:c2s={a.grao / 3:g}:c2f=t+u" if a.grao > 0 else ""
    # com --qps: cadência nativa, nenhum quadro repetido nem inventado
    vf = (ruido or "null") if a.qps else "fps=30" + ("," + ruido if ruido else "")
    subprocess.run([str(FF / "ffmpeg.exe"), "-y", "-loglevel", "error", "-i", str(tmp), "-i", a.audio, "-map", "0:v:0", "-map", "1:a:0",
                    "-vf", vf, "-c:v", "libx264", "-crf", "16", "-preset", "medium", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k",
                    "-shortest", str(saida)], check=True)
    saida.with_suffix(".json").write_text(json.dumps(info, indent=1, ensure_ascii=False), encoding="utf-8")
    print(json.dumps({k: v for k, v in info.items() if k != "args"}, ensure_ascii=False))


if __name__ == "__main__":
    sys.exit(main())
