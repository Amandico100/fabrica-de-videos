"""Cinco defeitos que estavam abertos no ESTADO.md (2026-12-10): legenda dupla, abaixamento da
trilha com voz baixa, apagar o que a coleta baixou, redirecionamento na coleta e desempenho da
procedência. Tudo local, sem rede e sem gasto."""

from __future__ import annotations

import copy
import re
import shutil
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import event, select

from fabrica import artifacts, coleta, db, engine, procedencia, services
from fabrica.api import app
from fabrica.db import (
    Artifact,
    Attempt,
    Evidence,
    Perfil,
    Rights,
    Source,
    Status,
    VideoMinerado,
    session_scope,
)
from fabrica.media import ffmpeg, som
from fabrica.providers import ytdlp
from fabrica.providers.base import ProviderError

# ================================================================== 4. destino da coleta


@pytest.mark.parametrize(
    "endereco",
    [
        "http://[::1]/",
        "http://[::ffff:127.0.0.1]/",
        "http://2130706433/",
        "http://0x7f.1/",
        "http://127.1/",
        "http://0177.0.0.1/",
        "http://localhost./",
        "http://usuario@127.0.0.1/",
        "http://[fe80::1%25eth0]/",
        "http://0.0.0.0/",
        "http://[::]/",
        "http://10.0.0.1/",
        "http://192.168.0.1:8600/",
    ],
)
def test_endereco_interno_em_qualquer_forma_e_recusado(endereco):
    # Recusa mesmo com o "DNS" dos testes dizendo que tudo é público: a forma escrita basta.
    with pytest.raises(coleta.ColetaError, match="rede interna"):
        coleta.normalizar_endereco(endereco)


def test_ipv4_escrito_no_jeito_antigo_e_entendido():
    assert coleta._ipv4_antigo("127.1") == "127.0.0.1"
    assert coleta._ipv4_antigo("0x7f.1") == "127.0.0.1"
    assert coleta._ipv4_antigo("2130706433") == "127.0.0.1"
    assert coleta._ipv4_antigo("0177.0.0.1") == "127.0.0.1"
    assert coleta._ipv4_antigo("www.youtube.com") is None
    assert coleta._ipv4_antigo("256.1.1.1") is None


def test_nome_que_aponta_para_publico_e_interno_ao_mesmo_tempo_e_recusado(monkeypatch):
    monkeypatch.setattr(coleta, "_resolver", lambda host: ["93.184.215.14", "127.0.0.1"])
    with pytest.raises(coleta.ColetaError, match="rede interna"):
        coleta.normalizar_endereco("https://www.youtube.com/@canal")


def test_nome_que_nao_resolve_e_recusado_com_mensagem_clara(monkeypatch):
    monkeypatch.setattr(coleta, "_resolver", lambda host: [])
    with pytest.raises(coleta.ColetaError, match="Não consegui achar o endereço"):
        coleta.normalizar_endereco("https://www.youtube.com/@canal")


def test_endereco_publico_continua_aceito():
    assert coleta.normalizar_endereco("https://www.youtube.com/@canal").endswith("/videos")


def test_ytdlp_so_carrega_extratores_das_redes_aceitas():
    import yt_dlp

    opts = ytdlp.YtDlp._opcoes()
    assert "generic" not in str(opts["allowed_extractors"]).lower()
    with yt_dlp.YoutubeDL(opts | {"quiet": True}) as ydl:
        nomes = {nome.lower() for nome in ydl._ies}
    assert "generic" not in nomes and "youtube" in nomes and "tiktok" in nomes
    assert all(n.startswith(("youtube", "tiktok", "instagram")) for n in nomes)
    # endereço de outro site (ou redirecionamento para ele) não tem extrator: nada é aberto
    with yt_dlp.YoutubeDL(opts) as ydl, pytest.raises(yt_dlp.utils.DownloadError,
                                                      match="No suitable extractor"):
        ydl.extract_info("http://127.0.0.1:8600/api/projetos", download=False)


