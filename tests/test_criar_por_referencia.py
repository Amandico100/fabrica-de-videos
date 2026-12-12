"""Criar por referência (SPEC-015): modelar com referências, versões e custo antes de gerar.

Tudo sem rede: os trabalhos são criados com `iniciar=False` e a estimativa não chama nada.
"""

from __future__ import annotations

from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select

from fabrica import referencias, services
from fabrica.api import app
from fabrica.config import get_settings
from fabrica.db import Job, Task, session_scope
from fabrica.media import ffmpeg
from fabrica.providers.base import Cap, RunContext
from fabrica.providers.openai_imagem import OpenAIQuadro

SIMULADOS = {"video.replace_character": "simulado", "image.keyframe": "simulado"}


@pytest.fixture
def api() -> TestClient:
    return TestClient(app)


@pytest.fixture(scope="module")
def foto(clipe_sintetico: Path, tmp_path_factory: pytest.TempPathFactory) -> Path:
    return ffmpeg.frame_at(clipe_sintetico, tmp_path_factory.mktemp("ref") / "roupa.png", t=1.0)


def _projeto(api: TestClient, clipe: Path, foto: Path, nome: str = "Loja da Ana"):
    slug = api.post("/api/projetos", json={"nome": nome}).json()["slug"]
    with clipe.open("rb") as handle:
        fonte = api.post(
            f"/api/projetos/{slug}/fontes",
            files={"arquivo": ("clipe.mp4", handle, "video/mp4")},
            data={"direitos": "licenciado", "titulo": "Clipe"},
        ).json()
    with foto.open("rb") as handle:
        personagem = api.post(
            f"/api/projetos/{slug}/personagens",
            files={"imagem": ("pablo.png", handle, "image/png")},
            data={"nome": "Pablo"},
        ).json()
    return slug, fonte["id"], personagem["id"]


def _referencia(slug: str, foto: Path, tipo: str) -> str:
    with session_scope() as session:
        project = services.get_project(session, slug)
        return referencias.adicionar(session, project, tipo, foto, f"{tipo} teste").id


def _tarefas(job_id: str) -> dict[str, Task]:
    with session_scope() as session:
        tasks = session.scalars(select(Task).where(Task.job_id == job_id)).all()
        session.expunge_all()
        return {t.key: t for t in tasks}


def _contar() -> tuple[int, int]:
    with session_scope() as session:
        return (
            session.scalar(select(func.count()).select_from(Job)),
            session.scalar(select(func.count()).select_from(Task)),
        )


def _chaves(monkeypatch: pytest.MonkeyPatch, *, openai: str = "", teto: str = "5") -> None:
    monkeypatch.setenv("OPENAI_API_KEY", openai)
    monkeypatch.setenv("FABRICA_SPEND_CAP_USD", teto)
    get_settings.cache_clear()


def test_plano_com_referencias_instrucao_e_modo(api: TestClient, clipe_sintetico, foto):
    slug, fonte_id, personagem_id = _projeto(api, clipe_sintetico, foto)
    roupa, cenario = _referencia(slug, foto, "roupa"), _referencia(slug, foto, "cenario")
    criado = api.post("/api/trabalhos", json={
        "fonte_id": fonte_id, "personagem_id": personagem_id, "iniciar": False,
        "params": {"tomadas": [0], "referencias": [roupa, cenario], "modo": "movimento",
                   "instrucao": "  trocar o moletom pela roupa da referência  "},
        "provedores": SIMULADOS,
    })  # fmt: skip
    assert criado.status_code == 201, criado.text
    tarefas = _tarefas(criado.json()["id"])
    chave = tarefas["t000/quadro-chave"]
    assert set(chave.inputs) == {"quadro", "personagem", "expressao", "roupa", "cenario"}
    assert len(chave.inputs["roupa"]) == 1 and "artifact" in chave.inputs["roupa"][0]
    assert chave.params["instrucao"] == "trocar o moletom pela roupa da referência"
    assert chave.params["modo"] == "movimento"
    # o modo segue para a etapa de vídeo (os provedores de vídeo podem ignorar)
    assert tarefas["t000/transformar"].params["modo"] == "movimento"
    assert tarefas["t000/transformar"].params["instrucao"] == chave.params["instrucao"]
    assert criado.json()["params"]["referencias_por_papel"]["roupa"]


