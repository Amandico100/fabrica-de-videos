"""Rodada 4 (inteligência): correções da revisão independente (R5, R7, R8, R12) e pedidos do
painel (deixar de seguir perfil, nichos novos, sugestão com ação, resumo da tela inicial).

Sem internet: as respostas são gravadas e o yt-dlp é dublê.
"""

from __future__ import annotations

import json
import threading
from datetime import UTC, datetime, timedelta

import pytest
from fastapi.testclient import TestClient

from fabrica.api import app
from fabrica.db import session_scope
from fabrica.integracoes import segredos
from fabrica.inteligencia import fontes, sinais, sugestoes, varredura
from fabrica.inteligencia.modelos import PerfilVigiado, Varredura
from fabrica.inteligencia.nichos import BUSCAS_POR_NICHO, nicho_de

AGORA = datetime.now(UTC)


def _gravar(itens: list[fontes.Item], fonte: str, quando: datetime, pais: str = "BR",
            nicho_do_grupo: dict[str, str] | None = None) -> None:  # fmt: skip
    with session_scope() as session:
        varredura.gravar(session, fonte, pais, itens, "var_teste", quando, nicho_do_grupo)


def _busca(chave: str, titulo: str, pos: int) -> fontes.Item:
    return fontes.Item(tipo="busca", id_externo=f"increasedSearchGrowthTrends:{chave}",
                       titulo=titulo, posicao=pos, link=f"https://lista.mercadolivre.com.br/{chave}",
                       categoria="buscas que mais cresceram (Mercado Livre)",
                       extra={"lista": "increasedSearchGrowthTrends"})  # fmt: skip


def _video(perfil: str, i: int, views: int, *, dias_no_ar: int = 10) -> fontes.Item:
    return fontes.Item(tipo="video", id_externo=f"tiktok:{perfil}{i}",
                       titulo=f"Achadinho de cozinha {i}", autor=perfil,
                       link=f"https://www.tiktok.com/@{perfil}/video/{i}", visualizacoes=views,
                       publicado_em=AGORA - timedelta(days=dias_no_ar + i), duracao=20.0,
                       grupo=f"https://www.tiktok.com/@{perfil}",
                       categoria="vídeos de perfil acompanhado (tiktok)")  # fmt: skip


def _seguir(endereco: str, nicho: str = "casa e cozinha") -> str:
    return varredura.vigiar(endereco, nicho=nicho)


@pytest.fixture(autouse=True)
def sem_sementes(monkeypatch):
    monkeypatch.setattr(varredura, "sementes", lambda: [])


@pytest.fixture
def api() -> TestClient:
    return TestClient(app)


# ---------------------------------------------------------------- R5


def test_r5_chave_da_shopee_tem_um_nome_so():
    assert fontes.SHOPEE_CHAVES == ("SHOPEE_AFILIADO_APP_ID", "SHOPEE_AFILIADO_SECRET")
    assert set(fontes.SHOPEE_CHAVES) <= set(segredos.CHAVES_DE_SERVICO)
    ajuda = fontes.por_id("shopee-afiliado-api").limite
    assert "SHOPEE_AFILIADO_SECRET" in ajuda and "SEGREDO" not in ajuda


# ---------------------------------------------------------------- R7


def test_r7_produto_que_nao_veio_na_ultima_leitura_sai_do_ranking():
    _gravar([_busca("garrafa", "garrafa termica", 1), _busca("panela", "panela eletrica", 2)],
            "mercadolivre-tendencias", AGORA - timedelta(days=20))  # fmt: skip
    _gravar([_busca("panela", "panela eletrica", 1)], "mercadolivre-tendencias", AGORA)
    rank = sinais.ranking()
    titulos = [p["titulo"] for p in rank["produtos_em_alta"]]
    assert "panela eletrica" in titulos and "garrafa termica" not in titulos
    assert rank["sairam_do_ranking"] == 1


