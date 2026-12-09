"""O mesmo fio, agora pela API — é o caminho que o painel e o MCP usam."""

from __future__ import annotations

import time
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from fabrica.api import app, runner
from fabrica.media import ffmpeg

SIMULADOS = {"video.replace_character": "simulado", "image.keyframe": "simulado"}


@pytest.fixture
def api() -> TestClient:
    return TestClient(app)


def _esperar(api: TestClient, job_id: str, estados: tuple[str, ...], limite: float = 120) -> dict:
    fim = time.monotonic() + limite
    while time.monotonic() < fim:
        job = api.get(f"/api/trabalhos/{job_id}").json()
        if job["estado"] in estados and not runner.is_active(job_id):
            return job
        time.sleep(0.3)
    raise AssertionError(f"trabalho não chegou a {estados}: {job['estado']}")


def _preparar(api: TestClient, clipe: Path, tmp_path: Path) -> tuple[str, str]:
    assert api.post("/api/projetos", json={"nome": "Receitas do Pablo"}).status_code == 201
    with clipe.open("rb") as handle:
        fonte = api.post(
            "/api/projetos/receitas-do-pablo/fontes",
            files={"arquivo": ("clipe.mp4", handle, "video/mp4")},
            data={"direitos": "sintetico", "titulo": "Clipe de teste"},
        )
    assert fonte.status_code == 201, fonte.text
    assert fonte.json()["tomadas_total"] == 3
    imagem = ffmpeg.frame_at(clipe, tmp_path / "pablo.png", t=1.0)
    with imagem.open("rb") as handle:
        personagem = api.post(
            "/api/projetos/receitas-do-pablo/personagens",
            files={"imagem": ("pablo.png", handle, "image/png")},
            data={"nome": "Pablo"},
        )
    assert personagem.status_code == 201, personagem.text
    return fonte.json()["id"], personagem.json()["id"]


def test_fluxo_do_painel_com_portao_e_correcao(api: TestClient, clipe_sintetico: Path, tmp_path):
    fonte_id, personagem_id = _preparar(api, clipe_sintetico, tmp_path)

    criado = api.post(
        "/api/trabalhos",
        json={
            "fonte_id": fonte_id,
            "personagem_id": personagem_id,
            "params": {"tomadas": [0, 1], "aprovar_quadro": True},
            "provedores": SIMULADOS,
        },
    )
    assert criado.status_code == 201, criado.text
    job_id = criado.json()["id"]

    # para no portão: quadros prontos, nenhum vídeo gerado
    job = _esperar(api, job_id, ("aguardando",))
    assert job["aguardando"] == ["t000/quadro-chave", "t001/quadro-chave"]
    tarefas = {t["chave"]: t for t in job["tarefas"]}
    assert tarefas["t000/quadro-chave"]["aguardando_aprovacao"] is True
    assert tarefas["t000/transformar"]["tentativas"] == []
    quadro = api.get(tarefas["t000/quadro-chave"]["resultado"]["imagem"])
    assert quadro.status_code == 200 and quadro.headers["content-type"] == "image/png"
    assert quadro.headers["x-content-type-options"] == "nosniff"
    assert job["projeto_slug"] == "receitas-do-pablo" and job["fonte_direitos"] == "sintetico"

    # entrega um quadro feito fora da fábrica: volta ao portão, marcado como EXTERNO
    pronto = ffmpeg.frame_at(clipe_sintetico, tmp_path / "pronto.png", t=5.0)
    with pronto.open("rb") as handle:
        entregue = api.post(
            f"/api/trabalhos/{job_id}/entregar",
            data={"tarefa": "t000/quadro-chave"},
            files={"imagem": ("pronto.png", handle, "image/png")},
        )
    assert entregue.status_code == 200, entregue.text
    job = _esperar(api, job_id, ("aguardando",))
    tarefas = {t["chave"]: t for t in job["tarefas"]}
    assert tarefas["t000/quadro-chave"]["tentativas"][-1]["evidencia"] == "externo"
    assert tarefas["t000/transformar"]["tentativas"] == []

    # aprovar tudo de uma vez só com pedido explícito
    assert api.post(f"/api/trabalhos/{job_id}/aprovar", json={}).status_code == 400
    assert api.post(f"/api/trabalhos/{job_id}/aprovar", json={"todas": True}).status_code == 200
    job = _esperar(api, job_id, ("concluido",))
    assert api.post(f"/api/trabalhos/{job_id}/aprovar", json={"todas": True}).status_code == 409
    assert job["resumo"]["evidencia"] == "simulado"
    assert set(job["videos"]) == {"original", "montar", "comparar"}

    # o vídeo é servido com suporte a pedido parcial (o player precisa disso)
    parte = api.get(job["videos"]["comparar"], headers={"Range": "bytes=0-99"})
    assert parte.status_code == 206 and len(parte.content) == 100

    # pede correção numa tomada → versão sobe, a outra tomada não roda de novo
    corr = api.post(
        f"/api/trabalhos/{job_id}/refazer",
        json={"tarefa": "t001/transformar", "nota": "corrija a mão"},
    )
    assert corr.status_code == 200, corr.text
    job = _esperar(api, job_id, ("concluido",))
    tarefas = {t["chave"]: t for t in job["tarefas"]}
    assert job["versao"] == 2  # a entrega do quadro e a correção contam uma versão cada
    assert len(tarefas["t001/transformar"]["tentativas"]) == 2
    assert len(tarefas["t000/transformar"]["tentativas"]) == 1
    assert tarefas["t001/transformar"]["nota"] == "corrija a mão"


