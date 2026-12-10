"""Coleta e mineração de vídeos de referência (SPEC-010). Nenhum teste toca a internet:
o `YoutubeDL` é trocado por um falso que devolve páginas montadas aqui."""

from __future__ import annotations

import copy
import shutil
import time
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from yt_dlp.utils import DownloadError

from fabrica import artifacts, catalog, coleta, engine, services
from fabrica.api import app
from fabrica.config import get_settings
from fabrica.db import Job, Perfil, Rights, Source, Status, VideoMinerado, session_scope
from fabrica.media import ffmpeg
from fabrica.providers import get_provider, wavespeed, ytdlp
from fabrica.providers.base import Cap

CANAL = "https://www.youtube.com/@canalteste"
LISTA = CANAL + "/videos"


def _url(i: int) -> str:
    return f"https://www.youtube.com/watch?v=vid{i}"


class Rede:
    """O que o falso YoutubeDL "encontra na internet"."""

    def __init__(self, clipe: Path) -> None:
        self.clipe = clipe
        self.paginas: dict[str, dict[str, Any]] = {}
        self.erro: Exception | None = None
        self.pedidos: list[str] = []
        self.downloads = 0
        self.opcoes: list[dict[str, Any]] = []

    def canal(self, views: list[int | None], *, curtidas: int | None = 7) -> None:
        entradas = [
            {"id": f"vid{i}", "url": _url(i), "title": f"Vídeo {i}", "view_count": v}
            for i, v in enumerate(views)
        ]
        self.paginas[LISTA] = {
            "_type": "playlist", "id": "UCteste", "channel": "Canal Teste",
            "channel_follower_count": 1234, "entries": entradas,
        }  # fmt: skip
        for i, v in enumerate(views):
            self.paginas[_url(i)] = {
                "id": f"vid{i}", "webpage_url": _url(i), "title": f"Vídeo {i}",
                "uploader": "Canal Teste", "duration": 6.0, "view_count": v,
                "like_count": curtidas, "comment_count": None, "upload_date": "20261201",
                "height": 640,
            }  # fmt: skip


class FalsoYDL:
    rede: Rede

    def __init__(self, opts: dict[str, Any]) -> None:
        self.opts = opts
        self.rede.opcoes.append(opts)

    def __enter__(self) -> FalsoYDL:
        return self

    def __exit__(self, *exc: object) -> None:
        return None

    def extract_info(self, url: str, download: bool = False) -> dict[str, Any]:
        self.rede.pedidos.append(url)
        if self.rede.erro is not None:
            raise self.rede.erro
        if url not in self.rede.paginas:
            raise DownloadError(f"ERROR: Unsupported URL: {url}")
        return copy.deepcopy(self.rede.paginas[url])

    def process_ie_result(self, info: dict[str, Any], download: bool = True) -> dict[str, Any]:
        self.rede.downloads += 1
        destino = Path(self.opts["outtmpl"].replace("%(id)s", info["id"]).replace("%(ext)s", "mp4"))
        shutil.copy2(self.rede.clipe, destino)
        return info | {"requested_downloads": [{"filepath": str(destino)}]}


@pytest.fixture
def rede(monkeypatch: pytest.MonkeyPatch, clipe_sintetico: Path) -> Rede:
    estado = Rede(clipe_sintetico)
    FalsoYDL.rede = estado
    monkeypatch.setattr(ytdlp, "_youtube_dl", FalsoYDL)
    monkeypatch.setattr(ytdlp, "PAUSA_ENTRE_VIDEOS_S", 0.0)
    return estado


@pytest.fixture
def projeto() -> str:
    with session_scope() as session:
        services.create_project(session, "Mineração", slug="mineracao")
    return "mineracao"


# ---------------------------------------------------------------- pontuação


def test_pontuacao_pela_mediana_do_perfil():
    notas = coleta.pontuar([(100, None)] * 5 + [(1000, None), (300, None)])
    assert [n.vezes_a_mediana for n in notas] == [1.0] * 5 + [10.0, 3.0]
    assert [n.selo for n in notas] == ["normal"] * 5 + ["estourou", "acima_do_normal"]


def test_menos_de_cinco_videos_conhecidos_nao_compara():
    notas = coleta.pontuar([(100, None), (200, None), (300, None), (400, None), (None, None)])
    assert all(n.vezes_a_mediana is None and n.selo is None for n in notas)
    assert "pelo menos 5" in notas[0].motivo and "(há 4)" in notas[0].motivo


