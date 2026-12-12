"""SPEC-020, segunda fase — teto do lote, teto do dia, pausa, variações, estratégia de venda,
fila de verdade do painel e banco antigo. Provedores falsos: nenhuma chamada paga de verdade.
"""

from __future__ import annotations

import dataclasses
import json
import shutil
import sqlite3
import time
from datetime import timedelta
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

import fabrica.api as api_mod
from fabrica import catalog, db, engine, formatos, gastos, recipes
from fabrica.catalog import Entry
from fabrica.config import REPO_ROOT, get_settings
from fabrica.db import Attempt, Evidence, Job, Source, Task, session_scope
from fabrica.providers import register
from fabrica.providers.base import Cap, RunContext, RunResult
from fabrica.recipes import Campo, Recipe, TaskSpec

_CLIPE: dict[str, Path] = {}
PRECO = 0.04


class PagoFalso:
    """"Pago" de mentira: US$ 0,04 por chamada, entrega um vídeo pronto, conta chamadas."""

    id = "maq-pago"
    metered = True
    externo = True
    chamadas = 0

    def estimate_cost(self, ctx: RunContext):
        return PRECO, {"regra": "fixo de teste"}

    def run(self, ctx: RunContext) -> RunResult:
        type(self).chamadas += 1
        out = ctx.workdir / "final.mp4"
        out.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(_CLIPE["clipe"], out)
        evidencia = ctx.params.get("evidencia", Evidence.GENERATIVE)
        return RunResult(outputs={"video": out}, evidence=evidencia, model="falso",
                         cost_usd=PRECO, cost_basis={"tipo": "teste"})  # fmt: skip


register(PagoFalso())
_LOAD_REAL = catalog.load
_EXTRAS = (Entry("maq-pago-final", Cap.IMAGE_GENERATE, "maq-pago", "bancada"),
           Entry("maq-simulado-final", Cap.FACE_SIMILARITY, "maq-gratis", "bancada"))


class GratisFalso:
    """Grátis, rotulado simulado: só para provar a fila de verdade do painel."""

    id = "maq-gratis"

    def run(self, ctx: RunContext) -> RunResult:
        out = ctx.workdir / "final.mp4"
        out.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(_CLIPE["clipe"], out)
        return RunResult(outputs={"video": out}, evidence=Evidence.SIMULATED, model="simulado")


register(GratisFalso())


def _plano(job: Job, source: Source | None, shots: list) -> list[TaskSpec]:
    cap = Cap.FACE_SIMILARITY if job.params.get("gratis") else Cap.IMAGE_GENERATE
    return [TaskSpec("final/montar", cap, params={"evidencia": Evidence.GENERATIVE})]


RECEITA = Recipe(id="produto_narrado", title="loja de teste", description="teste", plan=_plano,
                 precisa_de_fonte=False,
                 campos=(Campo("variacao", "Variação", "opcao", opcoes=("1", "2", "3")),))
PROVEDORES = {Cap.IMAGE_GENERATE: "maq-pago-final", Cap.FACE_SIMILARITY: "maq-simulado-final"}


@pytest.fixture(autouse=True)
def ambiente(monkeypatch: pytest.MonkeyPatch, clipe_sintetico: Path):
    _CLIPE["clipe"] = clipe_sintetico
    monkeypatch.setattr(catalog, "load",
                        lambda path=catalog.CATALOG_PATH: _LOAD_REAL(path) + _EXTRAS)
    monkeypatch.setattr(formatos, "carregar_receitas_extras", lambda: {})
    monkeypatch.setitem(recipes._RECIPES, "produto_narrado", RECEITA)
    monkeypatch.setenv("FABRICA_SPEND_CAP_USD", "5")
    get_settings.cache_clear()
    PagoFalso.chamadas = 0


@pytest.fixture
def api() -> TestClient:
    return TestClient(api_mod.app)


@pytest.fixture
def fila(monkeypatch: pytest.MonkeyPatch) -> list[str]:
    enviados: list[str] = []
    monkeypatch.setattr(api_mod.runner, "submit", lambda job_id: enviados.append(job_id) or True)
    return enviados


