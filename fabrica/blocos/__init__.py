"""Vídeo = sequência de blocos (desenho do arquiteto, fatias F1–F3).

Um PLANO de vídeo (`fabrica/blocos/plano.py`) é uma lista de blocos; cada bloco tem um TIPO
desta lista fechada. Cada tipo mora num arquivo `fabrica/blocos/tipo_*.py`, que se registra
sozinho ao ser importado, e sabe:

- `conferir(bloco)`: o que o bloco precisa ter (erros em português, sem custo);
- `planejar(bloco, contexto)`: as etapas do motor (`TaskSpec`) e a referência do vídeo do
  bloco (e, no futuro, os itens de placa alugada);
- `renderizar(ctx)`: a execução da etapa do bloco (só os tipos que rodam nesta máquina).

Os tipos que ainda não foram construídos ficam registrados como "ainda não construído": o
plano que usa um deles é recusado dizendo quais tipos já funcionam.
"""

from __future__ import annotations

import importlib
import logging
import pkgutil
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

log = logging.getLogger("fabrica.blocos")

# Lista fechada (ordem = ordem do painel). Tipo fora daqui é erro de plano.
TIPOS_PREVISTOS: tuple[str, ...] = (
    "fala_para_camera",
    "produto_na_mao",
    "close_do_produto",
    "tela_de_aplicativo",
    "cartela_de_texto",
    "antes_e_depois",
    "b_roll",
    "cena_gerada",
)


@dataclass(frozen=True)
class SaidaDoTipo:
    """O que um tipo devolve ao planejar um bloco."""

    specs: list[Any]  # list[TaskSpec]
    video: dict[str, str]  # referência da saída de vídeo do bloco ({"task", "output"})
    # Blocos animados (F4): cada item é UMA tomada para a etapa única `placa/animar` do trabalho
    # ({"chave", "duracao", "guia", "imagem", "deps", "voz", "bloco"}).
    itens_de_placa: list[dict[str, Any]] = field(default_factory=list)
    terceiros: bool = False  # o bloco usa material de terceiros (procedência)
    gerado_por_ia: bool = False  # o bloco tem imagem realista gerada por IA (selo)


@dataclass(frozen=True)
class TipoDeBloco:
    id: str
    nome: str  # nome para o painel, em português simples
    descricao: str
    construido: bool = False
    gratis: bool = True  # roda nesta máquina, sem placa nem serviço pago
    conferir: Callable[[dict[str, Any]], list[str]] | None = None
    planejar: Callable[[dict[str, Any], Any], SaidaDoTipo] | None = None
    renderizar: Callable[[Any], tuple[dict[str, Any], dict[str, Any]]] | None = None


_TIPOS: dict[str, TipoDeBloco] = {}


def registrar(tipo: TipoDeBloco) -> None:
    if tipo.id not in TIPOS_PREVISTOS:
        raise ValueError(
            f"tipo de bloco '{tipo.id}' não está na lista fechada ({', '.join(TIPOS_PREVISTOS)})"
        )
    if tipo.construido and (tipo.planejar is None or tipo.renderizar is None):
        raise ValueError(f"o tipo '{tipo.id}' diz que está construído mas não sabe planejar")
    _TIPOS[tipo.id] = tipo


def obter(tipo_id: str) -> TipoDeBloco:
    _carregar()
    try:
        return _TIPOS[tipo_id]
    except KeyError:
        raise ValueError(
            f"tipo de bloco '{tipo_id}' não existe; use um destes: {', '.join(TIPOS_PREVISTOS)}"
        ) from None


def tipos() -> list[TipoDeBloco]:
    _carregar()
    return [_TIPOS[t] for t in TIPOS_PREVISTOS if t in _TIPOS]


def construidos() -> list[str]:
    return [t.id for t in tipos() if t.construido]


def lista_publica() -> list[dict[str, Any]]:
    """Para o painel e para a API (futuro): o que cada tipo é e se já funciona."""
    return [
        {"id": t.id, "nome": t.nome, "descricao": t.descricao, "construido": t.construido,
         "gratis": t.gratis}
        for t in tipos()
    ]  # fmt: skip


# Os que ainda não existem: registrados aqui para a lista ficar fechada e o erro ser claro.
_PENDENTES = {
    "fala_para_camera": ("Fala para a câmera", "O personagem do projeto falando para a câmera "
                         "(imagem-base + placa alugada). Vem na fatia F4."),
    "produto_na_mao": ("Produto na mão", "O personagem segurando e mostrando o produto real. "
                       "Precisa de geração; ainda não construído."),
    "cena_gerada": ("Cena gerada", "Cena criada do zero por modelo de vídeo (estilo Pixar, "
                    "mini drama). Precisa de placa alugada; ainda não construído."),
    "close_do_produto": ("Close do produto", "Foto ou vídeo real do produto, de perto."),
    "tela_de_aplicativo": ("Tela de aplicativo", "Gravação de tela do dono."),
    "cartela_de_texto": ("Cartela de texto", "Tela só com texto."),
    "antes_e_depois": ("Antes e depois", "Duas imagens ou clipes comparados."),
    "b_roll": ("Imagem de apoio", "Clipe ou foto real de apoio."),
}  # fmt: skip
for _id, (_nome, _descricao) in _PENDENTES.items():
    _TIPOS[_id] = TipoDeBloco(_id, _nome, _descricao, construido=False,
                              gratis=_id not in ("fala_para_camera", "produto_na_mao",
                                                 "cena_gerada"))  # fmt: skip

_carregado = False


def _carregar() -> None:
    """Importa os módulos `fabrica/blocos/tipo_*.py` uma vez (cada um se registra)."""
    global _carregado
    if _carregado:
        return
    _carregado = True
    for info in pkgutil.iter_modules(__path__):
        if info.name.startswith("tipo_"):
            importlib.import_module(f"{__name__}.{info.name}")
