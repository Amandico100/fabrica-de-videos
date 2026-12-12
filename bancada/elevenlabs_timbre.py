"""Bancada: amostra de TIMBRE-ALVO para a troca de voz (fala para fala) pelo ElevenLabs.

A amostra não é a fala do vídeo: serve só de timbre para o Seed-VC converter a atuação humana do
original (caminho de voz aprovado pelo dono em 11/12/2026). Gasta só cota de caracteres.
Uso:
    python bancada/elevenlabs_timbre.py --listar
    python bancada/elevenlabs_timbre.py --voz <voice_id> --saida dados/insumos/x/timbre.mp3 \
        [--texto-arquivo fala.txt]
A chave vem do .env e nunca é impressa.
"""

from __future__ import annotations

import argparse
import json
import sys
import urllib.request
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
TEXTO = (
    "Oi, gente! Hoje eu quero contar uma coisa que mudou a minha rotina de manhã. Eu sempre "
    "achei que precisava de muito tempo para me cuidar, mas descobri que não é bem assim. Com "
    "poucos passos, do jeito certo, o resultado aparece. Fica comigo que eu vou te mostrar."
)


def chave() -> str:
    for linha in (RAIZ / ".env").read_text(encoding="utf-8").splitlines():
        if linha.startswith("ELEVENLABS_API_KEY="):
            return linha.split("=", 1)[1].strip().strip('"').strip("'")
    raise SystemExit("ELEVENLABS_API_KEY ausente no .env")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--listar", action="store_true")
    ap.add_argument("--voz")
    ap.add_argument("--saida")
    ap.add_argument("--texto-arquivo")
    args = ap.parse_args()
    cab = {"xi-api-key": chave(), "Content-Type": "application/json"}
    if args.listar:
        pedido = urllib.request.Request("https://api.elevenlabs.io/v1/voices", headers=cab)
        with urllib.request.urlopen(pedido, timeout=60) as r:
            for v in json.loads(r.read())["voices"]:
                rot = v.get("labels") or {}
                print(v["voice_id"], "|", v["name"], "|", rot.get("gender"), "|", rot.get("age"),
                      "|", rot.get("accent"), "|", rot.get("descriptive") or rot.get("description"))
        return 0
    if not args.voz or not args.saida:
        print("diga --voz e --saida (ou --listar)")
        return 2
    texto = TEXTO
    if args.texto_arquivo:
        texto = Path(args.texto_arquivo).read_text(encoding="utf-8").strip()
    corpo = json.dumps({"text": texto, "model_id": "eleven_multilingual_v2",
                        "language_code": "pt"}).encode()
    url = f"https://api.elevenlabs.io/v1/text-to-speech/{args.voz}?output_format=mp3_44100_128"
    pedido = urllib.request.Request(url, data=corpo, headers=cab, method="POST")
    with urllib.request.urlopen(pedido, timeout=180) as r:
        dados = r.read()
    destino = Path(args.saida)
    destino.parent.mkdir(parents=True, exist_ok=True)
    destino.write_bytes(dados)
    print(f"ok: {destino} ({len(dados)} bytes, {len(texto)} caracteres da cota)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
