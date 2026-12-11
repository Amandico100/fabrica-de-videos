# ruff: noqa: E501
"""Roda DENTRO da placa (prova 19, camadas): monta o fluxo do ComfyUI (nós nativos), manda para 127.0.0.1:8188,
espera e grava out/<nome>.json com tempos. Sai com código 0 só se deu certo (a fila confere as saídas).

Tipos:
  wan    placa de fundo viva: Wan 2.2 I2V 14B fp8 + LoRA lightx2v 4 passos (alto 0-2, baixo 2-4), CFG 1, euler/simple, shift 5
         (cópia do modelo oficial video_wan2_2_14B_i2v com a LoRA ligada)
  sam    SAM 3.1 por texto num vídeo -> trilha com cada objeto separado (.npz)
  biref  BiRefNet_HR-matting (nativo, RemoveBackground) quadro a quadro -> alfa .npz
  fvsr   FlashVSR v1.1 (nó smthemex, núcleo nativo do ComfyUI; sem Block-Sparse-Attention = caminho SDPA) -> mp4
"""

import argparse
import json
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

W = Path("/root/prova")
URL = "http://127.0.0.1:8188"
NEG_WAN = ("色调艳丽，过曝，静态，细节模糊不清，字幕，风格，作品，画作，画面，静止，整体发灰，最差质量，低质量，JPEG压缩残留，丑陋的，残缺的，"
           "多余的手指，画得不好的手部，画得不好的脸部，畸形的，毁容的，形态畸形的肢体，手指融合，静止不动的画面，杂乱的背景，三条腿，倒着走, "
           "camera movement, camera shake, zoom, pan, tilt, dolly, handheld, deformed faces, morphing people, melting, extra limbs, "
           "person walking into the foreground, close-up person, text, watermark, logo")


