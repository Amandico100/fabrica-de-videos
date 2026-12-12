"""Rotas da estrutura da máquina (SPEC-020): ofertas, contas, formatos, qualidade,
campanhas, lotes e pasta pronta. Incluídas em `fabrica.api` com `include_router`.

O contrato (corpo e resposta de cada rota) está em docs/specs/SPEC-020-estrutura-da-maquina.md.
"""

from __future__ import annotations

from pathlib import Path
from typing import Annotated, Any

from fastapi import APIRouter, Body, File, Form, HTTPException, UploadFile
from sqlalchemy.orm import Session

from fabrica import campanhas, contas, formatos, gastos, ofertas, padroes, procedencia, services
from fabrica.campanhas import Campanha, LoteProducao
from fabrica.contas import Conta
from fabrica.db import Project, session_scope
from fabrica.media import ffmpeg
from fabrica.providers import metered_ids

router = APIRouter(prefix="/api", tags=["máquina"])
_Corpo = Annotated[dict[str, Any], Body()]
_CorpoOpcional = Annotated[dict[str, Any] | None, Body()]


def _projeto(session: Session, slug: str) -> Project:
    try:
        return services.get_project(session, slug)
    except services.ServiceError as exc:
        raise HTTPException(404, str(exc)) from exc


def _erro(exc: services.ServiceError) -> HTTPException:
    if isinstance(exc, campanhas.EstadoInvalido | contas.ContaEmUso):
        return HTTPException(409, str(exc))
    return HTTPException(404 if "não existe" in str(exc) else 400, str(exc))


def _corpo(dados: Any) -> dict[str, Any]:
    if dados is None:
        return {}
    if not isinstance(dados, dict):
        raise HTTPException(400, "mande os campos como um objeto JSON {campo: valor}")
    return dados


def _quando(valor: Any) -> str | None:
    return valor.isoformat() if valor else None


# ---------------------------------------------------------------- serialização


def _material(m: ofertas.OfertaMaterial) -> dict[str, Any]:
    return {
        "id": m.id, "tipo": m.tipo, "origem": m.origem, "nome": m.nome,
        "prova_origem": m.prova_origem, "artefato_id": m.artifact_id,
        "url": f"/api/artefatos/{m.artifact_id}", "criado_em": _quando(m.criado_em),
    }  # fmt: skip


def _oferta(session: Session, o: ofertas.Oferta) -> dict[str, Any]:
    materiais = ofertas.materiais(session, o.id)
    por_origem: dict[str, int] = {}
    for m in materiais:
        por_origem[m.origem] = por_origem.get(m.origem, 0) + 1
    return {
        "id": o.id, "projeto_id": o.project_id, "nome": o.nome, "tipo": o.tipo,
        "preco_brl": o.preco_brl, "links": o.links or {}, "chamada_final": o.chamada_final,
        "pode_dizer": o.pode_dizer or [], "nao_pode_dizer": o.nao_pode_dizer or [],
        "musica": o.musica or {}, "observacao": o.observacao, "arquivada": o.arquivada,
        "materiais": [_material(m) for m in materiais], "materiais_por_origem": por_origem,
        "avisos": ofertas.avisos(session, o),
        "criado_em": _quando(o.criado_em), "atualizado_em": _quando(o.atualizado_em),
    }  # fmt: skip


def _conta(c: Conta) -> dict[str, Any]:
    return {
        "id": c.id, "projeto_id": c.project_id, "rede": c.rede, "arroba": c.arroba,
        "titular": c.titular, "idioma": c.idioma, "pais": c.pais, "limite_dia": c.limite_dia,
        "saude": c.saude, "observacao": c.observacao, "avisos": contas.avisos(c),
        "criado_em": _quando(c.criado_em), "atualizado_em": _quando(c.atualizado_em),
    }  # fmt: skip


