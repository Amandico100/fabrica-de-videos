"""Rotas da inteligência de mercado. Incluídas em `fabrica.api` com `include_router`.

GET  /api/inteligencia/fontes                    situação de cada fonte (prova de acesso)
GET  /api/inteligencia/descobertas               filtros: tipo, pais, nicho, dia, estado, fonte
GET  /api/inteligencia/ranking                   produtos em alta, vídeos para modelar, nichos
GET  /api/inteligencia/resumo                    tela inicial: 3 nichos, 5 produtos, 5 vídeos
POST /api/inteligencia/varrer                    começa uma varredura (em segundo plano)
GET  /api/inteligencia/varreduras                as últimas varreduras e o agendador
POST /api/inteligencia/descobertas/{id}/modelar  {projeto, baixar?} → entra no projeto
POST /api/inteligencia/descobertas/{id}/descartar {desfazer?}
GET  /api/inteligencia/miniaturas/{id}           a miniatura guardada em dados/
GET  /api/inteligencia/perfis   POST /api/inteligencia/perfis {endereco, pais?, nicho?, motivo?}
DELETE /api/inteligencia/perfis/{id}            deixar de seguir (o histórico fica)
POST /api/inteligencia/sugestoes {provedor?, pais?}   GET /api/inteligencia/sugestoes
"""

from __future__ import annotations

import contextlib
import threading
from typing import Annotated, Any

from fastapi import APIRouter, Body, HTTPException
from fastapi.responses import FileResponse

from fabrica import coleta, services
from fabrica.config import get_settings
from fabrica.db import session_scope
from fabrica.inteligencia import agendador, descobertas, fontes, sinais, sugestoes, varredura
from fabrica.inteligencia.modelos import Descoberta

router = APIRouter(prefix="/api/inteligencia", tags=["inteligência"])
_Corpo = Annotated[dict[str, Any] | None, Body()]


def _erro(exc: Exception) -> HTTPException:
    texto = str(exc)
    return HTTPException(404 if "não existe" in texto else 400, texto)


@router.get("/fontes")
def listar_fontes() -> dict[str, Any]:
    return {"fontes": [fontes.fonte_dict(f) for f in fontes.FONTES],
            "agendador": agendador.situacao()}  # fmt: skip


@router.get("/descobertas")
def listar_descobertas(
    tipo: str | None = None, pais: str | None = None, nicho: str | None = None,
    dia: str | None = None, estado: str | None = None, fonte: str | None = None,
    limite: int = 100,
) -> list[dict[str, Any]]:  # fmt: skip
    try:
        return descobertas.listar(tipo=tipo, pais=pais, nicho=nicho, dia=dia, estado=estado,
                                  fonte=fonte, limite=max(1, min(limite, 500)))  # fmt: skip
    except services.ServiceError as exc:
        raise _erro(exc) from exc


@router.get("/ranking")
def ver_ranking(pais: str | None = None, nicho: str | None = None,
                limite: int = 30) -> dict[str, Any]:  # fmt: skip
    return sinais.ranking(pais=pais, nicho=nicho, limite=max(1, min(limite, 200)))


@router.get("/resumo")
def ver_resumo() -> dict[str, Any]:
    """Tela inicial: até 3 nichos, 5 produtos em alta e 5 vídeos para modelar (o que ainda
    vale), cada um com ``motivo`` e ``acao``; mais a última varredura e as fontes."""
    return sinais.resumo()


@router.post("/varrer", status_code=202)
def varrer(dados: _Corpo = None) -> dict[str, Any]:
    dados = dados or {}
    if varredura.rodando():
        raise HTTPException(409, "Já há uma varredura rodando. Espere ela terminar.")
    paises = dados.get("paises") or list(varredura.PAISES_PADRAO)
    fontes_ids = dados.get("fontes") or None

    def rodar() -> None:
        # O resultado (ou o erro) fica no registro da varredura.
        with contextlib.suppress(Exception):
            varredura.varrer(
                fontes_ids=fontes_ids, paises=paises, origem="painel",
                todos_os_perfis=bool(dados.get("todos_os_perfis")),
            )

    threading.Thread(target=rodar, daemon=True, name="inteligencia-varrer").start()
    return {"ok": True, "mensagem": "Varredura começou. Leva alguns minutos; acompanhe em "
            "/api/inteligencia/varreduras."}  # fmt: skip