def test_erros_da_api_sao_legiveis(api: TestClient, clipe_sintetico: Path, tmp_path):
    fonte_id, _ = _preparar(api, clipe_sintetico, tmp_path)
    assert api.post("/api/projetos", json={"nome": "Receitas do Pablo"}).status_code == 409
    assert api.get("/api/trabalhos/job_nao_existe").status_code == 404
    ruim = api.post(
        "/api/trabalhos",
        json={"fonte_id": fonte_id, "provedores": {"video.replace_character": "inventado"}},
    )
    assert ruim.status_code == 400 and "não está no catálogo" in ruim.json()["detail"]
    lixo = api.post(
        "/api/projetos/receitas-do-pablo/fontes",
        files={"arquivo": ("nota.mp4", b"isto nao e um video", "video/mp4")},
        data={"direitos": "proprio"},
    )
    assert lixo.status_code == 400 and "não consegui ler" in lixo.json()["detail"]
    invalido = api.post(
        "/api/projetos/receitas-do-pablo/fontes",
        files={"arquivo": ("a.mp4", clipe_sintetico.read_bytes(), "video/mp4")},
        data={"direitos": "roubado"},
    )
    assert invalido.status_code == 400 and "direitos inválidos" in invalido.json()["detail"]
    sem_direitos = api.post(
        "/api/projetos/receitas-do-pablo/fontes",
        files={"arquivo": ("a.mp4", clipe_sintetico.read_bytes(), "video/mp4")},
    )
    assert sem_direitos.status_code == 422  # ninguém importa vídeo sem dizer de quem é


def test_envios_e_enderecos_perigosos_sao_recusados(api: TestClient, clipe_sintetico, tmp_path):
    _preparar(api, clipe_sintetico, tmp_path)
    # página disfarçada de imagem: recusada pela extensão
    pagina = api.post(
        "/api/projetos/receitas-do-pablo/personagens",
        files={"imagem": ("x.html", b"<script>alert(1)</script>", "text/html")},
        data={"nome": "Invasor"},
    )
    assert pagina.status_code == 400 and "tipo de arquivo não aceito" in pagina.json()["detail"]
    # extensão certa, conteúdo que não é imagem: recusado ao tentar ler
    falsa = api.post(
        "/api/projetos/receitas-do-pablo/personagens",
        files={"imagem": ("x.png", b"<svg onload=alert(1)>", "image/png")},
        data={"nome": "Invasor"},
    )
    assert falsa.status_code == 400 and "não é uma imagem válida" in falsa.json()["detail"]
    roteiro = api.post(
        "/api/projetos/receitas-do-pablo/fontes",
        files={"arquivo": ("x.svg", b"<svg/>", "image/svg+xml")},
        data={"direitos": "proprio"},
    )
    assert roteiro.status_code == 400
    # página de outro site aberta no mesmo navegador não consegue alterar nada
    for cabecalhos in (
        {"Sec-Fetch-Site": "cross-site"},
        {"Origin": "https://site-de-terceiros.exemplo"},
        {"Sec-Fetch-Site": "same-site", "Origin": "http://localhost:3000"},
    ):
        de_fora = api.post("/api/projetos", json={"nome": "Invasor"}, headers=cabecalhos)
        assert de_fora.status_code == 403 and "só o próprio painel" in de_fora.json()["detail"]
    do_painel = api.post(
        "/api/projetos",
        json={"nome": "Do Painel"},
        headers={"Sec-Fetch-Site": "same-origin", "Origin": "http://127.0.0.1:8600"},
    )
    assert do_painel.status_code == 201
    # a API só responde quando chamada como máquina local
    assert api.get("/api/saude", headers={"Host": "fabrica.exemplo.com"}).status_code == 400
    assert api.get("/api/saude", headers={"Host": "127.0.0.1:8600"}).status_code == 200


def test_envio_grande_demais_e_recusado(api: TestClient, monkeypatch, clipe_sintetico, tmp_path):
    from fabrica.config import get_settings

    api.post("/api/projetos", json={"nome": "Receitas do Pablo"})
    monkeypatch.setenv("FABRICA_MAX_UPLOAD_MB", "0")
    get_settings.cache_clear()
    grande = api.post(
        "/api/projetos/receitas-do-pablo/fontes",
        files={"arquivo": ("a.mp4", clipe_sintetico.read_bytes(), "video/mp4")},
        data={"direitos": "proprio"},
    )
    assert grande.status_code == 413


