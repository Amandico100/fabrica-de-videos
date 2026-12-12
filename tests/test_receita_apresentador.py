# ruff: noqa: E501  (asserts longos numa linha só)
"""Receita `apresentador_ia` e a fala nova no plano da `modelar` (fabrica/receitas_fala.py).

Regra do dono (11/12/2026): a fala vem primeiro de uma GRAVAÇÃO de uma pessoa; voz criada do texto
é a 2ª opção. Nada aqui usa rede: imagem e placa são simuladas.
"""

from __future__ import annotations

import dataclasses
from pathlib import Path

import pytest

from fabrica import artifacts, engine, procedencia, recipes, services
from fabrica.db import Evidence, Job, Shot, Source, Status, session_scope
from fabrica.media import ffmpeg
from fabrica.providers.base import Cap


def _plano(recipe_id: str, params: dict, source: Source | None = None) -> dict[str, dict]:
    shots = [Shot(id=f"sht_{i}", index=i, start=i * 2.0, end=i * 2.0 + 2.0, meta={}) for i in range(2)]
    job = Job(params=dict(params), recipe=recipe_id)
    specs = recipes.get_recipe(recipe_id).plan(job, source, shots)
    return {s.key: dataclasses.asdict(s) for s in specs}


PESSOA = {"descricao_personagem": "a 30-year-old woman", "cenario": "a bright kitchen"}


def test_receita_registrada_e_sem_padrao_de_video():
    assert "apresentador_ia" not in recipes.ERROS_DE_CARGA
    r = recipes.get_recipe("apresentador_ia")
    assert not r.precisa_de_fonte
    assert Cap.TALKING_HEAD not in r.provedores_padrao({})  # nunca padrão (dono reprovou a P4)
    fonte = next(c for c in r.campos if c.nome == "fonte_fala")
    assert fonte.opcoes[0] == "gravacao" and "mais natural" in fonte.rotulos[0]
    assert "mais sintética" in fonte.rotulos[1]


def test_com_gravacao_imagem_portao_placa_9x16_e_acabamento():
    t = _plano("apresentador_ia", {"gravacao_artifact": "art_grav"} | PESSOA)
    assert t["apresentador/imagem"]["gate"] and "bright kitchen" in t["apresentador/imagem"]["params"]["prompt"]
    assert Cap.SPEECH not in {x["capability"] for x in t.values()}  # gravação: nada de voz criada
    placa = t["placa/apresentador"]
    assert placa["capability"] == Cap.TALKING_HEAD
    assert placa["inputs"] == {"imagem": {"task": "apresentador/imagem", "output": "imagem"},
                               "audio": {"artifact": "art_grav"}}
    assert (placa["params"]["largura_saida"], placa["params"]["altura_saida"]) == (1080, 1920)
    assert t["final/montar"]["params"] == {"width": 1080, "height": 1920, "fps": 30}
    assert {"final/transcrever", "final/legendar", "final/som"} <= set(t)
    assert "final/cameras" not in t


def test_gravacao_vira_a_voz_do_personagem_quando_ha_amostra():
    t = _plano("apresentador_ia", {"gravacao_artifact": "art_grav", "voz_alvo_artifact": "art_amostra"} | PESSOA)
    conv = t["fala/converter"]
    assert conv["capability"] == Cap.VOICE_CONVERT
    assert conv["inputs"] == {"gravacao": {"artifact": "art_grav"}, "voz_alvo": {"artifact": "art_amostra"}}
    assert t["placa/apresentador"]["inputs"]["audio"] == {"task": "fala/converter", "output": "audio"}
    sem = _plano("apresentador_ia", {"gravacao_artifact": "g", "voz_alvo_artifact": "a", "converter_voz": False} | PESSOA)
    assert "fala/converter" not in sem


def test_sem_gravacao_so_o_roteiro_para_ler_e_gravar():
    t = _plano("apresentador_ia", {"produto": "Separador de ovos", "beneficios": "Separa a gema"} | PESSOA)
    assert list(t) == ["roteiro/copy"]
    assert t["roteiro/copy"]["gate"] and t["roteiro/copy"]["gate_tipo"] == "texto"


def test_texto_sem_gravacao_pede_para_gravar_ou_voz_criada():
    with pytest.raises(ValueError, match="grave você mesmo"):
        _plano("apresentador_ia", {"texto": "Olha isso"} | PESSOA)
    with pytest.raises(ValueError, match="quem é o apresentador"):
        _plano("apresentador_ia", {"gravacao_artifact": "g"})
    with pytest.raises(ValueError, match="voz_criada"):
        _plano("apresentador_ia", {"fonte_fala": "robo", "texto": "x"} | PESSOA)


