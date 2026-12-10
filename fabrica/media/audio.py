"""Peças de áudio para voz, música e efeitos gerados por IA (ffmpeg em CPU, sem IA aqui).

Formato comum de saída das vozes: WAV PCM 16 bits, 44,1 kHz, mono. ElevenLabs e Gemini
entregam formatos diferentes; os dois são convertidos para este, então são trocáveis.
"""

from __future__ import annotations

import array
import re
import subprocess
from pathlib import Path

from fabrica.config import get_settings
from fabrica.media import ffmpeg

TAXA_VOZ = 44100


def duracao(path: Path) -> float:
    """Duração (s) de um arquivo de áudio (ou vídeo), lida pelo ffprobe."""
    out = ffmpeg._run(
        [get_settings().tool("ffprobe"), "-v", "error", "-show_entries", "format=duration",
         "-of", "csv=p=0", str(path)]
    ).stdout.strip()  # fmt: skip
    try:
        return float(out)
    except ValueError:
        raise ffmpeg.FfmpegError(f"{path.name}: não consegui ler a duração do áudio") from None


def para_wav(src: Path, dst: Path, *, taxa: int = TAXA_VOZ, canais: int = 1) -> Path:
    """Converte qualquer áudio que o ffmpeg leia para WAV PCM 16 bits."""
    ffmpeg._ffmpeg(
        "-i", str(src), "-vn", "-ac", str(canais), "-ar", str(taxa),
        "-c:a", "pcm_s16le", str(dst),
    )  # fmt: skip
    return dst


def pcm_para_wav(dados: bytes, dst: Path, *, taxa_origem: int = 24000) -> Path:
    """PCM cru (s16le, mono) -> WAV no formato comum da fábrica."""
    cru = dst.with_suffix(".pcm")
    cru.write_bytes(dados)
    ffmpeg._ffmpeg(
        "-f", "s16le", "-ar", str(taxa_origem), "-ac", "1", "-i", str(cru),
        "-ar", str(TAXA_VOZ), "-ac", "1", "-c:a", "pcm_s16le", str(dst),
    )  # fmt: skip
    cru.unlink(missing_ok=True)
    return dst


def concatenar(partes: list[Path], dst: Path) -> Path:
    """Cola pedaços de fala em sequência, num WAV do formato comum."""
    if len(partes) == 1:
        return para_wav(partes[0], dst)
    entradas: list[str] = []
    for parte in partes:
        entradas += ["-i", str(parte)]
    rotulos = "".join(f"[{i}:a]" for i in range(len(partes)))
    ffmpeg._ffmpeg(
        *entradas, "-filter_complex", f"{rotulos}concat=n={len(partes)}:v=0:a=1[a]",
        "-map", "[a]", "-ac", "1", "-ar", str(TAXA_VOZ), "-c:a", "pcm_s16le", str(dst),
    )  # fmt: skip
    return dst


def ajustar_duracao(src: Path, dst: Path, segundos: float, *, canais: int = 2) -> Path:
    """Corta (com saída suave) ou repete desde o início até `segundos` exatos."""
    fade = min(1.5, segundos / 4)
    ffmpeg._ffmpeg(
        "-stream_loop", "-1", "-i", str(src), "-vn", "-af",
        f"atrim=0:{segundos:.3f},asetpts=PTS-STARTPTS,"
        f"afade=t=out:st={max(segundos - fade, 0):.3f}:d={fade:.3f}",
        "-t", f"{segundos:.3f}", "-ac", str(canais), "-ar", str(TAXA_VOZ), "-c:a", "pcm_s16le",
        str(dst),
    )  # fmt: skip
    return dst