def req(caminho, corpo=None, timeout=60):
    dados = json.dumps(corpo).encode() if corpo is not None else None
    r = urllib.request.Request(URL + caminho, data=dados, headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(r, timeout=timeout) as f:
        txt = f.read().decode()
        return json.loads(txt) if txt.strip() else {}


def g_wan(a):
    texto = (W / a.texto).read_text(encoding="utf-8").strip()
    out = str(W / "out" / f"{a.nome}.mp4")
    return {
        "1": {"class_type": "UNETLoader", "inputs": {"unet_name": "wan2.2_i2v_high_noise_14B_fp8_scaled.safetensors", "weight_dtype": "default"}},
        "2": {"class_type": "UNETLoader", "inputs": {"unet_name": "wan2.2_i2v_low_noise_14B_fp8_scaled.safetensors", "weight_dtype": "default"}},
        "3": {"class_type": "LoraLoaderModelOnly", "inputs": {"model": ["1", 0], "lora_name": "wan2.2_i2v_lightx2v_4steps_lora_v1_high_noise.safetensors", "strength_model": 1.0}},
        "4": {"class_type": "LoraLoaderModelOnly", "inputs": {"model": ["2", 0], "lora_name": "wan2.2_i2v_lightx2v_4steps_lora_v1_low_noise.safetensors", "strength_model": 1.0}},
        "5": {"class_type": "ModelSamplingSD3", "inputs": {"model": ["3", 0], "shift": 5.0}},
        "6": {"class_type": "ModelSamplingSD3", "inputs": {"model": ["4", 0], "shift": 5.0}},
        "7": {"class_type": "CLIPLoader", "inputs": {"clip_name": "umt5_xxl_fp8_e4m3fn_scaled.safetensors", "type": "wan", "device": "default"}},
        "8": {"class_type": "CLIPTextEncode", "inputs": {"clip": ["7", 0], "text": texto}},
        "9": {"class_type": "CLIPTextEncode", "inputs": {"clip": ["7", 0], "text": NEG_WAN}},
        "10": {"class_type": "VAELoader", "inputs": {"vae_name": "wan_2.1_vae.safetensors"}},
        "11": {"class_type": "FabricaCarregarImagem", "inputs": {"caminho": str(W / a.imagem)}},
        "12": {"class_type": "WanImageToVideo", "inputs": {"positive": ["8", 0], "negative": ["9", 0], "vae": ["10", 0], "width": a.w, "height": a.h,
                                                          "length": a.quadros, "batch_size": 1, "start_image": ["11", 0]}},
        "13": {"class_type": "KSamplerAdvanced", "inputs": {"model": ["5", 0], "add_noise": "enable", "noise_seed": a.seed, "steps": 4, "cfg": 1.0,
                                                           "sampler_name": "euler", "scheduler": "simple", "positive": ["12", 0], "negative": ["12", 1],
                                                           "latent_image": ["12", 2], "start_at_step": 0, "end_at_step": 2, "return_with_leftover_noise": "enable"}},
        "14": {"class_type": "KSamplerAdvanced", "inputs": {"model": ["6", 0], "add_noise": "disable", "noise_seed": 0, "steps": 4, "cfg": 1.0,
                                                           "sampler_name": "euler", "scheduler": "simple", "positive": ["12", 0], "negative": ["12", 1],
                                                           "latent_image": ["13", 0], "start_at_step": 2, "end_at_step": 10000, "return_with_leftover_noise": "disable"}},
        "15": {"class_type": "VAEDecode", "inputs": {"samples": ["14", 0], "vae": ["10", 0]}},
        "16": {"class_type": "FabricaSalvarVideo", "inputs": {"images": ["15", 0], "caminho": out, "fps": 16, "crf": 14}},
    }, [out]


def g_sam(a):
    out = str(W / "out" / f"{a.nome}.npz")
    return {
        "1": {"class_type": "FabricaCarregarVideo", "inputs": {"caminho": str(W / a.video), "max_quadros": 0}},
        "2": {"class_type": "CheckpointLoaderSimple", "inputs": {"ckpt_name": "sam3.1_multiplex_fp16.safetensors"}},
        "3": {"class_type": "CLIPTextEncode", "inputs": {"clip": ["2", 1], "text": a.alvo}},
        "4": {"class_type": "SAM3_VideoTrack", "inputs": {"images": ["1", 0], "model": ["2", 0], "conditioning": ["3", 0],
                                                         "detection_threshold": a.limiar, "max_objects": 4, "detect_interval": 1}},
        "5": {"class_type": "FabricaSalvarTrilha", "inputs": {"track_data": ["4", 0], "caminho": out}},
    }, [out]


def g_biref(a):
    out = str(W / "out" / f"{a.nome}.npz")
    return {
        "1": {"class_type": "FabricaCarregarVideo", "inputs": {"caminho": str(W / a.video), "max_quadros": 0}},
        "2": {"class_type": "LoadBackgroundRemovalModel", "inputs": {"bg_removal_name": "birefnet_hr_matting.safetensors"}},
        "3": {"class_type": "RemoveBackground", "inputs": {"bg_removal_model": ["2", 0], "image": ["1", 0], "resolution": a.res}},
        "4": {"class_type": "FabricaSalvarMascara", "inputs": {"mask": ["3", 0], "caminho": out}},
    }, [out]


def g_fvsr(a):
    out = str(W / "out" / f"{a.nome}.mp4")
    return {
        "1": {"class_type": "FabricaCarregarVideo", "inputs": {"caminho": str(W / a.video), "max_quadros": 0}},
        "2": {"class_type": "FlashVSR_SM_Model", "inputs": {"dit": "diffusion_pytorch_model_streaming_dmd.safetensors", "lq_proj": "LQ_proj_in.ckpt",
                                                           "prompt_embed": "posi_prompt.pth", "version": "1.1"}},
        "3": {"class_type": "FlashVSR_SM_Sampler", "inputs": {"model": ["2", 0], "image": ["1", 0], "width": a.w, "height": a.h, "seed": 0, "scale": a.escala,
                                                             "kv_ratio": 3.5, "local_range": 11, "sparse_ratio": 2.0, "offload": True, "chunk_q": 2048, "long_mode": False}},
        "4": {"class_type": "FlashVSR_SM_Vae", "inputs": {"vae": "none", "tcd_encoder": "TCDecoder.ckpt"}},
        "5": {"class_type": "FlashVSR_SM_Decoder", "inputs": {"latent": ["3", 0], "vae": ["4", 0], "tiled": True, "tile_size": 64, "overlap": 16,
                                                             "temporal_size": 64, "temporal_overlap": 8, "color_fix": True, "fix_method": "wavelet"}},
        "6": {"class_type": "FabricaSalvarVideo", "inputs": {"images": ["5", 0], "caminho": out, "fps": 16, "crf": 15}},
    }, [out]


def pico_vram(t0, t1):
    try:
        pico = 0
        for linha in (W / "vram.log").read_text().splitlines():
            p = linha.split(",")
            if len(p) >= 2 and t0 <= float(p[0]) <= t1:
                pico = max(pico, int(float(p[1])))
        return pico
    except (OSError, ValueError):
        return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("tipo", choices=["wan", "sam", "biref", "fvsr"])
    ap.add_argument("--nome", required=True)
    ap.add_argument("--imagem", default="in/fundo_720.png")
    ap.add_argument("--texto", default="in/texto_fundo.txt")
    ap.add_argument("--video", default="in/personagem_1080.mp4")
    ap.add_argument("--alvo", default="man")
    ap.add_argument("--limiar", type=float, default=0.5)
    ap.add_argument("--res", type=int, default=2048)
    ap.add_argument("--w", type=int, default=720)
    ap.add_argument("--h", type=int, default=1280)
    ap.add_argument("--escala", type=int, default=2)
    ap.add_argument("--quadros", type=int, default=81)
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--liberar", action="store_true", help="descarrega os modelos do ComfyUI antes (troca de família de modelo)")
    ap.add_argument("--res-arquivo", default="", help="se existir, lê 'L A' (largura altura) deste arquivo (decisão do orquestrador)")
    a = ap.parse_args()
    if a.res_arquivo and (W / a.res_arquivo).exists():
        a.w, a.h = map(int, (W / a.res_arquivo).read_text().split()[:2])
    grafo, saidas = {"wan": g_wan, "sam": g_sam, "biref": g_biref, "fvsr": g_fvsr}[a.tipo](a)
    met = {"nome": a.nome, "tipo": a.tipo, "args": vars(a)}
    if a.liberar:
        try:
            req("/free", {"unload_models": True, "free_memory": True})
            time.sleep(3)
        except Exception as e:  # noqa: BLE001
            met["liberar_erro"] = repr(e)
    t0 = time.time()
    try:
        pid = req("/prompt", {"prompt": grafo, "client_id": "fabrica"})["prompt_id"]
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
    (W / "out" / f"{a.nome}.json").write_text(json.dumps(met, indent=1, ensure_ascii=False))
    print(json.dumps({k: met.get(k) for k in ("status", "execucao_s", "parede_s", "vram_pico_mib", "erro")}, ensure_ascii=False))
    ok = met.get("status") == "success" and all(Path(s).exists() for s in saidas)
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
