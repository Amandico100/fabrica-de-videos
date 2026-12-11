# ruff: noqa: E501
"""Mede o RUÍDO do medidor de sincronia (SyncNet) num vídeo: a mesma fala, cinco cópias com mudanças que
não alteram a boca (tamanho, corte de borda, brilho), todas a 30 qps. Dá média e desvio do LSE-C por vídeo.

Para que serve: em trechos de 5 s o LSE-C oscila alguns décimos só por mudar o tamanho ou a cadência do
arquivo. Diferença entre dois vídeos menor que cerca de 2 desvios não é diferença: não paga teste novo.

Uso (Git Bash, com ffmpeg no PATH):
    python -m uv run --extra bancada --with torch --with scipy --with python_speech_features \
        --with opencv-python --with tqdm python bancada/medir_sincronia_repetida.py \
        nome1=VIDEO1 nome2=VIDEO2 ... --saida resumo.json
"""

from __future__ import annotations

import argparse
import json
import statistics
import subprocess
import sys
import tempfile
from pathlib import Path

AQUI = Path(__file__).resolve().parent
VARIANTES = {
    "540": "fps=30,scale=540:-2",
    "480": "fps=30,scale=480:-2",
    "720": "fps=30,scale=720:-2",
    "corte": "fps=30,crop=trunc(iw*0.94/2)*2:trunc(ih*0.94/2)*2,scale=540:-2",
    "brilho": "fps=30,scale=540:-2,eq=brightness=0.03:contrast=1.05",
}


def main() -> None:
    ap = argparse.ArgumentParser(description="Média e desvio do LSE-C em cinco cópias equivalentes de cada vídeo.")
    ap.add_argument("videos", nargs="+", help="pares nome=caminho")
    ap.add_argument("--saida", required=True, type=Path)
    a = ap.parse_args()
    tmp = Path(tempfile.gettempdir()) / "fabrica_sync_rep"
    tmp.mkdir(exist_ok=True)
    copias: dict[str, tuple[str, str]] = {}
    for par in a.videos:
        nome, _, caminho = par.partition("=")
        if not caminho or not Path(caminho).exists():
            sys.exit(f"Não achei o vídeo de '{par}'. Use nome=caminho.")
        for v, filtro in VARIANTES.items():
            destino = tmp / f"{nome}__{v}.mp4"
            subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", caminho, "-vf", filtro, "-c:v", "libx264", "-crf", "14",
                            "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k", str(destino)], check=True)
            copias[str(destino)] = (nome, v)
    bruto = tmp / "medidas.jsonl"
    bruto.unlink(missing_ok=True)
    subprocess.run([sys.executable, str(AQUI / "medir_sincronia.py"), *copias, "--json", str(bruto)], check=True)
    por_nome: dict[str, list[dict]] = {}
    for linha in bruto.read_text(encoding="utf-8").splitlines():
        m = json.loads(linha)
        chave = next((k for k in copias if Path(k).name == Path(m["video"]).name), None)
        if chave is None:
            continue
        nome, v = copias[chave]
        por_nome.setdefault(nome, []).append({"variante": v, "lse_c": m.get("lse_c"), "lse_d": m.get("lse_d"), "atraso": m.get("atraso_quadros")})
    resumo = {}
    for nome, ms in por_nome.items():
        cs = [m["lse_c"] for m in ms if m["lse_c"] is not None]
        resumo[nome] = {
            "n": len(cs),
            "lse_c_media": round(statistics.mean(cs), 3) if cs else None,
            "lse_c_desvio": round(statistics.stdev(cs), 3) if len(cs) > 1 else None,
            "lse_c_min": min(cs) if cs else None,
            "lse_c_max": max(cs) if cs else None,
            "atrasos": [m["atraso"] for m in ms],
            "medidas": ms,
        }
        r = resumo[nome]
        print(f"{nome}: LSE-C {r['lse_c_media']} ± {r['lse_c_desvio']} (de {r['lse_c_min']} a {r['lse_c_max']}; n={r['n']}; atrasos {r['atrasos']})")
    a.saida.write_text(json.dumps(resumo, ensure_ascii=False, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
