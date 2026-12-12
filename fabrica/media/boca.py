# ruff: noqa: E501  (mensagens ao fundador ficam numa linha só)
"""Medidor de boca (SyncNet, média de cinco cópias), nesta máquina, de graça — como ALERTA.

Usa a ferramenta da bancada (`bancada/medir_sincronia_repetida.py`, que chama
`bancada/medir_sincronia.py` com o SyncNet original em `dados/ferramentas/syncnet_python`).
Regra do R15 (seção 11.2): a nota é a MÉDIA de cinco cópias; diferença menor que 0,35 é ruído.

É lento (minutos por tomada nesta máquina) e nunca trava a entrega: qualquer falha vira
"não medido" com o motivo. Sem a ferramenta instalada, também "não medido".
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any

from fabrica.config import REPO_ROOT, get_settings

SCRIPT = REPO_ROOT / "bancada" / "medir_sincronia_repetida.py"
FERRAMENTA = REPO_ROOT / "dados" / "ferramentas" / "syncnet_python"
# Piso de boca (💭 do R15, seções 9 a 11): escritório a 24 qps deu 6,38 ± 0,16, bar B 6,21;
# a regra do integrado com voz trocada era 5,98. Abaixo disto, aviso para o dono olhar.
PISO_LSE_C = 5.9
REFERENCIA_LSE_C = 6.45  # original do Dr. Renan (📊 média de 5 cópias)
TEMPO_MAX_S = 30 * 60
_EXTRAS = ("torch", "scipy", "python_speech_features", "opencv-python", "tqdm")


def disponivel() -> tuple[bool, str]:
    if not SCRIPT.is_file():
        return False, "o medidor da bancada não está nesta instalação"
    if not FERRAMENTA.is_dir():
        return False, "SyncNet não instalado (dados/ferramentas/syncnet_python; ver bancada/medir_sincronia.py)"
    return True, ""


def _comando() -> list[str]:
    uv = shutil.which("uv")
    base = [uv] if uv else [shutil.which("python") or sys.executable, "-m", "uv"]
    extras = [arg for pacote in _EXTRAS for arg in ("--with", pacote)]
    return [*base, "run", "--extra", "bancada", *extras, "python", str(SCRIPT)]


def medir(videos: dict[str, Path], *, tempo_max_s: float = TEMPO_MAX_S) -> dict[str, dict[str, Any]]:
    """{nome: {"medido", "lse_c_media", "lse_c_desvio", "n", "abaixo_do_piso", "aviso"}}.

    Todos os vídeos numa chamada só (o modelo carrega uma vez). Nunca levanta.
    """
    ok, motivo = disponivel()
    if not ok:
        return {n: {"medido": False, "motivo": motivo} for n in videos}
    pasta = Path(tempfile.mkdtemp(prefix="fabrica_boca_"))
    saida = pasta / "resumo.json"
    # o bash/ffmpeg chamados lá dentro não abrem caminho com acento: copia para a pasta temporária
    pares = []
    for nome, video in videos.items():
        copia = pasta / f"{nome}.mp4"
        shutil.copy2(video, copia)
        pares.append(f"{nome}={copia}")
    env = dict(os.environ)
    try:
        ffmpeg_dir = str(Path(get_settings().tool("ffmpeg")).parent)
        env["PATH"] = ffmpeg_dir + os.pathsep + env.get("PATH", "")
    except FileNotFoundError:
        pass
    env["PYTHONIOENCODING"] = "utf-8"
    try:
        subprocess.run([*_comando(), *pares, "--saida", str(saida)], cwd=str(REPO_ROOT), env=env,
                       capture_output=True, text=True, timeout=tempo_max_s, check=True)  # fmt: skip
        resumo = json.loads(saida.read_text(encoding="utf-8"))
    except subprocess.TimeoutExpired:
        return {n: {"medido": False, "motivo": f"o medidor passou de {tempo_max_s / 60:.0f} min"}
                for n in videos}  # fmt: skip
    except (subprocess.CalledProcessError, OSError, ValueError) as exc:
        detalhe = getattr(exc, "stderr", "") or str(exc)
        return {n: {"medido": False, "motivo": f"o medidor falhou: {str(detalhe)[-300:]}"}
                for n in videos}  # fmt: skip
    finally:
        shutil.rmtree(pasta, ignore_errors=True)
    return {n: interpretar(resumo.get(n)) for n in videos}


def interpretar(r: dict[str, Any] | None) -> dict[str, Any]:
    if not r or r.get("lse_c_media") is None:
        return {"medido": False, "motivo": "o SyncNet não achou rosto falando no trecho"}
    media, desvio = float(r["lse_c_media"]), r.get("lse_c_desvio")
    abaixo = media < PISO_LSE_C
    out = {"medido": True, "medidor": "boca (SyncNet, média de 5 cópias)", "lse_c_media": media,
           "lse_c_desvio": desvio, "n": r.get("n"), "piso": PISO_LSE_C,
           "referencia_original": REFERENCIA_LSE_C, "abaixo_do_piso": abaixo}  # fmt: skip
    if abaixo:
        txt_desvio = f" ± {desvio:.2f}" if isinstance(desvio, int | float) else ""
        out["aviso"] = (f"boca abaixo do nosso piso: {media:.2f}{txt_desvio} (piso {PISO_LSE_C:.2f}; "
                        f"o original medido dá {REFERENCIA_LSE_C:.2f}). Olhe a boca antes de postar.")  # fmt: skip
    return out


def nao_mede(motivo: str):
    """Medidor que nunca mede (simulado, testes)."""
    def _medir(videos: dict[str, Path], **_kw: Any) -> dict[str, dict[str, Any]]:
        return {n: {"medido": False, "motivo": motivo} for n in videos}

    return _medir
