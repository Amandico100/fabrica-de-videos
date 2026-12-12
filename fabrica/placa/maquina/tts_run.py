# ruff: noqa: E501
"""Roda NA PLACA, no ambiente do VoxCPM2: fala uma fila de textos carregando o modelo UMA vez.

Parâmetros que passaram na prova 22 (P3a, bancada/placa/voz22/tts22.py): VoxCPM2 sem o filtro de ruído
(load_denoiser=False), cfg_value=2.0, inference_timesteps=10, semente fixa por tomada.
- modo "desenho": a voz vem da descrição em texto, no começo do pedido: "(descrição)texto";
- modo "clone": a voz vem da referência fixa do personagem. Com a transcrição da referência é a
  "clonagem completa" da prova (prompt_wav_path + prompt_text + reference_wav_path); sem ela, só
  reference_wav_path.

Uso: python tts_run.py <fila.json>. A fila: {"itens": [{"nome", "pedacos": [texto, ...], "modo",
"ref" (caminho relativo a /root/prova), "ref_texto", "descricao", "semente", "cfg", "passos", "pausa_s"}]}.
Saídas por item: out/<nome>.wav (os pedaços colados, com a pausa entre eles) e out/<nome>.json
(início e fim de cada pedaço, tempo de cálculo). Cada item terminado vira uma linha "nome rc" em
out/progresso.txt (a fábrica baixa assim que aparece); no fim, out/TTS_FIM.
"""

from __future__ import annotations

import json
import sys
import time
import traceback
from pathlib import Path

import numpy as np
import soundfile as sf
import torch

W = Path("/root/prova")
OUT = W / "out"


def _patch_torchaudio() -> None:
    """torchaudio 2.9 passou load/save para o TorchCodec; aqui ficam com o soundfile (como na prova)."""
    try:
        import torchaudio
    except Exception:  # noqa: BLE001
        return

    def _load(path, *a, **k):
        d, sr = sf.read(str(path), dtype="float32", always_2d=True)
        return torch.from_numpy(d.T.copy()), sr

    def _save(path, wav, sr, *a, **k):
        x = wav.detach().cpu().float().numpy()
        sf.write(str(path), x.T if x.ndim == 2 else x, int(sr), subtype="PCM_16")

    torchaudio.load = _load
    torchaudio.save = _save


def _progresso(nome: str, rc: int) -> None:
    with open(OUT / "progresso.txt", "a", encoding="utf-8") as f:
        f.write(f"{nome} {rc}\n")


def main() -> None:
    fila = json.loads(Path(sys.argv[1] if Path(sys.argv[1]).is_absolute() else W / sys.argv[1]).read_text(encoding="utf-8"))
    OUT.mkdir(exist_ok=True)
    _patch_torchaudio()
    t0 = time.time()
    from voxcpm import VoxCPM

    m = VoxCPM.from_pretrained("openbmb/VoxCPM2", load_denoiser=False)
    sr = int(m.tts_model.sample_rate)
    carga_s = round(time.time() - t0, 1)
    (OUT / "carga.json").write_text(json.dumps({"carga_s": carga_s, "sr": sr}))
    for item in fila["itens"]:
        nome = item["nome"]
        try:
            pedacos_audio = []
            marcas = []
            pos = 0.0
            pausa = np.zeros(int(sr * float(item.get("pausa_s", 0.15))), dtype=np.float32)
            ini = time.time()
            for i, texto in enumerate(item["pedacos"]):
                torch.manual_seed(int(item.get("semente", 42)) + i)
                kw = {"cfg_value": float(item.get("cfg", 2.0)), "inference_timesteps": int(item.get("passos", 10))}
                if item.get("modo") == "clone":
                    ref = str(W / item["ref"])
                    if item.get("ref_texto"):
                        kw |= {"prompt_wav_path": ref, "prompt_text": item["ref_texto"], "reference_wav_path": ref}
                    else:
                        kw |= {"reference_wav_path": ref}
                    w = m.generate(text=texto, **kw)
                else:
                    w = m.generate(text=f"({item['descricao']}){texto}", **kw)
                x = np.asarray(w, dtype=np.float32).squeeze()
                if pedacos_audio:
                    pedacos_audio.append(pausa)
                    pos += pausa.size / sr
                dur = x.size / sr
                marcas.append({"texto": texto, "inicio": round(pos, 3), "fim": round(pos + dur, 3)})
                pedacos_audio.append(x)
                pos += dur
            audio = np.concatenate(pedacos_audio) if pedacos_audio else np.zeros(1, dtype=np.float32)
            sf.write(str(OUT / f"{nome}.wav"), audio, sr, subtype="PCM_16")
            (OUT / f"{nome}.json").write_text(json.dumps({
                "pedacos": marcas, "sr": sr, "duracao_s": round(audio.size / sr, 3),
                "segundos_geracao": round(time.time() - ini, 2), "carga_s": carga_s,
                "pico_vram_mib": round(torch.cuda.max_memory_allocated() / 2**20) if torch.cuda.is_available() else 0,
            }, ensure_ascii=False))
            _progresso(nome, 0)
        except Exception:  # noqa: BLE001 - um texto ruim não derruba a fila inteira
            (OUT / f"{nome}.erro").write_text(traceback.format_exc()[-2000:])
            _progresso(nome, 1)
    (OUT / "TTS_FIM").write_text("fim\n")


if __name__ == "__main__":
    main()
