"""Campanhas e lotes (SPEC-020): o "em massa" da máquina.

Campanha = oferta × formato × contas. Lote = N vídeos pedidos de uma vez a partir de uma
campanha; cada item vira UM trabalho comum do motor, criado pelo mesmo caminho de
`POST /api/trabalhos` (padrões, portões, teto da instalação e teto por vídeo valem igual).

Regras que este arquivo garante:
1. Lote nasce em rascunho, com estimativa; os trabalhos só nascem na confirmação.
2. Formato sem receita registrada não gera lote (erro claro, nada criado).
3. Qualidade: lote > campanha > padrão do projeto > "padrao".
4. Pasta pronta: só vídeo pronto; simulado fica de fora (ou sai marcado "NÃO POSTAR") e nunca
   entra na agenda; vídeo feito com material de terceiros nunca entra.
5. Cada item do lote sai diferente: semente própria e, nas receitas que têm variação da copy,
   a variação gira (1, 2, 3, 1...).
6. Selo de IA: ligado quando o vídeo tem etapa feita por IA (voz gerada conta) e na dúvida.
"""

from __future__ import annotations

import csv
import logging
import os
import shutil
import threading
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from sqlalchemy import JSON, ForeignKey, Integer, String, Text, select
from sqlalchemy.orm import Mapped, Session, mapped_column

from fabrica import artifacts, engine, formatos, gastos, ofertas, padroes, procedencia
from fabrica.config import get_settings
from fabrica.contas import Conta
from fabrica.db import Artifact, Base, Evidence, Job, Project, Status, new_id, now
from fabrica.providers.base import Cap
from fabrica.recipes import delivered_keys
from fabrica.services import ServiceError

log = logging.getLogger("fabrica.campanhas")

ESTADOS_CAMPANHA = ("ativa", "arquivada")
MAX_LOTE = 50
# Parâmetros que só o servidor preenche no trabalho do lote.
_PARAMS_RESERVADOS = frozenset({"oferta", "oferta_id", "campanha_id", "lote_producao",
                                "lote_item", "lote", "versoes", "variacao_de"})  # fmt: skip


class EstadoInvalido(ServiceError):
    """A ação não vale no estado atual (409)."""


class Campanha(Base):
    __tablename__ = "campanhas"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=lambda: new_id("cmp"))
    project_id: Mapped[str] = mapped_column(ForeignKey("projects.id"), index=True)
    nome: Mapped[str] = mapped_column(String)
    oferta_id: Mapped[str] = mapped_column(ForeignKey("ofertas.id"), index=True)
    formato: Mapped[str] = mapped_column(String)
    contas: Mapped[list[str]] = mapped_column(default=list)
    qualidade: Mapped[str | None] = mapped_column(String, nullable=True)
    personagem_id: Mapped[str | None] = mapped_column(String, nullable=True)
    params: Mapped[dict[str, Any]] = mapped_column(default=dict)
    provedores: Mapped[dict[str, Any]] = mapped_column(default=dict)
    legenda: Mapped[str] = mapped_column(Text, default="")
    hashtags: Mapped[list[str]] = mapped_column(default=list)
    estado: Mapped[str] = mapped_column(String, default="ativa")
    criado_em: Mapped[datetime] = mapped_column(default=now)
    # Estratégia de venda própria da campanha (sobrepõe a do formato, campo a campo).
    estrategia: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)


class LoteProducao(Base):
    __tablename__ = "lotes_producao"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=lambda: new_id("lpr"))
    campanha_id: Mapped[str] = mapped_column(ForeignKey("campanhas.id"), index=True)
    project_id: Mapped[str] = mapped_column(ForeignKey("projects.id"), index=True)
    quantidade: Mapped[int] = mapped_column(Integer)
    qualidade: Mapped[str] = mapped_column(String)
    params: Mapped[dict[str, Any]] = mapped_column(default=dict)
    teto_por_video_usd: Mapped[float | None] = mapped_column(nullable=True)
    # rascunho | confirmado | pausado | cancelado
    estado: Mapped[str] = mapped_column(String, default="rascunho")
    estimativa: Mapped[dict[str, Any]] = mapped_column(default=dict)
    pasta: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    confirmado_em: Mapped[datetime | None] = mapped_column(nullable=True)
    criado_em: Mapped[datetime] = mapped_column(default=now)
    # Teto em dólar do lote inteiro (obrigatório para confirmar) e o histórico de mudanças.
    teto_usd: Mapped[float | None] = mapped_column(nullable=True)
    alteracoes_teto: Mapped[list[Any] | None] = mapped_column(JSON, nullable=True)


class ItemLote(Base):
    __tablename__ = "itens_lote"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=lambda: new_id("itl"))
    lote_id: Mapped[str] = mapped_column(ForeignKey("lotes_producao.id"), index=True)
    ordem: Mapped[int] = mapped_column(Integer)
    entrada: Mapped[dict[str, Any]] = mapped_column(default=dict)  # {fonte_id?, params?}
    job_id: Mapped[str | None] = mapped_column(ForeignKey("jobs.id"), nullable=True)


# ---------------------------------------------------------------- qualidade


def _conferir_qualidade(valor: Any) -> str | None:
    if valor in (None, ""):
        return None
    if valor not in padroes.NIVEIS_QUALIDADE:
        raise ServiceError(f"nível de qualidade '{valor}' inválido: use "
                           f"{', '.join(padroes.NIVEIS_QUALIDADE)}")  # fmt: skip
    return str(valor)


def qualidade_do_projeto(session: Session, project: Project) -> str:
    _, valores = padroes.vigentes(session, project)
    return valores.get("qualidade") or padroes.QUALIDADE_PADRAO


# ---------------------------------------------------------------- campanhas


def _params(valor: Any, campo: str = "params") -> dict[str, Any]:
    if valor is None:
        return {}
    if not isinstance(valor, dict):
        raise ServiceError(f"{campo}: mande {{nome: valor}}")
    reservados = sorted(set(valor) & _PARAMS_RESERVADOS)
    if reservados:
        raise ServiceError(f"{campo} não pode trazer {', '.join(reservados)}: a fábrica preenche "
                           "esses campos a partir da campanha e da oferta")  # fmt: skip
    return dict(valor)


