"""Dublagem: encaixa a fala traduzida no tempo do vídeo original (ffmpeg em CPU, sem IA aqui).

A fala nova vem numa chamada só (voz contínua) com o tempo de cada palavra. Ela é cortada
nos limites dos segmentos (frases) da tradução e cada pedaço é posto no início do segmento
original, pela regra (SPEC-005):

1. cabe dentro do segmento original → vai como está (1,0×);
2. não cabe → acelera até 15% (`atempo`, o tom não muda) para caber no segmento;
3. nem assim → fica a 1,15× e invade a pausa até o começo do próximo segmento;
4. nem assim → empurra os segmentos seguintes (e, no último, passa do fim do vídeo: o
   `compose.voice` congela o último quadro o que faltar).

Fala mais curta que o segmento: silêncio no resto (nunca desacelera).
"""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass
from pathlib import Path

from fabrica.media import ffmpeg

ACELERACAO_MAX = 1.15
FOLGA_ENTRE_S = 0.05  # respiro mínimo entre dois pedaços quando um empurra o outro
MARGEM_ANTES_S = 0.03  # corta um pouco antes da 1ª palavra (não come a consoante inicial)
MARGEM_DEPOIS_S = 0.08  # e um pouco depois da última (não corta a sílaba final)
TAXA = 44100
_EPS = 1e-6


@dataclass
class Encaixe:
    """Onde um segmento da fala nova foi parar."""

    indice: int
    original_inicio: float
    original_fim: float
    corte_inicio: float  # trecho cortado da fala nova (tempo no áudio gerado)
    corte_fim: float
    fator: float  # 1,0 = velocidade natural; até 1,15
    inicio: float  # onde o trecho começa no vídeo
    fim: float
    deslocamento: float  # quanto começou depois do início do segmento original
    regra: str  # cabe | acelerou | invadiu a pausa | empurrou | passou do fim | vazio

    @property
    def duracao_original(self) -> float:
        return self.original_fim - self.original_inicio

    @property
    def duracao_nova(self) -> float:
        return self.corte_fim - self.corte_inicio

    def relatorio(self) -> dict:
        dados = {k: round(v, 3) if isinstance(v, float) else v for k, v in asdict(self).items()}
        dados["duracao_original_s"] = round(self.duracao_original, 3)
        dados["duracao_nova_s"] = round(self.duracao_nova, 3)
        dados["duracao_encaixada_s"] = round(self.fim - self.inicio, 3)
        return dados


def planejar_encaixe(
    originais: list[tuple[float, float]],
    cortes: list[tuple[float, float]],
    duracao_video: float,
    *,
    folga_final: float = 0.3,
) -> list[Encaixe]:
    """Aplica a regra de encaixe. `originais` e `cortes` têm o mesmo número de segmentos.

    O último segmento tem como limite o fim do vídeo menos `folga_final` (o respiro que o
    `compose.voice` deixa depois da fala): assim o vídeo só cresce quando a fala não cabe.
    """
    if len(originais) != len(cortes):
        raise ValueError(
            f"a fala nova tem {len(cortes)} segmento(s) e a original {len(originais)}"
        )
    encaixes: list[Encaixe] = []
    cursor = 0.0
    n = len(originais)
    for i, ((oi, of), (ci, cf)) in enumerate(zip(originais, cortes, strict=True)):
        dur = max(cf - ci, 0.0)
        inicio = max(oi, cursor)
        if dur <= _EPS:
            encaixes.append(Encaixe(i, oi, of, ci, cf, 1.0, inicio, inicio, inicio - oi, "vazio"))
            continue
        ultimo = i == n - 1
        proximo = originais[i + 1][0] if not ultimo else max(duracao_video - folga_final, of)
        janela_segmento = max(of - inicio, 0.0)
        janela_pausa = max(proximo - inicio, 0.0)
        if dur <= janela_segmento + _EPS:
            fator, regra = 1.0, "cabe"
        elif dur / ACELERACAO_MAX <= janela_segmento + _EPS:
            fator, regra = dur / janela_segmento, "acelerou"
        elif dur / ACELERACAO_MAX <= janela_pausa + _EPS:
            fator, regra = ACELERACAO_MAX, "invadiu a pausa"
        else:
            fator, regra = ACELERACAO_MAX, "passou do fim" if ultimo else "empurrou"
        fim = inicio + dur / fator
        encaixes.append(Encaixe(i, oi, of, ci, cf, fator, inicio, fim, inicio - oi, regra))
        cursor = fim + FOLGA_ENTRE_S
    return encaixes


