"""Ofertas do projeto (SPEC-020): o que se vende, com o material real do produto.

Regras que este arquivo garante:
1. Material real (foto ou vídeo) entra no depósito com a origem registrada: `proprio`,
   `fornecedor` ou `terceiros`. Material de terceiros fica marcado como referência na
   procedência: o motor nunca o manda para serviço de fora.
2. Oferta usada por campanha não é apagada, só arquivada.
3. A fotografia da oferta (`snapshot`) é o que os trabalhos recebem em `params.oferta`.
"""

from __future__ import annotations

from datetime import datetime
from pathlib import Path
from typing import Any

from sqlalchemy import JSON, Boolean, Float, ForeignKey, String, Text, select
from sqlalchemy.orm import Mapped, Session, mapped_column

from fabrica import artifacts, procedencia
from fabrica.db import Base, Evidence, Project, new_id, now
from fabrica.services import ServiceError

TIPOS = ("produto_fisico", "roupa", "infoproduto")
ORIGENS = ("proprio", "fornecedor", "terceiros")
TIPOS_MATERIAL = ("foto", "video")
LIMITE_MATERIAIS = 40
_TEXTO_MAX = 2000


class Oferta(Base):
    __tablename__ = "ofertas"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=lambda: new_id("ofr"))
    project_id: Mapped[str] = mapped_column(ForeignKey("projects.id"), index=True)
    nome: Mapped[str] = mapped_column(String)
    tipo: Mapped[str] = mapped_column(String)
    preco_brl: Mapped[float | None] = mapped_column(Float, nullable=True)
    # rede -> url; a chave "padrao" vale para rede sem link próprio.
    links: Mapped[dict[str, Any]] = mapped_column(default=dict)
    chamada_final: Mapped[str] = mapped_column(Text, default="")
    pode_dizer: Mapped[list[str]] = mapped_column(default=list)
    nao_pode_dizer: Mapped[list[str]] = mapped_column(default=list)
    musica: Mapped[dict[str, Any]] = mapped_column(default=dict)  # rede -> texto
    observacao: Mapped[str] = mapped_column(Text, default="")
    arquivada: Mapped[bool] = mapped_column(Boolean, default=False)
    criado_em: Mapped[datetime] = mapped_column(default=now)
    atualizado_em: Mapped[datetime] = mapped_column(default=now)


class OfertaMaterial(Base):
    __tablename__ = "oferta_materiais"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=lambda: new_id("omt"))
    oferta_id: Mapped[str] = mapped_column(ForeignKey("ofertas.id"), index=True)
    artifact_id: Mapped[str] = mapped_column(ForeignKey("artifacts.id"))
    tipo: Mapped[str] = mapped_column(String)  # foto | video
    origem: Mapped[str] = mapped_column(String)  # proprio | fornecedor | terceiros
    nome: Mapped[str] = mapped_column(String, default="")
    prova_origem: Mapped[str] = mapped_column(Text, default="")
    meta: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    criado_em: Mapped[datetime] = mapped_column(default=now)


# ---------------------------------------------------------------- conferência


def _texto(valor: Any, campo: str, maximo: int = _TEXTO_MAX) -> str:
    if valor is None:
        return ""
    if not isinstance(valor, str):
        raise ServiceError(f"{campo}: use um texto")
    return valor.strip()[:maximo]


def _lista(valor: Any, campo: str) -> list[str]:
    if valor is None:
        return []
    if isinstance(valor, str):
        valor = [linha for linha in valor.splitlines()]
    if not isinstance(valor, list) or not all(isinstance(v, str) for v in valor):
        raise ServiceError(f"{campo}: mande uma lista de frases")
    return [v.strip()[:300] for v in valor if v.strip()][:50]


def _mapa(valor: Any, campo: str, *, url: bool = False) -> dict[str, str]:
    if valor is None:
        return {}
    if not isinstance(valor, dict) or not all(
        isinstance(k, str) and isinstance(v, str) for k, v in valor.items()
    ):
        raise ServiceError(f"{campo}: mande {{rede: texto}}")
    limpo = {k.strip().lower(): v.strip() for k, v in valor.items() if k.strip() and v.strip()}
    if url:
        for rede, link in limpo.items():
            if not link.lower().startswith(("http://", "https://")):
                raise ServiceError(
                    f"link de {rede}: comece com https:// (copie o link inteiro do painel de "
                    "afiliado)"
                )
    return limpo


