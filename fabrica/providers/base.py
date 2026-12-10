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
    CONFORM = "media.conform"
    TRANSCRIBE = "audio.transcribe"
    CAPTIONS = "compose.captions"
    MULTICAM = "compose.multicam"
    AUDIO_MASTER = "audio.master"
    COLLECT_LIST = "collect.list"  # listar vídeos e métricas públicas de um perfil (sem baixar)
    COLLECT_DOWNLOAD = "collect.download"  # baixar um vídeo de terceiros como referência
    IMAGE_EDIT = "image.edit"  # refazer uma imagem a partir de referências (roupa, cenário, objeto)
    SPEECH = "audio.speech"  # texto -> fala
    SFX = "audio.sfx"  # efeito sonoro a partir de descrição
    MUSIC = "audio.music"  # trilha instrumental a partir de descrição
    TRANSLATE = "text.translate"  # traduzir a transcrição mantendo tempos e tom
    SCRIPT = "text.script"  # escrever/reescrever roteiro
    JUDGE = "judge.vision"  # juiz automático: olha imagens/quadros e dá nota com motivo


@dataclass
class RunContext:
    capability: str
    params: dict[str, Any]
    inputs: dict[str, Path | list[Path]]
    workdir: Path
    note: str = ""  # pedido de correção humano ("corrija a mão"), quando é refação
    entry: dict[str, Any] = field(default_factory=dict)  # linha do catálogo escolhida
    # Pior classe de evidência entre as etapas que alimentam esta ("montagem" se nenhuma).
    upstream_evidence: str = "montagem"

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
    """Provedor pago declara `metered = True` e `estimate_cost(ctx) -> (usd, base)`.

    O motor usa a estimativa para aplicar o teto de gasto ANTES da chamada e deixa o valor
    reservado na tentativa; o provedor não precisa (nem deve) cuidar do teto sozinho.

    Provedor que manda mídia da fonte para fora desta máquina declara `externo = True`:
    o motor recusa rodá-lo em fonte marcada como "referência" (vídeo de terceiros).
    """

    id: str

    def run(self, ctx: RunContext) -> RunResult: ...


class ProviderError(RuntimeError):
    """Falha esperada de um provedor (fila cheia, entrada recusada, saldo, tempo esgotado)."""


class NotCharged(ProviderError):
    """Falha de provedor pago ANTES de qualquer cobrança (chave ausente, entrada recusada)."""
