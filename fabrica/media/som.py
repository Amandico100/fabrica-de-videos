"""Acabamento de som (SPEC-014): volume de rede social, efeitos nos cortes e trilha opcional.

Os efeitos sonoros são gerados aqui mesmo pelo ffmpeg (ruído filtrado e seno com envelope):
nenhum arquivo de terceiros, nenhuma licença a conferir. A imagem nunca é recodificada.
"""

from __future__ import annotations

import json
import math
import os
import re
import shutil
from pathlib import Path
from typing import Any

from fabrica.media import ffmpeg

ALVO_LUFS, PICO_DBTP, LRA = -14.0, -1.0, 11.0
EFEITOS = {"nenhum": 0.0, "sutil": 0.18, "marcado": 0.40}  # volume do efeito (voz ≈ 1,0)
VOLUME_TRILHA_PADRAO = 0.12
WHOOSH_S, POP_S = 0.45, 0.12
_PICO_WHOOSH = 0.30  # o whoosh cresce até aqui (s) e então some: o pico cai no corte


def gerar_efeitos(pasta: Path) -> dict[str, Path]:
    """Cria (uma vez) o whoosh e o pop em WAV 48 kHz estéreo dentro de `pasta`."""
    pasta.mkdir(parents=True, exist_ok=True)
    whoosh, pop = pasta / "whoosh-v2.wav", pasta / "pop-v2.wav"
    if not whoosh.is_file():
        # Ruído rosa com um passa-baixa que sobe de 400 Hz a 4 kHz (varredura) e envelope.
        passos = 12
        comandos = ";".join(
            f"{WHOOSH_S * i / passos:.3f} lowpass f {400 * 10 ** (i / (passos - 1)):.0f}"
            for i in range(passos)
        )
        ffmpeg._ffmpeg(
            "-f", "lavfi", "-i",
            f"anoisesrc=d={WHOOSH_S}:c=pink:a=0.6:r=48000:s=7",
            "-af",
            f"highpass=f=250,asendcmd=c='{comandos}',lowpass=f=400,"
            f"afade=t=in:d={_PICO_WHOOSH}:curve=exp,"
            f"afade=t=out:st={_PICO_WHOOSH}:d={WHOOSH_S - _PICO_WHOOSH}:curve=exp,"
            "volume=12dB,alimiter=limit=0.7,aformat=sample_fmts=s16:channel_layouts=stereo",
            "-ar", "48000", str(tmp := whoosh.with_suffix(f".{os.getpid()}.tmp.wav")),
        )  # fmt: skip
        tmp.replace(whoosh)  # troca atômica: dois trabalhos ao mesmo tempo não se atrapalham
    if not pop.is_file():
        # Seno que cai de ~1150 Hz para 150 Hz em poucos milissegundos, com decaimento rápido.
        ffmpeg._ffmpeg(
            "-f", "lavfi", "-i",
            f"aevalsrc='0.8*sin(2*PI*(150*t+25*(1-exp(-40*t))))*exp(-30*t)':s=48000:d={POP_S}",
            "-af", "afade=t=in:d=0.004,aformat=sample_fmts=s16:channel_layouts=stereo",
            str(tmp := pop.with_suffix(f".{os.getpid()}.tmp.wav")),
        )  # fmt: skip
        tmp.replace(pop)
    return {"whoosh": whoosh, "pop": pop}


EFEITO_IA_MAX_S = {"whoosh": 0.9, "pop": 0.35}  # efeito de corte é curto: o resto é cortado


def preparar_efeito_ia(src: Path, dst: Path, max_s: float) -> tuple[Path, float]:
    """Efeito gerado por IA pronto para o corte: sem silêncio no início, curto, 48 kHz estéreo.

    Devolve o arquivo e o instante do pico (s), que é alinhado com o corte na mistura.
    """
    from fabrica.media import audio

    ffmpeg._ffmpeg(
        "-i", str(src), "-af",
        "silenceremove=start_periods=1:start_threshold=-45dB,"
        f"atrim=0:{max_s:.3f},afade=t=out:st={max_s * 0.7:.3f}:d={max_s * 0.3:.3f},"
        "aformat=sample_fmts=s16:channel_layouts=stereo",
        "-ar", "48000", str(dst),
    )  # fmt: skip
    return dst, min(audio.pico(dst), max_s)


_JSON_RE = re.compile(r"\{[^{}]*\"input_i\"[^{}]*\}", re.S)


def _loudnorm_json(stderr: str) -> dict[str, str]:
    achados = _JSON_RE.findall(stderr)
    if not achados:
        raise ffmpeg.FfmpegError("o ffmpeg não devolveu a medida de volume (loudnorm)")
    return json.loads(achados[-1])


def _finito(valor: Any) -> float | None:
    try:
        numero = float(valor)
    except (TypeError, ValueError):
        return None
    return numero if math.isfinite(numero) else None


