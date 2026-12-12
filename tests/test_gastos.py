"""Provedor pago nunca roda sem teto, nunca passa do teto, e o custo nunca some da conta.

Nenhum teste toca a rede: a chamada ao fal.ai é trocada por uma função local.
"""

from __future__ import annotations

import shutil
from pathlib import Path

import pytest

from fabrica import artifacts, catalog, engine, gastos, locks, services
from fabrica.config import get_settings
from fabrica.db import Attempt, Evidence, Job, Rights, Status, session_scope
from fabrica.media import ffmpeg
from fabrica.providers import fal_ai, get_provider, metered_ids
from fabrica.providers.base import Cap, NotCharged, ProviderError

PAGO = "fal-wan22-animate"


def _teto(monkeypatch: pytest.MonkeyPatch, usd: float | None) -> None:
    if usd is None:
        monkeypatch.delenv("FABRICA_SPEND_CAP_USD", raising=False)
    else:
        monkeypatch.setenv("FABRICA_SPEND_CAP_USD", str(usd))
    monkeypatch.setenv("FAL_KEY", "chave-secreta-de-teste")
    get_settings.cache_clear()


def _trabalho_pago(clipe: Path, tmp_path: Path, nome: str = "Projeto Pago") -> str:
    imagem = ffmpeg.frame_at(clipe, tmp_path / "personagem.png", t=3.0)
    with session_scope() as session:
        project = services.create_project(session, nome)
        source = services.import_source(session, project, clipe, rights=Rights.SYNTHETIC)
        job = engine.create_job(
            session,
            project_id=project.id,
            source_id=source.id,
            recipe_id="modelar",
            params={
                "tomadas": [0],
                "referencia_artifact": _enviado(session, imagem, project.id),
                "aprovar_quadro": False,
            },
            provider_overrides={Cap.KEYFRAME: "simulado", Cap.REPLACE_CHARACTER: PAGO},
        )
        return job.id


def _enviado(session, path: Path, project_id: str) -> str:
    """Imagem do usuário com procedência registrada (o motor confere antes de mandar)."""
    from fabrica import procedencia

    artifact = artifacts.put_file(session, path)
    procedencia.registrar_envio(session, artifact, project_id)
    return artifact.id


def _ultima(job_id: str) -> Attempt:
    with session_scope() as session:
        job = session.get(Job, job_id)
        return next(t for t in job.tasks if t.key == "t000/transformar").last_attempt


def _de_novo(job_id: str) -> str:
    with session_scope() as session:
        engine.retry_failed(session, job_id)
    return engine.run_job(job_id)


def test_provedor_pago_respeita_o_teto_e_o_custo_nunca_some(
    monkeypatch, clipe_sintetico: Path, tmp_path: Path
):
    chamadas: list[str] = []
    cena = {"falha": None, "copia_identica": False}

    def _call(model, arguments, files):
        chamadas.append(model)
        if cena["falha"]:
            raise cena["falha"]
        return {"video": {"url": str(files["video_url"])}, "seed": 123}

    def _download(result, out):
        origem = Path(result["video"]["url"])
        if cena["copia_identica"]:
            shutil.copy(origem, out)
        else:
            ffmpeg.cut(origem, out, start=0.0, end=1.5)
        return out

    monkeypatch.setattr(fal_ai, "_call", _call)
    monkeypatch.setattr(fal_ai, "_download", _download)
    job_id = _trabalho_pago(clipe_sintetico, tmp_path)

    # 1. Sem teto definido: gasto pago vem desligado. Nada sai da máquina. SPEC-016: o
    #    trabalho fica "parado" (não é falha) e nenhuma tentativa é aberta.
    _teto(monkeypatch, None)
    assert engine.run_job(job_id) == Status.PARADO
    assert _ultima(job_id) is None
    with session_scope() as session:
        parada = session.get(Job, job_id).parada
    assert parada["tipo"] == "gasto_desligado" and "gasto pago está desligado" in parada["motivo"]
    assert chamadas == []

    # 2. Teto menor que a estimativa (2 s a 30 q/s = 3,75 "segundos cobrados" x 0,04 = 0,15).
    _teto(monkeypatch, 0.10)
    assert _de_novo(job_id) == Status.PARADO
    with session_scope() as session:
        parada = session.get(Job, job_id).parada
    assert parada["tipo"] == "instalacao" and "o teto é US$ 0.10" in parada["motivo"]
    assert chamadas == [] and _ultima(job_id) is None

    # 3. Falha DEPOIS de enviar: a reserva fica na conta (pode ter sido cobrado).
    _teto(monkeypatch, 5)
    cena["falha"] = ProviderError("o modelo caiu no meio")
    assert _de_novo(job_id) == Status.FAILED
    falha = _ultima(job_id)
    assert falha.cost_usd == pytest.approx(0.15, abs=0.01)
    assert "pode ter sido cobrado" in falha.cost_basis["aviso"]
    assert len(chamadas) == 1

    # 4. Falha com certeza ANTES da cobrança (ex.: chave recusada): reserva zerada.
    cena["falha"] = NotCharged("o fal.ai não aceitou a chave")
    assert _de_novo(job_id) == Status.FAILED
    assert _ultima(job_id).cost_usd == 0

    # 5. O "modelo" devolve o próprio vídeo de entrada: não conta como transformado.
    cena["falha"], cena["copia_identica"] = None, True
    assert _de_novo(job_id) == Status.FAILED
    assert "idêntico à entrada" in _ultima(job_id).error
    assert _ultima(job_id).cost_usd == pytest.approx(0.15, abs=0.01)

    # 6. Enfim dá certo: evidência generativa, teto registrado. A saída saiu mais curta que
    #    a entrada (1,5 s), então o custo calculado (0,11) é menor que a reserva (0,15):
    #    fica a reserva — a conta do teto erra para cima, nunca para baixo.
    cena["copia_identica"] = False
    assert _de_novo(job_id) == Status.DONE
    boa = _ultima(job_id)
    assert boa.evidence == Evidence.GENERATIVE
    assert boa.cost_usd == pytest.approx(0.15, abs=0.01)
    assert boa.cost_basis["custo_informado_usd"] == pytest.approx(1.5 * 30 / 16 * 0.04, abs=0.01)
    assert "mantida a estimativa" in boa.cost_basis["aviso"]
    assert "estimado" in boa.cost_basis["tipo"]
    with session_scope() as session:
        # o que se pagou (ou pode ter pago) em tentativas perdidas continua na soma
        assert gastos.gasto_pago_usd(session, metered_ids()) == pytest.approx(0.44, abs=0.03)
        resumo = engine.summarize(session, job_id)
        # custo real do trabalho = tudo que foi (ou pode ter sido) cobrado, e o R$/minuto sai dele
        assert resumo.cost_usd == pytest.approx(0.44, abs=0.03)
        assert resumo.cost_brl_per_output_minute == pytest.approx(
            resumo.cost_brl / (resumo.output_seconds / 60), rel=0.01
        )
        # quadro-chave simulado + vídeo de IA = resultado "simulado"
        assert engine.worst_evidence(resumo) == Evidence.SIMULATED


