"""Inteligência de mercado. Nenhum teste toca a internet: as respostas das fontes são
gravadas aqui (recortes com a mesma estrutura das páginas reais de 11/12/2026)."""

from __future__ import annotations

import json
from datetime import UTC, datetime, timedelta
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from fabrica import services
from fabrica.api import app
from fabrica.db import VideoMinerado, session_scope
from fabrica.inteligencia import agendador, descobertas, fontes, sinais, sugestoes, varredura
from fabrica.inteligencia.modelos import Descoberta, FotoDiaria, Varredura
from fabrica.inteligencia.nichos import nicho_de, palavras_chave
from fabrica.inteligencia.rede import Barrado, PrecisaDeChave, Rede, Resposta, conferir

# ---------------------------------------------------------------- respostas gravadas

GOOGLE_BR = """<?xml version="1.0" encoding="UTF-8"?>
<rss xmlns:ht="https://trends.google.com/trending/rss" version="2.0">
<channel><title>Daily Search Trends</title>
<item><title>air fryer</title><ht:approx_traffic>2 mil+</ht:approx_traffic>
<pubDate>Fri, 11 Dec 2026 12:00:00 -0800</pubDate>
<ht:picture>https://encrypted-tbn0.gstatic.com/images?q=1</ht:picture>
<ht:news_item><ht:news_item_title>Air fryer em promoção</ht:news_item_title>
<ht:news_item_url>https://exemplo.com.br/noticia</ht:news_item_url>
<ht:news_item_source>Jornal</ht:news_item_source></ht:news_item></item>
<item><title>schalke</title><ht:approx_traffic>200+</ht:approx_traffic></item>
</channel></rss>"""


def _ml(trends: dict[str, list[dict[str, Any]]]) -> str:
    props = {"baseURL": "/trends", "siteId": "MLB"}
    for chave, lista in trends.items():
        props[chave] = {"site_id": "MLB", "trends": lista}
    return ('<html><script>_n.ctx.r={"appProps":{"pageProps":'
            + json.dumps(props, ensure_ascii=False) + '}}</script></html>')  # fmt: skip


ML = _ml({
    "increasedSearchGrowthTrends": [
        {"keyword": "garrafa termica", "url": "https://lista.mercadolivre.com.br/garrafa-termica",
         "images": ["https://http2.mlstatic.com/a.webp"], "filter_result": 190.92},
        {"keyword": "cadeira gamer", "url": "https://lista.mercadolivre.com.br/cadeira-gamer",
         "images": [], "filter_result": 120.5},
    ],
    "shortTailTrends": [
        {"keyword": "creatina", "url": "https://lista.mercadolivre.com.br/creatina",
         "filter_result": 899094},
        {"keyword": "produtos", "url": "https://lista.mercadolivre.com.br/produtos",
         "filter_result": 5},
    ],
})  # fmt: skip


def _amazon_item(asin: str, pos: int, titulo: str, nota: str, aval: str, preco: str,
                 pais: str = "BR") -> str:  # fmt: skip
    de = "de" if pais == "BR" else "out of"
    estrelas = "estrelas" if pais == "BR" else "stars"
    return (
        f'<div data-asin="{asin}" class="_cDEzb_iveVideoWrapper_JJ34T"><div class="a-section '
        f'zg-bdg-ctr"><span class="zg-bdg-text">#{pos}</span></div><div class="zg-grid-'
        f'general-faceout"><a href="/x/dp/{asin}/ref=zg"><img alt="{titulo}" src="https://'
        f'images-na.ssl-images-amazon.com/images/I/{asin}.jpg" class="a-dynamic-image"/></a>'
        f'<a href="/x/dp/{asin}"><span><div class="_cDEzb_p13n-sc-css-line-clamp-3_g3dy1">'
        f'{titulo}</div></span></a><a aria-label="{nota} {de} 5 {estrelas}, {aval} '
        f'classificações" href="#"><i class="a-icon"><span class="a-icon-alt">{nota} {de} 5 '
        f'{estrelas}</span></i></a><span class="_cDEzb_p13n-sc-price_3mJ9Z">{preco}</span>'
        f"</div></div>"
    )


