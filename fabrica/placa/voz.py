"""Voz do personagem pela biblioteca: a amostra (voz-alvo do Seed-VC) guardada na ficha.

A bíblia do personagem já tem o campo `voz.amostra` (SPEC-004 v2, `ficha.VOZ_CAMPOS`). Aqui ele
guarda o id do artefato de áudio. A `modelar` na placa usa essa amostra quando o trabalho não
traz outra (`voz_alvo_artifact`).
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from sqlalchemy.orm import Session

from fabrica import artifacts, procedencia
from fabrica.db import Artifact, Character
from fabrica.services import ServiceError

DURACAO_MIN_S, DURACAO_MAX_S = 3.0, 120.0
EXTENSOES = {".wav", ".mp3", ".m4a", ".flac", ".ogg", ".aac"}


def amostra_do_personagem(session: Session | None, personagem_id: str | None) -> str | None:
    """Id do artefato da amostra de voz do personagem (None se não houver)."""
    if session is None or not personagem_id:
        return None
    character = session.get(Character, personagem_id)
    if character is None:
        return None
    voz = (character.bible or {}).get("voz")
    amostra = str((voz or {}).get("amostra") or "").strip() if isinstance(voz, dict) else ""
    if amostra and session.get(Artifact, amostra) is not None:
        return amostra
    return None


def guardar_amostra(session: Session, character: Character, caminho: Path, *,
                    de: str = "painel") -> dict[str, Any]:  # fmt: skip
    """Confere o áudio (duração de 3 s a 2 min), guarda no depósito com a procedência do projeto
    e grava o id em `bible.voz.amostra`. Devolve {"amostra", "duracao_s"}."""
    from fabrica.media import audio

    if caminho.suffix.lower() not in EXTENSOES:
        raise ServiceError(f"a amostra de voz precisa ser áudio ({', '.join(sorted(EXTENSOES))})")
    try:
        duracao = audio.duracao(caminho)
    except Exception as exc:  # noqa: BLE001
        raise ServiceError("não consegui ler o áudio enviado; mande um .wav ou .mp3") from exc
    if not DURACAO_MIN_S <= duracao <= DURACAO_MAX_S:
        raise ServiceError(
            f"a amostra tem {duracao:.0f} s: mande de {DURACAO_MIN_S:.0f} s a "
            f"{DURACAO_MAX_S / 60:.0f} min de fala limpa (o ideal é 10 a 30 s, sem música)"
        )
    artefato = artifacts.put_file(session, caminho)
    procedencia.registrar_envio(session, artefato, character.project_id, de=de)
    bible = dict(character.bible or {})
    voz = dict(bible.get("voz") or {}) if isinstance(bible.get("voz"), dict) else {}
    voz["amostra"] = artefato.id
    bible["voz"] = voz
    character.bible = bible
    session.flush()
    return {"amostra": artefato.id, "duracao_s": round(duracao, 2)}
