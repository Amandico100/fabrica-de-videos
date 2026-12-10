"""Casos de uso da fábrica (usados igualmente pela linha de comando, API e MCP)."""

from __future__ import annotations

import re
import unicodedata
from pathlib import Path
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from fabrica import artifacts, catalog, ficha
from fabrica.config import get_settings
from fabrica.db import Character, CharacterAsset, Evidence, Project, Rights, Shot, Source, now
from fabrica.media import ffmpeg
from fabrica.providers import get_provider
from fabrica.providers.base import Cap, ProviderError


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
    framing = measure_framing(path, shots, referencia=rights == Rights.REFERENCE)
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
    from fabrica import procedencia

    procedencia.registrar(
        session, artifact, projeto=project.id, de="fonte", referencia=rights == Rights.REFERENCE,
        evidencia=Evidence.EXTERNAL, direitos=rights,
    )  # fmt: skip
    for index, (start, end) in enumerate(shots):
        session.add(
            Shot(
                source_id=source.id,
                index=index,
                start=start,
                end=end,
                meta={"enquadramento": framing[index]},
            )
        )
    session.flush()
    session.refresh(source)
    return source


def measure_framing(
    path: Path, shots: list[tuple[float, float]], *, referencia: bool = False
) -> list[dict[str, Any]]:
    """Enquadramento de cada tomada pelo medidor que o catálogo escolher para `image.framing`.

    Roda fora do motor (não vira tentativa); por isso cada resultado grava quem mediu, a
    versão e o tempo. Se não houver medidor, cada tomada fica com o motivo em `erro` e a
    receita usa o mestre.
    """
    try:
        entry = catalog.choose(Cap.FRAMING)
        measurer = getattr(get_provider(entry.provider), "medir_enquadramento", None)
        if measurer is None:
            raise ProviderError(f"{entry.provider} não sabe medir enquadramento")
        if referencia and getattr(get_provider(entry.provider), "externo", False):
            # Roda fora do motor, então a regra do motor é repetida aqui: vídeo de terceiros
            # ("referência") não sai desta máquina.
            raise ProviderError(
                f"{entry.provider} manda imagens para fora e este vídeo é de terceiros "
                "(referência): use um medidor que rode nesta máquina"
            )
    except (catalog.CatalogError, ProviderError) as exc:
        return [{"erro": f"sem medidor de enquadramento: {exc}"} for _ in shots]
    return measurer(Path(path), list(shots), medido_por=entry.id)


def ensure_framing(session: Session, source: Source) -> int:
    """Fonte importada antes da medição: mede e grava as tomadas que ainda não têm o campo.

    Chamado pela API e pela linha de comando antes de criar o trabalho (a receita não mede).
    Devolve quantas tomadas foram medidas agora.
    """
    missing = [s for s in source.shots if "enquadramento" not in (s.meta or {})]
    if not missing:
        return 0
    results = measure_framing(
        artifacts.local_path(source.artifact),
        [(s.start, s.end) for s in missing],
        referencia=source.rights == Rights.REFERENCE,
    )
    for shot, result in zip(missing, results, strict=True):
        shot.meta = {**(shot.meta or {}), "enquadramento": result}
    session.flush()
    return len(missing)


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
    """Imagem ENVIADA (feita fora da fábrica) para um papel do personagem.

    Regras da SPEC-004 (D8): o `mestre` nunca entra por envio (só por `escolher_mestre`, a
    partir de um candidato gerado pela fábrica); os demais papéis ficam marcados "externo" e
    exigem a declaração `nao_e_pessoa_real`, com data, na bíblia. `frente` é o papel antigo
    e continua aceito como antes (personagens já existentes, como o Pablo).
    """
    if role == ficha.MESTRE:
        raise ServiceError(
            "o rosto-mestre não aceita imagem enviada: ele só pode vir de um candidato gerado "
            "pela fábrica (receita 'rostos'). Gere os rostos e use 'escolher mestre'."
        )
    if role != ficha.LEGADO_FRENTE:
        if not ficha.papel_valido(role):
            raise ServiceError(
                f"papel '{role}' não existe. Use um destes: {', '.join(ficha.PAPEIS_FIXOS[1:])}, "
                "expressao:<nome> ou roupa:<nome>"
            )
        if not ficha.declarou_nao_real(character.bible or {}):
            raise ServiceError(
                "antes de enviar imagens para a ficha, declare na bíblia, com data, que a "
                "personagem não é uma pessoa real (campo nao_e_pessoa_real)"
            )
    artifact = artifacts.put_file(session, Path(path), meta={"personagem": character.id})
    from fabrica import procedencia

    procedencia.registrar_envio(session, artifact, character.project_id, de="personagem")
    asset = CharacterAsset(
        character_id=character.id,
        role=role,
        artifact_id=artifact.id,
        meta={"evidencia": Evidence.EXTERNAL, "estado": "manual", "data": now().isoformat(),
              "origem": "envio", "nota_semelhanca": None},  # fmt: skip
    )
    session.add(asset)
    session.flush()
    return asset
