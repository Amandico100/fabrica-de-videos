"""Bancada: passe de boca guiado pelo ÁUDIO (LatentSync) num Space público do Hugging Face.

Uso:
    python bancada/boca_latentsync_hf.py --video gerado.mp4 --audio voz.wav --saida saida.mp4

Custo: zero (GPU emprestada, cota diária pequena e fila). É prova de bancada, não caminho de
produção. Por padrão a chamada é ANÔNIMA: o token do Hugging Face não vai para o Space
(o código de um Space é de quem o publicou). O que sai daqui é "gerado por IA" (o modelo
redesenha a região da boca para seguir o som).
"""

from __future__ import annotations

import argparse
import shutil
import sys
import time
from pathlib import Path

SPACE = "fffiloni/LatentSync"


def main() -> int:
    from gradio_client import Client, handle_file

    ap = argparse.ArgumentParser()
    ap.add_argument("--video", required=True)
    ap.add_argument("--audio", required=True)
    ap.add_argument("--saida", required=True)
    args = ap.parse_args()

    inicio = time.time()
    cliente = Client(SPACE, verbose=False)
    resultado = cliente.predict(
        input_video_path=handle_file(args.video),
        input_audio_path=handle_file(args.audio),
        api_name="/generate_lip_sync_video",
    )
    caminho = resultado.get("video") if isinstance(resultado, dict) else resultado
    saida = Path(args.saida)
    saida.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(str(caminho), saida)
    segundos = int(time.time() - inicio)
    print(f"pronto em {segundos} s: {saida} (Space {SPACE}, chamada anônima, custo zero)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
