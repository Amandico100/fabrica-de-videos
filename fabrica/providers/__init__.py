"""Registro de provedores. Para plugar um novo: criar a classe e registrá-la aqui."""

from __future__ import annotations

from fabrica.providers.arquivo import Arquivo
from fabrica.providers.base import Provider, ProviderError
from fabrica.providers.claude_texto import ClaudeJuiz, ClaudeRoteiro, ClaudeTraducao
from fabrica.providers.elevenlabs import ElevenLabsEfeito, ElevenLabsVoz
from fabrica.providers.fal_ai import FalH3MaxRecast, FalWan22Animate
from fabrica.providers.ffmpeg_local import FfmpegLocal
from fabrica.providers.gemini_audio import GeminiMusica, GeminiVoz
from fabrica.providers.gemini_imagem import GeminiEdicao, GeminiImagem, GeminiQuadro
from fabrica.providers.hf_spaces import (
    HfFluxKleinKeyframe,
    HfJoyAIVideoEdit,
    HfWan22Animate,
    HfZImage,
)
from fabrica.providers.openai_identidade import OpenAIIdentidade
from fabrica.providers.openai_imagem import OpenAIEdicao, OpenAIImagem, OpenAIQuadro
from fabrica.providers.openai_texto import OpenAIJuiz, OpenAIRoteiro, OpenAITraducao
from fabrica.providers.opencv_local import OpencvLocal
from fabrica.providers.simulado import Simulado
from fabrica.providers.viggle import ViggleRemake
from fabrica.providers.wavespeed import WaveSpeedScail2, WaveSpeedWan22Animate
from fabrica.providers.wavespeed_imagem import (
    WaveSpeedIdentidadeNanoBanana,
    WaveSpeedIdentidadeSeedream,
    WaveSpeedQuadroKlein,
    WaveSpeedQuadroPruna,
)
from fabrica.providers.whisper_local import WhisperLocal
from fabrica.providers.ytdlp import YtDlp

_REGISTRY: dict[str, Provider] = {}


def register(provider: Provider) -> None:
    _REGISTRY[provider.id] = provider


def get_provider(provider_id: str) -> Provider:
    try:
        return _REGISTRY[provider_id]
    except KeyError:
        known = ", ".join(sorted(_REGISTRY)) or "nenhum"
        raise ProviderError(
            f"provedor '{provider_id}' não está registrado (registrados: {known})"
        ) from None


def registered() -> list[str]:
    return sorted(_REGISTRY)


def metered_ids() -> list[str]:
    """Provedores que cobram por uso (entram na soma do teto de gasto)."""
    return sorted(pid for pid, p in _REGISTRY.items() if getattr(p, "metered", False))


register(FfmpegLocal())
register(Simulado())
register(Arquivo())
register(HfFluxKleinKeyframe())
register(HfWan22Animate())
register(HfJoyAIVideoEdit())
register(HfZImage())
register(FalWan22Animate())
register(FalH3MaxRecast())
register(WaveSpeedWan22Animate())
register(WaveSpeedScail2())
register(WaveSpeedQuadroKlein())
register(WaveSpeedQuadroPruna())
register(WaveSpeedIdentidadeSeedream())
register(WaveSpeedIdentidadeNanoBanana())
register(ViggleRemake())
register(WhisperLocal())
register(YtDlp())
register(OpencvLocal())
register(GeminiImagem())
register(GeminiQuadro())
register(GeminiEdicao())
register(OpenAIImagem())
register(OpenAIQuadro())
register(OpenAIEdicao())
register(OpenAIIdentidade())
register(ElevenLabsVoz())
register(ElevenLabsEfeito())
register(GeminiVoz())
register(GeminiMusica())
register(ClaudeTraducao())
register(ClaudeRoteiro())
register(ClaudeJuiz())
register(OpenAITraducao())
register(OpenAIRoteiro())
register(OpenAIJuiz())
