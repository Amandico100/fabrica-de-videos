"""Acabamento local parte 2 (SPEC-014): jogo de câmeras e som. Sem rede, sem modelo."""

from __future__ import annotations

import json
import subprocess
from pathlib import Path

import pytest

from fabrica import artifacts, engine, services
from fabrica.config import get_settings
from fabrica.db import Artifact, Evidence, Job, Rights, Status, session_scope
from fabrica.media import cameras, ffmpeg, som
from fabrica.providers import whisper_local
from fabrica.providers.base import Cap, ProviderError, RunContext
from fabrica.providers.ffmpeg_local import FfmpegLocal


def _transcricao(duracao: float, pausas: list[float]) -> dict:
    """Uma palavra a cada 0,3 s, com silêncio de 0,4 s em cada instante de `pausas`."""
    palavras, t = [], 0.1
    while t < duracao - 0.3:
        if any(abs(t - p) < 0.15 for p in pausas):
            t += 0.4
            continue
        palavras.append({"inicio": round(t, 3), "fim": round(t + 0.25, 3), "palavra": "ok"})
        t += 0.3
    texto = " ".join(p["palavra"] for p in palavras)
    return {"segmentos": [{"inicio": 0.1, "fim": duracao, "texto": texto, "palavras": palavras}]}


def _confere_regras(planos: list[cameras.Plano], duracao: float) -> None:
    assert planos[0].inicio == 0 and planos[0].tipo == cameras.ABERTO
    assert planos[-1].fim == pytest.approx(duracao)
    for a, b in zip(planos, planos[1:], strict=False):
        assert a.fim == b.inicio and a.tipo != b.tipo
    for p in planos:
        assert cameras.PLANO_MIN - 1e-6 <= p.fim - p.inicio <= cameras.PLANO_MAX + 1e-6
        assert p.zoom == (1.0 if p.tipo == cameras.ABERTO else 1.25)


# ------------------------------------------------------------ plano de cortes


@pytest.mark.parametrize("duracao", [3.2, 6.0, 13.7, 31.0, 60.0])
def test_plano_sem_transcricao_corta_em_intervalos_regulares(duracao: float):
    planos = cameras.planejar_planos(duracao)
    _confere_regras(planos, duracao)
    tamanhos = {round(p.fim - p.inicio, 2) for p in planos}
    assert max(tamanhos) - min(tamanhos) <= 0.01


@pytest.mark.parametrize("duracao", [8.0, 20.0, 45.0])
def test_plano_com_transcricao_corta_nas_pausas_e_respeita_minimo_e_maximo(duracao: float):
    pausas = [x * 1.1 for x in range(1, int(duracao / 1.1))]
    transcricao = _transcricao(duracao, pausas)
    pontos = cameras.pontos_de_corte(transcricao)
    planos = cameras.planejar_planos(duracao, transcricao, semente=3)
    _confere_regras(planos, duracao)
    # Todo corte cai num ponto de pausa da fala.
    assert all(any(abs(p.inicio - q) < 1e-6 for q in pontos) for p in planos[1:])


def test_plano_e_deterministico_e_a_semente_muda_os_cortes():
    transcricao = _transcricao(30.0, [x * 0.9 for x in range(1, 33)])
    a = cameras.planejar_planos(30.0, transcricao, semente=1)
    assert a == cameras.planejar_planos(30.0, transcricao, semente=1)
    assert any(cameras.planejar_planos(30.0, transcricao, semente=s) != a for s in range(2, 6))


def test_pontos_de_corte_usam_pausas_de_pelo_menos_0_25s_e_fim_de_frase():
    transcricao = {
        "segmentos": [
            {"inicio": 0.0, "fim": 1.0, "palavras": [
                {"inicio": 0.0, "fim": 0.3, "palavra": "a"},
                {"inicio": 0.4, "fim": 0.6, "palavra": "b"},  # pausa 0,1 s: não conta
                {"inicio": 0.9, "fim": 1.0, "palavra": "c"},  # pausa 0,3 s: conta
            ]},
            {"inicio": 1.6, "fim": 2.0, "palavras": [{"inicio": 1.6, "fim": 2.0, "palavra": "d"}]},
        ]
    }  # fmt: skip
    assert cameras.pontos_de_corte(transcricao) == [0.75, 1.3]
    assert cameras.pontos_de_corte(None) == []


