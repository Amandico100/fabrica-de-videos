"""Operações determinísticas de vídeo em CPU (ffmpeg/ffprobe). Nenhuma IA aqui."""

from __future__ import annotations

import json
import re
import subprocess
from dataclasses import dataclass
from pathlib import Path

from fabrica.config import get_settings

# Padrão de saída da fábrica para peças intermediárias: tudo reencodado igual,
# para que colar tomadas nunca dependa do formato de origem.
_VIDEO_ARGS = ["-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-pix_fmt", "yuv420p"]
_AUDIO_ARGS = ["-c:a", "aac", "-b:a", "160k", "-ar", "48000", "-ac", "2"]


class FfmpegError(RuntimeError):
    pass


def _run(args: list[str], *, timeout: float = 1800) -> subprocess.CompletedProcess[str]:
    result = subprocess.run(
        args, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=timeout
    )
    if result.returncode != 0:
        tail = "\n".join(result.stderr.strip().splitlines()[-12:])
        raise FfmpegError(f"{Path(args[0]).stem} falhou ({result.returncode}):\n{tail}")
    return result


def _ffmpeg(*args: str, timeout: float = 1800) -> subprocess.CompletedProcess[str]:
    return _run([get_settings().tool("ffmpeg"), "-hide_banner", "-y", *args], timeout=timeout)


@dataclass(frozen=True)
class Probe:
    duration: float
    width: int
    height: int
    fps: float
    video_codec: str
    has_audio: bool
    audio_codec: str
    size_bytes: int

    def as_dict(self) -> dict[str, object]:
        return self.__dict__.copy()


def _fraction(text: str) -> float:
    if "/" in text:
        num, den = text.split("/", 1)
        return float(num) / float(den) if float(den) else 0.0
    return float(text or 0)


def probe(path: Path) -> Probe:
    out = _run(
        [
            get_settings().tool("ffprobe"),
            "-v", "error",
            "-show_entries",
            "format=duration,size:stream=codec_type,codec_name,width,height,avg_frame_rate",
            "-of", "json",
            str(path),
        ]
    ).stdout  # fmt: skip
    data = json.loads(out)
    video = next((s for s in data["streams"] if s.get("codec_type") == "video"), None)
    audio = next((s for s in data["streams"] if s.get("codec_type") == "audio"), None)
    if video is None:
        raise FfmpegError(f"{path.name}: nenhum fluxo de vídeo encontrado")
    return Probe(
        duration=float(data["format"].get("duration") or 0),
        width=int(video["width"]),
        height=int(video["height"]),
        fps=round(_fraction(video.get("avg_frame_rate", "0")), 3),
        video_codec=video.get("codec_name", ""),
        has_audio=audio is not None,
        audio_codec=(audio or {}).get("codec_name", ""),
        size_bytes=int(data["format"].get("size") or 0),
    )


_PTS_RE = re.compile(r"pts_time:([0-9.]+)")


def detect_cuts(path: Path, *, threshold: float = 0.30, min_gap: float = 0.5) -> list[float]:
    """Instantes (s) onde há corte de câmera. `threshold` 0–1: menor = mais sensível."""
    result = _ffmpeg(
        "-i", str(path),
        "-an",
        "-vf", f"select='gt(scene,{threshold})',showinfo",
        "-f", "null", "-",
    )  # fmt: skip
    cuts: list[float] = []
    for match in _PTS_RE.finditer(result.stderr):
        t = float(match.group(1))
        if not cuts or t - cuts[-1] >= min_gap:
            cuts.append(round(t, 3))
    return cuts


def shots_from_cuts(
    cuts: list[float], duration: float, *, min_shot: float = 0.5
) -> list[tuple[float, float]]:
    """Transforma instantes de corte em intervalos [início, fim) que cobrem o vídeo todo."""
    edges = [0.0, *[c for c in cuts if min_shot <= c <= duration - min_shot], duration]
    shots: list[tuple[float, float]] = []
    for start, end in zip(edges, edges[1:], strict=False):
        if end - start >= min_shot:
            shots.append((round(start, 3), round(end, 3)))
        elif shots:  # pedaço curto demais: gruda na tomada anterior
            shots[-1] = (shots[-1][0], round(end, 3))
    return shots or [(0.0, round(duration, 3))]


