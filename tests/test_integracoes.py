"""Redes ligadas ao painel: leitura pública, série no tempo, publicação com aprovação,
portas (Upload-Post, YouTube oficial, manual), marcos e vendas de afiliado.

Nada aqui fala com a internet: o yt-dlp e o HTTP são dublês. E nada é publicado: o
transporte de verdade se recusa a rodar dentro do pytest (há um teste disso).
"""

from __future__ import annotations

import json
import shutil
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from fabrica import contas
from fabrica.db import Evidence, Job, Project, Status, session_scope
from fabrica.integracoes import metricas, publica, segredos, servico, vendas
from fabrica.integracoes.base import IntegracaoErro, PedidoPublicacao, transporte_real
from fabrica.integracoes.modelos import MedidaPublicacao, Publicacao
from fabrica.integracoes.uploadpost import UploadPost
from fabrica.integracoes.youtube import YouTubeOficial, concluir_autorizacao, link_de_autorizacao

AGORA = datetime(2026, 12, 11, 12, 0, tzinfo=UTC)


# ---------------------------------------------------------------- dublês


class Resposta:
    def __init__(self, status: int = 200, corpo: Any = None, headers: dict | None = None):
        self.status_code = status
        self._corpo = corpo if corpo is not None else {}
        self.headers = headers or {}
        self.text = json.dumps(self._corpo)

    def json(self) -> Any:
        return self._corpo


class Dubles:
    """Transporte HTTP falso: responde pela primeira regra (método, trecho da url) que bater."""

    def __init__(self, regras: list[tuple[str, str, Any]]):
        self.regras = regras
        self.chamadas: list[tuple[str, str, dict]] = []

    def __call__(self, metodo: str, url: str, **kwargs: Any) -> Resposta:
        self.chamadas.append((metodo, url, kwargs))
        for m, trecho, resposta in self.regras:
            if m == metodo and trecho in url:
                return resposta(kwargs) if callable(resposta) else resposta
        raise AssertionError(f"chamada inesperada {metodo} {url}")


class YdlFalso:
    def __init__(self, paginas: dict[str, dict], log: list[str]):
        self.paginas, self.log = paginas, log

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False

    def extract_info(self, url: str, download: bool = False) -> dict:
        self.log.append(url)
        if url not in self.paginas:
            raise RuntimeError("ERROR: Unable to extract data")
        return self.paginas[url]


@pytest.fixture
def ydl(monkeypatch):
    paginas: dict[str, dict] = {}
    log: list[str] = []
    monkeypatch.setattr(publica, "_youtube_dl", lambda opts: YdlFalso(paginas, log))
    monkeypatch.setattr(publica, "PAUSA_S", 0)
    monkeypatch.setattr(servico, "fabricar_leitor",
                        lambda conta, config: publica.LeitorPublico(
                            conta.rede, conta.arroba, config.get("endereco_perfil"), pausa_s=0))
    return paginas, log


def _projeto(slug: str = "casa") -> str:
    with session_scope() as session:
        p = Project(slug=slug, name="Casa e cozinha")
        session.add(p)
        session.flush()
        return p.id


def _conta(rede: str = "tiktok", arroba: str = "@achados", limite: int = 2,
           slug: str = "casa") -> str:  # fmt: skip
    with session_scope() as session:
        from fabrica import services

        projeto = services.get_project(session, slug)
        return contas.criar(session, projeto, {"rede": rede, "arroba": arroba,
                                               "limite_dia": limite}).id


def _trabalho(project_id: str, *, status: str = Status.DONE, params: dict | None = None) -> str:
    with session_scope() as session:
        job = Job(project_id=project_id, recipe="produto_narrado", status=status,
                  params=params or {})  # fmt: skip
        session.add(job)
        session.flush()
        return job.id


@pytest.fixture
def video(monkeypatch, tmp_path, clipe_sintetico) -> dict[str, str]:
    """O vídeo entregue de qualquer trabalho é o clipe sintético; a evidência é ajustável."""
    estado = {"evidencia": Evidence.GENERATIVE}
    caminho = tmp_path / "entregue.mp4"
    shutil.copy2(clipe_sintetico, caminho)
    monkeypatch.setattr(servico, "_video_do_trabalho",
                        lambda session, job: (caminho, estado["evidencia"]))
    return estado


# ---------------------------------------------------------------- segurança


