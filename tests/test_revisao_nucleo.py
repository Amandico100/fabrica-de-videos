"""Correções da revisão independente ("time vermelho") no núcleo: achados 1 a 10 e os testes
que o juiz das SPECs cobrou. Um teste por cenário; o nome diz o cenário.

Nada aqui usa rede nem chave de verdade: serviços pagos são imitados (transporte falso) e
provedores "de fora" são falsos que só registram o que receberam.
"""

from __future__ import annotations

import base64
import json
import re
import uuid
from pathlib import Path

import anthropic
import httpx
import httpx2
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select

from fabrica import artifacts, catalog, coleta, engine, procedencia, recipes, referencias, services
from fabrica.api import app
from fabrica.catalog import Entry
from fabrica.config import get_settings
from fabrica.db import (
    Artifact,
    Attempt,
    Evidence,
    Job,
    Rights,
    Shot,
    Source,
    Status,
    Task,
    VideoMinerado,
    session_scope,
)
from fabrica.media import ffmpeg, som
from fabrica.providers import claude_texto, gemini_imagem, openai_imagem, openai_texto, register
from fabrica.providers.base import (
    TIPO_CUSTO_MEDIDO,
    Cap,
    NotCharged,
    ProviderError,
    RunContext,
    RunResult,
)

# ------------------------------------------------------------------ provedores falsos


def _png_unico(path: Path) -> Path:
    """Bytes únicos com cara de PNG: cada saída vira um artefato diferente no depósito."""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(b"\x89PNG\r\n\x1a\n" + uuid.uuid4().bytes)
    return path


class ExternoFalso:
    """Faz de conta que manda os arquivos para um serviço de fora (externo = True)."""

    id = "externo-falso"
    externo = True
    chamadas: list[dict] = []

    def run(self, ctx: RunContext) -> RunResult:
        type(self).chamadas.append(
            {"entradas": sorted(ctx.inputs), "evidencia": ctx.upstream_evidence}
        )
        out = _png_unico(ctx.workdir / "saida.png")
        return RunResult(outputs={"imagem": out}, evidence=Evidence.GENERATIVE, model="falso")


class LocalGenerativoFalso:
    """Modelo "de verdade" que roda nesta máquina (não é externo)."""

    id = "local-generativo-falso"
    chamadas: list[dict] = []

    def run(self, ctx: RunContext) -> RunResult:
        type(self).chamadas.append({"evidencia": ctx.upstream_evidence})
        out = _png_unico(ctx.workdir / "saida.png")
        return RunResult(outputs={"imagem": out}, evidence=Evidence.GENERATIVE, model="falso")


class RoteiristaLocalFalso:
    id = "roteirista-local-falso"

    def run(self, ctx: RunContext) -> RunResult:
        n = int(ctx.params["cenas"])
        cenas = [{"numero": i + 1, "fala": f"fala {i + 1}.", "duracao_s": 2.0,
                  "descricao_visual": f"cena {i + 1}", "texto_de_tela": ""} for i in range(n)]
        out = ctx.workdir / "roteiro.json"
        out.write_text(json.dumps({"cenas": cenas, "texto": "fala.", "chamada_final": "x"}),
                       encoding="utf-8")  # fmt: skip
        return RunResult(outputs={"roteiro": out}, evidence=Evidence.SIMULATED, model="falso")


class PagoFalso:
    """Provedor pago: reserva 0,10; o que acontece na chamada vem de `cena`."""

    id = "pago-falso"
    metered = True
    externo = True  # regra do projeto: todo provedor que cobra por chamada é "de fora"
    cena: dict = {}

    def estimate_cost(self, ctx: RunContext):
        return 0.10, {"regra": "fixo"}

    def run(self, ctx: RunContext) -> RunResult:
        if type(self).cena.get("erro"):
            raise type(self).cena["erro"]
        out = _png_unico(ctx.workdir / "saida.png")
        return RunResult(outputs={"imagem": out}, evidence=Evidence.GENERATIVE, model="falso",
                         cost_usd=type(self).cena["custo"],
                         cost_basis=dict(type(self).cena.get("base") or {}))  # fmt: skip


class ConferenteSempreReprova:
    id = "conferente-sempre-reprova"

    def run(self, ctx: RunContext) -> RunResult:
        return RunResult(outputs={}, evidence=Evidence.SIMULATED, veredito={
            "aprovado": False, "nota": 0.1, "limiar": 0.5, "motivo": "reprovada"})  # fmt: skip


for _p in (ExternoFalso(), LocalGenerativoFalso(), RoteiristaLocalFalso(), PagoFalso(),
           ConferenteSempreReprova()):  # fmt: skip
    register(_p)

_EXTRAS = (
    Entry("externo-falso-gerar", Cap.IMAGE_GENERATE, "externo-falso", "bancada"),
    Entry("externo-falso-quadro", Cap.KEYFRAME, "externo-falso", "bancada"),
    Entry("externo-falso-edicao", Cap.IMAGE_EDIT, "externo-falso", "bancada"),
    Entry("local-generativo-edicao", Cap.IMAGE_EDIT, "local-generativo-falso", "bancada"),
    Entry("roteirista-local-falso", Cap.SCRIPT, "roteirista-local-falso", "bancada"),
    Entry("pago-falso-edicao", Cap.IMAGE_EDIT, "pago-falso", "bancada"),
    Entry("conferente-sempre-reprova", Cap.FACE_SIMILARITY, "conferente-sempre-reprova",
          "bancada"),
)


def _plan_uma_etapa(job, source, shots):
    """Uma etapa só: edita o arquivo `imagem` (id) que veio nos parâmetros."""
    return [recipes.TaskSpec(key="editar", capability=Cap.IMAGE_EDIT,
                             inputs={"imagem": {"artifact": job.params["imagem"]}},
                             params={"instrucao": "x"},
                             max_tentativas=int(job.params.get("tentativas", 3)))]  # fmt: skip


def _plan_conferencia(job, source, shots):
    return [
        recipes.TaskSpec(key="quadro", capability=Cap.IMAGE_GENERATE,
                         params={"prompt": "x"}, gate=True),
        recipes.TaskSpec(key="gerar", capability=Cap.IMAGE_GENERATE, params={"prompt": "y"}),
        recipes.TaskSpec(key="conferir", capability=Cap.FACE_SIMILARITY,
                         inputs={"imagem": recipes.ref("gerar", "imagem")},
                         depends_on=["gerar"], confere="gerar", max_tentativas=2),
    ]  # fmt: skip


recipes.register(recipes.Recipe("revisao-uma-etapa", "teste", "teste", _plan_uma_etapa,
                                precisa_de_fonte=False))  # fmt: skip
recipes.register(recipes.Recipe("revisao-conferencia", "teste", "teste", _plan_conferencia,
                                precisa_de_fonte=False))  # fmt: skip


