"""O fio inteiro: importar → tomadas → trabalho → tentativas → vídeo final → refação."""

from __future__ import annotations

from pathlib import Path

import pytest

from fabrica import artifacts, catalog, engine, locks, services
from fabrica.db import Artifact, Attempt, Evidence, Job, Rights, Status, session_scope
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


def test_fio_completo_entrega_video_e_comparacao(clipe_sintetico: Path, monkeypatch):
    rotulos: list[str] = []
    original = ffmpeg.side_by_side

    def espiar(left, right, dst, **kwargs):
        rotulos.append(kwargs["right_label"])
        return original(left, right, dst, **kwargs)

    monkeypatch.setattr(ffmpeg, "side_by_side", espiar)
    job_id = _criar(_importar(clipe_sintetico))
    assert engine.run_job(job_id) == Status.DONE
    # a comparação carrega, queimado na imagem, de onde o lado novo veio
    assert rotulos == ["FABRICA - SIMULADO sem IA"]

    with session_scope() as session:
        summary = engine.summarize(session, job_id)
        # 3 × (recortar + transformar + ajustar) + 3 finais
        assert summary.tasks_done == summary.tasks_total == 12
        assert summary.attempts_discarded == 0
        assert set(summary.outputs) == {"final/original", "final/montar", "final/comparar"}
        video = session.get(Artifact, summary.outputs["final/montar"])
        info = ffmpeg.probe(artifacts.local_path(video))
        assert info.duration == pytest.approx(6.0, abs=0.2)
        assert (info.width, info.height) == (360, 640)
        assert info.has_audio  # o som do original volta para o vídeo novo
        # custo fictício do simulado (0,01 US$/s × ~6 s) fica à parte: não é gasto de verdade
        assert summary.simulated_cost_usd == pytest.approx(0.06, abs=0.005)
        assert summary.cost_usd == 0 and summary.cost_brl_per_output_minute == 0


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
        assert "Falta escolher quem faz o vídeo" in tasks["t000/transformar"].last_attempt.error
        assert "campeão" not in tasks["t000/transformar"].last_attempt.error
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
    assert afetadas == ["t001/transformar", "t001/ajustar", "final/montar", "final/comparar"]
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
        assert summary.attempts_discarded == 4  # as quatro tentativas substituídas
        # o custo da tentativa descartada continua na conta: é custo de retrabalho
        assert summary.simulated_cost_usd == pytest.approx(0.08, abs=0.006)


def test_selecionar_so_algumas_tomadas(clipe_sintetico: Path):
    job_id = _criar(_importar(clipe_sintetico), tomadas=[1])
    assert engine.run_job(job_id) == Status.DONE
    with session_scope() as session:
        summary = engine.summarize(session, job_id)
        assert summary.tasks_total == 6
        assert summary.output_seconds == pytest.approx(2.0, abs=0.15)


def test_trocar_provedor_na_refacao_valida_contra_o_catalogo(clipe_sintetico: Path):
    job_id = _criar(_importar(clipe_sintetico))
    engine.run_job(job_id)
    with session_scope() as session, pytest.raises(catalog.CatalogError):
        engine.redo_task(session, job_id, "t000/transformar", provider="nao-existe")
    # a recusa não pode ter mexido em nada: nem estado, nem versão, nem provedor
    with session_scope() as session:
        job = session.get(Job, job_id)
        tarefa = next(t for t in job.tasks if t.key == "t000/transformar")
        assert (tarefa.status, tarefa.provider_override, job.version) == (
            Status.DONE,
            "simulado",
            0,
        )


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
    job_id = _criar(
        _importar(clipe_sintetico), tomadas=[0], referencia_artifact=ref, aprovar_quadro=False
    )
    assert engine.run_job(job_id) == Status.DONE
    estados = _estados(job_id)
    assert list(estados) == [
        "t000/recortar",
        "t000/quadro0",
        "t000/rosto-original",
        "t000/quadro-chave",
        "t000/transformar",
        "t000/ajustar",
        "final/original",
        "final/montar",
        "final/comparar",
    ]
    with session_scope() as session:
        tarefa = next(t for t in session.get(Job, job_id).tasks if t.key == "t000/transformar")
        assert tarefa.last_good_attempt.cost_basis["usou_quadro_chave"] is True


