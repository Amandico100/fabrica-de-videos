"""Sugestões de nicho e de projeto, escritas a partir dos sinais.

Capacidade `text.market` ("ler os sinais e sugerir projetos"), pelo catálogo: o campeão é a
MONTAGEM grátis (frases prontas com os números do ranking, rótulo "montagem", sem IA); a IA
(`openai-mercado`, candidato) só roda se for pedida pelo nome, com teto de custo por chamada.
Os provedores moram em `fabrica/inteligencia/provedores.py`.

Regra que não se negocia: todo número do texto tem de existir nos sinais enviados, com a
fonte ao lado. Número inventado = resposta recusada.
"""

from __future__ import annotations

import json
import re
from typing import Any

from fabrica import catalog
from fabrica.db import session_scope
from fabrica.inteligencia.modelos import SugestaoMercado
from fabrica.inteligencia.sinais import ranking

CAPACIDADE = "text.market"
TETO_POR_CHAMADA_USD = 0.15  # pior caso (2 tentativas); o real fica perto de US$ 0,03
MIN_SUGESTOES, MAX_SUGESTOES = 3, 5


class SugestaoError(RuntimeError):
    """Falha esperada, em português e dizendo o que fazer."""


# ---------------------------------------------------------------- o pacote de sinais


def pacote(rank: dict[str, Any], *, produtos: int = 15, videos: int = 12) -> dict[str, Any]:
    """O que a etapa de texto lê: só números e títulos públicos, com a fonte de cada um."""

    def enxuto(x: dict[str, Any]) -> dict[str, Any]:
        return {
            "titulo": x["titulo"][:120], "nicho": x["nicho"], "pais": x["pais"],
            "fonte": x["fonte"], "link": x["link"], "motivo": x["motivo"],
            "numeros": [{k: n[k] for k in ("nome", "valor", "fonte", "evidencia")}
                        for n in x["numeros"]],
        }  # fmt: skip

    return {
        "dia": rank.get("ultimo_dia_com_dados"),
        "nichos": [
            {
                k: n[k]
                for k in ("nicho", "paises", "motivo", "numeros", "formato", "exemplos_produtos")
            }
            for n in rank["nichos_sugeridos"]
        ],  # fmt: skip
        "produtos_em_alta": [enxuto(p) for p in rank["produtos_em_alta"][:produtos]],
        "videos_para_modelar": [
            enxuto(v) | {"duracao_s": v.get("duracao")}
            for v in rank["videos_para_modelar"][:videos]
        ],  # fmt: skip
    }


def numeros_permitidos(dados: Any) -> set[str]:
    texto = json.dumps(dados, ensure_ascii=False)
    return {_norm(n) for n in re.findall(r"\d[\d.,]*", texto)}


def _norm(n: str) -> str:
    n = n.rstrip(".,")
    digitos = re.sub(r"[.,]", "", n)
    return digitos.lstrip("0") or "0"


def numeros_inventados(texto: str, permitidos: set[str]) -> list[str]:
    """Números do texto que não aparecem no pacote (aceita 1.234 / 1234 / 1,2 mil = 1200?).
    Para não aceitar arredondamento criativo, a conferência é pelos dígitos exatos."""
    fora = []
    for n in re.findall(r"\d[\d.,]*", texto):
        if len(_norm(n)) <= 1:
            continue  # "3 a 5 sugestões", "1º": dígito solto não é dado
        if _norm(n) not in permitidos:
            fora.append(n.rstrip(".,"))
    return fora


def validar(dados: Any, permitidos: set[str]) -> list[dict[str, Any]]:
    if not isinstance(dados, dict) or not isinstance(dados.get("sugestoes"), list):
        raise ValueError("a resposta precisa ter a lista 'sugestoes'")
    lista = dados["sugestoes"]
    if not MIN_SUGESTOES <= len(lista) <= MAX_SUGESTOES:
        raise ValueError(f"mande de {MIN_SUGESTOES} a {MAX_SUGESTOES} sugestões")
    saida = []
    for s in lista:
        for campo in ("projeto", "porque", "formato", "fontes"):
            if not s.get(campo):
                raise ValueError(f"cada sugestão precisa de '{campo}'")
        texto = f"{s['projeto']} {s['porque']} {s['formato']}"
        inventados = numeros_inventados(texto, permitidos)
        if inventados:
            raise ValueError(
                f"números que não estão nos sinais: {', '.join(inventados[:5])}. Use só os "
                "números enviados, cada um com a fonte."
            )
        saida.append({"projeto": str(s["projeto"]).strip(), "porque": str(s["porque"]).strip(),
                      "formato": str(s["formato"]).strip(),
                      "fontes": [str(f) for f in s["fontes"]][:8]})  # fmt: skip
    return saida


