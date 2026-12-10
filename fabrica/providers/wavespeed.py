"""Provedores do WaveSpeed — os dois modelos abertos candidatos, por chamada, sem instalar nada.

Conta nova ganha US$ 1 de crédito e não pede cartão. São PAGOS (`metered = True`): crédito
grátis também é dinheiro que acaba, então o motor aplica o teto antes de cada chamada.
A chave vem de WAVESPEED_API_KEY no .env. Preços e formato da API conferidos na documentação
em 2026-12-09:

- cobrança pela duração do vídeo de ENTRADA, arredondada para cima, mínimo 3 s, máximo 120 s;
- 480p US$ 0,04 por segundo · 720p US$ 0,08 por segundo;
- envio de arquivo em dois passos (pede um endereço, depois manda os bytes);
- resultado por consulta: `completed` é sucesso; `failed`, `cancelled`, `timeout` e `deleted`
  são falha; qualquer outro estado é "ainda fazendo".
"""

from __future__ import annotations

import math
import mimetypes
import time
from pathlib import Path
from typing import Any

import httpx

from fabrica.config import get_settings
from fabrica.db import Evidence
from fabrica.media import ffmpeg
from fabrica.providers.base import Cap, NotCharged, ProviderError, RunContext, RunResult

BASE = "https://api.wavespeed.ai/api/v3"
PRECOS_EM = "2026-12-09"
PRAZO_S = 1800  # sem prazo, uma chamada travada pararia a fila inteira
INTERVALO_S = 3.0  # a documentação pede no mínimo 2 s entre consultas
FALHAS = {"failed", "cancelled", "timeout", "deleted"}


def _texto(exc_ou_texto: object) -> str:
    return get_settings().scrub(str(exc_ou_texto))[:300]


def _cliente() -> httpx.Client:
    settings = get_settings()
    if settings.spend_cap_usd <= 0:  # segunda tranca: o motor já barra antes
        raise NotCharged("gasto pago está desligado (FABRICA_SPEND_CAP_USD=0)")
    key = settings.secret("wavespeed_api_key")
    if not key:
        raise NotCharged(
            "falta a chave do WaveSpeed: preencha WAVESPEED_API_KEY no arquivo .env"
        )
    return httpx.Client(headers={"Authorization": f"Bearer {key}"}, timeout=120)


def _dados(response: httpx.Response, o_que: str) -> dict[str, Any]:
    """Corpo `data` de uma resposta, ou um erro que diz o que fazer."""
    if response.status_code == 401:
        raise NotCharged("o WaveSpeed não aceitou a chave WAVESPEED_API_KEY")
    if response.status_code >= 400:
        raise ProviderError(
            f"o WaveSpeed recusou {o_que} (erro {response.status_code}): {_texto(response.text)}"
        )
    body = response.json()
    data = body.get("data") if isinstance(body, dict) else None
    if not isinstance(data, dict):
        raise ProviderError(f"o WaveSpeed respondeu {o_que} num formato inesperado")
    return data


def _saldo(client: httpx.Client) -> float:
    return float(_dados(client.get(f"{BASE}/balance"), "a consulta de saldo").get("balance", 0))


def _enviar_arquivo(client: httpx.Client, path: Path) -> str:
    """Manda o arquivo para o WaveSpeed e devolve o endereço que o modelo vai ler."""
    tipo = mimetypes.guess_type(path.name)[0] or "application/octet-stream"
    pedido = client.post(
        f"{BASE}/media/uploads",
        json={"filename": path.name, "size": path.stat().st_size, "content_type": tipo},
    )
    data = _dados(pedido, "o envio do arquivo")
    upload = data.get("upload") or {}
    if not data.get("download_url") or not upload.get("url"):
        raise ProviderError("o WaveSpeed não devolveu o endereço de envio do arquivo")
    # O envio dos bytes vai para outro servidor e NÃO leva a nossa chave.
    with path.open("rb") as handle:
        sent = httpx.request(
            upload.get("method", "PUT"),
            upload["url"],
            headers=upload.get("headers") or {},
            content=handle,
            timeout=600,
        )
    if sent.status_code >= 400:
        raise ProviderError(f"o envio do arquivo falhou (erro {sent.status_code})")
    return str(data["download_url"])


