"""EchoTik (TikTok Shop) com as respostas REAIS de 12/12/2026 como base (recortes em
tests/dados/echotik_*.json, sem segredo). Sem internet: o httpx.get é trocado."""

from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path
from typing import Any

import httpx
import pytest

from fabrica.config import get_settings
from fabrica.inteligencia import fontes, sinais, varredura
from fabrica.inteligencia.rede import Barrado, PrecisaDeChave, Rede

DADOS = Path(__file__).parent / "dados"


def _gravado(nome: str) -> dict[str, Any]:
    return json.loads((DADOS / f"echotik_{nome}.json").read_text(encoding="utf-8"))


def _ctx() -> fontes.Contexto:
    return fontes.Contexto(rede=Rede(pausa_s=0))


@pytest.fixture
def com_chave(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("ECHOTIK_USUARIO", "usuario-de-teste")
    monkeypatch.setenv("ECHOTIK_SENHA", "senha-de-teste")


class ApiFalsa:
    """Responde cada caminho com a resposta gravada e anota os pedidos."""

    def __init__(self, respostas: dict[str, Any] | None = None) -> None:
        self.respostas = respostas or {
            "/product/list": _gravado("produtos_br"),
            "/video/ranklist": _gravado("videos_rank_br"),
            "/influencer/ranklist": _gravado("criadores_rank_br"),
            "/batch/cover/download": _gravado("capas"),
        }
        self.pedidos: list[dict[str, Any]] = []

    def __call__(self, url: str, **kw: Any) -> httpx.Response:
        self.pedidos.append({"url": url, **kw})
        caminho = url.removeprefix(fontes.ECHOTIK_API)
        resposta = self.respostas[caminho]
        if isinstance(resposta, httpx.Response):
            return resposta
        return httpx.Response(200, json=resposta, request=httpx.Request("GET", url))

    def caminhos(self) -> list[str]:
        return [p["url"].removeprefix(fontes.ECHOTIK_API) for p in self.pedidos]


# ---------------------------------------------------------------- leitores (formato real)


def test_produtos_reais_do_brasil() -> None:
    itens = fontes.ler_echotik(_gravado("produtos_br"), "BR")
    assert len(itens) == 3
    pasta = itens[0]
    assert pasta.titulo.startswith("TOYADENT PASTA DE DENTE")
    assert (pasta.vendas_estimadas, pasta.valor) == (102152, 1036022.13)
    assert pasta.moeda == "US$" and pasta.preco == 9.48  # a EchoTik dá preço e GMV em dólar
    assert pasta.extra["preco_local"] == 19.63 and pasta.extra["moeda_local"] == "R$"
    assert pasta.evidencia == fontes.ESTIMADO and "estimado pela EchoTik" in pasta.valor_rotulo
    # fotos do produto: as do servidor do TikTok (abrem direto), não as da EchoTik (403)
    assert pasta.miniatura_url.startswith("https://p16-oec-sg.ibyteimg.com/")
    assert len(pasta.extra["fotos"]) == 2 and all("ibyteimg" in f for f in pasta.extra["fotos"])
    assert all(fontes.ECHOTIK_HOST_CAPA in f for f in pasta.extra["fotos_echotik"])
    assert pasta.extra["videos"] == 2909 and pasta.extra["criadores"] == 864
    assert pasta.extra["tendencia_7d"] == "caindo" and pasta.extra["comissao"] == 0
    assert pasta.posicao == 1 and itens[2].posicao == 3
    assert itens[2].extra["comissao"] == 0.1


def test_videos_que_mais_venderam_no_ranking() -> None:
    itens = fontes.ler_echotik_videos(_gravado("videos_rank_br"), "BR", "11/2026")
    assert [i.tipo for i in itens] == ["video"] * 3
    v = itens[0]
    assert v.link == "https://www.tiktok.com/@camilaediane1/video/7695104544522390802"
    assert v.autor == "@camilaediane1" and v.duracao == 53
    # no ranking o período veio zerado: vale o acumulado
    assert v.visualizacoes == 6491766 and v.curtidas == 50403
    assert v.vendas_estimadas == 14964 and v.valor == 67930 and v.evidencia == fontes.ESTIMADO
    assert v.extra["produtos"] == ["1733383954969887896"]
    assert v.extra["categorias_produto"] == ["Moda feminina e roupas íntimas"]
    assert v.publicado_em is not None and v.publicado_em.year == 2026
    assert v.extra["plataforma"] == "tiktok" and v.grupo == "echotik:BR:ranking"
    assert "11/2026" in v.categoria and v.miniatura_url == ""
    # o 4º do ranking real tinha visualização do período: ela vale
    assert itens[1].visualizacoes and itens[1].vendas_estimadas == 9670


def test_videos_de_um_produto_sem_arroba() -> None:
    itens = fontes.ler_echotik_videos(_gravado("videos_do_produto"), "BR")
    v = itens[0]
    assert v.link == "https://m.tiktok.com/v/7640859632478588181.html"
    assert (v.visualizacoes, v.vendas_estimadas, v.duracao) == (3446828, 1289, 28)
    assert v.titulo == "Vídeo 7640859632478588181"  # descrição vazia na resposta real
    assert v.grupo == "echotik:BR:produto 1735254976180291008"
    assert v.extra["anuncio"] is False


def test_criadores_que_mais_venderam() -> None:
    itens = fontes.ler_echotik_criadores(_gravado("criadores_rank_br"), "BR", "11/2026")
    c = itens[0]
    assert (c.tipo, c.id_externo, c.link) == (
        "criador", "daniellychavess", "https://www.tiktok.com/@daniellychavess")
    assert c.titulo == "@daniellychavess (Danielly Chaves)"
    assert (c.vendas_estimadas, c.valor) == (100343, 1026842.69)
    assert c.extra["seguidores"] == 121784


def test_troca_de_capa() -> None:
    troca = fontes.ler_echotik_capas(_gravado("capas"))
    assert len(troca) == 3
    origem, destino = next(iter(troca.items()))
    assert fontes.ECHOTIK_HOST_CAPA in origem and destino.startswith(origem + "?")


def test_periodo_mensal() -> None:
    assert fontes.echotik_periodo_mensal(datetime(2026, 12, 12)) == "2026-11-01"
    assert fontes.echotik_periodo_mensal(datetime(2026, 12, 2)) == "2026-10-01"
    assert fontes.echotik_periodo_mensal(datetime(2027, 1, 20)) == "2026-12-01"
    assert fontes.echotik_periodo_mensal(datetime(2027, 2, 1)) == "2026-12-01"


# ---------------------------------------------------------------- coleta, cota e economia


def test_coleta_junta_produtos_videos_e_criadores(
    com_chave: None, monkeypatch: pytest.MonkeyPatch
) -> None:
    api = ApiFalsa()
    monkeypatch.setattr(fontes.httpx, "get", api)
    itens = fontes._coletar_echotik(_ctx(), "BR")
    tipos = [i.tipo for i in itens]
    assert tipos.count("produto") == 3 and tipos.count("video") == 3
    assert tipos.count("criador") == 3
    assert api.caminhos() == ["/product/list", "/video/ranklist", "/batch/cover/download",
                              "/influencer/ranklist"]  # fmt: skip
    produtos = api.pedidos[0]["params"]
    assert produtos["product_sort_field"] == 5 and produtos["sort_type"] == 1
    assert produtos["region"] == "BR" and produtos["off_mark"] == 0
    assert api.pedidos[1]["params"]["video_rank_field"] == 2
    assert api.pedidos[0]["auth"] == ("usuario-de-teste", "senha-de-teste")
    video = next(i for i in itens if i.tipo == "video")
    assert video.miniatura_url.endswith("removido-no-teste")  # capa trocada
    # respostas guardadas; a de capa não gasta cota
    assert fontes.echotik_chamadas_hoje() == 3
    raiz = get_settings().data_dir / "insumos" / "echotik"
    assert (raiz / fontes._echotik_hoje() / "produtos_br.json").exists()
    registro = json.loads((raiz / fontes._echotik_hoje() / "_chamadas.json").read_text("utf-8"))
    assert "senha-de-teste" not in json.dumps(registro)


def test_segunda_coleta_do_dia_reaproveita_sem_chamar(
    com_chave: None, monkeypatch: pytest.MonkeyPatch
) -> None:
    api = ApiFalsa()
    monkeypatch.setattr(fontes.httpx, "get", api)
    primeira = fontes._coletar_echotik(_ctx(), "BR")
    api.pedidos.clear()
    segunda = fontes._coletar_echotik(_ctx(), "BR")
    assert api.pedidos == [] and len(segunda) == len(primeira)


def test_ranking_do_mes_vale_o_mes_inteiro(
    com_chave: None, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Ranking mensal guardado em outro dia não é pedido de novo; produto (diário) é."""
    periodo = fontes.echotik_periodo_mensal()
    ontem = get_settings().data_dir / "insumos" / "echotik" / "2000-01-01"
    ontem.mkdir(parents=True)
    for nome, gravado in ((f"videos_rank_br_{periodo}", "videos_rank_br"),
                          (f"capas_videos_rank_br_{periodo}", "capas"),
                          (f"criadores_rank_br_{periodo}", "criadores_rank_br")):  # fmt: skip
        (ontem / f"{nome}.json").write_text(json.dumps({"corpo": _gravado(gravado)}), "utf-8")
    api = ApiFalsa()
    monkeypatch.setattr(fontes.httpx, "get", api)
    itens = fontes._coletar_echotik(_ctx(), "BR")
    assert api.caminhos() == ["/product/list"]
    assert len(itens) == 9


def test_limite_diario_da_fabrica(com_chave: None, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("FABRICA_ECHOTIK_CHAMADAS_DIA", "1")
    api = ApiFalsa()
    monkeypatch.setattr(fontes.httpx, "get", api)
    ctx = _ctx()
    itens = fontes._coletar_echotik(ctx, "BR")
    assert api.caminhos() == ["/product/list"]  # só a 1ª coube
    assert [i.tipo for i in itens] == ["produto"] * 3
    assert any("limite da fábrica de 1 chamadas por dia" in a for a in ctx.avisos)
    # outro país no mesmo dia: nada coube, a fonte vira barrada
    with pytest.raises(fontes.CotaEchotik, match="FABRICA_ECHOTIK_CHAMADAS_DIA"):
        fontes._coletar_echotik(_ctx(), "US")
    assert len(api.pedidos) == 1


def test_limite_padrao_e_baixo(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("FABRICA_ECHOTIK_CHAMADAS_DIA", raising=False)
    assert fontes.echotik_limite_dia() == fontes.ECHOTIK_LIMITE_PADRAO == 6
    monkeypatch.setenv("FABRICA_ECHOTIK_CHAMADAS_DIA", "abc")
    assert fontes.echotik_limite_dia() == 6


@pytest.mark.parametrize("resposta", [
    httpx.Response(429, request=httpx.Request("GET", "https://x")),
    httpx.Response(402, request=httpx.Request("GET", "https://x")),
    httpx.Response(200, json={"code": 10010, "message": "Insufficient API call quota",
                              "data": None}, request=httpx.Request("GET", "https://x")),
])  # fmt: skip
def test_cota_do_plano_acabou(
    com_chave: None, monkeypatch: pytest.MonkeyPatch, resposta: httpx.Response
) -> None:
    api = ApiFalsa({"/product/list": resposta, "/video/ranklist": resposta,
                    "/influencer/ranklist": resposta})  # fmt: skip
    monkeypatch.setattr(fontes.httpx, "get", api)
    with pytest.raises(fontes.CotaEchotik, match="cota do plano grátis acabou") as exc:
        fontes._coletar_echotik(_ctx(), "BR")
    assert "US$ 199" in str(exc.value)  # diz o plano pago mais barato e o preço
    assert len(api.pedidos) == 1  # parou no 1º aviso de cota
    # depois disso não chama mais (marca guardada em disco)
    with pytest.raises(fontes.CotaEchotik):
        fontes._coletar_echotik(_ctx(), "US")
    assert len(api.pedidos) == 1


def test_outro_erro_da_api_nao_e_cota(com_chave: None, monkeypatch: pytest.MonkeyPatch) -> None:
    erro = {"code": 500, "message": "region not supported", "data": None}
    api = ApiFalsa({"/product/list": erro, "/video/ranklist": erro,
                    "/influencer/ranklist": erro})  # fmt: skip
    monkeypatch.setattr(fontes.httpx, "get", api)
    with pytest.raises(Barrado, match="region not supported") as exc:
        fontes._coletar_echotik(_ctx(), "BR")
    assert not isinstance(exc.value, fontes.CotaEchotik)


def test_chave_recusada(com_chave: None, monkeypatch: pytest.MonkeyPatch) -> None:
    recusa = httpx.Response(401, request=httpx.Request("GET", "https://x"))
    monkeypatch.setattr(fontes.httpx, "get", ApiFalsa({"/product/list": recusa}))
    with pytest.raises(PrecisaDeChave, match="recusada"):
        fontes._coletar_echotik(_ctx(), "BR")


# ---------------------------------------------------------------- varredura e painel


def test_varredura_grava_e_videos_entram_para_modelar(
    com_chave: None, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(fontes.httpx, "get", ApiFalsa())
    monkeypatch.setattr(varredura, "_baixar_miniatura", lambda url, destino: False)
    r = varredura.varrer(fontes_ids=["echotik"], paises=["BR"], rede=Rede(pausa_s=0))
    registro = r["resultado"]["echotik:BR"]
    assert registro["situacao"] == "ok" and registro["itens"] == 9
    assert registro["perfis_candidatos_novos"] == 3  # criadores viram candidatos a vigiar
    rank = sinais.ranking()
    videos = [v for v in rank["videos_para_modelar"] if "EchoTik" in v["fonte"]]
    assert len(videos) == 3
    camila = next(v for v in videos if "camilaediane1" in v["link"])
    rotulos = [n["nome"] for n in camila["numeros"]]
    assert "vendas atribuídas ao vídeo" in rotulos
    assert "vendeu cerca de 14.964 unidades" in camila["motivo"]
    produtos = [p for p in rank["produtos_em_alta"] if "EchoTik" in p["fonte"]]
    assert produtos and produtos[0]["acao"]["vendas_30_dias"]


def test_miniatura_aceita_servidores_de_imagem_do_tiktok() -> None:
    assert varredura._host_de_imagem("p16-oec-sg.ibyteimg.com")
    assert varredura._host_de_imagem(fontes.ECHOTIK_HOST_CAPA)
    assert varredura._host_de_imagem("i.ytimg.com")
    assert not varredura._host_de_imagem("ibyteimg.com.exemplo.net")
    assert not varredura._host_de_imagem("exemplo.com")
