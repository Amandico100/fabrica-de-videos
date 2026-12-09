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
    if override:
        for entry in entries:
            if override in (entry.id, entry.provider):
                return entry
        raise CatalogError(f"'{override}' não está no catálogo para a capacidade {capability}")
    for entry in entries:
        if entry.state == CHAMPION:
            return entry
    options = ", ".join(f"{e.id} ({e.state})" for e in entries) or "nenhuma"
    raise CatalogError(
        f"nenhum campeão definido para {capability}. Opções no catálogo: {options}. "
        "Escolha uma explicitamente ou promova um candidato."
    )
