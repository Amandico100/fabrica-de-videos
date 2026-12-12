"""Execução da capacidade `compose.blocks` (provedor local `ffmpeg`).

Duas etapas usam a mesma capacidade, separadas por `params["etapa"]`:
- "bloco": o vídeo de UM bloco grátis, feito pelo `renderizar` do tipo dele;
- "montar": a montagem final (`fabrica/media/montagem_blocos.py`).
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from fabrica import blocos as registro
from fabrica.providers.base import RunContext

ETAPAS = ("bloco", "montar")


def rodar(ctx: RunContext) -> tuple[dict[str, Path], dict[str, Any]]:
    etapa = str(ctx.params.get("etapa") or "")
    if etapa == "bloco":
        tipo = registro.obter(str(ctx.params.get("tipo") or ""))
        if not tipo.construido or tipo.renderizar is None:
            raise ValueError(f"o tipo de bloco '{tipo.id}' ainda não foi construído; refaça o "
                             "plano com um tipo que já funciona")  # fmt: skip
        return tipo.renderizar(ctx)
    if etapa == "montar":
        return _montar(ctx)
    raise ValueError(f"etapa '{etapa}' não existe em compose.blocks (use {', '.join(ETAPAS)})")


def _montar(ctx: RunContext) -> tuple[dict[str, Path], dict[str, Any]]:
    from fabrica.media import montagem_blocos

    plano = ctx.params["plano"]
    videos = ctx.many("blocos") if "blocos" in ctx.inputs else []
    ids = list(ctx.params.get("imagens_ids") or [])
    caminhos = ctx.many("imagens") if ids and "imagens" in ctx.inputs else []
    if len(caminhos) != len(ids):
        raise ValueError("alguma imagem por cima não chegou (apagada do depósito?); envie de "
                         "novo e refaça o trabalho")  # fmt: skip
    saidas, basis = montagem_blocos.montar_etapa(
        plano, videos, dict(zip(ids, caminhos, strict=True)), ctx.workdir
    )
    procedencia = ctx.params.get("procedencia") or {}
    basis["procedencia"] = procedencia
    basis["selo_ia"] = ("não precisa: montagem de material real, nada realista gerado"
                        if not procedencia.get("gerado_por_ia") else "sim")  # fmt: skip
    return saidas, basis