@pytest.fixture(autouse=True)
def catalogo_com_falsos(monkeypatch: pytest.MonkeyPatch):
    original = catalog.load
    monkeypatch.setattr(catalog, "load", lambda path=catalog.CATALOG_PATH: original(path) + _EXTRAS)
    ExternoFalso.chamadas = []
    LocalGenerativoFalso.chamadas = []
    PagoFalso.cena = {}


@pytest.fixture
def api() -> TestClient:
    return TestClient(app)


@pytest.fixture(scope="module")
def foto(clipe_sintetico: Path, tmp_path_factory: pytest.TempPathFactory) -> Path:
    return ffmpeg.frame_at(clipe_sintetico, tmp_path_factory.mktemp("rev") / "foto.png", t=1.0)


# ------------------------------------------------------------------ ajudantes


def _projeto(nome: str | None = None) -> str:
    with session_scope() as session:
        return services.create_project(session, nome or f"Rev {uuid.uuid4().hex[:8]}").id


def _fonte(project_id: str, clipe: Path, rights: str) -> str:
    with session_scope() as session:
        project = services.get_project(session, project_id)
        return services.import_source(session, project, clipe, rights=rights).id


def _job(project_id: str, recipe: str, overrides: dict, source_id: str | None = None,
         **params) -> str:  # fmt: skip
    with session_scope() as session:
        return engine.create_job(session, project_id=project_id, source_id=source_id,
                                 recipe_id=recipe, params=params,
                                 provider_overrides=overrides).id  # fmt: skip


def _tarefa(job_id: str, key: str) -> Task:
    with session_scope() as session:
        task = next(t for t in session.get(Job, job_id).tasks if t.key == key)
        _ = [a.cost_basis for a in task.attempts]
        session.expunge_all()
        return task


def _ultima(job_id: str, key: str) -> Attempt:
    with session_scope() as session:
        task = next(t for t in session.get(Job, job_id).tasks if t.key == key)
        attempt = task.last_attempt
        session.expunge(attempt)
        return attempt


def _quadro_de_fonte(project_id: str, source_id: str) -> str:
    """Roda a `modelar` (tudo nesta máquina) até o portão e devolve o id do quadro0."""
    job_id = _job(project_id, "modelar", {Cap.KEYFRAME: "simulado",
                                          Cap.REPLACE_CHARACTER: "simulado"},
                  source_id, tomadas=[0], instrucao="trocar a roupa")  # fmt: skip
    assert engine.run_job(job_id) == Status.WAITING
    with session_scope() as session:
        task = next(t for t in session.get(Job, job_id).tasks if t.key == "t000/quadro0")
        return task.last_good_attempt.outputs["imagem"]


def _contar() -> tuple[int, int]:
    with session_scope() as session:
        return (session.scalar(select(func.count()).select_from(Job)),
                session.scalar(select(func.count()).select_from(Task)))  # fmt: skip


def _api_projeto(api: TestClient, clipe: Path, foto: Path, direitos: str = "licenciado"):
    slug = api.post("/api/projetos", json={"nome": f"Loja {uuid.uuid4().hex[:6]}"}).json()["slug"]
    with clipe.open("rb") as handle:
        fonte = api.post(f"/api/projetos/{slug}/fontes",
                         files={"arquivo": ("clipe.mp4", handle, "video/mp4")},
                         data={"direitos": direitos}).json()  # fmt: skip
    with foto.open("rb") as handle:
        personagem = api.post(f"/api/projetos/{slug}/personagens",
                              files={"imagem": ("pablo.png", handle, "image/png")},
                              data={"nome": "Pablo"}).json()  # fmt: skip
    return slug, fonte["id"], personagem["id"]


def _ref(slug: str, foto: Path, tipo: str = "roupa") -> str:
    with session_scope() as session:
        project = services.get_project(session, slug)
        return referencias.adicionar(session, project, tipo, foto, tipo).id


# ================================================================== achado 1: procedência


@pytest.mark.parametrize("chave,valor", [
    ("referencia_artifact", "art_qualquer"),
    ("ficha", {"mestre": "art_qualquer"}),
    ("referencias_por_papel", {"roupa": ["art_qualquer"]}),
])  # fmt: skip
def test_api_recusa_ids_de_artefato_mandados_direto_pelo_cliente(api, clipe_sintetico, foto,
                                                                 chave, valor):  # fmt: skip
    _, fonte_id, _ = _api_projeto(api, clipe_sintetico, foto)
    antes = _contar()
    corpo = {"fonte_id": fonte_id, "iniciar": False, "params": {"tomadas": [0], chave: valor},
             "provedores": {Cap.KEYFRAME: "simulado"}}  # fmt: skip
    for rota in ("/api/trabalhos", "/api/trabalhos/estimar"):
        resp = api.post(rota, json=corpo)
        assert resp.status_code == 400, resp.text
        detalhe = resp.json()["detail"]
        assert chave in detalhe and "preenchidos pela fábrica" in detalhe
    assert _contar() == antes


def test_quadro_de_fonte_referencia_como_imagem_do_personagem_e_barrado_pelo_motor(
    clipe_sintetico,
):
    """Cenário confirmado: o quadro0 de um vídeo de terceiros entra na `criar` como
    `referencia_artifact` (sem passar pela API) e iria para o serviço de fora."""
    project_id = _projeto()
    terceiro = _fonte(project_id, clipe_sintetico, Rights.REFERENCE)
    quadro = _quadro_de_fonte(project_id, terceiro)
    job_id = _job(project_id, "criar", {Cap.SCRIPT: "roteirista-local-falso",
                                        Cap.IMAGE_GENERATE: "externo-falso-gerar"},
                  tema="x", cenas=2, aprovar_roteiro=False, referencia_artifact=quadro)
    assert engine.run_job(job_id) == Status.FAILED
    erro = _ultima(job_id, "cena1/imagem").error
    assert "referência" in erro and "não sai desta máquina" in erro
    assert ExternoFalso.chamadas == []  # nada saiu


def test_artefato_de_outro_projeto_como_ficha_mestre_e_barrado_pelo_motor(foto):
    projeto_b = _projeto("Projeto B")
    with session_scope() as session:
        project = services.get_project(session, projeto_b)
        alheio = services.create_character(session, project, "Ana",
                                           images={"frente": foto}).assets[0].artifact_id
    projeto_a = _projeto("Projeto A")
    job_id = _job(projeto_a, "criar", {Cap.SCRIPT: "roteirista-local-falso",
                                       Cap.IMAGE_GENERATE: "externo-falso-gerar"},
                  tema="x", cenas=2, aprovar_roteiro=False, ficha={"mestre": alheio})
    assert engine.run_job(job_id) == Status.FAILED
    assert "outro projeto" in _ultima(job_id, "cena1/imagem").error
    assert ExternoFalso.chamadas == []


