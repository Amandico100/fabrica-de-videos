# ruff: noqa: E501  (script de bancada: textos longos ficam numa linha só, de propósito)
"""Roda DENTRO da placa: SCAIL-2 int8 (Comfy-Org) no MODO ANIMAR, nós nativos do ComfyUI, copiando o fluxo oficial
`video_wan21_scail2_character_replacement_int8` com replacement_mode = False:
  - máscara por pessoa do SAM 3.1 (SAM3_VideoTrack no vídeo-guia e na imagem) -> SCAIL2ColoredMask (fundo preto no guia);
  - LoRA DPO 1,0 + LoRA lightx2v rank64 0,8; 6 passos, euler/simple, shift 5, CFG 1; decodifica a saída "denoised";
  - 512×896 em pé (lados múltiplos de 32); o nó reduz o vídeo-guia à metade internamente.
Grava out/<nome>.mp4, out/<nome>_mascara.mp4, out/<nome>.json e out/<nome>.done.
"""

import argparse
import json
import time
import urllib.error
from pathlib import Path

from cliente import W, amostrador, pico_vram, req


def grafo(a):
    return {
        "11": {"class_type": "FabricaCarregarVideo", "inputs": {"caminho": str(W / a.guia), "max_quadros": a.quadros}},
        "12": {"class_type": "ImageScale", "inputs": {"image": ["11", 0], "upscale_method": "area", "width": a.w, "height": a.h, "crop": "center"}},
        "9": {"class_type": "FabricaCarregarImagem", "inputs": {"caminho": str(W / a.ref)}},
        "13": {"class_type": "ImageScale", "inputs": {"image": ["9", 0], "upscale_method": "area", "width": a.w, "height": a.h, "crop": "center"}},
        "20": {"class_type": "CheckpointLoaderSimple", "inputs": {"ckpt_name": "sam3.1_multiplex_fp16.safetensors"}},
        "21": {"class_type": "CLIPTextEncode", "inputs": {"clip": ["20", 1], "text": a.alvo_sam}},
        "22": {"class_type": "CLIPTextEncode", "inputs": {"clip": ["20", 1], "text": a.alvo_sam}},
        "23": {"class_type": "SAM3_VideoTrack", "inputs": {"images": ["12", 0], "model": ["20", 0], "conditioning": ["21", 0],
                                                          "detection_threshold": 0.5, "max_objects": 4, "detect_interval": 1}},
        "24": {"class_type": "SAM3_VideoTrack", "inputs": {"images": ["13", 0], "model": ["20", 0], "conditioning": ["22", 0],
                                                          "detection_threshold": 0.5, "max_objects": 4, "detect_interval": 1}},
        # só a maior pessoa (o personagem), nas duas máscaras; fundo preto no guia = modo animar
        "25": {"class_type": "SCAIL2ColoredMask", "inputs": {"driving_track_data": ["23", 0], "ref_track_data": ["24", 0],
                                                            "object_indices": "0", "sort_by": "area", "replacement_mode": False}},
        "30": {"class_type": "UNETLoader", "inputs": {"unet_name": "wan2.1_14B_SCAIL_2_int8_convrot.safetensors", "weight_dtype": "default"}},
        "31": {"class_type": "LoraLoaderModelOnly", "inputs": {"model": ["30", 0], "lora_name": "wan2.1_SCAIL_2_DPO_lora_bf16.safetensors", "strength_model": 1.0}},
        "32": {"class_type": "LoraLoaderModelOnly", "inputs": {"model": ["31", 0], "lora_name": "lightx2v_I2V_14B_480p_cfg_step_distill_rank64_bf16.safetensors", "strength_model": 0.8}},
        "33": {"class_type": "ModelSamplingSD3", "inputs": {"model": ["32", 0], "shift": 5.0}},
        "4": {"class_type": "CLIPLoader", "inputs": {"clip_name": "umt5_xxl_fp8_e4m3fn_scaled.safetensors", "type": "wan", "device": "default"}},
        "5": {"class_type": "CLIPTextEncode", "inputs": {"clip": ["4", 0], "text": a.positivo}},
        "6": {"class_type": "CLIPTextEncode", "inputs": {"clip": ["4", 0], "text": ""}},
        "7": {"class_type": "VAELoader", "inputs": {"vae_name": "wan_2.1_vae.safetensors"}},
        "8": {"class_type": "CLIPVisionLoader", "inputs": {"clip_name": "clip_vision_h.safetensors"}},
        "10": {"class_type": "CLIPVisionEncode", "inputs": {"clip_vision": ["8", 0], "image": ["13", 0], "crop": "none"}},
        "34": {"class_type": "WanSCAILToVideo",
               "inputs": {"positive": ["5", 0], "negative": ["6", 0], "vae": ["7", 0], "width": a.w, "height": a.h, "length": a.quadros,
                          "batch_size": 1, "pose_video": ["12", 0], "pose_video_mask": ["25", 0], "replacement_mode": False,
                          "pose_strength": a.pose_strength, "pose_start": 0.0, "pose_end": 1.0, "reference_image": ["13", 0],
                          "reference_image_mask": ["25", 1], "clip_vision_output": ["10", 0], "video_frame_offset": 0,
                          "previous_frame_count": 5}},
        "35": {"class_type": "KSamplerSelect", "inputs": {"sampler_name": "euler"}},
        "36": {"class_type": "BasicScheduler", "inputs": {"model": ["32", 0], "scheduler": "simple", "steps": a.passos, "denoise": 1.0}},
        "37": {"class_type": "SamplerCustom", "inputs": {"model": ["33", 0], "add_noise": True, "noise_seed": a.seed, "cfg": 1.0,
                                                        "positive": ["34", 0], "negative": ["34", 1], "sampler": ["35", 0],
                                                        "sigmas": ["36", 0], "latent_image": ["34", 2]}},
        "38": {"class_type": "VAEDecode", "inputs": {"samples": ["37", 1], "vae": ["7", 0]}},
        "39": {"class_type": "FabricaSalvarVideo", "inputs": {"images": ["38", 0], "caminho": str(W / "out" / f"{a.nome}.mp4"), "fps": a.fps, "crf": 12}},
        "40": {"class_type": "FabricaSalvarVideo", "inputs": {"images": ["25", 0], "caminho": str(W / "out" / f"{a.nome}_mascara.mp4"), "fps": a.fps, "crf": 18}},
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--nome", required=True)
    ap.add_argument("--ref", required=True)
    ap.add_argument("--guia", required=True)
    ap.add_argument("--texto", required=True, help="arquivo (relativo a /root/prova) com o texto positivo")
    ap.add_argument("--alvo-sam", default="man", help="o que o SAM 3.1 procura no guia e na imagem")
    ap.add_argument("--w", type=int, default=512)
    ap.add_argument("--h", type=int, default=896)
    ap.add_argument("--quadros", type=int, default=81)
    ap.add_argument("--passos", type=int, default=6)
    ap.add_argument("--pose-strength", type=float, default=1.0)
    ap.add_argument("--fps", type=int, default=16)
    ap.add_argument("--seed", type=int, default=42)
    a = ap.parse_args()
    a.positivo = (W / a.texto).read_text(encoding="utf-8").strip()
    met = {"nome": a.nome, "modelo": "SCAIL-2 int8 convrot (Comfy-Org) + DPO 1.0 + lightx2v rank64 0.8, modo animar", "args": vars(a)}
    flag = Path("/root/prova/SCAIL_OK")
    t_esp = time.time()
    while time.time() - t_esp < 15 * 60 and not flag.exists() and not Path("/root/prova/SCAIL_OK.falhou").exists():
        time.sleep(10)
    met["espera_peso_s"] = round(time.time() - t_esp, 1)
    logc = W / "comfy.log"
    pos_log = logc.stat().st_size if logc.exists() else 0
    t0 = time.time()
    if not flag.exists():
        met["status"] = "falha"
        met["erro"] = "pesos do SCAIL-2 / SAM 3.1 não chegaram"
    else:
        try:
            pid = req("/prompt", {"prompt": grafo(a), "client_id": "fabrica"})["prompt_id"]
            h = {}
            while time.time() - t0 < 40 * 60:
                time.sleep(2)
                h = req(f"/history/{pid}")
                if pid in h and h[pid].get("status", {}).get("status_str") in ("success", "error"):
                    break
            st = h.get(pid, {}).get("status", {})
            met["status"] = st.get("status_str")
            msgs = {m[0]: m[1] for m in st.get("messages", [])}
            ini = msgs.get("execution_start", {}).get("timestamp")
            fim = (msgs.get("execution_success") or msgs.get("execution_error") or {}).get("timestamp")
            met["execucao_s"] = round((fim - ini) / 1000, 2) if ini and fim else None
            if "execution_error" in msgs:
                e = msgs["execution_error"]
                met["erro"] = {k: e.get(k) for k in ("node_id", "node_type", "exception_message")}
                met["erro_trace"] = "".join(e.get("traceback") or [])[-3000:]
        except urllib.error.HTTPError as e:
            met["status"] = "recusado"
            met["erro"] = e.read().decode("utf-8", "replace")[:4000]
        except Exception as e:  # noqa: BLE001
            met["status"] = "falha"
            met["erro"] = repr(e)
    t1 = time.time()
    met["parede_s"] = round(t1 - t0, 2)
    met["vram_pico_mib"] = pico_vram(t0, t1)
    try:
        with open(logc, "rb") as f:
            f.seek(pos_log)
            novo = f.read().decode("utf-8", "replace").replace("\r", "\n")
        met["amostragem_s"], met["velocidade"] = amostrador(novo, a.passos)
        met["log_trecho"] = "\n".join(x for x in novo.splitlines() if x.strip() and "%|" not in x)[-2500:]
    except OSError:
        pass
    (W / "out" / f"{a.nome}.json").write_text(json.dumps(met, indent=1, ensure_ascii=False))
    (W / "out" / f"{a.nome}.done").write_text(f"status={met['status']}\n")


if __name__ == "__main__":
    main()
