"""Contas de números (funções puras): mediana da conta e marcos de 24 h, 72 h e 7 dias.

Régua do plano (seção 7.4, R23), números 💭 a recalibrar com ~300 vídeos reais:
- a régua é a MEDIANA da própria conta nas últimas 30 publicações;
- 24 h: decide o gancho (abaixo de 70% da mediana das 24 h da conta = gancho fraco);
- 72 h: "promissor" = 3 vezes a mediana de visualizações;
- 7 dias: "vencedor" se mede em reais: promissor cuja comissão CONFIRMADA por mil
  visualizações ficou na mediana da conta ou acima. A régua de comissão só existe com pelo
  menos 3 vídeos com venda (com 1 vídeo, a mediana seria ele mesmo); sem régua o selo é
  "promissor_com_venda". Comissão zero nunca é "vencedor". Sem vendas ligadas, o selo diz
  isso (não inventa).
Número desconhecido nunca vira zero.
"""

from __future__ import annotations

import statistics
from collections.abc import Sequence
from dataclasses import asdict, dataclass
from datetime import UTC, datetime, timedelta

MINIMO_PARA_MEDIANA = 5
MINIMO_VIDEOS_COM_VENDA = 3  # para existir régua de comissão por mil
JANELA_MEDIANA = 30
MARCOS_H = {"24h": 24, "72h": 72, "7d": 168}
GANCHO_FRACO = 0.7
PROMISSOR = 3.0
TOLERANCIA = 0.15  # leitura até 15% do marco antes/depois conta como "medida no marco"


def _utc(d: datetime | None) -> datetime | None:
    if d is None:
        return None
    return d.replace(tzinfo=UTC) if d.tzinfo is None else d.astimezone(UTC)


def mediana(valores: Sequence[int | float | None]) -> float | None:
    conhecidos = [float(v) for v in valores if v is not None][:JANELA_MEDIANA]
    if len(conhecidos) < MINIMO_PARA_MEDIANA:
        return None
    m = float(statistics.median(conhecidos))
    return m if m > 0 else None


def mediana_por_mil(valores: Sequence[float]) -> float | None:
    """Mediana da comissão por mil visualizações entre os vídeos com venda da conta. Com
    menos de 3 vídeos com venda não há régua (devolve None)."""
    conhecidos = [float(v) for v in valores if v is not None]
    if len(conhecidos) < MINIMO_VIDEOS_COM_VENDA:
        return None
    return float(statistics.median(conhecidos))


@dataclass
class ValorNoMarco:
    marco: str
    visualizacoes: float | None
    como: str  # medido | interpolado | ainda_nao | sem_leitura | sem_data


def valor_no_marco(publicado_em: datetime | None,
                   serie: Sequence[tuple[datetime, int | None]], marco: str,
                   agora: datetime | None = None) -> ValorNoMarco:  # fmt: skip
    """Visualizações no instante publicado + marco, a partir da série (medido_em, valor)."""
    publicado = _utc(publicado_em)
    if publicado is None:
        return ValorNoMarco(marco, None, "sem_data")
    horas = MARCOS_H[marco]
    alvo = publicado + timedelta(hours=horas)
    agora = _utc(agora) or datetime.now(UTC)
    pontos = sorted((_utc(t), v) for t, v in serie if v is not None and t is not None)
    folga = timedelta(hours=horas * TOLERANCIA)
    perto = [(abs((t - alvo).total_seconds()), v) for t, v in pontos if abs(t - alvo) <= folga]
    if perto:
        return ValorNoMarco(marco, float(min(perto)[1]), "medido")
    antes = [(t, v) for t, v in pontos if t <= alvo]
    depois = [(t, v) for t, v in pontos if t > alvo]
    if antes and depois:
        (t0, v0), (t1, v1) = antes[-1], depois[0]
        fracao = (alvo - t0).total_seconds() / max((t1 - t0).total_seconds(), 1.0)
        return ValorNoMarco(marco, round(v0 + (v1 - v0) * fracao, 1), "interpolado")
    if agora < alvo:
        return ValorNoMarco(marco, None, "ainda_nao")
    return ValorNoMarco(marco, None, "sem_leitura")


@dataclass
class Leitura:
    vezes_a_mediana: float | None
    mediana_da_conta: float | None
    marcos: dict[str, dict]
    selo_24h: str | None  # gancho_bom | gancho_fraco | None
    selo_72h: str | None  # promissor | normal | None
    # vencedor | promissor_com_venda | promissor_sem_venda | sem_vendas_ligadas | normal | None
    selo_7d: str | None
    comissao_por_mil: float | None
    explicacao: str

    def dict(self) -> dict:
        return asdict(self)


def avaliar(*, visualizacoes: int | None, publicado_em: datetime | None,
            serie: Sequence[tuple[datetime, int | None]],
            mediana_conta: float | None, medianas_marco: dict[str, float | None],
            comissao_brl: float | None, mediana_comissao_por_mil: float | None,
            agora: datetime | None = None) -> Leitura:  # fmt: skip
    marcos = {m: asdict(valor_no_marco(publicado_em, serie, m, agora)) for m in MARCOS_H}
    vezes = (round(visualizacoes / mediana_conta, 2)
             if visualizacoes is not None and mediana_conta else None)  # fmt: skip
    textos: list[str] = []
    if mediana_conta is None:
        textos.append(f"a conta precisa de pelo menos {MINIMO_PARA_MEDIANA} vídeos com números "
                      "para ter mediana")  # fmt: skip

    def _base(m: str) -> float | None:
        return medianas_marco.get(m) or mediana_conta

    selo_24h = None
    v24, b24 = marcos["24h"]["visualizacoes"], _base("24h")
    if v24 is not None and b24:
        selo_24h = "gancho_fraco" if v24 < GANCHO_FRACO * b24 else "gancho_bom"
    selo_72h = None
    v72, b72 = marcos["72h"]["visualizacoes"], _base("72h")
    if v72 is not None and b72:
        selo_72h = "promissor" if v72 >= PROMISSOR * b72 else "normal"
    v7 = marcos["7d"]["visualizacoes"]
    por_mil = (round(comissao_brl / v7 * 1000, 2)
               if comissao_brl is not None and v7 else None)  # fmt: skip
    selo_7d = None
    if v7 is not None:
        if selo_72h != "promissor":
            selo_7d = "normal" if selo_72h else None
        elif comissao_brl is None:
            selo_7d = "sem_vendas_ligadas"
            textos.append("promissor, mas sem vendas ligadas a este vídeo: importe o relatório "
                          "de comissões para saber se é vencedor")  # fmt: skip
        elif not por_mil:
            selo_7d = "promissor_sem_venda"  # comissão zero nunca é vencedor
        elif mediana_comissao_por_mil is None:
            selo_7d = "promissor_com_venda"
            textos.append(f"promissor e com venda, mas a conta ainda não tem "
                          f"{MINIMO_VIDEOS_COM_VENDA} vídeos com venda para comparar: ainda "
                          "não dá para dizer que é vencedor")  # fmt: skip
        elif por_mil >= mediana_comissao_por_mil:
            selo_7d = "vencedor"
        else:
            selo_7d = "promissor_sem_venda"
    return Leitura(vezes, mediana_conta, marcos, selo_24h, selo_72h, selo_7d, por_mil,
                   "; ".join(textos))  # fmt: skip
