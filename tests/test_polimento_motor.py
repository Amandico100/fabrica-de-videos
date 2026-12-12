"""Polimento antes da demonstração: textos do motor sem endereço cru nem palavra técnica, e a
chamada final legível em cima de produto colorido."""

from fabrica.integracoes import servico
from fabrica.inteligencia import sinais
from fabrica.media import estilos_loja
from fabrica.media import montagem_produto as mp


def test_motivo_do_mercado_nao_mostra_endereco_cru():
    assert sinais.nome_do_grupo("https://www.tiktok.com/@casa.da.ana") == "@casa.da.ana"
    assert sinais.nome_do_grupo("https://www.tiktok.com/@loja/video/123?x=1") == "@loja"
    assert sinais.nome_do_grupo("https://www.youtube.com/channel/UC123/") == "UC123"
    assert sinais.nome_do_grupo("https://www.tiktok.com/") == "tiktok.com"
    assert sinais.nome_do_grupo("Casa da Ana") == "Casa da Ana"
    assert sinais.nome_do_grupo("") == ""


def test_aviso_de_terceiros_fala_lingua_de_gente():
    assert "referência" not in servico.TERCEIROS
    assert "terceiros" in servico.TERCEIROS and "não é publicado" in servico.TERCEIROS


def _claridade(cor_ass: str) -> float:
    """&HAABBGGRR -> claridade de 0 (preto) a 1 (branco)."""
    bruto = cor_ass.strip().upper().removeprefix("&H").rjust(8, "0")
    b, g, r = (int(bruto[i:i + 2], 16) for i in (2, 4, 6))
    return (0.2126 * r + 0.7152 * g + 0.0722 * b) / 255


def test_chamada_sem_caixa_tem_contorno_escuro():
    blocos, _ = mp.blocos_pela_leitura(["a", "b", "Toca no carrinho"],
                                       mp.papeis_dos_blocos(3, "produto_narrado"))  # fmt: skip
    vistos = 0
    for estilo in estilos_loja.ESTILOS.values():
        if estilo.caixa:
            continue
        ass = mp.ass_por_cima(blocos, largura=1080, altura=1920, estilo=estilo)
        campos = next(x for x in ass.splitlines() if x.startswith("Style: Chamada,")).split(",")
        assert _claridade(campos[5]) < 0.2, (estilo.id, campos[5])  # contorno escuro
        assert _claridade(campos[3]) > 0.4, (estilo.id, campos[3])  # letra clara
        vistos += 1
    assert vistos >= 3
