"""Bancada: mede "é a mesma pessoa?" entre fotos de referência e imagens ou vídeos gerados.

Uso:
    python bancada/medir_identidade.py --ref foto1.jpg foto2.jpg --alvo quadro.png video.mp4

Usa o mesmo conferente do motor (YuNet + SFace, local e grátis). A nota é o cosseno do SFace:
mínimo "mesma pessoa" = 0,36; fotos nítidas da mesma pessoa costumam dar 0,6 a 0,8.
Para vídeo, tira 8 quadros espalhados e mostra média, mínimo e máximo contra cada referência.
Rosto pequeno (corpo inteiro em 720p): use --ampliar 2 para o conferente conseguir medir.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ))

VIDEOS = {".mp4", ".mov", ".webm", ".mkv"}


def _quadros(path: Path, quantos: int) -> list:
    import cv2

    captura = cv2.VideoCapture(str(path))
    total = int(captura.get(cv2.CAP_PROP_FRAME_COUNT)) or 1
    quadros = []
    for i in range(quantos):
        captura.set(cv2.CAP_PROP_POS_FRAMES, int((i + 0.5) * total / quantos))
        ok, quadro = captura.read()
        if ok:
            quadros.append(quadro)
    captura.release()
    return quadros


def main() -> int:
    import cv2
    import numpy as np

    from fabrica.media import rosto

    ap = argparse.ArgumentParser()
    ap.add_argument("--ref", nargs="+", required=True)
    ap.add_argument("--alvo", nargs="+", required=True)
    ap.add_argument("--quadros", type=int, default=8)
    ap.add_argument(
        "--ampliar", type=float, default=1.0, help="amplia os alvos antes de medir (rosto pequeno)"
    )
    ap.add_argument("--json")
    args = ap.parse_args()

    comp = rosto.Comparador(rosto.garantir_modelos())

    def ler(path: Path):
        return cv2.imdecode(np.frombuffer(path.read_bytes(), np.uint8), cv2.IMREAD_COLOR)

    refs = []
    for nome in args.ref:
        vetor, motivo, largura = comp.assinatura(ler(Path(nome)))
        if vetor is None:
            print(f"referência {nome}: sem rosto útil ({motivo})")
            continue
        refs.append((Path(nome).name, vetor))

    resultado = {}
    for nome in args.alvo:
        path = Path(nome)
        imagens = _quadros(path, args.quadros) if path.suffix.lower() in VIDEOS else [ler(path)]
        linhas = {}
        larguras = []
        vetores = []
        for imagem in imagens:
            if args.ampliar != 1.0:
                imagem = cv2.resize(imagem, None, fx=args.ampliar, fy=args.ampliar,
                                    interpolation=cv2.INTER_LANCZOS4)
            vetor, _motivo, largura = comp.assinatura(imagem)
            larguras.append(largura)
            if vetor is not None:
                vetores.append(vetor)
        for ref_nome, ref_vetor in refs:
            notas = [
                float(comp._reconhecedor.match(ref_vetor, v, cv2.FaceRecognizerSF_FR_COSINE))
                for v in vetores
            ]
            if notas:
                linhas[ref_nome] = {
                    "media": round(sum(notas) / len(notas), 3),
                    "min": round(min(notas), 3),
                    "max": round(max(notas), 3),
                }
        todas = [v["media"] for v in linhas.values()]
        resultado[path.name] = {
            "quadros_com_rosto": f"{len(vetores)}/{len(imagens)}",
            "largura_rosto_px": round(sum(larguras) / max(1, len(larguras))),
            "media_geral": round(sum(todas) / len(todas), 3) if todas else None,
            "por_referencia": linhas,
        }
        print(f"\n{path.name}: rosto em {len(vetores)}/{len(imagens)} quadros, "
              f"largura média {resultado[path.name]['largura_rosto_px']} px, "
              f"média geral {resultado[path.name]['media_geral']}")
        for ref_nome, v in linhas.items():
            print(f"   contra {ref_nome}: média {v['media']} (mín {v['min']}, máx {v['max']})")
    if args.json:
        Path(args.json).write_text(json.dumps(resultado, indent=1, ensure_ascii=False), "utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
