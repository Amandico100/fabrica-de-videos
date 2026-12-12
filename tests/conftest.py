from __future__ import annotations

from pathlib import Path

import pytest

from fabrica import catalog, db
from fabrica.config import Settings, get_settings
from fabrica.media import ffmpeg


@pytest.fixture(autouse=True)
def fabrica_isolada(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    """Cada teste roda com banco e depósito próprios, numa pasta temporária."""
    # Teste nunca lê o .env de verdade: chave real e teto real não entram em teste nenhum.
    monkeypatch.setitem(Settings.model_config, "env_file", None)
    monkeypatch.setenv("FABRICA_DATA_DIR", str(tmp_path / "dados"))
    monkeypatch.delenv("FABRICA_DATABASE_URL", raising=False)
    # Trava de terceiros nasce fechada em teste: o nível da máquina não vaza (SPEC-017, M30).
    monkeypatch.delenv("FABRICA_TERCEIROS_NIVEL_PADRAO", raising=False)
    monkeypatch.setenv("FABRICA_FOUNDER_TASKS_FILE", str(tmp_path / "tarefas.md"))
    monkeypatch.setenv("FABRICA_ROADMAP_FILE", str(tmp_path / "roteiro.md"))
    monkeypatch.setenv("FABRICA_FILA_PLACA_MIN", "0")  # sem fila; quem testa a fila pede
    # Teste nunca faz DNS: todo nome "resolve" para um IP público fixo.
    from fabrica import coleta

    monkeypatch.setattr(coleta, "_resolver", lambda host: ["93.184.215.14"])
    # Teste nunca baixa o detector de legenda: sem o modelo, a medida sai "não sei".
    from fabrica.media import texto_queimado

    monkeypatch.setattr(texto_queimado, "BAIXAR_NA_ETAPA", False)
    get_settings.cache_clear()
    catalog.load.cache_clear()
    db.reset_engine()
    yield
    db.reset_engine()
    get_settings.cache_clear()


@pytest.fixture(scope="session")
def clipe_sintetico(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """6 s, 360x640, 3 planos diferentes (2 cortes bruscos) e áudio."""
    path = tmp_path_factory.mktemp("midia") / "sintetico.mp4"
    return ffmpeg.synth_test_clip(path, seconds=6.0, cuts=2)