def _preco(valor: Any) -> float | None:
    if valor is None or valor == "":
        return None
    if isinstance(valor, bool) or not isinstance(valor, int | float):
        raise ServiceError("preço: use um número em reais, por exemplo 49.90")
    if valor < 0:
        raise ServiceError("preço: não pode ser negativo")
    return float(valor)


def _aplicar(oferta: Oferta, dados: dict[str, Any]) -> None:
    if "nome" in dados:
        nome = _texto(dados["nome"], "nome", 160)
        if len(nome) < 2:
            raise ServiceError("dê um nome à oferta (pelo menos 2 letras)")
        oferta.nome = nome
    if "tipo" in dados:
        tipo = str(dados["tipo"] or "").strip().lower()
        if tipo not in TIPOS:
            raise ServiceError(f"tipo de oferta inválido '{tipo}' (use: {', '.join(TIPOS)})")
        oferta.tipo = tipo
    if "preco_brl" in dados:
        oferta.preco_brl = _preco(dados["preco_brl"])
    if "links" in dados:
        oferta.links = _mapa(dados["links"], "links", url=True)
    if "chamada_final" in dados:
        oferta.chamada_final = _texto(dados["chamada_final"], "chamada final", 500)
    if "pode_dizer" in dados:
        oferta.pode_dizer = _lista(dados["pode_dizer"], "o que pode ser dito")
    if "nao_pode_dizer" in dados:
        oferta.nao_pode_dizer = _lista(dados["nao_pode_dizer"], "o que não pode ser dito")
    if "musica" in dados:
        oferta.musica = _mapa(dados["musica"], "música por rede")
    if "observacao" in dados:
        oferta.observacao = _texto(dados["observacao"], "observação")
    if "arquivada" in dados:
        if not isinstance(dados["arquivada"], bool):
            raise ServiceError("arquivada: use sim ou não")
        oferta.arquivada = dados["arquivada"]


CAMPOS = ("nome", "tipo", "preco_brl", "links", "chamada_final", "pode_dizer",
          "nao_pode_dizer", "musica", "observacao", "arquivada")  # fmt: skip


# ---------------------------------------------------------------- operações


def criar(session: Session, project: Project, dados: dict[str, Any]) -> Oferta:
    for obrigatorio in ("nome", "tipo"):
        if not dados.get(obrigatorio):
            raise ServiceError(f"falta o campo '{obrigatorio}' da oferta")
    oferta = Oferta(project_id=project.id, nome="", tipo="")
    _aplicar(oferta, {k: v for k, v in dados.items() if k in CAMPOS})
    session.add(oferta)
    session.flush()
    return oferta


def obter(session: Session, oferta_id: str) -> Oferta:
    oferta = session.get(Oferta, oferta_id)
    if oferta is None:
        raise ServiceError(f"oferta '{oferta_id}' não existe")
    return oferta


def listar(session: Session, project: Project, *, arquivadas: bool = False) -> list[Oferta]:
    query = select(Oferta).where(Oferta.project_id == project.id)
    if not arquivadas:
        query = query.where(Oferta.arquivada.is_(False))
    return list(session.scalars(query.order_by(Oferta.criado_em)))


def atualizar(session: Session, oferta_id: str, dados: dict[str, Any]) -> Oferta:
    oferta = obter(session, oferta_id)
    desconhecidos = sorted(set(dados) - set(CAMPOS))
    if desconhecidos:
        raise ServiceError(f"campos que a oferta não tem: {', '.join(desconhecidos)}")
    _aplicar(oferta, dados)
    oferta.atualizado_em = now()
    session.flush()
    return oferta


def remover(session: Session, oferta_id: str) -> bool:
    """Apaga a oferta; se alguma campanha a usa, só arquiva. Devolve True se arquivou."""
    from fabrica.campanhas import Campanha

    oferta = obter(session, oferta_id)
    em_uso = session.scalar(select(Campanha.id).where(Campanha.oferta_id == oferta.id).limit(1))
    if em_uso:
        oferta.arquivada = True
        oferta.atualizado_em = now()
        return True
    for material in materiais(session, oferta.id):
        session.delete(material)
    session.delete(oferta)
    return False


def materiais(session: Session, oferta_id: str) -> list[OfertaMaterial]:
    return list(
        session.scalars(
            select(OfertaMaterial)
            .where(OfertaMaterial.oferta_id == oferta_id)
            .order_by(OfertaMaterial.criado_em)
        )
    )


