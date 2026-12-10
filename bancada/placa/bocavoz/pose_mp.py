# ruff: noqa: E501
"""Substituto do `livevsr/pose.py` do TaoMate-FVSR (mesma linha de comando, mesma saída).

O TaoMate pede o DWPose (MMPose/MMDetection, instalação pesada com mmcv compilado) só para achar o
quadrado da cabeça. O recorte (`livevsr/crop.py`) usa apenas os 68 pontos de rosto da trilha
DWPose de 134 pontos (índices 24..91, ordem iBUG-68). Aqui os 68 pontos vêm do MediaPipe
FaceLandmarker (478 pontos) por uma tabela de correspondência conhecida; o corpo fica zerado
(nota 0), o que o filtro do TaoMate aceita.

Uso (igual ao original): python pose_mp.py --frames <pasta_png> --model-dir <pasta com
face_landmarker.task> --output trilha.npy [--device cpu]
"""

from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np

# MediaPipe 478 -> iBUG 68 (contorno 0-16, sobrancelhas 17-26, nariz 27-35, olhos 36-47, boca 48-67)
MP68 = [127, 234, 93, 132, 58, 136, 150, 176, 152, 400, 379, 365, 288, 361, 323, 454, 356,
        70, 63, 105, 66, 107, 336, 296, 334, 293, 300,
        168, 197, 5, 4, 75, 97, 2, 326, 305,
        33, 160, 158, 133, 153, 144, 362, 385, 387, 263, 373, 380,
        61, 39, 37, 0, 267, 269, 291, 405, 314, 17, 84, 181, 78, 82, 13, 312, 308, 317, 14, 87]
assert len(MP68) == 68
# o cli.py do TaoMate importa esta tabela para conferir arquivos do DWPose (aqui são de enfeite)
FILES = {
    'det_config': 'yolox_l_8xb8-300e_coco.py',
    'det_weights': 'yolox_l_8x8_300e_coco_20211126_140236-d3bd2b23.pth',
    'pose_config': 'rtmw-x_8xb320-270e_cocktail14-384x288.py',
    'pose_weights': 'rtmw-x_simcc-cocktail14_pt-ucoco_270e-384x288-f840f204_20231122.pth',
}


def trilha(paths: list[Path], modelo: Path) -> np.ndarray:
    import cv2
    import mediapipe as mp
    from mediapipe.tasks.python import vision
    from mediapipe.tasks.python.core.base_options import BaseOptions

    opts = vision.FaceLandmarkerOptions(base_options=BaseOptions(model_asset_path=str(modelo)),
                                        running_mode=vision.RunningMode.VIDEO, num_faces=1)
    det = vision.FaceLandmarker.create_from_options(opts)
    track = np.zeros((len(paths), 1, 134, 3), dtype=np.float32)
    ultimo = None
    faltas = 0
    for i, p in enumerate(paths):
        bgr = cv2.imread(str(p))
        rgb = cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB)
        r = det.detect_for_video(mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb), int(i * 40))
        if r.face_landmarks:
            lm = r.face_landmarks[0]
            pts = np.array([[lm[k].x, lm[k].y, 1.0] for k in MP68], dtype=np.float32)
            ultimo = pts
        else:
            faltas += 1
            pts = ultimo
        if pts is not None:
            track[i, 0, 24:92] = pts
    # quadros iniciais sem rosto: copia o primeiro achado
    achados = [i for i in range(len(paths)) if track[i, 0, 24:92, 2].max() > 0]
    if not achados:
        raise SystemExit("nenhum rosto achado pelo MediaPipe")
    for i in range(achados[0]):
        track[i] = track[achados[0]]
    print(f"pose_mp: {len(paths)} quadros, sem rosto em {faltas}", flush=True)
    return track


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--frames", type=Path, required=True)
    ap.add_argument("--model-dir", type=Path, required=True)
    ap.add_argument("--output", type=Path, required=True)
    ap.add_argument("--device", default="cpu")
    a = ap.parse_args()
    np.save(a.output, trilha(sorted(a.frames.glob("*.png")), a.model_dir / "face_landmarker.task"))
