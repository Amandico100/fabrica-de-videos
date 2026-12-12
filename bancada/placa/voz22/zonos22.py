# ruff: noqa: E501
"""ZONOS3-Mini (referência em PyTorch puro do próprio repositório) para a prova 22. Roda DENTRO da máquina:
    cd /root/prova/zonos && uv run --locked --package zonos3 python /root/prova/zonos22.py
Carrega o modelo uma vez (mesmos passos do `python -m zonos3.reference`) e gera t1 e t2 em duas vozes:
  zonos_clone_<t>_<k>  clonando in/ref_voz.wav (referência crua)
  zonos_thiago_<t>_<k> voz pronta "Thiago" (português, masculina), se o id existir
"""

from __future__ import annotations

import base64
import json
import time
from pathlib import Path

import torch
from zonos3.generation import SAMPLE_RATE
from zonos3.reference.lm import Zonos3LM
from zonos3.reference.synth import ReferenceAssets, synthesize
from zonos3.tts.audio import write_pcm16_wav
from zonos3.utils import release

W = Path("/root/prova")
OUT = W / "out"
TX = json.loads((W / "in" / "textos.json").read_text(encoding="utf-8"))
MODELO = "hf://Zyphra/ZONOS3-Mini/lm/zonos3_mini"
THIAGO = "default_4562e98e005b69cc"


def main() -> None:
    t_carga = time.time()
    dev = torch.device("cuda")
    lm = Zonos3LM.load(MODELO, device=dev, dtype=torch.float32)
    assets = ReferenceAssets.load(steer_bundle=None, accent_adapters=None, laci_heads={})
    assets.grow(lm)
    if MODELO == release.RELEASE_LM:
        from zonos3.models.text_extra import TextExtraRows
        lm.append_text_rows(TextExtraRows.load(release.RELEASE_TEXT_ROWS))
    tempos: dict = {"_carga_s": round(time.time() - t_carga, 1)}
    ref64 = base64.b64encode((W / "in" / "ref_voz.wav").read_bytes()).decode()
    vozes = {"zonos_clone": {"speaker_audio_base64": ref64}}
    thiago = W / "in" / "zonos_thiago.npy"
    if thiago.exists():
        vozes["zonos_thiago"] = {"speaker_embedding_base64": base64.b64encode(thiago.read_bytes()).decode()}
    for voz, campos in vozes.items():
        for chave in ("t1", "t2"):
            for k in (1, 2):
                nome = f"{voz}_{chave}_{k}"
                req = {"text": TX[chave], "language": "pt_br", "seed": 600 + k, **campos}
                t0 = time.time()
                try:
                    r = synthesize(lm, req, assets=assets, device=dev, dtype=torch.float32)
                except Exception as e:  # noqa: BLE001
                    print("ERRO", nome, repr(e)[:400], flush=True)
                    continue
                write_pcm16_wav(str(OUT / f"{nome}.wav"), r.pcm, SAMPLE_RATE)
                tempos[nome] = {"segundos_geracao": round(time.time() - t0, 2), "duracao_audio_s": round(len(r.pcm) / SAMPLE_RATE, 3), "sr": SAMPLE_RATE}
                print(nome, tempos[nome], flush=True)
    tempos["_pico_vram_mib"] = round(torch.cuda.max_memory_allocated() / 2**20)
    (OUT / "zonos_tempos.json").write_text(json.dumps(tempos, indent=1, ensure_ascii=False))
    print("TTS_FIM zonos", flush=True)


if __name__ == "__main__":
    main()