def adicionar_material(
    session: Session,
    oferta_id: str,
    path: Path,
    *,
    origem: str,
    nome: str = "",
    prova_origem: str = "",
) -> OfertaMaterial:
    oferta = obter(session, oferta_id)
    origem = (origem or "").strip().lower()
    if origem not in ORIGENS:
        raise ServiceError(
            f"origem do material inválida '{origem}' (use: proprio = você filmou ou fotografou; "
            "fornecedor = o vendedor mandou ou autorizou; terceiros = de outra pessoa)"
        )
    if len(materiais(session, oferta.id)) >= LIMITE_MATERIAIS:
        raise ServiceError(
            f"a oferta já tem {LIMITE_MATERIAIS} arquivos, o máximo. Apague os que não usa."
        )
    kind = artifacts.kind_of(Path(path))
    tipo = {"imagem": "foto", "video": "video"}.get(kind)
    if tipo is None:
        raise ServiceError("o material precisa ser foto ou vídeo")
    artifact = artifacts.put_file(session, Path(path), meta={"oferta": oferta.id})
    terceiros = origem == "terceiros"
    # Terceiros = referência: o motor recusa mandar para serviço de fora (procedencia).
    procedencia.registrar(session, artifact, projeto=oferta.project_id, de="oferta",
                          referencia=terceiros, evidencia=Evidence.EXTERNAL,
                          origem_material=origem)  # fmt: skip
    material = OfertaMaterial(
        oferta_id=oferta.id,
        artifact_id=artifact.id,
        tipo=tipo,
        origem=origem,
        nome=(nome or "").strip()[:120] or Path(path).stem[:120],
        prova_origem=_texto(prova_origem, "prova de origem", 500),
    )
    session.add(material)
    oferta.atualizado_em = now()
    session.flush()
    return material


def remover_material(session: Session, oferta_id: str, material_id: str) -> None:
    material = session.get(OfertaMaterial, material_id)
    if material is None or material.oferta_id != oferta_id:
        raise ServiceError(f"material '{material_id}' não existe nesta oferta")
    session.delete(material)


def avisos(session: Session, oferta: Oferta) -> list[str]:
    lista = materiais(session, oferta.id)
    saida = []
    if not lista:
        saida.append("sem material real: envie fotos e vídeos do produto (os formatos de loja "
                      "partem da imagem real e nunca redesenham o produto)")  # fmt: skip
    elif not any(m.tipo == "video" for m in lista):
        saida.append("sem vídeo do produto: a loja pede pelo menos 3 segundos de imagem em "
                     "movimento")  # fmt: skip
    if any(m.origem == "terceiros" for m in lista):
        saida.append("há material de terceiros: use só como apoio (conteúdo não original é "
                     "punido pelas lojas) e ele nunca vai para serviço de fora")  # fmt: skip
    if oferta.tipo != "infoproduto" and not oferta.links:
        saida.append("sem link de afiliado: a pasta pronta sai sem link")
    return saida


def link_para(oferta: Oferta | dict[str, Any], rede: str) -> str:
    links = oferta["links"] if isinstance(oferta, dict) else oferta.links
    links = links or {}
    return links.get(rede) or links.get("padrao") or ""


def snapshot(session: Session, oferta_id: str, project_id: str) -> dict[str, Any]:
    """O que o trabalho recebe em `params.oferta` (só o servidor preenche)."""
    oferta = obter(session, oferta_id)
    if oferta.project_id != project_id:
        raise ServiceError("a oferta é de outro projeto")
    if oferta.arquivada:
        raise ServiceError(f"a oferta '{oferta.nome}' está arquivada: desarquive antes de usar")
    return snapshot_livre(session, oferta_id)


def snapshot_livre(session: Session, oferta_id: str) -> dict[str, Any]:
    """A mesma fotografia, sem conferir projeto nem arquivamento (para leitura)."""
    oferta = obter(session, oferta_id)
    return {
        "id": oferta.id,
        "nome": oferta.nome,
        "tipo": oferta.tipo,
        "preco_brl": oferta.preco_brl,
        "links": dict(oferta.links or {}),
        "chamada_final": oferta.chamada_final,
        "pode_dizer": list(oferta.pode_dizer or []),
        "nao_pode_dizer": list(oferta.nao_pode_dizer or []),
        "musica": dict(oferta.musica or {}),
        "material": [
            {"artifact": m.artifact_id, "tipo": m.tipo, "origem": m.origem, "nome": m.nome}
            for m in materiais(session, oferta.id)
        ],
    }