def test_metrica_desconhecida_nao_vira_zero():
    notas = coleta.pontuar([(100, None)] * 5 + [(None, None)])
    # a mediana usa só os 5 conhecidos; o desconhecido fica nulo, com motivo
    assert notas[0].vezes_a_mediana == 1.0
    assert notas[-1].vezes_a_mediana is None and notas[-1].selo is None
    assert notas[-1].motivo == "visualizações não informadas"


def test_classificacao_nos_limites():
    assert coleta.classificar(coleta.VEZES_ESTOUROU) == "estourou"
    assert coleta.classificar(4.99) == "acima_do_normal"
    assert coleta.classificar(coleta.VEZES_ACIMA_DO_NORMAL) == "acima_do_normal"
    assert coleta.classificar(1.99) == "normal"
    assert coleta.classificar(None) is None


def test_visualizacoes_por_dia():
    agora = datetime(2026, 12, 9, tzinfo=UTC)
    notas = coleta.pontuar(
        [(1000, agora - timedelta(days=10)), (1000, agora - timedelta(hours=2)), (1000, None)],
        agora,
    )
    assert notas[0].visualizacoes_por_dia == 100.0
    assert notas[1].visualizacoes_por_dia == 1000.0  # menos de um dia conta como um
    assert notas[2].visualizacoes_por_dia is None  # data não informada


def test_plataforma_pelo_endereco():
    assert coleta.plataforma_de("https://www.youtube.com/@x") == "youtube"
    assert coleta.plataforma_de("https://youtu.be/abc") == "youtube"
    assert coleta.plataforma_de("https://m.youtube.com/watch?v=1") == "youtube"
    assert coleta.plataforma_de("https://www.tiktok.com/@perfil") == "tiktok"
    assert coleta.plataforma_de("https://vm.tiktok.com/ZM123/") == "tiktok"
    assert coleta.plataforma_de("https://www.instagram.com/perfil/") == "instagram"
    assert coleta.plataforma_de("https://vimeo.com/123") == "outro"
    assert coleta.normalizar_endereco(CANAL) == LISTA
    assert coleta.normalizar_endereco(LISTA) == LISTA
    with pytest.raises(coleta.ColetaError, match="não reconhecido"):
        coleta.normalizar_endereco("canal teste")


def test_coleta_entra_pelo_catalogo_e_nao_e_externa():
    assert catalog.choose(Cap.COLLECT_LIST).id == "ytdlp-listar"
    assert catalog.choose(Cap.COLLECT_DOWNLOAD).id == "ytdlp-baixar"
    assert get_provider("yt-dlp").externo is False


# ---------------------------------------------------------------- recolher


def test_recolher_duas_vezes_atualiza_sem_duplicar(rede, projeto):
    rede.canal([100, 120, 90, 110, 100, 900, None], curtidas=None)
    perfil_id = coleta.acompanhar(projeto, CANAL)
    assert coleta.acompanhar(projeto, CANAL + "/") == perfil_id  # mesmo perfil
    perfil = coleta.recolher(perfil_id, limite=30)
    assert perfil["situacao"] == "pronto" and perfil["nome"] == "Canal Teste"
    assert perfil["seguidores"] == 1234 and perfil["videos_total"] == 7
    assert perfil["ultima_coleta"]["modelo"] == "ytdlp-listar"
    videos = coleta.listar_videos(projeto)
    assert videos[0]["id_externo"] == "vid5" and videos[0]["selo"] == "estourou"
    assert videos[-1]["visualizacoes"] is None and videos[-1]["vezes_a_mediana"] is None
    assert all(v["curtidas"] is None and v["comentarios"] is None for v in videos)
    assert videos[0]["coletado_em"] and videos[0]["publicado_em"].startswith("2026-12-01")
    assert coleta.listar_videos(projeto, so_estourados=True)[0]["id_externo"] == "vid5"
    assert len(coleta.listar_videos(projeto, so_estourados=True)) == 1

    rede.canal([100, 120, 90, 110, 100, 950, 5000], curtidas=8)
    coleta.recolher(perfil_id)
    with session_scope() as session:
        linhas = session.scalars(select(VideoMinerado)).all()
        assert len(linhas) == 7
        por_id = {v.id_externo: v for v in linhas}
        assert por_id["vid5"].visualizacoes == 950 and por_id["vid6"].visualizacoes == 5000
        assert por_id["vid6"].curtidas == 8 and por_id["vid6"].comentarios is None
    # a pasta temporária da lista não fica para trás
    assert not any(get_settings().coleta_dir.rglob("lista.json"))