def test_ytdlp_recusa_baixar_quando_o_endereco_final_e_interno(monkeypatch):
    def resolver(host: str) -> list[str]:
        return ["10.0.0.7"] if host == "cdn.interno.exemplo" else ["93.184.215.14"]

    monkeypatch.setattr(coleta, "_resolver", resolver)
    info = {"webpage_url": "https://www.youtube.com/watch?v=x",
            "requested_formats": [{"url": "https://cdn.interno.exemplo/v.mp4"}]}  # fmt: skip
    with pytest.raises(ProviderError, match="Nada foi baixado"):
        ytdlp.conferir_enderecos_finais(info)
    ytdlp.conferir_enderecos_finais({"webpage_url": "https://www.youtube.com/watch?v=x"})


# ================================================================== 3. apagar da coleta


class _Rede:
    paginas: dict[str, dict[str, Any]] = {}
    clipe: Path


class _FalsoYDL:
    def __init__(self, opts: dict[str, Any]) -> None:
        self.opts = opts

    def __enter__(self) -> _FalsoYDL:
        return self

    def __exit__(self, *exc: object) -> None:
        return None

    def extract_info(self, url: str, download: bool = False) -> dict[str, Any]:
        return copy.deepcopy(_Rede.paginas[url])

    def process_ie_result(self, info: dict[str, Any], download: bool = True) -> dict[str, Any]:
        destino = Path(self.opts["outtmpl"].replace("%(id)s", info["id"]).replace("%(ext)s", "mp4"))
        shutil.copy2(_Rede.clipe, destino)
        return info | {"requested_downloads": [{"filepath": str(destino)}]}


CANAL = "https://www.youtube.com/@canalteste"


@pytest.fixture
def rede(monkeypatch, clipe_sintetico):
    _Rede.clipe = clipe_sintetico
    _Rede.paginas = {
        CANAL + "/videos": {"_type": "playlist", "id": "UC", "channel": "Canal", "entries": [
            {"id": f"v{i}", "url": f"https://www.youtube.com/watch?v=v{i}", "view_count": 100}
            for i in range(3)]},
        **{f"https://www.youtube.com/watch?v=v{i}": {
            "id": f"v{i}", "webpage_url": f"https://www.youtube.com/watch?v=v{i}",
            "title": f"V{i}", "duration": 6.0, "view_count": 100} for i in range(3)},
    }  # fmt: skip
    monkeypatch.setattr(ytdlp, "_youtube_dl", _FalsoYDL)
    monkeypatch.setattr(ytdlp, "PAUSA_ENTRE_VIDEOS_S", 0.0)
    with session_scope() as session:
        services.create_project(session, "Coleta", slug="coleta")
    return "coleta"


def _baixado(projeto: str) -> tuple[str, str, str, Path]:
    perfil = coleta.acompanhar(projeto, CANAL)
    coleta.recolher(perfil)
    video = next(v for v in coleta.listar_videos(projeto) if v["id_externo"] == "v1")
    baixado = coleta.baixar(projeto, video["id"])
    with session_scope() as session:
        source = session.get(Source, baixado.fonte_id)
        return perfil, video["id"], source.id, artifacts.local_path(source.artifact)


def test_apagar_video_baixado_sem_uso_apaga_registro_fonte_e_arquivo(rede):
    _, video_id, fonte_id, arquivo = _baixado(rede)
    assert arquivo.is_file()
    with pytest.raises(coleta.ColetaError, match="confirmar"):
        coleta.apagar(video_id, confirmar="sim")
    feito = coleta.apagar(video_id, confirmar="APAGAR")
    assert feito["fonte"] == fonte_id and feito["arquivo_apagado"]
    assert not arquivo.exists()
    with session_scope() as session:
        assert session.get(VideoMinerado, video_id) is None
        assert session.get(Source, fonte_id) is None
        assert session.scalar(select(Artifact).where(Artifact.id == feito["arquivo"])) is None


