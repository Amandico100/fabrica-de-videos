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


# ------------------------------------------------------------------ posição na tela

POSICOES = ("auto", "baixo", "meio", "topo")
SOBRE_EXISTENTE = ("manter", "cobrir")
BASE_PADRAO = 0.73  # base do texto a 73% da altura: faixa segura do Reels (posição de sempre)
BASE_MEIO = 0.56  # "meio": o bloco fica centrado perto do meio, abaixo do rosto
TOPO = 0.12  # "topo": o alto do bloco a 12% (abaixo da barra do aplicativo)
ZONA_SEGURA = (0.10, 0.80)  # fora disso a interface do Reels/TikTok cobre
FOLGA_MIN = 0.04  # distância mínima (fração da altura) até a legenda que já existia
ROSTO_ACIMA, ROSTO_ABAIXO = 0.12, 0.14  # quanto do quadro o rosto ocupa acima/abaixo do foco
COBRIR_ALTURA_MAX = 0.16  # tarja maior que isso cobre demais o vídeo: não cobre
COBRIR_TOTAL_MAX = 0.25  # somando as faixas cobertas
COBRIR_VIZINHA = 0.2  # faixa a até 20% da principal é a mesma legenda (aproximada)


def tamanho_fonte(largura: int, altura: int) -> int:
    return max(16, round(min(largura, altura) * 0.085))


def altura_do_bloco(largura: int, altura: int) -> float:
    """Altura reservada para a legenda, em fração da altura.

    Um bloco tem no máximo 20 caracteres (`dividir_em_blocos`): com a fonte em 8,5% do menor
    lado, cabe numa linha só (medido: 18 caracteres ≈ 60% da largura num vídeo vertical).
    Reserva uma linha com contorno e 15% de sobra.
    """
    tamanho = tamanho_fonte(largura, altura)
    return 1.15 * (1.2 * tamanho + 2 * max(2, round(tamanho * 0.09))) / altura


@dataclass
class Posicao:
    base: float  # onde fica a BASE do texto (fração da altura); o texto cresce para cima
    nome: str  # baixo | meio | topo | livre (escolhida pela fábrica)
    motivo: str = ""
    cobrir: list[dict[str, float]] | None = None  # faixas cobertas com tarja ({y0, y1})

    def faixa(self, bloco: float) -> dict[str, float]:
        return {"y0": round(self.base - bloco, 3), "y1": round(self.base, 3)}


def _colide(y0: float, y1: float, faixas: list[tuple[float, float]]) -> bool:
    return any(y0 < b1 and a0 < y1 for a0, b1 in faixas)


