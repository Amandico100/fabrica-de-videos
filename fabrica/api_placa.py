# ruff: noqa: E501  (mensagens ao fundador ficam numa linha só)
"""Rotas da `modelar` na placa alugada, para o painel.

- POST /api/personagens/{id}/voz   envia a amostra da voz do personagem (campo `audio`, 3 s a
  2 min; o ideal é 10 a 30 s de fala limpa). Fica na ficha (`bible.voz.amostra`) e vale para
  todo vídeo modelado do personagem.
- GET  /api/personagens/{id}/voz   diz se há amostra (id e duração).
- POST /api/placa/estimar          custo da placa nos três níveis, ANTES de gerar, em R$ por
  minuto e com as marcas 📊/🧮/💭. Corpo: {fonte_id, tomadas?, ate_segundo?, teto_placa_usd?,
  camadas?}.
- GET  /api/trabalhos/{id}/mencoes os trechos marcados (nome, @, preço, cupom) para revisar.
"""

from __future__ import annotations

import json
import tempfile
from pathlib import Path
from typing import Any

from fastapi import APIRouter, File, HTTPException, UploadFile
from pydantic import BaseModel

from fabrica import artifacts, services
from fabrica.config import get_settings
from fabrica.db import Artifact, Character, Job, Source, session_scope
from fabrica.placa import custo
from fabrica.placa import voz as placa_voz

router = APIRouter(prefix="/api", tags=["placa"])


@router.post("/personagens/{character_id}/voz")
def enviar_voz(character_id: str, audio: UploadFile = File(...)) -> dict[str, Any]:
    sufixo = Path(audio.filename or "").suffix.lower()
    if sufixo not in placa_voz.EXTENSOES:
        raise HTTPException(400, "a amostra de voz precisa ser áudio: "
                            + ", ".join(sorted(placa_voz.EXTENSOES)))  # fmt: skip
    limite = 50 * 1024 * 1024
    with tempfile.NamedTemporaryFile(delete=False, suffix=sufixo) as h:
        caminho = Path(h.name)
        escrito = 0
        while bloco := audio.file.read(1024 * 1024):
            escrito += len(bloco)
            if escrito > limite:
                h.close()
                caminho.unlink(missing_ok=True)
                raise HTTPException(413, "amostra maior que 50 MB: mande até 2 minutos de fala")
            h.write(bloco)
    try:
        with session_scope() as session:
            character = session.get(Character, character_id)
            if character is None:
                raise HTTPException(404, f"personagem {character_id} não existe")
            return placa_voz.guardar_amostra(session, character, caminho, de="painel")
    except services.ServiceError as exc:
        raise HTTPException(400, str(exc)) from exc
    finally:
        caminho.unlink(missing_ok=True)


@router.get("/personagens/{character_id}/voz")
def ver_voz(character_id: str) -> dict[str, Any]:
    with session_scope() as session:
        if session.get(Character, character_id) is None:
            raise HTTPException(404, f"personagem {character_id} não existe")
        amostra = placa_voz.amostra_do_personagem(session, character_id)
        if not amostra:
            return {"tem_amostra": False,
                    "o_que_fazer": "envie 10 a 30 s de fala limpa em POST /api/personagens/"
                    f"{character_id}/voz (campo audio)"}  # fmt: skip
        artefato = session.get(Artifact, amostra)
        return {"tem_amostra": True, "amostra": amostra,
                "arquivo": artifacts.local_path(artefato).name if artefato else None}  # fmt: skip


class PedidoEstimativa(BaseModel):
    fonte_id: str
    tomadas: list[int] | None = None
    ate_segundo: float | None = None
    teto_placa_usd: float | None = None
    camadas: bool = False


@router.post("/placa/estimar")
def estimar_placa(pedido: PedidoEstimativa) -> dict[str, Any]:
    from fabrica.recipes import select_shots

    with session_scope() as session:
        source = session.get(Source, pedido.fonte_id)
        if source is None:
            raise HTTPException(404, f"fonte {pedido.fonte_id} não existe")
        params = {k: v for k, v in (("tomadas", pedido.tomadas), ("ate_segundo", pedido.ate_segundo))
                  if v is not None}  # fmt: skip
        try:
            duracoes = [s.end - s.start for s in select_shots(list(source.shots), params)]
        except ValueError as exc:
            raise HTTPException(400, str(exc)) from exc
    usd_brl = get_settings().usd_brl
    niveis = {}
    for nome in custo.NIVEIS:
        est = custo.estimar(duracoes, nome, usd_brl=usd_brl, teto_usd=pedido.teto_placa_usd,
                            camadas=pedido.camadas and nome == "maximo")  # fmt: skip
        img = custo.imagem_base(len(duracoes), nome, usd_brl=usd_brl)
        niveis[nome] = est.como_dict() | {"texto": est.texto(), "imagem_base": img,
                                          "total_minimo_brl": round(est.brl + img["minimo_brl"], 2),
                                          "total_pior_caso_brl": round(est.brl + img["pior_caso_brl"], 2)}  # fmt: skip
    return {"tomadas": len(duracoes), "segundos_video": round(sum(duracoes), 2), "niveis": niveis,
            "aviso": "Placa + imagens-base (uma por tomada, paga uma vez, pelo laço de qualidade); o "
            "previsto é 🧮 (tempo medido × preço da hora) e o teto é o máximo que a fábrica deixa "
            "gastar."}  # fmt: skip


@router.get("/trabalhos/{job_id}/mencoes")
def mencoes_do_trabalho(job_id: str) -> dict[str, Any]:
    with session_scope() as session:
        job = session.get(Job, job_id)
        if job is None:
            raise HTTPException(404, f"trabalho {job_id} não existe")
        tarefa = next((t for t in job.tasks if t.key == "fonte/mencoes"), None)
        if tarefa is None or tarefa.last_good_attempt is None:
            return {"pronto": False, "mencoes": [],
                    "motivo": "este trabalho não pediu revisão de menções ou ainda não chegou lá"}  # fmt: skip
        artefato = session.get(Artifact, tarefa.last_good_attempt.outputs.get("mencoes", ""))
        dados = json.loads(artifacts.local_path(artefato).read_text(encoding="utf-8")) if artefato else {}
        return {"pronto": True, "aprovado": bool(tarefa.approved),
                "aprovar": f"POST /api/trabalhos/{job_id}/aprovar com a tarefa fonte/mencoes",
                **dados}  # fmt: skip
