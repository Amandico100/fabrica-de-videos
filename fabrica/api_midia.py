"""Mídia para o painel: miniaturas dos trabalhos, prévias dos formatos e lista de personagens.

Só leitura do que o motor já guarda. As miniaturas são geradas uma vez com ffmpeg e ficam em
cache em `dados/miniaturas/` (o nome vem do id do artefato, que é o hash do conteúdo: o cache
nunca fica velho). As prévias dos formatos ficam em `dados/previas_formatos/` (fora do git),
com um `mapa.json` que diz, para cada formato, o arquivo e a etiqueta honesta
("nosso resultado" ou "referência" = material de terceiros, só para ver nesta máquina).
"""

from __future__ import annotations

import html
import json
import re
from pathlib import Path
from typing import Any

from fastapi import APIRouter, HTTPException, Query
from fastapi.responses import FileResponse, Response
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from fabrica import artifacts, engine
from fabrica.config import get_settings
from fabrica.db import Artifact, Character, Job, Project, session_scope
from fabrica.media import ffmpeg
from fabrica.recipes import delivered_key

router = APIRouter(prefix="/api", tags=["mídia"])

LARGURA = 360  # miniatura: largura em pixels (a altura segue a proporção)
_NOME_SEGURO = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.-]{0,120}$")
ETIQUETAS = ("nosso resultado", "teste interno", "referência")
_CACHE_PRIVADO = {"Cache-Control": "private, max-age=86400", "X-Content-Type-Options": "nosniff"}


# ---------------------------------------------------------------- miniaturas


def _pasta_miniaturas() -> Path:
    pasta = get_settings().data_dir / "miniaturas"
    pasta.mkdir(parents=True, exist_ok=True)
    return pasta


def escolher_quadro(session: Session, job: Job) -> tuple[str, Artifact | None]:
    """De onde sai a miniatura do trabalho, nesta ordem.

    "video": o vídeo entregue (o mais acabado); "imagem": a última imagem pronta (quadro-chave
    aprovado vale mais); "origem": o vídeo de origem (ainda não há resultado); "nome": nada.
    """
    outputs = engine.summarize(session, job.id).outputs
    entregue = delivered_key(outputs)
    if entregue:
        artefato = session.get(Artifact, outputs[entregue])
        if artefato is not None:
            return "video", artefato
    aprovadas: list[str] = []
    prontas: list[str] = []
    for task in job.tasks:
        boa = task.last_good_attempt
        if boa is None:
            continue
        for aid in boa.outputs.values():
            artefato = session.get(Artifact, aid) if isinstance(aid, str) else None
            if artefato is not None and artefato.kind == "imagem":
                (aprovadas if task.gate and task.approved else prontas).append(aid)
    escolhida = (aprovadas or prontas or [None])[-1]
    if escolhida:
        return "imagem", session.get(Artifact, escolhida)
    if job.source is not None and job.source.artifact is not None:
        return "origem", job.source.artifact
    # Vídeo de loja sem vídeo de origem (material só da oferta) e ainda sem resultado: o
    # primeiro material real do produto (rótulo "origem": não é resultado).
    for task in job.tasks:
        for item in (task.inputs or {}).get("materiais") or []:
            aid = item.get("artifact") if isinstance(item, dict) else None
            artefato = session.get(Artifact, aid) if aid else None
            if artefato is not None and artefato.kind in ("video", "imagem"):
                return "origem", artefato
    return "nome", None


def gerar_miniatura(artefato: Artifact) -> Path:
    """JPEG de LARGURA px a partir de um vídeo (um quadro perto do começo) ou de uma imagem."""
    destino = _pasta_miniaturas() / f"{artefato.id}_{LARGURA}.jpg"
    if destino.is_file():
        return destino
    origem = artifacts.local_path(artefato)
    if not origem.is_file():
        raise FileNotFoundError(origem)
    temporario = destino.with_suffix(".tmp.jpg")
    filtro = f"scale={LARGURA}:-2"
    if artefato.kind == "video":
        duracao = float((artefato.meta or {}).get("duration") or 0) or ffmpeg.probe(origem).duration
        instante = min(1.0, max(duracao * 0.25, 0.0))
        ffmpeg._ffmpeg(
            "-ss", f"{instante:.3f}", "-i", str(origem), "-frames:v", "1",
            "-vf", filtro, "-q:v", "4", str(temporario),
        )  # fmt: skip
    else:
        ffmpeg._ffmpeg(
            "-i", str(origem), "-frames:v", "1", "-vf", filtro, "-q:v", "4", str(temporario)
        )  # fmt: skip
    temporario.replace(destino)
    return destino


