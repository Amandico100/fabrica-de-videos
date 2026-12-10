"""Montagem de vídeo a partir de imagens paradas (SPEC-007, receita `criar`).

Cada cena é uma imagem com movimento de câmera lento (aproximar, afastar, deslizar), na
duração em que a narração fala aquela cena. Nenhuma IA aqui: é montagem determinística.

Movimento sem tremor: o `zoompan` do ffmpeg arredonda a janela para pixels inteiros e treme
em movimento lento. Aqui a janela é amostrada pelo filtro `perspective`, que interpola abaixo
do pixel (o mesmo truque do movimento "suave" em `cameras.py`).
"""

from __future__ import annotations

import difflib
import random
import re
from pathlib import Path
from typing import Any

from fabrica.media import ffmpeg, legendas

MOVIMENTOS = ("aproximar", "deslizar-direita", "afastar", "deslizar-esquerda")
TRANSICOES = ("corte", "fusao")
AMPLITUDE_PADRAO = 0.10  # 10% de aproximação: perceptível e calmo
FOCO_Y = 0.42  # aproxima um pouco acima do centro (rosto de quem aparece no vertical)
CENA_MINIMA_S = 0.5
CONCORDANCIA_MINIMA = 0.6  # fração das palavras do roteiro achadas na fala


# ------------------------------------------------------------------ tempos das cenas


def _tokens(texto: str) -> list[str]:
    return re.findall(r"\w+", texto.lower())


def _proporcional(falas: list[str], fim_fala: float) -> list[tuple[float, float]]:
    pesos = [max(len(f.strip()), 1) for f in falas]
    total = sum(pesos)
    bordas, acumulado = [0.0], 0
    for peso in pesos:
        acumulado += peso
        bordas.append(round(fim_fala * acumulado / total, 3))
    return list(zip(bordas, bordas[1:], strict=False))


def tempos_das_cenas(
    falas: list[str], transcricao: dict[str, Any] | None, duracao_audio: float
) -> dict[str, Any]:
    """Onde começa e termina a fala de cada cena, pelos tempos por palavra da narração.

    Junta as palavras do roteiro às palavras da transcrição da voz (alinhamento de
    sequência). Se menos de 60% das palavras baterem, ou se alguma cena ficar sem palavra
    achada, reparte a duração da fala proporcional ao número de caracteres de cada cena.
    Devolve {"caminho", "motivo", "falas": [(início, fim) da fala de cada cena]}.
    """
    if not falas:
        raise ValueError("o roteiro não tem cenas")
    palavras = [
        p
        for s in (transcricao or {}).get("segmentos") or []
        for p in s.get("palavras") or []
    ]
    fala_tokens: list[tuple[str, float, float]] = []
    for p in palavras:
        for tok in _tokens(str(p.get("palavra", ""))):
            fala_tokens.append((tok, float(p["inicio"]), float(p["fim"])))
    roteiro: list[str] = []
    dono: list[int] = []  # cena de cada palavra do roteiro
    for i, fala in enumerate(falas):
        toks = _tokens(fala)
        roteiro += toks
        dono += [i] * len(toks)
    fim_fala = max((t[2] for t in fala_tokens), default=duracao_audio) or duracao_audio
    motivo = ""
    if not fala_tokens:
        motivo = "a narração veio sem tempo por palavra"
    elif not roteiro:
        motivo = "as falas do roteiro não têm palavras"
    else:
        casador = difflib.SequenceMatcher(
            None, roteiro, [t[0] for t in fala_tokens], autojunk=False
        )
        mapa: dict[int, int] = {}
        for bloco in casador.get_matching_blocks():
            for k in range(bloco.size):
                mapa[bloco.a + k] = bloco.b + k
        concordancia = len(mapa) / len(roteiro)
        cenas: list[tuple[float, float]] = []
        for i in range(len(falas)):
            achadas = [mapa[j] for j in range(len(roteiro)) if dono[j] == i and j in mapa]
            if not achadas:
                break
            cenas.append((fala_tokens[min(achadas)][1], fala_tokens[max(achadas)][2]))
        if concordancia < CONCORDANCIA_MINIMA:
            motivo = f"só {concordancia:.0%} das palavras do roteiro foram achadas na narração"
        elif len(cenas) < len(falas):
            motivo = f"a cena {len(cenas) + 1} não foi achada na narração"
        elif any(b[0] < a[0] for a, b in zip(cenas, cenas[1:], strict=False)):
            motivo = "as cenas apareceram fora de ordem na narração"
        else:
            return {
                "caminho": "pela fala",
                "motivo": f"{concordancia:.0%} das palavras do roteiro achadas na narração",
                "falas": [(round(a, 3), round(b, 3)) for a, b in cenas],
            }
    return {
        "caminho": "proporcional",
        "motivo": f"{motivo}; duração repartida pelo número de caracteres de cada cena",
        "falas": _proporcional(falas, fim_fala),
    }


