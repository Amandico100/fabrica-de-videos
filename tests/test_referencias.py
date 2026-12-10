"""Biblioteca de referências do projeto: enviar, listar, renomear, apagar, limite e agrupamento."""

from __future__ import annotations

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from fabrica import referencias, services
from fabrica.api import app
from fabrica.db import session_scope
from fabrica.media import ffmpeg


@pytest.fixture
def api() -> TestClient:
    return TestClient(app)


@pytest.fixture(scope="module")
def foto(clipe_sintetico: Path, tmp_path_factory: pytest.TempPathFactory) -> Path:
    return ffmpeg.frame_at(clipe_sintetico, tmp_path_factory.mktemp("ref") / "jaqueta.png", t=1.0)


def _projeto(api: TestClient, nome: str = "Loja da Ana") -> str:
    return api.post("/api/projetos", json={"nome": nome}).json()["slug"]


def _enviar(api: TestClient, slug: str, foto: Path, tipo: str, nome: str = ""):
    with foto.open("rb") as handle:
        return api.post(
            f"/api/projetos/{slug}/referencias",
            data={"tipo": tipo, "nome": nome},
            files={"imagem": (foto.name, handle, "image/png")},
        )


def test_crud_pela_api(api: TestClient, foto: Path):
    slug = _projeto(api)
    criada = _enviar(api, slug, foto, "roupa", "Jaqueta jeans")
    assert criada.status_code == 201, criada.text
    ref = criada.json()
    assert ref["tipo"] == "roupa" and ref["nome"] == "Jaqueta jeans" and ref["url"]
    assert api.get(ref["url"]).status_code == 200
    sem_nome = _enviar(api, slug, foto, "cenario").json()
    assert sem_nome["nome"] == "jaqueta"  # nome do arquivo

    lista = api.get(f"/api/projetos/{slug}/referencias").json()
    assert lista["limite"] == 30 and "objeto" in lista["tipos"]
    assert {r["id"] for r in lista["referencias"]} == {ref["id"], sem_nome["id"]}

    renomeada = api.patch(f"/api/referencias/{ref['id']}", json={"nome": "Jaqueta azul"})
    assert renomeada.status_code == 200 and renomeada.json()["nome"] == "Jaqueta azul"
    assert api.patch(f"/api/referencias/{ref['id']}", json={"nome": ""}).status_code == 422

    assert api.delete(f"/api/referencias/{ref['id']}").json() == {"removido": ref["id"]}
    assert api.delete(f"/api/referencias/{ref['id']}").status_code == 404
    restantes = api.get(f"/api/projetos/{slug}/referencias").json()["referencias"]
    assert [r["id"] for r in restantes] == [sem_nome["id"]]
    assert api.get("/api/projetos/nao-existe/referencias").status_code == 404


def test_tipo_invalido_e_pedido_de_outro_site(api: TestClient, foto: Path):
    slug = _projeto(api)
    ruim = _enviar(api, slug, foto, "sapato")
    assert ruim.status_code == 400 and "tipo de referência inválido" in ruim.json()["detail"]
    with foto.open("rb") as handle:
        de_fora = api.post(
            f"/api/projetos/{slug}/referencias",
            data={"tipo": "roupa"},
            files={"imagem": (foto.name, handle, "image/png")},
            headers={"Origin": "https://site-estranho.example"},
        )
    assert de_fora.status_code == 403


def test_limite_de_30_por_projeto(api: TestClient, foto: Path):
    slug = _projeto(api)
    with session_scope() as session:
        project = services.get_project(session, slug)
        for i in range(30):
            referencias.adicionar(session, project, "objeto", foto, f"objeto {i}")
    cheia = _enviar(api, slug, foto, "objeto")
    assert cheia.status_code == 400 and "30 referências" in cheia.json()["detail"]
    # outro projeto não é afetado
    assert _enviar(api, _projeto(api, "Outro projeto"), foto, "objeto").status_code == 201


def test_agrupar_por_papel(foto: Path):
    with session_scope() as session:
        a = services.create_project(session, "Projeto A")
        b = services.create_project(session, "Projeto B")
        roupa = referencias.adicionar(session, a, "roupa", foto, "Vestido")
        cenario = referencias.adicionar(session, a, "cenario", foto, "Praia")
        objeto = referencias.adicionar(session, a, "objeto", foto, "Xícara")
        de_b = referencias.adicionar(session, b, "roupa", foto, "Terno")
        grupos = referencias.agrupar_por_papel(
            session, [roupa.id, cenario.id, objeto.id], project_id=a.id
        )
        assert set(grupos) == {"roupa", "cenario", "objeto"}
        assert grupos["roupa"][0]["artifact"] == roupa.artifact_id
        assert grupos["roupa"][0]["nome"] == "Vestido"
        assert Path(grupos["cenario"][0]["path"]).is_file()
        with pytest.raises(services.ServiceError, match="outro projeto"):
            referencias.agrupar_por_papel(session, [de_b.id], project_id=a.id)
        with pytest.raises(services.ServiceError, match="não existe"):
            referencias.agrupar_por_papel(session, ["ref_inexistente"])
        with pytest.raises(services.ServiceError, match="inválido"):
            referencias.adicionar(session, a, "sapato", foto)
