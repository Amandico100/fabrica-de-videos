# ruff: noqa: E501  (script de bancada: textos longos ficam numa linha só, de propósito)
"""Roda DENTRO da placa: Wan-Animate-2 DESTILADO (int8 convrot, Comfy-Org) pelos nós nativos do ComfyUI,
copiando o fluxo oficial `video_wan_animate2_distilled.json` (sem pré-processo: o vídeo-guia cru vira pose_video;
lcm, BasicScheduler simple, shift 5, cfg 1, nó WanAnimate2Cache opcional).

Grava out/<nome>.json, out/<nome>.done e o vídeo em out/<nome>.mp4 (o orquestrador espera por esses nomes).
Se o peso ainda estiver baixando, espera o arquivo-aviso --esperar-flag (até 15 min).
"""

import argparse
import json
import time
import urllib.error
from pathlib import Path

from cliente import NEGATIVO, W, amostrador, pico_vram, req

MODELO2 = "wan_animate_2_distill_int8_convrot.safetensors"
PESO = Path("/root/ComfyUI/models/diffusion_models") / MODELO2
TAM_PESO = 16_650_000_000  # ~16,65 GB (lista do HF); conferido abaixo com folga
POSITIVO2 = ("Character description: a man with short slicked-back blond hair and light stubble, wearing a white shirt, "
             "black tie, black vest and black trousers, sitting in a grey armchair, talking to the camera with natural "
             "facial expressions, precise lip movements and hand gestures.\n"
             "Background description: a sunny beach with white sand, calm sea, anchored sailboats and green hills, "
             "static camera, photorealistic.")
POSE2 = "Reference video of a man sitting in an armchair, talking to the camera and gesturing with his hands."