def escolher_posicao(
    pedido: str,
    *,
    largura: int,
    altura: int,
    existentes: list[dict[str, float]] | None = None,
    rosto_y: float | None = None,
    sobre_existente: str = "manter",
    faixa_principal: dict[str, float] | None = None,
) -> Posicao:
    """Onde a legenda nova vai. Regra pura (sem vídeo), testada à parte.

    - `baixo`/`meio`/`topo`: posição fixa pedida pelo fundador (a fábrica obedece).
    - `auto` sem legenda existente: a posição de sempre (base a 73%).
    - `auto` com legenda existente: a base mais perto dos 73% em que o bloco (2 linhas) não
      encosta em nenhuma faixa de texto existente (folga de 4% da altura) nem no rosto, dentro
      da zona segura do Reels. `cobrir`: a faixa principal ganha uma tarja e a nossa vai NO
      LUGAR dela — só se a faixa couber (até 16% da altura); senão fica `manter`.
    """
    if pedido not in POSICOES:
        raise ValueError(f"legenda_posicao '{pedido}' não existe: use {', '.join(POSICOES)}")
    if sobre_existente not in SOBRE_EXISTENTE:
        raise ValueError("legenda_existente deve ser 'manter' ou 'cobrir'")
    bloco = altura_do_bloco(largura, altura)
    fixas = {"baixo": BASE_PADRAO, "meio": BASE_MEIO + bloco / 2, "topo": TOPO + bloco}
    if pedido != "auto":
        return Posicao(fixas[pedido], pedido, "posição escolhida no pedido")
    existentes = existentes or []
    if not existentes:
        return Posicao(BASE_PADRAO, "baixo", "sem legenda no vídeo: posição de sempre")
    motivo_cobrir = ""
    if sobre_existente == "cobrir" and faixa_principal:
        y0, y1 = float(faixa_principal["y0"]), float(faixa_principal["y1"])
        centro = (y0 + y1) / 2
        # A mesma legenda pode aparecer em duas alturas (o jogo de câmeras aproxima): cobre
        # todas as faixas perto da principal.
        cobrir = [f for f in existentes
                  if abs((float(f["y0"]) + float(f["y1"])) / 2 - centro) <= COBRIR_VIZINHA]
        alturas = [float(f["y1"]) - float(f["y0"]) for f in cobrir]
        if max(alturas) <= COBRIR_ALTURA_MAX and sum(alturas) <= COBRIR_TOTAL_MAX:
            # uma linha centrada na faixa principal, sem passar do quadro
            base = min(centro + bloco / 2, 0.97)
            return Posicao(round(base, 3), "livre", "no lugar da legenda antiga (coberta)",
                           cobrir=[{"y0": float(f["y0"]), "y1": float(f["y1"])}
                                   for f in cobrir])  # fmt: skip
        motivo_cobrir = (
            f"não cobri: a legenda antiga ocupa {round(sum(alturas) * 100)}% da altura "
            f"(limite {round(COBRIR_ALTURA_MAX * 100)}% por faixa e "
            f"{round(COBRIR_TOTAL_MAX * 100)}% no total); a nova ficou ao lado"
        )
    folga = max(FOLGA_MIN, 0.5 * tamanho_fonte(largura, altura) / altura)
    proibidas = [(float(f["y0"]) - folga, float(f["y1"]) + folga) for f in existentes]
    if rosto_y is not None:
        proibidas.append((rosto_y - ROSTO_ACIMA, rosto_y + ROSTO_ABAIXO))
    menor, maior = ZONA_SEGURA[0] + bloco, ZONA_SEGURA[1]
    grade = {round(menor + i * 0.005, 3) for i in range(int((maior - menor) / 0.005) + 1)}
    candidatas = sorted(grade | {BASE_PADRAO}, key=lambda b: (abs(b - BASE_PADRAO), b))
    for base in candidatas:
        if not _colide(base - bloco, base, proibidas):
            motivo = "longe da legenda que já estava no vídeo"
            if rosto_y is not None:
                motivo += " e do rosto"
            return Posicao(base, "livre", "; ".join(x for x in (motivo_cobrir, motivo) if x))
    # Nenhuma faixa livre: pelo menos não fica em cima do texto existente.
    sem_rosto = proibidas[: len(existentes)]
    for base in candidatas:
        if not _colide(base - bloco, base, sem_rosto):
            return Posicao(base, "livre", "sem faixa livre do rosto: só longe da legenda antiga")
    return Posicao(BASE_PADRAO, "baixo", "sem faixa livre na tela: posição de sempre")


def filtro_tarja(faixas: list[dict[str, float]]) -> str:
    """Filtro do ffmpeg que desfoca e escurece as faixas da legenda antiga (antes da nossa).

    Uma cadeia por faixa; a saída da última fica sem rótulo para a legenda entrar em seguida.
    """
    partes = []
    for i, faixa in enumerate(faixas):
        y0, y1 = float(faixa["y0"]), float(faixa["y1"])
        entrada = f"[v{i}]" if i else ""
        saida = f"[v{i + 1}]" if i + 1 < len(faixas) else ""
        partes.append(
            f"{entrada}split[base{i}][tarja{i}];[tarja{i}]crop=iw:ih*{y1 - y0:.4f}:0:"
            f"ih*{y0:.4f},gblur=sigma=18:steps=3,eq=brightness=-0.12[borrada{i}];"
            f"[base{i}][borrada{i}]overlay=0:main_h*{y0:.4f}{saida}"
        )
    return ";".join(partes)


def montar_ass(
    blocos: list[Bloco],
    *,
    largura: int,
    altura: int,
    estilo: str = "destaque",
    cor_destaque: str = "amarelo",
    nome_fonte: str | None = None,
    base: float = BASE_PADRAO,
) -> str:
    """Arquivo ASS completo. Posição: base do texto a `base` da altura (padrão ~73%, faixa
    segura do Reels). Tamanho proporcional ao menor lado do quadro (vertical e horizontal).
    """
    if estilo not in ESTILOS:
        raise ValueError(f"estilo de legenda '{estilo}' não existe: use {' ou '.join(ESTILOS)}")
    destaque = cor_ass(cor_destaque)
    nome_fonte = nome_fonte or fonte()[0]
    tamanho = tamanho_fonte(largura, altura)
    contorno = max(2, round(tamanho * 0.09))
    margem_lado = round(largura * 0.06)
    margem_baixo = round(altura * (1 - base))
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
