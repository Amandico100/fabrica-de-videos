"""SPEC-020 — Formatos como cartões, níveis de qualidade, campanha, lote e pasta pronta.

A receita de loja é de mentira (registrada só no teste, no lugar de `produto_narrado`) e o
provedor é falso: nada de rede, nada de gasto. O motor roda de verdade.
"""

from __future__ import annotations

import csv
import dataclasses
import shutil
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

import fabrica.api as api_mod
from fabrica import catalog, engine, formatos, recipes
from fabrica.catalog import Entry
from fabrica.db import Evidence, Job, Source, session_scope
from fabrica.providers import register
from fabrica.providers.base import Cap, RunContext, RunResult
from fabrica.recipes import Recipe, TaskSpec

_CLIPE: dict[str, Path] = {}
_CARREGAR_REAL = formatos.carregar_receitas_extras


class MontagemFalsa:
    """Entrega um vídeo pronto (cópia do clipe sintético) com a evidência pedida no plano."""

    id = "maq-falso"

    def run(self, ctx: RunContext) -> RunResult:
        out = ctx.workdir / "final.mp4"
        out.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(_CLIPE["clipe"], out)
        return RunResult(outputs={"video": out}, evidence=ctx.params["evidencia"],
                         model="falso", cost_basis={"tipo": "teste"})  # fmt: skip


register(MontagemFalsa())
_LOAD_REAL = catalog.load
_EXTRAS = (Entry("maq-final", Cap.IMAGE_GENERATE, "maq-falso", "bancada"),)
PROVEDORES = {Cap.IMAGE_GENERATE: "maq-final"}


def _plano_loja(job: Job, source: Source | None, shots: list) -> list[TaskSpec]:
    evidencia = job.params.get("evidencia", Evidence.DETERMINISTIC)
    return [TaskSpec("final/montar", Cap.IMAGE_GENERATE, params={"evidencia": evidencia})]


RECEITA_LOJA = Recipe(id="produto_narrado", title="loja de teste", description="teste",
                      plan=_plano_loja, precisa_de_fonte=False)  # fmt: skip


@pytest.fixture(autouse=True)
def receita_e_catalogo(monkeypatch: pytest.MonkeyPatch, clipe_sintetico: Path):
    _CLIPE["clipe"] = clipe_sintetico
    monkeypatch.setattr(catalog, "load",
                        lambda path=catalog.CATALOG_PATH: _LOAD_REAL(path) + _EXTRAS)
    # A receita de verdade (de outro construtor) não entra no teste: a de mentira é fixa.
    monkeypatch.setattr(formatos, "carregar_receitas_extras", lambda: {})
    monkeypatch.setitem(recipes._RECIPES, "produto_narrado", RECEITA_LOJA)


@pytest.fixture
def api() -> TestClient:
    return TestClient(api_mod.app)


@pytest.fixture
def fila(monkeypatch: pytest.MonkeyPatch) -> list[str]:
    """A fila do painel não roda nada sozinha nos testes: só anota o que foi enviado."""
    enviados: list[str] = []
    monkeypatch.setattr(api_mod.runner, "submit", lambda job_id: enviados.append(job_id) or True)
    return enviados


def _montar(api: TestClient, *, formato: str = "produto_narrado", **campanha: Any) -> dict:
    slug = api.post("/api/projetos", json={"nome": "Casa e Cozinha"}).json()["slug"]
    oferta = api.post(f"/api/projetos/{slug}/ofertas", json={
        "nome": "Mop", "tipo": "produto_fisico", "chamada_final": "Toca no carrinho",
        "links": {"tiktok": "https://exemplo.com/mop-tt", "padrao": "https://exemplo.com/mop"},
        "musica": {"shopee": "música sem direito autoral"},
    }).json()  # fmt: skip
    tiktok = api.post(f"/api/projetos/{slug}/contas",
                      json={"rede": "tiktok", "arroba": "@casa"}).json()
    shopee = api.post(f"/api/projetos/{slug}/contas",
                      json={"rede": "shopee", "arroba": "@lojinha"}).json()
    parada = api.post(f"/api/projetos/{slug}/contas",
                      json={"rede": "kwai", "arroba": "@caiu", "saude": "parada"}).json()
    criada = api.post(f"/api/projetos/{slug}/campanhas", json={
        "oferta_id": oferta["id"], "formato": formato, "provedores": PROVEDORES,
        "contas": [tiktok["id"], shopee["id"], parada["id"]], "hashtags": ["achados", "#casa"],
        "legenda": "O mop que mudou a faxina", **campanha,
    })  # fmt: skip
    assert criada.status_code == 201, criada.text
    return {"slug": slug, "oferta": oferta, "campanha": criada.json()}