def _cartao_com_nome(nome: str) -> Response:
    """Último caso: fundo neutro com o nome (SVG, 9:16)."""
    texto = html.escape(nome[:60] or "Trabalho")
    svg = (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 360 640" width="360" height="640">'
        '<rect width="360" height="640" fill="#181c26"/>'
        f'<text x="180" y="320" fill="#a3abbd" font-family="Segoe UI, sans-serif" font-size="22" '
        f'text-anchor="middle">{texto}</text></svg>'
    )
    return Response(svg, media_type="image/svg+xml", headers=_CACHE_PRIVADO)


def _job(session: Session, job_id: str) -> Job:
    job = session.get(Job, job_id)
    if job is None:
        raise HTTPException(404, f"trabalho {job_id} não existe")
    return job


@router.get("/trabalhos/{job_id}/miniatura")
def miniatura(job_id: str) -> Response:
    with session_scope() as session:
        job = _job(session, job_id)
        tipo, artefato = escolher_quadro(session, job)
        nome = job.source.title if job.source else job.recipe
        if artefato is not None:
            session.expunge(artefato)
    if artefato is None:
        return _cartao_com_nome(nome)
    try:
        caminho = gerar_miniatura(artefato)
    except (FileNotFoundError, ffmpeg.FfmpegError):
        return _cartao_com_nome(nome)
    cabecalhos = _CACHE_PRIVADO | {"X-Miniatura": tipo}
    return FileResponse(caminho, media_type="image/jpeg", headers=cabecalhos)


@router.get("/miniaturas")
def miniaturas(trabalhos: str = Query("", description="ids separados por vírgula")) -> dict:
    """De onde vem a miniatura de cada trabalho (sem gerar nada): o painel rotula
    "quadro do vídeo de origem" para não parecer resultado."""
    ids = [i for i in trabalhos.split(",") if i][:100]
    resposta: dict[str, Any] = {}
    with session_scope() as session:
        for job_id in ids:
            job = session.get(Job, job_id)
            if job is None:
                continue
            tipo, _ = escolher_quadro(session, job)
            resposta[job_id] = {"url": f"/api/trabalhos/{job_id}/miniatura", "origem": tipo}
    return resposta


# ---------------------------------------------------------------- prévias dos formatos


def pasta_previas() -> Path:
    return get_settings().data_dir / "previas_formatos"


def ler_mapa() -> dict[str, dict[str, Any]]:
    """`mapa.json`: {"formato_id": {"arquivo", "poster"?, "etiqueta", "legenda"?}}. Entrada com
    arquivo ausente ou etiqueta fora da lista é ignorada (nunca uma prévia sem rótulo)."""
    mapa = pasta_previas() / "mapa.json"
    if not mapa.is_file():
        return {}
    try:
        dados = json.loads(mapa.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}
    saida: dict[str, dict[str, Any]] = {}
    for formato, item in (dados.get("formatos") or {}).items():
        if not isinstance(item, dict):
            continue
        arquivo = str(item.get("arquivo") or "")
        etiqueta = str(item.get("etiqueta") or "")
        if etiqueta not in ETIQUETAS or not _arquivo_valido(arquivo):
            continue
        poster = str(item.get("poster") or "")
        saida[formato] = {
            "url": f"/api/previas-formatos/arquivo/{arquivo}",
            "tipo": "video" if arquivo.lower().endswith((".mp4", ".webm")) else "imagem",
            "poster": (
                f"/api/previas-formatos/arquivo/{poster}" if _arquivo_valido(poster) else None
            ),
            "etiqueta": etiqueta,
            "legenda": str(item.get("legenda") or ""),
        }
    return saida


def _arquivo_valido(nome: str) -> bool:
    return bool(nome) and bool(_NOME_SEGURO.match(nome)) and (pasta_previas() / nome).is_file()


@router.get("/previas-formatos")
def previas_formatos() -> dict[str, Any]:
    return ler_mapa()


@router.get("/previas-formatos/arquivo/{nome}")
def arquivo_de_previa(nome: str) -> FileResponse:
    if not _NOME_SEGURO.match(nome) or nome == "mapa.json":
        raise HTTPException(404, "prévia não existe")
    caminho = pasta_previas() / nome
    if not caminho.is_file():
        raise HTTPException(404, "prévia não existe")
    return FileResponse(caminho, headers=_CACHE_PRIVADO)


# ---------------------------------------------------------------- personagens


@router.get("/personagens")
def listar_personagens() -> list[dict[str, Any]]:
    """Todos os personagens da instalação (a Biblioteca), com o projeto de cada um."""
    from fabrica.api import _character  # import tardio: a API importa este módulo

    with session_scope() as session:
        query = (
            select(Character)
            .options(selectinload(Character.assets), selectinload(Character.project))
            .order_by(Character.created_at.desc())
        )
        saida = []
        for character in session.scalars(query).all():
            projeto: Project = character.project
            dados = _character(character)
            dados["projeto_slug"] = projeto.slug
            dados["projeto_nome"] = projeto.name
            saida.append(dados)
        return saida


__all__ = ["router", "escolher_quadro", "gerar_miniatura", "ler_mapa"]