def test_transporte_de_verdade_se_recusa_dentro_do_teste():
    with pytest.raises(IntegracaoErro, match="dublê"):
        transporte_real("GET", "https://api.upload-post.com/api/uploadposts/me")


def test_integracao_recusa_token_e_senha_no_banco():
    _projeto()
    conta_id = _conta()
    with session_scope() as session, pytest.raises(Exception, match="não guarda senha"):
        servico.configurar(session, conta_id, {"config": {"access_token": "abc"}})
    with session_scope() as session, pytest.raises(Exception, match="porta"):
        servico.configurar(session, conta_id, {"porta": "youtube"})  # tiktok não usa essa


def test_segredo_da_conta_fica_em_dados_e_a_api_so_mostra_presenca(monkeypatch):
    _projeto()
    conta_id = _conta(rede="youtube", arroba="@canal")
    monkeypatch.setenv("YOUTUBE_CLIENT_ID", "cliente-123")
    monkeypatch.setenv("YOUTUBE_CLIENT_SECRET", "segredo-456")
    segredos.guardar(conta_id, "youtube_refresh_token", "rt-muito-secreto-789")
    arquivo = segredos._arquivo()
    assert arquivo.parts[-3:] == ("dados", "segredos", "integracoes.json")
    import fabrica.api as api_mod

    api = TestClient(api_mod.app)
    assert api.put(f"/api/contas/{conta_id}/integracao", json={"porta": "youtube"}).status_code \
        == 200  # fmt: skip
    for resposta in (api.get(f"/api/contas/{conta_id}/integracao"),
                     api.get("/api/integracoes/redes")):  # fmt: skip
        texto = resposta.text
        assert "rt-muito-secreto-789" not in texto and "segredo-456" not in texto
    corpo = api.get(f"/api/contas/{conta_id}/integracao").json()
    assert corpo["estado"] == "ligada" and corpo["autorizacao_guardada"] == {
        "youtube_refresh_token": True}
    assert api.get("/api/integracoes/redes").json()["chaves"]["YOUTUBE_CLIENT_SECRET"] is True
    assert segredos.limpar_texto("erro rt-muito-secreto-789 x") == "erro *** x"


# ---------------------------------------------------------------- leitura pública


def _tiktok(paginas: dict, views: list[int]) -> None:
    paginas["https://www.tiktok.com/@achados"] = {"_type": "playlist", "entries": [
        {"id": f"7{i}", "url": f"https://www.tiktok.com/@achados/video/7{i}",
         "title": f"vídeo {i}", "view_count": v, "like_count": v // 10, "comment_count": 3,
         "timestamp": (AGORA - timedelta(days=i + 1)).timestamp()}
        for i, v in enumerate(views)]}  # fmt: skip


def test_leitura_publica_guarda_serie_no_tempo(ydl):
    paginas, _ = ydl
    _projeto()
    conta_id = _conta()
    _tiktok(paginas, [1000, 2000, 500, 800, 900, 30000])
    r1 = servico.sincronizar_conta(conta_id)
    assert r1["ok"] and r1["lidos"] == 6 and r1["porta"] == "publica"
    _tiktok(paginas, [1500, 2100, 600, 850, 950, 41000])
    servico.sincronizar_conta(conta_id)
    with session_scope() as session:
        pubs = session.query(Publicacao).filter_by(conta_id=conta_id).all()
        assert len(pubs) == 6 and {p.origem for p in pubs} == {"descoberta"}
        assert session.query(MedidaPublicacao).count() == 12  # duas leituras por vídeo
        numeros = servico.numeros_da_conta(session, servico.obter_conta(session, conta_id))
    assert numeros["mediana_visualizacoes"] == 1225.0
    estourado = next(p for p in numeros["publicacoes"] if p["id_externo"] == "75")
    assert estourado["visualizacoes"] == 41000
    assert estourado["leitura"]["vezes_a_mediana"] == pytest.approx(33.47, abs=0.01)


