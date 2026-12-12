"""Segredos das integrações. Nunca no git, nunca no banco, nunca numa resposta da API.

Dois lugares:
1. Chaves de SERVIÇO (uma por instalação) no ``.env`` local, pelo nome padrão:
   ``UPLOAD_POST_API_KEY``, ``YOUTUBE_CLIENT_ID``, ``YOUTUBE_CLIENT_SECRET``,
   ``YOUTUBE_API_KEY`` (opcional, só leitura), ``SHOPEE_AFILIADO_APP_ID``,
   ``SHOPEE_AFILIADO_SECRET``.
2. Tokens por CONTA (ex.: a autorização do YouTube que o dono dá clicando no link) em
   ``dados/segredos/integracoes.json`` — ``dados/`` está fora do git.

A API e o painel só recebem ``{nome: True/False}`` (presença).
"""

from __future__ import annotations

import json
import os
import threading
from pathlib import Path
from typing import Any

from fabrica.config import REPO_ROOT, Settings, get_settings

CHAVES_DE_SERVICO = (
    "UPLOAD_POST_API_KEY",
    "YOUTUBE_CLIENT_ID",
    "YOUTUBE_CLIENT_SECRET",
    "YOUTUBE_API_KEY",
    "SHOPEE_AFILIADO_APP_ID",
    "SHOPEE_AFILIADO_SECRET",
)
_trava = threading.Lock()


def _ler_env_arquivo() -> dict[str, str]:
    """Lê o .env que a fábrica usa. Nos testes o conftest desliga o arquivo (env_file=None),
    e aqui vale o mesmo: teste nunca vê chave de verdade."""
    arquivo = Settings.model_config.get("env_file")
    if not arquivo:
        return {}
    caminho = Path(arquivo) if not isinstance(arquivo, Path) else arquivo
    if not caminho.is_absolute():
        caminho = REPO_ROOT / caminho
    if not caminho.is_file():
        return {}
    valores: dict[str, str] = {}
    for linha in caminho.read_text(encoding="utf-8", errors="ignore").splitlines():
        linha = linha.strip()
        if not linha or linha.startswith("#") or "=" not in linha:
            continue
        nome, valor = linha.split("=", 1)
        nome = nome.strip().removeprefix("export ").strip()
        valores[nome] = valor.strip().strip('"').strip("'")
    return valores


def chave(nome: str) -> str | None:
    """Valor de uma chave de serviço (ambiente vence o .env). Nunca vai para resposta."""
    if nome not in CHAVES_DE_SERVICO:
        raise KeyError(nome)
    valor = os.environ.get(nome) or os.environ.get(f"FABRICA_{nome}")
    if not valor:
        valor = _ler_env_arquivo().get(nome) or _ler_env_arquivo().get(f"FABRICA_{nome}")
    return (valor or "").strip() or None


def presenca_de_chaves() -> dict[str, bool]:
    return {nome: bool(chave(nome)) for nome in CHAVES_DE_SERVICO}


# ---------------------------------------------------------------- tokens por conta


def _arquivo() -> Path:
    pasta = get_settings().data_dir / "segredos"
    pasta.mkdir(parents=True, exist_ok=True)
    return pasta / "integracoes.json"


def _carregar() -> dict[str, dict[str, Any]]:
    arquivo = _arquivo()
    if not arquivo.is_file():
        return {}
    try:
        dados = json.loads(arquivo.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return dados if isinstance(dados, dict) else {}


def guardar(conta_id: str, nome: str, valor: Any) -> None:
    with _trava:
        dados = _carregar()
        dados.setdefault(conta_id, {})[nome] = valor
        _arquivo().write_text(json.dumps(dados, ensure_ascii=False), encoding="utf-8")


def ler(conta_id: str, nome: str) -> Any:
    return _carregar().get(conta_id, {}).get(nome)


def apagar(conta_id: str) -> None:
    with _trava:
        dados = _carregar()
        if dados.pop(conta_id, None) is not None:
            _arquivo().write_text(json.dumps(dados, ensure_ascii=False), encoding="utf-8")


def presenca_da_conta(conta_id: str) -> dict[str, bool]:
    return {nome: bool(valor) for nome, valor in _carregar().get(conta_id, {}).items()}


def limpar_texto(texto: str) -> str:
    """Tira de um texto qualquer chave de serviço ou token de conta antes de gravar/mostrar."""
    valores = [v for v in (chave(n) for n in CHAVES_DE_SERVICO) if v]
    for conta in _carregar().values():
        valores += [str(v) for v in conta.values() if isinstance(v, str) and len(v) >= 8]
    for valor in valores:
        texto = texto.replace(valor, "***")
    return get_settings().scrub(texto)