# ---------------------------------------------------------------- formatos


def test_formatos_descobrem_a_receita_sozinhos(api: TestClient, monkeypatch):
    monkeypatch.delitem(recipes._RECIPES, "achadinhos", raising=False)  # finge que ainda não há
    todos = api.get("/api/formatos").json()
    assert any(c["familia"] == "blocos" for c in todos)  # F6: formatos de blocos vêm depois
    cartoes = {c["id"]: c for c in todos if c["familia"] == "motor"}
    assert len(cartoes) == 10 and [c["ordem"] for c in cartoes.values()] == list(range(1, 11))
    assert cartoes["especialista"]["situacao"] == "pronto"  # `modelar` já existe no motor
    assert cartoes["especialista"]["receita"] == "modelar"
    assert cartoes["especialista"]["precisa_de_fonte"] is True
    assert cartoes["produto_narrado"]["situacao"] == "pronto"  # a de mentira, registrada
    assert cartoes["roupa_dobrada"]["receita"] == "produto_narrado"  # usa a mesma receita
    carrossel = cartoes["carrossel"]
    assert carrossel["situacao"] == "em_construcao" and carrossel["receita_registrada"] is False
    assert "P2" in carrossel["bloqueio"]
    assert carrossel["custo"]["marca"] == "calculado" and carrossel["custo"]["simbolo"] == "🧮"
    assert cartoes["mascote"]["custo"]["simbolo"] == "💭"
    assert cartoes["achadinhos"]["situacao"] == "em_construcao"

    # Quando a receita nova é registrada, o cartão vira "pronto" sem mexer em nada.
    monkeypatch.setitem(recipes._RECIPES, "achadinhos",
                        dataclasses.replace(RECEITA_LOJA, id="achadinhos"))
    assert api.get("/api/formatos/achadinhos").json()["situacao"] == "pronto"
    assert api.get("/api/formatos/nada").status_code == 404


def test_receita_extra_quebrada_nao_derruba_a_lista(monkeypatch, tmp_path):
    """Módulo fabrica/receitas_*.py com erro: o cartão fica em construção e o erro anotado."""
    import fabrica

    pasta = tmp_path / "extra"
    pasta.mkdir()
    (pasta / "receitas_quebrada.py").write_text("raise RuntimeError('meio feita')\n")
    monkeypatch.setattr(fabrica, "__path__", [*fabrica.__path__, str(pasta)])
    monkeypatch.setattr(formatos, "_falhas_ao_carregar", {})
    falhas = _CARREGAR_REAL(de_novo=True)
    assert "meio feita" in falhas["fabrica.receitas_quebrada"]
    assert len(formatos.cartoes(incluir_blocos=False)) == 10


# ---------------------------------------------------------------- qualidade