def test_saude_nao_vaza_segredo(api: TestClient, monkeypatch: pytest.MonkeyPatch):
    from fabrica.config import get_settings

    monkeypatch.setenv("HF_TOKEN", "hf_segredo_de_teste")
    get_settings.cache_clear()
    corpo = api.get("/api/saude")
    assert corpo.json()["hf_token"] is True
    assert corpo.json()["teto_gasto_usd"] == 0  # gasto pago vem desligado
    assert "hf_segredo_de_teste" not in corpo.text


def test_pendencias_do_fundador(api: TestClient):
    from fabrica.config import get_settings

    assert api.get("/api/pendencias").json() == {"introducao": "", "abertas": 0, "tarefas": []}
    get_settings().founder_tasks_file.write_text(
        "# Tarefas\n\nLeia isto primeiro.\n\n"
        "## [ ] Criar o token\n- **Custo:** R$ 0\n- **Tempo seu:** 5 min\n\n"
        "1. Abra o site\n2. Copie\n\n"
        "## [x] Já resolvida\nSó um parágrafo.\n",
        encoding="utf-8",
    )
    corpo = api.get("/api/pendencias").json()
    assert corpo["introducao"] == "# Tarefas\n\nLeia isto primeiro."
    assert corpo["abertas"] == 1
    primeira, segunda = corpo["tarefas"]
    assert primeira["titulo"] == "Criar o token" and primeira["feito"] is False
    assert primeira["campos"] == [
        {"rotulo": "Custo", "valor": "R$ 0"},
        {"rotulo": "Tempo seu", "valor": "5 min"},
    ]
    assert primeira["corpo"] == "1. Abra o site\n2. Copie"
    assert segunda["feito"] is True and segunda["corpo"] == "Só um parágrafo."

    assert api.post("/api/pendencias/1", json={"feito": True}).json()["feito"] is True
    assert api.get("/api/pendencias").json()["abertas"] == 0
    assert "## [x] Criar o token" in get_settings().founder_tasks_file.read_text(encoding="utf-8")
    assert api.post("/api/pendencias/9", json={"feito": True}).status_code == 404


def test_roteiro_o_que_falta(api: TestClient):
    from fabrica.config import get_settings

    vazio = api.get("/api/roteiro").json()
    assert vazio["etapas"] == [] and vazio["contagem"]["pronto"] == 0
    get_settings().roadmap_file.write_text(
        "# O que falta\n\nExplicação.\n\n"
        "## Motor\n- **Situação:** pronto\n- **Entrega:** trabalhos e tomadas\n\nFunciona.\n\n"
        "## Primeiro vídeo\n- **Situação:** Esperando você\n- **Depende de:** token\n\n"
        "## Voz\n- **Situação:** quase lá\n\n"
        "## Lote\n",
        encoding="utf-8",
    )
    corpo = api.get("/api/roteiro").json()
    assert corpo["introducao"] == "# O que falta\n\nExplicação."
    motor, video, voz, lote = corpo["etapas"]
    assert motor["situacao"] == "pronto" and motor["corpo"] == "Funciona."
    assert motor["campos"] == [{"rotulo": "Entrega", "valor": "trabalhos e tomadas"}]
    assert video["situacao"] == "esperando você"
    # Situação desconhecida ou ausente nunca aparece como pronta.
    assert voz["situacao"] == "a fazer" and lote["situacao"] == "a fazer"
    assert corpo["contagem"] == {
        "pronto": 1,
        "em andamento": 0,
        "esperando você": 1,
        "a fazer": 2,
    }


def test_entregar_quadro_errado_nao_deixa_arquivo(api: TestClient, clipe_sintetico, tmp_path):
    from fabrica.config import get_settings

    fonte_id, personagem_id = _preparar(api, clipe_sintetico, tmp_path)
    criado = api.post(
        "/api/trabalhos",
        json={
            "fonte_id": fonte_id,
            "personagem_id": personagem_id,
            "params": {"tomadas": [0], "aprovar_quadro": True},
            "provedores": SIMULADOS,
        },
    )
    assert criado.status_code == 201, criado.text
    job_id = criado.json()["id"]
    _esperar(api, job_id, ("aguardando",))
    imagem = (tmp_path / "pablo.png").read_bytes()
    entregas = get_settings().data_dir / "entregas"

    def entregar(trabalho: str, tarefa: str):
        return api.post(
            f"/api/trabalhos/{trabalho}/entregar",
            data={"tarefa": tarefa},
            files={"imagem": ("x.png", imagem, "image/png")},
        )

    assert entregar("job_que_nao_existe", "t000/quadro-chave").status_code == 404
    assert entregar("..%5C..%5Cfora", "t000/quadro-chave").status_code == 404
    assert entregar(job_id, "t000/transformar").status_code == 400
    assert entregar(job_id, "..\\..\\fora").status_code == 400
    assert not entregas.exists()  # nenhum arquivo nem pasta para pedido recusado

    assert entregar(job_id, "t000/quadro-chave").status_code == 200
    guardados = [p.relative_to(entregas).as_posix() for p in entregas.rglob("*") if p.is_file()]
    assert len(guardados) == 1
    # pasta e nome vêm do banco, não do que o navegador mandou
    assert guardados[0].startswith(f"{job_id}/tsk_") and guardados[0].endswith(".png")
    _esperar(api, job_id, ("aguardando",))