def test_apagar_recusa_quando_algum_trabalho_usa_a_fonte(rede):
    _, video_id, fonte_id, arquivo = _baixado(rede)
    with session_scope() as session:
        job = engine.create_job(session, project_id=session.get(Source, fonte_id).project_id,
                                source_id=fonte_id, recipe_id="legendar", params={})  # fmt: skip
        job_id = job.id
    with pytest.raises(coleta.ColetaError, match=job_id) as erro:
        coleta.apagar(video_id, confirmar="APAGAR")
    assert "Nada foi apagado" in str(erro.value)
    assert arquivo.is_file()
    with session_scope() as session:
        assert session.get(VideoMinerado, video_id) is not None
        assert session.get(Source, fonte_id) is not None


def test_apagar_mantem_o_arquivo_quando_outro_registro_usa_o_mesmo_conteudo(rede):
    _, video_id, fonte_id, arquivo = _baixado(rede)
    with session_scope() as session:  # o mesmo vídeo importado à mão em outro projeto
        outro = services.create_project(session, "Outro")
        services.import_source(session, outro, arquivo, rights=Rights.OWN, title="cópia")
    feito = coleta.apagar(video_id, confirmar="APAGAR")
    assert "fonte" in feito["arquivo_mantido"] and arquivo.is_file()
    with session_scope() as session:
        assert session.get(Source, fonte_id) is None


def test_apagar_perfil_apaga_os_nao_baixados_e_com_baixados_apaga_tudo_sem_uso(rede):
    perfil, video_id, fonte_id, arquivo = _baixado(rede)
    feito = coleta.apagar(perfil, confirmar="APAGAR", com_baixados=True)
    assert feito["videos_apagados"] == 3 and feito["baixados_apagados"] == [video_id]
    assert not arquivo.exists()
    with session_scope() as session:
        assert session.get(Perfil, perfil) is None
        assert session.scalars(select(VideoMinerado)).all() == []
        assert session.get(Source, fonte_id) is None


def test_apagar_perfil_sem_com_baixados_cumpre_a_spec(rede):
    perfil, video_id, fonte_id, arquivo = _baixado(rede)
    feito = coleta.apagar(perfil, confirmar="APAGAR")
    assert feito["videos_apagados"] == 2  # os não baixados
    with session_scope() as session:
        sobrou = session.get(VideoMinerado, video_id)
        assert sobrou is not None and sobrou.perfil_id is None  # baixado vira avulso
        assert session.get(Source, fonte_id) is not None and arquivo.is_file()


def test_rota_de_apagar_exige_confirmacao_e_diz_quem_usa(rede):
    api = TestClient(app)
    _, video_id, fonte_id, _ = _baixado(rede)
    sem = api.post("/api/coleta/apagar", json={"alvo": video_id})
    assert sem.status_code == 400 and "APAGAR" in sem.json()["detail"]
    with session_scope() as session:
        engine.create_job(session, project_id=session.get(Source, fonte_id).project_id,
                          source_id=fonte_id, recipe_id="legendar", params={})  # fmt: skip
    usada = api.post("/api/coleta/apagar", json={"alvo": video_id, "confirmar": "APAGAR"})
    assert usada.status_code == 409 and "usada pelos trabalhos" in usada.json()["detail"]
    nada = api.post("/api/coleta/apagar", json={"alvo": "vmn_naoexiste", "confirmar": "APAGAR"})
    assert nada.status_code == 404


def test_comando_coletar_apagar(rede):
    from typer.testing import CliRunner

    from fabrica.cli import app as cli_app

    _, video_id, fonte_id, arquivo = _baixado(rede)
    saida = CliRunner().invoke(cli_app, ["coletar", "apagar", video_id, "--sim"])
    assert saida.exit_code == 0, saida.output
    assert f"fonte {fonte_id} apagada" in saida.output and not arquivo.exists()


# ================================================================== 5. desempenho da procedência


def _contar_consultas(session) -> dict[str, int]:
    contagem = {"attempts_scan": 0, "total": 0}

    @event.listens_for(db.get_engine(), "before_cursor_execute")
    def _conta(conn, cursor, statement, params, context, executemany):
        contagem["total"] += 1
        if "FROM attempts" in statement and "LIKE" in statement.upper():
            contagem["attempts_scan"] += 1

    contagem["_remover"] = lambda: event.remove(db.get_engine(), "before_cursor_execute", _conta)
    return contagem