def test_sem_os_parametros_novos_o_plano_fica_igual(api: TestClient, clipe_sintetico, foto):
    _, fonte_id, personagem_id = _projeto(api, clipe_sintetico, foto)
    criado = api.post("/api/trabalhos", json={
        "fonte_id": fonte_id, "personagem_id": personagem_id, "iniciar": False,
        "params": {"tomadas": [0], "roupa": "white shirt", "versoes": 1},
        "provedores": SIMULADOS,
    })  # fmt: skip
    assert criado.status_code == 201, criado.text
    assert "lote" not in criado.json()["params"] and criado.json()["lote"] == []
    tarefas = _tarefas(criado.json()["id"])
    assert list(tarefas) == [
        "t000/recortar", "t000/quadro0", "t000/rosto-original", "t000/quadro-chave",
        "t000/transformar", "t000/ajustar", "final/original", "final/montar", "final/comparar",
    ]  # fmt: skip
    chave = tarefas["t000/quadro-chave"]
    # com personagem, o recorte do rosto original entra como referência de expressão
    assert set(chave.inputs) == {"quadro", "personagem", "expressao"}
    # papéis da ficha e enquadramento medido, como antes; nada de instrução nem modo.
    # Desde 11/12/2026 a imagem-base leva também o nível do laço de qualidade (máximo por padrão).
    assert set(chave.params) == {"roupa", "referencias", "enquadramento", "qualidade_imagem"}
    assert chave.params["qualidade_imagem"] == "maximo"
    assert chave.params["referencias"] == ["mestre"]
    assert set(tarefas["t000/transformar"].inputs) == {"video", "quadro", "personagem"}
    # a roupa escrita segue também para o vídeo (quem edita por instrução usa; os outros não)
    assert tarefas["t000/transformar"].params == {"roupa": "white shirt"}

    # sem personagem e sem nada novo: nenhum quadro-chave, como sempre foi
    sem = api.post("/api/trabalhos", json={
        "fonte_id": fonte_id, "iniciar": False, "params": {"tomadas": [0]},
        "provedores": SIMULADOS,
    }).json()  # fmt: skip
    assert "t000/quadro-chave" not in _tarefas(sem["id"])


def test_so_referencia_sem_personagem_mantem_a_pessoa(api: TestClient, clipe_sintetico, foto):
    slug, fonte_id, _ = _projeto(api, clipe_sintetico, foto)
    roupa = _referencia(slug, foto, "roupa")
    criado = api.post("/api/trabalhos", json={
        "fonte_id": fonte_id, "iniciar": False,
        "params": {"tomadas": [1], "referencias": [roupa]}, "provedores": SIMULADOS,
    })  # fmt: skip
    assert criado.status_code == 201, criado.text
    tarefas = _tarefas(criado.json()["id"])
    assert set(tarefas["t001/quadro-chave"].inputs) == {"quadro", "roupa"}
    assert set(tarefas["t001/transformar"].inputs) == {"video", "quadro"}
    assert tarefas["t001/quadro-chave"].gate is True


def test_tres_versoes_criam_tres_trabalhos_do_mesmo_lote(api: TestClient, clipe_sintetico, foto):
    _, fonte_id, personagem_id = _projeto(api, clipe_sintetico, foto)
    criado = api.post("/api/trabalhos", json={
        "fonte_id": fonte_id, "personagem_id": personagem_id, "iniciar": False,
        "params": {"tomadas": [0], "versoes": 3, "semente": 10}, "provedores": SIMULADOS,
    })  # fmt: skip
    assert criado.status_code == 201, criado.text
    lote = criado.json()["lote"]
    assert [v["versao"] for v in lote] == [1, 2, 3]
    with session_scope() as session:
        jobs = [session.get(Job, v["id"]) for v in lote]
        assert len({j.params["lote"] for j in jobs}) == 1
        assert [j.params["semente"] for j in jobs] == [10, 1010, 2010]
    assert api.get(f"/api/trabalhos/{lote[2]['id']}").json()["lote"] == lote
    assert api.post("/api/trabalhos", json={
        "fonte_id": fonte_id, "iniciar": False, "params": {"versoes": 5},
        "provedores": SIMULADOS,
    }).status_code == 400  # fmt: skip