def grafo(a):
    g = {
        "11": {"class_type": "FabricaCarregarVideo", "inputs": {"caminho": str(W / a.guia), "max_quadros": a.quadros}},
        "30": {"class_type": "UNETLoader", "inputs": {"unet_name": a.unet, "weight_dtype": "default"}},
        "4": {"class_type": "CLIPLoader", "inputs": {"clip_name": "umt5_xxl_fp8_e4m3fn_scaled.safetensors", "type": "wan", "device": "default"}},
        "33": {"class_type": "CLIPTextEncode", "inputs": {"clip": ["4", 0], "text": a.positivo + (" " * a.variante)}},
        "34": {"class_type": "CLIPTextEncode", "inputs": {"clip": ["4", 0], "text": a.texto_pose}},
        "6": {"class_type": "CLIPTextEncode", "inputs": {"clip": ["4", 0], "text": NEGATIVO}},
        "7": {"class_type": "VAELoader", "inputs": {"vae_name": "wan_2.1_vae.safetensors"}},
        "8": {"class_type": "CLIPVisionLoader", "inputs": {"clip_name": "clip_vision_h.safetensors"}},
        "9": {"class_type": "FabricaCarregarImagem", "inputs": {"caminho": str(W / a.ref)}},
        "35": {"class_type": "ImageScale", "inputs": {"image": ["9", 0], "upscale_method": "area", "width": a.w, "height": a.h, "crop": "center"}},
        "36": {"class_type": "ImageScale", "inputs": {"image": ["11", 0], "upscale_method": "area", "width": a.w, "height": a.h, "crop": "center"}},
        "37": {"class_type": "ImageFromBatch", "inputs": {"image": ["36", 0], "batch_index": 0, "length": 1}},
        "10": {"class_type": "CLIPVisionEncode", "inputs": {"clip_vision": ["8", 0], "image": ["35", 0], "crop": "none"}},
        "38": {"class_type": "CLIPVisionEncode", "inputs": {"clip_vision": ["8", 0], "image": ["37", 0], "crop": "none"}},
        "39": {"class_type": "WanAnimate2ToVideo",
               "inputs": {"positive": ["33", 0], "negative": ["6", 0], "vae": ["7", 0], "width": a.w, "height": a.h,
                          "length": a.quadros, "batch_size": 1, "reference_image": ["35", 0], "pose_video": ["36", 0],
                          "clip_vision_output": ["10", 0], "positive_pose": ["34", 0],
                          "clip_vision_output_pose": ["38", 0], "video_frame_offset": 0, "pose_strength": a.pose_strength,
                          "pose_start_percent": 0.0, "pose_end_percent": 1.0, "reference_image_strength": 1.0}},
        "40": {"class_type": "KSamplerSelect", "inputs": {"sampler_name": a.sampler}},
    }
    base = ["30", 0]
    if a.compilar:  # torch.compile do modelo (o ganho só aparece da 2ª execução em diante)
        g["47"] = {"class_type": "TorchCompileModel", "inputs": {"model": ["30", 0], "backend": "inductor"}}
        base = ["47", 0]
    if a.janelas:  # como no fluxo oficial: janelas de 21 latentes, sobreposição 8, "standard_static" (o cache exige estático)
        g["46"] = {"class_type": "ContextWindowsManual",
                   "inputs": {"model": base, "context_length": 21, "context_overlap": a.sobreposicao, "context_schedule": "standard_static",
                              "context_stride": 1, "closed_loop": False, "fuse_method": "pyramid", "dim": 2, "freenoise": True,
                              "cond_retain_index_list": "0", "split_conds_to_windows": False, "latent_retain_index_list": "",
                              "causal_window_fix": True}}
        base = ["46", 0]
    if a.cache != "nao":
        g["31"] = {"class_type": "WanAnimate2Cache", "inputs": {"model": base, "device": a.cache, "dtype": "int8"}}
        base = ["31", 0]
    g["32"] = {"class_type": "ModelSamplingSD3", "inputs": {"model": base, "shift": 5.0}}
    g["41"] = {"class_type": "BasicScheduler", "inputs": {"model": base, "scheduler": "simple", "steps": a.passos, "denoise": 1.0}}
    g["42"] = {"class_type": "SamplerCustom",
               "inputs": {"model": ["32", 0], "add_noise": True, "noise_seed": a.seed, "cfg": a.cfg,
                          "positive": ["39", 0], "negative": ["39", 1], "sampler": ["40", 0], "sigmas": ["41", 0],
                          "latent_image": ["39", 2]}}
    g["43"] = {"class_type": "TrimVideoLatent", "inputs": {"samples": ["42", 0], "trim_amount": ["39", 3]}}
    g["44"] = {"class_type": "VAEDecode", "inputs": {"samples": ["43", 0], "vae": ["7", 0]}}
    g["45"] = {"class_type": "FabricaSalvarVideo", "inputs": {"images": ["44", 0], "caminho": a.saida, "fps": a.fps, "crf": 12}}
    return g


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--nome", required=True)
    ap.add_argument("--ref", default="in/ref_medio.jpg")
    ap.add_argument("--guia", default="in/guia_medio_16.mp4")
    ap.add_argument("--w", type=int, default=480)
    ap.add_argument("--h", type=int, default=832)
    ap.add_argument("--quadros", type=int, default=81)
    ap.add_argument("--passos", type=int, default=10)
    ap.add_argument("--cache", default="cpu", choices=["cpu", "gpu", "nao"])
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--variante", type=int, default=0)
    ap.add_argument("--pose-strength", type=float, default=1.0, help="força do vídeo-guia no WanAnimate2ToVideo")
    ap.add_argument("--unet", default=MODELO2, help="peso do modelo (base: wan_animate_2_int8_convrot.safetensors)")
    ap.add_argument("--cfg", type=float, default=1.0)
    ap.add_argument("--sampler", default="lcm")
    ap.add_argument("--esperar-flag", default="V2_PESO_OK", help="arquivo em /root/prova que avisa que o peso chegou")
    ap.add_argument("--sobreposicao", type=int, default=8, help="sobreposição das janelas, em latentes (1 latente = 4 quadros)")
    ap.add_argument("--compilar", action="store_true", help="torch.compile (TorchCompileModel, inductor)")
    ap.add_argument("--janelas", action="store_true", help="janelas de contexto (vídeo maior que 81 quadros)")
    ap.add_argument("--fps", type=int, default=16, help="qps gravado no mp4 (o do vídeo-guia)")
    ap.add_argument("--texto", default="", help="arquivo com o texto do personagem/cenário")
    ap.add_argument("--texto-pose", default="", help="arquivo com o texto do vídeo-guia")
    a = ap.parse_args()
    a.positivo = (W / a.texto).read_text(encoding="utf-8").strip() if a.texto else POSITIVO2
    a.texto_pose = (W / a.texto_pose).read_text(encoding="utf-8").strip() if a.texto_pose else POSE2
    a.saida = str(W / "out" / f"{a.nome}.mp4")
    met = {"nome": a.nome, "modelo": f"Wan-Animate-2 {'base' if 'distill' not in a.unet else 'distill'} int8 convrot (Comfy-Org)",
           "args": vars(a), "fluxo": "video_wan_animate2_distilled (nativo), sem pré-processo"}
    flag = Path("/root/prova") / a.esperar_flag
    t_esp = time.time()  # o peso pode estar baixando em segundo plano; espera até 15 min
    while time.time() - t_esp < 15 * 60 and not flag.exists():
        if Path(f"/root/prova/{a.esperar_flag}.falhou").exists():
            break
        time.sleep(10)
    met["espera_peso_s"] = round(time.time() - t_esp, 1)
    logc = W / "comfy.log"
    pos_log = logc.stat().st_size if logc.exists() else 0
    t0 = time.time()
    if not flag.exists():
        met["status"] = "falha"
        met["erro"] = f"peso não chegou ({a.esperar_flag})"
    else:
        try:
            r = req("/prompt", {"prompt": grafo(a), "client_id": "fabrica"})
            pid = r["prompt_id"]
            h = {}
            while time.time() - t0 < 50 * 60:  # pode esperar na fila atrás de outras rodadas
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
            met["nos_do_cache"] = msgs.get("execution_cached", {}).get("nodes")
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
