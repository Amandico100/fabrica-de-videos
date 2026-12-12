"""Decompositor (fatia F5): vídeo de origem → rascunho de plano de blocos.

Nada pago e nada medido de novo: o enquadramento e a transcrição usados aqui são os que o banco
já tem (nos testes, gravados à mão nas tomadas).
"""

from __future__ import annotations

from pathlib import Path

import pytest

from fabrica import artifacts, services
from fabrica.blocos import plano as pl
from fabrica.blocos.decompor import decompor, transcricao_guardada
from fabrica.db import Attempt, Job, Rights, Source, Status, Task, session_scope
from fabrica.providers.base import Cap

ROSTO = {"tipo": "close", "lado": "frente", "tamanho_rosto": 0.4, "perfil_fracao": 0.0}
CORPO = {"tipo": "corpo", "lado": "frente", "tamanho_rosto": 0.08, "perfil_fracao": 0.0}
SEM_ROSTO = {"tipo": "sem_rosto", "lado": "frente", "tamanho_rosto": None}
TRANSCRICAO = {"idioma": "pt", "segmentos": [
    {"inicio": 0.1, "fim": 1.8, "texto": "Gente, olha isso",
     "palavras": [{"inicio": 0.1, "fim": 0.5, "palavra": "Gente,"},
                  {"inicio": 0.6, "fim": 1.0, "palavra": "olha"},
                  {"inicio": 1.1, "fim": 1.8, "palavra": "isso"}]},
    {"inicio": 4.2, "fim": 5.6, "texto": "Comprei no link"},
]}  # fmt: skip


def _fonte(clipe: Path, medidas: list[dict | None], rights: str = Rights.OWN) -> str:
    """Fonte com as tomadas do clipe sintético e o enquadramento que o teste quer."""
    with session_scope() as session:
        projeto = services.create_project(session, f"Decompor {rights}")
        fonte = services.import_source(session, projeto, clipe, rights=rights)
        shots = sorted(fonte.shots, key=lambda s: s.index)
        assert len(shots) == len(medidas)
        for shot, medida in zip(shots, medidas, strict=True):
            shot.meta = {} if medida is None else {"enquadramento": medida}
        return fonte.id


def _decompor(fonte_id: str, **kw) -> dict:
    with session_scope() as session:
        return decompor(session, session.get(Source, fonte_id), **kw)


def test_rosto_com_fala_sem_rosto_e_tipos_por_tomada(clipe_sintetico):
    fonte = _fonte(clipe_sintetico, [ROSTO, SEM_ROSTO, ROSTO])
    plano = _decompor(fonte, transcricao=TRANSCRICAO, qualidade="rascunho")
    normal = pl.normalizar(plano)  # sai válido
    assert normal["global"]["qualidade"] == "rascunho"
    b0, b1, b2 = plano["blocos"]
    assert [b["id"] for b in plano["blocos"]] == ["t000", "t001", "t002"]
    assert b0["tipo"] == "fala_para_camera" and b0["revisar"]["confianca"] == "alta"
    assert b0["texto"]["fala"] == "Gente, olha isso"  # palavra a palavra, dentro da tomada
    assert b0["fonte"] == {"tomadas": [0]}
    assert b1["tipo"] == "b_roll" and "sem rosto" in b1["revisar"]["aviso"]
    assert b2["tipo"] == "fala_para_camera" and b2["texto"]["fala"] == "Comprei no link"
    with session_scope() as session:
        shots = sorted(session.get(Source, fonte).shots, key=lambda s: s.index)
        for bloco, shot in zip(plano["blocos"], shots, strict=True):
            assert bloco["duracao_s"] == pytest.approx(shot.end - shot.start, abs=1e-3)


def test_vizinhas_do_mesmo_tipo_nao_se_juntam(clipe_sintetico):
    fonte = _fonte(clipe_sintetico, [ROSTO, ROSTO, ROSTO])
    transcricao = {"segmentos": [{"inicio": 0.0, "fim": 6.0, "texto": "uma fala só",
                                  "palavras": [{"inicio": i, "fim": i + 0.5, "palavra": f"p{i}"}
                                               for i in range(6)]}]}  # fmt: skip
    plano = _decompor(fonte, transcricao=transcricao)
    assert [b["tipo"] for b in plano["blocos"]] == ["fala_para_camera"] * 3  # 3 blocos, não 1
    assert [b["fonte"]["tomadas"] for b in plano["blocos"]] == [[0], [1], [2]]
    assert plano["blocos"][0]["texto"]["fala"] == "p0 p1"


