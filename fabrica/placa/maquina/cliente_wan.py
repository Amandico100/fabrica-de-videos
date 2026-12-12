# ruff: noqa: E501  (roda na placa: textos longos ficam numa linha só, de propósito)
"""Roda DENTRO da placa: Wan-Animate-2 DESTILADO (int8 convrot, Comfy-Org) pelos nós nativos do ComfyUI.

Cópia autocontida de bancada/placa/wananimate/cliente_v2.py (+ as funções que ele importava de cliente.py),
o fluxo provado nas provas 18 a 21: fluxo oficial `video_wan_animate2_distilled.json`, sem pré-processo (o
vídeo-guia cru vira pose_video), lcm, BasicScheduler simple, shift 5, cfg 1, janelas de 21 latentes.

Grava out/<nome>.json, out/<nome>.done e o vídeo em out/<nome>.mp4 (o motor espera por esses nomes).
"""

import argparse
import datetime as dt
import json
import re
import time
import urllib.error
import urllib.request
from pathlib import Path

W = Path("/root/prova")
URL = "http://127.0.0.1:8188"
MODELO2 = "wan_animate_2_distill_int8_convrot.safetensors"
NEGATIVO = ("色调艳丽，过曝，静态，细节模糊不清，字幕，风格，作品，画作，画面，静止，整体发灰，最差质量，低质量，JPEG压缩残留，丑陋的，残缺的，"
            "多余的手指，画得不好的手部，画得不好的脸部，畸形的，毁容的，形态畸形的肢体，手指融合，静止不动的画面，杂乱的背景，三条腿，背景人很多，倒着走, "
            "closed mouth, frozen face, plastic skin, extra fingers, warped hands, camera movement")


