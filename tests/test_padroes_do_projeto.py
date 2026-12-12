"""SPEC-016 — Padrões do projeto, teto por vídeo e estado "parado".

Tudo com provedores falsos e simulados, sem rede e sem gasto. Cada teste diz qual critério
de aceite (P1, P2...) da SPEC ele cobre.
"""

from __future__ import annotations

import dataclasses
import uuid
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from typer.testing import CliRunner

import fabrica.api as api_mod
from fabrica import artifacts, catalog, cli, engine, padroes, personagens, recipes, services
from fabrica.catalog import Entry
from fabrica.config import get_settings
from fabrica.db import (
    Attempt,
    Character,
    CharacterAsset,
    Evidence,
    Job,
    Project,
    Rights,
    Shot,
    Source,
    Status,
    session_scope,
)
from fabrica.media import ffmpeg
from fabrica.providers import register
from fabrica.providers.base import Cap, RunContext, RunResult


def _png(path: Path) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(b"\x89PNG\r\n\x1a\n" + uuid.uuid4().bytes)
    return path


class PagoFalso:
    """Gerador de imagem "pago" de mentira: US$ 0,04 por chamada, conta as chamadas."""

    id = "p16-pago"
    metered = True
    externo = True  # regra do núcleo: todo provedor que cobra por chamada é "de fora"
    chamadas = 0
    preco = 0.04

    def estimate_cost(self, ctx: RunContext):
        return type(self).preco, {"regra": "fixo de teste"}

    def run(self, ctx: RunContext) -> RunResult:
        type(self).chamadas += 1
        out = _png(ctx.workdir / "img.png")
        return RunResult(outputs={"imagem": out}, evidence=Evidence.GENERATIVE, model="falso",
                         cost_usd=type(self).preco, cost_basis={"tipo": "teste"})  # fmt: skip


register(PagoFalso())

_LOAD_REAL = catalog.load
_EXTRAS = (
    Entry("p16-pago-gerar", Cap.IMAGE_GENERATE, "p16-pago", "bancada"),
    Entry("p16-roteiro", Cap.SCRIPT, "simulado", "bancada"),
    Entry("p16-voz", Cap.SPEECH, "simulado", "bancada"),
    Entry("p16-voz-velha", Cap.SPEECH, "simulado", "aposentado"),
)
CRIAR_PROVEDORES = {Cap.SCRIPT: "p16-roteiro", Cap.IMAGE_GENERATE: "simulado-rosto",
                    Cap.SPEECH: "p16-voz"}  # fmt: skip
SIMULADOS = {Cap.REPLACE_CHARACTER: "simulado", Cap.KEYFRAME: "simulado"}
BIBLIA = {
    "aparencia": "mulher de 30 anos, cabelo castanho",
    "idade_aparente": 30,
    "nunca_muda": ["olhos"],
    "nao_e_pessoa_real": {"declarado": True, "data": "2026-12-10"},
    "busca_reversa": {"feita": True, "data": "2026-12-10"},
}


