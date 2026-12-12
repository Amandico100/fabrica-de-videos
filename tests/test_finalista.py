"""Escolher a finalista (rodada 4, B1): a etapa do laço de qualidade guarda vencedora + finalistas;
o dono troca a imagem por outra finalista, sem gerar nem cobrar nada, e só o que depende dela
roda de novo.

Provedores falsos (nada de rede, nada de gasto); o motor roda de verdade.
"""

from __future__ import annotations

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

import fabrica.api as api_mod
from fabrica import catalog, engine, recipes, services
from fabrica.catalog import Entry
from fabrica.db import Evidence, Job, Status, session_scope
from fabrica.providers import register
from fabrica.providers.base import Cap, RunContext, RunResult
from fabrica.recipes import Recipe, TaskSpec, ref


class LacoFalso:
    """Imita o laço de qualidade: devolve a vencedora (`imagem`), as finalistas 2 e 3 e o
    registro das candidatas (nota do juiz e medidas) na base do custo."""

    id = "laco-falso"
    chamadas = 0

    def run(self, ctx: RunContext) -> RunResult:
        type(self).chamadas += 1
        ctx.workdir.mkdir(parents=True, exist_ok=True)
        saidas = {}
        for nome, conteudo in (("imagem", b"vencedora"), ("finalista_2", b"segunda"),
                               ("finalista_3", b"terceira")):  # fmt: skip
            caminho = ctx.workdir / f"{nome}.png"
            caminho.write_bytes(conteudo)
            saidas[nome] = caminho
        rodadas = [
            {"candidata": "r1c1", "situacao": "aprovada", "medida_local": {"nitidez": 0.9},
             "juiz": {"nota": 8.5, "aprovado": True, "motivo": "boa"}},
            {"candidata": "r1c2", "situacao": "reprovada", "medida_local": {"nitidez": 0.7},
             "juiz": {"nota": 7.0, "aprovado": False, "motivo": "mão estranha"}},
            {"candidata": "r1c3", "situacao": "reprovada", "medida_local": {"nitidez": 0.6},
             "juiz": {"nota": 6.0, "aprovado": False, "motivo": "luz"}},
        ]  # fmt: skip
        return RunResult(outputs=saidas, evidence=Evidence.SIMULATED, model="laço falso",
                         cost_usd=0.03, cost_basis={
                             "tipo": "teste", "rodadas": rodadas,
                             "laco": {"finalistas": ["r1c1", "r1c2", "r1c3"]}})  # fmt: skip


class UsaImagem:
    """Etapa seguinte: anota qual imagem recebeu."""

    id = "usa-imagem-falso"
    recebidas: list[bytes] = []

    def run(self, ctx: RunContext) -> RunResult:
        conteudo = Path(ctx.one("imagem")).read_bytes()
        type(self).recebidas.append(conteudo)
        ctx.workdir.mkdir(parents=True, exist_ok=True)
        saida = ctx.workdir / "usada.txt"
        saida.write_bytes(b"usei " + conteudo)
        return RunResult(outputs={"resultado": saida}, evidence=Evidence.SIMULATED,
                         model="falso")  # fmt: skip


register(LacoFalso())
register(UsaImagem())
_LOAD_REAL = catalog.load
_EXTRAS = (Entry("laco-falso", Cap.KEYFRAME, "laco-falso", "bancada"),
           Entry("usa-imagem-falso", Cap.IMAGE_EDIT, "usa-imagem-falso", "bancada"))  # fmt: skip


def _plano(job, source, shots):
    return [
        TaskSpec("t000/quadro", Cap.KEYFRAME),
        TaskSpec("t000/usar", Cap.IMAGE_EDIT, inputs={"imagem": ref("t000/quadro", "imagem")},
                 depends_on=["t000/quadro"]),
    ]


