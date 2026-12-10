"""Provedor determinístico: corte, quadro, colagem e comparação em CPU local. Custo zero."""

from __future__ import annotations

import json
import shutil
from pathlib import Path
from typing import Any

from fabrica.db import Evidence
from fabrica.media import ffmpeg, legendas
from fabrica.providers.base import Cap, ProviderError, RunContext, RunResult

_LABEL = {
    Evidence.DETERMINISTIC: "MONTAGEM",
    Evidence.SIMULATED: "SIMULADO sem IA",
    Evidence.EXTERNAL: "ARQUIVO EXTERNO",
    Evidence.GENERATIVE: "IA",
}


class FfmpegLocal:
    id = "ffmpeg"

    def run(self, ctx: RunContext) -> RunResult:
        handler = {
            Cap.CUT: self._cut,
            Cap.FRAME: self._frame,
            Cap.CONCAT: self._concat,
            Cap.COMPARE: self._compare,
            Cap.CONFORM: self._conform,
            Cap.CAPTIONS: self._captions,
        }.get(ctx.capability)
        if handler is None:
            raise ProviderError(f"ffmpeg local não atende a capacidade {ctx.capability}")
        basis: dict[str, Any] = {}
        with_basis = (self._conform, self._captions)
        outputs = handler(ctx, basis) if handler in with_basis else handler(ctx)
        return RunResult(
            outputs=outputs, evidence=Evidence.DETERMINISTIC, model="ffmpeg", cost_basis=basis
        )

    def _captions(self, ctx: RunContext, basis: dict[str, Any]) -> dict[str, Path]:
        """Queima a legenda a partir da transcrição. Sem fala: devolve o vídeo como veio."""
        video = ctx.one("video")
        dst = ctx.workdir / "legendado.mp4"
        try:
            transcricao = json.loads(ctx.one("transcricao").read_text(encoding="utf-8"))
        except (OSError, ValueError) as exc:
            raise ProviderError(
                f"não consegui ler a transcrição ({exc}); refaça a etapa de transcrição"
            ) from exc
        estilo = str(ctx.params.get("estilo_legenda", "destaque"))
        cor = str(ctx.params.get("cor_destaque", "amarelo"))
        basis.update({"tipo": "cpu-local", "estilo_legenda": estilo})
        if legendas.transcricao_vazia(transcricao):
            shutil.copy2(video, dst)
            basis.update(blocos=0, motivo="transcrição vazia (sem fala): vídeo copiado sem legenda")
            return {"video": dst}
        info = ffmpeg.probe(video)
        blocos = legendas.dividir_em_blocos(transcricao)
        nome_fonte, pasta_fonte = legendas.fonte()
        try:
            texto = legendas.montar_ass(
                blocos,
                largura=info.width,
                altura=info.height,
                estilo=estilo,
                cor_destaque=cor,
                nome_fonte=nome_fonte,
            )
        except ValueError as exc:
            raise ProviderError(str(exc)) from exc
        ass = ctx.workdir / "legenda.ass"
        ass.write_text(texto, encoding="utf-8")
        ffmpeg.burn_captions(video, ass, dst, fonts_dir=pasta_fonte)
        basis.update(blocos=len(blocos), fonte=nome_fonte, cor_destaque=cor)
        return {"video": dst}

    def _conform(self, ctx: RunContext, basis: dict[str, Any]) -> dict[str, Path]:
        out, measures = ffmpeg.conform(
            ctx.one("video"), ctx.one("original"), ctx.workdir / "ajustado.mp4"
        )
        basis.update(measures)
        return {"video": out}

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
            # O rótulo do lado novo diz de onde ele veio: simulação nunca passa por IA.
            right_label=f"{ctx.params.get('right_label', 'FABRICA')} - "
            f"{_LABEL.get(ctx.upstream_evidence, 'SIMULADO')}",
        )
        return {"video": out}
