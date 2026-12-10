"""Casos de uso da fábrica (usados igualmente pela linha de comando, API e MCP)."""

from __future__ import annotations

import re
import unicodedata
from pathlib import Path
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from fabrica import artifacts
from fabrica.config import get_settings
from fabrica.db import Character, CharacterAsset, Project, Rights, Shot, Source
from fabrica.media import ffmpeg


class ServiceError(RuntimeError):
    pass


def slugify(text: str) -> str:
    ascii_text = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", "-", ascii_text.lower()).strip("-") or "projeto"


# ---------------------------------------------------------------- projetos


def create_project(
    session: Session,
    name: str,
    *,
    slug: str | None = None,
    niche: str = "",
    language: str = "pt-BR",
) -> Project:
    slug = slugify(slug or name)
    if session.scalar(select(Project).where(Project.slug == slug)):
        raise ServiceError(f"já existe um projeto com o identificador '{slug}'")
    project = Project(slug=slug, name=name, niche=niche, language=language)
    session.add(project)
    session.flush()
    return project


def get_project(session: Session, slug_or_id: str) -> Project:
    project = session.scalar(
        select(Project).where((Project.slug == slug_or_id) | (Project.id == slug_or_id))
    )
    if project is None:
        raise ServiceError(f"projeto '{slug_or_id}' não existe")
    return project


# ---------------------------------------------------------------- fontes


def import_source(
    session: Session,
    project: Project,
    path: Path,
    *,
    rights: str,
    title: str | None = None,
    origin: str | None = None,
    cut_threshold: float = 0.30,
    max_shot_seconds: float | None = None,
    meta: dict[str, Any] | None = None,
) -> Source:
    """Importa um vídeo: mede, guarda no depósito e divide em tomadas pelos cortes.

    Tomada mais longa que `max_shot_seconds` é dividida em partes iguais: os modelos de
    vídeo têm limite de duração por chamada, e pedaço menor também custa menos para refazer.
    """
    if rights not in Rights.ALL:
        raise ServiceError(f"direitos inválidos '{rights}' (use: {', '.join(Rights.ALL)})")
    path = Path(path)
    info = ffmpeg.probe(path)
    if info.duration <= 0:
        raise ServiceError(f"{path.name}: duração zero")
    # Tudo que é pesado (ler o vídeo inteiro atrás dos cortes) acontece ANTES da primeira
    # escrita no banco: assim a importação não trava um trabalho que esteja rodando.
    cuts = ffmpeg.detect_cuts(path, threshold=cut_threshold)
    shots = ffmpeg.split_long(
        ffmpeg.shots_from_cuts(cuts, info.duration),
        max_len=max_shot_seconds or get_settings().max_shot_seconds,
    )
    artifact = artifacts.put_file(
        session,
        path,
        kind="video",
        meta={"duration": info.duration, "width": info.width, "height": info.height},
    )
    source = Source(
        project_id=project.id,
        title=title or path.stem,
        origin=origin or str(path),
        rights=rights,
        artifact_id=artifact.id,
        probe=info.as_dict(),
        meta=meta or {},
    )
    session.add(source)
    session.flush()
    for index, (start, end) in enumerate(shots):
        session.add(Shot(source_id=source.id, index=index, start=start, end=end))
    session.flush()
    session.refresh(source)
    return source


def get_source(session: Session, source_id: str) -> Source:
    source = session.get(Source, source_id)
    if source is None:
        raise ServiceError(f"fonte '{source_id}' não existe")
    return source


# ---------------------------------------------------------------- personagens


def create_character(
    session: Session,
    project: Project,
    name: str,
    *,
    bible: dict[str, Any] | None = None,
    images: dict[str, Path] | None = None,
) -> Character:
    """Cria o personagem. `images`: papel (frente, perfil, corpo, roupa:x...) -> arquivo."""
    character = Character(project_id=project.id, name=name, bible=bible or {})
    session.add(character)
    session.flush()
    for role, image_path in (images or {}).items():
        add_character_asset(session, character, role, image_path)
    return character


def add_character_asset(
    session: Session, character: Character, role: str, path: Path
) -> CharacterAsset:
    artifact = artifacts.put_file(session, Path(path), meta={"personagem": character.id})
    asset = CharacterAsset(character_id=character.id, role=role, artifact_id=artifact.id)
    session.add(asset)
    session.flush()
    return asset