def test_qualidade_padrao_do_projeto_campanha_lote_e_trabalho(api: TestClient, fila):
    base = _montar(api)
    slug, campanha = base["slug"], base["campanha"]
    assert campanha["qualidade"] is None and campanha["qualidade_efetiva"] == "padrao"
    campos = {c["nome"]: c for c in api.get(f"/api/projetos/{slug}/padroes").json()["campos"]}
    assert campos["qualidade"]["opcoes"] == ["rascunho", "padrao", "maximo"]

    salvo = api.put(f"/api/projetos/{slug}/padroes", json={"valores": {"qualidade": "maximo"}})
    assert salvo.status_code == 200, salvo.text
    ruim = api.put(f"/api/projetos/{slug}/padroes", json={"valores": {"qualidade": "ultra"}})
    assert ruim.status_code == 400

    lote = api.post(f"/api/campanhas/{campanha['id']}/lotes", json={"quantidade": 1}).json()
    assert lote["qualidade"] == "maximo"  # padrão do projeto
    api.patch(f"/api/campanhas/{campanha['id']}", json={"qualidade": "rascunho"})
    lote = api.post(f"/api/campanhas/{campanha['id']}/lotes", json={"quantidade": 1}).json()
    assert lote["qualidade"] == "rascunho"  # a campanha passa na frente do projeto
    lote = api.post(f"/api/campanhas/{campanha['id']}/lotes",
                    json={"quantidade": 1, "qualidade": "padrao", "confirmar": True,
                          "teto_usd": 1}).json()
    assert lote["qualidade"] == "padrao"  # o lote passa na frente da campanha
    with session_scope() as s:
        assert s.get(Job, lote["itens"][0]["job_id"]).params["qualidade"] == "padrao"

    ruim = api.post(f"/api/campanhas/{campanha['id']}/lotes", json={"qualidade": "ultra"})
    assert ruim.status_code == 400 and "qualidade" in ruim.json()["detail"]
    ruim = api.post("/api/trabalhos", json={"projeto": slug, "receita": "criar", "iniciar": False,
                                            "params": {"tema": "x", "qualidade": "ultra"}})
    assert ruim.status_code == 400 and "qualidade" in ruim.json()["detail"]
    assert [q["id"] for q in api.get("/api/qualidades").json()] == ["rascunho", "padrao", "maximo"]


# ---------------------------------------------------------------- campanha e lote


def test_campanha_confere_projeto_e_formato(api: TestClient):
    base = _montar(api)
    outro = api.post("/api/projetos", json={"nome": "Outro"}).json()["slug"]
    conta_outra = api.post(f"/api/projetos/{outro}/contas",
                           json={"rede": "tiktok", "arroba": "@outra"}).json()
    url = f"/api/projetos/{base['slug']}/campanhas"
    for corpo, trecho in [
        ({"oferta_id": base["oferta"]["id"], "formato": "novela"}, "formato 'novela'"),
        ({"oferta_id": "ofr_nada", "formato": "achadinhos"}, "não existe"),
        ({"oferta_id": base["oferta"]["id"], "formato": "achadinhos",
          "contas": [conta_outra["id"]]}, "outro projeto"),
        ({"oferta_id": base["oferta"]["id"], "formato": "achadinhos",
          "params": {"oferta": {}}}, "fábrica preenche"),
    ]:  # fmt: skip
        resposta = api.post(url, json=corpo)
        assert resposta.status_code == 400 and trecho in resposta.json()["detail"], corpo
    campanha = base["campanha"]
    assert campanha["formato_situacao"] == "pronto" and campanha["receita"] == "produto_narrado"
    assert [c["arroba"] for c in campanha["contas_detalhe"]] == ["@casa", "@lojinha", "@caiu"]
    assert campanha["hashtags"] == ["#achados", "#casa"]
    assert [c["id"] for c in api.get(url).json()] == [campanha["id"]]


