"""Viggle Remake por API — a régua de qualidade desta rodada (modelo fechado).

Conta nova ganha 100 créditos (US$ 1). É PAGO (`metered = True`): o motor aplica o teto antes
de cada chamada. A chave vem de VIGGLE_API_KEY no .env. Formato e preço conferidos na
documentação em 2026-12-09:

- um crédito = US$ 0,01; modo `normal` custa 1 crédito por segundo do vídeo guia, arredondado
  para cima (os modos `planner` e `agent` custam 5 e 10 vezes mais e não são usados aqui);
- vídeo guia de 5 a 16 s, conferido com exatidão pelo serviço; saída sempre em 768p;
- arquivos vão direto no pedido; sem crédito suficiente o pedido é recusado sem cobrança;
- não dá para escolher semente nem resolução, e o pedido não pode ser cancelado depois de aceito.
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

BASE = "https://apis.viggle.ai/v1"
PRECOS_EM = "2026-12-09"
PRAZO_S = 1800
INTERVALO_S = 4.0  # a documentação sugere consultar a cada 3 a 5 s
USD_POR_CREDITO = 0.01


def _texto(exc_ou_texto: object) -> str:
    return get_settings().scrub(str(exc_ou_texto))[:300]


def _cliente() -> httpx.Client:
    settings = get_settings()
    if settings.spend_cap_usd <= 0:  # segunda tranca: o motor já barra antes
        raise NotCharged("gasto pago está desligado (FABRICA_SPEND_CAP_USD=0)")
    key = settings.secret("viggle_api_key")
    if not key:
        raise NotCharged("falta a chave do Viggle: preencha VIGGLE_API_KEY no arquivo .env")
    return httpx.Client(headers={"Authorization": f"Bearer {key}"}, timeout=600)


def _motivo(body: Any) -> str:
    error = body.get("error") if isinstance(body, dict) else None
    if isinstance(error, dict):
        return _texto(f"{error.get('code', '')}: {error.get('message', '')}".strip(": "))
    return _texto(body)


def _corpo(response: httpx.Response, o_que: str) -> dict[str, Any]:
    try:
        body = response.json()
    except ValueError:
        body = {}
    if response.status_code == 401:
        raise NotCharged("o Viggle não aceitou a chave VIGGLE_API_KEY")
    if response.status_code == 402:
        raise NotCharged("o crédito no Viggle não cobre este pedido (nada foi cobrado)")
    if response.status_code >= 400:
        raise ProviderError(
            f"o Viggle recusou {o_que} (erro {response.status_code}): {_motivo(body)}"
        )
    if not isinstance(body, dict):
        raise ProviderError(f"o Viggle respondeu {o_que} num formato inesperado")
    return body


def _tipo(path: Path, padrao: str) -> str:
    return mimetypes.guess_type(path.name)[0] or padrao


def _esperar(client: httpx.Client, job_id: str) -> str:
    limite = time.monotonic() + PRAZO_S
    while True:
        body = _corpo(client.get(f"{BASE}/videos/{job_id}"), "a consulta do pedido")
        status = str(body.get("status", ""))
        if status == "ready":
            url = body.get("video_url")
            if not url:
                raise ProviderError("o Viggle terminou sem devolver vídeo")
            return str(url)
        if status in ("failed", "cancelled"):
            raise ProviderError(
                f"o Viggle não concluiu o pedido {job_id} ({status}): {_motivo(body)}"
            )
        if time.monotonic() >= limite:
            raise ProviderError(f"o Viggle não respondeu em {PRAZO_S // 60} minutos ({job_id})")
        time.sleep(INTERVALO_S)


def _baixar(url: str, out: Path) -> Path:
    # O endereço do vídeo é assinado e vale 1 hora; o arquivo some do Viggle em 24 h.
    with httpx.stream("GET", url, timeout=600, follow_redirects=True) as response:
        response.raise_for_status()
        with out.open("wb") as handle:
            for chunk in response.iter_bytes():
                handle.write(chunk)
    return out


def _gerar(video: Path, images: list[Path], prompt: str) -> str:
    """Manda o pedido e espera. Antes do aceite, toda falha é `NotCharged`."""
    client = _cliente()
    try:
        handles = [video.open("rb")] + [image.open("rb") for image in images]
        try:
            files = [("driving_video", (video.name, handles[0], _tipo(video, "video/mp4")))]
            files += [
                ("character_image", (image.name, handle, _tipo(image, "image/png")))
                for image, handle in zip(images, handles[1:], strict=True)
            ]
            data = {"enhance_mode": "normal", "watermark": "false"}
            if prompt:
                data["prompt"] = prompt
            # Recusa clara (erro 4xx) não cobra. Queda de rede ou erro do servidor deixa a
            # dúvida, e na dúvida a reserva fica.
            try:
                response = client.post(f"{BASE}/videos", data=data, files=files)
            except httpx.HTTPError as exc:
                raise ProviderError(
                    f"a conexão caiu ao mandar o pedido; não sei se o Viggle recebeu: {_texto(exc)}"
                ) from None
        finally:
            for handle in handles:
                handle.close()
        try:
            body = _corpo(response, "o pedido")
        except NotCharged:
            raise
        except ProviderError as exc:
            if 400 <= response.status_code < 500:
                raise NotCharged(str(exc)) from None
            raise
        job_id = str(body.get("id") or "")
        if not job_id:
            raise ProviderError("o Viggle aceitou o pedido mas não devolveu o número dele")
        try:
            return _esperar(client, job_id)
        except httpx.HTTPError as exc:
            raise ProviderError(
                f"perdi o contato com o Viggle depois de o pedido {job_id} ser aceito: "
                f"{_texto(exc)}"
            ) from None
    finally:
        client.close()


class ViggleRemake:
    """Mantém movimento, câmera e ritmo do vídeo guia e troca a pessoa pela da foto.

    Recebe a FOTO do personagem, não o quadro-chave. A documentação não diz se o cenário
    original é mantido: isso é uma das coisas que a bancada confere olhando.
    """

    id = "viggle-remake"
    metered = True
    externo = True
    model = "Viggle Remake (modo normal)"
    min_s, max_s = 5.0, 16.0

    def _seconds(self, ctx: RunContext) -> float:
        seconds = ffmpeg.probe(ctx.one("video")).duration
        if seconds < self.min_s or seconds > self.max_s:
            raise NotCharged(
                f"{self.id} aceita tomadas de {self.min_s:.0f} a {self.max_s:.0f} s; "
                f"esta tem {seconds:.1f} s. Escolha outra tomada ou outro modelo."
            )
        return seconds

    def estimate_cost(self, ctx: RunContext) -> tuple[float, dict[str, Any]]:
        return self.estimate(self._seconds(ctx))

    def estimate(self, seconds: float) -> tuple[float, dict[str, Any]]:
        credits = math.ceil(seconds - 1e-6)
        return credits * USD_POR_CREDITO, {
            "segundos_de_video": round(seconds, 2),
            "creditos": credits,
            "usd_por_credito": USD_POR_CREDITO,
        }

    def run(self, ctx: RunContext) -> RunResult:
        if ctx.capability != Cap.REPLACE_CHARACTER:
            raise ProviderError(f"{self.id} não atende a capacidade {ctx.capability}")
        image = ctx.inputs.get("personagem") or ctx.inputs.get("quadro")
        if not isinstance(image, Path):
            raise NotCharged(f"{self.id} precisa de um personagem de referência")
        video = ctx.one("video")
        cost, basis = self.estimate(self._seconds(ctx))
        started = time.monotonic()
        url = _gerar(video, [image], "")
        elapsed = time.monotonic() - started
        out = _baixar(url, ctx.workdir / "transformado.mp4")
        return RunResult(
            outputs={"video": out},
            evidence=Evidence.GENERATIVE,
            model=self.model,
            model_version="viggle:v1/videos · remake · normal · 768p",
            cost_usd=round(cost, 4),
            cost_basis={
                "plano": "Viggle pago por uso",
                "tipo": "estimado pela tabela de preço; conferir no extrato",
                "tabela_de": PRECOS_EM,
                "entrada": basis,
                "espera_total_s": round(elapsed, 1),
                "semente": "o serviço não aceita semente",
            },
        )
