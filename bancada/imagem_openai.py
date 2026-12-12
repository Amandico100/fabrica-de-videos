"""Bancada: gera UMA imagem pela OpenAI (só texto, ou com imagens de referência) e registra o custo.

Uso:
    python bancada/imagem_openai.py --prompt-arquivo pedido.txt --saida dados/insumos/x/produto \
        --tamanho 1536x1024 --qualidade high --previsto 0.20 --teto 0.35 [--imagem a.png ...]

Regras desta bancada (as mesmas do endpoint_runpod.py):
- A chave vem do .env (OPENAI_API_KEY) e nunca é mostrada.
- Sem --previsto e --teto não roda; previsto acima do teto, recusa.
- Cada chamada fica em chamadas.jsonl na pasta de saída, com o custo calculado pelo uso que a
  OpenAI devolve (preços por milhão de tokens do provedor openai-imagem do motor).
"""

from __future__ import annotations

import argparse
import base64
import json
import mimetypes
import sys
import time
from pathlib import Path

import httpx

RAIZ = Path(__file__).resolve().parents[1]
MODELO = "gpt-image-2.6-sunburst"
USD_M_TEXTO_ENTRADA = 5.0
USD_M_IMAGEM_ENTRADA = 8.0
USD_M_SAIDA = 30.0


def _chave() -> str:
    for linha in (RAIZ / ".env").read_text(encoding="utf-8").splitlines():
        if linha.strip().startswith("OPENAI_API_KEY="):
            return linha.split("=", 1)[1].strip().strip('"').strip("'")
    raise SystemExit("falta OPENAI_API_KEY no .env")


def _custo(uso: dict) -> float:
    detalhe = uso.get("input_tokens_details") or {}
    texto = int(detalhe.get("text_tokens") or 0)
    imagem = int(detalhe.get("image_tokens") or 0)
    if not texto and not imagem:
        texto = int(uso.get("input_tokens") or 0)
    saida = int(uso.get("output_tokens") or 0)
    return round(
        (texto * USD_M_TEXTO_ENTRADA + imagem * USD_M_IMAGEM_ENTRADA + saida * USD_M_SAIDA) / 1e6,
        6,
    )


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--prompt-arquivo", required=True)
    ap.add_argument("--saida", required=True, help="prefixo do arquivo de saída (sem extensão)")
    ap.add_argument("--tamanho", default="1024x1536")
    ap.add_argument("--qualidade", default="high", choices=["low", "medium", "high"])
    ap.add_argument("--imagem", action="append", default=[], help="imagem de referência")
    ap.add_argument("--previsto", type=float, required=True)
    ap.add_argument("--teto", type=float, required=True)
    args = ap.parse_args()
    if args.previsto > args.teto:
        print(f"previsto (US$ {args.previsto}) acima do teto (US$ {args.teto}): não rodo")
        return 2
    prompt = Path(args.prompt_arquivo).read_text(encoding="utf-8").strip()
    saida = Path(args.saida)
    saida.parent.mkdir(parents=True, exist_ok=True)
    cabecalho = {"Authorization": f"Bearer {_chave()}"}
    inicio = time.time()
    with httpx.Client(timeout=600, headers=cabecalho) as cliente:
        if args.imagem:
            arquivos = [
                ("image[]", (Path(p).name, Path(p).read_bytes(),
                             mimetypes.guess_type(p)[0] or "image/png"))
                for p in args.imagem
            ]  # fmt: skip
            resposta = cliente.post(
                "https://api.openai.com/v1/images/edits",
                data={"model": MODELO, "prompt": prompt, "size": args.tamanho,
                      "quality": args.qualidade},
                files=arquivos,
            )  # fmt: skip
        else:
            resposta = cliente.post(
                "https://api.openai.com/v1/images/generations",
                json={"model": MODELO, "prompt": prompt, "size": args.tamanho,
                      "quality": args.qualidade},
            )  # fmt: skip
    if resposta.status_code >= 400:
        print(f"a OpenAI recusou (HTTP {resposta.status_code}): {resposta.text[:400]}")
        return 1
    corpo = resposta.json()
    destino = saida.with_suffix(".png")
    destino.write_bytes(base64.b64decode(corpo["data"][0]["b64_json"]))
    custo = _custo(corpo.get("usage") or {})
    registro = {
        "quando": time.strftime("%Y-%m-%dT%H:%M:%S"), "modelo": corpo.get("model") or MODELO,
        "tamanho": args.tamanho, "qualidade": args.qualidade, "referencias": args.imagem,
        "saida": str(destino), "segundos": round(time.time() - inicio, 1),
        "uso": corpo.get("usage"), "custo_usd": custo, "base_do_custo": "tokens devolvidos",
        "previsto_usd": args.previsto, "teto_usd": args.teto,
    }  # fmt: skip
    with (saida.parent / "chamadas.jsonl").open("a", encoding="utf-8") as registro_arquivo:
        registro_arquivo.write(json.dumps(registro, ensure_ascii=False) + "\n")
    print(f"ok: {destino}  US$ {custo}  ({registro['segundos']} s)")
    if custo > args.teto:
        print(f"AVISO: custou mais que o teto (US$ {args.teto})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