def test_r7_video_de_perfil_lido_no_rodizio_continua_valendo():
    # perfil A lido há 3 dias (rodízio), perfil B lido hoje: os dois valem
    _gravar([_video("a", 0, 9000), _video("a", 1, 100)], "perfis-acompanhados",
            AGORA - timedelta(days=3))  # fmt: skip
    _gravar([_video("b", 0, 500)], "perfis-acompanhados", AGORA)
    # vídeo antigo do perfil B que não veio na leitura de hoje sai
    _gravar([_video("b", 5, 800)], "perfis-acompanhados", AGORA - timedelta(days=6))
    _seguir("https://www.tiktok.com/@a")
    _seguir("https://www.tiktok.com/@b")
    descobertas, fotos = sinais._carregar()
    valem, sairam = sinais.ainda_valem(descobertas, fotos)
    links = {d.link for d in valem}
    assert "https://www.tiktok.com/@a/video/0" in links
    assert "https://www.tiktok.com/@b/video/0" in links
    assert "https://www.tiktok.com/@b/video/5" not in links and sairam == 1


# ---------------------------------------------------------------- R8


def test_r8_ganho_de_visualizacoes_e_por_dia_desde_a_leitura_anterior():
    _seguir("https://www.tiktok.com/@a")
    antes = AGORA - timedelta(days=4)
    _gravar([_video("a", 0, 10000), _video("a", 1, 100), _video("a", 2, 120)],
            "perfis-acompanhados", antes)  # fmt: skip
    _gravar([_video("a", 0, 50000), _video("a", 1, 110), _video("a", 2, 130)],
            "perfis-acompanhados", AGORA)  # fmt: skip
    videos = sinais.ranking()["videos_para_modelar"]
    topo = next(v for v in videos if v["link"].endswith("/video/0"))
    nomes = {n["nome"]: n["valor"] for n in topo["numeros"]}
    assert nomes[f"visualizações a mais desde {antes.date().isoformat()}"] == 40000
    assert nomes[f"visualizações a mais por dia desde {antes.date().isoformat()}"] == 10000
    assert f"+10.000 visualizações por dia, desde {antes.strftime('%d/%m')}" in topo["motivo"]
    assert "em 1 dia" not in topo["motivo"]


# ---------------------------------------------------------------- R12


def test_r12_perfil_que_trava_e_pulado_e_os_outros_seguem(monkeypatch):
    liberar = threading.Event()

    def listar(endereco: str, plataforma: str, limite: int, detalhar: bool = False) -> dict:
        if "travado" in endereco:
            liberar.wait(10)  # simula yt-dlp preso
            return {"videos": []}
        return {"perfil": {}, "videos": [{"id_externo": "1", "endereco": endereco + "/video/1",
                                          "titulo": "x", "visualizacoes": 10}]}

    monkeypatch.setattr(fontes, "_listar_pelo_catalogo", listar)
    monkeypatch.setattr(fontes, "TEMPO_MAXIMO_POR_PERFIL_S", 0.2)
    rede = fontes.Rede(pausa_s=0)
    ctx = fontes.Contexto(rede=rede, perfis=[
        {"endereco": "https://www.tiktok.com/@travado", "plataforma": "tiktok", "pais": "BR"},
        {"endereco": "https://www.tiktok.com/@bom", "plataforma": "tiktok", "pais": "BR"},
    ])  # fmt: skip
    try:
        itens = fontes._coletar_perfis(ctx, "BR")
    finally:
        liberar.set()
    assert len(itens) == 1
    assert "passou de" in ctx.resultado_perfis["https://www.tiktok.com/@travado"]
    assert ctx.resultado_perfis["https://www.tiktok.com/@bom"] == ""


# ---------------------------------------------------------------- B1: deixar de seguir