AMAZON_COZINHA = "<html>" + "".join([
    _amazon_item("B0F256HPZJ", 1, "Filtro Refil Original de Água Acqua Pure", "4,8", "6.047",
                 "R$ 64,90"),
    _amazon_item("B0BTHPGVWZ", 2, "Stanley Copo Quencher Cream 1.18L", "4,9", "12.003",
                 "R$ 249,00"),
    _amazon_item("B0GARRAFA1", 3, "Garrafa Térmica Inox 1L", "4,6", "850", "R$ 59,90"),
]) + "</html>"  # fmt: skip

AMAZON_US = "<html>" + _amazon_item(
    "B0USKITCH1", 1, "Silicone Air Fryer Liners", "4.7", "12,345", "$12.99", pais="US"
) + "</html>"  # fmt: skip


class RedeGravada(Rede):
    """Responde pelas páginas gravadas; o que não está gravado vem como captcha."""

    def __init__(self, paginas: dict[str, tuple[int, str]]) -> None:
        super().__init__(pausa_s=0)
        self.paginas = paginas

    def obter(self, url: str, *, idioma: str = "") -> Resposta:
        self.pedidos.append(url)
        for prefixo, (status, texto) in self.paginas.items():
            if url.startswith(prefixo):
                r = Resposta(status, url, texto)
                conferir(r)
                return r
        r = Resposta(200, url, "<html>Digite os caracteres (captcha)</html>")
        conferir(r)
        return r


