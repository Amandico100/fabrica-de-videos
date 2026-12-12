"""Montagem por blocos (fatia F2): ffmpeg de verdade com vídeos sintéticos pequenos.

Confere duração (a fusão não come tempo), tamanho, áudio preservado por bloco (silêncio onde
o bloco não tem som), imagem por cima mudando os pixels só no intervalo pedido e textos.
"""

from __future__ import annotations

import re
import subprocess
from pathlib import Path

import pytest

from fabrica.blocos import plano as pl
from fabrica.config import get_settings
from fabrica.media import ffmpeg
from fabrica.media import montagem_blocos as mb

L, A, FPS = 216, 384, 15



@pytest.fixture(autouse=True)
def sem_baixar_fontes(monkeypatch: pytest.MonkeyPatch):
    """Teste nunca usa a rede: estilo com fonte livre cai para a fonte do sistema."""
    from fabrica.media import estilos_loja

    monkeypatch.setattr(estilos_loja, "garantir_fontes",
                        lambda estilo: (not estilo.arquivos, "teste: sem baixar fontes"))

def _clipe(destino: Path, fonte: str, segundos: float, *, som: bool = True) -> Path:
    junta = ":" if "=" in fonte else "="
    args = ["-f", "lavfi", "-t", f"{segundos}", "-i", f"{fonte}{junta}size=360x640:rate=30"]
    if som:
        args += ["-f", "lavfi", "-t", f"{segundos}", "-i", "sine=frequency=500:sample_rate=48000"]
    ffmpeg._ffmpeg(*args, *ffmpeg._VIDEO_ARGS, *(ffmpeg._AUDIO_ARGS if som else []),
                   "-shortest" if som else "-an", str(destino))  # fmt: skip
    return destino


def _cor(destino: Path, cor: str, segundos: float, *, som: bool = False) -> Path:
    return _clipe(destino, f"color=c={cor}", segundos, som=som)


def _imagem(destino: Path, cor: str = "white", tamanho: str = "80x80") -> Path:
    ffmpeg._ffmpeg("-f", "lavfi", "-i", f"color=c={cor}:s={tamanho}", "-frames:v", "1",
                   str(destino))  # fmt: skip
    return destino


def _cinza(video: Path, t: float, x: int, y: int, w: int = 1, h: int = 1) -> float:
    """Brilho médio (0-255) de um retângulo do quadro em `t`."""
    cru = subprocess.run(
        [get_settings().tool("ffmpeg"), "-v", "error", "-ss", f"{t:.3f}", "-i", str(video),
         "-frames:v", "1", "-vf", f"crop={w}:{h}:{x}:{y},format=gray", "-f", "rawvideo", "-"],
        capture_output=True, check=True,
    ).stdout  # fmt: skip
    return sum(cru) / max(1, len(cru))


def _volume(video: Path, inicio: float, duracao: float) -> float:
    """Volume médio (dB) do trecho; silêncio dá -91 ou menos."""
    saida = subprocess.run(
        [get_settings().tool("ffmpeg"), "-v", "info", "-ss", f"{inicio:.3f}", "-t",
         f"{duracao:.3f}", "-i", str(video), "-af", "volumedetect", "-f", "null", "-"],
        capture_output=True, text=True, check=True,
    ).stderr  # fmt: skip
    achado = re.search(r"mean_volume: (-?[\d.]+|-inf) dB", saida)
    assert achado, saida[-500:]
    return -200.0 if achado.group(1) == "-inf" else float(achado.group(1))


def test_monta_em_ordem_com_fusao_sem_comer_tempo_e_audio_por_bloco(tmp_path):
    partes = [
        mb.Parte(_cor(tmp_path / "a.mp4", "red", 1.5, som=True), 1.5),
        mb.Parte(_clipe(tmp_path / "b.mp4", "testsrc2", 2.0, som=False), 2.0, "fusao"),
        mb.Parte(_cor(tmp_path / "c.mp4", "blue", 1.0, som=True), 1.0, "corte"),
    ]
    medidas = mb.montar(partes, tmp_path / "saida.mp4", largura=L, altura=A, fps=FPS)
    info = ffmpeg.probe(tmp_path / "saida.mp4")
    assert (info.width, info.height) == (L, A)
    assert info.has_audio
    assert info.duration == pytest.approx(4.5, abs=0.1)
    assert medidas["inicios"] == [0.0, 1.5, 3.5]
    assert medidas["fusoes_s"] == [0.0, 0.3, 0.0]
    video = tmp_path / "saida.mp4"
    # Áudio de cada bloco preservado; o bloco sem som ganhou silêncio.
    assert _volume(video, 0.1, 1.2) > -40
    assert _volume(video, 1.7, 1.6) < -80
    assert _volume(video, 3.6, 0.8) > -40
    # Ordem: vermelho no começo, azul no fim (cor média do quadro inteiro, canal de brilho).
    vermelho, azul = _cinza(video, 0.5, 0, 0, L, A), _cinza(video, 4.2, 0, 0, L, A)
    assert abs(vermelho - azul) > 10