def _trabalho_pronto(project_id: str, source_id: str, artefato: str, evid: str) -> str:
    with session_scope() as session:
        job = engine.create_job(session, project_id=project_id, source_id=source_id,
                                recipe_id="legendar", params={})  # fmt: skip
        task = job.tasks[0]
        session.add(Attempt(task_id=task.id, number=1, provider="x", status=Status.DONE,
                            evidence=evid, outputs={"video": artefato}))  # fmt: skip
        return job.id


def test_listagem_nao_faz_busca_like_por_arquivo_e_rotulo_continua_igual(clipe_sintetico):
    with session_scope() as session:
        projeto = services.create_project(session, "Velocidade")
        fonte = services.import_source(session, projeto, clipe_sintetico, rights=Rights.OWN)
        pid, sid = projeto.id, fonte.id
        # artefato antigo (sem origem gravada) produzido por uma etapa simulada
        velho = artifacts.put_file(session, ffmpeg.frame_at(
            clipe_sintetico, clipe_sintetico.parent / "velho.png", t=1.0))  # fmt: skip
        velho.meta = {}
        velho_id = velho.id
    for _ in range(4):
        _trabalho_pronto(pid, sid, velho_id, Evidence.SIMULATED)
    with session_scope() as session:  # o artefato velho entra direto num trabalho
        job = engine.create_job(session, project_id=pid, source_id=sid, recipe_id="legendar",
                                params={})  # fmt: skip
        job.tasks[0].inputs = {"video": {"artifact": velho_id}}
    with session_scope() as session:
        contagem = _contar_consultas(session)
        resumos = [engine.summarize(session, j.id) for j in
                   session.scalars(select(db.Job).where(db.Job.project_id == pid))]
        contagem["_remover"]()
        # nenhuma busca LIKE na tabela de tentativas: o índice é lido uma vez por sessão
        assert contagem["attempts_scan"] == 0
        assert any(r.insumos.get(Evidence.SIMULATED) for r in resumos)  # rótulo continua igual
        assert procedencia.evidencia_de_origem(session, velho_id) == Evidence.SIMULATED
        # a regra de recusa NÃO usa a memória: continua consultando o banco como antes
        contagem = _contar_consultas(session)
        assert procedencia.motivo_para_nao_enviar(session, velho_id, pid) is None
        contagem["_remover"]()
        assert contagem["attempts_scan"] >= 1


def test_memoria_da_procedencia_some_quando_a_sessao_escreve(clipe_sintetico):
    with session_scope() as session:
        projeto = services.create_project(session, "Memória")
        fonte = services.import_source(session, projeto, clipe_sintetico, rights=Rights.OWN)
        novo = artifacts.put_file(session, ffmpeg.frame_at(
            clipe_sintetico, clipe_sintetico.parent / "novo.png", t=2.0))  # fmt: skip
        novo.meta = {}
        pid, sid, aid = projeto.id, fonte.id, novo.id
    with session_scope() as session:
        assert procedencia.evidencia_de_origem(session, aid) == Evidence.EXTERNAL  # sem origem
        job = engine.create_job(session, project_id=pid, source_id=sid, recipe_id="legendar",
                                params={})  # fmt: skip
        session.add(Attempt(task_id=job.tasks[0].id, number=1, provider="x", status=Status.DONE,
                            evidence=Evidence.SIMULATED, outputs={"imagem": aid}))  # fmt: skip
        # mesma sessão, depois de escrever: o rótulo é refeito (nada de memória velha)
        assert procedencia.evidencia_de_origem(session, aid) == Evidence.SIMULATED


# ================================================================== 2. abaixamento da trilha


def _nivel_db(arquivo: Path, freq: int, inicio: float, duracao: float) -> float:
    saida = ffmpeg._ffmpeg(
        "-ss", f"{inicio}", "-t", f"{duracao}", "-i", str(arquivo), "-vn", "-af",
        f"{f'bandpass=f={freq}:width_type=q:w=8,' * 3}volumedetect", "-f", "null", "-",
    ).stderr  # fmt: skip
    return float(re.findall(r"mean_volume: (-?[\d.]+) dB", saida)[-1])


