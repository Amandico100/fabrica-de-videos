"""Ficha de personagem (SPEC-004): regras puras, sem banco.

- Lista fechada de papéis de imagem e os dois tamanhos de ficha (mínima e padrão).
- Formato e validação da bíblia escrita (`Character.bible`).
- Escolha das imagens da ficha pelo enquadramento medido de cada tomada.

Quem tem sessão de banco (API, linha de comando, `fabrica.personagens`) usa estas regras;
as receitas também, e continuam puras.
"""

from __future__ import annotations

import re
from typing import Any

MESTRE = "mestre"
LEGADO_FRENTE = "frente"  # personagens antigos: vale como mestre quando não há mestre

PAPEIS_FIXOS = (
    MESTRE,
    "tres_quartos_esq",
    "tres_quartos_dir",
    "perfil",
    "meio_corpo",
    "corpo_inteiro",
    "maos",
)
PREFIXOS = ("expressao:", "roupa:")

FICHA_MINIMA = ["tres_quartos_esq", "tres_quartos_dir", "perfil", "meio_corpo", "corpo_inteiro"]
EXPRESSOES = [
    "sorriso", "gargalhada", "seria", "surpresa", "pensativa", "falando",
    "piscando", "preocupada", "confiante", "triste", "empolgada", "duvida",
]  # fmt: skip
FICHA_PADRAO = [*FICHA_MINIMA, *(f"expressao:{e}" for e in EXPRESSOES), "maos", "roupa:assinatura"]
TAMANHOS = {"minima": FICHA_MINIMA, "padrao": FICHA_PADRAO}

# Imagem sem rosto visível não recebe nota de semelhança: vai direto para revisão manual.
SEM_ROSTO = {"maos"}

# Convenção de lado: "esq" = rosto virado para a ESQUERDA do quadro (nariz apontando para a
# esquerda de quem olha). Vale igual para o medidor de enquadramento e para os pedidos.
_PEDIDOS = {
    "tres_quartos_esq": "head turned three-quarters toward the left side of the frame",
    "tres_quartos_dir": "head turned three-quarters toward the right side of the frame",
    "perfil": "full side profile view, face turned 90 degrees",
    "meio_corpo": "medium shot from the waist up, arms visible",
    "corpo_inteiro": "full body shot from head to feet, standing",
    "maos": "close-up of the hands only, no face in frame",
}


def papel_valido(papel: str) -> bool:
    if papel in PAPEIS_FIXOS:
        return True
    return any(papel.startswith(p) and re.fullmatch(r"[a-z0-9_]+", papel[len(p):])
               for p in PREFIXOS)  # fmt: skip


def chave(papel: str) -> str:
    """Pedaço de chave de tarefa seguro para nome de pasta (o Windows não aceita ':')."""
    return papel.replace(":", "-")


def pedido(papel: str, aparencia: str) -> str:
    """Pedido de imagem para um papel da ficha, mantendo a mesma pessoa da referência."""
    if papel.startswith("expressao:"):
        detalhe = f"facial expression: {papel.split(':', 1)[1].replace('_', ' ')}, front view"
    elif papel.startswith("roupa:"):
        detalhe = f"full body, wearing the signature outfit '{papel.split(':', 1)[1]}'"
    else:
        detalhe = _PEDIDOS.get(papel, papel.replace("_", " "))
    base = (
        "Same person as in the reference image, keeping exactly the same face, identity, "
        f"skin tone and hair. {detalhe}. Plain light-gray background, soft even light, "
        "photorealistic, natural skin texture."
    )
    return f"{base} Person: {aparencia}" if aparencia else base


def pedido_rosto(aparencia: str) -> str:
    return (
        f"Photorealistic smartphone photo of {aparencia}. Front-facing, looking at the camera, "
        "neutral and friendly expression, head and shoulders, whole face visible, plain "
        "light-gray background, soft natural light, no heavy makeup, real skin texture with "
        "pores, not retouched."
    )


# ------------------------------------------------------------------ bíblia

_TITULO_REGULAMENTADO = re.compile(
    r"\b(dr|dra|doutor|doutora|crm|cro|oab|crea|crp|crn|coren|crf|crefito|cref|crmv|"
    r"cau|crc|cfm|cfo)\b\.?",
    re.IGNORECASE,
)


def _tem_data(valor: Any, campo: str) -> bool:
    return isinstance(valor, dict) and valor.get(campo) is True and bool(valor.get("data"))


def validar_biblia(biblia: dict[str, Any], *, para_aprovar: bool = False) -> list[str]:
    """Problemas da bíblia, em português e dizendo o que fazer. Lista vazia = válida.

    `para_aprovar`: também exige as duas declarações que liberam a ficha.
    """
    return [msg for _, msg in erros_por_campo(biblia, para_aprovar=para_aprovar)]