def test_youtube_lista_rasa_sem_numeros_le_cada_video(ydl):
    paginas, log = ydl
    _projeto()
    conta_id = _conta(rede="youtube", arroba="@canal")
    paginas["https://www.youtube.com/@canal/shorts"] = {"entries": [
        {"id": "abc123", "url": "https://www.youtube.com/shorts/abc123", "title": "s1"}]}
    paginas["https://www.youtube.com/shorts/abc123"] = {
        # o detalhe volta com outro endereço (watch?v=): casa pelo id (achado no teste real)
        "id": "abc123", "webpage_url": "https://www.youtube.com/watch?v=abc123", "title": "s1",
        "view_count": 4321, "like_count": 50, "comment_count": 2, "upload_date": "20261209"}
    r = servico.sincronizar_conta(conta_id)
    assert r["ok"] and r["lidos"] == 1
    assert log == ["https://www.youtube.com/@canal/shorts", "https://www.youtube.com/shorts/abc123"]
    with session_scope() as session:
        assert session.query(MedidaPublicacao).one().visualizacoes == 4321
        assert session.query(Publicacao).one().endereco == "https://www.youtube.com/shorts/abc123"


def test_instagram_sem_lista_publica_le_os_links_colados(ydl):
    paginas, _ = ydl
    _projeto()
    conta_id = _conta(rede="instagram", arroba="achados.casa")
    link = "https://www.instagram.com/reel/Cabc123/"
    paginas[link] = {"id": "Cabc123", "webpage_url": link, "view_count": 777,
                     "like_count": 70}  # fmt: skip
    with session_scope() as session:
        pub = servico.registrar(session, conta_id, link)
        assert pub.id_externo == "Cabc123"
    r = servico.sincronizar_conta(conta_id)  # a lista do perfil falha; o link colado é lido
    assert r["erro"] == "" and r["lidos"] == 1
    with session_scope() as session:
        assert session.query(Publicacao).count() == 1
        assert session.query(MedidaPublicacao).one().visualizacoes == 777


def test_kwai_nao_tem_leitura_e_aceita_numero_digitado(ydl):
    _projeto()
    conta_id = _conta(rede="kwai", arroba="@achados")
    with session_scope() as session:
        sit = servico.situacao(session, servico.obter_conta(session, conta_id))
        assert sit["porta"] == "manual" and sit["pode_ler"] is False
        pub = servico.registrar(session, conta_id, "https://www.kwai.com/@achados/video/123")
        servico.anotar_numeros(session, pub.id, {"visualizacoes": 5400, "curtidas": 80})
        with pytest.raises(Exception, match="número inteiro"):
            servico.anotar_numeros(session, pub.id, {"visualizacoes": "muitas"})
        assert servico.serie_dict(session, pub.id)[0]["fonte"] == "digitado"


def test_link_de_outra_rede_e_recusado():
    _projeto()
    conta_id = _conta()
    with session_scope() as session, pytest.raises(Exception, match="é do youtube"):
        servico.registrar(session, conta_id, "https://www.youtube.com/shorts/abc")


def test_id_do_endereco():
    assert servico.id_do_endereco("https://www.tiktok.com/@a/video/7123?lang=pt") == "7123"
    assert servico.id_do_endereco("https://www.instagram.com/reel/Cxyz_9/") == "Cxyz_9"
    assert servico.id_do_endereco("https://www.youtube.com/watch?v=abc") == "abc"
    assert servico.id_do_endereco("https://youtu.be/abc") == "abc"
    assert servico.id_do_endereco("https://vm.tiktok.com/ZMabc/") is None


# ---------------------------------------------------------------- marcos


def test_marcos_promissor_e_vencedor_em_reais():
    pub = AGORA - timedelta(days=8)
    serie = [(pub + timedelta(hours=24), 900), (pub + timedelta(hours=70), 4000),
             (pub + timedelta(hours=168), 9000)]  # fmt: skip
    leitura = metricas.avaliar(visualizacoes=9000, publicado_em=pub, serie=serie,
                               mediana_conta=1000, medianas_marco={"24h": 1000},
                               comissao_brl=45.0, mediana_comissao_por_mil=3.0, agora=AGORA)
    assert leitura.marcos["24h"]["como"] == "medido"
    assert leitura.selo_24h == "gancho_bom"  # 900 ≥ 70% de 1000
    assert leitura.marcos["72h"]["como"] == "medido"  # 70 h está dentro da folga
    assert leitura.selo_72h == "promissor"  # 4000 ≥ 3 × 1000
    assert leitura.comissao_por_mil == 5.0 and leitura.selo_7d == "vencedor"
    sem_venda = metricas.avaliar(visualizacoes=9000, publicado_em=pub, serie=serie,
                                 mediana_conta=1000, medianas_marco={}, comissao_brl=None,
                                 mediana_comissao_por_mil=None, agora=AGORA)
    assert sem_venda.selo_7d == "sem_vendas_ligadas"