def _conferir_contas(session: Session, project_id: str, ids: Any) -> list[str]:
    if ids is None:
        return []
    if ids == "todas":  # todas as contas do projeto que não estão paradas
        return [c.id for c in session.scalars(
            select(Conta).where(Conta.project_id == project_id).order_by(Conta.rede, Conta.arroba)
        ) if c.saude != "parada"]  # fmt: skip
    if not isinstance(ids, list) or not all(isinstance(i, str) for i in ids):
        raise ServiceError('contas: mande a lista de ids das contas do projeto, ou "todas"')
    limpos = list(dict.fromkeys(ids))
    for conta_id in limpos:
        conta = session.get(Conta, conta_id)
        if conta is None or conta.project_id != project_id:
            raise ServiceError(f"a conta '{conta_id}' não existe ou é de outro projeto")
    return limpos


def _aplicar(session: Session, campanha: Campanha, dados: dict[str, Any]) -> None:
    if "oferta_id" in dados:
        oferta = ofertas.obter(session, str(dados["oferta_id"] or ""))
        if oferta.project_id != campanha.project_id:
            raise ServiceError("a oferta é de outro projeto")
        campanha.oferta_id = oferta.id
    if "formato" in dados:
        try:
            campanha.formato = formatos.obter(str(dados["formato"] or "")).id
        except KeyError as exc:
            raise ServiceError(str(exc).strip("'\"")) from None
    if "contas" in dados:
        campanha.contas = _conferir_contas(session, campanha.project_id, dados["contas"])
    if "qualidade" in dados:
        campanha.qualidade = _conferir_qualidade(dados["qualidade"])
    if "personagem_id" in dados:
        from fabrica.db import Character

        pid = dados["personagem_id"] or None
        if pid:
            character = session.get(Character, pid)
            if character is None or character.project_id != campanha.project_id:
                raise ServiceError("o personagem não existe ou é de outro projeto")
        campanha.personagem_id = pid
    if "params" in dados:
        campanha.params = _params(dados["params"])
    if "provedores" in dados:
        prov = dados["provedores"] or {}
        if not isinstance(prov, dict) or not all(
            isinstance(k, str) and isinstance(v, str) for k, v in prov.items()
        ):
            raise ServiceError("provedores: mande {etapa: modelo}")
        campanha.provedores = dict(prov)
    if "legenda" in dados:
        campanha.legenda = str(dados["legenda"] or "").strip()[:2200]
    if "hashtags" in dados:
        tags = dados["hashtags"] or []
        if isinstance(tags, str):
            tags = tags.split()
        if not isinstance(tags, list) or not all(isinstance(t, str) for t in tags):
            raise ServiceError("hashtags: mande uma lista de palavras")
        campanha.hashtags = [t if t.startswith("#") else f"#{t}" for t in
                             (x.strip() for x in tags) if t][:30]  # fmt: skip
    if "estrategia" in dados:
        campanha.estrategia = _conferir_estrategia(dados["estrategia"])
    if "nome" in dados and dados["nome"]:
        campanha.nome = str(dados["nome"]).strip()[:160]
    if "estado" in dados:
        if dados["estado"] not in ESTADOS_CAMPANHA:
            raise ServiceError(f"estado da campanha: use {', '.join(ESTADOS_CAMPANHA)}")
        campanha.estado = dados["estado"]


CAMPOS_CAMPANHA = ("nome", "oferta_id", "formato", "contas", "qualidade", "personagem_id",
                   "params", "provedores", "legenda", "hashtags", "estado",
                   "estrategia")  # fmt: skip


def _conferir_estrategia(valor: Any) -> dict[str, Any] | None:
    """Estratégia própria da campanha: só campos que a estratégia do formato tem."""
    if valor in (None, {}):
        return None
    if not isinstance(valor, dict):
        raise ServiceError("estratégia: mande {campo: valor} com os campos que quer trocar")
    desconhecidos = sorted(set(valor) - set(formatos.CAMPOS_ESTRATEGIA))
    if desconhecidos:
        raise ServiceError(f"campos que a estratégia não tem: {', '.join(desconhecidos)} (use: "
                           f"{', '.join(formatos.CAMPOS_ESTRATEGIA)})")  # fmt: skip
    for chave in ("ganchos", "chamadas", "redes", "regras", "nichos", "tipos_oferta"):
        if chave in valor and not (isinstance(valor[chave], list)
                                   and all(isinstance(v, str) for v in valor[chave])):
            raise ServiceError(f"estratégia, {chave}: mande uma lista de frases")  # fmt: skip
    return dict(valor)


def estrategia_da_campanha(campanha: Campanha) -> dict[str, Any]:
    return formatos.estrategia_efetiva(campanha.formato, campanha.estrategia)


def criar_campanha(session: Session, project: Project, dados: dict[str, Any]) -> Campanha:
    for obrigatorio in ("oferta_id", "formato"):
        if not dados.get(obrigatorio):
            raise ServiceError(f"falta o campo '{obrigatorio}' da campanha")
    desconhecidos = sorted(set(dados) - set(CAMPOS_CAMPANHA))
    if desconhecidos:
        raise ServiceError(f"campos que a campanha não tem: {', '.join(desconhecidos)}")
    campanha = Campanha(project_id=project.id, nome="", oferta_id="", formato="")
    _aplicar(session, campanha, dados)
    if not campanha.nome:
        oferta = ofertas.obter(session, campanha.oferta_id)
        campanha.nome = f"{oferta.nome} × {formatos.obter(campanha.formato).nome}"[:160]
    session.add(campanha)
    session.flush()
    return campanha


def obter_campanha(session: Session, campanha_id: str) -> Campanha:
    campanha = session.get(Campanha, campanha_id)
    if campanha is None:
        raise ServiceError(f"campanha '{campanha_id}' não existe")
    return campanha