def medir_volume(video: Path) -> float | None:
    """Volume integrado (LUFS) da faixa de áudio. None se for silêncio."""
    result = ffmpeg._ffmpeg(
        "-i", str(video), "-vn", "-af",
        f"loudnorm=I={ALVO_LUFS}:TP={PICO_DBTP}:LRA={LRA}:print_format=json",
        "-f", "null", "-",
    )  # fmt: skip
    return _finito(_loudnorm_json(result.stderr).get("input_i"))


VOZ_CHAVE_LUFS = -16.0  # nível a que a voz é levada só para comandar o abaixamento da trilha
LIMIAR_CHAVE = 0.01  # −40 dBFS: com a voz a −16 LUFS, a trilha cai ~15–20 dB durante a fala
RAZAO_CHAVE = 8
_LEVEL_SC_MIN, _LEVEL_SC_MAX = 0.015625, 64.0  # limites do `level_sc` no ffmpeg


def ganho_chave(volume_voz_lufs: float | None) -> float:
    """Ganho (linear) que leva a voz medida a −16 LUFS na chave do compressor.

    Voz não medida (silêncio): ganho 1. O ffmpeg aceita de 1/64 a 64 (±36 dB).
    """
    if volume_voz_lufs is None:
        return 1.0
    ganho = 10 ** ((VOZ_CHAVE_LUFS - volume_voz_lufs) / 20)
    return min(max(ganho, _LEVEL_SC_MIN), _LEVEL_SC_MAX)


def _montar_mistura(
    duracao: float,
    cortes: list[tuple[float, str]],
    volume_efeito: float,
    efeitos: dict[str, Path] | None,
    trilha: Path | None,
    volume_trilha: float,
    picos: dict[str, float] | None = None,
    volume_voz_lufs: float | None = None,
) -> tuple[list[str], list[str]]:
    """Entradas extras e filtros que terminam em [mix] (voz + efeitos + trilha)."""
    entradas: list[str] = []
    filtros = ["[0:a]aresample=48000,aformat=sample_fmts=fltp:channel_layouts=stereo[voz0]"]
    camadas: list[str] = []
    precisa_sc = trilha is not None
    filtros.append("[voz0]asplit=2[voz][vozsc]" if precisa_sc else "[voz0]anull[voz]")
    proxima = 1
    if efeitos and cortes and volume_efeito > 0:
        for nome in ("whoosh", "pop"):
            usos = [t for t, som in cortes if som == nome]
            if not usos:
                continue
            entradas += ["-i", str(efeitos[nome])]
            saidas = "".join(f"[{nome}{i}]" for i in range(len(usos)))
            filtros.append(
                f"[{proxima}:a]aformat=sample_fmts=fltp:channel_layouts=stereo,"
                f"volume={volume_efeito:.3f},asplit={len(usos)}{saidas}"
                if len(usos) > 1
                else f"[{proxima}:a]aformat=sample_fmts=fltp:channel_layouts=stereo,"
                f"volume={volume_efeito:.3f}{saidas}"
            )
            for i, t in enumerate(usos):
                pico = (picos or {}).get(nome, _PICO_WHOOSH if nome == "whoosh" else 0.0)
                atraso = max(0, round((t - pico) * 1000))
                filtros.append(f"[{nome}{i}]adelay={atraso}:all=1[{nome}d{i}]")
                camadas.append(f"[{nome}d{i}]")
            proxima += 1
    if trilha is not None:
        entradas += ["-stream_loop", "-1", "-i", str(trilha)]
        fade = min(1.5, duracao / 3)
        filtros.append(
            f"[{proxima}:a]aresample=48000,aformat=sample_fmts=fltp:channel_layouts=stereo,"
            f"atrim=0:{duracao:.3f},asetpts=PTS-STARTPTS,volume={volume_trilha:.3f},"
            f"afade=t=out:st={max(duracao - fade, 0):.3f}:d={fade:.3f}[trilha0]"
        )
        # Abaixa a trilha enquanto há voz (a voz comanda o compressor da trilha). A chave do
        # compressor é a voz levada a −16 LUFS (`level_sc`): o quanto a trilha cai não depende
        # mais do volume com que a voz chegou.
        filtros.append(
            f"[trilha0][vozsc]sidechaincompress=threshold={LIMIAR_CHAVE}:ratio={RAZAO_CHAVE}:"
            f"attack=20:release=400:level_sc={ganho_chave(volume_voz_lufs):.4f}[trilha]"
        )
        camadas.append("[trilha]")
    if camadas:
        filtros.append(
            f"[voz]{''.join(camadas)}amix=inputs={len(camadas) + 1}:duration=first:"
            "dropout_transition=0:normalize=0[mix]"
        )
    else:
        filtros.append("[voz]anull[mix]")
    return entradas, filtros


