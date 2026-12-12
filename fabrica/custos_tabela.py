# ruff: noqa: E501  (textos ao fundador ficam numa linha só)
"""Tabela de custos: quanto custa cada coisa, em cada nível, com a base honesta de cada número.

Regra do projeto (evidência honesta): cada valor diz de onde veio.
    medido     — mediana do que a fábrica JÁ COBROU (tentativas reais do banco), com pelo menos
                 3 amostras; o número de amostras vai junto.
    calculado  — conta feita antes de gerar: tabela de preço do serviço ou tempo de placa medido ×
                 preço da hora (fabrica/placa/custo.py). Quando uma parte da conta já foi medida
                 (ex.: o preço de uma chamada do juiz), entra a mediana dessa parte, e a observação diz.
    estimado   — a parte principal do tempo ainda é palpite (não medido em placa real).
    nao_medido — sem dado e sem tabela: a tela mostra "ainda não medido". Nunca se inventa número.

Típico × reserva: o laço de qualidade de imagem RESERVA o pior caso do nível contra o teto de
gasto (segurança; continua igual em qualidade_imagem.py). O que se MOSTRA como custo é o típico,
com a reserva de segurança ao lado.
"""

from __future__ import annotations

import statistics
from collections.abc import Iterable
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from fabrica.db import Attempt, Evidence, Job, Status, Task

MEDIDO, CALCULADO, ESTIMADO, NAO_MEDIDO = "medido", "calculado", "estimado", "nao_medido"
MIN_AMOSTRAS = 3  # menos que isso não vira mediana: a conta da tabela vale
NIVEIS = ("rascunho", "padrao", "maximo")
NOME_NIVEL = {"rascunho": "Rascunho", "padrao": "Padrão", "maximo": "Máximo"}
TENTATIVAS_FICHA = 3  # cada imagem da ficha é refeita até 3 vezes se o conferente reprovar
TOMADA_S = 5.0  # a duração provada em placa real (prova 19): o vídeo é contado em tomadas de 5 s
REFERENCIA_DONO = "Referência do dono: cerca de R$ 2 por minuto de vídeo; R$ 3 a 4 se ficar maravilhoso."
PROVEDOR_LACO = "qualidade-imagem"


def br(v: float) -> str:
    """US$/R$ com vírgula decimal (como o dono lê)."""
    return f"{v:.2f}".replace(".", ",")


def mediana(valores: Iterable[float]) -> float:
    return float(statistics.median(list(valores)))


# ---------------------------------------------------------------- o que já foi cobrado


def _num(v: Any) -> float | None:
    return float(v) if isinstance(v, int | float) and not isinstance(v, bool) else None


class Medicoes:
    """Tudo o que a fábrica já cobrou de verdade, lido UMA vez do banco.

    - `lacos`: uma imagem final do laço de qualidade (gerador da linha, nível, custo);
    - `chamadas`: cada chamada paga medida (provedor, qualidade, custo), avulsa ou de dentro do laço.
    Só entra tentativa concluída, não simulada, com custo > 0 e `custo_medido` na base do custo.
    """

    def __init__(self, session: Session) -> None:
        self.lacos: list[tuple[str | None, str | None, float]] = []
        self.chamadas: list[tuple[str, str | None, float]] = []
        linhas = session.execute(
            select(Attempt.provider, Attempt.cost_usd, Attempt.cost_basis, Attempt.evidence)
            .where(Attempt.status == Status.DONE)
        ).all()  # fmt: skip
        for provedor, custo, base, evidencia in linhas:
            if evidencia == Evidence.SIMULATED:
                continue
            base = base or {}
            custo = _num(custo) or 0.0
            if provedor == PROVEDOR_LACO:
                if base.get("custo_medido") and custo > 0:
                    nivel = (base.get("laco") or {}).get("nivel")
                    self.lacos.append((base.get("gerador"), nivel, custo))
                for rodada in base.get("rodadas") or []:
                    self._interna(rodada.get("geracao") or {})
                    self._interna((rodada.get("juiz") or {}).get("chamada") or {})
                continue
            if base.get("custo_medido") and custo > 0:
                self.chamadas.append((provedor, base.get("qualidade"), custo))

    def _interna(self, registro: dict[str, Any]) -> None:
        custo = _num(registro.get("custo_usd"))
        base = registro.get("base_do_custo") or {}
        if (registro.get("provedor") and custo and custo > 0 and base.get("custo_medido", True)
                and registro.get("evidencia") != Evidence.SIMULATED):  # fmt: skip
            self.chamadas.append((str(registro["provedor"]), base.get("qualidade"), custo))

    def do_laco(self, gerador_linha: str | None, nivel: str) -> list[float]:
        return [c for g, n, c in self.lacos if g == gerador_linha and n == nivel]

    def de_chamadas(self, provedor: str, qualidade: str | None = None) -> list[float]:
        return [c for p, q, c in self.chamadas if p == provedor and (qualidade is None or q == qualidade)]