def _campanha(session: Session, c: Campanha) -> dict[str, Any]:
    oferta = session.get(ofertas.Oferta, c.oferta_id)
    formato = formatos.obter(c.formato)
    cartao = formatos.cartao(formato)
    detalhe = []
    for conta_id in c.contas or []:
        conta = session.get(Conta, conta_id)
        if conta is not None:
            detalhe.append({"id": conta.id, "rede": conta.rede, "arroba": conta.arroba,
                            "saude": conta.saude, "limite_dia": conta.limite_dia})  # fmt: skip
    return {
        "id": c.id, "projeto_id": c.project_id, "nome": c.nome, "oferta_id": c.oferta_id,
        "oferta_nome": oferta.nome if oferta else "", "formato": c.formato,
        "formato_nome": formato.nome, "formato_situacao": cartao["situacao"],
        "receita": cartao["receita"] if cartao["receita_registrada"] else None,
        "contas": list(c.contas or []), "contas_detalhe": detalhe,
        "qualidade": c.qualidade,
        "qualidade_efetiva": campanhas.qualidade_da_campanha(session, c),
        "personagem_id": c.personagem_id, "params": c.params or {},
        "provedores": c.provedores or {}, "legenda": c.legenda, "hashtags": c.hashtags or [],
        "estado": c.estado, "lotes_total": len(campanhas.listar_lotes(session, campanha_id=c.id)),
        "estrategia": c.estrategia,
        "estrategia_efetiva": campanhas.estrategia_da_campanha(c),
        "criado_em": _quando(c.criado_em),
    }  # fmt: skip


def _lote(session: Session, lote: LoteProducao, *, com_itens: bool = True) -> dict[str, Any]:
    campanha = session.get(Campanha, lote.campanha_id)
    formato = formatos.obter(campanha.formato) if campanha else None
    itens = [campanhas.resumo_item(session, i) for i in campanhas.itens(session, lote)]
    contagem = {e: 0 for e in campanhas.ESTADOS_ITEM}
    for item in itens:
        contagem[item["estado"]] = contagem.get(item["estado"], 0) + 1
    evidencias = {i["evidencia"] for i in itens if i["evidencia"]}
    avisos = []
    if any(e == "simulado" for e in evidencias):
        avisos.append("há vídeo SIMULADO neste lote: é teste, não vai para a pasta de postar")
    if lote.teto_usd is None and lote.estado == "rascunho":
        sugerido = (lote.estimativa or {}).get("teto_sugerido_usd")
        avisos.append("defina o teto do lote em dólares para confirmar"
                      + (f" (sugestão: US$ {sugerido:.2f})" if sugerido else ""))  # fmt: skip
    if contagem.get("parado"):
        avisos.append("há vídeos parados por teto: veja o motivo em cada um (aumente o teto "
                      "do lote ou desista dos que faltam)")  # fmt: skip
    dados = {
        "id": lote.id, "campanha_id": lote.campanha_id, "projeto_id": lote.project_id,
        "formato": campanha.formato if campanha else None,
        "receita": formatos.receita_de(formato) if formato else None,
        "quantidade": lote.quantidade, "qualidade": lote.qualidade, "params": lote.params or {},
        "estado": lote.estado, "teto_por_video_usd": lote.teto_por_video_usd,
        "teto_usd": lote.teto_usd, "alteracoes_teto": lote.alteracoes_teto or [],
        "gasto_pago_usd": round(gastos.gasto_do_lote_usd(session, lote.id, metered_ids()), 6),
        "estimativa": lote.estimativa or {},
        "situacao": campanhas.situacao(lote.estado, contagem), "contagem": contagem,
        "custo_usd": round(sum(i["custo_usd"] for i in itens), 6),
        "custo_brl": round(sum(i["custo_brl"] for i in itens), 4),
        "custo_simulado_usd": round(sum(i["custo_simulado_usd"] for i in itens), 6),
        "evidencia": procedencia.pior(evidencias) if evidencias else None,
        "pasta": lote.pasta, "confirmado_em": _quando(lote.confirmado_em),
        "criado_em": _quando(lote.criado_em), "avisos": avisos,
    }  # fmt: skip
    if com_itens:
        dados["itens"] = itens
    return dados


