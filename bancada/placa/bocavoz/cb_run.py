# ruff: noqa: E501
"""Chatterbox VC (reserva de troca de voz): fonte -> voz-alvo. Uso: python cb_run.py fonte.wav alvo.wav saida.wav"""

from __future__ import annotations

import sys
import time

import soundfile as sf
import torch
from chatterbox.vc import ChatterboxVC

fonte, alvo, saida = sys.argv[1:4]
t0 = time.time()
model = ChatterboxVC.from_pretrained("cuda")
t1 = time.time()
wav = model.generate(audio=fonte, target_voice_path=alvo)
t2 = time.time()
sf.write(saida, wav.detach().cpu().float().numpy().reshape(-1), int(model.sr), subtype="PCM_16")
print(f"CB_FIM carregar_s={t1 - t0:.1f} converter_s={t2 - t1:.1f} sr={model.sr} amostras={wav.shape[-1]} "
      f"vram_pico_torch_mib={torch.cuda.max_memory_allocated() / 2**20:.0f}", flush=True)