# ------------------------------------------------------------------ palavras -> segmentos

_FIM_DE_FRASE = (".", "!", "?", "…")


def juntar_frases(segmentos: list[dict]) -> list[tuple[float, float, str]]:
    """Junta segmentos vizinhos até fechar a frase (texto terminando em . ! ? …).

    O transcritor às vezes corta no meio da frase ("com cobertura | de chocolate."). Encaixar
    cada pedaço no seu lugar abriria um silêncio no meio da frase (visto na prova real de
    2026-12-09: 3,2 s entre "with chocolate" e "frosting"). A unidade do encaixe é a frase.
    """
    frases: list[tuple[float, float, str]] = []
    aberta: list[dict] = []
    for seg in segmentos:
        aberta.append(seg)
        texto = " ".join(str(s["texto"]).strip() for s in aberta)
        if texto.endswith(_FIM_DE_FRASE):
            frases.append((float(aberta[0]["inicio"]), float(aberta[-1]["fim"]), texto))
            aberta = []
    if aberta:
        texto = " ".join(str(s["texto"]).strip() for s in aberta)
        frases.append((float(aberta[0]["inicio"]), float(aberta[-1]["fim"]), texto))
    return [(a, b, " ".join(t.split())) for a, b, t in frases]


def agrupar_palavras(palavras: list[dict], textos: list[str]) -> tuple[list[list[dict]], bool]:
    """Reparte as palavras da fala nova entre os segmentos da tradução.

    A fala foi gerada a partir de " ".join(textos): se o número de palavras bate, o corte é
    exato (palavra i da fala = palavra i do texto). Se não bate (o serviço normalizou algo),
    reparte proporcional ao número de caracteres de cada segmento e devolve exato=False.
    """
    contagens = [len(t.split()) for t in textos]
    grupos: list[list[dict]] = []
    if sum(contagens) == len(palavras):
        pos = 0
        for c in contagens:
            grupos.append(palavras[pos : pos + c])
            pos += c
        return grupos, True
    total_chars = sum(len(t) for t in textos) or 1
    total = len(palavras)
    limites, acumulado = [], 0
    for t in textos:
        acumulado += len(t)
        limites.append(round(total * acumulado / total_chars))
    pos = 0
    for limite in limites:
        grupos.append(palavras[pos:limite])
        pos = limite
    return grupos, False


def cortes_dos_grupos(grupos: list[list[dict]], duracao_audio: float) -> list[tuple[float, float]]:
    """Trecho de áudio de cada segmento: da 1ª à última palavra, com pequena margem, sem
    invadir o meio do caminho até o segmento vizinho."""
    spans = [(g[0]["inicio"], g[-1]["fim"]) if g else None for g in grupos]
    cortes: list[tuple[float, float]] = []
    anterior_fim = 0.0
    for i, span in enumerate(spans):
        if span is None:
            cortes.append((anterior_fim, anterior_fim))
            continue
        ini, fim = float(span[0]), float(span[1])
        proximo = next((s for s in spans[i + 1 :] if s is not None), None)
        a = max(ini - MARGEM_ANTES_S, (anterior_fim + ini) / 2 if i else 0.0, 0.0)
        limite = (fim + float(proximo[0])) / 2 if proximo else duracao_audio
        b = min(fim + MARGEM_DEPOIS_S, max(limite, fim), duracao_audio)
        cortes.append((a, max(b, a)))
        anterior_fim = fim
    return cortes