def _video_com_voz(pasta: Path, lufs: float) -> Path:
    """Voz (seno de 3 kHz) de 0–3 s e de 6–8 s, silêncio de 3–6 s, no volume pedido."""
    bruto, video = pasta / f"bruto{lufs:g}.mp4", pasta / f"voz{lufs:g}.mp4"
    ffmpeg._ffmpeg(
        "-f", "lavfi", "-i", "color=c=gray:s=160x284:r=15:d=8",
        "-f", "lavfi", "-i", "sine=frequency=3000:sample_rate=48000:duration=8",
        "-filter_complex", "[1:a]volume='if(lt(t,3)+gte(t,6),4,0)':eval=frame[a]",
        "-map", "0:v", "-map", "[a]", "-c:v", "libx264", "-pix_fmt", "yuv420p",
        "-c:a", "aac", "-b:a", "192k", "-shortest", str(bruto),
    )  # fmt: skip
    ganho = lufs - som.medir_volume(bruto)
    ffmpeg._ffmpeg("-i", str(bruto), "-c:v", "copy", "-af", f"volume={ganho:.2f}dB",
                   "-c:a", "aac", "-b:a", "192k", str(video))  # fmt: skip
    assert abs(som.medir_volume(video) - lufs) < 1.0
    return video


@pytest.mark.parametrize("lufs", [-30.0, -16.0])
def test_trilha_cai_10_db_com_voz_baixa_ou_alta_e_volta_sem_voz(tmp_path, lufs):
    video = _video_com_voz(tmp_path, lufs)
    trilha = tmp_path / "trilha.wav"
    ffmpeg._ffmpeg("-f", "lavfi", "-i", "sine=frequency=200:sample_rate=48000:duration=8",
                   str(trilha))  # fmt: skip
    saida = tmp_path / "final.mp4"
    medidas = som.masterizar(video, saida, cortes=[], efeitos="nenhum",
                             pasta_efeitos=tmp_path / "fx", trilha=trilha,
                             volume_trilha=0.3)  # fmt: skip
    com_voz = _nivel_db(saida, 200, 0.8, 1.8)
    sem_voz = _nivel_db(saida, 200, 3.9, 1.6)
    voz_de_novo = _nivel_db(saida, 200, 6.6, 1.0)
    assert sem_voz - com_voz >= 10, (lufs, com_voz, sem_voz)
    assert sem_voz - voz_de_novo >= 10, (lufs, voz_de_novo, sem_voz)  # cai de novo
    assert abs(medidas["volume_depois_lufs"] - som.ALVO_LUFS) <= 1.0, medidas
    assert medidas["abaixamento_trilha"]["chave_voz_lufs"] == -16.0


def test_ganho_da_chave_leva_a_voz_a_menos_16_lufs():
    assert som.ganho_chave(-16.0) == pytest.approx(1.0)
    assert som.ganho_chave(-36.0) == pytest.approx(10.0)
    assert som.ganho_chave(None) == 1.0
    assert som.ganho_chave(-120.0) == 64.0  # limite do ffmpeg


# ================================================================== 1. legenda dupla

from fabrica.config import REPO_ROOT  # noqa: E402
from fabrica.media import legendas, texto_queimado  # noqa: E402
from fabrica.media.texto_queimado import Caixa  # noqa: E402
from fabrica.providers.base import Cap, RunContext  # noqa: E402
from fabrica.providers.ffmpeg_local import FfmpegLocal  # noqa: E402

_MODELO_REAL = REPO_ROOT / "dados" / "modelos" / "opencv_zoo" / texto_queimado.MODELO.arquivo


@pytest.fixture
def detector_real(monkeypatch):
    """Usa o modelo já baixado nesta máquina (só leitura). Sem ele, o teste é pulado: teste
    não usa a rede. Para baixar: fabrica personagem baixar-modelos."""
    if not texto_queimado.rosto._confere(_MODELO_REAL, texto_queimado.MODELO):
        pytest.skip("detector de legenda não baixado nesta máquina")
    monkeypatch.setattr(texto_queimado, "caminho_modelo", lambda: _MODELO_REAL)


