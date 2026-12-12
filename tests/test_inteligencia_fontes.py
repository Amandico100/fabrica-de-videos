"""Inteligência, segunda fase: Cruvalytics, fontes com chave do dono (EchoTik, Shopee, ML),
rodízio de perfis, Shorts do YouTube e ranking só de vídeo curto. Sem internet: respostas
gravadas aqui, com a mesma estrutura das páginas e da documentação lidas em 11/12/2026."""

from __future__ import annotations

import json
from datetime import UTC, datetime, timedelta
from typing import Any

import httpx
import pytest
from sqlalchemy import select

from fabrica import catalog
from fabrica.db import Perfil, session_scope
from fabrica.inteligencia import fontes, sinais, varredura
from fabrica.inteligencia.modelos import PerfilVigiado
from fabrica.inteligencia.rede import PrecisaDeChave, Rede, Resposta, conferir
from fabrica.providers import get_provider


def _linha_produto(pos: int, pid: str, nome: str, loja: str, receita: str, preco: str,
                   itens: str, videos: str, criadores: str) -> str:  # fmt: skip
    return (
        f'<tr class="border-t hairline"><td class="tnum">{pos}</td><td class="px-3"><div>'
        f'<img src="https://social-listening-images.s3.us-east-2.amazonaws.com/products/{pid}'
        f'.jpg" alt="{nome}" loading="lazy"/><div class="min-w-0"><a href="/signup?callbackUrl='
        f'%2Fproducts%2F{pid}%3Fm%3Dbr" rel="nofollow">{nome}</a><div class="truncate '
        f'text-[12.5px] text-ink-4">{loja}</div></div></div></td><td class="tnum">{receita}'
        f'</td><td class="tnum">{preco}</td><td class="tnum">{itens}</td><td class="tnum">'
        f'{videos}</td><td class="tnum">{criadores}</td></tr>'
    )


def _linha_criador(pos: int, handle: str, nome: str, receita: str, itens: str, seg: str,
                   media: str) -> str:  # fmt: skip
    return (
        f'<tr class="border-t"><td>{pos}</td><td><div><a href="/signup">@{handle}</a><div>'
        f"{nome}</div></div></td><td>{receita}</td><td>{itens}</td><td>{seg}</td><td>{media}"
        "</td></tr>"
    )


CRUVA_PRODUTOS = (
    '<html><script type="application/ld+json">{"description":"Ranked by revenue (GMV), last '
    '30 days ending 2026-12-08."}</script><table><tr><th>#</th></tr>'
    + _linha_produto(1, "1737811812863608396", "Kit 3 Bermudas Dry Fit em Poliamida",
                     "Delta Ecom", "R$5.57m", "R$25.83", "215.62k", "1.3k", "—")
    + _linha_produto(2, "17000000000000002", "Fritadeira Air Fryer Oven 16 Litros",
                     "123 Comprou", "R$5.26m", "R$679.72", "7.74k", "18", "—")
    + "</table></html>"
)  # fmt: skip
CRUVA_CRIADORES = (
    "<html>last 30 days ending 2026-12-08<table>"
    + _linha_criador(1, "casalfurtadooficial", "CASAL FURTADO", "R$12.43m", "42.52k",
                     "140.98k", "1.65k")
    + _linha_criador(2, "garcia_indica", "Garcia", "R$7.87m", "29.13k", "343.23k", "4.25k")
    + "</table></html>"
)  # fmt: skip


class RedeGravada(Rede):
    def __init__(self, paginas: dict[str, str]) -> None:
        super().__init__(pausa_s=0)
        self.paginas = paginas

    def obter(self, url: str, *, idioma: str = "") -> Resposta:
        self.pedidos.append(url)
        r = Resposta(200, url, self.paginas.get(url, "<html>captcha</html>"))
        conferir(r)
        return r


