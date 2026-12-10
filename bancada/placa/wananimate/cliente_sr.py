# ruff: noqa: E501  (script de bancada: textos longos ficam numa linha só, de propósito)
"""Roda DENTRO da placa: ampliação aberta com SeedVR2 3B int8 (nós nativos do ComfyUI, fluxo do modelo oficial
`utility_seedvr2_3b_int8_upscale_video`, sem divisão em pedaços): 1 passo, euler/simple, correção de cor "lab".

Entrada: um mp4 já gerado na placa (ex.: out/medico_v2_480_4p.mp4). Saída: out/<nome>.mp4 em --w × --h.
--pular/--quadros permitem ampliar por trechos se o vídeo inteiro não couber na memória.
"""

import argparse
import json
import time
import urllib.error

from cliente import W, pico_vram, req


def grafo(a):
    return {
        "1": {"class_type": "FabricaCarregarVideo", "inputs": {"caminho": str(W / a.entrada), "max_quadros": a.quadros, "pular": a.pular}},
        "2": {"class_type": "ImageScale", "inputs": {"image": ["1", 0], "upscale_method": "lanczos", "width": a.w, "height": a.h, "crop": "center"}},
        "3": {"class_type": "SeedVR2Preprocess", "inputs": {"resized_images": ["2", 0]}},
        "4": {"class_type": "VAELoader", "inputs": {"vae_name": "seedvr2_ema_vae_fp16.safetensors"}},
        "5": {"class_type": "UNETLoader", "inputs": {"unet_name": "seedvr2_3b_int8_convrot.safetensors", "weight_dtype": "default"}},
        "6": {"class_type": "VAEEncode", "inputs": {"pixels": ["3", 0], "vae": ["4", 0]}},
        "7": {"class_type": "SeedVR2Conditioning", "inputs": {"model": ["5", 0], "vae_conditioning": ["6", 0]}},
        "8": {"class_type": "KSampler", "inputs": {"model": ["5", 0], "seed": a.seed, "steps": 1, "cfg": 1.0, "sampler_name": "euler",
                                                   "scheduler": "simple", "positive": ["7", 0], "negative": ["7", 1],
                                                   "latent_image": ["6", 0], "denoise": 1.0}},
        "9": {"class_type": "VAEDecode", "inputs": {"samples": ["8", 0], "vae": ["4", 0]}},
        "10": {"class_type": "SeedVR2PostProcessing", "inputs": {"images": ["9", 0], "original_resized_images": ["2", 0], "color_correction_method": "lab"}},
        "11": {"class_type": "FabricaSalvarVideo", "inputs": {"images": ["10", 0], "caminho": str(W / "out" / f"{a.nome}.mp4"), "fps": a.fps, "crf": 14}},
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--nome", required=True)
    ap.add_argument("--entrada", required=True)
    ap.add_argument("--w", type=int, default=1080)
    ap.add_argument("--h", type=int, default=1920)
    ap.add_argument("--quadros", type=int, default=0)
    ap.add_argument("--pular", type=int, default=0)
    ap.add_argument("--fps", type=int, default=16)
    ap.add_argument("--seed", type=int, default=42)
    a = ap.parse_args()
    met = {"nome": a.nome, "modelo": "SeedVR2 3B int8 convrot (Comfy-Org), 1 passo", "args": vars(a)}
    t0 = time.time()
    try:
        pid = req("/prompt", {"prompt": grafo(a), "client_id": "fabrica"})["prompt_id"]
        h = {}
        while time.time() - t0 < 30 * 60:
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
    (W / "out" / f"{a.nome}.done").write_text(f"status={met['status']}\n")


if __name__ == "__main__":
    main()
