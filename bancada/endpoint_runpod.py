"""Bancada: chama um "endpoint público" do RunPod (modelo cobrado por chamada, do saldo do RunPod).

Uso:
    python bancada/endpoint_runpod.py --endpoint p-video-edit --entrada pedido.json \
        --saida dados/insumos/prova14/pruna --previsto 0.23 --teto 0.30

No pedido.json, todo valor de texto que começa com "@arquivo:" é um caminho local:
o arquivo é enviado (envio gratuito do WaveSpeed, guardado por 7 dias) e trocado pelo endereço.

Regras desta bancada:
- A chave vem do .env (RUNPOD_API_KEY, WAVESPEED_API_KEY) e nunca é mostrada.
- Sem --previsto e --teto o script não roda; se o previsto passa do teto, recusa.
- Confere o saldo antes: saldo menor que o teto, não envia arquivo nem cria pedido.
- Cada chamada fica registrada em chamadas.jsonl na pasta de saída, com o custo que o RunPod
  devolveu.
- O pedido é criado UMA vez; se a espera cair, retome com --retomar <id> (não cria outro e
  não cobra de novo).
"""

from __future__ import annotations

import argparse
import json
import mimetypes
import sys
import time
from pathlib import Path
from typing import Any

import httpx

RAIZ = Path(__file__).resolve().parents[1]
RUNPOD = "https://api.runpod.ai/v2"
RUNPOD_CONTA = "https://api.runpod.io/v2"
WAVESPEED = "https://api.wavespeed.ai/api/v3"
VALIDADE_ENVIO_S = 6 * 24 * 3600


def _env() -> dict[str, str]:
    valores: dict[str, str] = {}
    for linha in (RAIZ / ".env").read_text(encoding="utf-8").splitlines():
        linha = linha.strip()
        if not linha or linha.startswith("#") or "=" not in linha:
            continue
        nome, valor = linha.split("=", 1)
        valores[nome.strip()] = valor.strip().strip('"').strip("'")
    return valores


def _enviar(path: Path, chave_ws: str, cache_path: Path) -> str:
    cache: dict[str, Any] = {}
    if cache_path.exists():
        cache = json.loads(cache_path.read_text(encoding="utf-8"))
    marca = f"{path.resolve()}|{path.stat().st_size}|{int(path.stat().st_mtime)}"
    antigo = cache.get(marca)
    if antigo and time.time() - antigo["quando"] < VALIDADE_ENVIO_S:
        return str(antigo["url"])
    tipo = mimetypes.guess_type(path.name)[0] or "application/octet-stream"
    with httpx.Client(timeout=120, headers={"Authorization": f"Bearer {chave_ws}"}) as cliente:
        pedido = cliente.post(
            f"{WAVESPEED}/media/uploads",
            json={"filename": path.name, "size": path.stat().st_size, "content_type": tipo},
        )
        pedido.raise_for_status()
        data = pedido.json().get("data") or {}
    upload = data.get("upload") or {}
    with path.open("rb") as handle:
        enviado = httpx.request(
            upload.get("method", "PUT"),
            upload["url"],
            headers=upload.get("headers") or {},
            content=handle,
            timeout=600,
        )
    enviado.raise_for_status()
    cache[marca] = {"url": data["download_url"], "quando": time.time(), "arquivo": path.name}
    cache_path.write_text(json.dumps(cache, indent=1), encoding="utf-8")
    return str(data["download_url"])


def _trocar_arquivos(valor: Any, chave_ws: str, cache_path: Path) -> Any:
    if isinstance(valor, str) and valor.startswith("@arquivo:"):
        caminho = Path(valor[len("@arquivo:") :])
        if not caminho.is_absolute():
            caminho = RAIZ / caminho
        return _enviar(caminho, chave_ws, cache_path)
    if isinstance(valor, list):
        return [_trocar_arquivos(item, chave_ws, cache_path) for item in valor]
    if isinstance(valor, dict):
        return {k: _trocar_arquivos(v, chave_ws, cache_path) for k, v in valor.items()}
    return valor


def _esperar(cliente: httpx.Client, endpoint: str, job_id: str, prazo_s: float) -> dict[str, Any]:
    inicio = time.time()
    ultimo = ""
    while time.time() - inicio < prazo_s:
        try:
            resposta = cliente.get(f"{RUNPOD}/{endpoint}/status/{job_id}")
            if resposta.status_code in (429, 500, 502, 503, 504):
                time.sleep(10)
                continue
            resposta.raise_for_status()
            corpo = resposta.json()
        except (httpx.TransportError, json.JSONDecodeError):
            time.sleep(10)
            continue
        estado = str(corpo.get("status"))
        if estado != ultimo:
            print(f"  estado: {estado} ({int(time.time() - inicio)} s)", flush=True)
            ultimo = estado
        if estado in ("COMPLETED", "FAILED", "CANCELLED", "TIMED_OUT"):
            return corpo
        time.sleep(8)
    raise SystemExit(
        f"Prazo esgotado. O pedido {job_id} pode ainda terminar: use --retomar {job_id}"
    )


