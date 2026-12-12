# ruff: noqa: E501
"""Semelhança de locutor (Resemblyzer, cosseno entre d-vectors) das saídas da prova 22 contra a voz-alvo de cada uma.
Roda DENTRO da máquina no ambiente v_vc: python semelhanca22.py  -> out/semelhanca.json
- conversões (P3b): out/vc*_<alvo>.wav contra in/alvo_<alvo>.wav; também a fonte (in/renan30.wav) contra o alvo (piso);
- clonagens (P3a): out/*_clone_*.wav contra in/ref_voz.wav.
"""

from __future__ import annotations

import glob
import json
from pathlib import Path

import numpy as np
import soundfile as sf
from resemblyzer import VoiceEncoder, preprocess_wav

W = Path("/root/prova")


def dur(p: Path) -> float:
    i = sf.info(str(p))
    return i.frames / i.samplerate


def main() -> None:
    enc = VoiceEncoder("cuda")
    cache: dict = {}

    def emb(p: Path):
        if p not in cache:
            cache[p] = enc.embed_utterance(preprocess_wav(p))
        return cache[p]

    r: dict = {"conversoes": {}, "clones": {}, "pisos": {}}
    fonte = W / "in" / "renan30.wav"
    for alvo in sorted(glob.glob(str(W / "in" / "alvo_*.wav"))):
        a = Path(alvo)
        r["pisos"][f"fonte_x_{a.stem}"] = float(np.dot(emb(fonte), emb(a)))
    for f in sorted(glob.glob(str(W / "out" / "vc*.wav"))):
        p = Path(f)
        alvo = W / "in" / f"alvo_{p.stem.split('_')[-1]}.wav"
        if alvo.exists():
            r["conversoes"][p.stem] = {"cos_alvo": float(np.dot(emb(p), emb(alvo))), "cos_fonte": float(np.dot(emb(p), emb(fonte))),
                                       "duracao_s": round(dur(p), 4), "duracao_fonte_s": round(dur(fonte), 4), "sr": sf.info(f).samplerate}
    ref = W / "in" / "ref_voz.wav"
    if ref.exists():
        for f in sorted(glob.glob(str(W / "out" / "*_clone_*.wav"))):
            r["clones"][Path(f).stem] = float(np.dot(emb(Path(f)), emb(ref)))
    (W / "out" / "semelhanca.json").write_text(json.dumps(r, indent=1, ensure_ascii=False))
    print(json.dumps(r, indent=1, ensure_ascii=False))


if __name__ == "__main__":
    main()
