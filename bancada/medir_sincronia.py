# ruff: noqa: E501
"""Mede a sincronia áudio↔boca com o SyncNet original (joonson/syncnet_python, MIT).

Imprime por vídeo: atraso (quadros a 25 qps e ms), LSE-C (confiança, maior é melhor),
LSE-D (distância mínima, menor é melhor) e quantos trechos de rosto foram achados.
Roda em CPU (usa GPU se houver). Nada sai desta máquina.

Preparação (uma vez), código e pesos ficam em dados/ferramentas/ (fora do git):
    git clone --depth 1 https://github.com/joonson/syncnet_python dados/ferramentas/syncnet_python
    pesos (endereços do download_model.sh do repositório):
      https://www.robots.ox.ac.uk/~vgg/software/lipsync/data/syncnet_v2.model -> data/syncnet_v2.model
      https://www.robots.ox.ac.uk/~vgg/software/lipsync/data/sfd_face.pth   -> detectors/s3fd/weights/sfd_face.pth

Uso (Git Bash, com ffmpeg no PATH):
    python -m uv run --extra bancada --with torch --with scipy --with python_speech_features \
        --with opencv-python --with tqdm python bancada/medir_sincronia.py VIDEO [VIDEO ...] [--json saida.jsonl]

O que foi adaptado em relação ao run_pipeline.py + run_syncnet.py originais
(o código baixado NÃO foi editado):
- O run_pipeline.py executa tudo ao ser importado, então o rastreio (track_shot) e o
  recorte (crop_video) foram reescritos aqui com a mesma lógica e os mesmos parâmetros
  padrão (detecção S3FD com escala 0,25 e confiança 0,9; IoU 0,5; até 25 falhas;
  rosto mínimo 100 px; recorte 224x224 com margem 0,40; mediana de 13 quadros).
- Sem detecção de cena (scenedetect): nossos clipes são tomada única de ~5 s, então o
  vídeo inteiro é tratado como uma cena só.
- min_track padrão = 100 quadros, como no original (> 4 s de rosto contínuo a 25 qps).
  Use --min-track 50 (valor do eval do LatentSync) se um clipe curto não der trecho.
- Temporários (quadros, recortes) ficam na pasta temporária do sistema: o OpenCV no
  Windows não abre caminhos com acento, e a pasta do projeto tem "VÍDEOS".
- O caminho do peso do S3FD é ajustado em tempo de execução (o original espera que o
  diretório atual seja a pasta do repositório).
- A distância mínima (LSE-D) é recalculada a partir das distâncias que evaluate() devolve
  (é o mesmo valor que o original só escreve no log).
- Com vários trechos de rosto, o resultado do vídeo é a média ponderada pelo número de
  quadros de cada trecho (o artigo do Wav2Lip faz média por trecho; aqui quase sempre há um só).
"""

from __future__ import annotations

import argparse
import glob
import json
import logging
import os
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from types import SimpleNamespace

RAIZ = Path(__file__).resolve().parent.parent
REPO_PADRAO = RAIZ / "dados" / "ferramentas" / "syncnet_python"
# O OpenCV no Windows não lê/grava caminhos com acento (a pasta do projeto tem "VÍDEOS"),
# então os temporários ficam na pasta temporária do sistema, que não tem acento.
TRABALHO_PADRAO = Path(tempfile.gettempdir()) / "fabrica_syncnet"
QPS = 25


def erro(msg: str) -> None:
    print(f"ERRO: {msg}", file=sys.stderr)
    sys.exit(1)


def rodar(cmd: list[str]) -> None:
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0:
        erro(f"o ffmpeg falhou ({' '.join(cmd[:4])} ...): {r.stderr.strip()[-400:]}")


def tem_audio(video: Path) -> bool:
    r = subprocess.run(
        ["ffprobe", "-v", "error", "-select_streams", "a", "-show_entries", "stream=codec_type", "-of", "csv=p=0", str(video)],
        capture_output=True, text=True,
    )
    return "audio" in r.stdout