def _campanha(api: TestClient, **extra) -> tuple[str, dict]:
    slug = api.post("/api/projetos", json={"nome": "Tetos"}).json()["slug"]
    oferta = api.post(f"/api/projetos/{slug}/ofertas",
                      json={"nome": "Mop", "tipo": "produto_fisico"}).json()
    campanha = api.post(f"/api/projetos/{slug}/campanhas", json={
        "oferta_id": oferta["id"], "formato": "produto_narrado", "provedores": PROVEDORES,
        **extra}).json()  # fmt: skip
    return slug, campanha


def _lote(api: TestClient, campanha: dict, n: int, teto: float, **extra) -> dict:
    criado = api.post(f"/api/campanhas/{campanha['id']}/lotes",
                      json={"quantidade": n, "teto_usd": teto, "confirmar": True, **extra})
    assert criado.status_code == 201, criado.text
    return criado.json()


def _tentativas(job_id: str) -> int:
    with session_scope() as s:
        return s.query(Attempt).join(Task).filter(Task.job_id == job_id).count()


# ---------------------------------------------------------------- teto do lote


def test_teto_do_lote_para_os_que_faltam_e_aumentar_solta(api: TestClient, fila):
    _, campanha = _campanha(api)
    lote = _lote(api, campanha, 4, 0.10)
    jobs = [i["job_id"] for i in lote["itens"]]
    assert lote["teto_usd"] == 0.10
    resultados = [engine.run_job(j) for j in jobs]
    assert resultados == ["concluido", "concluido", "parado", "parado"]
    assert PagoFalso.chamadas == 2  # a 3ª chamada nunca saiu
    assert [_tentativas(j) for j in jobs] == [1, 1, 0, 0]  # parado não abre tentativa
    visto = api.get(f"/api/lotes/{lote['id']}").json()
    assert visto["contagem"]["pronto"] == 2 and visto["contagem"]["parado"] == 2
    assert visto["gasto_pago_usd"] == pytest.approx(0.08)
    parada = visto["itens"][2]["parada"]
    assert parada["tipo"] == "lote"
    assert "o lote parou porque chegou ao teto de US$ 0.10" in parada["motivo"]
    assert "Aumente o teto do lote" in parada["motivo"]
    assert any("parados por teto" in a for a in visto["avisos"])
    assert engine.run_job(jobs[2]) == "parado" and PagoFalso.chamadas == 2  # continua barrado

    acima = api.post(f"/api/lotes/{lote['id']}/teto", json={"teto_usd": 50})
    assert acima.status_code == 400 and "teto da instalação" in acima.json()["detail"]
    fila.clear()
    pouco = api.post(f"/api/lotes/{lote['id']}/teto", json={"teto_usd": 0.12})
    assert pouco.status_code == 200 and fila == jobs[2:]  # cada um cabe sozinho: voltam
    assert [i["estado"] for i in pouco.json()["itens"]][2:] == ["na_fila", "na_fila"]
    # US$ 0,12 só paga mais um: o primeiro a rodar passa, o outro para de novo.
    assert [engine.run_job(j) for j in jobs[2:]] == ["concluido", "parado"]
    fila.clear()
    subiu = api.post(f"/api/lotes/{lote['id']}/teto", json={"teto_usd": 0.16, "motivo": "ok"})
    assert subiu.status_code == 200 and fila == [jobs[3]]
    assert [a["para"] for a in subiu.json()["alteracoes_teto"]] == [0.12, 0.16]
    assert engine.run_job(jobs[3]) == "concluido" and PagoFalso.chamadas == 4
    assert api.get(f"/api/lotes/{lote['id']}").json()["situacao"] == "concluido"


def test_teto_do_lote_obrigatorio_e_nunca_acima_da_instalacao(api: TestClient, fila):
    _, campanha = _campanha(api)
    url = f"/api/campanhas/{campanha['id']}/lotes"
    sem = api.post(url, json={"quantidade": 2, "confirmar": True})
    assert sem.status_code == 400 and "defina o teto do lote" in sem.json()["detail"]
    with session_scope() as s:
        assert s.query(Job).count() == 0
    for teto in (0, -1, "muito", 6):
        resposta = api.post(url, json={"quantidade": 1, "teto_usd": teto})
        assert resposta.status_code == 400, teto
    rascunho = api.post(url, json={"quantidade": 2}).json()
    assert any("defina o teto" in a for a in rascunho["avisos"])
    assert rascunho["estimativa"]["teto_sugerido_usd"] > 0