def test_arquivo_sem_procedencia_nao_vai_para_servico_de_fora(foto):
    project_id = _projeto()
    with session_scope() as session:
        solto = artifacts.put_file(session, foto).id  # ninguém registrou de onde veio
    job_id = _job(project_id, "revisao-uma-etapa", {Cap.IMAGE_EDIT: "externo-falso-edicao"},
                  imagem=solto)
    assert engine.run_job(job_id) == Status.FAILED
    assert "não sei de onde veio" in _ultima(job_id, "editar").error
    # o mesmo arquivo num modelo local roda normalmente
    local = _job(project_id, "revisao-uma-etapa", {Cap.IMAGE_EDIT: "local-generativo-edicao"},
                 imagem=solto)
    assert engine.run_job(local) == Status.DONE


def test_uso_legitimo_personagem_referencia_da_biblioteca_e_quadro_de_fonte_propria(
    api, clipe_sintetico, foto
):
    slug, fonte_id, personagem_id = _api_projeto(api, clipe_sintetico, foto, "licenciado")
    roupa = _ref(slug, foto, "roupa")
    criado = api.post("/api/trabalhos", json={
        "fonte_id": fonte_id, "personagem_id": personagem_id, "iniciar": False,
        "params": {"tomadas": [0], "referencias": [roupa]},
        "provedores": {Cap.KEYFRAME: "externo-falso-quadro", Cap.REPLACE_CHARACTER: "simulado"},
    })  # fmt: skip
    assert criado.status_code == 201, criado.text
    job_id = criado.json()["id"]
    assert engine.run_job(job_id) == Status.WAITING  # parou no portão do quadro-chave
    assert _tarefa(job_id, "t000/quadro-chave").status == Status.DONE
    assert ExternoFalso.chamadas[0]["entradas"] == ["personagem", "quadro", "roupa"]


def test_mesmo_arquivo_em_dois_projetos_vale_referencia_se_alguma_origem_for(clipe_sintetico):
    proprio = _projeto("Meu")
    alheio = _projeto("Estudo")
    _fonte(proprio, clipe_sintetico, Rights.OWN)
    _fonte(alheio, clipe_sintetico, Rights.REFERENCE)  # mesmo conteúdo, mesmo sha256
    with session_scope() as session:
        source = session.scalar(select(Source).where(Source.project_id == proprio))  # fmt: skip
        motivo = procedencia.motivo_para_nao_enviar(session, source.artifact_id, proprio)
    assert motivo and "referência" in motivo


def test_artefato_antigo_sem_origem_gravada_e_conferido_pela_tentativa_que_o_produziu(
    clipe_sintetico,
):
    project_id = _projeto()
    terceiro = _fonte(project_id, clipe_sintetico, Rights.REFERENCE)
    quadro = _quadro_de_fonte(project_id, terceiro)
    with session_scope() as session:  # simula banco antigo: tira a origem gravada
        artifact = session.get(Artifact, quadro)
        artifact.meta = {k: v for k, v in artifact.meta.items() if k != "origens"}
        session.flush()
    with session_scope() as session:
        origens = procedencia.origens(session, quadro)
        assert [o["de"] for o in origens] == ["tarefa"]
        assert origens[0]["projeto"] == project_id and origens[0]["referencia"] is True
        assert procedencia.motivo_para_nao_enviar(session, quadro, project_id)


# ================================================================== achado 2: tentativas internas


