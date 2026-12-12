"""Rota da tabela de custos: quanto custa cada coisa, em cada nível, e de onde veio o número.

- GET /api/custos: grupos (Personagens, Imagens, Vídeo modelado, Voz e fala, Loja); cada item
  com {o_que, nivel, tipico_usd, tipico_brl, pior_caso_usd, base, amostras, observacao}.
  Base: medido (mediana do que já foi cobrado, n ≥ 3), calculado, estimado ou nao_medido.
  Só lê o banco; nada é cobrado.
"""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter

from fabrica import custos_tabela
from fabrica.db import session_scope

router = APIRouter(prefix="/api", tags=["custos"])


@router.get("/custos")
def tabela_de_custos() -> dict[str, Any]:
    with session_scope() as session:
        return custos_tabela.tabela(session)
