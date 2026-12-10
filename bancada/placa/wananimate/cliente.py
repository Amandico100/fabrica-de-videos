# ruff: noqa: E501  (script de bancada: comandos e textos longos ficam numa linha só, de propósito)
"""Roda DENTRO da placa: monta o fluxo Wan2.2-Animate (nós nativos do ComfyUI + pré-processo do kijai),
manda para o ComfyUI local (127.0.0.1:8188), espera e grava out/<nome>.json com os tempos.

Modo animate: sem background_video e sem character_mask (o cenário vem da imagem de referência).
Uso:
  python cliente.py --nome r1 --ref in/quadro_c_medio.png --guia in/guia_medio_16.mp4 --w 480 --h 832 \
      --passos 4 --cfg 1 --lora 1.0 --sampler lcm [--so-pre] [--seed 42] [--variante 0]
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
MODELO = "Wan2_2-Animate-14B_fp8_scaled_e4m3fn_KJ_v2.safetensors"
LORA = "lightx2v_I2V_14B_480p_cfg_step_distill_rank64_bf16.safetensors"
POSITIVO = ("A man sitting in an armchair on the beach speaks to the camera, with natural head motion, hand gestures, "
            "facial expressions and precise lip movements of his speech. Gentle waves and boats in the background. "
            "Static camera, natural sunlight, photorealistic.")
NEGATIVO = ("色调艳丽，过曝，静态，细节模糊不清，字幕，风格，作品，画作，画面，静止，整体发灰，最差质量，低质量，JPEG压缩残留，丑陋的，残缺的，"
            "多余的手指，画得不好的手部，画得不好的脸部，畸形的，毁容的，形态畸形的肢体，手指融合，静止不动的画面，杂乱的背景，三条腿，背景人很多，倒着走, "
            "closed mouth, frozen face, plastic skin, extra fingers, warped hands, camera movement")


def req(caminho, corpo=None):
    dados = json.dumps(corpo).encode() if corpo is not None else None
    r = urllib.request.Request(URL + caminho, data=dados, headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(r, timeout=60) as f:
        return json.loads(f.read().decode())


def grafo(a):
    larg_guia, alt_guia = 720, 1280
    g = {
        # pré-processo (mesmos ids e entradas no modo --so-pre: o ComfyUI reaproveita do cache)
        "11": {"class_type": "FabricaCarregarVideo", "inputs": {"caminho": str(W / a.guia), "max_quadros": a.quadros}},
        "12": {"class_type": "OnnxDetectionModelLoader",
               "inputs": {"vitpose_model": "vitpose_h_wholebody_model.onnx", "yolo_model": "yolov10m.onnx",
                          "onnx_device": "CUDAExecutionProvider"}},
        "13": {"class_type": "PoseAndFaceDetection",
               "inputs": {"model": ["12", 0], "images": ["11", 0], "width": larg_guia, "height": alt_guia,
                          "face_padding": 0}},
        "14": {"class_type": "DrawViTPose",
               "inputs": {"pose_data": ["13", 0], "width": larg_guia, "height": alt_guia, "retarget_padding": 16,
                          "body_stick_width": -1, "hand_stick_width": -1, "draw_head": True}},
        "20": {"class_type": "FabricaSalvarVideo",
               "inputs": {"images": ["14", 0], "caminho": str(W / "out" / f"pose_{Path(a.guia).stem}.mp4"),
                          "fps": 16, "crf": 18}},
        "21": {"class_type": "FabricaSalvarVideo",
               "inputs": {"images": ["13", 1], "caminho": str(W / "out" / f"rosto_{Path(a.guia).stem}.mp4"),
                          "fps": 16, "crf": 18}},
    }
    if a.so_pre:
        return g
    modelo_saida = ["1", 0]
    g["1"] = {"class_type": "UNETLoader", "inputs": {"unet_name": MODELO, "weight_dtype": "default"}}
    if a.lora > 0:
        g["2"] = {"class_type": "LoraLoaderModelOnly",
                  "inputs": {"model": ["1", 0], "lora_name": LORA, "strength_model": a.lora}}
        modelo_saida = ["2", 0]
    g["3"] = {"class_type": "ModelSamplingSD3", "inputs": {"model": modelo_saida, "shift": a.shift}}
    g["4"] = {"class_type": "CLIPLoader",
              "inputs": {"clip_name": "umt5_xxl_fp8_e4m3fn_scaled.safetensors", "type": "wan", "device": "default"}}
    g["5"] = {"class_type": "CLIPTextEncode", "inputs": {"clip": ["4", 0], "text": getattr(a, "positivo", POSITIVO) + (" " * a.variante)}}
    g["6"] = {"class_type": "CLIPTextEncode", "inputs": {"clip": ["4", 0], "text": NEGATIVO}}
    g["7"] = {"class_type": "VAELoader", "inputs": {"vae_name": "wan_2.1_vae.safetensors"}}
    g["8"] = {"class_type": "CLIPVisionLoader", "inputs": {"clip_name": "clip_vision_h.safetensors"}}
    g["9"] = {"class_type": "FabricaCarregarImagem", "inputs": {"caminho": str(W / a.ref)}}
    g["10"] = {"class_type": "CLIPVisionEncode", "inputs": {"clip_vision": ["8", 0], "image": ["9", 0], "crop": "none"}}
    g["15"] = {"class_type": "WanAnimateToVideo",
               "inputs": {"positive": ["5", 0], "negative": ["6", 0], "vae": ["7", 0], "width": a.w, "height": a.h,
                          "length": a.quadros, "batch_size": 1, "clip_vision_output": ["10", 0],
                          "reference_image": ["9", 0], "face_video": ["13", 1], "pose_video": ["14", 0],
                          "continue_motion_max_frames": 5, "video_frame_offset": 0}}
    g["16"] = {"class_type": "KSampler",
               "inputs": {"model": ["3", 0], "seed": a.seed, "steps": a.passos, "cfg": a.cfg,
                          "sampler_name": a.sampler, "scheduler": "simple", "positive": ["15", 0],
                          "negative": ["15", 1], "latent_image": ["15", 2], "denoise": 1.0}}
    g["17"] = {"class_type": "TrimVideoLatent", "inputs": {"samples": ["16", 0], "trim_amount": ["15", 3]}}
    g["18"] = {"class_type": "VAEDecode", "inputs": {"samples": ["17", 0], "vae": ["7", 0]}}
    g["19"] = {"class_type": "FabricaSalvarVideo",
               "inputs": {"images": ["18", 0], "caminho": str(W / "out" / f"{a.nome}.mp4"), "fps": 16, "crf": 12}}
    return g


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


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--nome", required=True)
    ap.add_argument("--ref", required=True)
    ap.add_argument("--guia", required=True)
    ap.add_argument("--w", type=int, default=480)
    ap.add_argument("--h", type=int, default=832)
    ap.add_argument("--quadros", type=int, default=81)
    ap.add_argument("--passos", type=int, default=4)
    ap.add_argument("--cfg", type=float, default=1.0)
    ap.add_argument("--lora", type=float, default=1.0)
    ap.add_argument("--shift", type=float, default=8.0)
    ap.add_argument("--sampler", default="lcm")
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--variante", type=int, default=0)
    ap.add_argument("--so-pre", action="store_true")
    ap.add_argument("--texto", default="", help="arquivo (relativo a /root/prova) com o texto positivo")
    a = ap.parse_args()
    a.positivo = (W / a.texto).read_text(encoding="utf-8").strip() if a.texto else POSITIVO
    (W / "out").mkdir(exist_ok=True)
    met = {"nome": a.nome, "args": vars(a)}
    logc = W / "comfy.log"
    pos_log = logc.stat().st_size if logc.exists() else 0
    t0 = time.time()
    try:
        r = req("/prompt", {"prompt": grafo(a), "client_id": "fabrica"})
        pid = r["prompt_id"]
        met["prompt_id"] = pid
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
        met["nos_do_cache"] = msgs.get("execution_cached", {}).get("nodes")
        if "execution_error" in msgs:
            e = msgs["execution_error"]
            met["erro"] = {k: e.get(k) for k in ("node_id", "node_type", "exception_message")}
            met["erro_trace"] = "".join(e.get("traceback") or [])[-3000:]
    except urllib.error.HTTPError as e:  # erro de validação do fluxo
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
        met["log_trecho"] = "\n".join(x for x in novo.splitlines()
                                      if x.strip() and "%|" not in x)[-2500:]
    except OSError:
        pass
    (W / "out" / f"{a.nome}.json").write_text(json.dumps(met, indent=1, ensure_ascii=False))
    (W / "out" / f"{a.nome}.done").write_text(f"status={met['status']}\n")


if __name__ == "__main__":
    main()