@pytest.fixture(autouse=True)
def catalogo_e_contadores(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setattr(catalog, "load",
                        lambda path=catalog.CATALOG_PATH: _LOAD_REAL(path) + _EXTRAS)
    PagoFalso.chamadas = 0
    PagoFalso.preco = 0.04


@pytest.fixture
def api() -> TestClient:
    return TestClient(api_mod.app)


@pytest.fixture
def fila(monkeypatch: pytest.MonkeyPatch) -> list[str]:
    """A fila do painel não roda nada sozinha nos testes: só anota o que foi enviado."""
    enviados: list[str] = []
    monkeypatch.setattr(api_mod.runner, "submit", lambda job_id: enviados.append(job_id) or True)
    return enviados


def _teto(monkeypatch: pytest.MonkeyPatch, usd: float | None) -> None:
    if usd is None:
        monkeypatch.delenv("FABRICA_SPEND_CAP_USD", raising=False)
    else:
        monkeypatch.setenv("FABRICA_SPEND_CAP_USD", str(usd))
    get_settings.cache_clear()


def _projeto(nome: str | None = None) -> tuple[str, str]:
    with session_scope() as s:
        p = services.create_project(s, nome or f"P16 {uuid.uuid4().hex[:6]}")
        return p.slug, p.id


def _rostos_pagos(quantidade: int = 4, teto_video: float | None = None) -> str:
    """Trabalho com N etapas pagas independentes (US$ 0,04 cada), sem vídeo de origem."""
    _, pid = _projeto()
    with session_scope() as s:
        job = engine.create_job(
            s, project_id=pid, source_id=None, recipe_id="rostos",
            params={"aparencia": "x", "quantidade": quantidade},
            provider_overrides={Cap.IMAGE_GENERATE: "p16-pago-gerar"},
        )  # fmt: skip
        if teto_video is not None:
            job.padroes = {"tetos": {"por_video_usd": teto_video}, "alteracoes": []}
        return job.id


def _contar_run_task(monkeypatch: pytest.MonkeyPatch) -> list[str]:
    chamadas: list[str] = []
    original = engine._run_task

    def contando(job_id, task_id, emit):
        chamadas.append(task_id)
        return original(job_id, task_id, emit)

    monkeypatch.setattr(engine, "_run_task", contando)
    return chamadas


def _tentativas(job_id: str) -> list[Attempt]:
    with session_scope() as s:
        return [a for t in s.get(Job, job_id).tasks for a in t.attempts]


def _job(job_id: str) -> Job:
    with session_scope() as s:
        job = s.get(Job, job_id)
        _ = [(t.params, t.attempts) for t in job.tasks]
        return job


def _salvar(api: TestClient, slug: str, valores: dict, base: int | None = None):
    corpo = {"valores": valores, "nota": "teste"}
    if base is not None:
        corpo["versao_base"] = base
    return api.put(f"/api/projetos/{slug}/padroes", json=corpo)


def _criar(api: TestClient, slug: str, **extra):
    corpo = {"projeto": slug, "receita": "criar", "params": {"tema": "x"},
             "provedores": CRIAR_PROVEDORES, "iniciar": False} | extra  # fmt: skip
    return api.post("/api/trabalhos", json=corpo)


def _tarefas(job_id: str) -> list[tuple]:
    with session_scope() as s:
        return [(t.key, t.capability, t.params, t.inputs, t.depends_on, t.gate,
                 t.max_tentativas, t.provider_override)
                for t in s.get(Job, job_id).tasks]  # fmt: skip


# ---------------------------------------------------------------- passo 1: parar sem falhar


def test_p9b_teto_da_instalacao_estourado_para_sem_tentativa_falha(monkeypatch):
    _teto(monkeypatch, 0.10)
    job_id = _rostos_pagos(quantidade=4)
    contador = _contar_run_task(monkeypatch)
    assert engine.run_job(job_id) == Status.PARADO
    job = _job(job_id)
    assert job.parada["tipo"] == "instalacao" and "o teto é US$ 0.10" in job.parada["motivo"]
    assert PagoFalso.chamadas == 2 and len(contador) == 3  # a 3ª foi barrada e o laço parou
    assert not [a for a in _tentativas(job_id) if a.status == Status.FAILED]
    assert sum(1 for t in job.tasks if t.status == Status.PENDING) == 2


def test_p9b_gasto_desligado_para_com_o_que_fazer_e_tentar_de_novo_roda(monkeypatch, api):
    _teto(monkeypatch, None)  # instalação nova: teto 0 = gasto pago desligado
    job_id = _rostos_pagos(quantidade=2)
    assert engine.run_job(job_id) == Status.PARADO
    job = _job(job_id)
    assert job.parada["tipo"] == "gasto_desligado"
    assert "FABRICA_SPEND_CAP_USD" in job.parada["motivo"]
    assert _tentativas(job_id) == [] and PagoFalso.chamadas == 0  # nenhuma tentativa falha
    # Rodar de novo sem mudar nada: continua parado, sem abrir nada.
    assert engine.run_job(job_id) == Status.PARADO and _tentativas(job_id) == []
    # O fundador define o teto e manda "Tentar de novo": roda.
    _teto(monkeypatch, 5)
    assert engine.run_job(job_id) == Status.DONE
    assert PagoFalso.chamadas == 2 and _job(job_id).parada is None
    # A criação já avisa (a etapa paga vai parar até definir o teto).
    _teto(monkeypatch, None)
    slug, _ = _projeto()
    criado = _criar(api, slug, provedores=CRIAR_PROVEDORES | {Cap.IMAGE_GENERATE: "p16-pago-gerar"})
    assert criado.status_code == 201, criado.text
    assert any("FABRICA_SPEND_CAP_USD" in a for a in criado.json()["avisos"])


def test_p9_teto_por_video_para_no_teto_continuar_409_e_aumentar_roda(monkeypatch, api, fila):
    _teto(monkeypatch, 5)
    job_id = _rostos_pagos(quantidade=4, teto_video=0.10)
    contador = _contar_run_task(monkeypatch)
    assert engine.run_job(job_id) == Status.PARADO
    assert len(contador) <= 3 and PagoFalso.chamadas == 2
    job = _job(job_id)
    assert job.parada["tipo"] == "video" and job.parada["teto_usd"] == 0.10
    assert job.parada["gasto_usd"] == pytest.approx(0.08)
    assert not [a for a in _tentativas(job_id) if a.status == Status.FAILED]

    # Continuar sem aumentar: 409, nenhuma etapa roda, nada vai para a fila.
    antes = len(contador)
    resposta = api.post(f"/api/trabalhos/{job_id}/continuar")
    assert resposta.status_code == 409 and "teto" in resposta.json()["detail"]
    assert len(contador) == antes and PagoFalso.chamadas == 2 and fila == []

    # Aumentar o teto para US$ 0,20: libera, vai para a fila e a 3ª roda.
    resposta = api.post(f"/api/trabalhos/{job_id}/teto",
                        json={"teto_por_video_usd": 0.20, "motivo": "vídeo bom"})  # fmt: skip
    assert resposta.status_code == 200, resposta.text
    assert resposta.json()["teto"]["liberou"] is True and fila == [job_id]
    assert engine.run_job(job_id) == Status.DONE
    assert PagoFalso.chamadas == 4
    alteracao = _job(job_id).padroes["alteracoes"][-1]
    assert (alteracao["campo"], alteracao["de"], alteracao["para"], alteracao["por"]) == (
        "teto_por_video_usd", 0.10, 0.20, "painel")
    assert alteracao["motivo"] == "vídeo bom" and alteracao["quando"]


def test_p9c_condicao_conferida_sem_chamar_provedor_e_pela_estimativa(monkeypatch, api, fila):
    _teto(monkeypatch, 5)
    job_id = _rostos_pagos(quantidade=4, teto_video=0.10)
    assert engine.run_job(job_id) == Status.PARADO
    PagoFalso.chamadas = 0
    contador = _contar_run_task(monkeypatch)
    assert api.post(f"/api/trabalhos/{job_id}/continuar").status_code == 409
    assert engine.run_job(job_id) == Status.PARADO  # nada mudou: não roda nada
    assert contador == [] and PagoFalso.chamadas == 0 and len(_tentativas(job_id)) == 2
    # Já gastou 0,08; a próxima custa 0,04 (estimativa): 0,11 não cobre, 0,12 cobre.
    with session_scope() as s:
        assert engine.aumentar_teto(s, job_id, 0.11, por="cli")["liberou"] is False
    with session_scope() as s:
        assert engine.aumentar_teto(s, job_id, 0.12, por="cli")["liberou"] is True
    assert PagoFalso.chamadas == 0  # aumentar o teto também não chama o provedor


# ---------------------------------------------------------------- passo 2: junção pura


def test_p1_precedencia_trabalho_projeto_fabrica_com_origem():
    valores = {"juiz.tipo": "rosto", "cenario.modo": "padrao", "legenda.estilo": "bloco"}
    fabrica = padroes.juntar("modelar", {}, {}, None, {}, 0)
    for nome in ("juiz.tipo", "cenario.modo", "legenda.estilo"):
        assert fabrica.campos[nome] == {"origem": "fabrica"}  # sem valor materializado
    assert "juiz" not in fabrica.params and "estilo_legenda" not in fabrica.params

    projeto = padroes.juntar("modelar", {}, {}, None, valores, 3)
    assert projeto.params["juiz"] == "rosto" and projeto.params["estilo_legenda"] == "bloco"
    assert projeto.campos["juiz.tipo"] == {"origem": "projeto", "valor": "rosto"}
    assert projeto.campos["cenario.modo"] == {"origem": "projeto", "valor": "padrao"}
    assert projeto.cenario["modo"] == "padrao" and projeto.versao == 3

    pedido = {"juiz": "ia", "cenario_modo": "original", "estilo_legenda": "destaque"}
    trabalho = padroes.juntar("modelar", pedido, {}, None, valores, 3)
    assert trabalho.params["juiz"] == "ia" and trabalho.params["estilo_legenda"] == "destaque"
    assert "cenario_modo" not in trabalho.params  # só a junção lê
    for nome, valor in (("juiz.tipo", "ia"), ("cenario.modo", "original"),
                        ("legenda.estilo", "destaque")):  # fmt: skip
        assert trabalho.campos[nome] == {"origem": "trabalho", "valor": valor}
    assert sorted(trabalho.mudados()) == ["cenario.modo", "juiz.tipo", "legenda.estilo"]

    repetido = padroes.juntar("modelar", {"estilo_legenda": "bloco"}, {}, None, valores, 3)
    assert repetido.campos["legenda.estilo"] == {
        "origem": "projeto", "valor": "bloco", "repetido_pelo_pedido": True}


def test_p2_projeto_sem_padroes_gera_o_mesmo_plano_de_hoje(api, clipe_sintetico):
    slug, pid = _projeto()
    with session_scope() as s:
        fonte = services.import_source(s, s.get(Project, pid), clipe_sintetico,
                                       rights=Rights.SYNTHETIC).id  # fmt: skip
    casos = [
        ("modelar", {"fonte_id": fonte}, {"tomadas": [0], "instrucao": "trocar a camisa"},
         SIMULADOS),
        ("legendar", {"fonte_id": fonte}, {}, {}),
        ("criar", {"projeto": slug}, {"tema": "3 dicas"}, CRIAR_PROVEDORES),
    ]
    for receita, origem, params, provedores in casos:
        criado = api.post("/api/trabalhos", json={**origem, "receita": receita, "params": params,
                                                  "provedores": provedores, "iniciar": False})
        assert criado.status_code == 201, criado.text
        with session_scope() as s:
            direto = engine.create_job(
                s, project_id=pid, source_id=origem.get("fonte_id"), recipe_id=receita,
                params=dict(params), provider_overrides=provedores,
            ).id  # fmt: skip
        sem_modelo = [t[:7] for t in _tarefas(criado.json()["id"])]
        assert sem_modelo == [t[:7] for t in _tarefas(direto)], receita
        foto = _job(criado.json()["id"]).padroes
        assert foto["versao_projeto"] == 0
        assert not [n for n, c in foto["campos"].items() if c.get("origem") == "projeto"]
        for nome, c in foto["campos"].items():
            if c.get("origem") == "fabrica":
                assert "valor" not in c, (receita, nome)


def _plano(recipe_id: str, params: dict) -> list[dict]:
    source = Source(artifact_id="art_fonte", probe={"width": 360, "height": 640, "fps": 30})
    shots = [Shot(id=f"sht_{i}", index=i, start=i * 2.0, end=i * 2.0 + 2.0, meta={})
             for i in range(2)]  # fmt: skip
    job = Job(params=dict(params), recipe=recipe_id)
    specs = recipes.get_recipe(recipe_id).plan(job, source, shots)
    return [dataclasses.asdict(s) for s in specs]


_BASES = {
    "modelar": [{"instrucao": "x"}, {"instrucao": "x", "juiz": "ia"}],
    "criar": [{"tema": "x"}],
    "traduzir": [{"idioma_destino": "en"}],
    "dublar": [{"idioma_destino": "en"}],
    # Formatos de loja: sem o produto (ou a lista) a receita recusa, como a `criar` sem tema.
    "produto_narrado": [{"produto": "x"}],
    "achadinhos": [{"produtos": "a\nb\nc"}],
    "copy_loja": [{"produto": "x"}],
    # Apresentador: sem fala (gravação ou texto) nem pessoa a receita recusa.
    "apresentador_ia": [{"gravacao_artifact": "art_x", "descricao_personagem": "x"}],
}


def test_p2b_campo_padrao_igual_ao_padrao_escrito_no_plano():
    """Para cada campo da tabela que a receita usa: mandar o `Campo.padrao` dá o mesmo plano
    que não mandar nada (só pode aparecer o próprio valor repassado ao provedor)."""
    params_da_tabela = {d.param for d in padroes.CAMPOS if d.param}
    conferidos = 0
    for recipe in recipes.all_recipes():
        for campo in recipe.campos:
            if campo.nome not in params_da_tabela | {"idioma"} or campo.padrao is None:
                continue
            for base in _BASES.get(recipe.id, [{}]):
                if campo.nome in base:
                    continue
                sem = _plano(recipe.id, base)
                com = _plano(recipe.id, base | {campo.nome: campo.padrao})
                for tarefa_sem, tarefa_com in zip(sem, com, strict=True):
                    extra = tarefa_com["params"]
                    if campo.nome in extra and campo.nome not in tarefa_sem["params"]:
                        assert extra[campo.nome] == campo.padrao
                        del extra[campo.nome]  # repassado ao provedor: mesmo padrão
                assert sem == com, f"{recipe.id}.{campo.nome}: Campo.padrao ≠ padrão do plano"
                conferidos += 1
    assert conferidos >= 20


# ---------------------------------------------------------------- passo 3: salvar e travas


def test_p3_salvar_cria_versao_nova_sem_tocar_a_anterior_e_409(api):
    slug, _ = _projeto()
    primeira = _salvar(api, slug, {"legenda.estilo": "bloco"}, base=0)
    assert primeira.status_code == 200, primeira.text
    assert primeira.json()["versao"] == 1 and "versão 1" in primeira.json()["mensagem"]
    segunda = _salvar(api, slug, {"legenda.estilo": "destaque", "juiz.tipo": "nenhum"}, base=1)
    assert segunda.json()["versao"] == 2
    v1 = api.get(f"/api/projetos/{slug}/padroes/versoes/1").json()
    assert v1["valores"] == {"legenda.estilo": "bloco"}
    assert [v["versao"] for v in api.get(f"/api/projetos/{slug}/padroes/versoes").json()] == [1, 2]
    velha = _salvar(api, slug, {"legenda.estilo": "bloco"}, base=1)
    assert velha.status_code == 409 and "Recarregue" in velha.json()["detail"]
    assert api.get(f"/api/projetos/{slug}/padroes").json()["versao"] == 2


def test_p7_modelo_preferido_inexistente_aposentado_ou_de_outra_etapa(api, monkeypatch):
    slug, _ = _projeto()
    for valores, trecho in (
        ({"provedores": {Cap.SPEECH: "nao-existe"}}, "não está no catálogo"),
        ({"provedores": {Cap.SPEECH: "p16-voz-velha"}}, "aposentado"),
        ({"provedores": {Cap.SPEECH: "simulado-quadro"}}, "não está no catálogo"),
        ({"voz.provedor": "simulado-quadro"}, "não está no catálogo"),
    ):  # fmt: skip
        resposta = _salvar(api, slug, valores)
        assert resposta.status_code == 400 and trecho in resposta.json()["detail"], valores
    # Salvo quando valia; depois o modelo foi aposentado: a criação recusa (nunca troca).
    assert _salvar(api, slug, {"voz.provedor": "p16-voz"}).status_code == 200
    aposentado = tuple(dataclasses.replace(e, state="aposentado") if e.id == "p16-voz" else e
                       for e in _EXTRAS)  # fmt: skip
    monkeypatch.setattr(catalog, "load",
                        lambda path=catalog.CATALOG_PATH: _LOAD_REAL(path) + aposentado)
    sem_voz = {k: v for k, v in CRIAR_PROVEDORES.items() if k != Cap.SPEECH}
    resposta = _criar(api, slug, provedores=sem_voz)
    assert resposta.status_code == 400 and "aposentado" in resposta.json()["detail"]


def test_p10_teto_acima_do_da_instalacao_e_recusado(api, monkeypatch, fila):
    _teto(monkeypatch, 1)
    slug, _ = _projeto()
    resposta = _salvar(api, slug, {"teto_por_video_usd": 2.0})
    assert resposta.status_code == 400 and "teto da instalação" in resposta.json()["detail"]
    assert _salvar(api, slug, {"teto_por_video_usd": 0.5}).status_code == 200
    acima = _criar(api, slug, params={"tema": "x", "teto_por_video_usd": 3})
    assert acima.status_code == 400 and "teto da instalação" in acima.json()["detail"]
    criado = _criar(api, slug)
    assert criado.json()["padroes"]["tetos"]["por_video_usd"] == 0.5
    resposta = api.post(f"/api/trabalhos/{criado.json()['id']}/teto",
                        json={"teto_por_video_usd": 1.5})  # fmt: skip
    assert resposta.status_code == 400 and "teto da instalação" in resposta.json()["detail"]
    # Com gasto desligado (teto 0), nenhum teto por vídeo pode ser salvo.
    _teto(monkeypatch, None)
    resposta = _salvar(api, slug, {"teto_por_video_usd": 0.5})
    assert resposta.status_code == 400 and "desligado" in resposta.json()["detail"]


def test_p16_aprovar_roteiro_e_trava_e_nomes_de_trava_sao_recusados(api, clipe_sintetico):
    slug, _ = _projeto()
    for rota in ("/api/trabalhos", "/api/trabalhos/estimar"):
        resposta = api.post(rota, json={"projeto": slug, "receita": "criar",
                                        "params": {"tema": "x", "aprovar_roteiro": False},
                                        "provedores": CRIAR_PROVEDORES, "iniciar": False})
        assert resposta.status_code == 400, rota
        assert "o roteiro escrito por IA sempre passa pela sua leitura" in resposta.json()["detail"]
    for trava in ("aprovar_roteiro", "selo_ia", "referencia_nao_sai", "teto_instalacao",
                  "sem_queda_para_simulado"):  # fmt: skip
        resposta = _salvar(api, slug, {trava: False})
        assert resposta.status_code == 400 and "trava" in resposta.json()["detail"], trava
    # A linha de comando não tem mais a opção de desligar a leitura do roteiro.
    saida = CliRunner().invoke(cli.app, ["criar", "-p", slug, "--tema", "x",
                                         "--sem-aprovar-roteiro"])  # fmt: skip
    assert saida.exit_code == 2  # "opção não existe"
    # E o roteiro criado pela API para sempre na leitura.
    criado = _criar(api, slug)
    roteiro = next(t for t in _tarefas(criado.json()["id"]) if t[0] == "roteiro/escrever")
    assert roteiro[5] is True  # portão ligado


# ---------------------------------------------------------------- passo 4: fotografia


def test_p3b_criacao_concorrente_com_put_fica_inteira_numa_versao(api, monkeypatch, fila):
    slug, pid = _projeto()
    for i, estilo in enumerate(("bloco", "destaque", "bloco")):
        assert _salvar(api, slug, {"legenda.estilo": estilo}, base=i).status_code == 200
    original = engine.create_job

    def salva_v4_no_meio(session, **kwargs):
        with session_scope() as outra:
            padroes.salvar(outra, outra.get(Project, pid), {"legenda.estilo": "destaque"},
                           versao_base=3)  # fmt: skip
        return original(session, **kwargs)

    monkeypatch.setattr(engine, "create_job", salva_v4_no_meio)
    criado = _criar(api, slug)
    assert criado.status_code == 201, criado.text
    job = _job(criado.json()["id"])
    assert job.padroes["versao_projeto"] == 3
    assert job.padroes["campos"]["legenda.estilo"] == {"origem": "projeto", "valor": "bloco"}
    assert job.params["estilo_legenda"] == "bloco"
    assert api.get(f"/api/projetos/{slug}/padroes").json()["versao"] == 4


def test_p4_trabalho_criado_na_v3_nao_muda_com_a_v4(api, fila):
    slug, _ = _projeto()
    for i, estilo in enumerate(("bloco", "destaque", "bloco")):
        _salvar(api, slug, {"legenda.estilo": estilo, "provedores": {Cap.SPEECH: "p16-voz"}},
                base=i)  # fmt: skip
    criado = _criar(api, slug, provedores={k: v for k, v in CRIAR_PROVEDORES.items()
                                           if k != Cap.SPEECH})  # fmt: skip
    job_id = criado.json()["id"]
    antes = _tarefas(job_id)
    assert any(t[1] == Cap.SPEECH and t[7] == "p16-voz" for t in antes)
    v4 = _salvar(api, slug, {"legenda.estilo": "destaque"}, base=3)
    assert v4.json()["salvo"]["trabalhos_em_versao_antiga"] == 1
    assert _tarefas(job_id) == antes
    assert _job(job_id).padroes["versao_projeto"] == 3


def test_p5_comparar_lista_so_os_campos_diferentes(api, fila):
    slug, _ = _projeto()
    _salvar(api, slug, {"legenda.estilo": "bloco"}, base=0)
    primeiro = _criar(api, slug).json()["id"]
    _salvar(api, slug, {"legenda.estilo": "destaque"}, base=1)
    quingentesimo = _criar(api, slug).json()["id"]
    comparado = api.get(f"/api/padroes/comparar?a={primeiro}&b={quingentesimo}").json()
    assert {d["campo"] for d in comparado["diferentes"]} == {
        "campo:legenda.estilo", "versao_projeto"}
    estilo = next(d for d in comparado["diferentes"] if d["campo"] == "campo:legenda.estilo")
    assert estilo["a"] == ["bloco", "projeto"] and estilo["b"] == ["destaque", "projeto"]


def test_p6_trocar_o_campeao_depois_nao_muda_o_trabalho_criado(api, monkeypatch, fila):
    def catalogo(com_b_campeao: bool):
        def carregar(path=catalog.CATALOG_PATH):
            linhas = [dataclasses.replace(e, state="candidato")
                      if com_b_campeao and e.id == "ffmpeg-cenas" else e
                      for e in _LOAD_REAL(path) + _EXTRAS]  # fmt: skip
            estado = "campeao" if com_b_campeao else "candidato"
            return (*linhas, Entry("p16-cenas-b", Cap.COMPOSE_STILLS, "ffmpeg", estado))
        return carregar

    slug, _ = _projeto()
    monkeypatch.setattr(catalog, "load", catalogo(False))
    antigo = _criar(api, slug).json()["id"]
    monkeypatch.setattr(catalog, "load", catalogo(True))
    novo = _criar(api, slug).json()["id"]

    def modelo(job_id):
        return next(t[7] for t in _tarefas(job_id) if t[1] == Cap.COMPOSE_STILLS)

    assert modelo(antigo) == "ffmpeg-cenas" and modelo(novo) == "p16-cenas-b"
    assert _job(antigo).padroes["modelos"][Cap.COMPOSE_STILLS]["id"] == "ffmpeg-cenas"


def test_p6b_etapa_sem_campeao_fica_null_nao_estimada_e_falha_como_hoje(
    api, clipe_sintetico, fila
):
    slug, pid = _projeto()
    with session_scope() as s:
        fonte = services.import_source(s, s.get(Project, pid), clipe_sintetico,
                                       rights=Rights.SYNTHETIC).id  # fmt: skip
    corpo = {"fonte_id": fonte, "receita": "modelar", "iniciar": False,
             "params": {"tomadas": [0], "instrucao": "trocar a camisa", "aprovar_quadro": False},
             "provedores": {Cap.KEYFRAME: "simulado"}}  # fmt: skip
    estimativa = api.post("/api/trabalhos/estimar", json=corpo).json()
    fora = [n for n in estimativa["nao_estimado"] if n["capacidade"] == Cap.REPLACE_CHARACTER]
    assert fora and "Falta escolher quem faz o vídeo" in fora[0]["motivo"]
    criado = api.post("/api/trabalhos", json=corpo)
    assert criado.status_code == 201, criado.text
    foto = criado.json()["padroes"]
    assert foto["modelos"][Cap.REPLACE_CHARACTER] == {"id": None,
                                                      "motivo": "sem campeão no catálogo"}
    assert any("falta escolher quem faz o vídeo" in a for a in criado.json()["avisos"])
    job_id = criado.json()["id"]
    assert engine.run_job(job_id) == Status.FAILED
    with session_scope() as s:
        tarefa = next(t for t in s.get(Job, job_id).tasks if t.key == "t000/transformar")
        assert "Falta escolher quem faz o vídeo" in tarefa.last_attempt.error


# ---------------------------------------------------------------- passo 5: ficha da versão


def _imagem(s, tmp_path: Path, c: Character, papel: str, **meta) -> str:
    art = artifacts.put_file(s, _png(tmp_path / f"{uuid.uuid4().hex}.png"))
    s.add(CharacterAsset(character_id=c.id, role=papel, artifact_id=art.id, meta=meta))
    s.flush()
    return art.id


def test_p8_ficha_da_versao(api, tmp_path, fila):
    slug, pid = _projeto()
    with session_scope() as s:
        c = services.create_character(s, s.get(Project, pid), "Ana", bible=dict(BIBLIA))
        mestre = _imagem(s, tmp_path, c, "mestre", origem="rostos")
        perfil1 = _imagem(s, tmp_path, c, "perfil", origem="ficha", ficha_versao=1,
                          substituida_na_versao=2)  # fmt: skip
        meio = _imagem(s, tmp_path, c, "meio_corpo", origem="ficha", ficha_versao=1)
        perfil2 = _imagem(s, tmp_path, c, "perfil", origem="ficha", ficha_versao=2)
        c.bible = {**BIBLIA, "ficha_versao": 2,
                   "ficha_versoes": [{"versao": 1, "papeis": ["meio_corpo", "perfil"]},
                                     {"versao": 2, "papeis": ["perfil"]}]}  # fmt: skip
        s.flush()
        s.refresh(c)
        v1, avisos1 = personagens.ficha_da_versao(c, 1)
        v2, _ = personagens.ficha_da_versao(c, 2)
        assert v1 == {"mestre": mestre, "perfil": perfil1, "meio_corpo": meio} and avisos1 == []
        assert v2 == {"mestre": mestre, "perfil": perfil2, "meio_corpo": meio}
        for errada in (0, 3):
            with pytest.raises(services.ServiceError, match="não existe"):
                personagens.ficha_da_versao(c, errada)
        # Envio à mão depois de existir versão: fica fora, com aviso.
        envio = services.add_character_asset(s, c, "maos", _png(tmp_path / "maos.png"))
        assert envio.meta["fora_de_versao"] is True
        s.refresh(c)
        v2b, avisos = personagens.ficha_da_versao(c, 2)
        assert "maos" not in v2b and avisos == [personagens.FORA_DE_VERSAO]
        cid = c.id
        # Ficha aprovada antes das versões (sem ficha_versao, origem "ficha") conta como v1.
        antiga = services.create_character(s, s.get(Project, pid), "Bia",
                                           bible={**BIBLIA, "ficha_aprovada": {"data": "x"}})
        m_antigo = _imagem(s, tmp_path, antiga, "frente")  # personagem antigo: frente = mestre
        p_antigo = _imagem(s, tmp_path, antiga, "perfil", origem="ficha")
        s.refresh(antiga)
        assert personagens.ficha_da_versao(antiga, 1)[0] == {"mestre": m_antigo,
                                                             "perfil": p_antigo}
    # Trabalho com padrão na v1 recebe os ids da v1 (e a v1 fica gravada nele).
    assert _salvar(api, slug, {"personagem_id": cid, "ficha_versao": 1}).status_code == 200
    criado = _criar(api, slug)
    assert criado.status_code == 201, criado.text
    job = _job(criado.json()["id"])
    assert job.params["ficha"]["perfil"] == perfil1 and job.params["ficha_versao"] == 1
    assert job.padroes["ficha"] == {"personagem_id": cid, "versao": 1,
                                    "artefatos": job.params["ficha"]}  # fmt: skip
    painel = api.get(f"/api/projetos/{slug}/padroes").json()
    assert "há ficha v2; seus vídeos usam a v1" in painel["avisos"]


# ---------------------------------------------------------------- passo 7: linha de comando


def test_p15_cli_sem_juiz_usa_o_do_projeto_e_sem_padroes_usa_o_da_fabrica(
    api, monkeypatch, clipe_sintetico, tmp_path
):
    slug, pid = _projeto()
    with session_scope() as s:
        fonte = services.import_source(s, s.get(Project, pid), clipe_sintetico,
                                       rights=Rights.SYNTHETIC).id  # fmt: skip
    assert _salvar(api, slug, {"juiz.tipo": "ia", "juiz.provedor": "simulado-juiz"}).status_code \
        == 200  # fmt: skip
    monkeypatch.setattr(cli, "_run", lambda job_id, on_event: Status.PENDING)
    monkeypatch.setattr(cli, "_print_summary", lambda session, job: None)
    imagem = ffmpeg.frame_at(clipe_sintetico, tmp_path / "ref.png", t=1.0)
    base = ["modelar", fonte, "--tomadas", "0", "--referencia", str(imagem)]

    def ultimo() -> Job:
        with session_scope() as s:
            job = s.query(Job).order_by(Job.created_at.desc()).first()
            _ = [t.provider_override for t in job.tasks]
            return job

    saida = CliRunner().invoke(cli.app, base)
    assert saida.exit_code == 0, saida.output
    assert "Padrões do projeto v1" in saida.output
    job = ultimo()
    assert job.params["juiz"] == "ia"
    assert job.padroes["campos"]["juiz.tipo"] == {"origem": "projeto", "valor": "ia"}
    assert any(t.capability == Cap.JUDGE and t.provider_override == "simulado-juiz"
               for t in job.tasks)  # fmt: skip
    saida = CliRunner().invoke(cli.app, [*base, "--sem-padroes"])
    assert saida.exit_code == 0, saida.output
    job = ultimo()
    assert "juiz" not in job.params and job.padroes["versao_projeto"] == 0
    assert not any(t.capability == Cap.JUDGE for t in job.tasks)
    # Teto pela linha de comando: `fabrica trabalho teto <job> <valor>`.
    monkeypatch.setenv("FABRICA_SPEND_CAP_USD", "5")
    get_settings.cache_clear()
    saida = CliRunner().invoke(cli.app, ["trabalho", "teto", job.id, "1.5", "--motivo", "x"])
    assert saida.exit_code == 0, saida.output
    assert _job(job.id).padroes["alteracoes"][-1]["por"] == "cli"


# ---------------------------------------------------------------- passo 8: importação e longo


def test_p11_importacao_usa_tomada_do_projeto_e_redividir_recusa_fonte_usada(api, tmp_path, fila):
    slug, _ = _projeto()
    assert _salvar(api, slug, {"importacao.tomada_max_s": 7}).status_code == 200
    clipe = ffmpeg.synth_test_clip(tmp_path / "longo.mp4", seconds=30.0, cuts=2)
    with clipe.open("rb") as handle:
        fonte = api.post(f"/api/projetos/{slug}/fontes",
                         files={"arquivo": ("longo.mp4", handle, "video/mp4")},
                         data={"direitos": "sintetico"})  # fmt: skip
    assert fonte.status_code == 201, fonte.text
    tomadas = fonte.json()["tomadas"]
    assert tomadas and all(t["duracao"] <= 7 + 1e-6 for t in tomadas)
    with session_scope() as s:
        divisao = s.get(Source, fonte.json()["id"]).meta["divisao"]
    assert divisao["max_s"] == 7 and divisao["versao_padroes"] == 1
    # Trocar o padrão não redivide o que já foi importado.
    assert _salvar(api, slug, {"importacao.tomada_max_s": 5}).status_code == 200
    depois = api.get(f"/api/fontes/{fonte.json()['id']}").json()["tomadas"]
    assert depois == tomadas
    # Fonte usada por trabalho não é redividida (diz qual trabalho usa).
    criado = api.post("/api/trabalhos", json={"fonte_id": fonte.json()["id"],
                                              "receita": "legendar", "iniciar": False})
    resposta = api.post(f"/api/fontes/{fonte.json()['id']}/redividir", json={"tomada_max_s": 6})
    assert resposta.status_code == 409 and criado.json()["id"] in resposta.json()["detail"]


def _shots(n: int) -> list[Shot]:
    return [Shot(id=f"sht_{i}", index=i, start=i * 5.0, end=i * 5.0 + 5.0, meta={})
            for i in range(n)]  # fmt: skip


def test_p11b_tomadas_do_video_longo_usam_a_mesma_fotografia_sem_encadear(monkeypatch):
    source = Source(artifact_id="art_fonte", probe={"width": 360, "height": 640, "fps": 30})
    base = {"referencia_artifact": "art_personagem",
            "referencias_por_papel": {"roupa": ["art_roupa"], "cenario": ["art_cenario"]}}
    for params, semente in ((base | {"semente": 1234}, 1234), (base, None)):
        specs = recipes.get_recipe("modelar").plan(Job(params=params), source, _shots(16))
        quadros = [s for s in specs if s.capability == Cap.KEYFRAME]
        assert len(quadros) == 16
        for q in quadros:
            assert q.inputs["personagem"] == {"artifact": "art_personagem"}
            assert q.inputs["roupa"] == [{"artifact": "art_roupa"}]
            assert q.inputs["cenario"] == [{"artifact": "art_cenario"}]
            assert q.params.get("semente") == semente  # sem semente-base: nada é inventado
    # Plano artificial que encadeia a identidade de uma tomada na outra: recusado.

    def encadeia(job, source, shots):
        return [
            recipes.TaskSpec(key="t000/quadro", capability=Cap.KEYFRAME, shot_id=shots[0].id),
            recipes.TaskSpec(key="t001/quadro", capability=Cap.KEYFRAME, shot_id=shots[1].id,
                             inputs={"personagem": recipes.ref("t000/quadro", "imagem")},
                             depends_on=["t000/quadro"]),
        ]  # fmt: skip

    monkeypatch.setitem(recipes._RECIPES, "p16-encadeia",
                        recipes.Recipe("p16-encadeia", "teste", "teste", encadeia))
    _, pid = _projeto()
    with session_scope() as s:
        fonte = Source(project_id=pid, title="x", origin="x", artifact_id="art_x",
                       rights=Rights.SYNTHETIC, probe={})  # fmt: skip
        s.add(fonte)
        s.flush()
        for shot in _shots(2):
            s.add(Shot(source_id=fonte.id, index=shot.index, start=shot.start, end=shot.end))
        s.flush()
        s.refresh(fonte)
        with pytest.raises(engine.EngineError, match="outra tomada"):
            engine.create_job(s, project_id=pid, source_id=fonte.id, recipe_id="p16-encadeia")


def test_p11c_e_p12_criar_longa_cenas_pela_regra_mesmo_mestre_e_mesma_voz():
    params = {"tema": "x", "duracao_alvo_s": 300, "referencia_artifact": "art_mestre",
              "voz": "Kore", "estilo_voz": "animado"}  # fmt: skip
    specs = recipes.get_recipe("criar").plan(Job(params=params), None, [])
    imagens = [s for s in specs if s.capability == Cap.IMAGE_GENERATE]
    assert len(imagens) == 30  # 300 s ÷ 10 s (tomada padrão)
    assert all(s.inputs["personagem"] == [{"artifact": "art_mestre"}] for s in imagens)
    vozes = [s for s in specs if s.capability == Cap.SPEECH]
    assert vozes and all(v.params == vozes[0].params for v in vozes)
    assert vozes[0].params["voz"] == "Kore" and vozes[0].params["estilo"] == "animado"
    com_tomada = recipes.get_recipe("criar").plan(Job(params=params | {"tomada_max_s": 7}),
                                                  None, [])  # fmt: skip
    assert sum(1 for s in com_tomada if s.capability == Cap.IMAGE_GENERATE) == 43  # ⌈300/7⌉
    curto = recipes.get_recipe("criar").plan(Job(params={"tema": "x"}), None, [])
    assert sum(1 for s in curto if s.capability == Cap.IMAGE_GENERATE) == 4  # como antes
    # narrar: a voz do projeto vai igual para toda etapa de voz.
    j = padroes.juntar("narrar", {}, {}, None,
                       {"voz.provedor": "p16-voz", "voz.id": "Kore", "voz.estilo": "calmo"}, 1)
    assert j.provedores[Cap.SPEECH] == "p16-voz"
    narrar = recipes.get_recipe("narrar").plan(
        Job(params=j.params), Source(artifact_id="art_fonte", probe={}), [])
    falas = [s for s in narrar if s.capability == Cap.SPEECH]
    assert falas and all(f.params["voz"] == "Kore" and f.params["estilo"] == "calmo"
                         for f in falas)  # fmt: skip