@pytest.fixture
def sem_sementes(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(varredura, "sementes", lambda: [])
    monkeypatch.setattr(varredura, "_baixar_miniatura", lambda url, destino: False)


# ---------------------------------------------------------------- Cruvalytics


def test_cruvalytics_le_produtos_com_receita_estimada() -> None:
    itens = fontes.ler_cruvalytics_produtos(CRUVA_PRODUTOS, "BR")
    bermuda = itens[0]
    assert (bermuda.posicao, bermuda.id_externo) == (1, "1737811812863608396")
    assert bermuda.valor == 5.57e6 and bermuda.preco == 25.83
    assert bermuda.vendas_estimadas == 215620 and bermuda.extra["videos"] == 1300
    assert bermuda.extra["criadores"] is None  # "—" = não informado, nunca zero
    assert bermuda.evidencia == fontes.ESTIMADO and "2026-12-08" in bermuda.valor_rotulo
    assert bermuda.autor == "Delta Ecom" and bermuda.moeda == "R$"


def test_cruvalytics_le_criadores_e_vira_candidato_a_perfil(sem_sementes: None) -> None:
    itens = fontes.ler_cruvalytics_criadores(CRUVA_CRIADORES, "BR")
    assert [i.id_externo for i in itens] == ["casalfurtadooficial", "garcia_indica"]
    casal = itens[0]
    assert casal.link == "https://www.tiktok.com/@casalfurtadooficial"
    assert casal.valor == 12.43e6 and casal.extra["seguidores"] == 140980
    assert varredura.candidatos_dos_rankings(itens, "BR", "teste") == 2
    assert varredura.candidatos_dos_rankings(itens, "BR", "teste") == 0  # não duplica
    with session_scope() as session:
        p = session.scalar(select(PerfilVigiado).where(
            PerfilVigiado.endereco == casal.link))  # fmt: skip
        assert p.ativo and p.confirmado_em is None and "1º" in p.motivo


def test_varredura_com_cruvalytics(sem_sementes: None) -> None:
    rede = RedeGravada({
        "https://www.cruvalytics.com/top/products/br": CRUVA_PRODUTOS,
        "https://www.cruvalytics.com/top/creators/br": CRUVA_CRIADORES,
    })  # fmt: skip
    r = varredura.varrer(rede=rede, fontes_ids=["cruvalytics-tiktok-shop"], paises=["BR"],
                         miniaturas=False)  # fmt: skip
    reg = r["resultado"]["cruvalytics-tiktok-shop:BR"]
    assert reg["situacao"] == "ok" and reg["itens"] == 4
    assert reg["perfis_candidatos_novos"] == 2
    produtos = sinais.ranking()["produtos_em_alta"]
    bermuda = next(p for p in produtos if "Bermudas" in p["titulo"])
    assert "vende no TikTok Shop" in bermuda["motivo"] and bermuda["nicho"] == "moda fitness"
    nomes = {n["nome"]: n for n in bermuda["numeros"]}
    assert nomes["itens vendidos (30 dias)"]["evidencia"] == "estimado pela fonte"
    # criador não aparece como produto
    assert all(p["tipo"] != "criador" for p in produtos)


# ---------------------------------------------------------------- fontes com chave do dono


ECHOTIK_RESPOSTA = {
    "code": 0, "message": "success", "requestId": "x",
    "data": [{"product_id": "1729", "product_name": "Mop giratório", "region": "BR",
              "cover_url": "https://img/1.jpg", "spu_avg_price": 59.9, "product_rating": 4.7,
              "review_count": 812, "product_commission_rate": 0.12,
              "total_sale_30d_cnt": 4300, "total_sale_gmv_30d_amt": 257570.0,
              "total_video_cnt": 380, "total_ifl_cnt": 95, "total_views_cnt": 2100000}],
}  # fmt: skip


def test_echotik_sem_chave_diz_qual_variavel_falta(monkeypatch: pytest.MonkeyPatch) -> None:
    for nome in fontes.ECHOTIK_CHAVES:
        monkeypatch.delenv(nome, raising=False)
    ctx = fontes.Contexto(rede=Rede(pausa_s=0))
    with pytest.raises(PrecisaDeChave, match="ECHOTIK_USUARIO e ECHOTIK_SENHA"):
        fontes._coletar_echotik(ctx, "BR")
    assert "echotik" not in {f.id for f in fontes.que_funcionam()}


def test_echotik_com_chave_le_produtos(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("ECHOTIK_USUARIO", "usuario-de-teste")
    monkeypatch.setenv("ECHOTIK_SENHA", "senha-de-teste")
    assert "echotik" in {f.id for f in fontes.que_funcionam()}
    pedidos: list[dict[str, Any]] = []

    def falso_get(url: str, **kw: Any) -> httpx.Response:
        pedidos.append({"url": url, **kw})
        return httpx.Response(200, json=ECHOTIK_RESPOSTA, request=httpx.Request("GET", url))

    monkeypatch.setattr(fontes.httpx, "get", falso_get)
    itens = fontes._coletar_echotik(fontes.Contexto(rede=Rede(pausa_s=0)), "BR")
    mop = itens[0]
    assert (mop.titulo, mop.preco, mop.vendas_estimadas, mop.valor) == (
        "Mop giratório", 59.9, 4300, 257570.0)  # fmt: skip
    assert mop.extra["comissao"] == 0.12 and mop.evidencia == fontes.ESTIMADO
    assert pedidos[0]["params"]["region"] == "BR" and pedidos[0]["params"]["page_size"] == 10
    assert pedidos[0]["auth"] == ("usuario-de-teste", "senha-de-teste")


def test_echotik_chave_recusada_vira_precisa_de_chave(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("ECHOTIK_USUARIO", "u")
    monkeypatch.setenv("ECHOTIK_SENHA", "s")
    monkeypatch.setattr(fontes.httpx, "get", lambda url, **kw: httpx.Response(
        401, request=httpx.Request("GET", url)))  # fmt: skip
    with pytest.raises(PrecisaDeChave, match="recusada"):
        fontes._coletar_echotik(fontes.Contexto(rede=Rede(pausa_s=0)), "BR")


def test_shopee_assinatura_e_leitura(monkeypatch: pytest.MonkeyPatch) -> None:
    import hashlib

    cab = fontes.assinatura_shopee("123", "segredo", 1700000000, '{"query":"x"}')
    esperado = hashlib.sha256(b'1231700000000{"query":"x"}segredo').hexdigest()
    assert cab == f"SHA256 Credential=123, Timestamp=1700000000, Signature={esperado}"
    dados = {"data": {"productOfferV2": {"nodes": [
        {"itemId": 99, "productName": "Garrafa térmica", "commissionRate": "0.1", "price": "39.9",
         "sales": 5200, "ratingStar": "4.8", "imageUrl": "https://img", "offerLink": "https://s"}
    ]}}}  # fmt: skip
    item = fontes.ler_shopee(dados)[0]
    assert (item.id_externo, item.preco, item.vendas_estimadas, item.nota) == (
        "99", 39.9, 5200, 4.8)  # fmt: skip
    monkeypatch.delenv("SHOPEE_AFILIADO_APP_ID", raising=False)
    with pytest.raises(PrecisaDeChave, match="SHOPEE_AFILIADO_APP_ID"):
        fontes._coletar_shopee(fontes.Contexto(rede=Rede(pausa_s=0)), "BR")


def test_mercadolivre_api_le_trends_e_pede_token(monkeypatch: pytest.MonkeyPatch) -> None:
    itens = fontes.ler_ml_trends([{"keyword": "air fryer", "url": "https://lista/air"}])
    assert itens[0].titulo == "air fryer" and itens[0].posicao == 1
    monkeypatch.delenv("MERCADOLIVRE_TOKEN", raising=False)
    with pytest.raises(PrecisaDeChave, match="MERCADOLIVRE_TOKEN"):
        fontes._coletar_ml_api(fontes.Contexto(rede=Rede(pausa_s=0)), "BR")


# ---------------------------------------------------------------- perfis: rodízio e Shorts


def test_aba_shorts_do_canal() -> None:
    assert fontes.aba_shorts("https://www.youtube.com/@canal") == (
        "https://www.youtube.com/@canal/shorts")  # fmt: skip
    assert fontes.aba_shorts("https://www.youtube.com/@canal/videos/") == (
        "https://www.youtube.com/@canal/shorts")  # fmt: skip


def test_canal_do_youtube_e_lido_pela_aba_shorts_abrindo_cada_video(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    pedidos: list[tuple[str, int, bool]] = []

    def listar(endereco: str, plataforma: str, limite: int, detalhar: bool = False) -> dict:
        pedidos.append((endereco, limite, detalhar))
        return {"perfil": {"nome": "Canal"}, "videos": []}

    monkeypatch.setattr(fontes, "_listar_pelo_catalogo", listar)
    ctx = fontes.Contexto(rede=Rede(pausa_s=0), perfis=[
        {"endereco": "https://www.youtube.com/@canal", "plataforma": "youtube", "pais": "BR"},
        {"endereco": "https://www.tiktok.com/@perfil", "plataforma": "tiktok", "pais": "BR"},
    ])  # fmt: skip
    fontes._coletar_perfis(ctx, "BR")
    assert pedidos[0] == ("https://www.youtube.com/@canal/shorts",
                          fontes.LIMITE_SHORTS_POR_CANAL, True)  # fmt: skip
    assert pedidos[1][2] is False  # TikTok: lista rasa já traz visualizações


def test_rodizio_le_um_terco_comecando_pelos_nunca_lidos(sem_sementes: None) -> None:
    agora = datetime.now(UTC)
    with session_scope() as session:
        for i in range(45):
            session.add(PerfilVigiado(
                endereco=f"https://www.tiktok.com/@p{i:02d}", plataforma="tiktok", pais="BR",
                ultima_coleta_em=None if i >= 40 else agora - timedelta(hours=i),
            ))  # fmt: skip
        # Perfil da Mineração de um projeto (ex.: canal do Blender) NÃO entra.
        from fabrica import services

        projeto = services.create_project(session, "Bancada")
        session.add(Perfil(project_id=projeto.id, endereco="https://www.youtube.com/@Blender",
                           plataforma="youtube"))  # fmt: skip
    with session_scope() as session:
        lista = varredura.perfis_para_varrer(session)
        todos = varredura.perfis_para_varrer(session, todos=True)
    assert len(lista) == 15  # 45 / 3
    assert {p["endereco"] for p in lista[:5]} == {f"https://www.tiktok.com/@p{i}"
                                                  for i in range(40, 45)}  # fmt: skip
    assert lista[5]["endereco"] == "https://www.tiktok.com/@p39"  # o lido há mais tempo
    assert len(todos) == 45 and all("Blender" not in p["endereco"] for p in todos)


def test_perfil_que_falha_tres_vezes_sai_do_rodizio(sem_sementes: None) -> None:
    alvo = "https://www.tiktok.com/@sumiu"
    bom = "https://www.tiktok.com/@existe"
    with session_scope() as session:
        session.add(PerfilVigiado(endereco=alvo, plataforma="tiktok"))
        session.add(PerfilVigiado(endereco=bom, plataforma="tiktok"))
    agora = datetime.now(UTC)
    for _ in range(3):
        contagem = varredura.anotar_perfis({alvo: "Unable to extract", bom: ""}, agora)
    assert contagem == {"responderam": 1, "falharam": 1, "pausados": 1}
    with session_scope() as session:
        sumiu = session.scalar(select(PerfilVigiado).where(PerfilVigiado.endereco == alvo))
        existe = session.scalar(select(PerfilVigiado).where(PerfilVigiado.endereco == bom))
        assert not sumiu.ativo and "3 falhas seguidas" in sumiu.ultimo_erro
        assert existe.ativo and existe.confirmado_em is not None


def test_sementes_do_arquivo_sao_confirmadas_e_tem_origem() -> None:
    lista = varredura.sementes()
    assert len(lista) >= 40
    enderecos = [s["endereco"] for s in lista]
    assert len(set(enderecos)) == len(enderecos)
    for s in lista:
        assert s["plataforma"] in ("tiktok", "youtube") and s["pais"] in ("BR", "US", "GB")
        assert s["origem"] and s["confirmado_em"] == "2026-12-11" and s["nicho"]


def test_sementes_desligadas_pelo_dono_nao_voltam(monkeypatch: pytest.MonkeyPatch) -> None:
    semente = {"endereco": "https://www.tiktok.com/@x", "plataforma": "tiktok", "pais": "BR",
               "nicho": "pet", "origem": "teste"}  # fmt: skip
    monkeypatch.setattr(varredura, "sementes", lambda: [semente])
    with session_scope() as session:
        varredura.garantir_sementes(session)
        p = session.scalar(select(PerfilVigiado))
        p.ativo = False
    with session_scope() as session:
        varredura.garantir_sementes(session)
        assert len(session.scalars(select(PerfilVigiado)).all()) == 1
        assert session.scalar(select(PerfilVigiado.ativo)) is False


# ---------------------------------------------------------------- ranking só de vídeo curto


def test_ranking_de_videos_so_com_curtos_e_por_nicho(sem_sementes: None) -> None:
    agora = datetime.now(UTC)
    itens = [
        fontes.Item(tipo="video", id_externo=f"tiktok:{i}", titulo=t, duracao=d, visualizacoes=v,
                    grupo="https://www.tiktok.com/@a", publicado_em=agora - timedelta(days=5),
                    extra={"plataforma": "tiktok"})
        for i, (t, d, v) in enumerate([
            ("Garrafa térmica", 30, 50000), ("Panela", 40, 1000), ("Copo", 35, 1100),
            ("Mop", 25, 900), ("Pote", 20, 1000), ("Resenha longa de cozinha", 900, 900000),
        ])
    ]  # fmt: skip
    with session_scope() as session:
        session.add(PerfilVigiado(endereco="https://www.tiktok.com/@a", plataforma="tiktok"))
        varredura.gravar(session, "perfis-acompanhados", "BR", itens, "v", agora)
        # vídeo de perfil que não é da inteligência (Mineração de projeto) fica fora
        fora = fontes.Item(tipo="video", id_externo="tiktok:z", titulo="Panela viral",
                           duracao=20, visualizacoes=10**7, grupo="https://outro",
                           extra={"plataforma": "tiktok"})  # fmt: skip
        varredura.gravar(session, "perfis-acompanhados", "BR", [fora], "v", agora)
    rank = sinais.ranking()
    assert all(v["titulo"] != "Panela viral" for v in rank["videos_para_modelar"])
    assert all(v["curto"] for v in rank["videos_para_modelar"])
    assert rank["videos_para_modelar"][0]["titulo"] == "Garrafa térmica"
    assert rank["ideias_em_videos_longos"][0]["titulo"] == "Resenha longa de cozinha"
    assert rank["videos_por_nicho"]["casa e cozinha"][0]["titulo"] == "Garrafa térmica"


# ---------------------------------------------------------------- catálogo


def test_text_market_entra_pelo_catalogo() -> None:
    campeao = catalog.choose("text.market")
    assert campeao.id == "mercado-montagem"
    ia = catalog.choose("text.market", "openai-mercado")
    provedor = get_provider(ia.provider)
    assert provedor.metered and callable(provedor.estimate_cost)
    assert ia.raw["custo"]["tipo"] == "pago"
    assert json.dumps(ia.raw)  # entrada legível