def test_marco_interpolado_e_ainda_nao_chegou():
    pub = AGORA - timedelta(hours=50)
    serie = [(pub + timedelta(hours=10), 100), (pub + timedelta(hours=40), 400)]
    v = metricas.valor_no_marco(pub, serie, "24h", AGORA)
    assert v.como == "interpolado" and v.visualizacoes == 240.0
    assert metricas.valor_no_marco(pub, serie, "72h", AGORA).como == "ainda_nao"
    assert metricas.mediana([10, None, 20]) is None  # menos de 5 vídeos: sem régua


# ---------------------------------------------------------------- publicação


def _ligar_uploadpost(conta_id: str) -> None:
    with session_scope() as session:
        servico.configurar(session, conta_id, {"porta": "uploadpost"})


def _upload_dubles(estado_rede: dict | None = None) -> Dubles:
    conectado = {"profile": {"social_accounts": estado_rede or {"tiktok": {"handle": "@a"}}}}

    def _upload(kwargs: dict) -> Resposta:
        return Resposta(200, {"success": True, "request_id": "req-1"})

    return Dubles([
        ("GET", "/api/uploadposts/users/", Resposta(200, conectado)),
        ("POST", "/api/upload", _upload),
        ("GET", "/api/uploadposts/status", Resposta(200, {"results": {"tiktok": {
            "success": True, "url": "https://www.tiktok.com/@a/video/999",
            "platform_post_id": "999"}}})),
        ("GET", "/api/uploadposts/post-analytics/cached", Resposta(200, {"posts": [
            {"platform_post_id": "999", "url": "https://www.tiktok.com/@a/video/999",
             "published_at": "2026-12-11T10:00:00Z",
             "post_metrics": {"views": 1200, "likes": 99, "shares": 7}}]})),
    ])  # fmt: skip


def test_publicar_exige_aprovacao_respeita_limite_e_leva_selo(monkeypatch, video):
    monkeypatch.setenv("UPLOAD_POST_API_KEY", "chave-up-123456")
    project_id = _projeto()
    conta_id = _conta(limite=1)
    _ligar_uploadpost(conta_id)
    rede = _upload_dubles()
    job1, job2 = _trabalho(project_id), _trabalho(project_id)
    with session_scope() as session:
        pub = servico.pedir(session, job_id=job1, conta_id=conta_id, legenda="Mop que gira",
                            hashtags=["casa"], link="https://s.shopee.com.br/x")  # fmt: skip
        assert pub.estado == "aguardando_aprovacao" and pub.selo_ia is True
        pub_id = pub.id
    with pytest.raises(servico.EstadoInvalido, match="aprovação"):
        servico.enviar(pub_id, transporte=rede)
    assert not [c for c in rede.chamadas if c[0] == "POST"]  # nada saiu sem aprovação
    with session_scope() as session:
        servico.aprovar(session, pub_id)
    enviada = servico.enviar(pub_id, transporte=rede)
    assert enviada["estado"] == "enviada" and enviada["id_pedido"] == "req-1"
    campos = dict(next(c for c in rede.chamadas if c[1].endswith("/api/upload"))[2]["data"])
    assert campos["is_aigc"] == "true" and campos["brand_content_toggle"] == "true"
    assert campos["post_mode"] == "DIRECT_POST" and campos["user"] == "casa"
    assert "#publi" in campos["description"] and "https://s.shopee.com.br/x" in campos[
        "description"]  # fmt: skip
    # limite de 1 por dia: o segundo vídeo não sai hoje
    with session_scope() as session:
        segundo = servico.pedir(session, job_id=job2, conta_id=conta_id)
        servico.aprovar(session, segundo.id)
        segundo_id = segundo.id
    with pytest.raises(servico.EstadoInvalido, match="limite por dia"):
        servico.enviar(segundo_id, transporte=rede)
    # a sincronização acompanha o envio e traz o link e os números
    r = servico.sincronizar_conta(conta_id, transporte=rede)
    assert r["ok"], r
    with session_scope() as session:
        p = session.get(Publicacao, pub_id)
        assert p.estado == "publicada" and p.id_externo == "999"
        assert session.query(MedidaPublicacao).filter_by(publicacao_id=pub_id).one(
        ).visualizacoes == 1200  # fmt: skip