# ---------------------------------------------------------------- montagem (grátis, sem IA)


def _fmt(valor: Any) -> str:
    if isinstance(valor, float) and valor.is_integer():
        valor = int(valor)
    if isinstance(valor, int):
        return f"{valor:,}".replace(",", ".")
    return str(valor)


def por_montagem(dados: dict[str, Any]) -> list[dict[str, Any]]:
    sugestoes = []
    for n in dados["nichos"][:MAX_SUGESTOES]:
        partes = [f"{num['nome']}: {_fmt(num['valor'])} ({num['fonte']})" for num in n["numeros"]]
        exemplos = "; ".join(n["exemplos_produtos"][:2])
        sugestoes.append({
            "projeto": f"Crie um projeto de {n['nicho']}"
                       + (f" ({', '.join(n['paises'])})" if n["paises"] else ""),
            "porque": "; ".join(partes) + (f". Exemplos: {exemplos}" if exemplos else ""),
            "formato": n["formato"],
            "fontes": sorted({num["fonte"] for num in n["numeros"]}),
        })  # fmt: skip
    if len(sugestoes) < MIN_SUGESTOES:
        for p in dados["produtos_em_alta"]:
            if len(sugestoes) >= MIN_SUGESTOES:
                break
            if any(p["titulo"][:30] in s["porque"] for s in sugestoes):
                continue
            partes = [f"{num['nome']}: {_fmt(num['valor'])}" for num in p["numeros"][:3]]
            sugestoes.append({
                "projeto": f"Teste vídeos do produto '{p['titulo'][:60]}'",
                "porque": f"{p['motivo']} ({'; '.join(partes)}; fonte: {p['fonte']})",
                "formato": "produto sendo mostrado na prática + narração",
                "fontes": [p["fonte"]],
            })  # fmt: skip
    return sugestoes


# ---------------------------------------------------------------- IA (OpenAI), só se pedida

SYSTEM = (
    "Você é analista de mercado de uma fábrica de vídeos curtos de venda (TikTok Shop, Reels, "
    "Shorts) no Brasil. Leia os sinais (JSON) e escreva de 3 a 5 sugestões de projeto, em "
    "português do Brasil simples, sem jargão, para um dono que não é técnico. Cada sugestão: "
    "'projeto' começa com 'Crie um projeto de ...'; 'porque' explica com os NÚMEROS dos sinais, "
    "cada um com a fonte entre parênteses; 'formato' diz o formato de vídeo (ex.: mãos + "
    "narração, manequim, UGC de perto, achadinhos). Regras: use SÓ números que aparecem nos "
    "sinais, exatamente como estão (sem arredondar, sem somar, sem porcentagem nova); não "
    "prometa venda nem resultado; posição de ranking e índice da fonte não são vendas; prefira "
    "nichos com sinal em mais de uma fonte e vídeos curtos de pessoa ou mãos mostrando produto."
)

SCHEMA = {
    "type": "object",
    "properties": {
        "sugestoes": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "projeto": {"type": "string"},
                    "porque": {"type": "string"},
                    "formato": {"type": "string"},
                    "fontes": {"type": "array", "items": {"type": "string"}},
                },
                "required": ["projeto", "porque", "formato", "fontes"],
                "additionalProperties": False,
            },
        }
    },
    "required": ["sugestoes"],
    "additionalProperties": False,
}


MONTAGEM = "mercado-montagem"