def test_limite_e_pausa_entre_videos(rede, projeto, monkeypatch):
    rede.canal([10, 20, 30, 40, 50, 60])
    pausas: list[float] = []
    monkeypatch.setattr(ytdlp, "PAUSA_ENTRE_VIDEOS_S", 1.5)
    monkeypatch.setattr(ytdlp.time, "sleep", pausas.append)
    coleta.recolher(coleta.acompanhar(projeto, CANAL), limite=3)
    assert len(coleta.listar_videos(projeto)) == 3
    assert pausas == [1.5, 1.5]  # um vídeo por vez, com pausa entre eles
    assert rede.opcoes[0]["playlistend"] == 3 and "cookiefile" not in rede.opcoes[0]


# ---------------------------------------------------------------- baixar


def test_baixar_cria_fonte_de_referencia_e_nao_repete(rede, projeto):
    rede.canal([100, 120, 90, 110, 100, 900])
    coleta.recolher(coleta.acompanhar(projeto, CANAL))
    alvo = coleta.listar_videos(projeto)[0]
    primeiro = coleta.baixar(projeto, alvo["id"])
    assert not primeiro.ja_existia and rede.downloads == 1
    with session_scope() as session:
        source = session.get(Source, primeiro.fonte_id)
        assert source.rights == Rights.REFERENCE
        assert source.origin == _url(5)
        origem = source.meta["coleta"]
        assert origem["endereco"] == _url(5) and origem["plataforma"] == "youtube"
        assert origem["autor"] == "Canal Teste" and origem["perfil"] == LISTA
        assert origem["metricas"] == {"visualizacoes": 900, "curtidas": 7, "comentarios": None}
        assert origem["coletado_em"] and origem["modelo"] == "ytdlp-baixar"
        # o arquivo fica no depósito, dentro de dados/; a pasta de download é apagada
        assert get_settings().data_dir in artifacts.local_path(source.artifact).parents
    assert not any(get_settings().coleta_dir.rglob("*.mp4"))
    # de novo, pelo id ou pelo endereço: devolve a mesma fonte sem baixar outra vez
    assert coleta.baixar(projeto, alvo["id"]).fonte_id == primeiro.fonte_id
    pelo_endereco = coleta.baixar(projeto, _url(5))
    assert pelo_endereco.fonte_id == primeiro.fonte_id and pelo_endereco.ja_existia
    assert rede.downloads == 1
    assert coleta.listar_videos(projeto)[0]["fonte_id"] == primeiro.fonte_id


def test_baixar_avulso_por_endereco(rede, projeto):
    rede.paginas["https://youtu.be/solto"] = {
        "id": "solto", "webpage_url": "https://www.youtube.com/watch?v=solto",
        "title": "Solto", "duration": 6.0, "view_count": None,
    }  # fmt: skip
    baixado = coleta.baixar(projeto, "https://youtu.be/solto")
    videos = coleta.listar_videos(projeto)
    assert videos[0]["perfil_id"] is None and videos[0]["fonte_id"] == baixado.fonte_id
    assert videos[0]["visualizacoes"] is None and "avulso" in videos[0]["motivo"]


def test_recusa_video_longo_ou_grande(rede, projeto):
    rede.paginas["https://youtu.be/longo"] = {"id": "longo", "duration": 300.0}
    with pytest.raises(coleta.ColetaError, match="300 s e o limite é 180 s"):
        coleta.baixar(projeto, "https://youtu.be/longo")
    rede.paginas["https://youtu.be/grande"] = {
        "id": "grande", "duration": 30.0, "filesize_approx": 300 * 1024 * 1024
    }
    with pytest.raises(coleta.ColetaError, match="300 MB e o limite é 200 MB"):
        coleta.baixar(projeto, "https://youtu.be/grande")
    assert rede.downloads == 0  # recusou antes de baixar
    # o limite é parâmetro
    assert coleta.baixar(projeto, "https://youtu.be/longo", max_segundos=400).fonte_id


def test_endereco_de_perfil_no_baixar_e_recusado(rede, projeto):
    rede.canal([1, 2, 3])
    with pytest.raises(coleta.ColetaError, match="perfil ou lista"):
        coleta.baixar(projeto, LISTA)