def test_video_simulado_ou_nao_pronto_nunca_e_publicado(video):
    project_id = _projeto()
    conta_id = _conta()
    with session_scope() as session, pytest.raises(servico.EstadoInvalido, match="pronto"):
        servico.pedir(session, job_id=_trabalho(project_id, status=Status.RUNNING),
                      conta_id=conta_id)  # fmt: skip
    video["evidencia"] = Evidence.SIMULATED
    with session_scope() as session, pytest.raises(servico.EstadoInvalido, match="SIMULADO"):
        servico.pedir(session, job_id=_trabalho(project_id), conta_id=conta_id)


def test_selo_ia_so_desliga_em_video_sem_ia(video):
    project_id = _projeto()
    conta_id = _conta()
    with session_scope() as session, pytest.raises(Exception, match="selo"):
        servico.pedir(session, job_id=_trabalho(project_id), conta_id=conta_id, selo_ia=False)
    video["evidencia"] = Evidence.DETERMINISTIC
    with session_scope() as session:
        pub = servico.pedir(session, job_id=_trabalho(project_id), conta_id=conta_id,
                            selo_ia=False)  # fmt: skip
        assert pub.selo_ia is False


def test_conta_manual_gera_pasta_pronta(video):
    project_id = _projeto()
    conta_id = _conta(rede="kwai", arroba="@achados")
    job = _trabalho(project_id)
    with session_scope() as session:
        pub = servico.pedir(session, job_id=job, conta_id=conta_id, legenda="Olha isso")
        servico.aprovar(session, pub.id)
        pub_id = pub.id
    pub = servico.enviar(pub_id)
    assert pub["estado"] == "manual"
    pasta = Path(pub["id_pedido"])
    assert (pasta / f"{pub_id}.mp4").is_file()
    texto = (pasta / "legenda.txt").read_text(encoding="utf-8")
    assert "Olha isso" in texto and "Conteúdo feito com IA." in texto and "#publi" in texto
    # o dono posta e cola o link: a mesma publicação vira "publicada"
    with session_scope() as session:
        servico.registrar(session, conta_id, "https://www.kwai.com/@achados/video/55", job_id=job)
        assert session.query(Publicacao).filter_by(job_id=job).count() == 2  # pedido + link


def test_registrar_link_liga_a_campanha_oferta_formato_e_lote(ydl):
    paginas, _ = ydl
    project_id = _projeto()
    conta_id = _conta()
    from fabrica.campanhas import Campanha
    from fabrica.ofertas import Oferta

    with session_scope() as session:
        oferta = Oferta(project_id=project_id, nome="Mop", tipo="produto_fisico")
        session.add(oferta)
        session.flush()
        campanha = Campanha(project_id=project_id, nome="c", oferta_id=oferta.id,
                            formato="produto_narrado")  # fmt: skip
        session.add(campanha)
        session.flush()
        ids = oferta.id, campanha.id
    job = _trabalho(project_id, params={"oferta_id": ids[0], "campanha_id": ids[1],
                                        "lote_producao": "lpr_1"})  # fmt: skip
    link = "https://www.tiktok.com/@achados/video/7001"
    paginas[link] = {"id": "7001", "webpage_url": link, "view_count": 321}
    import fabrica.api as api_mod

    api = TestClient(api_mod.app)
    corpo = api.post("/api/publicacoes", json={"conta_id": conta_id, "endereco": link,
                                               "job_id": job}).json()  # fmt: skip
    assert corpo["campanha_id"] == ids[1] and corpo["oferta_id"] == ids[0]
    assert corpo["formato"] == "produto_narrado" and corpo["lote_id"] == "lpr_1"
    assert corpo["serie"][0]["visualizacoes"] == 321
    por_campanha = api.get("/api/projetos/casa/numeros", params={"por": "campanha"}).json()
    assert por_campanha["grupos"][0]["chave"] == ids[1]
    assert por_campanha["grupos"][0]["visualizacoes"] == 321
    assert api.get(f"/api/trabalhos/{job}/publicacoes").json()[0]["endereco"] == link


# ---------------------------------------------------------------- portas


