"""Contrato entre o motor e quem executa o trabalho.

O motor só conhece CAPACIDADES ("recortar", "trocar personagem", "montar"). Um PROVEDOR
declara quais capacidades atende e devolve arquivos + custo + classe de evidência.
Trocar de modelo (Wan → sucessor, GPU própria → API) é registrar outro provedor para a
mesma capacidade: receitas, apps e painel não mudam.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Protocol


class Cap:
    """Capacidades conhecidas. Novas entram aqui e no catálogo."""

    CUT = "media.cut"
    FRAME = "media.frame"
    IMAGE_GENERATE = "image.generate"
    KEYFRAME = "image.keyframe"
    REPLACE_CHARACTER = "video.replace_character"
    CONCAT = "compose.concat"
    COMPARE = "compose.compare"


@dataclass
class RunContext:
    capability: str
    params: dict[str, Any]
    inputs: dict[str, Path | list[Path]]
    workdir: Path
    note: str = ""  # pedido de correção humano ("corrija a mão"), quando é refação
    entry: dict[str, Any] = field(default_factory=dict)  # linha do catálogo escolhida

    def one(self, name: str) -> Path:
        value = self.inputs[name]
        if isinstance(value, list):
            raise TypeError(f"entrada '{name}' é uma lista; use many()")
        return value

    def many(self, name: str) -> list[Path]:
        value = self.inputs[name]
        return value if isinstance(value, list) else [value]


@dataclass
class RunResult:
    outputs: dict[str, Path]
    evidence: str
    model: str = ""
    model_version: str = ""
    cost_usd: float = 0.0
    cost_basis: dict[str, Any] = field(default_factory=dict)


class Provider(Protocol):
    id: str

    def run(self, ctx: RunContext) -> RunResult: ...


class ProviderError(RuntimeError):
    """Falha esperada de um provedor (fila cheia, entrada recusada, saldo, tempo esgotado)."""
