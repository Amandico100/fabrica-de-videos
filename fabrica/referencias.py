"""Biblioteca de referências do projeto: roupas, cenários e objetos para o vídeo novo.

Cada referência é uma imagem guardada no depósito com um tipo (o "papel" que ela cumpre no
pedido ao modelo de imagem) e um nome. `agrupar_por_papel` entrega as imagens prontas para
uma receita passar ao quadro-chave ou à edição como entradas `roupa`, `cenario`, `objeto`...
"""

from __future__ import annotations

from pathlib import Path

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from fabrica import artifacts
from fabrica.db import Project, Referencia
from fabrica.services import ServiceError

TIPOS = ("roupa", "cenario", "objeto", "produto", "outro")
LIMITE_POR_PROJETO = 30  # como o Genjutsu do Higgsfield


def _conferir_tipo(tipo: str) -> str:
    tipo = (tipo or "").strip().lower()
    if tipo not in TIPOS:
        raise ServiceError(f"tipo de referência inválido '{tipo}' (use: {', '.join(TIPOS)})")
    return tipo


def listar(session: Session, project: Project) -> list[Referencia]:
    return list(
        session.scalars(
            select(Referencia)
            .where(Referencia.project_id == project.id)
            .order_by(Referencia.tipo, Referencia.criado_em)
        )
    )


def adicionar(
    session: Session, project: Project, tipo: str, path: Path, nome: str = ""
) -> Referencia:
    tipo = _conferir_tipo(tipo)
    total = session.scalar(
        select(func.count()).select_from(Referencia).where(Referencia.project_id == project.id)
    )
    if (total or 0) >= LIMITE_POR_PROJETO:
        raise ServiceError(
            f"o projeto já tem {LIMITE_POR_PROJETO} referências, o máximo. Apague as que não "
            "usa mais antes de enviar outra."
        )
    artifact = artifacts.put_file(session, Path(path), meta={"referencia_projeto": project.id})
    from fabrica import procedencia

    procedencia.registrar_envio(session, artifact, project.id, de="biblioteca")
    ref = Referencia(
        project_id=project.id,
        tipo=tipo,
        nome=(nome or "").strip()[:120] or Path(path).stem[:120],
        artifact_id=artifact.id,
    )
    session.add(ref)
    session.flush()
    return ref


def obter(session: Session, ref_id: str) -> Referencia:
    ref = session.get(Referencia, ref_id)
    if ref is None:
        raise ServiceError(f"referência '{ref_id}' não existe")
    return ref


def renomear(session: Session, ref_id: str, nome: str) -> Referencia:
    nome = (nome or "").strip()
    if not nome:
        raise ServiceError("o nome da referência não pode ficar vazio")
    ref = obter(session, ref_id)
    ref.nome = nome[:120]
    return ref


def remover(session: Session, ref_id: str) -> None:
    """Apaga a referência da biblioteca. O arquivo fica no depósito (pode estar em uso)."""
    session.delete(obter(session, ref_id))


def agrupar_por_papel(
    session: Session, ref_ids: list[str], project_id: str | None = None
) -> dict[str, list[dict[str, str]]]:
    """Ids de referência → {papel: [{"artifact": id, "path": caminho, "nome": ...}]}.

    O formato `{"artifact": id}` é o mesmo que as receitas usam como entrada de tarefa.
    Com `project_id`, recusa referência de outro projeto.
    """
    grupos: dict[str, list[dict[str, str]]] = {}
    for ref_id in ref_ids:
        ref = obter(session, ref_id)
        if project_id and ref.project_id != project_id:
            raise ServiceError(f"a referência '{ref.nome}' é de outro projeto")
        grupos.setdefault(ref.tipo, []).append(
            {
                "artifact": ref.artifact_id,
                "path": str(artifacts.local_path(ref.artifact)),
                "nome": ref.nome,
            }
        )
    return grupos