def _esperar(client: httpx.Client, task_id: str, modelo: str) -> str:
    """Consulta até terminar. Devolve o endereço do vídeo pronto."""
    limite = time.monotonic() + PRAZO_S
    while True:
        data = _dados(client.get(f"{BASE}/predictions/{task_id}/result"), "a consulta do pedido")
        status = str(data.get("status", ""))
        if status == "completed":
            outputs = data.get("outputs") or []
            if not outputs or not isinstance(outputs[0], str):
                raise ProviderError(f"o WaveSpeed terminou sem devolver vídeo ({modelo})")
            return outputs[0]
        if status in FALHAS:
            raise ProviderError(
                f"o WaveSpeed não concluiu o pedido {task_id} ({modelo}, {status}): "
                f"{_texto(data.get('error') or 'sem motivo informado')}"
            )
        if time.monotonic() >= limite:
            raise ProviderError(
                f"o WaveSpeed não respondeu em {PRAZO_S // 60} minutos (pedido {task_id})"
            )
        time.sleep(INTERVALO_S)


def _baixar(url: str, out: Path) -> Path:
    with httpx.stream("GET", url, timeout=600, follow_redirects=True) as response:
        response.raise_for_status()
        with out.open("wb") as handle:
            for chunk in response.iter_bytes():
                handle.write(chunk)
    return out


def _gerar(modelo: str, body: dict[str, Any], video: Path, image: Path, custo: float) -> str:
    """Envia, pede e espera. Devolve o endereço do vídeo.

    Tudo o que falha ANTES de o pedido ser aceito é `NotCharged`; depois do aceite, qualquer
    falha pode ter sido cobrada.
    """
    client = _cliente()
    try:
        # 1. Saldo e envio dos arquivos: nada disto é cobrado.
        try:
            saldo = _saldo(client)
            if saldo + 1e-9 < custo:
                raise NotCharged(
                    f"o crédito no WaveSpeed (US$ {saldo:.2f}) não cobre este pedido "
                    f"(US$ {custo:.2f})"
                )
            body = {**body, "video": _enviar_arquivo(client, video)}
            body["image"] = _enviar_arquivo(client, image)
        except NotCharged:
            raise
        except ProviderError as exc:
            raise NotCharged(str(exc)) from None
        except httpx.HTTPError as exc:
            raise NotCharged(f"não consegui falar com o WaveSpeed: {_texto(exc)}") from None
        # 2. O pedido. Recusa clara (erro 4xx) não cobra; queda de rede ou erro do servidor
        #    deixa a dúvida, e na dúvida a reserva fica.
        try:
            response = client.post(f"{BASE}/{modelo}", json=body)
        except httpx.HTTPError as exc:
            raise ProviderError(
                f"a conexão caiu ao mandar o pedido; não sei se o WaveSpeed recebeu: {_texto(exc)}"
            ) from None
        try:
            data = _dados(response, "o pedido")
        except ProviderError as exc:
            if 400 <= response.status_code < 500:
                raise NotCharged(str(exc)) from None
            raise
        task_id = str(data.get("id") or "")
        if not task_id:
            raise ProviderError("o WaveSpeed aceitou o pedido mas não devolveu o número dele")
        # 3. Espera: o pedido já foi aceito.
        try:
            return _esperar(client, task_id, modelo)
        except httpx.HTTPError as exc:
            raise ProviderError(
                f"perdi o contato com o WaveSpeed depois de o pedido {task_id} ser aceito: "
                f"{_texto(exc)}"
            ) from None
    finally:
        client.close()


