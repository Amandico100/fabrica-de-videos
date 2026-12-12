"""Provedor local da capacidade `media.mirror`: espelha o recorte da tomada (grátis, CPU)."""

from __future__ import annotations

from fabrica.db import Evidence
from fabrica.media import espelho
from fabrica.providers.base import Cap, ProviderError, RunContext, RunResult


class EspelhoLocal:
    id = "espelho-local"

    def run(self, ctx: RunContext) -> RunResult:
        if ctx.capability != Cap.MIRROR:
            raise ProviderError(f"espelho local não atende a capacidade {ctx.capability}")
        out = espelho.espelhar(ctx.one("video"), ctx.workdir / "espelhado.mp4")
        return RunResult(
            outputs={"video": out},
            evidence=Evidence.DETERMINISTIC,
            model="ffmpeg hflip",
            cost_basis={"tipo": "cpu-local", "o_que": "espelhado na horizontal"},
        )