def bordas_das_cenas(falas: list[tuple[float, float]], duracao_total: float) -> list[float]:
    """Instantes de troca de cena: no meio do silêncio entre a fala de uma e a da outra.

    A primeira começa em 0 e a última vai até o fim do vídeo. Nenhuma cena fica com menos
    de meio segundo (se a fala for curta demais, a troca anda para caber).
    """
    n = len(falas)
    bordas = [0.0]
    for i in range(1, n):
        meio = (falas[i - 1][1] + falas[i][0]) / 2
        bordas.append(meio)
    bordas.append(duracao_total)
    for i in range(1, n):  # mínimo por cena, da esquerda para a direita
        bordas[i] = max(bordas[i], bordas[i - 1] + CENA_MINIMA_S)
    for i in range(n - 1, 0, -1):  # e sem passar do fim
        bordas[i] = min(bordas[i], bordas[i + 1] - CENA_MINIMA_S)
    if any(b - a < CENA_MINIMA_S - 1e-6 for a, b in zip(bordas, bordas[1:], strict=False)):
        raise ValueError(
            f"o vídeo tem {duracao_total:.1f} s, curto demais para {n} cenas de pelo menos "
            f"{CENA_MINIMA_S} s; peça menos cenas ou uma narração mais longa"
        )
    return [round(b, 3) for b in bordas]


# ------------------------------------------------------------------ movimento


def movimentos_para(n: int, semente: int) -> list[str]:
    """Um movimento por cena, alternando os quatro; a semente escolhe por onde começa."""
    inicio = random.Random(semente).randrange(len(MOVIMENTOS))
    return [MOVIMENTOS[(inicio + i) % len(MOVIMENTOS)] for i in range(n)]


def filtro_movimento(movimento: str, quadros: int, amplitude: float) -> str:
    """Filtro `perspective` que move a janela de amostragem quadro a quadro (sem tremor).

    `in` é o número do quadro dentro da cena; o progresso tem início e fim suaves.
    """
    if movimento not in MOVIMENTOS:
        raise ValueError(f"movimento '{movimento}' não existe; use {', '.join(MOVIMENTOS)}")
    a = max(0.0, float(amplitude))
    p = f"(0.5-0.5*cos(PI*min(1,in/{max(quadros - 1, 1)})))"
    if movimento == "aproximar":
        z = f"(1+{a:.4f}*{p})"
    elif movimento == "afastar":
        z = f"(1+{a:.4f}*(1-{p}))"
    else:
        z = f"{1 + a:.4f}"
    largura, altura = f"(W/{z})", f"(H/{z})"
    if movimento.startswith("deslizar"):
        ida = p if movimento == "deslizar-direita" else f"(1-{p})"
        x0 = f"((W-{largura})*{ida})"
    else:
        x0 = f"((W-{largura})/2)"
    y0 = f"clip({FOCO_Y}*H-{altura}/2,0,H-{altura})"
    x1, y1 = f"({x0}+{largura})", f"({y0}+{altura})"
    return (
        f"perspective=x0='{x0}':y0='{y0}':x1='{x1}':y1='{y0}':"
        f"x2='{x0}':y2='{y1}':x3='{x1}':y3='{y1}':interpolation=cubic:eval=frame"
    )


# ------------------------------------------------------------------ textos de tela


def ass_textos_de_tela(
    textos: list[str], bordas: list[float], *, largura: int, altura: int
) -> str | None:
    """ASS com o texto de tela de cada cena no terço de cima (caixa escura, letra branca).

    A legenda da fala fica a ~73% da altura (ver `legendas.montar_ass`): os dois nunca se
    sobrepõem. Sem nenhum texto, devolve None.
    """
    eventos = []
    for i, texto in enumerate(textos):
        limpo = legendas.escapar_ass(texto or "")
        if not limpo:
            continue
        inicio, fim = bordas[i] + 0.1, bordas[i + 1] - 0.1
        if fim > inicio:
            eventos.append(
                f"Dialogue: 0,{legendas._tempo(inicio)},{legendas._tempo(fim)},Tela,,0,0,0,,"
                f"{limpo}"
            )
    if not eventos:
        return None
    nome_fonte = legendas.fonte()[0]
    tamanho = max(14, round(min(largura, altura) * 0.065))
    margem_lado = round(largura * 0.08)
    margem_cima = round(altura * 0.14)
    caixa = max(4, round(tamanho * 0.3))
    linhas = [
        "[Script Info]",
        "ScriptType: v4.00+",
        f"PlayResX: {largura}",
        f"PlayResY: {altura}",
        "WrapStyle: 0",
        "ScaledBorderAndShadow: yes",
        "",
        "[V4+ Styles]",
        "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, "
        "BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, "
        "BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding",
        # BorderStyle 3 = caixa opaca atrás do texto; Alignment 8 = em cima, no centro.
        f"Style: Tela,{nome_fonte},{tamanho},&H00FFFFFF,&H00FFFFFF,&H64000000,&H64000000,"
        f"-1,0,0,0,100,100,0,0,3,{caixa},0,8,{margem_lado},{margem_lado},{margem_cima},1",
        "",
        "[Events]",
        "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text",
        *eventos,
    ]
    return "\n".join(linhas) + "\n"


