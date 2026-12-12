"""Plano de vídeo por blocos (fatia F1): registro de tipos, validação, normalização e duração.

Nada aqui roda ffmpeg nem rede: só confere o plano.
"""

from __future__ import annotations

import json

import pytest

from fabrica import blocos
from fabrica.blocos import plano as pl


def _plano(*blocos_, **global_) -> dict:
    return {"formato": "teste", "global": global_, "blocos": list(blocos_)}


CARTELA = {"tipo": "cartela_de_texto", "duracao_s": 2, "texto": {"tela": "Olha isso"}}
CLOSE = {"tipo": "close_do_produto", "duracao_s": 3, "fonte": {"material": "art_x"}}


def test_lista_fechada_com_construidos_e_pendentes():
    ids = [t.id for t in blocos.tipos()]
    assert ids == list(blocos.TIPOS_PREVISTOS)
    assert set(blocos.construidos()) == {"cartela_de_texto", "close_do_produto", "b_roll",
                                         "tela_de_aplicativo", "antes_e_depois",
                                         "fala_para_camera", "produto_na_mao"}
    pendentes = {t.id for t in blocos.tipos() if not t.construido}
    assert pendentes == {"cena_gerada"}
    assert all(t["nome"] for t in blocos.lista_publica())
    with pytest.raises(ValueError, match="não existe"):
        blocos.obter("musical")
    with pytest.raises(ValueError, match="lista fechada"):
        blocos.registrar(blocos.TipoDeBloco("musical", "x", "y"))


def test_normaliza_preenche_padroes_e_soma_duracao():
    plano = pl.normalizar(_plano(CARTELA, {**CLOSE, "id": "prod", "duracao_s": "2,5"}))
    assert plano["formato"] == "teste"
    assert plano["global"] == {"estilo": "classico", "trilha": "", "chamada": "",
                               "qualidade": "padrao", "largura": 1080, "altura": 1920,
                               "fps": 30, "legendas": False}  # fmt: skip
    b1, b2 = plano["blocos"]
    assert b1["id"] == "b1" and b2["id"] == "prod"
    assert b1["movel"] is True and b1["estilo"] == {"transicao": "corte"}
    assert b1["texto"] == {"fala": "", "tela": "Olha isso"}
    assert b2["duracao_s"] == 2.5 and b2["fonte"] == {"material": "art_x"}
    assert pl.duracao_total(plano) == 4.5
    assert pl.inicios(plano) == [0.0, 2.0]
    assert pl.tipos_usados(plano) == ["cartela_de_texto", "close_do_produto"]


def test_aceita_texto_json_e_rascunho_em_resolucao_menor():
    plano = pl.normalizar(json.dumps(_plano(CARTELA, qualidade="rascunho")))
    assert (plano["global"]["largura"], plano["global"]["altura"]) == (540, 960)
    with pytest.raises(pl.PlanoInvalido, match="não é um JSON válido"):
        pl.normalizar("{blocos: [")
    with pytest.raises(pl.PlanoInvalido, match="vazio"):
        pl.normalizar("  ")


def test_plano_completo_com_sobreposicao_estilo_e_variar():
    bloco = {
        "id": "abre", "tipo": "b_roll", "duracao_s": 4, "movel": False,
        "fonte": {"trecho": [1, 5]},
        "elementos": {"produto": "of_1", "luz": "quente"},
        "texto": {"tela": "Antes de comprar"},
        "estilo": {"legenda": "Impacto", "transicao": "fusao", "camera": "aproximar",
                   "entrada": "deslize", "fundo": "#112233,#445566"},
        "sobreposicoes": [{"imagem": "art_selo", "de_s": 0.5, "ate_s": 3, "posicao": "topo",
                           "largura": 0.4}],
        "variar": ["texto", "camera"],
    }  # fmt: skip
    b = pl.normalizar(_plano(bloco))["blocos"][0]
    assert b["movel"] is False
    assert b["fonte"] == {"trecho": [1.0, 5.0]}
    assert b["elementos"] == {"produto": "of_1", "luz": "quente"}
    assert b["estilo"] == {"legenda": "impacto", "transicao": "fusao", "camera": "aproximar",
                           "entrada": "deslize", "fundo": "#112233,#445566"}
    assert b["sobreposicoes"] == [{"imagem": "art_selo", "de_s": 0.5, "ate_s": 3.0,
                                   "posicao": "topo", "largura": 0.4}]
    assert b["variar"] == ["texto", "camera"]