_FRASES = ["VOCE PRECISA VER", "ISSO AQUI HOJE", "NAO E BRINCADEIRA", "OLHA SO O QUE",
           "ACONTECEU COMIGO", "NO FIM DO DIA"]  # fmt: skip


def _video_legendado(pasta: Path, nome: str, *, y: str | None, ate_s: float = 6.0) -> Path:
    """360x640, 6 s, fundo liso com um quadrado; "legenda" queimada em `y` até `ate_s`."""
    filtros = ["drawbox=x=40:y=200:w=80:h=80:color=0xd08040:t=fill"]
    if y is not None:
        for i, frase in enumerate(_FRASES):
            if i >= ate_s:
                break
            filtros.append(
                f"drawtext={ffmpeg._font_option()}text='{frase}':x=(w-text_w)/2:y={y}:"
                f"fontsize=30:fontcolor=white:borderw=3:bordercolor=black:"
                f"enable='between(t,{i},{min(i + 1, ate_s)})'"
            )
    destino = pasta / f"{nome}.mp4"
    ffmpeg._ffmpeg(
        "-f", "lavfi", "-i", "color=c=0x507090:s=360x640:r=15:d=6",
        "-vf", ",".join(filtros), "-c:v", "libx264", "-pix_fmt", "yuv420p", str(destino),
    )  # fmt: skip
    return destino


def test_regra_de_agregacao_maioria_e_faixa():
    faixa = Caixa(0.70, 0.76, 0.2, 0.8)
    assert texto_queimado.agregar([[faixa]] * 8 + [[]] * 2)["achada"] is True
    r = texto_queimado.agregar([[faixa]] * 8 + [[]] * 2)
    assert r["faixa"] == {"y0": 0.7, "y1": 0.775} and r["quadros_com_texto"] == 8
    # texto só em 2 de 10 quadros: não é legenda fixa
    assert texto_queimado.agregar([[faixa]] * 2 + [[]] * 8)["achada"] is False
    # sem quadro nenhum: não sei (nunca "não tem")
    assert texto_queimado.agregar([])["achada"] is None


def test_linha_de_legenda_e_centralizada_e_larga():
    canto = Caixa(0.10, 0.14, 0.02, 0.20)  # texto do cenário no canto
    longe = Caixa(0.10, 0.14, 0.80, 0.98)  # outro texto do cenário, na mesma altura
    legenda = [Caixa(0.70, 0.75, 0.25, 0.48), Caixa(0.70, 0.75, 0.50, 0.75)]
    linhas = texto_queimado.linhas_de_legenda([canto, longe, *legenda])
    assert linhas == [Caixa(0.70, 0.75, 0.25, 0.75)]


def test_posicao_auto_desvia_da_legenda_existente_e_do_rosto():
    largura, altura = 480, 854
    bloco = legendas.altura_do_bloco(largura, altura)
    sem = legendas.escolher_posicao("auto", largura=largura, altura=altura)
    assert sem.base == legendas.BASE_PADRAO and sem.nome == "baixo"
    existente = {"y0": 0.70, "y1": 0.825}
    pos = legendas.escolher_posicao("auto", largura=largura, altura=altura,
                                    existentes=[existente], rosto_y=0.38)  # fmt: skip
    y0, y1 = pos.base - bloco, pos.base
    assert y1 <= existente["y0"] - legendas.FOLGA_MIN + 1e-9  # não encosta na antiga
    assert y0 >= 0.38 + legendas.ROSTO_ABAIXO - 1e-9  # nem no rosto
    # legenda antiga no alto: a nossa continua na posição de sempre
    topo = legendas.escolher_posicao("auto", largura=largura, altura=altura,
                                     existentes=[{"y0": 0.10, "y1": 0.16}])  # fmt: skip
    assert topo.base == legendas.BASE_PADRAO
    # posição fixa pedida: obedece, mesmo com legenda existente
    fixa = legendas.escolher_posicao("topo", largura=largura, altura=altura,
                                     existentes=[existente])  # fmt: skip
    assert fixa.nome == "topo" and fixa.base - bloco == pytest.approx(legendas.TOPO)
    with pytest.raises(ValueError, match="legenda_posicao"):
        legendas.escolher_posicao("lado", largura=largura, altura=altura)


