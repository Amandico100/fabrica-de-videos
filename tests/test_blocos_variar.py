"""Variação por eixos (fatia F6): reprodutível, sem repetir, mesma cara e eixos conferidos.
Nada aqui roda ffmpeg nem rede."""

from __future__ import annotations

import json

import pytest

from fabrica.blocos import modelos
from fabrica.blocos import plano as pl
from fabrica.blocos import variar as var


def _plano(**eixos) -> dict:
    return {
        "formato": "teste",
        "blocos": [
            {"id": "gancho", "tipo": "cartela_de_texto", "duracao_s": 2, "movel": False,
             "texto": {"tela": "Olha isso"}, "variar": ["texto", "legenda"]},
            {"id": "a", "tipo": "close_do_produto", "duracao_s": 3,
             "fonte": {"material": "art_a"}, "texto": {"tela": "Um"},
             "sobreposicoes": [{"imagem": "art_s", "de_s": 1, "ate_s": 2}]},
            {"id": "b", "tipo": "b_roll", "duracao_s": 2, "fonte": {"material": "art_b"}},
            {"id": "c", "tipo": "antes_e_depois", "duracao_s": 3,
             "fonte": {"material": ["art_x", "art_y"]}},
            {"id": "fim", "tipo": "cartela_de_texto", "duracao_s": 2, "movel": False,
             "texto": {"tela": "Link na bio"}},
        ],
        "eixos": eixos,
    }  # fmt: skip


def _sem_variacao(p: dict) -> str:
    return json.dumps({k: v for k, v in p.items() if k != "variacao"}, sort_keys=True)


TODOS = {"textos": {"gancho": ["Para tudo", "Ninguém fala disso"]},
         "legenda": ["impacto", "neon", "achado"], "transicao": ["corte", "fusao"],
         "camera": ["aproximar", "afastar"], "fundo": ["#111111", "#222222,#333333"],
         "comparacao": ["cortina", "lado_a_lado"], "ordem": True,
         "duracao": {"a": [2, 4]}, "opcionais": ["c"]}  # fmt: skip


def test_mesma_semente_mesmo_resultado_e_semente_diferente_muda():
    um = var.variar(_plano(**TODOS), 6, 42)
    dois = var.variar(_plano(**TODOS), 6, 42)
    assert um == dois
    outro = var.variar(_plano(**TODOS), 6, 43)
    assert [_sem_variacao(p) for p in outro] != [_sem_variacao(p) for p in um]
    for i, p in enumerate(um, start=1):
        assert p["variacao"]["semente"] == 42 and p["variacao"]["indice"] == i
        assert p["variacao"]["resumo"] and p["variacao"]["escolhas"]
        pl.normalizar(p, exigir_construidos=False)  # cada versão é um plano válido


def test_todas_diferentes_enquanto_houver_combinacoes():
    planos = var.variar(_plano(**TODOS), 20, 7)
    assert len({_sem_variacao(p) for p in planos}) == 20
    assert planos[0]["variacao"]["combinacoes"] == var.combinacoes(_plano(**TODOS))


def test_poucas_combinacoes_vizinhas_nunca_iguais():
    plano = _plano(transicao=["corte", "fusao"])
    assert var.combinacoes(plano) == 2
    planos = var.variar(plano, 7, 1)
    chaves = [_sem_variacao(p) for p in planos]
    assert len(set(chaves)) == 2
    assert all(a != b for a, b in zip(chaves, chaves[1:], strict=False))


def test_sem_eixos_sai_igual_e_avisa_pelo_numero_de_combinacoes():
    planos = var.variar(_plano(), 3, 1)
    assert len({_sem_variacao(p) for p in planos}) == 1
    assert planos[0]["variacao"]["combinacoes"] == 1 and planos[0]["variacao"]["resumo"] == []


