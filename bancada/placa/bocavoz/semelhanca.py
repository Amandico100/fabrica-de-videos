# ruff: noqa: E501
"""Mede as vozes convertidas: duração (igual à da fonte?) e semelhança de locutor (Resemblyzer, cosseno
entre embeddings d-vector). Referências: fonte x alvo (o quanto as duas vozes já se parecem) e
alvo x outro trecho do próprio alvo (teto prático). Uso: python semelhanca.py --alvo alvo.wav --saida medidas.json
"""

from __future__ import annotations

import argparse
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
    ap = argparse.ArgumentParser()
    ap.add_argument("--alvo", type=Path, required=True, help="trecho do dono NÃO usado como referência na conversão")
    ap.add_argument("--ref", type=Path, help="trecho do dono usado como referência na conversão")
    ap.add_argument("--saida", type=Path, required=True)
    a = ap.parse_args()
    enc = VoiceEncoder("cuda")
    wav_alvo = preprocess_wav(a.alvo)
    meio = len(wav_alvo) // 2
    e_alvo = enc.embed_utterance(wav_alvo)
    e_a1, e_a2 = enc.embed_utterance(wav_alvo[:meio]), enc.embed_utterance(wav_alvo[meio:])
    r: dict = {"alvo": str(a.alvo), "alvo_metade1_x_metade2": float(np.dot(e_a1, e_a2)), "itens": {}}
    if a.ref:
        r["referencia_x_alvo"] = float(np.dot(enc.embed_utterance(preprocess_wav(a.ref)), e_alvo))
    fontes = {}
    for n in ("renan5", "renan30"):
        p = W / "out" / f"{n}_voz.wav"
        if not p.exists():
            p = W / "in" / f"{n}.wav"
        fontes[n] = p
        e = enc.embed_utterance(preprocess_wav(p))
        r["itens"][f"fonte_{n}"] = {"arquivo": str(p), "duracao_s": round(dur(p), 4), "cos_alvo": float(np.dot(e, e_alvo))}
    for f in sorted(glob.glob(str(W / "out" / "*_voz_dono_*_bruto.wav"))):
        p = Path(f)
        n = "renan30" if p.name.startswith("renan30") else "renan5"
        e = enc.embed_utterance(preprocess_wav(p))
        e_f = enc.embed_utterance(preprocess_wav(fontes[n]))
        d, d_f = dur(p), dur(fontes[n])
        r["itens"][p.stem] = {"duracao_s": round(d, 4), "duracao_fonte_s": round(d_f, 4),
                              "diferenca_ms": round((d - d_f) * 1000, 1), "cos_alvo": float(np.dot(e, e_alvo)),
                              "cos_fonte": float(np.dot(e, e_f)), "sr": sf.info(f).samplerate}
    a.saida.write_text(json.dumps(r, indent=1, ensure_ascii=False))
    print(json.dumps(r, indent=1, ensure_ascii=False))


if __name__ == "__main__":
    main()