# ---------------------------------------------------------------- opções, formatos, qualidade


@router.get("/maquina/opcoes")
def opcoes() -> dict[str, Any]:
    return {
        "redes": list(contas.REDES),
        "saude_conta": list(contas.SAUDE),
        "tipos_oferta": list(ofertas.TIPOS),
        "origens_material": list(ofertas.ORIGENS),
        "qualidades": list(padroes.QUALIDADES),
        "limite_postagens_padrao": contas.LIMITE_PADRAO,
    }


@router.get("/qualidades")
def qualidades() -> list[dict[str, str]]:
    return list(padroes.QUALIDADES)


@router.get("/formatos")
def listar_formatos() -> list[dict[str, Any]]:
    return formatos.cartoes()


@router.get("/formatos/{formato_id}")
def ver_formato(formato_id: str) -> dict[str, Any]:
    try:
        return formatos.cartao(formatos.obter(formato_id))
    except KeyError as exc:
        raise HTTPException(404, str(exc).strip("'\"")) from exc


# ---------------------------------------------------------------- ofertas


@router.get("/projetos/{slug}/ofertas")
def listar_ofertas(slug: str, arquivadas: bool = False) -> list[dict[str, Any]]:
    with session_scope() as session:
        project = _projeto(session, slug)
        return [_oferta(session, o) for o in ofertas.listar(session, project,
                                                             arquivadas=arquivadas)]  # fmt: skip


@router.post("/projetos/{slug}/ofertas", status_code=201)
def criar_oferta(slug: str, dados: _Corpo) -> dict[str, Any]:
    with session_scope() as session:
        project = _projeto(session, slug)
        try:
            desconhecidos = sorted(set(_corpo(dados)) - set(ofertas.CAMPOS))
            if desconhecidos:
                raise services.ServiceError(
                    f"campos que a oferta não tem: {', '.join(desconhecidos)}")
            return _oferta(session, ofertas.criar(session, project, dados))
        except services.ServiceError as exc:
            raise HTTPException(400, str(exc)) from exc


@router.get("/ofertas/{oferta_id}")
def ver_oferta(oferta_id: str) -> dict[str, Any]:
    with session_scope() as session:
        try:
            return _oferta(session, ofertas.obter(session, oferta_id))
        except services.ServiceError as exc:
            raise _erro(exc) from exc


@router.patch("/ofertas/{oferta_id}")
def atualizar_oferta(oferta_id: str, dados: _Corpo) -> dict[str, Any]:
    with session_scope() as session:
        try:
            return _oferta(session, ofertas.atualizar(session, oferta_id, _corpo(dados)))
        except services.ServiceError as exc:
            raise _erro(exc) from exc


@router.delete("/ofertas/{oferta_id}")
def apagar_oferta(oferta_id: str) -> dict[str, Any]:
    with session_scope() as session:
        try:
            arquivada = ofertas.remover(session, oferta_id)
        except services.ServiceError as exc:
            raise _erro(exc) from exc
    return {"removida": oferta_id, "arquivada": arquivada}


@router.post("/ofertas/{oferta_id}/materiais", status_code=201)
def enviar_material(
    oferta_id: str,
    arquivo: UploadFile = File(...),
    origem: str = Form(...),
    nome: str = Form(""),
    prova_origem: str = Form(""),
) -> dict[str, Any]:
    from fabrica import api  # import tardio: a API importa este módulo

    if origem not in ofertas.ORIGENS:
        raise HTTPException(400, f"origem do material inválida '{origem}' (use: "
                                 f"{', '.join(ofertas.ORIGENS)})")  # fmt: skip
    sufixo = Path(arquivo.filename or "").suffix.lower()
    if sufixo in api.IMAGE_SUFFIXES:
        temp = api._save_image(arquivo)
    else:
        temp = api._save_upload(arquivo, api.VIDEO_SUFFIXES | api.IMAGE_SUFFIXES)
        try:
            ffmpeg.probe(temp)
        except Exception as exc:  # noqa: BLE001
            temp.unlink(missing_ok=True)
            raise HTTPException(400, "o arquivo enviado não é um vídeo válido") from exc
    try:
        with session_scope() as session:
            try:
                material = ofertas.adicionar_material(
                    session, oferta_id, temp, origem=origem,
                    nome=nome or Path(arquivo.filename or "").stem, prova_origem=prova_origem,
                )  # fmt: skip
            except services.ServiceError as exc:
                raise _erro(exc) from exc
            return _material(material)
    finally:
        temp.unlink(missing_ok=True)