def test_portao_segura_o_video_ate_aprovar_o_quadro(clipe_sintetico: Path, tmp_path: Path):
    ref = _personagem(tmp_path, clipe_sintetico)
    # sem dizer nada, o portão vem ligado: ninguém gasta vídeo sem ver o quadro
    job_id = _criar(_importar(clipe_sintetico), tomadas=[0, 1], referencia_artifact=ref)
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
    job_id = _criar(
        _importar(clipe_sintetico), tomadas=[0], referencia_artifact=ref, aprovar_quadro=False
    )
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
        # o caminho local do arquivo não vai para o registro, só o nome
        assert tarefa.last_good_attempt.cost_basis["origem"] == "pronto.png"


def test_continuar_tenta_de_novo_o_que_falhou(clipe_sintetico: Path):
    job_id = _criar(_importar(clipe_sintetico), provedor=None, tomadas=[0])
    assert engine.run_job(job_id) == Status.FAILED
    # "continuar" sem mudar nada: tenta de novo e falha de novo (mais uma tentativa registrada)
    with session_scope() as session:
        assert engine.retry_failed(session, job_id) == ["t000/transformar"]
    assert engine.run_job(job_id) == Status.FAILED
    assert _tentativas(job_id)["t000/transformar"] == 2
    # agora com um provedor escolhido: é o retry_failed que recoloca a etapa na fila
    with session_scope() as session:
        tarefa = next(t for t in session.get(Job, job_id).tasks if t.key == "t000/transformar")
        tarefa.provider_override = "simulado"
        engine.retry_failed(session, job_id)
    assert engine.run_job(job_id) == Status.DONE
    assert _tentativas(job_id)["t000/transformar"] == 3


# ------------------------------------------------------------ à prova de queda


def test_falha_ao_guardar_o_resultado_nao_deixa_etapa_rodando(clipe_sintetico: Path, monkeypatch):
    job_id = _criar(_importar(clipe_sintetico), tomadas=[0])
    guardar = artifacts.put_file
    chamadas = {"n": 0}

    def disco_cheio(*args, **kwargs):
        chamadas["n"] += 1
        if chamadas["n"] == 2:  # a 1ª é o recorte; a 2ª é a saída da troca
            raise OSError("disco cheio")
        return guardar(*args, **kwargs)

    monkeypatch.setattr(artifacts, "put_file", disco_cheio)
    assert engine.run_job(job_id) == Status.FAILED
    with session_scope() as session:
        tarefa = next(t for t in session.get(Job, job_id).tasks if t.key == "t000/transformar")
        assert tarefa.status == Status.FAILED
        assert tarefa.last_attempt.status == Status.FAILED
        assert "não consegui guardar o resultado" in tarefa.last_attempt.error
        assert tarefa.last_attempt.evidence == Evidence.NONE  # falha não vira "montagem"
        engine.retry_failed(session, job_id)
    assert engine.run_job(job_id) == Status.DONE


def test_etapa_presa_em_rodando_e_recuperada_ao_rodar_de_novo(clipe_sintetico: Path):
    job_id = _criar(_importar(clipe_sintetico), tomadas=[0])
    # simula o programa ter sido fechado no meio da primeira etapa
    with session_scope() as session:
        job = session.get(Job, job_id)
        job.status = Status.RUNNING
        tarefa = job.tasks[0]
        tarefa.status = Status.RUNNING
        session.add(Attempt(task_id=tarefa.id, number=1, provider="ffmpeg", cost_usd=0.0))
    assert engine.recover_stuck_jobs() == [job_id]
    with session_scope() as session:
        job = session.get(Job, job_id)
        assert job.status == Status.FAILED and "fechado no meio" in job.error
        assert job.tasks[0].status == Status.FAILED
        assert job.tasks[0].last_attempt.error == engine.INTERRUPTED
        engine.retry_failed(session, job_id)
    assert engine.run_job(job_id) == Status.DONE
    with session_scope() as session:
        assert session.get(Job, job_id).error == ""