def custo_dos_trabalhos(session: Session, receita: str) -> list[float]:
    """Gasto total de cada trabalho CONCLUÍDO da receita (todas as tentativas, inclusive as que
    falharam: também foram cobradas). Trabalho com etapa simulada fica de fora."""
    linhas = session.execute(
        select(Job.id, Attempt.cost_usd, Attempt.evidence)
        .join(Task, Task.job_id == Job.id).join(Attempt, Attempt.task_id == Task.id)
        .where(Job.recipe == receita, Job.status == Status.DONE)
    ).all()  # fmt: skip
    total: dict[str, float] = {}
    simulado: set[str] = set()
    for job_id, custo, evidencia in linhas:
        total[job_id] = total.get(job_id, 0.0) + (_num(custo) or 0.0)
        if evidencia == Evidence.SIMULATED:
            simulado.add(job_id)
    return [v for k, v in total.items() if k not in simulado]


# ---------------------------------------------------------------- típico de uma imagem


def tipico_do_laco(med: Medicoes, base_estimativa: dict[str, Any]) -> dict[str, Any]:
    """Custo TÍPICO de uma imagem final do laço de qualidade, a partir da base que o provedor
    `qualidade-imagem` devolve em `estimate_cost`.

    1. medido: mediana das imagens já feitas por este gerador neste nível (≥ 3 amostras);
    2. senão calculado: 1 rodada de candidatas do nível + 1 chamada do juiz; cada parte usa a
       mediana medida dessa chamada (≥ 3) ou a tabela de preço do serviço.
    """
    conta = base_estimativa.get("estimativa_do_nivel") or {}
    nivel = str(conta.get("nivel") or "")
    gerador = base_estimativa.get("gerador") or {}
    juiz = base_estimativa.get("juiz") or {}
    teto = _num(conta.get("teto_usd"))
    feitos = med.do_laco(gerador.get("linha"), nivel)
    if len(feitos) >= MIN_AMOSTRAS:
        return {"tipico_usd": round(mediana(feitos), 4), "base": MEDIDO, "amostras": len(feitos),
                "observacao": f"mediana de {len(feitos)} imagens já feitas neste nível"}  # fmt: skip
    candidatas = int(conta.get("candidatas_por_rodada") or 1)
    com_juiz = bool(conta.get("juiz"))
    g_med = med.de_chamadas(str(gerador.get("provedor") or ""), gerador.get("qualidade"))
    if len(g_med) >= MIN_AMOSTRAS:
        g, g_txt = mediana(g_med), f"gerador medido em {len(g_med)} chamadas (US$ {br(mediana(g_med))} cada)"
    else:
        g = float(base_estimativa.get("usd_por_imagem_gerada") or 0.0)
        g_txt = f"gerador pela tabela de preço (US$ {br(g)} cada)"
    partes = [f"1 rodada de {candidatas} candidata{'s' if candidatas > 1 else ''}"]
    tipico = candidatas * g
    if com_juiz:
        j_med = med.de_chamadas(str(juiz.get("provedor") or ""))
        if len(j_med) >= MIN_AMOSTRAS:
            j, j_txt = mediana(j_med), f"juiz medido em {len(j_med)} chamadas (US$ {br(mediana(j_med))})"
        else:
            j = float(base_estimativa.get("usd_por_juiz") or 0.0)
            j_txt = f"juiz pela tabela de preço (US$ {br(j)})"
        tipico += j
        partes[0] += " + 1 juiz"
        partes += [g_txt, j_txt]
    else:
        partes.append(g_txt)
    if teto is not None:
        tipico = min(tipico, teto)
    obs = "conta: " + "; ".join(partes)
    if feitos:
        valores = " e ".join(f"US$ {br(v)}" for v in feitos)
        obs += (f". Já feito neste nível: {valores} ({len(feitos)} {'imagens' if len(feitos) > 1 else 'imagem'}; "
                f"com {MIN_AMOSTRAS} vira mediana medida)")  # fmt: skip
    return {"tipico_usd": round(tipico, 4), "base": CALCULADO, "amostras": len(feitos), "observacao": obs}