@router.delete("/ofertas/{oferta_id}/materiais/{material_id}")
def apagar_material(oferta_id: str, material_id: str) -> dict[str, str]:
    with session_scope() as session:
        try:
            ofertas.remover_material(session, oferta_id, material_id)
        except services.ServiceError as exc:
            raise HTTPException(404, str(exc)) from exc
    return {"removido": material_id}


# ---------------------------------------------------------------- contas


@router.get("/projetos/{slug}/contas")
def listar_contas(slug: str) -> list[dict[str, Any]]:
    with session_scope() as session:
        return [_conta(c) for c in contas.listar(session, _projeto(session, slug))]


@router.post("/projetos/{slug}/contas", status_code=201)
def criar_conta(slug: str, dados: _Corpo) -> dict[str, Any]:
    with session_scope() as session:
        project = _projeto(session, slug)
        try:
            return _conta(contas.criar(session, project, _corpo(dados)))
        except services.ServiceError as exc:
            raise HTTPException(400, str(exc)) from exc


@router.get("/contas/{conta_id}")
def ver_conta(conta_id: str) -> dict[str, Any]:
    with session_scope() as session:
        try:
            return _conta(contas.obter(session, conta_id))
        except services.ServiceError as exc:
            raise _erro(exc) from exc


@router.patch("/contas/{conta_id}")
def atualizar_conta(conta_id: str, dados: _Corpo) -> dict[str, Any]:
    with session_scope() as session:
        try:
            return _conta(contas.atualizar(session, conta_id, _corpo(dados)))
        except services.ServiceError as exc:
            raise _erro(exc) from exc


@router.delete("/contas/{conta_id}")
def apagar_conta(conta_id: str) -> dict[str, str]:
    with session_scope() as session:
        try:
            contas.remover(session, conta_id)
        except services.ServiceError as exc:
            raise _erro(exc) from exc
    return {"removida": conta_id}


# ---------------------------------------------------------------- campanhas


@router.get("/projetos/{slug}/campanhas")
def listar_campanhas(slug: str) -> list[dict[str, Any]]:
    with session_scope() as session:
        project = _projeto(session, slug)
        return [_campanha(session, c) for c in campanhas.listar_campanhas(session, project)]


@router.post("/projetos/{slug}/campanhas", status_code=201)
def criar_campanha(slug: str, dados: _Corpo) -> dict[str, Any]:
    with session_scope() as session:
        project = _projeto(session, slug)
        try:
            return _campanha(session, campanhas.criar_campanha(session, project, _corpo(dados)))
        except services.ServiceError as exc:
            raise HTTPException(400, str(exc)) from exc


@router.get("/campanhas/{campanha_id}")
def ver_campanha(campanha_id: str) -> dict[str, Any]:
    with session_scope() as session:
        try:
            return _campanha(session, campanhas.obter_campanha(session, campanha_id))
        except services.ServiceError as exc:
            raise _erro(exc) from exc


@router.patch("/campanhas/{campanha_id}")
def atualizar_campanha(campanha_id: str, dados: _Corpo) -> dict[str, Any]:
    with session_scope() as session:
        try:
            campanha = campanhas.atualizar_campanha(session, campanha_id, _corpo(dados))
            return _campanha(session, campanha)
        except services.ServiceError as exc:
            raise _erro(exc) from exc


# ---------------------------------------------------------------- lotes