def test_teto_soma_so_provedores_pagos(monkeypatch):
    _teto(monkeypatch, 5)
    with session_scope() as session:
        session.add(Attempt(task_id="tsk_a", number=1, provider=PAGO, cost_usd=4.5))
        session.add(Attempt(task_id="tsk_b", number=1, provider="simulado", cost_usd=99))
        session.flush()
        assert gastos.gasto_pago_usd(session, metered_ids()) == pytest.approx(4.5)
        assert gastos.autorizar(session, PAGO, 0.4, metered_ids())["gasto_antes_usd"] == 4.5
        with pytest.raises(NotCharged, match="já foram gastos US\\$ 4.50"):
            gastos.autorizar(session, PAGO, 0.6, metered_ids())


def test_h3_recast_cobra_entrada_e_recusa_tomada_curta(monkeypatch, tmp_path: Path):
    from fabrica.providers.base import RunContext

    _teto(monkeypatch, 5)
    h3 = fal_ai.FalH3MaxRecast()
    # 10 s em 768p: 10 x 0,085 + (67.500 - 4.096) x 0,022/1000 = 0,85 + 1,39 ≈ US$ 2,24
    assert h3.estimate(10, "768P")[0] == pytest.approx(2.245, abs=0.01)
    curto = ffmpeg.synth_test_clip(tmp_path / "curto.mp4", seconds=2.0, cuts=0)
    ctx = RunContext(
        capability=Cap.REPLACE_CHARACTER, params={}, inputs={"video": curto}, workdir=tmp_path
    )
    with pytest.raises(NotCharged, match="aceita tomadas de 5 a 15 s"):
        h3.estimate_cost(ctx)


def test_sem_teto_nem_o_cliente_do_fal_e_criado(monkeypatch):
    _teto(monkeypatch, None)
    with pytest.raises(NotCharged, match="gasto pago está desligado"):
        fal_ai._client()


def test_segredos_nao_vazam_em_erro_nem_em_repr(monkeypatch):
    _teto(monkeypatch, 5)
    erro = fal_ai._explain("modelo", RuntimeError("401 key chave-secreta-de-teste rejected"))
    assert "chave-secreta-de-teste" not in str(erro) and "FAL_KEY" in str(erro)
    settings = get_settings()
    assert "chave-secreta-de-teste" not in repr(settings)
    assert settings.scrub("token chave-secreta-de-teste aqui") == "token *** aqui"


def test_todo_provedor_pago_do_catalogo_se_declara_pago_e_sabe_estimar():
    """Guarda: catálogo e código não podem discordar sobre quem cobra."""
    pagos = [e for e in catalog.load() if (e.raw.get("custo") or {}).get("tipo") == "pago"]
    assert pagos, "o catálogo deveria ter pelo menos um provedor pago"
    for entrada in pagos:
        provedor = get_provider(entrada.provider)
        assert getattr(provedor, "metered", False) is True, entrada.id
        assert callable(getattr(provedor, "estimate_cost", None)), entrada.id
        assert entrada.provider in metered_ids()