def erros_por_campo(biblia: dict[str, Any], *, para_aprovar: bool = False) -> list[tuple[str, str]]:
    """Os mesmos problemas de `validar_biblia`, cada um com o campo a que pertence (para o
    painel mostrar o erro embaixo do campo certo)."""
    erros: list[tuple[str, str]] = []
    aparencia = biblia.get("aparencia")
    if not isinstance(aparencia, str) or not aparencia.strip():
        erros.append((
            "aparencia", "escreva a aparência (um parágrafo: rosto, cabelo, corpo; sem cenário)"
        ))
    idade = biblia.get("idade_aparente")
    if isinstance(idade, bool) or not isinstance(idade, int | float):
        erros.append(("idade_aparente", "informe a idade aparente (um número, 21 ou mais)"))
    elif idade < 21:
        erros.append(("idade_aparente", "a idade aparente precisa ser 21 ou mais"))
    profissao = biblia.get("profissao_declarada")
    if profissao is not None:
        if not isinstance(profissao, str):
            erros.append(("profissao_declarada", "a profissão declarada precisa ser um texto"))
        elif _TITULO_REGULAMENTADO.search(profissao):
            erros.append((
                "profissao_declarada",
                "a profissão declarada não pode ter título de profissão regulamentada "
                "(Dr., Dra., CRM, CRO, OAB, CREA e semelhantes); descreva sem o título",
            ))  # fmt: skip
    nunca = biblia.get("nunca_muda")
    if not isinstance(nunca, list) or not nunca or not all(isinstance(x, str) for x in nunca):
        erros.append((
            "nunca_muda", "liste os traços que nunca mudam (ex.: cor dos olhos, pinta, rosto)"
        ))
    for campo in ("pode_mudar",):
        valor = biblia.get(campo)
        if valor is not None and not (
            isinstance(valor, list) and all(isinstance(x, str) for x in valor)
        ):
            erros.append((campo, f"'{campo}' precisa ser uma lista de textos"))
    roupas = biblia.get("guarda_roupa")
    if roupas is not None and not (
        isinstance(roupas, list)
        and all(isinstance(r, dict) and r.get("nome") and "descricao" in r for r in roupas)
    ):
        erros.append(("guarda_roupa", "o guarda-roupa precisa ser uma lista de {nome, descricao}"))
    if para_aprovar:
        if not _tem_data(biblia.get("nao_e_pessoa_real"), "declarado"):
            erros.append((
                "nao_e_pessoa_real",
                "declare, com data, que a personagem não é uma pessoa real "
                "(campo nao_e_pessoa_real) antes de aprovar a ficha",
            ))  # fmt: skip
        if not _tem_data(biblia.get("busca_reversa"), "feita"):
            erros.append((
                "busca_reversa",
                "faça a busca reversa da imagem (Google Lens, TinEye) e marque a caixa, com "
                "data (campo busca_reversa), antes de aprovar a ficha",
            ))  # fmt: skip
    return erros


def declarou_nao_real(biblia: dict[str, Any]) -> bool:
    return _tem_data(biblia.get("nao_e_pessoa_real"), "declarado")


# ------------------------------------------------------------------ enquadramento → referência

# Limiares 💭 (calibrar no D5): rosto ÷ altura do quadro e fração de quadros de perfil.
CLOSE_MIN = 0.35
MEIO_MIN = 0.12
PERFIL_MIN = 0.30


def classificar(tamanho: float | None, perfil_fracao: float, lado_perfil: str) -> tuple[str, str]:
    """(tipo, lado) a partir das medidas da tomada."""
    if tamanho is None:
        return "sem_rosto", "frente"
    tipo = "close" if tamanho >= CLOSE_MIN else "meio" if tamanho >= MEIO_MIN else "corpo"
    lado = lado_perfil if perfil_fracao >= PERFIL_MIN else "frente"
    return tipo, lado


def escolher_referencias(
    ficha: dict[str, str], enquadramento: dict[str, Any] | None
) -> tuple[list[str], str]:
    """Papéis da ficha a enviar (na ordem) para uma tomada, e o motivo de cair no mestre.

    `ficha`: papel -> id do artefato; tem de ter `mestre`. Devolve (papéis, motivo).
    """
    if not enquadramento or enquadramento.get("erro") or not enquadramento.get("tipo"):
        return [MESTRE], "tomada sem enquadramento medido; usei o mestre"
    tipo = enquadramento["tipo"]
    lado = enquadramento.get("lado", "frente")
    if tipo == "close" and lado in ("esq", "dir"):
        desejados = [f"tres_quartos_{lado}", "perfil", MESTRE]
    elif tipo == "close":
        desejados = [MESTRE, "tres_quartos_esq"]
    elif tipo == "meio":
        desejados = ["meio_corpo", MESTRE]
    elif tipo == "corpo":
        desejados = ["corpo_inteiro", MESTRE]
    else:
        desejados = [MESTRE]
    faltam = [p for p in desejados if p not in ficha]
    escolhidos = [p for p in desejados if p in ficha] or [MESTRE]
    motivo = ""
    if faltam:
        motivo = f"a ficha não tem {', '.join(faltam)}; usei {', '.join(escolhidos)}"
    return escolhidos, motivo
