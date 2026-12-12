"""Nó da fábrica para a fala (vai em custom_nodes/fabrica_nodes_fala/__init__.py na placa).

- FabricaCarregarAudio: lê um WAV por caminho (soundfile) e devolve AUDIO
  {"waveform": [1,C,N], "sample_rate"}. Cópia de bancada/placa/fala23/fabrica_nodes23.py (prova 23).

Os outros nós (carregar vídeo/imagem, salvar vídeo) vêm de fabrica_nodes.py.
"""

import torch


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


NODE_CLASS_MAPPINGS = {"FabricaCarregarAudio": FabricaCarregarAudio}
