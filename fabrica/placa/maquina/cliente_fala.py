# ruff: noqa: E501  (roda na placa: textos longos ficam numa linha só, de propósito)
"""Roda DENTRO da placa: InfiniteTalk (Wan 2.1 I2V 14B 480p fp8 + lightx2v) pelo ComfyUI-WanVideoWrapper.

Cópia de bancada/placa/fala23/cliente23.py (prova 23, que passou), com o protocolo do motor: grava
out/<nome>.json, out/<nome>.done e o vídeo em out/<nome>.mp4 (o motor espera por esses nomes).

Modos (valores da prova 23, exemplos oficiais do wrapper):
  v2v  fala nova: o vídeo entra como latente inicial (WanVideoEncode) e o amostrador começa no passo 2
       de 4, ruído somado ao latente, força do áudio 1,5 (começar no passo 1 NÃO passou: boca 5,58).
  i2v  apresentador do zero: só a imagem + o áudio (6 passos, do começo, força do áudio 1,0).
"""

import argparse
import json
import time
import urllib.error
import urllib.request
from pathlib import Path

URL = "http://127.0.0.1:8188"
W = Path("/root/prova")
NEG = ("bright tones, overexposed, static, blurred details, subtitles, style, works, paintings, images, static, overall gray, worst quality, "
       "low quality, JPEG compression residue, ugly, incomplete, extra fingers, poorly drawn hands, poorly drawn faces, deformed, disfigured, "
       "misshapen limbs, fused fingers, still picture, messy background, three legs, many people in the background, walking backwards")


def pedido(a) -> dict:
    p = {
        "1": {"class_type": "MultiTalkModelLoader", "inputs": {"model": "WanVideo/InfiniteTalk/Wan2_1-InfiniTetalk-Single_fp16.safetensors"}},
        "2": {"class_type": "WanVideoLoraSelect", "inputs": {"lora": "WanVideo/lightx2v_I2V_14B_480p_cfg_step_distill_rank64_bf16.safetensors",
                                                             "strength": 1.0, "low_mem_load": False, "merge_loras": False}},
        "3": {"class_type": "WanVideoModelLoader", "inputs": {"model": "WanVideo/Wan2_1-I2V-14B-480P_fp8_e4m3fn.safetensors", "base_precision": "bf16",
                                                              "quantization": "fp8_e4m3fn", "load_device": "main_device", "attention_mode": "sdpa",
                                                              "lora": ["2", 0], "multitalk_model": ["1", 0]}},
        "4": {"class_type": "WanVideoVAELoader", "inputs": {"model_name": "Wan2_1_VAE_bf16.safetensors", "precision": "bf16"}},
        "5": {"class_type": "CLIPVisionLoader", "inputs": {"clip_name": "clip_vision_h.safetensors"}},
        "6": {"class_type": "WanVideoTextEncodeCached", "inputs": {"model_name": "umt5-xxl-enc-bf16.safetensors", "precision": "bf16",
                                                                   "positive_prompt": a.positivo, "negative_prompt": NEG, "quantization": "disabled",
                                                                   "use_disk_cache": False, "device": "gpu"}},
        "9": {"class_type": "FabricaCarregarAudio", "inputs": {"caminho": str(W / a.audio)}},
        "10": {"class_type": "DownloadAndLoadWav2VecModel", "inputs": {"model": "TencentGameMate/chinese-wav2vec2-base", "base_precision": "fp16", "load_device": "main_device"}},
        "11": {"class_type": "MultiTalkWav2VecEmbeds", "inputs": {"wav2vec_model": ["10", 0], "audio_1": ["9", 0], "normalize_loudness": True,
                                                                  "num_frames": a.quadros, "fps": 25.0, "audio_scale": a.audio_scale,
                                                                  "audio_cfg_scale": 1.0, "multi_audio_type": "para"}},
        "12": {"class_type": "WanVideoClipVisionEncode", "inputs": {"clip_vision": ["5", 0], "image_1": ["8", 0], "strength_1": 1.0, "strength_2": 1.0,
                                                                    "crop": "center", "combine_embeds": "average", "force_offload": True, "tiles": 0, "ratio": 0.5}},
        "13": {"class_type": "WanVideoImageToVideoMultiTalk", "inputs": {"vae": ["4", 0], "width": a.w, "height": a.h, "frame_window_size": 81,
                                                                         "motion_frame": 9, "force_offload": False, "colormatch": "disabled",
                                                                         "start_image": ["8", 0], "tiled_vae": False, "clip_embeds": ["12", 0],
                                                                         "mode": "infinitetalk", "output_path": ""}},
        "15": {"class_type": "WanVideoSampler", "inputs": {"model": ["3", 0], "image_embeds": ["13", 0], "steps": a.passos, "cfg": 1.0, "shift": 11.0,
                                                           "seed": a.seed, "force_offload": True, "scheduler": "dpm++_sde", "riflex_freq_index": 0,
                                                           "text_embeds": ["6", 0], "denoise_strength": 1.0, "batched_cfg": False, "rope_function": "comfy",
                                                           "multitalk_embeds": ["11", 0], "start_step": a.inicio, "end_step": -1,
                                                           "add_noise_to_samples": a.modo == "v2v"}},
        "16": {"class_type": "WanVideoDecode", "inputs": {"vae": ["4", 0], "samples": ["15", 0], "enable_vae_tiling": False, "tile_x": 272, "tile_y": 272,
                                                          "tile_stride_x": 144, "tile_stride_y": 128, "normalization": "default"}},
        "17": {"class_type": "FabricaSalvarVideo", "inputs": {"images": ["16", 0], "caminho": str(W / "out" / f"{a.nome}.mp4"), "fps": 25, "crf": 12}},
    }
    if a.modo == "v2v":
        p["7"] = {"class_type": "FabricaCarregarVideo", "inputs": {"caminho": str(W / a.video), "max_quadros": a.quadros}}
        p["8"] = {"class_type": "ImageFromBatch", "inputs": {"image": ["7", 0], "batch_index": 0, "length": 1}}
        p["14"] = {"class_type": "WanVideoEncode", "inputs": {"vae": ["4", 0], "image": ["7", 0], "enable_vae_tiling": False, "tile_x": 272, "tile_y": 272,
                                                             "tile_stride_x": 144, "tile_stride_y": 128, "noise_aug_strength": 0.0, "latent_strength": 1.0}}
        p["15"]["inputs"]["samples"] = ["14", 0]
    else:
        p["8"] = {"class_type": "FabricaCarregarImagem", "inputs": {"caminho": str(W / a.imagem)}}
    return p