# ---------------------------------------------------------------- teto do dia


def test_teto_do_dia_do_projeto_solta_sozinho_no_dia_seguinte(api: TestClient, fila,
                                                              monkeypatch):  # fmt: skip
    slug, campanha = _campanha(api)
    salvo = api.put(f"/api/projetos/{slug}/padroes",
                    json={"valores": {"teto_por_dia_usd": 0.05}})
    assert salvo.status_code == 200, salvo.text
    lote = _lote(api, campanha, 2, 1.0)
    jobs = [i["job_id"] for i in lote["itens"]]
    assert engine.run_job(jobs[0]) == "concluido"
    assert engine.run_job(jobs[1]) == "parado" and PagoFalso.chamadas == 1
    with session_scope() as s:
        parada = s.get(Job, jobs[1]).parada
    assert parada["tipo"] == "dia_projeto" and "teto do dia de US$ 0.05" in parada["motivo"]
    assert parada["libera_em"]
    amanha = gastos.agora() + timedelta(days=1)
    monkeypatch.setattr(gastos, "agora", lambda: amanha)
    assert engine.run_job(jobs[1]) == "concluido" and PagoFalso.chamadas == 2


# ---------------------------------------------------------------- pausar e retomar


def test_pausar_e_retomar_o_lote(api: TestClient, fila):
    _, campanha = _campanha(api)
    lote = _lote(api, campanha, 3, 1.0)
    jobs = [i["job_id"] for i in lote["itens"]]
    assert engine.run_job(jobs[0]) == "concluido"
    pausado = api.post(f"/api/lotes/{lote['id']}/pausar")
    assert pausado.status_code == 200, pausado.text
    corpo = pausado.json()
    assert corpo["estado"] == "pausado" and corpo["situacao"] == "pausado"
    assert [i["estado"] for i in corpo["itens"]] == ["pronto", "pausado", "pausado"]
    assert engine.run_job(jobs[1]) == "parado" and PagoFalso.chamadas == 1
    # Vídeo que estava rodando na hora da pausa: a próxima etapa paga é barrada.
    with session_scope() as s:
        job = s.get(Job, jobs[2])
        job.parada, job.status = None, "pendente"
    assert engine.run_job(jobs[2]) == "parado" and PagoFalso.chamadas == 1
    with session_scope() as s:
        assert s.get(Job, jobs[2]).parada["tipo"] == "pausa"
    assert _tentativas(jobs[2]) == 0
    assert api.post(f"/api/lotes/{lote['id']}/pausar").status_code == 409

    fila.clear()
    retomado = api.post(f"/api/lotes/{lote['id']}/retomar")
    assert retomado.status_code == 200 and sorted(fila) == sorted(jobs[1:])
    assert retomado.json()["estado"] == "confirmado"
    assert [engine.run_job(j) for j in jobs[1:]] == ["concluido", "concluido"]
    assert api.post(f"/api/lotes/{lote['id']}/retomar").status_code == 409
    rascunho = api.post(f"/api/campanhas/{campanha['id']}/lotes", json={"quantidade": 1}).json()
    assert api.post(f"/api/lotes/{rascunho['id']}/pausar").status_code == 409


# ---------------------------------------------------------------- variações