def listar_campanhas(session: Session, project: Project) -> list[Campanha]:
    return list(session.scalars(
        select(Campanha).where(Campanha.project_id == project.id).order_by(Campanha.criado_em)
    ))  # fmt: skip


def atualizar_campanha(session: Session, campanha_id: str, dados: dict[str, Any]) -> Campanha:
    campanha = obter_campanha(session, campanha_id)
    desconhecidos = sorted(set(dados) - set(CAMPOS_CAMPANHA))
    if desconhecidos:
        raise ServiceError(f"campos que a campanha não tem: {', '.join(desconhecidos)}")
    _aplicar(session, campanha, dados)
    session.flush()
    return campanha


def qualidade_da_campanha(session: Session, campanha: Campanha) -> str:
    if campanha.qualidade:
        return campanha.qualidade
    project = session.get(Project, campanha.project_id)
    assert project is not None
    return qualidade_do_projeto(session, project)


# ---------------------------------------------------------------- lotes


def _brl(valor: float) -> str:
    return f"{valor:.2f}".replace(".", ",")


def teto_sugerido_usd(maximo_brl: float) -> float:
    """O pior caso da estimativa em dólar, arredondado para cima ao centavo (mínimo 1 ¢)."""
    import math

    return max(0.01, math.ceil(maximo_brl / get_settings().usd_brl * 100) / 100)


def _conferir_teto(valor: Any) -> float:
    if isinstance(valor, bool) or not isinstance(valor, int | float) or valor <= 0:
        raise ServiceError("teto do lote: use um valor em dólares maior que zero, ex.: 2.50")
    instalacao = get_settings().spend_cap_usd
    if instalacao > 0 and valor > instalacao + 1e-9:
        raise ServiceError(
            f"o teto do lote (US$ {valor:.2f}) não pode passar do teto da instalação "
            f"(US$ {instalacao:.2f}, FABRICA_SPEND_CAP_USD no .env)"
        )
    return round(float(valor), 4)


def estimativa(formato: formatos.Formato, quantidade: int) -> dict[str, Any]:
    custo = formatos.custo(formato)
    minimo = round(formato.custo_min_brl * quantidade, 2)
    maximo = round(formato.custo_max_brl * quantidade, 2)
    return {
        "teto_sugerido_usd": teto_sugerido_usd(maximo),
        "min_brl": minimo,
        "max_brl": maximo,
        "marca": custo["marca"],
        "simbolo": custo["simbolo"],
        "por_video": custo,
        "texto": f"de R$ {_brl(minimo)} a R$ {_brl(maximo)} para {quantidade} vídeo(s) "
        f"{custo['simbolo']} (tabela do formato, por {formato.custo_por}; o real aparece em "
        "cada vídeo depois de rodar)",
    }


def criar_lote(
    session: Session,
    campanha: Campanha,
    *,
    quantidade: int | None = None,
    qualidade: str | None = None,
    params: dict[str, Any] | None = None,
    itens: list[dict[str, Any]] | None = None,
    teto_por_video_usd: float | None = None,
    teto_usd: float | None = None,
) -> LoteProducao:
    if campanha.estado != "ativa":
        raise EstadoInvalido("a campanha está arquivada: reative antes de pedir vídeos")
    formato = formatos.obter(campanha.formato)
    if formatos.receita_de(formato) is None:
        raise EstadoInvalido(
            f"o formato '{formato.nome}' ainda está em construção "
            f"({formatos.cartao(formato)['bloqueio']}): escolha um formato pronto"
        )
    entradas: list[dict[str, Any]] = []
    if itens:
        if not isinstance(itens, list) or not all(isinstance(i, dict) for i in itens):
            raise ServiceError("itens: mande uma lista de {fonte_id, params}")
        for n, item in enumerate(itens, start=1):
            extra = sorted(set(item) - {"fonte_id", "params"})
            if extra:
                raise ServiceError(f"item {n}: campos desconhecidos {', '.join(extra)}")
            entrada: dict[str, Any] = {}
            if item.get("fonte_id"):
                entrada["fonte_id"] = str(item["fonte_id"])
            if item.get("params"):
                entrada["params"] = _params(item["params"], f"params do item {n}")
            entradas.append(entrada)
        quantidade = len(entradas)
    if quantidade is None:
        quantidade = 1
    if isinstance(quantidade, bool) or not isinstance(quantidade, int) \
            or not 1 <= quantidade <= MAX_LOTE:  # fmt: skip
        raise ServiceError(f"quantidade: de 1 a {MAX_LOTE} vídeos por lote")
    if not entradas:
        entradas = [{} for _ in range(quantidade)]
    cartao = formatos.cartao(formato)
    if cartao["precisa_de_fonte"]:
        faltando = [n for n, e in enumerate(entradas, start=1) if not e.get("fonte_id")]
        if faltando:
            raise ServiceError(
                f"o formato '{formato.nome}' precisa de um vídeo de origem por vídeo: mande "
                f"itens com fonte_id (faltou no item {', '.join(map(str, faltando))})"
            )
    if formatos.receita_de(formato) == "achadinhos":
        for n, entrada in enumerate(entradas, start=1):
            _conferir_achadinhos(session, campanha, _params(params), entrada, n)
    if teto_por_video_usd is not None:
        if isinstance(teto_por_video_usd, bool) or not isinstance(teto_por_video_usd, int | float):
            raise ServiceError("teto por vídeo: use um número em dólares")
        if teto_por_video_usd <= 0:
            # Zero nunca vira "sem teto": quem quer sem teto por vídeo deixa o campo vazio.
            raise ServiceError("teto por vídeo: use um valor maior que zero, ex.: 0.50 (ou deixe "
                               "vazio para valer só o teto do lote)")  # fmt: skip
        teto_por_video_usd = float(teto_por_video_usd)
    lote = LoteProducao(
        campanha_id=campanha.id,
        project_id=campanha.project_id,
        quantidade=quantidade,
        qualidade=_conferir_qualidade(qualidade) or qualidade_da_campanha(session, campanha),
        params=_params(params),
        teto_por_video_usd=teto_por_video_usd,
        estado="rascunho",
        estimativa=estimativa(formato, quantidade),
        teto_usd=_conferir_teto(teto_usd) if teto_usd is not None else None,
    )
    session.add(lote)
    session.flush()
    for ordem, entrada in enumerate(entradas, start=1):
        session.add(ItemLote(lote_id=lote.id, ordem=ordem, entrada=entrada))
    session.flush()
    return lote


