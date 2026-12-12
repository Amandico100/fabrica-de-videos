# ruff: noqa: E501
"""Gera as falas da prova 22 (P3) num motor de texto-para-fala. Roda DENTRO da máquina, no ambiente do motor.

Uso: python tts22.py <motor> [--tomadas N]
Motores:
  vox_ref      VoxCPM2 por descrição (sem referência): a fala de referência (texto "ref"), 2 tomadas -> out/vox_ref_1.wav, _2
  vox_clone    VoxCPM2 "clonagem completa" (referência + transcrição) a partir de in/ref_voz.wav: t1, t2, p4
  vox_design   VoxCPM2 por descrição em cada fala (sem referência): t1, t2
  qwen_design  Qwen3-TTS VoiceDesign (descrição): t1, t2, p4
  qwen_clone   Qwen3-TTS Base (referência + transcrição): t1, t2
  moss_clone   MOSS-TTS 8B (referência): t1, t2
Textos em in/textos.json; descrição da voz em in/textos.json["descricao"]. Saídas: out/<motor>_<texto>_<tomada>.wav
Cada fala grava o tempo de geração em out/<motor>_tempos.json (base do custo por minuto).
"""

from __future__ import annotations

import json
import sys
import time
from pathlib import Path

import numpy as np
import soundfile as sf
import torch

W = Path("/root/prova")
OUT = W / "out"
TX = json.loads((W / "in" / "textos.json").read_text(encoding="utf-8"))
REF = str(W / "in" / "ref_voz.wav")


def _patch_torchaudio() -> None:
    """torchaudio 2.9 passou load/save para o TorchCodec; aqui ficam com o soundfile (como no vc_run.py)."""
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


def gravar(nome: str, wav, sr: int, tempos: dict, t0: float) -> None:
    x = np.asarray(wav, dtype=np.float32).squeeze()
    sf.write(str(OUT / f"{nome}.wav"), x, int(sr), subtype="PCM_16")
    dur = x.size / sr
    tempos[nome] = {"segundos_geracao": round(time.time() - t0, 2), "duracao_audio_s": round(dur, 3), "sr": int(sr)}
    print(nome, tempos[nome], flush=True)


def main() -> None:
    motor = sys.argv[1]
    tomadas = int(sys.argv[sys.argv.index("--tomadas") + 1]) if "--tomadas" in sys.argv else 2
    OUT.mkdir(exist_ok=True)
    _patch_torchaudio()
    tempos: dict = {}
    t_carga = time.time()
    desc = TX["descricao"]
    if motor.startswith("vox"):
        from voxcpm import VoxCPM
        m = VoxCPM.from_pretrained("openbmb/VoxCPM2", load_denoiser=False)
        sr = m.tts_model.sample_rate
        tempos["_carga_s"] = round(time.time() - t_carga, 1)
        if motor == "vox_ref":
            for k in range(1, tomadas + 1):
                torch.manual_seed(100 + k)
                t0 = time.time()
                gravar(f"vox_ref_{k}", m.generate(text=f"({desc}){TX['ref']}", cfg_value=2.0, inference_timesteps=10), sr, tempos, t0)
        elif motor == "vox_clone":
            for chave in ("t1", "t2", "p4"):
                for k in range(1, (3 if chave == "p4" else tomadas) + 1):
                    torch.manual_seed(200 + k)
                    t0 = time.time()
                    w = m.generate(text=TX[chave], prompt_wav_path=REF, prompt_text=TX["ref"], reference_wav_path=REF,
                                   cfg_value=2.0, inference_timesteps=10)
                    gravar(f"vox_clone_{chave}_{k}", w, sr, tempos, t0)
        elif motor == "vox_design":
            for chave in ("t1", "t2"):
                for k in range(1, tomadas + 1):
                    torch.manual_seed(300 + k)
                    t0 = time.time()
                    gravar(f"vox_design_{chave}_{k}", m.generate(text=f"({desc}){TX[chave]}", cfg_value=2.0, inference_timesteps=10), sr, tempos, t0)
    elif motor.startswith("qwen"):
        from qwen_tts import Qwen3TTSModel
        nome_m = "Qwen/Qwen3-TTS-12Hz-1.7B-VoiceDesign" if motor == "qwen_design" else "Qwen/Qwen3-TTS-12Hz-1.7B-Base"
        m = Qwen3TTSModel.from_pretrained(nome_m, device_map="cuda:0", dtype=torch.bfloat16, attn_implementation="sdpa")
        tempos["_carga_s"] = round(time.time() - t_carga, 1)
        chaves = ("t1", "t2", "p4") if motor == "qwen_design" else ("t1", "t2")
        for chave in chaves:
            for k in range(1, (3 if chave == "p4" else tomadas) + 1):
                torch.manual_seed(400 + k)
                t0 = time.time()
                if motor == "qwen_design":
                    wavs, sr = m.generate_voice_design(text=TX[chave], language="Portuguese", instruct=desc)
                else:
                    wavs, sr = m.generate_voice_clone(text=TX[chave], language="Portuguese", ref_audio=REF, ref_text=TX["ref"])
                gravar(f"{motor}_{chave}_{k}", wavs[0], sr, tempos, t0)
    elif motor == "moss_clone":
        from transformers import AutoModel, AutoProcessor
        torch.backends.cuda.enable_cudnn_sdp(False)
        proc = AutoProcessor.from_pretrained("OpenMOSS-Team/MOSS-TTS", trust_remote_code=True)
        proc.audio_tokenizer = proc.audio_tokenizer.to("cuda")
        m = AutoModel.from_pretrained("OpenMOSS-Team/MOSS-TTS", trust_remote_code=True, attn_implementation="sdpa",
                                      torch_dtype=torch.bfloat16).to("cuda").eval()
        sr = proc.model_config.sampling_rate
        tempos["_carga_s"] = round(time.time() - t_carga, 1)
        for chave in ("t1", "t2"):
            for k in range(1, tomadas + 1):
                torch.manual_seed(500 + k)
                t0 = time.time()
                lote = proc([[proc.build_user_message(text=TX[chave], reference=[REF])]], mode="generation")
                with torch.no_grad():
                    saida = m.generate(input_ids=lote["input_ids"].to("cuda"), attention_mask=lote["attention_mask"].to("cuda"), max_new_tokens=1500)
                msg = proc.decode(saida)[0]
                gravar(f"moss_clone_{chave}_{k}", msg.audio_codes_list[0].float().cpu().numpy(), sr, tempos, t0)
    else:
        sys.exit(f"motor desconhecido: {motor}")
    tempos["_pico_vram_mib"] = round(torch.cuda.max_memory_allocated() / 2**20) if torch.cuda.is_available() else 0
    (OUT / f"{motor}_tempos.json").write_text(json.dumps(tempos, indent=1, ensure_ascii=False))
    print("TTS_FIM", motor, flush=True)


if __name__ == "__main__":
    main()
