"""O que falta até a fábrica rodar em escala ("O que falta" no painel).

A fonte é o arquivo ROTEIRO.md na raiz do projeto: cada etapa é um título `## Nome`, seguido
de linhas `- **Rótulo:** valor` e de um comentário livre. O campo "Situação" vira o selo.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from fabrica.config import get_settings

_TITULO = re.compile(r"^## (.+?)\s*$")
_CAMPO = re.compile(r"^- \*\*(.+?):\*\* (.+?)\s*$")

SITUACOES = ("pronto", "em andamento", "esperando você", "a fazer")


@dataclass
class Etapa:
    numero: int
    titulo: str
    situacao: str = "a fazer"
    campos: list[dict[str, str]] = field(default_factory=list)
    corpo: str = ""


def ler() -> tuple[str, list[Etapa]]:
    """Devolve (introdução em Markdown, etapas na ordem do arquivo)."""
    path = get_settings().roadmap_file
    if not path.is_file():
        return "", []
    intro: list[str] = []
    etapas: list[Etapa] = []
    corpo: list[str] = []
    for text in path.read_text(encoding="utf-8", errors="replace").split("\n"):
        text = text.rstrip("\r")
        titulo = _TITULO.match(text)
        if titulo:
            if etapas:
                etapas[-1].corpo = "\n".join(corpo).strip()
            corpo = []
            etapas.append(Etapa(numero=len(etapas) + 1, titulo=titulo.group(1)))
            continue
        if not etapas:
            intro.append(text)
            continue
        campo = _CAMPO.match(text)
        if campo and not corpo:
            rotulo, valor = campo.group(1), campo.group(2)
            if rotulo.lower() == "situação":
                # Situação desconhecida não vira "pronto" por engano.
                etapas[-1].situacao = valor.lower() if valor.lower() in SITUACOES else "a fazer"
            else:
                etapas[-1].campos.append({"rotulo": rotulo, "valor": valor})
        elif text.strip() or corpo:
            corpo.append(text)
    if etapas:
        etapas[-1].corpo = "\n".join(corpo).strip()
    return "\n".join(intro).strip(), etapas