def test_cobrir_so_quando_a_faixa_e_baixa():
    pequena = {"y0": 0.72, "y1": 0.80}
    pos = legendas.escolher_posicao("auto", largura=480, altura=854, existentes=[pequena],
                                    sobre_existente="cobrir", faixa_principal=pequena)  # fmt: skip
    assert pos.cobrir == [pequena] and 0.72 < pos.base <= 0.97
    grande = {"y0": 0.65, "y1": 0.95}
    pos = legendas.escolher_posicao("auto", largura=480, altura=854, existentes=[grande],
                                    sobre_existente="cobrir", faixa_principal=grande)  # fmt: skip
    assert pos.cobrir is None and "não cobri" in pos.motivo
    # a mesma legenda em duas alturas (plano aberto e plano fechado): cobre as duas, não o título
    aberto, fechado, titulo = ({"y0": 0.725, "y1": 0.825}, {"y0": 0.85, "y1": 0.95},
                               {"y0": 0.10, "y1": 0.15})  # fmt: skip
    pos = legendas.escolher_posicao("auto", largura=480, altura=854,
                                    existentes=[titulo, aberto, fechado],
                                    sobre_existente="cobrir", faixa_principal=aberto)  # fmt: skip
    assert pos.cobrir == [aberto, fechado]
    assert legendas.filtro_tarja(pos.cobrir).count("gblur") == 2


def test_detector_real_em_videos_sinteticos(tmp_path, detector_real):
    casos = {
        "baixo": (_video_legendado(tmp_path, "baixo", y="h*0.72"), True),
        "sem": (_video_legendado(tmp_path, "sem", y=None), False),
        "poucos": (_video_legendado(tmp_path, "poucos", y="h*0.72", ate_s=1.0), False),
        "topo": (_video_legendado(tmp_path, "topo", y="h*0.12"), True),
    }
    medidas = {nome: texto_queimado.medir(v) for nome, (v, _) in casos.items()}
    for nome, (_, esperado) in casos.items():
        assert medidas[nome]["achada"] is esperado, (nome, medidas[nome])
    assert 0.65 <= medidas["baixo"]["faixa"]["y0"] <= 0.75
    assert medidas["topo"]["faixa"]["y1"] <= 0.2


def test_detector_so_conta_quadros_com_fala(tmp_path, detector_real):
    # legenda só no 1º segundo, e a fala também só no 1º segundo: conta (é a legenda da fala)
    video = _video_legendado(tmp_path, "fala", y="h*0.72", ate_s=1.0)
    transcricao = {"segmentos": [{"inicio": 0.0, "fim": 0.95, "texto": "você precisa ver"}]}
    assert texto_queimado.medir(video, transcricao)["achada"] is True


def test_sem_modelo_o_detector_diz_nao_sei_e_a_legenda_fica_na_posicao_de_sempre(tmp_path):
    video = _video_legendado(tmp_path, "baixo", y="h*0.72")
    medida = texto_queimado.medir(video)
    assert medida["achada"] is None and "baixar-modelos" in medida["motivo"]
    resultado, ass = _legendar(tmp_path, video, {})
    existente = resultado.cost_basis["legenda_existente"]
    assert existente["achada"] is None and "baixar-modelos" in existente["motivo"]
    assert resultado.cost_basis["posicao"]["nome"] == "baixo"
    assert f",{round(640 * (1 - legendas.BASE_PADRAO))},1" in ass


