"""Provedor ARQUIVO: aceita um resultado feito fora da fábrica (por você ou outra ferramenta).

Uso típico: quadro-chave ou ficha de personagem criados em outro lugar. A fábrica não
tem como saber como o arquivo foi feito, então a evidência fica marcada como "externo".
"""

from __future__ import annotations

import shutil
from pathlib import Path

from fabrica.db import Evidence
from fabrica.media import ffmpeg
from fabrica.providers.base import Cap, ProviderError, RunContext, RunResult

_OUTPUT_BY_CAP = {
    Cap.KEYFRAME: "imagem",
    Cap.IMAGE_GENERATE: "imagem",
    Cap.REPLACE_CHARACTER: "video",
}


class Arquivo:
    id = "arquivo"

    def run(self, ctx: RunContext) -> RunResult:
        output = _OUTPUT_BY_CAP.get(ctx.capability)
        if output is None:
            raise ProviderError(f"arquivo não atende a capacidade {ctx.capability}")
        given = ctx.params.get("arquivo")
        if not given or not Path(given).is_file():
            raise ProviderError(f"arquivo não encontrado: {given!r} (use --arquivo)")
        src = Path(given)
        if output == "imagem":
            out = ffmpeg.to_png(src, ctx.workdir / "externo.png")
        else:
            out = ctx.workdir / f"externo{src.suffix.lower()}"
            shutil.copy2(src, out)
        return RunResult(
            outputs={output: out},
            evidence=Evidence.EXTERNAL,
            model="arquivo externo",
            cost_basis={"origem": src.name, "declarado": ctx.params.get("origem_declarada", "")},
        )