def test_uploadpost_situacao_e_link_para_conectar(monkeypatch):
    porta = UploadPost("tiktok", "casa", transporte=Dubles([]))
    assert porta.situacao().estado == "precisa_chave"
    monkeypatch.setenv("UPLOAD_POST_API_KEY", "chave-up-123456")
    nao = UploadPost("tiktok", "casa", transporte=Dubles([
        ("GET", "/users/casa", Resposta(404, {"message": "Profile not found"}))]))
    assert nao.situacao().estado == "precisa_autorizar"
    sem_tiktok = UploadPost("tiktok", "casa", transporte=Dubles([
        ("GET", "/users/casa", Resposta(200, {"profile": {"social_accounts": {"tiktok": None}}}))
    ]))  # fmt: skip
    assert sem_tiktok.situacao().estado == "precisa_autorizar"
    rede = Dubles([
        ("POST", "/users/generate-jwt", Resposta(200, {"access_url": "https://app.x/c?t=1"})),
        ("POST", "/api/uploadposts/users", Resposta(409, {"message": "exists"})),
    ])  # fmt: skip
    assert UploadPost("tiktok", "casa", transporte=rede).link_para_conectar() == \
        "https://app.x/c?t=1"  # fmt: skip
    jwt = next(c for c in rede.chamadas if "generate-jwt" in c[1])[2]["json"]
    assert jwt["platforms"] == ["tiktok"] and jwt["username"] == "casa"
    assert rede.chamadas[0][2]["headers"]["Authorization"] == "Apikey chave-up-123456"


def test_uploadpost_campos_por_rede(tmp_path):
    pedido = PedidoPublicacao(video=tmp_path / "v.mp4", legenda="Oi", hashtags=["#casa"],
                              horario=datetime(2026, 12, 13, 21, 0, tzinfo=UTC))  # fmt: skip
    yt = dict(UploadPost("youtube", "p", transporte=Dubles([])).campos(pedido))
    assert yt["containsSyntheticMedia"] == "true" and yt["scheduled_date"].startswith(
        "2026-12-13T21:00")  # fmt: skip
    ig = dict(UploadPost("instagram", "p", transporte=Dubles([])).campos(pedido))
    assert ig["is_ai_generated"] == "true" and ig["media_type"] == "REELS"
    fb = dict(UploadPost("facebook", "p", facebook_page_id="123",
                         transporte=Dubles([])).campos(pedido))  # fmt: skip
    assert fb["facebook_is_ai_generated"] == "true" and fb["facebook_page_id"] == "123"
    rascunho = dict(UploadPost("tiktok", "p", transporte=Dubles([])).campos(
        PedidoPublicacao(video=tmp_path / "v.mp4", rascunho=True)))  # fmt: skip
    assert rascunho["post_mode"] == "MEDIA_UPLOAD"
    with pytest.raises(IntegracaoErro, match="pasta pronta"):
        UploadPost("kwai", "p", transporte=Dubles([]))


def test_youtube_oficial_autoriza_publica_short_com_selo_e_le_numeros(monkeypatch, tmp_path):
    monkeypatch.setenv("YOUTUBE_CLIENT_ID", "cli")
    monkeypatch.setenv("YOUTUBE_CLIENT_SECRET", "seg")
    link = link_de_autorizacao("cta_1")
    assert "access_type=offline" in link and "youtube.upload" in link
    estado = link.split("state=")[1]
    troca = Dubles([("POST", "oauth2.googleapis.com/token",
                     Resposta(200, {"refresh_token": "rt-1", "access_token": "at-1"}))])
    assert concluir_autorizacao(estado, "codigo", troca) == "cta_1"
    with pytest.raises(IntegracaoErro, match="vencido"):
        concluir_autorizacao(estado, "codigo", troca)  # o mesmo link não vale duas vezes
    rede = Dubles([
        ("POST", "oauth2.googleapis.com/token", Resposta(200, {"access_token": "at-2"})),
        ("POST", "upload/youtube/v3/videos",
         Resposta(200, {}, headers={"Location": "https://upload.example/sessao"})),
        ("PUT", "https://upload.example/sessao", Resposta(200, {"id": "vid9", "status": {}})),
        ("GET", "/youtube/v3/videos", Resposta(200, {"items": [{
            "id": "vid9", "snippet": {"title": "t", "publishedAt": "2026-12-11T10:00:00Z"},
            "statistics": {"viewCount": "15", "likeCount": "2"},
            "contentDetails": {"duration": "PT1M5S"}}]})),
    ])  # fmt: skip
    porta = YouTubeOficial("cta_1", "@canal", transporte=rede)
    assert porta.situacao().estado == "ligada"
    arquivo = tmp_path / "v.mp4"
    arquivo.write_bytes(b"0" * 10)
    pedido = PedidoPublicacao(video=arquivo, legenda="Mop incrível", hashtags=["casa"])
    resultado = porta.publicar(pedido)
    assert resultado.estado == "publicada" and resultado.endereco.endswith("/shorts/vid9")
    meta = json.loads(next(c for c in rede.chamadas if "upload/youtube" in c[1])[2]["content"])
    assert meta["status"]["containsSyntheticMedia"] is True
    assert meta["snippet"]["title"].endswith("#shorts")
    agendado = porta.metadados(PedidoPublicacao(video=arquivo, horario=AGORA))
    assert agendado["status"]["privacyStatus"] == "private"
    assert agendado["status"]["publishAt"] == "2026-12-11T12:00:00Z"
    lidos = porta.ler_metricas(["https://www.youtube.com/shorts/vid9"])
    assert lidos[0].visualizacoes == 15 and lidos[0].duracao == 65.0