def split_long(shots: list[tuple[float, float]], *, max_len: float) -> list[tuple[float, float]]:
    """Quebra tomadas maiores que `max_len` em partes iguais (limite dos modelos de vídeo)."""
    out: list[tuple[float, float]] = []
    for start, end in shots:
        length = end - start
        if length <= max_len:
            out.append((start, end))
            continue
        parts = int(-(-length // max_len))  # teto
        step = length / parts
        for i in range(parts):
            out.append((round(start + i * step, 3), round(start + (i + 1) * step, 3)))
    return out


def cut(src: Path, dst: Path, *, start: float, end: float) -> Path:
    """Recorta [start, end) com precisão de quadro (reencoda)."""
    dst.parent.mkdir(parents=True, exist_ok=True)
    _ffmpeg(
        "-ss", f"{start:.3f}", "-i", str(src), "-t", f"{end - start:.3f}",
        *_VIDEO_ARGS, *_AUDIO_ARGS,
        "-avoid_negative_ts", "make_zero",
        str(dst),
    )  # fmt: skip
    return dst


def concat(parts: list[Path], dst: Path, *, width: int, height: int, fps: float) -> Path:
    """Cola as partes na ordem, normalizando tamanho e fps. Partes sem áudio ganham silêncio."""
    if not parts:
        raise ValueError("concat precisa de pelo menos uma parte")
    dst.parent.mkdir(parents=True, exist_ok=True)
    args: list[str] = []
    filters: list[str] = []
    labels: list[str] = []
    extra_inputs = 0
    for part in parts:
        args += ["-i", str(part)]
    for i, part in enumerate(parts):
        info = probe(part)
        filters.append(
            f"[{i}:v]scale={width}:{height}:force_original_aspect_ratio=decrease,"
            f"pad={width}:{height}:(ow-iw)/2:(oh-ih)/2,setsar=1,fps={fps},format=yuv420p[v{i}]"
        )
        if info.has_audio:
            filters.append(f"[{i}:a]aresample=48000,aformat=channel_layouts=stereo[a{i}]")
        else:
            idx = len(parts) + extra_inputs
            args += ["-f", "lavfi", "-t", f"{info.duration:.3f}",
                     "-i", "anullsrc=channel_layout=stereo:sample_rate=48000"]  # fmt: skip
            extra_inputs += 1
            filters.append(f"[{idx}:a]anull[a{i}]")
        labels.append(f"[v{i}][a{i}]")
    filters.append(f"{''.join(labels)}concat=n={len(parts)}:v=1:a=1[v][a]")
    _ffmpeg(
        *args,
        "-filter_complex", ";".join(filters),
        "-map", "[v]", "-map", "[a]",
        *_VIDEO_ARGS, *_AUDIO_ARGS,
        "-movflags", "+faststart",
        str(dst),
    )  # fmt: skip
    return dst


_UNSAFE_TEXT = re.compile(r"[^\w \-.,!?()+/:·]")


def _escape_text(text: str) -> str:
    """Texto queimado na imagem: só letras, números e pontuação simples passam.

    Aspas, barras, % e colchetes mudam o sentido do filtro do ffmpeg; em vez de tentar
    escapar cada um, eles saem. O único que fica (escapado) é o dois-pontos.
    """
    return _UNSAFE_TEXT.sub("", text).replace(":", "\\:")


_FONT_CANDIDATES = (
    "C:/Windows/Fonts/arialbd.ttf",
    "C:/Windows/Fonts/arial.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    "/usr/share/fonts/dejavu/DejaVuSans-Bold.ttf",
    "/System/Library/Fonts/Helvetica.ttc",
)


def _font_option() -> str:
    """drawtext precisa de um arquivo de fonte explícito fora do Linux com fontconfig."""
    for candidate in _FONT_CANDIDATES:
        if Path(candidate).is_file():
            return f"fontfile='{candidate.replace(':', chr(92) + ':')}':"
    return ""


def drawtext(
    text: str, *, x: str = "16", y: str = "16", size: int = 28, box: str = "black@0.65"
) -> str:
    """Monta o filtro de texto queimado na imagem (rótulos, faixas de aviso)."""
    return (
        f"drawtext={_font_option()}text='{_escape_text(text)}':x={x}:y={y}:fontsize={size}:"
        f"fontcolor=white:box=1:boxcolor={box}:boxborderw=10"
    )


def filter_video(src: Path, dst: Path, video_filter: str) -> Path:
    """Aplica um filtro de imagem mantendo o áudio original."""
    dst.parent.mkdir(parents=True, exist_ok=True)
    _ffmpeg(
        "-i", str(src), "-vf", video_filter,
        "-map", "0:v", "-map", "0:a?",
        *_VIDEO_ARGS, *_AUDIO_ARGS,
        str(dst),
    )  # fmt: skip
    return dst


def filter_path(path: Path) -> str:
    """Caminho de arquivo dentro de um filtro (subtitles=...), seguro no Windows.

    Barras viram '/', o dois-pontos da unidade vira '\\:' e o todo vai entre aspas simples
    (espaços e acentos passam). Uma aspa simples no caminho fecha, escapa e reabre.
    """
    text = Path(path).resolve().as_posix().replace(":", "\\:").replace("'", "'\\''")
    return f"'{text}'"


def burn_captions(
    src: Path, ass: Path, dst: Path, *, fonts_dir: Path | None = None, antes: str | None = None
) -> Path:
    """Queima a legenda ASS no vídeo. Mantém áudio, duração, fps e resolução.

    `antes`: filtro aplicado antes da legenda (ex.: tarja sobre a legenda antiga).
    """
    dst.parent.mkdir(parents=True, exist_ok=True)
    video_filter = f"subtitles=filename={filter_path(ass)}"
    if fonts_dir is not None and fonts_dir.is_dir():
        video_filter += f":fontsdir={filter_path(fonts_dir)}"
    if antes:
        video_filter = f"{antes},{video_filter}"
    _ffmpeg(
        "-i", str(src), "-vf", video_filter,
        "-map", "0:v", "-map", "0:a?",
        *_VIDEO_ARGS, *_AUDIO_ARGS,
        "-movflags", "+faststart",
        str(dst),
    )  # fmt: skip
    return dst


def side_by_side(
    left: Path,
    right: Path,
    dst: Path,
    *,
    left_label: str = "ORIGINAL",
    right_label: str = "FABRICA",
    height: int = 960,
) -> Path:
    """Comparação lado a lado com rótulo em cada metade. Áudio: o da direita, se houver."""
    dst.parent.mkdir(parents=True, exist_ok=True)

    def panel(index: int, label: str) -> str:
        return f"[{index}:v]scale=-2:{height},setsar=1,{drawtext(label)}[p{index}]"

    right_has_audio = probe(right).has_audio
    audio_from = 1 if right_has_audio else 0
    has_audio = right_has_audio or probe(left).has_audio
    args = [
        "-i", str(left), "-i", str(right),
        "-filter_complex", f"{panel(0, left_label)};{panel(1, right_label)};"
        "[p0][p1]hstack=inputs=2:shortest=1[v]",
        "-map", "[v]",
    ]  # fmt: skip
    if has_audio:
        args += ["-map", f"{audio_from}:a?", *_AUDIO_ARGS]
    _ffmpeg(*args, *_VIDEO_ARGS, "-movflags", "+faststart", str(dst))
    return dst


def conform(video: Path, reference: Path, dst: Path) -> tuple[Path, dict[str, object]]:
    """Deixa o clipe gerado com a duração, a taxa de quadros e o SOM do recorte original.

    Modelo de vídeo devolve clipe mudo, em outra taxa de quadros e com alguns quadros a mais
    ou a menos. Sem este ajuste a voz some e a montagem perde o sincronismo.
    Devolve o arquivo e as medidas (para ficar registrado quanto foi ajustado).
    """
    dst.parent.mkdir(parents=True, exist_ok=True)
    ref, gen = probe(reference), probe(video)
    rate = ref.fps or gen.fps or 30
    pad = max(0.0, ref.duration - gen.duration)
    chain = f"fps={rate:g}"
    if pad > 0.001:
        chain += f",tpad=stop_mode=clone:stop_duration={pad:.3f}"
    args = ["-i", str(video), "-i", str(reference),
            "-filter_complex", f"[0:v]{chain}[v]", "-map", "[v]"]  # fmt: skip
    if ref.has_audio:
        args += ["-map", "1:a:0", *_AUDIO_ARGS]
        audio = "original"
    elif gen.has_audio:
        args += ["-map", "0:a:0", *_AUDIO_ARGS]
        audio = "do clipe gerado"
    else:
        audio = "nenhum"
    _ffmpeg(*args, "-t", f"{ref.duration:.3f}", *_VIDEO_ARGS, "-movflags", "+faststart", str(dst))
    return dst, {
        "duracao_original_s": round(ref.duration, 3),
        "duracao_gerada_s": round(gen.duration, 3),
        "quadros_por_segundo": round(rate, 3),
        "fps_gerado": round(gen.fps, 3),
        "som": audio,
    }


def contact_sheet(src: Path, dst: Path, *, columns: int = 6, rows: int = 2) -> Path:
    """Folha de contato: quadros espalhados pelo vídeo num único JPG."""
    dst.parent.mkdir(parents=True, exist_ok=True)
    frames = columns * rows
    duration = max(probe(src).duration, 0.1)
    _ffmpeg(
        "-i", str(src),
        "-vf", f"fps={frames / duration:.5f},scale=240:-2,tile={columns}x{rows}",
        "-frames:v", "1", "-q:v", "4",
        str(dst),
    )  # fmt: skip
    return dst


def frame_at(src: Path, dst: Path, *, t: float) -> Path:
    """Extrai um quadro do vídeo no instante `t` (PNG sem perda quando o destino é .png)."""
    dst.parent.mkdir(parents=True, exist_ok=True)
    _ffmpeg("-ss", f"{t:.3f}", "-i", str(src), "-frames:v", "1", "-q:v", "2", str(dst))
    return dst


def to_png(src: Path, dst: Path) -> Path:
    """Converte qualquer imagem (webp, jpg...) para PNG."""
    dst.parent.mkdir(parents=True, exist_ok=True)
    _ffmpeg("-i", str(src), "-frames:v", "1", str(dst))
    return dst


def filter_image(src: Path, dst: Path, video_filter: str) -> Path:
    dst.parent.mkdir(parents=True, exist_ok=True)
    _ffmpeg("-i", str(src), "-vf", video_filter, "-frames:v", "1", str(dst))
    return dst


def synth_test_clip(dst: Path, *, seconds: float = 6.0, cuts: int = 2) -> Path:
    """Vídeo sintético com cortes bruscos e tom de áudio — só para testes automáticos."""
    dst.parent.mkdir(parents=True, exist_ok=True)
    sources = ["testsrc2", "smptebars", "rgbtestsrc", "testsrc"]
    part = seconds / (cuts + 1)
    args: list[str] = []
    for i in range(cuts + 1):
        args += ["-f", "lavfi", "-t", f"{part:.3f}",
                 "-i", f"{sources[i % len(sources)]}=size=360x640:rate=30"]  # fmt: skip
    args += ["-f", "lavfi", "-t", f"{seconds:.3f}", "-i", "sine=frequency=440:sample_rate=48000"]
    labels = "".join(f"[{i}:v]" for i in range(cuts + 1))
    _ffmpeg(
        *args,
        "-filter_complex", f"{labels}concat=n={cuts + 1}:v=1:a=0[v]",
        "-map", "[v]", "-map", f"{cuts + 1}:a",
        *_VIDEO_ARGS, *_AUDIO_ARGS, "-shortest",
        str(dst),
    )  # fmt: skip
    return dst
