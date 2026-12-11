# ruff: noqa: E501
"""Acabamento local da prova 19 (grátis). Partes:
  voz     voz de IA convertida (Seed-VC) -> 44,1 kHz, duração EXATA da entrada (apad+atrim), fundo recolocado
  lado    três colunas: original do especialista | um modelo só (medico_bar_v2_480_4p) | camadas; folha de 8 quadros
  fundo   faixa do fundo ao longo do tempo (quadros 0,16,...) e medida de movimento (fundo.py) do vídeo final
  bordas  folha de recortes ampliados (cabelo, mão) por método de recorte, no mesmo quadro
Uso: python -m uv run --extra bancada python bancada/placa/camadas/finalizar19.py voz|lado|fundo|bordas [args]
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[3]
P19 = RAIZ / "dados" / "insumos" / "prova19"
C = P19 / "camadas"
BRUTO = C / "bruto"
B18 = RAIZ / "dados" / "insumos" / "prova18" / "b" / "bruto"
FF = Path(r"C:\Users\amand\tools\ffmpeg\bin")
ORIGINAL = RAIZ / "dados" / "insumos" / "prova16" / "renan5_720.mp4"
UM_MODELO = RAIZ / "dados" / "insumos" / "prova17" / "medico_bar_v2_480_4p.mp4"
FONTE = "C\\:/Windows/Fonts/arialbd.ttf"


def ff(*args: str) -> None:
    subprocess.run([str(FF / "ffmpeg.exe"), "-y", "-loglevel", "error", *args], check=True)


def dur(p: Path) -> float:
    r = subprocess.run([str(FF / "ffprobe.exe"), "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(p)], capture_output=True, text=True)
    return float(r.stdout.strip())


def amostras(p: Path) -> tuple[int, int]:
    r = subprocess.run([str(FF / "ffprobe.exe"), "-v", "error", "-select_streams", "a:0", "-show_entries", "stream=duration_ts,sample_rate",
                        "-of", "json", str(p)], capture_output=True, text=True)
    s = json.loads(r.stdout)["streams"][0]
    return int(s["duration_ts"]), int(s["sample_rate"])


def voz() -> None:
    out = P19 / "voz"
    res = {}
    for n in ("renan5", "renan30"):
        bruto = BRUTO / f"{n}_voz_dono_ia_bruto.wav"
        if not bruto.exists():
            res[n] = "sem arquivo convertido"
            continue
        fonte, fundo = B18 / f"{n}_voz.wav", B18 / f"{n}_fundo.wav"
        n_fonte, sr = amostras(fonte)
        alinhado = BRUTO / f"{n}_voz_ia_alinhado.wav"
        ff("-i", str(bruto), "-af", f"aresample={sr},apad,atrim=end_sample={n_fonte}", "-ac", "1", "-ar", str(sr), "-c:a", "pcm_s16le", str(alinhado))
        final = out / f"{n}_voz_ia.wav"
        ff("-i", str(alinhado), "-i", str(fundo), "-filter_complex", f"[1:a]aformat=channel_layouts=mono,aresample={sr}[f];[0:a][f]amix=inputs=2:duration=first:normalize=0[m]",
           "-map", "[m]", "-ac", "2", "-ar", str(sr), "-c:a", "pcm_s16le", str(final))  # estéreo como a entrada
        n_final, _ = amostras(final)
        res[n] = {"amostras_entrada": n_fonte, "amostras_saida": n_final, "igual": n_final == n_fonte, "sr": sr,
                  "duracao_bruta_s": round(dur(bruto), 4), "duracao_final_s": round(n_final / sr, 4)}
    med = BRUTO / "voz_ia_medidas.json"
    if med.exists():
        res["semelhanca"] = json.loads(med.read_text(encoding="utf-8"))
    (out / "voz_ia_resumo.json").write_text(json.dumps(res, indent=1, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(res, indent=1, ensure_ascii=False))


def lado(camadas: Path, prefixo: Path) -> None:
    def col(i: int, rot: str) -> str:
        return (f"[{i}:v]fps=30,scale=540:960:force_original_aspect_ratio=increase,crop=540:960,setsar=1,"
                f"drawtext=fontfile='{FONTE}':text='{rot}':x=10:y=10:fontsize=20:fontcolor=white:box=1:boxcolor=black@0.6:boxborderw=6[c{i}]")
    fc = ";".join([col(0, "ORIGINAL (ESPECIALISTA)"), col(1, "IA - UM MODELO SO"), col(2, "IA - CAMADAS (FUNDO GERADO)")]) + ";[c0][c1][c2]hstack=inputs=3:shortest=1[v]"
    lado_mp4 = prefixo.with_name(prefixo.name + "_lado.mp4")
    ff("-i", str(ORIGINAL), "-i", str(UM_MODELO), "-i", str(camadas), "-filter_complex", fc, "-map", "[v]", "-map", "0:a?", "-c:v", "libx264", "-crf", "18",
       "-pix_fmt", "yuv420p", "-c:a", "aac", "-shortest", str(lado_mp4))
    ff("-i", str(camadas), "-vf", "fps=8/5,scale=360:-2,tile=4x2", "-frames:v", "1", "-q:v", "3", str(prefixo.with_name(prefixo.name + "_folha.jpg")))
    print("pronto", lado_mp4)


def fundo(video: Path, saida_jpg: Path) -> None:
    ff("-i", str(video), "-vf", "select='not(mod(n\\,30))',scale=360:-2,crop=360:300:0:0,tile=5x1", "-frames:v", "1", str(saida_jpg))
    r = subprocess.run(["python", "-m", "uv", "run", "--no-project", "--with", "av==17.0.0", "--with", "numpy", "python", "-I",
                        str(RAIZ / "bancada" / "placa" / "wananimate" / "fundo.py"), str(video)], capture_output=True, text=True, cwd=str(RAIZ))
    print(r.stdout.strip().splitlines()[-1] if r.stdout.strip() else r.stderr[-800:])


if __name__ == "__main__":
    acao = sys.argv[1]
    if acao == "voz":
        voz()
    elif acao == "lado":
        lado(Path(sys.argv[2]), Path(sys.argv[3]))
    elif acao == "fundo":
        fundo(Path(sys.argv[2]), Path(sys.argv[3]))


def bordas(saida: Path, quadros: list[int], videos: list[tuple[str, Path]], sam_man: Path, sam_mesa: Path | None = None, cheio: bool = False) -> None:
    """Folha de bordas: para cada método, recortes ampliados 2× do topo da cabeça (cabelo) e da mão mais perto da lente."""
    import av
    import cv2
    import numpy as np
    d = np.load(sam_man)
    m = max((d[k] for k in d.files), key=lambda x: (x > 127).mean())
    mesa = None
    if sam_mesa is not None:
        dm = np.load(sam_mesa)
        mesa = max((dm[k] for k in dm.files), key=lambda x: (x > 127).mean())
    linhas = []
    for t in quadros:
        mk = cv2.resize(m[t], (1080, 1920)) > 127
        ys, xs = np.nonzero(mk)
        topo = ys.min()
        cx = int(xs[ys < topo + 60].mean())
        caixas = {"cabelo": (max(0, cx - 160), max(0, topo - 60), 320, 240)}
        # mão: ponto da máscara mais à direita/baixo na metade de baixo (gesto perto da lente)
        sel = ys > 1100
        if sel.any():
            i = np.argmax(xs[sel] + 0.3 * ys[sel])
            hx, hy = int(xs[sel][i]), int(ys[sel][i])
            caixas["mao"] = (min(1080 - 320, max(0, hx - 220)), min(1920 - 240, max(0, hy - 160)), 320, 240)
        if mesa is not None:  # borda de cima da mesa, a 15% da largura (ao lado do braço)
            mm = cv2.resize(mesa[t], (1080, 1920)) > 127
            col = np.nonzero(mm[:, 160])[0]
            if len(col):
                caixas["mesa"] = (0, max(0, min(1920 - 240, int(col.min()) - 120)), 320, 240)
        linha = []
        for rot, v in videos:
            with av.open(str(v)) as c:
                for i, q in enumerate(c.decode(video=0)):
                    if i == t:
                        img = q.to_ndarray(format="rgb24")
                        break
            if img.shape[:2] != (1920, 1080):
                img = cv2.resize(img, (1080, 1920))
            pecas = []
            for nome, (x, y, w, h) in caixas.items():
                p = img[y:y + h, x:x + w].copy()
                if not cheio:  # cheio = pixels 1:1, sem ampliar
                    p = cv2.resize(p, (480, 360), interpolation=cv2.INTER_CUBIC)
                cv2.putText(p, f"{rot} | {nome} | q{t}", (6, 18), cv2.FONT_HERSHEY_SIMPLEX, 0.45, (255, 255, 0), 2)
                pecas.append(p)
            linha.append(np.vstack(pecas))
        linhas.append(np.hstack(linha))
    folha = np.vstack(linhas)
    ok, buf = cv2.imencode(".jpg", cv2.cvtColor(folha, cv2.COLOR_RGB2BGR), [cv2.IMWRITE_JPEG_QUALITY, 88])
    saida.write_bytes(buf.tobytes())  # imencode + write_bytes: o OpenCV não abre caminho com acento
    print("pronto", saida, folha.shape)


if __name__ == "__main__" and sys.argv[1] == "bordas":
    # bordas <saida.jpg> <sam_man.npz> <q1,q2> <rot1=video1> ... [--mesa sam_mesa.npz] [--cheio]
    args = sys.argv[5:]
    mesa_npz = Path(args[args.index("--mesa") + 1]) if "--mesa" in args else None
    vids = [x for i, x in enumerate(args) if "=" in x and not (i > 0 and args[i - 1] == "--mesa")]
    bordas(Path(sys.argv[2]), [int(x) for x in sys.argv[4].split(",")], [(x.split("=", 1)[0], Path(x.split("=", 1)[1])) for x in vids],
           Path(sys.argv[3]), mesa_npz, "--cheio" in args)
