# ruff: noqa: E501
"""Prova 23 (P4, fala nova com a boca certa) com dinheiro: uma sessão de placa no RunPod.

Pergunta: num vídeo modelado nosso (médico no escritório, 24 qps, prova 19), um áudio NOVO, com outro texto, fica com a
boca certa, sem marca no rosto e sem perder a identidade? Principal: InfiniteTalk em modo vídeo->vídeo (Wan 2.1 I2V 14B
fp8 + lightx2v, ComfyUI-WanVideoWrapper). Reserva (mesmos pesos): InfiniteTalk imagem->vídeo a partir da imagem-base
("apresentador do zero"). Controle: vídeo->vídeo com a fala original (separa o efeito do áudio novo do efeito do método).
Critério escrito antes em dados/insumos/prova23/criterio.md. Teto US$ 1,20; prazo 45 min; piso de saldo US$ 1,36.
Uso (da raiz): PYTHONIOENCODING=utf-8 python bancada/placa/fala23_prova.py
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import sessao22  # noqa: E402

RAIZ = Path(__file__).resolve().parents[2]
P = RAIZ / "dados" / "insumos" / "prova23"
ENT = P / "in"
AQUI = Path(__file__).resolve().parent / "fala23"
PLACAS = ["NVIDIA RTX A6000", "NVIDIA A40", "NVIDIA L40S", "NVIDIA L40", "NVIDIA RTX 6000 Ada Generation", "NVIDIA GeForce RTX 5090"]


def main() -> None:
    if not (P / "criterio.md").exists():
        sys.exit("criterio.md não existe: o critério precisa estar escrito ANTES de ligar a placa")
    for n in ("entrada_25.mp4", "base_480.png", "fala_nova.wav", "audio_original.wav", "audios_p3.tgz"):
        if not (ENT / n).exists():
            sys.exit(f"falta a entrada {n} (rode bancada/fala23_preparar.py)")
    scripts = [(AQUI / n, n) for n in ("setup.sh", "fila.py", "cliente23.py", "servidor.sh", "fabrica_nodes23.py", "whisper22.py")]
    entradas = [(ENT / n, f"in/{n}") for n in ("entrada_25.mp4", "base_480.png", "fala_nova.wav", "audio_original.wav", "audios_p3.tgz")]
    cfg = sessao22.Config(nome="fabrica-fala-p4", pasta=P, scripts=scripts, entradas=entradas, teto_usd=1.20,
                          placas=PLACAS, preco_max_h=1.00, disco_gb=120, ram_min_gb=40, prazo_max_min=45, saude_min_mb_s=60,
                          obs={"pergunta": "P4 fala nova com a boca certa (InfiniteTalk V2V; reserva I2V)"})
    sessao22.rodar(cfg, AQUI / "saude.sh")


if __name__ == "__main__":
    main()