def test_variacoes_de_um_video_pronto(api: TestClient, fila, monkeypatch):
    _, campanha = _campanha(api)
    lote = _lote(api, campanha, 2, 1.0)
    base, outro = (i["job_id"] for i in lote["itens"])
    url = f"/api/lotes/{lote['id']}/variacoes"
    cedo = api.post(url, json={"job_id": base, "quantidade": 1})
    assert cedo.status_code == 409 and "ainda não está pronto" in cedo.json()["detail"]
    engine.run_job(base)
    fila.clear()
    pedido = api.post(url, json={"job_id": base, "quantidade": 2})
    assert pedido.status_code == 201, pedido.text
    novos = pedido.json()["itens"][2:]
    assert [i["ordem"] for i in novos] == [3, 4] and fila == [i["job_id"] for i in novos]
    with session_scope() as s:
        params = [s.get(Job, i["job_id"]).params for i in novos]
    assert [p["variacao"] for p in params] == [2, 3]
    assert {p["variacao_de"] for p in params} == {base}
    assert all(p["lote_producao"] == lote["id"] for p in params)  # o teto do lote vale
    demais = api.post(url, json={"job_id": base, "quantidade": 1})
    assert demais.status_code == 400 and "máximo é 3" in demais.json()["detail"]
    de_variacao = api.post(url, json={"job_id": novos[0]["job_id"], "quantidade": 1})
    assert de_variacao.status_code == 400 and "vídeo-base" in de_variacao.json()["detail"]
    assert api.post(url, json={"job_id": "job_nada"}).status_code == 404

    sem_variacao = dataclasses.replace(RECEITA, campos=())
    monkeypatch.setitem(recipes._RECIPES, "produto_narrado", sem_variacao)
    engine.run_job(outro)
    recusado = api.post(url, json={"job_id": outro, "quantidade": 1})
    assert recusado.status_code == 409 and "ainda não faz variação" in recusado.json()["detail"]


# ---------------------------------------------------------------- estratégia de venda


def test_formatos_trazem_estrategia_de_venda_e_nada_congelado(api: TestClient):
    cartoes = api.get("/api/formatos").json()
    assert "congelad" not in json.dumps(cartoes, ensure_ascii=False).lower()
    for cartao in cartoes:
        if cartao.get("familia") == "blocos":
            continue  # formato de blocos: a estratégia vem do próprio arquivo do formato
        e = cartao["estrategia"]
        assert len(e["ganchos"]) == 3 and len(e["chamadas"]) == 2, cartao["id"]
        assert [p["parte"] for p in e["estrutura"]] == ["gancho", "prova", "chamada"]
        assert set(e["link_por_rede"]) == set(e["redes"]) and e["redes"]
        assert e["duracao"]["min_s"] < e["duracao"]["max_s"]
        assert e["duracao"]["texto"].endswith("💭")
        assert {"regua", "24h", "72h_promissor", "7d_vencedor"} <= set(e["medicao"])
        assert "3 vezes a mediana" in e["medicao"]["72h_promissor"]
        assert any("selo de IA" in r for r in e["regras"])
        assert any("depoimento" in r for r in e["regras"])
        assert e["tipos_oferta"] and e["serve_para"]
        if cartao["situacao"] == "em_construcao":
            assert cartao["bloqueio"].startswith("falta"), cartao["id"]
    loja = {c["id"]: c for c in cartoes}["achadinhos"]["estrategia"]
    assert {"tiktok", "shopee", "kwai", "facebook", "mercadolivre"} <= set(loja["redes"])


def test_campanha_sobrepoe_a_estrategia_do_formato(api: TestClient):
    _, campanha = _campanha(api)
    assert campanha["estrategia"] is None
    padrao = campanha["estrategia_efetiva"]
    url = f"/api/campanhas/{campanha['id']}"
    mudada = api.patch(url, json={"estrategia": {
        "ganchos": ["a", "b", "c"], "cadencia": {"conta_nova": "1 por dia"}}}).json()
    efetiva = mudada["estrategia_efetiva"]
    assert efetiva["ganchos"] == ["a", "b", "c"] and efetiva["chamadas"] == padrao["chamadas"]
    assert efetiva["cadencia"]["conta_nova"] == "1 por dia"
    assert efetiva["cadencia"]["variacoes"] == padrao["cadencia"]["variacoes"]
    assert formatos.estrategia("produto_narrado")["ganchos"] == padrao["ganchos"]  # intacto
    ruim = api.patch(url, json={"estrategia": {"preco_magico": 1}})
    assert ruim.status_code == 400 and "estratégia não tem" in ruim.json()["detail"]
    ruim = api.patch(url, json={"estrategia": {"ganchos": "um só"}})
    assert ruim.status_code == 400
    assert api.patch(url, json={"estrategia": None}).json()["estrategia"] is None


# ---------------------------------------------------------------- contas em todas as redes


