"""Provedor determinístico: corte, quadro, colagem e comparação em CPU local. Custo zero."""

from __future__ import annotations

from pathlib import Path

from fabrica.db import Evidence
from fabrica.media import ffmpeg
from fabrica.providers.base import Cap, ProviderError, RunContext, RunResult


class FfmpegLocal:
    id = "ffmpeg"

    def run(self, ctx: RunContext) -> RunResult:
        handler = {
            Cap.CUT: self._cut,
            Cap.FRAME: self._frame,
            Cap.CONCAT: self._concat,
            Cap.COMPARE: self._compare,
        }.get(ctx.capability)
        if handler is None:
            raise ProviderError(f"ffmpeg local não atende a capacidade {ctx.capability}")
        return RunResult(outputs=handler(ctx), evidence=Evidence.DETERMINISTIC, model="ffmpeg")

    def _cut(self, ctx: RunContext) -> dict[str, Path]:
        out = ffmpeg.cut(
            ctx.one("video"),
            ctx.workdir / "recorte.mp4",
            start=float(ctx.params["start"]),
            end=float(ctx.params["end"]),
        )
        return {"video": out}

    def _frame(self, ctx: RunContext) -> dict[str, Path]:
        out = ffmpeg.frame_at(
            ctx.one("video"), ctx.workdir / "quadro.png", t=float(ctx.params.get("t", 0.0))
        )
        return {"imagem": out}

    def _concat(self, ctx: RunContext) -> dict[str, Path]:
        out = ffmpeg.concat(
            ctx.many("partes"),
            ctx.workdir / "montagem.mp4",
            width=int(ctx.params["width"]),
            height=int(ctx.params["height"]),
            fps=float(ctx.params["fps"]),
        )
        return {"video": out}

    def _compare(self, ctx: RunContext) -> dict[str, Path]:
        out = ffmpeg.side_by_side(
            ctx.one("esquerda"),
            ctx.one("direita"),
            ctx.workdir / "comparacao.mp4",
            left_label=ctx.params.get("left_label", "ORIGINAL"),
            right_label=ctx.params.get("right_label", "FABRICA"),
        )
        return {"video": out}
