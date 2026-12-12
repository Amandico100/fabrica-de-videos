"""Rotas /api/blocos/* (fatia F6): listas, plano, variações e criação (1 ou lote de N), pelo
mesmo caminho de POST /api/trabalhos. Sem rede e sem rodar ffmpeg de verdade."""

from __future__ import annotations

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from fabrica import artifacts, ofertas, procedencia, services
from fabrica.api import app
from fabrica.config import get_settings
from fabrica.db import Evidence, Job, session_scope
from fabrica.media import ffmpeg


@pytest.fixture
def api() -> TestClient:
    return TestClient(app)


def _foto(destino: Path, fonte: str = "smptebars") -> Path:
    ffmpeg._ffmpeg("-f", "lavfi", "-i", f"{fonte}=size=120x200:rate=1", "-frames:v", "1",
                   str(destino))  # fmt: skip
    return destino


def _projeto_com_oferta(tmp_path: Path) -> tuple[str, str, str]:
    """(projeto, oferta, imagem do projeto)."""
    with session_scope() as session:
        projeto = services.create_project(session, "Blocos API")
        oferta = ofertas.criar(session, projeto, {"nome": "Garrafa", "tipo": "produto_fisico"})
        ofertas.adicionar_material(session, oferta.id, _foto(tmp_path / "g.png"),
                                   origem="proprio")  # fmt: skip
        art = artifacts.put_file(session, _foto(tmp_path / "selo.png", "testsrc2"))
        procedencia.registrar(session, art, projeto=projeto.id, de="biblioteca",
                              referencia=False, evidencia=Evidence.EXTERNAL)  # fmt: skip
        return projeto.id, oferta.id, art.id


def _entradas(oferta: str, imagem: str | None = None) -> dict:
    saida = {"produto": oferta, "titulo": "3 motivos", "motivo1": "Gelada",
             "motivo2": "Não vaza", "motivo3": "Cabe na bolsa"}  # fmt: skip
    return saida | ({"imagem1": imagem} if imagem else {})


def test_listas_de_formatos_e_tipos(api: TestClient):
    pasta = get_settings().data_dir / "formatos"
    pasta.mkdir(parents=True)
    (pasta / "ruim.yaml").write_text("id: ruim\nblocos: 3\n", encoding="utf-8")
    formatos = api.get("/api/blocos/formatos").json()
    por_arquivo = {f["arquivo"]: f for f in formatos}
    ruim = por_arquivo["ruim.yaml"]
    assert ruim["valido"] is False and "blocos" in ruim["erro"]
    tres = por_arquivo["tres_motivos.yaml"]
    assert tres["valido"] and tres["pronto"] and tres["erro"] is None
    assert {e["id"] for e in tres["entradas"]} >= {"produto", "titulo", "motivo1"}
    assert tres["exemplo"]["titulo"] and tres["variar"]["ordem"] is True
    tipos = api.get("/api/blocos/tipos").json()
    por_id = {t["id"]: t for t in tipos["tipos"]}
    assert por_id["cartela_de_texto"]["construido"] and por_id["cartela_de_texto"]["campos"]
    assert "fala_para_camera" in por_id and "neon" in tipos["opcoes"]["legenda"]
    cartoes = {c["id"]: c for c in api.get("/api/formatos").json()}
    assert cartoes["blocos.tres_motivos"]["familia"] == "blocos"
    assert cartoes["produto_narrado"]["familia"] == "motor"


def test_plano_confere_sem_criar_e_junta_os_erros(api: TestClient):
    resposta = api.post("/api/blocos/plano", json={
        "formato": "tres_motivos", "entradas": _entradas("ofr_X")})  # fmt: skip
    assert resposta.status_code == 200, resposta.text
    corpo = resposta.json()
    assert corpo["pronto_para_criar"] and corpo["pendentes"] == []
    assert corpo["blocos"] == ["titulo", "motivo1", "motivo2", "motivo3", "chamada"]
    assert corpo["duracao_s"] == 13.5 and corpo["combinacoes"] > 10
    assert corpo["estimativa"]["calculada"] and corpo["estimativa"]["usd"] == 0
    ruim = api.post("/api/blocos/plano", json={"formato": "tres_motivos", "entradas": {}})
    assert ruim.status_code == 400
    assert "falta 'Produto" in ruim.json()["detail"] and "Motivo 3" in ruim.json()["detail"]
    assert api.post("/api/blocos/plano", json={"formato": "nada"}).status_code == 400
    with session_scope() as session:
        assert session.query(Job).count() == 0


