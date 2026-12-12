# ruff: noqa: E501
"""Prova 23 (P4), parte local e grátis: junta o áudio a cada vídeo que voltou da placa, prepara as medidas
(SyncNet em cinco cópias, identidade) e as folhas de quadros ampliados do rosto e da boca, e monta o lado a lado.

Uso (Git Bash, ffmpeg no PATH): python bancada/fala23_finalizar.py
Depois, as medidas (comandos impressos no fim) rodam com o ambiente de cada medidor.
"""

from __future__ import annotations

import subprocess
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
P = RAIZ / "dados" / "insumos" / "prova23"
BR = P / "bruto"
ENT = P / "in"
ROSTO = "crop=200:280:160:185"   # rosto do médico no 480x832 (quadro 60 da entrada)
BOCA = "crop=180:150:175:320"
SAIDAS = {"p4_v2v_i2": "fala_nova.wav", "p4_v2v_i1": "fala_nova.wav", "p4_i2v": "fala_nova.wav", "p4_v2v_controle": "audio_original.wav"}


def ff(*a: str) -> None:
    subprocess.run(["ffmpeg", "-v", "error", "-y", *a], check=True)


def folha(video: Path, destino: Path) -> None:
    """8 quadros espalhados: linha de cima = rosto ampliado 2x, linha de baixo = boca ampliada 3x."""
    n = 125
    sel = "+".join(f"eq(n\\,{int((i + 0.5) * n / 8)})" for i in range(8))
    ff("-i", str(video), "-vf", f"select='{sel}',{ROSTO},scale=400:560:flags=lanczos,tile=8x1", "-frames:v", "1", str(destino.with_name(destino.stem + "_rosto.png")))
    ff("-i", str(video), "-vf", f"select='{sel}',{BOCA},scale=360:300:flags=lanczos,tile=4x2", "-frames:v", "1", str(destino.with_name(destino.stem + "_boca.png")))


def main() -> None:
    feitos = []
    ref_entrada = P / "medidas" / "entrada_com_audio_original.mp4"
    ref_entrada.parent.mkdir(parents=True, exist_ok=True)
    ff("-i", str(ENT / "entrada_25.mp4"), "-i", str(ENT / "audio_original.wav"), "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-shortest", str(ref_entrada))
    ff("-i", str(ENT / "entrada_25.mp4"), "-i", str(ENT / "fala_nova.wav"), "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-shortest",
       str(P / "medidas" / "entrada_com_fala_nova_desencontrada.mp4"))
    folha(ENT / "entrada_25.mp4", P / "medidas" / "folha_entrada")
    for q in (10, 60, 110):
        ff("-i", str(ENT / "entrada_25.mp4"), "-vf", f"select=eq(n\\,{q})", "-frames:v", "1", str(P / "medidas" / f"ref_entrada_q{q}.png"))
    for nome, aud in SAIDAS.items():
        v = BR / f"{nome}.mp4"
        if not v.exists():
            continue
        out = P / f"{nome}_com_audio.mp4"
        ff("-i", str(v), "-i", str(ENT / aud), "-c:v", "libx264", "-crf", "14", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k", "-shortest", str(out))
        folha(v, P / "medidas" / f"folha_{nome}")
        feitos.append(out)
    principal = next((P / f"{n}_com_audio.mp4" for n in ("p4_v2v_i2", "p4_v2v_i1", "p4_i2v") if (P / f"{n}_com_audio.mp4").exists()), None)
    if principal:
        txt = "fontfile='C\\:/Windows/Fonts/arialbd.ttf':fontcolor=white:fontsize=26:box=1:boxcolor=black@0.6:boxborderw=8:x=(w-text_w)/2:y=20"
        ff("-i", str(ENT / "entrada_25.mp4"), "-i", str(principal),
           "-filter_complex", f"[0:v]drawtext=text='ENTRADA (fala original)':{txt}[a];[1:v]scale=480:832,drawtext=text='FALA NOVA (IA)':{txt}[b];[a][b]hstack=inputs=2[v]",
           "-map", "[v]", "-map", "1:a", "-c:v", "libx264", "-crf", "16", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k", "-shortest", str(P / "p4_lado_a_lado.mp4"))
    pares = " ".join(f"{f.stem.replace('_com_audio', '')}={f.as_posix()}" for f in feitos)
    print("feitos:", [f.name for f in feitos], "principal:", principal)
    print("SyncNet:", f"python bancada/medir_sincronia_repetida.py entrada={ref_entrada.as_posix()} desencontrado={(P / 'medidas' / 'entrada_com_fala_nova_desencontrada.mp4').as_posix()} {pares} --saida {(P / 'medidas' / 'sincronia5.json').as_posix()}")


if __name__ == "__main__":
    main()
