# ruff: noqa: E501  (mensagens ao fundador ficam numa linha só)
"""Provedor local da capacidade `text.mentions`: marca nome, @, preço e cupom do original na
transcrição, para o dono revisar antes de gerar (grátis, sem IA)."""

from __future__ import annotations

import json

from fabrica.db import Evidence
from fabrica.media import mencoes
from fabrica.providers.base import Cap, ProviderError, RunContext, RunResult


class MencoesLocal:
    id = "mencoes-local"

    def run(self, ctx: RunContext) -> RunResult:
        if ctx.capability != Cap.MENTIONS:
            raise ProviderError(f"mencoes-local não atende a capacidade {ctx.capability}")
        try:
            transcricao = json.loads(ctx.one("transcricao").read_text(encoding="utf-8"))
        except (OSError, ValueError) as exc:
            raise ProviderError(f"não consegui ler a transcrição ({exc}); refaça a transcrição") from exc
        achados = mencoes.achar(transcricao)
        out = ctx.workdir / "mencoes.json"
        out.write_text(json.dumps({"mencoes": achados, "total": len(achados),
                                   "como_ler": "trechos da fala original que citam nome, @, preço "
                                   "ou cupom: troque pelos do projeto antes de gerar"},
                                  ensure_ascii=False, indent=1), encoding="utf-8")  # fmt: skip
        return RunResult(outputs={"mencoes": out}, evidence=Evidence.DETERMINISTIC,
                         model="regras locais", cost_basis={"tipo": "cpu-local", "achados": len(achados)})  # fmt: skip