def _conferir_achadinhos(
    session: Session, campanha: Campanha, params_lote: dict[str, Any] | None,
    entrada: dict[str, Any], n: int,
) -> None:  # fmt: skip
    """Achadinhos é uma lista de produtos: sem as ofertas (ou a lista escrita) o vídeo não tem
    o que mostrar. Confere ANTES de criar o lote, com o que fazer em palavras simples (antes,
    o erro só aparecia ao confirmar, falando de um campo que o painel não mostra)."""
    from fabrica import copy_loja

    formato = formatos.obter(campanha.formato)
    juntos = (dict(formato.params_padrao) | dict(campanha.params or {}) | dict(params_lote or {})
              | dict(entrada.get("params") or {}))  # fmt: skip
    ids = juntos.get("ofertas_ids")
    if isinstance(ids, str):
        ids = [x.strip() for x in ids.replace("\n", ",").split(",") if x.strip()]
    if ids:
        if not isinstance(ids, list) or not all(isinstance(i, str) for i in ids):
            raise ServiceError("ofertas do achadinhos: mande a lista de ids das ofertas")
        for oferta_id in ids:
            oferta = session.get(ofertas.Oferta, oferta_id)
            if oferta is None or oferta.project_id != campanha.project_id:
                raise ServiceError(f"a oferta '{oferta_id}' é de outro projeto ou foi apagada: "
                                   "escolha de novo as ofertas do vídeo")  # fmt: skip
        quantos = len(dict.fromkeys(ids))
    else:
        quantos = len(copy_loja.linhas(juntos.get("produtos")))
    if not copy_loja.ITENS_MIN <= quantos <= copy_loja.ITENS_MAX:
        sufixo = f" (vídeo {n} do lote)" if n > 1 else ""
        raise ServiceError(
            f"achadinhos mostra de {copy_loja.ITENS_MIN} a {copy_loja.ITENS_MAX} produtos e "
            f"este pedido tem {quantos}{sufixo}: escolha as ofertas do vídeo (uma por produto, "
            "na ordem em que aparecem) em 'Produtos do vídeo' ao pedir os vídeos"
        )


def obter_lote(session: Session, lote_id: str) -> LoteProducao:
    lote = session.get(LoteProducao, lote_id)
    if lote is None:
        raise ServiceError(f"lote '{lote_id}' não existe")
    return lote


def itens(session: Session, lote: LoteProducao) -> list[ItemLote]:
    return list(session.scalars(
        select(ItemLote).where(ItemLote.lote_id == lote.id).order_by(ItemLote.ordem)
    ))  # fmt: skip


def listar_lotes(
    session: Session, *, project_id: str | None = None, campanha_id: str | None = None
) -> list[LoteProducao]:
    query = select(LoteProducao).order_by(LoteProducao.criado_em.desc())
    if project_id:
        query = query.where(LoteProducao.project_id == project_id)
    if campanha_id:
        query = query.where(LoteProducao.campanha_id == campanha_id)
    return list(session.scalars(query))


def pedido_do_item(
    session: Session, lote: LoteProducao, item: ItemLote
) -> dict[str, Any]:
    """O pedido de trabalho do item, no formato de `NovoTrabalho` (sem a oferta, que o
    servidor injeta depois de conferir o pedido)."""
    campanha = obter_campanha(session, lote.campanha_id)
    formato = formatos.obter(campanha.formato)
    receita = formatos.receita_de(formato)
    if receita is None:
        raise EstadoInvalido(f"o formato '{formato.nome}' ainda está em construção")
    params = (dict(formato.params_padrao) | dict(campanha.params or {}) | dict(lote.params or {})
              | dict((item.entrada or {}).get("params") or {}))  # fmt: skip
    params |= {
        "qualidade": lote.qualidade,
        "oferta_id": campanha.oferta_id,
        "campanha_id": campanha.id,
        "lote_producao": lote.id,
        "lote_item": item.ordem,
    }
    if lote.teto_por_video_usd is not None:
        params["teto_por_video_usd"] = lote.teto_por_video_usd
    _variar_item(params, (item.entrada or {}).get("params") or {}, item.ordem, receita)
    _preencher_da_oferta(session, params, campanha.oferta_id, recipes_campos(receita))
    pedido: dict[str, Any] = {
        "receita": receita,
        "params": params,
        "provedores": dict(campanha.provedores or {}),
        "personagem_id": campanha.personagem_id,
    }
    if (item.entrada or {}).get("variacao_de"):
        params["variacao_de"] = item.entrada["variacao_de"]
    fonte_id = (item.entrada or {}).get("fonte_id")
    if fonte_id:
        pedido["fonte_id"] = fonte_id
    else:
        project = session.get(Project, lote.project_id)
        assert project is not None
        pedido["projeto"] = project.slug
    return pedido


def _variar_item(params: dict[str, Any], do_item: dict[str, Any], ordem: int,
                 receita: str) -> None:  # fmt: skip
    """Cada item do lote sai diferente (achado E1): sem isso, N vídeos de produto sairiam
    iguais (mesma semente, mesma variação da copy, mesma ordem dos cortes).

    Semente: a do item, se ele trouxe; senão base + ordem × 1000. Variação da copy (só nas
    receitas que têm o campo): a do item, se ele trouxe; senão gira 1, 2, 3, 1... Com a copy
    do dono (uma variação só) ou várias variações no mesmo trabalho, a variação não gira.
    """
    if do_item.get("semente") in (None, ""):
        try:
            base = int(params.get("semente") or 0)
        except (TypeError, ValueError):
            base = 0
        params["semente"] = base + ordem * 1000
    if "variacao" in do_item or "variacao" not in recipes_campos(receita):
        return
    copy_do_dono = params.get("copy_pronta") or params.get("copy_editada")
    try:
        varias = int(params.get("variacoes") or 1) > 1
    except (TypeError, ValueError):
        varias = False
    if not copy_do_dono and not varias:
        params["variacao"] = ((ordem - 1) % MAX_VERSOES_POR_BASE) + 1