def test_estimar_pago_com_chave_nao_grava_nada(api, clipe_sintetico, foto, monkeypatch):
    _chaves(monkeypatch, openai="sk-teste-falso")
    slug, fonte_id, personagem_id = _projeto(api, clipe_sintetico, foto)
    roupa = _referencia(slug, foto, "roupa")
    antes = _contar()
    resp = api.post("/api/trabalhos/estimar", json={
        "fonte_id": fonte_id, "personagem_id": personagem_id,
        "params": {"tomadas": [0, 1], "referencias": [roupa], "versoes": 2},
        "provedores": {"image.keyframe": "openai-quadro", "video.replace_character": "simulado"},
    })  # fmt: skip
    assert resp.status_code == 200, resp.text
    est = resp.json()
    assert _contar() == antes  # nada gravado
    quadro = next(e for e in est["etapas"] if e["capacidade"] == Cap.KEYFRAME)
    assert quadro["pago"] and quadro["quantidade"] == 2 and quadro["usd_total"] > 0
    assert est["por_versao_usd"] == pytest.approx(quadro["usd_total"])
    assert est["total_usd"] == pytest.approx(2 * est["por_versao_usd"])
    assert est["total_brl"] > 0 and est["versoes"] == 2 and est["tem_portao"]
    assert not any("OPENAI_API_KEY" in a for a in est["avisos"])
    assert est["simulado"] == [Cap.REPLACE_CHARACTER]  # simulação nunca conta como "grátis"
    assert Cap.REPLACE_CHARACTER not in est["gratis"]
    assert Cap.CUT in est["gratis"]
    assert "sk-teste-falso" not in resp.text


def test_estimar_sem_chave_e_teto_curto_avisam(api, clipe_sintetico, foto, monkeypatch):
    _, fonte_id, personagem_id = _projeto(api, clipe_sintetico, foto)
    corpo = {
        "fonte_id": fonte_id, "personagem_id": personagem_id, "params": {"tomadas": [0]},
        "provedores": {"image.keyframe": "openai-quadro", "video.replace_character": "simulado"},
    }  # fmt: skip
    _chaves(monkeypatch, openai="")
    sem_chave = api.post("/api/trabalhos/estimar", json=corpo).json()
    assert any("OPENAI_API_KEY" in a for a in sem_chave["avisos"])

    _chaves(monkeypatch, openai="sk-teste-falso", teto="0.01")
    curto = api.post("/api/trabalhos/estimar", json=corpo).json()
    assert any("passa do que resta do teto" in a for a in curto["avisos"])
    assert curto["teto_usd"] == 0.01

    _chaves(monkeypatch, openai="sk-teste-falso", teto="0")
    desligado = api.post("/api/trabalhos/estimar", json=corpo).json()
    assert any("gasto pago está desligado" in a for a in desligado["avisos"])


def test_estimar_receita_gratis(api: TestClient, clipe_sintetico, foto):
    _, fonte_id, _ = _projeto(api, clipe_sintetico, foto)
    est = api.post(
        "/api/trabalhos/estimar", json={"fonte_id": fonte_id, "receita": "legendar"}
    ).json()
    assert est["total_usd"] == 0 and est["nao_estimado"] == [] and est["avisos"] == []
    assert set(est["gratis"]) == {Cap.TRANSCRIBE, Cap.CAPTIONS}

    # sem modelo escolhido e sem campeão: diz o que não deu para estimar e por quê
    sem_modelo = api.post("/api/trabalhos/estimar", json={"fonte_id": fonte_id}).json()
    assert any(n["capacidade"] == Cap.REPLACE_CHARACTER for n in sem_modelo["nao_estimado"])