def pico(path: Path, *, taxa: int = 8000) -> float:
    """Instante (s) do ponto mais alto do áudio. Sem numpy: lê PCM cru com `array`."""
    cru = subprocess.run(
        [get_settings().tool("ffmpeg"), "-v", "error", "-i", str(path), "-vn", "-ac", "1",
         "-ar", str(taxa), "-f", "s16le", "-"],
        capture_output=True, check=True, timeout=120,
    ).stdout  # fmt: skip
    amostras = array.array("h")
    amostras.frombytes(cru[: len(cru) // 2 * 2])
    if not amostras:
        return 0.0
    maior = max(range(len(amostras)), key=lambda i: abs(amostras[i]))
    return maior / taxa


# ------------------------------------------------------------------ texto -> pedaços

_FIM_DE_FRASE = re.compile(r"(?<=[.!?…])\s+")


def dividir_texto(texto: str, limite: int) -> list[str]:
    """Divide o texto em pedaços de até `limite` caracteres, sem cortar frase no meio.

    Frase maior que o limite é quebrada entre palavras; palavra maior que o limite (não
    acontece em texto normal) é cortada no limite.
    """
    if limite < 1:
        raise ValueError("limite de caracteres precisa ser positivo")
    texto = " ".join(texto.split())
    if not texto:
        return []
    frases: list[str] = []
    for frase in _FIM_DE_FRASE.split(texto):
        if len(frase) <= limite:
            frases.append(frase)
            continue
        atual = ""
        for palavra in frase.split(" "):
            while len(palavra) > limite:
                if atual:
                    frases.append(atual)
                    atual = ""
                frases.append(palavra[:limite])
                palavra = palavra[limite:]
            if atual and len(atual) + 1 + len(palavra) > limite:
                frases.append(atual)
                atual = palavra
            else:
                atual = f"{atual} {palavra}".strip()
        if atual:
            frases.append(atual)
    pedacos: list[str] = []
    for frase in frases:
        if pedacos and len(pedacos[-1]) + 1 + len(frase) <= limite:
            pedacos[-1] = f"{pedacos[-1]} {frase}"
        else:
            pedacos.append(frase)
    return pedacos


# ------------------------------------------------------------------ transcrição (formato whisper)


def _segmentos_de_palavras(palavras: list[dict]) -> list[dict]:
    """Agrupa palavras em segmentos que terminam em fim de frase (. ! ? …)."""
    segmentos: list[dict] = []
    atual: list[dict] = []
    for palavra in palavras:
        atual.append(palavra)
        if palavra["palavra"].endswith((".", "!", "?", "…")):
            segmentos.append(atual)
            atual = []
    if atual:
        segmentos.append(atual)
    return [
        {
            "inicio": grupo[0]["inicio"],
            "fim": grupo[-1]["fim"],
            "texto": " ".join(p["palavra"] for p in grupo),
            "palavras": grupo,
        }
        for grupo in segmentos
    ]


def transcricao_de_caracteres(
    caracteres: list[str], inicios: list[float], fins: list[float], deslocamento: float = 0.0
) -> list[dict]:
    """Palavras com tempo a partir do alinhamento por caractere (ElevenLabs)."""
    palavras: list[dict] = []
    atual, ini, fim = "", None, 0.0
    for c, a, b in zip(caracteres, inicios, fins, strict=False):
        if c.isspace():
            if atual:
                palavras.append({"inicio": ini, "fim": fim, "palavra": atual})
            atual, ini = "", None
            continue
        if ini is None:
            ini = round(float(a) + deslocamento, 3)
        atual += c
        fim = round(float(b) + deslocamento, 3)
    if atual:
        palavras.append({"inicio": ini, "fim": fim, "palavra": atual})
    return palavras


def palavras_estimadas(texto: str, inicio: float, fim: float) -> list[dict]:
    """Distribui [inicio, fim] entre as palavras, proporcional ao tamanho de cada uma.

    Pontuação vale um pouco mais (pausa). É estimativa: quem usa sabe pelo campo `tempos`.
    """
    tokens = texto.split()
    if not tokens or fim <= inicio:
        return []
    pesos = [len(t) + 1 + (3 if t.endswith((".", "!", "?", "…")) else 1 if t[-1] in ",;:" else 0)
             for t in tokens]  # fmt: skip
    total = sum(pesos)
    escala = (fim - inicio) / total
    palavras, t = [], inicio
    for token, peso in zip(tokens, pesos, strict=True):
        duracao_palavra = peso * escala
        palavras.append({
            "inicio": round(t, 3),
            "fim": round(t + duracao_palavra * 0.85, 3),  # deixa um respiro entre palavras
            "palavra": token,
        })  # fmt: skip
        t += duracao_palavra
    return palavras


def montar_transcricao(
    palavras: list[dict], *, duracao_total: float, idioma: str, tempos: str, fonte: str
) -> dict:
    """JSON de transcrição no MESMO formato do whisper-local, com a origem dos tempos."""
    segmentos = _segmentos_de_palavras(palavras)
    return {
        "idioma": idioma,
        "duracao": round(duracao_total, 3),
        "texto": " ".join(s["texto"] for s in segmentos).strip(),
        "segmentos": segmentos,
        "tempos": tempos,  # "medidos" (o serviço devolveu) ou "estimados" (conta nossa)
        "fonte_dos_tempos": fonte,
    }


# Faixa de caracteres por segundo de fala, para a estimativa aproximada (💭) quando o texto
# ainda não existe (vem de uma transcrição ou de um roteiro que não rodou).
CARACTERES_POR_SEGUNDO_FAIXA = (10, 18)


def entradas_do_custo_da_fala(params: dict) -> tuple[str, ...]:
    """De que entrada depende o custo da fala: sem `texto`, da transcrição (ou roteiro)."""
    return () if " ".join(str(params.get("texto") or "").split()) else ("transcricao",)


def caracteres_aproximados(segundos: float) -> tuple[int, int]:
    baixo, alto = CARACTERES_POR_SEGUNDO_FAIXA
    return max(1, round(baixo * segundos)), max(1, round(alto * segundos))


def texto_para_falar(params: dict, inputs: dict) -> str:
    """O texto pedido, ou o da transcrição de entrada ("revozear" a mesma fala)."""
    import json

    texto = " ".join(str(params.get("texto") or "").split())
    if texto:
        return texto
    arquivo = inputs.get("transcricao")
    if isinstance(arquivo, Path) and arquivo.is_file():
        try:
            dados = json.loads(arquivo.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return ""
        return " ".join(str(dados.get("texto") or "").split())
    return ""


def idioma_curto(idioma: object) -> str:
    """'pt-BR' -> 'pt' (ISO 639-1, o que ElevenLabs e Whisper aceitam)."""
    return str(idioma or "").strip().split("-")[0].split("_")[0].lower()
