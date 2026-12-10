"""Monta a folha de comparação original x gerado (4 quadros por linha) com o ffmpeg local.

Uso: python bancada/placa/joyai11/folha.py
Saída: dados/insumos/prova11/joyai11_folha.jpg (+ uma folha por rodada em <rodada>/folha.jpg)
"""

from __future__ import annotations

import subprocess
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[3]
FF = r"C:\Users\amand\tools\ffmpeg\bin\ffmpeg.exe"
P11 = RAIZ / "dados" / "insumos" / "prova11"
ORIG = RAIZ / "dados" / "insumos" / "prova1" / "atuacao_5s.mp4"
TEMPOS = [0.6, 1.8, 3.0, 4.3]
L, A = 270, 472  # cada quadro na folha


def linha(video: Path, rotulo: str, destino: Path, tempos=TEMPOS) -> None:
    entradas = []
    filtros = []
    for i, t in enumerate(tempos):
        entradas += ["-ss", f"{t}", "-i", str(video)]
        filtros.append(f"[{i}:v]scale={L}:{A}:force_original_aspect_ratio=decrease,"
                       f"pad={L}:{A}:(ow-iw)/2:(oh-ih)/2,setsar=1,trim=end_frame=1[v{i}]")
    pilha = "".join(f"[v{i}]" for i in range(len(tempos)))
    texto = rotulo.replace(":", "\\:")
    filtros.append(f"{pilha}hstack=inputs={len(tempos)},pad=iw:ih+34:0:34:color=black,"
                   f"drawtext=text='{texto}':x=8:y=8:fontsize=20:fontcolor=white[out]")
    subprocess.run([FF, "-y", "-loglevel", "error", *entradas, "-filter_complex", ";".join(filtros),
                    "-map", "[out]", "-frames:v", "1", str(destino)], check=True)


def main():
    linhas = []
    tmp = P11 / "_tmp"
    tmp.mkdir(exist_ok=True)
    o = tmp / "orig.png"
    linha(ORIG, "ORIGINAL (Mixkit, licenciado)", o)
    linhas.append(o)
    for pasta in sorted(p for p in P11.iterdir() if p.is_dir() and p.name.startswith("r")):
        v = pasta / "saida.mp4"
        if not v.exists() or v.stat().st_size < 1000:
            continue
        d = tmp / f"{pasta.name}.png"
        linha(v, f"GERADO POR IA - JoyAI 1.1 - {pasta.name}", d)
        linhas.append(d)
        subprocess.run([FF, "-y", "-loglevel", "error", "-i", str(o), "-i", str(d), "-filter_complex",
                        "vstack=inputs=2", "-q:v", "3", str(pasta / "folha.jpg")], check=True)
    args = []
    for f in linhas:
        args += ["-i", str(f)]
    subprocess.run([FF, "-y", "-loglevel", "error", *args, "-filter_complex",
                    f"vstack=inputs={len(linhas)}", "-q:v", "3", str(P11 / "joyai11_folha.jpg")], check=True)
    print(P11 / "joyai11_folha.jpg")


if __name__ == "__main__":
    main()
