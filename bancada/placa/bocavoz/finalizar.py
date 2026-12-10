# ruff: noqa: E501
"""Tratamento local da prova 18-B (depois que a máquina já foi apagada; custo zero).

1. Voz: cada `*_voz_dono_*_bruto.wav` vai a 44,1 kHz, tem a duração conferida contra a fonte
   (diferença em ms gravada), é alinhada à duração exata e misturada com o fundo separado (se houver).
2. Vídeo: cada saída dos corretores ganha o áudio certo (original do Dr. Renan ou voz convertida),
   versão lado a lado (antes do corretor | depois) e folha com a boca ampliada em 6 instantes.
3. Medidas: medir_boca.py contra o ORIGINAL renan5_720.mp4 e medir_identidade.py contra base_medico.png,
   também nos vídeos "antes" (linha de base).
Uso: python -m uv run --extra bancada --with mediapipe python bancada/placa/bocavoz/finalizar.py [--final tao_medico1080_voz] [--sem-medidas]
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

import cv2
import numpy as np

RAIZ = Path(__file__).resolve().parents[3]
B = RAIZ / "dados" / "insumos" / "prova18" / "b"
ENT = B / "in"
BRUTO = B / "bruto"
MED = B / "medidas"
ORIGINAL = RAIZ / "dados" / "insumos" / "prova16" / "renan5_720.mp4"
BASE = ENT / "base_medico.png"
FF = Path(r"C:\Users\amand\tools\ffmpeg\bin")
YUNET = RAIZ / "dados" / "modelos" / "opencv_zoo" / "face_detection_yunet_2023mar.onnx"
INSTANTES = [0.4, 1.2, 2.0, 2.8, 3.6, 4.4]


def ff(*args: str) -> None:
    subprocess.run([str(FF / "ffmpeg.exe"), "-y", "-loglevel", "error", *args], check=True)


def dur(p: Path) -> float:
    r = subprocess.run([str(FF / "ffprobe.exe"), "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(p)],
                       capture_output=True, text=True)
    return float(r.stdout.strip())


def vozes() -> dict:
    res = {}
    for bruto in sorted(BRUTO.glob("*_voz_dono_*_bruto.wav")):
        n = "renan30" if bruto.name.startswith("renan30") else "renan5"
        fonte = ENT / f"{n}.wav"
        d_fonte, d_bruto = dur(fonte), dur(bruto)
        final = B / bruto.name.replace("_bruto", "")
        fundo = BRUTO / f"{n}_fundo.wav"
        alinhado = BRUTO / bruto.name.replace("_bruto", "_alinhado")
        ff("-i", str(bruto), "-af", f"aresample=44100,apad,atrim=0:{d_fonte}", "-ac", "1", "-ar", "44100", str(alinhado))
        if fundo.exists():
            ff("-i", str(alinhado), "-i", str(fundo), "-filter_complex", "[1:a]aformat=channel_layouts=mono,aresample=44100[f];[0:a][f]amix=inputs=2:duration=first:normalize=0[m]",
               "-map", "[m]", "-ac", "1", "-ar", "44100", str(final))
        else:
            ff("-i", str(alinhado), "-c:a", "pcm_s16le", str(final))
        res[final.name] = {"duracao_fonte_s": round(d_fonte, 4), "duracao_bruta_s": round(d_bruto, 4),
                           "diferenca_bruta_ms": round((d_bruto - d_fonte) * 1000, 1),
                           "duracao_final_s": round(dur(final), 4), "fundo_misturado": fundo.exists()}
    return res


# saída -> (vídeo antes, áudio final)
def planos() -> dict:
    voz5 = B / "renan5_voz_dono_seedvc.wav"
    mapa = {}
    for p in sorted(BRUTO.glob("*.mp4")):
        n = p.stem.replace("_tbdub", "")
        if n.startswith("tb_"):
            chave = n[3:]
        elif n.startswith("tao_"):
            chave = n[4:]
        else:
            continue
        antes = ENT / ("medico1080_25.mp4" if "1080" in chave else "bar480_25.mp4" if "bar" in chave else "medico480_25.mp4")
        audio = voz5 if chave.endswith("_voz") else ORIGINAL
        mapa[n] = (p, antes, audio)
    return mapa


def remontar(bruto: Path, audio: Path, final: Path) -> None:
    ff("-i", str(bruto), "-i", str(audio), "-map", "0:v:0", "-map", "1:a:0", "-c:v", "copy", "-c:a", "aac", "-b:a", "192k",
       "-t", "5", str(final))


def lado(antes: Path, depois: Path, final: Path) -> None:
    ff("-i", str(antes), "-i", str(depois), "-filter_complex",
       "[0:v]scale=-2:960,setsar=1[a];[1:v]scale=-2:960,setsar=1[b];[a][b]hstack=inputs=2[v]",
       "-map", "[v]", "-map", "1:a:0?", "-c:v", "libx264", "-crf", "16", "-pix_fmt", "yuv420p", "-c:a", "aac", "-t", "5", str(final))


def quadro(video: Path, t: float) -> np.ndarray:
    cap = cv2.VideoCapture(str(video))  # o FFmpeg do OpenCV abre caminho com acento
    cap.set(cv2.CAP_PROP_POS_MSEC, t * 1000)
    ok, img = cap.read()
    cap.release()
    if not ok:
        raise RuntimeError(f"sem quadro em {t}s de {video.name}")
    return img


def caixa_boca(img: np.ndarray) -> tuple[int, int, int]:
    h, w = img.shape[:2]
    # lido como bytes: o OpenCV não abre caminho com acento ("VÍDEOS") no Windows
    det = cv2.FaceDetectorYN.create("onnx", np.frombuffer(YUNET.read_bytes(), np.uint8), np.zeros(0, np.uint8), (w, h), 0.6, 0.3, 5000)
    _, faces = det.detect(img)
    if faces is None or len(faces) == 0:
        return w // 2, int(h * 0.45), w // 6
    f = max(faces, key=lambda r: r[2] * r[3])
    bd, be = f[10:12], f[12:14]  # cantos da boca
    cx, cy = (bd + be) / 2
    lado_ = max(48, int(np.linalg.norm(bd - be) * 1.5))
    return int(cx), int(cy), lado_


def folha_boca(antes: Path, depois: Path, destino: Path) -> None:
    linhas = []
    for t in INSTANTES:
        a = quadro(antes, t)
        d = quadro(depois, t)
        if d.shape[:2] != a.shape[:2]:
            d = cv2.resize(d, (a.shape[1], a.shape[0]), interpolation=cv2.INTER_AREA)
        cx, cy, s = caixa_boca(a)
        x0, y0 = max(0, cx - s // 2), max(0, cy - s // 2)
        tiles = []
        for img in (a, d):
            c = img[y0:y0 + s, x0:x0 + s]
            c = cv2.resize(c, (320, 320), interpolation=cv2.INTER_LANCZOS4)
            tiles.append(c)
        linha = np.concatenate([tiles[0], np.full((320, 6, 3), 255, np.uint8), tiles[1]], 1)
        cv2.putText(linha, f"{t:.1f}s", (6, 22), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 255, 255), 2)
        linhas.append(linha)
    topo = np.full((34, linhas[0].shape[1], 3), 30, np.uint8)
    cv2.putText(topo, f"ANTES (esq.)  x  DEPOIS (dir.): {depois.stem}", (6, 24), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 1)
    folha = np.concatenate([topo, *linhas], 0)
    destino.write_bytes(cv2.imencode(".jpg", folha, [cv2.IMWRITE_JPEG_QUALITY, 92])[1].tobytes())


def medir(nome: str, video: Path) -> dict:
    py = sys.executable
    out = MED / nome
    r = subprocess.run([py, str(RAIZ / "bancada" / "medir_boca.py"), "--original", str(ORIGINAL), "--gerado", str(video), "--saida", str(out)],
                       capture_output=True, text=True, encoding="utf-8", errors="replace")
    res: dict = {}
    try:
        j = json.loads((out / "resultado.json").read_text(encoding="utf-8"))
        rj, ab = j["ritmo_jaw_open"], j["abertura_labios_internos"]
        res["boca"] = {"veredito": j["veredito"], "jaw_corr": rj.get("correlacao_na_defasagem"), "jaw_defasagem_s": rj.get("melhor_defasagem_s"),
                       "jaw_amplitude": rj.get("razao_amplitude"), "labios_amplitude": ab.get("razao_amplitude"),
                       "rosto_px": j["gerado"].get("largura_rosto_px"), "avisos": j.get("avisos")}
    except Exception as e:  # noqa: BLE001
        res["boca"] = {"erro": repr(e)[:200], "saida": r.stdout[-500:] + r.stderr[-800:]}
    js = MED / f"{nome}_identidade.json"
    subprocess.run([py, str(RAIZ / "bancada" / "medir_identidade.py"), "--ref", str(BASE), "--alvo", str(video), "--json", str(js)],
                   capture_output=True, text=True, encoding="utf-8", errors="replace")
    try:
        res["identidade"] = next(iter(json.loads(js.read_text(encoding="utf-8")).values()))
    except Exception as e:  # noqa: BLE001
        res["identidade"] = {"erro": repr(e)[:200]}
    return res


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--final", help="saída escolhida para medico_voz_dono_final.mp4 (ex.: tao_medico1080_voz)")
    ap.add_argument("--sem-medidas", action="store_true")
    ap.add_argument("--so", nargs="*", help="só estas saídas (e linhas de base)")
    a = ap.parse_args()
    MED.mkdir(parents=True, exist_ok=True)
    rel: dict = {"vozes": vozes(), "videos": {}, "linha_de_base": {}}
    print(json.dumps(rel["vozes"], indent=1, ensure_ascii=False), flush=True)
    for nome, (bruto, antes, audio) in planos().items():
        if a.so and nome not in a.so:
            continue
        if not audio.exists():
            print(f"{nome}: falta o áudio {audio.name}; pulando", flush=True)
            continue
        final = B / f"{nome}.mp4"
        remontar(bruto, audio, final)
        lado(antes, final, B / f"{nome}_lado.mp4")
        folha_boca(antes, final, B / f"{nome}_boca.jpg")
        rel["videos"][nome] = {"antes": antes.name, "audio": audio.name}
        if not a.sem_medidas:
            rel["videos"][nome].update(medir(nome, final))
        print(nome, json.dumps(rel["videos"][nome], ensure_ascii=False), flush=True)
        (B / "finalizar.json").write_text(json.dumps(rel, indent=1, ensure_ascii=False), encoding="utf-8")
    if not a.sem_medidas:
        for antes in sorted({v["antes"] for v in rel["videos"].values()}):
            com_audio = MED / f"antes_{antes}"
            remontar(ENT / antes, ORIGINAL, com_audio)
            rel["linha_de_base"][antes] = medir("antes_" + Path(antes).stem, com_audio)
            print("antes", antes, json.dumps(rel["linha_de_base"][antes], ensure_ascii=False), flush=True)
    if a.final:
        src = B / f"{a.final}.mp4"
        (B / "medico_voz_dono_final.mp4").write_bytes(src.read_bytes())
        rel["final"] = a.final
    (B / "finalizar.json").write_text(json.dumps(rel, indent=1, ensure_ascii=False), encoding="utf-8")


if __name__ == "__main__":
    main()