def sugerir(*, provedor: str | None = None, pais: str | None = None) -> dict[str, Any]:
    """Escolhe quem escreve pelo catálogo (campeão = montagem grátis; a IA só pelo nome),
    confere o custo antes e guarda o resultado com provedor, custo e evidência."""
    import tempfile
    from pathlib import Path

    from fabrica.providers import get_provider
    from fabrica.providers.base import ProviderError, RunContext

    rank = ranking(pais=pais)
    dados = pacote(rank)
    if not dados["nichos"] and not dados["produtos_em_alta"]:
        raise SugestaoError(
            "Ainda não há sinais para sugerir. Rode uma varredura primeiro "
            "(`fabrica inteligencia varrer` ou o botão Varrer agora)."
        )
    try:
        entrada = catalog.choose(CAPACIDADE, provedor)
    except catalog.CatalogError as exc:
        raise SugestaoError(
            f"{exc}. Use {MONTAGEM} (grátis) ou openai-mercado (pago, centavos)."
        ) from None
    prov = get_provider(entrada.provider)
    with tempfile.TemporaryDirectory(prefix="mercado_") as pasta:
        ctx = RunContext(capability=CAPACIDADE, params={"sinais": dados}, inputs={},
                         workdir=Path(pasta), entry=entrada.raw)  # fmt: skip
        base: dict[str, Any] = {"escolha": f"catálogo ({entrada.id}, {entrada.state})"}
        if getattr(prov, "metered", False):
            estimado, _ = prov.estimate_cost(ctx)  # type: ignore[attr-defined]
            if estimado > TETO_POR_CHAMADA_USD:
                raise SugestaoError(
                    f"A estimativa (US$ {estimado:.3f}) passa do teto de US$ "
                    f"{TETO_POR_CHAMADA_USD:.2f} por sugestão. Use a montagem grátis."
                )
        try:
            resultado = prov.run(ctx)
        except ProviderError as exc:
            custo_parcial = getattr(exc, "custo_parcial_usd", 0.0) or 0.0
            raise SugestaoError(
                f"A IA não conseguiu escrever as sugestões ({exc}). Custo já cobrado: US$ "
                f"{custo_parcial:.4f}. Use a montagem grátis ou tente de novo mais tarde."
            ) from None
        itens = json.loads(resultado.outputs["sugestoes"].read_text(encoding="utf-8"))
    itens = {**itens, "sugestoes": com_acao(itens.get("sugestoes") or [], rank)}
    with session_scope() as session:
        s = SugestaoMercado(
            provedor=entrada.provider, modelo=resultado.model, evidencia=resultado.evidence,
            custo_usd=resultado.cost_usd, base_custo=base | resultado.cost_basis,
            conteudo=itens, sinais=dados,
        )  # fmt: skip
        session.add(s)
        session.flush()
        return sugestao_dict(s)


def com_acao(sugestoes: list[dict[str, Any]], rank: dict[str, Any]) -> list[dict[str, Any]]:
    """Cada sugestão ganha a ``acao`` pronta para o botão do painel (nada é criado sozinho):
    nicho citado -> criar projeto; produto citado -> criar oferta."""
    from fabrica.inteligencia.nichos import sem_acento

    saida = []
    for s in sugestoes:
        texto = sem_acento(f"{s.get('projeto', '')} {s.get('porque', '')}")
        acao = None
        for n in rank.get("nichos_sugeridos") or []:
            if sem_acento(n["nicho"]) in texto:
                acao = n.get("acao")
                break
        if acao is None:
            for p in rank.get("produtos_em_alta") or []:
                if sem_acento(p["titulo"][:30]) in texto:
                    acao = p.get("acao")
                    break
        saida.append({**s, "acao": acao})
    return saida


def sugestao_dict(s: SugestaoMercado) -> dict[str, Any]:
    return {
        "id": s.id, "criada_em": s.criada_em.isoformat() if s.criada_em else None,
        "provedor": s.provedor, "modelo": s.modelo, "evidencia": s.evidencia,
        "custo_usd": s.custo_usd, "base_custo": s.base_custo,
        "sugestoes": (s.conteudo or {}).get("sugestoes", []),
    }  # fmt: skip


def ultimas(limite: int = 5) -> list[dict[str, Any]]:
    from sqlalchemy import select

    with session_scope() as session:
        lista = session.scalars(
            select(SugestaoMercado).order_by(SugestaoMercado.criada_em.desc()).limit(limite)
        ).all()
        return [sugestao_dict(s) for s in lista]