def test_sobreposicao_muda_os_pixels_so_no_intervalo_pedido(tmp_path):
    base = _cor(tmp_path / "cinza.mp4", "0x404040", 3.0)
    selo = _imagem(tmp_path / "selo.png")
    partes = [mb.Parte(base, 3.0, sobreposicoes=[mb.Sobreposicao(selo, 1.0, 2.0, "centro")])]
    medidas = mb.montar(partes, tmp_path / "s.mp4", largura=L, altura=A, fps=FPS)
    video = tmp_path / "s.mp4"
    assert ffmpeg.probe(video).duration == pytest.approx(3.0, abs=0.1)
    assert medidas["sobreposicoes"] == [
        {"bloco": 1, "imagem": "selo.png", "de_s": 1.0, "ate_s": 2.0, "posicao": "centro"}]
    centro = (L // 2, A // 2)
    antes, durante, depois = (_cinza(video, t, *centro) for t in (0.5, 1.5, 2.6))
    assert antes < 100 and depois < 100
    assert durante > 200  # o selo branco está por cima
    assert _cinza(video, 1.5, 4, 4) < 100  # fora da imagem, nada muda


def test_sobreposicao_fica_no_bloco_certo_e_na_posicao(tmp_path):
    a = _cor(tmp_path / "a.mp4", "0x404040", 2.0)
    b = _cor(tmp_path / "b.mp4", "0x404040", 2.0)
    selo = _imagem(tmp_path / "selo.png")
    partes = [mb.Parte(a, 2.0), mb.Parte(b, 2.0, "corte",
                                         [mb.Sobreposicao(selo, 0.5, 1.5, "canto_direito")])]
    mb.montar(partes, tmp_path / "s.mp4", largura=L, altura=A, fps=FPS)
    video = tmp_path / "s.mp4"
    # canto direito: termina a 85% da largura, começa a 24% da altura (abaixo do texto)
    ponto = (int(L * 0.80), int(A * 0.24) + 10)
    assert _cinza(video, 1.0, *ponto) < 100  # bloco 1: nada
    assert _cinza(video, 3.0, *ponto) > 200  # bloco 2, de 2,5 a 3,5 s no vídeo
    assert _cinza(video, 3.8, *ponto) < 100


def test_etapa_com_textos_por_bloco_estilos_diferentes_e_chamada(tmp_path):
    plano = pl.normalizar({
        "global": {"estilo": "classico", "chamada": "Link na bio"},
        "blocos": [
            {"id": "um", "tipo": "b_roll", "duracao_s": 2, "fonte": {"material": "art_a"},
             "texto": {"tela": "Primeiro texto"}},
            {"id": "dois", "tipo": "b_roll", "duracao_s": 2, "fonte": {"material": "art_b"},
             "estilo": {"transicao": "fusao", "legenda": "achado", "entrada": "subir"}},
            {"id": "tres", "tipo": "b_roll", "duracao_s": 3, "fonte": {"material": "art_c"},
             "texto": {"tela": "Terceiro"}, "estilo": {"legenda": "suave"}},
        ],
    })  # fmt: skip
    plano["global"] |= {"largura": L, "altura": A, "fps": FPS}
    videos = [_cor(tmp_path / f"{i}.mp4", "0x404040", d)
              for i, d in enumerate((2.0, 2.0, 3.0))]  # fmt: skip
    saidas, basis = mb.montar_etapa(plano, videos, {}, tmp_path / "trab")
    video = saidas["video"]
    assert ffmpeg.probe(video).duration == pytest.approx(7.0, abs=0.1)
    assert basis["duracao_final_s"] == 7.0
    assert basis["textos_de_tela"] == 2
    assert basis["chamada_final"] == {"texto": "Link na bio", "na_tela_s": [4.4, 7.0]}
    assert [b["transicao"] for b in basis["blocos"]] == ["nenhuma", "fusao", "corte"]
    faixa = (0, int(A * 0.12), L, int(A * 0.12))  # onde fica o texto de tela do topo
    com_texto = _cinza(video, 1.0, *faixa)
    sem_texto = _cinza(video, 3.0, *faixa)  # bloco 2 não tem texto
    assert abs(com_texto - sem_texto) > 5
    ass = (tmp_path / "trab" / "textos.ass").read_text(encoding="utf-8")
    assert "PRIMEIRO TEXTO" not in ass and "Primeiro texto" in ass  # clássico não põe maiúsculas
    assert "\\move(" in ass  # 'suave' entra deslizando
    assert (tmp_path / "trab" / "chamada.ass").is_file()


def test_erros_claros_da_montagem(tmp_path):
    with pytest.raises(ValueError, match="nenhum bloco"):
        mb.montar([], tmp_path / "x.mp4")
    plano = pl.normalizar({"blocos": [CARTELA_SIMPLES]})
    with pytest.raises(ValueError, match="chegaram 0 vídeos"):
        mb.montar_etapa(plano, [], {}, tmp_path)
    plano = pl.normalizar({"blocos": [{**CARTELA_SIMPLES, "sobreposicoes": [
        {"imagem": "art_sumiu", "de_s": 0, "ate_s": 1}]}]})  # fmt: skip
    with pytest.raises(ValueError, match="não chegou"):
        mb.montar_etapa(plano, [tmp_path / "x.mp4"], {}, tmp_path)


CARTELA_SIMPLES = {"tipo": "cartela_de_texto", "duracao_s": 2, "texto": {"tela": "Oi"}}
