# ruff: noqa: E501
"""Nós mínimos da fábrica (prova 23) para o ComfyUI (vão em custom_nodes/fabrica_nodes/__init__.py na placa).

- FabricaCarregarVideo: lê um vídeo por caminho (PyAV) e devolve IMAGE [B,H,W,3] 0..1.
- FabricaCarregarImagem: lê uma imagem por caminho (PIL) e devolve IMAGE [1,H,W,3].
- FabricaSalvarVideo: grava IMAGE como mp4 H.264 (PyAV, crf baixo) num caminho dado.
- FabricaCarregarAudio: lê um WAV por caminho (soundfile) e devolve AUDIO {"waveform": [1,C,N], "sample_rate"}.

Evita depender de LoadVideo/SaveVideo (entrada com DynamicCombo no formato de API) e da pasta input/.
"""

import os

import av
import numpy as np
import torch
from PIL import Image

try:  # carrega as bibliotecas CUDA/cuDNN do torch para o onnxruntime-gpu (detector de pose e rosto)
    import onnxruntime

    onnxruntime.preload_dlls()
except Exception as e:  # noqa: BLE001
    print("[fabrica_nodes] preload_dlls falhou:", repr(e))


class FabricaCarregarVideo:
    @classmethod
    def INPUT_TYPES(cls):
        return {"required": {"caminho": ("STRING", {"default": ""}),
                             "max_quadros": ("INT", {"default": 0, "min": 0, "max": 100000})},
                "optional": {"pular": ("INT", {"default": 0, "min": 0, "max": 100000})}}

    RETURN_TYPES = ("IMAGE", "INT", "INT", "INT")
    RETURN_NAMES = ("images", "quadros", "largura", "altura")
    FUNCTION = "carregar"
    CATEGORY = "fabrica"

    def carregar(self, caminho, max_quadros, pular=0):
        quadros = []
        with av.open(caminho) as c:
            for i, q in enumerate(c.decode(video=0)):
                if i < pular:
                    continue
                quadros.append(q.to_ndarray(format="rgb24"))
                if max_quadros and len(quadros) >= max_quadros:
                    break
        arr = np.stack(quadros, 0).astype(np.float32) / 255.0
        t = torch.from_numpy(arr)
        return (t, t.shape[0], t.shape[2], t.shape[1])


class FabricaCarregarImagem:
    @classmethod
    def INPUT_TYPES(cls):
        return {"required": {"caminho": ("STRING", {"default": ""})}}

    RETURN_TYPES = ("IMAGE",)
    FUNCTION = "carregar"
    CATEGORY = "fabrica"

    def carregar(self, caminho):
        img = Image.open(caminho).convert("RGB")
        arr = np.asarray(img).astype(np.float32) / 255.0
        return (torch.from_numpy(arr)[None],)


class FabricaSalvarVideo:
    @classmethod
    def INPUT_TYPES(cls):
        return {"required": {"images": ("IMAGE",),
                             "caminho": ("STRING", {"default": "/root/prova/out/saida.mp4"}),
                             "fps": ("INT", {"default": 16, "min": 1, "max": 120}),
                             "crf": ("INT", {"default": 12, "min": 0, "max": 51})}}

    RETURN_TYPES = ()
    FUNCTION = "salvar"
    OUTPUT_NODE = True
    CATEGORY = "fabrica"

    def salvar(self, images, caminho, fps, crf):
        os.makedirs(os.path.dirname(caminho), exist_ok=True)
        arr = (images.clamp(0, 1).cpu().numpy() * 255.0).round().astype(np.uint8)
        h, w = arr.shape[1] - arr.shape[1] % 2, arr.shape[2] - arr.shape[2] % 2
        with av.open(caminho, mode="w") as c:
            s = c.add_stream("h264", rate=fps)
            s.width, s.height, s.pix_fmt = w, h, "yuv420p"
            s.options = {"crf": str(crf), "preset": "slow"}
            for q in arr:
                for p in s.encode(av.VideoFrame.from_ndarray(np.ascontiguousarray(q[:h, :w]), format="rgb24")):
                    c.mux(p)
            for p in s.encode():
                c.mux(p)
        return {"ui": {"fabrica": [caminho]}}


class FabricaCarregarAudio:
    @classmethod
    def INPUT_TYPES(cls):
        return {"required": {"caminho": ("STRING", {"default": ""})}}

    RETURN_TYPES = ("AUDIO",)
    FUNCTION = "carregar"
    CATEGORY = "fabrica"

    def carregar(self, caminho):
        import soundfile as sf
        dados, sr = sf.read(caminho, dtype="float32", always_2d=True)
        return ({"waveform": torch.from_numpy(dados.T.copy())[None], "sample_rate": int(sr)},)


NODE_CLASS_MAPPINGS = {
    "FabricaCarregarAudio": FabricaCarregarAudio,
    "FabricaCarregarVideo": FabricaCarregarVideo,
    "FabricaCarregarImagem": FabricaCarregarImagem,
    "FabricaSalvarVideo": FabricaSalvarVideo,
}