def test_receitas_e_catalogo_para_o_formulario(api: TestClient):
    receitas = {r["id"]: r for r in api.get("/api/receitas").json()}
    modelar = receitas["modelar"]
    tipos = {c["nome"]: c["tipo"] for c in modelar["campos"]}
    assert tipos["referencias"] == "referencias" and tipos["personagem_id"] == "personagem"
    assert tipos["provedor_quadro"] == "provedor" and tipos["modo"] == "opcao"
    assert modelar["precisa_de_fonte"] is True and modelar["params"]
    for nome in ("acabar", "legendar", "narrar", "traduzir"):
        assert receitas[nome]["campos"], nome
    assert receitas["rostos"]["precisa_de_fonte"] is False

    catalogo = {c["id"]: c for c in api.get("/api/catalogo").json()}
    assert catalogo["openai-quadro"]["chave"] == "OPENAI_API_KEY"
    assert catalogo["openai-quadro"]["chave_presente"] is False
    assert catalogo["simulado-quadro"]["chave"] is None
    assert catalogo["simulado-quadro"]["chave_presente"] is True


def test_referencia_de_outro_projeto_e_recusada(api: TestClient, clipe_sintetico, foto):
    _, fonte_id, personagem_id = _projeto(api, clipe_sintetico, foto)
    outro = api.post("/api/projetos", json={"nome": "Outra loja"}).json()["slug"]
    alheia = _referencia(outro, foto, "roupa")
    corpo = {"fonte_id": fonte_id, "personagem_id": personagem_id, "iniciar": False,
             "params": {"referencias": [alheia]}, "provedores": SIMULADOS}  # fmt: skip
    antes = _contar()
    for rota in ("/api/trabalhos", "/api/trabalhos/estimar"):
        resp = api.post(rota, json=corpo)
        assert resp.status_code == 400 and "outro projeto" in resp.json()["detail"]
    assert _contar() == antes


def test_imagens_demais_no_quadro_viram_erro_antes_de_gastar(api, clipe_sintetico, foto):
    slug, fonte_id, personagem_id = _projeto(api, clipe_sintetico, foto)
    ids = [_referencia(slug, foto, "objeto") for _ in range(13)]
    corpo = {"fonte_id": fonte_id, "personagem_id": personagem_id, "iniciar": False,
             "params": {"tomadas": [0], "referencias": ids},
             "provedores": {"image.keyframe": "gemini-quadro"}}  # fmt: skip
    antes = _contar()
    resp = api.post("/api/trabalhos", json=corpo)
    # quadro + personagem + 13 referências = 15; o Gemini aceita até 14
    assert resp.status_code == 400, resp.text
    assert "15 imagens" in resp.json()["detail"] and "até 14" in resp.json()["detail"]
    assert _contar() == antes
    assert api.post("/api/trabalhos/estimar", json=corpo).status_code == 400


def test_pedido_ao_modelo_de_imagem_segue_o_modo(foto: Path, tmp_path: Path):
    provedor = OpenAIQuadro()

    def prompt(params: dict, inputs: dict) -> str:
        ctx = RunContext(capability=Cap.KEYFRAME, params=params, inputs=inputs,
                         workdir=tmp_path)  # fmt: skip
        pedido, _ = provedor._montar(ctx)
        return provedor._prompt(ctx, pedido)

    movimento = prompt({"modo": "movimento", "instrucao": "x"}, {"quadro": foto, "roupa": [foto]})
    assert "keep ONLY the movement" in movimento and "SAME person" in movimento
    assert "Keep the background of Image 1 unchanged" not in movimento
    trocar = prompt({"modo": "trocar"}, {"quadro": foto, "personagem": foto, "cenario": [foto]})
    assert "Change ONLY what the references" in trocar
    assert "Keep the clothing of the person in Image 1." in trocar
    antigo = prompt({}, {"quadro": foto, "personagem": foto})
    assert "Change ONLY" not in antigo and "keep ONLY the movement" not in antigo