def test_video_curto_vira_um_plano_aberto_so():
    assert [p.tipo for p in cameras.planejar_planos(2.0)] == [cameras.ABERTO]


@pytest.mark.parametrize("foco", [(0, 0), (1, 1), (0, 1), (1, 0), (0.5, 0.38), (0.99, 0.02)])
@pytest.mark.parametrize("zoom", [1.0, 1.25, 1.6])
def test_recorte_nunca_sai_do_quadro(foco: tuple[float, float], zoom: float):
    for largura, altura in ((360, 640), (720, 1280), (1080, 1920), (1920, 1080)):
        w, h, x, y = cameras.recorte(largura, altura, zoom, foco)
        assert 0 <= x <= largura - w and 0 <= y <= altura - h
        assert w % 2 == 0 and h % 2 == 0
        assert w == pytest.approx(largura / zoom, abs=2)


def test_zoom_fora_do_limite_da_erro_em_portugues():
    with pytest.raises(ValueError, match="entre 1.0 e 1.6"):
        cameras.validar_zoom(2.0)
    assert cameras.validar_zoom("1.4") == 1.4


def test_sem_rosto_cai_no_foco_padrao(clipe_sintetico: Path):
    foco = cameras.foco_do_rosto(clipe_sintetico, amostras=3)
    assert (foco["x"], foco["y"]) == cameras.FOCO_PADRAO
    assert "nenhum rosto" in foco["origem"]


def test_sem_opencv_cai_no_foco_padrao(clipe_sintetico: Path, monkeypatch: pytest.MonkeyPatch):
    def quebrado():
        raise ImportError("cv2")

    monkeypatch.setattr(cameras, "_detector", quebrado)
    foco = cameras.foco_do_rosto(clipe_sintetico, padrao=(0.4, 0.3))
    assert (foco["x"], foco["y"], foco["origem"]) == (0.4, 0.3, "padrao (detector indisponível)")


# ------------------------------------------------------------ provedores de verdade


def _ctx(tmp_path: Path, cap: str, params: dict | None = None, **inputs: Path) -> RunContext:
    workdir = tmp_path / f"trabalho-{cap}"
    workdir.mkdir(exist_ok=True)
    return RunContext(capability=cap, params=params or {}, inputs=dict(inputs), workdir=workdir)


def _quadro(video: Path, t: float) -> bytes:
    return subprocess.run(
        [get_settings().tool("ffmpeg"), "-v", "error", "-ss", f"{t:.3f}", "-i", str(video),
         "-frames:v", "1", "-f", "rawvideo", "-pix_fmt", "gray", "-"],
        capture_output=True, check=True,
    ).stdout  # fmt: skip


def _diferenca(a: bytes, b: bytes) -> float:
    return sum(abs(x - y) for x, y in zip(a, b, strict=True)) / len(a)


@pytest.mark.parametrize("movimento", ["corte", "suave"])
def test_jogo_de_cameras_de_verdade_preserva_formato_e_aproxima_o_fechado(
    clipe_sintetico: Path, tmp_path: Path, movimento: str
):
    ctx = _ctx(tmp_path, Cap.MULTICAM, {"movimento": movimento}, video=clipe_sintetico)
    result = FfmpegLocal().run(ctx)
    assert result.evidence == Evidence.DETERMINISTIC and result.cost_usd == 0
    basis = result.cost_basis
    assert basis["tipo"] == "cpu-local" and basis["cortes"] == "intervalos regulares"
    assert "nenhum rosto" in basis["foco"]["origem"]
    planos = basis["planos"]
    assert [p["tipo"] for p in planos] == ["aberto", "fechado"]
    assert json.loads(result.outputs["planos"].read_text(encoding="utf-8")) == planos
    saida = result.outputs["video"]
    antes, depois = ffmpeg.probe(clipe_sintetico), ffmpeg.probe(saida)
    assert depois.duration == pytest.approx(antes.duration, abs=0.1)
    assert (depois.width, depois.height) == (antes.width, antes.height)
    assert depois.fps == pytest.approx(antes.fps, abs=0.01)
    assert depois.has_audio and depois.audio_codec == antes.audio_codec
    # Plano aberto: igual ao original (só recompressão). Fechado: imagem diferente.
    assert _diferenca(_quadro(clipe_sintetico, 1.0), _quadro(saida, 1.0)) < 3
    assert _diferenca(_quadro(clipe_sintetico, 5.5), _quadro(saida, 5.5)) > 8