def req(caminho, corpo=None):
    dados = json.dumps(corpo).encode() if corpo is not None else None
    r = urllib.request.Request(URL + caminho, data=dados, headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(r, timeout=60) as f:
        return json.loads(f.read().decode())


def pico_vram(t0, t1):
    pico = 0
    try:
        for linha in (W / "vram.log").read_text(errors="replace").splitlines():
            p = [x.strip() for x in linha.split(",")]
            if len(p) < 2:
                continue
            try:
                t = dt.datetime.strptime(p[0][:19], "%Y/%m/%d %H:%M:%S").timestamp()
                mib = int(p[1].split()[0])
            except ValueError:
                continue
            if t0 - 1 <= t <= t1 + 1:
                pico = max(pico, mib)
    except OSError:
        pass
    return pico


def amostrador(log_novo, passos):
    """Último 'n/n [mm:ss<' do KSampler no log do ComfyUI (tempo só da amostragem)."""
    seg = None
    for m in re.finditer(r"(\d+)/(\d+) \[(\d+):(\d+)(?::(\d+))?<", log_novo):
        if int(m.group(1)) == int(m.group(2)) == passos:
            if m.group(5):
                seg = int(m.group(3)) * 3600 + int(m.group(4)) * 60 + int(m.group(5))
            else:
                seg = int(m.group(3)) * 60 + int(m.group(4))
    its = re.findall(r"(\d+\.\d+)(s/it|it/s)\]", log_novo)
    return seg, (its[-1] if its else None)


def grafo(a):
    g = {
        "11": {"class_type": "FabricaCarregarVideo", "inputs": {"caminho": str(W / a.guia), "max_quadros": a.quadros}},
        "30": {"class_type": "UNETLoader", "inputs": {"unet_name": MODELO2, "weight_dtype": "default"}},
        "4": {"class_type": "CLIPLoader", "inputs": {"clip_name": "umt5_xxl_fp8_e4m3fn_scaled.safetensors", "type": "wan", "device": "default"}},
        "33": {"class_type": "CLIPTextEncode", "inputs": {"clip": ["4", 0], "text": a.positivo}},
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
                          "clip_vision_output_pose": ["38", 0], "video_frame_offset": 0, "pose_strength": 1.0,
                          "pose_start_percent": 0.0, "pose_end_percent": 1.0, "reference_image_strength": 1.0}},
        "40": {"class_type": "KSamplerSelect", "inputs": {"sampler_name": "lcm"}},
    }
    base = ["30", 0]
    if a.quadros > 81:  # como no fluxo oficial: janelas de 21 latentes, sobreposição 8, "standard_static"
        g["46"] = {"class_type": "ContextWindowsManual",
                   "inputs": {"model": base, "context_length": 21, "context_overlap": 8, "context_schedule": "standard_static",
                              "context_stride": 1, "closed_loop": False, "fuse_method": "pyramid", "dim": 2, "freenoise": True,
                              "cond_retain_index_list": "0", "split_conds_to_windows": False, "latent_retain_index_list": "",
                              "causal_window_fix": True}}
        base = ["46", 0]
    g["31"] = {"class_type": "WanAnimate2Cache", "inputs": {"model": base, "device": "cpu", "dtype": "int8"}}
    base = ["31", 0]
    g["32"] = {"class_type": "ModelSamplingSD3", "inputs": {"model": base, "shift": 5.0}}
    g["41"] = {"class_type": "BasicScheduler", "inputs": {"model": base, "scheduler": "simple", "steps": a.passos, "denoise": 1.0}}
    g["42"] = {"class_type": "SamplerCustom",
               "inputs": {"model": ["32", 0], "add_noise": True, "noise_seed": a.seed, "cfg": 1.0,
                          "positive": ["39", 0], "negative": ["39", 1], "sampler": ["40", 0], "sigmas": ["41", 0],
                          "latent_image": ["39", 2]}}
    g["43"] = {"class_type": "TrimVideoLatent", "inputs": {"samples": ["42", 0], "trim_amount": ["39", 3]}}
    g["44"] = {"class_type": "VAEDecode", "inputs": {"samples": ["43", 0], "vae": ["7", 0]}}
    g["45"] = {"class_type": "FabricaSalvarVideo", "inputs": {"images": ["44", 0], "caminho": a.saida, "fps": a.fps, "crf": 12}}
    return g


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--nome", required=True)
    ap.add_argument("--ref", required=True, help="imagem-base, relativa a /root/prova")
    ap.add_argument("--guia", required=True, help="vídeo da atuação, relativo a /root/prova")
    ap.add_argument("--texto", required=True, help="arquivo com o texto do personagem e do cenário")
    ap.add_argument("--texto-pose", required=True, help="arquivo com o texto do vídeo-guia")
    ap.add_argument("--w", type=int, default=480)
    ap.add_argument("--h", type=int, default=832)
    ap.add_argument("--quadros", type=int, default=121)
    ap.add_argument("--passos", type=int, default=4)
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--fps", type=int, default=24)
    a = ap.parse_args()
    a.positivo = (W / a.texto).read_text(encoding="utf-8").strip()
    a.texto_pose = (W / a.texto_pose).read_text(encoding="utf-8").strip()
    a.saida = str(W / "out" / f"{a.nome}.mp4")
    met = {"nome": a.nome, "modelo": "Wan-Animate-2 distill int8 convrot (Comfy-Org)", "args": vars(a),
           "fluxo": "video_wan_animate2_distilled (nativo), sem pré-processo"}
    flag = W / "V2_PESO_OK"
    t_esp = time.time()
    while time.time() - t_esp < 15 * 60 and not flag.exists():
        time.sleep(5)
    met["espera_peso_s"] = round(time.time() - t_esp, 1)
    logc = W / "comfy.log"
    pos_log = logc.stat().st_size if logc.exists() else 0
    t0 = time.time()
    if not flag.exists():
        met["status"] = "falha"
        met["erro"] = "peso não chegou"
    else:
        try:
            r = req("/prompt", {"prompt": grafo(a), "client_id": "fabrica"})
            pid = r["prompt_id"]
            h = {}
            while time.time() - t0 < 50 * 60:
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
    except OSError:
        pass
    (W / "out" / f"{a.nome}.json").write_text(json.dumps(met, indent=1, ensure_ascii=False))
    (W / "out" / f"{a.nome}.done").write_text(f"status={met['status']}\n")


if __name__ == "__main__":
    main()
