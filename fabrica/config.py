"""Configuração da fábrica. Tudo vem de variáveis FABRICA_* ou do .env local."""

from __future__ import annotations

import shutil
from functools import lru_cache
from pathlib import Path

from pydantic import AliasChoices, Field
from pydantic_settings import BaseSettings, SettingsConfigDict

REPO_ROOT = Path(__file__).resolve().parent.parent


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="FABRICA_", env_file=REPO_ROOT / ".env", extra="ignore"
    )

    data_dir: Path = REPO_ROOT / "dados"
    database_url: str | None = None
    ffmpeg_dir: Path | None = None
    usd_brl: float = 5.70
    # Segredos de provedores: lidos do .env pelo nome padrão de cada serviço.
    hf_token: str | None = Field(
        default=None, validation_alias=AliasChoices("HF_TOKEN", "FABRICA_HF_TOKEN")
    )

    @property
    def db_url(self) -> str:
        if self.database_url:
            return self.database_url
        return f"sqlite:///{(self.data_dir / 'fabrica.db').as_posix()}"

    @property
    def artifacts_dir(self) -> Path:
        return self.data_dir / "artefatos"

    @property
    def work_dir(self) -> Path:
        return self.data_dir / "trabalho"

    def tool(self, name: str) -> str:
        """Caminho do executável (ffmpeg/ffprobe): pasta configurada, PATH ou pasta padrão."""
        candidates: list[Path] = []
        if self.ffmpeg_dir:
            candidates.append(self.ffmpeg_dir)
        candidates.append(Path.home() / "tools" / "ffmpeg" / "bin")
        for folder in candidates:
            for suffix in (".exe", ""):
                exe = folder / f"{name}{suffix}"
                if exe.is_file():
                    return str(exe)
        found = shutil.which(name)
        if found:
            return found
        raise FileNotFoundError(
            f"{name} não encontrado. Defina FABRICA_FFMPEG_DIR no .env ou instale o ffmpeg."
        )


@lru_cache
def get_settings() -> Settings:
    settings = Settings()
    settings.data_dir.mkdir(parents=True, exist_ok=True)
    settings.artifacts_dir.mkdir(parents=True, exist_ok=True)
    settings.work_dir.mkdir(parents=True, exist_ok=True)
    return settings