def test_jogo_de_cameras_usa_a_transcricao_e_recusa_movimento_invalido(
    clipe_sintetico: Path, tmp_path: Path
):
    arquivo = tmp_path / "t.json"
    arquivo.write_text(json.dumps(_transcricao(6.0, [2.2, 4.0])), encoding="utf-8")
    ctx = _ctx(tmp_path, Cap.MULTICAM, {"movimento": "giro"}, video=clipe_sintetico)
    with pytest.raises(ProviderError, match="corte' ou 'suave"):
        FfmpegLocal().run(ctx)
    ctx = _ctx(tmp_path, Cap.MULTICAM, {"zoom": 1.4}, video=clipe_sintetico, transcricao=arquivo)
    basis = FfmpegLocal().run(ctx).cost_basis
    assert basis["cortes"] == "pela fala" and basis["zoom"] == 1.4
    assert basis["planos"][1]["inicio"] in cameras.pontos_de_corte(
        json.loads(arquivo.read_text(encoding="utf-8"))
    )


def test_efeitos_sonoros_sao_gerados_curtos(tmp_path: Path):
    sons = som.gerar_efeitos(tmp_path / "fx")
    assert set(sons) == {"whoosh", "pop"}
    for caminho in sons.values():
        assert caminho.is_file()
        duracao = float(
            subprocess.run(
                [get_settings().tool("ffprobe"), "-v", "error", "-show_entries",
                 "format=duration", "-of", "csv=p=0", str(caminho)],
                capture_output=True, text=True, check=True,
            ).stdout  # fmt: skip
        )
        assert 0.05 < duracao <= 0.5
    assert som.gerar_efeitos(tmp_path / "fx") == sons  # segunda vez: usa o que já existe


def test_cortes_dos_planos_whoosh_ao_fechar_e_pop_ao_abrir():
    planos = [{"inicio": 0, "tipo": "aberto"}, {"inicio": 2.5, "tipo": "fechado"},
              {"inicio": 5.0, "tipo": "aberto"}]  # fmt: skip
    assert som.cortes_dos_planos(planos) == [(2.5, "whoosh"), (5.0, "pop")]


def test_som_so_normaliza_sem_efeitos_e_sem_trilha(clipe_sintetico: Path, tmp_path: Path):
    ctx = _ctx(tmp_path, Cap.AUDIO_MASTER, {"efeitos": "nenhum"}, video=clipe_sintetico)
    result = FfmpegLocal().run(ctx)
    assert result.evidence == Evidence.DETERMINISTIC and result.cost_usd == 0
    basis = result.cost_basis
    assert basis["efeitos_colocados"] == 0 and basis["trilha"] is None
    assert basis["volume_depois_lufs"] == pytest.approx(som.ALVO_LUFS, abs=1.0)
    antes, depois = ffmpeg.probe(clipe_sintetico), ffmpeg.probe(result.outputs["video"])
    assert depois.duration == pytest.approx(antes.duration, abs=0.1)
    assert depois.has_audio and depois.video_codec == antes.video_codec


def test_som_com_efeitos_nos_cortes_e_trilha(clipe_sintetico: Path, tmp_path: Path):
    planos = tmp_path / "planos.json"
    planos.write_text(json.dumps([{"inicio": 0, "tipo": "aberto"},
                                  {"inicio": 3.0, "tipo": "fechado"}]))  # fmt: skip
    params = {"efeitos": "marcado", "trilha": str(clipe_sintetico), "volume_trilha": 0.2}
    ctx = _ctx(tmp_path, Cap.AUDIO_MASTER, params, video=clipe_sintetico, planos=planos)
    result = FfmpegLocal().run(ctx)
    assert result.cost_basis["efeitos_colocados"] == 1
    assert result.cost_basis["trilha"] == clipe_sintetico.name
    depois = ffmpeg.probe(result.outputs["video"])
    assert depois.duration == pytest.approx(6.0, abs=0.1) and depois.has_audio