def recipes_campos(receita: str) -> set[str]:
    from fabrica.recipes import get_recipe

    return {c.nome for c in get_recipe(receita).campos}


def _preencher_da_oferta(
    session: Session, params: dict[str, Any], oferta_id: str, campos: set[str]
) -> None:
    """Receitas de loja pedem o produto em campos do formulário (produto, preço, benefícios,
    chamada final). Preenche com a oferta o que a receita usa e o pedido não trouxe."""
    oferta = ofertas.obter(session, oferta_id)
    valores = {
        "produto": oferta.nome,
        "preco": f"R$ {_brl(oferta.preco_brl)}" if oferta.preco_brl is not None else "",
        "beneficios": "\n".join(oferta.pode_dizer or []),
        "chamada_final": oferta.chamada_final,
    }
    for nome, valor in valores.items():
        if nome in campos and valor and params.get(nome) in (None, ""):
            params[nome] = valor


MAX_VERSOES_POR_BASE = 3  # plano 5.4: no máximo 3 do mesmo vídeo-base por conta


def novas_variacoes(
    session: Session, lote: LoteProducao, job_id: str, quantidade: Any
) -> list[ItemLote]:
    """Itens novos no lote, cada um uma variação do vídeo pronto `job_id` (mesma receita,
    `params.variacao` = número da variação). Os trabalhos nascem depois, pelo caminho normal."""
    if lote.estado != "confirmado":
        raise EstadoInvalido(f"só dá para pedir variações num lote confirmado (este está "
                             f"{lote.estado})")  # fmt: skip
    if isinstance(quantidade, bool) or not isinstance(quantidade, int) or quantidade < 1:
        raise ServiceError("variações: peça de 1 a 2 (o vídeo-base já conta como uma)")
    lista = itens(session, lote)
    base_item = next((i for i in lista if i.job_id == job_id), None)
    if base_item is None:
        raise ServiceError(f"o vídeo '{job_id}' não existe neste lote")
    if (base_item.entrada or {}).get("variacao_de"):
        raise ServiceError("este vídeo já é uma variação: peça variações do vídeo-base")
    job = session.get(Job, job_id)
    assert job is not None
    if job.status != Status.DONE:
        raise EstadoInvalido("o vídeo-base ainda não está pronto: espere ele terminar")
    from fabrica.recipes import get_recipe

    campo = next((c for c in get_recipe(job.recipe).campos if c.nome == "variacao"), None)
    if campo is None:
        raise EstadoInvalido(
            f"a receita '{job.recipe}' ainda não faz variação: hoje só as receitas de loja "
            "(produto narrado e achadinhos) fazem. Para este formato, peça vídeos novos no lote."
        )
    if int((job.params or {}).get("variacoes") or 1) > 1:
        raise EstadoInvalido("este vídeo já saiu com várias variações no mesmo trabalho")
    maximo = min(MAX_VERSOES_POR_BASE, len(campo.opcoes) or MAX_VERSOES_POR_BASE)
    usados = {int((job.params or {}).get("variacao") or 1)}
    usados |= {int((i.entrada or {}).get("params", {}).get("variacao") or 0)
               for i in lista if (i.entrada or {}).get("variacao_de") == job_id}  # fmt: skip
    livres = [n for n in range(1, maximo + 1) if n not in usados]
    if quantidade > len(livres):
        raise ServiceError(
            f"este vídeo já tem {len(usados)} versão(ões) e o máximo é {maximo} do mesmo "
            f"vídeo-base por conta (plano 5.4): dá para pedir só mais {len(livres)}"
        )
    entrada_base = base_item.entrada or {}
    proxima = max(i.ordem for i in lista) + 1
    novos = []
    for k, numero in enumerate(livres[:quantidade]):
        entrada: dict[str, Any] = {
            "variacao_de": job_id,
            "params": {**(entrada_base.get("params") or {}), "variacoes": 1,
                       "variacao": numero},
        }
        if entrada_base.get("fonte_id"):
            entrada["fonte_id"] = entrada_base["fonte_id"]
        item = ItemLote(lote_id=lote.id, ordem=proxima + k, entrada=entrada)
        session.add(item)
        novos.append(item)
    session.flush()
    return novos


def marcar_confirmado(lote: LoteProducao, teto_usd: Any = None) -> None:
    """Confirma o lote. Sem teto em dólar não confirma: produção em massa sem teto é o maior
    risco de dinheiro do projeto."""
    if teto_usd is not None:
        lote.teto_usd = _conferir_teto(teto_usd)
    if lote.teto_usd is None:
        sugerido = (lote.estimativa or {}).get("teto_sugerido_usd")
        raise ServiceError(
            "defina o teto do lote em dólares antes de confirmar (teto_usd)"
            + (f"; a sugestão pela estimativa é US$ {sugerido:.2f}" if sugerido else "")
        )
    lote.estado = "confirmado"
    lote.confirmado_em = now()


def _jobs_do_lote(session: Session, lote: LoteProducao) -> list[Job]:
    return [j for j in (session.get(Job, i.job_id) for i in itens(session, lote) if i.job_id)
            if j is not None]  # fmt: skip


def definir_teto(session: Session, lote: LoteProducao, valor: Any, *, por: str = "painel",
                 motivo: str = "") -> list[str]:  # fmt: skip
    """Novo teto do lote. Solta os vídeos parados pelo teto do lote se agora couberem.
    Devolve os ids dos trabalhos soltos (para voltar à fila)."""
    if lote.estado not in ("rascunho", "confirmado", "pausado"):
        raise EstadoInvalido(f"o lote está {lote.estado}: não dá para mudar o teto")
    novo = _conferir_teto(valor)
    lote.alteracoes_teto = [*(lote.alteracoes_teto or []),
                            {"de": lote.teto_usd, "para": novo, "por": por,
                             "quando": now().isoformat(), "motivo": str(motivo or "")}]  # fmt: skip
    lote.teto_usd = novo
    session.flush()
    return _soltar(session, lote, ("lote",))