def test_ordem_so_mexe_nos_moveis_e_opcional_pode_sair():
    planos = var.variar(_plano(ordem=True, opcionais=["c"]), 12, 3)
    ordens = set()
    saiu = False
    for p in planos:
        ids = [b["id"] for b in p["blocos"]]
        assert ids[0] == "gancho" and ids[-1] == "fim"  # fixos no lugar
        ordens.add(tuple(i for i in ids if i != "c"))
        saiu |= "c" not in ids
    assert len(ordens) > 1 and saiu


def test_estilo_gira_bloco_a_bloco_e_duracao_fica_na_faixa():
    planos = var.variar(_plano(**TODOS), 10, 5)
    for p in planos:
        blocos = {b["id"]: b for b in p["blocos"]}
        assert 2 <= blocos["a"]["duracao_s"] <= 4
        s = blocos["a"]["sobreposicoes"][0]
        assert s["ate_s"] <= blocos["a"]["duracao_s"] and s["de_s"] < s["ate_s"]
        legenda = p["variacao"]["escolhas"]["legenda"]
        assert set(legenda) == {"gancho"}  # só o bloco que pediu
        assert p["global"]["estilo"] in TODOS["legenda"]
        if "c" in blocos:
            assert blocos["c"]["estilo"]["comparacao"] in ("cortina", "lado_a_lado")
        fundos = p["variacao"]["escolhas"].get("fundo") or {}
        if len(fundos) == 2:  # duas cartelas sem material: cada uma com o seu fundo
            assert len(set(fundos.values())) == 2


def test_mesma_cara_so_o_texto_varia():
    base = pl.normalizar(_plano(**TODOS), exigir_construidos=False)
    planos = var.variar(_plano(**TODOS), 3, 9, mesma_cara=True)
    textos = {p["blocos"][0]["texto"]["tela"] for p in planos}
    assert len(textos) == 3
    for p in planos:
        assert [b["id"] for b in p["blocos"]] == [b["id"] for b in base["blocos"]]
        assert set(p["variacao"]["escolhas"]) == {"textos"} and p["variacao"]["mesma_cara"]
        assert all(b.get("estilo", {}) == o.get("estilo", {})
                   for b, o in zip(p["blocos"], _plano()["blocos"], strict=True))
    pelo_plano = var.variar(_plano(**TODOS, mesma_cara=True), 2, 9)
    assert set(pelo_plano[0]["variacao"]["escolhas"]) == {"textos"}


def test_eixos_errados_viram_erros_juntos():
    with pytest.raises(pl.PlanoInvalido) as exc:
        var.variar(_plano(legenda=["gotico"], textos={"nada": ["x"]}, duracao={"a": [5, 1]},
                          opcionais=["gancho", "a", "b", "c", "fim"], bobagem=1), 2, 1)
    texto = "\n".join(exc.value.erros)
    for trecho in ("gotico", "'nada' não existe", "duracao do bloco 'a'", "pelo menos um bloco",
                   "bobagem"):  # fmt: skip
        assert trecho in texto, trecho
    with pytest.raises(pl.PlanoInvalido, match="de 1 a"):
        var.variar(_plano(), 0, 1)
    with pytest.raises(pl.PlanoInvalido, match="'eixos' precisa ser um objeto"):
        pl.normalizar({**_plano(), "eixos": ["texto"]})


def test_variacao_de_um_formato_de_fabrica():
    formato = modelos.obter("tres_motivos")
    plano = modelos.montar_plano(formato, formato.exemplo())
    planos = var.variar(plano, 5, 11)
    assert len({_sem_variacao(p) for p in planos}) == 5
    for p in planos:
        normal = pl.normalizar(p)
        motivos = [b for b in normal["blocos"] if b["id"].startswith("motivo")]
        assert len({b["estilo"]["legenda"] for b in motivos}) == 3  # cada bloco com a sua cara
        assert normal["blocos"][0]["id"] == "titulo" and normal["blocos"][-1]["id"] == "chamada"