def _ligar(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("FABRICA_SPEND_CAP_USD", "5")
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-ant-falsa")
    monkeypatch.setenv("OPENAI_API_KEY", "sk-openai-falsa")
    get_settings.cache_clear()


def test_motor_grava_o_custo_ja_medido_quando_passa_da_reserva(monkeypatch, foto):
    _ligar(monkeypatch)
    project_id = _projeto()
    with session_scope() as session:
        imagem = artifacts.put_file(session, foto)
        procedencia.registrar_envio(session, imagem, project_id)
        imagem_id = imagem.id
    PagoFalso.cena = {"erro": ProviderError("2ª resposta fora do formato",
                                            custo_parcial_usd=0.25,
                                            base_custo_parcial={"chamadas": 2})}  # fmt: skip
    job_id = _job(project_id, "revisao-uma-etapa", {Cap.IMAGE_EDIT: "pago-falso-edicao"},
                  imagem=imagem_id)
    assert engine.run_job(job_id) == Status.FAILED
    falha = _ultima(job_id, "editar")
    assert falha.cost_usd == pytest.approx(0.25)  # antes: ficava só a reserva (0,10)
    assert falha.cost_basis["custo_parcial_usd"] == pytest.approx(0.25)
    assert falha.cost_basis["reservado_usd"] == pytest.approx(0.10)
    # custo parcial MENOR que a reserva: fica a reserva, e o parcial fica anotado
    PagoFalso.cena = {"erro": ProviderError("x", custo_parcial_usd=0.03)}
    with session_scope() as session:
        engine.retry_failed(session, job_id)
    engine.run_job(job_id)
    assert _ultima(job_id, "editar").cost_usd == pytest.approx(0.10)
    assert _ultima(job_id, "editar").cost_basis["custo_parcial_usd"] == pytest.approx(0.03)


def _transcricao(tmp_path: Path) -> Path:
    path = tmp_path / "t.json"
    path.write_text(json.dumps({"idioma": "pt", "duracao": 6.0, "segmentos": [
        {"inicio": 0.2, "fim": 1.0, "texto": "Olá, pessoal!"},
        {"inicio": 1.0, "fim": 5.0, "texto": "Hoje vamos fazer um bolo."}]}), encoding="utf-8")
    return path


def _ctx_traducao(tmp_path: Path) -> RunContext:
    work = tmp_path / "w"
    work.mkdir(exist_ok=True)
    return RunContext(Cap.TRANSLATE, {"idioma_destino": "en"},
                      {"transcricao": _transcricao(tmp_path)}, work)  # fmt: skip


def _claude(monkeypatch, respostas: list) -> list:
    _ligar(monkeypatch)
    pedidos: list = []

    def responder(request: httpx2.Request) -> httpx2.Response:
        pedidos.append(json.loads(request.content))
        item = respostas.pop(0)
        if isinstance(item, Exception):
            raise item
        status, corpo = item if isinstance(item, tuple) else (200, item)
        return httpx2.Response(status, json=corpo, headers={"retry-after-ms": "0"})

    def cliente() -> anthropic.Anthropic:
        return anthropic.Anthropic(api_key="sk-ant-falsa", max_retries=0, http_client=(
            anthropic.DefaultHttpxClient(transport=httpx2.MockTransport(responder))))

    monkeypatch.setattr(claude_texto, "_cliente", cliente)
    monkeypatch.setattr(claude_texto, "_esperar", lambda s: None)
    return pedidos


def _msg_claude(textos: list[str] | None, *, entrada: int = 1000, saida: int = 500,
                bruto: str | None = None) -> dict:  # fmt: skip
    texto = bruto if bruto is not None else json.dumps(
        {"segmentos": [{"indice": i, "texto": t} for i, t in enumerate(textos or [])]})
    return {"id": "m", "type": "message", "role": "assistant", "model": "claude-sonnet-5-5",
            "content": [{"type": "text", "text": texto}], "stop_reason": "end_turn",
            "stop_sequence": None, "usage": {"input_tokens": entrada, "output_tokens": saida}}


PRECO_SONNET = (2.0, 10.0)


def _usd(entrada: int, saida: int, preco=PRECO_SONNET) -> float:
    return (entrada * preco[0] + saida * preco[1]) / 1e6


def test_claude_resposta_invalida_duas_vezes_leva_o_custo_das_duas_no_erro(monkeypatch, tmp_path):
    _claude(monkeypatch, [_msg_claude(["só um"]), _msg_claude(None, bruto="não é json")])
    with pytest.raises(ProviderError, match="fora do formato esperado 2 vezes") as erro:
        claude_texto.ClaudeTraducao().run(_ctx_traducao(tmp_path))
    assert not isinstance(erro.value, NotCharged)
    assert erro.value.custo_parcial_usd == pytest.approx(2 * _usd(1000, 500))
    assert len(erro.value.base_custo_parcial["chamadas"]) == 2


def test_claude_estimativa_cobre_as_duas_tentativas_de_formato(monkeypatch, tmp_path):
    provedor = claude_texto.ClaudeTraducao()
    estimado, base = provedor.estimate_cost(_ctx_traducao(tmp_path))
    assert base["chamadas_no_pior_caso"] == 2
    assert estimado >= 2 * base["usd_uma_chamada"]


def test_claude_sucesso_na_segunda_registra_a_soma_e_fica_abaixo_da_reserva(monkeypatch, tmp_path):
    _claude(monkeypatch, [_msg_claude(["só um"]), _msg_claude(["Hi!", "Today a cake."])])
    ctx = _ctx_traducao(tmp_path)
    resultado = claude_texto.ClaudeTraducao().run(ctx)
    assert resultado.cost_usd == pytest.approx(2 * _usd(1000, 500))
    assert resultado.cost_basis["custo_medido"] is True
    assert resultado.cost_usd <= claude_texto.ClaudeTraducao().estimate_cost(ctx)[0]


def test_sdk_da_anthropic_nao_repete_pedido_que_pode_ter_sido_cobrado(monkeypatch, tmp_path):
    _ligar(monkeypatch)
    assert claude_texto._cliente().max_retries == 0
    # conexão que nem abriu: o pedido não saiu daqui; nova tentativa, sem cobrança
    pedidos = _claude(monkeypatch, [httpx2.ConnectError("recusada"),
                                    _msg_claude(["Hi!", "Cake."])])  # fmt: skip
    assert claude_texto.ClaudeTraducao().run(_ctx_traducao(tmp_path)).cost_usd > 0
    assert len(pedidos) == 2
    # estourou o tempo esperando a resposta: pode ter sido processado; NÃO repete
    pedidos = _claude(monkeypatch, [httpx2.ReadTimeout("demorou"), _msg_claude(["a", "b"])])
    with pytest.raises(ProviderError, match="não sei se o pedido foi recebido") as erro:
        claude_texto.ClaudeTraducao().run(_ctx_traducao(tmp_path))
    assert not isinstance(erro.value, NotCharged) and len(pedidos) == 1


def _openai(monkeypatch, respostas: list) -> list:
    _ligar(monkeypatch)
    pedidos: list = []

    def responder(request: httpx.Request) -> httpx.Response:
        pedidos.append(json.loads(request.content))
        return httpx.Response(200, json=respostas.pop(0))

    monkeypatch.setattr(openai_texto, "_cliente",
                        lambda: httpx.Client(transport=httpx.MockTransport(responder)))
    return pedidos


def _msg_openai(textos: list[str] | None, *, entrada=1000, saida=500, bruto=None,
                cortada=False) -> dict:  # fmt: skip
    texto = bruto if bruto is not None else json.dumps(
        {"segmentos": [{"indice": i, "texto": t} for i, t in enumerate(textos or [])]})
    corpo = {"model": "gpt-5.6-terra", "status": "incomplete" if cortada else "completed",
             "output": [{"type": "message", "content": [{"type": "output_text", "text": texto}]}],
             "usage": {"input_tokens": entrada, "output_tokens": saida}}  # fmt: skip
    if cortada:
        corpo["incomplete_details"] = {"reason": "max_output_tokens"}
    return corpo


def test_openai_texto_estimativa_cobre_a_segunda_com_o_dobro_da_saida(monkeypatch, tmp_path):
    provedor = openai_texto.OpenAITraducao()
    estimado, base = provedor.estimate_cost(_ctx_traducao(tmp_path))
    saida = base["saida_maxima_tokens"]
    assert base["saidas_no_pior_caso"] == [saida, 2 * saida]
    assert estimado >= 2 * base["usd_uma_chamada"]
    # duas respostas cortadas (a 2ª com o dobro): o erro leva as duas cobranças
    pedidos = _openai(monkeypatch, [
        _msg_openai(None, bruto="{", cortada=True, entrada=50, saida=saida),
        _msg_openai(None, bruto="{", cortada=True, entrada=50, saida=2 * saida)])
    with pytest.raises(ProviderError) as erro:
        provedor.run(_ctx_traducao(tmp_path))
    assert pedidos[1]["max_output_tokens"] == 2 * saida
    preco = openai_texto.PRECOS["gpt-5.6-terra"]
    cobrado = (2 * 50 * preco[0] + 3 * saida * preco[2]) / 1e6
    assert erro.value.custo_parcial_usd == pytest.approx(cobrado)
    assert estimado >= cobrado


# ================================================================== achado 3: custo medido


def _gemini(monkeypatch, uso: dict | None) -> None:
    monkeypatch.setenv("FABRICA_SPEND_CAP_USD", "5")
    monkeypatch.setenv("GEMINI_API_KEY", "AIza-falsa")
    get_settings.cache_clear()
    corpo = {"candidates": [{"content": {"parts": [{"inlineData": {
        "mimeType": "image/png", "data": base64.b64encode(b"\x89PNGx").decode()}}]}}]}
    if uso is not None:
        corpo["usageMetadata"] = uso
    monkeypatch.setattr(gemini_imagem, "_cliente", lambda: httpx.Client(
        transport=httpx.MockTransport(lambda r: httpx.Response(200, json=corpo))))


def _ctx_imagem(tmp_path: Path, **inputs) -> RunContext:
    work = tmp_path / f"w{uuid.uuid4().hex[:6]}"
    work.mkdir()
    return RunContext(Cap.IMAGE_GENERATE, {"prompt": "um gato"}, inputs, work)


def test_gemini_sem_tokens_de_saida_no_uso_nao_vira_custo_medido(monkeypatch, tmp_path):
    _gemini(monkeypatch, {"promptTokenCount": 300})  # sem candidatesTokenCount
    r = gemini_imagem.GeminiImagem().run(_ctx_imagem(tmp_path))
    assert "custo_medido" not in r.cost_basis
    assert r.cost_usd == pytest.approx(0.0336 + 0.01)  # a estimativa, não US$ 0,0004
    assert "sem candidatesTokenCount" in r.cost_basis["tipo"]


def test_gemini_uso_completo_tem_rotulo_honesto_e_piso_do_preco_publicado(monkeypatch, tmp_path):
    _gemini(monkeypatch, {"promptTokenCount": 300, "candidatesTokenCount": 10})
    r = gemini_imagem.GeminiImagem().run(_ctx_imagem(tmp_path))
    assert r.cost_basis["custo_medido"] is True and r.cost_basis["tipo"] == TIPO_CUSTO_MEDIDO
    assert "conferir no extrato" in r.cost_basis["tipo"]
    assert r.cost_basis["piso_usd"] == 0.0336 and r.cost_usd >= 0.0336


def test_openai_imagem_sem_tokens_de_saida_no_uso_fica_na_estimativa(monkeypatch, tmp_path):
    monkeypatch.setenv("FABRICA_SPEND_CAP_USD", "5")
    monkeypatch.setenv("OPENAI_API_KEY", "sk-falsa")
    get_settings.cache_clear()
    corpo = {"data": [{"b64_json": base64.b64encode(b"\x89PNGx").decode()}],
             "usage": {"input_tokens": 50}}  # fmt: skip
    monkeypatch.setattr(openai_imagem, "_cliente", lambda: httpx.Client(
        transport=httpx.MockTransport(lambda r: httpx.Response(200, json=corpo))))
    provedor = openai_imagem.OpenAIImagem()
    ctx = _ctx_imagem(tmp_path)
    r = provedor.run(ctx)
    assert "custo_medido" not in r.cost_basis and "sem output_tokens" in r.cost_basis["tipo"]
    assert r.cost_usd == pytest.approx(provedor.estimate_cost(ctx)[0])
    # uso completo: rótulo igual ao dos outros provedores
    corpo["usage"] = {"input_tokens": 50, "output_tokens": 1500}
    r = provedor.run(_ctx_imagem(tmp_path))
    assert r.cost_basis["custo_medido"] is True and r.cost_basis["tipo"] == TIPO_CUSTO_MEDIDO


def _rodar_pago(monkeypatch, foto, custo: float, base: dict) -> Attempt:
    _ligar(monkeypatch)
    project_id = _projeto()
    with session_scope() as session:
        imagem = artifacts.put_file(session, foto)
        procedencia.registrar_envio(session, imagem, project_id)
        imagem_id = imagem.id
    PagoFalso.cena = {"custo": custo, "base": base}
    job_id = _job(project_id, "revisao-uma-etapa", {Cap.IMAGE_EDIT: "pago-falso-edicao"},
                  imagem=imagem_id)
    assert engine.run_job(job_id) == Status.DONE
    return _ultima(job_id, "editar")


def test_motor_custo_medido_acima_da_reserva_fica_como_veio_e_avisa(monkeypatch, foto):
    boa = _rodar_pago(monkeypatch, foto, 0.30, {"custo_medido": True})
    assert boa.cost_usd == pytest.approx(0.30)
    assert "passou da estimativa" in boa.cost_basis["aviso"]


def test_motor_custo_medido_abaixo_do_piso_vale_o_piso(monkeypatch, foto):
    boa = _rodar_pago(monkeypatch, foto, 0.001, {"custo_medido": True, "piso_usd": 0.04})
    assert boa.cost_usd == pytest.approx(0.04)
    assert boa.cost_basis["custo_informado_usd"] == pytest.approx(0.001)


def test_textos_de_custo_medido_iguais_em_todos_os_provedores(monkeypatch, tmp_path):
    _claude(monkeypatch, [_msg_claude(["Hi!", "Cake."])])
    assert claude_texto.ClaudeTraducao().run(_ctx_traducao(tmp_path)).cost_basis["tipo"] == (
        TIPO_CUSTO_MEDIDO
    )
    _openai(monkeypatch, [_msg_openai(["Hi!", "Cake."])])
    assert openai_texto.OpenAITraducao().run(_ctx_traducao(tmp_path)).cost_basis["tipo"] == (
        TIPO_CUSTO_MEDIDO
    )
    # uso sem saída: não é "medido" (fica a estimativa de pior caso)
    _claude(monkeypatch, [_msg_claude(["Hi!", "Cake."], saida=0)])
    r = claude_texto.ClaudeTraducao().run(_ctx_traducao(tmp_path))
    assert r.cost_basis["custo_medido"] is False and r.cost_usd == pytest.approx(
        r.cost_basis["estimado_usd"])


# ================================================================== achado 4: aprovar todos


def _criar_com_portoes(project_id: str, **params) -> str:
    return _job(project_id, "criar", {Cap.SCRIPT: "roteirista-local-falso",
                                      Cap.IMAGE_GENERATE: "simulado-rosto",
                                      Cap.SPEECH: "simulado"},
                tema="x", cenas=2, legendas=False, som=False, **params)  # fmt: skip


def test_aprovar_todos_nao_aprova_o_roteiro_da_criar(api):
    job_id = _criar_com_portoes(_projeto())
    assert engine.run_job(job_id) == Status.WAITING
    resp = api.post(f"/api/trabalhos/{job_id}/aprovar", json={"todas": True})
    assert resp.status_code == 409 and "roteiro/escrever" in resp.json()["detail"]
    with session_scope() as session:
        resultado = engine.approve_all(session, job_id)
        assert resultado["aprovadas"] == [] and resultado["de_fora"][0]["tarefa"] == (
            "roteiro/escrever")
        assert "lido" in resultado["de_fora"][0]["motivo"]
    detalhe = api.get(f"/api/trabalhos/{job_id}").json()
    roteiro = next(t for t in detalhe["tarefas"] if t["chave"] == "roteiro/escrever")
    assert roteiro["portao_tipo"] == "texto" and roteiro["leitura_obrigatoria"] is True
    assert roteiro["resultado"]["roteiro"]  # o painel tem o texto para mostrar
    # aprovar o roteiro sozinho (ação explícita) funciona
    with session_scope() as session:
        assert engine.approve_task(session, job_id, "roteiro/escrever") == ["roteiro/escrever"]


def test_aprovar_todos_nao_aprova_conferencia_reprovada():
    job_id = _job(_projeto(), "revisao-conferencia",
                  {Cap.IMAGE_GENERATE: "simulado-rosto",
                   Cap.FACE_SIMILARITY: "conferente-sempre-reprova"})  # fmt: skip
    assert engine.run_job(job_id) == Status.WAITING
    with session_scope() as session:
        resultado = engine.approve_all(session, job_id)
        assert resultado["aprovadas"] == ["quadro"]  # portão comum de imagem: entra
        fora = {d["tarefa"]: d["motivo"] for d in resultado["de_fora"]}
        assert "aprovar a melhor" in fora["conferir"]
        conferir = next(t for t in session.get(Job, job_id).tasks if t.key == "conferir")
        assert conferir.approved is False
        gerar = next(t for t in session.get(Job, job_id).tasks if t.key == "gerar")
        assert gerar.escolhida is None  # ninguém escolheu a "melhor" sozinho


def test_api_aprovar_todos_diz_quantos_aprovou_e_quais_ficaram_de_fora(api, monkeypatch):
    job_id = _job(_projeto(), "revisao-conferencia",
                  {Cap.IMAGE_GENERATE: "simulado-rosto",
                   Cap.FACE_SIMILARITY: "conferente-sempre-reprova"})  # fmt: skip
    engine.run_job(job_id)
    from fabrica import api as api_mod

    monkeypatch.setattr(api_mod.runner, "submit", lambda job_id: True)  # nada em 2º plano
    resp = api.post(f"/api/trabalhos/{job_id}/aprovar", json={"todas": True})
    assert resp.status_code == 200, resp.text
    aprovacao = resp.json()["aprovacao"]
    assert aprovacao["quantidade_aprovadas"] == 1 and aprovacao["aprovadas"] == ["quadro"]
    assert [d["tarefa"] for d in aprovacao["de_fora"]] == ["conferir"]


def test_criar_voz_paga_so_depois_de_aprovar_as_imagens():
    job_id = _criar_com_portoes(_projeto())
    with session_scope() as session:
        voz = next(t for t in session.get(Job, job_id).tasks if t.key == "voz/falar")
        assert voz.depends_on == ["roteiro/escrever", "cena1/imagem", "cena2/imagem"]
    assert engine.run_job(job_id) == Status.WAITING
    with session_scope() as session:
        engine.approve_task(session, job_id, "roteiro/escrever")
    assert engine.run_job(job_id) == Status.WAITING
    assert _tarefa(job_id, "voz/falar").status == Status.PENDING  # imagens ainda não aprovadas
    # sem aprovação das imagens, a voz depende só do roteiro (roda em paralelo)
    sem = _criar_com_portoes(_projeto(), aprovar_imagens=False)
    assert _tarefa(sem, "voz/falar").depends_on == ["roteiro/escrever"]


# ================================================================== achado 5: estimativa da voz


def test_estimar_narrar_sem_texto_deixa_a_voz_fora_da_conta_com_faixa(api, clipe_sintetico, foto):
    _, fonte_id, _ = _api_projeto(api, clipe_sintetico, foto)
    corpo = {"fonte_id": fonte_id, "receita": "narrar",
             "provedores": {Cap.SPEECH: "elevenlabs-voz"}}  # fmt: skip
    est = api.post("/api/trabalhos/estimar", json=corpo).json()
    voz = next(n for n in est["nao_estimado"] if n["capacidade"] == Cap.SPEECH)
    assert "transcricao" in voz["motivo"] and voz["aproximado"]["usd_min"] > 0
    assert voz["aproximado"]["usd_max"] > voz["aproximado"]["usd_min"]
    assert est["total_tipo"] == "a_partir_de" and est["aproximado_fora_da_conta_usd"]
    assert est["aproximado_fora_da_conta_usd"]["rotulo"] == "💭 aproximado"
    # com o texto escrito, a voz entra na conta e o total é "até"
    corpo["params"] = {"texto": "Olá, pessoal! Hoje tem bolo."}
    est = api.post("/api/trabalhos/estimar", json=corpo).json()
    assert est["nao_estimado"] == [] and est["total_tipo"] == "ate" and est["total_usd"] > 0


def test_estimar_criar_com_gemini_voz_e_traduzir_nao_mostram_zero_estimado(api, clipe_sintetico,
                                                                            foto):  # fmt: skip
    slug, fonte_id, _ = _api_projeto(api, clipe_sintetico, foto)
    criar = api.post("/api/trabalhos/estimar", json={
        "projeto": slug, "receita": "criar", "params": {"tema": "x", "duracao_alvo_s": 30},
        "provedores": {Cap.SCRIPT: "openai-roteiro", Cap.IMAGE_GENERATE: "openai-imagem",
                       Cap.SPEECH: "gemini-voz"}}).json()  # fmt: skip
    voz = next(n for n in criar["nao_estimado"] if n["capacidade"] == Cap.SPEECH)
    assert voz["aproximado"]["segundos_base"] == 30 and voz["aproximado"]["usd_min"] > 0
    assert criar["total_tipo"] == "a_partir_de"
    traduzir = api.post("/api/trabalhos/estimar", json={
        "fonte_id": fonte_id, "receita": "traduzir", "params": {"idioma_destino": "en"},
        "provedores": {Cap.TRANSLATE: "claude-traducao"}}).json()  # fmt: skip
    traducao = next(n for n in traduzir["nao_estimado"] if n["capacidade"] == Cap.TRANSLATE)
    assert traducao["aproximado"]["usd_min"] > 0 and traduzir["total_tipo"] == "a_partir_de"


# ================================================================== achado 6: rótulo dos insumos


def _artefato_com_origem(project_id: str, path: Path, evidencia: str) -> str:
    with session_scope() as session:
        artifact = artifacts.put_file(session, path)
        procedencia.registrar(session, artifact, projeto=project_id, de="tarefa",
                              referencia=False, evidencia=evidencia)  # fmt: skip
        return artifact.id


def test_mestre_simulado_contamina_o_resultado_como_simulado(tmp_path):
    project_id = _projeto()
    mestre = _artefato_com_origem(project_id, _png_unico(tmp_path / "m.png"), Evidence.SIMULATED)
    job_id = _job(project_id, "revisao-uma-etapa", {Cap.IMAGE_EDIT: "local-generativo-edicao"},
                  imagem=mestre)
    assert engine.run_job(job_id) == Status.DONE
    assert LocalGenerativoFalso.chamadas[0]["evidencia"] == Evidence.SIMULATED
    with session_scope() as session:
        resumo = engine.summarize(session, job_id)
        assert resumo.evidence == {Evidence.GENERATIVE: 1}
        assert resumo.insumos == {Evidence.SIMULATED: 1}
        assert engine.worst_evidence(resumo) == Evidence.SIMULATED
        saida = _tarefa(job_id, "editar").attempts[-1].outputs["imagem"]
        # a saída nasce marcada: quem usar esta imagem depois também herda "simulado"
        assert procedencia.evidencia_de_origem(session, saida) == Evidence.SIMULATED


def test_foto_enviada_do_personagem_aparece_como_insumo_externo_sem_rebaixar(foto):
    project_id = _projeto()
    with session_scope() as session:
        project = services.get_project(session, project_id)
        enviada = services.create_character(session, project, "Ana",
                                            images={"frente": foto}).assets[0].artifact_id
    job_id = _job(project_id, "revisao-uma-etapa", {Cap.IMAGE_EDIT: "local-generativo-edicao"},
                  imagem=enviada)
    assert engine.run_job(job_id) == Status.DONE
    with session_scope() as session:
        resumo = engine.summarize(session, job_id)
        assert resumo.insumos == {Evidence.EXTERNAL: 1}
        assert engine.worst_evidence(resumo) == Evidence.GENERATIVE


# ================================================================== achado 7: coleta


@pytest.mark.parametrize("endereco", [
    "http://127.0.0.1:8600/api/saude", "http://localhost/x", "http://192.168.0.1/",
    "http://10.0.0.5/video", "http://169.254.169.254/latest/meta-data",
    "http://[::1]:8600/", "https://roteador/", "http://meu-pc.local/v.mp4",
])  # fmt: skip
def test_coleta_recusa_endereco_da_rede_interna(endereco):
    with pytest.raises(coleta.ColetaError, match="rede interna"):
        coleta.normalizar_endereco(endereco)


def test_coleta_recusa_nome_que_resolve_so_para_ip_interno(monkeypatch):
    monkeypatch.setattr(coleta, "_resolver", lambda host: ["10.1.2.3", "127.0.0.1"])
    with pytest.raises(coleta.ColetaError, match="rede interna"):
        coleta.normalizar_endereco("https://parece-publico.com/video")
    # Revisão de 2026-12-10: basta UM endereço interno para recusar (antes passava).
    monkeypatch.setattr(coleta, "_resolver", lambda host: ["10.1.2.3", "142.250.1.1"])
    with pytest.raises(coleta.ColetaError, match="rede interna"):
        coleta.normalizar_endereco("https://www.youtube.com/@canal")
    monkeypatch.setattr(coleta, "_resolver", lambda host: ["142.250.1.1"])
    assert coleta.normalizar_endereco("https://www.youtube.com/@canal") == (
        "https://www.youtube.com/@canal/videos")


def test_baixar_reconfere_o_endereco_minerado_antes_de_baixar(monkeypatch):
    chamado: list = []
    monkeypatch.setattr(coleta, "_rodar", lambda *a, **k: chamado.append(a))
    project_id = _projeto()
    with session_scope() as session:
        video = VideoMinerado(project_id=project_id, plataforma="youtube", id_externo="abc",
                              endereco="http://127.0.0.1:8600/api/artefatos/x")  # fmt: skip
        session.add(video)
        session.flush()
        video_id = video.id
    with pytest.raises(coleta.ColetaError, match="rede interna"):
        coleta.baixar(project_id, video_id)
    assert chamado == []


# ================================================================== achado 8: teto de tentativas


def test_max_tentativas_tem_teto_de_1_a_5(foto):
    project_id = _projeto()
    with session_scope() as session, pytest.raises(ValueError, match="entre 1 e 5"):
        engine.create_job(session, project_id=project_id, source_id=None, recipe_id="ficha",
                          params={"ficha": {"mestre": "art_x"}, "max_tentativas": 50})
    with session_scope() as session, pytest.raises(engine.EngineError, match="de 1 a 5"):
        engine.create_job(session, project_id=project_id, source_id=None,
                          recipe_id="revisao-uma-etapa", params={"imagem": "a", "tentativas": 6})
    assert _tarefa(_job(project_id, "revisao-uma-etapa", {}, imagem="a", tentativas=5),
                   "editar").max_tentativas == 5


# ================================================================== achado 9: sem remedir


def test_segunda_estimativa_nao_mede_o_enquadramento_de_novo(api, clipe_sintetico, foto,
                                                             monkeypatch):  # fmt: skip
    _, fonte_id, personagem_id = _api_projeto(api, clipe_sintetico, foto)
    with session_scope() as session:  # fonte "antiga": sem enquadramento medido
        for shot in session.scalars(select(Shot).where(Shot.source_id == fonte_id)):
            shot.meta = {}
    medidas: list[int] = []

    def medir(path, shots, **_):
        medidas.append(len(shots))
        return [{"erro": "medidor falso"} for _ in shots]

    monkeypatch.setattr(services, "measure_framing", medir)
    corpo = {"fonte_id": fonte_id, "personagem_id": personagem_id, "params": {"tomadas": [0]},
             "provedores": {Cap.KEYFRAME: "simulado", Cap.REPLACE_CHARACTER: "simulado"}}
    for _ in range(2):
        assert api.post("/api/trabalhos/estimar", json=corpo).status_code == 200
    assert medidas == [3]  # mediu uma vez só (as 3 tomadas), e ficou gravado


# ================================================================== achado 10: nomes iguais


def _plano(job_id: str) -> dict[str, Task]:
    with session_scope() as session:
        tasks = list(session.get(Job, job_id).tasks)
        session.expunge_all()
        return {t.key: t for t in tasks}


def test_narrar_separa_idioma_da_fala_do_idioma_da_voz(clipe_sintetico):
    project_id = _projeto()
    fonte = _fonte(project_id, clipe_sintetico, Rights.OWN)
    plano = _plano(_job(project_id, "narrar", {}, fonte, idioma="pt", idioma_voz="en"))
    assert plano["voz/transcrever"].params.get("idioma") == "pt"
    assert plano["voz/falar"].params["idioma"] == "en"
    # forma antiga (só `idioma`, que era o da voz): a voz usa, o Whisper detecta sozinho
    antigo = _plano(_job(project_id, "narrar", {}, fonte, idioma="en"))
    assert "idioma" not in antigo["voz/transcrever"].params
    assert antigo["voz/falar"].params["idioma"] == "en"


def test_estilo_voz_e_estilo_legenda_sao_os_nomes_oficiais(clipe_sintetico):
    project_id = _projeto()
    fonte = _fonte(project_id, clipe_sintetico, Rights.OWN)
    narrar = _plano(_job(project_id, "narrar", {}, fonte, texto="oi", estilo_voz="animado",
                         estilo_legenda="bloco"))  # fmt: skip
    assert narrar["voz/falar"].params["estilo"] == "animado"
    assert narrar["final/legendar"].params == {"estilo_legenda": "bloco"}
    antigo = _plano(_job(project_id, "narrar", {}, fonte, texto="oi", estilo="calmo"))
    assert antigo["voz/falar"].params["estilo"] == "calmo"  # `estilo` era o da voz aqui
    traduzir = _plano(_job(project_id, "traduzir", {}, fonte, idioma_destino="en",
                           estilo_legenda="bloco"))  # fmt: skip
    assert traduzir["final/legendar"].params == {"estilo_legenda": "bloco"}
    criar = _plano(_job(project_id, "criar", {}, None, tema="x", estilo_voz="animado"))
    assert criar["voz/falar"].params["estilo"] == "animado"
    nomes = {r: {c.nome for c in recipes.get_recipe(r).campos}
             for r in ("narrar", "traduzir", "dublar")}  # fmt: skip
    assert {"estilo_voz", "idioma_voz"} <= nomes["narrar"] and "estilo" not in nomes["narrar"]
    assert "estilo_legenda" in nomes["traduzir"] and "estilo" not in nomes["traduzir"]
    assert "estilo_legenda" in nomes["dublar"] and "estilo" not in nomes["dublar"]


def test_textos_de_acabar_e_som_nao_prometem_gratis_com_musica_paga():
    acabar = recipes.get_recipe("acabar")
    assert "de graça" not in acabar.description
    assert "exceto trilha gerada e efeitos por IA" in acabar.description
    som_campo = next(c for c in acabar.campos if c.nome == "som")
    assert "exceto trilha gerada e efeitos por IA" in som_campo.ajuda


# ================================================================== cobrados pelo juiz das SPECs


def test_openai_quadro_aceita_ate_16_imagens(api, clipe_sintetico, foto):
    slug, fonte_id, personagem_id = _api_projeto(api, clipe_sintetico, foto)
    ids = [_ref(slug, foto, "objeto") for _ in range(15)]
    corpo = {"fonte_id": fonte_id, "personagem_id": personagem_id, "iniciar": False,
             "params": {"tomadas": [0], "referencias": ids},
             "provedores": {Cap.KEYFRAME: "openai-quadro"}}  # fmt: skip
    resp = api.post("/api/trabalhos", json=corpo)  # quadro + personagem + 15 = 17
    assert resp.status_code == 400 and "17 imagens" in resp.json()["detail"]
    assert "até 16" in resp.json()["detail"]
    corpo["params"]["referencias"] = ids[:14]  # 16: cabe
    assert api.post("/api/trabalhos", json=corpo).status_code == 201
    with pytest.raises(NotCharged, match="até 16 imagens"):
        openai_imagem.OpenAIQuadro().pedido(RunContext(
            Cap.KEYFRAME, {}, {"quadro": foto, "personagem": foto, "objeto": [foto] * 15},
            foto.parent))  # fmt: skip


def test_estimativa_avisa_antes_que_video_de_terceiros_nao_vai_para_modelo_externo(
    api, clipe_sintetico, foto
):
    _, fonte_id, _ = _api_projeto(api, clipe_sintetico, foto, direitos="referencia")
    antes = _contar()
    est = api.post("/api/trabalhos/estimar", json={
        "fonte_id": fonte_id, "params": {"tomadas": [0], "instrucao": "trocar a roupa"},
        "provedores": {Cap.KEYFRAME: "openai-quadro", Cap.REPLACE_CHARACTER: "simulado"},
    }).json()  # fmt: skip
    assert any("terceiros" in a and "vai recusar" in a for a in est["avisos"])
    assert _contar() == antes  # avisou ANTES de criar qualquer coisa


def _nivel_db(arquivo: Path, freq: int, inicio: float, duracao: float) -> float:
    saida = ffmpeg._ffmpeg(
        "-ss", f"{inicio}", "-t", f"{duracao}", "-i", str(arquivo), "-vn", "-af",
        # três passa-faixas em série: a voz (outra frequência, alta) não vaza na medida
        f"{f'bandpass=f={freq}:width_type=q:w=8,' * 3}volumedetect", "-f", "null", "-",
    ).stderr  # fmt: skip
    return float(re.findall(r"mean_volume: (-?[\d.]+) dB", saida)[-1])


def test_trilha_abaixa_quando_ha_voz_no_acabamento_de_som(tmp_path):
    video = tmp_path / "voz.mp4"
    # voz (3 kHz, nível de fala: ~ -9 dBFS) nos 3 primeiros segundos, silêncio nos 3 últimos.
    # O seno do lavfi sai com amplitude 1/8; ×4 deixa no nível de uma voz de verdade (com
    # voz baixa, perto do limiar do compressor, a trilha quase não abaixa).
    ffmpeg._ffmpeg(
        "-f", "lavfi", "-i", "color=c=gray:s=160x284:r=15:d=6",
        "-f", "lavfi", "-i", "sine=frequency=3000:sample_rate=48000:duration=6",
        "-filter_complex", "[1:a]volume='if(lt(t,3),4,0)':eval=frame[a]",
        "-map", "0:v", "-map", "[a]", "-c:v", "libx264", "-pix_fmt", "yuv420p",
        "-c:a", "aac", "-shortest", str(video),
    )  # fmt: skip
    trilha = tmp_path / "trilha.wav"
    ffmpeg._ffmpeg("-f", "lavfi", "-i", "sine=frequency=200:sample_rate=48000:duration=6",
                   str(trilha))  # fmt: skip
    saida = tmp_path / "final.mp4"
    som.masterizar(video, saida, cortes=[], efeitos="nenhum", pasta_efeitos=tmp_path / "fx",
                   trilha=trilha, volume_trilha=0.3)  # fmt: skip
    com_voz = _nivel_db(saida, 200, 0.8, 1.8)
    sem_voz = _nivel_db(saida, 200, 3.8, 1.5)
    assert sem_voz - com_voz >= 6, (com_voz, sem_voz)  # a trilha cai onde há fala


def test_cena_da_criar_com_gemini_imagem_monta_o_pedido_certo(monkeypatch, tmp_path, foto):
    roteiro = tmp_path / "roteiro.json"
    roteiro.write_text(json.dumps({"cenas": [
        {"numero": 1, "descricao_visual": "pessoa na cozinha"},
        {"numero": 2, "descricao_visual": "mão fechando o pote"}]}), encoding="utf-8")
    work = tmp_path / "w"
    work.mkdir()
    ctx = RunContext(Cap.IMAGE_GENERATE, {"cena": 2, "estilo_visual": "foto de celular"},
                     {"roteiro": roteiro, "personagem": [foto]}, work)  # fmt: skip
    corpo, resumo = gemini_imagem.GeminiImagem().corpo(ctx)
    partes = corpo["contents"][0]["parts"]
    prompt = partes[0]["text"]
    assert "mão fechando o pote" in prompt and "pessoa na cozinha" not in prompt
    assert "foto de celular" in prompt and "exactly the one shown in Image 1" in prompt
    assert partes[1]["text"].startswith("Image 1 — CHARACTER")
    assert partes[2]["inline_data"]["mime_type"] == "image/png"
    assert sum(1 for p in partes if "inline_data" in p) == 1  # o roteiro não vai como imagem
    assert corpo["generationConfig"]["imageConfig"]["aspectRatio"] == "9:16"
    _gemini(monkeypatch, {"promptTokenCount": 1500, "candidatesTokenCount": 1120})
    r = gemini_imagem.GeminiImagem().run(ctx)
    assert r.evidence == Evidence.GENERATIVE and r.cost_usd >= 0.0336