@pytest.mark.parametrize(
    ("bloco", "trecho_do_erro"),
    [
        ({"tipo": "cartela_de_texto", "duracao_s": 2}, "texto de tela"),
        ({"tipo": "musical", "duracao_s": 2}, "o tipo 'musical' não existe"),
        ({"duracao_s": 2}, "falta o tipo"),
        ({**CARTELA, "duracao_s": 0.1}, "de 0.5 a 60 s"),
        ({**CARTELA, "duracao_s": "muito"}, "falta 'duracao_s'"),
        ({**CARTELA, "cor": "azul"}, "campo(s) que não existem: cor"),
        ({**CARTELA, "id": "Abre Já"}, "letras minúsculas"),
        ({**CARTELA, "estilo": {"transicao": "explosao"}}, "'explosao' não existe"),
        ({**CARTELA, "estilo": {"legenda": "gotico"}}, "estilo de texto 'gotico'"),
        ({**CARTELA, "estilo": {"fundo": "azul"}}, "fundo 'azul' inválido"),
        ({**CLOSE, "fonte": {"trecho": [5, 2]}}, "menor que o fim"),
        ({**CLOSE, "fonte": {"tomadas": [1], "material": "art_x"}}, "não os dois"),
        ({**CLOSE, "fonte": {"tomadas": ["a"]}}, "lista de números de tomada"),
        ({"tipo": "close_do_produto", "duracao_s": 2}, "falta o material real"),
        ({"tipo": "antes_e_depois", "duracao_s": 2, "fonte": {"material": "art_a"}},
         "exatamente 2 arquivos"),
        ({"tipo": "tela_de_aplicativo", "duracao_s": 2}, "falta a gravação de tela"),
        ({**CLOSE, "sobreposicoes": [{"imagem": "art_i", "de_s": 1, "ate_s": 5}]},
         "o bloco dura 3 s"),
        ({**CLOSE, "sobreposicoes": [{"de_s": 0, "ate_s": 1}]}, "falta 'imagem'"),
        ({**CLOSE, "sobreposicoes": [{"imagem": "art_i", "de_s": 2, "ate_s": 1}]},
         "terminar depois de começar"),
        ({**CLOSE, "sobreposicoes": [{"imagem": "art_i", "posicao": "lua"}]}, "'lua' não existe"),
        ({**CLOSE, "variar": ["humor"]}, "não sei variar humor"),
        ({**CLOSE, "movel": "sim"}, "'movel' é true ou false"),
    ],
)  # fmt: skip
def test_erros_claros_em_portugues(bloco, trecho_do_erro):
    with pytest.raises(pl.PlanoInvalido) as erro:
        pl.normalizar(_plano(bloco))
    assert trecho_do_erro in str(erro.value)
    assert str(erro.value).startswith("O plano do vídeo tem")


def test_junta_todos_os_erros_de_uma_vez():
    with pytest.raises(pl.PlanoInvalido) as erro:
        pl.normalizar({"blocos": [{"tipo": "cartela_de_texto", "duracao_s": 2},
                                  {"id": "b1", "tipo": "b_roll", "duracao_s": 99}],
                       "global": {"estilo": "x", "largura": 1081}, "extra": 1})  # fmt: skip
    erros = erro.value.erros
    assert len(erros) >= 5
    texto = "\n".join(erros)
    for trecho in ("campo(s) que não existem: extra", "estilo 'x' não existe",
                   "número par", "dura 99 s", "texto de tela"):
        assert trecho in texto


def test_ids_repetidos_e_limites_do_plano():
    with pytest.raises(pl.PlanoInvalido, match="se repete"):
        pl.normalizar(_plano({**CARTELA, "id": "a"}, {**CARTELA, "id": "a"}))
    with pytest.raises(pl.PlanoInvalido, match="pelo menos um bloco"):
        pl.normalizar({"blocos": []})
    with pytest.raises(pl.PlanoInvalido, match="o máximo é 40"):
        pl.normalizar(_plano(*([CARTELA] * 41)))
    with pytest.raises(pl.PlanoInvalido, match="o máximo é 180 s"):
        pl.normalizar(_plano(*([{**CARTELA, "duracao_s": 60}] * 4)))


def test_tipo_ainda_nao_construido_recusa_dizendo_os_que_funcionam():
    fala = {"id": "fala", "tipo": "cena_gerada", "duracao_s": 3, "fonte": {"roteiro": "Oi"}}
    with pytest.raises(pl.PlanoInvalido) as erro:
        pl.normalizar(_plano(CARTELA, fala))
    texto = str(erro.value)
    assert "bloco 2 ('fala') é 'cena_gerada'" in texto
    assert "ainda não foi construído" in texto
    for pronto in blocos.construidos():
        assert pronto in texto
    # Só a forma: o rascunho com tipo pendente passa (para planejar antes de existir).
    rascunho = pl.normalizar(_plano(CARTELA, fala), exigir_construidos=False)
    assert rascunho["blocos"][1]["tipo"] == "cena_gerada"
