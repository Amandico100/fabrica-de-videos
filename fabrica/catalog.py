"""Catálogo: qual provedor/modelo atende cada capacidade, e em que estado."""

from __future__ import annotations

from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path
from typing import Any

import yaml

from fabrica.config import REPO_ROOT

CATALOG_PATH = REPO_ROOT / "catalogo" / "modelos.yaml"

CHAMPION = "campeao"
STATES = ("campeao", "candidato", "bancada", "aposentado")


class CatalogError(RuntimeError):
    pass


@dataclass(frozen=True)
class Entry:
    id: str
    capability: str
    provider: str
    state: str
    raw: dict[str, Any] = field(default_factory=dict, hash=False, compare=False)


def _parse(data: dict[str, Any]) -> list[Entry]:
    entries: list[Entry] = []
    seen: set[str] = set()
    champions: set[str] = set()
    for row in data.get("entradas", []):
        entry = Entry(
            id=row["id"],
            capability=row["capacidade"],
            provider=row["provedor"],
            state=row["estado"],
            raw=row,
        )
        if entry.id in seen:
            raise CatalogError(f"id repetido no catálogo: {entry.id}")
        if entry.state not in STATES:
            raise CatalogError(f"{entry.id}: estado inválido '{entry.state}'")
        if entry.state == CHAMPION:
            if entry.capability in champions:
                raise CatalogError(f"mais de um campeão para {entry.capability}")
            champions.add(entry.capability)
        seen.add(entry.id)
        entries.append(entry)
    return entries


@lru_cache
def load(path: Path = CATALOG_PATH) -> tuple[Entry, ...]:
    try:
        data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    except yaml.YAMLError as exc:
        raise CatalogError(f"catálogo ilegível ({path.name}): {exc}") from exc
    return tuple(_parse(data))


def choose(capability: str, override: str | None = None, *, path: Path = CATALOG_PATH) -> Entry:
    """Escolhe a entrada do catálogo. Sem `override`, só o campeão serve.

    Não existe queda silenciosa para um provedor de bancada: se não há campeão, o erro
    diz exatamente o que falta. Assim um "simulado" nunca passa por resultado real.
    """
    entries = [e for e in load(path) if e.capability == capability]
    nome, onde = nome_amigavel(capability)
    if override:
        for entry in entries:
            if override in (entry.id, entry.provider):
                return entry
        raise CatalogError(
            f"'{override}' não está no catálogo para {nome}: escolha outra opção em "
            f"'{onde}' no formulário."
        )
    for entry in entries:
        if entry.state == CHAMPION:
            return entry
    options = ", ".join(e.id for e in entries if e.state != "aposentado") or "nenhuma ainda"
    raise CatalogError(
        f"Falta escolher quem faz {nome}. Abra '{onde}' no formulário e escolha uma opção "
        f"(ou cadastre a chave do serviço no arquivo .env). Opções: {options}."
    )


# Capacidade -> (o que é, em português simples; onde o dono escolhe no formulário).
NOMES_AMIGAVEIS: dict[str, tuple[str, str]] = {
    "audio.speech": ("a voz", "Quem fala"),
    "audio.music": ("a música", "Música"),
    "audio.sfx": ("os efeitos sonoros", "Efeitos sonoros"),
    "audio.master": ("o acabamento do som", "Som"),
    "audio.transcribe": ("a transcrição da fala", "Transcrição"),
    "image.generate": ("a imagem", "Quem faz a imagem"),
    "image.keyframe": ("a imagem-base", "Quem faz a imagem"),
    "image.edit": ("a edição da imagem", "Quem faz a imagem"),
    "image.edit_identity": ("as fotos do personagem", "Ficha do personagem"),
    "image.face_similarity": ("a conferência de rosto", "Conferência de rosto"),
    "image.set_identity": ("a conferência da ficha", "Ficha do personagem"),
    "image.face_crop": ("o recorte do rosto", "Conferência de rosto"),
    "image.framing": ("o enquadramento", "Enquadramento"),
    "video.replace_character": ("o vídeo", "Quem faz o vídeo"),
    "video.animate_base": ("animar o personagem na placa alugada", "Quem faz o vídeo"),
    "video.redub": ("a fala nova (a pessoa do vídeo dizendo outro áudio)", "Fala nova"),
    "video.talking_head": ("o apresentador que fala (imagem + áudio)", "Quem faz o vídeo"),
    "audio.voice_convert": ("a troca de voz", "Quem fala"),
    "video.burned_text": ("a leitura de legenda no vídeo", "Legenda"),
    "compose.captions": ("a legenda", "Legenda"),
    "compose.voice": ("a troca de voz no vídeo", "Quem fala"),
    "compose.dub": ("a dublagem", "Quem fala"),
    "compose.product": ("a montagem do vídeo de produto", "Montagem"),
    "compose.stills": ("a montagem com imagens", "Montagem"),
    "compose.concat": ("a montagem", "Montagem"),
    "compose.compare": ("o comparativo", "Montagem"),
    "compose.multicam": ("a montagem de vários ângulos", "Montagem"),
    "media.cut": ("o corte", "Montagem"),
    "media.frame": ("a captura de quadro", "Montagem"),
    "media.conform": ("o ajuste do vídeo", "Montagem"),
    "media.mirror": ("o espelhamento", "Montagem"),
    "text.copy": ("a copy (texto de venda)", "Quem escreve a copy"),
    "text.script": ("o roteiro", "Quem escreve o roteiro"),
    "text.translate": ("a tradução", "Tradução"),
    "text.mentions": ("a leitura de nomes e preços", "Nomes e preços"),
    "text.market": ("a análise de mercado", "Mercado"),
    "judge.vision": ("o juiz de qualidade", "Juiz de qualidade"),
    "collect.list": ("a coleta de vídeos", "Coleta"),
    "collect.download": ("o download de vídeos", "Coleta"),
}


def nome_amigavel(capability: str) -> tuple[str, str]:
    """(o que é, onde escolher) em português simples; desconhecida não vira erro."""
    return NOMES_AMIGAVEIS.get(capability, ("esta etapa", "Quem faz cada parte"))
