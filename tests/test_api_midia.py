"""Miniaturas, prévias dos formatos e lista de personagens (fabrica/api_midia.py)."""

from __future__ import annotations

import json
import time
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from fabrica.api import app, runner
from fabrica.config import get_settings
from fabrica.media import ffmpeg

SIMULADOS = {"video.replace_character": "simulado", "image.keyframe": "simulado"}


@pytest.fixture
def api() -> TestClient:
    return TestClient(app)


def _esperar(api: TestClient, job_id: str, estados: tuple[str, ...], limite: float = 120) -> dict:
    fim = time.monotonic() + limite
    while time.monotonic() < fim:
        job = api.get(f"/api/trabalhos/{job_id}").json()
        if job["estado"] in estados and not runner.is_active(job_id):
            return job
        time.sleep(0.3)
    raise AssertionError(f"trabalho não chegou a {estados}: {job['estado']}")


def _projeto_com_fonte(api: TestClient, clipe: Path) -> str:
    assert api.post("/api/projetos", json={"nome": "Casa e cozinha"}).status_code == 201
    with clipe.open("rb") as handle:
        fonte = api.post(
            "/api/projetos/casa-e-cozinha/fontes",
            files={"arquivo": ("clipe.mp4", handle, "video/mp4")},
            data={"direitos": "sintetico", "titulo": "Clipe de teste"},
        )
    assert fonte.status_code == 201, fonte.text
    return fonte.json()["id"]


def _e_jpeg(resposta) -> bool:
    cabeca = resposta.content[:3]
    return resposta.headers["content-type"] == "image/jpeg" and cabeca == b"\xff\xd8\xff"


def test_miniatura_da_origem_depois_do_quadro_chave(api: TestClient, clipe_sintetico: Path):
    fonte_id = _projeto_com_fonte(api, clipe_sintetico)
    criado = api.post(
        "/api/trabalhos",
        json={"fonte_id": fonte_id, "params": {"tomadas": [0], "aprovar_quadro": True},
              "provedores": SIMULADOS, "iniciar": False},
    )  # fmt: skip
    assert criado.status_code == 201, criado.text
    job_id = criado.json()["id"]

    # sem nada pronto: quadro do vídeo de origem, rotulado como "origem"
    origem = api.get(f"/api/miniaturas?trabalhos={job_id},job_nao_existe").json()
    assert origem == {job_id: {"url": f"/api/trabalhos/{job_id}/miniatura", "origem": "origem"}}
    foto = api.get(f"/api/trabalhos/{job_id}/miniatura")
    assert foto.status_code == 200 and _e_jpeg(foto)
    assert foto.headers["x-miniatura"] == "origem"
    # cache: o mesmo arquivo serve de novo, sem gerar outro
    assert len(list((get_settings().data_dir / "miniaturas").glob("*.jpg"))) == 1

    # depois de rodar (simulado): parado no portão, a miniatura é o quadro-chave gerado;
    # pronto, é um quadro do vídeo entregue. Nunca mais o vídeo de origem.
    assert api.post(f"/api/trabalhos/{job_id}/continuar").status_code == 200
    job = _esperar(api, job_id, ("aguardando", "concluido"))
    esperado = "video" if job["estado"] == "concluido" else "imagem"
    assert api.get(f"/api/miniaturas?trabalhos={job_id}").json()[job_id]["origem"] == esperado
    foto = api.get(f"/api/trabalhos/{job_id}/miniatura")
    assert foto.status_code == 200 and _e_jpeg(foto) and foto.headers["x-miniatura"] == esperado
    assert len(list((get_settings().data_dir / "miniaturas").glob("*.jpg"))) == 2


def test_miniatura_de_trabalho_inexistente(api: TestClient):
    assert api.get("/api/trabalhos/job_nada/miniatura").status_code == 404


def test_previas_dos_formatos_so_com_etiqueta_e_sem_sair_da_pasta(api: TestClient, tmp_path: Path):
    pasta = get_settings().data_dir / "previas_formatos"
    pasta.mkdir(parents=True)
    ffmpeg.synth_test_clip(pasta / "achadinhos.mp4", seconds=2.0, cuts=0)
    (pasta / "manequim.jpg").write_bytes(b"\xff\xd8\xff\xe0fake")
    (pasta / "mapa.json").write_text(
        json.dumps({"formatos": {
            "achadinhos": {"arquivo": "achadinhos.mp4", "etiqueta": "nosso resultado"},
            "manequim": {"arquivo": "manequim.jpg", "etiqueta": "referência", "legenda": "exemplo"},
            "sem_rotulo": {"arquivo": "manequim.jpg", "etiqueta": ""},
            "sumiu": {"arquivo": "nao_existe.mp4", "etiqueta": "referência"},
            "fuga": {"arquivo": "../fabrica.db", "etiqueta": "referência"},
        }}),
        encoding="utf-8",
    )  # fmt: skip
    mapa = api.get("/api/previas-formatos").json()
    assert set(mapa) == {"achadinhos", "manequim"}
    assert mapa["achadinhos"]["tipo"] == "video"
    assert mapa["achadinhos"]["etiqueta"] == "nosso resultado"
    assert mapa["manequim"] == {
        "url": "/api/previas-formatos/arquivo/manequim.jpg", "tipo": "imagem", "poster": None,
        "etiqueta": "referência", "legenda": "exemplo",
    }  # fmt: skip
    assert api.get(mapa["achadinhos"]["url"]).status_code == 200
    assert api.get("/api/previas-formatos/arquivo/mapa.json").status_code == 404
    assert api.get("/api/previas-formatos/arquivo/..%2Ffabrica.db").status_code == 404


def test_previas_sem_mapa_volta_vazio(api: TestClient):
    assert api.get("/api/previas-formatos").json() == {}


def test_lista_de_todos_os_personagens(api: TestClient, clipe_sintetico: Path, tmp_path: Path):
    imagem = ffmpeg.frame_at(clipe_sintetico, tmp_path / "rosto.png", t=1.0)
    for nome in ("Casa", "Moda"):
        assert api.post("/api/projetos", json={"nome": nome}).status_code == 201
        with imagem.open("rb") as handle:
            r = api.post(
                f"/api/projetos/{nome.lower()}/personagens",
                files={"imagem": ("rosto.png", handle, "image/png")},
                data={"nome": f"Lia {nome}"},
            )
        assert r.status_code == 201, r.text
    lista = api.get("/api/personagens").json()
    assert {(p["nome"], p["projeto_slug"], p["projeto_nome"]) for p in lista} == {
        ("Lia Casa", "casa", "Casa"), ("Lia Moda", "moda", "Moda"),
    }  # fmt: skip
    assert all(p["imagens"] and p["imagens"][0]["url"] for p in lista)
