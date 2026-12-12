"""Cortes à mão nas tomadas de uma fonte.

O detector de cortes acha a troca de cena, mas perde o "corte seco" de UGC: a pessoa continua
no mesmo enquadramento e só muda o que tem na mão (o sérum vira o pote de creme). Como a
`modelar` refaz cada tomada a partir do PRIMEIRO quadro dela, uma tomada que esconde um corte
seco sai com o objeto errado na segunda metade. Aqui o dono (ou o decompositor) acrescenta
cortes nos instantes certos; também serve para separar um trecho que não deve ser usado (uma
menção à marca do original, por exemplo).
"""

from __future__ import annotations

from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from fabrica import artifacts
from fabrica.db import Job, Rights, Shot, Source, now
from fabrica.services import ServiceError, measure_framing

MENOR_TOMADA_S = 0.5


def _instantes(valores: Any) -> list[float]:
    if isinstance(valores, str):
        valores = [v for v in valores.replace(";", ",").split(",") if v.strip()]
    try:
        instantes = sorted({round(float(v), 3) for v in valores or []})
    except (TypeError, ValueError):
        raise ServiceError(
            "cortes: mande os segundos separados por vírgula, por exemplo 11.0,20.13"
        ) from None
    if not instantes:
        raise ServiceError("cortes: diga pelo menos um instante (em segundos) para cortar")
    return instantes


def dividir(session: Session, source: Source, instantes: Any) -> dict[str, Any]:
    """Acrescenta cortes nos `instantes` (segundos do vídeo). Devolve o resumo do que mudou.

    Recusa fonte já usada por trabalho (mudaria as tomadas debaixo dele, como o `redividir`) e
    corte que deixaria uma tomada com menos de meio segundo. Corte que cai em cima de um corte
    que já existe é ignorado e aparece em `ignorados`. O enquadramento é medido de novo só nas
    tomadas que mudaram, sempre nesta máquina.
    """
    pedidos = _instantes(instantes)
    usados = sorted(session.scalars(select(Job.id).where(Job.source_id == source.id)))
    if usados:
        raise ServiceError(
            "esta fonte já é usada por trabalho(s) e não pode ganhar cortes novos: "
            + ", ".join(usados)
            + ". Importe o vídeo de novo e corte antes de criar o primeiro vídeo."
        )
    antigas = sorted(source.shots, key=lambda s: s.start)
    if not antigas:
        raise ServiceError("esta fonte não tem tomadas: importe o vídeo de novo")
    duracao = max(s.end for s in antigas)
    fora = [t for t in pedidos if not 0 < t < duracao]
    if fora:
        raise ServiceError(
            f"corte fora do vídeo ({', '.join(f'{t:g}' for t in fora)} s): o vídeo vai de 0 a "
            f"{duracao:g} s"
        )
    bordas = sorted({round(s.start, 3) for s in antigas} | {round(duracao, 3)})
    aceitos: list[float] = []
    ignorados: list[float] = []
    for t in pedidos:
        todas = bordas + aceitos
        if any(abs(t - b) < 1e-3 for b in todas):
            ignorados.append(t)
            continue
        perto = min(todas, key=lambda b: abs(t - b))
        if abs(t - perto) < MENOR_TOMADA_S:
            raise ServiceError(
                f"o corte em {t:g} s fica a menos de {MENOR_TOMADA_S:g} s de outro corte "
                f"({perto:g} s): a tomada ficaria curta demais para refazer. Afaste o corte."
            )
        aceitos.append(t)
    if not aceitos:
        return {"cortes_novos": [], "ignorados": ignorados, "tomadas": len(antigas)}
    novas: list[tuple[float, float, dict[str, Any] | None, str]] = []
    for shot in antigas:
        dentro = [t for t in aceitos if shot.start < t < shot.end]
        if not dentro:
            novas.append((shot.start, shot.end, dict(shot.meta or {}), shot.kind))
            continue
        limites = [shot.start, *dentro, shot.end]
        for inicio, fim in zip(limites, limites[1:], strict=False):
            novas.append((round(inicio, 3), round(fim, 3), None, shot.kind))
    a_medir = [(i, (ini, fim)) for i, (ini, fim, meta, _) in enumerate(novas) if meta is None]
    medidas = measure_framing(
        artifacts.local_path(source.artifact),
        [intervalo for _, intervalo in a_medir],
        referencia=source.rights == Rights.REFERENCE,
    )
    enquadramento = {i: m for (i, _), m in zip(a_medir, medidas, strict=True)}
    for shot in list(source.shots):
        session.delete(shot)
    session.flush()
    for index, (inicio, fim, meta, kind) in enumerate(novas):
        if meta is None:
            meta = {"enquadramento": enquadramento[index], "corte_manual": True}
        session.add(Shot(source_id=source.id, index=index, start=inicio, end=fim, kind=kind,
                         meta=meta))  # fmt: skip
    divisao = dict((source.meta or {}).get("divisao") or {})
    manuais = sorted({*divisao.get("cortes_manuais", []), *aceitos})
    divisao |= {"cortes_manuais": manuais, "cortada_em": now().isoformat()}
    source.meta = {**(source.meta or {}), "divisao": divisao}
    session.flush()
    session.expire(source, ["shots"])
    return {"cortes_novos": aceitos, "ignorados": ignorados, "tomadas": len(novas)}
