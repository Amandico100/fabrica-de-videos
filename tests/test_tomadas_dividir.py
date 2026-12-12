"""Cortes à mão nas tomadas (fabrica/tomadas.py): o corte seco de UGC que o detector perde."""

from __future__ import annotations

from pathlib import Path

import pytest

from fabrica import services, tomadas
from fabrica.db import Job, Rights, Source, session_scope
from fabrica.services import ServiceError


def _fonte(clipe: Path) -> str:
    with session_scope() as session:
        projeto = services.create_project(session, "Projeto Cortes")
        return services.import_source(session, projeto, clipe, rights=Rights.OWN).id


def _tomadas(fonte_id: str) -> list[tuple[float, float]]:
    with session_scope() as session:
        fonte = session.get(Source, fonte_id)
        return [(s.start, s.end) for s in sorted(fonte.shots, key=lambda s: s.index)]


def test_corte_novo_divide_so_a_tomada_certa(clipe_sintetico: Path):
    fonte_id = _fonte(clipe_sintetico)
    antes = _tomadas(fonte_id)
    assert len(antes) == 3
    meio = round((antes[1][0] + antes[1][1]) / 2, 3)
    with session_scope() as session:
        resumo = tomadas.dividir(session, session.get(Source, fonte_id), [meio])
    assert resumo == {"cortes_novos": [meio], "ignorados": [], "tomadas": 4}
    depois = _tomadas(fonte_id)
    assert depois == [antes[0], (antes[1][0], meio), (meio, antes[1][1]), antes[2]]
    with session_scope() as session:
        fonte = session.get(Source, fonte_id)
        por_indice = sorted(fonte.shots, key=lambda s: s.index)
        assert [s.index for s in por_indice] == [0, 1, 2, 3]
        # As tomadas novas têm o enquadramento medido de novo e a marca de corte manual.
        assert por_indice[1].meta.get("corte_manual") is True
        assert "enquadramento" in por_indice[1].meta
        assert "corte_manual" not in (por_indice[0].meta or {})
        assert fonte.meta["divisao"]["cortes_manuais"] == [meio]


def test_aceita_texto_com_virgulas_e_ignora_corte_que_ja_existe(clipe_sintetico: Path):
    fonte_id = _fonte(clipe_sintetico)
    antes = _tomadas(fonte_id)
    existente = antes[1][0]
    novo = round(antes[0][0] + 1.0, 3)
    with session_scope() as session:
        resumo = tomadas.dividir(session, session.get(Source, fonte_id), f"{existente}, {novo}")
    assert resumo["cortes_novos"] == [novo]
    assert resumo["ignorados"] == [existente]
    assert resumo["tomadas"] == len(antes) + 1


def test_recusa_corte_colado_em_outro_e_fora_do_video(clipe_sintetico: Path):
    fonte_id = _fonte(clipe_sintetico)
    antes = _tomadas(fonte_id)
    with session_scope() as session:
        fonte = session.get(Source, fonte_id)
        with pytest.raises(ServiceError, match="curta demais"):
            tomadas.dividir(session, fonte, [antes[1][0] + 0.2])
        with pytest.raises(ServiceError, match="fora do vídeo"):
            tomadas.dividir(session, fonte, [99])
        with pytest.raises(ServiceError, match="separados por vírgula"):
            tomadas.dividir(session, fonte, "abc")
        with pytest.raises(ServiceError, match="pelo menos um instante"):
            tomadas.dividir(session, fonte, [])
    assert _tomadas(fonte_id) == antes


def test_recusa_fonte_ja_usada_por_trabalho(clipe_sintetico: Path):
    fonte_id = _fonte(clipe_sintetico)
    antes = _tomadas(fonte_id)
    with session_scope() as session:
        fonte = session.get(Source, fonte_id)
        session.add(Job(project_id=fonte.project_id, source_id=fonte.id, recipe="modelar"))
        session.flush()
        with pytest.raises(ServiceError, match="já é usada por trabalho"):
            tomadas.dividir(session, fonte, [antes[0][0] + 1.0])
    assert _tomadas(fonte_id) == antes


def test_rota_de_cortar_devolve_as_tomadas_e_recusa_em_portugues(clipe_sintetico: Path):
    from fastapi.testclient import TestClient

    from fabrica import api as api_mod

    cliente = TestClient(api_mod.app)
    fonte_id = _fonte(clipe_sintetico)
    antes = _tomadas(fonte_id)
    novo = round(antes[0][0] + 1.0, 3)
    resposta = cliente.post(f"/api/fontes/{fonte_id}/cortar", json={"instantes": [novo]})
    assert resposta.status_code == 200, resposta.text
    corpo = resposta.json()
    assert corpo["cortes_novos"] == [novo] and corpo["tomadas"] == len(antes) + 1
    assert [t["indice"] for t in corpo["lista"]] == list(range(len(antes) + 1))
    assert corpo["lista"][0]["corte_manual"] is True
    recusa = cliente.post(f"/api/fontes/{fonte_id}/cortar", json={"instantes": [999]})
    assert recusa.status_code == 400 and "fora do vídeo" in recusa.json()["detail"]
    assert cliente.post("/api/fontes/src_nao_existe/cortar",
                        json={"instantes": [1]}).status_code == 404  # fmt: skip