def test_som_recusa_trilha_inexistente_e_efeito_invalido(clipe_sintetico: Path, tmp_path: Path):
    for params, trecho in (({"trilha": str(tmp_path / "nao.mp3")}, "confira o caminho"),
                           ({"efeitos": "explosao"}, "nenhum, sutil ou marcado")):  # fmt: skip
        with pytest.raises(ProviderError, match=trecho):
            FfmpegLocal().run(_ctx(tmp_path, Cap.AUDIO_MASTER, params, video=clipe_sintetico))


def test_video_sem_audio_nao_quebra_cameras_nem_som(tmp_path: Path):
    mudo = tmp_path / "mudo.mp4"
    ffmpeg._ffmpeg("-f", "lavfi", "-i", "testsrc2=s=320x568:r=30:d=4",
                   "-pix_fmt", "yuv420p", str(mudo))  # fmt: skip
    cam = FfmpegLocal().run(_ctx(tmp_path, Cap.MULTICAM, video=mudo))
    info = ffmpeg.probe(cam.outputs["video"])
    assert not info.has_audio and info.duration == pytest.approx(4.0, abs=0.1)
    result = FfmpegLocal().run(_ctx(tmp_path, Cap.AUDIO_MASTER, video=cam.outputs["video"]))
    assert "sem faixa de áudio" in result.cost_basis["motivo"]
    assert result.outputs["video"].read_bytes() == cam.outputs["video"].read_bytes()


# ------------------------------------------------------------ receitas pelo motor


@pytest.fixture
def whisper_falso(monkeypatch: pytest.MonkeyPatch) -> None:
    pausas = [1.6, 3.4, 4.6]
    monkeypatch.setattr(
        whisper_local, "_transcrever", lambda path, modelo, idioma: _transcricao(6.0, pausas)
    )


def _importar(clipe: Path) -> str:
    with session_scope() as session:
        project = services.create_project(session, "Projeto Acabamento")
        return services.import_source(session, project, clipe, rights=Rights.OWN).id


def _criar(source_id: str, receita: str, overrides: dict | None = None, **params) -> str:
    with session_scope() as session:
        source = services.get_source(session, source_id)
        return engine.create_job(
            session,
            project_id=source.project_id,
            source_id=source.id,
            recipe_id=receita,
            params=params,
            provider_overrides=overrides or {},
        ).id


def test_receita_acabar_de_ponta_a_ponta(clipe_sintetico: Path, whisper_falso: None):
    job_id = _criar(_importar(clipe_sintetico), "acabar", efeitos="sutil")
    assert engine.run_job(job_id) == Status.DONE
    with session_scope() as session:
        job = session.get(Job, job_id)
        assert [t.key for t in job.tasks] == [
            "final/transcrever", "final/cameras", "final/legendar", "final/som"
        ]
        tarefas = {t.key: t for t in job.tasks}
        # A legenda entra DEPOIS das câmeras; o som recebe a lista de planos.
        assert tarefas["final/legendar"].inputs["video"] == {"task": "final/cameras",
                                                              "output": "video"}  # fmt: skip
        assert tarefas["final/som"].inputs["planos"] == {"task": "final/cameras",
                                                         "output": "planos"}  # fmt: skip
        cam = tarefas["final/cameras"].last_good_attempt
        assert cam.provider == "ffmpeg" and cam.evidence == Evidence.DETERMINISTIC
        assert cam.cost_basis["cortes"] == "pela fala"
        assert tarefas["final/som"].last_good_attempt.cost_basis["efeitos_colocados"] >= 1
        summary = engine.summarize(session, job_id)
        assert summary.delivered == "final/som"
        assert summary.output_seconds == pytest.approx(6.0, abs=0.2)
        video = session.get(Artifact, summary.outputs["final/som"])
        assert ffmpeg.probe(artifacts.local_path(video)).has_audio


def test_acabar_so_com_som_nao_transcreve(clipe_sintetico: Path):
    job_id = _criar(_importar(clipe_sintetico), "acabar", legendas=False, cameras=False)
    with session_scope() as session:
        job = session.get(Job, job_id)
        assert [t.key for t in job.tasks] == ["final/som"]
        assert "planos" not in job.tasks[0].inputs


def test_acabar_tudo_desligado_da_erro_em_portugues(clipe_sintetico: Path):
    with pytest.raises(ValueError, match="ligue pelo menos"):
        _criar(_importar(clipe_sintetico), "acabar", legendas=False, cameras=False, som=False)