def _legendar(pasta: Path, video: Path, params: dict[str, Any]):
    import json

    transcricao = pasta / "transcricao.json"
    transcricao.write_text(json.dumps({"segmentos": [
        {"inicio": 0.2, "fim": 5.5, "texto": "olha só isso aqui hoje"}]}), encoding="utf-8")
    work = pasta / f"w{len(list(pasta.glob('w*')))}"
    work.mkdir()
    resultado = FfmpegLocal().run(RunContext(Cap.CAPTIONS, params,
                                             {"video": video, "transcricao": transcricao}, work))
    return resultado, (work / "legenda.ass").read_text(encoding="utf-8")


def test_etapa_de_legenda_registra_a_existente_e_desvia(tmp_path, monkeypatch):
    video = _video_legendado(tmp_path, "baixo", y="h*0.72")
    medida = {"achada": True, "faixa": {"y0": 0.70, "y1": 0.78},
              "faixas": [{"y0": 0.70, "y1": 0.78}], "quadros_com_texto": 9, "quadros": 10,
              "medido_por": "teste"}  # fmt: skip
    monkeypatch.setattr(texto_queimado, "medir_pelo_catalogo", lambda v, t=None: medida)
    resultado, ass = _legendar(tmp_path, video, {})
    registro = resultado.cost_basis["legenda_existente"]
    assert registro["achada"] is True and registro["faixa"] == medida["faixa"]
    assert registro["quadros_com_texto"] == 9 and registro["tratamento"] == "mantida"
    faixa = resultado.cost_basis["posicao"]["faixa"]
    assert faixa["y1"] <= 0.70 - legendas.FOLGA_MIN + 1e-9
    assert f",{round(640 * (1 - legendas.BASE_PADRAO))},1" not in ass  # saiu da posição antiga
    # cobrir: tarja na antiga e a nova no lugar dela
    coberto, _ = _legendar(tmp_path, video, {"legenda_existente": "cobrir"})
    assert coberto.cost_basis["legenda_existente"]["tratamento"] == "coberta com tarja"
    assert coberto.cost_basis["posicao"]["faixa"]["y1"] > 0.70
    # posição fixa: não mede e obedece
    fixo, _ = _legendar(tmp_path, video, {"legenda_posicao": "meio"})
    assert fixo.cost_basis["posicao"]["nome"] == "meio"
    with pytest.raises(ProviderError, match="legenda_posicao"):
        _legendar(tmp_path, video, {"legenda_posicao": "lado"})


def test_receitas_com_legenda_tem_os_campos_novos_e_passam_para_a_etapa():
    from fabrica import recipes

    for receita in ("acabar", "legendar", "modelar", "narrar", "traduzir", "dublar"):
        nomes = {c.nome for c in recipes.get_recipe(receita).campos}
        assert {"legenda_posicao", "legenda_existente"} <= nomes, receita
    specs, _ = recipes._finishing_specs(
        {"legendas": True, "legenda_posicao": "topo", "legenda_existente": "cobrir"},
        {"artifact": "art_x"},
    )
    etapa = next(s for s in specs if s.key == "final/legendar")
    assert etapa.params == {"legenda_posicao": "topo", "legenda_existente": "cobrir"}


def test_estimativa_avisa_quando_a_fonte_ja_tem_legenda(clipe_sintetico):
    api = TestClient(app)
    slug = api.post("/api/projetos", json={"nome": "Aviso legenda"}).json()["slug"]
    with clipe_sintetico.open("rb") as handle:
        fonte = api.post(f"/api/projetos/{slug}/fontes",
                         files={"arquivo": ("c.mp4", handle, "video/mp4")},
                         data={"direitos": "proprio"}).json()  # fmt: skip
    with session_scope() as session:  # medida guardada (como faria a 1ª estimativa)
        source = session.get(Source, fonte["id"])
        source.meta = {"legenda_existente": {"achada": True, "faixa": {"y0": 0.7, "y1": 0.8}}}
    est = api.post("/api/trabalhos/estimar", json={"fonte_id": fonte["id"],
                                                   "receita": "acabar", "params": {}}).json()
    assert any("já tem legenda" in a and "parte de baixo" in a for a in est["avisos"]), est
    assert api.get(f"/api/fontes/{fonte['id']}").json()["legenda_existente"]["achada"] is True