# ---------------------------------------------------------------- erros traduzidos


@pytest.mark.parametrize(
    ("bruto", "esperado"),
    [
        ("ERROR: [youtube] x: Sign in to confirm you're not a bot.", "pediu login"),
        ("ERROR: [Instagram] x: Requested content is not available, rate-limit reached or "
         "login required", "pediu login"),  # fmt: skip
        ("ERROR: [youtube] x: Sign in to confirm your age", "pediu login"),
        ("ERROR: [youtube] x: Private video. Sign in if you've been granted access", "privado"),
        ("ERROR: [youtube] x: Video unavailable. This video has been removed", "removido"),
        ("ERROR: [youtube] x: Unable to download webpage: <urlopen error [Errno 11001] "
         "getaddrinfo failed>", "Sem internet"),  # fmt: skip
        ("ERROR: Unsupported URL: https://exemplo.com", "não reconhecido"),
    ],
)
def test_traduz_erros_da_rede(rede, projeto, bruto, esperado):
    rede.canal([1])
    rede.erro = DownloadError(bruto)
    perfil_id = coleta.acompanhar(projeto, CANAL)
    with pytest.raises(coleta.ColetaError, match=esperado):
        coleta.recolher(perfil_id)
    with session_scope() as session:
        perfil = session.get(Perfil, perfil_id)
        assert perfil.situacao == "erro" and esperado in perfil.ultimo_erro


def test_login_com_cookies_nao_vaza_o_caminho(rede, projeto, tmp_path, monkeypatch):
    cookies = tmp_path / "segredos" / "meus-cookies-secretos.txt"
    cookies.parent.mkdir()
    cookies.write_text("# Netscape HTTP Cookie File\n", encoding="utf-8")
    monkeypatch.setenv("FABRICA_COOKIES_FILE", str(cookies))
    get_settings.cache_clear()
    rede.paginas["https://www.instagram.com/reel/abc/"] = {"id": "abc"}
    rede.erro = DownloadError(
        f"ERROR: [Instagram] abc: login required. Cookies em {cookies} "
        f"({cookies.as_posix()}) não servem"
    )
    with pytest.raises(coleta.ColetaError) as erro:
        coleta.baixar(projeto, "https://www.instagram.com/reel/abc/")
    texto = str(erro.value)
    assert "O Instagram pediu login mesmo com o arquivo de cookies" in texto
    assert "meus-cookies-secretos" not in texto and "segredos" not in texto
    assert rede.opcoes[-1]["cookiefile"] == str(cookies)  # usado, mas nunca mostrado
    # um erro desconhecido que cite o arquivo também sai limpo
    rede.erro = DownloadError(f"ERROR: algo estranho com {cookies}")
    with pytest.raises(coleta.ColetaError) as erro:
        coleta.baixar(projeto, "https://www.instagram.com/reel/abc/")
    assert "meus-cookies-secretos" not in str(erro.value)
    assert "[arquivo de cookies]" in str(erro.value)
    assert get_settings().scrub(str(cookies)) == "[arquivo de cookies]"


def test_cookies_configurado_mas_ausente(rede, projeto, tmp_path, monkeypatch):
    monkeypatch.setenv("FABRICA_COOKIES_FILE", str(tmp_path / "nao-existe.txt"))
    get_settings.cache_clear()
    rede.canal([1])
    with pytest.raises(coleta.ColetaError, match="FABRICA_COOKIES_FILE não foi encontrado") as e:
        coleta.recolher(coleta.acompanhar(projeto, CANAL))
    assert "nao-existe" not in str(e.value)


# ---------------------------------------------------------------- trava de terceiros