def chamar(caminho: str, corpo: dict | None = None) -> dict:
    req = urllib.request.Request(URL + caminho, data=json.dumps(corpo).encode() if corpo is not None else None,
                                 headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.loads(r.read().decode() or "{}")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--modo", choices=["v2v", "i2v"], required=True)
    ap.add_argument("--nome", required=True)
    ap.add_argument("--video", default="")
    ap.add_argument("--imagem", default="")
    ap.add_argument("--audio", required=True)
    ap.add_argument("--quadros", type=int, required=True)
    ap.add_argument("--w", type=int, default=480)
    ap.add_argument("--h", type=int, default=832)
    ap.add_argument("--passos", type=int)
    ap.add_argument("--inicio", type=int)
    ap.add_argument("--audio-scale", type=float)
    ap.add_argument("--seed", type=int, default=2)
    ap.add_argument("--texto", default="", help="arquivo com a descrição da cena, relativo a /root/prova")
    a = ap.parse_args()
    if a.passos is None:
        a.passos = 4 if a.modo == "v2v" else 6
    if a.inicio is None:
        a.inicio = 2 if a.modo == "v2v" else 0
    if a.audio_scale is None:
        a.audio_scale = 1.5 if a.modo == "v2v" else 1.0
    a.positivo = ((W / a.texto).read_text(encoding="utf-8").strip() if a.texto else "") or (
        "a person talks to the camera, natural facial expressions, precise lip movements, static camera, photorealistic")
    met = {"nome": a.nome, "modo": a.modo, "passos": a.passos, "inicio": a.inicio, "audio_scale": a.audio_scale,
           "quadros": a.quadros, "seed": a.seed, "modelo": "InfiniteTalk (Wan 2.1 I2V 14B 480p fp8 + lightx2v, ComfyUI-WanVideoWrapper)"}
    p = pedido(a)
    (W / "out").mkdir(exist_ok=True)
    (W / "out" / f"{a.nome}.pedido.json").write_text(json.dumps(p, indent=1))
    t0 = time.time()
    try:
        r = chamar("/prompt", {"prompt": p, "client_id": "fabrica-fala"})
        pid = r.get("prompt_id")
        if not pid:
            raise RuntimeError(f"recusado: {json.dumps(r)[:3000]}")
        st: dict = {}
        while time.time() - t0 < 50 * 60:
            time.sleep(5)
            h = chamar(f"/history/{pid}")
            if pid in h:
                st = h[pid].get("status", {})
                if st.get("completed") or st.get("status_str") in ("success", "error"):
                    break
        met["status"] = st.get("status_str") or "tempo esgotado"
        msgs = {m[0]: m[1] for m in st.get("messages", [])}
        ini = msgs.get("execution_start", {}).get("timestamp")
        fim = (msgs.get("execution_success") or msgs.get("execution_error") or {}).get("timestamp")
        met["execucao_s"] = round((fim - ini) / 1000, 2) if ini and fim else None
        if "execution_error" in msgs:
            e = msgs["execution_error"]
            met["erro"] = {k: str(e.get(k))[:1500] for k in ("node_id", "node_type", "exception_message")}
            met["erro_trace"] = "".join(e.get("traceback") or [])[-3000:]
    except urllib.error.HTTPError as e:
        met["status"] = "recusado"
        met["erro"] = e.read().decode("utf-8", "replace")[:4000]
    except Exception as e:  # noqa: BLE001
        met["status"] = "falha"
        met["erro"] = repr(e)[:3000]
    met["parede_s"] = round(time.time() - t0, 1)
    (W / "out" / f"{a.nome}.json").write_text(json.dumps(met, indent=1, ensure_ascii=False))
    (W / "out" / f"{a.nome}.done").write_text(f"status={met['status']}\n")


if __name__ == "__main__":
    main()