class _WaveSpeedTroca:
    """Troca de personagem guiada pela atuação, em 480p ou 720p.

    Dois modos do serviço: `replace` (padrão: troca só a pessoa e mantém o fundo do vídeo) e
    `animate` (a cena inteira vem da imagem — pessoa, roupa e cenário do quadro-chave — e só o
    movimento vem do vídeo). O segundo é pedido com `modo` = "movimento" (ou o antigo "recriar").
    """

    id: str
    model_path: str
    model_name: str
    metered = True
    externo = True
    prices = {"480p": 0.04, "720p": 0.08}
    resolutions = {"baixa": "480p", "media": "480p", "alta": "720p"}
    min_cobrado_s, max_s = 3, 120

    def _resolution(self, ctx: RunContext) -> str:
        # Sem escolha explícita vale a mais barata; 720p é pedido com resolucao="alta".
        return self.resolutions.get(str(ctx.params.get("resolucao", "baixa")), "480p")

    def estimate_cost(self, ctx: RunContext) -> tuple[float, dict[str, Any]]:
        return self.estimate(ffmpeg.probe(ctx.one("video")).duration, self._resolution(ctx))

    def estimate(self, seconds: float, resolution: str) -> tuple[float, dict[str, Any]]:
        if seconds > self.max_s + 0.05:
            raise NotCharged(
                f"{self.id} aceita vídeo de até {self.max_s} s; este tem {seconds:.1f} s"
            )
        billed = max(self.min_cobrado_s, math.ceil(seconds - 1e-6))
        return billed * self.prices[resolution], {
            "segundos_de_video": round(seconds, 2),
            "segundos_cobrados": billed,
            "usd_por_segundo": self.prices[resolution],
        }

    def run(self, ctx: RunContext) -> RunResult:
        if ctx.capability != Cap.REPLACE_CHARACTER:
            raise ProviderError(f"{self.id} não atende a capacidade {ctx.capability}")
        image = ctx.inputs.get("quadro") or ctx.inputs.get("personagem")
        if not isinstance(image, Path):
            raise NotCharged(f"{self.id} precisa de um personagem de referência")
        video = ctx.one("video")
        resolution = self._resolution(ctx)
        cost, basis = self.estimate(ffmpeg.probe(video).duration, resolution)
        offset = sum(ctx.note.encode()) % 9973 if ctx.note else 0
        seed = int(ctx.params.get("semente", 7)) + offset
        mode = "animate" if ctx.params.get("modo") in ("recriar", "movimento") else "replace"
        body: dict[str, Any] = {"mode": mode, "resolution": resolution, "seed": seed}
        if ctx.note:
            body["prompt"] = ctx.note[:2000]
        started = time.monotonic()
        url = _gerar(self.model_path, body, video, image, cost)
        elapsed = time.monotonic() - started
        out = _baixar(url, ctx.workdir / "transformado.mp4")
        return RunResult(
            outputs={"video": out},
            evidence=Evidence.GENERATIVE,
            model=self.model_name,
            model_version=f"wavespeed:{self.model_path} · {mode} · {resolution}",
            cost_usd=round(cost, 4),
            cost_basis={
                "plano": "WaveSpeed pago por uso",
                "tipo": "estimado pela tabela de preço; conferir no extrato",
                "tabela_de": PRECOS_EM,
                "entrada": basis,
                "espera_total_s": round(elapsed, 1),
                "semente": seed,
                "modo_do_servico": mode,
            },
        )


class WaveSpeedWan22Animate(_WaveSpeedTroca):
    """Wan2.2-Animate-14B (Apache-2.0), o mesmo modelo que queremos rodar por conta própria."""

    id = "wavespeed-wan22-animate"
    model_path = "wavespeed-ai/wan-2.2/animate"
    model_name = "Wan2.2-Animate-14B"


class WaveSpeedScail2(_WaveSpeedTroca):
    """SCAIL-2 (MIT), o segundo candidato aberto a campeão."""

    id = "wavespeed-scail2"
    model_path = "wavespeed-ai/scail-2"
    model_name = "SCAIL-2"
