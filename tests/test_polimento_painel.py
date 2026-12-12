"""Polimento do painel para a demonstração (12/12/2026): campos de leitura que o painel usa
para rotular o vídeo feito com material de terceiros fora da aba Campanhas e para mostrar
"na fila da placa" no trabalho que espera a placa alugada.

Nada de rede nem de gasto: montagem local e copy de modelo.
"""

from __future__ import annotations

import logging

import pytest
from fastapi.testclient import TestClient

import fabrica.api as api_mod
from fabrica import campanhas, engine, ofertas, services
from fabrica.db import Status, session_scope
from fabrica.media import ffmpeg
from fabrica.placa.sessao import NA_FILA


@pytest.fixture
def api() -> TestClient:
    return TestClient(api_mod.app)


@pytest.fixture
def fila(monkeypatch: pytest.MonkeyPatch) -> list[str]:
    enviados: list[str] = []
    monkeypatch.setattr(api_mod.runner, "submit", lambda job_id: enviados.append(job_id) or True)
    return enviados


PEQUENO = {"largura": 216, "altura": 384, "fps": 15}


def _oferta(slug_ou_projeto, origem: str, tmp_path, segundos: float) -> str:
    with session_scope() as session:
        projeto = services.get_project(session, slug_ou_projeto)
        oferta = ofertas.criar(session, projeto, {
            "nome": f"Mop {origem}", "tipo": "produto_fisico", "preco_brl": 49.9,
            "pode_dizer": ["Limpa sem abaixar", "Seca rápido"]})  # fmt: skip
        clipe = ffmpeg.synth_test_clip(tmp_path / f"{origem}.mp4", seconds=segundos, cuts=1)
        ofertas.adicionar_material(session, oferta.id, clipe, origem=origem)
        return oferta.id


def _lote(api: TestClient, slug: str, oferta_id: str, **corpo) -> dict:
    campanha = api.post(f"/api/projetos/{slug}/campanhas", json={
        "oferta_id": oferta_id, "formato": "produto_narrado",
        "params": {"narracao": "sem", "aprovar_copy": False, **PEQUENO}}).json()  # fmt: skip
    resposta = api.post(f"/api/campanhas/{campanha['id']}/lotes",
                        json={"confirmar": True, "teto_usd": 1, **corpo})  # fmt: skip
    assert resposta.status_code == 201, resposta.text
    return resposta.json()


def test_video_de_loja_com_material_de_terceiros_vem_marcado_fora_da_campanha(
    api, fila, tmp_path
):
    """Antes: na Produção, nos vídeos recentes e na página do vídeo, o vídeo de loja feito
    com foto/vídeo de outra loja aparecia só como "Montagem / Pronto"."""
    slug = api.post("/api/projetos", json={"nome": "Casa polimento"}).json()["slug"]
    marcas = {}
    for origem, segundos in (("terceiros", 4.0), ("proprio", 4.5)):
        lote = _lote(api, slug, _oferta(slug, origem, tmp_path, segundos), quantidade=1)
        job_id = lote["itens"][0]["job_id"]
        antes = api.get(f"/api/trabalhos/{job_id}").json()
        assert antes["material_terceiros"] is None  # ainda sem vídeo pronto
        assert engine.run_job(job_id) == Status.DONE
        marcas[origem] = job_id
    lista = {t["id"]: t for t in api.get("/api/trabalhos", params={"projeto": slug}).json()}
    assert lista[marcas["terceiros"]]["material_terceiros"] is True
    assert lista[marcas["proprio"]]["material_terceiros"] is False
    detalhe = api.get(f"/api/trabalhos/{marcas['terceiros']}").json()
    assert detalhe["material_terceiros"] is True


def test_trabalho_esperando_a_placa_mostra_o_aviso_da_fila(api, fila, monkeypatch):
    """O aviso "na fila da placa alugada" ia só para o registro: agora o trabalho que espera
    a vez traz o texto em `fila_placa`; ao pegar a placa (outra linha da placa) ele some."""
    slug = api.post("/api/projetos", json={"nome": "Fila placa"}).json()["slug"]
    criado = api.post("/api/trabalhos", json={
        "projeto": slug, "receita": "copy_loja",
        "params": {"produto": "Mop", "beneficios": "Limpa sem abaixar"}})  # fmt: skip
    assert criado.status_code == 201, criado.text
    job_id = criado.json()["id"]
    monkeypatch.setattr(api_mod.runner, "_atual", job_id)
    monkeypatch.setattr(api_mod.runner, "_active", {job_id})
    log_placa = logging.getLogger("fabrica.placa")

    assert api.get(f"/api/trabalhos/{job_id}").json()["fila_placa"] is None
    log_placa.info(NA_FILA)
    for corpo in (api.get(f"/api/trabalhos/{job_id}").json(),
                  next(t for t in api.get("/api/trabalhos").json() if t["id"] == job_id)):
        assert corpo["fila_placa"] == NA_FILA
        assert "nada cobrado" in corpo["fila_placa"]
    log_placa.info("máquina ligada: começando")  # pegou a placa
    assert api.get(f"/api/trabalhos/{job_id}").json()["fila_placa"] is None

    # Fora da fila do motor (terminou), o aviso antigo nunca aparece.
    log_placa.info(NA_FILA)
    monkeypatch.setattr(api_mod.runner, "_active", set())
    assert api.get(f"/api/trabalhos/{job_id}").json()["fila_placa"] is None
    api_mod.avisos_placa.esquecer(job_id)
    assert api_mod.avisos_placa.de(job_id) is None


def test_aviso_da_placa_sem_trabalho_rodando_e_ignorado():
    avisos = api_mod.AvisosPlaca(lambda: None)
    avisos.emit(logging.LogRecord("fabrica.placa", logging.INFO, __file__, 1, NA_FILA, None, None))
    assert avisos._avisos == {}


def test_lote_pode_variar_o_estilo_por_video(api, fila, tmp_path):
    """O painel pede "variar entre" estilos mandando um item por vídeo com o estilo dele;
    o motor usa o estilo do item por cima do da campanha."""
    slug = api.post("/api/projetos", json={"nome": "Estilos"}).json()["slug"]
    oferta_id = _oferta(slug, "proprio", tmp_path, 4.0)
    estilos = ["impacto", "neon", "revista"]
    lote = _lote(api, slug, oferta_id,
                 itens=[{"params": {"estilo_visual": e}} for e in estilos])  # fmt: skip
    assert lote["quantidade"] == 3
    with session_scope() as session:
        objeto = campanhas.obter_lote(session, lote["id"])
        usados = [campanhas.pedido_do_item(session, objeto, item)["params"]["estilo_visual"]
                  for item in campanhas.itens(session, objeto)]  # fmt: skip
    assert usados == estilos