def test_o_mesmo_trabalho_nao_roda_em_dois_lugares(clipe_sintetico: Path):
    job_id = _criar(_importar(clipe_sintetico), tomadas=[0])
    with locks.job_lock(job_id), pytest.raises(locks.Busy, match="já está rodando"):
        engine.run_job(job_id)
    assert _tentativas(job_id)["t000/recortar"] == 0  # nada rodou em dobro
    # quem está rodando de verdade não é "recuperado" por engano
    with session_scope() as session:
        session.get(Job, job_id).status = Status.RUNNING
    with locks.job_lock(job_id):
        assert engine.recover_stuck_jobs() == []


def test_rotulo_do_resultado_e_sempre_o_pior():
    pior = engine._worst
    assert pior({Evidence.GENERATIVE: 3, Evidence.DETERMINISTIC: 5}) == Evidence.GENERATIVE
    # arquivo feito fora + vídeo de IA = "externo": a fábrica não sabe como o arquivo foi feito
    assert pior({Evidence.GENERATIVE: 1, Evidence.EXTERNAL: 1}) == Evidence.EXTERNAL
    assert pior({Evidence.EXTERNAL: 1, Evidence.SIMULATED: 1}) == Evidence.SIMULATED
    assert pior({Evidence.SIMULATED: 0, Evidence.GENERATIVE: 2}) == Evidence.GENERATIVE
    # rótulo desconhecido (provedor novo com valor errado) nunca conta a favor
    assert pior({"generative": 1, Evidence.GENERATIVE: 4}) == Evidence.SIMULATED
    assert pior({}) == Evidence.DETERMINISTIC


def test_tomada_longa_e_dividida_na_importacao(clipe_sintetico: Path):
    with session_scope() as session:
        project = services.create_project(session, "Tomadas curtas")
        source = services.import_source(
            session, project, clipe_sintetico, rights=Rights.SYNTHETIC, max_shot_seconds=1.0
        )
        duracoes = [s.duration for s in source.shots]
        assert len(duracoes) == 6 and max(duracoes) <= 1.01


def test_aviso_que_falha_nao_deixa_etapa_presa(clipe_sintetico: Path):
    job_id = _criar(_importar(clipe_sintetico), tomadas=[0])

    def quebrado(_nome, _dados):
        raise UnicodeEncodeError("cp1252", "ã", 0, 1, "console sem acento")

    assert engine.run_job(job_id, on_event=quebrado) == Status.DONE
    with session_scope() as session:
        job = session.get(Job, job_id)
        assert {t.status for t in job.tasks} == {Status.DONE}


def test_recuperacao_pega_etapa_presa_mesmo_sem_o_trabalho_estar_rodando(clipe_sintetico: Path):
    job_id = _criar(_importar(clipe_sintetico), tomadas=[0])
    with session_scope() as session:
        job = session.get(Job, job_id)
        job.status = Status.PENDING  # ex.: correção pedida pela linha de comando
        presa, corrigida = job.tasks[0], job.tasks[1]
        presa.status = Status.RUNNING
        session.add(Attempt(task_id=presa.id, number=1, provider="ffmpeg"))
        # etapa marcada como desatualizada enquanto rodava: a tentativa ficou órfã
        corrigida.status = Status.STALE
        session.add(Attempt(task_id=corrigida.id, number=1, provider="fal-wan22-animate",
                            cost_usd=0.2, cost_basis={"reservado": True}))  # fmt: skip
    assert engine.recover_stuck_jobs() == [job_id]
    with session_scope() as session:
        job = session.get(Job, job_id)
        assert job.status == Status.FAILED
        assert job.tasks[0].status == Status.FAILED
        assert job.tasks[1].status == Status.STALE  # o estado pedido pela correção fica
        orfa = job.tasks[1].last_attempt
        assert orfa.status == Status.FAILED and orfa.error == engine.INTERRUPTED
        # reserva de provedor pago não some: pode ter sido cobrado
        assert orfa.cost_usd == 0.2 and "pode ter sido cobrado" in orfa.cost_basis["aviso"]
    assert engine.recover_stuck_jobs() == []  # nada mais para recuperar
