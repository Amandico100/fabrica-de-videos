"""Rotas das redes ligadas ao painel: situação das contas, ligar/desligar, conectar,
sincronizar, números por vídeo/conta/campanha, publicações (pedir, aprovar, enviar,
registrar à mão) e vendas de afiliado. Incluídas em ``fabrica.api`` com ``include_router``.

Erros: ``{"detail": "mensagem em português dizendo o que fazer"}`` com 400 (pedido errado ou
serviço recusou), 404 (não existe) ou 409 (estado não permite: falta aprovação, limite do
dia, vídeo simulado, conta parada).
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from html import escape
from typing import Annotated, Any

from fastapi import APIRouter, Body, File, Form, HTTPException, UploadFile
from fastapi.responses import HTMLResponse

from fabrica import services
from fabrica.contas import Conta
from fabrica.db import session_scope
from fabrica.integracoes import CAMINHOS, agendador, segredos, servico, vendas
from fabrica.integracoes.base import NaoSuportado, Transporte
from fabrica.services import ServiceError

router = APIRouter(prefix="/api", tags=["redes"])
_Corpo = Annotated[dict[str, Any] | None, Body()]

# Os testes trocam por um dublê. Em produção fica None (= HTTP de verdade).
transporte: Transporte | None = None


def _erro(exc: ServiceError) -> HTTPException:
    if isinstance(exc, servico.EstadoInvalido):
        return HTTPException(409, str(exc))
    texto = segredos.limpar_texto(str(exc))
    return HTTPException(404 if "não existe" in texto else 400, texto)


def _corpo(dados: Any) -> dict[str, Any]:
    if dados is None:
        return {}
    if not isinstance(dados, dict):
        raise HTTPException(400, "mande os campos como um objeto JSON {campo: valor}")
    return dados


def _data(valor: Any, campo: str) -> datetime | None:
    if valor in (None, ""):
        return None
    try:
        d = datetime.fromisoformat(str(valor).replace("Z", "+00:00"))
    except ValueError:
        raise HTTPException(400, f"{campo}: use data e hora no formato 2026-12-13T18:30") from None
    return d if d.tzinfo else d.replace(tzinfo=UTC)


def _projeto(session, slug: str):
    try:
        return services.get_project(session, slug)
    except ServiceError as exc:
        raise HTTPException(404, str(exc)) from exc


# ---------------------------------------------------------------- visão geral


@router.get("/integracoes/redes")
def redes() -> dict[str, Any]:
    """O caminho de cada rede (ler e publicar), as chaves presentes (só sim/não) e o
    agendador."""
    return {"caminhos": CAMINHOS, "portas_por_rede": servico.PORTAS_POR_REDE,
            "chaves": segredos.presenca_de_chaves(), "agendador": agendador.situacao()}


@router.get("/projetos/{slug}/integracoes")
def integracoes_do_projeto(slug: str, consultar: bool = False) -> list[dict[str, Any]]:
    """Situação de cada conta do projeto. ``consultar=true`` pergunta ao serviço agora."""
    with session_scope() as session:
        project = _projeto(session, slug)
        contas = session.query(Conta).filter(Conta.project_id == project.id).all()
        return [servico.situacao(session, c, transporte=transporte, consultar=consultar)
                for c in contas]  # fmt: skip


@router.get("/contas/{conta_id}/integracao")
def integracao_da_conta(conta_id: str, consultar: bool = True) -> dict[str, Any]:
    try:
        with session_scope() as session:
            conta = servico.obter_conta(session, conta_id)
            return servico.situacao(session, conta, transporte=transporte, consultar=consultar)
    except ServiceError as exc:
        raise _erro(exc) from exc


@router.put("/contas/{conta_id}/integracao")
def configurar(conta_id: str, dados: _Corpo = None) -> dict[str, Any]:
    """Ligar/desligar e escolher a porta: ``{porta, ligada, config: {perfil,
    facebook_page_id, endereco_perfil}}``. Senha e token são recusados."""
    try:
        with session_scope() as session:
            servico.configurar(session, conta_id, _corpo(dados))
            conta = servico.obter_conta(session, conta_id)
            return servico.situacao(session, conta, transporte=transporte, consultar=False)
    except ServiceError as exc:
        raise _erro(exc) from exc


@router.post("/contas/{conta_id}/integracao/conectar")
def conectar(conta_id: str, dados: _Corpo = None) -> dict[str, Any]:
    """Link para o dono autorizar a conta na própria rede (abre numa aba nova)."""
    corpo = _corpo(dados)
    try:
        with session_scope() as session:
            link = servico.link_para_conectar(session, conta_id, retorno=corpo.get("retorno"),
                                              transporte=transporte)  # fmt: skip
    except NaoSuportado as exc:
        raise HTTPException(400, str(exc)) from exc
    except ServiceError as exc:
        raise _erro(exc) from exc
    return {"link": link, "explicacao": "Abra o link, entre na rede com a conta do projeto e "
            "aceite. Depois volte aqui e clique em 'Atualizar'."}  # fmt: skip


@router.get("/integracoes/youtube/retorno", response_class=HTMLResponse)
def youtube_retorno(state: str = "", code: str = "", error: str = "") -> HTMLResponse:
    """Para onde o Google manda o dono depois de autorizar o canal."""
    from fabrica.integracoes.youtube import concluir_autorizacao

    if error or not code:
        texto = ("A autorização não foi concluída" + (f" ({escape(error)})" if error else "")
                 + ". Volte ao painel e clique em 'Conectar' de novo.")  # fmt: skip
    else:
        try:
            concluir_autorizacao(state, code, transporte)
            texto = "Canal do YouTube conectado. Pode fechar esta aba e voltar ao painel."
        except ServiceError as exc:
            texto = escape(segredos.limpar_texto(str(exc)))
    return HTMLResponse(f"<!doctype html><meta charset='utf-8'><title>Fábrica</title>"
                        f"<body style='font-family:sans-serif;background:#111;color:#eee;"
                        f"padding:3em'><p>{texto}</p></body>")  # fmt: skip


# ---------------------------------------------------------------- sincronizar


@router.post("/contas/{conta_id}/sincronizar")
def sincronizar_conta(conta_id: str, dados: _Corpo = None) -> dict[str, Any]:
    limite = int(_corpo(dados).get("limite") or 30)
    try:
        return servico.sincronizar_conta(conta_id, limite=limite, transporte=transporte)
    except ServiceError as exc:
        raise _erro(exc) from exc


@router.post("/projetos/{slug}/sincronizar")
def sincronizar_projeto(slug: str) -> list[dict[str, Any]]:
    with session_scope() as session:
        _projeto(session, slug)
    return servico.sincronizar_tudo(slug, transporte=transporte)


@router.post("/integracoes/sincronizar")
def sincronizar_tudo() -> list[dict[str, Any]]:
    return servico.sincronizar_tudo(transporte=transporte)


@router.get("/integracoes/agendador")
def agendador_situacao() -> dict[str, Any]:
    return agendador.situacao()


@router.post("/integracoes/agendador")
def agendador_ligar(dados: _Corpo = None) -> dict[str, Any]:
    """``{"a_cada_horas": 6}`` liga; ``0`` desliga. Só roda com a fábrica aberta."""
    horas = _corpo(dados).get("a_cada_horas", 0)
    if isinstance(horas, bool) or not isinstance(horas, int | float) or horas < 0:
        raise HTTPException(400, "a_cada_horas: use um número de horas (0 desliga)")
    try:
        return agendador.ligar(float(horas)) if horas else agendador.desligar()
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc


# ---------------------------------------------------------------- números


@router.get("/contas/{conta_id}/numeros")
def numeros_da_conta(conta_id: str) -> dict[str, Any]:
    try:
        with session_scope() as session:
            return servico.numeros_da_conta(session, servico.obter_conta(session, conta_id))
    except ServiceError as exc:
        raise _erro(exc) from exc


@router.get("/projetos/{slug}/numeros")
def numeros_do_projeto(slug: str, por: str = "conta") -> dict[str, Any]:
    """Somas por ``conta`` · ``campanha`` · ``oferta`` · ``formato`` · ``trabalho`` · ``lote``."""
    try:
        with session_scope() as session:
            return servico.resumo(session, _projeto(session, slug), por)
    except ServiceError as exc:
        raise _erro(exc) from exc


@router.get("/publicacoes/{pub_id}")
def publicacao(pub_id: str) -> dict[str, Any]:
    try:
        with session_scope() as session:
            pub = servico.obter_publicacao(session, pub_id)
            conta = servico.obter_conta(session, pub.conta_id)
            numeros = servico.numeros_da_conta(session, conta)
            item = next((p for p in numeros["publicacoes"] if p["id"] == pub.id), None)
            base = item or servico.publicacao_dict(pub)
            return base | {"serie": servico.serie_dict(session, pub.id),
                           "mediana_da_conta": numeros["mediana_visualizacoes"]}
    except ServiceError as exc:
        raise _erro(exc) from exc


@router.get("/trabalhos/{job_id}/publicacoes")
def publicacoes_do_trabalho(job_id: str) -> list[dict[str, Any]]:
    with session_scope() as session:
        return servico.publicacoes_do_trabalho(session, job_id)


@router.get("/projetos/{slug}/publicacoes/pendentes")
def publicacoes_pendentes(slug: str) -> list[dict[str, Any]]:
    with session_scope() as session:
        return servico.publicacoes_pendentes(session, _projeto(session, slug))


# ---------------------------------------------------------------- publicações


@router.post("/publicacoes", status_code=201)
def registrar(dados: _Corpo = None) -> dict[str, Any]:
    """O dono colou o link: ``{conta_id*, endereco*, job_id, publicado_em, ler_agora=true}``."""
    corpo = _corpo(dados)
    try:
        with session_scope() as session:
            pub = servico.registrar(session, str(corpo.get("conta_id") or ""),
                                    str(corpo.get("endereco") or ""),
                                    job_id=corpo.get("job_id") or None,
                                    publicado_em=_data(corpo.get("publicado_em"), "publicado_em"),
                                    titulo=str(corpo.get("titulo") or ""))  # fmt: skip
            pub_id, conta_id = pub.id, pub.conta_id
    except ServiceError as exc:
        raise _erro(exc) from exc
    aviso = ""
    if corpo.get("ler_agora", True):
        resultado = servico.sincronizar_conta(conta_id, limite=10, transporte=transporte)
        aviso = resultado.get("erro") or ""
    with session_scope() as session:
        pub = servico.obter_publicacao(session, pub_id)
        return servico.publicacao_dict(pub) | {"aviso_leitura": aviso,
                                               "serie": servico.serie_dict(session, pub_id)}


@router.post("/publicacoes/{pub_id}/numeros", status_code=201)
def digitar_numeros(pub_id: str, dados: _Corpo = None) -> dict[str, Any]:
    """Números digitados (Kwai, Shopee Vídeo): ``{visualizacoes, curtidas, comentarios,
    compartilhamentos, salvos, medido_em}``."""
    try:
        with session_scope() as session:
            servico.anotar_numeros(session, pub_id, _corpo(dados))
            return {"serie": servico.serie_dict(session, pub_id)}
    except ServiceError as exc:
        raise _erro(exc) from exc


@router.post("/publicacoes/pedir", status_code=201)
def pedir(dados: _Corpo = None) -> dict[str, Any]:
    """Pede a publicação de um vídeo pronto: ``{job_id*, conta_id*, legenda, titulo, hashtags,
    link, selo_ia=true, publicidade=true, horario, rascunho=false}``. Nasce esperando a
    aprovação do dono."""
    corpo = _corpo(dados)
    extras = sorted(set(corpo) - {"job_id", "conta_id", "legenda", "titulo", "hashtags", "link",
                                  "selo_ia", "publicidade", "horario", "rascunho"})
    if extras:
        raise HTTPException(400, f"campos desconhecidos: {', '.join(extras)}")
    hashtags = corpo.get("hashtags")
    if isinstance(hashtags, str):
        hashtags = hashtags.split()
    try:
        with session_scope() as session:
            pub = servico.pedir(
                session, job_id=str(corpo.get("job_id") or ""),
                conta_id=str(corpo.get("conta_id") or ""), legenda=corpo.get("legenda"),
                titulo=str(corpo.get("titulo") or ""), hashtags=hashtags, link=corpo.get("link"),
                selo_ia=bool(corpo.get("selo_ia", True)),
                publicidade=bool(corpo.get("publicidade", True)),
                horario=_data(corpo.get("horario"), "horario"),
                rascunho=bool(corpo.get("rascunho", False)))  # fmt: skip
            return servico.publicacao_dict(pub)
    except ServiceError as exc:
        raise _erro(exc) from exc


@router.post("/publicacoes/{pub_id}/aprovar")
def aprovar(pub_id: str, dados: _Corpo = None) -> dict[str, Any]:
    quem = str(_corpo(dados).get("quem") or "dono")
    try:
        with session_scope() as session:
            return servico.publicacao_dict(servico.aprovar(session, pub_id, quem=quem))
    except ServiceError as exc:
        raise _erro(exc) from exc


@router.post("/publicacoes/{pub_id}/enviar")
def enviar(pub_id: str) -> dict[str, Any]:
    """Manda a publicação aprovada para a rede (ou para a pasta pronta, se a conta é manual)."""
    try:
        with session_scope() as session:
            pub = servico.enviar(session, pub_id, transporte=transporte)
            return servico.publicacao_dict(pub)
    except ServiceError as exc:
        # a falha fica registrada na publicação (estado "falhou"): grava antes de responder
        if not isinstance(exc, servico.EstadoInvalido):
            with session_scope() as session:
                pub = session.get(servico.Publicacao, pub_id)
                if pub is not None and pub.estado == "aprovada":
                    pub.estado, pub.erro = "falhou", segredos.limpar_texto(str(exc))
        raise _erro(exc) from exc


@router.post("/publicacoes/{pub_id}/cancelar")
def cancelar(pub_id: str) -> dict[str, Any]:
    try:
        with session_scope() as session:
            return servico.publicacao_dict(servico.cancelar(session, pub_id))
    except ServiceError as exc:
        raise _erro(exc) from exc


# ---------------------------------------------------------------- vendas


@router.post("/projetos/{slug}/vendas/importar")
async def importar_vendas(slug: str, arquivo: UploadFile = File(...),
                          plataforma: str = Form("shopee")) -> dict[str, Any]:  # fmt: skip
    """Relatório de pedidos/comissões baixado da plataforma (CSV)."""
    conteudo = await arquivo.read()
    if len(conteudo) > 50 * 1024 * 1024:
        raise HTTPException(400, "arquivo grande demais (máximo 50 MB)")
    try:
        with session_scope() as session:
            return vendas.importar_csv(session, _projeto(session, slug), plataforma, conteudo,
                                       arquivo.filename or "")  # fmt: skip
    except ServiceError as exc:
        raise _erro(exc) from exc


@router.get("/projetos/{slug}/vendas")
def listar_vendas(slug: str) -> list[dict[str, Any]]:
    with session_scope() as session:
        return vendas.listar(session, _projeto(session, slug))


@router.post("/projetos/{slug}/vendas/shopee")
def sincronizar_vendas_shopee(slug: str, dados: _Corpo = None) -> dict[str, Any]:
    """Puxa vendas e comissões pela API oficial do afiliado Shopee (``{"dias": 30}``)."""
    dias = int(_corpo(dados).get("dias") or 30)
    try:
        with session_scope() as session:
            return vendas.sincronizar_shopee(
                session, _projeto(session, slug),
                desde=datetime.now(UTC) - timedelta(days=max(1, min(dias, 90))),
                transporte=transporte)  # fmt: skip
    except ServiceError as exc:
        raise _erro(exc) from exc


agendador.iniciar_se_configurado()
