# ruff: noqa: E501
"""Régua paga (só comparação) da prova 22: os mesmos textos t1 e t2 no ElevenLabs, voz "George", modelo multilíngue v2
(a mesma voz da amostra da rodada 4). Custa só cota de caracteres (~330 caracteres). A chave vem do .env e nunca é impressa.
Uso: python bancada/elevenlabs_regua22.py  -> dados/insumos/prova22/regua/eleven_t1.mp3, eleven_t2.mp3
"""

from __future__ import annotations

import json
import time
import urllib.request
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
P = RAIZ / "dados" / "insumos" / "prova22"
VOZ = "JBFqnCBsd6RMkjVDRZzb"  # George (biblioteca padrão do ElevenLabs)


def chave() -> str:
    for linha in (RAIZ / ".env").read_text(encoding="utf-8").splitlines():
        if linha.startswith("ELEVENLABS_API_KEY="):
            return linha.split("=", 1)[1].strip().strip('"').strip("'")
    raise SystemExit("ELEVENLABS_API_KEY ausente no .env")


def main() -> None:
    tx = json.loads((P / "textos.json").read_text(encoding="utf-8"))
    (P / "regua").mkdir(parents=True, exist_ok=True)
    reg = {}
    for k in ("t1", "t2"):
        corpo = json.dumps({"text": tx[k], "model_id": "eleven_multilingual_v2", "language_code": "pt"}).encode()
        req = urllib.request.Request(f"https://api.elevenlabs.io/v1/text-to-speech/{VOZ}?output_format=mp3_44100_128", data=corpo, method="POST",
                                     headers={"xi-api-key": chave(), "Content-Type": "application/json", "Accept": "audio/mpeg"})
        t0 = time.time()
        with urllib.request.urlopen(req, timeout=120) as r:
            dados = r.read()
            custo = {h: r.headers.get(h) for h in ("character-cost", "x-character-count", "request-id")}
        (P / "regua" / f"eleven_{k}.mp3").write_bytes(dados)
        reg[k] = {"caracteres": len(tx[k]), "segundos": round(time.time() - t0, 2), "bytes": len(dados), "cabecalhos": custo}
        print(k, reg[k], flush=True)
    (P / "regua" / "eleven.json").write_text(json.dumps(reg, indent=1, ensure_ascii=False), encoding="utf-8")


if __name__ == "__main__":
    main()
