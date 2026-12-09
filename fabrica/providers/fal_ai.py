"""Provedores pagos por uso no fal.ai — vídeo em 720p sem fila, para a bancada de qualidade.

São PAGOS (`metered = True`): o motor aplica o teto de gasto (fabrica/gastos.py) antes de
cada chamada, usando `estimate_cost`. Sem teto definido, nem o cliente é criado.
A chave vem de FAL_KEY no .env. Preços conferidos na página de cada modelo em 2026-12-09;
o custo registrado é calculado pela tabela (estimado) e deve ser conferido com a fatura.

- fal-wan22-animate: Wan2.2-Animate-14B, modo replace. O fal avisa que o endereço sai do ar
  em 2027-01-04 e indica o H3 Max Recast como sucessor.
- fal-h3-max-recast: MiniMax H3 Max Recast. Régua de qualidade (modelo fechado, caro).
"""

from __future__ import annotations

import time
from pathlib import Path
from typing import Any

import httpx

from fabrica.config import get_settings
from fabrica.db import Evidence
from fabrica.media import ffmpeg
from fabrica.providers.base import Cap, NotCharged, ProviderError, RunContext, RunResult

PRECOS_EM = "2026-12-09"
PRAZO_S = 1800  # sem prazo, uma chamada travada pararia a fila inteira


def _client() -> Any:
    settings = get_settings()
    if settings.spend_cap_usd <= 0:  # segunda tranca: o motor já barra antes
        raise NotCharged("gasto pago está desligado (FABRICA_SPEND_CAP_USD=0)")
    key = settings.secret("fal_key")
    if not key:
        raise NotCharged("falta a chave do fal.ai: preencha FAL_KEY no arquivo .env")
    try:
        import fal_client
    except ImportError as exc:  # pragma: no cover - depende de instalação opcional
        raise NotCharged("fal-client não instalado. Rode: uv sync --extra bancada") from exc
    return fal_client.SyncClient(key=key)


def _explain(model: str, exc: Exception) -> ProviderError:
    text = get_settings().scrub(str(exc))
    low = text.lower()
    if "balance" in low or "exhausted" in low or "payment" in low or "locked" in low:
        return NotCharged(f"o fal.ai recusou por falta de saldo ({model}): {text[:200]}")
    if "401" in low or "unauthorized" in low or "forbidden" in low:
        return NotCharged(f"o fal.ai não aceitou a chave FAL_KEY ({model}): {text[:200]}")
    return ProviderError(f"o fal.ai recusou o pedido ({model}): {text[:300]}")


def _call(model: str, arguments: dict[str, Any], files: dict[str, Path]) -> dict[str, Any]:
    """Envia os arquivos, chama o modelo e espera o resultado."""
    client = _client()
    try:
        for name, path in files.items():
            url = client.upload_file(str(path))
            if name.endswith("[]"):
                arguments.setdefault(name[:-2], []).append(url)
            else:
                arguments[name] = url
    except Exception as exc:  # noqa: BLE001 - envio de arquivo não é cobrado
        raise NotCharged(str(_explain(model, exc))) from None
    accepted: list[str] = []
    try:
        return client.subscribe(
            model, arguments=arguments, client_timeout=PRAZO_S, on_enqueue=accepted.append
        )
    except Exception as exc:  # noqa: BLE001
        # `from None`: o texto original pode conter a chave e iria para o registro de erro.
        if accepted:
            # O fal já tinha aceitado o pedido: daqui em diante qualquer erro pode ter sido
            # cobrado, mesmo que o texto pareça "sem saldo" ou "chave recusada".
            text = get_settings().scrub(str(exc))
            raise ProviderError(
                f"o fal.ai aceitou o pedido {accepted[0]} e falhou depois ({model}): {text[:300]}"
            ) from None
        raise _explain(model, exc) from None