def _soltar(session: Session, lote: LoteProducao, tipos: tuple[str, ...]) -> list[str]:
    soltos = []
    for job in _jobs_do_lote(session, lote):
        if job.status == Status.PARADO and (job.parada or {}).get("tipo") in tipos \
                and not engine.condicao_continua(session, job):  # fmt: skip
            job.parada = None
            job.status = engine._final_status(job)
            soltos.append(job.id)
    session.flush()
    return soltos


def pausar(session: Session, lote: LoteProducao) -> None:
    """Pausa o lote: os vídeos que ainda não rodam ficam parados; o que estiver rodando termina
    a etapa atual e para antes da próxima etapa paga (a chamada já enviada não se desfaz)."""
    if lote.estado != "confirmado":
        raise EstadoInvalido(f"só dá para pausar lote confirmado (este está {lote.estado})")
    lote.estado = "pausado"
    for job in _jobs_do_lote(session, lote):
        # Esperando você (portão) e parado por teto continuam como estão: a próxima etapa
        # paga deles também é barrada pela pausa (gastos.autorizar).
        if job.status in (Status.PENDING, Status.STALE):
            job.parada = {"tipo": "pausa", "motivo": "o lote está pausado: retome o lote para "
                          "este vídeo continuar", "desde": now().isoformat(),
                          "lote_id": lote.id, "estado_antes": job.status}  # fmt: skip
            job.status = Status.PARADO
    session.flush()


def retomar(session: Session, lote: LoteProducao) -> list[str]:
    """Retoma o lote. Devolve os trabalhos que voltam para a fila."""
    if lote.estado != "pausado":
        raise EstadoInvalido(f"o lote não está pausado (está {lote.estado})")
    lote.estado = "confirmado"
    session.flush()
    return _soltar(session, lote, ("pausa",))


def cancelar(session: Session, lote: LoteProducao) -> None:
    if lote.estado != "rascunho":
        raise EstadoInvalido(
            "só dá para cancelar lote em rascunho: os vídeos de um lote confirmado já estão "
            "na fila (desista de cada um na revisão)"
        )
    lote.estado = "cancelado"


# ---------------------------------------------------------------- situação


def estado_do_item(job: Job | None) -> str:
    if job is None:
        return "rascunho"
    status = job.status
    if status in (Status.PENDING, Status.STALE):
        return "na_fila"
    if status == Status.RUNNING:
        return "rodando"
    if status == Status.WAITING:
        return "esperando_voce"
    if status == Status.PARADO:
        tipo = (job.parada or {}).get("tipo")
        if tipo == "pausa":
            return "pausado"
        return "esperando_voce" if tipo == "video" else "parado"
    if status == Status.FAILED:
        return "falhou"
    if status == Status.DONE:
        return "pronto"
    return status


ESTADOS_ITEM = ("rascunho", "na_fila", "rodando", "esperando_voce", "parado", "pausado",
                "falhou", "pronto")


def resumo_item(session: Session, item: ItemLote) -> dict[str, Any]:
    job = session.get(Job, item.job_id) if item.job_id else None
    dados: dict[str, Any] = {
        "id": item.id, "ordem": item.ordem, "entrada": item.entrada, "job_id": item.job_id,
        "estado": estado_do_item(job), "estado_motor": job.status if job else None,
        "parada": job.parada if job else None, "erro": job.error if job else "",
        "custo_usd": 0.0, "custo_brl": 0.0, "custo_simulado_usd": 0.0,
        "evidencia": None, "video": None, "videos": [], "miniatura": None, "selo_ia": None,
        "material_terceiros": None, "modelado_de_terceiros": None,
    }  # fmt: skip
    if job is not None:
        resumo = engine.summarize(session, job.id)
        dados["custo_usd"] = resumo.cost_usd
        dados["custo_brl"] = resumo.cost_brl
        dados["custo_simulado_usd"] = resumo.simulated_cost_usd
        dados["evidencia"] = engine.worst_evidence(resumo) if resumo.evidence else None
        # Miniatura real (vídeo pronto, imagem pronta ou o material do produto).
        dados["miniatura"] = f"/api/trabalhos/{job.id}/miniatura"
        if resumo.delivered:
            dados["video"] = f"/api/artefatos/{resumo.outputs[resumo.delivered]}"
            # Todas as variações entregues no mesmo trabalho (final/loja, final/loja-v2...).
            dados["videos"] = [{"tarefa": k, "url": f"/api/artefatos/{resumo.outputs[k]}"}
                               for k in delivered_keys(resumo.outputs)]  # fmt: skip
            dados["selo_ia"] = selo_ia(session, job)
            # Feito com material de terceiros: é teste interno e nunca vai para a pasta de
            # postar (o painel mostra o rótulo no vídeo, antes de o dono tentar exportar).
            dados["material_terceiros"] = any(
                procedencia.descende_de_referencia(procedencia.origens(session, resumo.outputs[k]))
                for k in delivered_keys(resumo.outputs)
            )  # fmt: skip
            # Exceção honesta: modelado de vídeo de terceiros (nada do original no final).
            dados["modelado_de_terceiros"] = bool(
                dados["material_terceiros"] and procedencia.modelado_sem_material_original(job)
            )
    return dados


def situacao(estado: str, contagem: dict[str, int]) -> str:
    if estado in ("rascunho", "cancelado", "pausado"):
        return estado
    if contagem.get("na_fila") or contagem.get("rodando"):
        return "rodando"
    if contagem.get("esperando_voce"):
        return "esperando_voce"
    total = sum(contagem.values())
    if total and contagem.get("pronto") == total:
        return "concluido"
    return "com_falha"


# ---------------------------------------------------------------- pasta pronta


