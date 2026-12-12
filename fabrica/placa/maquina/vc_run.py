# ruff: noqa: E501
"""Roda o `inference.py` do Seed-VC (v1) sem mexer no repositório.

O torchaudio 2.9 passou `load`/`save` para o TorchCodec (que pede bibliotecas do FFmpeg). O Seed-VC
só usa `torchaudio.save` no fim (e `functional.resample`/`compliance.kaldi`, que continuam iguais);
aqui `load`/`save` passam a usar o soundfile. Também mede o pico de memória da placa.
Uso (dentro da pasta do seed-vc): python vc_run.py <mesmos argumentos do inference.py>
"""

from __future__ import annotations

import runpy
import sys
import time
from pathlib import Path

import soundfile as sf
import torch
import torchaudio


def _load(path, *a, **k):
    dados, sr = sf.read(str(path), dtype="float32", always_2d=True)
    return torch.from_numpy(dados.T.copy()), sr


def _save(path, wav, sr, *a, **k):
    x = wav.detach().cpu().float().numpy()
    sf.write(str(path), x.T if x.ndim == 2 else x, int(sr), subtype="PCM_16")


torchaudio.load = _load
torchaudio.save = _save

if __name__ == "__main__":
    repo = Path.cwd()
    sys.path.insert(0, str(repo))
    sys.argv = [str(repo / "inference.py"), *sys.argv[1:]]
    t0 = time.time()
    runpy.run_path(str(repo / "inference.py"), run_name="__main__")
    pico = torch.cuda.max_memory_allocated() / 2**20 if torch.cuda.is_available() else 0
    print(f"VC_FIM segundos_total={time.time() - t0:.1f} vram_pico_torch_mib={pico:.0f}", flush=True)