def test_b1_deixar_de_seguir_some_da_lista_da_varredura_e_do_ranking(api):
    pid = api.post("/api/inteligencia/perfis",
                   json={"endereco": "https://www.tiktok.com/@a", "nicho": "pet"}).json()["id"]
    _seguir("https://www.tiktok.com/@b")
    _gravar([_video("a", 0, 9000), _video("a", 1, 100)], "perfis-acompanhados", AGORA)
    assert any(v["autor"] == "a" for v in sinais.ranking()["videos_para_modelar"])
    r = api.delete(f"/api/inteligencia/perfis/{pid}")
    assert r.status_code == 200 and r.json()["removido"] is True
    assert pid not in [p["id"] for p in api.get("/api/inteligencia/perfis").json()]
    with session_scope() as session:
        enderecos = [p["endereco"] for p in varredura.perfis_para_varrer(session, todos=True)]
        assert enderecos == ["https://www.tiktok.com/@b"]
        assert session.get(PerfilVigiado, pid) is not None  # o histórico fica
    assert not any(v["autor"] == "a" for v in sinais.ranking()["videos_para_modelar"])
    assert api.delete(f"/api/inteligencia/perfis/{pid}").status_code == 404
    assert api.delete("/api/inteligencia/perfis/pvg_nao_existe").status_code == 404
    # seguir de novo reativa
    api.post("/api/inteligencia/perfis", json={"endereco": "https://www.tiktok.com/@a"})
    assert pid in [p["id"] for p in api.get("/api/inteligencia/perfis").json()]


def test_b1_semente_removida_nao_volta_sozinha(monkeypatch, api):
    semente = {"endereco": "https://www.tiktok.com/@semente", "plataforma": "tiktok",
               "pais": "BR", "nicho": "pet"}  # fmt: skip
    monkeypatch.setattr(varredura, "sementes", lambda: [semente])
    perfis = api.get("/api/inteligencia/perfis").json()
    assert api.delete(f"/api/inteligencia/perfis/{perfis[0]['id']}").status_code == 200
    assert api.get("/api/inteligencia/perfis").json() == []


# ---------------------------------------------------------------- B4: nichos novos


@pytest.mark.parametrize(("texto", "nicho"), [
    ("Biquíni cortininha com bojo", "moda praia"),
    ("Saída de praia crochê", "moda praia"),
    ("Legging academia cintura alta", "moda fitness"),
    ("Conjunto roupa de academia feminino", "moda fitness"),
    ("Vestido plus size longo", "moda plus size"),
    ("Arranhador para gato com casinha", "pet"),
    ("Tapete higiênico para cachorro", "pet"),
    ("Mamadeira anticólica 240ml", "bebê e infantil"),
    ("Enxoval de bebê completo", "bebê e infantil"),
])  # fmt: skip
def test_b4_nichos_que_o_dono_quer_escolher(texto, nicho):
    assert nicho_de(texto) == nicho


def test_b4_promocao_de_maio_nao_vira_moda_praia():
    assert nicho_de("promoção de maio") != "moda praia"


def test_b4_buscas_e_sementes_cobrem_os_nichos_novos():
    novos = ("moda praia", "moda fitness", "moda plus size", "pet", "bebê e infantil")
    assert set(novos) <= set(BUSCAS_POR_NICHO)
    for nicho in novos:
        for termo in BUSCAS_POR_NICHO[nicho]["BR"]:
            assert termo in fontes.CONSULTAS_PADRAO["BR"]
    sementes = json.loads(varredura.ARQUIVO_SEMENTES.read_text(encoding="utf-8"))
    enderecos = [s["endereco"] for s in sementes]
    assert len(enderecos) == len(set(enderecos))  # sem repetição
    for nicho in novos:
        do_nicho = [s for s in sementes if s["nicho"] == nicho]
        assert do_nicho, nicho
        assert all(s.get("confirmado_em") for s in do_nicho)  # só entra semente conferida


# ---------------------------------------------------------------- B5: sugestão vira ação


