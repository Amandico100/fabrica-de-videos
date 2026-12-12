# ruff: noqa: E501
"""Prova 22 (P3, vozes) com dinheiro: uma sessão de placa no RunPod.

P3a: vozes ABERTAS em português do Brasil (VoxCPM2, Qwen3-TTS, MOSS-TTS 8B, ZONOS3-Mini) falando os mesmos dois textos.
P3b: a rouquidão do Seed-VC some com o modelo de 44 kHz + ajuste automático de tom + 50 passos + cfg 0,5, e com
     referência de fala real (voz do dono) ou de VoxCPM2? Fonte: a mesma fala de 30 s usada na rodada anterior.
Critério escrito antes em dados/insumos/prova22/criterio.md. Teto US$ 1,80; prazo 45 min; piso de saldo US$ 1,36.
Uso (da raiz): PYTHONIOENCODING=utf-8 python bancada/placa/voz22_prova.py
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import sessao22  # noqa: E402

RAIZ = Path(__file__).resolve().parents[2]
P = RAIZ / "dados" / "insumos" / "prova22"
ENT = P / "in"
AQUI = Path(__file__).resolve().parent / "voz22"
FFMPEG = r"C:\Users\amand\tools\ffmpeg\bin\ffmpeg.exe"
PLACAS = ["NVIDIA RTX A6000", "NVIDIA A40", "NVIDIA L40S", "NVIDIA L40", "NVIDIA RTX 6000 Ada Generation",
          "NVIDIA GeForce RTX 4090", "NVIDIA GeForce RTX 5090"]


def preparar() -> None:
    ENT.mkdir(parents=True, exist_ok=True)
    d = RAIZ / "dados" / "insumos"
    pares = [(d / "prova19" / "voz" / "voz_ia_george_referencia.mp3", "alvo_george.wav"),
             (d / "prova18" / "b" / "in" / "alvo_dono20.wav", "alvo_dono.wav"),
             (d / "prova18" / "b" / "in" / "renan30.wav", "renan30.wav")]
    for origem, nome in pares:
        subprocess.run([FFMPEG, "-v", "error", "-y", "-i", str(origem), "-ac", "1", "-ar", "44100", "-c:a", "pcm_s16le", str(ENT / nome)], check=True)
    tx = json.loads((P / "textos.json").read_text(encoding="utf-8"))
    (ENT / "textos.json").write_text(json.dumps(tx, ensure_ascii=False), encoding="utf-8")


def main() -> None:
    if not (P / "criterio.md").exists():
        sys.exit("criterio.md não existe: o critério precisa estar escrito ANTES de ligar a placa")
    preparar()
    scripts = [(AQUI / n, n) for n in ("setup.sh", "fila.py", "tts22.py", "zonos22.py", "semelhanca22.py")]
    scripts.append((Path(__file__).resolve().parent / "bocavoz" / "vc_run.py", "vc_run.py"))
    entradas = [(ENT / n, f"in/{n}") for n in ("textos.json", "alvo_george.wav", "alvo_dono.wav", "renan30.wav")]
    cfg = sessao22.Config(nome="fabrica-voz-p3", pasta=P, scripts=scripts, entradas=entradas, teto_usd=1.80,
                          placas=PLACAS, preco_max_h=0.95, disco_gb=120, ram_min_gb=32, prazo_max_min=45,
                          obs={"pergunta": "P3 vozes abertas em pt-BR + conserto da rouquidão do Seed-VC"})
    sessao22.rodar(cfg, AQUI / "saude.sh")


if __name__ == "__main__":
    main()