def _saldo(cliente: httpx.Client) -> float:
    """Saldo da conta pela consulta gratuita; falha fechada (sem saldo lido, não pede)."""
    resposta = cliente.get(f"{RUNPOD_CONTA}/billing/balance")
    if resposta.status_code >= 400:
        raise SystemExit(f"Não consegui ler o saldo do RunPod ({resposta.status_code}).")
    return float(resposta.json()["balanceAmount"])


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--endpoint", required=True)
    ap.add_argument("--entrada", help="arquivo JSON com o conteúdo de 'input'")
    ap.add_argument("--saida", required=True, help="prefixo do arquivo de saída (sem extensão)")
    ap.add_argument("--previsto", type=float, help="custo previsto em dólar, pela tabela")
    ap.add_argument("--teto", type=float, help="teto em dólar para esta chamada")
    ap.add_argument("--retomar", help="id de um pedido já criado")
    ap.add_argument("--prazo", type=float, default=1500)
    args = ap.parse_args()

    env = _env()
    chave = env.get("RUNPOD_API_KEY", "")
    if not chave:
        raise SystemExit("RUNPOD_API_KEY não está no .env")
    saida = Path(args.saida)
    if not saida.is_absolute():
        saida = RAIZ / saida
    saida.parent.mkdir(parents=True, exist_ok=True)
    registro = saida.parent / "chamadas.jsonl"

    with httpx.Client(timeout=120, headers={"Authorization": f"Bearer {chave}"}) as cliente:
        if args.retomar:
            job_id = args.retomar
            entrada: dict[str, Any] = {}
        else:
            if args.previsto is None or args.teto is None or not args.entrada:
                raise SystemExit("Informe --entrada, --previsto e --teto (regra de gasto).")
            if args.previsto > args.teto:
                raise SystemExit(f"Previsto US$ {args.previsto} passa do teto US$ {args.teto}.")
            saldo = _saldo(cliente)
            print(f"saldo antes: US$ {saldo:.4f}", flush=True)
            if saldo < args.teto:
                raise SystemExit(
                    f"Saldo do RunPod (US$ {saldo:.2f}) menor que o teto desta chamada "
                    f"(US$ {args.teto}). Nada foi enviado nem pedido."
                )
            entrada = json.loads(Path(args.entrada).read_text(encoding="utf-8"))
            entrada = _trocar_arquivos(
                entrada, env.get("WAVESPEED_API_KEY", ""), saida.parent / "envios.json"
            )
            criado = cliente.post(f"{RUNPOD}/{args.endpoint}/run", json={"input": entrada})
            if criado.status_code >= 400:
                raise SystemExit(
                    f"O RunPod recusou o pedido ({criado.status_code}): {criado.text[:500]}"
                )
            job_id = str(criado.json().get("id"))
            print(f"pedido criado: {job_id}", flush=True)
            with registro.open("a", encoding="utf-8") as handle:
                handle.write(
                    json.dumps(
                        {"quando": time.strftime("%Y-%m-%d %H:%M:%S"), "endpoint": args.endpoint,
                         "id": job_id, "evento": "criado", "previsto_usd": args.previsto,
                         "entrada": entrada},
                        ensure_ascii=False,
                    )
                    + "\n"
                )
        corpo = _esperar(cliente, args.endpoint, job_id, args.prazo)

    saida_json = corpo.get("output") if isinstance(corpo.get("output"), dict) else {}
    custo = saida_json.get("cost")
    url = saida_json.get("result") or saida_json.get("image_url") or saida_json.get("video_url")
    arquivo = None
    if corpo.get("status") == "COMPLETED" and url:
        ext = Path(str(url).split("?")[0]).suffix or ".bin"
        arquivo = saida.with_suffix(ext)
        with httpx.stream("GET", str(url), timeout=600, follow_redirects=True) as baixa:
            baixa.raise_for_status()
            with arquivo.open("wb") as handle:
                for pedaco in baixa.iter_bytes():
                    handle.write(pedaco)
    with registro.open("a", encoding="utf-8") as handle:
        handle.write(
            json.dumps(
                {"quando": time.strftime("%Y-%m-%d %H:%M:%S"), "endpoint": args.endpoint,
                 "id": job_id, "evento": str(corpo.get("status")), "custo_usd": custo,
                 "tempo_ms": corpo.get("executionTime"), "espera_ms": corpo.get("delayTime"),
                 "arquivo": str(arquivo) if arquivo else None,
                 "erro": corpo.get("error") if corpo.get("status") != "COMPLETED" else None,
                 "saida": {k: v for k, v in saida_json.items() if k not in ("result",)}},
                ensure_ascii=False,
            )
            + "\n"
        )
    print(f"final: {corpo.get('status')} | custo devolvido: {custo} | arquivo: {arquivo}")
    if corpo.get("status") != "COMPLETED":
        print(f"erro: {str(corpo.get('error') or corpo)[:800]}")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