def tipico_simples(med: Medicoes, provedor: str, qualidade: str | None, usd_tabela: float) -> dict[str, Any]:
    """Chamada direta (sem laço): mediana medida (≥ 3) ou a conta da tabela do serviço."""
    feitos = med.de_chamadas(provedor, qualidade)
    if len(feitos) >= MIN_AMOSTRAS:
        return {"tipico_usd": round(mediana(feitos), 4), "base": MEDIDO, "amostras": len(feitos),
                "observacao": f"mediana de {len(feitos)} imagens já cobradas"
                + (f" (qualidade {qualidade})" if qualidade else "")}  # fmt: skip
    obs = "pela tabela de preço do serviço"
    if feitos:
        obs += f"; já cobrado {len(feitos)} vez(es), com {MIN_AMOSTRAS} vira mediana medida"
    return {"tipico_usd": round(float(usd_tabela), 4), "base": CALCULADO, "amostras": len(feitos), "observacao": obs}


def tipico_da_estimativa(med: Medicoes, item: dict[str, Any]) -> dict[str, Any]:
    """Típico de UMA etapa já estimada por `api._estimar_tarefa` (uma tentativa, sem refação)."""
    if not item.get("estimado") or not item.get("pago"):
        return {"tipico_usd": 0.0, "base": CALCULADO, "amostras": 0, "observacao": ""}
    base = item.get("base") or {}
    if item.get("provedor") == PROVEDOR_LACO and base.get("estimativa_do_nivel"):
        return tipico_do_laco(med, base)
    return tipico_simples(med, str(item.get("provedor") or ""), base.get("qualidade"), float(item.get("usd") or 0.0))


def tipico_da_ficha(session: Session, tasks: list[Task], itens: list[dict[str, Any]]) -> dict[str, Any]:
    """Custo típico da ficha (cada imagem passa na 1ª tentativa), por grupo e no total."""
    from fabrica.providers.base import Cap

    med = Medicoes(session)
    grupo_do_papel = {t.params["papel"]: t.params["grupo"] for t in tasks
                      if t.capability == Cap.IMAGE_EDIT_IDENTITY and t.params.get("grupo")}  # fmt: skip
    total, por_grupo = 0.0, {}
    imagens, por_imagem = 0, None
    for t, item in zip(tasks, itens, strict=True):
        tip = tipico_da_estimativa(med, item)
        total += tip["tipico_usd"]
        grupo = grupo_do_papel.get(t.params.get("papel"))
        if grupo:
            por_grupo[grupo] = por_grupo.get(grupo, 0.0) + tip["tipico_usd"]
        if t.capability == Cap.IMAGE_EDIT_IDENTITY:
            imagens += 1
            if por_imagem is None and item.get("pago"):
                por_imagem = tip
    return {"tipico_usd": round(total, 4), "imagens": imagens, "por_imagem": por_imagem,
            "por_grupo": {g: round(v, 4) for g, v in por_grupo.items()}}  # fmt: skip


