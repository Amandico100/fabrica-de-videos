# ruff: noqa: E501  (roda na placa: textos longos ficam numa linha só, de propósito)
"""Roda DENTRO da placa: as camadas (fundo com vida) da `modelar` no nível máximo.

Adaptado de bancada/placa/camadas/cliente.py e preparar.py (provas 19 a 21):
  fundo    placa de fundo viva: Wan 2.2 I2V 14B fp8 + LoRA lightx2v 4 passos (alto 0-2, baixo 2-4), CFG 1,
           euler/simple, shift 5, a partir da imagem do cenário SEM pessoa. Uma vez por cenário.
  recorte  prepara o vídeo do personagem na geometria final (Lanczos) e recorta: SAM 3.1 por texto
           (trilha com cada objeto) + BiRefNet_HR-matting em 1024 (alfa fino). Saídas .npz sem perda.
Cada comando grava out/<nome>.json e out/<nome>.done (o motor espera por esses nomes).
"""

import argparse
import json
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


def g_fundo(a):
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
    }


def g_sam(video, alvo, out):
    return {
        "1": {"class_type": "FabricaCarregarVideo", "inputs": {"caminho": str(W / video), "max_quadros": 0}},
        "2": {"class_type": "CheckpointLoaderSimple", "inputs": {"ckpt_name": "sam3.1_multiplex_fp16.safetensors"}},
        "3": {"class_type": "CLIPTextEncode", "inputs": {"clip": ["2", 1], "text": alvo}},
        "4": {"class_type": "SAM3_VideoTrack", "inputs": {"images": ["1", 0], "model": ["2", 0], "conditioning": ["3", 0],
                                                         "detection_threshold": 0.5, "max_objects": 4, "detect_interval": 1}},
        "5": {"class_type": "FabricaSalvarTrilha", "inputs": {"track_data": ["4", 0], "caminho": out}},
    }


def g_biref(video, res, out):
    return {
        "1": {"class_type": "FabricaCarregarVideo", "inputs": {"caminho": str(W / video), "max_quadros": 0}},
        "2": {"class_type": "LoadBackgroundRemovalModel", "inputs": {"bg_removal_name": "birefnet_hr_matting.safetensors"}},
        "3": {"class_type": "RemoveBackground", "inputs": {"bg_removal_model": ["2", 0], "image": ["1", 0], "resolution": res}},
        "4": {"class_type": "FabricaSalvarMascara", "inputs": {"mask": ["3", 0], "caminho": out}},
    }


def rodar_grafo(grafo, met, chave):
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
        status = st.get("status_str")
        msgs = {m[0]: m[1] for m in st.get("messages", [])}
        if "execution_error" in msgs:
            e = msgs["execution_error"]
            met[f"{chave}_erro"] = {k: e.get(k) for k in ("node_id", "node_type", "exception_message")}
    except urllib.error.HTTPError as e:
        status = "recusado"
        met[f"{chave}_erro"] = e.read().decode("utf-8", "replace")[:3000]
    except Exception as e:  # noqa: BLE001
        status = "falha"
        met[f"{chave}_erro"] = repr(e)
    met[f"{chave}_s"] = round(time.time() - t0, 1)
    return status == "success"


def preparar(video, destino, w, h, fps):
    """Personagem na geometria final (Lanczos), mesma cadência; base dos recortes e da composição."""
    import av
    import numpy as np
    from PIL import Image

    quadros = []
    with av.open(str(W / video)) as c:
        for q in c.decode(video=0):
            img = q.to_image()
            sw, sh = img.size
            alvo = w / h
            if sw / sh > alvo:  # corta dos lados para a proporção final
                corte = round((sw - sh * alvo) / 2)
                img = img.crop((corte, 0, sw - corte, sh))
            elif sw / sh < alvo:
                corte = round((sh - sw / alvo) / 2)
                img = img.crop((0, corte, sw, sh - corte))
            quadros.append(np.asarray(img.resize((w, h), Image.LANCZOS)))
    with av.open(str(W / destino), mode="w") as c:
        s = c.add_stream("h264", rate=fps)
        s.width, s.height, s.pix_fmt = w, h, "yuv420p"
        s.options = {"crf": "12", "preset": "medium"}
        for q in quadros:
            for p in s.encode(av.VideoFrame.from_ndarray(q, format="rgb24")):
                c.mux(p)
        for p in s.encode():
            c.mux(p)
    return len(quadros)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("tipo", choices=["fundo", "recorte"])
    ap.add_argument("--nome", required=True)
    ap.add_argument("--imagem", default="in/cenario.jpg")
    ap.add_argument("--texto", default="in/texto_fundo.txt")
    ap.add_argument("--video", default="")
    ap.add_argument("--alvo", default="person")
    ap.add_argument("--extra", default="", help="segundo objeto a recortar junto (ex.: table)")
    ap.add_argument("--res", type=int, default=1024)
    ap.add_argument("--w", type=int, default=720)
    ap.add_argument("--h", type=int, default=1280)
    ap.add_argument("--fps", type=int, default=24)
    ap.add_argument("--quadros", type=int, default=81)
    ap.add_argument("--seed", type=int, default=42)
    a = ap.parse_args()
    (W / "out").mkdir(exist_ok=True)
    met = {"nome": a.nome, "tipo": a.tipo, "args": vars(a)}
    try:
        req("/free", {"unload_models": True, "free_memory": True})  # troca de família de modelo
        time.sleep(3)
    except Exception as e:  # noqa: BLE001
        met["liberar_erro"] = repr(e)
    ok = False
    if a.tipo == "fundo":
        ok = rodar_grafo(g_fundo(a), met, "fundo") and (W / "out" / f"{a.nome}.mp4").exists()
    else:
        pers = f"in/{a.nome}_pers.mp4"
        try:
            met["quadros"] = preparar(a.video, pers, a.w, a.h, a.fps)
            ok = rodar_grafo(g_sam(pers, a.alvo, str(W / "out" / f"{a.nome}_sam.npz")), met, "sam")
            if ok and a.extra:
                ok = rodar_grafo(g_sam(pers, a.extra, str(W / "out" / f"{a.nome}_extra.npz")), met, "extra")
            ok = ok and rodar_grafo(g_biref(pers, a.res, str(W / "out" / f"{a.nome}_biref.npz")), met, "biref")
        except Exception as e:  # noqa: BLE001
            met["erro"] = repr(e)
            ok = False
    met["status"] = "success" if ok else "error"
    (W / "out" / f"{a.nome}.json").write_text(json.dumps(met, indent=1, ensure_ascii=False))
    (W / "out" / f"{a.nome}.done").write_text(f"status={met['status']}\n")


if __name__ == "__main__":
    main()
