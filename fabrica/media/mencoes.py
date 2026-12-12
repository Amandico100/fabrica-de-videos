# ruff: noqa: E501  (mensagens ao fundador ficam numa linha só)
"""Menções do original na fala (nome, @, produto, preço, cupom): marcadas para o dono revisar.

Regra do vídeo modelado (plano, seção 5.6): as menções do original são trocadas pelas do projeto.
Aqui só se ACHA e marca, de graça e nesta máquina, a partir da transcrição (Whisper local); quem
decide a troca é o dono, antes de gerar. Detector simples por regras (sem IA paga): pode marcar
a mais (palavra com maiúscula que não é nome) e deixar passar nome escrito em minúscula.
"""

from __future__ import annotations

import re
from typing import Any

# palavras com maiúscula que não são nomes próprios (início de frase já é ignorado)
_COMUNS = {
    "eu", "você", "vocês", "ele", "ela", "nós", "a", "o", "e", "é", "mas", "então", "deus", "brasil",
    "não", "sim", "olha", "gente", "isso", "esse", "essa", "aqui", "agora", "hoje", "quando",
    "porque", "se", "tipo", "ok", "tá", "né",
}  # fmt: skip
_PADROES: tuple[tuple[str, re.Pattern[str], str], ...] = (
    ("arroba", re.compile(r"@\w[\w.]*|\barroba\s+\w+", re.I), "perfil de rede social do original"),
    ("preco", re.compile(r"R\$\s?\d[\d.,]*|\b\d[\d.,]*\s*(reais|por cento|%)", re.I), "preço ou desconto do original"),
    ("cupom", re.compile(r"\bcupo[mn]\b\s*\w*|\blink na bio\b|\bcódigo\s+\w+", re.I), "cupom ou chamada do original"),
    ("titulo", re.compile(r"\b(dr|dra|doutor|doutora|professor|professora)\.?\s+[A-ZÀ-Ý]\w+", re.I), "nome com título"),
)  # fmt: skip
_NOME = re.compile(r"(?<![.!?]\s)\b([A-ZÀ-Ý][a-zà-ÿ]{2,}(?:\s+[A-ZÀ-Ý][a-zà-ÿ]{2,})*)")


def achar(transcricao: dict[str, Any]) -> list[dict[str, Any]]:
    """Lista de trechos a revisar: {inicio, fim, trecho, tipo, motivo, frase}."""
    achados: list[dict[str, Any]] = []
    vistos: set[tuple[float, str]] = set()
    for seg in transcricao.get("segmentos") or []:
        texto = str(seg.get("texto") or "")
        candidatos: list[tuple[str, str, str]] = []
        for tipo, padrao, motivo in _PADROES:
            candidatos += [(tipo, m.group(0), motivo) for m in padrao.finditer(texto)]
        for m in _NOME.finditer(texto):
            nome = m.group(1)
            if nome.split()[0].lower() in _COMUNS or m.start() == 0:
                continue
            candidatos.append(("nome", nome, "nome próprio (pessoa, marca ou produto)"))
        for tipo, trecho, motivo in candidatos:
            chave = (float(seg.get("inicio") or 0), trecho.lower())
            if chave in vistos:
                continue
            vistos.add(chave)
            achados.append({"inicio": seg.get("inicio"), "fim": seg.get("fim"), "trecho": trecho,
                            "tipo": tipo, "motivo": motivo, "frase": texto,
                            "o_que_fazer": "trocar pelo do projeto (ou manter, se for genérico)"})  # fmt: skip
    return achados