def _download(result: dict[str, Any], out: Path) -> Path:
    url = (result.get("video") or {}).get("url")
    if not url:
        raise ProviderError("o fal.ai terminou sem devolver vídeo")
    with httpx.stream("GET", url, timeout=600, follow_redirects=True) as response:
        response.raise_for_status()
        with out.open("wb") as handle:
            for chunk in response.iter_bytes():
                handle.write(chunk)
    return out


def _seed(ctx: RunContext) -> int:
    offset = sum(ctx.note.encode()) % 9973 if ctx.note else 0
    return int(ctx.params.get("semente", 7)) + offset


class FalWan22Animate:
    """Troca de personagem guiada pela atuação, em até 720p. Wan2.2-Animate-14B (Apache-2.0).

    Entradas: o recorte original e a imagem do personagem (o quadro-chave aprovado, se houver).
    Cobrança do fal: por "segundo de vídeo" de 16 quadros — 480p 0,04 · 580p 0,06 · 720p 0,08.
    """

    id = "fal-wan22-animate"
    metered = True
    externo = True
    model = "fal-ai/wan/v2.2-14b/animate/replace"
    prices = {"480p": 0.04, "580p": 0.06, "720p": 0.08}
    resolutions = {"baixa": "480p", "media": "580p", "alta": "720p"}

    def _resolution(self, ctx: RunContext) -> str:
        # Sem escolha explícita vale a mais barata; 720p é pedido com resolucao="alta".
        return self.resolutions.get(str(ctx.params.get("resolucao", "baixa")), "480p")

    def estimate_cost(self, ctx: RunContext) -> tuple[float, dict[str, Any]]:
        return self.estimate(ctx.one("video"), self._resolution(ctx))

    def estimate(self, video: Path, resolution: str) -> tuple[float, dict[str, Any]]:
        probe = ffmpeg.probe(video)
        frames = probe.duration * (probe.fps or 30)
        billed = frames / 16
        return billed * self.prices[resolution], {
            "segundos_de_video": round(probe.duration, 2),
            "quadros": round(frames),
            "segundos_cobrados": round(billed, 2),
            "usd_por_segundo_cobrado": self.prices[resolution],
        }

    def run(self, ctx: RunContext) -> RunResult:
        if ctx.capability != Cap.REPLACE_CHARACTER:
            raise ProviderError(f"{self.id} não atende a capacidade {ctx.capability}")
        image = ctx.inputs.get("quadro") or ctx.inputs.get("personagem")
        if not isinstance(image, Path):
            raise NotCharged(f"{self.id} precisa de um personagem de referência")
        video = ctx.one("video")
        resolution = self._resolution(ctx)
        turbo = bool(ctx.params.get("turbo", False))
        estimate, basis = self.estimate(video, resolution)
        seed = _seed(ctx)
        arguments: dict[str, Any] = {
            "resolution": resolution,
            "seed": seed,
            "video_quality": "high",
            "use_turbo": turbo,
        }
        started = time.monotonic()
        result = _call(self.model, arguments, {"video_url": video, "image_url": image})
        elapsed = time.monotonic() - started
        out = _download(result, ctx.workdir / "transformado.mp4")
        cost, real = self.estimate(out, resolution)
        return RunResult(
            outputs={"video": out},
            evidence=Evidence.GENERATIVE,
            model="Wan2.2-Animate-14B",
            model_version=f"{self.model} · {resolution}{' · turbo' if turbo else ''}",
            cost_usd=round(cost, 4),
            cost_basis={
                "plano": "fal.ai pago por uso",
                "tipo": "estimado pela tabela de preço; conferir na fatura",
                "tabela_de": PRECOS_EM,
                "estimativa_antes_usd": round(estimate, 4),
                "entrada": basis,
                "saida": real,
                "espera_total_s": round(elapsed, 1),
                "semente": result.get("seed", seed),
            },
        )