def masterizar(
    video: Path,
    dst: Path,
    *,
    cortes: list[tuple[float, str]],
    efeitos: str,
    pasta_efeitos: Path,
    trilha: Path | None = None,
    volume_trilha: float = VOLUME_TRILHA_PADRAO,
    sons_prontos: dict[str, Path] | None = None,
) -> dict[str, Any]:
    """Normaliza para −14 LUFS / −1 dBTP, põe efeitos nos cortes e a trilha (se houver).

    `cortes`: lista de (instante, "whoosh" | "pop"). Devolve as medidas para o registro.
    `sons_prontos`: whoosh/pop gerados por IA (efeitos_ia); no lugar dos sintetizados aqui.
    """
    if efeitos not in EFEITOS:
        raise ValueError(f"efeitos '{efeitos}' não existe; use nenhum, sutil ou marcado")
    if trilha is not None and not trilha.is_file():
        raise ValueError(f"a trilha '{trilha}' não foi encontrada; confira o caminho do arquivo")
    if not 0 <= volume_trilha <= 1:
        raise ValueError("volume_trilha fora do limite; use um número entre 0 e 1 (ex.: 0.12)")
    info = ffmpeg.probe(video)
    dst.parent.mkdir(parents=True, exist_ok=True)
    medidas: dict[str, Any] = {"efeitos": efeitos, "trilha": trilha.name if trilha else None}
    if not info.has_audio:
        shutil.copy2(video, dst)
        medidas["motivo"] = "vídeo sem faixa de áudio: copiado sem acabamento de som"
        return medidas
    volume_efeito = EFEITOS[efeitos]
    sons = gerar_efeitos(pasta_efeitos) if volume_efeito > 0 and cortes else None
    picos: dict[str, float] = {}
    if sons and sons_prontos:
        sons = dict(sons)
        for nome, bruto in sons_prontos.items():
            sons[nome], picos[nome] = preparar_efeito_ia(
                bruto, dst.parent / f"{nome}-ia.wav", EFEITO_IA_MAX_S[nome]
            )
        medidas["efeitos_origem"] = {n: "IA" if n in picos else "ffmpeg" for n in sons}
        medidas["picos_efeitos_ia_s"] = {n: round(p, 3) for n, p in picos.items()}
    medidas["volume_antes_lufs"] = medir_volume(video)
    entradas, filtros = _montar_mistura(
        info.duration, cortes, volume_efeito, sons, trilha, volume_trilha, picos,
        volume_voz_lufs=medidas["volume_antes_lufs"],
    )  # fmt: skip
    grafo = ";".join(filtros)
    if trilha is not None:
        medidas["abaixamento_trilha"] = {
            "chave_voz_lufs": VOZ_CHAVE_LUFS,
            "ganho_chave_db": round(20 * math.log10(ganho_chave(medidas["volume_antes_lufs"])), 1),
            "limiar": LIMIAR_CHAVE,
            "razao": RAZAO_CHAVE,
        }
    # 1ª passada: mede a mistura pronta; 2ª: normaliza em modo linear (não esmaga a voz).
    alvo = f"I={ALVO_LUFS}:TP={PICO_DBTP}:LRA={LRA}"
    medida = _loudnorm_json(
        ffmpeg._ffmpeg(
            "-i", str(video), *entradas, "-filter_complex",
            f"{grafo};[mix]loudnorm={alvo}:print_format=json[out]",
            "-map", "[out]", "-f", "null", "-",
        ).stderr
    )  # fmt: skip
    if _finito(medida.get("input_i")) is None:
        normaliza = "anull"  # silêncio: não há o que normalizar
        medidas["normalizacao"] = "pulada (áudio em silêncio)"
    else:
        normaliza = (
            f"loudnorm={alvo}:measured_I={medida['input_i']}:measured_TP={medida['input_tp']}:"
            f"measured_LRA={medida['input_lra']}:measured_thresh={medida['input_thresh']}:"
            f"offset={medida.get('target_offset', '0')}:linear=true"
        )
        medidas["normalizacao"] = f"loudnorm {ALVO_LUFS:g} LUFS, pico {PICO_DBTP:g} dBTP"
    ffmpeg._ffmpeg(
        "-i", str(video), *entradas, "-filter_complex",
        f"{grafo};[mix]{normaliza},aresample=48000[out]",
        "-map", "0:v", "-map", "[out]", "-c:v", "copy", *ffmpeg._AUDIO_ARGS,
        "-t", f"{info.duration:.3f}", "-movflags", "+faststart", str(dst),
    )  # fmt: skip
    medidas["volume_depois_lufs"] = medir_volume(dst)
    medidas["efeitos_colocados"] = len(cortes) if sons else 0
    return medidas


def cortes_dos_planos(planos: list[dict[str, Any]]) -> list[tuple[float, str]]:
    """Whoosh quando a câmera fecha, pop quando ela volta a abrir."""
    return [
        (float(p["inicio"]), "whoosh" if p.get("tipo") == "fechado" else "pop")
        for p in planos[1:]
    ]