def _sinais_variados() -> None:
    _seguir("https://www.tiktok.com/@a")
    _gravar([_video("a", 0, 90000), _video("a", 1, 1000), _video("a", 2, 1100),
             _video("a", 3, 900), _video("a", 4, 1000)], "perfis-acompanhados", AGORA)
    _gravar([fontes.Item(tipo="produto", id_externo="P1", titulo="Garrafa Térmica Inox 1L",
                         categoria="TikTok Shop mais vendidos", posicao=1, preco=59.9,
                         moeda="R$", link="https://loja/p1", vendas_estimadas=1200,
                         evidencia="estimado pela fonte")],
            "cruvalytics-tiktok-shop", AGORA)  # fmt: skip
    _gravar([_busca("garrafa", "garrafa termica", 1)], "mercadolivre-tendencias", AGORA)


def test_b5_cada_sugestao_traz_a_acao_pronta_para_o_botao():
    _sinais_variados()
    rank = sinais.ranking()
    produto = next(p for p in rank["produtos_em_alta"] if p["tipo"] == "produto")
    assert produto["acao"]["tipo"] == "criar_oferta"
    assert produto["acao"]["preco"] == 59.9 and produto["acao"]["link"] == "https://loja/p1"
    assert produto["acao"]["vendas_30_dias"] == 1200
    assert produto["acao"]["vendas_rotulo"] == "estimado pela fonte"
    busca = next(p for p in rank["produtos_em_alta"] if p["tipo"] == "busca")
    assert busca["acao"]["tipo"] == "criar_oferta" and "busca em alta" in busca["acao"][
        "observacao"]  # fmt: skip
    video = rank["videos_para_modelar"][0]
    assert video["acao"]["tipo"] == "modelar_video"
    assert video["acao"]["url"] == video["link"] and video["acao"]["duracao_s"] == 20.0
    nicho = rank["nichos_sugeridos"][0]
    assert nicho["acao"] == {"tipo": "criar_projeto", "nicho": nicho["nicho"],
                             "formato": nicho["formato"], "paises": nicho["paises"]}
    s = sugestoes.sugerir()  # montagem grátis
    assert s["sugestoes"] and all("acao" in x for x in s["sugestoes"])
    assert s["sugestoes"][0]["acao"]["tipo"] == "criar_projeto"


# ---------------------------------------------------------------- B6: resumo


def test_b6_resumo_da_tela_inicial(api):
    vazio = api.get("/api/inteligencia/resumo").json()
    assert vazio["nichos"] == [] and vazio["ultima_varredura"] is None
    assert vazio["fontes"]["funcionando"] == 0 and vazio["fontes"]["esperando_chave"] >= 1
    _sinais_variados()
    with session_scope() as session:
        session.add(Varredura(situacao="pronta", terminada_em=AGORA, resultado={
            "google-trends:BR": {"situacao": "ok"}, "mercadolivre-tendencias:BR":
            {"situacao": "ok"}, "cruvalytics-tiktok-shop:BR": {"situacao": "barrado"},
            "perfis-acompanhados:BR": {"situacao": "ok"}, "youtube-busca:BR":
            {"situacao": "erro"}}))  # fmt: skip
    r = api.get("/api/inteligencia/resumo").json()
    assert len(r["nichos"]) <= 3 and len(r["produtos"]) <= 5 and len(r["videos"]) <= 5
    assert r["nichos"] and r["produtos"] and r["videos"]
    for grupo in ("nichos", "produtos", "videos"):
        for item in r[grupo]:
            assert item["motivo"] and item["acao"]["tipo"]
    assert r["produtos"][0]["tipo"] == "produto"  # produto vem antes de busca
    assert r["ultima_varredura"]["situacao"] == "pronta"
    f = r["fontes"]
    assert f["funcionando"] == 3 and f["barradas"] >= 1 and f["com_erro"] == 1
    assert {"id", "nome", "situacao"} <= set(f["detalhe"][0])