def test_fonte_baixada_nao_vai_para_provedor_externo(rede, projeto, monkeypatch, tmp_path):
    monkeypatch.setenv("FABRICA_SPEND_CAP_USD", "2")
    monkeypatch.setenv("WAVESPEED_API_KEY", "chave-ws-secreta")
    get_settings.cache_clear()
    chamadas: list[str] = []
    monkeypatch.setattr(wavespeed, "_gerar", lambda *a, **k: chamadas.append("chamou"))
    rede.paginas["https://youtu.be/ref"] = {"id": "ref", "duration": 6.0}
    baixado = coleta.baixar(projeto, "https://youtu.be/ref")
    imagem = ffmpeg.frame_at(rede.clipe, tmp_path / "personagem.png", t=3.0)
    with session_scope() as session:
        source = session.get(Source, baixado.fonte_id)
        job = engine.create_job(
            session,
            project_id=source.project_id,
            source_id=source.id,
            recipe_id="modelar",
            params={
                "tomadas": [0],
                "referencia_artifact": artifacts.put_file(session, imagem).id,
                "aprovar_quadro": False,
            },
            provider_overrides={
                Cap.KEYFRAME: "simulado", Cap.REPLACE_CHARACTER: "wavespeed-scail2"
            },
        )
        job_id = job.id
    assert engine.run_job(job_id) == Status.FAILED
    with session_scope() as session:
        tarefa = next(t for t in session.get(Job, job_id).tasks if t.key == "t000/transformar")
        assert "vídeo de terceiros" in tarefa.last_attempt.error
        assert tarefa.last_attempt.cost_usd == 0
    assert chamadas == []


# ---------------------------------------------------------------- API


@pytest.fixture
def api() -> TestClient:
    return TestClient(app)


def _esperar_perfil(api: TestClient, perfil_id: str, limite: float = 60) -> dict:
    fim = time.monotonic() + limite
    while time.monotonic() < fim:
        perfil = api.get(f"/api/perfis/{perfil_id}").json()
        if perfil["situacao"] in ("pronto", "erro") and not perfil["na_fila"]:
            return perfil
        time.sleep(0.2)
    raise AssertionError(f"coleta não terminou: {perfil}")


def test_api_acompanhar_listar_e_baixar(rede, api):
    rede.canal([100, 100, 100, 100, 100, 900])
    assert api.post("/api/projetos", json={"nome": "Mineração"}).status_code == 201
    resposta = api.post("/api/projetos/mineracao/perfis", json={"endereco": CANAL})
    assert resposta.status_code == 201, resposta.text
    perfil = _esperar_perfil(api, resposta.json()["id"])
    assert perfil["situacao"] == "pronto" and perfil["videos_total"] == 6
    assert len(api.get("/api/projetos/mineracao/perfis").json()) == 1

    videos = api.get("/api/projetos/mineracao/minerados").json()
    assert videos[0]["selo"] == "estourou" and videos[0]["vezes_a_mediana"] == 9.0
    assert videos[0]["comentarios"] is None  # não informado, não zero
    so = api.get("/api/projetos/mineracao/minerados", params={"so_estourados": True}).json()
    assert [v["id"] for v in so] == [videos[0]["id"]]

    baixado = api.post(f"/api/minerados/{videos[0]['id']}/baixar", json={})
    assert baixado.status_code == 201, baixado.text
    corpo = baixado.json()
    assert corpo["fonte"]["direitos"] == "referencia" and not corpo["ja_existia"]
    assert corpo["fonte"]["coleta"]["metricas"]["visualizacoes"] == 900
    de_novo = api.post(f"/api/minerados/{videos[0]['id']}/baixar", json={}).json()
    assert de_novo["ja_existia"] and de_novo["fonte"]["id"] == corpo["fonte"]["id"]

    ruim = api.post("/api/projetos/mineracao/baixar", json={"endereco": "isso não é endereço"})
    assert ruim.status_code == 400 and "não reconhecido" in ruim.json()["detail"]
    # rota que altera continua protegida contra pedido vindo de outro site
    alheio = api.post(
        "/api/projetos/mineracao/perfis",
        json={"endereco": CANAL},
        headers={"Origin": "https://site-estranho.com"},
    )
    assert alheio.status_code == 403
    assert api.delete(f"/api/perfis/{perfil['id']}").status_code == 200
    # o vídeo baixado continua (vira avulso); os outros saem da lista
    restantes = api.get("/api/projetos/mineracao/minerados").json()
    assert [v["fonte_id"] for v in restantes] == [corpo["fonte"]["id"]]


def test_api_erro_de_coleta_fica_no_perfil(rede, api):
    rede.canal([1])
    rede.erro = DownloadError("ERROR: [youtube] x: Sign in to confirm you're not a bot")
    api.post("/api/projetos", json={"nome": "Mineração"})
    perfil_id = api.post("/api/projetos/mineracao/perfis", json={"endereco": CANAL}).json()["id"]
    perfil = _esperar_perfil(api, perfil_id)
    assert perfil["situacao"] == "erro" and "pediu login" in perfil["ultimo_erro"]
    assert api.get("/api/saude").json()["cookies_coleta"] is False