def texto_da_ficha(tip: dict[str, Any], reserva_usd: float) -> str:
    """'Custo típico: US$ 0,84 (6 imagens × US$ 0,14, medido em 5 imagens) · reserva de segurança: até US$ 9,00'."""
    p = tip.get("por_imagem")
    detalhe = ""
    if p and tip["imagens"]:
        if p["base"] == MEDIDO:
            como = f"medido em {p['amostras']} imagens"
        else:
            como = "calculado: " + (p["observacao"].removeprefix("conta: ") or "tabela de preço")
        detalhe = f" ({tip['imagens']} imagens × US$ {br(p['tipico_usd'])}, {como})"
    reserva_usd = max(reserva_usd, tip["tipico_usd"])
    return f"Custo típico: US$ {br(tip['tipico_usd'])}{detalhe} · reserva de segurança: até US$ {br(reserva_usd)}"


# ---------------------------------------------------------------- a tabela


def _item(id_: str, o_que: str, nivel: str | None, tipico: float | None, pior: float | None, base: str,
          amostras: int, observacao: str, usd_brl: float) -> dict[str, Any]:  # fmt: skip
    if tipico is None:
        base = NAO_MEDIDO
    return {
        "id": id_, "o_que": o_que, "nivel": nivel,
        "tipico_usd": None if tipico is None else round(tipico, 4),
        "tipico_brl": None if tipico is None else round(tipico * usd_brl, 2),
        "pior_caso_usd": None if pior is None else round(pior, 4),
        "pior_caso_brl": None if pior is None else round(pior * usd_brl, 2),
        "base": base, "amostras": int(amostras), "observacao": observacao,
    }  # fmt: skip


def _nao_medido(id_: str, o_que: str, nivel: str | None, motivo: str, usd_brl: float) -> dict[str, Any]:
    return _item(id_, o_que, nivel, None, None, NAO_MEDIDO, 0, f"ainda não medido: {motivo}", usd_brl)


def _estimar_linha(entry: Any, params: dict[str, Any]) -> tuple[float, dict[str, Any]]:
    """A estimativa do provedor da linha, sem chamar nada pago e sem fotos de entrada."""
    from fabrica.config import get_settings
    from fabrica.providers import get_provider
    from fabrica.providers.base import RunContext

    ctx = RunContext(capability=entry.capability, params={"prompt": "estimativa", **params}, inputs={},
                     workdir=get_settings().work_dir / "estimativa", entry=dict(entry.raw))  # fmt: skip
    usd, base = get_provider(entry.provider).estimate_cost(ctx)  # type: ignore[attr-defined]
    return float(usd), dict(base or {})


def _linha(id_: str) -> Any | None:
    from fabrica import catalog

    return next((e for e in catalog.load() if e.id == id_), None)


def _linhas_pagas(capacidade: str) -> list[Any]:
    """Linhas do catálogo da capacidade que custam de verdade (sem simulado, sem arquivo pronto)."""
    from fabrica import catalog

    return [e for e in catalog.load() if e.capability == capacidade and e.state != "bancada"
            and (e.raw.get("custo") or {}).get("tipo") == "pago"]  # fmt: skip


def _nome_linha(entry: Any) -> str:
    def curto(e: Any) -> str:
        return str(e.raw.get("modelo") or e.id).split(" (")[0].split(" ·")[0].strip()

    if entry.provider == PROVEDOR_LACO:
        gerador = _linha(str(entry.raw.get("gerador") or ""))
        return f"laço de qualidade com {curto(gerador) if gerador else entry.raw.get('gerador')} + juiz"
    return curto(entry)


def imagem_do_laco(med: Medicoes, entry: Any, nivel: str) -> tuple[dict[str, Any], float]:
    """(típico, reserva) de UMA imagem final de uma linha do laço, num nível."""
    reserva, base = _estimar_linha(entry, {"qualidade_imagem": nivel})
    return tipico_do_laco(med, base), reserva