def test_todas_as_redes_e_campanha_em_todas_as_contas(api: TestClient):
    slug, _ = _campanha(api)
    redes = ["tiktok", "instagram", "facebook", "youtube", "kwai", "shopee", "mercadolivre",
             "outra"]  # fmt: skip
    ids = []
    for rede in redes:
        criada = api.post(f"/api/projetos/{slug}/contas", json={"rede": rede, "arroba": "@loja"})
        assert criada.status_code == 201, (rede, criada.text)
        ids.append(criada.json()["id"])
    api.patch(f"/api/contas/{ids[-1]}", json={"saude": "parada"})
    oferta = api.get(f"/api/projetos/{slug}/ofertas").json()[0]
    campanha = api.post(f"/api/projetos/{slug}/campanhas", json={
        "oferta_id": oferta["id"], "formato": "achadinhos", "contas": "todas"}).json()
    assert sorted(campanha["contas"]) == sorted(ids[:-1])  # a conta parada fica de fora
    assert set(api.get("/api/maquina/opcoes").json()["redes"]) >= set(redes)


# ---------------------------------------------------------------- fila de verdade do painel


def test_lote_roda_pela_fila_de_verdade_do_painel(api: TestClient):
    _, campanha = _campanha(api, params={"gratis": True})
    lote = _lote(api, campanha, 2, 0.5)
    fim = time.monotonic() + 180
    while time.monotonic() < fim:
        visto = api.get(f"/api/lotes/{lote['id']}").json()
        ativos = any(api_mod.runner.is_active(i["job_id"]) for i in visto["itens"])
        if visto["situacao"] == "concluido" and not ativos:
            break
        time.sleep(0.5)
    else:
        raise AssertionError(f"o lote não terminou pela fila: {visto['contagem']}")
    assert visto["evidencia"] == "simulado" and visto["gasto_pago_usd"] == 0.0
    assert all(i["video"] for i in visto["itens"])


# ---------------------------------------------------------------- banco antigo


def test_banco_antigo_de_verdade_ganha_as_tabelas_novas(tmp_path: Path):
    """Cópia do banco real (lida só para leitura, pela cópia oficial do SQLite) aberta com o
    código novo: tabelas novas aparecem e nada do que existia some. O original não é tocado."""
    original = REPO_ROOT / "dados" / "fabrica.db"
    if not original.is_file():
        pytest.skip("sem banco real nesta máquina")
    antes = original.stat().st_mtime
    copia = get_settings().data_dir / "fabrica.db"
    copia.parent.mkdir(parents=True, exist_ok=True)
    fonte = sqlite3.connect(f"file:{original.as_posix()}?mode=ro", uri=True)
    destino = sqlite3.connect(copia)
    with destino:
        fonte.backup(destino)
    contagem = {t: destino.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]
                for t in ("projects", "jobs", "attempts")}  # fmt: skip
    # Simula o banco da primeira fase: tabelas da máquina sem as colunas novas.
    destino.execute("DROP TABLE IF EXISTS campanhas")
    destino.execute("CREATE TABLE campanhas (id VARCHAR PRIMARY KEY, project_id VARCHAR, "
                    "nome VARCHAR, oferta_id VARCHAR, formato VARCHAR, contas JSON, "
                    "qualidade VARCHAR, personagem_id VARCHAR, params JSON, provedores JSON, "
                    "legenda TEXT, hashtags JSON, estado VARCHAR, criado_em DATETIME)")
    destino.commit()
    destino.close()
    fonte.close()

    db.reset_engine()
    engine_novo = db.get_engine()
    with engine_novo.connect() as conn:
        tabelas = {r[0] for r in conn.exec_driver_sql(
            "SELECT name FROM sqlite_master WHERE type='table'")}  # fmt: skip
        assert {"ofertas", "oferta_materiais", "contas", "campanhas", "lotes_producao",
                "itens_lote"} <= tabelas  # fmt: skip
        colunas = {r[1] for r in conn.exec_driver_sql("PRAGMA table_info(campanhas)")}
        assert "estrategia" in colunas
        for tabela, total in contagem.items():
            assert conn.exec_driver_sql(f"SELECT COUNT(*) FROM {tabela}").scalar() == total
    assert original.stat().st_mtime == antes