def test_voz_criada_e_a_segunda_opcao_depois_da_imagem():
    t = _plano("apresentador_ia", {"fonte_fala": "voz_criada", "texto": "Olha isso aqui", "voz": "Kore"} | PESSOA)
    voz = t["fala/voz"]
    assert voz["capability"] == Cap.SPEECH and voz["params"]["texto"] == "Olha isso aqui"
    assert voz["depends_on"] == ["apresentador/imagem"]  # paga só depois de aprovar a imagem
    assert t["final/legendar"]["inputs"]["transcricao"] == {"task": "fala/voz", "output": "transcricao"}
    copy = _plano("apresentador_ia", {"fonte_fala": "voz_criada", "produto": "Separador"} | PESSOA)
    assert copy["fala/voz"]["inputs"]["transcricao"] == {"task": "roteiro/copy", "output": "fala1"}


def test_rascunho_sem_som_por_padrao():
    t = _plano("apresentador_ia", {"gravacao_artifact": "g", "qualidade": "rascunho"} | PESSOA)
    assert "final/som" not in t and t["placa/apresentador"]["params"]["qualidade"] == "rascunho"


# ---------------------------------------------------------------- modelar: fala nova no plano

_FONTE = Source(artifact_id="art_fonte", probe={"width": 360, "height": 640, "fps": 30})
_MOD = {"motor_video": "placa", "qualidade": "rascunho", "referencia_artifact": "art_p", "referencia_expressao": False}


def test_modelar_com_gravacao_dubla_na_mesma_etapa_de_placa():
    t = _plano("modelar", _MOD | {"audio_novo_artifact": "art_grav"}, _FONTE)
    placa = t["placa/animar"]
    assert placa["inputs"]["audio_novo"] == {"artifact": "art_grav"} and placa["params"]["fala_nova"] == "gravacao"
    assert "voz_alvo" not in placa["inputs"]
    assert t["final/montar"]["inputs"]["partes"] == [{"task": "placa/animar", "output": "video_fala"}]
    conv = _plano("modelar", _MOD | {"audio_novo_artifact": "g", "voz_alvo_artifact": "a"}, _FONTE)
    assert conv["fala/converter"]["capability"] == Cap.VOICE_CONVERT
    assert "fala/converter" in conv["placa/animar"]["depends_on"]


def test_modelar_texto_e_voz_criada_e_sem_fala_nada_muda():
    t = _plano("modelar", _MOD | {"fala_nova": "Texto novo"}, _FONTE)
    assert t["fala/voz"]["capability"] == Cap.SPEECH and t["placa/animar"]["params"]["fala_nova"] == "texto"
    sem = _plano("modelar", _MOD, _FONTE)
    assert not any(k.startswith("fala/") for k in sem) and "fala_nova" not in sem["placa/animar"]["params"]
    with pytest.raises(ValueError, match="de um jeito só"):
        _plano("modelar", _MOD | {"fala_nova": "x", "audio_novo_artifact": "g"}, _FONTE)
    with pytest.raises(ValueError, match="camadas"):
        _plano("modelar", _MOD | {"qualidade": "maximo", "camadas": True, "audio_novo_artifact": "g"}, _FONTE)


# ---------------------------------------------------------------- o fio no motor (simulado)


def test_fio_simulado_gravacao_imagem_aprovada_e_entrega_9x16(tmp_path: Path, clipe_sintetico: Path):
    with session_scope() as session:
        project = services.create_project(session, "Apresentador")
        pid = project.id
    grav = tmp_path / "gravacao.wav"
    ffmpeg._ffmpeg("-f", "lavfi", "-t", "2.0", "-i", "sine=frequency=300:sample_rate=44100", str(grav))
    with session_scope() as session:
        a = artifacts.put_file(session, grav)
        procedencia.registrar_envio(session, a, pid, de="teste")
        job = engine.create_job(
            session, project_id=pid, source_id=None, recipe_id="apresentador_ia",
            params={"gravacao_artifact": a.id, "legendas": False, "som": False} | PESSOA,
            provider_overrides={Cap.IMAGE_GENERATE: "simulado", Cap.TALKING_HEAD: "simulado-placa-fala"},
        )  # fmt: skip
        job_id = job.id
    assert engine.run_job(job_id) == Status.WAITING  # para na imagem: nada de placa antes
    with session_scope() as session:
        engine.approve_task(session, job_id)
    assert engine.run_job(job_id) == Status.DONE
    with session_scope() as session:
        summary = engine.summarize(session, job_id)
        assert engine.worst_evidence(summary) == Evidence.SIMULATED
        final = artifacts.local_path(session.get(artifacts.Artifact, summary.outputs[summary.delivered]))
        info = ffmpeg.probe(final)
        assert (info.width, info.height) == (1080, 1920) and info.has_audio
        assert info.duration == pytest.approx(2.3, abs=0.2)
