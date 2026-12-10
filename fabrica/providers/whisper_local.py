"""Transcrição de fala nesta máquina, em CPU, com faster-whisper (MIT; pesos Whisper MIT).

É IA de verdade (rótulo `generativo`), mas grátis: roda aqui, sem mandar o áudio para fora.
O modelo é baixado uma vez do Hugging Face (anônimo, gratuito) e fica no cache local.
"""

from __future__ import annotations

import json
import subprocess
import time
from pathlib import Path
from typing import Any

from fabrica.config import get_settings
from fabrica.db import Evidence
from fabrica.media import ffmpeg
from fabrica.providers.base import Cap, ProviderError, RunContext, RunResult

MODELOS = ("tiny", "base", "small")
MODELO_PADRAO = "small"

_CACHE: dict[str, Any] = {}

INSTALAR = (
    "a transcrição precisa da biblioteca faster-whisper, que não está instalada. "
    "Instale com: python -m uv sync --extra bancada"
)


def _carregar(modelo: str) -> Any:
    if modelo not in _CACHE:
        try:
            from faster_whisper import WhisperModel
        except ImportError as exc:
            raise ProviderError(INSTALAR) from exc
        try:
            _CACHE[modelo] = WhisperModel(modelo, device="cpu", compute_type="int8")
        except Exception as exc:  # noqa: BLE001 - sem internet no 1º uso, cache quebrado...
            raise ProviderError(sem_modelo(modelo, exc)) from exc
    return _CACHE[modelo]


def sem_modelo(modelo: str, exc: BaseException) -> str:
    """Mensagem em português quando o modelo de transcrição não carrega (SPEC-006, E10)."""
    detalhe = f"{type(exc).__name__}: {str(exc)[:200]}"
    return (
        f"não consegui carregar o modelo de transcrição '{modelo}'. Na primeira transcrição a "
        "fábrica baixa esse modelo do Hugging Face (o 'small' tem algumas centenas de MB) e "
        "precisa de internet: conecte e use 'Tentar de novo', ou escolha modelo_whisper=tiny, "
        f"que é menor. Detalhe técnico: {detalhe}"
    )


def _audio_16k(path: Path) -> Any:
    """Áudio mono 16 kHz em float32, decodificado pelo NOSSO ffmpeg.

    O decodificador embutido do faster-whisper (PyAV) quebra entre versões
    ("open() got an unexpected keyword argument 'metadata_errors'"); o ffmpeg já é peça
    obrigatória da fábrica e decodifica qualquer formato que ela aceita.
    """
    import numpy as np

    raw = subprocess.run(
        [get_settings().tool("ffmpeg"), "-v", "error", "-i", str(path), "-vn",
         "-ac", "1", "-ar", "16000", "-f", "f32le", "-"],
        capture_output=True, check=True, timeout=1800,
    ).stdout  # fmt: skip
    return np.frombuffer(raw, dtype=np.float32)


def _transcrever(path: Path, modelo: str, idioma: str | None) -> dict[str, Any]:
    """Chamada real ao Whisper. Isolada aqui para os testes trocarem por uma falsa."""
    whisper = _carregar(modelo)
    segments, info = whisper.transcribe(
        _audio_16k(path), language=idioma or None, word_timestamps=True, vad_filter=True
    )
    segmentos = [
        {
            "inicio": round(s.start, 3),
            "fim": round(s.end, 3),
            "texto": s.text.strip(),
            "palavras": [
                {"inicio": round(w.start, 3), "fim": round(w.end, 3), "palavra": w.word.strip()}
                for w in (s.words or [])
            ],
        }
        for s in segments  # gerador: a transcrição acontece aqui
    ]
    return {"idioma": info.language, "segmentos": segmentos}


def transcricao_vazia(duracao: float, idioma: str | None = None) -> dict[str, Any]:
    return {"idioma": idioma or "", "duracao": round(duracao, 3), "texto": "", "segmentos": []}


class WhisperLocal:
    id = "whisper-local"

    def run(self, ctx: RunContext) -> RunResult:
        if ctx.capability != Cap.TRANSCRIBE:
            raise ProviderError(f"whisper-local não atende a capacidade {ctx.capability}")
        modelo = str(ctx.params.get("modelo_whisper") or MODELO_PADRAO)
        if modelo not in MODELOS:
            raise ProviderError(
                f"modelo de transcrição '{modelo}' não é aceito: use {', '.join(MODELOS)}"
            )
        idioma = ctx.params.get("idioma") or None
        video = ctx.one("video")
        info = ffmpeg.probe(video)
        inicio = time.monotonic()
        if info.has_audio:
            bruto = _transcrever(video, modelo, idioma)
            segmentos = [s for s in bruto.get("segmentos") or [] if s.get("texto")]
            transcricao = {
                "idioma": bruto.get("idioma") or idioma or "",
                "duracao": round(info.duration, 3),
                "texto": " ".join(s["texto"] for s in segmentos).strip(),
                "segmentos": segmentos,
            }
        else:
            transcricao = transcricao_vazia(info.duration, idioma)
        segundos = round(time.monotonic() - inicio, 2)
        out = ctx.workdir / "transcricao.json"
        out.write_text(json.dumps(transcricao, ensure_ascii=False, indent=1), encoding="utf-8")
        basis: dict[str, Any] = {
            "tipo": "cpu-local",
            "modelo": f"faster-whisper {modelo} int8",
            "segundos_de_processamento": segundos,
            "duracao_audio_s": round(info.duration, 3),
            "palavras": sum(len(s.get("palavras") or []) for s in transcricao["segmentos"]),
        }
        if not transcricao["segmentos"]:
            basis["motivo"] = "sem fala" if info.has_audio else "vídeo sem áudio"
        return RunResult(
            outputs={"transcricao": out},
            evidence=Evidence.GENERATIVE,
            model=f"whisper-{modelo}",
            model_version="faster-whisper int8 cpu",
            cost_usd=0.0,
            cost_basis=basis,
        )
