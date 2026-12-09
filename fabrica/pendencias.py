"""Tarefas que dependem do fundador ("Preciso de você").

A fonte é um arquivo Markdown simples na raiz do projeto, que ele pode abrir e ler sem o
painel. Cada tarefa é um título `## [ ] Texto` (aberta) ou `## [x] Texto` (feita), seguido de
linhas `- **Rótulo:** valor` (campos) e do passo a passo em Markdown livre.
"""

from __future__ import annotations

import os
import re
from dataclasses import dataclass, field
from pathlib import Path

from fabrica.config import get_settings

_TITULO = re.compile(r"^## \[( |x|X)\] (.+?)\s*$")
_CAMPO = re.compile(r"^- \*\*(.+?):\*\* (.+?)\s*$")


class PendenciaError(Exception):
    pass


@dataclass
class Pendencia:
    numero: int
    titulo: str
    feito: bool
    campos: list[dict[str, str]] = field(default_factory=list)
    corpo: str = ""
    linha: int = 0  # linha do título no arquivo (para marcar como feita)


def _arquivo() -> Path:
    return get_settings().founder_tasks_file


def _linhas(path: Path) -> list[str]:
    """Sempre a mesma divisão de linhas, na leitura e na gravação (só "\\n" separa)."""
    return path.read_text(encoding="utf-8", errors="replace").split("\n")


def ler() -> tuple[str, list[Pendencia]]:
    """Devolve (introdução em Markdown, tarefas na ordem do arquivo)."""
    path = _arquivo()
    if not path.is_file():
        return "", []
    intro: list[str] = []
    itens: list[Pendencia] = []
    corpo: list[str] = []
    for linha, text in enumerate(_linhas(path)):
        text = text.rstrip("\r")
        titulo = _TITULO.match(text)
        if titulo:
            if itens:
                itens[-1].corpo = "\n".join(corpo).strip()
            corpo = []
            itens.append(
                Pendencia(
                    numero=len(itens) + 1,
                    titulo=titulo.group(2),
                    feito=titulo.group(1).lower() == "x",
                    linha=linha,
                )
            )
            continue
        if not itens:
            intro.append(text)
            continue
        campo = _CAMPO.match(text)
        if campo and not corpo:
            itens[-1].campos.append({"rotulo": campo.group(1), "valor": campo.group(2)})
        elif text.strip() or corpo:
            corpo.append(text)
    if itens:
        itens[-1].corpo = "\n".join(corpo).strip()
    return "\n".join(intro).strip(), itens


def marcar(numero: int, feito: bool) -> Pendencia:
    """Marca (ou desmarca) a tarefa como feita, reescrevendo só a linha do título."""
    _, itens = ler()
    alvo = next((p for p in itens if p.numero == numero), None)
    if alvo is None:
        raise PendenciaError(f"tarefa {numero} não existe")
    path = _arquivo()
    linhas = _linhas(path)
    if not _TITULO.match(linhas[alvo.linha].rstrip("\r")):  # o arquivo mudou no meio do caminho
        raise PendenciaError("o arquivo de tarefas mudou; atualize a página e tente de novo")
    linhas[alvo.linha] = f"## [{'x' if feito else ' '}] {alvo.titulo}"
    # Grava num arquivo ao lado e troca de uma vez: uma queda no meio não corrompe a lista.
    temp = path.with_suffix(path.suffix + ".tmp")
    temp.write_text("\n".join(linhas), encoding="utf-8", newline="\n")
    os.replace(temp, path)
    alvo.feito = feito
    return alvo