@router.get("/varreduras")
def listar_varreduras(limite: int = 10) -> dict[str, Any]:
    return {"rodando": varredura.rodando(), "agendador": agendador.situacao(),
            "varreduras": varredura.ultimas_varreduras(max(1, min(limite, 50)))}  # fmt: skip


@router.post("/descobertas/{descoberta_id}/modelar")
def modelar(descoberta_id: str, dados: _Corpo = None) -> dict[str, Any]:
    dados = dados or {}
    projeto = str(dados.get("projeto") or "").strip()
    if not projeto:
        raise HTTPException(400, "Diga em qual projeto (campo 'projeto') esta descoberta entra.")
    try:
        return descobertas.quero_modelar(descoberta_id, projeto, baixar=bool(dados.get("baixar")))
    except (services.ServiceError, coleta.ColetaError) as exc:
        raise _erro(exc) from exc


@router.post("/descobertas/{descoberta_id}/descartar")
def descartar(descoberta_id: str, dados: _Corpo = None) -> dict[str, Any]:
    try:
        return descobertas.descartar(descoberta_id, desfazer=bool((dados or {}).get("desfazer")))
    except services.ServiceError as exc:
        raise _erro(exc) from exc


@router.get("/miniaturas/{descoberta_id}")
def miniatura(descoberta_id: str) -> FileResponse:
    with session_scope() as session:
        d = session.get(Descoberta, descoberta_id)
        relativo = d.miniatura_arquivo if d else ""
    base = get_settings().data_dir.resolve()
    caminho = (base / relativo).resolve() if relativo else None
    if not caminho or not caminho.is_file() or base not in caminho.parents:
        raise HTTPException(404, "miniatura não guardada para esta descoberta")
    return FileResponse(caminho, media_type="image/jpeg")


@router.get("/perfis")
def listar_perfis() -> list[dict[str, Any]]:
    with session_scope() as session:
        return varredura.perfis_dict(session)


@router.delete("/perfis/{perfil_id}")
def deixar_de_seguir(perfil_id: str) -> dict[str, Any]:
    """Deixa de seguir: some da lista, a varredura não lê mais e os vídeos dele saem do
    ranking. O histórico fica; seguir de novo (POST /perfis com o mesmo endereço) reativa."""
    try:
        return varredura.deixar_de_seguir(perfil_id)
    except varredura.VarreduraError as exc:
        raise HTTPException(404, str(exc)) from exc


@router.post("/perfis", status_code=201)
def vigiar(dados: _Corpo = None) -> dict[str, Any]:
    dados = dados or {}
    try:
        pid = varredura.vigiar(
            str(dados.get("endereco") or ""),
            pais=str(dados.get("pais") or "BR"),
            nicho=str(dados.get("nicho") or ""),
            motivo=str(dados.get("motivo") or ""),
        )
    except (coleta.ColetaError, varredura.VarreduraError) as exc:
        raise HTTPException(400, str(exc)) from exc
    return {"id": pid}


@router.post("/sugestoes")
def gerar_sugestoes(dados: _Corpo = None) -> dict[str, Any]:
    dados = dados or {}
    try:
        return sugestoes.sugerir(provedor=dados.get("provedor"), pais=dados.get("pais"))
    except sugestoes.SugestaoError as exc:
        raise HTTPException(400, str(exc)) from exc


@router.get("/sugestoes")
def listar_sugestoes(limite: int = 5) -> list[dict[str, Any]]:
    return sugestoes.ultimas(max(1, min(limite, 20)))
