"""Rotas dos formatos de loja: gerar copy para uma oferta (prévia), editar a copy de um
trabalho antes de aprovar e listar os estilos visuais (com cores e imagem de amostra).

Copy editada na prévia chega ao vídeo: o painel manda o texto editado ao criar o trabalho
em `params.copy_editada` ({"variacoes": [...]}, mesmo formato de GET .../copy). A fábrica
confere (frases proibidas, preço igual ao da oferta) e grava com rótulo "externo" (texto do
dono, não IA), sem chamar quem escreve.

Tudo passa pelo caminho normal dos trabalhos (`api.criar_trabalho` e o motor): a copy gerada
aqui é um trabalho da receita `copy_loja`, com custo, provedor e evidência registrados.
"""

from __future__ import annotations

import json
from typing import Any

from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from fabrica import artifacts, copy_loja, engine
from fabrica.db import Artifact, Job, session_scope
from fabrica.media import estilos_loja
from fabrica.providers.base import Cap

router = APIRouter(prefix="/api/loja", tags=["formatos de loja"])


class PedidoCopy(BaseModel):
    projeto: str  # slug do projeto
    formato: str = "produto_narrado"  # produto_narrado | achadinhos
    oferta_id: str | None = None
    # Achadinhos: uma oferta por produto, na ordem do vídeo (o "não pode dizer" de todas vale).
    ofertas_ids: list[str] | None = None
    params: dict[str, Any] = Field(default_factory=dict)  # produto, beneficios, produtos...
    provedor: str | None = None  # copy-modelo (padrão, grátis), openai-copy, claude-copy
    iniciar: bool = True


class CopyEditada(BaseModel):
    variacoes: list[dict[str, Any]]


@router.get("/estilos")
def listar_estilos() -> dict[str, Any]:
    return {"padrao": estilos_loja.ESTILO_PADRAO, "estilos": estilos_loja.lista_publica()}


@router.get("/estilos/{estilo_id}/amostra.png")
def amostra_do_estilo(estilo_id: str) -> FileResponse:
    """Imagem do estilo desenhada pelo próprio motor (gerada uma vez, guardada em dados/)."""
    from fabrica.media import ffmpeg

    if estilo_id not in estilos_loja.ESTILOS:
        raise HTTPException(404, f"o estilo '{estilo_id}' não existe (use: "
                                 f"{', '.join(estilos_loja.ESTILOS)})")  # fmt: skip
    try:
        caminho = estilos_loja.amostra_png(estilo_id)
    except (ffmpeg.FfmpegError, OSError) as exc:
        raise HTTPException(500, "não consegui desenhar a amostra deste estilo; confira se o "
                                 "ffmpeg está instalado e tente de novo") from exc  # fmt: skip
    return FileResponse(caminho, media_type="image/png",
                        headers={"Cache-Control": "private, max-age=86400"})  # fmt: skip


@router.post("/copy", status_code=201)
def gerar_copy(pedido: PedidoCopy) -> dict[str, Any]:
    """3 variações de copy para uma oferta (ou para os dados mandados) e um formato."""
    from fabrica import api

    if pedido.formato not in copy_loja.FORMATOS:
        raise HTTPException(400, f"formato: use {' ou '.join(copy_loja.FORMATOS)}")
    params = dict(pedido.params) | {"formato": pedido.formato}
    if pedido.oferta_id:
        params["oferta_id"] = pedido.oferta_id
    if pedido.ofertas_ids:
        if pedido.formato != "achadinhos":
            raise HTTPException(400, "várias ofertas (ofertas_ids) só no formato achadinhos; "
                                     "para um produto, use oferta_id")  # fmt: skip
        params["ofertas_ids"] = list(pedido.ofertas_ids)
    corpo = api.NovoTrabalho(
        projeto=pedido.projeto, receita="copy_loja", params=params,
        provedores={Cap.COPY: pedido.provedor} if pedido.provedor else {},
        iniciar=pedido.iniciar,
    )  # fmt: skip
    return api.criar_trabalho(corpo)


def _tarefa_da_copy(job: Job) -> Any:
    tarefa = next((t for t in job.tasks if t.capability == Cap.COPY), None)
    if tarefa is None:
        raise HTTPException(400, "este trabalho não tem etapa de copy")
    return tarefa


@router.get("/trabalhos/{job_id}/copy")
def ver_copy(job_id: str) -> dict[str, Any]:
    with session_scope() as session:
        job = session.get(Job, job_id)
        if job is None:
            raise HTTPException(404, "trabalho não encontrado")
        tentativa = _tarefa_da_copy(job).last_good_attempt
        if tentativa is None or "copy" not in tentativa.outputs:
            raise HTTPException(409, "a copy ainda não foi escrita; espere a etapa terminar")
        caminho = artifacts.local_path(session.get(Artifact, tentativa.outputs["copy"]))
        return json.loads(caminho.read_text(encoding="utf-8"))


@router.put("/trabalhos/{job_id}/copy")
def editar_copy(job_id: str, corpo: CopyEditada) -> dict[str, Any]:
    """O dono troca o texto antes de aprovar: a etapa da copy é refeita com o texto dele
    (sem chamar IA, rótulo "externo") e tudo o que depende dela roda de novo."""
    from fabrica import api

    if api.runner.is_active(job_id):
        raise HTTPException(409, "o trabalho está rodando; espere terminar para editar a copy")
    with session_scope() as session:
        job = session.get(Job, job_id)
        if job is None:
            raise HTTPException(404, "trabalho não encontrado")
        tarefa = _tarefa_da_copy(job)
        oferta = dict(tarefa.params)
        precisa = max([int(t.params.get("variacao") or 1) for t in job.tasks
                       if t.capability == Cap.COMPOSE_PRODUCT] or [1])  # fmt: skip
        if len(corpo.variacoes) < precisa:
            raise HTTPException(400, f"este trabalho usa a variação {precisa}: mande pelo menos "
                                f"{precisa} variações (pode repetir as que não mudou)")
        try:
            copy_loja.validar_copy(
                {"variacoes": corpo.variacoes}, copy_loja.oferta_dos_params(oferta),
                faixa_s=None, quantas=len(corpo.variacoes), conferir_numeros=False,
            )  # fmt: skip
            copy_loja.editar_copy(session, job_id, corpo.variacoes, tarefa.key)
        except (copy_loja.CopyInvalida, copy_loja.NotCharged) as exc:
            raise HTTPException(400, f"a copy editada não passou na conferência: {exc}") from exc
        except engine.EngineError as exc:
            raise HTTPException(400, str(exc)) from exc
    api.runner.submit(job_id)
    with session_scope() as session:
        return api._job_detail(session, session.get(Job, job_id))