def test_pago_no_catalogo_sem_se_declarar_pago_nao_roda(
    monkeypatch, clipe_sintetico: Path, tmp_path: Path
):
    chamadas: list[str] = []
    monkeypatch.setattr(fal_ai, "_call", lambda *a, **k: chamadas.append("chamou"))
    monkeypatch.setattr(fal_ai.FalWan22Animate, "metered", False)
    _teto(monkeypatch, 5)
    job_id = _trabalho_pago(clipe_sintetico, tmp_path)
    assert engine.run_job(job_id) == Status.FAILED
    assert "não se declara pago" in _ultima(job_id).error
    assert chamadas == []


def test_conferencia_do_teto_e_uma_de_cada_vez():
    """Conferir o gasto e gravar a reserva ficam sob uma trava só, da instalação inteira."""
    primeira = locks.spend_lock()
    with primeira, pytest.raises(locks.Busy, match="teto de gasto"), locks.spend_lock(wait_s=0.2):
        pass
    with locks.spend_lock(wait_s=0.2):  # liberada ao sair
        pass


def test_fal_so_zera_a_cobranca_antes_de_o_pedido_ser_aceito(monkeypatch, tmp_path: Path):
    class Cliente:
        aceita = False

        def upload_file(self, path):
            return f"https://exemplo.invalid/{Path(path).name}"

        def subscribe(self, model, arguments, client_timeout, on_enqueue):
            if self.aceita:
                on_enqueue("req_123")
            raise RuntimeError("401 forbidden")

    cliente = Cliente()
    monkeypatch.setattr(fal_ai, "_client", lambda: cliente)
    arquivo = tmp_path / "v.mp4"
    arquivo.write_bytes(b"x")
    # recusado na porta: com certeza não cobrou
    with pytest.raises(NotCharged, match="não aceitou a chave"):
        fal_ai._call("modelo/x", {}, {"video_url": arquivo})
    # aceito e depois falhou: o mesmo texto de erro não apaga a cobrança
    cliente.aceita = True
    with pytest.raises(ProviderError, match="aceitou o pedido req_123") as erro:
        fal_ai._call("modelo/x", {}, {"video_url": arquivo})
    assert not isinstance(erro.value, NotCharged)


def test_custo_medido_pelo_servico_troca_a_reserva(
    monkeypatch, clipe_sintetico: Path, tmp_path: Path
):
    """Provedor que calcula o custo pelo uso devolvido na resposta registra o valor medido."""

    def _call(model, arguments, files):
        return {"video": {"url": str(files["video_url"])}, "seed": 1}

    def _download(result, out):
        return ffmpeg.cut(Path(result["video"]["url"]), out, start=0.0, end=1.5)

    monkeypatch.setattr(fal_ai, "_call", _call)
    monkeypatch.setattr(fal_ai, "_download", _download)
    provedor = get_provider(PAGO)
    original = type(provedor).run

    def run_medido(self, ctx):
        result = original(self, ctx)
        result.cost_usd = 0.02
        result.cost_basis = {**result.cost_basis, "custo_medido": True}
        return result

    monkeypatch.setattr(type(provedor), "run", run_medido)
    job_id = _trabalho_pago(clipe_sintetico, tmp_path)
    _teto(monkeypatch, 5)
    assert engine.run_job(job_id) == Status.DONE
    boa = _ultima(job_id)
    assert boa.cost_usd == pytest.approx(0.02)
    assert boa.cost_basis["reservado_usd"] == pytest.approx(0.15, abs=0.01)
    assert "aviso" not in boa.cost_basis

    # Medição zerada não vale: aí fica a reserva.
    def run_zero(self, ctx):
        result = original(self, ctx)
        result.cost_usd = 0.0
        result.cost_basis = {**result.cost_basis, "custo_medido": True}
        return result

    monkeypatch.setattr(type(provedor), "run", run_zero)
    outro = _trabalho_pago(clipe_sintetico, tmp_path, "Projeto Pago 2")
    assert engine.run_job(outro) == Status.DONE
    assert _ultima(outro).cost_usd == pytest.approx(0.15, abs=0.01)


def test_falha_com_custo_exato_registra_o_medido_e_nao_a_reserva(
    monkeypatch, clipe_sintetico: Path, tmp_path: Path
):
    """Placa alugada por tempo, já apagada e conferida: o provedor sabe exatamente quanto foi
    cobrado. O trabalho que falha fica com esse valor, não com a reserva (o teto)."""

    def _call(model, arguments, files):
        raise ProviderError("a voz falhou na placa", custo_parcial_usd=0.03, custo_exato=True)

    monkeypatch.setattr(fal_ai, "_call", _call)
    job_id = _trabalho_pago(clipe_sintetico, tmp_path)
    _teto(monkeypatch, 5)
    assert engine.run_job(job_id) == Status.FAILED
    falha = _ultima(job_id)
    assert falha.cost_usd == pytest.approx(0.03)
    assert falha.cost_basis["reservado"] is False
    assert falha.cost_basis["reservado_usd"] == pytest.approx(0.15, abs=0.01)
    assert "gasto medido" in falha.cost_basis["aviso"]