@pytest.fixture(autouse=True)
def receita_falsa(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setattr(catalog, "load",
                        lambda path=catalog.CATALOG_PATH: _LOAD_REAL(path) + _EXTRAS)
    monkeypatch.setitem(recipes._RECIPES, "finalistas_teste", Recipe(
        id="finalistas_teste", title="teste", description="teste", plan=_plano,
        precisa_de_fonte=False))  # fmt: skip
    LacoFalso.chamadas = 0
    UsaImagem.recebidas = []


def _trabalho() -> str:
    with session_scope() as session:
        projeto = services.create_project(session, "Finalistas")
        job = engine.create_job(session, project_id=projeto.id, source_id=None,
                                recipe_id="finalistas_teste", provider_overrides={
                                    Cap.KEYFRAME: "laco-falso",
                                    Cap.IMAGE_EDIT: "usa-imagem-falso"})  # fmt: skip
        return job.id


def test_get_mostra_finalistas_e_escolher_a_2_refaz_so_quem_usa(monkeypatch):
    enviados: list[str] = []
    monkeypatch.setattr(api_mod.runner, "submit", lambda j: enviados.append(j) or True)
    cliente = TestClient(api_mod.app)
    job_id = _trabalho()
    assert engine.run_job(job_id) == Status.DONE
    detalhe = cliente.get(f"/api/trabalhos/{job_id}").json()
    tarefas = {t["chave"]: t for t in detalhe["tarefas"]}
    finalistas = tarefas["t000/quadro"]["finalistas"]
    assert [f["numero"] for f in finalistas] == [1, 2, 3]
    assert [f["nota_do_juiz"] for f in finalistas] == [8.5, 7.0, 6.0]
    assert finalistas[1]["medidas"] == {"nitidez": 0.7} and finalistas[1]["candidata"] == "r1c2"
    assert [f["em_uso"] for f in finalistas] == [True, False, False]
    assert finalistas[0]["url"].startswith("/api/artefatos/")
    assert tarefas["t000/usar"]["finalistas"] == []

    resposta = cliente.post(f"/api/trabalhos/{job_id}/finalista",
                            json={"tarefa": "t000/quadro", "finalista": 2})
    assert resposta.status_code == 200, resposta.text
    corpo = resposta.json()
    assert corpo["troca"]["refazer"] == ["t000/usar"] and enviados == [job_id]
    tarefas = {t["chave"]: t for t in corpo["tarefas"]}
    quadro = tarefas["t000/quadro"]
    assert quadro["estado"] == Status.DONE
    assert quadro["resultado"]["imagem"] == finalistas[1]["url"]
    assert [f["em_uso"] for f in quadro["finalistas"]] == [False, True, False]
    nova = quadro["tentativas"][-1]
    assert nova["custo_usd"] == 0.0 and nova["base_custo"]["por"] == "dono"
    assert nova["base_custo"]["finalista_escolhida"] == 2
    assert quadro["escolhida"] == nova["numero"]
    assert tarefas["t000/usar"]["estado"] == Status.STALE
    assert corpo["estado"] == Status.PENDING

    # O laço NÃO roda de novo (nada é cobrado); só quem usa a imagem.
    assert engine.run_job(job_id) == Status.DONE
    assert LacoFalso.chamadas == 1
    assert UsaImagem.recebidas[-1] == b"segunda"
    with session_scope() as session:
        resumo = engine.summarize(session, job_id)
        assert resumo.simulated_cost_usd == pytest.approx(0.03)  # o custo não dobrou

    # Voltar para a 1 (a do juiz) também vale.
    de_volta = cliente.post(f"/api/trabalhos/{job_id}/finalista",
                            json={"tarefa": "t000/quadro", "finalista": 1}).json()
    quadro = {t["chave"]: t for t in de_volta["tarefas"]}["t000/quadro"]
    assert quadro["resultado"]["imagem"] == finalistas[0]["url"]
    engine.run_job(job_id)
    assert UsaImagem.recebidas[-1] == b"vencedora"
    # Escolher a que já está em uso não muda nada.
    igual = cliente.post(f"/api/trabalhos/{job_id}/finalista",
                         json={"tarefa": "t000/quadro", "finalista": 1}).json()
    assert igual["troca"]["mudou"] is False


def test_finalista_erros_claros(monkeypatch):
    monkeypatch.setattr(api_mod.runner, "submit", lambda j: True)
    cliente = TestClient(api_mod.app)
    job_id = _trabalho()
    url = f"/api/trabalhos/{job_id}/finalista"
    # Antes de rodar: a etapa ainda não tem finalistas.
    antes = cliente.post(url, json={"tarefa": "t000/quadro", "finalista": 2})
    assert antes.status_code == 409 and "não tem finalistas" in antes.json()["detail"]
    engine.run_job(job_id)
    sem = cliente.post(url, json={"tarefa": "t000/usar", "finalista": 2})
    assert sem.status_code == 409 and "pedir correção" in sem.json()["detail"]
    fora = cliente.post(url, json={"tarefa": "t000/quadro", "finalista": 5})
    assert fora.status_code == 400 and "tem: 1, 2, 3" in fora.json()["detail"]
    assert cliente.post(url, json={"tarefa": "t9/nada", "finalista": 2}).status_code == 400
    assert cliente.post("/api/trabalhos/job_nada/finalista",
                        json={"tarefa": "t000/quadro", "finalista": 2}).status_code == 404
    monkeypatch.setattr(api_mod.runner, "is_active", lambda j: True)
    rodando = cliente.post(url, json={"tarefa": "t000/quadro", "finalista": 2})
    assert rodando.status_code == 409 and "rodando" in rodando.json()["detail"]
    with session_scope() as session:
        quadro = next(t for t in session.get(Job, job_id).tasks if t.key == "t000/quadro")
        assert len(quadro.attempts) == 1  # nada mudou