def carregar_syncnet(repo: Path):
    if not (repo / "SyncNetInstance.py").exists():
        erro(f"não achei o SyncNet em {repo}. Baixe com: git clone --depth 1 https://github.com/joonson/syncnet_python \"{repo}\"")
    peso_sync = repo / "data" / "syncnet_v2.model"
    peso_rosto = repo / "detectors" / "s3fd" / "weights" / "sfd_face.pth"
    for p in (peso_sync, peso_rosto):
        if not p.exists() or p.stat().st_size < 1_000_000:
            erro(f"falta o peso {p}. Baixe pelos endereços do download_model.sh (ver cabeçalho deste script).")
    sys.path.insert(0, str(repo))
    try:
        import detectors.s3fd as s3fd_mod  # noqa: PLC0415
        from SyncNetInstance import SyncNetInstance  # noqa: PLC0415
    except ImportError as e:
        erro(f"faltou biblioteca ({e}). Rode com: python -m uv run --extra bancada --with torch --with scipy --with python_speech_features --with opencv-python --with tqdm python bancada/medir_sincronia.py ...")
    s3fd_mod.PATH_WEIGHT = str(peso_rosto)
    return s3fd_mod.S3FD, SyncNetInstance, peso_sync


def iou(a, b) -> float:
    xa, ya, xb, yb = max(a[0], b[0]), max(a[1], b[1]), min(a[2], b[2]), min(a[3], b[3])
    inter = max(0, xb - xa) * max(0, yb - ya)
    area_a = (a[2] - a[0]) * (a[3] - a[1])
    area_b = (b[2] - b[0]) * (b[3] - b[1])
    return inter / float(area_a + area_b - inter)


def rastrear(faces, min_track: int, falhas: int = 25, min_rosto: int = 100):
    """Mesma lógica do track_shot do run_pipeline.py."""
    import numpy as np  # noqa: PLC0415
    from scipy.interpolate import interp1d  # noqa: PLC0415

    trilhas = []
    while True:
        trilha = []
        for quadro in faces:
            for face in list(quadro):
                if not trilha:
                    trilha.append(face)
                    quadro.remove(face)
                elif face["frame"] - trilha[-1]["frame"] <= falhas:
                    if iou(face["bbox"], trilha[-1]["bbox"]) > 0.5:
                        trilha.append(face)
                        quadro.remove(face)
                        continue
                else:
                    break
        if not trilha:
            break
        if len(trilha) > min_track:
            num = np.array([f["frame"] for f in trilha])
            caixas = np.array([np.array(f["bbox"]) for f in trilha])
            todos = np.arange(num[0], num[-1] + 1)
            interp = np.stack([interp1d(num, caixas[:, j])(todos) for j in range(4)], axis=1)
            if max(np.mean(interp[:, 2] - interp[:, 0]), np.mean(interp[:, 3] - interp[:, 1])) > min_rosto:
                trilhas.append({"frame": todos, "bbox": interp})
    return trilhas


