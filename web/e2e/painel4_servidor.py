"""Servidor do passeio da rodada 4 do painel (só teste; nada pago, nada publicado).

    python -m uv run --extra bancada python web/e2e/painel4_servidor.py <pasta-temporaria> <porta> [<banco-para-copiar>]

- Usa uma pasta de dados TEMPORÁRIA (nunca `dados/`). Com <banco-para-copiar>, copia só o banco
  (pela cópia segura do SQLite, sem escrever no original) e as miniaturas do mercado, para o
  Início e o Mercado terem dados de verdade. Os arquivos de vídeo antigos não vêm.
- Todas as chaves ficam vazias e o gasto pago desligado (FABRICA_SPEND_CAP_USD=0).
- Registra, só neste processo, uma etapa de imagem FALSA com finalistas (o mesmo dublê do
  tests/test_finalista.py) e cria um trabalho pronto com elas, para o painel mostrar as
  finalistas lado a lado. O id vai para <pasta>/finalistas.txt.
"""

from __future__ import annotations

import os
import shutil
import sqlite3
import sys
from pathlib import Path

pasta = Path(sys.argv[1]).resolve()
porta = int(sys.argv[2])
banco = Path(sys.argv[3]).resolve() if len(sys.argv) > 3 else None
pasta.mkdir(parents=True, exist_ok=True)
if banco is not None and not (pasta / "fabrica.db").exists():
    origem = sqlite3.connect(f"file:{banco.as_posix()}?mode=ro", uri=True)
    destino = sqlite3.connect(pasta / "fabrica.db")
    origem.backup(destino)
    destino.close()
    origem.close()
    miniaturas = banco.parent / "inteligencia"
    if miniaturas.is_dir():
        shutil.copytree(miniaturas, pasta / "inteligencia", dirs_exist_ok=True)

os.environ["FABRICA_DATA_DIR"] = str(pasta)
os.environ["FABRICA_SPEND_CAP_USD"] = "0"
os.environ["FABRICA_INTELIGENCIA_HORARIOS"] = ""
for nome in ("HF_TOKEN", "FAL_KEY", "WAVESPEED_API_KEY", "VIGGLE_API_KEY", "MODAL_TOKEN_ID",
             "MODAL_TOKEN_SECRET", "RUNPOD_API_KEY", "GEMINI_API_KEY", "OPENAI_API_KEY",
             "ANTHROPIC_API_KEY", "ELEVENLABS_API_KEY"):  # fmt: skip
    os.environ[nome] = ""
    os.environ[f"FABRICA_{nome}"] = ""

import uvicorn  # noqa: E402

import fabrica.api as api_mod  # noqa: E402
from fabrica import catalog, engine, recipes, services  # noqa: E402
from fabrica.catalog import Entry  # noqa: E402
from fabrica.config import get_settings  # noqa: E402
from fabrica.db import Evidence, Job, session_scope  # noqa: E402
from fabrica.providers import register  # noqa: E402
from fabrica.providers.base import Cap, RunContext, RunResult  # noqa: E402
from fabrica.recipes import Recipe, TaskSpec, ref  # noqa: E402

assert get_settings().data_dir == pasta, "a pasta de dados não é a temporária: parei"
assert not get_settings().secret("runpod_api_key"), "a chave do RunPod não ficou vazia: parei"


def _png(cor: str, caminho: Path) -> None:
    import subprocess

    subprocess.run([get_settings().tool("ffmpeg"), "-y", "-loglevel", "error", "-f", "lavfi", "-i",
                    f"color=c={cor}:s=480x640", "-frames:v", "1", str(caminho)], check=True)  # fmt: skip


class LacoFalso:
    """Imita o laço de qualidade: vencedora + finalistas 2 e 3, com nota e motivo do juiz."""

    id = "laco-falso-painel"

    def run(self, ctx: RunContext) -> RunResult:
        ctx.workdir.mkdir(parents=True, exist_ok=True)
        saidas = {}
        for nome, cor in (("imagem", "0x3B6EA5"), ("finalista_2", "0xA55B3B"), ("finalista_3", "0x3BA56B")):
            caminho = ctx.workdir / f"{nome}.png"
            _png(cor, caminho)
            saidas[nome] = caminho
        rodadas = [
            {"candidata": "r1c1", "situacao": "aprovada", "medida_local": {"nitidez": 0.9},
             "juiz": {"nota": 8.6, "aprovado": True, "motivo": "pele e mãos naturais; luz uniforme no rosto"}},
            {"candidata": "r1c2", "situacao": "reprovada", "medida_local": {"nitidez": 0.7},
             "juiz": {"nota": 7.1, "aprovado": False, "motivo": "mão esquerda com dedo a mais"}},
            {"candidata": "r1c3", "situacao": "reprovada", "medida_local": {"nitidez": 0.6},
             "juiz": {"nota": 6.4, "aprovado": False, "motivo": "sombra forte no rosto"}},
        ]  # fmt: skip
        return RunResult(outputs=saidas, evidence=Evidence.SIMULATED, model="laço falso (teste do painel)",
                         cost_usd=0.0, cost_basis={"tipo": "teste", "rodadas": rodadas,
                                                   "laco": {"finalistas": ["r1c1", "r1c2", "r1c3"]}})  # fmt: skip


class UsaImagem:
    id = "usa-imagem-falso-painel"

    def run(self, ctx: RunContext) -> RunResult:
        ctx.workdir.mkdir(parents=True, exist_ok=True)
        saida = ctx.workdir / "usada.png"
        shutil.copy(Path(ctx.one("imagem")), saida)
        return RunResult(outputs={"imagem": saida}, evidence=Evidence.SIMULATED, model="falso")


register(LacoFalso())
register(UsaImagem())
_carregar = catalog.load
_EXTRAS = (Entry("laco-falso-painel", Cap.KEYFRAME, "laco-falso-painel", "bancada"),
           Entry("usa-imagem-falso-painel", Cap.IMAGE_EDIT, "usa-imagem-falso-painel", "bancada"))  # fmt: skip
catalog.load = lambda path=catalog.CATALOG_PATH: _carregar(path) + _EXTRAS  # type: ignore[assignment]


def _plano(job: Job, source: object, shots: object) -> list[TaskSpec]:
    return [
        TaskSpec("t000/quadro", Cap.KEYFRAME),
        TaskSpec("t000/usar", Cap.IMAGE_EDIT, inputs={"imagem": ref("t000/quadro", "imagem")},
                 depends_on=["t000/quadro"]),
    ]  # fmt: skip


recipes._RECIPES["finalistas_teste"] = Recipe(id="finalistas_teste", title="Finalistas (teste do painel)",
                                             description="teste", plan=_plano, precisa_de_fonte=False)  # fmt: skip

marca = pasta / "finalistas.txt"
if not marca.exists():
    with session_scope() as session:
        projeto = services.create_project(session, "Finalistas teste")
        job = engine.create_job(session, project_id=projeto.id, source_id=None, recipe_id="finalistas_teste",
                                provider_overrides={Cap.KEYFRAME: "laco-falso-painel",
                                                    Cap.IMAGE_EDIT: "usa-imagem-falso-painel"})  # fmt: skip
        job_id = job.id
    print("finalistas:", engine.run_job(job_id), flush=True)
    marca.write_text(job_id, encoding="utf-8")

os.environ.setdefault("FABRICA_SERVIDOR", "1")
uvicorn.run(api_mod.app, host="127.0.0.1", port=porta, log_level="warning")