def imagem_direta(med: Medicoes, entry: Any) -> tuple[dict[str, Any], float]:
    usd, base = _estimar_linha(entry, {})
    return tipico_simples(med, entry.provider, base.get("qualidade"), usd), usd


def _imagens(med: Medicoes, entry: Any, id_: str, o_que: str, usd_brl: float, *, vezes: int = 1,
             tentativas: int = 1, extra_obs: str = "") -> list[dict[str, Any]]:  # fmt: skip
    """Linhas da tabela para `vezes` imagens de uma linha do catálogo (3 níveis se for laço)."""
    saida = []
    niveis: tuple[str | None, ...] = NIVEIS if entry.provider == PROVEDOR_LACO else (None,)
    for nivel in niveis:
        try:
            tip, reserva = imagem_do_laco(med, entry, nivel) if nivel else imagem_direta(med, entry)
        except Exception as exc:  # noqa: BLE001 - estimativa que não fecha vira "não medido" com motivo
            saida.append(_nao_medido(id_, o_que, nivel, f"a conta da tabela não fechou ({str(exc)[:120]})", usd_brl))
            continue
        obs = tip["observacao"]
        if vezes > 1:
            obs = f"{vezes} × US$ {br(tip['tipico_usd'])} por imagem; " + obs
        if extra_obs:
            obs += f". {extra_obs}"
        # A reserva vem da tabela; se o já cobrado passou dela, o pior caso mostrado nunca fica
        # abaixo do típico (o laço em si para no teto do nível).
        pior = max(reserva, tip["tipico_usd"]) * vezes * tentativas
        saida.append(_item(id_, o_que, nivel, tip["tipico_usd"] * vezes, pior,
                           tip["base"], tip["amostras"], obs, usd_brl))  # fmt: skip
    return saida


def _personagens(med: Medicoes, usd_brl: float) -> list[dict[str, Any]]:
    from fabrica import ficha
    from fabrica.providers.base import Cap

    itens: list[dict[str, Any]] = []
    mestre = _linha("maximo-imagem")
    if mestre is not None:
        itens += _imagens(med, mestre, "rosto_mestre", "Rosto-mestre (1 imagem, uma vez por personagem)", usd_brl,
                          extra_obs="Reserva = pior caso do nível (todas as rodadas), limitado ao teto")  # fmt: skip
    else:
        itens.append(_nao_medido("rosto_mestre", "Rosto-mestre", None, "a linha maximo-imagem saiu do catálogo", usd_brl))
    nomes = {"minima": "mínima", "padrao": "padrão", "completa": "completa"}
    for tamanho in ficha.NIVEIS:
        n = len(ficha.papeis_do_nivel(tamanho))
        for entry in _linhas_pagas(Cap.IMAGE_EDIT_IDENTITY):
            itens += _imagens(
                med, entry, f"ficha_{tamanho}_{entry.id}",
                f"Ficha {nomes[tamanho]} ({n} imagens novas + o rosto-mestre) · {_nome_linha(entry)}",
                usd_brl, vezes=n, tentativas=TENTATIVAS_FICHA,
                extra_obs=f"Reserva = cada imagem refeita até {TENTATIVAS_FICHA} vezes no pior caso; a conferência do rosto é local e grátis",
            )  # fmt: skip
    return itens


def _imagens_avulsas(med: Medicoes, usd_brl: float) -> list[dict[str, Any]]:
    itens: list[dict[str, Any]] = []
    for id_linha in ("maximo-quadro", "maximo-quadro-openai"):
        entry = _linha(id_linha)
        if entry is not None:
            itens += _imagens(med, entry, f"imagem_base_{id_linha}", f"Imagem-base por tomada · {_nome_linha(entry)}", usd_brl,
                              extra_obs="Paga uma vez por tomada; o vídeo Rascunho usa o nível Rascunho e os outros o Máximo")  # fmt: skip
    for id_linha in ("openai-imagem", "gemini-imagem"):
        entry = _linha(id_linha)
        if entry is not None:
            itens += _imagens(med, entry, f"foto_{id_linha}", f"Foto gerada (produto ou cena) · {_nome_linha(entry)}", usd_brl,
                              extra_obs="1 imagem, sem juiz")  # fmt: skip
    return itens