class FalH3MaxRecast:
    """Troca as pessoas do vídeo pelas das fotos de referência. MiniMax H3 Max (fechado).

    Mantém movimento, câmera, cortes e o som original. Aceita vídeo de 5 a 30 s, sem tomada
    acima de 15 s. Cobrança do fal: US$ 0,085/s em 768p ou US$ 0,17/s em 1080p (mínimo 5 s),
    mais US$ 0,022 por mil "tokens" do vídeo de entrada (≈6.750 por segundo, 4.096 grátis).
    """

    id = "fal-h3-max-recast"
    metered = True
    externo = True
    model = "minimax/h3-max/recast"
    prices = {"768P": 0.085, "1080P": 0.17}
    resolutions = {"baixa": "768P", "media": "768P", "alta": "1080P"}
    min_s, max_s, max_shot_s = 5.0, 30.0, 15.0

    def _resolution(self, ctx: RunContext) -> str:
        return self.resolutions.get(str(ctx.params.get("resolucao", "baixa")), "768P")

    def _seconds(self, ctx: RunContext) -> float:
        seconds = ffmpeg.probe(ctx.one("video")).duration
        if seconds < self.min_s - 0.05 or seconds > self.max_shot_s + 0.05:
            raise NotCharged(
                f"{self.id} aceita tomadas de {self.min_s:.0f} a {self.max_shot_s:.0f} s; "
                f"esta tem {seconds:.1f} s. Escolha outra tomada ou outro modelo."
            )
        return seconds

    def estimate_cost(self, ctx: RunContext) -> tuple[float, dict[str, Any]]:
        return self.estimate(self._seconds(ctx), self._resolution(ctx))

    def estimate(self, seconds: float, resolution: str) -> tuple[float, dict[str, Any]]:
        billed = max(5.0, seconds)
        tokens = max(0.0, max(2.5, seconds) * 6750 - 4096)
        cost = billed * self.prices[resolution] + tokens / 1000 * 0.022
        return cost, {
            "segundos_de_video": round(seconds, 2),
            "segundos_cobrados": round(billed, 2),
            "tokens_de_entrada_cobrados": round(tokens),
            "usd_por_segundo": self.prices[resolution],
            "usd_por_mil_tokens": 0.022,
        }

    def run(self, ctx: RunContext) -> RunResult:
        if ctx.capability != Cap.REPLACE_CHARACTER:
            raise ProviderError(f"{self.id} não atende a capacidade {ctx.capability}")
        # Aqui a foto limpa do personagem vale mais que o quadro-chave: o modelo pede
        # "uma foto por pessoa nova".
        image = ctx.inputs.get("personagem") or ctx.inputs.get("quadro")
        if not isinstance(image, Path):
            raise NotCharged(f"{self.id} precisa de um personagem de referência")
        video = ctx.one("video")
        seconds = self._seconds(ctx)
        resolution = self._resolution(ctx)
        estimate, basis = self.estimate(seconds, resolution)
        seed = _seed(ctx)
        arguments: dict[str, Any] = {
            "resolution": resolution,
            "seed": seed,
            "enhance_realism": bool(ctx.params.get("realismo", True)),
        }
        if ctx.note:
            arguments["prompt"] = ctx.note[:2000]
        started = time.monotonic()
        result = _call(self.model, arguments, {"video_url": video, "reference_image_urls[]": image})
        elapsed = time.monotonic() - started
        out = _download(result, ctx.workdir / "transformado.mp4")
        cost, real = self.estimate(ffmpeg.probe(out).duration, resolution)
        cost = max(cost, estimate)  # a entrada é cobrada mesmo se a saída sair mais curta
        return RunResult(
            outputs={"video": out},
            evidence=Evidence.GENERATIVE,
            model="MiniMax H3 Max Recast",
            model_version=f"{self.model} · {resolution}",
            cost_usd=round(cost, 4),
            cost_basis={
                "plano": "fal.ai pago por uso",
                "tipo": "estimado pela tabela de preço; conferir na fatura",
                "tabela_de": PRECOS_EM,
                "estimativa_antes_usd": round(estimate, 4),
                "entrada": basis,
                "saida": real,
                "espera_total_s": round(elapsed, 1),
                "semente": result.get("seed", seed),
            },
        )
