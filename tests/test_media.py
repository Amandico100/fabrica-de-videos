from __future__ import annotations

from pathlib import Path

import pytest

from fabrica.media import ffmpeg


def test_probe_le_o_basico(clipe_sintetico: Path):
    info = ffmpeg.probe(clipe_sintetico)
    assert (info.width, info.height) == (360, 640)
    assert info.duration == pytest.approx(6.0, abs=0.15)
    assert info.fps == pytest.approx(30, abs=0.1)
    assert info.has_audio


def test_detecta_os_dois_cortes(clipe_sintetico: Path):
    cuts = ffmpeg.detect_cuts(clipe_sintetico)
    assert len(cuts) == 2
    assert cuts[0] == pytest.approx(2.0, abs=0.1)
    assert cuts[1] == pytest.approx(4.0, abs=0.1)


def test_tomadas_cobrem_o_video_sem_buraco():
    shots = ffmpeg.shots_from_cuts([2.0, 4.0], 6.0)
    assert shots == [(0.0, 2.0), (2.0, 4.0), (4.0, 6.0)]


def test_corte_colado_no_fim_nao_vira_tomada_minuscula():
    shots = ffmpeg.shots_from_cuts([2.0, 5.8], 6.0)
    assert shots == [(0.0, 2.0), (2.0, 6.0)]


def test_video_sem_corte_vira_uma_tomada():
    assert ffmpeg.shots_from_cuts([], 3.2) == [(0.0, 3.2)]


def test_tomada_longa_e_quebrada_em_partes_iguais():
    parts = ffmpeg.split_long([(0.0, 25.0)], max_len=10.0)
    assert len(parts) == 3
    assert parts[0][0] == 0.0 and parts[-1][1] == 25.0
    assert all(end - start <= 10.0 for start, end in parts)


def test_recorte_tem_a_duracao_pedida(clipe_sintetico: Path, tmp_path: Path):
    out = ffmpeg.cut(clipe_sintetico, tmp_path / "r.mp4", start=2.0, end=4.0)
    assert ffmpeg.probe(out).duration == pytest.approx(2.0, abs=0.1)


def test_colagem_soma_as_duracoes_e_aceita_parte_sem_audio(clipe_sintetico: Path, tmp_path: Path):
    a = ffmpeg.cut(clipe_sintetico, tmp_path / "a.mp4", start=0.0, end=2.0)
    b = ffmpeg.cut(clipe_sintetico, tmp_path / "b.mp4", start=4.0, end=6.0)
    mudo = tmp_path / "mudo.mp4"
    ffmpeg._ffmpeg("-i", str(b), "-an", "-c:v", "copy", str(mudo))
    out = ffmpeg.concat([a, mudo], tmp_path / "c.mp4", width=360, height=640, fps=30)
    info = ffmpeg.probe(out)
    assert info.duration == pytest.approx(4.0, abs=0.15)
    assert info.has_audio


def test_comparacao_lado_a_lado_dobra_a_largura(clipe_sintetico: Path, tmp_path: Path):
    out = ffmpeg.side_by_side(clipe_sintetico, clipe_sintetico, tmp_path / "lado.mp4", height=640)
    info = ffmpeg.probe(out)
    assert (info.width, info.height) == (720, 640)


def test_conformar_devolve_som_e_duracao_do_original(clipe_sintetico: Path, tmp_path: Path):
    # um "clipe gerado" típico: mudo, 16 quadros/s e mais curto que o recorte original
    original = ffmpeg.cut(clipe_sintetico, tmp_path / "original.mp4", start=0.0, end=2.0)
    gerado = tmp_path / "gerado.mp4"
    ffmpeg._ffmpeg(
        "-i", str(original), "-an", "-vf", "fps=16", "-t", "1.5",
        "-c:v", "libx264", "-pix_fmt", "yuv420p", str(gerado),
    )  # fmt: skip
    assert not ffmpeg.probe(gerado).has_audio
    saida, medidas = ffmpeg.conform(gerado, original, tmp_path / "ajustado.mp4")
    info = ffmpeg.probe(saida)
    assert info.has_audio
    assert info.duration == pytest.approx(2.0, abs=0.1)
    assert info.fps == pytest.approx(30, abs=0.5)
    assert medidas["som"] == "original" and medidas["duracao_gerada_s"] == pytest.approx(
        1.5, abs=0.1
    )


def test_texto_queimado_nao_carrega_caracteres_perigosos():
    assert ffmpeg._escape_text("SIMULADO - sem IA") == "SIMULADO - sem IA"
    assert ffmpeg._escape_text("a'b;c[d]e%f\\g") == "abcdefg"
    assert ffmpeg._escape_text("Tomada 3: ação") == "Tomada 3\\: ação"