def _video_modelado(med: Medicoes, usd_brl: float) -> list[dict[str, Any]]:
    from fabrica.placa import custo

    itens: list[dict[str, Any]] = []
    quadro = _linha("maximo-quadro")
    for segundos in (15, 30, 60):
        tomadas = max(1, round(segundos / TOMADA_S))
        o_que = f"Vídeo modelado de {segundos} s ({tomadas} tomadas de {TOMADA_S:.0f} s)"
        for nivel in NIVEIS:
            est = custo.estimar([TOMADA_S] * tomadas, nivel, usd_brl=usd_brl)
            fixo_usd = custo.FIXO_MIN.valor / 60 * est.usd_por_hora
            obs = (f"placa US$ {br(est.usd)} ({est.minutos_placa:.0f} min de {est.placa.replace('NVIDIA ', '')}; "
                   f"só ligar a placa pesa US$ {br(fixo_usd)})")  # fmt: skip
            tipico, pior = est.usd, est.teto_usd
            if quadro is not None:
                nivel_img = "rascunho" if nivel == "rascunho" else "maximo"
                try:
                    tip, reserva = imagem_do_laco(med, quadro, nivel_img)
                    tipico += tip["tipico_usd"] * tomadas
                    pior += max(reserva, tip["tipico_usd"]) * tomadas
                    obs += f" + {tomadas} imagens-base × US$ {br(tip['tipico_usd'])} ({tip['base']})"
                except Exception:  # noqa: BLE001
                    obs += " + imagens-base: ainda não medido"
            por_min = tipico * usd_brl / (segundos / 60)
            obs += (f". Dá R$ {br(por_min)} por minuto de vídeo. Uma imagem-base por tomada: com tomadas mais longas "
                    "(menos cortes no original), menos imagens. Pior caso = teto da sessão de placa + reserva das imagens")  # fmt: skip
            itens.append(_item(f"video_{segundos}s", o_que, nivel, tipico, pior, CALCULADO, 0, obs, usd_brl))
    return itens


def _voz(usd_brl: float) -> list[dict[str, Any]]:
    from fabrica.placa import custo
    from fabrica.placa import fala_para_fala as fpf
    from fabrica.placa import voz as placa_voz

    itens: list[dict[str, Any]] = []
    um = fpf.estimar(30.0, 1, usd_brl=usd_brl)
    itens.append(_item("troca_voz_30s", "Troca de voz de uma gravação de 30 s (sessão só para ela)", None,
                       um["previsto_usd"], um["teto_usd"], CALCULADO, 0,
                       f"ligar a placa custa US$ {br(um['fixo_por_sessao_usd'])} fixos; cada minuto de gravação a mais, "
                       f"US$ {br(um['usd_por_minuto_de_fala_a_mais'])}", usd_brl))  # fmt: skip
    lote = fpf.estimar(300.0, 10, usd_brl=usd_brl)
    itens.append(_item("troca_voz_lote", "Troca de voz por gravação de 30 s, em lote de 10 na mesma sessão", None,
                       lote["previsto_usd"] / 10, lote["teto_usd"] / 10, CALCULADO, 0,
                       f"a sessão inteira dá US$ {br(lote['previsto_usd'])}; juntar gravações dilui o custo de ligar a placa",
                       usd_brl))  # fmt: skip
    try:
        criar = placa_voz.estimar_criacao("voz de exemplo para a conta")
        itens.append(_item("voz_descricao", "Criar a voz do personagem pela descrição (uma vez por personagem)", None,
                           criar["previsto_usd"], criar["teto_usd"], CALCULADO, 0, criar.get("o_que_e", ""), usd_brl))  # fmt: skip
    except Exception as exc:  # noqa: BLE001
        itens.append(_nao_medido("voz_descricao", "Criar a voz do personagem pela descrição", None, str(exc)[:120], usd_brl))
    for modo, id_, o_que in (("v2v", "fala_nova_15s", "Fala nova (boca dublada com áudio novo), vídeo de 15 s"),
                             ("i2v", "apresentador_15s", "Apresentador falando a partir de uma imagem, vídeo de 15 s")):  # fmt: skip
        for nivel in NIVEIS:
            est = custo.estimar_fala(15.0, modo, nivel, usd_brl=usd_brl)
            principal = est.itens[1] if len(est.itens) > 1 else {}
            base = ESTIMADO if principal.get("marca") == custo.ESTIMADO else CALCULADO
            obs = (f"{est.minutos_placa:.0f} min de {est.placa.replace('NVIDIA ', '')}; só a placa da boca, a voz é à parte. "
                   f"Só 5 s foram provados em placa real; acima disso o tempo é proporcional ao medido")  # fmt: skip
            if base == ESTIMADO:
                obs += ". Neste nível o tempo da geração ainda é palpite (4 passos não medidos)"
            itens.append(_item(id_, o_que, nivel, est.usd, est.teto_usd, base, 0, obs, usd_brl))
    return itens