def recortar(trilha, quadros: list[str], audio_wav: Path, saida: Path, margem: float = 0.40) -> None:
    """Mesma lógica do crop_video do run_pipeline.py."""
    import cv2  # noqa: PLC0415
    import numpy as np  # noqa: PLC0415
    from scipy import signal  # noqa: PLC0415

    s = signal.medfilt([max(d[3] - d[1], d[2] - d[0]) / 2 for d in trilha["bbox"]], kernel_size=13)
    y = signal.medfilt([(d[1] + d[3]) / 2 for d in trilha["bbox"]], kernel_size=13)
    x = signal.medfilt([(d[0] + d[2]) / 2 for d in trilha["bbox"]], kernel_size=13)
    tmp_avi = saida.with_name(saida.stem + "t.avi")
    out = cv2.VideoWriter(str(tmp_avi), cv2.VideoWriter_fourcc(*"XVID"), QPS, (224, 224))
    for i, f in enumerate(trilha["frame"]):
        bs = s[i]
        bsi = int(bs * (1 + 2 * margem))
        img = np.pad(cv2.imread(quadros[f]), ((bsi, bsi), (bsi, bsi), (0, 0)), "constant", constant_values=(110, 110))
        my, mx = y[i] + bsi, x[i] + bsi
        rosto = img[int(my - bs):int(my + bs * (1 + 2 * margem)), int(mx - bs * (1 + margem)):int(mx + bs * (1 + margem))]
        out.write(cv2.resize(rosto, (224, 224)))
    out.release()
    trecho = saida.with_name(saida.stem + "_audio.wav")
    ini, fim = trilha["frame"][0] / QPS, (trilha["frame"][-1] + 1) / QPS
    rodar(["ffmpeg", "-y", "-loglevel", "error", "-i", str(audio_wav), "-ss", f"{ini:.3f}", "-to", f"{fim:.3f}", str(trecho)])
    rodar(["ffmpeg", "-y", "-loglevel", "error", "-i", str(tmp_avi), "-i", str(trecho), "-c:v", "copy", "-c:a", "copy", str(saida)])
    tmp_avi.unlink()
    trecho.unlink()


def medir(video: Path, detector, rede, trabalho: Path, min_track: int, escala: float, vshift: int) -> dict:
    import cv2  # noqa: PLC0415

    t0 = time.time()
    ref = video.stem
    pasta = trabalho / ref
    if pasta.exists():
        shutil.rmtree(pasta)
    (pasta / "quadros").mkdir(parents=True)
    avi, wav = pasta / "video.avi", pasta / "audio.wav"
    # Igual ao original: 25 qps, quadros JPEG, áudio 16 kHz mono.
    rodar(["ffmpeg", "-y", "-loglevel", "error", "-i", str(video), "-qscale:v", "2", "-async", "1", "-r", str(QPS), str(avi)])
    rodar(["ffmpeg", "-y", "-loglevel", "error", "-i", str(avi), "-qscale:v", "2", "-threads", "1", "-f", "image2", str(pasta / "quadros" / "%06d.jpg")])
    rodar(["ffmpeg", "-y", "-loglevel", "error", "-i", str(avi), "-ac", "1", "-vn", "-acodec", "pcm_s16le", "-ar", "16000", str(wav)])
    quadros = sorted(glob.glob(str(pasta / "quadros" / "*.jpg")))

    faces = []
    for i, q in enumerate(quadros):
        img = cv2.cvtColor(cv2.imread(q), cv2.COLOR_BGR2RGB)
        caixas = detector.detect_faces(img, conf_th=0.9, scales=[escala])
        faces.append([{"frame": i, "bbox": c[:-1].tolist(), "conf": c[-1]} for c in caixas])
    com_rosto = sum(1 for f in faces if f)
    t_det = time.time() - t0

    trilhas = rastrear(faces, min_track)
    res = {"video": str(video), "quadros": len(quadros), "quadros_com_rosto": com_rosto, "trechos": len(trilhas)}
    if not trilhas:
        res["erro"] = f"nenhum trecho de rosto com mais de {min_track} quadros (rosto em {com_rosto} de {len(quadros)}). Tente --min-track 50 ou --escala 0.5."
        res["segundos"] = round(time.time() - t0, 1)
        return res

    opt = SimpleNamespace(tmp_dir=str(pasta / "tmp"), batch_size=20, vshift=vshift)
    medidas = []
    for k, tr in enumerate(trilhas):
        corte = pasta / f"{k:05d}.avi"
        recortar(tr, quadros, wav, corte)
        opt.reference = f"t{k}"
        offset, conf, dists = rede.evaluate(opt, videofile=str(corte))
        lse_d = float(dists.mean(axis=0).min())
        medidas.append((len(tr["frame"]), int(offset), float(conf), lse_d))
    n = sum(m[0] for m in medidas)
    res.update({
        "atraso_quadros": medidas[0][1] if len(medidas) == 1 else round(sum(m[0] * m[1] for m in medidas) / n, 1),
        "lse_c": round(sum(m[0] * m[2] for m in medidas) / n, 3),
        "lse_d": round(sum(m[0] * m[3] for m in medidas) / n, 3),
        "por_trecho": [{"quadros": m[0], "atraso": m[1], "lse_c": round(m[2], 3), "lse_d": round(m[3], 3)} for m in medidas],
    })
    res["atraso_ms"] = round(res["atraso_quadros"] * 1000 / QPS)
    res["segundos_deteccao"] = round(t_det, 1)
    res["segundos"] = round(time.time() - t0, 1)
    shutil.rmtree(pasta / "quadros", ignore_errors=True)
    return res


