"""Trava de vídeo de terceiros por projeto (SPEC-017, seção 4.3 d; K23, K24, K25, K25b).

Os testes nascem FECHADOS (conftest apaga FABRICA_TERCEIROS_NIVEL_PADRAO); cada teste define o
nível que precisa. Nada fala com a rede nem gasta: a placa é a de mentira.
"""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient
from typer.testing import CliRunner

from fabrica import api as api_mod
from fabrica import cli, engine, padroes, procedencia, services
from fabrica.config import get_settings
from fabrica.db import Job, Project, Rights, Source, Status, session_scope
from fabrica.integracoes import servico
from fabrica.providers import _REGISTRY, get_provider
from fabrica.providers.base import Cap
from tests.test_modelar_placa import _criar, _fonte, _provedor


def _nivel(project_id: str, nivel: str) -> None:
    with session_scope() as session:
        projeto = session.get(Project, project_id)
        procedencia.mudar_nivel_terceiros(session, projeto, nivel, "autorizo no teste, só o trecho",
                                          por="teste")  # fmt: skip


class _Externo:
    """Embrulha um provedor local fingindo que ele manda arquivos para fora."""

    externo = True

    def __init__(self, base):
        self._base = base

    def __getattr__(self, nome):
        return getattr(self._base, nome)


# ---------------------------------------------------------------- a regra única


def test_pode_sair_por_nivel():
    placa, servico_pago = "runpod-placa-wan-animate2", "wavespeed-scail2"
    for prov in (placa, servico_pago):
        assert procedencia.pode_sair("fechado", prov, False)  # sem terceiros, a trava não vale
        assert not procedencia.pode_sair("fechado", prov, True)
        assert procedencia.pode_sair("servicos", prov, True)
    assert procedencia.pode_sair("placa_alugada", placa, True)
    assert not procedencia.pode_sair("placa_alugada", servico_pago, True)
    # endpoint público do RunPod é serviço, não placa alugada
    assert not procedencia.pode_sair("placa_alugada", "runpod-nanobanana-pro-quadro", True)
    # marcado no catálogo também conta como placa
    assert procedencia.pode_sair("placa_alugada", "x", True, entrada={"placa_alugada": True})
    assert not procedencia.pode_sair("qualquer", servico_pago, True)  # desconhecido = fechado


def test_nivel_de_nascenca_vem_da_instalacao(monkeypatch):
    with session_scope() as session:
        project = services.create_project(session, "Nascença")
        assert procedencia.nivel_terceiros(project) == "fechado"  # sem a variável
    monkeypatch.setenv("FABRICA_TERCEIROS_NIVEL_PADRAO", "servicos")
    get_settings.cache_clear()
    with session_scope() as session:
        project = session.query(Project).one()
        info = procedencia.info_terceiros(project)
        assert info["nivel"] == "servicos" and info["origem"] == "instalacao"
        # gravado no projeto vale mais que o da instalação
        procedencia.mudar_nivel_terceiros(session, project, "placa_alugada",
                                          "só a placa, confirmo", por="teste")  # fmt: skip
        assert procedencia.nivel_terceiros(project) == "placa_alugada"
    monkeypatch.setenv("FABRICA_TERCEIROS_NIVEL_PADRAO", "aberto-total")
    get_settings.cache_clear()
    assert procedencia.nivel_da_instalacao() == "fechado"  # valor estranho = lado seguro


def test_mudar_nivel_exige_confirmacao_e_nivel_valido():
    with session_scope() as session:
        project = services.create_project(session, "Confirma")
        with pytest.raises(ValueError, match="confirmação"):
            procedencia.mudar_nivel_terceiros(session, project, "servicos", "", por="teste")
        with pytest.raises(ValueError, match="não existe"):
            procedencia.mudar_nivel_terceiros(session, project, "tudo", "confirmo isso aqui",
                                              por="teste")  # fmt: skip
        assert procedencia.nivel_terceiros(project) == "fechado"


def test_motivo_para_nao_enviar_segue_o_nivel(clipe_sintetico):
    pid, sid = _fonte(clipe_sintetico, Rights.REFERENCE)
    with session_scope() as session:
        arte = session.get(Source, sid).artifact_id
        fechado = procedencia.motivo_para_nao_enviar(session, arte, pid)
        assert fechado and "referência" in fechado and "não sai desta máquina" in fechado
        placa = procedencia.motivo_para_nao_enviar(session, arte, pid, nivel="placa_alugada",
                                                   provedor="wavespeed-scail2")  # fmt: skip
        assert placa and "placa alugada" in placa
        assert procedencia.motivo_para_nao_enviar(
            session, arte, pid, nivel="placa_alugada", provedor="runpod-placa-wan-animate2"
        ) is None
        assert procedencia.motivo_para_nao_enviar(session, arte, pid, nivel="servicos",
                                                  provedor="wavespeed-scail2") is None


# ---------------------------------------------------------------- modelar na placa


