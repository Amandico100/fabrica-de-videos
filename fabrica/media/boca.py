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
# O SyncNet só mede trecho de rosto com mais de 100 quadros seguidos a 30 qps (3,4 s). Tomada mais
# curta nunca dá nota: na primeira sessão real de UGC (12/12/2026, seis tomadas de 0,9 a 3,8 s) o
# medidor rodou 60 cópias, não mediu nenhuma e segurou a entrega por 30 minutos. Agora a tomada
# curta nem entra na fila.
DURACAO_MINIMA_S = 3.5
_EXTRAS = ("torch", "scipy", "python_speech_features", "opencv-python", "tqdm")


def disponivel() -> tuple[bool, str]:
    if not SCRIPT.is_file():
        return False, "o medidor da bancada não está nesta instalação"
    if not FERRAMENTA.is_dir():
        return False, "SyncNet não instalado (dados/ferramentas/syncnet_python; ver bancada/medir_sincronia.py)"
    return True, ""


def _uv() -> list[str]:
    """Como chamar o `uv` daqui de dentro. A fábrica já roda dentro de um `uv run`: o `python` do
    caminho é o do ambiente (que NÃO tem o módulo uv; foi por isso que o medidor falhou na primeira
    sessão real, 12/12/2026). O próprio uv deixa o seu endereço na variável UV."""
    for exe in (os.environ.get("UV"), shutil.which("uv")):
        if exe and Path(exe).is_file():
            return [exe]
    vistos: set[str] = set()
    for pasta in os.environ.get("PATH", "").split(os.pathsep):
        for nome in ("python.exe", "python3.exe", "python", "python3"):
            candidato = Path(pasta) / nome
            chave = str(candidato).lower()
            if chave in vistos or not candidato.is_file():
                continue
            vistos.add(chave)
            try:
                tem = subprocess.run([str(candidato), "-c", "import uv"], capture_output=True,
                                     timeout=30).returncode == 0  # fmt: skip
            except (OSError, subprocess.TimeoutExpired):
                continue
            if tem:
                return [str(candidato), "-m", "uv"]
    return [sys.executable, "-m", "uv"]


def _comando() -> list[str]:
    base = _uv()
    extras = [arg for pacote in _EXTRAS for arg in ("--with", pacote)]
    return [*base, "run", "--extra", "bancada", *extras, "python", str(SCRIPT)]


def medir(videos: dict[str, Path], *, tempo_max_s: float = TEMPO_MAX_S) -> dict[str, dict[str, Any]]:
    """{nome: {"medido", "lse_c_media", "lse_c_desvio", "n", "abaixo_do_piso", "aviso"}}.

    Todos os vídeos numa chamada só (o modelo carrega uma vez). Nunca levanta.
    """
    ok, motivo = disponivel()
    if not ok:
        return {n: {"medido": False, "motivo": motivo} for n in videos}
    curtos = {n: _curto_demais(v) for n, v in videos.items()}
    curtos = {n: m for n, m in curtos.items() if m}
    if curtos:
        longos = {n: v for n, v in videos.items() if n not in curtos}
        medidos = _medir_todos(longos, tempo_max_s=tempo_max_s) if longos else {}
        return {n: medidos.get(n) or {"medido": False, "motivo": curtos[n]} for n in videos}
    return _medir_todos(videos, tempo_max_s=tempo_max_s)


def _curto_demais(video: Path) -> str:
    """Motivo (em português) se o vídeo é curto demais para o SyncNet; vazio se dá para medir."""
    from fabrica.media import ffmpeg

    try:
        duracao = float(ffmpeg.probe(video).duration or 0)
    except Exception:  # noqa: BLE001 - sem duração conhecida, deixa o medidor tentar
        return ""
    if duracao >= DURACAO_MINIMA_S:
        return ""
    return (f"tomada curta demais para o medidor de boca ({duracao:.1f} s; ele precisa de "
            f"{DURACAO_MINIMA_S:.1f} s de rosto sem corte). Confira a boca no olho.")  # fmt: skip


def _medir_todos(videos: dict[str, Path], *, tempo_max_s: float) -> dict[str, dict[str, Any]]:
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
                       capture_output=True, text=True, encoding="utf-8", errors="replace",
                       timeout=tempo_max_s, check=True)  # fmt: skip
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


MARGEM_RUIDO = 0.35  # R15, seção 11.2: diferença menor que isto entre duas medidas é ruído


def comparar(gerado: dict[str, Any], original: dict[str, Any] | None) -> dict[str, Any]:
    """Lê a nota do vídeo gerado AO LADO da nota do original medido no mesmo enquadramento.

    Primeira sessão real (12/12/2026): corpo inteiro, rosto de 69 px. O vídeo gerado deu 2,55 e o
    ORIGINAL do dono, gravado de verdade, deu 2,87: o piso absoluto (calibrado com rosto grande)
    não vale para rosto pequeno. Quando o próprio original fica abaixo do piso, o aviso só aparece
    se o gerado for pior que o original por mais que o ruído."""
    if not gerado.get("medido") or not original or not original.get("medido"):
        return gerado
    out = dict(gerado)
    o, g = float(original["lse_c_media"]), float(gerado["lse_c_media"])
    out["original_lse_c_media"] = o
    out["diferenca_para_o_original"] = round(g - o, 3)
    if o >= PISO_LSE_C:
        return out  # enquadramento em que o medidor funciona: vale o piso absoluto
    out["medidor_confiavel_neste_enquadramento"] = False
    out.pop("aviso", None)
    if g < o - MARGEM_RUIDO:
        out["aviso"] = (f"boca pior que a do vídeo original: {g:.2f} contra {o:.2f} do original "
                        "(rosto pequeno ou de longe; o piso de sempre não vale aqui). Olhe a boca antes de postar.")  # fmt: skip
    else:
        out["nota"] = (f"neste enquadramento (rosto pequeno ou de longe) o medidor dá nota baixa até no vídeo "
                       f"original: original {o:.2f}, gerado {g:.2f}. A diferença é ruído do medidor; vale o seu olho.")  # fmt: skip
    return out


def nao_mede(motivo: str):
    """Medidor que nunca mede (simulado, testes)."""
    def _medir(videos: dict[str, Path], **_kw: Any) -> dict[str, dict[str, Any]]:
        return {n: {"medido": False, "motivo": motivo} for n in videos}

    return _medir
