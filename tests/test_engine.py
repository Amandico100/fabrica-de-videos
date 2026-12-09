"""O fio inteiro: importar → tomadas → trabalho → tentativas → vídeo final → refação."""

from __future__ import annotations

from pathlib import Path

import pytest

from fabrica import artifacts, catalog, engine, services
from fabrica.db import Artifact, Evidence, Job, Rights, Status, session_scope
from fabrica.media import ffmpeg
from fabrica.providers.base import Cap


def _importar(clipe: Path) -> str:
    with session_scope() as session:
        project = services.create_project(session, "Projeto Teste")
        source = services.import_source(session, project, clipe, rights=Rights.SYNTHETIC)
        return source.id


def _criar(source_id: str, provedor: str | None = "simulado", **params) -> str:
    overrides = {Cap.KEYFRAME: "simulado"}
    if provedor:
        overrides[Cap.REPLACE_CHARACTER] = provedor
    with session_scope() as session:
        source = services.get_source(session, source_id)
        job = engine.create_job(
            session,
            project_id=source.project_id,
            source_id=source.id,
            recipe_id="modelar",
            params=params,
            provider_overrides=overrides,
        )
        return job.id


def _personagem(tmp_path: Path, clipe: Path) -> str:
    """Uma imagem qualquer faz o papel de referência do personagem."""
    imagem = ffmpeg.frame_at(clipe, tmp_path / "personagem.png", t=3.0)
    with session_scope() as session:
        return artifacts.put_file(session, imagem).id


def _estados(job_id: str) -> dict[str, str]:
    with session_scope() as session:
        return {t.key: t.status for t in session.get(Job, job_id).tasks}


def _tentativas(job_id: str) -> dict[str, int]:
    with session_scope() as session:
        return {t.key: len(t.attempts) for t in session.get(Job, job_id).tasks}


def _saida(job_id: str, key: str) -> str:
    with session_scope() as session:
        task = next(t for t in session.get(Job, job_id).tasks if t.key == key)
        return task.last_good_attempt.outputs["video"]


def test_importar_divide_em_tres_tomadas(clipe_sintetico: Path):
    source_id = _importar(clipe_sintetico)
    with session_scope() as session:
        source = services.get_source(session, source_id)
        limites = [t for s in source.shots for t in (s.start, s.end)]
        assert limites == pytest.approx([0.0, 2.0, 2.0, 4.0, 4.0, 6.0], abs=0.1)
        assert source.rights == Rights.SYNTHETIC


def test_fio_completo_entrega_video_e_comparacao(clipe_sintetico: Path):
    job_id = _criar(_importar(clipe_sintetico))
    assert engine.run_job(job_id) == Status.DONE

    with session_scope() as session:
        summary = engine.summarize(session, job_id)
        assert summary.tasks_done == summary.tasks_total == 9  # 3×(recortar+transformar)+3 finais
        assert summary.attempts_discarded == 0
        assert set(summary.outputs) == {"final/original", "final/montar", "final/comparar"}
        video = session.get(Artifact, summary.outputs["final/montar"])
        info = ffmpeg.probe(artifacts.local_path(video))
        assert info.duration == pytest.approx(6.0, abs=0.2)
        assert (info.width, info.height) == (360, 640)
        # custo fictício do simulado: 0,01 US$/s × ~6 s
        assert summary.cost_usd == pytest.approx(0.06, abs=0.005)
        assert summary.cost_brl_per_output_minute == pytest.approx(0.06 * 5.70 * 10, rel=0.1)


def test_resultado_simulado_nunca_passa_por_generativo(clipe_sintetico: Path):
    job_id = _criar(_importar(clipe_sintetico))
    engine.run_job(job_id)
    with session_scope() as session:
        summary = engine.summarize(session, job_id)
        assert engine.worst_evidence(summary) == Evidence.SIMULATED
        assert summary.evidence[Evidence.SIMULATED] == 3