def _linhas_do_texto(
    *, campanha: Campanha, oferta: dict[str, Any], rede: str, aviso_ia: bool, simulado: bool
) -> list[str]:
    linhas: list[str] = []
    if simulado:
        linhas += ["SIMULADO — NÃO POSTAR (vídeo de teste, sem IA de verdade)", ""]
    linhas.append(campanha.legenda or oferta["nome"])
    if oferta.get("chamada_final"):
        linhas.append(oferta["chamada_final"])
    link = ofertas.link_para(oferta, rede)
    if link:
        linhas.append(link)
    tags = [*campanha.hashtags, "#publi"]
    linhas.append(" ".join(dict.fromkeys(tags)))
    if aviso_ia:
        linhas.append("Conteúdo feito com IA.")
    linhas += ["", "---- para você (não copie esta parte) ----"]
    musica = (oferta.get("musica") or {}).get(rede)
    if musica:
        linhas.append(f"Música: {musica}")
    if rede == "tiktok":
        linhas.append("No TikTok: marque o produto no app e escolha a música da biblioteca "
                      "comercial (ou poste sem música).")  # fmt: skip
    if rede == "shopee":
        linhas.append("Na Shopee: só música sem direito autoral.")
    if aviso_ia:
        linhas.append("Antes de postar, ligue no app a opção de conteúdo gerado por IA.")
    if not link:
        linhas.append("Sem link de afiliado para esta rede: cadastre na oferta.")
    return linhas


def exportar_pasta(
    session: Session, lote: LoteProducao, *, incluir_simulados: bool = False
) -> dict[str, Any]:
    """Pasta pronta (SPEC-011, fase 1): vídeos prontos + um texto por rede + agenda.csv."""
    if lote.estado not in ("confirmado", "pausado"):
        raise EstadoInvalido("só lote confirmado tem vídeos para exportar")
    campanha = obter_campanha(session, lote.campanha_id)
    project = session.get(Project, lote.project_id)
    assert project is not None
    oferta = ofertas.snapshot_livre(session, campanha.oferta_id)
    formato = formatos.obter(campanha.formato)
    contas = [c for c in (session.get(Conta, cid) for cid in campanha.contas or [])
              if c is not None and c.saude != "parada"]  # fmt: skip
    redes = list(dict.fromkeys(c.rede for c in contas))
    pasta = get_settings().data_dir / "publicar" / project.slug / lote.id
    if pasta.exists():
        shutil.rmtree(pasta)
    pasta.mkdir(parents=True)
    videos: list[dict[str, Any]] = []
    pulados: list[dict[str, Any]] = []
    agenda: list[list[str]] = []
    for item in itens(session, lote):
        job = session.get(Job, item.job_id) if item.job_id else None
        if job is None or job.status != Status.DONE:
            pulados.append({"ordem": item.ordem, "job_id": item.job_id,
                            "motivo": "ainda não está pronto"})  # fmt: skip
            continue
        resumo = engine.summarize(session, job.id)
        if not resumo.delivered:
            pulados.append({"ordem": item.ordem, "job_id": job.id,
                            "motivo": "o trabalho não entregou vídeo"})  # fmt: skip
            continue
        evidencia = engine.worst_evidence(resumo)
        simulado = evidencia == Evidence.SIMULATED
        if simulado and not incluir_simulados:
            pulados.append({"ordem": item.ordem, "job_id": job.id,
                            "motivo": "vídeo simulado (teste): nunca vai para a pasta de "
                                      "postar"})  # fmt: skip
            continue
        aviso_ia = formato.selo_ia == "sempre" or selo_ia(session, job)
        # Todas as variações entregues pelo trabalho (achado E5), não só a primeira.
        chaves = delivered_keys(resumo.outputs)
        modelado = procedencia.modelado_sem_material_original(job)
        for k, chave in enumerate(chaves, start=1):
            artefato = session.get(Artifact, resumo.outputs[chave])
            assert artefato is not None
            if not modelado and procedencia.descende_de_referencia(
                procedencia.origens(session, artefato.id)
            ):
                # Achado E2: vídeo de terceiros nunca vai para a pasta de postar.
                pulados.append({"ordem": item.ordem, "job_id": job.id, "tarefa": chave,
                                "motivo": "feito com material de terceiros: não vai para a "
                                          "pasta de postar"})  # fmt: skip
                continue
            prefixo = "SIMULADO_" if simulado else ""
            base = f"{prefixo}{item.ordem:03d}" + (f"-v{k}" if len(chaves) > 1 else "")
            nome_video = f"{base}_{job.id}{Path(artefato.path).suffix or '.mp4'}"
            shutil.copy2(artifacts.local_path(artefato), pasta / nome_video)
            for rede in redes:
                texto = _linhas_do_texto(campanha=campanha, oferta=oferta, rede=rede,
                                         aviso_ia=aviso_ia, simulado=simulado)  # fmt: skip
                nome_texto = f"{base}_{rede}.txt"
                (pasta / nome_texto).write_text("\n".join(texto) + "\n", encoding="utf-8")
                if simulado:
                    continue  # achado E8: vídeo de teste nunca entra na agenda de postagem
                for conta in (c for c in contas if c.rede == rede):
                    agenda.append([nome_video, rede, conta.arroba, str(conta.limite_dia),
                                   nome_texto, "sim" if aviso_ia else "não"])  # fmt: skip
            videos.append({"ordem": item.ordem, "job_id": job.id, "tarefa": chave,
                           "arquivo": nome_video, "redes": redes, "aviso_ia": aviso_ia,
                           "simulado": simulado})  # fmt: skip
    with (pasta / "agenda.csv").open("w", newline="", encoding="utf-8") as handle:
        escritor = csv.writer(handle)
        escritor.writerow(["arquivo", "rede", "conta", "limite_dia", "legenda_arquivo",
                           "selo_ia"])  # fmt: skip
        escritor.writerows(agenda)
    leia = [
        f"Pasta pronta do lote {lote.id} — campanha '{campanha.nome}'.",
        "Cada vídeo tem um texto por rede (legenda, link, hashtags e avisos).",
        "Respeite o limite de postagens por dia de cada conta (agenda.csv).",
        "No máximo 3 variações do mesmo vídeo por conta, com 48 horas entre elas.",
        "Nada aqui foi publicado: quem posta é você, no aplicativo de cada rede.",
    ]
    if not redes:
        leia.append("A campanha não tem contas ativas: só os vídeos foram copiados.")
    (pasta / "LEIA-ME.txt").write_text("\n".join(leia) + "\n", encoding="utf-8")
    resultado = {"pasta": str(pasta), "videos": videos, "pulados": pulados,
                 "exportado_em": now().isoformat()}  # fmt: skip
    lote.pasta = resultado
    return resultado