def test_legendar_continua_so_com_legendas(clipe_sintetico: Path):
    job_id = _criar(_importar(clipe_sintetico), "legendar", cameras=True, som=True)
    with session_scope() as session:
        keys = [t.key for t in session.get(Job, job_id).tasks]
    assert keys == ["final/transcrever", "final/legendar"]


_SIMULADO = {Cap.REPLACE_CHARACTER: "simulado", Cap.KEYFRAME: "simulado"}


def test_modelar_com_cameras_e_som_compara_com_o_ultimo_elo(clipe_sintetico: Path):
    job_id = _criar(_importar(clipe_sintetico), "modelar", _SIMULADO, cameras=True, som=True)
    with session_scope() as session:
        tarefas = {t.key: t for t in session.get(Job, job_id).tasks}
    assert len(tarefas) == 12 + 3  # transcrever, câmeras, som
    assert tarefas["final/comparar"].inputs["direita"] == {"task": "final/som", "output": "video"}
    assert tarefas["final/transcrever"].inputs["video"] == {"task": "final/montar",
                                                            "output": "video"}  # fmt: skip


def test_modelar_sem_os_parametros_novos_mantem_12_etapas(clipe_sintetico: Path):
    job_id = _criar(_importar(clipe_sintetico), "modelar", _SIMULADO)
    with session_scope() as session:
        keys = [t.key for t in session.get(Job, job_id).tasks]
    assert len(keys) == 12
    assert keys[-3:] == ["final/original", "final/montar", "final/comparar"]


def _fala_pontuada() -> dict:
    """30 s de fala contínua (sem pausas): uma palavra a cada 0,5 s; vírgula a cada 4
    palavras e ponto final a cada 8. Os pedaços da transcrição quebram NO MEIO da frase
    (a cada 5 palavras), como o Whisper faz com fala humana."""
    palavras = []
    for i in range(60):
        texto = f"p{i}"
        if (i + 1) % 8 == 0:
            texto += "."
        elif (i + 1) % 4 == 0:
            texto += ","
        palavras.append({"inicio": round(i * 0.5, 3), "fim": round(i * 0.5 + 0.5, 3),
                         "palavra": texto})  # fmt: skip
    segmentos = []
    for k in range(0, 60, 5):
        grupo = palavras[k : k + 5]
        texto = " ".join(w["palavra"] for w in grupo)
        segmentos.append({"inicio": grupo[0]["inicio"], "fim": grupo[-1]["fim"],
                          "texto": texto, "palavras": grupo})  # fmt: skip
    return {"segmentos": segmentos}


def test_forca_dos_pontos_fim_de_frase_vale_mais_que_virgula_pausa_e_emenda():
    pontos = dict(cameras.pontos_com_forca(_fala_pontuada()))
    assert pontos[4.0] == cameras.FIM_DE_FRASE  # depois de "p7."
    assert pontos[2.0] == cameras.VIRGULA  # depois de "p3,"
    assert pontos[2.5] == cameras.EMENDA  # emenda de dois pedaços no meio da frase
    com_pausa = {"segmentos": [{"inicio": 0.0, "fim": 2.0, "palavras": [
        {"inicio": 0.0, "fim": 0.5, "palavra": "um"},
        {"inicio": 1.0, "fim": 2.0, "palavra": "dois"},
    ]}]}  # fmt: skip
    assert cameras.pontos_com_forca(com_pausa) == [(0.75, cameras.PAUSA)]


@pytest.mark.parametrize("semente", range(6))
def test_cortes_caem_em_fim_de_frase_e_nunca_na_emenda_do_meio_da_frase(semente: int):
    """Defeito achado na prova com fala humana (2026-12-10): 9 de 28 cortes no meio da frase,
    porque o corte seguia os pedaços do Whisper. Há um ponto final a cada 4 s e todo plano
    tem janela de 1,5 a 5 s: sempre existe um fim de frase ao alcance."""
    transcricao = _fala_pontuada()
    forcas = dict(cameras.pontos_com_forca(transcricao))
    planos = cameras.planejar_planos(30.0, transcricao, semente=semente)
    _confere_regras(planos, 30.0)
    cortes = [p.inicio for p in planos[1:]]
    assert len(cortes) >= 5
    assert all(forcas[c] == cameras.FIM_DE_FRASE for c in cortes), [(c, forcas[c]) for c in cortes]