# ------------------------------------------------------------------ montagem


def montar(
    imagens: list[Path],
    bordas: list[float],
    audio: Path,
    dst: Path,
    *,
    largura: int,
    altura: int,
    fps: float,
    movimentos: list[str],
    amplitude: float = AMPLITUDE_PADRAO,
    transicao: str = "fusao",
    duracao_transicao: float = 0.25,
    ass: Path | None = None,
    fonts_dir: Path | None = None,
) -> Path:
    """Vídeo vertical: cada imagem preenche o quadro (recorte central), ganha o seu
    movimento e dura de bordas[i] a bordas[i+1]. O áudio é a narração, completada com
    silêncio até o fim. Fusão: a cena seguinte aparece por cima a partir da borda."""
    n = len(imagens)
    if n == 0 or len(bordas) != n + 1 or len(movimentos) != n:
        raise ValueError("montagem de cenas: número de imagens, bordas e movimentos não bate")
    if transicao not in TRANSICOES:
        raise ValueError(f"transição '{transicao}' não existe; use 'corte' ou 'fusao'")
    if largura % 2 or altura % 2:
        raise ValueError("largura e altura do vídeo precisam ser números pares")
    total = bordas[-1]
    duracoes = [b - a for a, b in zip(bordas, bordas[1:], strict=False)]
    fusao = transicao == "fusao" and n > 1
    t = min(max(float(duracao_transicao), 0.05), min(duracoes) / 2) if fusao else 0.0
    args: list[str] = []
    filtros: list[str] = []
    for i, imagem in enumerate(imagens):
        comprimento = duracoes[i] + (t if i < n - 1 else 0.0)
        quadros = max(1, round(comprimento * fps))
        args += ["-loop", "1", "-framerate", f"{fps:g}", "-t", f"{comprimento:.3f}",
                 "-i", str(imagem)]  # fmt: skip
        filtros.append(
            f"[{i}:v]scale={largura}:{altura}:force_original_aspect_ratio=increase:"
            f"flags=lanczos,crop={largura}:{altura},setsar=1,format=yuv444p,"
            f"{filtro_movimento(movimentos[i], quadros, amplitude)},"
            f"fps={fps:g},format=yuv420p,setpts=PTS-STARTPTS[c{i}]"
        )
    if fusao:
        atual = "c0"
        for i in range(1, n):
            saida = f"x{i}"
            filtros.append(
                f"[{atual}][c{i}]xfade=transition=fade:duration={t:.3f}:"
                f"offset={bordas[i]:.3f}[{saida}]"
            )
            atual = saida
    else:
        filtros.append("".join(f"[c{i}]" for i in range(n)) + f"concat=n={n}:v=1:a=0[x]")
        atual = "x"
    if ass is not None:
        legenda = f"subtitles=filename={ffmpeg.filter_path(ass)}"
        if fonts_dir is not None and fonts_dir.is_dir():
            legenda += f":fontsdir={ffmpeg.filter_path(fonts_dir)}"
        filtros.append(f"[{atual}]{legenda}[v]")
    else:
        filtros.append(f"[{atual}]null[v]")
    filtros.append(f"[{n}:a]aresample=48000,apad,atrim=0:{total:.3f}[a]")
    dst.parent.mkdir(parents=True, exist_ok=True)
    ffmpeg._ffmpeg(
        *args, "-i", str(audio),
        "-filter_complex", ";".join(filtros),
        "-map", "[v]", "-map", "[a]", *ffmpeg._VIDEO_ARGS, *ffmpeg._AUDIO_ARGS,
        "-r", f"{fps:g}", "-t", f"{total:.3f}", "-movflags", "+faststart", str(dst),
    )  # fmt: skip
    return dst


# ------------------------------------------------------------------ etapa completa

FOLGA_FINAL_S = 0.3  # respiro depois da última palavra (igual ao compose.voice)


def cenas_do_roteiro(roteiro: dict[str, Any], esperadas: int) -> list[dict[str, Any]]:
    """As cenas do roteiro, conferindo que o número bate com o de imagens."""
    cenas = roteiro.get("cenas") if isinstance(roteiro, dict) else None
    if not isinstance(cenas, list) or not cenas:
        raise ValueError("o roteiro não tem cenas; refaça a etapa do roteiro")
    if len(cenas) != esperadas:
        raise ValueError(
            f"o roteiro tem {len(cenas)} cenas, mas chegaram {esperadas} imagens; refaça o "
            "roteiro (ou o trabalho com o número de cenas certo)"
        )
    return cenas


