"""Régua do juiz de imagem com produto na cena (UGC): rótulo é texto permitido e exigido."""

from __future__ import annotations

import fabrica.providers  # noqa: F401 (carrega os provedores antes, evita importação circular)
from fabrica import qualidade_imagem as qi


def test_sem_produto_a_regua_e_a_de_sempre():
    lista = qi.criterios(tem_personagem=True, tem_original=False)
    assert lista == [qi.CRITERIO_IDENTIDADE, *qi.REGUA]
    assert qi.CRITERIO_SEM_TEXTO in lista and "mãos e dedos" in qi.CRITERIO_MAOS


def test_com_produto_o_rotulo_e_permitido_e_o_produto_e_julgado():
    lista = qi.criterios(tem_personagem=True, tem_original=True, tem_produto=True)
    assert qi.CRITERIO_SEM_TEXTO not in lista
    assert qi.CRITERIO_SEM_TEXTO_COM_PRODUTO in lista
    assert qi.CRITERIO_PRODUTO in lista
    # Pose e boca do original continuam por último; identidade continua em primeiro (crítico).
    assert lista[0] == qi.CRITERIO_IDENTIDADE
    assert lista[-len(qi.CRITERIOS_QUADRO):] == list(qi.CRITERIOS_QUADRO)
    assert len(lista) == 1 + len(qi.REGUA) + 1 + len(qi.CRITERIOS_QUADRO)


def test_mao_borrada_igual_ao_original_nao_e_defeito():
    com = qi.criterios(tem_personagem=False, tem_original=True)
    sem = qi.criterios(tem_personagem=False, tem_original=False)
    assert qi.CRITERIO_MAOS_COM_ORIGINAL in com and qi.CRITERIO_MAOS not in com
    assert qi.CRITERIO_MAOS in sem
    assert "ORIGINAL" in qi.CRITERIO_MAOS_COM_ORIGINAL
