"""Prova 22, medida de palavras: Whisper large-v3 (faster-whisper, CPU int8) numa placa alugada curta, porque a
máquina local (8 GB, sem memória livre) não carrega o large-v3. Mesmo modelo e parâmetros do critério.
Teto US$ 0,35 (conta no teto da P3); prazo 25 min; piso de saldo US$ 1,36.
Uso (da raiz): PYTHONIOENCODING=utf-8 python bancada/placa/whisper22_prova.py
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import sessao22  # noqa: E402

RAIZ = Path(__file__).resolve().parents[2]
P = RAIZ / "dados" / "insumos" / "prova22" / "whisper"
E23 = RAIZ / "dados" / "insumos" / "prova23" / "in"
AQUI = Path(__file__).resolve().parent
PLACAS = ["NVIDIA RTX A6000", "NVIDIA A40", "NVIDIA L40S", "NVIDIA L40", "NVIDIA GeForce RTX 4090", "NVIDIA RTX A5000", "NVIDIA RTX A4000",
          "NVIDIA GeForce RTX 3090", "NVIDIA RTX 4000 Ada Generation", "NVIDIA RTX A4500"]


def main() -> None:
    P.mkdir(parents=True, exist_ok=True)
    scripts = [(AQUI / "whisper22" / "setup.sh", "setup.sh"), (AQUI / "whisper22" / "fila.py", "fila.py"),
               (AQUI / "fala23" / "whisper22.py", "whisper22.py")]
    entradas = [(P / "resto" / "audios_p3.tgz", "in/audios_p3.tgz"), (E23 / "fala_nova.wav", "in/fala_nova.wav")]
    cfg = sessao22.Config(nome="fabrica-whisper-p3", pasta=P, scripts=scripts, entradas=entradas, teto_usd=0.35,
                          placas=PLACAS, preco_max_h=0.70, disco_gb=40, ram_min_gb=16, prazo_max_min=25, saude_min_mb_s=30,
                          obs={"pergunta": "transcrição Whisper large-v3 das vozes da P3 e da fala nova (medida, sem geração)"})
    sessao22.rodar(cfg, AQUI / "voz22" / "saude.sh")


if __name__ == "__main__":
    main()
