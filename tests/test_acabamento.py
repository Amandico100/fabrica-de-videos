"""Acabamento local (SPEC-006): transcrição e legendas queimadas. Sem rede, sem modelo."""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

from fabrica import artifacts, engine, services
from fabrica.config import get_settings
from fabrica.db import Artifact, Evidence, Job, Rights, Status, session_scope
from fabrica.media import ffmpeg, legendas
from fabrica.providers import whisper_local
from fabrica.providers.base import Cap, ProviderError, RunContext
from fabrica.providers.ffmpeg_local import FfmpegLocal
from fabrica.providers.whisper_local import WhisperLocal

FRASE = ["Olá,", "pessoal!", "Hoje", "vamos", "fazer", "um", "bolo", "de", "cenoura",
         "com", "cobertura", "maravilhosa."]  # fmt: skip


def _transcricao_falsa(path: Path, modelo: str, idioma: str | None) -> dict:
    """Faz o papel do Whisper: 12 palavras espalhadas entre 0,2 s e 5,0 s."""
    palavras = [
        {"inicio": round(0.2 + i * 0.4, 3), "fim": round(0.55 + i * 0.4, 3), "palavra": p}
        for i, p in enumerate(FRASE)
    ]
    return {
        "idioma": "pt",
        "segmentos": [
            {"inicio": 0.2, "fim": 1.0, "texto": " ".join(FRASE[:2]), "palavras": palavras[:2]},
            {"inicio": 1.0, "fim": 5.0, "texto": " ".join(FRASE[2:]), "palavras": palavras[2:]},
        ],
    }


@pytest.fixture
def whisper_falso(monkeypatch: pytest.MonkeyPatch) -> list[str]:
    chamadas: list[str] = []

    def falso(path: Path, modelo: str, idioma: str | None) -> dict:
        chamadas.append(modelo)
        return _transcricao_falsa(path, modelo, idioma)

    monkeypatch.setattr(whisper_local, "_transcrever", falso)
    return chamadas


def _ctx(tmp_path: Path, cap: str, **inputs: Path) -> RunContext:
    workdir = tmp_path / "trabalho"
    workdir.mkdir(exist_ok=True)
    return RunContext(capability=cap, params={}, inputs=dict(inputs), workdir=workdir)


def _faixas(video: Path, t: float) -> tuple[bytes, int, int]:
    """Quadro em tons de cinza (bytes crus) no instante t, com largura e altura."""
    info = ffmpeg.probe(video)
    out = subprocess.run(
        [get_settings().tool("ffmpeg"), "-v", "error", "-ss", f"{t:.3f}", "-i", str(video),
         "-frames:v", "1", "-f", "rawvideo", "-pix_fmt", "gray", "-"],
        capture_output=True, check=True,
    ).stdout  # fmt: skip
    return out, info.width, info.height


def _diferenca(a: bytes, b: bytes, w: int, h: int, de: float, ate: float) -> float:
    ini, fim = int(h * de) * w, int(h * ate) * w
    return sum(abs(x - y) for x, y in zip(a[ini:fim], b[ini:fim], strict=True)) / (fim - ini)


# ------------------------------------------------------------ blocos e ASS


def test_blocos_tem_no_maximo_3_palavras_e_20_caracteres():
    blocos = legendas.dividir_em_blocos(_transcricao_falsa(Path("x"), "small", None))
    assert all(len(b.palavras) <= 3 and len(b.texto) <= 20 for b in blocos)
    # todas as palavras aparecem, na ordem, e nenhum bloco atravessa a troca de frase
    assert [p.texto for b in blocos for p in b.palavras] == FRASE
    assert blocos[0].texto == "Olá, pessoal!"
    # os blocos seguem o tempo das palavras e não se sobrepõem
    assert blocos[0].inicio == pytest.approx(0.2)
    assert all(a.fim <= b.inicio + 1e-9 for a, b in zip(blocos, blocos[1:], strict=False))


def test_palavra_longa_vira_bloco_sozinha_e_segmento_sem_palavras_reparte_o_tempo():
    transcricao = {
        "segmentos": [
            {"inicio": 0.0, "fim": 1.0, "texto": "inconstitucionalissimamente sim",
             "palavras": []},
        ]
    }  # fmt: skip
    blocos = legendas.dividir_em_blocos(transcricao)
    assert [b.texto for b in blocos] == ["inconstitucionalissimamente", "sim"]
    assert blocos[1].inicio == pytest.approx(0.5)


def test_ass_escapa_chaves_barra_quebra_de_linha_e_mantem_acentos():
    assert legendas.escapar_ass("a{\\b1}c\\Nd\ne  ação") == "a(/b1)c/Nd e ação"
    bloco = legendas.Bloco(0.0, 1.0, [legendas.Palavra(0.0, 1.0, "{\\pos(1,1)}coração\n")])
    texto = legendas.montar_ass([bloco], largura=720, altura=1280, estilo="bloco")
    dialogo = next(linha for linha in texto.splitlines() if linha.startswith("Dialogue:"))
    assert dialogo.endswith(",(/pos(1,1))coração")
    assert "{" not in dialogo and "\\" not in dialogo