def _confirmar(
    session: Session, lote: LoteProducao, iniciar: bool, teto_usd: Any = None
) -> list[str]:
    """Confere o teto e cria um trabalho por item. Tudo na mesma sessão: se um item é
    recusado, nenhum trabalho fica criado e o lote continua em rascunho."""
    if lote.estado != "rascunho":
        raise HTTPException(409, f"o lote já está {lote.estado}: nada a confirmar")
    try:
        campanhas.marcar_confirmado(lote, teto_usd)
    except services.ServiceError as exc:
        raise HTTPException(400, str(exc)) from exc
    return _criar_trabalhos(session, lote, campanhas.itens(session, lote), iniciar)


def _criar_trabalhos(
    session: Session, lote: LoteProducao, lista: list[Any], iniciar: bool
) -> list[str]:
    """Um trabalho por item, pelo mesmo caminho de POST /api/trabalhos."""
    from fabrica import api  # import tardio: a API importa este módulo

    job_ids = []
    for item in lista:
        try:
            pedido = campanhas.pedido_do_item(session, lote, item)
        except services.ServiceError as exc:
            raise _erro(exc) from exc
        body = api.NovoTrabalho(**pedido, iniciar=iniciar)
        try:
            project_id, source, params, _versoes, juncao = api._pedido_do_trabalho(session, body)
            job = api._criar_um(session, body, project_id, source, params, juncao)
        except HTTPException as exc:
            raise HTTPException(exc.status_code, f"vídeo {item.ordem} do lote: {exc.detail}"
                                ) from exc  # fmt: skip
        session.flush()
        item.job_id = job.id
        job_ids.append(job.id)
    session.flush()
    return job_ids


def _enfileirar(job_ids: list[str]) -> None:
    from fabrica import api

    for job_id in job_ids:
        api.runner.submit(job_id)


@router.post("/campanhas/{campanha_id}/lotes", status_code=201)
def criar_lote(campanha_id: str, dados: _CorpoOpcional = None) -> dict:
    dados = _corpo(dados)
    permitidos = {"quantidade", "qualidade", "params", "itens", "teto_por_video_usd",
                  "teto_usd", "confirmar", "iniciar"}  # fmt: skip
    desconhecidos = sorted(set(dados) - permitidos)
    if desconhecidos:
        raise HTTPException(400, f"campos que o lote não tem: {', '.join(desconhecidos)}")
    iniciar = dados.get("iniciar", True) is not False
    job_ids: list[str] = []
    with session_scope() as session:
        try:
            campanha = campanhas.obter_campanha(session, campanha_id)
            lote = campanhas.criar_lote(
                session, campanha, quantidade=dados.get("quantidade"),
                qualidade=dados.get("qualidade"), params=dados.get("params"),
                itens=dados.get("itens"), teto_por_video_usd=dados.get("teto_por_video_usd"),
                teto_usd=dados.get("teto_usd"),
            )  # fmt: skip
        except services.ServiceError as exc:
            raise _erro(exc) from exc
        if dados.get("confirmar") is True:
            job_ids = _confirmar(session, lote, iniciar)
        lote_id = lote.id
    if iniciar:
        _enfileirar(job_ids)
    with session_scope() as session:
        return _lote(session, campanhas.obter_lote(session, lote_id))


@router.post("/lotes/{lote_id}/confirmar")
def confirmar_lote(lote_id: str, dados: _CorpoOpcional = None) -> dict:
    dados = _corpo(dados)
    iniciar = dados.get("iniciar", True) is not False
    with session_scope() as session:
        try:
            lote = campanhas.obter_lote(session, lote_id)
        except services.ServiceError as exc:
            raise _erro(exc) from exc
        job_ids = _confirmar(session, lote, iniciar, dados.get("teto_usd"))
    if iniciar:
        _enfileirar(job_ids)
    with session_scope() as session:
        return _lote(session, campanhas.obter_lote(session, lote_id))


def _acao_no_lote(lote_id: str, acao) -> dict[str, Any]:
    """Roda `acao(session, lote)` → ids a pôr de volta na fila; devolve o lote."""
    with session_scope() as session:
        try:
            lote = campanhas.obter_lote(session, lote_id)
            job_ids = acao(session, lote) or []
        except services.ServiceError as exc:
            raise _erro(exc) from exc
    _enfileirar(list(job_ids))
    with session_scope() as session:
        return _lote(session, campanhas.obter_lote(session, lote_id))


