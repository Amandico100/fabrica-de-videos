"""Provedor SIMULADO: não usa IA. Serve só para provar o encanamento (fila, custo, refação).

O resultado sai com a faixa "SIMULADO" queimada na imagem para nunca ser confundido com
uma transformação generativa de verdade.
"""

from __future__ import annotations

import hashlib

from fabrica.db import Evidence
from fabrica.media import ffmpeg
from fabrica.providers.base import Cap, ProviderError, RunContext, RunResult


def _hue(note: str) -> int:
    """A tonalidade muda conforme o pedido de correção, para a refação ficar visível."""
    return int(hashlib.sha256(note.encode()).hexdigest()[:4], 16) % 300 + 30


class Simulado:
    id = "simulado"

    def run(self, ctx: RunContext) -> RunResult:
        if ctx.capability == Cap.REPLACE_CHARACTER:
            return self._video(ctx)
        if ctx.capability == Cap.KEYFRAME:
            return self._keyframe(ctx)
        raise ProviderError(f"simulado não atende a capacidade {ctx.capability}")

    def _banner(self) -> str:
        return ffmpeg.drawtext(
            "SIMULADO - sem IA", x="(w-text_w)/2", y="h-text_h-24", size=26, box="red@0.75"
        )

    def _video(self, ctx: RunContext) -> RunResult:
        out = ctx.workdir / "simulado.mp4"
        ffmpeg.filter_video(ctx.one("video"), out, f"hue=h={_hue(ctx.note)},{self._banner()}")
        seconds = ffmpeg.probe(out).duration
        price = float(ctx.entry.get("custo", {}).get("usd_por_segundo", 0.0))
        return RunResult(
            outputs={"video": out},
            evidence=Evidence.SIMULATED,
            model="simulado",
            cost_usd=round(seconds * price, 6),
            cost_basis={
                "segundos": round(seconds, 3),
                "usd_por_segundo": price,
                "ficticio": True,
                "usou_quadro_chave": "quadro" in ctx.inputs,
            },
        )

    def _keyframe(self, ctx: RunContext) -> RunResult:
        out = ctx.workdir / "quadro_simulado.png"
        ffmpeg.filter_image(ctx.one("quadro"), out, f"hue=h={_hue(ctx.note)},{self._banner()}")
        return RunResult(
            outputs={"imagem": out},
            evidence=Evidence.SIMULATED,
            model="simulado",
            cost_basis={"ficticio": True},
        )
