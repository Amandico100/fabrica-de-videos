"""Legendas queimadas: transcrição (com tempo por palavra) → blocos curtos → arquivo ASS.

Só texto e conta, sem ffmpeg e sem IA: dá para testar tudo sem vídeo. Quem queima o ASS no
vídeo é `ffmpeg.burn_captions`.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

ESTILOS = ("bloco", "destaque")

_CORES = {
    "amarelo": "#FFE600",
    "verde": "#2BFF5A",
    "ciano": "#00E5FF",
    "rosa": "#FF3EA5",
    "laranja": "#FF8A00",
    "branco": "#FFFFFF",
}

# Fonte grossa sem serifa. A primeira que existir nesta máquina é a usada.
_FONTES = (
    ("C:/Windows/Fonts/ariblk.ttf", "Arial Black"),
    ("C:/Windows/Fonts/seguibl.ttf", "Segoe UI Black"),
    ("C:/Windows/Fonts/arialbd.ttf", "Arial"),
    ("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", "DejaVu Sans"),
)


@dataclass
class Palavra:
    inicio: float
    fim: float
    texto: str


@dataclass
class Bloco:
    inicio: float
    fim: float
    palavras: list[Palavra] = field(default_factory=list)

    @property
    def texto(self) -> str:
        return " ".join(p.texto for p in self.palavras)


def _palavras_do_segmento(seg: dict[str, Any]) -> list[Palavra]:
    """Palavras com tempo; se o segmento não trouxer, reparte o tempo pelo texto."""
    found = [
        Palavra(float(w["inicio"]), float(w["fim"]), str(w["palavra"]).strip())
        for w in seg.get("palavras") or []
        if str(w.get("palavra", "")).strip()
    ]
    if found:
        return found
    tokens = str(seg.get("texto", "")).split()
    if not tokens:
        return []
    start, end = float(seg["inicio"]), float(seg["fim"])
    step = max(end - start, 0.01) / len(tokens)
    return [
        Palavra(start + i * step, start + (i + 1) * step, tok) for i, tok in enumerate(tokens)
    ]


def dividir_em_blocos(
    transcricao: dict[str, Any],
    *,
    max_palavras: int = 3,
    max_caracteres: int = 20,
    pausa_quebra: float = 0.7,
    minimo_s: float = 0.35,
) -> list[Bloco]:
    """Blocos de até `max_palavras` / `max_caracteres`, seguindo o tempo das palavras.

    Quebra também na troca de segmento (frase) e em pausa longa. Uma palavra sozinha maior
    que o limite de caracteres vira um bloco só dela.
    """
    blocos: list[Bloco] = []
    for seg in transcricao.get("segmentos") or []:
        atual: Bloco | None = None
        for p in _palavras_do_segmento(seg):
            if atual is not None:
                cabe = (
                    len(atual.palavras) < max_palavras
                    and len(atual.texto) + 1 + len(p.texto) <= max_caracteres
                    and p.inicio - atual.fim <= pausa_quebra
                )
                if cabe:
                    atual.palavras.append(p)
                    atual.fim = p.fim
                    continue
                blocos.append(atual)
            atual = Bloco(p.inicio, p.fim, [p])
        if atual is not None:
            blocos.append(atual)
    # Tempo mínimo na tela, sem nunca invadir o bloco seguinte.
    for i, b in enumerate(blocos):
        limite = blocos[i + 1].inicio if i + 1 < len(blocos) else b.fim + minimo_s
        b.fim = max(b.fim, min(b.inicio + minimo_s, limite))
    return blocos


def escapar_ass(texto: str) -> str:
    """Texto seguro para uma linha `Dialogue` do ASS.

    `{` `}` abrem comandos de estilo e `\\` inicia códigos (`\\N`, `\\h`); o ASS não tem um
    escape confiável para eles em todas as versões do libass, então viram `(` `)` e `/`.
    Quebra de linha vira espaço (cada bloco é uma linha só). Acentos passam (arquivo UTF-8).
    """
    texto = texto.replace("\\", "/").replace("{", "(").replace("}", ")")
    return re.sub(r"\s+", " ", texto).strip()


def cor_ass(cor: str) -> str:
    """'#RRGGBB' ou nome ('amarelo') → '&H00BBGGRR' (ordem do ASS)."""
    valor = _CORES.get(cor.strip().lower(), cor.strip())
    if not re.fullmatch(r"#?[0-9a-fA-F]{6}", valor):
        raise ValueError(
            f"cor '{cor}' não reconhecida: use um nome ({', '.join(_CORES)}) ou #RRGGBB"
        )
    valor = valor.lstrip("#").upper()
    return f"&H00{valor[4:6]}{valor[2:4]}{valor[0:2]}"


def fonte() -> tuple[str, Path | None]:
    """Nome da fonte e a pasta dela (para o ffmpeg achar o arquivo no Windows)."""
    for arquivo, nome in _FONTES:
        if Path(arquivo).is_file():
            return nome, Path(arquivo).parent
    return "Arial", None


def _tempo(t: float) -> str:
    cs = max(0, round(t * 100))
    h, resto = divmod(cs, 360000)
    m, resto = divmod(resto, 6000)
    s, cs = divmod(resto, 100)
    return f"{h}:{m:02d}:{s:02d}.{cs:02d}"


def montar_ass(
    blocos: list[Bloco],
    *,
    largura: int,
    altura: int,
    estilo: str = "destaque",
    cor_destaque: str = "amarelo",
    nome_fonte: str | None = None,
) -> str:
    """Arquivo ASS completo. Posição: base do texto a ~73% da altura (faixa segura do Reels).

    Tamanho proporcional ao menor lado do quadro (vale para vertical e horizontal).
    """
    if estilo not in ESTILOS:
        raise ValueError(f"estilo de legenda '{estilo}' não existe: use {' ou '.join(ESTILOS)}")
    destaque = cor_ass(cor_destaque)
    nome_fonte = nome_fonte or fonte()[0]
    tamanho = max(16, round(min(largura, altura) * 0.085))
    contorno = max(2, round(tamanho * 0.09))
    margem_lado = round(largura * 0.06)
    margem_baixo = round(altura * 0.27)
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
        f"Style: Legenda,{nome_fonte},{tamanho},&H00FFFFFF,&H00FFFFFF,&H00000000,&H80000000,"
        f"-1,0,0,0,100,100,0,0,1,{contorno},0,2,{margem_lado},{margem_lado},{margem_baixo},1",
        "",
        "[Events]",
        "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text",
    ]
    for bloco in blocos:
        if estilo == "bloco":
            linhas.append(_evento(bloco.inicio, bloco.fim, escapar_ass(bloco.texto)))
            continue
        # Destaque: um evento por palavra falada, com o bloco inteiro na tela.
        for i, atual in enumerate(bloco.palavras):
            inicio = bloco.inicio if i == 0 else atual.inicio
            fim = bloco.palavras[i + 1].inicio if i + 1 < len(bloco.palavras) else bloco.fim
            partes = [
                f"{{\\c{destaque}&}}{escapar_ass(p.texto)}{{\\c&H00FFFFFF&}}"
                if j == i
                else escapar_ass(p.texto)
                for j, p in enumerate(bloco.palavras)
            ]
            linhas.append(_evento(inicio, max(fim, inicio + 0.01), " ".join(partes)))
    return "\n".join(linhas) + "\n"


def _evento(inicio: float, fim: float, texto: str) -> str:
    return f"Dialogue: 0,{_tempo(inicio)},{_tempo(fim)},Legenda,,0,0,0,,{texto}"


def transcricao_vazia(transcricao: dict[str, Any]) -> bool:
    return not any(_palavras_do_segmento(s) for s in transcricao.get("segmentos") or [])