def test_lote_rascunho_confirma_e_cria_um_trabalho_por_video(api: TestClient, fila):
    base = _montar(api)
    campanha = base["campanha"]
    criado = api.post(f"/api/campanhas/{campanha['id']}/lotes",
                      json={"quantidade": 3, "teto_por_video_usd": None})
    assert criado.status_code == 201, criado.text
    lote = criado.json()
    assert lote["estado"] == "rascunho" and lote["situacao"] == "rascunho"
    assert [i["job_id"] for i in lote["itens"]] == [None, None, None]
    assert lote["estimativa"]["min_brl"] == 0.03 and lote["estimativa"]["max_brl"] == 1.05
    assert "🧮" in lote["estimativa"]["texto"]
    assert fila == []  # nada roda antes de confirmar

    sem_teto = api.post(f"/api/lotes/{lote['id']}/confirmar")
    assert sem_teto.status_code == 400
    assert "sugestão pela estimativa é US$ 0.19" in sem_teto.json()["detail"]
    assert lote["estimativa"]["teto_sugerido_usd"] == 0.19  # R$ 1,05 ÷ 5,70, para cima
    assert api.post(f"/api/lotes/{lote['id']}/confirmar", json={"teto_usd": 0}).status_code == 400
    confirmado = api.post(f"/api/lotes/{lote['id']}/confirmar", json={"teto_usd": 0.19})
    assert confirmado.status_code == 200, confirmado.text
    lote = confirmado.json()
    jobs = [i["job_id"] for i in lote["itens"]]
    assert all(jobs) and fila == jobs and lote["estado"] == "confirmado"
    assert lote["contagem"]["na_fila"] == 3 and lote["situacao"] == "rodando"
    with session_scope() as s:
        job = s.get(Job, jobs[1])
        assert job.recipe == "produto_narrado"
        assert job.params["oferta"]["nome"] == "Mop" and job.params["lote_item"] == 2
        assert job.params["campanha_id"] == campanha["id"]
        assert job.params["lote_producao"] == lote["id"]
        assert job.padroes["criado_por"] == "painel"  # mesmo caminho de POST /api/trabalhos
    assert api.post(f"/api/lotes/{lote['id']}/confirmar", json={"teto_usd": 1}).status_code == 409
    assert api.post(f"/api/lotes/{lote['id']}/cancelar").status_code == 409

    for job_id in jobs[:2]:
        assert engine.run_job(job_id) == "concluido"
    lote = api.get(f"/api/lotes/{lote['id']}").json()
    assert lote["contagem"]["pronto"] == 2 and lote["contagem"]["na_fila"] == 1
    assert lote["itens"][0]["video"].startswith("/api/artefatos/")
    assert lote["itens"][0]["evidencia"] == "montagem" and lote["custo_usd"] == 0.0
    engine.run_job(jobs[2])
    assert api.get(f"/api/lotes/{lote['id']}").json()["situacao"] == "concluido"
    listas = (api.get(f"/api/campanhas/{campanha['id']}/lotes").json(),
              api.get(f"/api/projetos/{base['slug']}/lotes").json())
    for lista in listas:
        assert [x["id"] for x in lista] == [lote["id"]] and "itens" not in lista[0]


def test_lote_que_falha_num_item_nao_cria_nenhum_trabalho(api: TestClient, fila):
    base = _montar(api)
    lote = api.post(f"/api/campanhas/{base['campanha']['id']}/lotes", json={
        "itens": [{"params": {"evidencia": "montagem"}}, {"params": {"ficha": "art_x"}}],
    }).json()  # fmt: skip
    assert lote["quantidade"] == 2
    recusado = api.post(f"/api/lotes/{lote['id']}/confirmar", json={"teto_usd": 1})
    assert recusado.status_code == 400 and "vídeo 2 do lote" in recusado.json()["detail"]
    with session_scope() as s:
        assert s.query(Job).count() == 0
    lote = api.get(f"/api/lotes/{lote['id']}").json()
    assert lote["estado"] == "rascunho" and fila == []
    assert api.post(f"/api/lotes/{lote['id']}/cancelar").json()["estado"] == "cancelado"


def test_lote_recusa_formato_em_construcao_e_falta_de_fonte(api: TestClient):
    base = _montar(api, formato="carrossel")
    resposta = api.post(f"/api/campanhas/{base['campanha']['id']}/lotes", json={"quantidade": 2})
    assert resposta.status_code == 409 and "em construção" in resposta.json()["detail"]

    especialista = api.post(f"/api/projetos/{base['slug']}/campanhas", json={
        "oferta_id": base["oferta"]["id"], "formato": "especialista"}).json()
    resposta = api.post(f"/api/campanhas/{especialista['id']}/lotes", json={"quantidade": 2})
    assert resposta.status_code == 400 and "fonte_id" in resposta.json()["detail"]
    for corpo in ({"quantidade": 0}, {"quantidade": 51}, {"quantidade": "dez"}, {"x": 1}):
        resposta = api.post(f"/api/campanhas/{especialista['id']}/lotes", json=corpo)
        assert resposta.status_code == 400, corpo
    api.patch(f"/api/campanhas/{base['campanha']['id']}", json={"estado": "arquivada"})
    assert api.post(f"/api/campanhas/{base['campanha']['id']}/lotes").status_code == 409