def test_sem_campeao_a_troca_falha_com_motivo_claro_e_nao_simula(clipe_sintetico: Path):
    job_id = _criar(_importar(clipe_sintetico), provedor=None)
    assert engine.run_job(job_id) == Status.FAILED
    with session_scope() as session:
        tasks = {t.key: t for t in session.get(Job, job_id).tasks}
        # os recortes (independentes) concluem; a troca falha; a montagem espera
        assert tasks["t000/recortar"].status == Status.DONE
        assert tasks["final/original"].status == Status.DONE
        assert tasks["t000/transformar"].status == Status.FAILED
        assert "nenhum campeão" in tasks["t000/transformar"].last_attempt.error
        assert tasks["final/montar"].status == Status.PENDING
        assert not tasks["final/montar"].attempts


def test_refazer_uma_tomada_preserva_as_outras(clipe_sintetico: Path):
    job_id = _criar(_importar(clipe_sintetico))
    engine.run_job(job_id)
    antes_t0 = _saida(job_id, "t000/transformar")
    antes_t1 = _saida(job_id, "t001/transformar")
    antes_final = _saida(job_id, "final/montar")

    with session_scope() as session:
        afetadas = engine.redo_task(session, job_id, "t001/transformar", note="corrija a mão")
    assert afetadas == ["t001/transformar", "final/montar", "final/comparar"]
    assert engine.run_job(job_id) == Status.DONE

    tentativas = _tentativas(job_id)
    assert tentativas["t001/transformar"] == 2
    assert tentativas["final/montar"] == 2
    assert tentativas["t000/transformar"] == 1  # intocada
    assert tentativas["t002/transformar"] == 1  # intocada
    assert tentativas["t001/recortar"] == 1  # o que vem ANTES também não roda de novo
    assert tentativas["final/original"] == 1

    assert _saida(job_id, "t000/transformar") == antes_t0
    assert _saida(job_id, "t001/transformar") != antes_t1
    assert _saida(job_id, "final/montar") != antes_final

    with session_scope() as session:
        summary = engine.summarize(session, job_id)
        assert summary.version == 1
        assert summary.attempts_discarded == 3  # as três tentativas substituídas
        # o custo da tentativa descartada continua na conta: é custo real de retrabalho
        assert summary.cost_usd == pytest.approx(0.08, abs=0.006)


def test_selecionar_so_algumas_tomadas(clipe_sintetico: Path):
    job_id = _criar(_importar(clipe_sintetico), tomadas=[1])
    assert engine.run_job(job_id) == Status.DONE
    with session_scope() as session:
        summary = engine.summarize(session, job_id)
        assert summary.tasks_total == 5
        assert summary.output_seconds == pytest.approx(2.0, abs=0.15)


def test_trocar_provedor_na_refacao_valida_contra_o_catalogo(clipe_sintetico: Path):
    job_id = _criar(_importar(clipe_sintetico))
    engine.run_job(job_id)
    with session_scope() as session, pytest.raises(catalog.CatalogError):
        engine.redo_task(session, job_id, "t000/transformar", provider="nao-existe")


def test_catalogo_recusa_dois_campeoes(tmp_path: Path):
    ruim = tmp_path / "modelos.yaml"
    ruim.write_text(
        "entradas:\n"
        "  - {id: a, capacidade: x, provedor: ffmpeg, estado: campeao}\n"
        "  - {id: b, capacidade: x, provedor: ffmpeg, estado: campeao}\n",
        encoding="utf-8",
    )
    with pytest.raises(catalog.CatalogError, match="mais de um campeão"):
        catalog.choose("x", path=ruim)


def test_mesmo_conteudo_nao_e_gravado_duas_vezes(clipe_sintetico: Path):
    with session_scope() as session:
        a = artifacts.put_file(session, clipe_sintetico)
        b = artifacts.put_file(session, clipe_sintetico)
        assert a.id == b.id


def test_com_personagem_o_plano_ganha_quadro_chave(clipe_sintetico: Path, tmp_path: Path):
    ref = _personagem(tmp_path, clipe_sintetico)
    job_id = _criar(_importar(clipe_sintetico), tomadas=[0], referencia_artifact=ref)
    assert engine.run_job(job_id) == Status.DONE
    estados = _estados(job_id)
    assert list(estados) == [
        "t000/recortar",
        "t000/quadro0",
        "t000/quadro-chave",
        "t000/transformar",
        "final/original",
        "final/montar",
        "final/comparar",
    ]
    with session_scope() as session:
        tarefa = next(t for t in session.get(Job, job_id).tasks if t.key == "t000/transformar")
        assert tarefa.last_good_attempt.cost_basis["usou_quadro_chave"] is True