def test_plano_com_projeto_confere_os_arquivos_no_motor(api: TestClient, tmp_path):
    projeto, oferta, imagem = _projeto_com_oferta(tmp_path)
    ok = api.post("/api/blocos/plano", json={
        "formato": "tres_motivos", "entradas": _entradas(oferta, imagem), "projeto": projeto,
    }).json()  # fmt: skip
    assert ok["estimativa"]["fonte"] == "motor" and ok["estimativa"]["conferencia"]["ok"]
    assert ok["estimativa"]["usd"] == 0
    falta = api.post("/api/blocos/plano", json={
        "formato": "tres_motivos", "entradas": _entradas(oferta, "art_nada"), "projeto": projeto,
    }).json()  # fmt: skip
    assert falta["estimativa"]["conferencia"]["ok"] is False
    assert "não existe no depósito" in falta["estimativa"]["conferencia"]["erro"]
    with session_scope() as session:
        assert session.query(Job).count() == 0  # a estimativa desfaz tudo


def test_variacoes(api: TestClient):
    plano = api.post("/api/blocos/plano", json={
        "formato": "tres_motivos", "entradas": _entradas("ofr_X")}).json()["plano"]  # fmt: skip
    corpo = api.post("/api/blocos/variacoes", json={"plano": plano, "n": 4, "semente": 3}).json()
    assert corpo["semente"] == 3 and corpo["n"] == 4 and len(corpo["planos"]) == 4
    assert corpo == api.post("/api/blocos/variacoes",
                             json={"plano": plano, "n": 4, "semente": 3}).json()
    assert all(p["variacao"]["resumo"] for p in corpo["planos"])
    ruim = api.post("/api/blocos/variacoes", json={"plano": {"blocos": []}, "n": 2})
    assert ruim.status_code == 400 and "pelo menos um bloco" in ruim.json()["detail"]


def test_cria_lote_de_variacoes_pelo_caminho_de_sempre(api: TestClient, tmp_path):
    projeto, oferta, imagem = _projeto_com_oferta(tmp_path)
    resposta = api.post("/api/blocos/trabalhos", json={
        "projeto": projeto, "formato": "tres_motivos", "entradas": _entradas(oferta, imagem),
        "n": 3, "semente": 5, "iniciar": False, "qualidade": "rascunho",
    })  # fmt: skip
    assert resposta.status_code == 201, resposta.text
    corpo = resposta.json()
    assert len(corpo["trabalhos"]) == 3 and corpo["lote_id"]
    assert [v["indice"] for v in corpo["variacoes"]] == [1, 2, 3]
    with session_scope() as session:
        jobs = [session.get(Job, i) for i in corpo["trabalhos"]]
        assert {j.recipe for j in jobs} == {"blocos"}
        assert {j.params["lote"] for j in jobs} == {corpo["lote_id"]}
        assert [j.params["versao_lote"] for j in jobs] == [1, 2, 3]
        planos = [j.params["plano"] for j in jobs]
        assert len({str(p["blocos"]) for p in planos}) == 3
        assert all(p["global"]["qualidade"] == "rascunho" for p in planos)
        assert all(j.padroes is not None for j in jobs)  # fotografia dos padrões gravada
        assert "final/montar-blocos" in {t.key for t in jobs[0].tasks}
    assert len(corpo["lote"]) == 3  # o detalhe do trabalho mostra as versões irmãs


def test_criar_tudo_ou_nada_e_recusas_claras(api: TestClient, tmp_path):
    projeto, oferta, _ = _projeto_com_oferta(tmp_path)
    ruim = api.post("/api/blocos/trabalhos", json={
        "projeto": projeto, "formato": "tres_motivos",
        "entradas": _entradas(oferta, "art_nada"), "n": 2, "iniciar": False,
    })  # fmt: skip
    assert ruim.status_code == 400 and "não existe no depósito" in ruim.json()["detail"]
    pendente = api.post("/api/blocos/trabalhos", json={
        "projeto": projeto, "iniciar": False,
        "plano": {"blocos": [{"tipo": "cena_gerada", "duracao_s": 2,
                              "fonte": {"roteiro": "Uma cena"}}]},
    })  # fmt: skip
    assert pendente.status_code == 400 and "ainda não foi construído" in pendente.json()["detail"]
    ambos = api.post("/api/blocos/trabalhos", json={"projeto": projeto, "iniciar": False})
    assert ambos.status_code == 400 and "formato" in ambos.json()["detail"]
    with session_scope() as session:
        assert session.query(Job).count() == 0