# ---------------------------------------------------------------- selo de IA


# Texto escrito pelo dono (rótulo "externo" numa etapa de texto) não é IA.
_CAPS_DE_TEXTO = frozenset({Cap.COPY, Cap.SCRIPT, Cap.TRANSLATE, Cap.MENTIONS})
_INSUMOS_SEM_IA = frozenset({Evidence.DETERMINISTIC, Evidence.EXTERNAL})


def selo_ia(session: Session, job: Job) -> bool:
    """O vídeo leva o selo "feito com IA"? Sim se alguma etapa foi feita por IA (voz gerada
    conta, mesmo simulada) e na dúvida. Não só quando tudo é montagem (CPU, sem IA), texto
    escrito pelo dono ou material real enviado (foto/vídeo do produto)."""
    for task in job.tasks:
        boa = task.last_good_attempt
        if boa is None:
            continue
        if task.capability == Cap.SPEECH:
            return True  # voz gerada é IA
        if boa.evidence == Evidence.DETERMINISTIC:
            continue
        if boa.evidence == Evidence.EXTERNAL and task.capability in _CAPS_DE_TEXTO:
            continue  # copy/roteiro escrito pelo dono
        return True  # generativo, simulado, mídia externa ou rótulo desconhecido: na dúvida, sim
    insumos = engine.summarize(session, job.id).insumos or {}
    return any(n and rotulo not in _INSUMOS_SEM_IA for rotulo, n in insumos.items())


# ---------------------------------------------------------------- teto do dia: volta sozinho

VARIAVEL_RETOMADA = "FABRICA_RETOMAR_PARADOS_PELO_DIA"  # "0" desliga
CONFERE_A_CADA_S = 300
_parar_retomada = threading.Event()
_fio_retomada: threading.Thread | None = None


def _instante(valor: Any) -> datetime | None:
    if not valor:
        return None
    try:
        quando = datetime.fromisoformat(str(valor))
    except ValueError:
        return None
    return quando if quando.tzinfo else quando.replace(tzinfo=UTC)


def retomar_parados_pelo_dia(session: Session) -> list[str]:
    """Vídeos parados pelo teto do dia do projeto cujo dia (fuso de Brasília) já virou voltam
    para a fila. Pausa pedida pelo dono (lote pausado) NUNCA é desfeita aqui: só a parada do
    tipo "dia_projeto", e só se o lote do vídeo (se houver) continua confirmado.
    Devolve os ids dos trabalhos soltos (quem chama põe na fila)."""
    soltos: list[str] = []
    agora = gastos.agora()
    agora = agora if agora.tzinfo else agora.replace(tzinfo=UTC)
    for job in session.scalars(select(Job).where(Job.status == Status.PARADO)).all():
        parada = job.parada or {}
        if parada.get("tipo") != "dia_projeto":
            continue
        lote_id = (job.params or {}).get("lote_producao")
        if lote_id:
            lote = session.get(LoteProducao, str(lote_id))
            if lote is not None and lote.estado != "confirmado":
                continue  # pausado pelo dono (ou cancelado): só o dono retoma
        libera = _instante(parada.get("libera_em"))
        if libera is not None and agora < libera:
            continue
        if engine.condicao_continua(session, job):
            continue  # o dia virou, mas o teto do dia novo também não cabe
        job.parada = None
        job.status = engine._final_status(job)
        soltos.append(job.id)
    session.flush()
    return soltos


def retomada_ligada() -> bool:
    """Ligada por padrão só com o servidor (`fabrica servir`) no ar; nunca dentro do pytest."""
    if os.environ.get("PYTEST_CURRENT_TEST"):
        return False
    if os.environ.get("FABRICA_SERVIDOR") != "1":
        return False
    return os.environ.get(VARIAVEL_RETOMADA, "1").strip().lower() not in ("0", "nao", "não",
                                                                           "false", "off")


def _uma_volta(enfileirar: Callable[[str], Any]) -> list[str]:
    from fabrica.db import session_scope

    with session_scope() as session:
        soltos = retomar_parados_pelo_dia(session)
    for job_id in soltos:
        enfileirar(job_id)
    if soltos:
        log.info("teto do dia: %d vídeo(s) voltaram para a fila", len(soltos))
    return soltos


def _laco_retomada(enfileirar: Callable[[str], Any]) -> None:
    while not _parar_retomada.is_set():
        try:
            _uma_volta(enfileirar)
        except Exception:  # noqa: BLE001 - a retomada nunca derruba o servidor
            log.exception("retomada dos parados pelo teto do dia falhou")
        _parar_retomada.wait(CONFERE_A_CADA_S)


def ligar_retomada(enfileirar: Callable[[str], Any]) -> str:
    """Liga a verificação leve (na hora e a cada 5 minutos). Devolve uma frase de situação."""
    global _fio_retomada
    if not retomada_ligada():
        return ("retomada automática do teto do dia desligada (só liga com `fabrica servir`; "
                f"{VARIAVEL_RETOMADA}=0 desliga)")  # fmt: skip
    if _fio_retomada is not None and _fio_retomada.is_alive():
        return "retomada automática do teto do dia já ligada"
    _parar_retomada.clear()
    _fio_retomada = threading.Thread(target=_laco_retomada, args=(enfileirar,), daemon=True,
                                     name="retomada-teto-do-dia")  # fmt: skip
    _fio_retomada.start()
    return "retomada automática do teto do dia ligada (confere a cada 5 minutos)"


def desligar_retomada() -> None:
    _parar_retomada.set()