def test_k24_fechado_recusa_na_criacao_e_diz_o_que_fazer(tmp_path, clipe_sintetico):
    pid, sid = _fonte(clipe_sintetico, Rights.REFERENCE)
    with pytest.raises(ValueError) as erro:
        _criar(sid, pid, tmp_path, clipe_sintetico)
    texto = str(erro.value)
    with session_scope() as session:
        slug = session.get(Project, pid).slug
    assert "trava deste projeto está fechada" in texto
    assert f"fabrica terceiros -p {slug} --nivel servicos --confirmo" in texto
    assert f"fabrica acabar {sid}" in texto and "não pode ser publicado" in texto


def test_k25_placa_alugada_aceita_e_roda_com_a_placa(tmp_path, clipe_sintetico, monkeypatch):
    monkeypatch.setenv("FABRICA_SPEND_CAP_USD", "3")
    get_settings.cache_clear()
    prov, api = _provedor(tmp_path)
    monkeypatch.setitem(_REGISTRY, "runpod-placa-wan-animate2", prov)
    pid, sid = _fonte(clipe_sintetico, Rights.REFERENCE)
    _nivel(pid, "placa_alugada")
    job_id = _criar(sid, pid, tmp_path, clipe_sintetico, video="runpod-placa-wan-animate2",
                    tomadas=[0], aprovar_quadro=False, qualidade="rascunho",
                    teto_placa_usd=0.8)  # fmt: skip
    assert engine.run_job(job_id) == Status.DONE
    assert api.pods == {}
    with session_scope() as session:
        job = session.get(Job, job_id)
        # K25b: a placa recebeu só o recorte da tomada, nunca a fonte inteira
        placa = next(t for t in job.tasks if t.key == "placa/animar")
        assert job.source.artifact_id not in engine._artifact_inputs(placa)
        # Item 7: modelado de vídeo de terceiros pode ir para a postagem, com rótulo honesto
        assert procedencia.modelado_sem_material_original(job)
        assert servico._motivo_terceiros(session, job) is None
    brief = TestClient(api_mod.app).get(f"/api/trabalhos/{job_id}").json()
    assert brief["material_terceiros"] is True and brief["modelado_de_terceiros"] is True


def test_k25_placa_alugada_recusa_servico_de_fora_na_criacao(
    tmp_path, clipe_sintetico, monkeypatch
):
    pid, sid = _fonte(clipe_sintetico, Rights.REFERENCE)
    _nivel(pid, "placa_alugada")
    # a imagem-base por um "serviço de fora" (o simulado fingindo ser externo)
    with monkeypatch.context() as m:
        m.setitem(_REGISTRY, "simulado", _Externo(get_provider("simulado")))
        with pytest.raises(engine.EngineError, match="placa_alugada"):
            _criar(sid, pid, tmp_path, clipe_sintetico)
        # no nível servicos o mesmo plano passa
        _nivel(pid, "servicos")
        assert _criar(sid, pid, tmp_path, clipe_sintetico)


def test_k25b_fonte_inteira_nao_vai_para_fora(tmp_path, clipe_sintetico, monkeypatch):
    pid, sid = _fonte(clipe_sintetico, Rights.REFERENCE)
    _nivel(pid, "servicos")
    # revisar_mencoes transcreve a FONTE INTEIRA; com transcrição "de fora", recusa na criação
    with monkeypatch.context() as m:
        m.setitem(_REGISTRY, "whisper-local", _Externo(get_provider("whisper-local")))
        with pytest.raises(engine.EngineError, match="vídeo inteiro"):
            _criar(sid, pid, tmp_path, clipe_sintetico, revisar_mencoes=True)
    # transcrição local: a fonte inteira pode entrar numa etapa local
    assert _criar(sid, pid, tmp_path, clipe_sintetico, revisar_mencoes=True)


def test_motor_recusa_na_execucao_se_o_nivel_fechar_depois(tmp_path, clipe_sintetico,
                                                            monkeypatch):  # fmt: skip
    monkeypatch.setenv("FABRICA_SPEND_CAP_USD", "3")
    get_settings.cache_clear()
    prov, api = _provedor(tmp_path)
    monkeypatch.setitem(_REGISTRY, "runpod-placa-wan-animate2", prov)
    pid, sid = _fonte(clipe_sintetico, Rights.REFERENCE)
    _nivel(pid, "servicos")
    job_id = _criar(sid, pid, tmp_path, clipe_sintetico, video="runpod-placa-wan-animate2",
                    tomadas=[0], aprovar_quadro=False, qualidade="rascunho",
                    teto_placa_usd=0.8)  # fmt: skip
    _nivel(pid, "fechado")
    assert engine.run_job(job_id) == Status.FAILED
    with session_scope() as session:
        placa = next(t for t in session.get(Job, job_id).tasks if t.key == "placa/animar")
        assert "trava deste projeto está fechada" in placa.last_attempt.error
    assert api.pedidos == []  # nenhuma placa ligada


# ---------------------------------------------------------------- publicação (item 7)