def test_lote_repassa_teto_por_video(api: TestClient, fila, monkeypatch):
    from fabrica.config import get_settings

    monkeypatch.setenv("FABRICA_SPEND_CAP_USD", "2")
    get_settings.cache_clear()
    base = _montar(api)
    lote = api.post(f"/api/campanhas/{base['campanha']['id']}/lotes",
                    json={"quantidade": 1, "teto_por_video_usd": 0.5, "confirmar": True,
                          "teto_usd": 1}).json()
    with session_scope() as s:
        job = s.get(Job, lote["itens"][0]["job_id"])
        assert job.padroes["tetos"]["por_video_usd"] == 0.5
    alto = api.post(f"/api/campanhas/{base['campanha']['id']}/lotes",
                    json={"quantidade": 1, "teto_por_video_usd": 9, "confirmar": True,
                          "teto_usd": 1})
    assert alto.status_code == 400 and "teto" in alto.json()["detail"]


def test_lote_preenche_os_campos_da_receita_com_a_oferta(api: TestClient, fila, monkeypatch):
    """Receita de loja que pede produto, preço, benefícios e chamada no formulário: o lote
    preenche com a oferta; o que o item mandar vale mais."""
    com_campos = dataclasses.replace(RECEITA_LOJA, campos=tuple(
        recipes.Campo(n, n) for n in ("produto", "preco", "beneficios", "chamada_final")))
    monkeypatch.setitem(recipes._RECIPES, "produto_narrado", com_campos)
    base = _montar(api)
    api.patch(f"/api/ofertas/{base['oferta']['id']}",
              json={"preco_brl": 29.9, "pode_dizer": ["leve", "seca rápido"]})
    lote = api.post(f"/api/campanhas/{base['campanha']['id']}/lotes", json={
        "itens": [{}, {"params": {"produto": "Mop Turbo"}}], "confirmar": True,
        "teto_usd": 1}).json()
    with session_scope() as s:
        primeiro = s.get(Job, lote["itens"][0]["job_id"]).params
        segundo = s.get(Job, lote["itens"][1]["job_id"]).params
    assert primeiro["produto"] == "Mop" and primeiro["preco"] == "R$ 29,90"
    assert primeiro["beneficios"] == "leve\nseca rápido"
    assert primeiro["chamada_final"] == "Toca no carrinho"
    assert segundo["produto"] == "Mop Turbo"


# ---------------------------------------------------------------- pasta pronta


