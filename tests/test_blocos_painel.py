"""O que o painel dos blocos usa além das rotas da F6: o decompositor por rota e por comando,
a estimativa de um plano já pronto, o corte de tomadas pela linha de comando e o custo típico
da ficha. Sem rede e sem nada pago."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from typer.testing import CliRunner

from fabrica import services
from fabrica.api import app
from fabrica.cli import app as cli_app
from fabrica.db import Job, Rights, Source, session_scope


@pytest.fixture
def api() -> TestClient:
    return TestClient(app)


def _fonte(clipe: Path) -> tuple[str, str]:
    """(projeto, fonte) com as 3 tomadas do clipe sintético."""
    with session_scope() as session:
        projeto = services.create_project(session, "Painel Blocos")
        fonte = services.import_source(session, projeto, clipe, rights=Rights.OWN)
        return projeto.id, fonte.id


def _tomadas(fonte_id: str) -> list[tuple[float, float]]:
    with session_scope() as session:
        fonte = session.get(Source, fonte_id)
        return [(s.start, s.end) for s in sorted(fonte.shots, key=lambda s: s.index)]


# ------------------------------------------------------------------ decompositor (rota)


def test_rota_do_decompositor_sugere_um_bloco_por_tomada(api: TestClient, clipe_sintetico):
    projeto, fonte = _fonte(clipe_sintetico)
    resposta = api.post(f"/api/fontes/{fonte}/plano-de-blocos")  # corpo opcional
    assert resposta.status_code == 200, resposta.text
    corpo = resposta.json()
    blocos = corpo["plano"]["blocos"]
    assert len(blocos) == 3 and corpo["fonte_id"] == fonte and corpo["projeto_id"] == projeto
    assert [b["fonte"].get("tomadas") for b in blocos] == [[0], [1], [2]]
    assert all(b["revisar"]["confianca"] in ("alta", "media", "baixa") for b in blocos)
    assert {t["id"] for t in corpo["tipos_permitidos"]} == {
        "fala_para_camera", "produto_na_mao", "close_do_produto", "b_roll"}  # fmt: skip
    assert corpo["duracao_s"] > 0 and corpo["tem_transcricao"] is False
    assert "estimativa" in corpo
    so_duas = api.post(f"/api/fontes/{fonte}/plano-de-blocos",
                       json={"tomadas": [0, 2], "qualidade": "rascunho"}).json()  # fmt: skip
    assert [b["fonte"]["tomadas"] for b in so_duas["plano"]["blocos"]] == [[0], [2]]
    assert so_duas["plano"]["global"]["qualidade"] == "rascunho"
    with session_scope() as session:
        assert session.query(Job).count() == 0  # nada criado


def test_rota_do_decompositor_recusa_em_portugues(api: TestClient, clipe_sintetico):
    _, fonte = _fonte(clipe_sintetico)
    sem_tomada = api.post(f"/api/fontes/{fonte}/plano-de-blocos", json={"tomadas": [99]})
    assert sem_tomada.status_code == 400 and "não existe" in sem_tomada.json()["detail"]
    nivel = api.post(f"/api/fontes/{fonte}/plano-de-blocos", json={"qualidade": "ultra"})
    assert nivel.status_code == 400 and "rascunho" in nivel.json()["detail"]
    assert api.post("/api/fontes/src_nada/plano-de-blocos").status_code == 404


def test_plano_decomposto_editado_estima_e_vira_trabalho(api: TestClient, clipe_sintetico):
    projeto, fonte = _fonte(clipe_sintetico)
    plano = api.post(f"/api/fontes/{fonte}/plano-de-blocos").json()["plano"]
    for bloco in plano["blocos"]:  # o dono trocou tudo para imagem de apoio do próprio trecho
        bloco["tipo"] = "b_roll"
        bloco["fonte"] = {"tomadas": [int(bloco["id"][1:])]}
        bloco.pop("elementos", None)
        bloco.get("texto", {}).pop("fala", None)
    estimado = api.post("/api/blocos/estimar", json={"plano": plano, "fonte_id": fonte})
    assert estimado.status_code == 200, estimado.text
    est = estimado.json()
    assert est["pronto_para_criar"] and est["estimativa"]["calculada"]
    assert est["estimativa"]["usd"] == 0
    ruim = api.post("/api/blocos/estimar", json={"plano": {"blocos": []}})
    assert ruim.status_code == 400 and "pelo menos um bloco" in ruim.json()["detail"]
    criado = api.post("/api/blocos/trabalhos", json={"fonte_id": fonte, "plano": plano,
                                                     "iniciar": False})  # fmt: skip
    assert criado.status_code == 201, criado.text
    with session_scope() as session:
        job = session.get(Job, criado.json()["trabalhos"][0])
        assert job.recipe == "blocos" and job.source_id == fonte and job.project_id == projeto
        assert [b["tipo"] for b in job.params["plano"]["blocos"]] == ["b_roll"] * 3


# ------------------------------------------------------------------ linha de comando


def test_comando_blocos_decompor_salva_o_plano(clipe_sintetico, tmp_path):
    _, fonte = _fonte(clipe_sintetico)
    destino = tmp_path / "plano.json"
    saida = CliRunner().invoke(cli_app, ["blocos", "decompor", fonte, "--tomadas", "1,2",
                                         "--salvar", str(destino)])  # fmt: skip
    assert saida.exit_code == 0, saida.output
    assert "Plano sugerido: 2 blocos" in saida.output
    plano = json.loads(destino.read_text(encoding="utf-8"))
    assert [b["fonte"].get("tomadas") for b in plano["blocos"]] == [[1], [2]]
    ruim = CliRunner().invoke(cli_app, ["blocos", "decompor", fonte, "--tomadas", "a,b"])
    assert ruim.exit_code == 1 and "separados por vírgula" in ruim.output


def test_comando_fonte_cortar(clipe_sintetico):
    _, fonte = _fonte(clipe_sintetico)
    antes = _tomadas(fonte)
    novo = round(antes[0][0] + 1.0, 3)
    texto = f"{novo:g}".replace(".", ",")  # vírgula decimal também serve
    saida = CliRunner().invoke(cli_app, ["fonte", "cortar", fonte, texto, f"{antes[1][0]:g}"])
    assert saida.exit_code == 0, saida.output
    assert f"agora são {len(antes) + 1} tomadas" in saida.output
    assert "Já eram cortes" in saida.output and "(corte seu)" in saida.output
    assert len(_tomadas(fonte)) == len(antes) + 1
    fora = CliRunner().invoke(cli_app, ["fonte", "cortar", fonte, "999"])
    assert fora.exit_code == 1 and "fora do vídeo" in fora.output


# ------------------------------------------------------------------ custo típico da ficha


def test_ficha_mostra_custo_tipico_com_a_reserva_ao_lado(monkeypatch):
    from test_ficha_completa import _personagem_com_mestre

    from fabrica.config import get_settings

    monkeypatch.setenv("FABRICA_SPEND_CAP_USD", "5")
    get_settings.cache_clear()
    _, character_id = _personagem_com_mestre()
    api = TestClient(app)
    resposta = api.post(f"/api/personagens/{character_id}/ficha/estimar",
                        json={"provedor": "openai-identidade"})  # fmt: skip
    assert resposta.status_code == 200, resposta.text
    custo = resposta.json()
    # típico = cada imagem de primeira; a reserva = todas refeitas (o "até" de sempre)
    assert custo["tipico_usd"] > 0
    assert custo["reserva_usd"] == pytest.approx(custo["total_usd"])
    assert custo["tipico_usd"] < custo["reserva_usd"]
    assert custo["tipico_brl"] > 0
    assert custo["tipico_texto"].startswith("Custo típico: US$")
    assert "reserva de segurança: até US$" in custo["tipico_texto"]
    completa = api.post(f"/api/personagens/{character_id}/ficha/estimar",
                        json={"tamanho": "completa", "grupos": ["giro"],
                              "provedor": "openai-identidade"}).json()  # fmt: skip
    giro = completa["por_grupo"][0]
    assert giro["tipico_usd"] > 0 and giro["tipico_usd"] < giro["ate_usd"]