# ---------------------------------------------------------------- vendas


CSV_SHOPEE = (
    "ID do pedido;Status do pedido;Horário do pedido;Nome do Item;ID do item;"
    "Valor de Compra(R$);Comissão total do pedido(R$);Sub_id1\n"
    "111;Concluído;10/12/2026 14:30:00;Mop giratório;9;R$ 1.049,90;R$ 52,50;{pub}\n"
    "112;Pendente;11/12/2026 09:00;Escova;10;39,90;2,00;\n"
)


def test_importar_csv_da_shopee_liga_venda_ao_video_e_nao_duplica(ydl):
    _projeto()
    conta_id = _conta()
    with session_scope() as session:
        pub = servico.registrar(session, conta_id, "https://www.tiktok.com/@achados/video/71")
        pub_id = pub.id
        from fabrica import services

        projeto = services.get_project(session, "casa")
        r = vendas.importar_csv(session, projeto, "shopee",
                                CSV_SHOPEE.format(pub=pub_id).encode("utf-8"), "pedidos.csv")
        assert r["novas"] == 2 and r["ligadas_a_video"] == 1
        r2 = vendas.importar_csv(session, projeto, "shopee",
                                 CSV_SHOPEE.format(pub=pub_id).encode("cp1252"), "de novo.csv")
        assert r2["novas"] == 0 and r2["atualizadas"] == 2
        lista = vendas.listar(session, projeto)
        mop = next(v for v in lista if v["pedido"] == "111")
        assert mop["valor_brl"] == 1049.9 and mop["comissao_brl"] == 52.5
        numeros = servico.numeros_da_conta(session, servico.obter_conta(session, conta_id))
        assert numeros["publicacoes"][0]["comissao_brl"] == 52.5
        with pytest.raises(Exception, match="salve como CSV"):
            vendas.importar_csv(session, projeto, "shopee", b"PK\x03\x04xx", "r.xlsx")
        with pytest.raises(Exception, match="coluna de comissão"):
            vendas.importar_csv(session, projeto, "shopee", b"a,b\n1,2\n", "x.csv")


def test_importar_vendas_pela_api(ydl):
    _projeto()
    import fabrica.api as api_mod

    api = TestClient(api_mod.app)
    r = api.post("/api/projetos/casa/vendas/importar", data={"plataforma": "tiktok_shop"},
                 files={"arquivo": ("r.csv", b"Order ID,Product name,Commission\nA1,Copo,3.5\n",
                                    "text/csv")})  # fmt: skip
    assert r.status_code == 200 and r.json()["novas"] == 1
    assert api.get("/api/projetos/casa/vendas").json()[0]["comissao_brl"] == 3.5
    soltas = api.get("/api/projetos/casa/numeros").json()["vendas_sem_video"]
    # sem coluna de situação: a comissão é estimativa, não dinheiro confirmado (revisão R4)
    assert soltas == {"quantidade": 1, "comissao_brl": 0.0, "comissao_estimada_brl": 3.5}