def test_pasta_pronta_um_texto_por_rede_e_sem_simulado(api: TestClient, fila):
    base = _montar(api)
    lote = api.post(f"/api/campanhas/{base['campanha']['id']}/lotes", json={
        "itens": [{"params": {"evidencia": "montagem"}}, {"params": {"evidencia": "generativo"}},
                  {"params": {"evidencia": "simulado"}}, {}],
        "confirmar": True, "teto_usd": 1,
    }).json()  # fmt: skip
    jobs = [i["job_id"] for i in lote["itens"]]
    for job_id in jobs[:3]:  # o 4º fica na fila
        assert engine.run_job(job_id) == "concluido"
    assert api.post(f"/api/lotes/{lote['id']}/pasta").status_code == 200
    resultado = api.post(f"/api/lotes/{lote['id']}/pasta").json()  # refazer não duplica
    pasta = Path(resultado["pasta"])
    assert pasta.parts[-3:] == ("publicar", base["slug"], lote["id"])[-3:]
    assert [v["ordem"] for v in resultado["videos"]] == [1, 2]
    motivos = {p["ordem"]: p["motivo"] for p in resultado["pulados"]}
    assert "simulado" in motivos[3] and "não está pronto" in motivos[4]
    assert resultado["videos"][0]["redes"] == ["tiktok", "shopee"]  # conta parada fica fora
    arquivos = sorted(p.name for p in pasta.iterdir())
    assert arquivos == sorted([f"001_{jobs[0]}.mp4", "001_tiktok.txt", "001_shopee.txt",
                               f"002_{jobs[1]}.mp4", "002_tiktok.txt", "002_shopee.txt",
                               "agenda.csv", "LEIA-ME.txt"])  # fmt: skip
    tiktok = (pasta / "001_tiktok.txt").read_text(encoding="utf-8")
    assert "O mop que mudou a faxina" in tiktok and "Toca no carrinho" in tiktok
    assert "https://exemplo.com/mop-tt" in tiktok and "#achados #casa #publi" in tiktok
    assert "feito com IA" not in tiktok  # só montagem, sem IA: sem selo
    shopee = (pasta / "001_shopee.txt").read_text(encoding="utf-8")
    assert "https://exemplo.com/mop" in shopee and "música sem direito autoral" in shopee
    gerado = (pasta / "002_tiktok.txt").read_text(encoding="utf-8")
    assert "Conteúdo feito com IA." in gerado and "ligue no app" in gerado
    with (pasta / "agenda.csv").open(encoding="utf-8") as handle:
        linhas = list(csv.reader(handle))
    assert linhas[0] == ["arquivo", "rede", "conta", "limite_dia", "legenda_arquivo", "selo_ia"]
    assert len(linhas) == 5 and {row[2] for row in linhas[1:]} == {"@casa", "@lojinha"}
    selos = {row[0]: row[5] for row in linhas[1:]}
    assert selos[f"001_{jobs[0]}.mp4"] == "não" and selos[f"002_{jobs[1]}.mp4"] == "sim"
    assert api.get(f"/api/lotes/{lote['id']}").json()["pasta"]["pasta"] == str(pasta)

    com_teste = api.post(f"/api/lotes/{lote['id']}/pasta", json={"incluir_simulados": True})
    nomes = {p.name for p in Path(com_teste.json()["pasta"]).iterdir()}
    assert f"SIMULADO_003_{jobs[2]}.mp4" in nomes
    aviso = (pasta / "SIMULADO_003_tiktok.txt").read_text(encoding="utf-8")
    assert aviso.startswith("SIMULADO — NÃO POSTAR")


def test_pasta_so_de_lote_confirmado(api: TestClient):
    base = _montar(api)
    lote = api.post(f"/api/campanhas/{base['campanha']['id']}/lotes", json={}).json()
    assert api.post(f"/api/lotes/{lote['id']}/pasta").status_code == 409
    assert api.post("/api/lotes/lpr_nada/pasta").status_code == 404


# ---------------------------------------------------------------- rodada 4


def test_simulado_incluido_na_pasta_nunca_entra_na_agenda(api: TestClient, fila):
    """Achado E8: com "incluir simulados", o vídeo de teste vai para a pasta marcado, mas
    nunca para a agenda de postagem."""
    base = _montar(api)
    lote = api.post(f"/api/campanhas/{base['campanha']['id']}/lotes", json={
        "itens": [{"params": {"evidencia": "montagem"}}, {"params": {"evidencia": "simulado"}}],
        "confirmar": True, "teto_usd": 1}).json()  # fmt: skip
    jobs = [i["job_id"] for i in lote["itens"]]
    for job_id in jobs:
        assert engine.run_job(job_id) == "concluido"
    resultado = api.post(f"/api/lotes/{lote['id']}/pasta", json={"incluir_simulados": True})
    pasta = Path(resultado.json()["pasta"])
    assert (pasta / f"SIMULADO_002_{jobs[1]}.mp4").is_file()
    with (pasta / "agenda.csv").open(encoding="utf-8") as handle:
        linhas = list(csv.reader(handle))[1:]
    assert linhas and all(not row[0].startswith("SIMULADO") for row in linhas)
    assert {row[0] for row in linhas} == {f"001_{jobs[0]}.mp4"}


