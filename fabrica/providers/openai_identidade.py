"""Variação da mesma pessoa (`image.edit_identity`) com a OpenAI, para a receita `ficha`.

É o mesmo `openai-imagem` (texto → imagem com a pessoa da referência), só que atende a
capacidade da ficha: a receita manda o rosto-mestre na entrada `referencia`, e aqui ela vira
a imagem de `personagem` ("The person is exactly the one shown in Image 1"). Preço, pedido,
erros e custo medido pelo uso são os do `openai-imagem` (nada é reescrito).

PAGO (`metered = True`) e manda o rosto-mestre para fora desta máquina (`externo = True`).
"""

from __future__ import annotations

from dataclasses import replace
from typing import Any

from fabrica.providers._imagem_por_referencia import lista
from fabrica.providers.base import Cap, RunContext, RunResult
from fabrica.providers.openai_imagem import OpenAIImagem


class OpenAIIdentidade(OpenAIImagem):
    id = "openai-identidade"
    capacidade = Cap.IMAGE_EDIT_IDENTITY
    nome_saida = "variacao"

    @staticmethod
    def _como_personagem(ctx: RunContext) -> RunContext:
        """`referencia` (rosto-mestre da ficha) → `personagem` (referência de identidade).

        Poses de corpo da ficha completa trazem também `corpo` (o corpo inteiro de frente já
        aprovado): ele vai como 2ª imagem de personagem, depois do mestre.
        """
        if "referencia" not in ctx.inputs:
            return ctx
        inputs = {k: v for k, v in ctx.inputs.items() if k not in ("referencia", "corpo")}
        imagens = lista(ctx.inputs["referencia"]) + lista(ctx.inputs.get("corpo"))
        inputs["personagem"] = imagens if len(imagens) > 1 else imagens[0]
        return replace(ctx, inputs=inputs)

    def estimate_cost(self, ctx: RunContext) -> tuple[float, dict[str, Any]]:
        return super().estimate_cost(self._como_personagem(ctx))

    def pedido(self, ctx: RunContext) -> dict[str, Any]:
        return super().pedido(self._como_personagem(ctx))

    def run(self, ctx: RunContext) -> RunResult:
        return super().run(self._como_personagem(ctx))