def test_portao_segura_o_video_ate_aprovar_o_quadro(clipe_sintetico: Path, tmp_path: Path):
    ref = _personagem(tmp_path, clipe_sintetico)
    job_id = _criar(
        _importar(clipe_sintetico), tomadas=[0, 1], referencia_artifact=ref, aprovar_quadro=True
    )
    assert engine.run_job(job_id) == Status.WAITING
    estados = _estados(job_id)
    assert estados["t000/quadro-chave"] == estados["t001/quadro-chave"] == Status.DONE
    assert estados["t000/transformar"] == estados["t001/transformar"] == Status.PENDING
    assert _tentativas(job_id)["t000/transformar"] == 0  # nenhum segundo de vídeo gasto

    # aprova só a tomada 0: ela segue, a 1 continua parada
    with session_scope() as session:
        assert engine.approve_task(session, job_id, "t000/quadro-chave") == ["t000/quadro-chave"]
    assert engine.run_job(job_id) == Status.WAITING
    estados = _estados(job_id)
    assert estados["t000/transformar"] == Status.DONE
    assert estados["t001/transformar"] == Status.PENDING

    # refazer o quadro da tomada 1 exige nova aprovação
    with session_scope() as session:
        engine.redo_task(session, job_id, "t001/quadro-chave", note="rosto mais de frente")
    assert engine.run_job(job_id) == Status.WAITING
    assert _tentativas(job_id)["t001/quadro-chave"] == 2

    with session_scope() as session:
        assert engine.approve_task(session, job_id) == ["t001/quadro-chave"]
    assert engine.run_job(job_id) == Status.DONE


def test_aprovar_o_que_nao_esta_aguardando_da_erro(clipe_sintetico: Path):
    job_id = _criar(_importar(clipe_sintetico))
    engine.run_job(job_id)
    with session_scope() as session, pytest.raises(engine.EngineError, match="não está aguardando"):
        engine.approve_task(session, job_id, "t000/transformar")


def test_guarda_catalogo_real_carrega_e_so_cita_provedor_registrado():
    from fabrica.providers import registered

    entradas = catalog.load()
    assert entradas, "catálogo vazio"
    faltando = {e.provider for e in entradas} - set(registered())
    assert not faltando, f"catálogo cita provedores sem código: {faltando}"


def test_entregar_quadro_pronto_fica_marcado_como_externo(clipe_sintetico: Path, tmp_path: Path):
    ref = _personagem(tmp_path, clipe_sintetico)
    job_id = _criar(_importar(clipe_sintetico), tomadas=[0], referencia_artifact=ref)
    engine.run_job(job_id)
    pronto = ffmpeg.frame_at(clipe_sintetico, tmp_path / "pronto.png", t=5.0)
    with session_scope() as session:
        engine.redo_task(
            session,
            job_id,
            "t000/quadro-chave",
            provider="arquivo",
            params={"arquivo": str(pronto)},
        )
    assert engine.run_job(job_id) == Status.DONE
    with session_scope() as session:
        tarefa = next(t for t in session.get(Job, job_id).tasks if t.key == "t000/quadro-chave")
        assert tarefa.last_good_attempt.evidence == Evidence.EXTERNAL
        assert tarefa.last_good_attempt.provider == "arquivo"


def test_continuar_tenta_de_novo_o_que_falhou(clipe_sintetico: Path):
    job_id = _criar(_importar(clipe_sintetico), provedor=None, tomadas=[0])
    assert engine.run_job(job_id) == Status.FAILED
    with session_scope() as session:
        assert engine.retry_failed(session, job_id) == ["t000/transformar"]
        engine.redo_task(session, job_id, "t000/transformar", provider="simulado")
    assert engine.run_job(job_id) == Status.DONE
