# ruff: noqa: E501
"""Cliente do ComfyUI para a prova 23 (P4): InfiniteTalk (Wan 2.1 I2V 14B 480p fp8 + lightx2v) pelo ComfyUI-WanVideoWrapper.
Roda DENTRO da máquina (python do sistema). Monta o pedido no formato de API (mesmos nós e valores dos exemplos
oficiais do wrapper: wanvideo_2_1_14B_V2V_InfiniteTalk_example_02 e ..._I2V_InfiniteTalk_example_03), envia e espera.

Modos:
  v2v  dublagem do vídeo pronto: o vídeo entra como latente inicial (WanVideoEncode) e o amostrador começa no passo
       --inicio (exemplo oficial: 4 passos, começa no 2, ruído somado ao latente), guiado pelo áudio novo.
  i2v  apresentador do zero: só a imagem-base + o áudio novo (6 passos, do começo).
Uso: python cliente23.py --modo v2v --nome X --video in/entrada_25.mp4 --audio in/fala_nova.wav --quadros 125 [--inicio 2]
     python cliente23.py --modo i2v --nome X --imagem in/base_480.png --audio in/fala_nova.wav --quadros 125
"""

from __future__ import annotations

import argparse
import json
import time
import urllib.request
import uuid

URL = "http://127.0.0.1:8188"
W = "/root/prova"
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
                                                                   "positive_prompt": a.texto, "negative_prompt": NEG, "quantization": "disabled",
                                                                   "use_disk_cache": False, "device": "gpu"}},
        "9": {"class_type": "FabricaCarregarAudio", "inputs": {"caminho": f"{W}/{a.audio}"}},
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
        "17": {"class_type": "FabricaSalvarVideo", "inputs": {"images": ["16", 0], "caminho": f"{W}/out/{a.nome}.mp4", "fps": 25, "crf": 12}},
    }
    if a.modo == "v2v":
        p["7"] = {"class_type": "FabricaCarregarVideo", "inputs": {"caminho": f"{W}/{a.video}", "max_quadros": a.quadros}}
        p["8"] = {"class_type": "ImageFromBatch", "inputs": {"image": ["7", 0], "batch_index": 0, "length": 1}}
        p["14"] = {"class_type": "WanVideoEncode", "inputs": {"vae": ["4", 0], "image": ["7", 0], "enable_vae_tiling": False, "tile_x": 272, "tile_y": 272,
                                                             "tile_stride_x": 144, "tile_stride_y": 128, "noise_aug_strength": 0.0, "latent_strength": 1.0}}
        p["15"]["inputs"]["samples"] = ["14", 0]
    else:
        p["8"] = {"class_type": "FabricaCarregarImagem", "inputs": {"caminho": f"{W}/{a.imagem}"}}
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
    ap.add_argument("--video", default="in/entrada_25.mp4")
    ap.add_argument("--imagem", default="in/base_480.png")
    ap.add_argument("--audio", default="in/fala_nova.wav")
    ap.add_argument("--quadros", type=int, default=125)
    ap.add_argument("--w", type=int, default=480)
    ap.add_argument("--h", type=int, default=832)
    ap.add_argument("--passos", type=int)
    ap.add_argument("--inicio", type=int)
    ap.add_argument("--audio-scale", type=float)
    ap.add_argument("--seed", type=int, default=2)
    ap.add_argument("--texto", default="a man with short dark hair in a light blue button-up shirt sitting at a wooden table talks to the camera, natural facial expressions, precise lip movements, static camera, photorealistic")
    a = ap.parse_args()
    if a.passos is None:
        a.passos = 4 if a.modo == "v2v" else 6
    if a.inicio is None:
        a.inicio = 2 if a.modo == "v2v" else 0
    if a.audio_scale is None:
        a.audio_scale = 1.5 if a.modo == "v2v" else 1.0
    p = pedido(a)
    (open(f"{W}/out/{a.nome}.pedido.json", "w")).write(json.dumps(p, indent=1))
    t0 = time.time()
    r = chamar("/prompt", {"prompt": p, "client_id": str(uuid.uuid4())})
    pid = r.get("prompt_id")
    if not pid:
        raise SystemExit(f"recusado: {json.dumps(r)[:3000]}")
    print("enviado", pid, flush=True)
    while True:
        time.sleep(5)
        h = chamar(f"/history/{pid}")
        if pid in h:
            st = h[pid].get("status", {})
            if st.get("completed") or st.get("status_str") in ("success", "error"):
                break
    seg = time.time() - t0
    info = {"nome": a.nome, "modo": a.modo, "segundos": round(seg, 1), "status": st.get("status_str"), "passos": a.passos, "inicio": a.inicio,
            "audio_scale": a.audio_scale, "quadros": a.quadros, "seed": a.seed, "mensagens": [m[0] for m in st.get("messages", [])]}
    if st.get("status_str") != "success":
        info["erro"] = json.dumps(st.get("messages", []))[-3000:]
    open(f"{W}/out/{a.nome}.json", "w").write(json.dumps(info, indent=1))
    print(json.dumps(info, indent=1), flush=True)
    if st.get("status_str") != "success":
        raise SystemExit(1)


if __name__ == "__main__":
    main()