@router.post("/lotes/{lote_id}/teto")
def mudar_teto_do_lote(lote_id: str, dados: _Corpo) -> dict[str, Any]:
    dados = _corpo(dados)
    if "teto_usd" not in dados:
        raise HTTPException(400, "mande o novo teto do lote em dólares (teto_usd)")
    return _acao_no_lote(lote_id, lambda s, lote: campanhas.definir_teto(
        s, lote, dados["teto_usd"], motivo=str(dados.get("motivo") or "")))


@router.post("/lotes/{lote_id}/pausar")
def pausar_lote(lote_id: str) -> dict[str, Any]:
    return _acao_no_lote(lote_id, campanhas.pausar)


@router.post("/lotes/{lote_id}/retomar")
def retomar_lote(lote_id: str) -> dict[str, Any]:
    return _acao_no_lote(lote_id, campanhas.retomar)


@router.post("/lotes/{lote_id}/variacoes", status_code=201)
def pedir_variacoes(lote_id: str, dados: _Corpo) -> dict[str, Any]:
    dados = _corpo(dados)
    if not dados.get("job_id"):
        raise HTTPException(400, "diga de qual vídeo pronto do lote quer variações (job_id)")
    iniciar = dados.get("iniciar", True) is not False

    def acao(session: Session, lote: LoteProducao) -> list[str]:
        novos = campanhas.novas_variacoes(session, lote, str(dados["job_id"]),
                                          dados.get("quantidade", 1))  # fmt: skip
        job_ids = _criar_trabalhos(session, lote, novos, iniciar)
        return job_ids if iniciar else []

    return _acao_no_lote(lote_id, acao)


@router.post("/lotes/{lote_id}/cancelar")
def cancelar_lote(lote_id: str) -> dict[str, Any]:
    with session_scope() as session:
        try:
            lote = campanhas.obter_lote(session, lote_id)
            campanhas.cancelar(session, lote)
        except services.ServiceError as exc:
            raise _erro(exc) from exc
        session.flush()
        return _lote(session, lote)


@router.get("/lotes/{lote_id}")
def ver_lote(lote_id: str) -> dict[str, Any]:
    with session_scope() as session:
        try:
            return _lote(session, campanhas.obter_lote(session, lote_id))
        except services.ServiceError as exc:
            raise _erro(exc) from exc


@router.get("/campanhas/{campanha_id}/lotes")
def lotes_da_campanha(campanha_id: str) -> list[dict[str, Any]]:
    with session_scope() as session:
        try:
            campanhas.obter_campanha(session, campanha_id)
        except services.ServiceError as exc:
            raise _erro(exc) from exc
        return [_lote(session, lote, com_itens=False)
                for lote in campanhas.listar_lotes(session, campanha_id=campanha_id)]  # fmt: skip


@router.get("/projetos/{slug}/lotes")
def lotes_do_projeto(slug: str) -> list[dict[str, Any]]:
    with session_scope() as session:
        project = _projeto(session, slug)
        return [_lote(session, lote, com_itens=False)
                for lote in campanhas.listar_lotes(session, project_id=project.id)]  # fmt: skip


@router.post("/lotes/{lote_id}/pasta")
def exportar_pasta(lote_id: str, dados: _CorpoOpcional = None) -> dict:
    incluir = _corpo(dados).get("incluir_simulados") is True
    with session_scope() as session:
        try:
            lote = campanhas.obter_lote(session, lote_id)
            resultado = campanhas.exportar_pasta(session, lote, incluir_simulados=incluir)
        except services.ServiceError as exc:
            raise _erro(exc) from exc
        except OSError as exc:
            raise HTTPException(500, f"não consegui gravar a pasta pronta ({exc}); confira o "
                                     "espaço em disco e tente de novo") from exc  # fmt: skip
    return resultado
