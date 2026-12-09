"""Depósito de artefatos endereçado por conteúdo.

Todo arquivo que a fábrica produz ou importa entra aqui pelo seu sha256. Isso dá três
coisas de graça: nunca gravar duas vezes o mesmo conteúdo, saber se um resultado mudou,
e poder trocar a pasta local por um bucket (S3/R2/B2) sem mexer no resto.
"""

from __future__ import annotations

import hashlib
import shutil
from pathlib import Path
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from fabrica.config import get_settings
from fabrica.db import Artifact

_KIND_BY_SUFFIX = {
    ".mp4": "video", ".mov": "video", ".mkv": "video", ".webm": "video",
    ".wav": "audio", ".mp3": "audio", ".m4a": "audio", ".flac": "audio",
    ".jpg": "imagem", ".jpeg": "imagem", ".png": "imagem", ".webp": "imagem",
    ".json": "json", ".txt": "texto", ".srt": "texto", ".ass": "texto",
}  # fmt: skip


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def kind_of(path: Path) -> str:
    return _KIND_BY_SUFFIX.get(path.suffix.lower(), "arquivo")


def put_file(
    session: Session,
    path: Path,
    *,
    kind: str | None = None,
    meta: dict[str, Any] | None = None,
    move: bool = False,
) -> Artifact:
    """Guarda `path` no depósito e devolve o registro (reaproveita se o conteúdo já existe)."""
    path = Path(path)
    if not path.is_file():
        raise FileNotFoundError(path)
    sha = sha256_file(path)
    existing = session.scalar(select(Artifact).where(Artifact.sha256 == sha))
    if existing is not None:
        target = local_path(existing)
        if not target.is_file():  # o registro existe mas o arquivo sumiu: recoloca
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(path, target)
        if move:
            path.unlink(missing_ok=True)
        return existing

    relative = Path(sha[:2]) / f"{sha}{path.suffix.lower()}"
    target = get_settings().artifacts_dir / relative
    target.parent.mkdir(parents=True, exist_ok=True)
    if move:
        shutil.move(str(path), target)
    else:
        shutil.copy2(path, target)

    artifact = Artifact(
        id=f"art_{sha[:16]}",
        sha256=sha,
        kind=kind or kind_of(path),
        path=relative.as_posix(),
        bytes=target.stat().st_size,
        meta=meta or {},
    )
    session.add(artifact)
    session.flush()
    return artifact


def local_path(artifact: Artifact) -> Path:
    return get_settings().artifacts_dir / artifact.path