def main() -> None:
    ap = argparse.ArgumentParser(description="Mede sincronia áudio↔boca com o SyncNet (atraso, LSE-C, LSE-D).")
    ap.add_argument("videos", nargs="+", type=Path)
    ap.add_argument("--repo", type=Path, default=REPO_PADRAO, help="pasta do syncnet_python baixado")
    ap.add_argument("--trabalho", type=Path, default=TRABALHO_PADRAO, help="pasta de arquivos temporários")
    ap.add_argument("--min-track", type=int, default=100, help="mínimo de quadros de rosto contínuo (original: 100)")
    ap.add_argument("--escala", type=float, default=0.25, help="escala da imagem para o detector de rosto (original: 0,25)")
    ap.add_argument("--vshift", type=int, default=15, help="busca de atraso em ± quadros (original: 15)")
    ap.add_argument("--json", type=Path, help="acrescenta uma linha JSON por vídeo neste arquivo")
    a = ap.parse_args()

    if shutil.which("ffmpeg") is None or shutil.which("ffprobe") is None:
        erro('ffmpeg/ffprobe não estão no PATH. No Git Bash: export PATH="/c/Users/amand/tools/ffmpeg/bin:$PATH"')
    logging.basicConfig(level=logging.WARNING)
    if not str(a.trabalho.resolve()).isascii():
        erro(f"a pasta de trabalho {a.trabalho} tem acento ou caractere especial, e o OpenCV no Windows não consegue usá-la. Passe --trabalho com um caminho sem acento (ex.: C:/temp/syncnet).")
    S3FD, SyncNetInstance, peso_sync = carregar_syncnet(a.repo.resolve())
    import torch  # noqa: PLC0415

    disp = "cuda" if torch.cuda.is_available() else "cpu"
    detector = S3FD(device=disp)
    rede = SyncNetInstance(device=disp)
    rede.loadParameters(str(peso_sync))

    for v in a.videos:
        if not v.exists():
            print(f"[pulado] {v}: arquivo não existe.")
            continue
        if not tem_audio(v):
            print(f"[pulado] {v}: não tem faixa de áudio; o SyncNet precisa do som.")
            continue
        r = medir(v.resolve(), detector, rede, a.trabalho.resolve(), a.min_track, a.escala, a.vshift)
        if "erro" in r:
            print(f"[sem medida] {v}: {r['erro']} ({r['segundos']} s)")
        else:
            print(f"{v}: atraso {r['atraso_quadros']} quadros ({r['atraso_ms']} ms) | LSE-C {r['lse_c']:.3f} | LSE-D {r['lse_d']:.3f} | trechos {r['trechos']} | rosto em {r['quadros_com_rosto']}/{r['quadros']} quadros | {r['segundos']} s ({disp})")
        if a.json:
            with open(a.json, "a", encoding="utf-8") as f:
                f.write(json.dumps(r, ensure_ascii=False) + "\n")
        sys.stdout.flush()


if __name__ == "__main__":
    os.environ.setdefault("PYTHONIOENCODING", "utf-8")
    main()
