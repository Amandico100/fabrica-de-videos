"""Transcreve com o Whisper aberto (faster-whisper large-v3, português, CPU int8, beam 5) todos os áudios de uma pasta.
Roda DENTRO da máquina, no processador (não disputa a placa). A máquina local ficou lenta demais para o large-v3
(desvio registrado na prova 22: mesmo modelo e mesmos parâmetros, outra máquina).
Uso: python whisper22.py <pasta> <saida.json>
"""

from __future__ import annotations

import json
import os
import sys
import time
from pathlib import Path

from faster_whisper import WhisperModel


def main() -> None:
    pasta, saida = Path(sys.argv[1]), Path(sys.argv[2])
    m = WhisperModel("large-v3", device="cpu", compute_type="int8", cpu_threads=min(32, os.cpu_count() or 8))
    r: dict = {}
    for f in sorted(pasta.iterdir()):
        if f.suffix.lower() not in (".wav", ".mp3", ".flac", ".ogg"):
            continue
        t0 = time.time()
        import numpy as np
        import soundfile as sf
        from scipy.signal import resample_poly
        try:
            x, sr = sf.read(str(f), dtype="float32", always_2d=True)  # sem PyAV (a versão nova quebra o decode_audio)
        except Exception:  # noqa: BLE001  (formato que o libsndfile não lê: converte com ffmpeg)
            import subprocess
            subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(f), "-ar", "16000", "-ac", "1", "/tmp/w.wav"], check=True)
            x, sr = sf.read("/tmp/w.wav", dtype="float32", always_2d=True)
        x = resample_poly(x.mean(axis=1), 16000, sr).astype(np.float32) if sr != 16000 else x.mean(axis=1)
        segs, _ = m.transcribe(x, language="pt", beam_size=5)
        r[f.stem] = {"transcricao": " ".join(s.text.strip() for s in segs), "segundos": round(time.time() - t0, 1)}
        print(f.stem, r[f.stem], flush=True)
        saida.write_text(json.dumps(r, indent=1, ensure_ascii=False), encoding="utf-8")


if __name__ == "__main__":
    main()