def test_shopee_api_assina_o_pedido_e_grava_comissoes(monkeypatch):
    _projeto()
    monkeypatch.setenv("SHOPEE_AFILIADO_APP_ID", "app1")
    monkeypatch.setenv("SHOPEE_AFILIADO_SECRET", "seg1")

    def _responder(kwargs: dict) -> Resposta:
        auth = kwargs["headers"]["Authorization"]
        carimbo = int(auth.split("Timestamp=")[1].split(",")[0])
        esperado = vendas._assinatura("app1", "seg1", carimbo, kwargs["content"])
        assert auth.endswith(f"Signature={esperado}")
        return Resposta(200, {"data": {"conversionReport": {"nodes": [{
            "purchaseTime": 1796900000, "utmContent": "x", "orders": [{
                "orderId": "O1", "orderStatus": "COMPLETED", "items": [{
                    "itemId": 5, "itemName": "Mop", "actualAmount": "99.9",
                    "itemTotalCommission": "9.99"}]}]}],
            "pageInfo": {"hasNextPage": False}}}})  # fmt: skip

    rede = Dubles([("POST", "open-api.affiliate.shopee.com.br", _responder)])
    with session_scope() as session:
        from fabrica import services

        r = vendas.sincronizar_shopee(session, services.get_project(session, "casa"),
                                      desde=AGORA - timedelta(days=7), ate=AGORA,
                                      transporte=rede)  # fmt: skip
    assert r["novas"] == 1


# ---------------------------------------------------------------- API e linha de comando


def test_api_situacao_ligar_desligar_e_sincronizar(ydl):
    paginas, _ = ydl
    _projeto()
    conta_id = _conta()
    _tiktok(paginas, [10, 20])
    import fabrica.api as api_mod

    api = TestClient(api_mod.app)
    lista = api.get("/api/projetos/casa/integracoes").json()
    assert lista[0]["porta"] == "publica" and lista[0]["estado"] == "so_leitura"
    desl = api.put(f"/api/contas/{conta_id}/integracao", json={"ligada": False}).json()
    assert desl["estado"] == "desligada"
    assert api.post(f"/api/contas/{conta_id}/sincronizar").json()["lidos"] == 0
    api.put(f"/api/contas/{conta_id}/integracao", json={"ligada": True})
    assert api.post("/api/projetos/casa/sincronizar").json()[0]["lidos"] == 2
    numeros = api.get(f"/api/contas/{conta_id}/numeros").json()
    assert len(numeros["publicacoes"]) == 2
    pub_id = numeros["publicacoes"][0]["id"]
    detalhe = api.get(f"/api/publicacoes/{pub_id}").json()
    assert len(detalhe["serie"]) == 1 and "leitura" in detalhe
    assert api.post(f"/api/contas/{conta_id}/integracao/conectar").status_code == 400
    assert api.get("/api/publicacoes/pub_naoexiste").status_code == 404
    caminhos = api.get("/api/integracoes/redes").json()["caminhos"]
    assert set(caminhos) >= {"tiktok", "instagram", "facebook", "youtube", "kwai", "shopee"}
    assert api.post("/api/integracoes/agendador", json={"a_cada_horas": 0.1}).status_code == 400


def test_api_pedir_aprovar_enviar(monkeypatch, video):
    monkeypatch.setenv("UPLOAD_POST_API_KEY", "chave-up-123456")
    project_id = _projeto()
    conta_id = _conta()
    _ligar_uploadpost(conta_id)
    import fabrica.api as api_mod
    import fabrica.api_integracoes as rotas

    monkeypatch.setattr(rotas, "transporte", _upload_dubles())
    api = TestClient(api_mod.app)
    job = _trabalho(project_id)
    pub = api.post("/api/publicacoes/pedir", json={"job_id": job, "conta_id": conta_id,
                                                   "horario": "2026-12-20T18:00"}).json()
    assert pub["estado"] == "aguardando_aprovacao" and pub["selo_ia"] is True
    assert api.post(f"/api/publicacoes/{pub['id']}/enviar").status_code == 409
    assert api.get("/api/projetos/casa/publicacoes/pendentes").json()[0]["id"] == pub["id"]
    assert api.post(f"/api/publicacoes/{pub['id']}/aprovar").json()["estado"] == "aprovada"
    enviada = api.post(f"/api/publicacoes/{pub['id']}/enviar").json()
    assert enviada["estado"] == "agendada" and enviada["publicado_em"].startswith("2026-12-20")


def test_cli_redes_sincronizar(ydl):
    from typer.testing import CliRunner

    from fabrica.cli import app

    paginas, _ = ydl
    _projeto()
    _conta()
    _tiktok(paginas, [10, 20, 30])
    saida = CliRunner().invoke(app, ["redes", "sincronizar", "--projeto", "casa"])
    assert saida.exit_code == 0, saida.output
    assert "lidos=3" in saida.output
