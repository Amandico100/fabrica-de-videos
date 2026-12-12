"""Rotas das tomadas de uma fonte: cortes à mão (fabrica/tomadas.py).

O painel mostra as tomadas do vídeo importado; quando o detector junta dois cortes secos numa
tomada só (o produto na mão muda no meio), o dono corta no instante certo antes de criar o
vídeo. Fonte já usada por trabalho é recusada.
"""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from fabrica import services, tomadas
from fabrica.db import Source, session_scope

router = APIRouter()


class Cortes(BaseModel):
    instantes: list[float] = Field(min_length=1, max_length=60)


@router.post("/api/fontes/{source_id}/cortar")
def cortar_fonte(source_id: str, body: Cortes) -> dict[str, Any]:
    """Acrescenta cortes (segundos do vídeo). Devolve o resumo e as tomadas como ficaram."""
    with session_scope() as session:
        source = session.get(Source, source_id)
        if source is None:
            raise HTTPException(404, "fonte não encontrada")
        try:
            resumo = tomadas.dividir(session, source, body.instantes)
        except services.ServiceError as exc:
            raise HTTPException(400, str(exc)) from exc
        return resumo | {
            "fonte_id": source.id,
            "lista": [
                {"indice": s.index, "inicio": s.start, "fim": s.end,
                 "duracao": round(s.end - s.start, 3),
                 "corte_manual": bool((s.meta or {}).get("corte_manual"))}
                for s in sorted(source.shots, key=lambda s: s.index)
            ],
        }  # fmt: skip