def test_rosto_sem_fala_com_e_sem_produto_e_sem_rosto_com_produto(clipe_sintetico):
    fonte = _fonte(clipe_sintetico, [ROSTO, SEM_ROSTO, CORPO], rights=Rights.REFERENCE)
    so_primeira = {"segmentos": [{"inicio": 0.2, "fim": 1.0, "texto": "oi"}]}
    sem_produto = _decompor(fonte, transcricao=so_primeira)
    b1, b2 = sem_produto["blocos"][1:]
    assert b1["tipo"] == "b_roll" and "terceiros" in b1["revisar"]["aviso"]
    assert b2["tipo"] == "fala_para_camera" and b2["revisar"]["confianca"] == "baixa"
    assert "rosto pequeno" in b2["revisar"]["aviso"] and "sem fala" in b2["revisar"]["aviso"]
    com_produto = _decompor(fonte, transcricao=so_primeira, produto="of_creme")
    pl.normalizar(com_produto)
    c1, c2 = com_produto["blocos"][1:]
    assert c1["tipo"] == "close_do_produto" and c1["elementos"] == {"produto": "of_creme"}
    assert c1["fonte"] == {}  # o material real do produto, não a tomada de terceiros
    assert c2["tipo"] == "produto_na_mao" and c2["elementos"] == {"produto": "of_creme"}
    assert c2["fonte"] == {"tomadas": [2]}


def test_sem_transcricao_e_sem_enquadramento_viram_aviso(clipe_sintetico):
    fonte = _fonte(clipe_sintetico, [ROSTO, None, {"erro": "não deu"}])
    plano = _decompor(fonte)
    b0, b1, b2 = plano["blocos"]
    assert b0["tipo"] == "fala_para_camera" and b0["revisar"]["confianca"] == "media"
    assert "sem transcrição" in b0["revisar"]["aviso"] and "texto" not in b0
    for b in (b1, b2):
        assert b["tipo"] == "b_roll" and b["revisar"]["confianca"] == "baixa"
        assert "não foi medido" in b["revisar"]["aviso"]
    pl.normalizar(plano)


def test_tomadas_escolhidas_e_tomada_que_nao_existe(clipe_sintetico):
    fonte = _fonte(clipe_sintetico, [ROSTO, SEM_ROSTO, ROSTO])
    plano = _decompor(fonte, tomadas=[2, 0], transcricao=TRANSCRICAO)
    assert [b["id"] for b in plano["blocos"]] == ["t000", "t002"]  # na ordem do vídeo
    with pytest.raises(ValueError, match=r"tomada\(s\) \[7\] não existe"):
        _decompor(fonte, tomadas=[7])


def test_tomada_curta_fica_imagem_de_apoio(clipe_sintetico):
    fonte = _fonte(clipe_sintetico, [ROSTO, ROSTO, ROSTO])
    with session_scope() as session:
        shot = sorted(session.get(Source, fonte).shots, key=lambda s: s.index)[1]
        shot.end = shot.start + 0.3
    plano = _decompor(fonte, transcricao=TRANSCRICAO)
    curto = plano["blocos"][1]
    assert curto["tipo"] == "b_roll" and curto["duracao_s"] == 0.5
    assert "tomada curta" in curto["revisar"]["aviso"]
    pl.normalizar(plano)


def test_le_a_transcricao_que_o_banco_ja_tem(clipe_sintetico, tmp_path):
    import json

    fonte = _fonte(clipe_sintetico, [ROSTO, SEM_ROSTO, ROSTO])
    arquivo = tmp_path / "transcricao.json"
    arquivo.write_text(json.dumps(TRANSCRICAO, ensure_ascii=False), encoding="utf-8")
    with session_scope() as session:
        source = session.get(Source, fonte)
        assert transcricao_guardada(session, source) is None
        job = Job(project_id=source.project_id, source_id=source.id, recipe="modelar", params={})
        session.add(job)
        session.flush()
        tarefa = Task(job_id=job.id, key="fonte/transcrever", capability=Cap.TRANSCRIBE,
                      inputs={"video": {"artifact": source.artifact_id}})  # fmt: skip
        session.add(tarefa)
        session.flush()
        art = artifacts.put_file(session, arquivo)
        session.add(Attempt(task_id=tarefa.id, number=1, status=Status.DONE, provider="teste",
                            outputs={"transcricao": art.id}))  # fmt: skip
        session.flush()
        session.expire(tarefa, ["attempts"])
        assert transcricao_guardada(session, source)["segmentos"][1]["texto"] == "Comprei no link"
        plano = decompor(session, source)
    assert plano["blocos"][0]["texto"]["fala"] == "Gente, olha isso"
    assert plano["blocos"][0]["revisar"]["confianca"] == "alta"


def test_limite_de_blocos_avisa_no_ultimo(clipe_sintetico, monkeypatch):
    fonte = _fonte(clipe_sintetico, [ROSTO, ROSTO, ROSTO])
    monkeypatch.setattr(pl, "BLOCOS_MAX", 2)
    plano = _decompor(fonte, transcricao=TRANSCRICAO)
    assert len(plano["blocos"]) == 2
    ultimo = plano["blocos"][-1]["revisar"]
    assert ultimo["confianca"] == "baixa" and "mais 1 tomada" in ultimo["aviso"]
