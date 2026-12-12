"""Configuração da fábrica. Tudo vem de variáveis FABRICA_* ou do .env local."""

from __future__ import annotations

import shutil
from functools import lru_cache
from pathlib import Path

from pydantic import AliasChoices, Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

REPO_ROOT = Path(__file__).resolve().parent.parent


# Todo segredo novo entra aqui: é desta lista que saem a limpeza de texto e o "tem chave?".
SECRET_FIELDS = (
    "hf_token",
    "fal_key",
    "wavespeed_api_key",
    "viggle_api_key",
    "modal_token_id",
    "modal_token_secret",
    "runpod_api_key",
    "gemini_api_key",
    "openai_api_key",
    "anthropic_api_key",
    "elevenlabs_api_key",
)


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="FABRICA_", env_file=REPO_ROOT / ".env", extra="ignore"
    )

    data_dir: Path = REPO_ROOT / "dados"
    database_url: str | None = None
    ffmpeg_dir: Path | None = None
    usd_brl: float = 5.70
    # Lista "Preciso de você": tarefas que dependem do fundador (ver fabrica/pendencias.py).
    founder_tasks_file: Path = REPO_ROOT / "TAREFAS-DO-AMANDUS.md"
    # Tela "O que falta": etapas até a escala (ver fabrica/roteiro.py).
    roadmap_file: Path = REPO_ROOT / "ROTEIRO.md"
    # Segredos de provedores: lidos do .env pelo nome padrão de cada serviço.
    # SecretStr: o valor não aparece em repr, log ou mensagem de erro por acidente.
    hf_token: SecretStr | None = Field(
        default=None, validation_alias=AliasChoices("HF_TOKEN", "FABRICA_HF_TOKEN")
    )
    fal_key: SecretStr | None = Field(
        default=None, validation_alias=AliasChoices("FAL_KEY", "FABRICA_FAL_KEY")
    )
    wavespeed_api_key: SecretStr | None = Field(
        default=None,
        validation_alias=AliasChoices("WAVESPEED_API_KEY", "FABRICA_WAVESPEED_API_KEY"),
    )
    viggle_api_key: SecretStr | None = Field(
        default=None, validation_alias=AliasChoices("VIGGLE_API_KEY", "FABRICA_VIGGLE_API_KEY")
    )
    modal_token_id: SecretStr | None = Field(
        default=None, validation_alias=AliasChoices("MODAL_TOKEN_ID", "FABRICA_MODAL_TOKEN_ID")
    )
    modal_token_secret: SecretStr | None = Field(
        default=None,
        validation_alias=AliasChoices("MODAL_TOKEN_SECRET", "FABRICA_MODAL_TOKEN_SECRET"),
    )
    runpod_api_key: SecretStr | None = Field(
        default=None, validation_alias=AliasChoices("RUNPOD_API_KEY", "FABRICA_RUNPOD_API_KEY")
    )
    # Serviços por chamada para imagem, voz, música, texto e juiz (pagos: passam pela trava).
    gemini_api_key: SecretStr | None = Field(
        default=None, validation_alias=AliasChoices("GEMINI_API_KEY", "FABRICA_GEMINI_API_KEY")
    )
    openai_api_key: SecretStr | None = Field(
        default=None, validation_alias=AliasChoices("OPENAI_API_KEY", "FABRICA_OPENAI_API_KEY")
    )
    anthropic_api_key: SecretStr | None = Field(
        default=None,
        validation_alias=AliasChoices("ANTHROPIC_API_KEY", "FABRICA_ANTHROPIC_API_KEY"),
    )
    elevenlabs_api_key: SecretStr | None = Field(
        default=None,
        validation_alias=AliasChoices("ELEVENLABS_API_KEY", "FABRICA_ELEVENLABS_API_KEY"),
    )
    # Space do JoyAI-Video-Edit (hf-joyai-video-edit). Trocável porque estes Spaces públicos
    # quebram sem aviso; o Space usado fica gravado em cada tentativa.
    hf_joyai_space: str = "hugging-apps/jdopensource-joyai-video-edit"
    # Spaces que podem receber o HF_TOKEN (lista separada por vírgula). O código de um Space é
    # de quem o publicou e pode ler o token; fora desta lista, a chamada vai SEM token
    # (anônima). Padrão: só Spaces de organizações oficiais já usados (time vermelho 3, V5).
    hf_spaces_com_token: str = (
        "black-forest-labs/FLUX.2-klein-4B,Tongyi-MAI/Z-Image-Turbo,"
        "hugging-apps/jdopensource-joyai-video-edit"
    )
    # Tomada maior que isto é dividida na importação (limite dos modelos de vídeo).
    max_shot_seconds: float = 10.0
    # Maior arquivo aceito pelo painel, em megabytes.
    max_upload_mb: int = 2048
    # Teto de gasto com provedores pagos, em dólares, para a instalação inteira.
    # 0 = gasto pago desligado (padrão). Ver fabrica/gastos.py.
    spend_cap_usd: float = 0.0
    # Arquivo de cookies (formato Netscape) para redes que pedem login na coleta (SPEC-010).
    # É segredo: o caminho e o conteúdo nunca aparecem em mensagem nem no painel.
    cookies_file: Path | None = None
    # Trava de vídeo de terceiros (SPEC-017, K25): nível com que cada projeto nasce.
    # fechado (padrão: instalação de cliente nasce segura) · placa_alugada · servicos.
    # Valor desconhecido vale como "fechado". Ver fabrica/procedencia.py (nivel_terceiros).
    terceiros_nivel_padrao: str = "fechado"

    def secret(self, name: str) -> str | None:
        """Valor de um segredo (hf_token, fal_key) ou None se estiver vazio."""
        value: SecretStr | None = getattr(self, name)
        return (value.get_secret_value().strip() or None) if value else None

    def scrub(self, text: str) -> str:
        """Tira qualquer segredo conhecido de um texto antes de gravar ou mostrar."""
        for name in SECRET_FIELDS:
            value = self.secret(name)
            if value:
                text = text.replace(value, "***")
        if self.cookies_file:
            # O caminho do arquivo de cookies diz onde mora o segredo: some de qualquer texto.
            full = str(self.cookies_file)
            for variant in {full, full.replace("\\", "/"), self.cookies_file.as_posix()}:
                text = text.replace(variant, "[arquivo de cookies]")
            if self.cookies_file.name:
                text = text.replace(self.cookies_file.name, "[arquivo de cookies]")
        return text

    def secrets_present(self) -> dict[str, bool]:
        """Quais chaves estão preenchidas. Só presença: o valor nunca sai daqui."""
        return {name: bool(self.secret(name)) for name in SECRET_FIELDS}

    def space_recebe_token(self, space: str) -> bool:
        """O Space está na lista FABRICA_HF_SPACES_COM_TOKEN (sem diferença de maiúsculas)."""
        lista = {s.strip().lower() for s in self.hf_spaces_com_token.split(",") if s.strip()}
        return space.strip().lower() in lista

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

    @property
    def coleta_dir(self) -> Path:
        """Downloads da coleta (vídeos de terceiros): sempre dentro de dados/, fora do git."""
        return self.data_dir / "coleta"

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