def test_ass_vertical_tamanho_posicao_e_estilo_destaque():
    blocos = legendas.dividir_em_blocos(_transcricao_falsa(Path("x"), "small", None))
    texto = legendas.montar_ass(
        blocos, largura=720, altura=1280, estilo="destaque", cor_destaque="#FFE600"
    )
    estilo = next(linha for linha in texto.splitlines() if linha.startswith("Style:"))
    campos = estilo.split(",")
    assert int(campos[2]) == round(720 * 0.085)  # tamanho proporcional ao quadro
    assert campos[3] == "&H00FFFFFF" and campos[5] == "&H00000000"  # branco, contorno preto
    assert campos[18] == "2" and int(campos[21]) == round(1280 * 0.27)  # base a ~73% da altura
    dialogos = [linha for linha in texto.splitlines() if linha.startswith("Dialogue:")]
    assert len(dialogos) == len(FRASE)  # um evento por palavra falada
    assert all("{\\c&H0000E6FF&}" in d for d in dialogos)  # amarelo em ordem BGR
    assert dialogos[0].split(",")[1] == "0:00:00.20"


def test_estilo_e_cor_invalidos_dao_erro_em_portugues():
    with pytest.raises(ValueError, match="estilo de legenda"):
        legendas.montar_ass([], largura=10, altura=10, estilo="neon")
    with pytest.raises(ValueError, match="não reconhecida"):
        legendas.cor_ass("roxo-galáctico")
    assert legendas.cor_ass("amarelo") == "&H0000E6FF"


@pytest.mark.skipif(os.name != "nt", reason="caminho com letra de unidade só no Windows")
def test_caminho_do_filtro_escapa_unidade_e_aspas_no_windows():
    assert ffmpeg.filter_path(Path("C:\\Pasta X\\VÍDEOS\\leg.ass")) == (
        "'C\\:/Pasta X/VÍDEOS/leg.ass'"
    )
    assert ffmpeg.filter_path(Path("C:/a'b/c.ass")) == "'C\\:/a'\\''b/c.ass'"


# ------------------------------------------------------------ provedores


def test_legenda_queimada_de_verdade_mantem_som_duracao_e_resolucao(
    clipe_sintetico: Path, tmp_path: Path
):
    transcricao = tmp_path / "transcricao.json"
    transcricao.write_text(json.dumps(_transcricao_falsa(clipe_sintetico, "small", None)))
    ctx = _ctx(tmp_path, Cap.CAPTIONS, video=clipe_sintetico, transcricao=transcricao)
    ctx.params = {"estilo_legenda": "bloco"}
    result = FfmpegLocal().run(ctx)
    assert result.evidence == Evidence.DETERMINISTIC and result.cost_usd == 0
    assert result.cost_basis["blocos"] >= 4
    saida = result.outputs["video"]
    antes, depois = ffmpeg.probe(clipe_sintetico), ffmpeg.probe(saida)
    assert depois.duration == pytest.approx(antes.duration, abs=0.1)
    assert (depois.width, depois.height) == (antes.width, antes.height)
    assert depois.fps == pytest.approx(antes.fps, abs=0.01)
    assert depois.has_audio
    # Em 0,8 s o bloco "Olá, pessoal!" está na tela: a faixa da legenda muda muito,
    # o alto do quadro quase nada (só a diferença da recompressão).
    a, w, h = _faixas(clipe_sintetico, 0.8)
    b, _, _ = _faixas(saida, 0.8)
    faixa = _diferenca(a, b, w, h, 0.62, 0.76)
    topo = _diferenca(a, b, w, h, 0.0, 0.30)
    assert faixa > 8 and faixa > 5 * topo


def test_transcricao_vazia_copia_o_video_e_registra_o_motivo(
    clipe_sintetico: Path, tmp_path: Path
):
    vazia = tmp_path / "vazia.json"
    vazia.write_text(json.dumps(whisper_local.transcricao_vazia(6.0)))
    result = FfmpegLocal().run(
        _ctx(tmp_path, Cap.CAPTIONS, video=clipe_sintetico, transcricao=vazia)
    )
    assert result.outputs["video"].read_bytes() == clipe_sintetico.read_bytes()
    assert "sem fala" in result.cost_basis["motivo"]


