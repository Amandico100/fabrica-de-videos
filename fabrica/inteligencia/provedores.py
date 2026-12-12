"""Provedores da capacidade `text.market` (sugestões de nicho e de projeto), pelo catálogo.

- `mercado-montagem` (campeão): frases prontas com os números do ranking. Grátis, sem IA,
  evidência "montagem".
- `openai-mercado` (candidato): gpt-5.6-terra, esforço baixo. Pago por token, com estimativa
  antes; manda para fora só números e títulos públicos (nada do dono).

Entrada (`ctx.params["sinais"]`): o pacote de sinais de `sugestoes.pacote`. Saída:
`sugestoes.json` com {"sugestoes": [...]}. Os imports pesados ficam dentro das funções porque
este módulo é carregado pelo registro de provedores (`fabrica.providers`).
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from fabrica.providers.base import ProviderError, RunContext, RunResult

CAP_MERCADO = "text.market"


def _gravar(workdir: Path, itens: list[dict[str, Any]]) -> Path:
    saida = workdir / "sugestoes.json"
    saida.write_text(json.dumps({"sugestoes": itens}, ensure_ascii=False), encoding="utf-8")
    return saida


def _sinais(ctx: RunContext) -> dict[str, Any]:
    if ctx.capability != CAP_MERCADO:
        raise ProviderError(f"este provedor não atende a capacidade {ctx.capability}")
    dados = ctx.params.get("sinais")
    if not isinstance(dados, dict):
        raise ProviderError("faltam os sinais do ranking (rode uma varredura primeiro)")
    return dados


class MercadoMontagem:
    id = "mercado-montagem"
    externo = False

    def run(self, ctx: RunContext) -> RunResult:
        from fabrica.db import Evidence
        from fabrica.inteligencia.sugestoes import por_montagem

        itens = por_montagem(_sinais(ctx))
        return RunResult(
            outputs={"sugestoes": _gravar(ctx.workdir, itens)},
            evidence=Evidence.DETERMINISTIC,
            model="frases prontas + números do ranking",
            model_version="mercado-montagem 1",
            cost_basis={"tipo": "cpu-local"},
        )


class OpenAIMercado:
    id = "openai-mercado"
    modelo = "gpt-5.6-terra"
    esforco = "low"
    max_tokens = 3000
    metered = True
    externo = True  # manda os sinais (públicos) para a OpenAI

    def _pedido(self, dados: dict[str, Any]) -> tuple[str, str]:
        from fabrica.inteligencia.sugestoes import SYSTEM

        return SYSTEM, json.dumps(dados, ensure_ascii=False)

    def estimate_cost(self, ctx: RunContext) -> tuple[float, dict[str, Any]]:
        from fabrica.providers.openai_texto import _preco, _tokens_texto, saidas_no_pior_caso

        system, texto = self._pedido(_sinais(ctx))
        entrada = _tokens_texto(system + texto)
        preco = _preco(self.modelo)
        saidas = saidas_no_pior_caso(self.max_tokens)
        usd = (len(saidas) * entrada * preco[0] + sum(saidas) * preco[2]) / 1e6
        return round(usd, 6), {
            "modelo": self.modelo, "tokens_entrada_aprox": entrada,
            "saidas_no_pior_caso": saidas,
            "regra": "texto ~3,5 caracteres por token; 2 tentativas de formato (pior caso)",
        }  # fmt: skip

    def run(self, ctx: RunContext) -> RunResult:
        from fabrica.db import Evidence
        from fabrica.inteligencia.sugestoes import SCHEMA, numeros_permitidos, validar
        from fabrica.providers.openai_texto import _pedir_json

        dados = _sinais(ctx)
        system, texto = self._pedido(dados)
        permitidos = numeros_permitidos(dados)
        estimado, base = self.estimate_cost(ctx)
        itens, chamadas = _pedir_json(
            modelo=self.modelo,
            system=system,
            conteudo=[{"type": "input_text", "text": texto}],
            schema=SCHEMA,
            nome_schema="sugestoes_de_mercado",
            max_tokens=self.max_tokens,
            esforco=str(ctx.entry.get("esforco") or self.esforco),
            validar=lambda d: validar(d, permitidos),
        )
        custo = round(sum(c["usd"] for c in chamadas), 6)
        return RunResult(
            outputs={"sugestoes": _gravar(ctx.workdir, itens)},
            evidence=Evidence.GENERATIVE,
            model=self.modelo,
            model_version=f"openai:{self.modelo} · esforço {self.esforco}",
            cost_usd=custo,
            cost_basis={"tipo": "medido (uso informado × tabela)", "estimado_usd": estimado,
                        "estimativa": base, "chamadas": chamadas},  # fmt: skip
        )


def registrar() -> None:
    from fabrica.providers import register

    register(MercadoMontagem())
    register(OpenAIMercado())
