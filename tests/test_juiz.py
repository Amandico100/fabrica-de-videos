"""SPEC-008 · Juiz automático do quadro-chave na `modelar`.

Nada aqui usa rede nem chave de verdade: o juiz e o quadro-chave são falsos (ou simulados), e o
corpo do pedido do `openai-juiz` é capturado antes de sair.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from fabrica import catalog, engine
from fabrica.api import app
from fabrica.catalog import Entry
from fabrica.config import get_settings
from fabrica.db import Evidence, Job, Status, Task, session_scope
from fabrica.media import ffmpeg
from fabrica.providers import openai_texto, register
from fabrica.providers.base import Cap, RunContext, RunResult
from fabrica.providers.openai_texto import OpenAIJuiz

# ------------------------------------------------------------------ provedores falsos (só teste)


class QuadroEspiao:
    """Quadro-chave "de verdade" falso: guarda a nota (pedido) que recebeu em cada tentativa."""

    id = "quadro-espiao"
    notas: list[str] = []

    def run(self, ctx: RunContext) -> RunResult:
        type(self).notas.append(ctx.note)
        out = ctx.workdir / "quadro.png"
        ffmpeg.filter_image(ctx.one("quadro"), out, f"hue=h={len(type(self).notas) * 40}")
        return RunResult(outputs={"imagem": out}, evidence=Evidence.GENERATIVE, model="falso")


class JuizFalso:
    """Reprova ou aprova conforme a fila; depois da fila, repete a última resposta."""

    id = "juiz-falso"
    respostas: list[bool] = []
    chamadas = 0
    evidencia = Evidence.GENERATIVE

    def run(self, ctx: RunContext) -> RunResult:
        cls = type(self)
        aprovado = cls.respostas[min(cls.chamadas, len(cls.respostas) - 1)]
        cls.chamadas += 1
        veredito = {
            "aprovado": aprovado,
            "nota": 8.5 if aprovado else 3.0 + cls.chamadas / 10,
            "limiar": float(ctx.params.get("limiar", 7)),
            "motivo": "ok" if aprovado else f"boca fechada na rodada {cls.chamadas}",
            "defeitos": [] if aprovado else ["mão com seis dedos"],
        }
        return RunResult(outputs={}, evidence=cls.evidencia, model="falso", veredito=veredito)


for _p in (QuadroEspiao(), JuizFalso()):
    register(_p)

_EXTRAS = (
    Entry("quadro-espiao", Cap.KEYFRAME, "quadro-espiao", "bancada"),
    Entry("juiz-falso", Cap.JUDGE, "juiz-falso", "bancada"),
)


@pytest.fixture(autouse=True)
def catalogo_com_falsos(monkeypatch: pytest.MonkeyPatch):
    original = catalog.load
    monkeypatch.setattr(catalog, "load", lambda path=catalog.CATALOG_PATH: original(path) + _EXTRAS)
    QuadroEspiao.notas = []
    JuizFalso.respostas = [True]
    JuizFalso.chamadas = 0
    JuizFalso.evidencia = Evidence.GENERATIVE


@pytest.fixture
def api() -> TestClient:
    return TestClient(app)


@pytest.fixture(scope="module")
def foto(clipe_sintetico: Path, tmp_path_factory: pytest.TempPathFactory) -> Path:
    return ffmpeg.frame_at(clipe_sintetico, tmp_path_factory.mktemp("ref") / "lia.png", t=1.0)


def _projeto(api: TestClient, clipe: Path, foto: Path, *, direitos: str = "licenciado"):
    slug = api.post("/api/projetos", json={"nome": f"Juiz {direitos}"}).json()["slug"]
    with clipe.open("rb") as handle:
        fonte = api.post(
            f"/api/projetos/{slug}/fontes",
            files={"arquivo": ("clipe.mp4", handle, "video/mp4")},
            data={"direitos": direitos, "titulo": "Clipe"},
        ).json()
    with foto.open("rb") as handle:
        personagem = api.post(
            f"/api/projetos/{slug}/personagens",
            files={"imagem": ("lia.png", handle, "image/png")},
            data={"nome": "Lia"},
        ).json()
    return fonte["id"], personagem["id"]


FALSOS = {Cap.KEYFRAME: "quadro-espiao", Cap.JUDGE: "juiz-falso",
          Cap.REPLACE_CHARACTER: "simulado"}  # fmt: skip


def _criar(api: TestClient, fonte: str, personagem: str | None, params: dict,
           provedores: dict | None = None):  # fmt: skip
    return api.post("/api/trabalhos", json={
        "fonte_id": fonte, "personagem_id": personagem, "iniciar": False,
        "params": {"tomadas": [0], **params}, "provedores": provedores or FALSOS,
    })  # fmt: skip


def _tarefas(job_id: str) -> dict[str, Task]:
    with session_scope() as session:
        tasks = session.scalars(select(Task).where(Task.job_id == job_id)).all()
        for t in tasks:
            _ = [a.veredito for a in t.attempts]
        session.expunge_all()
        return {t.key: t for t in tasks}


# ------------------------------------------------------------------ plano


def test_plano_com_cada_valor_de_juiz(api: TestClient, clipe_sintetico, foto):
    fonte, personagem = _projeto(api, clipe_sintetico, foto)
    chaves = {}
    for juiz in ("nenhum", "rosto", "ia", "rosto+ia"):
        r = _criar(api, fonte, personagem, {"juiz": juiz, "max_tentativas": 2})
        assert r.status_code == 201, (juiz, r.text)
        chaves[juiz] = _tarefas(r.json()["id"])
    # nenhum: plano igual ao de antes, portão no quadro-chave
    assert not any("conferir" in k for k in chaves["nenhum"])
    assert chaves["nenhum"]["t000/quadro-chave"].gate is True
    # rosto: semelhança local contra o rosto-mestre, portão humano na conferência
    rosto = chaves["rosto"]["t000/conferir-rosto"]
    assert rosto.capability == Cap.FACE_SIMILARITY and rosto.confere == "t000/quadro-chave"
    assert rosto.max_tentativas == 2 and rosto.gate and rosto.params["portao_humano"]
    assert set(rosto.inputs) == {"imagem", "mestre"}
    assert chaves["rosto"]["t000/quadro-chave"].gate is False
    assert "t000/conferir-rosto" in chaves["rosto"]["t000/transformar"].depends_on
    # ia: original, personagem e quadro novo, nesta ordem
    ia = chaves["ia"]["t000/conferir-ia"]
    assert ia.capability == Cap.JUDGE and list(ia.inputs) == ["original", "personagem", "imagens"]
    assert ia.params["tarefa"] == "quadro_chave" and ia.params["limiar"] == 7.0
    # rosto+ia: primeiro o grátis; o pago depende dele e só ele tem o portão humano
    duplo = chaves["rosto+ia"]
    assert "t000/conferir-rosto" in duplo["t000/conferir-ia"].depends_on
    assert not duplo["t000/conferir-rosto"].gate and duplo["t000/conferir-ia"].gate


def test_erros_claros_ao_criar(api: TestClient, clipe_sintetico, foto):
    fonte, personagem = _projeto(api, clipe_sintetico, foto)
    sem_mestre = _criar(api, fonte, None, {"juiz": "rosto", "instrucao": "trocar a camisa"})
    assert sem_mestre.status_code == 400 and "rosto-mestre" in sem_mestre.json()["detail"]
    sozinho = _criar(api, fonte, personagem, {"aprovar_sozinho": True})
    assert sozinho.status_code == 400 and "só funciona com juiz" in sozinho.json()["detail"]
    sem_modelo = _criar(api, fonte, personagem, {"juiz": "ia"}, {Cap.KEYFRAME: "simulado"})
    assert sem_modelo.status_code == 400 and "Modelo do juiz" in sem_modelo.json()["detail"]
    invalido = _criar(api, fonte, personagem, {"juiz": "olhometro"})
    assert invalido.status_code == 400 and "não existe" in invalido.json()["detail"]


# ------------------------------------------------------------------ laço


def test_reprova_refaz_com_o_motivo_e_aprova(api: TestClient, clipe_sintetico, foto):
    fonte, personagem = _projeto(api, clipe_sintetico, foto)
    JuizFalso.respostas = [False, False, True]
    job_id = _criar(api, fonte, personagem, {"juiz": "ia", "max_tentativas": 3}).json()["id"]
    assert engine.run_job(job_id) == Status.WAITING  # portão humano depois do juiz
    assert JuizFalso.chamadas == 3 and len(QuadroEspiao.notas) == 3
    primeira, segunda, terceira = QuadroEspiao.notas
    assert primeira == ""
    assert "boca fechada na rodada 1" in segunda and "seis dedos" in segunda
    # só o motivo da ÚLTIMA reprovação: não acumula
    assert "rodada 2" in terceira and "rodada 1" not in terceira
    assert len(terceira) <= engine.RETORNO_MAX
    tarefas = _tarefas(job_id)
    chave = tarefas["t000/quadro-chave"]
    assert chave.attempts[1].cost_basis["retorno_do_conferente"] == segunda
    conferencia = tarefas["t000/conferir-ia"]
    assert conferencia.gate and not conferencia.approved
    detalhe = api.get(f"/api/trabalhos/{job_id}").json()
    info = next(t for t in detalhe["tarefas"] if t["chave"] == "t000/conferir-ia")
    assert info["aprovada_pelo_conferente"] and info["aguardando_aprovacao"]
    assert not info["reprovada_pelo_conferente"]
    # o "aprovar todos" aprova a conferência aprovada pelo juiz (é o portão do quadro)
    with session_scope() as session:
        assert engine.approve_all(session, job_id)["aprovadas"] == ["t000/conferir-ia"]
    assert _tarefas(job_id)["t000/conferir-ia"].approved


def test_esgota_e_para_na_conferencia(api: TestClient, clipe_sintetico, foto):
    fonte, personagem = _projeto(api, clipe_sintetico, foto)
    JuizFalso.respostas = [False]
    params = {"juiz": "ia", "max_tentativas": 2, "aprovar_sozinho": True}
    job_id = _criar(api, fonte, personagem, params).json()["id"]
    assert engine.run_job(job_id) == Status.WAITING
    assert JuizFalso.chamadas == 2
    tarefas = _tarefas(job_id)
    assert tarefas["t000/conferir-ia"].gate and not tarefas["t000/conferir-ia"].approved
    assert tarefas["t000/transformar"].attempts == []  # o vídeo não rodou
    detalhe = api.get(f"/api/trabalhos/{job_id}").json()
    info = next(t for t in detalhe["tarefas"] if t["chave"] == "t000/conferir-ia")
    assert info["reprovada_pelo_conferente"]
    # reprovada nunca entra no "aprovar todos"
    with session_scope() as session:
        fora = engine.approve_all(session, job_id)
    assert fora["aprovadas"] == [] and fora["de_fora"][0]["tarefa"] == "t000/conferir-ia"
    # pedido de correção humano: contador zera e o portão (não planejado) desliga
    with session_scope() as session:
        engine.redo_task(session, job_id, "t000/quadro-chave", note="abra a boca")
    tarefas = _tarefas(job_id)
    assert tarefas["t000/quadro-chave"].rodadas_auto == 0
    assert tarefas["t000/conferir-ia"].gate is False


def test_aprovar_sozinho_segue_sem_portao_quando_aprovado(api: TestClient, clipe_sintetico, foto):
    fonte, personagem = _projeto(api, clipe_sintetico, foto)
    JuizFalso.respostas = [True]
    params = {"juiz": "ia", "aprovar_sozinho": True}
    job_id = _criar(api, fonte, personagem, params).json()["id"]
    assert engine.run_job(job_id) == Status.DONE
    tarefas = _tarefas(job_id)
    assert not tarefas["t000/conferir-ia"].gate
    assert tarefas["t000/transformar"].status == Status.DONE


def test_correcao_humana_mantem_o_portao_planejado(api: TestClient, clipe_sintetico, foto):
    fonte, personagem = _projeto(api, clipe_sintetico, foto)
    job_id = _criar(api, fonte, personagem, {"juiz": "ia"}).json()["id"]
    assert engine.run_job(job_id) == Status.WAITING
    with session_scope() as session:
        engine.redo_task(session, job_id, "t000/quadro-chave", note="mais luz")
    assert _tarefas(job_id)["t000/conferir-ia"].gate is True


def test_rosto_mais_ia_so_chama_o_pago_se_o_rosto_passou(api: TestClient, clipe_sintetico, foto):
    fonte, personagem = _projeto(api, clipe_sintetico, foto)
    provedores = FALSOS | {Cap.FACE_SIMILARITY: "simulado-semelhanca"}
    params = {"juiz": "rosto+ia", "limiar_rosto": 1.0, "max_tentativas": 2}  # rosto sempre reprova
    job_id = _criar(api, fonte, personagem, params, provedores).json()["id"]
    assert engine.run_job(job_id) == Status.WAITING
    assert JuizFalso.chamadas == 0
    assert _tarefas(job_id)["t000/conferir-rosto"].gate  # esgotou no grátis


# ------------------------------------------------------------------ evidência e direitos


def test_juiz_simulado_contamina_como_simulado(api: TestClient, clipe_sintetico, foto):
    fonte, personagem = _projeto(api, clipe_sintetico, foto)
    rotulos = {}
    for evidencia in (Evidence.GENERATIVE, Evidence.SIMULATED):
        JuizFalso.evidencia = evidencia
        job_id = _criar(api, fonte, personagem, {"juiz": "ia"}).json()["id"]
        engine.run_job(job_id)
        with session_scope() as session:
            job = session.get(Job, job_id)
            tasks = {t.key: t for t in job.tasks}
            video = tasks["t000/transformar"]
            rotulos[evidencia] = engine._upstream_evidence(session, tasks, video)
    assert rotulos[Evidence.GENERATIVE] == Evidence.GENERATIVE
    assert rotulos[Evidence.SIMULATED] == Evidence.SIMULATED


def test_juiz_pago_recusado_com_fonte_referencia(
    api: TestClient, clipe_sintetico, foto, monkeypatch: pytest.MonkeyPatch
):
    monkeypatch.setenv("OPENAI_API_KEY", "sk-teste")
    monkeypatch.setenv("FABRICA_SPEND_CAP_USD", "5")
    get_settings.cache_clear()
    chamou: list[dict] = []
    monkeypatch.setattr(openai_texto, "_enviar", lambda client, corpo: chamou.append(corpo))
    fonte, personagem = _projeto(api, clipe_sintetico, foto, direitos="referencia")
    provedores = FALSOS | {Cap.KEYFRAME: "simulado", Cap.JUDGE: "openai-juiz-quadro"}
    criado = _criar(api, fonte, personagem, {"juiz": "ia"}, provedores)
    assert criado.status_code == 201, criado.text
    estimativa = api.post("/api/trabalhos/estimar", json={
        "fonte_id": fonte, "personagem_id": personagem,
        "params": {"tomadas": [0], "juiz": "ia"}, "provedores": provedores,
    }).json()  # fmt: skip
    assert any("vai recusar" in a for a in estimativa["avisos"])
    assert engine.run_job(criado.json()["id"]) == Status.FAILED
    erro = _tarefas(criado.json()["id"])["t000/conferir-ia"].attempts[-1].error
    assert "referência" in erro and chamou == []


# ------------------------------------------------------------------ dinheiro


def test_estimativa_pelo_pior_caso(api: TestClient, clipe_sintetico, foto, monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "sk-teste")
    monkeypatch.setenv("FABRICA_SPEND_CAP_USD", "5")
    get_settings.cache_clear()
    fonte, personagem = _projeto(api, clipe_sintetico, foto)
    pagos = {Cap.KEYFRAME: "openai-quadro", Cap.JUDGE: "openai-juiz-quadro"}
    r = api.post("/api/trabalhos/estimar", json={
        "fonte_id": fonte, "personagem_id": personagem,
        "params": {"tomadas": [0], "juiz": "ia", "max_tentativas": 3}, "provedores": pagos,
    })  # fmt: skip
    assert r.status_code == 200, r.text
    est = r.json()
    por_cap = {e["capacidade"]: e for e in est["etapas"]}
    quadro, juiz = por_cap[Cap.KEYFRAME]["usd_total"], por_cap[Cap.JUDGE]["usd_total"]
    assert quadro > 0 and juiz > 0 and por_cap[Cap.JUDGE]["estimado"]
    assert est["minimo_usd"] == pytest.approx(quadro + juiz, abs=1e-3)
    assert est["total_usd"] == pytest.approx(3 * (quadro + juiz), abs=1e-3)
    assert "3 × (quadro + juiz)" in est["pior_caso"]
    # imagem que ainda não existe entra no maior tamanho enviado (pior caso)
    assert por_cap[Cap.JUDGE]["base"]["imagens_ainda_nao_existem"] >= 1
    # sem juiz, a estimativa não muda de formato
    sem = api.post("/api/trabalhos/estimar", json={
        "fonte_id": fonte, "personagem_id": personagem,
        "params": {"tomadas": [0]}, "provedores": {Cap.KEYFRAME: "openai-quadro"},
    }).json()  # fmt: skip
    assert "pior_caso" not in sem


# ------------------------------------------------------------------ corpo do pedido do openai-juiz


def _png(path: Path, cor: str) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    ffmpeg._ffmpeg("-f", "lavfi", "-i", f"color=c={cor}:s=360x640:d=1", "-frames:v", "1", str(path))
    return path


def test_corpo_do_pedido_do_openai_juiz(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv("OPENAI_API_KEY", "sk-teste")
    monkeypatch.setenv("FABRICA_SPEND_CAP_USD", "5")
    get_settings.cache_clear()
    enviados: list[dict] = []
    parecer = {
        "nota": 4.0, "motivo": "boca fechada; no original está aberta",
        "por_criterio": [{"criterio": "x", "nota": 4, "observacao": "y"}] * 6,  # 6 com dentes
        "defeitos": ["boca fechada", "mão esquerda borrada"],
    }  # fmt: skip

    def enviar(client, corpo):
        enviados.append(corpo)
        return {"status": "completed", "model": "gpt-5.6-sol",
                "output": [{"type": "message", "content": [
                    {"type": "output_text", "text": json.dumps(parecer)}]}],
                "usage": {"input_tokens": 3000, "output_tokens": 600}}  # fmt: skip

    monkeypatch.setattr(openai_texto, "_enviar", enviar)
    entry = next(e for e in catalog.load() if e.id == "openai-juiz-quadro")
    ctx = RunContext(
        capability=Cap.JUDGE,
        params={"tarefa": "quadro_chave", "limiar": 7, "instrucao": "trocar a camisa"},
        inputs={
            "original": _png(tmp_path / "o.png", "red"),
            "personagem": [_png(tmp_path / "p.png", "green")],
            "referencias": [_png(tmp_path / "r.png", "blue")],
            "imagens": [_png(tmp_path / "n.png", "yellow")],
        },
        workdir=tmp_path / "w",
        entry=dict(entry.raw),
    )
    result = OpenAIJuiz().run(ctx)
    corpo = enviados[0]
    assert corpo["reasoning"]["effort"] == "low" and corpo["max_output_tokens"] == 4000
    partes = corpo["input"][0]["content"]
    rotulos = [p["text"] for p in partes if p["type"] == "input_text"][:-1]
    assert rotulos == ["ORIGINAL:", "PERSONAGEM 1:", "REFERÊNCIA 1:", "QUADRO NOVO 1:"]
    tipos = [p["type"] for p in partes]
    assert tipos[:8] == ["input_text", "input_image"] * 4  # cada rótulo seguido da imagem
    instrucao = json.loads(partes[-1]["text"])
    criterios = " ".join(instrucao["criterios"])
    for trecho in ("mesma pessoa", "pose e enquadramento", "boca", "olhar", "REFERÊNCIAS",
                   "mãos", "dentes", "membros a mais",
                   "NÃO copiam os dentes da pessoa do ORIGINAL"):  # fmt: skip
        assert trecho in criterios, trecho
    assert "Os DENTES são a exceção" in instrucao["aviso"]
    assert instrucao["pedido_instrucao"] == "trocar a camisa"
    assert "QUADRO NOVO" in instrucao["aviso"]
    v = result.veredito
    assert v["aprovado"] is False and v["nota"] == 4.0 and v["limiar"] == 7
    assert v["defeitos"] == parecer["defeitos"] and result.cost_basis["custo_medido"]