def test_transcritor_grava_json_com_palavras_e_registra_custo_zero(
    clipe_sintetico: Path, tmp_path: Path, whisper_falso: list[str]
):
    ctx = _ctx(tmp_path, Cap.TRANSCRIBE, video=clipe_sintetico)
    ctx.params = {"modelo_whisper": "base"}
    result = WhisperLocal().run(ctx)
    assert whisper_falso == ["base"]
    dados = json.loads(result.outputs["transcricao"].read_text(encoding="utf-8"))
    assert set(dados) == {"idioma", "duracao", "texto", "segmentos"}
    assert dados["texto"].startswith("Olá, pessoal! Hoje")
    assert dados["segmentos"][0]["palavras"][0] == {"inicio": 0.2, "fim": 0.55, "palavra": "Olá,"}
    assert result.evidence == Evidence.GENERATIVE and result.cost_usd == 0
    assert result.cost_basis["tipo"] == "cpu-local"
    assert result.cost_basis["modelo"] == "faster-whisper base int8"


def test_audio_para_o_whisper_sai_do_nosso_ffmpeg_em_16khz_mono(clipe_sintetico: Path):
    audio = whisper_local._audio_16k(clipe_sintetico)
    assert str(audio.dtype) == "float32"
    assert len(audio) == pytest.approx(6.0 * 16000, rel=0.02)
    assert float(abs(audio).max()) > 0.05  # o tom de 440 Hz está lá


def test_video_sem_audio_da_transcricao_vazia_sem_chamar_o_modelo(
    tmp_path: Path, whisper_falso: list[str]
):
    mudo = tmp_path / "mudo.mp4"
    ffmpeg._ffmpeg("-f", "lavfi", "-i", "color=c=gray:s=320x568:r=30:d=1",
                   "-pix_fmt", "yuv420p", str(mudo))  # fmt: skip
    result = WhisperLocal().run(_ctx(tmp_path, Cap.TRANSCRIBE, video=mudo))
    dados = json.loads(result.outputs["transcricao"].read_text(encoding="utf-8"))
    assert dados["segmentos"] == [] and dados["texto"] == ""
    assert whisper_falso == [] and result.cost_basis["motivo"] == "vídeo sem áudio"


def test_modelo_invalido_e_biblioteca_ausente_dao_erro_que_diz_o_que_fazer(
    clipe_sintetico: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    ctx = _ctx(tmp_path, Cap.TRANSCRIBE, video=clipe_sintetico)
    ctx.params = {"modelo_whisper": "large-v3"}
    with pytest.raises(ProviderError, match="tiny, base, small"):
        WhisperLocal().run(ctx)
    monkeypatch.setitem(sys.modules, "faster_whisper", None)
    monkeypatch.setattr(whisper_local, "_CACHE", {})
    with pytest.raises(ProviderError, match="uv sync --extra bancada"):
        whisper_local._carregar("small")


# ------------------------------------------------------------ receitas pelo motor


def _importar(clipe: Path) -> str:
    with session_scope() as session:
        project = services.create_project(session, "Projeto Legendas")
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


def test_receita_legendar_de_ponta_a_ponta(clipe_sintetico: Path, whisper_falso: list[str]):
    job_id = _criar(_importar(clipe_sintetico), "legendar", estilo_legenda="destaque")
    assert engine.run_job(job_id) == Status.DONE
    with session_scope() as session:
        job = session.get(Job, job_id)
        assert [t.key for t in job.tasks] == ["final/transcrever", "final/legendar"]
        tentativa = job.tasks[0].last_good_attempt
        assert tentativa.provider == "whisper-local" and tentativa.model == "whisper-small"
        summary = engine.summarize(session, job_id)
        assert engine.worst_evidence(summary) == Evidence.GENERATIVE
        assert set(summary.outputs) == {"final/legendar"}
        assert summary.output_seconds == pytest.approx(6.0, abs=0.2)
        video = session.get(Artifact, summary.outputs["final/legendar"])
        assert ffmpeg.probe(artifacts.local_path(video)).has_audio


_SIMULADO = {Cap.REPLACE_CHARACTER: "simulado", Cap.KEYFRAME: "simulado"}


def test_modelar_com_legendas_termina_e_continua_simulado(
    clipe_sintetico: Path, whisper_falso: list[str]
):
    job_id = _criar(_importar(clipe_sintetico), "modelar", _SIMULADO, legendas=True)
    assert engine.run_job(job_id) == Status.DONE
    with session_scope() as session:
        job = session.get(Job, job_id)
        comparar = next(t for t in job.tasks if t.key == "final/comparar")
        assert comparar.inputs["direita"] == {"task": "final/legendar", "output": "video"}
        summary = engine.summarize(session, job_id)
        assert summary.tasks_done == summary.tasks_total == 14
        assert engine.worst_evidence(summary) == Evidence.SIMULATED
        assert "final/legendar" in summary.outputs


def test_modelar_sem_legendas_mantem_o_plano_de_hoje(clipe_sintetico: Path):
    job_id = _criar(_importar(clipe_sintetico), "modelar", _SIMULADO)
    with session_scope() as session:
        keys = [t.key for t in session.get(Job, job_id).tasks]
    assert len(keys) == 12
    assert keys[-3:] == ["final/original", "final/montar", "final/comparar"]
    assert not any("legendar" in k or "transcrever" in k for k in keys)
