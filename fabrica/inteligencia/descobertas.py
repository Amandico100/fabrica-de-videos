"""Listar descobertas e marcar o que o dono quer (ou não quer).

"Quero modelar este":
- VÍDEO → entra na Mineração do projeto como vídeo minerado (o mecanismo da SPEC-010); com
  `baixar=True` a fábrica já baixa o vídeo como fonte "referência" (só estudo, fora do git).
- PRODUTO → vira uma oferta em rascunho no projeto (nome, link, preço quando é em real).
- BUSCA em alta → fica marcada no projeto (não há vídeo nem produto para trazer).
"Não interessa" tira a descoberta do ranking (dá para desfazer).
"""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from sqlalchemy import select

from fabrica import coleta, services
from fabrica.db import now, session_scope
from fabrica.inteligencia.modelos import ESTADOS, TIPOS, Descoberta, FotoDiaria
from fabrica.inteligencia.nichos import sem_acento


class DescobertaError(services.ServiceError):
    """Falha esperada, em português e dizendo o que fazer."""


def _iso(x: datetime | None) -> str | None:
    if x is None:
        return None
    return (x if x.tzinfo else x.replace(tzinfo=UTC)).isoformat()


def descoberta_dict(d: Descoberta, foto: FotoDiaria | None) -> dict[str, Any]:
    numeros = None
    if foto is not None:
        numeros = {
            "dia": foto.dia, "posicao": foto.posicao, "visualizacoes": foto.visualizacoes,
            "curtidas": foto.curtidas, "comentarios": foto.comentarios,
            "compartilhamentos": foto.compartilhamentos, "dias_no_ar": foto.dias_no_ar,
            "vendas_estimadas": foto.vendas_estimadas, "avaliacoes": foto.avaliacoes,
            "nota": foto.nota, "preco": foto.preco, "moeda": foto.moeda, "valor": foto.valor,
            "valor_rotulo": foto.valor_rotulo, "evidencia": foto.evidencia,
        }  # fmt: skip
    return {
        "id": d.id, "tipo": d.tipo, "fonte": d.fonte, "pais": d.pais, "nicho": d.nicho,
        "categoria": d.categoria, "titulo": d.titulo, "autor": d.autor, "link": d.link,
        "miniatura_url": d.miniatura_url,
        "miniatura": f"/api/inteligencia/miniaturas/{d.id}" if d.miniatura_arquivo else None,
        "publicado_em": _iso(d.publicado_em), "primeira_vez_em": _iso(d.primeira_vez_em),
        "ultima_vez_em": _iso(d.ultima_vez_em), "estado": d.estado,
        "projeto_id": d.projeto_id, "ligado_a": d.ligado_a, "numeros": numeros,
    }  # fmt: skip


def listar(*, tipo: str | None = None, pais: str | None = None, nicho: str | None = None,
           dia: str | None = None, estado: str | None = None, fonte: str | None = None,
           limite: int = 100) -> list[dict[str, Any]]:  # fmt: skip
    if tipo and tipo not in TIPOS:
        raise DescobertaError(f"tipo inválido '{tipo}' (use: {', '.join(TIPOS)})")
    if estado and estado not in ESTADOS:
        raise DescobertaError(f"estado inválido '{estado}' (use: {', '.join(ESTADOS)})")
    with session_scope() as session:
        q = select(Descoberta)
        if tipo:
            q = q.where(Descoberta.tipo == tipo)
        if pais:
            q = q.where(Descoberta.pais == pais.upper())
        if estado:
            q = q.where(Descoberta.estado == estado)
        if fonte:
            q = q.where(Descoberta.fonte == fonte)
        lista = session.scalars(q.order_by(Descoberta.ultima_vez_em.desc())).all()
        if nicho:
            alvo = sem_acento(nicho)
            lista = [d for d in lista if sem_acento(d.nicho) == alvo]
        linhas = []
        for d in lista:
            fq = select(FotoDiaria).where(FotoDiaria.descoberta_id == d.id)
            if dia:
                fq = fq.where(FotoDiaria.dia == dia)
            foto = session.scalar(fq.order_by(FotoDiaria.dia.desc()).limit(1))
            if dia and foto is None:
                continue
            linhas.append(descoberta_dict(d, foto))
            if len(linhas) >= limite:
                break
        return linhas


def _obter(session, descoberta_id: str) -> Descoberta:
    d = session.get(Descoberta, descoberta_id)
    if d is None:
        raise DescobertaError(
            f"descoberta {descoberta_id} não existe. Veja a lista em `fabrica inteligencia "
            "ranking` ou na aba Inteligência."
        )
    return d


def descartar(descoberta_id: str, *, desfazer: bool = False) -> dict[str, Any]:
    with session_scope() as session:
        d = _obter(session, descoberta_id)
        d.estado = "nova" if desfazer else "nao_interessa"
        d.marcado_em = now()
        return descoberta_dict(d, None)


def quero_modelar(descoberta_id: str, projeto: str, *, baixar: bool = False) -> dict[str, Any]:
    with session_scope() as session:
        d = _obter(session, descoberta_id)
        project = services.get_project(session, projeto)
        project_id, tipo = project.id, d.tipo
        ligado: dict[str, Any] = dict(d.ligado_a or {})
        if tipo == "video":
            plataforma = (d.meta or {}).get("plataforma") or coleta.plataforma_de(d.link)
            id_externo = d.id_externo.split(":", 1)[-1]
            foto = session.scalar(
                select(FotoDiaria).where(FotoDiaria.descoberta_id == d.id)
                .order_by(FotoDiaria.dia.desc()).limit(1)
            )  # fmt: skip
            video = {
                "id_externo": id_externo, "endereco": d.link, "titulo": d.titulo,
                "autor": d.autor, "duracao": (d.meta or {}).get("duracao"),
                "publicado_em": _iso(d.publicado_em),
                "visualizacoes": foto.visualizacoes if foto else None,
                "curtidas": foto.curtidas if foto else None,
                "comentarios": foto.comentarios if foto else None,
            }  # fmt: skip
            registro = coleta._gravar_video(session, project_id, None, plataforma, video, now())
            if registro is None:
                raise DescobertaError("este vídeo não tem identificador; não dá para trazer")
            session.flush()
            ligado["video_minerado"] = registro.id
        elif tipo == "produto":
            from fabrica import ofertas

            preco = None
            if d.pais == "BR":
                foto = session.scalar(
                    select(FotoDiaria).where(FotoDiaria.descoberta_id == d.id)
                    .order_by(FotoDiaria.dia.desc()).limit(1)
                )  # fmt: skip
                preco = foto.preco if foto else None
            oferta = ofertas.criar(session, project, {
                "nome": d.titulo[:160] or d.id_externo, "tipo": "produto_fisico",
                "links": {"padrao": d.link} if d.link.startswith("https://") else {},
                "preco_brl": preco,
                "observacao": f"Descoberto pela inteligência de mercado ({d.fonte}, {d.pais}, "
                f"{d.categoria}). Rascunho: confira o link de afiliado e o preço.",
            })  # fmt: skip
            ligado["oferta"] = oferta.id
        d.estado = "quero_modelar"
        d.projeto_id = project_id
        d.marcado_em = now()
        d.ligado_a = ligado
        resposta = descoberta_dict(d, None)
    if baixar and tipo == "video":
        baixado = coleta.baixar(project_id, ligado["video_minerado"])
        with session_scope() as session:
            d = _obter(session, descoberta_id)
            d.ligado_a = {**(d.ligado_a or {}), "fonte": baixado.fonte_id}
            resposta = descoberta_dict(d, None)
    return resposta