def transcricao_final(
    encaixes: list[Encaixe],
    grupos: list[list[dict]],
    textos: list[str],
    *,
    exato: bool,
    idioma: str,
    tempos: str,
    duracao_total: float,
    fonte: str,
) -> dict:
    """Transcrição (formato whisper) com os tempos DEPOIS do encaixe, um segmento por frase."""
    segmentos = []
    for enc, grupo, texto in zip(encaixes, grupos, textos, strict=True):
        if not grupo or enc.regra == "vazio":
            continue
        def novo(t: object, enc: Encaixe = enc) -> float:
            return round(enc.inicio + (float(t) - enc.corte_inicio) / enc.fator, 3)

        palavras = [
            {"inicio": novo(p["inicio"]), "fim": novo(p["fim"]), "palavra": p["palavra"]}
            for p in grupo
        ]
        for p in palavras:  # nada antes do início do trecho nem depois do fim dele
            p["inicio"] = min(max(p["inicio"], round(enc.inicio, 3)), round(enc.fim, 3))
            p["fim"] = min(max(p["fim"], p["inicio"]), round(enc.fim, 3))
        segmentos.append(
            {
                "inicio": palavras[0]["inicio"],
                "fim": palavras[-1]["fim"],
                "texto": texto if exato else " ".join(p["palavra"] for p in palavras),
                "palavras": palavras,
            }
        )
    return {
        "idioma": idioma,
        "duracao": round(duracao_total, 3),
        "texto": " ".join(s["texto"] for s in segmentos).strip(),
        "segmentos": segmentos,
        "tempos": tempos,
        "fonte_dos_tempos": fonte,
    }


# ------------------------------------------------------------------ montagem do áudio


def montar_audio(
    fala: Path,
    encaixes: list[Encaixe],
    dst: Path,
    *,
    duracao: float,
    original: Path | None = None,
    volume_original: float = 0.15,
) -> Path:
    """Um comando ffmpeg: corta cada trecho, acelera se preciso, põe no lugar e mistura.

    `original`: vídeo/áudio original para tocar baixinho por baixo (manter_som_original).
    Saída: WAV PCM 16 bits, 44,1 kHz, mono, com exatamente `duracao` segundos.
    """
    usados = [e for e in encaixes if e.regra != "vazio"]
    entradas = ["-i", str(fala)]
    if original is not None:
        entradas += ["-i", str(original)]
    # Base de silêncio desde o zero: sem ela o amix começa no 1º trecho e o atraso inicial
    # some (tudo sairia adiantado — visto num teste com o 1º segmento em 0,3 s).
    partes: list[str] = [f"anullsrc=r={TAXA}:cl=mono:d={duracao:.3f}[base]"]
    if usados:
        rotulos = "".join(f"[s{i}]" for i in range(len(usados)))
        partes.append(f"[0:a]aresample={TAXA},aformat=channel_layouts=mono,"
                      f"asplit={len(usados)}{rotulos}")  # fmt: skip
        for i, e in enumerate(usados):
            saida = e.duracao_nova / e.fator
            fade = min(0.02, saida / 4)
            tempo = f",atempo={e.fator:.5f}" if abs(e.fator - 1.0) > 1e-4 else ""
            partes.append(
                f"[s{i}]atrim=start={e.corte_inicio:.4f}:end={e.corte_fim:.4f},"
                f"asetpts=PTS-STARTPTS{tempo},afade=t=in:d={fade:.3f},"
                f"afade=t=out:st={max(saida - fade, 0):.4f}:d={fade:.3f},"
                f"adelay={round(e.inicio * 1000)}:all=1[d{i}]"
            )
        mistura = "".join(f"[d{i}]" for i in range(len(usados)))
        partes.append(f"[base]{mistura}amix=inputs={len(usados) + 1}:normalize=0:"
                      "duration=first:dropout_transition=0[voz]")  # fmt: skip
    else:
        partes.append("[base]anull[voz]")
    final = "[voz]"
    if original is not None:
        partes.append(f"[1:a]aresample={TAXA},aformat=channel_layouts=mono,"
                      f"volume={volume_original:.3f}[orig]")  # fmt: skip
        partes.append("[voz][orig]amix=inputs=2:normalize=0:duration=longest[mix]")
        final = "[mix]"
    partes.append(f"{final}apad,atrim=0:{duracao:.3f}[a]")
    ffmpeg._ffmpeg(
        *entradas, "-filter_complex", ";".join(partes), "-map", "[a]",
        "-ac", "1", "-ar", str(TAXA), "-c:a", "pcm_s16le", "-t", f"{duracao:.3f}", str(dst),
    )  # fmt: skip
    return dst


def ler(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))