def _numero(params: dict[str, Any], nome: str, padrao: float, minimo: float, maximo: float):
    try:
        valor = float(params.get(nome, padrao))
    except (TypeError, ValueError):
        raise ValueError(f"'{nome}' precisa ser um número") from None
    if not minimo <= valor <= maximo:
        raise ValueError(f"'{nome}' precisa estar entre {minimo:g} e {maximo:g} (veio {valor:g})")
    return valor


def montar_etapa(
    imagens: list[Path],
    audio: Path,
    transcricao: dict[str, Any] | None,
    roteiro: dict[str, Any],
    workdir: Path,
    params: dict[str, Any],
) -> tuple[dict[str, Path], dict[str, Any]]:
    """A etapa `final/montar-cenas` inteira: tempos → movimentos → textos → vídeo.

    Devolve as saídas ({"video", "cenas"}) e a base para o registro da tentativa.
    Erro de parâmetro ou de roteiro sobe como ValueError, com o que fazer.
    """
    import json

    from fabrica.media import audio as audio_mod

    cenas = cenas_do_roteiro(roteiro, len(imagens))
    largura = int(_numero(params, "largura", 1080, 64, 2160))
    altura = int(_numero(params, "altura", 1920, 64, 3840))
    fps = _numero(params, "fps", 30, 10, 60)
    amplitude = _numero(params, "amplitude_movimento", AMPLITUDE_PADRAO, 0, 0.3)
    transicao = str(params.get("transicao", "fusao"))
    duracao_transicao = _numero(params, "duracao_transicao", 0.25, 0.1, 1.0)
    semente = int(params.get("semente") or 0)
    duracao_audio = audio_mod.duracao(audio)
    total = round(duracao_audio + FOLGA_FINAL_S, 3)
    falas = [str(c.get("fala") or "") for c in cenas]
    tempos = tempos_das_cenas(falas, transcricao, duracao_audio)
    bordas = bordas_das_cenas(tempos["falas"], total)
    movimentos = movimentos_para(len(cenas), semente)
    textos = [str(c.get("texto_de_tela") or "") for c in cenas]
    ass_path = None
    fonts_dir = None
    usar_textos = bool(params.get("textos_de_tela", True))
    if usar_textos:
        texto_ass = ass_textos_de_tela(textos, bordas, largura=largura, altura=altura)
        if texto_ass:
            ass_path = workdir / "textos_de_tela.ass"
            ass_path.write_text(texto_ass, encoding="utf-8")
            fonts_dir = legendas.fonte()[1]
    dst = workdir / "cenas.mp4"
    montar(
        imagens, bordas, audio, dst, largura=largura, altura=altura, fps=fps,
        movimentos=movimentos, amplitude=amplitude, transicao=transicao,
        duracao_transicao=duracao_transicao, ass=ass_path, fonts_dir=fonts_dir,
    )  # fmt: skip
    relatorio = [
        {
            "numero": i + 1,
            "inicio": bordas[i],
            "fim": bordas[i + 1],
            "duracao_s": round(bordas[i + 1] - bordas[i], 3),
            "fala": tempos["falas"][i],
            "movimento": movimentos[i],
            "texto_de_tela": textos[i] if usar_textos else "",
        }
        for i in range(len(cenas))
    ]
    arquivo = workdir / "cenas.json"
    arquivo.write_text(
        json.dumps({"caminho": tempos["caminho"], "cenas": relatorio}, ensure_ascii=False,
                   indent=1), encoding="utf-8",
    )  # fmt: skip
    basis = {
        "tipo": "cpu-local",
        "o_que_e": (
            "vídeo de imagens geradas por IA com movimento de câmera feito pela montagem "
            "(não é vídeo com movimento gerado por IA)"
        ),
        "tempos_das_cenas": tempos["caminho"],
        "motivo_dos_tempos": tempos["motivo"],
        "cenas": relatorio,
        "resolucao": f"{largura}x{altura}",
        "fps": fps,
        "transicao": transicao if len(cenas) > 1 else "nenhuma (uma cena)",
        "duracao_transicao_s": duracao_transicao if transicao == "fusao" else 0,
        "amplitude_movimento": amplitude,
        "duracao_fala_s": round(duracao_audio, 3),
        "duracao_final_s": total,
        "audio": "narração (voz gerada), com silêncio no fim",
        "textos_de_tela": sum(1 for r in relatorio if r["texto_de_tela"]),
    }
    return {"video": dst, "cenas": arquivo}, basis