def _videos(perfil: str, views: list[int], *, dias: int = 10) -> dict[str, Any]:
    agora = datetime.now(UTC)
    return {
        "perfil": {"nome": perfil, "seguidores": 1000},
        "videos": [
            {"id_externo": f"{perfil}{i}", "endereco": f"https://www.tiktok.com/@{perfil}/video/{i}",
             "titulo": f"Garrafa térmica que não vaza {i}" if i == 0 else f"Achadinho {i}",
             "autor": perfil, "duracao": 25.0,
             "publicado_em": (agora - timedelta(days=dias + i)).isoformat(),
             "visualizacoes": v, "curtidas": v // 10, "comentarios": 3}
            for i, v in enumerate(views)
        ],
    }  # fmt: skip


SEMENTE_LEAL = {"endereco": "https://www.tiktok.com/@lealrecomenda", "plataforma": "tiktok",
                "pais": "BR", "nicho": "casa e cozinha", "origem": "teste"}


def _com_amazon() -> list[str]:
    """Amazon é instável: só roda quando pedida pelo nome."""
    return [f.id for f in fontes.que_funcionam()] + ["amazon-mais-vendidos"]


@pytest.fixture
def internet_gravada(monkeypatch: pytest.MonkeyPatch) -> RedeGravada:
    rede = RedeGravada({
        "https://trends.google.com/trending/rss?geo=BR": (200, GOOGLE_BR),
        "https://trends.google.com/trending/rss?geo=US": (200, GOOGLE_BR.replace("air fryer",
                                                                              "stanley cup")),
        fontes.ML_TENDENCIAS_URL: (200, ML),
        "https://www.amazon.com.br/gp/bestsellers/kitchen": (200, AMAZON_COZINHA),
        "https://www.amazon.com/gp/bestsellers/kitchen": (200, AMAZON_US),
    })  # fmt: skip

    def listar(endereco: str, plataforma: str, limite: int, detalhar: bool = False) -> dict:
        if "lealrecomenda" in endereco:
            return _videos("lealrecomenda", [90000, 1000, 1200, 900, 1100, 950, 1000])
        if "youtube.com/results" in endereco:
            return {"perfil": {}, "videos": [
                {"id_externo": f"yt{i}", "endereco": f"https://www.youtube.com/watch?v=yt{i}",
                 "titulo": f"achadinhos cozinha {i}", "autor": "Canal", "duracao": 40.0 + i,
                 "visualizacoes": v}
                for i, v in enumerate([500, 600, 700, 800, 40000])]}  # fmt: skip
        raise RuntimeError("perfil não respondeu")

    monkeypatch.setattr(fontes, "_listar_pelo_catalogo", listar)
    monkeypatch.setattr(varredura, "sementes", lambda: [SEMENTE_LEAL])
    monkeypatch.setattr(varredura, "_baixar_miniatura",
                        lambda url, destino: destino.write_bytes(b"jpg") or True)  # fmt: skip
    return rede


# ---------------------------------------------------------------- leitores (funções puras)


@pytest.mark.parametrize(
    ("texto", "esperado"),
    [("6.047", 6047), ("12,345", 12345), ("4,8", 4.8), ("4.7", 4.7), ("R$ 64,90", 64.9),
     ("$1,299.00", 1299), ("200+", 200), ("2 mil+", 2000), ("10K+", 10000), ("1.5M", 1.5e6),
     ("", None), (None, None), ("abc", None)],
)  # fmt: skip
def test_numero_entende_formatos_br_e_eua(texto: Any, esperado: float | None) -> None:
    assert fontes.numero(texto) == esperado


def test_google_trends_le_trafego_e_noticias() -> None:
    itens = fontes.ler_google_trends(GOOGLE_BR, "BR")
    assert [i.titulo for i in itens] == ["air fryer", "schalke"]
    air = itens[0]
    assert air.valor == 2000 and air.posicao == 1 and air.tipo == "busca"
    assert "faixa aproximada: 2 mil+" in air.valor_rotulo
    assert air.extra["noticias"][0]["fonte"] == "Jornal"
    assert air.publicado_em is not None and air.publicado_em.tzinfo is not None


def test_mercadolivre_le_as_tres_listas() -> None:
    itens = fontes.ler_mercadolivre(ML)
    assert [(i.titulo, i.posicao) for i in itens] == [
        ("garrafa termica", 1), ("cadeira gamer", 2), ("creatina", 1), ("produtos", 2)]  # fmt: skip
    assert "unidade não documentada" in itens[0].valor_rotulo
    assert itens[0].miniatura_url.startswith("https://http2.mlstatic.com/")


def test_mercadolivre_mudou_de_formato_vira_barrado() -> None:
    with pytest.raises(Barrado):
        fontes.ler_mercadolivre("<html>nada aqui</html>")


def test_amazon_le_posicao_preco_nota_e_avaliacoes() -> None:
    itens = fontes.ler_amazon(AMAZON_COZINHA, "BR", "Cozinha")
    assert [i.id_externo for i in itens] == ["B0F256HPZJ", "B0BTHPGVWZ", "B0GARRAFA1"]
    filtro = itens[0]
    assert (filtro.posicao, filtro.preco, filtro.nota, filtro.avaliacoes) == (1, 64.9, 4.8, 6047)
    assert filtro.link == "https://www.amazon.com.br/dp/B0F256HPZJ" and filtro.moeda == "R$"
    us = fontes.ler_amazon(AMAZON_US, "US", "Kitchen")[0]
    assert (us.preco, us.nota, us.avaliacoes, us.moeda) == (12.99, 4.7, 12345, "US$")


def test_rede_reconhece_barreira_e_chave() -> None:
    with pytest.raises(Barrado):
        conferir(Resposta(200, "https://x.com", "<p>Please solve this CAPTCHA</p>"))
    with pytest.raises(Barrado):
        conferir(Resposta(200, "https://www.mercadolivre.com.br/gz/account-verification?go=", ""))
    with pytest.raises(Barrado):
        conferir(Resposta(403, "https://x.com", ""))
    with pytest.raises(PrecisaDeChave):
        conferir(Resposta(401, "https://x.com", '{"message":"unspecified_token"}'))
    conferir(Resposta(200, "https://x.com", "<html>ok</html>"))


def test_nicho_por_palavras() -> None:
    assert nicho_de("Garrafa Térmica Inox 1L") == "casa e cozinha"
    assert nicho_de("Body Splash Morango") == "perfumes"
    assert nicho_de("Creatina monohidratada 300g") == "fitness e suplementos"
    assert nicho_de("peptideos de cobre ghk cu") == "beleza e cuidados com a pele"
    assert nicho_de("bolsa termica") == "casa e cozinha"
    assert nicho_de("Esse conjunto plus size tem várias cores") == "moda plus size"
    assert nicho_de("Kit 3 Bermudas Dry Fit") == "moda fitness"
    assert nicho_de("como investir no tesouro direto") == "infoproduto: finanças"
    assert nicho_de("schalke") == "outro"
    assert nicho_de("petróleo") == "outro"  # "pet" só vale como palavra inteira
    assert nicho_de("ração para pet") == "pet"
    assert "garrafa" in palavras_chave("Garrafa Térmica Inox 1L")


def test_lista_de_fontes_e_honesta() -> None:
    situacoes = {f.id: f.situacao for f in fontes.FONTES}
    assert situacoes["google-trends"] == fontes.FUNCIONA
    assert situacoes["tiktok-creative-center"] == fontes.BARRADO
    assert situacoes["meta-biblioteca-anuncios"] == fontes.BARRADO
    assert situacoes["youtube-data-api"] == fontes.PRECISA_DE_CHAVE
    assert situacoes["kalodata"] == fontes.PAGO
    assert situacoes["amazon-mais-vendidos"] == fontes.INSTAVEL
    assert situacoes["echotik"] == fontes.PRECISA_DE_CHAVE
    # barrada e paga não têm coletor; instável e sem chave não rodam sozinhas
    assert all(f.coletar is None for f in fontes.FONTES if f.situacao in (fontes.BARRADO,
                                                                          fontes.PAGO))
    automaticas = {f.id for f in fontes.que_funcionam()}
    assert "amazon-mais-vendidos" not in automaticas and "echotik" not in automaticas
    assert "cruvalytics-tiktok-shop" in automaticas


# ---------------------------------------------------------------- varredura


def test_varredura_guarda_foto_diaria_e_uma_fonte_barrada_nao_derruba(
    internet_gravada: RedeGravada,
) -> None:
    r = varredura.varrer(rede=internet_gravada, fontes_ids=_com_amazon())
    res = r["resultado"]
    assert res["google-trends:BR"]["situacao"] == "ok"
    assert res["mercadolivre-tendencias:BR"]["itens"] == 4
    # Só Cozinha está gravada: as outras categorias da Amazon caem no "captcha" e a fonte
    # para ali (barrada), mas o que já veio fica guardado.
    assert res["amazon-mais-vendidos:BR"]["situacao"] == "ok"
    assert any("captcha" in a or "robô" in a for a in res["amazon-mais-vendidos:BR"]["avisos"])
    assert res["perfis-acompanhados:BR"]["itens"] == 7  # a semente @lealrecomenda
    assert res["perfis-acompanhados:US"]["situacao"] == "vazia"
    assert res["youtube-busca:BR"]["situacao"] == "ok"
    assert r["situacao"] == "pronta"
    with session_scope() as session:
        assert session.scalar(select(Varredura.situacao)) == "pronta"
        garrafa = session.scalar(select(Descoberta).where(Descoberta.id_externo == "B0GARRAFA1"))
        assert garrafa.nicho == "casa e cozinha" and garrafa.miniatura_arquivo
        fotos = session.scalars(select(FotoDiaria).where(FotoDiaria.descoberta_id == garrafa.id))
        assert [f.posicao for f in fotos] == [3]
    # Rodar de novo no mesmo dia atualiza a foto do dia (não duplica).
    varredura.varrer(rede=internet_gravada, miniaturas=False, fontes_ids=_com_amazon())
    with session_scope() as session:
        assert len(session.scalars(select(FotoDiaria).where(
            FotoDiaria.descoberta_id == garrafa.id)).all()) == 1  # fmt: skip


def test_so_uma_varredura_por_vez(internet_gravada: RedeGravada) -> None:
    assert varredura._trava.acquire(blocking=False)
    try:
        with pytest.raises(varredura.VarreduraError, match="Já há uma varredura"):
            varredura.varrer(rede=internet_gravada)
    finally:
        varredura._trava.release()


def test_fonte_desconhecida_diz_o_que_fazer() -> None:
    with pytest.raises(varredura.VarreduraError, match="fabrica inteligencia fontes"):
        varredura.varrer(fontes_ids=["nao-existe"])


# ---------------------------------------------------------------- sinais


def _gravar_dia(itens: list[fontes.Item], fonte: str, quando: datetime, pais: str = "BR") -> None:
    with session_scope() as session:
        varredura.gravar(session, fonte, pais, itens, "var_teste", quando)


def test_crescimento_de_um_dia_para_o_outro_e_repeticao_entre_fontes() -> None:
    ontem = datetime.now(UTC) - timedelta(days=1)
    hoje = datetime.now(UTC)
    garrafa = dict(tipo="produto", id_externo="G1", titulo="Garrafa Térmica Inox 1L",
                   categoria="Amazon mais vendidos: Cozinha", link="https://a/dp/G1")  # fmt: skip
    outro = dict(tipo="produto", id_externo="O1", titulo="Panela de pressão elétrica",
                 categoria="Amazon mais vendidos: Cozinha")  # fmt: skip
    _gravar_dia([fontes.Item(**garrafa, posicao=12), fontes.Item(**outro, posicao=2)],
                "amazon-mais-vendidos", ontem)  # fmt: skip
    _gravar_dia([fontes.Item(**garrafa, posicao=4), fontes.Item(**outro, posicao=3)],
                "amazon-mais-vendidos", hoje)  # fmt: skip
    _gravar_dia([fontes.Item(tipo="busca", id_externo="x:garrafa termica",
                             titulo="garrafa termica", posicao=1)],
                "mercadolivre-tendencias", hoje)  # fmt: skip
    rank = sinais.ranking()
    primeiro = rank["produtos_em_alta"][0]
    assert primeiro["titulo"] == "Garrafa Térmica Inox 1L"
    assert "subiu 8 posições" in primeiro["motivo"]
    assert "Mercado Livre Tendências (BR)" in primeiro["repeticao"]["outras_fontes"]
    nomes = {n["nome"]: n for n in primeiro["numeros"]}
    assert nomes["dias diferentes no ranking"]["valor"] == 2
    assert nomes[f"posições que subiu desde {ontem.date().isoformat()}"]["evidencia"] == (
        "calculado aqui"
    )
    assert rank["nichos_sugeridos"][0]["nicho"] == "casa e cozinha"


def test_video_fora_da_curva_do_perfil_vem_primeiro(internet_gravada: RedeGravada) -> None:
    varredura.varrer(rede=internet_gravada, fontes_ids=["perfis-acompanhados"], paises=["BR"],
                     miniaturas=False)  # fmt: skip
    videos = sinais.ranking()["videos_para_modelar"]
    topo = videos[0]
    assert topo["visualizacoes"] == 90000 and topo["selo"] == "estourou"
    assert topo["vezes_a_mediana"] == 90.0
    assert topo["curto"] and topo["nicho"] == "casa e cozinha"
    assert any(n["nome"] == "vezes a mediana do grupo" for n in topo["numeros"])


def test_nao_interessa_tira_do_ranking_e_desfazer_volta(internet_gravada: RedeGravada) -> None:
    varredura.varrer(rede=internet_gravada, fontes_ids=["mercadolivre-tendencias"],
                     paises=["BR"], miniaturas=False)  # fmt: skip
    alvo = sinais.ranking()["produtos_em_alta"][0]["id"]
    descobertas.descartar(alvo)
    assert alvo not in [p["id"] for p in sinais.ranking()["produtos_em_alta"]]
    descobertas.descartar(alvo, desfazer=True)
    titulos = [p["titulo"] for p in sinais.ranking()["produtos_em_alta"]]
    assert "garrafa termica" in titulos and "produtos" not in titulos  # genérico fica fora


# ---------------------------------------------------------------- sugestões


def test_sugestoes_por_montagem_tem_numeros_com_fonte(internet_gravada: RedeGravada) -> None:
    with pytest.raises(sugestoes.SugestaoError, match="varredura"):
        sugestoes.sugerir()
    varredura.varrer(rede=internet_gravada, miniaturas=False)
    s = sugestoes.sugerir()
    assert s["provedor"] == sugestoes.MONTAGEM and s["evidencia"] == "montagem"
    assert s["custo_usd"] == 0.0
    assert 3 <= len(s["sugestoes"]) <= 5
    assert s["sugestoes"][0]["projeto"].startswith("Crie um projeto de")
    assert all(item["fontes"] for item in s["sugestoes"])


def test_validacao_recusa_numero_inventado() -> None:
    permitidos = sugestoes.numeros_permitidos({"a": 90000, "b": "4,8"})
    base = {"projeto": "Crie um projeto de casa", "formato": "mãos", "fontes": ["Amazon"]}
    ok = [base | {"porque": "90.000 visualizações (perfil), nota 4.8 (Amazon)"}] * 3
    assert len(sugestoes.validar({"sugestoes": ok}, permitidos)) == 3
    ruim = [base | {"porque": "vende 35.000 por mês"}] * 3
    with pytest.raises(ValueError, match="35.000"):
        sugestoes.validar({"sugestoes": ruim}, permitidos)
    with pytest.raises(ValueError, match="de 3 a 5"):
        sugestoes.validar({"sugestoes": ok[:1]}, permitidos)


def test_sugestoes_pela_ia_simulada_registram_custo(
    internet_gravada: RedeGravada, monkeypatch: pytest.MonkeyPatch
) -> None:
    from fabrica.providers import openai_texto

    varredura.varrer(rede=internet_gravada, miniaturas=False)
    pedidos: list[dict[str, Any]] = []

    def falso(**kw: Any) -> tuple[Any, list[dict[str, Any]]]:
        pedidos.append(kw)
        resposta = {"sugestoes": [{
            "projeto": f"Crie um projeto de casa e cozinha {i}",
            "porque": "vídeo com 90000 visualizações (perfil acompanhado (BR))",
            "formato": "mãos + narração", "fontes": ["perfil acompanhado (BR)"]}
            for i in ("A", "B", "C")]}  # fmt: skip
        return kw["validar"](resposta), [{"usd": 0.0123, "modelo_servido": "gpt-5.6-terra"}]

    monkeypatch.setattr(openai_texto, "_pedir_json", falso)
    s = sugestoes.sugerir(provedor="openai-mercado")
    assert s["evidencia"] == "generativo" and s["custo_usd"] == 0.0123
    assert "não está nos sinais" not in json.dumps(s)
    enviado = pedidos[0]["conteudo"][0]["text"]
    assert "90000" in enviado and "lealrecomenda" in enviado  # só dado público vai para fora
    with pytest.raises(sugestoes.SugestaoError, match="não está no catálogo"):
        sugestoes.sugerir(provedor="inventado")


# ---------------------------------------------------------------- rotas e "quero modelar"


@pytest.fixture
def api() -> TestClient:
    return TestClient(app)


def test_rotas_listar_filtrar_modelar_e_descartar(
    api: TestClient, internet_gravada: RedeGravada
) -> None:
    varredura.varrer(rede=internet_gravada, fontes_ids=_com_amazon())
    with session_scope() as session:
        services.create_project(session, "Casa e Cozinha")
    fontes_resp = api.get("/api/inteligencia/fontes").json()
    assert {f["id"]: f["situacao"] for f in fontes_resp["fontes"]}["shopee-mais-vendidos"] == (
        "barrado"
    )
    assert fontes_resp["agendador"]["ligada"] is False
    videos = api.get("/api/inteligencia/descobertas", params={"tipo": "video", "pais": "BR"})
    assert videos.status_code == 200 and videos.json()
    assert all(v["tipo"] == "video" for v in videos.json())
    por_nicho = api.get("/api/inteligencia/descobertas", params={"nicho": "casa e cozinha"})
    assert all(d["nicho"] == "casa e cozinha" for d in por_nicho.json())
    hoje = datetime.now(UTC).date().isoformat()
    assert api.get("/api/inteligencia/descobertas", params={"dia": hoje}).json()
    assert api.get("/api/inteligencia/descobertas", params={"dia": "2001-01-01"}).json() == []
    assert api.get("/api/inteligencia/descobertas", params={"tipo": "xpto"}).status_code == 400

    rank = api.get("/api/inteligencia/ranking").json()
    video = rank["videos_para_modelar"][0]
    resp = api.post(f"/api/inteligencia/descobertas/{video['id']}/modelar",
                    json={"projeto": "casa-e-cozinha"})  # fmt: skip
    assert resp.status_code == 200, resp.text
    vmn = resp.json()["ligado_a"]["video_minerado"]
    with session_scope() as session:
        minerado = session.get(VideoMinerado, vmn)
        assert minerado.visualizacoes == video["visualizacoes"] and minerado.source_id is None

    produto = next(p for p in rank["produtos_em_alta"] if p["tipo"] == "produto"
                   and p["pais"] == "BR")  # fmt: skip
    resp = api.post(f"/api/inteligencia/descobertas/{produto['id']}/modelar",
                    json={"projeto": "casa-e-cozinha"})  # fmt: skip
    assert resp.status_code == 200, resp.text
    assert resp.json()["ligado_a"]["oferta"].startswith("ofr_")

    sem_projeto = api.post(f"/api/inteligencia/descobertas/{produto['id']}/modelar", json={})
    assert sem_projeto.status_code == 400
    inexistente = api.post("/api/inteligencia/descobertas/dsc_nada/descartar")
    assert inexistente.status_code == 404
    assert api.post(f"/api/inteligencia/descobertas/{video['id']}/descartar").json()[
        "estado"] == "nao_interessa"  # fmt: skip

    mini = api.get(f"/api/inteligencia/miniaturas/{produto['id']}")
    assert mini.status_code == 200 and mini.content == b"jpg"
    assert api.get("/api/inteligencia/miniaturas/dsc_nada").status_code == 404
    assert api.get("/api/inteligencia/varreduras").json()["varreduras"]
    assert api.post("/api/inteligencia/sugestoes", json={}).json()["sugestoes"]


def test_rota_de_perfis_acompanha_e_recusa_site_qualquer(api: TestClient) -> None:
    perfis = api.get("/api/inteligencia/perfis").json()
    assert perfis[0]["endereco"] == "https://www.tiktok.com/@lealrecomenda"  # semente
    corpo = {"endereco": "https://www.tiktok.com/@outra", "nicho": "moda"}
    novo = api.post("/api/inteligencia/perfis", json=corpo)
    assert novo.status_code == 201
    ruim = api.post("/api/inteligencia/perfis", json={"endereco": "https://exemplo.com/x"})
    assert ruim.status_code == 400 and "TikTok" in ruim.json()["detail"]


# ---------------------------------------------------------------- agendador


def test_agendador_desligado_por_padrao_e_horarios() -> None:
    assert agendador.horarios_configurados() == []
    assert "desligada" in agendador.ligar()
    assert agendador.ler_horarios("07:00, 19:00,25:00,lixo") == [(7, 0), (19, 0)]
    fuso = datetime.now().astimezone().tzinfo
    agora = datetime(2026, 12, 11, 20, 0, tzinfo=fuso)
    horarios = [(7, 0), (19, 0)]
    assert agendador.deve_rodar(horarios, agora, None)
    assert not agendador.deve_rodar(horarios, agora, agora - timedelta(minutes=30))
    assert agendador.deve_rodar(horarios, agora, agora - timedelta(hours=12))
    assert not agendador.deve_rodar([], agora, None)