def _loja(session: Session, usd_brl: float) -> list[dict[str, Any]]:
    itens = []
    for receita, o_que in (("produto_narrado", "Vídeo de produto (copy de modelo + montagem)"),
                           ("achadinhos", "Vídeo de achadinhos (copy de modelo + montagem)")):  # fmt: skip
        feitos = custo_dos_trabalhos(session, receita)
        aviso = "Sem narração por voz: com voz, soma a troca de voz"
        if len(feitos) >= MIN_AMOSTRAS:
            itens.append(_item(f"loja_{receita}", o_que, None, mediana(feitos), max(feitos), MEDIDO, len(feitos),
                               f"mediana de {len(feitos)} vídeos já feitos (a copy de modelo e a montagem rodam nesta máquina). {aviso}",
                               usd_brl))  # fmt: skip
        else:
            itens.append(_item(f"loja_{receita}", o_que, None, 0.0, 0.0, CALCULADO, len(feitos),
                               f"as duas etapas rodam nesta máquina, sem cobrança (catálogo: cpu-local); "
                               f"{len(feitos)} vídeo(s) feito(s), com {MIN_AMOSTRAS} vira mediana medida. {aviso}",
                               usd_brl))  # fmt: skip
    return itens


GRUPOS = (("personagens", "Personagens"), ("imagens", "Imagens"), ("video", "Vídeo modelado"),
          ("voz", "Voz e fala"), ("loja", "Loja"))  # fmt: skip


def tabela(session: Session) -> dict[str, Any]:
    """A tabela inteira, para GET /api/custos (e para quem quiser em texto)."""
    from fabrica.config import get_settings

    usd_brl = float(get_settings().usd_brl)
    med = Medicoes(session)
    por_grupo = {
        "personagens": _personagens(med, usd_brl),
        "imagens": _imagens_avulsas(med, usd_brl),
        "video": _video_modelado(med, usd_brl),
        "voz": _voz(usd_brl),
        "loja": _loja(session, usd_brl),
    }
    return {
        "cambio_usd_brl": usd_brl,
        "referencia": REFERENCIA_DONO,
        "niveis": [{"id": n, "nome": NOME_NIVEL[n]} for n in NIVEIS],
        "como_ler": {
            MEDIDO: f"mediana do que a fábrica já cobrou (pelo menos {MIN_AMOSTRAS} vezes)",
            CALCULADO: "conta antes de gerar: tabela de preço ou tempo de placa medido × preço da hora",
            ESTIMADO: "a parte principal do tempo ainda é palpite",
            NAO_MEDIDO: "ainda não medido: sem dado e sem tabela",
            "pior_caso": "reserva de segurança: o máximo que a fábrica deixa gastar (refações e teto da placa)",
        },
        "grupos": [{"id": g, "nome": nome, "itens": por_grupo[g]} for g, nome in GRUPOS],
    }