def test_so_a_modelar_na_placa_conta_como_modelado(tmp_path, clipe_sintetico):
    pid, sid = _fonte(clipe_sintetico, Rights.REFERENCE)
    with session_scope() as session:
        acabar = engine.create_job(session, project_id=pid, source_id=sid, recipe_id="acabar",
                                   params={"legendas": False, "cameras": False})  # fmt: skip
        assert not procedencia.modelado_sem_material_original(acabar)
        assert servico._motivo_terceiros(session, acabar) == servico.TERCEIROS
    from fabrica import artifacts
    from fabrica.media import ffmpeg

    imagem = ffmpeg.frame_at(clipe_sintetico, tmp_path / "p.png", t=3.0)
    with session_scope() as session:
        arte = artifacts.put_file(session, imagem)
        procedencia.registrar_envio(session, arte, pid, de="teste")
        modo_servico = engine.create_job(
            session, project_id=pid, source_id=sid, recipe_id="modelar",
            params={"tomadas": [0], "referencia_artifact": arte.id, "motor_video": "servico",
                    "aprovar_quadro": False},
            provider_overrides={Cap.KEYFRAME: "simulado", Cap.REPLACE_CHARACTER: "simulado"},
        )  # fmt: skip
        assert not procedencia.modelado_sem_material_original(modo_servico)
        assert servico._motivo_terceiros(session, modo_servico) == servico.TERCEIROS


# ---------------------------------------------------------------- API, CLI e padrões


def test_rota_cli_e_padroes(clipe_sintetico):
    api = TestClient(api_mod.app)
    with session_scope() as session:
        project = services.create_project(session, "Rota terceiros")
        slug = project.slug
    assert api.get(f"/api/projetos/{slug}").json()["terceiros"]["nivel"] == "fechado"
    sem = api.post(f"/api/projetos/{slug}/terceiros", json={"nivel": "servicos"})
    assert sem.status_code == 400 and "confirmação" in sem.json()["detail"]
    ok = api.post(f"/api/projetos/{slug}/terceiros",
                  json={"nivel": "servicos", "confirmacao": "autorizo, só o trecho"})
    assert ok.status_code == 200, ok.text
    assert ok.json()["nivel"] == "servicos" and ok.json()["por"] == "painel"
    assert ok.json()["quando"]
    assert api.get(f"/api/projetos/{slug}/terceiros").json()["nivel"] == "servicos"
    # K20: a trava aparece com o texto do nível; nenhum texto diz "nunca sai desta máquina"
    vistos = api.get(f"/api/projetos/{slug}/padroes").json()
    travas = {t["nome"]: t["texto"] for t in vistos["travas"]}
    assert "nível servicos" in travas["terceiros"] and "referencia_nao_sai" not in travas
    assert not any("nunca sai desta máquina" in t for t in travas.values())
    # não muda por PUT /padroes (nem pelo nome antigo) nem por parâmetro de trabalho
    for nome in ("terceiros", "referencia_nao_sai"):
        r = api.put(f"/api/projetos/{slug}/padroes",
                    json={"valores": {nome: "fechado"}, "nota": "x"})  # fmt: skip
        assert r.status_code == 400 and "trava" in r.json()["detail"], nome
    r = api.post("/api/trabalhos", json={"projeto": slug, "receita": "criar",
                                         "params": {"tema": "x", "terceiros_nivel": "servicos"},
                                         "iniciar": False})  # fmt: skip
    assert r.status_code == 400 and "terceiros_nivel" in r.json()["detail"]
    # CLI
    runner = CliRunner()
    falta = runner.invoke(cli.app, ["terceiros", "-p", slug, "--nivel", "fechado"])
    assert falta.exit_code == 1
    saida = runner.invoke(cli.app, ["terceiros", "-p", slug, "--nivel", "placa_alugada",
                                    "--confirmo", "só a placa alugada, confirmo"])  # fmt: skip
    assert saida.exit_code == 0, saida.output
    assert "placa_alugada" in saida.output
    with session_scope() as session:
        project = services.get_project(session, slug)
        gravado = project.settings["terceiros"]
        assert gravado["nivel"] == "placa_alugada" and gravado["por"] == "cli"
        assert padroes.TRAVAS["terceiros"]


def test_estimativa_so_avisa_quando_a_trava_recusa(tmp_path, clipe_sintetico):
    resumo = api_mod._resumir_estimativa
    etapa = {"capacidade": "x", "modelo_id": "m", "modelo": "M", "provedor": "wavespeed-scail2",
             "pago": False, "externo": True, "usd": 0.0, "estimado": True}  # fmt: skip
    fechado = resumo("modelar", [etapa], 0.0, rights=Rights.REFERENCE, versoes=1)
    assert any("vai recusar" in a for a in fechado["avisos"])
    aberto = resumo("modelar", [etapa], 0.0, rights=Rights.REFERENCE, versoes=1,
                    terceiros_nivel="servicos")  # fmt: skip
    assert not any("vai recusar" in a for a in aberto["avisos"])
    so_placa = resumo("modelar", [etapa], 0.0, rights=Rights.REFERENCE, versoes=1,
                      terceiros_nivel="placa_alugada")  # fmt: skip
    assert any("vai recusar" in a for a in so_placa["avisos"])


def test_testes_nascem_fechados():
    """O conftest apaga FABRICA_TERCEIROS_NIVEL_PADRAO: a variável da máquina não vaza."""
    assert procedencia.nivel_da_instalacao() == "fechado"