def test_teto_por_video_do_lote_zero_ou_negativo_e_recusado(api: TestClient):
    """Achado P4 (parte do lote): 0 nunca vira "sem teto"."""
    base = _montar(api)
    url = f"/api/campanhas/{base['campanha']['id']}/lotes"
    for valor in (0, -1, 0.0):
        resposta = api.post(url, json={"quantidade": 1, "teto_por_video_usd": valor})
        assert resposta.status_code == 400, valor
        assert "maior que zero" in resposta.json()["detail"]
    assert api.post(url, json={"quantidade": 1, "teto_por_video_usd": None}).status_code == 201


def _parar_pelo_dia(job_id: str, libera_em: str) -> None:
    with session_scope() as s:
        job = s.get(Job, job_id)
        job.status = "parado"
        job.parada = {"tipo": "dia_projeto", "motivo": "teto do dia", "libera_em": libera_em}


def test_parado_pelo_teto_do_dia_volta_sozinho_quando_o_dia_vira(api: TestClient, fila):
    """B7: o dia virou (fuso de Brasília) → volta para a fila. Dia que não virou, lote pausado
    pelo dono e pausa do dono ficam como estão."""
    from fabrica import campanhas

    base = _montar(api)
    url = f"/api/campanhas/{base['campanha']['id']}/lotes"
    lote = api.post(url, json={"quantidade": 3, "confirmar": True, "teto_usd": 1}).json()
    pausado = api.post(url, json={"quantidade": 1, "confirmar": True, "teto_usd": 1}).json()
    virou, nao_virou, de_pausa = (i["job_id"] for i in lote["itens"])
    no_pausado = pausado["itens"][0]["job_id"]
    _parar_pelo_dia(virou, "2020-01-01T03:00:00+00:00")
    _parar_pelo_dia(nao_virou, "2999-01-01T03:00:00+00:00")
    _parar_pelo_dia(no_pausado, "2020-01-01T03:00:00+00:00")
    api.post(f"/api/lotes/{pausado['id']}/pausar")
    with session_scope() as s:
        job = s.get(Job, de_pausa)
        job.status = "parado"
        job.parada = {"tipo": "pausa", "motivo": "pausa do dono", "libera_em": None}
    with session_scope() as s:
        soltos = campanhas.retomar_parados_pelo_dia(s)
    assert soltos == [virou]
    with session_scope() as s:
        assert s.get(Job, virou).status == "pendente" and s.get(Job, virou).parada is None
        for job_id in (nao_virou, de_pausa, no_pausado):
            assert s.get(Job, job_id).status == "parado", job_id


def test_retomada_automatica_so_liga_com_o_servidor(monkeypatch):
    """B7: nunca liga dentro do pytest; com o servidor no ar, liga por padrão e a variável
    de ambiente desliga."""
    from fabrica import campanhas

    assert campanhas.retomada_ligada() is False  # dentro do pytest
    assert "desligada" in campanhas.ligar_retomada(lambda j: None)
    monkeypatch.delenv("PYTEST_CURRENT_TEST", raising=False)
    monkeypatch.delenv("FABRICA_SERVIDOR", raising=False)
    assert campanhas.retomada_ligada() is False  # sem `fabrica servir`
    monkeypatch.setenv("FABRICA_SERVIDOR", "1")
    assert campanhas.retomada_ligada() is True
    monkeypatch.setenv(campanhas.VARIAVEL_RETOMADA, "0")
    assert campanhas.retomada_ligada() is False


def test_uma_volta_da_retomada_poe_na_fila(api: TestClient, fila):
    from fabrica import campanhas

    base = _montar(api)
    lote = api.post(f"/api/campanhas/{base['campanha']['id']}/lotes",
                    json={"quantidade": 1, "confirmar": True, "teto_usd": 1}).json()
    job_id = lote["itens"][0]["job_id"]
    _parar_pelo_dia(job_id, "2020-01-01T03:00:00+00:00")
    enfileirados: list[str] = []
    assert campanhas._uma_volta(enfileirados.append) == [job_id] and enfileirados == [job_id]
    assert engine.run_job(job_id) == "concluido"
